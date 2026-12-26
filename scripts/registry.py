"""Owner-local, offline registry. Only trusted host code constructs a Registry."""
from contextlib import contextmanager, closing
from pathlib import Path
import hashlib
import json
import os
import re
import sqlite3
import stat
import subprocess

from scripts.recovery import Blocked, Recovery, require, scan


def status_message(result):
    require(result in ("passed", "blocked"))
    return "Registry check " + result


def private(root, forbidden):
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir(), "root")
    require(root.stat().st_uid == os.getuid() and root.stat().st_mode & 0o077 == 0, "access")
    require(not any((p / ".git").exists() for p in (root, *root.parents)), "checkout")
    for path in forbidden:
        require(not root.is_relative_to(path) and not path.is_relative_to(root), "overlap")
    for item in root.iterdir():
        info = item.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                info.st_uid == os.getuid() and info.st_mode & 0o077 == 0, "unsafe_file")
    return root


def token(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", value), "identity")
    return value


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


SCHEMA = """
CREATE TABLE projects (
    id TEXT PRIMARY KEY NOT NULL, path TEXT UNIQUE NOT NULL, repo INTEGER UNIQUE,
    facts TEXT NOT NULL, archived INTEGER, epoch INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE heads (
    project TEXT REFERENCES projects(id) ON DELETE CASCADE, request TEXT,
    version INTEGER NOT NULL, payload TEXT NOT NULL, checksum TEXT NOT NULL,
    PRIMARY KEY(project, request)
);
CREATE TABLE events (
    project TEXT, request TEXT, operation TEXT, fingerprint TEXT NOT NULL,
    version INTEGER NOT NULL, PRIMARY KEY(project, request, operation),
    FOREIGN KEY(project, request) REFERENCES heads(project, request) ON DELETE CASCADE
);
PRAGMA user_version=1;
"""


class Registry(Recovery):
    def __init__(self, store, queue, backups, excluded, *, grants, initialize=False, recovery=False):
        self.store, self.queue, self.backups = map(Path, (store, queue, backups))
        self.excluded = [Path(p).resolve() for p in excluded] + [Path(__file__).resolve().parents[1]]
        self.grants = grants
        self.db = self.store / "registry.db"
        self.control = self.queue / "control.db"
        if recovery:
            require(not initialize and grants is None, "owner")
            with self.journal() as j:
                self.phase(j)
            return
        if initialize:
            require(grants is None, "owner")
            for root in (self.store, self.queue, self.backups):
                self.check_root(root)
            self.init_control()
            self.db.touch(mode=0o600, exist_ok=False)
            with closing(sqlite3.connect(self.db)) as conn:
                conn.executescript(SCHEMA)
        with self.transaction():
            pass

    def check_root(self, root):
        others = [p for p in (self.store, self.queue, self.backups) if p != root]
        require(len(others) == 2, "overlap")
        private(root, self.excluded + others)

    def authorize(self, project, action):
        token(project)
        if self.grants is not None:
            require(action in self.grants.get(project, ()), "denied")

    @contextmanager
    def transaction(self, write=False, *, maintenance=False):
        try:
            if not maintenance:
                with self.journal() as j:
                    require(self.phase(j) == "active", "paused")
            self.check_root(self.store)
            require(self.db.is_file() and self.db.stat().st_size > 0, "unavailable")
            if write:
                require(self.db.stat().st_mode & 0o200, "unavailable")
            mode = "rw" if write else "ro"
            with closing(sqlite3.connect(self.db.as_uri() + "?mode=" + mode, uri=True)) as conn:
                conn.execute("PRAGMA foreign_keys=ON")
                conn.execute("PRAGMA temp_store=MEMORY")
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                require(conn.execute("PRAGMA user_version").fetchone()[0] == 1, "schema")
                yield conn
                conn.commit()
        except sqlite3.IntegrityError:
            raise Blocked("conflict") from None
        except InterruptedError:
            raise
        except (sqlite3.Error, OSError):
            raise Blocked("unavailable") from None

    @staticmethod
    def project(conn, pid, active=True):
        row = conn.execute("SELECT facts, archived FROM projects WHERE id=?", (pid,)).fetchone()
        require(row and (not active or row[1] is None), "inactive")
        return json.loads(row[0])

    def lookup(self, pid):
        self.authorize(pid, "read")
        with self.transaction() as conn:
            return self.project(conn, pid, False)

    def normalize(self, facts):
        require(isinstance(facts, dict))
        remote = facts.get("mode") == "github"
        fields = {"path", "mode", "name"}
        if "secret_ref" in facts:
            require(isinstance(facts["secret_ref"], str) and
                    re.fullmatch(r"ref/[0-9a-f]{32}", facts["secret_ref"]), "reference")
            fields.add("secret_ref")
        if remote:
            fields.update(("owner", "repo", "origin", "visibility"))
        require(set(facts) == fields and facts["mode"] in ("local", "github"))
        token(facts["name"])
        require(isinstance(facts["path"], str))
        path = Path(facts["path"])
        require(path.is_absolute() and path.resolve() == path and path.is_dir(), "path")
        for root in (self.store, self.queue, self.backups, Path(__file__).resolve().parents[1]):
            require(not path.is_relative_to(root) and not root.is_relative_to(path), "overlap")
        if remote:
            require(type(facts["repo"]) is int and 0 < facts["repo"] < 2**63)
            require(facts["visibility"] == "private", "visibility")
            owner = token(facts["owner"]).lower()
            require(isinstance(facts["origin"], str))
            origin = facts["origin"].removeprefix("git@github.com:")
            if origin == facts["origin"]:
                require(origin.startswith("https://github.com/"), "origin")
                origin = origin.removeprefix("https://github.com/")
            origin = origin.removesuffix(".git").lower()
            require(origin == owner + "/" + facts["name"].lower(), "origin")
            facts = facts | {"origin": "https://github.com/" + origin, "owner": owner}
        return facts

    def register(self, pid, facts, *, consent):
        self.authorize(pid, "update")
        require(consent in ("create", "adopt"), "consent")
        facts = self.normalize(facts)
        with self.journal() as j:
            require(not j.execute("SELECT 1 FROM erased WHERE project=?", (pid,)).fetchone(), "deleted")
        with self.transaction(True) as conn:
            if conn.execute("SELECT 1 FROM projects WHERE id=?", (pid,)).fetchone():
                require(self.project(conn, pid) == facts, "conflict")
            else:
                conn.execute("INSERT INTO projects(id,path,repo,facts) VALUES (?,?,?,?)",
                             (pid, facts["path"], facts.get("repo"), encode(facts)))
        return pid

    def rebind(self, pid, previous, facts, *, consent, verified_owner=None):
        self.authorize(pid, "update")
        facts = self.normalize(facts)
        # Rebinding runs with clients drained. Serialize against snapshots through the control journal.
        with self.transaction(True, maintenance=True) as conn, self.journal(True) as j:
            require(self.phase(j) == "active", "paused")
            old = self.project(conn, pid)
            require(old == previous and facts.get("repo") == old.get("repo"), "conflict")
            transfer = old.get("owner") != facts.get("owner")
            require(consent == ("transfer" if transfer else "move"), "consent")
            floor = j.execute("SELECT epoch FROM authority WHERE project=?", (pid,)).fetchone()
            require(not floor or floor == (self.epoch(conn, pid),), "authority")
            if transfer:
                self.owner()
                require(verified_owner == facts["owner"], "owner")
                j.execute("UPDATE mode SET phase='paused'")
                j.execute("INSERT OR REPLACE INTO authority VALUES(?,?)", (pid, self.epoch(conn, pid) + 1))
            conn.execute("UPDATE projects SET path=?, facts=?, epoch=epoch+? WHERE id=?",
                         (facts["path"], encode(facts), int(transfer), pid))

        if transfer:
            self.reconcile()
            self.activate()

    def archive(self, pid, now):
        self.authorize(pid, "archive")
        with self.transaction(True) as conn:
            self.project(conn, pid)
            conn.execute("UPDATE projects SET archived=? WHERE id=?", (now, pid))

    @staticmethod
    def _request(req):
        # Offline callers supply synthetic references. Reject arbitrary checkpoint extensions.
        required = {"project_id", "request_id", "revision", "objective", "stimulus", "origin", "intent"}
        require(isinstance(req, dict) and required <= set(req) <= required | {"visual", "decisions"})
        for item in req.get("decisions", []):
            require(isinstance(item, dict) and set(item) == {
                "project_id", "request_id", "objective", "revision", "actor", "scope",
                "decision", "evidence", "timestamp", "id", "reason"})
            require(isinstance(item["evidence"], str) and
                    re.fullmatch(r"(?:synthetic|ref)/[a-zA-Z0-9/_-]+", item["evidence"]), "reference")
        require(req.get("visual", False) is False, "scope")

    @staticmethod
    def epoch(conn, pid):
        return conn.execute("SELECT epoch FROM projects WHERE id=?", (pid,)).fetchone()[0]

    def _checkpoint(self, conn, req, facts):
        pid, rid = req["project_id"], req["request_id"]
        row = conn.execute("SELECT version,payload,checksum FROM heads WHERE project=? AND request=?",
                           (pid, rid)).fetchone()
        if not row:
            return 0, None
        version, data, expected = row
        try:
            state = json.loads(data)
            require(digest(state) == expected and state["project_id"] == pid and state["request_id"] == rid, "integrity")
            require(state["intent"] == req["intent"] and state["revision"] == req["revision"], "revision")
            require(state["epoch"] == self.epoch(conn, pid), "authority")
            state["target"] = facts["path"]
            cp = state["checkpoint"]
            for decision in cp["decisions"]:
                require(decision in req.get("decisions", []), "authority")
            self._scenario(req | {"checkpoint": cp})
        except (ValueError, KeyError, TypeError):
            raise Blocked("checkpoint") from None
        return version, state

    @staticmethod
    def _scenario(request):
        # The M1 runner can only apply simulated effects in its own process.
        try:
            result = subprocess.run(["ruby", str(Path(__file__).with_name("scenario.rb"))],
                                    cwd=Path(__file__).resolve().parents[1], input=encode(request),
                                    text=True, capture_output=True, timeout=15)
            require(result.returncode == 0, "trace")
            return json.loads(result.stdout)
        except (ValueError, OSError, subprocess.TimeoutExpired):
            raise Blocked("trace") from None

    def resume(self, req):
        self._request(req)
        pid = req["project_id"]
        self.authorize(pid, "read")
        token(req["request_id"])
        with self.transaction() as conn:
            version, state = self._checkpoint(conn, req, self.project(conn, pid))
            require(state is not None, "missing")
            return state | {"version": version}

    def advance(self, req, operation, expected, *, pause=None, interrupt=None):
        self._request(req)
        pid, rid = req["project_id"], req["request_id"]
        self.authorize(pid, "update")
        token(rid)
        token(operation)
        require(req.get("intent") in ("idea", "change") and "checkpoint" not in req, "scope")
        require(type(expected) is int and expected >= 0)
        with self.transaction(True) as conn:
            facts = self.project(conn, pid)
            fingerprint = digest([req, expected, pause, self.epoch(conn, pid)])
            prior = conn.execute("SELECT fingerprint,version FROM events WHERE project=? AND request=? "
                                 "AND operation=?", (pid, rid, operation)).fetchone()
            if prior:
                require(prior[0] == fingerprint, "conflict")
                return prior[1]
            version, state = self._checkpoint(conn, req, facts)
            require(version == expected, "stale")
            request = req.copy()
            if state:
                request["checkpoint"] = state["checkpoint"]
            if pause:
                request["pause_after"] = token(pause)
            result = self._scenario(request)
            require("checkpoint" in result, "pending_only")
            if interrupt == "after_effect":
                raise InterruptedError
            cp = result["checkpoint"]
            last = cp["runs"][-1]
            state = dict(epoch=self.epoch(conn, pid), project_id=pid, request_id=rid, run_id=cp["run_id"],
                         parent_run=last["parent_run"], target=facts["path"], phase=last["stage"],
                         intent=req["intent"], objective=req["objective"], revision=req["revision"],
                         completed=[row["stage"] for row in cp["runs"]],
                         approval_scope=[d["scope"] for d in cp["decisions"]], checkpoint=cp)
            for field in ("pending", "evidence", "decisions", "counts", "effects", "cause"):
                state[field] = cp[field]
            version += 1
            conn.execute("INSERT INTO heads VALUES(?,?,?,?,?) ON CONFLICT(project,request) "
                         "DO UPDATE SET version=excluded.version, payload=excluded.payload,"
                         "checksum=excluded.checksum", (pid, rid, version, encode(state), digest(state)))
            conn.execute("INSERT INTO events VALUES(?,?,?,?,?)", (pid, rid, operation, fingerprint, version))
            if interrupt == "before_commit":
                raise InterruptedError
        if interrupt == "after_commit":
            raise InterruptedError
        return version
