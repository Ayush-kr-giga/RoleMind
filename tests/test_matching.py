from types import SimpleNamespace
from schemas import Resume, JobPreferences, Requirements
from services.eligibility import evaluate
from services.ranking import rank_job
from services.skills import normalize_skill

def job(**kwargs):
    base = dict(title="Backend Engineer",required_skills=["Python","PostgreSQL"],
        preferred_skills=["Docker"],requirements=Requirements().model_dump(),
        workplace_type="onsite",location="Bengaluru",job_type="full-time")
    return SimpleNamespace(**(base|kwargs))

def test_aliases_and_missing_skills():
    r = rank_job(Resume(skills=["Python","Postgres"]),JobPreferences(),job(),.8)
    assert normalize_skill("Postgres") == "postgresql"
    assert r.matching_skills == ["Python","PostgreSQL"] and not r.missing_skills
    r = rank_job(Resume(skills=["Python"]),JobPreferences(),job(),.8)
    assert r.missing_skills == ["PostgreSQL"] and 0 <= r.score <= 100

def test_experience_and_freshers():
    resume = Resume(years_experience=0)
    p = JobPreferences()
    _, checks = evaluate(resume,p,job(requirements={"experience_kind":"fresher"}))
    assert checks["experience"]["status"] == "eligible"
    status, checks = evaluate(resume,p,job(requirements={"experience_kind":"required","min_years":2}))
    assert status == "ineligible" and checks["experience"]["status"] == "ineligible"
    _, checks = evaluate(Resume(),p,job())
    assert checks["experience"]["status"] == "unknown"

def test_graduation_education_and_location():
    resume = Resume(education=[{"degree":"BTech","graduation_year":2025}])
    prefs = JobPreferences(locations=["Pune"],employment_types=["internship"])
    status, checks = evaluate(resume,prefs,job(requirements={"graduation_years":[2026],"degrees":["bachelor"]}))
    assert status == "ineligible"
    assert checks["graduation"]["status"] == "ineligible"
    assert checks["location"]["status"] == "ineligible"
    assert checks["education"]["status"] == "eligible"
    _, checks = evaluate(Resume(),JobPreferences(),job(requirements={"degrees":["bachelor"]}))
    assert checks["education"]["status"] == "unknown"

def test_missing_components_are_renormalized():
    r = rank_job(Resume(skills=["Python"]),JobPreferences(),job(),None)
    assert r.score == 50
    assert r.breakdown["semantic"] is None

def test_location_aliases():
    _, checks = evaluate(Resume(),JobPreferences(locations=["Bangalore"]),
                         job(location="Bengaluru, India"))
    assert checks["location"]["status"] == "eligible"
