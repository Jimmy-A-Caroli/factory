"""Private, explicitly scoped board effects. No item creation or product dispatch."""
from dataclasses import dataclass
import json

from scripts.approvals import POLL_SECONDS, current, publishable
from scripts.polling import SourceFailure, collect, run_once
from scripts.registry import Blocked, digest, require

STATUS = {"blocked": "Blocked", "backlog": "Backlog", "ready": "Ready"}


@dataclass(frozen=True)
class Window:
    start: int
    end: int

    def open_at(self, now):
        return all(type(t) is int for t in (self.start, self.end, now)) and (
            0 < self.start <= now < self.end <= self.start + 3600)


def command(journal, mode, *, now=None, source=None, window=None):
    if mode == "status":
        return journal.stats()
    if mode == "pause":
        with journal.lease(), journal.transaction(True) as db:
            journal.set(db, "paused", True)
            journal.set(db, "frozen", True)
            journal.set(db, "cause", "paused")
        return journal.stats()
    require(source is not None, "source")
    if mode in ("replay", "dry-run"):
        return collect(journal, source, now, dry_run=True, full=mode == "replay")
    require(mode == "once" and isinstance(window, Window) and window.open_at(now), "window")
    with journal.transaction() as db:
        require(not journal.get(db, "paused"), "paused")
    return run_once(journal, source, now)


def verify(journal, task, host, facts, now):
    require(current(journal, facts, now) and host.scope == journal.scope
            and host.owner == facts["owner"] and host.label == facts["label"]
            and task["authority"] == digest(facts) and task["execute"] is False
            and task["state"] in STATUS and task["stage"] == "triage"
            and 0 <= now - task["observed"] < POLL_SECONDS, "stale")
    with journal.transaction() as db:
        require(not journal.get(db, "frozen") and not journal.get(db, "paused"), "paused")
        row = db.execute("SELECT payload FROM decisions WHERE issue=? AND verified=?",
                         (task["id"], journal.get(db, "cycle"))).fetchone()
        require(row and json.loads(row[0]) == task, "superseded")
    if task["state"] == "ready":
        require(publishable(journal, task, host, facts, now=now), "revoked")


def project_fields(journal, task, host, facts, board, *, item_id, now):
    """The host pins a single member, attests schema and revalidates the live source."""
    def inspect():
        verify(journal, task, host, facts, now)
        row = board.inspect(task["id"])
        require(row["item"] == item_id and row["issue"] == task["id"]
                and row["scope"] == journal.scope and row["matches"] == 1
                and row["private"] is True and row["linked"] is True
                and row["archived"] is False and row["writable"] is True
                and row["Stage"] in (None, "Triage")
                and row["Status"] in (None, "Backlog", "Ready", "Blocked"), "membership")
        return row

    count = 0
    with journal.lease():
        try:
            row = inspect()
            for field, value in (("Stage", "Triage"), ("Status", STATUS[task["state"]])):
                key = digest([journal.scope, task["id"], item_id, field])
                with journal.transaction(True) as db:
                    old = journal.get(db, key, {})
                    if old.get("pending"):
                        require(row[field] == old["target"], "uncertain")
                        old["pending"] = False
                        journal.set(db, key, old)
                    if old:
                        require(row[field] == old["target"], "manual_change")
                    else:
                        require(row[field] in (None, value), "existing_value")
                    if row[field] == value:
                        journal.set(db, key, dict(target=value, pending=False))
                        continue
                    effect = digest([key, task["bound"], task["version"], value, old.get("effect")])
                    intent = dict(effect=effect, target=value, pending=True)
                    journal.set(db, key, intent)
                require(inspect() == row, "drift")
                try:
                    board.update(item_id, field, value)
                except SourceFailure as exc:
                    if exc.code != "timeout":
                        raise
                row = inspect()
                require(row[field] == value, "uncertain")
                with journal.transaction(True) as db:
                    journal.set(db, key, intent | {"pending": False})
                count += 1
        except SourceFailure as exc:
            journal.freeze("provider", max(now + 3, exc.until))
            raise Blocked("provider") from None
        except (Blocked, KeyError, TypeError, OSError):
            journal.freeze("projection")
            raise Blocked("projection") from None
    return count
