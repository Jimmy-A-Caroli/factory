from pathlib import Path
import subprocess

import pytest

from m2_support import Blocked, connect, db, key, local, roots
from m1_support import case

DAY = 86400


def seeded(db, roots):
    pid = key()
    db.register(pid, local(roots), consent="create")
    return pid


@pytest.mark.parametrize("failure", ["missing", "corrupt", "readonly"])
def test_offline(db, roots, failure):
    pid = seeded(db, roots)
    raw = db.db.read_bytes()
    if failure == "missing":
        db.db.unlink()
    elif failure == "corrupt":
        db.db.write_bytes(b"corrupt")
    else:
        db.db.chmod(0o400)
    attempted = []
    with pytest.raises(Blocked):
        db.deliver(pid, attempted.append)
    assert attempted == []
    with pytest.raises(Blocked):
        connect(roots, {}).defer_archive(pid, key(), 5)
    op = key()
    assert db.defer_archive(pid, op, 5) == "queued"
    assert db.defer_archive(pid, op, 5) == "queued"
    with pytest.raises(Blocked):
        db.defer_archive(pid, op, 6)
    db.db.touch(mode=0o600, exist_ok=True)
    db.db.chmod(0o600)
    db.db.write_bytes(raw)
    db.pause()
    assert db.reconcile() == 1
    assert db.reconcile() == 0
    db.activate()
    assert db.due(35 * DAY) == [pid]


def test_both_fail_closed(db, roots):
    pid = seeded(db, roots)
    db.db.unlink()
    db.queue.chmod(0o755)
    with pytest.raises(Blocked):
        db.defer_archive(pid, key(), 0)
    assert not db.db.exists() and not list((roots / "factory").iterdir())


def test_restore_delete_retention(db, roots):
    pid = seeded(db, roots)
    other = key()
    db.register(other, local(roots, "second"), consent="create")
    db.advance(case(project_id=pid), "one", 0)
    for day in range(9):
        db.snapshot(day * DAY)
    assert len(list(db.backups.glob("*.db"))) == 7
    db.archive(other, 9 * DAY)
    assert db.due(38 * DAY) == []
    assert db.due(39 * DAY) == [other]
    db.purge(other, confirmation=other)
    db.pause()
    db.db.write_bytes(b"broken")
    with pytest.raises(Blocked):
        db.lookup(pid)
    db.restore(8 * DAY)
    db.reconcile()
    db.activate()
    assert db.resume(case(project_id=pid))["version"] == 1
    with pytest.raises(Blocked):
        db.lookup(other)
    with pytest.raises(Blocked):
        db.register(other, local(roots, "second"), consent="create")


def test_damaged_and_expired_backup(db, roots):
    pid = seeded(db, roots)
    copy = db.snapshot(0)
    db.pause()
    with pytest.raises(Blocked):
        db.restore(8 * DAY)
    copy.write_bytes(b"broken")
    with pytest.raises(Blocked):
        db.restore(0)
    with pytest.raises(Blocked):
        db.activate()
    assert db.db.stat().st_size > 100


def test_quarantine(db, roots):
    pid = seeded(db, roots)
    db.snapshot(0)
    db.defer_archive(key(), key(), 10)
    db.pause()
    db.restore(0)
    with pytest.raises(Blocked):
        db.activate()
    assert db.reconcile() == 0 and db.quarantined() == 1
    with pytest.raises(Blocked):
        db.activate()


