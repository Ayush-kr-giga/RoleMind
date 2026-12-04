"""Build a reproducible FAISS snapshot from active database jobs."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from config import INDEX_DIR
from services.ingestion import get_active_jobs
from services.retrieval import _load_or_build_index
if __name__ == "__main__":
    jobs=get_active_jobs()
    if not jobs: raise SystemExit("No active jobs found. Run scripts/ingest_jobs.py first.")
    index,_=_load_or_build_index(jobs)
    print(f"Index ready for {index.ntotal} active jobs at {INDEX_DIR}")
