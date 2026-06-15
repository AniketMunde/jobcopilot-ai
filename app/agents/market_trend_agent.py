from __future__ import annotations
from collections import Counter
from statistics import mean
from app.agents.state import AgentState
from app.services.skill_library import normalize_skill, format_skill, skill_category, SOFT_OR_LOW_SIGNAL


def market_trend_agent(state: AgentState) -> AgentState:
    matches = state.get("matches", []) or []
    skill_counter: Counter[str] = Counter()
    category_counter: Counter[str] = Counter()
    location_counter: Counter[str] = Counter()
    company_counter: Counter[str] = Counter()
    source_counter: Counter[str] = Counter()
    exp_counter: Counter[str] = Counter()
    scores = []
    remote_count = 0

    for m in matches:
        scores.append(float(m.fit_score))
        source_counter[m.job.source or "unknown"] += 1
        if m.job.company:
            company_counter[m.job.company] += 1
        if m.job.location:
            location_counter[m.job.location.split(",")[0].strip() or m.job.location] += 1
        if m.job.remote:
            remote_count += 1
        if m.requirements.seniority:
            exp_counter[m.requirements.seniority] += 1
        for s in list(m.requirements.required_skills) + list(m.requirements.preferred_skills):
            ns = normalize_skill(s)
            if ns and ns not in SOFT_OR_LOW_SIGNAL:
                display = format_skill(ns)
                skill_counter[display] += 1
                category_counter[skill_category(ns)] += 1

    total = max(len(matches), 1)
    trend = {
        "jobs_analyzed": len(matches),
        "average_fit_score": round(mean(scores), 1) if scores else 0,
        "remote_share_pct": round((remote_count / total) * 100, 1) if matches else 0,
        "top_skills": [{"skill": k, "count": v, "job_share_pct": round(v / total * 100, 1), "category": skill_category(k)} for k, v in skill_counter.most_common(18)],
        "top_skill_categories": [{"category": k, "count": v} for k, v in category_counter.most_common(8)],
        "top_companies": [{"company": k, "count": v} for k, v in company_counter.most_common(10)],
        "top_locations": [{"location": k, "count": v} for k, v in location_counter.most_common(10)],
        "source_mix": dict(source_counter),
        "experience_mix": dict(exp_counter),
        "recommendation": "Use top market skills to tune the resume summary and choose portfolio projects. Add Adzuna and Jooble keys later to improve source coverage beyond Arbeitnow/Remotive/Berlin Startup Jobs.",
    }
    state["market_trends"] = trend
    return state
