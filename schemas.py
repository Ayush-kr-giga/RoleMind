"""Validated data exchanged between services."""
from typing import Literal
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator

class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)

class Personal(Schema):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    linkedin: str | None = None
    github: str | None = None
    portfolio: str | None = None

class Education(Schema):
    institution: str | None = None
    degree: str | None = None
    field: str | None = None
    start_year: int | None = Field(None, ge=1900, le=2100)
    graduation_year: int | None = Field(None, ge=1900, le=2100)
    grade: str | None = None

class Experience(Schema):
    company: str | None = None
    role: str | None = None
    employment_type: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    description: str | None = None
    skills: list[str] = Field(default_factory=list)

class Project(Schema):
    name: str | None = None
    description: str | None = None
    technologies: list[str] = Field(default_factory=list)
    links: list[str] = Field(default_factory=list)

class Resume(Schema):
    personal: Personal = Field(default_factory=Personal)
    education: list[Education] = Field(default_factory=list)
    experience: list[Experience] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    links: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    years_experience: float | None = Field(None, ge=0, le=80)
    evidence: dict[str, str] = Field(default_factory=dict)

class JobPreferences(Schema):
    roles: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    workplaces: list[Literal["remote","hybrid","onsite"]] = Field(default_factory=list)
    employment_types: list[Literal["full-time","internship","part-time","contract"]] = Field(default_factory=list)
    industries: list[str] = Field(default_factory=list)
    notes: str = ""
    refresh_hours: int = Field(12, ge=1, le=168)
    default_location: str = ""
    default_workplace: Literal["Any","remote","hybrid","onsite"] = "Any"
    default_employment: Literal["Any","full-time","internship","part-time","contract"] = "Any"
    default_age: Literal["Any time","7 days","14 days","30 days"] = "Any time"

class Requirements(Schema):
    min_years: float | None = Field(None, ge=0)
    max_years: float | None = Field(None, ge=0)
    experience_kind: Literal["fresher","preferred","required","unspecified"] = "unspecified"
    degrees: list[str] = Field(default_factory=list)
    graduation_years: list[int] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)

class NormalizedJob(Schema):
    source: str
    source_job_id: str
    title: str
    company: str
    description: str
    location: str = ""
    workplace_type: str | None = None
    industry: str | None = None
    job_type: str = ""
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    requirements: Requirements = Field(default_factory=Requirements)
    salary_min: float | None = None
    salary_max: float | None = None
    currency: str | None = None
    salary_period: str | None = None
    original_url: str
    application_url: str | None = None
    publisher: str | None = None
    published_at: datetime | None = None
    source_updated_at: datetime | None = None

Status = Literal["saved","interested","applied","interviewing","rejected","offer_received"]

# Legacy import schema is retained for offline evaluation fixtures.
class JobRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    title: str
    company: str
    description: str
    required_skills: list[str]
    experience_level: str
    location: str
    job_type: str
    salary_min: int | None = None
    salary_max: int | None = None
    active: bool = True
    synthetic: bool = True
