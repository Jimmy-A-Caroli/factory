"""Owner-local issue collection. The trusted host supplies bindings and read-only clients."""
from contextlib import closing, contextmanager
from dataclasses import dataclass, asdict
import fcntl
import json
from pathlib import Path
import random
import sqlite3

from scripts.registry import Blocked, digest, encode, private, require, token


@dataclass(frozen=True)
class Binding:
    owner: str
    repo: str
    project: str
    epoch: int
    private: bool = True
    active: bool = True
    local: bool = False
    archived: bool = False

    def check(self):
        for key in (self.owner, self.repo, self.project):
            token(key)
        require(type(self.epoch) is int and self.epoch > 0 and self.private is True and
                self.active is True and self.local is False and self.archived is False, "scope")


@dataclass(frozen=True)
class Packet:
    rows: list
    next_page: int | None = None
    unchanged: bool = False


class SourceFailure(Exception):
    """Fixed classifications only. The host must redact provider errors."""
    def __init__(self, code, *, until=0):
        self.code, self.until = code, until
        super().__init__("source unavailable")


def second(value):
    require(type(value) is int and value >= 0, "time")
    return value


class Journal:
    """One ledger per immutable scope. All derived effects share this transaction boundary."""
    def __init__(self, root, binding, *, allow=None, forbidden=()):
        self.root = Path(root)
        self.binding = binding
        self.allow = allow
        self.forbidden = [Path(__file__).resolve().parents[1], *forbidden]
        self.scope = digest(asdict(binding))
        self.file = self.root / (self.scope + ".sqlite")
        self.lockfile = self.root / (self.scope + ".lock")
        self.check()
        try:
            self.file.touch(mode=0o600, exist_ok=False)
        except FileExistsError:
            pass
        self.lockfile.touch(mode=0o600, exist_ok=True)
        with self.transaction(write=True) as db:
            db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("""CREATE TABLE IF NOT EXISTS inbox (
                seq INTEGER PRIMARY KEY, eid TEXT UNIQUE NOT NULL, issue TEXT NOT NULL,
                stamp INTEGER NOT NULL, record TEXT NOT NULL, consumed INTEGER DEFAULT 0)""")
            db.execute("""CREATE TABLE IF NOT EXISTS snapshots (
                issue TEXT PRIMARY KEY, updated INTEGER NOT NULL, revision TEXT NOT NULL,
                record TEXT NOT NULL)""")
            db.execute("INSERT OR IGNORE INTO meta VALUES('binding', ?)", (encode(self.scope),))
            require(self.get(db, "binding") == self.scope, "scope")

    def check(self):
        self.binding.check()
        private(self.root, self.forbidden)
        require(digest(asdict(self.binding)) == self.scope and
                (self.allow is None or self.allow(self.binding) is True), "authority")

    @contextmanager
    def transaction(self, write=False):
        self.check()
        try:
            with closing(sqlite3.connect(self.file.as_uri() + "?mode=rw", uri=True, timeout=1)) as db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA secure_delete=ON")
                db.execute("PRAGMA synchronous=FULL")
                if not write:
                    db.execute("PRAGMA query_only=ON")
                with db:
                    db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                    yield db
                    if write:
                        self.check()
        except (sqlite3.Error, ValueError):
            raise Blocked("storage") from None

    @contextmanager
    def lease(self):
        self.check()
        with self.lockfile.open("rb") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Blocked("busy") from None
            yield

    @staticmethod
    def get(db, key, default=None):
        row = db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    @staticmethod
    def set(db, key, value):
        db.execute("INSERT OR REPLACE INTO meta VALUES(?, ?)", (key, encode(value)))

    def stats(self):
        with self.transaction() as db:
            return dict(through=self.get(db, "through", 0), retry_at=self.get(db, "retry_at", 0),
                        grants_frozen=self.get(db, "frozen", True), cause=self.get(db, "cause"),
                        observations=db.execute("SELECT COUNT(*) FROM inbox").fetchone()[0],
                        queued=db.execute("SELECT COUNT(*) FROM inbox WHERE consumed=0").fetchone()[0])

    def inventory(self):
        with self.transaction() as db:
            return {row["issue"]: json.loads(row["record"]) for row in db.execute("SELECT * FROM snapshots")}

    def freeze(self, reason, until=0):
        with self.transaction(True) as db:
            self.set(db, "frozen", True)
            self.set(db, "cause", reason)
            self.set(db, "retry_at", second(until))


def pages(get, *, conditional=False):
    """Follow server pagination only. Unknown or repeated continuations fail closed."""
    page = None
    for _ in range(1000):
        batch = get(page)
        require(isinstance(batch, Packet) and isinstance(batch.rows, list)
                and type(batch.unchanged) is bool, "page")
        if batch.unchanged:
            require(conditional and page is None and not batch.rows and batch.next_page is None, "partial")
        yield batch
        if batch.next_page is None:
            return
        require(type(batch.next_page) is int and batch.next_page == (page or 0) + 1, "order")
        page = batch.next_page
    raise Blocked("page_limit")


