"""Deterministic compatibility heuristics with missing-data normalization."""
from dataclasses import dataclass
from services.skills import skill_set
from services.eligibility import evaluate

WEIGHTS = {"skills":.40,"experience":.20,"semantic":.20,"preferences":.15,"education":.05}

@dataclass
class RankedJob:
    job: object
    score: float
    breakdown: dict
    matching_skills: list[str]
    missing_skills: list[str]
    eligibility: str
    checks: dict
    explanation: str

def rank_job(resume, prefs, job, similarity=None):
    status, checks = evaluate(resume, prefs, job)
    required = job.required_skills or []
    have = skill_set(resume.skills)
    matched = [s for s in required if next(iter(skill_set([s])), "") in have]
    missing = [s for s in required if s not in matched]
    # Preferred skills contribute only when no explicit requirements are available.
    skill_basis = required or job.preferred_skills or []
    skill_score = (len(skill_set(skill_basis) & have) / len(skill_set(skill_basis))
                   if skill_set(skill_basis) else None)
    exp = checks["experience"]["status"]
    exp_score = (1.0 if exp == "eligible" else 0.0 if exp == "ineligible" else None)
    edu = checks["education"]["status"]
    edu_score = 1.0 if edu == "eligible" else None
    pref_scores = [1.0 if checks[k]["status"] == "eligible" else 0.0
                   for k in ("location","employment","workplace") if checks[k]["status"] != "unknown"]
    if prefs.roles:
        pref_scores.append(float(any(r.casefold() in job.title.casefold() for r in prefs.roles)))
    if prefs.industries and getattr(job,"industry",None):
        pref_scores.append(float(any(i.casefold() in job.industry.casefold() for i in prefs.industries)))
    parts = {"skills":skill_score, "experience":exp_score,
             "semantic":max(0,min(1,similarity)) if similarity is not None else None,
             "preferences":sum(pref_scores)/len(pref_scores) if pref_scores else None,
             "education":edu_score}
    available = sum(WEIGHTS[k] for k,v in parts.items() if v is not None)
    score = round(100 * sum(WEIGHTS[k]*v for k,v in parts.items() if v is not None)/available, 1) if available else 0
    breakdown = {k:round(v*100,1) if v is not None else None for k,v in parts.items()}
    reason = (f"{len(matched)} of {len(required)} required skills match." if required
              else "Required skills are not specified.")
    reason += " " + checks["experience"]["reason"]
    return RankedJob(job, score, breakdown, matched, missing, status, checks, reason)
