"""Ingest the bundled synthetic jobs: python scripts/ingest_jobs.py"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from config import DATA_DIR
from services.ingestion import ingest_jobs
if __name__ == "__main__":
    added,updated=ingest_jobs(DATA_DIR/"sample_jobs.json")
    print(f"Ingestion complete: {added} added, {updated} updated.")
