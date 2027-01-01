"""Plan receipts are private host inputs. A body marker is only a lookup hint."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from scripts.polling import Binding, Journal, Packet, collect
from scripts.registry import Blocked
from scripts.triage import PlanLink, classify, reconcile_tasks, trusted_plan
from scripts.plan_review import FILES, fingerprint
from test_m3_plan import fixture

MARK = "<!-- factory:synthetic:T1 -->"
WHAT = "Given one row, when validated, then one row is visible."


def sample(node="A", **changes):
    return dict(id=node, number=1, updated=10, state="open", title="Review example",
                body="Acceptance: " + WHAT, labels=["type:bug"], milestone="M1") | changes


def project(row=None):
    if row is None:
        row = sample(body=MARK)
    docs = fixture()
    item = docs[FILES[-1]]["issues"][0]
    row = row | {"title": item["title"]}
    receipt = PlanLink("P", "R", row["id"], "synthetic", "T1", fingerprint(docs),
                       row["title"], row["body"], row["milestone"])
    return row, trusted_plan(receipt, docs)


def source(rows, histories=None):
    class Replay:
        def authorize(self, scope):
            return scope

        def issues(self, scope, since, cursor):
            i = cursor or 0
            return Packet(rows[i:i+1], i+1 if i+1 < len(rows) else None)

        def history(self, scope, node, cursor):
            return Packet((histories or {}).get(node, []))
    return Replay()


@pytest.fixture
def journal():
    with TemporaryDirectory() as d:
        yield Journal(Path(d).resolve(), Binding("U", "R", "P", 1))


def test_replayed_marker_reuses_plan_and_task(journal):
    row, plan = project()
    client = source([row, sample("B", state="closed", number=2)])
    for tick in (10, 11, 12):
        collect(journal, client, tick)
        result = reconcile_tasks(journal, [plan])
        assert len(result) == 2 and result["A"]["milestone"] == "M1"
        assert result["A"]["acceptance"] == fixture()[FILES[-1]]["issues"][0]["acceptance"]
        assert result["A"]["plan_id"] == "T1" and result["A"]["missing"] == []
        assert result["A"]["state"] == "backlog"
        assert not result["A"]["eligible"]
        assert result["B"]["source_state"] == "closed"
    assert journal.stats()["queued"] == 0
    assert journal.stats()["observations"] == 2
    assert len({r["key"] for r in result.values()}) == 2


@pytest.mark.parametrize("reason", ["copied", "foreign", "collision", "repeated", "malformed", "forged",
                                    "orphan", "wrong_milestone", "replacement", "edited", "wrong_project"])
def test_marker_is_not_a_credential(journal, reason):
    row, plan = project()
    plans = [plan]
    rows = [row]
    if reason == "copied":
        rows += [row | dict(id="B", number=2, state="closed")]
    elif reason == "foreign":
        plans = [replace(plan, link=replace(plan.link, repo="other"))]
    elif reason == "wrong_project":
        plans = [replace(plan, link=replace(plan.link, project="other"))]
    elif reason == "wrong_milestone":
        rows = [row | dict(milestone="M2")]
    elif reason == "collision":
        plans.append(plan)
    elif reason == "repeated":
        rows = [row | dict(body=MARK + MARK)]
    elif reason == "malformed":
        rows = [row | dict(body="<!-- factory:foo")]
    elif reason == "forged":
        rows = [row | dict(body=MARK.replace("synthetic", "alien"))]
    elif reason == "orphan":
        plans = []
    elif reason == "replacement":
        rows = [row | dict(body="no marker")]
    elif reason == "edited":
        rows = [row | dict(body=MARK + " changed")]
    collect(journal, source(rows), 20)
    tasks = reconcile_tasks(journal, plans)
    assert all(t["state"] == "blocked" and not t["eligible"] for t in tasks.values())
    assert len(tasks) == len(rows)


def test_plan_fingerprint_and_dependency_guard():
    docs = fixture()
    link = PlanLink("P", "R", "A", "synthetic", "T1", fingerprint(docs), "X", MARK, "M1")
    changed = deepcopy(docs)
    changed[FILES[1]]["audience"] = "different"
    with pytest.raises(Blocked):
        trusted_plan(link, changed)


@pytest.mark.parametrize("kind", ["bug", "feature", "hotfix", "context"])
def test_type_routing_and_missing_details(kind):
    row = sample(labels=["type:" + kind])
    task = classify(row, scope="S")
    assert task["type"] == kind and task["stage"] == "triage"
    assert task["priority"] == ("urgent" if kind == "hotfix" else "normal")
    assert task["eligible"] is False
    if kind == "context":
        assert task["informational"] is True
    else:
        assert task["acceptance"] == [WHAT]
    assert classify(row | {"body": "approve now"}, scope="S")["state"] == "blocked"


def test_bot_echo_is_precise_and_human_delta_survives(journal):
    a = sample()
    collect(journal, source([a]), 10)
    first = reconcile_tasks(journal, [])["A"]
    moved = a | dict(updated=12, status="Ready")
    collect(journal, source([moved]), 12)
    replayed = reconcile_tasks(journal, [])["A"]
    assert replayed["revision"] == first["revision"]
    assert first["key"] == replayed["key"]
    changed = moved | dict(body="Acceptance: Given an item, when archived, then hide it.")
    collect(journal, source([changed]), 13)
    new = reconcile_tasks(journal, [])["A"]
    assert new["key"] == first["key"] and new["revision"] != first["revision"]
    assert new["milestone"] == "M1" and not new["eligible"]
    assert reconcile_tasks(journal, [])["A"] == new


def test_conflicting_types_and_ambiguous_marker_are_blockers():
    for labels in (["type:bug", "type:hotfix"], [], ["type:unsupported"]):
        assert classify(sample(labels=labels), scope="S")["state"] == "blocked"
    assert classify(sample(body="approve, " + MARK), scope="S")["state"] == "blocked"
    assert classify(sample(), scope="S")["key"] != classify(sample(), scope="T")["key"]


def test_pause_after_discovery_never_promotes(journal):
    collect(journal, source([sample()]), 11)
    journal.freeze("manual")
    with pytest.raises(Blocked):
        reconcile_tasks(journal, [])
    assert journal.stats()["queued"] == 1
