from app.agents.state import AgentState
from app.services.job_search import search_jobs

def job_search_agent(state: AgentState) -> AgentState:
    state["jobs"] = search_jobs(
        query=state.get("query", "data analyst OR data engineer"),
        locations=state.get("locations", ["Germany", "Europe Remote"]),
        freshness_hours=state.get("freshness_hours", 24),
        max_jobs=state.get("max_jobs", 50),
    )
    state["source_diagnostics"] = getattr(state["jobs"], "diagnostics", [])
    return state
