"""Only synthetic API responses. No GitHub writes or project access."""
from copy import deepcopy

import pytest

from m2_support import Blocked
from scripts.delivery import PROJECT
from scripts.private_board import verify_board


def page(*rows):
    return {"nodes": list(rows), "pageInfo": {"hasNextPage": False}}


def example():
    repo = dict(node_id="R", full_name="owner/example", private=True, owner=dict(node_id="U"))
    workflow = dict(id="W", name="Auto-add to project", enabled=True)
    board = dict(id="P", owner=dict(id="U"), public=False, closed=False,
                 repositories=page(dict(id="R")), views=page(dict(layout="BOARD_LAYOUT")),
                 fields=page(dict(name="Status", options=[dict(name=s, id=str(i))
                                                         for i, s in enumerate(PROJECT["status"])])),
                 workflows=page(workflow))
    receipt = dict(owner="U", repository="R", project="P", full_name="owner/example")
    evidence = dict(project="P", workflow="W", repository="R", filter="is:issue is:open")
    return receipt, repo, board, evidence


def test_bind_owner_observation_to_enabled_workflow():
    args = example()
    before = deepcopy(args)
    assert verify_board(*args) == "repo:owner/example is:issue is:open"
    assert args == before
    scope, repo, board, proof = args
    scope["full_name"] = repo["full_name"] = "owner/example.app"
    assert verify_board(scope, repo, board, proof).startswith("repo:owner/example.app ")


@pytest.mark.parametrize("change", [
    {"project": "other"}, {"workflow": "other"}, {"repository": "other"},
    {"filter": "is:issue"}, {"filter": "is:pr is:open"}, {"filter": "is:issue is:open label:skip"},
])
def test_unrelated_or_incomplete_owner_observation(change):
    scope, repo, board, proof = example()
    with pytest.raises(Blocked, match="workflow"):
        verify_board(scope, repo, board, proof | change)


def test_enabled_name_and_existing_items_do_not_prove_filter():
    scope, repo, board, _ = example()
    board["items"] = {"totalCount": 3}
    with pytest.raises(Blocked, match="workflow"):
        verify_board(scope, repo, board, None)


@pytest.mark.parametrize("change", ["disabled", "missing", "ambiguous", "unlinked", "other",
                                     "public", "partial", "wrong_view", "statuses", "transferred"])
def test_authenticated_readback_must_match(change):
    scope, repo, board, proof = example()
    workflows = board["workflows"]["nodes"]
    if change == "disabled":
        workflows[0]["enabled"] = False
    elif change == "missing":
        workflows.clear()
    elif change == "ambiguous":
        workflows.append(workflows[0])
    elif change == "unlinked":
        board["repositories"] = page()
    elif change == "other":
        repo["full_name"] = "owner/other"
    elif change == "public":
        board["public"] = True
    elif change == "partial":
        board["workflows"]["pageInfo"]["hasNextPage"] = True
    elif change == "wrong_view":
        board["views"] = page(dict(layout="TABLE_LAYOUT"))
    elif change == "statuses":
        board["fields"]["nodes"][0]["options"].pop()
    else:
        repo["owner"]["node_id"] = "other"
    with pytest.raises(Blocked):
        verify_board(scope, repo, board, proof)
