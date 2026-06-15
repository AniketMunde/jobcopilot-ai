from __future__ import annotations
from collections import Counter, defaultdict

from app.agents.state import AgentState
from app.services.skill_library import HIGH_VALUE_SKILLS, SOFT_OR_LOW_SIGNAL, normalize_skill, format_skill, skill_category

CAREER_TRACKS = {
    "AI / LLM Engineer": {"llm", "rag", "langchain", "langgraph", "machine learning", "pytorch", "transformers", "hugging face", "fastapi", "docker", "vector database", "generative ai", "agentic ai"},
    "Data Engineer": {"python", "sql", "spark", "pyspark", "airflow", "databricks", "kafka", "etl", "data pipeline", "snowflake", "dbt", "aws", "azure"},
    "Data Scientist": {"python", "sql", "machine learning", "statistics", "forecasting", "experimentation", "scikit-learn", "tensorflow", "pytorch"},
    "BI / Data Analyst": {"sql", "python", "power bi", "tableau", "excel", "dashboard", "reporting", "kpi", "business intelligence", "statistics"},
    "Business Analyst": {"business analysis", "requirements gathering", "stakeholder management", "jira", "agile", "brd", "frd", "srs", "uat", "process improvement"},
}


def _priority(skill: str) -> tuple[int, str]:
    n = normalize_skill(skill)
    if n in HIGH_VALUE_SKILLS and n not in SOFT_OR_LOW_SIGNAL:
        return (0, skill.lower())
    if n in SOFT_OR_LOW_SIGNAL:
        return (2, skill.lower())
    return (1, skill.lower())


def _track_scores(resume_skills: set[str], market_skills: Counter[str]) -> list[dict]:
    rows = []
    for track, required in CAREER_TRACKS.items():
        overlap = required.intersection(resume_skills)
        market_overlap = sum(market_skills.get(format_skill(s), 0) for s in required)
        score = round((len(overlap) / max(len(required), 1)) * 70 + min(30, market_overlap * 2), 1)
        rows.append({
            "career_track": track,
            "readiness_pct": min(100, score),
            "matched_core_skills": ", ".join(format_skill(s) for s in sorted(overlap)) or "Limited explicit evidence",
            "next_skills_to_add": ", ".join(format_skill(s) for s in sorted(required - overlap)[:5]),
        })
    return sorted(rows, key=lambda r: r["readiness_pct"], reverse=True)


def career_intelligence_agent(state: AgentState) -> AgentState:
    matches = state.get("matches", [])
    profile = state.get("resume_profile")
    resume_skills = {normalize_skill(s) for s in getattr(profile, "skills", [])}

    skill_counts: Counter[str] = Counter()
    missing_counts: Counter[str] = Counter()
    matched_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()
    source_counts: Counter[str] = Counter()
    location_counts: Counter[str] = Counter()
    score_buckets = defaultdict(int)

    for m in matches:
        req_skills = sorted(set(m.requirements.required_skills + m.requirements.preferred_skills), key=str.lower)
        for s in req_skills:
            canonical = normalize_skill(s)
            display = format_skill(canonical)
            skill_counts[display] += 1
            category_counts[skill_category(canonical)] += 1
            if canonical in resume_skills:
                matched_counts[display] += 1
            else:
                missing_counts[display] += 1
        source_counts[m.job.source or "unknown"] += 1
        location_counts[m.job.location or m.job.country or "unknown"] += 1
        if m.fit_score >= 85:
            score_buckets["excellent_85_plus"] += 1
        elif m.fit_score >= 70:
            score_buckets["good_70_84"] += 1
        elif m.fit_score >= 55:
            score_buckets["medium_55_69"] += 1
        else:
            score_buckets["low_below_55"] += 1

    total = max(len(matches), 1)
    ranked_skills = sorted(skill_counts.items(), key=lambda kv: (-kv[1], _priority(kv[0])))
    top_skills = [
        {"skill": k, "count": v, "job_share_pct": round(v / total * 100, 1), "category": skill_category(k)}
        for k, v in ranked_skills[:25]
    ]
    missing_ranked = sorted(missing_counts.items(), key=lambda kv: (-kv[1], _priority(kv[0])))
    strategic_gaps = [
        {"skill": k, "missing_in_jobs": v, "job_share_pct": round(v / total * 100, 1), "priority": "high" if normalize_skill(k) in HIGH_VALUE_SKILLS else "medium"}
        for k, v in missing_ranked if normalize_skill(k) not in SOFT_OR_LOW_SIGNAL
    ][:15]
    already_strong = [k for k, _ in sorted(matched_counts.items(), key=lambda kv: (-kv[1], _priority(kv[0])))[:15]]
    track_rows = _track_scores(resume_skills, skill_counts)

    best = matches[0] if matches else None
    if best:
        best_track = track_rows[0]["career_track"] if track_rows else "your strongest target track"
        top_gap = strategic_gaps[0]["skill"] if strategic_gaps else "one repeated JD skill"
        recommendation = (
            f"Best current match is {best.job.title} at {best.job.company} ({best.fit_score:.0f}%). "
            f"Your strongest career direction from this search is {best_track}. "
            f"Use strong repeated skills ({', '.join(already_strong[:5]) or 'your current strongest skills'}) in the summary and first two bullets. "
            f"Prioritize {top_gap} only if you can truthfully evidence it through work, thesis, or a project."
        )
    else:
        recommendation = "No jobs were available for career intelligence. Add Adzuna/Jooble keys or broaden the query."

    state["career_intelligence"] = {
        "jobs_analyzed": len(matches),
        "top_market_skills": top_skills,
        "strategic_missing_skills": strategic_gaps,
        "already_strong_skills": already_strong,
        "career_track_readiness": track_rows,
        "market_skill_categories": dict(category_counts.most_common()),
        "source_mix": dict(source_counts),
        "top_locations": dict(location_counts.most_common(10)),
        "score_distribution": dict(score_buckets),
        "recommendation": recommendation,
    }
    return state
