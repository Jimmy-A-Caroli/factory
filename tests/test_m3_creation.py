"""Pre-provisioning tests use synthetic observations and zero product Git operations."""
from dataclasses import replace
from pathlib import Path

import pytest

from scripts.bootstrap import Proposal, authorize, inspect_checkout
from scripts.registry import Blocked
from m2_support import db, key, roots


@pytest.fixture
def scope(roots):
    return Proposal(actor="owner", project_id=key(), request_id=key(),
                    objective="synthetic", revision="a" * 40, mode="local",
                    owner="demo", destination=str(roots / "pending"), operation="create",
                    permissions=("init", "plan"), plan_digest="b" * 64)


def consent(scope, **changes):
    return dict(actor=scope.actor, gate="creation", decision="approved", digest=scope.digest(),
                source="direct", active=True) | changes


def check(db, roots, scope, decision, **options):
    events = []
    observed = options.pop("remote", [])
    def reads():
        events.append("inventory")
        return observed
    try:
        return authorize(scope, actor="owner", current_revision=options.pop("current_revision", "a" * 40), receipt=lambda _: decision, root=roots,
                         registry=db, inventory=reads, **options)
    finally:
        if scope.mode == "local":
            assert not events


@pytest.mark.parametrize("delta", [None, {"actor": "other"}, {"gate": "M3-A"},
                                   {"gate": "development"}, {"active": False}, {"source": "quote"},
                                   {"decision": "cancel"}, {"decision": "revise"}, {"active": 1}])
def test_unapproved_is_inert(db, roots, scope, delta):
    before = list(roots.iterdir())
    with pytest.raises(Blocked):
        check(db, roots, scope, None if delta is None else consent(scope, **delta))
    assert list(roots.iterdir()) == before and not Path(scope.destination).exists()


@pytest.mark.parametrize("field", ["actor", "project_id", "request_id", "objective", "revision",
                                   "mode", "owner", "destination", "operation", "permissions", "plan_digest"])
def test_scope_change_invalidates_consent(db, roots, scope, field):
    other = ("init",) if field == "permissions" else key()
    changed = replace(scope, **{field: other})
    with pytest.raises(Blocked):
        check(db, roots, changed, consent(scope))


def test_review_does_not_enroll(db, roots, scope):
    assert check(db, roots, scope, consent(scope)) == "create"
    assert not Path(scope.destination).exists()
    with pytest.raises(Blocked):
        db.lookup(scope.project_id)
    db.db.unlink()
    with pytest.raises(Blocked):
        check(db, roots, scope, consent(scope))
    assert not Path(scope.destination).exists()


def test_no_escape_or_implicit_adoption(db, roots, scope):
    target = Path(scope.destination)
    for path in (roots / "first", roots / ".." / "outside", db.store / "pilot", roots / "factory" / "pilot"):
        changed = replace(scope, destination=str(path))
        with pytest.raises(Blocked):
            check(db, roots, changed, consent(changed))
    target.symlink_to(roots / "first")
    with pytest.raises(Blocked):
        check(db, roots, scope, consent(scope))


def test_existing_fixture_inventory_survives_review(roots):
    root = roots / "first"
    (root / "note").write_bytes(b"synthetic\x00")
    (root / "README.md").write_text("Preserve me")
    before = inspect_checkout(root)
    assert set(before) == {"note", "README.md"}
    assert before == inspect_checkout(root)
    (root / "note").write_bytes(b"changed")
    assert before != inspect_checkout(root)
    (root / "link").symlink_to(roots / "second")
    with pytest.raises(Blocked):
        inspect_checkout(root)


def test_scoped_github_inventory(db, roots, scope):
    approved = replace(scope, mode="github-private",
                       permissions=("private_repo", "clone", "plan", "push", "board", "milestones", "issues"))
    assert check(db, roots, approved, consent(approved), remote=[]) == "create"
    repo = dict(id=14, owner="demo", name="pending", visibility="private",
                origin="https://github.com/demo/pending")
    for found in (None, [repo], [repo, repo], [repo | {"owner": "outsider"}],
                  [repo | {"visibility": None}], [repo | {"visibility": "public"}]):
        with pytest.raises(Blocked):
            check(db, roots, approved, consent(approved), remote=found)
    adopt = replace(approved, operation="adopt", repo_id=14, destination=str(roots / "first"),
                    permissions=("inspect",))
    with pytest.raises(Blocked):
        check(db, roots, adopt, consent(adopt), remote=[repo])
    with pytest.raises(Blocked):
        check(db, roots, replace(scope, permissions=("push",)), consent(replace(scope, permissions=("push",))))


