import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from m1_support import approval, case, run
from m2_support import Blocked, connect, db, key, local, roots


def setup(db, roots):
    req = case("idea", project_id=key())
    req["decisions"] = [approval(req, "creation")]
    db.register(req["project_id"], local(roots), consent="create")
    return req


def test_fresh_process_and_scoped_ids(db, roots):
    req = setup(db, roots)
    other = req | dict(project_id=key(), objective="other")
    other["decisions"] = [approval(other, "creation")]
    db.register(other["project_id"], local(roots, "second"), consent="create")
    for item in (req, other):
        assert db.advance(item, "event", 0, pause="provision") == 1
    assert db.resume(other)["objective"] == "other"
    child = """import json, sys
from pathlib import Path
from scripts.registry import Registry
root = Path(sys.argv[1])
req = json.load(sys.stdin)
db = Registry(root/'store',root/'outbox',root/'backups',[root/'factory'],grants=None)
print(json.dumps(db.resume(req)))"""
    result = subprocess.run([sys.executable, "-c", child, str(roots)], input=json.dumps(req),
                            capture_output=True, text=True, check=True)
    state = json.loads(result.stdout)
    assert state["phase"] == "provision" and state["pending"] == "plan"
    assert state["run_id"] == "r3" and state["target"] == str(roots / "first")
    resumed = run(req | dict(checkpoint=state["checkpoint"]))
    assert resumed["attempts"] == ["write_plan", "simulate_board"]
    assert resumed["runs"] == run(req)["runs"]
    assert db.advance(req, "next", 1, pause="plan") == 2
    assert db.resume(req)["counts"] == run(req | dict(pause_after="plan"))["counts"]


def test_stale_and_replayed_effect(db, roots):
    req = setup(db, roots)
    for point in ["after_effect", "before_commit", "after_commit"]:
        with pytest.raises(InterruptedError):
            db.advance(req, "one", 0, pause="provision", interrupt=point)
        if point != "after_commit":
            with pytest.raises(Blocked):
                db.resume(req)
    assert connect(roots).advance(req, "one", 0, pause="provision") == 1
    assert len(db.resume(req)["effects"]) == 1
    with pytest.raises(Blocked):
        db.advance(req, "one", 0, pause="plan")
    with pytest.raises(Blocked):
        db.advance(req, "other", 0, pause="plan")


@pytest.mark.parametrize("field", ["revision", "project_id", "objective", "decisions", "intent"])
def test_changed_authority(db, roots, field):
    req = setup(db, roots)
    db.advance(req, "first", 0, pause="provision")
    changed = req | {field: "different"}
    if field == "decisions":
        changed[field] = [req[field][0] | {"scope": "development"}]
    with pytest.raises(Blocked):
        db.resume(changed)


def test_tampered_parent(db, roots):
    req = setup(db, roots)
    db.advance(req, "first", 0, pause="provision")
    from scripts.registry import digest, encode
    with db.transaction(True) as conn:
        payload = json.loads(conn.execute("SELECT payload FROM heads").fetchone()[0])
        payload["checkpoint"]["runs"][1]["parent_run"] = "alien"
        conn.execute("UPDATE heads SET payload=?,checksum=?", (encode(payload), digest(payload)))
    with pytest.raises(Blocked):
        db.resume(req)


def test_race(db, roots):
    req = setup(db, roots)
    sync = Barrier(2)

    def advance(i):
        sync.wait(timeout=10)
        try:
            return db.advance(req, str(i), 0, pause="provision")
        except Blocked as error:
            return str(error)

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(advance, range(2)), key=str) == [1, "stale"]
    with db.transaction() as con:
        assert con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 1
