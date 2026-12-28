"""Read-only tools bound to the active local candidate."""
import json
from functools import wraps
from langchain_core.tools import tool
from database import get_session
from models import Job
from services.profiles import get_profile, get_preferences
from services.applications import list_applications
from services.recommendations import recommend

def result(payload):
    return json.dumps(payload, ensure_ascii=False, default=str)

def guarded(fn):
    @wraps(fn)
    def call(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception:
            return result({"error":"The requested information is currently unavailable."})
    return call

def summarize(r):
    j = r.job
    return {"id":j.id,"title":j.title,"company":j.company,"location":j.location,
            "source":j.source,"url":j.application_url or j.original_url,"score":r.score,
            "eligibility":r.eligibility,"matching_skills":r.matching_skills,
            "missing_skills":r.missing_skills,"checks":r.checks,"explanation":r.explanation}

def build_tools(candidate_id):
    @tool
    @guarded
    def recommend_jobs(query: str = "", location: str = "", workplace: str = "",
                       employment: str = "", experience: str = "") -> str:
        """Recommend stored active jobs for the current candidate."""
        if (len(query)>200 or len(location)>100 or workplace not in ("","remote","hybrid","onsite")
            or employment not in ("","full-time","internship","part-time","contract")
            or experience not in ("","fresher","preferred","required","unspecified")):
            return result({"error":"Invalid search filters."})
        return result([summarize(r) for r in recommend(candidate_id, query=query or None,
                     location=location or None, workplace=workplace or None,
                     employment=employment or None, experience=experience or None)])

    @tool
    @guarded
    def get_job_details(job_id: str) -> str:
        """Read a stored job by its ID."""
        if len(job_id)>100:
            return result({"error":"Invalid job ID."})
        with get_session() as db:
            j = db.get(Job,job_id)
            if not j or j.synthetic:
                return result({"error":"Job not found."})
            return result({"title":j.title,"company":j.company,"description":j.description[:12000],
                "location":j.location,"active":j.active,"source":j.source,
                "url":j.application_url or j.original_url})

    @tool
    @guarded
    def get_candidate_profile() -> str:
        """Read the current candidate's matching profile and preferences."""
        p = get_profile(candidate_id)
        return result({"skills":p.skills,"education":[e.model_dump() for e in p.education],
            "experience":[{"role":e.role,"skills":e.skills} for e in p.experience],
            "years_experience":p.years_experience,
            "preferences":get_preferences(candidate_id).model_dump()} if p else {"error":"No profile saved."})

    @tool("list_applications")
    @guarded
    def list_applications_tool() -> str:
        """List the current candidate's tracked applications."""
        return result([{"job_id":j.id,"title":j.title,"company":j.company,"status":a.status}
                       for a,j in list_applications(candidate_id)])

    return [recommend_jobs,get_job_details,get_candidate_profile,list_applications_tool]
