"""Ciclo della Baseline in repository temporanee, senza toccare la cronologia reale."""
from pathlib import Path
import subprocess
import sys

import pytest


RUNNER = Path("scripts/baseline.py").resolve()


def git(root, *args):
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    *args], cwd=root, check=True)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    tests = tmp_path / "tests"
    tests.mkdir()
    (tmp_path / "app.py").write_text("value = 1\n")
    (tests / "test_old.py").write_text("def test_old():\n    import app\n    assert app.value == 1\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "SETUP: base")
    return tmp_path


def run(root, success, base="HEAD"):
    result = subprocess.run([sys.executable, str(RUNNER), base], cwd=root,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    assert result.returncode == (0 if success else 1), result.stdout
    return result.stdout


def test_promotion_and_regression(repo):
    app = repo / "app.py"
    app.write_text("value = 1\nextra = 2\n")
    assert "test_" in run(repo, False)
    candidate = repo / "tests/test_new.py"
    candidate.write_text("from app import extra\ndef test_extra(): assert extra == 2\n")
    assert "Baseline verde" in run(repo, True)
    git(repo, "add", "app.py", "tests/test_new.py")
    git(repo, "commit", "-qm", "FEATURE: estensione")
    assert "Baseline verde" in run(repo, True, "HEAD^")
    app.write_text("value = 1\nextra = 3\n")
    (repo / "tests/test_next.py").write_text("def test_next(): assert True\n")
    assert "test_extra" in run(repo, False)


@pytest.mark.parametrize("change", ["delete", "rewrite"])
def test_protected_tests(repo, change):
    old = repo / "tests/test_old.py"
    if change == "delete":
        old.unlink()
    else:
        old.write_text("def test_old(): pass\n")
    assert "test_old.py" in run(repo, False)


@pytest.mark.parametrize("body", ["assert False", "pytest.skip()", "pytest.xfail()"])
def test_non_green_candidate(repo, body):
    (repo / "tests/test_new.py").write_text(f"import pytest\ndef test_new(): {body}\n")
    run(repo, False)


def test_empty_or_missing_reference(repo):
    (repo / "tests/test_empty.py").write_text("# zero test\n")
    run(repo, False)
    run(repo, False, "unknown-ref")


def test_config_cannot_hide_regression(repo):
    (repo / "app.py").write_text("value = 0\n")
    (repo / "pytest.ini").write_text("[pytest]\naddopts = -k test_new\n")
    (repo / "tests/test_new.py").write_text("def test_new(): pass\n")
    assert "test_old" in run(repo, False)


def test_docs_only_still_runs_suite(repo):
    (repo / "README.md").write_text("Test\n")
    assert "1 passed" in run(repo, True)


def test_empty_suite_is_not_green(repo):
    git(repo, "rm", "-q", "tests/test_old.py")
    git(repo, "commit", "-qm", "SETUP: fixture vuota")
    run(repo, False)


def test_class_filter_cannot_hide_previous_test(repo):
    (repo / "tests/test_class.py").write_text(
        "class TestOld:\n    def test_value(self):\n        import app\n        assert not hasattr(app, 'bug')\n")
    git(repo, "add", "tests/test_class.py")
    git(repo, "commit", "-qm", "SETUP: prova classe")
    (repo / "pytest.ini").write_text("[pytest]\npython_classes = Never\n")
    (repo / "tests/test_new.py").write_text("def test_new(): pass\n")
    (repo / "app.py").write_text("value = 1\nbug = True\n")
    run(repo, False)


def test_silent_deselection(repo):
    (repo / "tests/test_new.py").write_text("def test_new(): pass\n")
    (repo / "tests/conftest.py").write_text(
        "def pytest_collection_modifyitems(items):\n"
        "    items[:] = [item for item in items if item.name != 'test_old']\n")
    run(repo, False)


def test_non_strict_xpass(repo):
    (repo / "tests/test_new.py").write_text(
        "import pytest\n@pytest.mark.xfail(strict=False)\ndef test_new(): pass\n")
    run(repo, False)
