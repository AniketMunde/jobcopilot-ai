from __future__ import annotations
from app.agents.state import AgentState


def application_tracker_agent(state: AgentState) -> AgentState:
    # Lightweight local tracker summary. Persistent actions are handled by app.services.tracker.
    matches = state.get("matches", [])
    state["tracker_summary"] = {
        "recommended_next_actions": [
            "Save the top 5 jobs above 75% fit.",
            "Tailor resume for the selected job before applying.",
            "Track status as Saved, Applied, Interview, Rejected, or Offer.",
        ],
        "top_job_ids": [m.job.id for m in matches[:5]],
    }
    return state
