from __future__ import annotations

from rapidfuzz import fuzz

from app.models.schemas import JobPosting, JobRequirements, MatchResult, ResumeProfile
from app.services.model_service import get_model_service
from app.services.skill_library import normalize_skill as _normalize

ROLE_GROUPS = {
    "ai": {"ai engineer", "applied ai", "llm", "machine learning", "ml engineer", "data scientist", "nlp", "genai", "generative ai"},
    "data_engineering": {"data engineer", "analytics engineer", "etl", "pipeline", "spark", "databricks", "airflow"},
    "analytics": {"data analyst", "business analyst", "bi analyst", "business intelligence", "analytics", "reporting"},
}

HIGH_SIGNAL = {
    "llm", "rag", "langchain", "langgraph", "machine learning", "pytorch", "tensorflow", "transformers", "hugging face",
    "fastapi", "docker", "aws", "azure", "gcp", "spark", "pyspark", "databricks", "airflow", "kafka", "sql", "python",
    "power bi", "tableau", "business analysis", "requirements gathering", "stakeholder management", "jira",
}


def _skill_match(resume_skills: list[str], job_skills: list[str]) -> tuple[float, list[str], list[str], list[str]]:
    r_norm = {_normalize(s): s for s in resume_skills if s}
    matched, weak, missing = [], [], []
    weighted_total = 0.0
    weighted_hit = 0.0
    for js in job_skills:
        njs = _normalize(js)
        if not njs:
            continue
        weight = 1.35 if njs in HIGH_SIGNAL else 1.0
        weighted_total += weight
        if njs in r_norm:
            matched.append(js)
            weighted_hit += weight
        else:
            best = max([fuzz.token_set_ratio(njs, rs) for rs in r_norm] or [0])
            if best >= 78:
                weak.append(js)
                weighted_hit += weight * 0.55
            else:
                missing.append(js)
    if weighted_total == 0:
        # If the parser found no explicit JD skills, don't punish too hard; semantic/reranker still decide.
        return 62.0, matched, weak, missing
    score = (weighted_hit / weighted_total) * 100
    return min(score, 100.0), matched, weak, missing


def _experience_score(profile: ResumeProfile, req: JobRequirements) -> float:
    if req.years_required is None:
        return 82.0
    if profile.experience_years is None:
        # Unknown should not destroy good early-career matches.
        return 68.0 if req.years_required <= 3 else 55.0
    if profile.experience_years >= req.years_required:
        return 100.0
    ratio = profile.experience_years / max(req.years_required, 1)
    return max(35.0, ratio * 100)


def _role_keywords(profile: ResumeProfile) -> str:
    return " ".join((profile.target_roles or []) + (profile.roles or []) + profile.skills[:20]).lower()


def _role_score(profile: ResumeProfile, job: JobPosting) -> float:
    target = _role_keywords(profile)
    doc = f"{job.title} {job.description[:1600]}".lower()
    if not doc.strip():
        return 0.0
    bonus = 0
    for terms in ROLE_GROUPS.values():
        if any(t in target for t in terms) and any(t in doc for t in terms):
            bonus += 18
    model_score = get_model_service().cosine_scores(target, [doc])[0] if target.strip() else 45.0
    return min(100.0, model_score + bonus)


def _education_score(profile: ResumeProfile, req: JobRequirements) -> float:
    if not req.education:
        return 82.0
    profile_text = " ".join(profile.education + [profile.raw_text[:1000]]).lower()
    if any(e.lower() in profile_text for e in req.education):
        return 100.0
    if any(x in profile_text for x in ["master", "msc", "m.sc", "bachelor", "b.sc", "business analytics", "computer", "engineering", "data science"]):
        return 82.0
    return 58.0


def _title_alignment_bonus(profile: ResumeProfile, job: JobPosting) -> float:
    roles = " ".join(profile.target_roles or []).lower()
    title = (job.title or "").lower()
    resume_skills = {_normalize(s) for s in profile.skills}
    bonus = 0.0
    if any(x in roles for x in ["ai engineer", "llm engineer", "machine learning engineer"]) and any(x in title for x in ["ai", "machine learning", "ml", "llm", "applied ai"]):
        bonus += 8
    if any(x in roles for x in ["data engineer", "analytics engineer"]) and any(x in title for x in ["data engineer", "analytics engineer", "etl", "platform"]):
        bonus += 7
    if any(x in roles for x in ["business analyst", "data analyst", "bi analyst"]) and any(x in title for x in ["analyst", "business intelligence", "bi", "analytics"]):
        bonus += 6
    # If an AI resume hits an AI job, avoid unrealistically low scores caused by sparse JD parsing.
    if {"llm", "rag", "langchain"}.intersection(resume_skills) and any(x in title for x in ["ai", "llm", "machine learning", "ml"]):
        bonus += 6
    return bonus


