"""LangGraph tools bound to the active candidate ID."""
import json
from langchain_core.tools import tool
from sqlalchemy import select
from database import get_session, init_db
from models import CandidateProfile, Job
from services.retrieval import search_jobs
from services.ranking import rank_jobs as rank_service

def _json_result(payload) -> str:
    """Always send a non-empty JSON string back to the model, even for empty results."""
    return json.dumps(payload, ensure_ascii=False)

def build_tools(candidate_id: str):
    init_db()
    @tool("search_jobs")
    def search_jobs_tool(query: str, location: str = "", experience: str = "", job_type: str = "", top_k: int = 8) -> str:
        """Semantically search active jobs with optional location, experience and job type filters."""
        rows = search_jobs(query, {"location":location,"experience":experience,"job_type":job_type}, top_k)
        return _json_result([{"job_id":r.job.id,"title":r.job.title,"company":r.job.company,"location":r.job.location,"job_type":r.job.job_type,"similarity":round(r.score,3)} for r in rows])
    @tool
    def get_candidate_profile(candidate_id_input: str = "") -> str:
        """Read the candidate profile; defaults to the active candidate."""
        cid = candidate_id_input or candidate_id
        with get_session() as db:
            p = db.get(CandidateProfile,cid)
            return _json_result({"candidate_id":cid,"found":bool(p), **({"name":p.name,"skills":p.skills,"years_experience":p.years_experience,"remembered_preferences":(p.preferences or {}).get("notes",[])} if p else {})})
    @tool("rank_jobs")
    def rank_jobs_tool(job_ids: list[str]) -> str:
        """Rank supplied job IDs against the active candidate profile."""
        with get_session() as db:
            profile=db.get(CandidateProfile,candidate_id)
            jobs=list(db.scalars(select(Job).where(Job.id.in_(job_ids),Job.active.is_(True))).all())
            if not profile: return _json_result([{"error":"Candidate profile has not been saved."}])
            from services.retrieval import SearchResult
            from services.embeddings import encode,job_text
            import numpy as np
            profile_text=" ".join([f"{profile.years_experience} years experience",*(profile.skills or [])])
            if jobs:
                vectors=encode([profile_text,*[job_text(j) for j in jobs]])
                similarities=np.dot(vectors[1:],vectors[0]).clip(0,1)
                ranked_input=[SearchResult(j,float(score)) for j,score in zip(jobs,similarities)]
            else: ranked_input=[]
            results=rank_service(profile,ranked_input)
            return _json_result([{"job_id":r.job.id,"title":r.job.title,"score":r.score,"breakdown":r.breakdown,"matching_skills":r.matching_skills,"missing_skills":r.missing_skills} for r in results])
    @tool
    def get_job_details(job_id: str) -> str:
        """Get the stored details for one active job."""
        with get_session() as db:
            j=db.get(Job,job_id)
            data={"error":"Job not found or inactive."} if not j or not j.active else {"job_id":j.id,"title":j.title,"company":j.company,"description":j.description,"required_skills":j.required_skills,"experience_level":j.experience_level,"location":j.location,"job_type":j.job_type,"salary_min":j.salary_min,"salary_max":j.salary_max,"synthetic":j.synthetic}
            return _json_result(data)
    @tool
    def save_preference(preference: str) -> str:
        """Save a preference note for the assistant to recall in later conversations."""
        with get_session() as db:
            p=db.get(CandidateProfile,candidate_id)
            if not p: return _json_result({"saved":False,"reason":"Save a candidate profile first."})
            text=preference.strip()
            if not text: return _json_result({"saved":False,"reason":"Preference was empty."})
            prefs=dict(p.preferences or {}); prefs.setdefault("notes",[])
            if text not in prefs["notes"]: prefs["notes"].append(text)
            p.preferences=prefs
            db.commit()
            return _json_result({"saved":True,"note":text})
    return [search_jobs_tool,get_candidate_profile,rank_jobs_tool,get_job_details,save_preference]
