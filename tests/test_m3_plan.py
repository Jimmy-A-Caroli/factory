"""Check proposal quality in memory, without creating, adopting or publishing a product."""
from pathlib import Path

import pytest
import yaml

from scripts.plan_review import ReviewFailure, assess, fingerprint, load_plan, validate


FILES = yaml.safe_load(Path("workflow/bootstrap.yaml").read_text())["plan"]["files"]


def fixture():
    profile, brief, arch, board = [
        yaml.safe_load(Path("templates/project", name).read_text()) for name in FILES
    ]
    profile.update(id="synthetic", destination="local")
    profile["blueprint"].update(
        rationale="A static fixture allows repeatable answers.",
        research_questions=["What units can be compared?"],
        architecture_checks=["Reject incompatible units before comparison"],
        verification_checks=["Check visible order against the fixed reference"],
    )
    brief.update(audience="Example user", problem="Compare fixtures", first_scenario="Order the rows",
                 success_criteria=["Three fixed rows yield exactly two eligible rows."])
    arch.update(components=[dict(name="A", responsibility="Filter"), dict(name="B", responsibility="Order")],
                interfaces=[dict(source="A", target="B", contract="Validated rows or a reason")],
                data_flow=["A sends classified rows to B."],
                decisions=[dict(choice="No network", reason="No spend", alternative="Remote API",
                                tradeoff="No live refresh")],
                assumptions=["Synthetic facts only"], costs=["Zero external spend"],
                risks=["Missing quantity blocks ranking"],
                test_strategy=["Offline rehearsal using two eligible rows and one exclusion."])
    board.update(milestones=[dict(id="M1", title="Plan", exit_criteria=["Two examples pass."], url=None)],
                 issues=[dict(id="T1", milestone="M1", title="Describe the scenario",
                              acceptance=["Given two offers, when compared, then exactly one ranks first."],
                              depends_on=[], visual=False, status="Ready", url=None)])
    return dict(zip(FILES, (profile, brief, arch, board)))


def test_profile_and_private_delivery_are_distinct():
    docs = fixture()
    assert assess(docs).first == "T1"
    assert assess(docs).digest == fingerprint(docs)
    docs[FILES[0]]["destination"] = "github-private"
    assert assess(docs).first == "T1"
    with pytest.raises(ReviewFailure, match="live"):
        validate(docs, delivered=True)


@pytest.mark.parametrize("problem", ["cycle", "self", "missing", "duplicate", "empty",
                                      "subjective", "stage", "gate", "override", "rationale"])
def test_negative_plans(problem):
    documents = fixture()
    profile = documents[FILES[0]]["blueprint"]
    board = documents[FILES[-1]]
    issue = board["issues"][0]
    if problem == "cycle":
        issue["depends_on"] = ["T2"]
        board["issues"].append(issue | dict(id="T2", depends_on=["T1"]))
    elif problem == "self":
        issue["depends_on"] = ["T1"]
    elif problem == "missing":
        issue["depends_on"] = ["T2"]
    elif problem == "duplicate":
        board["issues"].append(issue.copy())
    elif problem == "empty":
        board["milestones"].append(dict(id="M2", title="Empty", exit_criteria=["One test."]))
    elif problem == "subjective":
        issue["acceptance"] = ["Feels good"]
    elif problem == "stage":
        issue["status"] = "Shipping"
    elif problem == "gate":
        profile["required_gates"].pop()
    elif problem == "override":
        profile["transitions"] = {}
    elif problem == "rationale":
        profile["rationale"] = " "
    with pytest.raises(ReviewFailure):
        assess(documents)


def test_structure_is_insufficient():
    docs = fixture()
    arch = docs[FILES[2]]
    old = assess(docs)
    del arch["decisions"][0]["tradeoff"]
    validate(docs)
    with pytest.raises(ReviewFailure, match="tradeoff"):
        assess(docs)
    arch["decisions"][0]["tradeoff"] = "No real-time data"
    assert assess(docs).digest != old.digest


def test_status_and_order():
    docs = fixture()
    tasks = docs[FILES[-1]]["issues"]
    tasks.append(tasks[0] | dict(id="T2", depends_on=["T1"], status="Backlog"))
    tasks.reverse()
    assert assess(docs).first == "T1"
    tasks[1]["status"] = "Done"
    assert assess(docs).first == "T2"
    tasks[0]["status"] = "Blocked"
    with pytest.raises(ReviewFailure):
        assess(docs)


def test_preserve_conflict_and_reject_links(tmp_path):
    root = tmp_path / "input"
    root.mkdir()
    for name, content in fixture().items():
        (root / name).write_text(yaml.safe_dump(content))
    original = load_plan(root)
    assert original == fixture()
    conflict = root / FILES[0]
    conflict.write_text("version: 1\nversion: 2\n")
    with pytest.raises(ReviewFailure):
        load_plan(root)
    assert conflict.read_text() == "version: 1\nversion: 2\n"
    conflict.unlink()
    conflict.symlink_to(root / FILES[1])
    with pytest.raises(ReviewFailure):
        load_plan(root)
