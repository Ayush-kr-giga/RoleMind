"""OpenWeb Ninja JSearch search-v2 adapter.
https://www.openwebninja.com/api/jsearch/docs
"""
from datetime import datetime, timezone
import re
from urllib.parse import urlsplit
import httpx
from pydantic import ValidationError
from config import JSEARCH_API_KEY, HTTP_TIMEOUT
from schemas import NormalizedJob, Requirements
from providers.base import Page
from services.skills import mentioned_skills

class ProviderError(RuntimeError):
    pass

def safe_url(value):
    if not isinstance(value, str) or any(ord(c) < 32 for c in value):
        return None
    try:
        u = urlsplit(value)
        return value if u.scheme in ("https","http") and u.hostname and not u.username and not u.password else None
    except ValueError:
        return None

def parse_date(value):
    try:
        dt = datetime.fromisoformat(value.replace("Z","+00:00"))
        return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt
    except (ValueError, AttributeError, TypeError):
        return None

def normalize(raw: dict) -> NormalizedJob | None:
    if not isinstance(raw, dict):
        return None
    jid, title, company = raw.get("job_id"), raw.get("job_title"), raw.get("employer_name")
    apply = safe_url(raw.get("job_apply_link"))
    original = safe_url(raw.get("job_google_link")) or apply
    if not all(isinstance(x,str) and x.strip() for x in (jid,title,company)) or not original:
        return None
    desc = raw.get("job_description") or ""
    if not isinstance(desc, str):
        return None
    tech = raw.get("required_technologies")
    required = [x for x in tech if isinstance(x,str)] if isinstance(tech,list) else []
    # These provider fields are optional. Do not infer requirements from a title.
    years = raw.get("required_experience_years")
    if not isinstance(years,(float,int)) or isinstance(years,bool) or not 0 <= years <= 60:
        years = None
    kind = "required" if years is not None and years > 0 else "unspecified"
    if re.search(r"\b(freshers? (?:are )?(?:welcome|eligible|can apply)|no (?:prior |work )?experience (?:is )?(?:required|necessary))\b", desc, re.I):
        kind = "fresher"
    if re.search(r"\bexperience (?:is )?(?:preferred|a plus)\b", desc, re.I) and kind == "unspecified":
        kind = "preferred"
    max_years = None
    if years is None:
        for line in desc.splitlines():
            match = re.search(
                r"\b(?:(minimum (?:of )?|at least ))?(\d+(?:\.\d+)?)\s*(?:[-–]\s*(\d+(?:\.\d+)?))?\+?\s*years? (?:of )?(?:relevant |work |professional )?experience\b",
                line, re.I)
            if not match:
                continue
            if re.search(r"\b(?:preferred|plus|nice to have)\b", line, re.I):
                kind = "preferred"
            elif match.group(1) or re.search(r"\b(?:required|must|minimum)\b", line, re.I):
                years, kind = float(match.group(2)), "required"
                if match.group(3) and float(match.group(3)) >= years:
                    max_years = float(match.group(3))
                break
    preferred = []
    required_section = False
    preferred_section = False
    from services.skills import skill_set
    for line in desc.splitlines():
        if re.match(r"^\s*(?:preferred qualifications|preferred skills|nice.to.haves)\b", line, re.I):
            required_section, preferred_section = False, True
        elif re.match(r"^\s*(?:required qualifications|required skills|minimum qualifications)\b", line, re.I):
            required_section, preferred_section = True, False
        elif re.match(r"^\s*(?:responsibilities|benefits|about us|what you will do)\s*:?\s*$", line, re.I):
            required_section, preferred_section = False, False
        if required_section:
            required.extend(mentioned_skills(line))
        elif preferred_section:
            preferred.extend(mentioned_skills(line))
    required = list(dict.fromkeys(required))
    preferred = [s for s in dict.fromkeys(preferred) if not (skill_set([s]) & skill_set(required))]
    edu = raw.get("education_required")
    degree = edu.get("level") if isinstance(edu,dict) else None
    years_batch = []
    for line in desc.splitlines():
        if re.search(r"\b(?:only|eligible|must|required|open to|hiring)\b", line, re.I):
            years_batch.extend(int(m.group(1)) for m in re.finditer(
                r"\b(20\d{2})\s*(?:batch|graduates|graduating class)\b", line, re.I))
    arrangement = str(raw.get("work_arrangement") or "").lower()
    if arrangement in ("on-site","on site"):
        arrangement = "onsite"
    if arrangement not in ("remote","hybrid","onsite"):
        arrangement = "remote" if raw.get("job_is_remote") is True else None
    types = {"fulltime":"full-time","full-time":"full-time","internship":"internship",
             "intern":"internship","parttime":"part-time","part-time":"part-time",
             "contract":"contract","contractor":"contract"}
    job_type = types.get(str(raw.get("job_employment_type") or "").lower(),"")
    if not job_type:
        raw_types = raw.get("job_employment_types")
        for t in raw_types if isinstance(raw_types,list) else []:
            if isinstance(t,str) and t.lower() in types:
                job_type = types[t.lower()]; break
    try:
        return NormalizedJob(source="jsearch", source_job_id=jid, title=title, company=company,
            description=desc, location=raw.get("job_location") or "", workplace_type=arrangement,
            industry=raw.get("industry") if isinstance(raw.get("industry"),str) else None,
            job_type=job_type, required_skills=required, preferred_skills=preferred, requirements=Requirements(
                min_years=years, max_years=max_years, experience_kind=kind, degrees=[degree] if isinstance(degree,str) and degree else [],
                graduation_years=sorted(set(years_batch))),
            salary_min=raw.get("job_min_salary"), salary_max=raw.get("job_max_salary"),
            salary_period=raw.get("job_salary_period"), original_url=original,
            application_url=apply, publisher=raw.get("job_publisher"),
            published_at=parse_date(raw.get("job_posted_at_datetime_utc")))
    except (ValidationError, TypeError):
        return None

