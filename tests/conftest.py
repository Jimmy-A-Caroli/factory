"""One disposable checkout per negative case. Never copy secrets or the task runtime."""
from pathlib import Path
import shutil
import subprocess

import pytest
import yaml


@pytest.fixture
def checkout(tmp_path):
    root = tmp_path / "factory"
    root.mkdir()
    for name in ("factory.yaml", "environment.yml", "scripts", "skills", "templates",
                 "memory", "workers", "workflow", "vendor", ".github", "tests"):
        item = Path(name)
        if item.is_dir():
            shutil.copytree(item, root / name, ignore=shutil.ignore_patterns("__pycache__"))
        elif item.is_file():
            shutil.copy(item, root)
    return root


def change(root, file, mutate):
    path = root / file
    data = yaml.safe_load(path.read_text())
    mutate(data)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))


def rejected(root, file, reference):
    result = subprocess.run(["ruby", "scripts/validate.rb"], cwd=root,
                            text=True, capture_output=True)
    assert result.returncode != 0, f"Accettato {file} {reference}"
    assert file in result.stderr and reference in result.stderr, result.stderr
