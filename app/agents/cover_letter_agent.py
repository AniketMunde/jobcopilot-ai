from __future__ import annotations
from app.agents.state import AgentState
from app.services.generator import generate_cover_letter, generate_linkedin_message


def cover_letter_agent(state: AgentState) -> AgentState:
    selected = state.get("selected_match")
    profile = state.get("resume_profile")
    if selected and profile:
        drafts = state.get("application_drafts")
        if drafts:
            drafts.cover_letter = generate_cover_letter(profile, selected)
            drafts.linkedin_message = generate_linkedin_message(profile, selected)
        else:
            from app.models.schemas import ApplicationDrafts
            drafts = ApplicationDrafts(
                cover_letter=generate_cover_letter(profile, selected),
                linkedin_message=generate_linkedin_message(profile, selected),
                resume_suggestions=[],
            )
        state["application_drafts"] = drafts
    return state
