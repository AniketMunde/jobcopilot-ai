from datetime import datetime, timezone, timedelta
from io import BytesIO

import pytest

from app.models.schemas import JobPosting, JobRequirements, ResumeProfile, PipelineRequest
from app.services.uploads import extract_cv, UploadError, MAX_CV_BYTES
from app.utils.datetime_utils import is_fresh, parse_datetime
from app.utils.job_filters import validated_url, canonical_url, matches_location, matches_query
from app.services.experience_filter import allowed_by_experience_filter, infer_year_band


@pytest.mark.parametrize("value", [None, "", "invalid", 10**30, float("inf")])
def test_invalid_dates_stay_unknown(value):
    assert parse_datetime(value) is None
    assert not is_fresh(parse_datetime(value), 24)


def test_freshness_utc_boundary():
    now = datetime(2026, 12, 20, 13, tzinfo=timezone.utc)
    assert is_fresh(now - timedelta(hours=24), 24)
    assert not is_fresh(now - timedelta(hours=24, seconds=1), 24)
    assert not is_fresh(now + timedelta(seconds=1), 24)
    assert parse_datetime("2026-12-20T14:00:00+01:00") == now
    assert parse_datetime(1797771600000) is not None


@pytest.mark.parametrize("url", ["javascript:alert(1)", "file:///C:/cv", "https://user:pass@example.org",
    "http://localhost/cv", "http://127.0.0.1/cv", "http://10.0.0.1", "https://example.org/\ncv",
    "https://example.org:bad", "https://example.org/<script>"])
def test_unsafe_links_are_removed(url):
    assert validated_url(url) == ""


def test_duplicate_url_preserves_case_and_identity():
    assert canonical_url("https://JOBS.example.org/Role/A/?utm_source=x#apply") == "https://jobs.example.org/Role/A"
    assert canonical_url("https://jobs.example.org/Role/A") != canonical_url("https://jobs.example.org/role/a")
    assert canonical_url("https://jobs.example.org/job?id=1") != canonical_url("https://jobs.example.org/job?id=2")


@pytest.mark.parametrize("selected,location,remote,expected", [
    (["Germany"], "Berlin, Germany", False, True),
    (["Austria"], "Berlin, Germany", False, False),
    (["Europe Remote"], "Berlin, Germany", False, False),
    (["Europe Remote"], "Remote - USA", True, False),
    (["Europe Remote"], "Europe", True, True),
    (["Germany"], "Worldwide", True, True),
    (["Germany"], "Remote", True, False),
    (["Netherlands"], "Austria", False, False),
])
def test_location_uses_evidence(selected, location, remote, expected):
    assert matches_location(selected, location, "", remote) is expected


def test_query_boolean_tokens_do_not_corrupt_words():
    assert matches_location(["Germany"], "Berlin", "DE")
    assert matches_query("ORACLE or C++", "Oracle Engineer", "")
    assert matches_query("SQL AND Python", "SQL developer", "")
    assert not matches_query("R", "Director", "")
    assert not matches_query("SQL", "NoSQL", "")


def test_experience_5plus_and_title_boundaries(job):
    assert allowed_by_experience_filter(job, JobRequirements(years_required=8), "5+ years")
    assert not allowed_by_experience_filter(job, JobRequirements(years_required=3), "5+ years")
    assert infer_year_band(job.model_copy(update={"title": "Engineer", "description": "Work with stakeholders and management"})) == "Unknown"
    assert infer_year_band(job.model_copy(update={"title": "Senior Engineer"})) == "5-8 years"


@pytest.mark.parametrize("field,value", [("cv_text"," "), ("max_jobs",0), ("max_jobs",101),
    ("freshness_hours",0), ("query"," "), ("locations",[]), ("experience_filter","expert")])
def test_search_bounds(field, value):
    with pytest.raises(ValueError):
        PipelineRequest(**({"cv_text":"CV"} | {field:value}))


