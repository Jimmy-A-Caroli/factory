"""Check candidate tests and the cumulative suite against a Git revision."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


def git(*args):
    return subprocess.check_output(["git", *args], text=True)


def paths(*args):
    return {Path(name) for name in git(*args).split("\0") if name}


def is_test(path):
    return path.match("test_*.py") and path.parts[0] == "tests"


def run_tests(label, targets):
    print(f"--- {label}", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "results.xml"
        result = subprocess.run(
            [sys.executable, "-X", f"pycache_prefix={tmp}/cache", "-m", "pytest",
             "-q", "--strict-markers", "-o", "addopts=", "-o", "python_functions=test_*",
             "-o", "xfail_strict=true", "--junitxml", str(report), *targets],
            env={**os.environ, "PYTEST_ADDOPTS": "", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
        )
        if result.returncode or not report.is_file():
            raise ValueError(f"{label} fallita o senza test")
        cases = ET.parse(report).findall(".//testcase")
        if not cases or any(case.find("skipped") is not None for case in cases):
            raise ValueError(f"{label} incompleta, test saltati o xfail")


def check(base):
    if git("rev-parse", "--show-prefix").strip():
        raise ValueError("Avvia dalla radice della repository")
    ref = git("rev-parse", "--verify", "--end-of-options", base + "^{commit}").strip()
    previous = paths("ls-tree", "-r", "-z", "--name-only", ref, "--", "tests")
    changed = paths("diff", "--no-renames", "--name-only", "-z", ref, "--")
    changed |= paths("ls-files", "-z", "--others", "--exclude-standard")
    protected = previous & changed
    if protected:
        raise ValueError("Baseline modificata: " + ", ".join(map(str, sorted(protected))))
    candidates = sorted(p for p in changed if is_test(p) and p.is_file())
    code = [p for p in changed if p.parts[0] not in {"tests", "memory"}
            and (p.suffix != ".md" or p.parts[0] in {"workers", "skills"})]
    if code and not candidates:
        raise ValueError("Aggiungi i test della proposta in tests/test_<task>.py")
    print(f"Base {ref} · {len(candidates)} nuovi file di test", flush=True)
    for path in candidates:
        run_tests(f"Proposta {path}", [path])
    suite = sorted(p for p in previous if is_test(p)) + candidates
    if not suite:
        raise ValueError("Nessun file tests/test_*.py")
    run_tests("Baseline completa", suite)
    print("Baseline verde")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: python scripts/baseline.py REVISIONE_BASE")
    try:
        check(sys.argv[1])
    except (OSError, ValueError, subprocess.CalledProcessError, ET.ParseError) as error:
        sys.exit(f"Baseline bloccata: {error}")
