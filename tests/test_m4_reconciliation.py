"""An independent event tape, a simulated host and a one-item board."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

from scripts.approvals import evaluate, read_queue
from scripts.polling import Journal, collect, SourceFailure
from scripts.reconcile import project_fields, command, Window
from scripts.registry import Blocked
from test_m4_deduplication import journal, sample, source, project
from test_m4_permissions import facts, master

TAPE = [
    ("A", 10, "opened"), ("B", 10, "opened"), ("B", 11, "labeled"),
    ("B", 12, "unlabeled"), ("B", 13, "labeled"), ("A", 14, "closed"),
    ("A", 15, "reopened"), ("B", 16, "edited"),
]


def frame(n, duplicate=False):
    a, plan = project()
    b = sample("B", number=2)
    rows = [a, {"pull_request": {}}]
    events = {"A": [], "B": []}
    if n > 1:
        rows.append(b)
    for i, (issue, stamp, kind) in enumerate(TAPE[:n], 1):
        row = a if issue == "A" else b
        event = dict(id=f"E{i}", at=stamp, issue=issue, kind=kind, actor="X" if i == 3 else "U")
        if kind in ("labeled", "unlabeled"):
            event["label"] = "L"
            row["gate_present"] = kind == "labeled"
        if kind == "edited":
            b["body"] += " Include a second row."
        if kind in ("closed", "reopened"):
            a["state"] = "closed" if kind == "closed" else "open"
        row["updated"] = stamp
        events[issue].append(event)
        if duplicate and i in (1, 2, 5, 8):
            events[issue].append(event)
    return source(rows, events), [plan]


def proof(db, n, duplicate=False):
    api, plans = frame(n, duplicate)
    collect(db, api, TAPE[n-1][1])
    result = evaluate(db, plans, master(db), facts(db), label_proof=True)
    with db.transaction() as con:
        observed = [json.loads(row[0]) for row in con.execute("SELECT record FROM inbox ORDER BY stamp,issue")]
    assert [r["id"] for r in observed if "kind" in r] == [f"E{i+1}" for i in range(n)]
    assert len(result) == min(n, 2) and all(t["execute"] is False for t in result.values())
    return result


def test_recovery(journal):
    root = Path(__file__).resolve().parents[1]
    code = """
import sys
from pathlib import Path
from scripts.polling import Journal, Binding, collect
from test_m4_reconciliation import frame
db = Journal(Path(sys.argv[1]), Binding("U","R","P",1))
try:
    collect(db,frame(2)[0],10,interrupt="page")
except OSError:
    sys.exit(71)