@pytest.mark.parametrize("data,name,mime,code", [
    (b"x"*(MAX_CV_BYTES+1),"cv.txt","text/plain",413),
    (b"x","cv.exe","application/octet-stream",415),
    (b"x","cv.pdf","text/plain",415),
    (b"not a pdf","cv.pdf","application/pdf",422),
    (b"PKbad","cv.docx",None,422),
    (b"\x00cv","cv.txt",None,422),
    (b"\xff","cv.txt",None,422),
    (b"  ","cv.txt",None,422),
    (b"x"*100001,"cv.txt",None,413),
], ids=["oversize", "extension", "mime", "pdf", "docx", "nul", "encoding", "blank", "text-limit"])
def test_upload_rejections_are_bounded(data,name,mime,code):
    with pytest.raises(UploadError) as err:
        extract_cv(data,name,mime)
    assert err.value.status_code == code


def test_text_upload_cannot_write_supplied_path(tmp_path):
    target = tmp_path / "outside.txt"
    assert extract_cv(b"Python CV", str(target), "text/plain") == "Python CV"
    assert not target.exists()


@pytest.mark.parametrize("fail", [False, True])
def test_binary_temp_cleanup_on_success_and_parser_failure(monkeypatch, fail):
    import app.services.uploads as uploads
    paths=[]
    def parser(path):
        paths.append(path)
        assert path.exists()
        if fail:
            raise RuntimeError("PRIVATE CV CONTENT")
        return "CV extracted"
    monkeypatch.setattr(uploads, "extract_text_from_file", parser)
    if fail:
        with pytest.raises(UploadError) as err:
            extract_cv(b"%PDF-1.7 fixture", "../../private.pdf", "application/pdf")
        assert "PRIVATE" not in str(err.value)
    else:
        assert extract_cv(b"%PDF-1.7 fixture", "../../private.pdf") == "CV extracted"
    assert paths and all(not p.exists() and not p.parent.exists() for p in paths)


def test_real_pdf_and_docx_extraction():
    import fitz
    from docx import Document
    with fitz.open() as pdf:
        page=pdf.new_page()
        page.insert_text((72,72), "Fixture CV: Python")
        assert "Python" in extract_cv(pdf.tobytes(), "cv.pdf")
    document=Document()
    document.add_paragraph("Fixture CV: SQL")
    data=BytesIO()
    document.save(data)
    assert "SQL" in extract_cv(data.getvalue(), "cv.docx")


def test_docx_expansion_bound():
    from zipfile import ZipFile, ZIP_DEFLATED
    data=BytesIO()
    with ZipFile(data,"w",ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"x"*(20*1024*1024+1))
    with pytest.raises(UploadError) as err:
        extract_cv(data.getvalue(),"cv.docx")
    assert err.value.status_code == 413


def test_empty_fallback_model_is_defined():
    from app.services.model_service import get_model_service
    svc=get_model_service()
    assert svc.status == "disabled"
    assert svc.cosine_scores("the", ["and"]) == [0]
    assert svc.rerank_scores("", [""]) == [0]


@pytest.mark.parametrize("fail", [False, True])
def test_model_loading_is_cache_only_and_observable(monkeypatch, fail):
    import sys
    from types import ModuleType
    from unittest.mock import Mock
    from app.core.config import get_settings
    from app.services.model_service import LocalModelService
    module = ModuleType("sentence_transformers")
    module.SentenceTransformer = Mock(side_effect=RuntimeError("PRIVATE") if fail else None)
    module.CrossEncoder = Mock()
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    monkeypatch.setattr(get_settings(), "use_local_models", True)
    service = LocalModelService()
    module.SentenceTransformer.assert_called_once_with(get_settings().embedding_model_name, device="cpu", local_files_only=True)
    if fail:
        assert service.status == "load_failed" and not service.models_loaded
    else:
        module.CrossEncoder.assert_called_once_with(get_settings().reranker_model_name, device="cpu", local_files_only=True)
        assert service.models_loaded and service.status == "loaded"


