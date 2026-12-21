from __future__ import annotations
from typing import TypedDict, Any

class AgentState(TypedDict, total=False):
    cv_text: str
    query: str
    locations: list[str]
    freshness_hours: int
    max_jobs: int
    experience_filter: str
    discovery: Any
    discovery_statistics: dict[str, Any]
    provider_coverage: list[dict[str, Any]]
    discovery_run_id: str
    resume_profile: Any
    jobs: list[Any]
    parsed_jobs: list[tuple[Any, Any]]
    matches: list[Any]
    selected_job_id: str
    selected_match: Any
    gap_report: dict[str, Any]
    career_intelligence: dict[str, Any]
    application_drafts: Any
    tracker_summary: dict[str, Any]
    daily_report: dict[str, Any]
    market_trends: dict[str, Any]
    source_diagnostics: list[dict[str, Any]]
    model_status: dict[str, Any]
    errors: list[str]
