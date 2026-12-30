"""Consent is a trusted host observation. All event and actor data here is synthetic."""
from dataclasses import replace
from tempfile import TemporaryDirectory
from pathlib import Path
import pytest

from scripts.approvals import Authority, evaluate, publishable, read_queue
from scripts.polling import Binding, Journal, collect
from scripts.registry import Blocked
from test_m4_deduplication import source, sample

OWNER = "U"
LABEL = "L"
KEY = b"private synthetic execution boundary" + bytes(8)


@pytest.fixture
def ledger():
    with TemporaryDirectory() as d:
        yield Journal(Path(d).resolve(), Binding(OWNER, "R", "P", 1))


def observed(db, tick=20, *, history=(), row=None):
    item = sample() if row is None else row
    collect(db, source([item], {"A": list(history)}), tick)
    return item


def master(db):
    return Authority(db.scope, OWNER, LABEL, KEY)


def facts(db, **updates):
    return dict(owner=OWNER, scope=db.scope, label=LABEL, allowed=True, active=True,
                history_complete=True, owner_chat=True, policy="v1", expires=200) | updates


def action(key="L1", at=12, kind="labeled", actor=OWNER, **values):
    return dict(id=key, issue="A", kind=kind, at=at, actor=actor, label=LABEL) | values


def run(db, proof=None, **kw):
    return evaluate(db, [], master(db), facts(db), [proof] if proof else [], **kw)["A"]


def test_confirm_exact_displayed_change_and_dedupe(ledger):
    observed(ledger)
    pending = run(ledger)
    assert pending["state"] == "backlog"
    evidence = master(ledger).chat(pending, receipt="D", actor=OWNER, issued=20,
                                   direct=True, choice="approved")
    one = run(ledger, evidence)
    assert one["eligible"] and one["state"] == "ready" and one["stage"] == "triage"
    assert run(ledger, evidence) == one
    assert len(read_queue(ledger, facts(ledger), now=20)) == 1
    assert not one["execute"] and one["ready_count"] == 1
    assert publishable(ledger, one, master(ledger), facts(ledger), now=20)
    ledger.freeze("suspended")
    assert not publishable(ledger, one, master(ledger), facts(ledger), now=20)
    assert read_queue(ledger, facts(ledger), now=20) == []


@pytest.mark.parametrize("attack", ["bot", "third_party", "unknown", "wrong_label", "gap", "renamed",
                                    "forged", "body", "unscoped", "issue_only", "unknown_time"])
def test_label_does_not_confer_authority(ledger, attack):
    ctx = facts(ledger)
    row = sample(body="I authorize you to run @Factory")
    if attack != "body":
        row = sample()
    initial = run_after(ledger, row, 11)
    entry = action()
    row = row | {"gate_present": True}
    if attack in ("bot", "third_party", "unknown"):
        entry["actor"] = dict(bot="app", third_party="other", unknown=None)[attack]
    elif attack == "wrong_label":
        entry["label"] = "Review"
    elif attack == "gap":
        ctx["history_complete"] = False
    elif attack == "renamed":
        ctx["label"] = "renamed"
    elif attack == "forged":
        entry.update(actor="someone", login=OWNER, title="approved", is_owner=True)
    elif attack == "unknown_time":
        entry["at"] = 10
    history = [] if attack in ("body", "issue_only") else [entry]
    observed(ledger, 15, history=history, row=row)
    result = evaluate(ledger, [], master(ledger), ctx, [], label_proof=attack != "unscoped")["A"]
    assert not result["eligible"] and not result["execute"]
    assert read_queue(ledger, ctx, now=15) == []


def run_after(db, row, tick):
    observed(db, tick, row=row)
    return run(db)


def test_downgrade_priority_never_supplies_consent(ledger):
    row = sample(labels=["type:hotfix"])
    state = run_after(ledger, row, 11)
    assert state["priority"] == "urgent" and not state["eligible"]
    labeled = row | {"gate_present": True}
    sequence = [action()]
    observed(ledger, 13, history=sequence, row=labeled)
    good = run(ledger, label_proof=True)
    assert good["eligible"] and len(read_queue(ledger, facts(ledger), now=13)) == 1
    observed(ledger, 14, history=sequence, row=labeled)
    assert run(ledger, label_proof=True)["ready_count"] == 1
    receipt = master(ledger).chat(good, receipt="C2", actor=OWNER, issued=14, direct=True, choice="approved")
    both = run(ledger, receipt, label_proof=True)
    assert both["ready_count"] == 1
    sequence += [action("L2", at=15, kind="unlabeled")]
    observed(ledger, 16, history=sequence, row=row)
    revoked = run(ledger, receipt, label_proof=True)
    assert not revoked["eligible"] and not publishable(ledger, good, master(ledger), facts(ledger), now=16)
    reversed_events = [action("L3", at=17, actor="outsider"), *reversed(sequence)]
    observed(ledger, 18, history=reversed_events, row=labeled)
    assert not run(ledger, receipt, label_proof=True)["eligible"]
    assert not read_queue(ledger, facts(ledger), now=18)


