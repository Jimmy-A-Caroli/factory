import json

import pytest

from m1_support import approval, case, run, stages


def test_resume_twice_and_no_duplicate_effects():
    req = case("idea")
    req["decisions"] = [approval(req, "creation")]
    continuous = run(req)
    first = run(req | {"pause_after": "provision"})
    cp = json.loads(json.dumps(first["checkpoint"]))
    assert cp["pending"] == "plan" and cp["counts"]["foreman"] == 3
    second = run(req | {"checkpoint": cp, "pause_after": "plan"})
    assert second["attempts"] == ["write_plan"]
    last = run(req | {"checkpoint": second["checkpoint"]})
    assert last["attempts"] == ["simulate_board"]
    for field in ("runs", "counts", "after", "outcome"):
        assert last[field] == continuous[field]
    assert last["runs"][3]["parent_run"] == cp["run_id"]


@pytest.mark.parametrize("field", ["revision", "request_id", "project_id", "objective"])
def test_stale_resume(field):
    req = case()
    cp = run(req)["checkpoint"]
    run(req | {"checkpoint": cp, field: "another"}, field)


@pytest.mark.parametrize("field", ["counts", "effects", "pending", "runs", "evidence", "decisions"])
def test_missing_checkpoint(field):
    req = case()
    cp = run(req)["checkpoint"]
    del cp[field]
    run(req | {"checkpoint": cp}, field)


def test_preserve_permissions_and_minimum_context():
    req = case(visual=True, source_text="PRIVATE")
    req["decisions"] = [approval(req, "development")]
    cp = run(req)["checkpoint"]
    req.update(checkpoint=cp, mockup="demo")
    req["decisions"] = [approval(req, "visual") | {"mockup": "demo"}]
    result = run(req)
    assert stages(result).count("design") == 1
    assert "PRIVATE" not in json.dumps(result["runs"][-1])
    assert "implement" in stages(result)
    cp["counts"]["foreman"] = 0
    run(req, "counts")


def test_budget_exact_and_one_more():
    req = case("idea")
    req["decisions"] = [approval(req, "creation", "revise")]
    for n in range(2, 13):
        r = run(req)
        assert r["counts"]["foreman"] == n
        req["checkpoint"] = r["checkpoint"]
    r = run(req)
    assert r["outcome"] == "blocked" and r["cause"] == "limit foreman"
    assert len(r["runs"]) == 12 and r["responsible"] == "foreman"


def test_recover_and_preserve_decisions():
    req = case()
    req["decisions"] = [approval(req, "development")]
    r = run(req | {"unavailable": "implement"})
    assert r["responsible"] == "task-worker" and r["pending"] == "implement"
    assert r["outcome"] == "blocked" and not r["attempts"]
    resumed = run(case(checkpoint=r["checkpoint"]))
    assert stages(resumed).count("implement") == 1


def test_second_request():
    run(case(active_request="other"), "active_request")


def test_checkpoint_cannot_reset_corrections():
    req = case()
    cp = run(req)["checkpoint"]
    cp["corrections"] = -1
    run(req | {"checkpoint": cp}, "corrections")


def test_confirmed_choice():
    req = case("idea", choices={"format": "CSV"}, required_choices=["format", "separator"])
    cp = run(req)["checkpoint"]
    assert cp["pending"] == "separator"
    result = run(req | {"choices": {"separator": ","}, "checkpoint": cp})
    assert result["pending"] == "creation" and result["attempts"] == []
    assert result["checkpoint"]["choices"] == {"format": "CSV", "separator": ","}
