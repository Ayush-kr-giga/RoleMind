from types import SimpleNamespace
from unittest.mock import patch
from schemas import Resume
from services.profiles import local_candidate_id, save_profile
from services.ingestion import upsert_jobs
from services.recommendations import recommend
from providers.jsearch import normalize
from tests.test_ingestion import raw
from agent.tools import build_tools
import json

def test_shared_recommendation_scores(db):
    cid = local_candidate_id()
    save_profile(cid,Resume(personal={"name":"Ada"},skills=["Python"]))
    upsert_jobs([normalize(raw())])
    def retrieve(*args, **kwargs):
        from services.ingestion import active_jobs
        jobs = active_jobs()
        return SimpleNamespace(jobs=jobs, similarities={j.id:.8 for j in jobs})
    with patch("services.recommendations.retrieve",side_effect=retrieve):
        dashboard = recommend(cid)
        tool = next(t for t in build_tools(cid) if t.name=="recommend_jobs")
        assistant = json.loads(tool.invoke({}))
    assert len(dashboard) == len(assistant) == 1
    assert dashboard[0].score == assistant[0]["score"]
    assert dashboard[0].eligibility == assistant[0]["eligibility"]
