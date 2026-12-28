"""Owner-private, synthetic intent records. No destination is created."""
import json
import subprocess
import sys
import pytest

from m2_support import Blocked, db, roots, key
from scripts.intents import IntentLog


def make(db, roots, **kwargs):
    return IntentLog(db, roots / "ledger", **kwargs)


def test_claim_before_dispatch_and_reconcile_after_lost_reply(db, roots):
    log = make(db, roots, initialize=True)
    identity = (key(), key(), key())
    digest = "f" * 64
    action = "initial"
    assert log.inspect(identity, action, digest) == ("missing", 0, None)
    assert log.advance(identity, action, digest, 0, "intent") == 1
    assert log.advance(identity, action, digest, 1, "dispatched") == 2

    program = """import json, sys
from pathlib import Path
from scripts.registry import Registry
from scripts.intents import IntentLog
base, ids, op, digest = json.load(sys.stdin)
root = Path(base)
db = Registry(root/'store',root/'outbox',root/'backups',[],grants=None)
print(json.dumps(IntentLog(db,root/'ledger').inspect(tuple(ids),op,digest)))"""
    result = subprocess.run([sys.executable, "-c", program],
                            input=json.dumps([str(roots), identity, action, digest]),
                            capture_output=True, check=True, text=True)
    assert json.loads(result.stdout) == ["dispatched", 2, None]
    with pytest.raises(Blocked):
        log.advance(identity, action, digest, 2, "dispatched")
    assert log.advance(identity, action, digest, 2, "confirmed", evidence="e" * 64) == 3
    assert log.inspect(identity, action, digest) == ("confirmed", 3, "e" * 64)
    with pytest.raises(Blocked):
        log.advance(identity, action, digest, 3, "intent")
    with pytest.raises(Blocked):
        log.inspect(identity, action, "d" * 64)
    # A new run ID cannot reset the project/request effect ledger.
    assert log.inspect(identity[:2] + (key(),), action, digest)[0] == "confirmed"


def test_replay_needs_proven_absence_and_same_revision(db, roots):
    log = make(db, roots, initialize=True)
    call = ((key(), key(), key()), "create", "f" * 64)
    log.advance(*call, 0, "intent")
    log.advance(*call, 1, "dispatched")
    with pytest.raises(Blocked):
        log.advance(*call, 2, "absent")
    log.advance(*call, 2, "absent", evidence="a" * 64)
    with pytest.raises(Blocked):
        log.advance(*call, 1, "dispatched")
    log.advance(*call, 3, "dispatched")
    with pytest.raises(Blocked):
        log.advance(*call, 4, "confirmed", evidence="private content")
    assert log.inspect(*call) == ("dispatched", 4, None)


def test_outage_and_privacy(db, roots):
    log = make(db, roots, initialize=True)
    k = (key(), key(), key())
    with pytest.raises(Blocked):
        log.advance(k, key(), "credential", 0, "intent")
    with pytest.raises(Blocked):
        IntentLog(db, db.store, initialize=True)
    db.pause()
    with pytest.raises(Blocked):
        log.advance(k, "one", "a" * 64, 0, "intent")
    assert not list((roots / "factory").iterdir())


def test_refuse_tampered_checkpoint(db, roots):
    import sqlite3
    from contextlib import closing
    log = make(db, roots, initialize=True)
    identity = (key(), key(), key())
    fields = (identity, "operation", "a" * 64)
    log.advance(*fields, 0, "intent")
    log.advance(*fields, 1, "dispatched")
    with closing(sqlite3.connect(log.db)) as conn:
        conn.execute("UPDATE effects SET state='intent'")
        conn.commit()
    with pytest.raises(Blocked):
        log.advance(*fields, 2, "dispatched")
