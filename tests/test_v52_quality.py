from app.models.schemas import JobPosting
from app.services.job_parser import extract_requirements
from app.services.resume_parser import parse_resume_text
from app.services.scoring import score_job
from app.services.generator import generate_application_drafts


def test_v52_resume_intelligence_ai_profile_and_application_quality():
    cv = """
    Aniket Ramchandra Munde
    aniket@example.com
    Master of Science in AI and Data Analytics
    3 years experience
    Built RAG systems using LangChain, LangGraph, FAISS, embeddings, FastAPI, Streamlit, PyTorch, Transformers, Hugging Face, LoRA fine-tuning, Qwen LLM, vLLM and Docker.
    Developed benchmarking workflows and improved model accuracy by 95% using Python, SQL, AWS and Git.
    """
    profile = parse_resume_text(cv)
    assert profile.email == "aniket@example.com"
    assert "AI Engineer" in profile.target_roles
    assert "LLM Engineer" in profile.target_roles
    assert profile.experience_band == "3-5 years"

    job = JobPosting(
        id="1",
        title="Applied AI Developer - Remote",
        company="dexter health",
        location="Remote Europe",
        source="test",
        description="We need an Applied AI Developer with Python, LLM, RAG, LangChain, FastAPI, Docker, vector databases, prompt engineering, machine learning and APIs. 2+ years experience preferred.",
    )
    req = extract_requirements(job)
    match = score_job(profile, job, req)
    assert match.fit_score >= 75
    drafts = generate_application_drafts(profile, match)
    assert "From an education perspective" in drafts.cover_letter
    assert "In my recent experience" in drafts.cover_letter
    assert "The strongest match" in drafts.cover_letter
    assert "Short recruiter message" in drafts.linkedin_message
    assert any("Current resume summary" in s.current_text or s.current_text for s in drafts.resume_suggestions)
