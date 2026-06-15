from __future__ import annotations
from app.agents.state import AgentState
from app.services.job_parser import extract_requirements


def job_parsing_agent(state: AgentState) -> AgentState:
    parsed = []
    for job in state.get("jobs", []):
        parsed.append((job, extract_requirements(job)))
    state["parsed_jobs"] = parsed
    return state
