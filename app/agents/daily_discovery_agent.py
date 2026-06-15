from __future__ import annotations
from app.agents.state import AgentState


def daily_discovery_agent(state: AgentState) -> AgentState:
    matches = state.get("matches", [])
    state["daily_report"] = {
        "new_jobs_found": len(matches),
        "excellent_matches": len([m for m in matches if m.fit_score >= 85]),
        "good_matches": len([m for m in matches if 70 <= m.fit_score < 85]),
        "top_companies": [m.job.company for m in matches[:10]],
        "note": "Schedule scripts/daily_discovery.py with Windows Task Scheduler for daily alerts.",
    }
    return state
