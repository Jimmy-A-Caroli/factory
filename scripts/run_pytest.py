"""Run one Baseline group and account for every collected test before filtering."""
from collections import Counter
from pathlib import Path
import sys

import pytest


class Audit:
    def __init__(self):
        self.files = set()
        self.collected = Counter()
        self.passed = Counter()

    def pytest_itemcollected(self, item):
        self.files.add(item.path.resolve())
        self.collected[item.nodeid] += 1

    def pytest_runtest_logreport(self, report):
        if report.when == "call" and report.passed and not hasattr(report, "wasxfail"):
            self.passed[report.nodeid] += 1


def main(files):
    # Match "python -m pytest" for imports from the checkout being tested.
    sys.path.insert(0, str(Path.cwd()))
    audit = Audit()
    status = pytest.main([
        "-q", "--strict-markers", "-o", "addopts=", "-o", "python_functions=test_*",
        "-o", "python_classes=Test*", "-o", "xfail_strict=true", *files
    ], plugins=[audit])
    if status:
        return status
    absent = {Path(file).resolve() for file in files} - audit.files
    if absent or not audit.collected or audit.passed != audit.collected:
        print("Files without tests:", sorted(map(str, absent)))
        print("Omitted or unsuccessful tests:", sorted(audit.collected - audit.passed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
