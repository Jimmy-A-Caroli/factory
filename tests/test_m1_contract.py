"""Synthetic handoffs. The CLI and the repository validator share one contract."""
import subprocess
from pathlib import Path

import pytest
import yaml

from conftest import change, rejected

FILE = "workflow/execution.yaml"


def examples():
    return yaml.safe_load(Path(FILE).read_text())["examples"]


def test_examples(checkout):
    assert {r["role"] for r in examples()} == {"foreman", "researcher", "task-worker", "reviewer"}
    subprocess.run(["ruby", "scripts/validate.rb"], cwd=checkout, check=True)


@pytest.mark.parametrize("field,value", [
    ("project_id", "other"), ("request_id", "R2"), ("parent_run", "missing"),
    ("parent_run", "r2"), ("parent_run", None), ("run_id", "r1"),
    ("role", "foreman"), ("stage", "implement"), ("input", {}),
    ("objective", ""), ("revision", "other"), ("references", "file"),
    ("permissions", ["read", "write"]), ("max_cost", 0), ("unit", "USD"),
])
def test_bad_handoff(checkout, field, value):
    change(checkout, FILE, lambda d: d["examples"][1].update({field: value}))
    rejected(checkout, FILE, field)


def test_missing_field(checkout):
    change(checkout, FILE, lambda d: d["examples"][0].pop("parent_run"))
    rejected(checkout, FILE, "parent_run")


@pytest.mark.parametrize("field,value", [("reviewer", 0), ("foreman", "12"), ("researcher", 20)])
def test_bad_budget(checkout, field, value):
    change(checkout, FILE, lambda d: d["limits"].update({field: value}))
    rejected(checkout, FILE, field)


def test_foreman_cannot_write_from_intake(checkout):
    change(checkout, FILE, lambda d: d["permissions"]["intake"].append("simulate_create"))
    rejected(checkout, FILE, "intake permissions")
