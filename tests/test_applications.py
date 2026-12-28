import pytest
from sqlalchemy import select, func
from database import get_session
from models import Application, Job
from schemas import Resume, JobPreferences
from services.profiles import local_candidate_id, save_profile, save_preferences, get_preferences
from services.applications import set_status, list_applications
from services.ingestion import upsert_jobs
from providers.jsearch import normalize
from tests.test_ingestion import raw

def test_tracking_and_identity(db):
    cid = local_candidate_id()
    save_profile(cid,Resume(personal={"name":"Ada"},skills=["Python"]))
    assert local_candidate_id() == cid
    save_preferences(cid,JobPreferences(roles=["Engineer"]))
    assert get_preferences(cid).roles == ["Engineer"]
    upsert_jobs([normalize(raw())])
    with get_session() as s:
        jid = s.scalar(select(Job.id))
    set_status(cid,jid)
    set_status(cid,jid,"interviewing")
    with get_session() as s:
        assert s.scalar(select(func.count()).select_from(Application)) == 1
        s.get(Job,jid).active = False
        s.commit()
    assert list_applications(cid)[0][0].status == "interviewing"
    assert list_applications(cid)[0][1].active is False
    with pytest.raises(ValueError):
        set_status(cid,jid,"submitted")
