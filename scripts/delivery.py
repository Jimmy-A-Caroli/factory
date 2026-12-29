"""Offline reconciliation protocol. An inventory is evidence only within its observed scope."""
from dataclasses import dataclass
from pathlib import Path
import re

import yaml

from scripts.plan_review import FILES, assess
from scripts.registry import digest, require, token


PROJECT = yaml.safe_load((Path(__file__).resolve().parents[1] / "workflow/github.yaml").read_text())["project"]


@dataclass(frozen=True)
class Batch:
    rows: list
    more: bool


@dataclass(frozen=True)
class Effect:
    key: str
    body: str
    milestone: str


def verify_local(docs, reviewed):
    """Match the entire local handoff with the privately retained assessment."""
    require(docs[FILES[0]].get("destination") == "local", "destination")
    record = assess(docs, delivered=True)
    require(record.digest == reviewed, "changed")
    return record


def scope_hash(target):
    return digest(target)


def attest(expected, observed):
    """Use only the normalized private readback from a trusted host."""
    require(isinstance(observed, dict) and expected == observed, "drift")
    for field in ("owner_id", "owner", "repository", "project"):
        token(observed.get(field))
    require(observed.get("visibility") == "private" and observed.get("public") is False, "privacy")
    require(observed.get("project_owner") == observed["owner_id"]
            and observed.get("linked") == observed["repository"], "link")
    require(observed.get("view") == "BOARD" and
            tuple(observed.get("statuses") or ()) == tuple(PROJECT["status"]), "board")
    prefix = "https://github.com/" + observed["owner"] + "/"
    origin = observed.get("origin")
    require(isinstance(origin, str) and origin.startswith(prefix), "origin")
    name = origin[len(prefix):]
    token(name)
    require(observed.get("auto_add") == "repo:" + observed["owner"] + "/" + name + " is:issue is:open",
            "workflow")
    tips = observed.get("refs")
    require(isinstance(tips, dict) and set(tips) == {"main", "dev", "BUGFIX"}, "refs")
    require(all(isinstance(sha, str) and re.fullmatch(r"[a-f0-9]{40}", sha) for sha in tips.values()), "revision")


def planned_batch():
    """Only deterministic synthetic fixtures are permitted in this rehearsal."""
    return tuple(Effect("I" + str(i), f"<!-- factory:example:I{i} -->\n"
                        f"Acceptance: observe row {i}.\nDepends on: " +
                        ("none" if i == 1 else f"I{i-1}"),
                        "milestone1" if i < 3 else "milestone2") for i in range(1, 4))


class Reconcile:
    """Compare every observed page before claiming any action in a synthetic issue batch."""
    def __init__(self, ledger, identity, target, authorized, offline):
        self.ledger = ledger
        self.ids = tuple(identity)
        self.target = target.copy()
        self.plan = {entry.key: entry for entry in planned_batch()}
        self.scope = digest([target, [vars(entry) for entry in self.plan.values()]])
        self.authorized = authorized
        self.offline = offline

    def inventory(self):
        require(self.authorized() is True, "consent")
        require(self.scope == digest([self.target, [vars(t) for t in self.plan.values()]]), "revision")
        attest(self.target, self.offline.snapshot())
        more = True
        records = {}
        nodes, links = set(), set()
        for page in self.offline.pages():
            require(more and isinstance(page, Batch) and type(page.more) is bool, "page")
            more = page.more
            for row in page.rows:
                if row.get("kind") == "PullRequest":
                    continue
                require(row.get("kind") == "Issue", "kind")
                key = row.get("key")
                body = row.get("body")
                require(isinstance(body, str), "body")
                if key not in self.plan:
                    require("<!-- factory:example:" not in body, "conflict")
                    continue
                need = self.plan[key]
                require(key not in records and body == need.body, "identity")
                require(row.get("parent") == self.target["repository"] and
                        row.get("milestone") == need.milestone and
                        row.get("project") == self.target["project"] and row.get("state") == "OPEN", "binding")
                for field, collection in (("node", nodes), ("item", links)):
                    token(row.get(field))
                    require(row[field] not in collection, "ambiguous")
                    collection.add(row[field])
                records[key] = digest(row)
        require(not more, "incomplete")
        return records

    def run(self, *, limit=None):
        require(limit is None or type(limit) is int and limit >= 0, "limit")
        count = 0
        confirmed = {}

        def readback():
            result = self.inventory()
            require(all(result.get(k) == v for k, v in confirmed.items()), "prior_effect")
            return result

        for key, op in self.plan.items():
            current, version, proof = self.ledger.inspect(self.ids, key, self.scope)
            seen = readback()
            if key in seen:
                if current == "confirmed":
                    require(proof == seen[key], "changed")
                else:
                    require(current == "dispatched", "unbound")
                    self.ledger.advance(self.ids, key, self.scope, version, "confirmed", evidence=seen[key])
                confirmed[key] = seen[key]
                continue
            require(current in ("missing", "intent", "absent"), "reconcile")
            if limit is not None and count >= limit:
                return count
            if current == "missing":
                version = self.ledger.advance(self.ids, key, self.scope, version, "intent")
            require(key not in readback(), "conflict")
            claimed = self.ledger.advance(self.ids, key, self.scope, version, "dispatched")
            require(self.authorized() is True, "consent")
            attest(self.target, self.offline.snapshot())
            self.offline.send(op)
            count += 1
            observed = readback()
            require(key in observed, "unconfirmed")
            self.ledger.advance(self.ids, key, self.scope, claimed, "confirmed", evidence=observed[key])
            confirmed[key] = observed[key]
        final = readback()
        for key in self.plan:
            state, _, proof = self.ledger.inspect(self.ids, key, self.scope)
            require(state == "confirmed" and final.get(key) == proof, "delivery")
        return count
