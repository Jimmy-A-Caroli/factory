"""Cross-step safety checks on synthetic timelines and the sealed recovery tape."""
from pathlib import Path

import pytest

from scripts.approvals import evaluate, read_queue
from scripts.polling import Journal, Packet, collect
from scripts.registry import Blocked
from test_m4_collection import Pages, issue, root, scope
from test_m4_deduplication import journal, sample, source
from test_m4_permissions import action, facts, ledger, master, observed, run
from test_m4_reconciliation import frame, proof


def test_disappearing_owner_event_freezes_before_checkpoint(ledger):
    observed(ledger, 10)
    run(ledger)
    gated = sample(updated=12, gate_present=True)
    observed(ledger, 13, row=gated, history=[action()])
    assert run(ledger, label_proof=True)["eligible"]
    with pytest.raises(Blocked, match="history_gap"):
        observed(ledger, 14, row=gated, history=[])
    assert ledger.stats()["through"] == 13
    assert not read_queue(ledger, facts(ledger), now=14)
    removed = action("L2", at=15, kind="unlabeled")
    observed(ledger, 16, row=sample(updated=15), history=[action(), removed])
    assert not run(ledger, label_proof=True)["eligible"]


def test_quiet_queue_expires_between_polls(ledger):
    observed(ledger, 20)
    ctx = facts(ledger, expires=800)
    owner = master(ledger)
    shown = evaluate(ledger, [], owner, ctx)["A"]
    proof = owner.chat(shown, receipt="M", actor=owner.owner, issued=20,
                       direct=True, choice="approved")
    evaluate(ledger, [], owner, ctx, [proof])
    assert len(read_queue(ledger, ctx, now=319)) == 1
    assert not read_queue(ledger, ctx, now=320)


@pytest.fixture
def model_spy(monkeypatch):
    import builtins

    calls = []
    original = builtins.__import__

    def watch(name, *args, **kwargs):
        if name.split(".")[0] in {"openai", "anthropic", "litellm", "transformers"}:
            calls.append(name)
            pytest.fail("unexpected model dependency")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", watch)
    return calls


def test_priority_only_update(journal, model_spy):
    owner, ctx = master(journal), facts(journal)

    def scan(row, tick, receipts=()):
        collect(journal, source([row]), tick)
        return evaluate(journal, [], owner, ctx, receipts)["A"]

    ordinary = scan(sample(), 10)
    urgent = sample(updated=11, labels=["type:hotfix"])
    elevated = scan(urgent, 11)
    assert (ordinary["priority"], elevated["priority"]) == ("normal", "urgent")
    assert elevated["key"] == ordinary["key"] and elevated["stage"] == ordinary["stage"]
    assert not elevated["eligible"] and not read_queue(journal, ctx, now=11)
    assert scan(urgent, 12)["ready_count"] == 0
    direct = owner.chat(elevated, receipt="P", actor=owner.owner, issued=12,
                        direct=True, choice="approved")
    assert scan(urgent, 13, [direct])["ready_count"] == 1
    changed = scan(urgent | dict(updated=14, title="Changed objective"), 14, [direct])
    assert not changed["eligible"] and not changed["execute"] and model_spy == []


def test_partial_replay_never_creates_work(journal, monkeypatch, model_spy):
    from test_m4_reconciliation import TAPE
    import yaml
    tape = yaml.safe_load(Path("workflow/m4-prompt.yaml").read_text())["recovery_sample"]
    effects = []

    def unexpected(*args, **kwargs):
        effects.append("remote call")
        pytest.fail("offline scan attempted an external effect")

    monkeypatch.setattr("socket.socket.connect", unexpected)
    monkeypatch.setattr("subprocess.Popen", unexpected)
    for n in range(1, 9):
        result = proof(journal, n)
        assert sum(d["ready_count"] for d in result.values()) == tape["events"][n-1]["ready"]
    keys = {r["key"] for r in result.values()}
    api, plans = frame(8)
    history = api.history
    selected = set(tape["replay_ids"])

    def replay(scope, node, cursor):
        packet = history(scope, node, cursor)
        repeats = [r for r in packet.rows if r["id"] in selected]
        return type(packet)(packet.rows + repeats)

    api.history = replay
    for _ in range(2):
        assert collect(journal, api, TAPE[-1][1])["added"] == 0
        again = evaluate(journal, plans, master(journal), facts(journal), label_proof=True)
        assert {r["key"] for r in again.values()} == keys
        assert sum(t["ready_transitions"] for t in again.values()) == 1
        assert not any(t["eligible"] or t["execute"] for t in again.values())
    assert len(keys) == 2 and effects == [] and model_spy == []


def test_sleep_restarts_inside_a_tie(root, model_spy):
    link = scope()
    db = Journal(root, link)
    collect(db, Pages([issue("A", 10)]), 10)
    pages = Pages([issue("A", 3601)], [issue("B", 3601) | {"state": "closed"}])
    with pytest.raises(OSError):
        collect(db, pages, 3612, interrupt="page")
    assert db.stats()["through"] == 10
    reopened = Journal(root, link)
    assert collect(reopened, pages, 3612)["added"] == 2
    assert pages.reads[-2][0] == 0 and set(reopened.inventory()) == {"A", "B"}
    assert collect(reopened, pages, 3613)["added"] == 0
    quiet = Pages([])
    quiet.issues = lambda *_: Packet([], unchanged=True)
    assert collect(reopened, quiet, 3913)["added"] == 0
    assert sorted(quiet.inventory) == ["A", "B"] and model_spy == []
