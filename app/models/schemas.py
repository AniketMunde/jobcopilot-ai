from __future__ import annotations
from datetime import datetime
from pydantic import BaseModel, Field, HttpUrl

class ResumeProfile(BaseModel):
    raw_text: str
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    skills: list[str] = Field(default_factory=list)
    roles: list[str] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    experience_years: float | None = None
    experience_band: str | None = None
    target_roles: list[str] = Field(default_factory=list)
    skill_categories: dict[str, list[str]] = Field(default_factory=dict)

class JobPosting(BaseModel):
    id: str
    title: str
    company: str
    location: str = ""
    country: str = ""
    url: str = ""
    source: str = ""
    description: str = ""
    posted_at: datetime | None = None
    remote: bool = False
    salary: str | None = None

class JobRequirements(BaseModel):
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    years_required: float | None = None
    education: list[str] = Field(default_factory=list)
    seniority: str | None = None

class MatchResult(BaseModel):
    job: JobPosting
    requirements: JobRequirements
    fit_score: float
    semantic_score: float
    skill_score: float
    experience_score: float
    matched_skills: list[str] = Field(default_factory=list)
    weak_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    explanation: str = ""

class ResumeSuggestion(BaseModel):
    section: str
    current_text: str
    suggested_text: str
    reason: str
    confidence: str = "medium"

class ApplicationDrafts(BaseModel):
    cover_letter: str
    linkedin_message: str
    resume_suggestions: list[ResumeSuggestion]

class PipelineRequest(BaseModel):
    cv_text: str
    query: str = "data analyst OR data engineer OR business analyst"
    locations: list[str] = Field(default_factory=lambda: ["Germany", "Europe Remote"])
    freshness_hours: int = 24
    max_jobs: int = 50
    experience_filter: str = "Any"