def test_model_settings_load_from_dotenv(monkeypatch, tmp_path):
    from app.core.config import Settings
    for key in ("USE_LOCAL_MODELS", "EMBEDDING_MODEL_NAME", "RERANKER_MODEL_NAME"):
        monkeypatch.delenv(key, raising=False)
    path = tmp_path / "model.env"
    path.write_text("USE_LOCAL_MODELS=false\nEMBEDDING_MODEL_NAME=fixture-embedding\nRERANKER_MODEL_NAME=fixture-reranker\n")
    settings = Settings(_env_file=path)
    assert not settings.use_local_models
    assert settings.embedding_model_name == "fixture-embedding"
    assert settings.reranker_model_name == "fixture-reranker"


def test_all_app_modules_import():
    import importlib
    import pkgutil
    import app
    for module in pkgutil.walk_packages(app.__path__, app.__name__ + "."):
        if module.name != "app.ui.streamlit_app":  # Executed through AppTest instead.
            importlib.import_module(module.name)


def test_scoring_floors_are_characterized_not_retuned():
    from app.services.scoring import _calibrate_fit
    profile=ResumeProfile(raw_text="fixture", skills=["LLM","RAG","LangChain"])
    job=JobPosting(id="floor",title="AI Engineer",company="Fixture")
    assert _calibrate_fit(20,profile,job,["LLM","RAG"],40,40) == 76
    assert _calibrate_fit(20,profile,job,["LLM"],0,0) == 58
    # Existing substring behavior is measured, not silently retuned in Phase 1.
    retail = job.model_copy(update={"title": "Retail Manager"})
    assert _calibrate_fit(20,profile,retail,["LLM","RAG"],40,40) == 76


def test_job_skill_punctuation_and_seniority(job):
    from app.services.job_parser import extract_requirements
    requirements = extract_requirements(job.model_copy(update={
        "title": "Developer", "description": "Required C++ and C#. Coordinate internal stakeholders."}))
    skills = requirements.required_skills + requirements.preferred_skills
    assert "C++" in skills and "C#" in skills
    assert requirements.seniority is None


def test_offline_ranking_and_metadata_are_repeatable(fixture_search):
    from app.agents.workflow import run_pipeline, run_application_pipeline
    args=("Python SQL 3 years experience", "Python", ["Germany"],24,10)
    first=run_pipeline(*args)
    second=run_pipeline(*args)
    assert first["matches"][0].model_dump() == second["matches"][0].model_dump()
    assert first["jobs"][0].country == "Germany" or first["jobs"][0].country == ""
    assert "Experience:" not in first["jobs"][0].country
    assert first["matches"][0].job.experience_label == "3-5 years"
    assert first["source_diagnostics"][0]["status"] == "successful"
    with pytest.raises(ValueError):
        run_application_pipeline(first, "absent")
    drafted=run_application_pipeline(first, fixture_search.id)
    assert drafted["application_drafts"].cover_letter
    assert "application_drafts" not in first


def test_drafts_do_not_add_skills_or_metrics(job):
    from app.services.scoring import score_job
    from app.services.generator import generate_application_drafts, _rewrite_bullet
    profile=ResumeProfile(raw_text="Applicant\nReviewed project documentation carefully.")
    match=score_job(profile,job,JobRequirements(required_skills=["Python"]))
    drafts=generate_application_drafts(profile,match)
    assert "[add skills evidenced in your CV]" in drafts.cover_letter
    assert "I have worked on practical AI" not in drafts.cover_letter
    assert _rewrite_bullet("Reviewed project documentation",match) == "Reviewed project documentation."


def test_langgraph_helper_matches_sequential(fixture_search):
    from app.agents.workflow import build_langgraph, run_pipeline
    graph=build_langgraph()
    assert graph is not None
    initial={"cv_text":"Python SQL 3 years experience", "query":"Python","locations":["Germany"],
             "freshness_hours":24,"max_jobs":10,"experience_filter":"Any","errors":[]}
    sequential=run_pipeline(initial["cv_text"],"Python",["Germany"],24,10)
    compiled=graph.invoke(initial)
    assert [m.model_dump() for m in compiled["matches"]] == [m.model_dump() for m in sequential["matches"]]
