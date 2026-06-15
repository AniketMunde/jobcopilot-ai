from __future__ import annotations
from app.agents.state import AgentState
from app.services.generator import generate_resume_suggestions


def resume_optimization_agent(state: AgentState) -> AgentState:
    selected = state.get("selected_match")
    profile = state.get("resume_profile")
    if selected and profile:
        drafts = state.get("application_drafts")
        suggestions = generate_resume_suggestions(profile, selected)
        if drafts:
            drafts.resume_suggestions = suggestions
        else:
            from app.models.schemas import ApplicationDrafts
            drafts = ApplicationDrafts(cover_letter="", linkedin_message="", resume_suggestions=suggestions)
        state["application_drafts"] = drafts
    return state
