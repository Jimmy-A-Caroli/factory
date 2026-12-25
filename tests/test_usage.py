"""Validate published workload arithmetic without any user session data."""
from pathlib import Path
import subprocess
import sys
import json

import pytest
import yaml

SCRIPT = Path("scripts/usage.py")


def run(events, *args):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          input="".join(json.dumps(e) + "\n" for e in events),
                          text=True, capture_output=True)


def event(total, cached, output):
    return {"timestamp": "2026-12-25T19:44:00Z", "type": "event_msg",
            "payload": {"type": "token_count", "info": {
                "last_token_usage": {"input_tokens": total, "cached_input_tokens": cached,
                                     "output_tokens": output, "total_tokens": total + output},
                "total_token_usage": {"input_tokens": total, "cached_input_tokens": cached,
                                      "output_tokens": output, "total_tokens": total + output}}}}


def test_price_once_and_no_content():
    e = event(1000000, 900000, 100000)
    r = run([{"text": "PRIVATE"}, e, e])
    assert r.returncode == 0, r.stderr
    report = json.loads(r.stdout)
    assert "PRIVATE" not in r.stdout and report["events"] == 1
    assert report["standard_credits"] == 129
    assert report["cached_input"] == 900000 and report["fresh_input"] == 100000
    assert report["billed_usd"] is None


@pytest.mark.parametrize("events", [[], [event(1, 2, 1)], [event(10, -1, 2)],
                                    [event(2, 0, 3), event(1, 0, 1)]])
def test_bad_metering(events):
    r = run(events)
    assert r.returncode and not r.stdout


def test_window_and_consistency():
    e = event(110, 30, 5)
    e["payload"]["info"]["total_token_usage"].update(
        input_tokens=210, cached_input_tokens=40, output_tokens=7, total_tokens=217)
    first = event(100, 10, 2)
    first["timestamp"] = "2026-12-25T19:00:00Z"
    result = run([first, e], "--start", "2026-12-25T19:44:00Z")
    assert json.loads(result.stdout)["standard_credits"] == pytest.approx(0.0213)
    assert run([first, e], "--end", first["timestamp"]).returncode
    e["payload"]["info"]["total_token_usage"]["cached_input_tokens"] += 1
    assert run([first, e]).returncode


def test_workload_bounds():
    data = yaml.safe_load(Path("memory/effort/m1.yaml").read_text())["usage_estimate"]
    model = data["forecast"]
    for end, expected in enumerate([48.6, 140.4]):
        volumes = []
        for category in ("input", "output"):
            volumes.append(sum(count * n * data["assumptions_per_call"][role][category][end]
                               for name, count in model["mix"].items()
                               for role, n in data["examples"][name].items() if role != "total"))
        result = json.loads(run([event(volumes[0], 0, volumes[1])]).stdout)
        assert result["standard_credits"] == pytest.approx(expected)
