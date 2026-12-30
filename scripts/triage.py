"""Private, read-only triage. No GitHub writer or development dispatcher."""
from dataclasses import dataclass
import json
import re

from scripts.plan_review import FILES, assess
from scripts.registry import digest, encode, require, token

MARKER = re.compile(r"<!-- factory:([a-zA-Z0-9_-]+):([a-zA-Z0-9_-]+) -->")
KINDS = frozenset(("bug", "feature", "hotfix", "context"))


@dataclass(frozen=True)
class PlanLink:
    project: str
    repo: str
    node: str
    product: str
    logical: str
    reviewed: str
    title: str
    body: str
    milestone: str


@dataclass(frozen=True)
class Reviewed:
    link: PlanLink
    issue_json: str
    dependency_states: tuple


def trusted_plan(link, docs):
    """Match private, host-held M3 receipt to a technically assessed delivery."""
    require(isinstance(link, PlanLink) and assess(docs).digest == link.reviewed, "plan")
    for item in (link.project, link.repo, link.node, link.logical, link.product):
        token(item)
    profile = docs[FILES[0]]
    issues = {t["id"]: t for t in docs[FILES[-1]]["issues"]}
    require(profile["id"] == link.product and link.logical in issues, "profile")
    item = issues[link.logical]
    require(link.title == item["title"] and link.milestone == item["milestone"] and
            MARKER.findall(link.body) == [(link.product, link.logical)], "receipt")
    return Reviewed(link, encode(item), tuple((k, issues[k]["status"]) for k in item["depends_on"]))


def classify(issue, *, scope, plan=None, conflicts=()):
    """Classify a snapshot as data. Reuse an unambiguous delivery or request missing facts."""
    node = token(issue["id"])
    body = issue.get("body") or ""
    title = issue.get("title") or ""
    labels = issue.get("labels", [])
    require(isinstance(body, str) and isinstance(title, str) and isinstance(labels, list)
            and all(isinstance(s, str) for s in labels), "snapshot")
    matches = MARKER.findall(body)
    missing = []
    kinds = {name[5:] for name in labels if name.startswith("type:")}
    if plan and not kinds:
        kinds = {"feature"}
    kind = next(iter(kinds)) if len(kinds) == 1 and kinds <= KINDS else None
    if not kind:
        missing.append("type")
    if not title.strip():
        missing.append("objective")
    criteria, edges, plan_id, reviewed = [], [], None, None
    if plan:
        link = plan.link
        if (link.node != node or matches != [(link.product, link.logical)] or
                (link.product, link.logical) in conflicts or
                (title, body, issue.get("milestone")) != (link.title, link.body, link.milestone)):
            missing.append("provenance")
        else:
            task = json.loads(plan.issue_json)
            plan_id, reviewed = link.logical, link.reviewed
            criteria = task["acceptance"]
            edges = list(plan.dependency_states)
            if any(state != "Done" for _, state in edges):
                missing.append("dependencies")
    elif re.search(r"<!--\s*factory\b", body, re.I):
        missing.append("provenance")
    else:
        criteria = [m.strip() for m in re.findall(
            r"^Acceptance:\s*(Given\b[^\n]+?\bwhen\b[^\n]+?\bthen\b[^\n]+)$", body, re.M | re.I)]
        if not criteria:
            missing.append("acceptance")
    material = dict(scope=scope, id=node, objective=title, body=body, acceptance=criteria,
                    milestone=issue.get("milestone"), dependencies=edges, plan=reviewed,
                    source_dependencies=issue.get("dependencies", []),
                    policy_revision=issue.get("policy_revision"), plan_revision=issue.get("plan_revision"),
                    revision=issue.get("code_revision"), kind=kind, source_state=issue["state"])
    return dict(key=digest([scope, node]), id=node, type=kind, milestone=material["milestone"],
                plan_id=plan_id, plan=reviewed, acceptance=criteria, dependencies=edges,
                priority="urgent" if kind == "hotfix" else "normal",
                informational=kind == "context", eligible=False, stage="triage",
                state="blocked" if missing else "backlog", source_state=issue["state"],
                missing=missing, revision=digest(material), material=material)


def reconcile_tasks(journal, plans, *, within=None):
    """Upsert a single task per immutable issue. Compare the entire retained inventory."""
    def apply(conn):
        require(not journal.get(conn, "frozen", True), "paused")
        conn.execute("""CREATE TABLE IF NOT EXISTS tasks (
            issue TEXT PRIMARY KEY, version INTEGER NOT NULL, payload TEXT NOT NULL)""")
        rows = {r["issue"]: json.loads(r["record"]) for r in conn.execute(
            "SELECT issue, record FROM snapshots ORDER BY issue")}
        seen, attached, conflicts = {}, {}, set()
        for plan in plans:
            require(isinstance(plan, Reviewed), "plan")
            link = plan.link
            key = (link.product, link.logical)
            if (link.repo, link.project) != (journal.binding.repo, journal.binding.project):
                conflicts.add(key)
                continue
            if key in seen or link.node in attached:
                conflicts.add(key)
                if link.node in attached:
                    old = attached[link.node].link
                    conflicts.add((old.product, old.logical))
            seen[key] = link.node
            attached[link.node] = plan
        origins = {}
        for node, row in rows.items():
            body = row.get("body") or ""
            require(isinstance(body, str), "body")
            for key in MARKER.findall(body):
                if origins.setdefault(key, node) != node:
                    conflicts.add(key)
        result = {}
        for node, row in rows.items():
            task = classify(row, scope=journal.scope, plan=attached.get(node), conflicts=conflicts)
            old = conn.execute("SELECT payload,version FROM tasks WHERE issue=?", (node,)).fetchone()
            version = old["version"] if old else 0
            if not old or json.loads(old["payload"])["revision"] != task["revision"]:
                version += 1
            task["version"] = version
            result[node] = task
            value = encode(task)
            if not old or value != old["payload"]:
                conn.execute("INSERT OR REPLACE INTO tasks VALUES(?,?,?)", (node, version, value))
        conn.execute("UPDATE inbox SET consumed=1 WHERE consumed=0")
        return result

    if within is not None:
        return apply(within)
    with journal.transaction(True) as conn:
        return apply(conn)
