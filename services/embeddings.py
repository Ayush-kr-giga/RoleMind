"""Sentence Transformers encoder shared by index construction and queries."""
from functools import lru_cache
from config import EMBEDDING_MODEL

@lru_cache(maxsize=1)
def get_encoder():
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError("Sentence Transformers is unavailable. Install requirements.txt first.") from exc
    return SentenceTransformer(EMBEDDING_MODEL)

def job_text(job) -> str:
    get = job.get if isinstance(job, dict) else lambda key, default=None: getattr(job, key, default)
    skills = get("required_skills", []) or []
    return "\n".join([f"Title: {get('title')}", f"Description: {get('description')}", f"Skills: {', '.join(skills)}", f"Level: {get('experience_level')}", f"Location: {get('location')}", f"Type: {get('job_type')}"])

def encode(texts: list[str]):
    import numpy as np
    vectors = get_encoder().encode(texts, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(vectors, dtype="float32")
