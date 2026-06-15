from __future__ import annotations

import re
from app.models.schemas import ResumeProfile, MatchResult, ApplicationDrafts, ResumeSuggestion

ACTION_VERBS = [
    "Improved", "Reduced", "Automated", "Built", "Delivered", "Optimized", "Analyzed", "Designed", "Migrated",
    "Created", "Led", "Developed", "Implemented", "Translated", "Streamlined", "Enabled", "Deployed", "Evaluated"
]
SECTION_HEADERS = {"summary", "profile", "experience", "work experience", "professional experience", "projects", "technical skills", "skills", "education"}


def _clean_line(line: str) -> str:
    return re.sub(r"\s+", " ", line or "").strip(" •-\t")


def _has_metric(line: str) -> bool:
    return bool(re.search(r"(\d+(?:\.\d+)?\s?%|\$\d|€\d|\b\d+x\b|\b\d+\+?\b)", line or ""))


def _starts_with_action(line: str) -> bool:
    return any((line or "").lower().startswith(v.lower()) for v in ACTION_VERBS)


def _safe_join(items: list[str], fallback: str, limit: int = 6) -> str:
    vals = []
    seen = set()
    for item in items:
        if item and item.lower() not in seen:
            vals.append(item)
            seen.add(item.lower())
        if len(vals) >= limit:
            break
    return ", ".join(vals) if vals else fallback


def _education_sentence(profile: ResumeProfile) -> str:
    edu = "; ".join(profile.education[:2])
    if edu:
        return edu
    raw = profile.raw_text.lower()
    if "master" in raw or "msc" in raw or "m.sc" in raw:
        return "my master’s-level academic background with strong analytical and technical coursework"
    if "bachelor" in raw or "engineering" in raw:
        return "my academic background in engineering, analytics, and structured problem solving"
    return "my academic background in analytical thinking, technical problem solving, and structured communication"


def _extract_recent_experience(profile: ResumeProfile) -> list[str]:
    lines = [_clean_line(l) for l in profile.raw_text.splitlines() if _clean_line(l)]
    candidates: list[str] = []
    capture = False
    for line in lines:
        low = line.lower().strip(":")
        if low in {"experience", "work experience", "professional experience", "employment"}:
            capture = True
            continue
        if capture and low in SECTION_HEADERS and low not in {"experience", "work experience", "professional experience"}:
            break
        if capture and 28 <= len(line) <= 280:
            candidates.append(line)
        if len(candidates) >= 5:
            break
    if not candidates:
        candidates = profile.achievements[:5]
    return candidates[:4]


def _company_motivation(match: MatchResult) -> str:
    title = (match.job.title or "this role").lower()
    company = match.job.company or "your company"
    jd = (match.job.description or "").lower()
    if any(x in title + jd for x in ["health", "medical", "clinical", "patient"]):
        return f"I am especially interested in {company} because the role connects technology with meaningful operational or user impact in a healthcare-related environment."
    if any(x in title + jd for x in ["ai", "llm", "machine learning", "automation", "agent"]):
        return f"I am especially interested in {company} because the role focuses on applied AI delivery rather than only theoretical experimentation."
    if any(x in title + jd for x in ["data", "analytics", "business intelligence", "dashboard"]):
        return f"I am especially interested in {company} because the role uses data to improve decisions, processes, and measurable business outcomes."
    return f"I am especially interested in {company} because the position combines problem solving, ownership, and practical business impact."


def _target_summary(profile: ResumeProfile, match: MatchResult) -> str:
    skills = match.matched_skills[:8] + match.weak_skills[:3]
    skills_txt = _safe_join(skills, "Python, SQL, analytics, AI tooling, and stakeholder communication", 8)
    years = f"{profile.experience_years:g}+ years of experience" if profile.experience_years else "hands-on experience"
    roles = _safe_join(profile.target_roles, match.job.title or "the target role", 3)
    return (
        f"{roles} candidate with {years}, combining {skills_txt}. "
        f"Experienced in converting technical or business requirements into reliable deliverables, measurable improvements, and stakeholder-ready outputs."
    )


def _rewrite_bullet(line: str, match: MatchResult) -> str:
    line = _clean_line(line)
    skill_phrase = _safe_join(match.matched_skills[:4] + match.weak_skills[:2], "Python, SQL, AI/data tooling, and stakeholder communication", 5)
    if not line:
        return ""
    if _starts_with_action(line):
        base = line.rstrip(".")
    else:
        base = f"Delivered role-relevant outcomes by {line[0].lower() + line[1:]}".rstrip(".")
    if not any(s.lower() in base.lower() for s in match.matched_skills[:6]):
        base = f"{base} using {skill_phrase}"
    if not _has_metric(base):
        base = f"{base}, with impact tracked through quality, speed, adoption, reliability, or stakeholder outcomes"
    return base[:340].rstrip(".") + "."


def _section_rewrite(profile: ResumeProfile, match: MatchResult) -> str:
    matched = _safe_join(match.matched_skills, "Python, SQL, AI/data tooling, analytics, and stakeholder communication", 8)
    roles = _safe_join(profile.target_roles, match.job.title or "target role", 3)
    return (
        "Professional Summary\n"
        f"{_target_summary(profile, match)}\n\n"
        "Core Skills Aligned to This Role\n"
        f"{matched}\n\n"
        "Positioning Note\n"
        "Keep this section truthful. Add missing JD tools only if you have hands-on proof from work, thesis, projects, or a current build."
    )


