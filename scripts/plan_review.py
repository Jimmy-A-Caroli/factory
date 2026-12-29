"""Read-only v1 handoff checks. The host evaluates the underlying technical claims."""
from dataclasses import dataclass
from graphlib import TopologicalSorter, CycleError
import hashlib
from pathlib import Path
import re
import stat

import yaml


ROOT = Path(__file__).resolve().parents[1]
FILES = yaml.safe_load((ROOT / "workflow/bootstrap.yaml").read_text())["plan"]["files"]
GATES = [g["id"] for g in yaml.safe_load((ROOT / "workflow/gates.yaml").read_text())["gates"]]
STATUSES = yaml.safe_load((ROOT / "workflow/github.yaml").read_text())["project"]["status"]


class ReviewFailure(ValueError):
    """Report a fixed missing decision without exposing file content."""


def need(ok, field):
    if not ok:
        raise ReviewFailure(field)


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        need(len(result) == len(node.value), "duplicate field")
        return result


def load_plan(folder):
    folder = Path(folder)
    need(folder.is_dir() and folder.absolute() == folder.resolve(), "directory")
    docs = {}
    for filename in FILES:
        path = folder / filename
        try:
            info = path.lstat()
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, filename)
            content = path.read_bytes()
            need(len(content) <= 1_000_000, "size")
            need(not any(isinstance(t, (yaml.tokens.AliasToken, yaml.tokens.AnchorToken))
                         for t in yaml.scan(content)), "alias")
            docs[filename] = yaml.load(content, Loader=UniqueLoader)
            need(isinstance(docs[filename], dict), filename)
        except (OSError, yaml.YAMLError, RecursionError, UnicodeError):
            raise ReviewFailure(filename) from None
    return docs


def fingerprint(docs):
    """Hash the canonical document values in template order."""
    need(set(docs) == set(FILES), "files")
    body = yaml.safe_dump({file: docs[file] for file in FILES}, sort_keys=True, allow_unicode=True)
    return hashlib.sha256(body.encode()).hexdigest()


def required(item, *fields):
    need(isinstance(item, dict), "mapping")
    for field in fields:
        value = item.get(field)
        need(isinstance(value, str) and value.strip(), field)


def strings(row, field):
    values = row.get(field)
    need(isinstance(values, list) and values and
         all(isinstance(value, str) and value.strip() for value in values), field)
    return values


def index(row, group):
    rows = row.get(group)
    need(isinstance(rows, list) and rows, group)
    mapped = {}
    for entry in rows:
        required(entry, "id", "title")
        ident = entry["id"]
        need(re.fullmatch(r"[a-zA-Z0-9_-]+", ident) and ident not in mapped, "duplicate or invalid id")
        mapped[ident] = entry
    return mapped


def validate(docs, *, delivered=False):
    """Additional deterministic checks shared by review and handoff."""
    need(set(docs) == set(FILES) and all(isinstance(d, dict) for d in docs.values()), "files")
    profile, brief, arch, board = (docs[name] for name in FILES)
    required(profile, "id", "destination")
    need(type(profile.get("version")) is int and profile["version"] == 1, "version")
    need(profile["destination"] in ("local", "github-private"), "destination")
    variant = profile.get("blueprint")
    required(variant, "rationale")
    need(set(variant) <= {"rationale", "research_questions", "architecture_checks",
                          "verification_checks", "required_gates"}, "override")
    gates = variant.get("required_gates", GATES)
    need(isinstance(gates, list) and all(isinstance(v, str) for v in gates)
         and sorted(gates) == sorted(GATES), "shared gates")
    for field in ("architecture_checks", "verification_checks"):
        strings(variant, field)
    required(brief, "audience", "problem", "first_scenario")
    strings(brief, "success_criteria")
    strings(arch, "data_flow")
    milestones = index(board, "milestones")
    issues = index(board, "issues")
    for mid, row in milestones.items():
        strings(row, "exit_criteria")
        need(any(task.get("milestone") == mid for task in issues.values()), "empty milestone")
    graph = {}
    for ident, task in issues.items():
        required(task, "milestone", "status")
        need(task["milestone"] in milestones and task["status"] in STATUSES, "milestone or status")
        need(type(task.get("visual")) is bool, "visual")
        deps = task.get("depends_on")
        need(isinstance(deps, list) and all(isinstance(i, str) and i in issues for i in deps)
             and len(deps) == len(set(deps)), "dependency")
        graph[ident] = deps
        strings(task, "acceptance")
    try:
        tuple(TopologicalSorter(graph).static_order())
    except CycleError:
        raise ReviewFailure("cycle") from None
    if profile["destination"] == "local":
        need(profile.get("repository") is None and profile.get("board") is None and
             all(r.get("url") is None for r in [*milestones.values(), *issues.values()]), "local references")
    elif delivered:
        raise ReviewFailure("live private readback required")
    if delivered:
        strings(arch, "review_evidence")
    return issues


@dataclass(frozen=True)
class Review:
    digest: str
    first: str


def assess(docs, *, delivered=False):
    """Check planning readiness only. A passing result confers no owner permissions."""
    issues = validate(docs, delivered=delivered)
    _, _, arch, _ = (docs[name] for name in FILES)
    for field in ("assumptions", "costs", "risks", "test_strategy"):
        strings(arch, field)
    for group, fields in (("components", ("name", "responsibility")),
                          ("interfaces", ("source", "target", "contract")),
                          ("decisions", ("choice", "reason", "alternative", "tradeoff"))):
        rows = arch.get(group)
        need(isinstance(rows, list) and rows, group)
        for row in rows:
            required(row, *fields)
    names = {part["name"] for part in arch["components"]}
    need(len(names) == len(arch["components"]), "component")
    for edge in arch["interfaces"]:
        need(edge["source"] in names and edge["target"] in names, "interface")
    for task in issues.values():
        for criterion in task["acceptance"]:
            need(re.search(r"\bgiven\b.+\bwhen\b.+\bthen\b.+", criterion, re.I | re.S), "observable criterion")
    candidates = [i for i, t in issues.items() if t["status"] in ("Ready", "Backlog")
                  and all(issues[j]["status"] == "Done" for j in t["depends_on"])]
    need(candidates, "no unblocked candidate")
    return Review(fingerprint(docs), min(candidates, key=lambda i: issues[i]["status"] != "Ready"))
