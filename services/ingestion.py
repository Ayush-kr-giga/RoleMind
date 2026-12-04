"""Validate and upsert the synthetic job catalog into SQLite."""
import json
import re
from pathlib import Path
from sqlalchemy import select
from database import get_session, init_db
from models import Job
from schemas import JobRecord

def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip())

def ingest_jobs(path: str | Path) -> tuple[int, int]:
    records = json.loads(Path(path).read_text(encoding="utf-8"))
    validated = [JobRecord.model_validate(row) for row in records]
    init_db()
    added = updated = 0
    with get_session() as db:
        for row in validated:
            values = row.model_dump()
            for key in ("title", "company", "description", "experience_level", "location", "job_type"):
                values[key] = normalize_text(values[key])
            values["required_skills"] = sorted({normalize_text(x) for x in values["required_skills"]}, key=str.casefold)
            job = db.get(Job, row.id)
            if job is None:
                db.add(Job(**values)); added += 1
            else:
                for key, value in values.items(): setattr(job, key, value)
                updated += 1
        db.commit()
    return added, updated

def get_active_jobs():
    init_db()
    with get_session() as db:
        return list(db.scalars(select(Job).where(Job.active.is_(True)).order_by(Job.id)).all())
