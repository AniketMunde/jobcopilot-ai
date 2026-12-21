from __future__ import annotations
from datetime import datetime
from pydantic import BaseModel, Field, field_validator
from typing import Literal
from app.discovery.models import DiscoveryOptions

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

class JobLocation(BaseModel):
    name: str
    city: str | None = None
    region: str | None = None
    country_code: str | None = None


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
    experience_label: str = "Unknown"
    provider_job_id: str | None = None
    employer_id: str | None = None
    original_url: str = ""
    application_url: str = ""
    canonical_url: str = ""
    source_classification: Literal["official", "aggregator", "unverified"] = "unverified"
    employer_verified: bool = False
    structured_locations: list[JobLocation] = Field(default_factory=list)
    country_codes: list[str] = Field(default_factory=list)
    workplace_type: Literal["remote", "hybrid", "onsite"] | None = None
    remote_eligibility: str | None = None
    employment_type: str | None = None
    seniority: str | None = None
    explicit_experience_years: float | None = None
    salary_metadata: dict = Field(default_factory=dict)
    original_published_at: datetime | None = None
    last_published_at: datetime | None = None
    source_updated_at: datetime | None = None
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None
    last_verified_at: datetime | None = None
    listing_status: Literal["active", "closed", "possibly_stale", "unknown"] = "unknown"
    timestamp_provenance: dict[str, str] = Field(default_factory=dict)
    source_evidence: list[dict] = Field(default_factory=list)
    source_observations: list[dict] = Field(default_factory=list)
    description_hash: str | None = None
    requisition_id: str | None = None

    @field_validator("url", "original_url", "application_url", "canonical_url")
    @classmethod
    def safe_url(cls, value: str) -> str:
        from app.utils.job_filters import validated_url
        return validated_url(value)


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
    cv_text: str = Field(min_length=1, max_length=100_000)
    query: str = Field(default="data analyst OR data engineer OR business analyst", min_length=1, max_length=500)
    locations: list[str] = Field(default_factory=lambda: ["Germany", "Europe Remote"])
    freshness_hours: int = Field(default=24, ge=1, le=8760)
    max_jobs: int = Field(default=50, ge=1, le=100)
    experience_filter: str = "Any"
    discovery: DiscoveryOptions = Field(default_factory=DiscoveryOptions)

    @field_validator("cv_text", "query")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Must not be blank")
        return value

    @field_validator("locations")
    @classmethod
    def valid_locations(cls, value: list[str]) -> list[str]:
        if not value or len(value) > 10 or any(not v.strip() or len(v) > 100 for v in value):
            raise ValueError("Choose 1 to 10 locations")
        return [v.strip() for v in value]

    @field_validator("experience_filter")
    @classmethod
    def valid_experience(cls, value: str) -> str:
        from app.services.experience_filter import BANDS
        if value not in BANDS:
            raise ValueError("Unknown experience filter")
        return value
