"""One mutation per checkout. A nonzero exit alone is insufficient."""
import subprocess

import pytest

from conftest import change, rejected

TASKS = "workflow/tasks.yaml"
PLAN = "workflow/milestones.yaml"
GATES = "workflow/gates.yaml"
GRAPH = "factory.yaml"
CATALOG = "templates/catalog.yaml"


@pytest.mark.parametrize("file,ref,mutate", [
    (TASKS, "M999", lambda d: d["tasks"][0].update(milestone="M999")),
    (TASKS, "m0-baseline", lambda d: d["tasks"][1].update(id="m0-baseline")),
    (TASKS, "id", lambda d: d["tasks"][0].update(id=" ")),
    (TASKS, "m0-baseline", lambda d: d["tasks"][0].update(acceptance=[])),
    (TASKS, "fake", lambda d: d["tasks"][0].update(state="fake")),
    (TASKS, "other", lambda d: d["tasks"][0].update(type="other")),
    (TASKS, "lost", lambda d: d["tasks"][0].update(stage="lost")),
    (TASKS, "missing.yaml", lambda d: d["tasks"][0].update(memory_refs=["memory/missing.yaml"])),
    (TASKS, "factory.yaml", lambda d: d["tasks"][0].update(memory_refs=["memory/../factory.yaml"])),
    (GATES, "creation", lambda d: d["gates"][1].update(id="creation")),
    (GATES, "baseline", lambda d: d["gates"][4].update(stage="verify")),
    (PLAN, "M1", lambda d: d["milestones"][1].update(depends_on=["M3"])),
    (PLAN, "M999", lambda d: d["milestones"][1].update(depends_on=["M999"])),
    (PLAN, "M0", lambda d: d["milestones"][0].update(exit_criteria=[" "])),
    (PLAN, "M9.8", lambda d: d["milestones"][0]["submilestones"][0].update(id="M9.8")),
    (PLAN, "M1", lambda d: d["milestones"][1].update(issue=d["milestones"][0]["issue"])),
    (PLAN, "M0", lambda d: d["milestones"][0].update(issue="https://github.com/x/y/issues/2")),
    (CATALOG, "invalid", lambda d: d["profiles"][0]["modules"].append("invalid")),
    (GRAPH, "unknown", lambda d: d["blueprint"]["stages"]["design"].update(worker="unknown")),
    (GRAPH, "nowhere", lambda d: d["blueprint"]["stages"]["plan"].update(to="nowhere")),
    (GRAPH, "orphan", lambda d: d["blueprint"]["stages"].update(
        orphan=dict(worker="foreman", prompt="prova", to="end"))),
    (GRAPH, "handoff", lambda d: d["blueprint"]["stages"]["handoff"].update(to="handoff")),
    (GRAPH, "implement", lambda d: d["blueprint"]["stages"]["implement"].update(to="verify")),
    (GRAPH, "verify", lambda d: d["blueprint"]["stages"]["triage"]["to"].append(
        dict(stage="verify", when="bypass"))),
])
def test_invalid_reference(checkout, file, ref, mutate):
    change(checkout, file, mutate)
    rejected(checkout, file, ref)


def test_duplicate_yaml_key(checkout):
    with (checkout / PLAN).open("a") as out:
        out.write("version: 9\n")
    rejected(checkout, PLAN, "version")


def test_memory_symlink_outside(checkout):
    (checkout / "memory/link.yaml").symlink_to(checkout / GRAPH)
    change(checkout, TASKS, lambda d: d["tasks"][0].update(memory_refs=["memory/link.yaml"]))
    rejected(checkout, TASKS, "link.yaml")


def test_review_loop_with_exit(checkout):
    # The shipped design, preview, baseline and verification stages all allow revision.
    subprocess.run(["ruby", "scripts/validate.rb"], cwd=checkout, check=True)
