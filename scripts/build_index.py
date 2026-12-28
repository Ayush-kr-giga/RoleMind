"""Build the index for currently active external jobs."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from database import init_db
from services.ingestion import active_jobs
from services.index import load_or_build_index
if __name__ == "__main__":
    init_db()
    jobs = active_jobs()
    if not jobs:
        raise SystemExit("No active external jobs. Run scripts/sync_jobs.py first.")
    index, _ = load_or_build_index(jobs)
    print(f"Index ready for {index.ntotal} jobs.")
