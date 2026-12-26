"""Private recovery operations. The trusted owner stops other clients before maintenance."""
from contextlib import contextmanager, closing
import hashlib
import os
from pathlib import Path
import sqlite3
import subprocess

DAY = 86400


class Blocked(Exception):
    """Only fixed reason codes cross the adapter boundary."""


def require(condition, reason="invalid"):
    if not condition:
        raise Blocked(reason)


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def scan(root, marker, surfaces):
    """Inspect one disposable Git checkout and prepublication buffers offline."""
    needle = marker.encode()
    require(needle)
    for output in surfaces:
        require(needle not in output.encode(), "leak")

    def git(*args):
        r = subprocess.run(["git", *args], cwd=root, capture_output=True)
        require(r.returncode == 0, "scan")
        require(needle not in r.stdout + r.stderr, "leak")
        return r.stdout

    # Git binary patches are encoded. Inspect the raw snapshots as well.
    blobs = set(git("rev-list", "--objects", "--no-object-names", "--all").splitlines())
    for entry in git("ls-files", "-s", "-z").split(b"\0"):
        if entry:
            header, raw = entry.split(b"\t", 1)
            blobs.add(header.split()[1])
            path = Path(root) / os.fsdecode(raw)
            if path.is_file() and not path.is_symlink():
                require(needle not in path.read_bytes(), "leak")
    if blobs:
        batch = subprocess.run(["git", "cat-file", "--batch"], cwd=root,
                               input=b"\n".join(blobs) + b"\n", capture_output=True)
        require(batch.returncode == 0, "scan")
        offset = 0
        for oid in blobs:
            end = batch.stdout.find(b"\n", offset)
            header = batch.stdout[offset:end]
            require(end >= 0 and header.startswith(oid + b" ") and header.split()[-1].isdigit(), "scan")
            offset += len(header) + 2 + int(header.split()[-1])
        require(offset == len(batch.stdout), "scan")
        require(needle not in batch.stdout, "leak")
    git("diff", "--binary")
    git("diff", "--cached", "--binary")
    git("log", "--all", "--format=%B", "--patch", "--binary")
    for raw in git("ls-files", "-z", "--others", "--exclude-standard").split(b"\0"):
        if raw:
            p = Path(root) / os.fsdecode(raw)
            require(not p.is_symlink() and p.is_file(), "scan")
            require(needle not in p.read_bytes(), "leak")


CONTROL = """
CREATE TABLE pending (op TEXT PRIMARY KEY, project TEXT, stamp INTEGER, status TEXT);
CREATE TABLE authority (project TEXT PRIMARY KEY, epoch INTEGER);
CREATE TABLE erased (project TEXT PRIMARY KEY);
CREATE TABLE copies (day INTEGER PRIMARY KEY, sha TEXT);
CREATE TABLE mode (phase TEXT);
INSERT INTO mode VALUES ('active');
PRAGMA user_version=1;
"""


