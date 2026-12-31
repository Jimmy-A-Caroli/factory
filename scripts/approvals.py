"""Private issue-bound development receipts. The trusted host authenticates the inputs."""
from dataclasses import dataclass, field
import hashlib
import hmac
import json

from scripts.registry import digest, encode, require, token
from scripts.triage import reconcile_tasks

POLL_SECONDS = 300


@dataclass(frozen=True)
class Authority:
    scope: str
    owner: str
    label: str
    key: bytes = field(repr=False)

    def __post_init__(self):
        for part in (self.scope, self.owner, self.label):
            token(part)
        require(isinstance(self.key, bytes) and len(self.key) >= 32, "host_key")

    def sign(self, receipt):
        return hmac.new(self.key, encode(receipt).encode(), hashlib.sha256).hexdigest()

    def chat(self, shown, *, receipt, actor, issued, direct, choice):
        """For host-verified direct turns only. Never pass a comment or issue payload here."""
        require(direct is True and actor == self.owner and self.scope == shown["host_scope"]
                and type(issued) is int and issued >= shown["shown_at"]
                and choice in ("approved", "revise", "cancel"), "direct")
        record = dict(id=token(receipt), actor=token(actor), source="owner_chat", issued=issued,
                      issue=shown["id"], bound=shown["bound"], outcome=choice)
        return record | {"signature": self.sign(record)}

    def authentic(self, receipt):
        if not isinstance(receipt, dict) or set(receipt) != {
            "id", "actor", "source", "issued", "issue", "bound", "outcome", "signature"
        }:
            return False
        data = receipt.copy()
        value = data.pop("signature")
        return (isinstance(value, str) and value.isascii() and len(value) == 64
                and hmac.compare_digest(self.sign(data), value))


