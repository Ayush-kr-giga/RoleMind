"""Persist normalized provider results without treating search absence as closure."""
from datetime import timedelta
import hashlib
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from sqlalchemy import select
from database import get_session
from models import Job, QueryCache, ProviderUsage, utcnow
from config import CACHE_HOURS, REQUEST_BUDGET, STALE_DAYS, DAILY_BUDGET
from providers.jsearch import JSearch, ProviderError
from schemas import NormalizedJob, Resume, JobPreferences

def reserve_jsearch_request():
    # One atomic SQLite statement protects the daily cap across app sessions.
    from sqlalchemy.dialects.sqlite import insert
    day = utcnow().date().isoformat()
    stmt = insert(ProviderUsage).values(day=day, requests=1)
    stmt = stmt.on_conflict_do_update(index_elements=["day"],
        set_={"requests":ProviderUsage.requests + 1}, where=ProviderUsage.requests < DAILY_BUDGET)
    with get_session() as db:
        result = db.execute(stmt.returning(ProviderUsage.requests)).scalar_one_or_none()
        db.commit()
        return result is not None

def upsert_jobs(rows: list[NormalizedJob]):
    now = utcnow()
    with get_session() as db:
        for row in rows:
            job = db.scalar(select(Job).where(Job.source == row.source, Job.source_job_id == row.source_job_id))
            if job is None:
                # Only collapse different IDs when the destination and identity agree.
                def canonical(url):
                    if not url:
                        return ""
                    u = urlsplit(url)
                    query = urlencode([(k,v) for k,v in parse_qsl(u.query)
                                       if not k.lower().startswith("utm_")])
                    return urlunsplit((u.scheme.lower(),u.netloc.lower(),u.path,query,""))
                destination = canonical(row.application_url)
                if destination:
                    candidates = db.scalars(select(Job).where(Job.synthetic.is_(False),
                        Job.company == row.company, Job.title == row.title)).all()
                    duplicate = next((j for j in candidates if canonical(j.application_url) == destination
                                      and j.location == row.location), None)
                    if duplicate:
                        duplicate.last_seen_at = now
                        duplicate.active = True
                        continue
                jid = hashlib.sha256((row.source + ":" + row.source_job_id).encode()).hexdigest()
                job = Job(id=jid, first_seen_at=now, synthetic=False, title=row.title,
                          company=row.company, description=row.description)
                db.add(job)
                db.flush()
            for key, value in row.model_dump().items():
                if key == "requirements":
                    value = row.requirements.model_dump(mode="json")
                setattr(job, key, value)
            job.active = True
            job.last_seen_at = now
            job.updated_at = now
        db.commit()

def active_jobs():
    cutoff = utcnow() - timedelta(days=STALE_DAYS)
    with get_session() as db:
        return list(db.scalars(select(Job).where(Job.active.is_(True), Job.synthetic.is_(False),
            Job.last_seen_at >= cutoff).order_by(Job.id)))

def build_queries(resume: Resume, prefs: JobPreferences):
    roles = prefs.roles or [" ".join(resume.skills[:2]) + " jobs"] if resume.skills else prefs.roles
    if not roles:
        return []
    locations = prefs.locations[:3] or [""]
    suffix = " internship" if prefs.employment_types == ["internship"] else ""
    if prefs.workplaces == ["remote"]:
        suffix += " remote"
    return list(dict.fromkeys((role + suffix + (" in " + loc if loc else "")).strip()
                              for role in roles[:3] for loc in locations))

def sync_query(query, force=False, provider=None, freshness="all", country="in", pages=1,
               workplace=None, employment=None, cache_hours=None):
    provider = provider or JSearch(budget=REQUEST_BUDGET, reserve_request=reserve_jsearch_request)
    pages = max(1, min(pages, REQUEST_BUDGET))
    key = hashlib.sha256(repr((country, freshness, pages, query.casefold(), workplace, employment)).encode()).hexdigest()
    with get_session() as db:
        cached = db.get(QueryCache, key)
        if cached and not force and utcnow() - cached.fetched_at < timedelta(hours=cache_hours or CACHE_HOURS):
            return 0, []
    try:
        cursor = None
        count = 0
        for _ in range(pages):
            page = provider.search(query, country, freshness, cursor, workplace, employment)
            upsert_jobs(page.jobs)
            count += len(page.jobs)
            if not page.cursor or page.cursor == cursor:
                break
            cursor = page.cursor
        with get_session() as db:
            cache = db.get(QueryCache, key)
            if cache is None:
                db.add(QueryCache(key=key, fetched_at=utcnow()))
            else:
                cache.fetched_at = utcnow()
            db.commit()
        return count, []
    except ProviderError as exc:
        return 0, [str(exc)]

def sync_jobs(resume, prefs, force=False, provider=None, freshness="all", country="in"):
    provider = provider or JSearch(budget=REQUEST_BUDGET, reserve_request=reserve_jsearch_request)
    messages = []
    fetched = 0
    # Cap queries as well as HTTP attempts. Persist cache only on successful requests.
    for query in build_queries(resume, prefs)[:REQUEST_BUDGET]:
        count, errors = sync_query(query, force, provider, freshness, country, cache_hours=prefs.refresh_hours)
        fetched += count
        if errors:
            messages.extend(errors)
            break
    return fetched, messages

def deactivate_stale():
    # Stale means no longer recently observed, not confirmed closed.
    cutoff = utcnow() - timedelta(days=STALE_DAYS)
    with get_session() as db:
        for job in db.scalars(select(Job).where(Job.synthetic.is_(False), Job.active.is_(True),
                                               Job.last_seen_at < cutoff)):
            job.active = False
        db.commit()
