from app.agents.state import AgentState
from app.services.job_search import search_jobs
from app.discovery.engine import discover_jobs
from app.discovery.models import DiscoveryOptions

def job_search_agent(state: AgentState) -> AgentState:
    options = DiscoveryOptions.model_validate(state.get("discovery") or {})
    if options.mode == "employer_first":
        state["jobs"] = discover_jobs(
            query=state.get("query", "data analyst OR data engineer"),
            locations=state.get("locations", ["Germany", "Europe Remote"]),
            freshness_hours=state.get("freshness_hours", 24),
            max_jobs=options.retrieval_limit,
            options=options, experience_filter=state.get("experience_filter", "Any"),
        )
        state["discovery_statistics"] = getattr(state["jobs"], "statistics", {})
        state["provider_coverage"] = getattr(state["jobs"], "coverage", [])
        state["discovery_run_id"] = getattr(state["jobs"], "run_id", "")
    else:
        state["jobs"] = search_jobs(
            query=state.get("query", "data analyst OR data engineer"),
            locations=state.get("locations", ["Germany", "Europe Remote"]),
            freshness_hours=state.get("freshness_hours", 24),
            max_jobs=state.get("max_jobs", 50),
        )
    state["source_diagnostics"] = getattr(state["jobs"], "diagnostics", [])
    return state
