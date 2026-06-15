from __future__ import annotations
from app.agents.state import AgentState
from app.agents.gap_analysis_agent import gap_analysis_agent
from app.agents.resume_optimization_agent import resume_optimization_agent
from app.agents.cover_letter_agent import cover_letter_agent


def application_agent(state: AgentState) -> AgentState:
    state = gap_analysis_agent(state)
    state = resume_optimization_agent(state)
    state = cover_letter_agent(state)
    return state
