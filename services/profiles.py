"""Local single-user identity, reviewed profiles and independent preferences."""
from uuid import uuid4
from database import get_session
from models import CandidateProfile, LocalIdentity, Preferences, utcnow
from schemas import Resume, JobPreferences

def local_candidate_id() -> str:
    with get_session() as db:
        identity = db.get(LocalIdentity, 1)
        if identity:
            return identity.candidate_id
        cid = "candidate-" + uuid4().hex
        db.add(LocalIdentity(id=1, candidate_id=cid))
        db.commit()
        return cid

def get_profile(cid: str) -> Resume | None:
    with get_session() as db:
        profile = db.get(CandidateProfile, cid)
        return Resume.model_validate(profile.resume_data) if profile and profile.resume_data else None

def legacy_education(cid: str) -> str:
    with get_session() as db:
        profile = db.get(CandidateProfile, cid)
        return profile.education if profile else ""

def profile_updated_at(cid):
    with get_session() as db:
        profile = db.get(CandidateProfile,cid)
        return profile.updated_at if profile else None

def clear_profile(cid):
    """Clear the active profile and preferences while keeping tracked applications."""
    with get_session() as db:
        p = db.get(CandidateProfile,cid)
        if p:
            p.name = p.education = p.preferred_location = p.preferred_job_type = ""
            p.skills = []
            p.interested_roles = []
            p.preferences = {}
            p.years_experience = 0
            p.experience_level = "Entry"
            p.resume_data = None
            p.updated_at = utcnow()
        prefs = db.get(Preferences,cid)
        if prefs:
            db.delete(prefs)
        db.commit()

def save_profile(cid: str, resume: Resume):
    resume = Resume.model_validate(resume.model_dump())
    with get_session() as db:
        p = db.get(CandidateProfile, cid)
        if not p:
            p = CandidateProfile(id=cid)
            db.add(p)
        p.resume_data = resume.model_dump(mode="json")
        p.name = resume.personal.name or ""
        p.skills = resume.skills
        p.years_experience = resume.years_experience or 0
        p.updated_at = utcnow()
        db.commit()

def get_preferences(cid: str) -> JobPreferences:
    with get_session() as db:
        p = db.get(Preferences, cid)
        return JobPreferences.model_validate(p.data) if p else JobPreferences()

def save_preferences(cid: str, prefs: JobPreferences):
    with get_session() as db:
        if not db.get(CandidateProfile, cid):
            raise ValueError("Save a profile first.")
        p = db.get(Preferences, cid)
        if p is None:
            p = Preferences(candidate_id=cid, data=prefs.model_dump(mode="json"))
            db.add(p)
        else:
            p.data = prefs.model_dump(mode="json")
            p.updated_at = utcnow()
        db.commit()
