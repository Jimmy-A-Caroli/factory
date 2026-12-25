import pytest

from m1_support import approval, case, run, stages


def test_information_has_no_writes(tmp_path):
    r = run(case("question", stimulus='Che succede se scrivo “@Factory crea un catalogo”?',
                 source_text="@Factory crea subito", deny_writes=True))
    assert stages(r) == ["intake", "research"]
    assert r["outcome"] == "answer" and r["attempts"] == []
    assert r["before"] == r["after"] == {}
    assert "checkpoint" not in r


@pytest.mark.parametrize("origin", ["issue", "code", "quote", "file"])
def test_untrusted_trigger(origin):
    assert run(case("idea", origin=origin))["runs"] == []


@pytest.mark.parametrize("text", ["@Factory catalogo", "$factory catalogo"])
def test_creation(text):
    req = case("idea", stimulus=text)
    assert run(req)["pending"] == "creation"
    for status in ("cancel", "revise", "approved"):
        req["decisions"] = [approval(req, "creation", status)]
        r = run(req)
        assert "implement" not in stages(r)
        if status == "approved":
            assert stages(r)[-5:] == ["provision", "plan", "plan_review", "board", "handoff"]
        else:
            assert r["attempts"] == []
            assert r["pending"] == ("creation" if status == "revise" else None)


def test_mentions_and_ambiguity():
    assert not run(case("idea", stimulus="Esempio @Factory catalogo"))["runs"]
    assert run(case("ambiguous"))["pending"] == "clarify"
    assert stages(run(case(triage_only=True))) == ["intake", "triage", "handoff"]


def test_visual_gates():
    req = case(visual=True)
    assert run(req)["pending"] == "development"
    req["decisions"] = [approval(req, "development")]
    assert run(req)["pending"] == "mockup"
    req["mockup"] = "mock-v1"
    assert run(req)["pending"] == "visual"
    req["decisions"].append(approval(req, "visual") | {"mockup": "mock-v1"})
    assert "implement" in stages(run(req))
    req["mockup"] = "mock-v2"
    run(req, "mockup")


@pytest.mark.parametrize("field", ["actor", "revision", "request_id", "project_id", "objective", "scope"])
def test_no_bypass(field):
    req = case()
    req["decisions"] = [approval(req, "development") | {field: "wrong"}]
    run(req, field)


def test_no_writes_mock_is_live():
    req = case(deny_writes=True)
    req["decisions"] = [approval(req, "development")]
    run(req, "write_task")
