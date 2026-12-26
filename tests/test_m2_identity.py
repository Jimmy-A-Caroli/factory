import pytest
from m2_support import Blocked, connect, db, key, local, roots


def test_same_name_and_denied_access(db, roots):
    a, b = key(), key()
    db.register(a, local(roots), consent="create")
    db.register(b, local(roots, "second"), consent="create")
    reader = connect(roots, {a: {"read"}})
    assert reader.lookup(a)["path"] == str(roots / "first")
    assert db.lookup(b)["name"] == reader.lookup(a)["name"]
    for action in (lambda: reader.lookup(b), lambda: reader.lookup(None),
                   lambda: reader.archive(a, 1), lambda: reader.register(a, local(roots), consent="create"),
                   lambda: connect(roots, {}).lookup(a)):
        with pytest.raises(Blocked):
            action()


@pytest.mark.parametrize("kind", ["permissions", "alias", "checkout", "overlap", "sidecar", "schema"])
def test_open_rejected(db, roots, kind):
    store = roots / "store"
    if kind == "permissions":
        store.chmod(0o755)
    elif kind == "alias":
        store.rename(roots / "other")
        store.symlink_to(roots / "other")
    elif kind == "checkout":
        (roots / "factory" / ".git").mkdir()
        store.rename(roots / "factory" / "store")
        roots = roots / "factory"
    elif kind == "overlap":
        (roots / "backups").rename(store / "backups")
        (roots / "backups").symlink_to(store / "backups")
    elif kind == "sidecar":
        (store / "registry.db-wal").symlink_to(roots / "factory" / "file")
    else:
        import sqlite3
        with sqlite3.connect(store / "registry.db") as con:
            con.execute("PRAGMA user_version=999")
    with pytest.raises(Blocked):
        connect(roots)
