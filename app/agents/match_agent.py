from __future__ import annotations
from app.agents.state import AgentState
from app.services.scoring import score_job
from app.services.model_service import get_model_service
from app.services.experience_filter import allowed_by_experience_filter, infer_year_band
from time import perf_counter


def matching_agent(state: AgentState) -> AgentState:
    started = perf_counter()
    profile = state.get("resume_profile")
    parsed_jobs = state.get("parsed_jobs") or []
    matches = []
    if not profile:
        state.setdefault("errors", []).append("Resume profile missing before matching.")
        return state
    exp_filter = state.get("experience_filter", "Any")
    for job, req in parsed_jobs:
        if not allowed_by_experience_filter(job, req, exp_filter):
            continue
        match = score_job(profile, job, req)
        match.job = match.job.model_copy(update={"experience_label": infer_year_band(job, req)})
        matches.append(match)
    state["matches"] = sorted(matches, key=lambda x: x.fit_score, reverse=True)[:state.get("max_jobs", 50)]
    if state.get("discovery_statistics"):
        state["discovery_statistics"] = dict(state["discovery_statistics"], displayed=len(state["matches"]),
            actually_scored=len(matches),scoring_ms=round((perf_counter()-started)*1000))
    svc = get_model_service()
    state["model_status"] = {
        "embedding_model": svc.embedding_model_name,
        "reranker_model": svc.reranker_model_name,
        "models_loaded": svc.models_loaded,
        "status": svc.status,
    }
    return state
