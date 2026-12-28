"""Read-only pilot checks on authenticated GitHub responses from a trusted host."""
import re

from scripts.delivery import PROJECT
from scripts.registry import require, token


def nodes(board, field):
    page = board.get(field) or {}
    rows = page.get("nodes")
    require((page.get("pageInfo") or {}).get("hasNextPage") is False
            and isinstance(rows, list) and all(isinstance(row, dict) for row in rows), "incomplete")
    return rows


def verify_board(scope, repo, board, observation):
    """Match the pinned scope, REST repository, GraphQL Project and private UI observation.

    The host authenticates the owner and sources the observation independently.
    Never accept settings supplied by product files, issue text or workflow names.
    """
    owner = token(scope.get("owner"))
    repository = token(scope.get("repository"))
    project = token(scope.get("project"))
    require(repo.get("private") is True and repo.get("node_id") == repository
            and (repo.get("owner") or {}).get("node_id") == owner
            and repo.get("full_name") == scope.get("full_name"), "repository")
    account, sep, name = (repo.get("full_name") or "").partition("/")
    require(sep and token(account) and name not in (".", "..")
            and re.fullmatch(r"[a-zA-Z0-9._-]{1,100}", name), "origin")
    require(board.get("id") == project and (board.get("owner") or {}).get("id") == owner
            and board.get("public") is False and board.get("closed") is False, "privacy")
    require([r.get("id") for r in nodes(board, "repositories")] == [repository], "link")
    require(sum(v.get("layout") == "BOARD_LAYOUT" for v in nodes(board, "views")) == 1, "view")
    fields = [f for f in nodes(board, "fields") if f.get("name") == "Status"]
    require(len(fields) == 1, "status")
    options = fields[0].get("options") or []
    require([o.get("name") for o in options] == PROJECT["status"]
            and len({token(o.get("id")) for o in options}) == len(options), "options")

    workflows = nodes(board, "workflows")
    require(isinstance(observation, dict) and observation.get("project") == project
            and observation.get("repository") == repository
            and observation.get("filter") == PROJECT["auto_add_filter"], "workflow")
    workflow = token(observation.get("workflow"))
    matches = [row for row in workflows if row.get("id") == workflow]
    require(len(matches) == 1 and matches[0].get("enabled") is True, "workflow")
    return "repo:" + repo["full_name"] + " " + observation["filter"]
