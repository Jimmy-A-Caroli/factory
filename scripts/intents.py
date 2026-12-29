"""Private pre-enrollment effect log. Keys and evidence are opaque host references."""
from contextlib import closing, contextmanager
from pathlib import Path
import re
import sqlite3

from scripts.registry import Blocked, digest, private, require, token


TRANSITIONS = {
    "missing": {"intent"},
    "intent": {"dispatched"},
    "dispatched": {"confirmed", "absent"},
    "absent": {"dispatched"},
    "confirmed": set(),
}


def opaque(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value), "reference")


class IntentLog:
    """Trusted owner only. Serialize effects outside the repository and M2 stores."""

    def __init__(self, registry, root, *, initialize=False):
        self.registry = registry
        self.root = Path(root)
        self.db = self.root / "effects.db"
        registry.owner()
        with registry.transaction():
            if initialize:
                self._private()
                self.root.mkdir(mode=0o700, exist_ok=False)
                self.db.touch(mode=0o600, exist_ok=False)
                with closing(sqlite3.connect(self.db)) as conn:
                    conn.executescript("""
                      CREATE TABLE effects (
                        project TEXT, request TEXT, action TEXT, scope TEXT NOT NULL,
                        run TEXT NOT NULL, version INTEGER NOT NULL, state TEXT NOT NULL,
                        proof TEXT, checksum TEXT NOT NULL, PRIMARY KEY(project, request, action)
                      );
                      PRAGMA user_version=1;
                    """)
        with self._connection(False):
            pass

    def _private(self):
        require(self.root.is_absolute() and self.root == self.root.resolve(), "root")
        for p in (self.registry.store, self.registry.queue, self.registry.backups,
                  *self.registry.excluded):
            require(not self.root.is_relative_to(p) and not p.is_relative_to(self.root), "overlap")
        require(not any((p / ".git").exists() for p in (self.root, *self.root.parents)), "checkout")

    @contextmanager
    def _connection(self, write):
        self.registry.owner()
        try:
            self._private()
            private(self.root, [])
            require(self.db.is_file() and self.db.stat().st_size, "ledger")
            if write:
                require(self.db.stat().st_mode & 0o200, "ledger")
            uri = self.db.as_uri() + ("?mode=rw" if write else "?mode=ro")
            with self.registry.transaction(), closing(sqlite3.connect(uri, uri=True)) as conn:
                conn.execute("PRAGMA temp_store=MEMORY")
                conn.execute("PRAGMA synchronous=FULL")
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                require(conn.execute("PRAGMA user_version").fetchone() == (1,), "schema")
                yield conn
                conn.commit()
        except (OSError, sqlite3.Error):
            raise Blocked("ledger") from None

    @staticmethod
    def _read(conn, ids, action, scope):
        require(len(ids) == 3, "identity")
        for value in (*ids, action):
            token(value)
        opaque(scope)
        row = conn.execute("SELECT state, version, proof, scope, run, checksum FROM effects "
                           "WHERE project=? AND request=? AND action=?",
                           (ids[0], ids[1], action)).fetchone()
        if row is None:
            return ("missing", 0, None)
        require(row[3] == scope and row[0] in TRANSITIONS, "conflict")
        require(row[5] == digest([ids[0], ids[1], action, scope, row[4], row[1], row[0], row[2]]), "integrity")
        return row[:3]

    def inspect(self, ids, action, scope):
        with self._connection(False) as conn:
            return self._read(conn, ids, action, scope)

    def advance(self, ids, action, scope, expected, state, *, evidence=None):
        """Only the host can attest a verified effect or authoritative absence."""
        with self._connection(True) as conn:
            current, version, _ = self._read(conn, ids, action, scope)
            require(type(expected) is int and version == expected, "stale")
            require(state in TRANSITIONS[current], "transition")
            if state in ("confirmed", "absent"):
                opaque(evidence)
            else:
                require(evidence is None)
            record = (ids[0], ids[1], action, scope, ids[2], version + 1, state, evidence)
            conn.execute("INSERT INTO effects VALUES (?,?,?,?,?,?,?,?,?) "
                         "ON CONFLICT(project,request,action) DO UPDATE SET "
                         "run=excluded.run,version=excluded.version,state=excluded.state,proof=excluded.proof, "
                         "checksum=excluded.checksum",
                         (*record, digest(record)))
        return version + 1
