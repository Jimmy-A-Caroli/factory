import json
from pathlib import Path

from jsonschema import Draft202012Validator
import pytest
from referencing import Registry, Resource
import yaml

from conftest import change, rejected


def test_inventory():
    inventory = yaml.safe_load(Path("workflow/compatibility.yaml").read_text())
    assert inventory["upstream"]["version"] == "0.2.0"
    assert {"factory", "workers", "workflow", "templates", "profiles", "skills"} <= inventory["families"].keys()
    for row in inventory["families"].values():
        assert all(row[field] for field in ("path", "schema", "owner", "version", "changes", "compatibility"))


def test_offline_warp_schemas():
    schemas = {}
    registry = Registry()  # No HTTP retrieval.
    for path in Path("vendor/warp").glob("*.schema.json"):
        schema = json.loads(path.read_text())
        Draft202012Validator.check_schema(schema)
        schemas[path.name] = schema
        registry = registry.with_resource(path.name, Resource.from_contents(schema))
    factory = yaml.safe_load(Path("factory.yaml").read_text())
    Draft202012Validator(schemas["factory.schema.json"], registry=registry).validate(factory)
    worker = Draft202012Validator(schemas["worker.schema.json"], registry=registry)
    for path in Path("workers").glob("*/worker.md"):
        worker.validate(yaml.safe_load(path.read_text().split("---", 2)[1]))


@pytest.mark.parametrize("remove", [True, False])
def test_schema_integrity(checkout, remove):
    name = "vendor/warp/common.schema.json"
    if remove:
        (checkout / name).unlink()
    else:
        (checkout / name).write_text("{}")
    rejected(checkout, "workflow/compatibility.yaml", name)


def test_wrong_version(checkout):
    change(checkout, "factory.yaml", lambda f: f.update(schemaVersion="0.1"))
    rejected(checkout, "factory.yaml", "0.1")
