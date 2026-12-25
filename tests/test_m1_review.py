from copy import deepcopy

import pytest
import yaml
from pathlib import Path

from m1_support import case, run, stages


def scenario():
    return yaml.safe_load(Path("workflow/review-example.yaml").read_text())


def test_corrected():
    r = run(scenario())
    assert stages(r)[-7:] == ["implement", "baseline", "verify"] * 2 + ["handoff"]
    assert r["outcome"] == "passed" and r["corrections"] == 1
    assert [x["verification"] for x in r["reviews"]] == ["failed", "passed"]
    assert r["reviews"][0]["finding"]["reference"] == "filter:3"


@pytest.mark.parametrize("field", ["reference", "impact", "steps", "expected", "observed", "fix"])
def test_incomplete_finding(field):
    req = scenario()
    del req["reviews"][0]["finding"][field]
    run(req, field)


@pytest.mark.parametrize("field", ["base", "candidate", "criteria", "artifacts", "review_type"])
def test_incomplete_review(field):
    req = scenario()
    del req["reviews"][0][field]
    run(req, field)


def test_missing_test_fails():
    req = scenario()
    req["reviews"] = [req["reviews"][1]]
    del req["reviews"][0]["tests"]
    r = run(req)
    assert r["outcome"] == "failed" and r["pending"] == "implement"
    assert r["cause"] == "missing tests" and "verify" not in stages(r)


def test_missing_proof_cannot_pass():
    req = scenario()
    del req["reviews"][1]["evidence"]
    assert run(req)["outcome"] == "failed"


def test_external_block():
    req = scenario()
    req["reviews"][0]["unavailable"] = "test runner"
    r = run(req)
    assert r["outcome"] == "blocked" and r["cause"] == "test runner"
    assert stages(r)[-1] == "handoff" and r["pending"] == "baseline"
    assert not r["deliverable"] and r["responsible"] == "reviewer"


def test_independence():
    req = scenario()
    item = req["reviews"][1]
    item["review_type"] = "independent"
    run(req, "independent")
    item["attestation"] = {"reviewer": "separate", "candidate": "other", "proof": "demo"}
    run(req, "independent")
    item["attestation"]["candidate"] = item["candidate"]
    assert run(req)["outcome"] == "passed"


def test_regression_required():
    req = scenario()
    req["reviews"][1]["tests"] = req["reviews"][0]["tests"]
    assert run(req)["outcome"] == "failed"


def test_budget():
    req = scenario()
    extra = deepcopy(req["reviews"][0])
    extra.update(candidate="v1b", tests=["other-regression"])
    req["reviews"].insert(1, extra)
    r = run(req)
    assert r["counts"]["reviewer"] == 6 and r["counts"]["task-worker"] == 3
    assert r["outcome"] == "passed"
    req["reviews"][2]["finding"] = extra["finding"]
    r = run(req)
    assert r["outcome"] == "blocked" and r["cause"] == "correction limit"
    assert r["attempts"] == ["write_task"] * 3 and not r["deliverable"]


def test_recover_baseline_after_handoff():
    req = scenario()
    req["reviews"][0]["unavailable"] = "runner"
    cp = run(req)["checkpoint"]
    result = run(scenario() | {"checkpoint": cp})
    assert result["outcome"] == "passed"
    assert result["counts"]["reviewer"] == 5
    assert result["attempts"] == ["write_task"]  # only the correction
    assert result["runs"][len(cp["runs"])]["parent_run"] == cp["run_id"]


def test_reject_replaced_criteria():
    req = scenario()
    req["reviews"][1]["criteria"] = "simpler"
    run(req, "criteria")
