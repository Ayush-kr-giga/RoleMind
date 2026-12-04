"""Pydantic schemas used to validate job records during ingestion."""
from pydantic import BaseModel, ConfigDict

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

