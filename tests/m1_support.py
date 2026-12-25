"""Offline driver. Never give the simulator a repository or network credential."""
import json
import subprocess
from pathlib import Path

import yaml


def case(intent="change", **fields):
    return dict(yaml.safe_load(Path("workflow/scenario.yaml").read_text()), intent=intent, **fields)


def approval(req, gate, result="approved"):
    return {k: req[k] for k in ("project_id", "request_id", "objective", "revision")} | dict(
        actor="owner", scope=gate, decision=result, evidence="synthetic/chat/1",
        timestamp="2026-12-25T00:00:00Z", id="a-" + gate, reason="demo")


def run(req, error=None):
    cmd = subprocess.run(["ruby", "scripts/scenario.rb"], input=json.dumps(req),
                         capture_output=True, text=True)
    if error:
        assert cmd.returncode != 0 and error in cmd.stderr, cmd.stderr
        return
    assert cmd.returncode == 0, cmd.stderr
    return json.loads(cmd.stdout)


def stages(result):
    return [r["stage"] for r in result["runs"]]
