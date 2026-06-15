from __future__ import annotations
from app.agents.state import AgentState
from app.services.resume_parser import parse_resume_text


def resume_intelligence_agent(state: AgentState) -> AgentState:
    profile = parse_resume_text(state["cv_text"])
    state["resume_profile"] = profile
    # Backward compatibility for older UI/API references.
    state["profile"] = profile
    return state
