from __future__ import annotations
from app.agents.state import AgentState
from copy import deepcopy
from app.agents.resume_agent import resume_intelligence_agent
from app.agents.job_search_agent import job_search_agent
from app.agents.job_parsing_agent import job_parsing_agent
from app.agents.match_agent import matching_agent
from app.agents.career_intelligence_agent import career_intelligence_agent
from app.agents.gap_analysis_agent import gap_analysis_agent
from app.agents.resume_optimization_agent import resume_optimization_agent
from app.agents.cover_letter_agent import cover_letter_agent
from app.agents.application_tracker_agent import application_tracker_agent
from app.agents.daily_discovery_agent import daily_discovery_agent
from app.agents.market_trend_agent import market_trend_agent

try:
    from langgraph.graph import StateGraph, END
except Exception:  # pragma: no cover
    StateGraph = None
    END = None


def run_pipeline(cv_text: str, query: str, locations: list[str], freshness_hours: int = 24, max_jobs: int = 50, experience_filter: str = "Any", discovery=None) -> AgentState:
    state: AgentState = {
        "cv_text": cv_text,
        "query": query,
        "locations": locations,
        "freshness_hours": freshness_hours,
        "max_jobs": max_jobs,
        "experience_filter": experience_filter,
        "discovery": discovery or {},
        "errors": [],
    }
    for node in [
        resume_intelligence_agent,
        job_search_agent,
        job_parsing_agent,
        matching_agent,
        career_intelligence_agent,
        market_trend_agent,
        application_tracker_agent,
        daily_discovery_agent,
    ]:
        state = node(state)
    return state


def run_application_pipeline(state: AgentState, selected_job_id: str | None = None) -> AgentState:
    state = deepcopy(state)
    for key in ("selected_match", "gap_report", "application_drafts"):
        state.pop(key, None)
    if selected_job_id and not any(m.job.id == selected_job_id for m in state.get("matches", [])):
        raise ValueError("Selected job is not in current results")
    if selected_job_id:
        state["selected_job_id"] = selected_job_id
    for node in [gap_analysis_agent, resume_optimization_agent, cover_letter_agent]:
        state = node(state)
    return state


def build_langgraph():
    if StateGraph is None:
        return None
    graph = StateGraph(AgentState)
    graph.add_node("resume_intelligence", resume_intelligence_agent)
    graph.add_node("job_discovery", job_search_agent)
    graph.add_node("job_parsing", job_parsing_agent)
    graph.add_node("hybrid_matching", matching_agent)
    graph.add_node("career_analysis", career_intelligence_agent)
    graph.add_node("market_analysis", market_trend_agent)
    graph.add_node("application_tracker", application_tracker_agent)
    graph.add_node("daily_discovery", daily_discovery_agent)
    graph.set_entry_point("resume_intelligence")
    graph.add_edge("resume_intelligence", "job_discovery")
    graph.add_edge("job_discovery", "job_parsing")
    graph.add_edge("job_parsing", "hybrid_matching")
    graph.add_edge("hybrid_matching", "career_analysis")
    graph.add_edge("career_analysis", "market_analysis")
    graph.add_edge("market_analysis", "application_tracker")
    graph.add_edge("application_tracker", "daily_discovery")
    graph.add_edge("daily_discovery", END)
    return graph.compile()
