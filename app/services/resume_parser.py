from __future__ import annotations

import re
from pathlib import Path

import fitz
from docx import Document

from app.models.schemas import ResumeProfile
from app.services.skill_library import ALL_SKILLS as COMMON_SKILLS, format_skill, normalize_skill, skill_category

ROLE_PATTERNS: dict[str, list[str]] = {
    "AI Engineer": ["ai engineer", "artificial intelligence engineer", "applied ai", "genai", "generative ai", "agentic ai", "llm"],
    "LLM Engineer": ["llm engineer", "large language model", "rag", "langchain", "langgraph", "prompt engineering", "fine-tuning", "lora"],
    "Machine Learning Engineer": ["machine learning engineer", "ml engineer", "machine learning", "deep learning", "pytorch", "tensorflow", "scikit-learn"],
    "Data Scientist": ["data scientist", "statistics", "forecasting", "experimentation", "a/b testing", "modeling", "prediction"],
    "Data Engineer": ["data engineer", "etl", "data pipeline", "spark", "pyspark", "airflow", "databricks", "data warehouse", "kafka"],
    "Analytics Engineer": ["analytics engineer", "dbt", "snowflake", "semantic layer", "data modeling", "looker"],
    "BI Analyst": ["bi analyst", "business intelligence", "power bi", "tableau", "dashboard", "reporting", "kpi"],
    "Data Analyst": ["data analyst", "sql", "excel", "power bi", "tableau", "analysis", "dashboard"],
    "Business Analyst": ["business analyst", "requirements", "stakeholder", "jira", "brd", "frd", "srs", "uat", "agile"],
}

SECTION_HEADERS = {
    "summary", "profile", "experience", "professional experience", "work experience", "employment", "projects", "project experience",
    "technical skills", "skills", "education", "certifications", "publication", "publications", "research", "awards", "languages"
}


def extract_text_from_file(path: str | Path) -> str:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        with fitz.open(path) as doc:
            return "\n".join(page.get_text() for page in doc)
    if suffix == ".docx":
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)
    if suffix in {".txt", ".md"}:
        return path.read_text(encoding="utf-8", errors="ignore")
    raise ValueError(f"Unsupported file type: {suffix}")


def _clean_line(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip(" •-\t|")


def _find_email(text: str) -> str | None:
    # Handles normal PDFs and common extraction artifacts such as "name [at] email [dot] com".
    m = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    if m:
        return m.group(0)
    normalized = re.sub(r"\s*\[?at\]?\s*", "@", text, flags=re.I)
    normalized = re.sub(r"\s*\[?dot\]?\s*", ".", normalized, flags=re.I)
    m = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", normalized)
    return m.group(0) if m else None


def _find_phone(text: str) -> str | None:
    m = re.search(r"(?:\+?\d[\d\s().-]{7,}\d)", text)
    return re.sub(r"\s+", " ", m.group(0)).strip() if m else None


def _find_links(text: str) -> dict[str, str | None]:
    urls = re.findall(r"(?:https?://)?(?:www\.)?[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:/[^\s,;)]+)?", text)
    github = next((u for u in urls if "github.com" in u.lower()), None)
    linkedin = next((u for u in urls if "linkedin.com" in u.lower()), None)
    portfolio = next((u for u in urls if u not in {github, linkedin} and not re.search(r"@(.*)", u)), None)
    return {"github": github, "linkedin": linkedin, "portfolio": portfolio}


def _guess_name(cleaned: str, email: str | None) -> str | None:
    lines = [_clean_line(l) for l in cleaned.splitlines() if _clean_line(l)]
    bad = {"resume", "curriculum vitae", "cv", "profile", "summary", "education", "experience", "skills"}
    for line in lines[:10]:
        low = line.lower().strip(":")
        if low in bad or "@" in line or "linkedin" in low or "github" in low:
            continue
        if 2 <= len(line.split()) <= 5 and not re.search(r"\d", line) and len(line) <= 80:
            return line
    if email:
        local = email.split("@")[0]
        parts = re.split(r"[._-]+", local)
        if len(parts) >= 2:
            return " ".join(p.title() for p in parts[:3])
    return lines[0][:80] if lines else None


def _extract_skills(text: str) -> list[str]:
    lower = text.lower()
    found = []
    for skill in COMMON_SKILLS:
        pattern = r"(?<![a-z0-9+#])" + re.escape(skill.lower()).replace(r"\ ", r"[\s\-/]+") + r"(?![a-z0-9+#])"
        if re.search(pattern, lower):
            found.append(format_skill(skill))
    return sorted(set(found), key=lambda s: (skill_category(s), s.lower()))


def _extract_target_roles(text: str, skills: list[str]) -> list[str]:
    lower = text.lower()
    scores: dict[str, int] = {}
    skill_text = " ".join(normalize_skill(s) for s in skills)
    combined = lower + " " + skill_text
    for role, hints in ROLE_PATTERNS.items():
        score = 0
        for hint in hints:
            if hint in combined:
                score += 3 if hint in lower[:1200] else 1
        if score:
            scores[role] = score
    # Strong inference rules for resumes that list modern AI/data skills without a title.
    ai_terms = {"llm", "rag", "langchain", "langgraph", "agentic ai", "fine tuning", "fine-tuning", "lora", "transformers"}
    data_eng_terms = {"spark", "pyspark", "airflow", "databricks", "kafka", "etl", "data pipeline"}
    bi_terms = {"power bi", "tableau", "dashboard", "reporting", "kpi"}
    if any(t in combined for t in ai_terms):
        scores["AI Engineer"] = scores.get("AI Engineer", 0) + 4
        scores["LLM Engineer"] = scores.get("LLM Engineer", 0) + 4
        scores["Machine Learning Engineer"] = scores.get("Machine Learning Engineer", 0) + 2
    if any(t in combined for t in data_eng_terms):
        scores["Data Engineer"] = scores.get("Data Engineer", 0) + 4
    if any(t in combined for t in bi_terms):
        scores["BI Analyst"] = scores.get("BI Analyst", 0) + 3
        scores["Data Analyst"] = scores.get("Data Analyst", 0) + 2
    if "requirements" in combined or "jira" in combined or "stakeholder" in combined:
        scores["Business Analyst"] = scores.get("Business Analyst", 0) + 3
    return [r for r, _ in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:6]]


