"""Exercise the pull request policy with synthetic event and Actions data."""
import json
from pathlib import Path
import subprocess

import pytest
import yaml


def read(name):
    return yaml.safe_load(Path(name).read_text())


def check(tmp_path, source, target, *, body="Ref. #14", runs=None, fork=False,
          base_sha=None, head_sha="a" * 40):
    repo = {"full_name": "example/factory"}
    event = {"pull_request": {
        "base": {"ref": target, "repo": repo, "sha": base_sha},
        "head": {"ref": source, "sha": head_sha,
                 "repo": {"full_name": "outside/factory"} if fork else repo},
        "title": "Change", "body": body}}
    payload = tmp_path / "event.json"
    payload.write_text(json.dumps(event))
    results = tmp_path / "runs.json"
    if runs is not None:
        results.write_text(json.dumps({"workflow_runs": runs}))
    script = Path("scripts/check-branch.rb").resolve()
    return subprocess.run(["ruby", str(script), str(payload), str(results)],
                          cwd=tmp_path, capture_output=True, text=True)


@pytest.mark.parametrize("source,target,body,allowed", [
    ("branch-policy-14", "dev", "Ref. #14", True),
    ("export-csv-42", "dev", "#42 and #45", True),
    ("BUGFIX", "dev", "", False),
    ("bugfix", "dev", "#14", False),
    ("export-csv-42", "dev", "#420", False),
    ("export-csv-0", "dev", "#0", False),
    ("feature/export-csv-42", "dev", "#42", False),
    ("branch-policy-14", "main", "#14", False),
    ("BUGFIX", "main", "#1", False),
    ("main", "dev", "#1", False),
    ("branch-policy-14", "BUGFIX", "#14", False),
])
def test_pull_request_route(tmp_path, source, target, body, allowed):
    result = check(tmp_path, source, target, body=body)
    assert (result.returncode == 0) == allowed, result.stderr
    if not allowed:
        assert "Branch" in result.stderr


def run(**overrides):
    return dict({"head_branch": "dev", "head_sha": "a" * 40, "event": "push",
                 "status": "completed", "conclusion": "success", "run_number": 10}, **overrides)


def test_release_requires_exact_green_dev(tmp_path):
    result = check(tmp_path, "dev", "main", runs=[run()])
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("runs", [None, [], [run(head_sha="b" * 40)], [run(head_branch="other")],
                                  [run(event="pull_request")], [run(status="in_progress")],
                                  [run(), run(run_number=11, conclusion="failure")]])
def test_release_blocks_stale_or_failed_evidence(tmp_path, runs):
    result = check(tmp_path, "dev", "main", runs=runs)
    assert result.returncode != 0 and "dev" in result.stderr


def test_fork_cannot_impersonate_dev(tmp_path):
    assert check(tmp_path, "dev", "main", runs=[run()], fork=True).returncode != 0


def test_bugfix_must_include_latest_dev(tmp_path):
    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
            cwd=tmp_path, text=True).strip()

    git("init", "-q", "-b", "dev")
    git("commit", "-qm", "SETUP: base", "--allow-empty")
    git("branch", "BUGFIX")
    git("commit", "-qm", "UPDATE: development", "--allow-empty")
    dev = git("rev-parse", "HEAD")
    git("switch", "-q", "BUGFIX")
    git("commit", "-qm", "BUGFIX #14: correction", "--allow-empty")
    stale = check(tmp_path, "BUGFIX", "dev", base_sha=dev, head_sha=git("rev-parse", "HEAD"))
    assert stale.returncode != 0 and "dev" in stale.stderr
    git("merge", "-q", "--no-edit", "dev")
    result = check(tmp_path, "BUGFIX", "dev", base_sha=dev, head_sha=git("rev-parse", "HEAD"))
    assert result.returncode == 0, result.stderr


def test_branching_and_operating_guide():
    ci = read(".github/workflows/baseline.yml")
    assert set(ci["on"]["push"]["branches"]) >= {"dev", "main"}
    assert "scripts/check-branch.rb" in json.dumps(ci["jobs"])
    policy = read("workflow/branching.yaml")
    assert policy["permanent"] == ["main", "dev", "BUGFIX"]
    assert policy["feature"]["delete_after_merge"] is True
    assert policy["bugfix"]["delete_after_merge"] is False
    for name in ("AGENT.md", "AGENTS.md"):
        assert "(OPERATIONS.md)" in Path(name).read_text()
    assert Path("OPERATIONS.md").is_file()