class JSearch:
    endpoint = "https://api.openwebninja.com/jsearch/search-v2"
    def __init__(self, key=None, budget=3, transport=None, reserve_request=None):
        self.key = JSEARCH_API_KEY if key is None else key
        self.remaining = budget
        self.transport = transport
        self.reserve_request = reserve_request

    def search(self, query, country="in", freshness="all", cursor=None, workplace=None, employment=None):
        if not self.key:
            raise ProviderError("Configure JSEARCH_API_KEY to fetch real jobs.")
        params = {"query":query, "country":country, "date_posted":freshness}
        if workplace == "remote":
            params["work_from_home"] = "true"
        types = {"full-time":"FULLTIME","internship":"INTERN","part-time":"PARTTIME","contract":"CONTRACTOR"}
        if employment in types:
            params["employment_types"] = types[employment]
        if cursor:
            params["cursor"] = cursor
        # Every attempt consumes the local budget, including retries.
        with httpx.Client(timeout=HTTP_TIMEOUT, transport=self.transport) as client:
            for attempt in range(2):
                if self.remaining <= 0:
                    raise ProviderError("The request budget has been reached.")
                if self.reserve_request and not self.reserve_request():
                    raise ProviderError("The daily JSearch request budget has been reached.")
                self.remaining -= 1
                try:
                    response = client.get(self.endpoint, params=params, headers={"x-api-key":self.key})
                    if response.status_code == 429:
                        raise ProviderError("JSearch rate limit reached. Try again later.")
                    if response.status_code in (401,403):
                        raise ProviderError("JSearch rejected the API key or access plan.")
                    if response.status_code >= 500 and attempt == 0 and self.remaining:
                        continue
                    if 400 <= response.status_code < 500:
                        raise ProviderError("JSearch rejected the search request.")
                    response.raise_for_status()
                    payload = response.json()
                    if not isinstance(payload,dict) or payload.get("status") != "OK":
                        raise ProviderError("JSearch returned an unexpected response.")
                    data = payload.get("data")
                    if not isinstance(data,dict) or not isinstance(data.get("jobs"),list):
                        raise ProviderError("JSearch returned an unexpected response.")
                    jobs = [j for row in data["jobs"] if (j := normalize(row)) is not None]
                    return Page(jobs, data.get("cursor") if isinstance(data.get("cursor"),str) else None)
                except ProviderError:
                    raise
                except (httpx.HTTPError, ValueError):
                    if attempt == 0 and self.remaining:
                        continue
                    raise ProviderError("JSearch could not be reached or returned invalid data.") from None
        raise ProviderError("JSearch is unavailable.")
