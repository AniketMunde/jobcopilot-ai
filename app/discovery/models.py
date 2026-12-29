from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator, field_validator
from app.utils.job_filters import validated_url

Provider = Literal["greenhouse", "lever", "ashby"]
PolicyStatus = Literal["public_read_local_only", "restricted", "manual_only", "unverified"]


class Employer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,79}$")
    name: str = Field(min_length=1, max_length=200)
    aliases: list[str] = Field(default_factory=list)
    corporate_domain: str
    careers_url: str
    industry: str
    geographic_scope: list[str] = Field(default_factory=list)
    provider: Provider | None = None
    board_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9._-]{1,100}$")
    region: Literal["global", "eu"] = "global"
    policy_status: PolicyStatus = "unverified"
    enabled: bool = False
    last_verified: date | None = None
    evidence_url: str | None = None
    observed_board_url: str | None = None
    policy_evidence_url: str | None = None
    notes: str = ""
    closure_policy: Literal["never", "two_complete_snapshots"] = "never"
    priority: int = Field(default=0, ge=0, le=10)

    @field_validator("careers_url", "evidence_url", "observed_board_url", "policy_evidence_url")
    @classmethod
    def safe_links(cls, value):
        if value is not None and (not validated_url(value) or not value.startswith("https://")):
            raise ValueError("Registry evidence must be a public HTTPS URL")
        return value

    @field_validator("corporate_domain")
    @classmethod
    def domain_only(cls, value):
        from urllib.parse import urlsplit
        if not validated_url("https://" + value) or urlsplit("https://" + value).netloc != value:
            raise ValueError("Use a public corporate domain without paths")
        return value.lower()

    @model_validator(mode="after")
    def verified_before_enabled(self):
        if self.enabled and (not self.provider or not self.board_id or not self.last_verified
                             or not self.evidence_url or not self.observed_board_url
                             or not self.policy_evidence_url
                             or self.policy_status != "public_read_local_only"):
            raise ValueError("Enabled boards require verified identity and public-read policy evidence")
        # Provider policy does not support third-party aggregation through the public posting API.
        if self.enabled and self.provider == "ashby":
            raise ValueError("Ashby aggregation requires a separately reviewed partner integration")
        if self.enabled:
            from urllib.parse import urlsplit
            parts = urlsplit(self.observed_board_url)
            hosts = {"greenhouse": {"boards.greenhouse.io", "job-boards.greenhouse.io"},
                     "lever": {"jobs.lever.co"} if self.region == "global" else {"jobs.eu.lever.co"},
                     "ashby": {"jobs.ashbyhq.com"}}
            if parts.hostname not in hosts[self.provider] or parts.path.split("/")[1] != self.board_id:
                raise ValueError("Board ID must match the observed official board URL")
            evidence_host = urlsplit(self.evidence_url).hostname or ""
            if evidence_host != self.corporate_domain and not evidence_host.endswith("." + self.corporate_domain):
                raise ValueError("Identity evidence must come from the employer's domain")
        return self


class DiscoveryOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["employer_first", "legacy"] = "employer_first"
    employer_ids: list[str] = Field(default_factory=list, max_length=200)
    providers: list[Provider] = Field(default_factory=list, max_length=3)
    official_only: bool = True
    include_aggregators: bool = False
    action: Literal["refresh_search", "catalog_only", "sync"] = "refresh_search"
    source_scope: Literal["official", "free", "both"] = "official"
    free_sources: list[Literal["arbeitnow", "remotive", "jobicy", "wwr"]] = Field(default_factory=lambda: ["arbeitnow", "remotive"], max_length=4)
    industries: list[str] = Field(default_factory=list, max_length=30)
    categories: list[str] = Field(default_factory=list, max_length=20)
    countries: list[str] = Field(default_factory=list, max_length=20)
    cities: list[str] = Field(default_factory=list, max_length=20)
    remote_scope: Literal["any", "worldwide", "europe", "germany", "unknown"] = "any"
    considered_limit: int = Field(default=10000, ge=1, le=20000)
    scored_limit: int = Field(default=200, ge=1, le=2000)
    source_minimum: int = Field(default=1, ge=1, le=100)
    max_source_fraction: float = Field(default=0.6, ge=0.1, le=1)
    raw_scan_limit: int = Field(default=20000, ge=100, le=100000)
    response_budget_mb: int = Field(default=64, ge=1, le=128)
    role_phrases: list[str] = Field(default_factory=list, max_length=20)
    required_skills: list[str] = Field(default_factory=list, max_length=30)
    employment_types: list[str] = Field(default_factory=list, max_length=10)
    workplace_types: list[Literal["remote", "hybrid", "onsite"]] = Field(default_factory=list)
    freshness_mode: Literal["verified_publication", "last_published", "new_to_system", "available"] = "available"
    retrieval_limit: int = Field(default=500, ge=1, le=5000)
    per_board_limit: int = Field(default=500, ge=1, le=2000)
    max_requests: int = Field(default=40, ge=1, le=200)
    max_workers: int = Field(default=3, ge=1, le=6)
    max_pages: int = Field(default=5, ge=1, le=20)
    timeout_seconds: float = Field(default=8, ge=0.1, le=30)
    deadline_seconds: float = Field(default=30, ge=0.1, le=120)
    cache_ttl_seconds: int = Field(default=3600, ge=60, le=86400)
    max_retries: int = Field(default=1, ge=0, le=3)

    @field_validator("role_phrases", "required_skills", "employment_types", "employer_ids", "countries", "cities", "categories", "industries")
    @classmethod
    def bounded_terms(cls, values):
        if any(not v.strip() or len(v) > 200 for v in values):
            raise ValueError("Search values must be nonempty and at most 200 characters")
        return values

    @field_validator("free_sources","providers","employer_ids")
    @classmethod
    def unique_selections(cls,values):
        if len(values)!=len(set(values)):
            raise ValueError("Selections must be unique")
        return values


class SourceResult(BaseModel):
    source: str
    provider: str
    employer_id: str | None = None
    status: Literal["successful", "empty", "skipped", "timeout", "configuration_error", "failed",
                    "disabled", "restricted", "partial", "rate_limited", "unavailable"] = "empty"
    reason: str = "no_matching_jobs"
    received: int = 0
    accepted: int = 0
    rejected: int = 0
    duplicates: int = 0
    elapsed_ms: int = 0
    requests: int = 0
    cache_hits: int = 0
    complete: bool = False
    from_cache: bool = False
    fetched_at: datetime | None = None
    retry_after_seconds: float | None = None
    scanned: int = 0
    prefiltered: int = 0
    normalized: int = 0
    continuations: int = 0
    network_ms: float = 0
    json_decode_ms: float = 0
    html_parse_ms: float = 0
    normalization_ms: float = 0


class BoardBatch(BaseModel):
    jobs: list = Field(default_factory=list)
    diagnostic: SourceResult
