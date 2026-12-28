"""Explicit application tracking for the active candidate."""
from sqlalchemy import select
from database import get_session
from models import Application, CandidateProfile, Job, utcnow
from schemas import Status
from typing import get_args

def set_status(candidate_id, job_id, status: Status = "saved"):
    if status not in get_args(Status):
        raise ValueError("Invalid application status.")
    with get_session() as db:
        if not db.get(CandidateProfile,candidate_id) or not db.get(Job,job_id):
            raise ValueError("Candidate or job was not found.")
        row = db.scalar(select(Application).where(Application.candidate_id == candidate_id,
                                                   Application.job_id == job_id))
        if row is None:
            row = Application(candidate_id=candidate_id, job_id=job_id, status=status)
            db.add(row)
        else:
            row.status = status
            row.updated_at = utcnow()
        db.commit()

def list_applications(candidate_id):
    with get_session() as db:
        return list(db.execute(select(Application, Job).join(Job, Application.job_id == Job.id)
            .where(Application.candidate_id == candidate_id).order_by(Application.updated_at.desc())).all())