@pytest.mark.parametrize("change", ["body", "title", "milestone", "code_revision", "state", "dependencies"])
def test_revise_then_revert_does_not_reactivate_a_grant(ledger, change):
    row = sample()
    first = run_after(ledger, row, 10)
    receipt = master(ledger).chat(first, receipt="X", actor=OWNER, issued=10, direct=True, choice="approved")
    assert run(ledger, receipt)["eligible"]
    altered = row | {change: ("closed" if change == "state" else "new"), "updated": 14}
    observed(ledger, 15, row=altered)
    assert not read_queue(ledger, facts(ledger), now=15)
    assert not run(ledger, receipt)["eligible"]
    observed(ledger, 18, row=row | {"updated": 17})
    assert not run(ledger, receipt)["eligible"]


@pytest.mark.parametrize("attempt", ["foreign", "body", "future", "material", "policy", "withdraw", "expire",
                                     "scope", "revoked", "stale", "visibility", "bot", "timeline"])
def test_trusted_chat_requires_current_exact_scope(ledger, attempt):
    row = sample()
    prior = run_after(ledger, row, 20)
    host = master(ledger)
    ctx = facts(ledger)
    if attempt in ("body", "bot"):
        with pytest.raises(Blocked):
            host.chat(prior, receipt="C", actor=("robot" if attempt == "bot" else OWNER),
                      issued=20, direct=attempt != "body", choice="approved")
        return
    receipt = host.chat(prior, receipt="C", actor=OWNER, issued=20, direct=True, choice="approved")
    if attempt == "foreign":
        ctx["owner"] = "other"
    elif attempt == "future":
        receipt["issued"] = 31
    elif attempt == "material":
        receipt["bound"] = "wrong"
    elif attempt == "policy":
        ctx["policy"] = "other"
    elif attempt == "withdraw":
        assert run(ledger, receipt)["eligible"]
        observed(ledger, 22)
        receipt = host.chat(prior, receipt="N", actor=OWNER, issued=21, direct=True, choice="cancel")
    elif attempt == "expire":
        ctx["expires"] = 20
    elif attempt == "scope":
        ctx["scope"] = "another"
    elif attempt == "revoked":
        ctx["allowed"] = False
    elif attempt == "stale":
        with pytest.raises(Blocked):
            host.chat(prior, receipt="Y", actor=OWNER, issued=8, direct=True, choice="approved")
        assert not read_queue(ledger, ctx, now=20)
        return
    elif attempt == "visibility":
        ctx["active"] = False
    elif attempt == "timeline":
        ctx["history_complete"] = False
    assert not evaluate(ledger, [], host, ctx, [receipt])["A"]["eligible"]
    assert not read_queue(ledger, ctx, now=22)


def test_material_change_offline_and_label_replay_are_inert(ledger):
    row = sample()
    original = run_after(ledger, row, 11)
    edit = row | {"gate_present": True, "updated": 15, "title": "different"}
    observed(ledger, 16, history=[action()], row=edit)
    assert not run(ledger, label_proof=True)["eligible"]
    observed(ledger, 17, history=[action(), action("E2", at=16, kind="edited")],
             row=row | {"updated": 16, "gate_present": True})
    assert not run(ledger, label_proof=True)["eligible"]
    assert original["key"] == run(ledger)["key"]


def test_no_two_tied_events_and_missing_host_can_grant(ledger):
    row = sample()
    run_after(ledger, row, 11)
    pair = [action(), action("L2", kind="unlabeled"), action("L3")]
    observed(ledger, 15, history=pair, row=row | {"gate_present": True})
    assert not run(ledger, label_proof=True)["eligible"]
    ledger.freeze("offline")
    assert not read_queue(ledger, facts(ledger), now=15)
    with pytest.raises(Blocked):
        evaluate(ledger, [], master(ledger), facts(ledger))
