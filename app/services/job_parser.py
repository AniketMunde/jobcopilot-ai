from __future__ import annotations
import re
from app.models.schemas import JobPosting, JobRequirements
from app.services.skill_library import ALL_SKILLS as COMMON_SKILLS, format_skill

SENIORITY = {
    "intern": ["intern", "internship", "working student"],
    "junior": ["junior", "entry level", "graduate"],
    "mid": ["mid", "professional", "experienced"],
    "senior": ["senior", "lead", "principal", "staff"]
}


def extract_requirements(job: JobPosting) -> JobRequirements:
    text = f"{job.title}\n{job.description}".lower()
    required, preferred = set(), set()
    required_markers = ["required", "must have", "you have", "requirements", "essential", "minimum qualifications", "your profile"]
    preferred_markers = ["preferred", "nice to have", "plus", "bonus", "advantage"]
    for skill in COMMON_SKILLS:
        for m in re.finditer(r"(?<![a-z0-9+#])" + re.escape(skill.lower()) + r"(?![a-z0-9+#])", text):
            window = text[max(0, m.start() - 220): min(len(text), m.end() + 220)]
            if any(k in window for k in preferred_markers):
                preferred.add(format_skill(skill))
            elif any(k in window for k in required_markers):
                required.add(format_skill(skill))
            else:
                preferred.add(format_skill(skill))
    years = None
    m = re.findall(r"(\d+(?:\.\d+)?)\+?\s+years?", text)
    if m:
        years = max(float(x) for x in m)
    seniority = None
    for level, words in SENIORITY.items():
        if any(re.search(r"\b" + re.escape(w) + r"\b", job.title.lower()) for w in words):
            seniority = level
            break
    sentences = re.split(r"[\n.;]", job.description)
    responsibilities = [s.strip()[:180] for s in sentences if 40 <= len(s.strip()) <= 220][:8]
    education = []
    for degree in ["bachelor", "master", "phd", "computer science", "engineering", "business analytics"]:
        if degree in text:
            education.append(degree.title())
    return JobRequirements(
        required_skills=sorted(required, key=str.lower),
        preferred_skills=sorted(preferred - required, key=str.lower),
        responsibilities=responsibilities,
        years_required=years,
        education=sorted(set(education)),
        seniority=seniority,
    )