def observe(link, source, start, previous, prior, full):
    """Build a bounded read set. Never infer absence from a failed lookup."""
    require(source.authorize(link) == link, "access")
    found, facts, seen = {}, {}, set()
    conditional_hit = False
    for batch in pages(lambda page: source.issues(link, start, page), conditional=bool(previous) and not full):
        conditional_hit = batch.unchanged
        for row in batch.rows:
            require(isinstance(row, dict), "row")
            if "pull_request" in row:
                continue
            node = token(row.get("id"))
            require(type(row.get("number")) is int and row["number"] > 0 and
                    row.get("state") in ("open", "closed"), "item")
            require(node not in seen, "moving")
            seen.add(node)
            if second(row.get("updated")) > prior:
                continue
            require(node not in previous or row["updated"] >= previous[node]["updated"], "stale")
            found[node] = row.copy()
        yield None
    if full or (start == 0 and not conditional_hit):
        require(set(previous) <= seen, "gap")
    for node in sorted(set(previous) | set(found)):
        # Always check history, even on quiet scans. Membership alone cannot prove revocation.
        for batch in pages(lambda page: source.history(link, node, page)):
            for event in batch.rows:
                require(isinstance(event, dict) and event.get("issue") == node, "history")
                token(event.get("kind"))
                eid = token(event.get("id"))
                key = digest([link.repo, node, "event", eid])
                stamp = second(event.get("at"))
                require(stamp <= prior, "moving")
                value = (node, stamp, encode(event))
                require(facts.setdefault(key, value) == value, "ambiguous")
        if node in found:
            row = found[node]
            fp = digest([link.repo, node, "snapshot", digest(row)])
            facts[fp] = (node, row["updated"], encode(row))
    yield found, facts


def check_history(db, facts):
    """The source must return the complete retained timeline on every scan."""
    # The host also derives edit observations from the latest edit timestamp.
    # Those snapshots can be superseded, unlike immutable provider events.
    for eid, record in db.execute("SELECT eid,record FROM inbox"):
        if eid not in facts:
            require(json.loads(record).get("kind") in (None, "edited"), "history_gap")


def collect(journal, source, now, *, overlap=120, interrupt=None, dry_run=False, full=False):
    """One complete interval, including closed issues and timeline observations."""
    through = second(now)
    require(second(overlap) > 0, "overlap")
    with journal.lease():
        stats = journal.stats()
        require(through >= stats["through"], "clock")
        require(stats["retry_at"] <= through or dry_run, "cooldown")
        previous = journal.inventory()
        full = full or not stats["through"] or through - stats["through"] > 3600
        with journal.transaction() as db:
            full = full or through - journal.get(db, "audit", 0) >= 86400
        start = 0 if full else max(0, stats["through"] - overlap)
        if not dry_run:
            journal.freeze("collecting")
        for result in observe(journal.binding, source, start, previous, through, full):
            if result is None and interrupt == "page":
                raise OSError("page")
        found, facts = result
        require(source.authorize(journal.binding) == journal.binding, "access")
        with journal.transaction(write=not dry_run) as db:
            require(journal.get(db, "through", 0) == stats["through"], "race")
            added = 0
            check_history(db, facts)
            for key, (node, stamp, raw) in sorted(facts.items(), key=lambda pair: pair[1][1]):
                prior = db.execute("SELECT record FROM inbox WHERE eid=?", (key,)).fetchone()
                require(prior is None or prior[0] == raw, "effect")
                if not prior:
                    added += 1
                    if not dry_run:
                        db.execute("INSERT INTO inbox(eid,issue,stamp,record) VALUES(?,?,?,?)",
                                   (key, node, stamp, raw))
            if not dry_run:
                for node, row in found.items():
                    db.execute("INSERT OR REPLACE INTO snapshots VALUES(?,?,?,?)",
                               (node, row["updated"], digest(row), encode(row)))
                if interrupt == "enqueued":
                    raise OSError("enqueued")
                if full:
                    journal.set(db, "audit", through)
                journal.set(db, "through", through)
                journal.set(db, "cycle", journal.get(db, "cycle", 0) + 1)
                if interrupt == "promote":
                    raise OSError("promote")
                journal.set(db, "retry_at", 0)
                journal.set(db, "cause", None)
                journal.set(db, "frozen", False)
        return {"added": added, "total": len(previous.keys() | found.keys()), "dry_run": dry_run}


def run_once(journal, source, now, *, jitter=lambda: random.randint(0, 3), **options):
    if journal.stats()["retry_at"] > now:
        return {"deferred": True, "blocked": True}
    for attempt in range(3):
        try:
            return collect(journal, source, now, **options) | {"attempts": attempt + 1}
        except SourceFailure as exc:
            transient = exc.code in (429, 500, 502, 503, 504, "timeout")
            reason = "backoff" if transient else "access"
            delay = 2 ** (attempt + 1) + min(3, max(0, jitter()))
            deadline = max(now + delay, second(exc.until)) if transient else 0
            if not options.get("dry_run"):
                journal.freeze(reason, deadline)
            # No immediate retry on provider cooldown. Resume on a subsequent eligible tick.
            if not transient or deadline > now:
                return dict(blocked=True, cause=reason, retry_at=deadline, attempts=attempt + 1)
        except Blocked as exc:
            return dict(blocked=True, cause=str(exc) if str(exc) in ("busy", "clock") else "unverified")
