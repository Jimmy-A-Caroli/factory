"""Exercise intake without writing a product, calling GitHub or persisting chat."""
import pytest

from scripts.bootstrap import discover


def brief():
    return dict(audience="Households", problem="Incompatible prices",
                first_scenario="Rank comparable offers and explain exclusions",
                data="Three synthetic offers", exclusions="No scraping or checkout",
                constraints="No spend", variant="SKU and pack size", currency="EUR",
                cadence="Daily snapshot")


def ask(**changes):
    values = dict(origin="direct", intent="idea", text="@Factory compare prices",
                  project_id="p", request_id="q", answers=brief())
    return discover(**(values | changes))


@pytest.mark.parametrize("text", ["@Factory compare", "$factory compare", "/factory", "/f"])
def test_profile_is_a_proposal(text):
    result = ask(text=text)
    assert result["pending"] == "creation" and result["effects"] == []
    assert result["brief"] == brief()
    assert set(result["checks"]) == {"variant", "currency", "cadence"}
    assert all(brief()[k] in value for k, value in result["checks"].items())
    assert result["profile"]["name"] and result["profile"]["rationale"]


@pytest.mark.parametrize("text", ["Quoted @Factory example", "`@Factory plan`", "@FactoryMore", "/foo"])
def test_non_commands(text):
    assert ask(text=text) == {"outcome": "ignored", "effects": []}


@pytest.mark.parametrize("origin", ["issue", "file", "quote", "code", "label"])
def test_indirect_trigger(origin):
    assert ask(origin=origin)["outcome"] == "ignored"


def test_inquiry_and_missing_information():
    assert ask(intent="question", text="@Factory what is adoption?") == {
        "outcome": "research", "effects": []}
    empty = ask(answers={})
    assert empty["outcome"] == "clarify" and "pending" not in empty
    assert empty["effects"] == [] and "audience" in empty["missing"]
    missing = ask(answers=brief() | {"variant": " ", "currency": None})
    assert missing["missing"] == ["variant", "currency"]
    resumed = ask(previous=missing, answers={"variant": "GTIN", "currency": "USD"})
    assert resumed["pending"] == "creation"
    assert resumed["brief"]["cadence"] == brief()["cadence"]
    assert resumed["brief"]["variant"] == "GTIN"
    assert "USD" in resumed["checks"]["currency"]
    assert missing["brief"].get("currency") is None


def test_resume_never_crosses_request_or_project():
    partial = ask(answers={"problem": "synthetic"})
    for field in ("project_id", "request_id"):
        with pytest.raises(ValueError, match="identity"):
            ask(**{field: "different"}, previous=partial, answers={})
    with pytest.raises(ValueError, match="field"):
        ask(answers={"approval": "approved"})