def generate_resume_suggestions(profile: ResumeProfile, match: MatchResult) -> list[ResumeSuggestion]:
    suggestions: list[ResumeSuggestion] = [ResumeSuggestion(
        section="Professional Summary — full section rewrite",
        current_text="Current resume summary is missing, generic, or not clearly targeted to this selected job.",
        suggested_text=_section_rewrite(profile, match),
        reason="Places the strongest truthful role, skill, and delivery signals at the top of the resume before recruiters reach the experience section.",
        confidence="high",
    )]

    raw_lines = [_clean_line(l) for l in profile.raw_text.splitlines() if len(_clean_line(l)) > 28]
    relevant_terms = [s.lower() for s in match.matched_skills + match.weak_skills] + [
        "llm", "rag", "model", "python", "sql", "dashboard", "pipeline", "analysis", "report", "stakeholder", "automation",
        "requirements", "pytorch", "fastapi", "streamlit", "tableau", "power bi", "jira", "agile", "data"
    ]
    added = 0
    for line in raw_lines[:160]:
        lower = line.lower().strip(":")
        if lower in SECTION_HEADERS:
            continue
        if not any(t in lower for t in relevant_terms):
            continue
        suggestions.append(ResumeSuggestion(
            section="Experience / Project bullet rewrite",
            current_text=line,
            suggested_text=_rewrite_bullet(line, match),
            reason=f"Keeps your original claim but improves grammar, action/result structure, and alignment to {match.job.title}. Add exact metrics only where truthful.",
            confidence="medium" if _has_metric(line) else "needs_user_metric",
        ))
        added += 1
        if added >= 7:
            break

    if match.missing_skills:
        priority = ", ".join(match.missing_skills[:6])
        suggestions.append(ResumeSuggestion(
            section="Skills / project gap handling",
            current_text="Missing or weakly evidenced JD skills: " + priority,
            suggested_text=(
                "Do not add these as mastered skills unless true. For high-priority gaps, create a small proof project and list it as: "
                f"'Built a focused project using {priority} to demonstrate job-relevant capability.'"
            ),
            reason="Improves ATS relevance without fabricating experience.",
            confidence="high",
        ))
    return suggestions[:10]


def generate_cover_letter(profile: ResumeProfile, match: MatchResult) -> str:
    name = profile.name or "Candidate"
    company = match.job.company or "your company"
    role = match.job.title or "the advertised role"
    education = _education_sentence(profile)
    recent_items = _extract_recent_experience(profile)
    recent = "; ".join(recent_items[:3]) if recent_items else "practical AI, analytics, and technical project work relevant to the role"
    matched = _safe_join(match.matched_skills, "Python, SQL, AI/data tooling, analytics, and stakeholder communication", 8)
    responsibilities = "; ".join(match.requirements.responsibilities[:2]) or "the responsibilities described in the job posting"
    achievements = "; ".join(profile.achievements[:2]) or "building technical outputs, improving processes, and communicating results clearly"
    motivation = _company_motivation(match)

    return f"""Dear Hiring Team,

I am writing to apply for the {role} position at {company}. I am interested in this opportunity because it aligns with my background in technical problem solving, applied data/AI work, and delivery-focused execution.

From an education perspective, {education} has helped me build a strong foundation in analytical reasoning, structured communication, and technical implementation. This foundation is relevant for the role because it involves {responsibilities}.

In my recent experience, I have worked on {recent}. These experiences helped me strengthen the ability to translate requirements into practical outputs, work with technical tools, and communicate results in a way that supports decision-making and delivery.

The strongest match between my profile and this job is in {matched}. These skills connect directly to the role because they support analysis, implementation, documentation, collaboration, and reliable execution. My achievement evidence includes {achievements}.

{motivation} I would be motivated to contribute with a combination of hands-on technical ability, fast learning, and a careful approach to solving real business or product problems.

Thank you for considering my application. I would welcome the opportunity to discuss how my background can support {company}'s goals for this position.

Sincerely,
{name}
""".strip()


def generate_linkedin_message(profile: ResumeProfile, match: MatchResult) -> str:
    skills = _safe_join(match.matched_skills, "AI/data tools, analytics, and stakeholder communication", 5)
    name = profile.name or "Candidate"
    role = match.job.title or "the open role"
    company = match.job.company or "your company"
    return f"""Short recruiter message:
Hi [Name], I came across the {role} position at {company} and wanted to reach out. My background aligns with the role through {skills}, and I would be glad to share how my recent project and experience work could support your team. Thank you for considering my profile.

Slightly detailed hiring manager message:
Hi [Name], I noticed the {role} opening at {company}. My profile combines {skills} with hands-on delivery experience and a strong interest in building practical, reliable solutions. I was especially interested in this role because it appears to connect technical execution with real business or product impact. I would appreciate the chance to connect and learn whether my background could be relevant for your team.

Follow-up after 3-5 days:
Hi [Name], I wanted to follow up on my previous message regarding the {role} position at {company}. I remain very interested and would be happy to share a short summary of my most relevant experience if useful. Thank you again for your time.

Signature:
{name}
""".strip()


def generate_application_drafts(profile: ResumeProfile, match: MatchResult) -> ApplicationDrafts:
    return ApplicationDrafts(
        cover_letter=generate_cover_letter(profile, match),
        linkedin_message=generate_linkedin_message(profile, match),
        resume_suggestions=generate_resume_suggestions(profile, match),
    )
