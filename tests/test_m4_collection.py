"""Local recovery with no network. Values are synthetic and timestamps are UTC seconds."""
from dataclasses import replace
from tempfile import TemporaryDirectory
from pathlib import Path
import os

import pytest

from scripts.polling import Binding, Journal, Packet, SourceFailure, collect, run_once
from scripts.registry import Blocked


@pytest.fixture
def root():
    with TemporaryDirectory() as tmp:
        yield Path(tmp).resolve()


def scope(repo="R1", project="P1"):
    return Binding("U", repo, project, 1)


def issue(node, at, **extra):
    return dict(id=node, updated=at, number=1, state="open", **extra)


class Pages:
    def __init__(self, *pages, histories=None):
        self.pages = pages
        self.histories = histories or {}
        self.reads = []
        self.inventory = []

    def authorize(self, link):
        return link

    def issues(self, link, since, cursor):
        self.reads.append((since, cursor))
        idx = cursor or 0
        values = self.pages[idx]
        return Packet(values, idx + 1 if idx + 1 < len(self.pages) else None)

    def history(self, link, node, cursor):
        self.inventory.append(node)
        return Packet(self.histories.get(node, []))


def test_equal_timestamp_and_crash_replay(root):
    link = scope()
    a, b = issue("A", 10), issue("B", 10)
    pages = Pages([a], [issue("X", 10, pull_request={})], [b])
    db = Journal(root, link)
    with pytest.raises(OSError):
        collect(db, pages, 10, interrupt="page")
    assert db.stats()["through"] == 0
    assert collect(Journal(root, link), pages, 10)["added"] == 2
    assert db.stats()["through"] == 10 and set(db.inventory()) == {"A", "B"}
    assert "X" not in pages.inventory
    later = Pages([a], [b], [issue("C", 10, closed=True)])
    assert collect(db, later, 320)["added"] == 1
    assert later.reads[0][0] < 10
    assert collect(db, later, 320)["added"] == 0
    assert db.stats()["observations"] == 3


@pytest.mark.parametrize("cut", ["page", "enqueued", "promote"])
def test_restart_and_competing_pollers(root, cut):
    db = Journal(root, scope())
    pages = Pages([issue("A", 8)])
    with pytest.raises(OSError):
        collect(db, pages, 50, interrupt=cut)
    assert db.stats()["through"] == 0
    with db.lease():
        with pytest.raises(Blocked):
            collect(Journal(root, scope()), pages, 50)
    assert collect(db, pages, 50)["total"] == 1
    assert db.stats()["through"] == 50


@pytest.mark.parametrize("code", [401, 403, 404, 429, 503, "timeout", "privacy", "malformed"])
def test_failure_never_commits_partial_scope(root, code):
    db = Journal(root, scope())
    source = Pages([issue("A", 21)])
    def fail(*args):
        raise SourceFailure(code, until=90)
    source.history = fail
    result = run_once(db, source, 21, jitter=lambda: 1)
    assert result["blocked"] and db.stats()["through"] == 0
    assert db.stats()["grants_frozen"] and len(source.reads) <= 3
    if code == 429:
        assert db.stats()["retry_at"] >= 90
        assert run_once(db, source, 40)["deferred"]
    assert run_once(Journal(root, scope("R2", "P2")), Pages([issue("A", 21)]), 22)["total"] == 1


def test_overlapping_versions_and_duplicate_history(root):
    db = Journal(root, scope())
    entry = issue("A", 7)
    event = {"id": "T", "issue": "A", "at": 6, "kind": "labeled"}
    source = Pages([entry], histories={"A": [event, event]})
    assert collect(db, source, 8)["added"] == 2
    source.pages = ([entry | {"body": "revision"}],)
    assert collect(db, source, 9)["added"] == 1
    assert collect(db, source, 10)["added"] == 0
    assert db.stats()["observations"] == 3
    source.histories["A"] = [event | {"kind": "unlabeled"}]
    with pytest.raises(Blocked):
        collect(db, source, 11)
    assert db.stats()["through"] == 10


def test_no_cross_repo_checkpoint_or_alias(root):
    first, second = Journal(root, scope()), Journal(root, scope("R2", "P2"))
    collect(first, Pages([issue("A", 11)]), 12)
    assert second.stats()["through"] == 0 and not second.inventory()
    with pytest.raises(Blocked):
        collect(first, Pages([]), 13)
    for row in (replace(scope(), active=False), replace(scope(), private=False),
                replace(scope(), local=True), replace(scope(), archived=True)):
        with pytest.raises(Blocked):
            Journal(root, row)
    with pytest.raises(Blocked):
        Journal(root, scope(), allow=lambda *_: False)
    root.chmod(0o755)
    with pytest.raises(Blocked):
        first.stats()
    root.chmod(0o700)


def test_tie_drift_pagination_and_revoked_inventory(root):
    db = Journal(root, scope())
    class Loop(Pages):
        def issues(self, link, since, cursor):
            return Packet([issue("A", 5)], 1)
    with pytest.raises(Blocked):
        collect(db, Loop(), 7)
    assert not db.inventory()
    with pytest.raises(Blocked):
        collect(db, Pages([issue("A", 5)], [issue("A", 5, title="moved")]), 7)
    source = Pages([issue("X", 9)])
    source.authorize = lambda _: scope("Repo2")
    with pytest.raises(Blocked):
        collect(db, source, 10)
    assert not source.reads and not db.inventory()


def test_quiet_poll_rechecks_history_and_dry_run(root):
    db = Journal(root, scope())
    source = Pages([issue("A", 11)])
    assert collect(db, source, 12, dry_run=True)["added"] == 1
    assert db.stats()["through"] == 0 and not db.inventory()
    collect(db, source, 12)
    prior = db.stats()
    quiet = Pages([])
    quiet.issues = lambda *_: Packet([], unchanged=True)
    assert collect(db, quiet, 15)["added"] == 0
    assert quiet.inventory == ["A"]
    assert db.stats()["observations"] == prior["observations"]
    with pytest.raises(Blocked):
        collect(db, source, 4)
    assert db.stats()["through"] == 15
