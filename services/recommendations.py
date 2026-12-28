"""Shared recommendation entry point for the dashboard and assistant."""
from datetime import timedelta
from models import utcnow
from services.profiles import get_profile, get_preferences
from services.retrieval import retrieve
from services.ranking import rank_job
from services.eligibility import evaluate
from services.ingestion import active_jobs

def recommend(candidate_id, query=None, location=None, workplace=None, employment=None,
              max_age_days=None, limit=5, include_ineligible=False, experience=None,
              sort_by="match", offset=0):
    resume = get_profile(candidate_id)
    if resume is None:
        return []
    prefs = get_preferences(candidate_id)
    allowed = set()
    for job in active_jobs():
        if location and location.casefold() not in (job.location or "").casefold(): continue
        if workplace and job.workplace_type != workplace: continue
        if employment and job.job_type != employment: continue
        if experience and (job.requirements or {}).get("experience_kind","unspecified") != experience: continue
        if max_age_days and (not job.published_at or job.published_at < utcnow()-timedelta(days=max_age_days)): continue
        if not include_ineligible and evaluate(resume,prefs,job)[0] == "ineligible": continue
        allowed.add(job.id)
    result = retrieve(resume, prefs, query, allowed_ids=allowed) if allowed else None
    rows = []
    for job in result.jobs if result else []:
        ranked = rank_job(resume, prefs, job, result.similarities.get(job.id))
        if ranked.eligibility == "ineligible" and not include_ineligible: continue
        rows.append(ranked)
    if sort_by == "recent":
        rows.sort(key=lambda r:(r.job.published_at is not None, r.job.published_at or r.job.updated_at, r.job.id), reverse=True)
    else:
        rows.sort(key=lambda r:(-r.score,r.job.id))
    offset = max(0,offset)
    return rows[offset:] if limit is None else rows[offset:offset+max(1,min(limit,100))]

def recommendation_for_job(candidate_id, job_id):
    from database import get_session
    from models import Job
    resume = get_profile(candidate_id)
    if not resume:
        return None
    prefs = get_preferences(candidate_id)
    with get_session() as db:
        job = db.get(Job,job_id)
    if not job or job.synthetic:
        return None
    result = retrieve(resume,prefs,allowed_ids={job_id})
    return rank_job(resume,prefs,job,result.similarities.get(job_id))
