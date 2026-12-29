from __future__ import annotations
from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException, Request, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from contextlib import asynccontextmanager
from sqlalchemy.orm import Session
from app.services.uploads import extract_cv, UploadError, MAX_CV_BYTES
from app.core.local_access import LocalOnlyMiddleware
from app.core.config import get_settings
from app.core.database import init_db, SessionLocal
from app.agents.workflow import run_pipeline, run_application_pipeline
from app.services.tracker import save_application, list_applications
from app.models.schemas import PipelineRequest
from app.discovery.catalog import Catalog
from app.discovery.registry import load_registry
from app.discovery.engine import discover_jobs
from app.discovery.models import DiscoveryOptions
from pydantic import BaseModel, Field, ConfigDict
from app.services.resume_parser import parse_resume_text
from app.services.job_parser import extract_requirements
from app.services.scoring import score_job

settings = get_settings()
@asynccontextmanager
async def lifespan(app):
    init_db()
    yield

app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_middleware(LocalOnlyMiddleware)

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Pydantic's default errors include input values, potentially the full CV.
    return JSONResponse(status_code=422, content={"detail": [
        {"loc": list(e["loc"]), "type": e["type"], "msg": e["msg"]} for e in exc.errors()
    ]})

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
    state = run_pipeline(req.cv_text, req.query, req.locations, req.freshness_hours, req.max_jobs, req.experience_filter, req.discovery)
    return state

@app.post("/analyze-file")
async def analyze_file(
    file: UploadFile = File(...),
    query: str = Form("data analyst OR data engineer OR business analyst"),
    locations: str = Form("Germany,Europe Remote"),
    freshness_hours: int = Form(24),
    max_jobs: int = Form(50),
    experience_filter: str = Form("Any"),
    discovery_json: str = Form("{}"),
):
    try:
        # Validate form and JSON requests through the same schema.
        data = await file.read(MAX_CV_BYTES + 1)
        cv_text = await run_in_threadpool(extract_cv, data, file.filename or "", file.content_type)
        req = PipelineRequest(cv_text=cv_text, query=query,
            locations=[x.strip() for x in locations.split(",") if x.strip()],
            freshness_hours=freshness_hours, max_jobs=max_jobs, experience_filter=experience_filter,
            discovery=DiscoveryOptions.model_validate_json(discovery_json))
        return await run_in_threadpool(analyze_text, req)
    except UploadError as exc:
        raise HTTPException(exc.status_code, str(exc)) from None
    except ValueError:
        raise HTTPException(422, "Invalid search settings.") from None
    finally:
        await file.close()


@app.post("/drafts/{job_id}")
def create_drafts(job_id: str, req: PipelineRequest):
    state = selected_job_state(job_id, req)
    if not any(m.job.id == job_id for m in state.get("matches", [])):
        raise HTTPException(404, "job_id not found in current results")
    state = run_application_pipeline(state, job_id)
    return state.get("application_drafts")

@app.post("/save/{job_id}")
def save_job(job_id: str, req: PipelineRequest, db: Session = Depends(get_db)):
    state = selected_job_state(job_id, req)
    match = next((m for m in state.get("matches", []) if m.job.id == job_id), None)
    if match is None:
        raise HTTPException(404, "job_id not found in current results")
    record = save_application(db, match)
    return {"id": record.id, "status": record.status}

@app.get("/applications")
def applications(db: Session = Depends(get_db)):
    return list_applications(db)


def selected_job_state(job_id: str, req: PipelineRequest):
    if job_id.startswith("job_"):
        job = Catalog().get(job_id)
        if job is None:
            raise HTTPException(404, "job_id not found in local catalog")
        profile = parse_resume_text(req.cv_text)
        match = score_job(profile, job, extract_requirements(job))
        return {"resume_profile": profile, "matches": [match], "errors": []}
    # Compatibility for pre-catalog identifiers. New stable IDs never trigger discovery here.
    return run_pipeline(req.cv_text, req.query, req.locations, req.freshness_hours,
                        req.max_jobs, req.experience_filter, req.discovery)


class DiscoveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(default="*", min_length=1, max_length=500)
    locations: list[str] = Field(default_factory=list, max_length=10)
    freshness_hours: int = Field(default=24, ge=1, le=8760)
    max_jobs: int = Field(default=50, ge=1, le=100)
    options: DiscoveryOptions = Field(default_factory=DiscoveryOptions)


@app.post("/discover")
def discover(req: DiscoveryRequest):
    if any(not location.strip() or len(location) > 100 for location in req.locations):
        raise HTTPException(422, "Invalid location")
    try:
        result = discover_jobs(req.query, req.locations, req.freshness_hours, req.max_jobs, req.options)
    except ValueError:
        raise HTTPException(422, "Invalid query or registry selection") from None
    return {"jobs": list(result), "source_diagnostics": result.diagnostics,
            "statistics": result.statistics, "run_id": result.run_id, "provider_coverage": result.coverage}


@app.get("/catalog/employers")
def employers():
    return load_registry()


@app.post("/sources/sync")
def synchronize_sources(req: DiscoveryRequest):
    options = req.options.model_copy(update={"action":"sync","freshness_mode":"available"})
    return discover(req.model_copy(update={"query":"*","locations":[],"options":options}))


@app.post("/catalog/search")
def search_persisted_catalog(req: DiscoveryRequest):
    return discover(req.model_copy(update={"options":req.options.model_copy(update={"action":"catalog_only"})}))


@app.get("/catalog/jobs")
def catalog_jobs(limit: int = Query(50, ge=1, le=100), employer_id: str | None = None):
    return Catalog().list_jobs(limit, employer_id)


@app.get("/catalog/jobs/{job_id}")
def catalog_job(job_id: str):
    job = Catalog().get(job_id)
    if job is None:
        raise HTTPException(404, "job_id not found in local catalog")
    return job


@app.get("/catalog/runs")
def catalog_runs(limit: int = Query(10, ge=1, le=50)):
    return Catalog().latest_runs(limit)
