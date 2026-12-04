"""Persistent SQLAlchemy models. JSON columns keep the demo schema approachable."""
from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.types import JSON
from sqlalchemy.orm import Mapped, mapped_column
from database import Base

class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str] = mapped_column(String, index=True)
    company: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(Text)
    required_skills: Mapped[list] = mapped_column(JSON, default=list)
    experience_level: Mapped[str] = mapped_column(String, index=True)
    location: Mapped[str] = mapped_column(String, index=True)
    job_type: Mapped[str] = mapped_column(String, index=True)
    salary_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, default="")
    # Kept only for compatibility with SQLite files created before Education
    # was removed from the UI. New profiles store an empty value here.
    education: Mapped[str] = mapped_column(Text, default="", server_default="")
    skills: Mapped[list] = mapped_column(JSON, default=list)
    experience_level: Mapped[str] = mapped_column(String, default="Entry")
    years_experience: Mapped[float] = mapped_column(Float, default=0)
    interested_roles: Mapped[list] = mapped_column(JSON, default=list)
    preferred_location: Mapped[str] = mapped_column(String, default="")
    preferred_job_type: Mapped[str] = mapped_column(String, default="")
    preferences: Mapped[dict] = mapped_column(JSON, default=dict)

