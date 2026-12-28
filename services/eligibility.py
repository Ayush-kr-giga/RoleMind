"""Three state eligibility using only explicit requirements."""
import re
from schemas import Resume, JobPreferences, Requirements
from services.skills import skill_set

def location_key(value):
    text = (value or "").casefold().strip()
    for old,new in [("bangalore","bengaluru"),("bombay","mumbai"),("madras","chennai"),
                    ("gurgaon","gurugram")]:
        text = re.sub(r"\b"+old+r"\b",new,text)
    return text

def degree_level(text):
    t = (text or "").casefold()
    for level, pattern in [("doctorate",r"ph\.?d|doctor"),("master",r"master|m\.?tech|m\.?sc|m\.?s\.?\b|mba"),
                           ("bachelor",r"bachelor|b\.?tech|b\.?sc|b\.?s\.?\b|bca|beng|b\.e\b")]:
        if re.search(pattern, t):
            return level
    return None

def evaluate(resume: Resume, prefs: JobPreferences, job):
    req = Requirements.model_validate(job.requirements or {})
    checks = {}
    def add(key, state, reason):
        checks[key] = {"status":state, "reason":reason}
    years = resume.years_experience
    kind = req.experience_kind
    if kind == "fresher":
        add("experience","eligible","Posting explicitly welcomes freshers.")
    elif kind == "required" and req.min_years is not None and years is not None:
        add("experience","eligible" if years >= req.min_years else "ineligible",
            f"Requires {req.min_years:g} years; profile lists {years:g}.")
    else:
        add("experience","unknown","Required experience or candidate total is not specified."
            if kind != "preferred" else "Experience is preferred.")
    levels = {"bachelor":1,"master":2,"doctorate":3}
    actual = [degree_level(e.degree) for e in resume.education]
    wanted = [degree_level(d) for d in req.degrees]
    if any(wanted) and any(actual):
        ok = max(levels.get(a,0) for a in actual) >= min(levels[w] for w in wanted if w)
        add("education","eligible" if ok else "unknown",
            "Degree level aligns." if ok else "Confirm qualification equivalence or completion.")
    else:
        add("education","unknown","Degree requirement or qualification is not specified.")
    years_list = [e.graduation_year for e in resume.education if e.graduation_year]
    if req.graduation_years and years_list:
        ok = bool(set(years_list) & set(req.graduation_years))
        add("graduation","eligible" if ok else "ineligible","Compared recorded graduation years with the posting.")
    else:
        add("graduation","unknown","Graduation requirement or year is not specified.")
    required = skill_set(job.required_skills or [])
    missing = required - skill_set(resume.skills)
    add("skills","eligible" if required and not missing else "unknown",
        "All listed required skills appear in the profile." if required and not missing
        else "Some required skills are unconfirmed or not listed.")
    workplace = job.workplace_type
    if prefs.workplaces and workplace:
        ok = workplace in prefs.workplaces
        add("workplace","eligible" if ok else "ineligible","Compared workplace type with your preferences.")
    else:
        add("workplace","unknown","Workplace type or preference is unspecified.")
    if prefs.employment_types and job.job_type:
        ok = job.job_type in prefs.employment_types
        add("employment","eligible" if ok else "ineligible","Compared employment type with your preferences.")
    else:
        add("employment","unknown","Employment type or preference is unspecified.")
    if prefs.locations and job.location and workplace in ("onsite","hybrid"):
        place = location_key(job.location)
        if place in ("india","multiple locations","various locations"):
            add("location","unknown","The posting does not specify a city.")
        else:
            ok = any(location_key(p) in place or place in location_key(p) for p in prefs.locations)
            add("location","eligible" if ok else "ineligible","Compared workplace location with your preferences.")
    else:
        add("location","unknown","Location compatibility needs confirmation, including remote restrictions.")
    states = [c["status"] for c in checks.values()]
    overall = "ineligible" if "ineligible" in states else "unknown" if "unknown" in states else "eligible"
    return overall, checks
