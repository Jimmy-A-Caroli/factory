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


def check(base):
    if git("rev-parse", "--show-prefix").strip():
        raise ValueError("Run from the repository root")
    ref = git("rev-parse", "--verify", "--end-of-options", base + "^{commit}").strip()
    previous = paths("ls-tree", "-r", "-z", "--name-only", ref, "--", "tests")
    changed = paths("diff", "--no-renames", "--name-only", "-z", ref, "--")
    changed |= paths("ls-files", "-z", "--others", "--exclude-standard")
    protected = previous & changed
    if protected:
        raise ValueError("Baseline modified: " + ", ".join(map(str, sorted(protected))))
    candidates = sorted(p for p in changed if is_test(p) and p.is_file())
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
    print("Baseline verde")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python scripts/baseline.py BASE_SHA")
    try:
        check(sys.argv[1])
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Baseline blocked: {error}")