class Recovery:
    def init_control(self):
        self.control.touch(mode=0o600, exist_ok=False)
        with closing(sqlite3.connect(self.control)) as conn:
            conn.executescript(CONTROL)

    @contextmanager
    def journal(self, write=False):
        try:
            self.check_root(self.queue)
            require(self.control.is_file() and self.control.stat().st_size, "queue")
            if write:
                require(self.control.stat().st_mode & 0o200, "queue")
            uri = self.control.as_uri() + ("?mode=rw" if write else "?mode=ro")
            with closing(sqlite3.connect(uri, uri=True)) as conn:
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                require(conn.execute("PRAGMA user_version").fetchone()[0] == 1, "queue")
                yield conn
                conn.commit()
        except (OSError, sqlite3.Error):
            raise Blocked("queue") from None

    @staticmethod
    def phase(conn):
        row = conn.execute("SELECT phase FROM mode").fetchone()
        require(row, "queue")
        return row[0]

    def owner(self):
        require(self.grants is None, "owner")

    def deliver(self, pid, sink):
        # The only permitted response is a synthetic status. No publishing adapter.
        self.authorize(pid, "read")
        with self.transaction(True) as con:
            self.project(con, pid)
            sink("available")

    def defer_archive(self, pid, operation, now):
        import re
        self.authorize(pid, "archive")
        require(all(isinstance(x, str) and re.fullmatch("[0-9a-f]{32}", x)
                    for x in (pid, operation)) and type(now) is int and 0 <= now < 2**62)
        with self.journal(True) as journal:
            require(self.phase(journal) == "active", "paused")
            require(not journal.execute("SELECT 1 FROM erased WHERE project=?", (pid,)).fetchone())
            row = journal.execute("SELECT project,stamp,status FROM pending WHERE op=?", (operation,)).fetchone()
            if row:
                require(row[:2] == (pid, now), "conflict")
                return row[2]
            journal.execute("INSERT INTO pending VALUES(?,?,?,'queued')", (operation, pid, now))
        return "queued"

    def due(self, now):
        self.owner()
        with self.transaction() as con:
            return [r[0] for r in con.execute("SELECT id FROM projects WHERE archived<=? ORDER BY id",
                                              (now - 30 * DAY,))]

    def purge(self, pid, *, confirmation):
        self.owner()
        self.authorize(pid, "delete")
        require(confirmation == pid, "confirm")
        with self.transaction() as con:
            self.project(con, pid, False)
        # Commit the independent deletion barrier before deleting any application data.
        with self.journal(True) as journal:
            journal.execute("INSERT OR IGNORE INTO erased VALUES(?)", (pid,))
            journal.execute("UPDATE mode SET phase='paused'")
            journal.execute("DELETE FROM pending WHERE project=?", (pid,))
            journal.execute("DELETE FROM authority WHERE project=?", (pid,))
        self.reconcile()
        self.activate()

    def snapshot(self, now):
        self.owner()
        day = now // DAY
        self.check_root(self.backups)
        target = self.backups / f"{day}.db"
        with self.journal(True) as journal:
            require(self.phase(journal) == "active")
            require(not target.exists(), "duplicate")
            target.touch(mode=0o600, exist_ok=False)
            with self.transaction(maintenance=True) as src, closing(sqlite3.connect(target)) as dst:
                src.backup(dst)
                self.verify(dst)
            journal.execute("INSERT INTO copies VALUES(?,?)", (day, checksum(target)))
            for (old,) in journal.execute("SELECT day FROM copies WHERE day<=?", (day - 7,)).fetchall():
                (self.backups / f"{old}.db").unlink(missing_ok=True)
                journal.execute("DELETE FROM copies WHERE day=?", (old,))
        return target

    @staticmethod
    def verify(conn):
        require(conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "integrity")
        require(not conn.execute("PRAGMA foreign_key_check").fetchall(), "links")
        require(conn.execute("PRAGMA user_version").fetchone() == (1,), "schema")
        for payload, expected in conn.execute("SELECT payload,checksum FROM heads"):
            require(hashlib.sha256(payload.encode()).hexdigest() == expected, "checksum")

    def pause(self):
        self.owner()
        with self.journal(True) as j:
            j.execute("UPDATE mode SET phase='paused'")

    def restore(self, now):
        self.owner()
        self.check_root(self.store)
        self.check_root(self.backups)
        with self.journal(True) as j:
            require(self.phase(j) == "paused", "pause_first")
            row = j.execute("SELECT day,sha FROM copies ORDER BY day DESC LIMIT 1").fetchone()
            require(row and 0 <= now // DAY - row[0] < 7, "expired")
            source = self.backups / f"{row[0]}.db"
            require(source.is_file() and checksum(source) == row[1], "backup")
            stage = self.store / "stage.db"
            stage.touch(mode=0o600, exist_ok=False)
            try:
                stage.write_bytes(source.read_bytes())
                require(checksum(stage) == row[1], "backup")
                with closing(sqlite3.connect(stage)) as staged:
                    self.verify(staged)
                    staged.execute("PRAGMA foreign_keys=ON")
                    staged.executemany("DELETE FROM projects WHERE id=?", j.execute("SELECT project FROM erased"))
                    staged.commit()
                    self.verify(staged)
                require(not any(self.store.glob("registry.db-*")), "sidecar")
                os.replace(stage, self.db)
            finally:
                stage.unlink(missing_ok=True)

    def reconcile(self):
        self.owner()
        count = 0
        with self.journal(True) as j:
            require(self.phase(j) in ("paused", "verified"), "pause_first")
            with self.transaction(True, maintenance=True) as con:
                con.executemany("DELETE FROM projects WHERE id=?", j.execute("SELECT project FROM erased"))
                for pid, epoch in j.execute("SELECT project,epoch FROM authority"):
                    row = con.execute("SELECT epoch FROM projects WHERE id=?", (pid,)).fetchone()
                    require(row == (epoch,), "authority")
                for op, pid, stamp in j.execute("SELECT op, project,stamp FROM pending WHERE status IN ('queued','applied')").fetchall():
                    row = con.execute("SELECT archived FROM projects WHERE id=?", (pid,)).fetchone()
                    if not row or row[0] not in (None, stamp):
                        j.execute("UPDATE pending SET status='quarantined' WHERE op=?", (op,))
                    else:
                        if row[0] is None:
                            con.execute("UPDATE projects SET archived=? WHERE id=?", (stamp, pid))
                            count += 1
                        j.execute("UPDATE pending SET status='applied' WHERE op=?", (op,))
                self.verify(con)
            j.execute("UPDATE mode SET phase='verified'")
        return count

    def quarantined(self):
        self.owner()
        with self.journal() as j:
            return j.execute("SELECT COUNT(*) FROM pending WHERE status='quarantined'").fetchone()[0]

    def activate(self):
        self.owner()
        with self.journal(True) as j:
            require(self.phase(j) == "verified", "reconcile")
            require(not j.execute("SELECT 1 FROM pending WHERE status!='applied'").fetchone(), "pending")
            with self.transaction(maintenance=True) as con:
                self.verify(con)
            j.execute("UPDATE mode SET phase='active'")