def _calibrate_fit(raw_fit: float, profile: ResumeProfile, job: JobPosting, matched: list[str], semantic: float, rerank: float) -> float:
    title = (job.title or "").lower()
    resume_skills = {_normalize(s) for s in profile.skills}
    fit = raw_fit + _title_alignment_bonus(profile, job)
    # Strong matches should appear in the 75-90 range when both title and AI/data skill evidence align.
    if any(x in title for x in ["ai", "llm", "machine learning", "ml engineer", "applied ai"]):
        if len({"llm", "rag", "langchain", "machine learning", "pytorch", "transformers"}.intersection(resume_skills)) >= 3:
            fit = max(fit, 74 + min(10, len(matched)))
    if any(x in title for x in ["data engineer", "analytics engineer"]):
        if len({"python", "sql", "etl", "spark", "pyspark", "airflow", "databricks"}.intersection(resume_skills)) >= 3:
            fit = max(fit, 70 + min(10, len(matched)))
    if any(x in title for x in ["analyst", "business intelligence", "bi"]):
        if len({"sql", "python", "power bi", "tableau", "business analysis", "jira"}.intersection(resume_skills)) >= 3:
            fit = max(fit, 70 + min(10, len(matched)))
    # Prevent very high scores when both model signals are weak and skill overlap is limited.
    if semantic < 35 and rerank < 35 and len(matched) <= 1:
        fit = min(fit, 58)
    return round(max(0.0, min(96.0, fit)), 2)


def score_job(profile: ResumeProfile, job: JobPosting, req: JobRequirements) -> MatchResult:
    all_job_skills = sorted(set(req.required_skills + req.preferred_skills), key=str.lower)
    resume_query = "Represent this candidate for job matching: " + " ".join((profile.target_roles or []) + profile.skills) + "\n" + profile.raw_text[:3500]
    job_doc = f"{job.title}\n{job.company}\n{job.location}\n{job.description[:5000]}"
    semantic = get_model_service().cosine_scores(resume_query, [job_doc])[0]
    rerank = get_model_service().rerank_scores(resume_query[:1200], [job_doc[:1800]])[0]
    skill_score, matched, weak, missing = _skill_match(profile.skills, all_job_skills)
    exp_score = _experience_score(profile, req)
    role_score = _role_score(profile, job)
    edu_score = _education_score(profile, req)
    # More interpretable v5.2 score: role + skills drive the score, models verify semantic fit.
    raw_fit = (0.35 * skill_score) + (0.25 * role_score) + (0.15 * exp_score) + (0.15 * rerank) + (0.06 * semantic) + (0.04 * edu_score)
    fit = _calibrate_fit(raw_fit, profile, job, matched + weak, semantic, rerank)
    explanation = (
        f"Fit is {fit} (heuristic index, not a probability). Base score uses 35% skills, 25% role alignment, 15% experience, 15% cross-encoder reranking, "
        f"6% embedding similarity, and 4% education. Model signals: semantic {semantic:.1f}, reranker {rerank:.1f}, role {role_score:.1f}. "
        f"Title bonuses, category floors and weak-signal caps apply after this blend; see docs/SCORING.md. "
        f"Matched skills: {', '.join(matched[:10]) or 'limited explicit overlap'}. "
        f"Weak/partial skills: {', '.join(weak[:6]) or 'none'}. "
        f"Main gaps: {', '.join(missing[:8]) or 'no major explicit gaps detected'}. "
        f"Experience signal: {exp_score:.1f}."
    )
    return MatchResult(
        job=job,
        requirements=req,
        fit_score=fit,
        semantic_score=round(semantic, 2),
        skill_score=round(skill_score, 2),
        experience_score=round(exp_score, 2),
        matched_skills=matched,
        weak_skills=weak,
        missing_skills=missing,
        explanation=explanation,
    )
