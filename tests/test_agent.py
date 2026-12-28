import json
from unittest.mock import patch
from schemas import Resume
from services.profiles import save_profile, local_candidate_id
from agent.tools import build_tools
from agent.graph import respond

def test_graph_builds_without_network(monkeypatch):
    import agent.graph as graph
    monkeypatch.setattr(graph,"GROQ_API_KEY","test-key")
    assert graph.build_graph("local-candidate") is not None

def test_tools_bound_to_candidate(db):
    cid = local_candidate_id()
    save_profile(cid,Resume(personal={"name":"Ada"},skills=["Python"]))
    save_profile("other",Resume(personal={"name":"Other"},skills=["Rust"]))
    tools = {t.name:t for t in build_tools(cid)}
    profile = tools["get_candidate_profile"]
    assert "candidate_id" not in profile.args
    assert json.loads(profile.invoke({}))["skills"] == ["Python"]
    with patch("agent.tools.recommend",return_value=[]) as recommend:
        assert json.loads(tools["recommend_jobs"].invoke({"query":"Python"})) == []
        recommend.assert_called_once()
        assert recommend.call_args.args[0] == cid

def test_graceful_tool_failure(db):
    tool = next(t for t in build_tools("x") if t.name == "recommend_jobs")
    with patch("agent.tools.recommend",side_effect=RuntimeError("secret")):
        out = tool.invoke({})
    assert "secret" not in out and "error" in json.loads(out)
    assert "Configure" in respond(None,[],"hello")[0]
