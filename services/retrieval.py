"""FAISS semantic retrieval with a persistent cache keyed to current job data."""
from dataclasses import dataclass
import hashlib
import json
from services.embeddings import encode, job_text
from services.ingestion import get_active_jobs
from config import EMBEDDING_MODEL, INDEX_DIR

@dataclass
class SearchResult:
    job: object
    score: float

def search_jobs(query: str, filters: dict | None = None, top_k: int = 10) -> list[SearchResult]:
    if not isinstance(query, str) or not query.strip(): return []
    filters = filters or {}
    jobs = get_active_jobs()
    if not jobs: return []
    index, job_ids = _load_or_build_index(jobs)
    query_vector = encode([query.strip()])
    scores, indices = index.search(query_vector, index.ntotal)
    jobs_by_id = {job.id: job for job in jobs}
    results = []
    for score, index_position in zip(scores[0], indices[0]):
        if index_position < 0: continue
        job = jobs_by_id.get(job_ids[int(index_position)])
        if job is not None and _matches(job, filters):
            results.append(SearchResult(job, float(max(0.0, min(1.0, score)))))
            if len(results) >= max(1, top_k): break
    return results

def _load_or_build_index(jobs):
    """Load cached vectors when the active catalog is unchanged; otherwise rebuild once."""
    try:
        import faiss
    except ImportError as exc:
        raise RuntimeError("FAISS is unavailable. Install requirements.txt first.") from exc
    job_ids = [job.id for job in jobs]
    signature_data = {"model": EMBEDDING_MODEL, "jobs": [[job.id, job_text(job)] for job in jobs]}
    fingerprint = hashlib.sha256(json.dumps(signature_data, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    index_path = INDEX_DIR / "jobs.faiss"
    ids_path = INDEX_DIR / "job_ids.json"
    manifest_path = INDEX_DIR / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        cached_ids = json.loads(ids_path.read_text(encoding="utf-8"))
        if manifest.get("fingerprint") == fingerprint and cached_ids == job_ids and index_path.exists():
            index = faiss.read_index(str(index_path))
            if index.ntotal == len(job_ids): return index, job_ids
    except (OSError, ValueError, RuntimeError):
        pass

    import numpy as np
    vectors = encode([job_text(j) for j in jobs])
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    temp_index = INDEX_DIR / "jobs.faiss.tmp"
    faiss.write_index(index, str(temp_index))
    temp_index.replace(index_path)
    ids_path.write_text(json.dumps(job_ids, indent=2), encoding="utf-8")
    manifest_path.write_text(json.dumps({"embedding_model": EMBEDDING_MODEL, "fingerprint": fingerprint, "job_count": len(job_ids)}, indent=2), encoding="utf-8")
    return index, job_ids

def _matches(job, filters: dict) -> bool:
    checks = {"location": job.location, "experience": job.experience_level, "job_type": job.job_type}
    for key, value in checks.items():
        wanted = filters.get(key)
        if wanted and str(wanted).casefold() not in str(value).casefold(): return False
    return True