def current(journal, context, now):
    return (type(now) is int and type(context.get("expires")) is int
            and 0 <= now < context["expires"] and context.get("scope") == journal.scope
            and context.get("owner") == journal.binding.owner and context.get("allowed") is True
            and context.get("active") is True and context.get("history_complete") is True
            and bool(context.get("label")) and bool(context.get("policy")))


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS decisions (
        issue TEXT PRIMARY KEY, payload TEXT NOT NULL, verified INTEGER NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS receipts (
        rid TEXT PRIMARY KEY, issue TEXT NOT NULL, actor TEXT, source TEXT,
        issued INTEGER, outcome TEXT, bound TEXT NOT NULL, revoked INTEGER,
        sequence INTEGER NOT NULL, signature TEXT NOT NULL)""")


def history(db, node):
    events = []
    for row in db.execute("SELECT seq,record FROM inbox WHERE issue=? ORDER BY seq", (node,)):
        fact = json.loads(row["record"])
        if "kind" in fact:
            events.append(fact)
    return events


def effective_label(timeline, host, now, prior, row, enabled):
    """Only accept a newly observed, ordered grant against a previously shown material scope."""
    actions = [e for e in timeline if e["kind"] in ("labeled", "unlabeled")
               and e.get("label") == host.label]
    if not actions:
        return None, False
    last = actions[-1]
    coherent = (all(a["at"] < b["at"] for a, b in zip(actions, actions[1:]))
                and (last["kind"] == "labeled") == (row.get("gate_present") is True))
    if not coherent or not enabled or last["kind"] != "labeled" or last.get("actor") != host.owner:
        return None, not coherent
    if not prior or last["at"] <= prior["observed"] or last["at"] > now:
        return None, False
    return dict(id=last["id"], actor=host.owner, source="owner_label_event", issued=last["at"],
                issue=row["id"], bound=prior["bound"], outcome="approved"), False


def record(db, host, event, version):
    """Return whether this fact is novel and never overwrite a withdrawn receipt."""
    rid = digest([host.scope, event["issue"], event["source"], event["id"]])
    signed = host.sign(event)
    old = db.execute("SELECT signature FROM receipts WHERE rid=?", (rid,)).fetchone()
    if old:
        require(hmac.compare_digest(old[0], signed), "receipt_conflict")
        return False
    db.execute("INSERT INTO receipts VALUES(?,?,?,?,?,?,?,?,?,?)",
               (rid, event["issue"], event["actor"], event["source"], event["issued"],
                event["outcome"], event["bound"], None, version, signed))
    return True


def resolve(journal, db, task, owner, context, chat, label_proof):
    node = task["id"]
    now = journal.get(db, "through")
    version = journal.get(db, "cycle")
    prior = db.execute("SELECT payload FROM decisions WHERE issue=?", (node,)).fetchone()
    prior = json.loads(prior[0]) if prior else None
    facts = history(db, node)
    row = json.loads(db.execute("SELECT record FROM snapshots WHERE issue=?", (node,)).fetchone()[0])
    policy = digest(context)
    can_verify = (current(journal, context, now) and context["owner"] == owner.owner
                  and context["label"] == owner.label and owner.scope == journal.scope)
    observed_at = prior["observed"] if prior else now
    recent = [e for e in facts if e["id"] not in (prior or {}).get("seen", [])]
    retained = [e["id"] for e in facts]
    latest, ambiguous = effective_label(facts, owner, now, prior, row, label_proof is True)
    material = digest([journal.scope, node, task["revision"], task["version"], policy, task["missing"]])
    usable = can_verify and not task["missing"] and not task["informational"] and task["source_state"] == "open"
    invalidators = {"edited", "transferred", "closed", "reopened", "deleted", "renamed", "unbound"}
    revoked = any(e["kind"] in invalidators or e["kind"] == "unlabeled" and
                  e.get("label") == owner.label for e in recent)
    if any(e["at"] <= observed_at for e in recent) and prior:
        ambiguous = True
    drift = not prior or prior["material_id"] != material
    reset = drift or revoked or ambiguous or not usable
    epoch = prior["epoch"] if prior else 0
    if reset and (not prior or drift or revoked or prior["eligible"] or prior["ambiguous"] != ambiguous):
        epoch += 1
    bound = digest([material, epoch])
    grant = None if reset else prior.get("grant")
    if grant and grant["source"] == "owner_label_event" and (
            not row.get("gate_present") or not label_proof or grant["id"] !=
            next((e["id"] for e in reversed(facts) if e["kind"] == "labeled" and
                  e.get("label") == owner.label), None)):
        grant = None
        epoch += 1
        bound = digest([material, epoch])
    changed = not prior or prior["bound"] != bound
    start = now if changed else prior["shown_at"]
    choices = []
    if not reset and latest and latest["bound"] == bound and latest["id"] in [v["id"] for v in recent]:
        choices.append(latest)
    for receipt in chat:
        if not owner.authentic(receipt) or receipt["issue"] != node:
            continue
        if receipt["actor"] == owner.owner and receipt["source"] == "owner_chat" and receipt["bound"] == bound:
            if type(receipt["issued"]) is int and start <= receipt["issued"] <= now:
                choices.append({k: v for k, v in receipt.items() if k != "signature"})
    decisions = [e for e in choices if record(db, owner, e, version)]
    declines = [e for e in decisions if e["outcome"] != "approved"]
    if declines:
        grant = None
        epoch += 1
        bound = digest([material, epoch])
        start = now
        reset = True
    elif decisions and usable and not ambiguous and not reset:
        grant = max(decisions, key=lambda e: (e["issued"], e["id"]))
    if reset:
        db.execute("UPDATE receipts SET revoked=? WHERE issue=? AND revoked IS NULL", (now, node))
    eligible = bool(grant and usable and not ambiguous and grant["bound"] == bound)
    state = task["state"]
    reason = "awaiting"
    if not can_verify or ambiguous:
        state, reason = "blocked", "unverified"
    elif task["missing"]:
        state, reason = "blocked", "incomplete"
    elif task["source_state"] == "closed":
        state, reason = "blocked", "closed"
    elif task["informational"]:
        reason = "context"
    elif eligible:
        state, reason = "ready", "approved"
    elif declines or revoked or (prior and prior["eligible"]):
        reason = "revoked"
    item = task | dict(host_scope=journal.scope, material_id=material, epoch=epoch, bound=bound,
                       shown_at=start, observed=now, eligible=eligible, grant=grant if eligible else None,
                       state=state, execute=False, reason=reason, ambiguous=ambiguous,
                       seen=retained, authority=policy, ready_count=int(eligible))
    item["ready_transitions"] = (prior or {}).get("ready_transitions", 0) + int(
        eligible and not (prior or {}).get("eligible", False))
    db.execute("INSERT OR REPLACE INTO decisions VALUES(?,?,?)", (node, encode(item), version))
    return item


def evaluate(journal, plans, host, context, receipts=(), *, label_proof=False):
    """Receipt lists come from trusted host storage, never untrusted GitHub content."""
    require(isinstance(host, Authority) and isinstance(context, dict) and isinstance(receipts, (list, tuple)),
            "boundary")
    with journal.lease(), journal.transaction(True) as db:
        tasks = reconcile_tasks(journal, plans, within=db)
        schema(db)
        return {node: resolve(journal, db, task, host, context, receipts, label_proof)
                for node, task in tasks.items()}


def read_queue(journal, context, *, now):
    if not current(journal, context, now):
        return []
    with journal.transaction() as db:
        age = now - journal.get(db, "through", 0)
        if journal.get(db, "frozen", True) or not 0 <= age < POLL_SECONDS:
            return []
        rows = db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='decisions'").fetchone()
        if not rows:
            return []
        tick = journal.get(db, "cycle")
        return [r for (body,) in db.execute("SELECT payload FROM decisions WHERE verified=?", (tick,))
                if (r := json.loads(body))["eligible"] and r["authority"] == digest(context)]


def publishable(journal, record, host, context, *, now):
    """Read-side eligibility only. Product dispatch is deliberately absent."""
    return (isinstance(host, Authority) and host.owner == context.get("owner")
            and host.scope == journal.scope and host.label == context.get("label")
            and any(row["key"] == record["key"] and row["bound"] == record["bound"]
                    for row in read_queue(journal, context, now=now)))
