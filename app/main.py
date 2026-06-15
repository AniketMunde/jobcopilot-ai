from __future__ import annotations
from fastapi import FastAPI, UploadFile, File, Form, Depends
from sqlalchemy.orm import Session
from pathlib import Path
import tempfile
from app.core.config import get_settings
from app.core.database import init_db, SessionLocal
from app.agents.workflow import run_pipeline, run_application_pipeline
from app.services.resume_parser import extract_text_from_file
from app.services.tracker import save_application, list_applications
from app.models.schemas import PipelineRequest

settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0")

@app.on_event("startup")
def startup() -> None:
    init_db()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/health")
def health():
    return {"status": "ok", "app": settings.app_name}

@app.post("/analyze-text")
def analyze_text(req: PipelineRequest):
    state = run_pipeline(req.cv_text, req.query, req.locations, req.freshness_hours, req.max_jobs, req.experience_filter)
    return state

@app.post("/analyze-file")
async def analyze_file(
    file: UploadFile = File(...),
    query: str = Form("data analyst OR data engineer OR business analyst"),
    locations: str = Form("Germany,Europe Remote"),
    freshness_hours: int = Form(24),
    max_jobs: int = Form(50),
    experience_filter: str = Form("Any"),
):
    suffix = Path(file.filename or "resume.pdf").suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name
    cv_text = extract_text_from_file(tmp_path)
    state = run_pipeline(cv_text, query, [x.strip() for x in locations.split(",")], freshness_hours, max_jobs, experience_filter)
    return state

@app.post("/drafts/{job_id}")
def create_drafts(job_id: str, req: PipelineRequest):
    state = run_pipeline(req.cv_text, req.query, req.locations, req.freshness_hours, req.max_jobs, req.experience_filter)
    state = run_application_pipeline(state, job_id)
    return state.get("application_drafts")

@app.post("/save/{job_id}")
def save_job(job_id: str, req: PipelineRequest, db: Session = Depends(get_db)):
    state = run_pipeline(req.cv_text, req.query, req.locations, req.freshness_hours, req.max_jobs, req.experience_filter)
    match = next((m for m in state.get("matches", []) if m.job.id == job_id), None)
    if match is None:
        return {"error": "job_id not found in current results"}
    record = save_application(db, match)
    return {"id": record.id, "status": record.status}

@app.get("/applications")
def applications(db: Session = Depends(get_db)):
    return list_applications(db)