def test_canary(db, roots, capsys):
    from scripts.registry import scan, status_message
    marker = key()
    pid = seeded(db, roots)
    db.advance(case(project_id=pid, objective=marker), "one", 0)
    db.snapshot(1)
    with pytest.raises(Blocked) as exc:
        db.register(key(), local(roots, "second") | {"secret": marker}, consent="create")
    root = roots / "factory"

    def git(*args):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)

    git("init", "-q")
    safe = root / "example"
    safe.write_text("synthetic")
    git("add", "example")
    git("-c", "user.name=Demo", "-c", "user.email=demo@example.invalid", "commit", "-qm", "base")
    out = capsys.readouterr()
    surfaces = [str(exc.value), out.out, out.err, status_message("passed"), "Review", "Ref. #4"]
    scan(root, marker, surfaces)
    safe.write_text(marker)
    for action in [(), ("add", "example"), ("-c", "user.name=Demo", "-c",
                   "user.email=demo@example.invalid", "commit", "-qm", "fixture")]:
        if action:
            git(*action)
        with pytest.raises(Blocked, match="leak"):
            scan(root, marker, surfaces)
    safe.write_text("clean")
    git("add", "example")
    git("-c", "user.name=Demo", "-c", "user.email=demo@example.invalid", "commit", "-qm", "clean")
    (root / "untracked").write_text(marker)
    with pytest.raises(Blocked):
        scan(root, marker, surfaces)
    for where in range(len(surfaces)):
        with pytest.raises(Blocked):
            scan(Path.cwd(), marker, surfaces[:where] + [marker] + surfaces[where+1:])
    scan(Path.cwd(), marker, surfaces)

def test_owner_restart_and_replay_applied(db, roots):
    pid = seeded(db, roots)
    db.snapshot(0)
    db.db.unlink()
    from scripts.registry import Registry
    owner = Registry(roots/"store", roots/"outbox", roots/"backups", [], grants=None, recovery=True)
    owner.defer_archive(pid, key(), 1)
    owner.pause()
    owner = Registry(roots/"store", roots/"outbox", roots/"backups", [], grants=None, recovery=True)
    owner.restore(1)
    assert owner.reconcile() == 1
    owner.activate()
    owner.pause()
    owner.restore(2)
    assert owner.reconcile() == 1
    assert owner.reconcile() == 0
    owner.activate()
    assert owner.due(31 * DAY) == [pid]


def test_erasure_interruption(db, roots, monkeypatch):
    pid = seeded(db, roots)
    def crash():
        raise InterruptedError
    monkeypatch.setattr(db, "reconcile", crash)
    with pytest.raises(InterruptedError):
        db.purge(pid, confirmation=pid)
    with pytest.raises(Blocked):
        connect(roots).lookup(pid)


def test_unapproved_values_never_persist(db, roots):
    pid = seeded(db, roots)
    for extra in ({"choices": {"password": key()}}, {"credential": key()}):
        with pytest.raises(Blocked):
            db.advance(case(project_id=pid) | extra, key(), 0)

def test_binary_history(roots):
    from scripts.registry import scan
    root, marker = roots / "factory", key()
    for data in [b"\x00" + marker.encode(), b"safe"]:
        (root / "image").write_bytes(data)
        for args in [["init", "-q"], ["add", "image"], ["-c", "user.name=Demo",
                      "-c", "user.email=test@example.invalid", "commit", "-qm", "test"]]:
            subprocess.run(["git", *args], cwd=root, capture_output=True, check=True)
    with pytest.raises(Blocked, match="leak"):
        scan(root, marker, [])

def test_secret_handles_and_guarded_status(db, roots):
    from scripts.registry import status_message
    pid = key()
    safe = local(roots) | {"secret_ref": "ref/" + key()}
    db.register(pid, safe, consent="create")
    assert db.lookup(pid)["secret_ref"] == safe["secret_ref"]
    with pytest.raises(Blocked):
        db.register(key(), local(roots, "second") | {"secret_ref": "literal"}, consent="create")
    assert status_message("blocked") == "Registry check blocked"
    with pytest.raises(Blocked):
        status_message(key())


def test_no_cross_project_grant_for_maintenance(db, roots):
    reader = connect(roots, {})
    with pytest.raises(Blocked):
        reader.snapshot(0)
    with pytest.raises(Blocked):
        reader.pause()
    with pytest.raises(Blocked):
        reader.due(0)
    with pytest.raises(Blocked):
        reader.purge("abc", confirmation="abc")
