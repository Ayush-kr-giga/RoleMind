"""FAISS retrieval over SQLite jobs, using the existing fingerprinted index."""
from dataclasses import dataclass
from datetime import timedelta
from models import utcnow
from config import STALE_DAYS
from services.ingestion import active_jobs
from services.embeddings import encode
from services.index import load_or_build_index

@dataclass
class Retrieval:
    jobs: list
    similarities: dict
    semantic_available: bool

def retrieve(resume, prefs, query=None, limit=None, allowed_ids=None):
    jobs = [j for j in active_jobs() if not j.published_at or
            j.published_at >= utcnow() - timedelta(days=max(90, STALE_DAYS))]
    if not jobs:
        return Retrieval([], {}, False)
    limit = limit or len(jobs)
    profile_text = " ".join([*prefs.roles, *resume.skills,
        *(e.role or "" for e in resume.experience),
        *(e.degree or "" for e in resume.education)])
    try:
        index, ids = load_or_build_index(jobs)
        vectors = encode([profile_text.strip() or "entry level jobs"] + ([query] if query else []))
        scores, positions = index.search(vectors[:1], len(jobs))
        similarities = {ids[int(p)]:max(0.0,min(1.0,float(s))) for s,p in zip(scores[0],positions[0]) if p >= 0}
        if query:
            scores, positions = index.search(vectors[1:2], len(jobs))
            order = [ids[int(p)] for s,p in zip(scores[0],positions[0]) if p >= 0 and s >= .25]
        else:
            order = sorted(similarities, key=similarities.get, reverse=True)
        if allowed_ids is not None:
            order = [i for i in order if i in allowed_ids]
        by_id = {j.id:j for j in jobs}
        return Retrieval([by_id[i] for i in order[:limit]], similarities, True)
    except Exception:
        # A missing local model should not disable structured recommendations.
        if allowed_ids is not None:
            jobs = [j for j in jobs if j.id in allowed_ids]
        if query:
            words = set(query.casefold().split())
            jobs = [j for j in jobs if words & set((j.title+" "+j.description).casefold().split())]
            jobs.sort(key=lambda j:len(words & set((j.title+" "+j.description).casefold().split())), reverse=True)
        return Retrieval(jobs[:limit], {}, False)