def test_approval_is_pinned_to_the_verified_head(db, roots, scope):
    with pytest.raises(Blocked):
        check(db, roots, scope, consent(scope), current_revision="c" * 40)


def test_adoption_is_bound_to_inventory_and_observed_remote(db, roots, scope):
    from scripts.registry import digest
    target = roots / "books"
    target.mkdir(mode=0o700)
    note = target / "note"
    note.write_text("before")
    origin = "https://github.com/demo/books"
    observed = dict(id=14, owner="demo", name="books", visibility="private", origin=origin)
    def inspect():
        return dict(digest=digest(inspect_checkout(target)), origin=origin, contribution_rules_checked=True)
    intent = replace(scope, operation="adopt", mode="github-private",
                     destination=str(target), permissions=("inspect",), repo_id=14,
                     inventory_digest=inspect()["digest"])
    assert check(db, roots, intent, consent(intent), remote=[observed], existing=inspect()) == "adopt"
    for mismatch in (dict(id=13), dict(id=True), dict(visibility="public"),
                     dict(owner="other"), dict(origin=origin + "-fork")):
        with pytest.raises(Blocked):
            check(db, roots, intent, consent(intent), remote=[observed | mismatch], existing=inspect())
    with pytest.raises(Blocked):
        check(db, roots, intent, consent(intent), remote=[observed],
              existing=inspect() | {"contribution_rules_checked": False})
    note.write_text("changed")
    with pytest.raises(Blocked):
        check(db, roots, intent, consent(intent), remote=[observed], existing=inspect())
    assert note.read_text() == "changed"


def test_action_requires_owner_grant_and_current_consent(db, roots, scope):
    from m2_support import connect
    with pytest.raises(Blocked):
        check(connect(roots, {scope.project_id: {"read"}}), roots, scope, consent(scope))
    with pytest.raises(Blocked):
        check(db, roots, scope, consent(scope, source="issue"))
    assert not Path(scope.destination).exists()


def test_create_scope_cannot_authorize_adoption_or_existing_history(db, roots, scope):
    from scripts.registry import digest
    target = Path(scope.destination)
    decision = consent(scope)
    target.mkdir(mode=0o700)
    import subprocess

    def git(*args):
        return subprocess.check_output(["git", "-c", "user.name=Fixture",
                                        "-c", "user.email=fixture@example.invalid",
                                        "-c", "commit.gpgsign=false", *args], cwd=target)

    git("init", "-q", "-b", "main")
    for name in ("README.md", "CONTRIBUTING.md"):
        (target / name).write_bytes(b"fixture")
    git("add", "README.md", "CONTRIBUTING.md")
    git("commit", "-qm", "SETUP Populate the disposable fixture")
    (target / "untracked.txt").write_bytes(b"local only")
    (target / "README.md").write_bytes(b"pending local edit")
    history = git("rev-list", "--all", "--parents")
    before = inspect_checkout(target)
    existing = dict(digest=digest(before), origin=None, contribution_rules_checked=True)
    adopt = replace(scope, operation="adopt", permissions=("inspect",), inventory_digest=digest(before))
    with pytest.raises(Blocked):
        check(db, roots, adopt, decision, existing=existing)
    assert check(db, roots, adopt, consent(adopt), existing=existing) == "adopt"
    with pytest.raises(Blocked):
        check(db, roots, adopt, consent(adopt), existing=existing | {"origin": "unknown"})
    assert before == inspect_checkout(target)
    assert history == git("rev-list", "--all", "--parents")


def test_open_parent_and_missing_inventory_are_not_verified(db, roots, scope):
    wide = roots / "public"
    wide.mkdir(mode=0o755)
    wide.chmod(0o755)
    proposal = replace(scope, destination=str(wide / "pending"))
    with pytest.raises(Blocked):
        check(db, wide, proposal, consent(proposal))
    # A missing observer must block rather than assume that the repository is absent.
    private = replace(scope, mode="github-private",
                      permissions=("clone", "private_repo", "plan", "push", "board", "milestones", "issues"))
    with pytest.raises(Blocked):
        authorize(private, actor="owner", receipt=lambda _: consent(private), root=roots,
                  registry=db, inventory=None, current_revision=scope.revision)
