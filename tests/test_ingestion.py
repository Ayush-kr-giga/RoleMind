import httpx
from datetime import timedelta
from sqlalchemy import select, func
from providers.jsearch import JSearch, normalize, ProviderError
from services.ingestion import upsert_jobs, sync_query, active_jobs, deactivate_stale
from models import Job, utcnow
from database import get_session
from services.ingestion import reserve_jsearch_request

def raw():
    return {"job_id":"abc","job_title":"Python Intern","employer_name":"Acme",
            "job_description":"Freshers welcome.\nRequired skills\nPython\nPreferred skills\nDocker",
            "job_apply_link":"https://example.com/jobs/1","job_location":"Pune",
            "job_employment_type":"Intern","job_is_remote":False}

def test_normalization_and_dedup(db):
    row = normalize(raw())
    assert row.job_type == "internship"
    assert row.salary_min is None and row.requirements.experience_kind == "fresher"
    assert "Python" in row.required_skills and "Docker" in row.preferred_skills
    assert normalize({"job_id":"bad"}) is None
    upsert_jobs([row,row])
    with get_session() as s:
        assert s.scalar(select(func.count()).select_from(Job)) == 1
    assert len(active_jobs()) == 1

def test_failed_request_does_not_close(db):
    upsert_jobs([normalize(raw())])
    provider = JSearch(key="test",budget=2,transport=httpx.MockTransport(
        lambda request:httpx.Response(429)))
    count, errors = sync_query("Python",provider=provider)
    assert count == 0 and errors and len(active_jobs()) == 1

def test_pagination_and_cache(db):
    calls = []
    def respond(request):
        calls.append(request)
        assert request.headers["x-api-key"] == "test"
        return httpx.Response(200,json={"status":"OK","data":{
            "jobs":[raw() if len(calls)==1 else dict(raw(),job_id="def",job_apply_link="https://example.com/jobs/2")],
            "cursor":"next" if len(calls)==1 else None}})
    p = JSearch(key="test",budget=3,transport=httpx.MockTransport(respond))
    count, errors = sync_query("Python",provider=p,pages=2)
    assert count == 2 and not errors and calls[1].url.params["cursor"] == "next"
    assert sync_query("Python",provider=p,pages=2) == (0,[])
    assert len(calls) == 2

def test_stale_and_reactivation(db):
    row = normalize(raw())
    upsert_jobs([row])
    with get_session() as s:
        j = s.scalar(select(Job))
        j.last_seen_at = utcnow()-timedelta(days=60)
        s.commit()
    deactivate_stale()
    assert not active_jobs()
    upsert_jobs([row])
    assert len(active_jobs()) == 1

def test_bad_response_and_budget():
    p = JSearch(key="test",budget=1,transport=httpx.MockTransport(lambda r:httpx.Response(200,json={"status":"OK"})))
    try:
        p.search("test")
    except ProviderError:
        pass
    else:
        assert False
    assert p.remaining == 0

def test_explicit_experience_and_batch():
    row = normalize(dict(raw(),job_description="Minimum 2-4 years of experience required.\nOnly 2026 graduates eligible."))
    assert row.requirements.min_years == 2
    assert row.requirements.max_years == 4
    assert row.requirements.graduation_years == [2026]

def test_daily_budget(db, monkeypatch):
    import services.ingestion as ingestion
    monkeypatch.setattr(ingestion,"DAILY_BUDGET",2)
    assert reserve_jsearch_request()
    assert reserve_jsearch_request()
    assert not reserve_jsearch_request()
