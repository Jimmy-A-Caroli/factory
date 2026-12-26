"""Check the exact scope of the owner-approved M1 translation."""
from pathlib import Path
import runpy


baseline = runpy.run_path("scripts/baseline.py")


def test_only_pinned_m1_files_can_migrate(tmp_path, monkeypatch):
    original = Path("tests/test_factory.py")
    content = original.read_bytes()
    monkeypatch.chdir(tmp_path)
    original.parent.mkdir()
    original.write_bytes(content)
    approved = baseline["approved_translations"]
    git = baseline["git"]

    def fake_git(*args):
        if args[0] == "rev-parse":
            return baseline["M1_TEST_TREE"] if args[1] == "m1:tests" else "new-tree"
        return git(*args)

    monkeypatch.setitem(approved.__globals__, "git", fake_git)
    assert approved("m1", {original}) == {original}
    assert approved("later", {original}) == set()
    original.write_bytes(content + b"# unexpected change\n")
    assert approved("m1", {original}) == set()
    original.unlink()
    assert approved("m1", {original}) == set()
