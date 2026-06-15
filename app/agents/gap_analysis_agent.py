from __future__ import annotations
from collections import Counter
from app.agents.state import AgentState


def gap_analysis_agent(state: AgentState) -> AgentState:
    matches = state.get("matches", [])
    selected_id = state.get("selected_job_id")
    selected = None
    if selected_id:
        selected = next((m for m in matches if m.job.id == selected_id), None)
    if selected is None and matches:
        selected = matches[0]
    state["selected_match"] = selected
    if not selected:
        state["gap_report"] = {"missing": [], "weak": [], "priority_plan": []}
        return state
    priority = []
    for skill in selected.missing_skills[:10]:
        priority.append({"skill": skill, "reason": "Required/preferred in selected job but not explicit in CV", "priority": "High"})
    for skill in selected.weak_skills[:6]:
        priority.append({"skill": skill, "reason": "Related signal exists but wording is weak", "priority": "Medium"})
    state["gap_report"] = {
        "job_title": selected.job.title,
        "company": selected.job.company,
        "fit_score": selected.fit_score,
        "matched": selected.matched_skills,
        "weak": selected.weak_skills,
        "missing": selected.missing_skills,
        "priority_plan": priority,
    }
    return state
