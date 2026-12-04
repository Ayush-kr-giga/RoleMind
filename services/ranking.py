"""Deterministic candidate-to-job scoring. LLMs never compute these scores."""
from dataclasses import dataclass
from models import CandidateProfile, Job

WEIGHTS = {"skill": .35, "semantic": .30, "experience": .15, "preference": .10, "location": .10}

@dataclass
class RankedJob:
    job: Job
    score: float
    breakdown: dict[str, float]
    matching_skills: list[str]
    missing_skills: list[str]

def rank_job(profile: CandidateProfile | dict, job: Job, semantic_similarity: float = 0.0, weights: dict | None = None, search_filters: dict | None = None) -> RankedJob:
    get = profile.get if isinstance(profile, dict) else lambda k, d=None: getattr(profile, k, d)
    candidate_skills = {str(s).casefold() for s in (get("skills", []) or [])}
    required = list(job.required_skills or [])
    matched = [s for s in required if s.casefold() in candidate_skills]
    missing = [s for s in required if s.casefold() not in candidate_skills]
    skill = 100 * len(matched) / len(required) if required else 50.0
    years = float(get("years_experience", 0) or 0)
    candidate_level = "intern" if years < 1 else "entry" if years < 2 else "mid" if years < 5 else "senior"
    job_level = job.experience_level.casefold()
    level_order = {"intern": 0, "entry": 1, "junior": 1, "mid": 2, "intermediate": 2, "senior": 3, "lead": 4}
    difference = abs(level_order.get(candidate_level, 1) - level_order.get(job_level, 1))
    experience = {0: 100, 1: 65, 2: 30}.get(difference, 10)
    filters = search_filters or {}
    wanted_type = str(filters.get("job_type", "") or "").casefold()
    preference = 100.0 if not wanted_type else (100.0 if wanted_type == job.job_type.casefold() else 35.0)
    location_pref = str(filters.get("location", "") or "").casefold()
    location = 50.0 if not location_pref else (100.0 if location_pref in job.location.casefold() else 25.0)
    parts = {"skill": skill, "semantic": max(0.0, min(100.0, semantic_similarity * 100)), "experience": experience, "preference": preference, "location": location}
    actual = weights or WEIGHTS
    score = round(sum(parts[k] * actual[k] for k in WEIGHTS), 2)
    return RankedJob(job, score, {k: round(v, 1) for k,v in parts.items()}, matched, missing)

def rank_jobs(profile, jobs_with_similarity, weights: dict | None = None, search_filters: dict | None = None) -> list[RankedJob]:
    return sorted([rank_job(profile, item.job, item.score, weights, search_filters) for item in jobs_with_similarity], key=lambda r: r.score, reverse=True)
