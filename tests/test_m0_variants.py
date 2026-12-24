"""Check a complete synthetic product using the public project CLI."""
import subprocess

import pytest
import yaml

from conftest import change, rejected

GATES = ("creation", "development", "visual", "planning", "baseline", "verification")
PROFILE = ".factory/project.yaml"


@pytest.fixture
def product(tmp_path):
    root = tmp_path / "product"
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["ruby", "scripts/project.rb", "init", str(root)], check=True)
    records = {
        PROFILE: dict(id="sample", destination="local",
                      blueprint=dict(rationale="Test", research_questions=[],
                                     architecture_checks=["Offline"], verification_checks=["Smoke"])),
        ".factory/brief.yaml": dict(audience="QA", problem="Test", first_scenario="CLI",
                                    success_criteria=["Valid"]),
        ".factory/architecture.yaml": dict(components=[dict(name="CLI", responsibility="Check")],
            decisions=[dict(choice="Offline", reason="Repeatable")], data_flow=["input to output"],
            review_evidence=["review"]),
        ".factory/backlog.yaml": dict(milestones=[dict(id="M1", title="Pilot", exit_criteria=["OK"])],
            issues=[dict(id="I1", title="Test", milestone="M1", status="Backlog",
                         visual=False, depends_on=[], acceptance=["OK"])])
    }
    for file, values in records.items():
        change(root, file, lambda d: d.update(values))
    return root


def check(product, action="check"):
    return subprocess.run(["ruby", "scripts/project.rb", action, str(product)],
                          capture_output=True, text=True)


def test_extra_product_check(product):
    change(product, PROFILE, lambda d: d["blueprint"]["verification_checks"].append("Offline"))
    assert check(product).returncode == check(product, "delivery").returncode == 0


@pytest.mark.parametrize("gate", GATES)
def test_product_cannot_drop_gate(product, gate):
    remaining = [g for g in GATES if g != gate]
    change(product, PROFILE, lambda d: d["blueprint"].update(required_gates=remaining))
    result = check(product)
    assert result.returncode and "project.yaml" in result.stderr and gate in result.stderr


@pytest.mark.parametrize("gate", GATES)
def test_product_cannot_override_routing(product, gate):
    change(product, PROFILE, lambda d: d["blueprint"].update(stages={gate: {"to": "end"}}))
    result = check(product, "delivery")
    assert result.returncode and "project.yaml" in result.stderr and "stages" in result.stderr


@pytest.mark.parametrize("gate", GATES)
def test_removing_gate_from_both_files_is_invalid(checkout, gate):
    def remove(doc):
        doc["gates"] = [g for g in doc["gates"] if g["id"] != gate]

    def remove_prompt(doc):
        for stage in doc["blueprint"]["stages"].values():
            stage.get("gates", {}).pop(gate, None)

    change(checkout, "workflow/gates.yaml", remove)
    change(checkout, "factory.yaml", remove_prompt)
    rejected(checkout, "workflow/gates.yaml", gate)


def test_legacy_profile_inherits_all_gates(product):
    assert check(product).returncode == 0
    change(product, PROFILE, lambda d: d["blueprint"].update(required_gates=list(GATES)))
    assert check(product).returncode == 0


@pytest.mark.parametrize("override", [dict(version=99), dict(gates=[]), dict(blueprint=None)])
def test_bad_profile(product, override):
    change(product, PROFILE, lambda d: d.update(override))
    result = check(product)
    assert result.returncode and "project.yaml" in result.stderr


def test_duplicate_override(product):
    with (product / PROFILE).open("a") as profile:
        profile.write("version: 1\n")
    result = check(product)
    assert result.returncode and "version" in result.stderr
