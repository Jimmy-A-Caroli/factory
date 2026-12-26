"""Disposable owner-only storage and offline repository facts."""
from pathlib import Path
import tempfile
import uuid

import pytest

from scripts.registry import Registry, Blocked


def key():
    return uuid.uuid4().hex


@pytest.fixture
def roots():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        for name in ("store", "outbox", "backups", "factory", "first", "second"):
            (base / name).mkdir(mode=0o700)
        yield base


def connect(base, grants=None, initialize=False):
    return Registry(base / "store", base / "outbox", base / "backups",
                    [base / "factory", base / "first", base / "second"],
                    grants=grants, initialize=initialize)


@pytest.fixture
def db(roots):
    return connect(roots, initialize=True)


def local(base, name="first"):
    return dict(path=str(base / name), mode="local", name="demo")
