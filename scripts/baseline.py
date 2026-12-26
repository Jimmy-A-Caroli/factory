"""Check candidate tests and the cumulative suite against a Git revision."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile


def git(*args):
    return subprocess.check_output(["git", *args], text=True)


def paths(*args):
    return {Path(name) for name in git(*args).split("\0") if name}


def is_test(path):
    return path.match("test_*.py") and path.parts[0] == "tests"


def run_tests(label, targets):
    print(f"--- {label}", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        result = subprocess.run(
            [sys.executable, "-X", f"pycache_prefix={tmp}/cache",
             Path(__file__).with_name("run_pytest.py"), *targets],
            env={**os.environ, "PYTEST_ADDOPTS": "", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
        )
        if result.returncode:
            raise ValueError(f"{label} failed or contained no tests")


# Issue #20. Only the original M1 test tree can migrate to these exact English files.
M1_TEST_TREE = "9c4dee5a6e718cedfda983aec566b2a6f845af9b"
ENGLISH_BLOBS = {
    "tests/test_baseline.py": "9c900cc322b8d1ffcb019ffa23dda2b592ff9bf1",
    "tests/test_branching.py": "dec163d2e8bb01ae047d65a0308c884266baa251",
    "tests/test_factory.py": "1534bb40061110dca2eb39c5fb1896179dc093f2",
    "tests/test_m0_references.py": "dafb53d1d70f86f85ba69bf17e426c32e45b9d5e",
    "tests/test_m1_routing.py": "5e72805e3397026420af6d376d73533e8011fdba",
}


def approved_translations(ref, protected):
    if not protected or git("rev-parse", f"{ref}:tests").strip() != M1_TEST_TREE:
        return set()
    return {path for path in protected
            if str(path) in ENGLISH_BLOBS and path.is_file() and not path.is_symlink()
            and git("hash-object", "--no-filters", "--", str(path)).strip() == ENGLISH_BLOBS[str(path)]}


def check(base):
    if git("rev-parse", "--show-prefix").strip():
        raise ValueError("Run from the repository root")
    ref = git("rev-parse", "--verify", "--end-of-options", base + "^{commit}").strip()
    previous = paths("ls-tree", "-r", "-z", "--name-only", ref, "--", "tests")
    changed = paths("diff", "--no-renames", "--name-only", "-z", ref, "--")
    changed |= paths("ls-files", "-z", "--others", "--exclude-standard")
    protected = previous & changed
    migrated = approved_translations(ref, protected)
    protected -= migrated
    if protected:
        raise ValueError("Baseline modified: " + ", ".join(map(str, sorted(protected))))
    candidates = sorted(p for p in changed - previous if is_test(p) and p.is_file())
    code = [p for p in changed if p.parts[0] not in {"tests", "memory"}
            and (p.suffix != ".md" or p.parts[0] in {"workers", "skills"})]
    if code and not candidates:
        raise ValueError("Add candidate tests in tests/test_<task>.py")
    print(f"Base {ref} · {len(candidates)} new test files", flush=True)
    for path in candidates:
        run_tests(f"Candidate {path}", [path])
    suite = sorted(p for p in previous if is_test(p)) + candidates
    if not suite:
        raise ValueError("No files matching tests/test_*.py")
    run_tests("Full Baseline", suite)
    print("Baseline passed")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python scripts/baseline.py BASE_SHA")
    try:
        check(sys.argv[1])
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Baseline blocked: {error}")
