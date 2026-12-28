"""Fingerprint the active catalog and cache the FAISS index on disk."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from config import INDEX_DIR, EMBEDDING_MODEL
from services.embeddings import encode, job_text, get_encoder

_lock = Lock()

def load_or_build_index(jobs):
    # Initialize PyTorch before FAISS on macOS to avoid a native runtime crash
    # observed when FAISS is imported before the encoder.
    get_encoder()
    import faiss
    ids = [j.id for j in jobs]
    texts = [job_text(j) for j in jobs]
    fingerprint = hashlib.sha256(json.dumps([EMBEDDING_MODEL,list(zip(ids,texts))],
        ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    index_path = INDEX_DIR / "jobs.faiss"
    manifest = INDEX_DIR / "v2_manifest.json"
    with _lock:
        try:
            data = json.loads(manifest.read_text())
            if data["fingerprint"] == fingerprint and data["ids"] == ids:
                index = faiss.read_index(str(index_path))
                if index.ntotal == len(ids):
                    return index, ids
        except (OSError, ValueError, RuntimeError, KeyError):
            pass
        vectors = encode(texts)
        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)
        INDEX_DIR.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=INDEX_DIR) as tmp:
            p = Path(tmp)
            faiss.write_index(index, str(p/"index"))
            (p/"manifest").write_text(json.dumps({"fingerprint":fingerprint,"ids":ids}))
            (p/"index").replace(index_path)
            (p/"manifest").replace(manifest)
        return index, ids
