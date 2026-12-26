from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from m2_support import Blocked, connect, db, key, local, roots


def remote(base):
    return local(base) | dict(name="books", mode="github", repo=42, visibility="private",
                              origin="git@github.com:demo/books.git", owner="demo")


def test_repeated_registration(db, roots):
    pid = key()
    sync = Barrier(2)

    def enroll(_):
        actor = connect(roots)
        sync.wait(timeout=10)
        return actor.register(pid, local(roots), consent="create")

    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(enroll, range(2))) == [pid, pid]
    with db.transaction() as con:
        assert con.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 1
    with pytest.raises(Blocked):
        db.register(key(), local(roots), consent="adopt")


def test_transfer_and_archive(db, roots):
    pid = key()
    source = remote(roots)
    with pytest.raises(Blocked):
        db.register(pid, source, consent=None)
    db.register(pid, source, consent="adopt")
    old = db.lookup(pid)
    moved = source | dict(path=str(roots / "second"), name="other", owner="new",
                          origin="https://github.com/new/other")
    with pytest.raises(Blocked):
        db.rebind(pid, old, moved, consent="move", verified_owner="new")
    db.rebind(pid, old, moved, consent="transfer", verified_owner="new")
    assert db.lookup(pid) == moved
    db.archive(pid, 12)
    assert db.lookup(pid) == moved
    with pytest.raises(Blocked):
        db.register(pid, moved, consent="adopt")


@pytest.mark.parametrize("change", [dict(repo=18), dict(origin="git@github.com:demo/unrelated"),
                                     dict(visibility="public"), dict(visibility=None),
                                     dict(origin="https://other.invalid/demo/books"), dict(owner="other")])
def test_conflict(db, roots, change):
    pid = key()
    db.register(pid, remote(roots), consent="adopt")
    before = db.lookup(pid)
    with pytest.raises(Blocked):
        db.register(pid, remote(roots) | change, consent="adopt")
    assert before == db.lookup(pid)

def test_move_preserves_pending_request_and_transfer_blocks_prior_approval(db, roots):
    from m1_support import case, approval
    pid = key()
    req = case("idea", project_id=pid)
    req["decisions"] = [approval(req, "creation")]
    db.register(pid, remote(roots), consent="adopt")
    op = key()
    db.advance(req, op, 0, pause="provision")
    prior = db.lookup(pid)
    moved = prior | {"path": str(roots / "second")}
    db.rebind(pid, prior, moved, consent="move")
    assert db.resume(req)["target"] == moved["path"]
    db.snapshot(0)
    changed = moved | {"owner": "new", "origin": "https://github.com/new/books"}
    db.rebind(pid, moved, changed, consent="transfer", verified_owner="new")
    with pytest.raises(Blocked):
        db.resume(req)
    with pytest.raises(Blocked):
        db.advance(req, op, 0, pause="provision")
    db.pause()
    db.restore(1)
    with pytest.raises(Blocked, match="authority"):
        db.reconcile()
    with pytest.raises(Blocked):
        db.activate()