"""
    assert subprocess.run([sys.executable, "-B", "-c", code, str(journal.root)], cwd=root,
                          env={"PYTHONPATH": str(root / "tests")}).returncode == 71
    assert journal.stats()["through"] == 0
    db = Journal(journal.root, journal.binding)
    for i, expected in enumerate([0, 0, 0, 0, 1, 1, 1, 0], 1):
        rows = proof(db, i)
        assert sum(r["ready_count"] for r in rows.values()) == expected
    for _ in range(2):
        rows = proof(db, 8, True)
        assert sum(r["ready_transitions"] for r in rows.values()) == 1
        assert read_queue(db, facts(db), now=16) == []


def test_coalesced(journal):
    assert not any(t["eligible"] for t in proof(journal, 8, True).values())


class Board:
    def __init__(self):
        self.row = dict(item="I", scope=None, issue="A", linked=True, private=True,
                        archived=False, matches=1, writable=True, Status=None, Stage=None)
        self.writes = []
        self.failure = None

    def inspect(self, node):
        return self.row.copy()

    def update(self, item, name, value):
        self.writes.append((item, name, value))
        if self.failure == "lost":
            self.row[name] = value
            raise SourceFailure("timeout")
        if self.failure:
            raise SourceFailure(self.failure, until=60)
        self.row[name] = value


@pytest.fixture
def board(journal):
    host = Board()
    host.row["scope"] = journal.scope
    return host


def project_one(journal, board, state="open", tick=20, **options):
    api = source([sample(state=state, updated=tick)])
    collect(journal, api, tick)
    item = evaluate(journal, [], master(journal), facts(journal))["A"]
    return project_fields(journal, item, master(journal), facts(journal), board,
                          item_id="I", now=tick, **options)


def test_same_item_new_status_only(journal, board):
    assert project_one(journal, board) == 2
    assert project_one(journal, board) == 0
    assert project_one(journal, board, "closed", 21) == 1
    assert board.row["Status"] == "Blocked"
    assert project_one(journal, board, "open", 22) == 1
    assert board.writes == [("I","Stage","Triage"), ("I","Status","Backlog"),
                            ("I","Status","Blocked"), ("I","Status","Backlog")]
    board.row["Status"] = "Review"
    with pytest.raises(Blocked):
        project_one(journal, board, tick=23)
    assert len(board.writes) == 4


@pytest.mark.parametrize("change", [dict(private=False), dict(linked=False), dict(archived=True),
                                   dict(matches=2), dict(matches=0), dict(scope="Y"),
                                   dict(item="Z"), dict(issue="Z"), dict(writable=False),
                                   dict(Stage="Design"), dict(Status="Done")])
def test_unverified(journal, board, change):
    board.row.update(change)
    with pytest.raises(Blocked):
        project_one(journal, board)
    assert not board.writes


def test_lost_ack(journal, board):
    board.failure = "lost"
    assert project_one(journal, board) == 2
    assert project_one(journal, board) == 0
    assert len(board.writes) == 2


@pytest.mark.parametrize("err", [429, 503, 403, "timeout"])
def test_uncertain_absence(journal, board, err):
    board.failure = err
    with pytest.raises(Blocked):
        project_one(journal, board)
    assert journal.stats()["grants_frozen"]
    board.failure = None
    with pytest.raises(Blocked):
        project_one(journal, board, tick=61)
    assert len(board.writes) == 1


def test_clock_fences(journal):
    window = Window(100, 3700)
    assert window.open_at(100) and not window.open_at(3700)
    assert not window.open_at(99) and not Window(0, 3601).open_at(2)
    assert command(journal, "status")["grants_frozen"]
    assert command(journal, "once", now=101, source=source([sample()]), window=window)["added"] == 1
    command(journal, "pause")
    assert command(journal, "status")["grants_frozen"]
    before = journal.stats()
    assert command(journal, "replay", source=source([sample()]), now=102)["added"] == 0
    assert before == journal.stats()
    with pytest.raises(Blocked):
        command(journal, "once", source=source([]), now=102, window=window)
    assert not read_queue(journal, facts(journal), now=102)


from copy import deepcopy

from scripts.triage_host import snapshot, decode, rehearsal_plist, authorize_window


def fixture_api():
    issue = dict(id="N", number=1, title="Sort", body="Data", author={"id": "U"}, milestone=None,
                 state="OPEN", createdAt="2026-01-01T00:00:00Z", updatedAt="2026-01-01T00:01:00Z",
                 lastEditedAt=None, labels=page([{"id":"L","name":"gate:development"}]),
                 timelineItems=page([dict(id="E", __typename="LabeledEvent", actor=dict(id="U"),
                                          label=dict(id="L", name="gate:development"),
                                          createdAt="2026-01-01T00:01:00Z")]))
    return issue


def page(values):
    return {"nodes": values, "pageInfo": {"hasNextPage": False}}


def test_authenticated_source():
    row, events = snapshot(fixture_api(), "U", "L", "gate:development", "bug")
    assert row["gate_present"] and row["labels"] == ["type:bug"]
    assert events[-1]["actor"] == "U" and events[-1]["label"] == "L"
    assert events[-1]["kind"] == "labeled"
    data = fixture_api()
    data["lastEditedAt"] = data["updatedAt"]
    assert snapshot(data, "U", "L", "gate:development", "bug")[0]["code_revision"] != row["code_revision"]


@pytest.mark.parametrize("error", ["renamed", "partial", "actor", "unknown", "spoof", "drift"])
def test_missing_identity(error):
    issue = fixture_api()
    timeline = issue["timelineItems"]
    event = timeline["nodes"][0]
    if error == "renamed":
        event["label"]["name"] = "other"
    if error == "partial":
        timeline["pageInfo"]["hasNextPage"] = True
    if error == "actor":
        event["actor"] = None
    if error == "unknown":
        event["__typename"] = "TransferredEvent"
    if error == "spoof":
        issue["labels"]["nodes"][0]["id"] = "fake"
    if error == "drift":
        issue["labels"]["nodes"] = []
    with pytest.raises(Blocked):
        snapshot(issue, "U", "L", "gate:development", "bug")


def test_no_scheduler_without_consent():
    for direct, fresh, paused in [(False,True,False), (True,False,False), (True,True,True)]:
        with pytest.raises(Blocked):
            authorize_window(100, 3700, direct=direct, unused=fresh, stopped=paused)
    window = authorize_window(100,3700,direct=True,unused=True,stopped=False)
    assert window.open_at(3699) and not window.open_at(3700)
    cfg = rehearsal_plist("factory.local.triage", "/private/tmp/demo/host")
    assert cfg["StartInterval"] == 300 and cfg["RunAtLoad"]
    assert "KeepAlive" not in cfg and cfg["ProgramArguments"] == ["/private/tmp/demo/host", "tick"]



def test_field_union_is_typed():
    from scripts.triage_host import QUERY
    assert "nodes{__typename ... on ProjectV2ItemFieldSingleSelectValue" in QUERY
    assert "nodes{__typename ... on ProjectV2SingleSelectField" in QUERY



def test_timed_scan_reopens_same_ledger(journal):
    from scripts.triage_host import cycle
    from test_m4_permissions import action
    view = Board()
    view.row["scope"] = journal.scope
    window = Window(1, 200)
    def step(api, now):
        disk = Journal(journal.root, journal.binding)
        return cycle(disk, api, master(disk), facts(disk), view, "A", "I", window, now=now, continuing=lambda: True)
    assert step(source([sample()]), 20)["writes"] == 2
    latest = sample(gate_present=True, updated=21)
    assert step(source([latest], {"A":[action(at=21)]}), 22)["ready"] == 1
    assert view.row["Status"] == "Ready"
    assert step(source([latest], {"A":[action(at=21)]}), 23)["writes"] == 0
    history = [action(at=21),action("E2", at=24, kind="unlabeled")]
    assert step(source([sample(updated=24)], {"A":history}), 25)["ready"] == 0
    assert view.row["Status"] == "Backlog"
    with pytest.raises(Blocked):
        step(source([]), 200)
    assert len(view.writes) == 4


def test_window_fenced_before_effect(journal):
    from scripts.triage_host import cycle
    view = Board()
    view.row["scope"] = journal.scope
    with pytest.raises(Blocked):
        cycle(journal, source([sample()]), master(journal), facts(journal), view, "A", "I",
              Window(1,200), now=20, continuing=lambda: False)
    assert not view.writes
    assert journal.stats()["grants_frozen"]


def test_exact_board_receipt(journal):
    from scripts.triage_host import Pilot, Projection, cycle
    link = journal.binding
    user = {"id":link.owner}
    repo = {"id":link.repo}
    settings = {"Status": {"Backlog":"S1","Ready":"S2","Blocked":"S3"}, "Stage":{"Triage":"T1"}}
    fields = [dict(id=name, name=name, options=[dict(name=k,id=v) for k,v in opts.items()])
              for name,opts in settings.items()]
    first = fixture_api()
    first.update(id="A", author=user, labels=page([]), timelineItems=page([]),
                 body="Acceptance: Given data, when checked, then counts agree.")
    other = first | dict(id="B", number=2)
    item = dict(id="I", isArchived=False, content=dict(id="A", repository=repo),
                fieldValues=page([{"__typename":"ProjectV2ItemFieldTextValue"}]))
    board = dict(id=link.project, owner=user, public=False, closed=False, viewerCanUpdate=True,
                 repositories=page([repo]), fields=page(fields), items=page([item]))
    slug = "sample/synthetic"
    label = {"id":"L","name":"development","repository":repo}
    api = dict(viewer=user|dict(databaseId=1), label=label, board=board,
               repository=repo|dict(nameWithOwner=slug, isPrivate=True, owner=user, isDisabled=False,
                                    viewerPermission="ADMIN", hasIssuesEnabled=True, isArchived=False,
                                    issues=page([first,other])))
    pins = dict(account=1,slug=slug,name="development",label={"node":"L"},types={"1":"bug","2":"feature"},
                ticket1=dict(node="A"), ticket2=dict(node="B"), member=dict(node="I"))
    for name in settings:
        pins["field_"+name] = dict(id=name,options=settings[name])
    changed = []
    def write(projectId,itemId,fieldId,optionId):
        assert (projectId, itemId)==(link.project,"I")
        changed.append((fieldId,optionId))
        item["fieldValues"]["nodes"].append(dict(field=dict(id=fieldId,name=fieldId),optionId=optionId))
    now = 1767225700
    pilot = Pilot(journal,pins,lambda: deepcopy(api))
    info = cycle(journal,pilot,master(journal),facts(journal,expires=now+100),
                 Projection(pilot,write),"A","I",Window(now,now+3600),now=now,continuing=lambda:True)
    assert info["total"] == 2 and info["writes"] == 2 and not info["ready"]
    assert changed == [("Stage","T1"),("Status","S1")]
    for obj, attr, wrong in [(board,"public",True), (fields[0],"id","drift"), (item,"id","other"),
                             (api["repository"],"viewerPermission","READ"), (item,"isArchived",True),
                             (board,"repositories",page([])), (label,"id","lookalike")]:
        prior = obj[attr]
        obj[attr] = wrong
        with pytest.raises(Blocked):
            pilot.live()
        obj[attr] = prior


def test_approved_policy_and_oracle():
    import yaml
    from scripts.reconcile import STATUS
    from scripts.triage import KINDS
    def read(name):
        return yaml.safe_load(Path(f"workflow/{name}.yaml").read_text())
    policy = read("triage")
    plan = read("m4-prompt")
    assert policy["enabled"] is False and policy["repositories"] == [] and not policy["writes"]
    assert policy["projection"]["statuses"] == plan["board"]["statuses"]
    names = policy["projection"]["routes"]
    assert names.keys() == KINDS and {k:v["type"] for k,v in names.items()} == plan["board"]["types"]
    assert all(policy["projection"]["statuses"][k] == v for k,v in STATUS.items())
    tape = next(v for v in plan.values() if isinstance(v,dict) and "events" in v and "expected" in v)
    assert [(e["id"],e["at"],e["ready"]) for e in tape["events"]] == [
        (f"E{i+1}", event[1], value) for i,(event,value) in enumerate(zip(TAPE,[0,0,0,0,1,1,1,0]))]
    assert len(TAPE) == tape["expected"]["unique_events"] == 8