def _estimate_years(text: str) -> float | None:
    lower = text.lower()
    patterns = [
        r"(\d+(?:\.\d+)?)\+?\s+years?\s+(?:of\s+)?experience",
        r"experience\s*[:\-]?\s*(\d+(?:\.\d+)?)\+?\s+years?",
        r"(\d+(?:\.\d+)?)\+?\s+yrs?\s+(?:of\s+)?experience",
    ]
    vals: list[float] = []
    for p in patterns:
        vals.extend(float(x) for x in re.findall(p, lower))
    # Infer from date ranges when explicit years are absent.
    years = re.findall(r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)?\s*\d{0,2},?\s*(20\d{2})\s*[-–]\s*(?:present|current|now|(20\d{2}))", lower)
    for start, end in years:
        try:
            vals.append((int(end or "2026") - int(start)) or 1)
        except Exception:
            pass
    return max(vals) if vals else None


def _infer_experience_band(years: float | None) -> str:
    if years is None:
        return "Unknown"
    if years < 2:
        return "0-2 years"
    if years < 3:
        return "2-3 years"
    if years < 5:
        return "3-5 years"
    if years < 8:
        return "5-8 years"
    return "8+ years"


def _section_lines(text: str, headers: list[str], max_lines: int = 8) -> list[str]:
    lines = [_clean_line(l) for l in text.splitlines()]
    out: list[str] = []
    capture = False
    for line in lines:
        if not line:
            continue
        low = line.lower().strip(":")
        if any(h == low or h in low for h in headers):
            capture = True
            continue
        if capture and low in SECTION_HEADERS:
            break
        if capture and len(line) > 8:
            out.append(line[:260])
        if len(out) >= max_lines:
            break
    return out[:max_lines]


def _extract_certifications(text: str) -> list[str]:
    lines = [_clean_line(l) for l in text.splitlines()]
    cert_keywords = ["certification", "certificate", "certified", "aws", "azure", "google cloud", "scrum", "tableau", "power bi"]
    return [l[:220] for l in lines if any(k in l.lower() for k in cert_keywords) and 8 < len(l) < 220][:10]


def _extract_achievements(text: str) -> list[str]:
    lines = [_clean_line(l) for l in text.splitlines()]
    signal = ["%", "$", "€", "reduced", "improved", "increased", "decreased", "automated", "built", "developed", "optimized", "delivered", "migrated", "created", "enabled", "implemented", "designed", "analyzed"]
    out = []
    for l in lines:
        low = l.lower()
        if 30 <= len(l) <= 280 and (any(s in low for s in signal) or re.search(r"\b\d+(?:\.\d+)?\s?%", l)):
            out.append(l[:280])
    return out[:14]


def _skill_categories(skills: list[str]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for s in skills:
        grouped.setdefault(skill_category(s), []).append(s)
    return {k: sorted(v) for k, v in grouped.items()}


def parse_resume_text(text: str) -> ResumeProfile:
    cleaned = re.sub(r"\n{3,}", "\n\n", text or "").strip()
    email = _find_email(cleaned)
    skills = _extract_skills(cleaned)
    target_roles = _extract_target_roles(cleaned, skills)
    years = _estimate_years(cleaned)
    return ResumeProfile(
        raw_text=cleaned,
        name=_guess_name(cleaned, email),
        email=email,
        phone=_find_phone(cleaned),
        skills=skills,
        roles=target_roles,
        education=_section_lines(cleaned, ["education", "university", "degree", "academic"], 8),
        projects=_section_lines(cleaned, ["projects", "project experience", "portfolio"], 10),
        experience_years=years,
        target_roles=target_roles,
        certifications=_extract_certifications(cleaned),
        achievements=_extract_achievements(cleaned),
        experience_band=_infer_experience_band(years),
        skill_categories=_skill_categories(skills),
    )
