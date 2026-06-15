from __future__ import annotations

from app.models.schemas import JobPosting, JobRequirements

BANDS = {
    "Any": (None, None),
    "0-2 years": (0, 2),
    "2-3 years": (2, 3),
    "3-5 years": (3, 5),
    "5-8 years": (5, 8),
    "8+ years": (8, None),
    "5+ years": (5, None),
}

JUNIOR_WORDS = {"intern", "internship", "working student", "graduate", "entry level", "junior", "trainee", "associate"}
MID_WORDS = {"mid", "professional", "experienced", "consultant"}
SENIOR_WORDS = {"senior", "lead", "principal", "staff", "manager", "head of", "director"}


def infer_year_band(job: JobPosting, req: JobRequirements | None = None) -> str:
    req = req or JobRequirements()
    text = f"{job.title} {job.description}".lower()
    years = req.years_required
    if years is not None:
        if years < 2:
            return "0-2 years"
        if years < 3:
            return "2-3 years"
        if years < 5:
            return "3-5 years"
        if years < 8:
            return "5-8 years"
        return "8+ years"
    if any(w in text for w in SENIOR_WORDS):
        return "5-8 years"
    if any(w in text for w in MID_WORDS):
        return "3-5 years"
    if any(w in text for w in JUNIOR_WORDS):
        return "0-2 years"
    return "Unknown"


def allowed_by_experience_filter(job: JobPosting, req: JobRequirements | None, experience_filter: str) -> bool:
    if not experience_filter or experience_filter == "Any":
        return True
    band = infer_year_band(job, req)
    if band == "Unknown":
        return True  # do not hide jobs when source lacks years; show but label as unknown
    return band == experience_filter
