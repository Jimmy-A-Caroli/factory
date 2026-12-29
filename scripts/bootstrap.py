"""Read-only Factory discovery and scope checks. No external actions on import."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
import os
import re
import stat

from scripts.registry import digest, require, token


TRIGGER = re.compile(r"^(?:@Factory|\$factory|/factory|/f)(?=\s|$)")
FIELDS = ("audience", "problem", "first_scenario", "data", "exclusions",
          "constraints", "variant", "currency", "cadence")
IMPACT = {
    "variant": "Match offers using {}. Keep unmatched variants separate.",
    "currency": "Rank only comparable prices in {}. Report unsupported currencies.",
    "cadence": "Use {} to set the freshness check and flag stale quotes.",
}


def discover(*, origin, intent, text, project_id, request_id, answers, previous=None):
    """The host supplies origin and intent. Treat answers as private content only."""
    if origin != "direct" or not TRIGGER.match(text.strip()):
        return {"outcome": "ignored", "effects": []}
    if intent == "question":
        return {"outcome": "research", "effects": []}
    if intent != "idea":
        return {"outcome": "triage", "effects": []}

    identity = {"project_id": project_id, "request_id": request_id}
    if not all(isinstance(v, str) and v.strip() for v in identity.values()):
        raise ValueError("identity")
    if previous is not None and any(previous.get(k) != v for k, v in identity.items()):
        raise ValueError("identity")

    saved = previous["brief"] if previous is not None else {}
    if set(answers).union(saved).difference(FIELDS):
        raise ValueError("field")
    brief = {}
    for key in FIELDS:
        value = answers.get(key, saved.get(key))
        if value is not None and not isinstance(value, str):
            raise ValueError("field")
        if value and value.strip():
            brief[key] = value.strip()
    missing = [k for k in FIELDS if k not in brief]
    result = identity | dict(brief=brief, missing=missing, effects=[])
    if missing:
        return result | {"outcome": "clarify"}
    checks = {name: template.format(brief[name]) for name, template in IMPACT.items()}
    profile = {"name": "Price comparison", "rationale": "Validate comparable offers before ranking.",
               "research": ["Variant keys", "Pricing units", "Observation time"],
               "verification": ["Deterministic order", "Explain rejected rows", "Reject stale inputs"]}
    return result | dict(outcome="proposal", pending="creation", checks=checks, profile=profile)


@dataclass(frozen=True)
class Proposal:
    """A private review document. A digest identifies content, not authority."""
    actor: str
    project_id: str
    request_id: str
    objective: str
    revision: str
    mode: str
    owner: str
    destination: str
    operation: str
    permissions: tuple[str, ...]
    plan_digest: str
    repo_id: int | None = None
    inventory_digest: str | None = None

    def digest(self):
        return digest(asdict(self))


def inspect_checkout(path):
    """Fingerprint regular files, including untracked files, without following links."""
    result = {}
    for entry in path.iterdir():
        require(not entry.is_symlink(), "symlink")
        if entry.is_dir():
            for child, value in inspect_checkout(entry).items():
                result[f"{entry.name}/{child}"] = value
        else:
            info = entry.stat()
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "file")
            with entry.open("rb") as stream:
                fingerprint = sha256()
                for block in iter(lambda: stream.read(65536), b""):
                    fingerprint.update(block)
            result[entry.name] = (info.st_mode, fingerprint.hexdigest())
    return result


def _check_destination(scope, root, registry):
    path = Path(scope.destination)
    require(root.is_absolute() and root.is_dir() and root == root.resolve(), "root")
    require(root.stat().st_uid == os.getuid() and root.stat().st_mode & 0o077 == 0, "root")
    require(path.is_absolute() and path.parent == root and path.resolve() == path, "outside")
    token(path.name)
    require(not path.is_symlink(), "symlink")
    for excluded in (registry.store, registry.queue, registry.backups, *registry.excluded):
        require(not path.is_relative_to(excluded) and not excluded.is_relative_to(path), "overlap")
    require(not any((p / ".git").exists() for p in (root, *root.parents)), "nested")
    return path


def authorize(scope, *, actor, current_revision, receipt, root, registry, inventory, existing=None):
    """Read-only precheck. Only the trusted host may supply the receipt and observations.

    The caller must recheck before each approved effect. Never accept these capabilities
    from a request, issue, label text or project file. This function never dispatches.
    """
    require(isinstance(scope, Proposal) and actor == scope.actor and callable(receipt), "actor")
    require(scope.revision == current_revision, "revision")
    for value in (scope.project_id, scope.request_id, scope.owner, actor):
        token(value)
    require(isinstance(scope.objective, str) and scope.objective.strip(), "objective")
    require(isinstance(scope.revision, str) and isinstance(scope.plan_digest, str) and
            re.fullmatch(r"[a-f0-9]{40}", scope.revision) and
            re.fullmatch(r"[a-f0-9]{64}", scope.plan_digest), "revision")
    require(scope.mode in ("local", "github-private") and scope.operation in ("create", "adopt"), "target")
    require(type(scope.permissions) is tuple and len(set(scope.permissions)) == len(scope.permissions), "scope")
    decision = receipt(scope.digest())
    require(isinstance(decision, dict) and decision.get("gate") == "creation" and
            decision.get("source") == "direct" and decision.get("actor") == actor and
            decision.get("active") is True and decision.get("decision") == "approved" and
            decision.get("digest") == scope.digest(), "consent")
    path = _check_destination(scope, root, registry)
    registry.authorize(scope.project_id, "update")
    remote = scope.mode == "github-private"
    creating = scope.operation == "create"
    permissions = {"plan"} if creating else {"inspect"}
    if remote:
        permissions.update({"clone", "private_repo", "push", "board", "milestones", "issues"}
                           if creating else set())
    elif creating:
        permissions.add("init")
    require(set(scope.permissions) == permissions, "scope")
    with registry.transaction() as con:
        registered = con.execute("SELECT id FROM projects WHERE id=? OR path=? OR repo=?",
                                 (scope.project_id, scope.destination, scope.repo_id)).fetchall()
        if creating:
            require(not registered and not path.exists() and scope.repo_id is None and
                    scope.inventory_digest is None, "occupied")
        else:
            require(path.is_dir() and existing is not None, "inspect")
            require(existing.get("digest") == scope.inventory_digest == digest(inspect_checkout(path)), "inventory")
            require(existing.get("contribution_rules_checked") is True, "rules")
        if remote:
            require(callable(inventory), "inventory")
            matches = inventory()
            require(isinstance(matches, list), "unknown")
            if creating:
                require(len(matches) == 0, "occupied")
            else:
                require(len(matches) == 1 and type(scope.repo_id) is int, "ambiguous")
                observed = matches[0]
                origin = f"https://github.com/{scope.owner}/{path.name}"
                require(isinstance(observed, dict) and type(observed.get("id")) is int, "identity")
                require(observed == dict(id=scope.repo_id, name=path.name, owner=scope.owner,
                                         origin=origin, visibility="private"), "identity")
                require(existing.get("origin") == origin, "origin")
        else:
            require(scope.repo_id is None and (creating or existing.get("origin") is None), "origin")
        if not creating:
            mode = "github" if remote else "local"
            facts = dict(path=str(path), mode=mode, name=path.name)
            if remote:
                facts.update(repo=scope.repo_id, owner=scope.owner, origin=origin, visibility="private")
            expected = registry.normalize(facts)
            if registered:
                require(len(registered) == 1 and registered[0][0] == scope.project_id and
                        registry.project(con, scope.project_id) == expected, "conflict")
    return scope.operation
