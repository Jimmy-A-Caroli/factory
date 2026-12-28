"""Private readback simulations. No remote or product resources are created."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Barrier

import pytest

from m2_support import Blocked, db, roots, key
from scripts.intents import IntentLog
from scripts.delivery import Batch, Reconcile, attest, scope_hash


@pytest.fixture
def base(db, roots):
    return IntentLog(db, roots / "ledger", initialize=True)


def sample():
    return dict(owner="example", owner_id="user1", repository="repo1", visibility="private",
                origin="https://github.com/example/sample", project="board1",
                project_owner="user1", linked="repo1", public=False, view="BOARD",
                statuses=("Backlog", "Ready", "In Progress", "Review", "Done", "Blocked"),
                auto_add="repo:example/sample is:issue is:open",
                refs={name: "a" * 40 for name in ("main", "dev", "BUGFIX")})


class Fake:
    def __init__(self):
        self.target = sample()
        self.rows = []
        self.actions = Counter()
        self.error = None
        self.drop = False

    def snapshot(self):
        if self.error:
            raise Blocked(self.error)
        return deepcopy(self.target)

    def pages(self):
        yield Batch([], more=True)
        yield Batch(deepcopy(self.rows), more=False)

    def send(self, op):
        self.actions[op.key] += 1
        self.rows.append(dict(key=op.key, kind="Issue", parent="repo1",
                              node="id-" + op.key, body=op.body, milestone=op.milestone,
                              project="board1", state="OPEN", item="item-" + op.key))
        if self.drop:
            raise TimeoutError


def runner(base, remote, identity, allowed=True):
    return Reconcile(base, identity, sample(), lambda: allowed, remote)


def test_two_confirmed_restart_and_zero_writes(base, roots, db):
    remote, ids = Fake(), (key(), key(), key())
    job = runner(base, remote, ids)
    assert job.run(limit=2) == 2 and len(remote.rows) == 2
    new = IntentLog(db, roots / "ledger")
    resume = runner(new, remote, (*ids[:2], key()))
    assert resume.run() == 1
    assert resume.run() == 0
    assert len(remote.rows) == 3 and list(remote.actions.values()) == [1, 1, 1]


def test_timeout_never_blindly_repeats(base):
    remote, ids = Fake(), (key(), key(), key())
    job = runner(base, remote, ids)
    remote.drop = True
    with pytest.raises(TimeoutError):
        job.run()
    assert len(remote.rows) == 1
    remote.drop = False
    assert job.run() == 2
    assert job.run() == 0
    assert list(remote.actions.values()) == [1, 1, 1]


@pytest.mark.parametrize("reason", ["rate_limit", "forbidden", "unknown", "timeout"])
def test_failed_read_stops_effects(base, reason):
    f = Fake()
    f.error = reason
    with pytest.raises(Blocked):
        runner(base, f, (key(),key(),key())).run()
    assert not f.actions


@pytest.mark.parametrize("drift", [
    {"owner": "outsider"}, {"owner_id": "other"}, {"visibility": "public"},
    {"visibility": None}, {"public": True}, {"project_owner": "other"},
    {"repository": "fork"}, {"linked": "other"}, {"view": "TABLE"},
    {"auto_add": "is:issue"}, {"statuses": ()}, {"refs": {"dev": "b" * 40}},
    {"origin": "https://github.com/example/different"}, {"project": "other"},
])
def test_no_mutation_on_drift(base, drift):
    f = Fake()
    f.target.update(drift)
    with pytest.raises(Blocked):
        runner(base, f, (key(),key(),key())).run()
    assert not f.actions


@pytest.mark.parametrize("problem", ["closed", "body", "parent", "milestone", "project", "missing",
                                     "duplicate", "not_found", "forged", "membership"])
def test_fail_closed_on_insufficient_identity(base, problem):
    remote = Fake()
    ids = key(), key(), key()
    job = runner(base, remote, ids)
    assert job.run(limit=2) == 2
    before = remote.actions.copy()
    row = remote.rows[-1]
    if problem == "closed":
        row["state"] = "CLOSED"
    elif problem == "duplicate":
        remote.rows.append(row | {"node": "another"})
    elif problem == "not_found":
        remote.rows.pop()
    elif problem == "missing":
        row["item"] = None
    elif problem == "forged":
        row["key"] = "unrelated"
    elif problem == "membership":
        row["item"] = remote.rows[0]["item"]
    else:
        row[problem] = "wrong"
    with pytest.raises(Blocked):
        job.run()
    assert remote.actions == before


def test_recheck_live_privacy_and_every_confirmation(base, db):
    f = Fake()
    ids = key(), key(), key()
    with pytest.raises(Blocked):
        runner(base, f, ids, allowed=False).run()
    db.pause()
    with pytest.raises(Blocked):
        runner(base, f, ids).run()
    assert not f.actions


def test_incomplete_pagination_and_duplicate_identity(base):
    f = Fake()
    f.pages = lambda: iter([Batch([], more=True)])
    with pytest.raises(Blocked):
        runner(base, f, (key(),key(),key())).run()
    assert not f.actions
    duplicate = sample() | {"project": ["board1", "board2"]}
    with pytest.raises(Blocked):
        attest(sample(), duplicate)
    assert scope_hash(sample()) != scope_hash(sample() | {"project": "other"})


def test_uncertain_absence_is_not_retry_permission(base):
    remote = Fake()
    ids = key(), key(), key()
    def unknown(op):
        remote.actions[op.key] += 1
        raise TimeoutError
    remote.send = unknown
    with pytest.raises(TimeoutError):
        runner(base, remote, ids).run()
    with pytest.raises(Blocked):
        runner(base, remote, ids).run()
    assert sum(remote.actions.values()) == 1


def test_concurrent_claims_have_one_effect(base):
    ids, f = (key(), key(), key()), Fake()
    barrier = Barrier(2)
    send = f.send
    def race(n):
        adapter = deepcopy(f)
        done = False
        def pages():
            nonlocal done
            if not done:
                done = True
                barrier.wait(timeout=5)
            yield Batch([], more=False)
        adapter.pages = pages
        adapter.send = send
        try:
            runner(base, adapter, (*ids[:2], key())).run(limit=1)
        except Blocked:
            return "blocked"
        return "ok"

    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(race, range(2))) == ["blocked", "blocked"]
    # One dispatch succeeded at the sink. Neither stale observer may assert delivery.
    assert sum(f.actions.values()) == 1


def test_closed_item_on_last_page_does_not_reopen(base):
    f = Fake()
    ids = key(), key(), key()
    runner(base, f, ids).run(limit=2)
    f.rows[-1]["state"] = "CLOSED"
    observed = deepcopy(f.rows)
    markers = dict(f.actions)
    with pytest.raises(Blocked):
        runner(base, f, ids).run()
    assert f.rows == observed and dict(f.actions) == markers


def test_stop_before_dispatch_when_previous_membership_disappears(base):
    f = Fake()
    ids = key(), key(), key()
    runner(base, f, ids).run(limit=1)
    original = f.pages
    calls = 0

    def disappearing():
        nonlocal calls
        calls += 1
        if calls < 3:
            yield from original()
        else:
            yield Batch([], more=False)

    f.pages = disappearing
    with pytest.raises(Blocked):
        runner(base, f, ids).run()
    assert sum(f.actions.values()) == 1


def test_wrong_profile_and_repeated_delivery_without_remote_refs():
    from scripts.delivery import verify_local
    from test_m3_plan import fixture, FILES
    from scripts.plan_review import fingerprint
    docs = fixture()
    docs[FILES[2]]["review_evidence"] = ["Observed offline examples"]
    seal = fingerprint(docs)
    assert verify_local(docs, seal).first == "T1"
    docs[FILES[0]]["id"] = "changed"
    with pytest.raises(Blocked):
        verify_local(docs, seal)
    docs[FILES[0]]["destination"] = "github-private"
    with pytest.raises(Blocked):
        verify_local(docs, fingerprint(docs))
