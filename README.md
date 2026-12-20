# JobCopilot AI

Local, single-user CV analysis and job ranking with Streamlit, FastAPI, SQLite and optional CPU transformer models. This is a prototype with measured limitations; it is not production ready.

## What runs

- Rule-based CV and job-description parsing: skills, approximate experience, education and role hints.
- Public API/feed connectors: Arbeitnow, Remotive and Berlin Startup Jobs. Adzuna, Jooble and Google CSE require user-supplied credentials.
- Keyword/location filtering, verified-date freshness filtering, deduplication and per-source diagnostics.
- Heuristic ranking using skills, role, experience, education and TF-IDF; cached BGE embeddings and MiniLM cross-encoder scoring are optional.
- Current-result skill summaries and career suggestions. These are sample summaries, not representative market research or validated career readiness measures.
- Template cover letters, outreach text and conservative CV suggestions for human review. Nothing is submitted externally.
- A local SQLite tracker that saves and lists jobs. There is no status-editing UI, authentication, user isolation or background scheduler.

Streamlit calls the Python services directly. Running FastAPI is optional. The normal workflow is a sequential chain of named agent functions. A separately tested LangGraph builder exists; the app does not invoke it automatically.

## Windows setup

Run these commands from the repository root. Python 3.10 and 3.12 were tested on Windows; use Python 3.12 for a new environment.

~~~powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
python -m scripts.check
~~~

The main requirements install the working TF-IDF path without PyTorch/model weights. Direct dependencies are pinned. The captured Windows Python 3.12 dependency snapshot is in `requirements-lock-windows-py312.txt`; install that file to reproduce the audited lightweight environment. It is not a cross-platform, hashed lockfile. CI also tests dependency resolution from `requirements-dev.txt`.

Run either or both:

~~~powershell
python -m streamlit run app/ui/streamlit_app.py --server.address 127.0.0.1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
~~~

Open Streamlit at http://127.0.0.1:8501 or the API docs at http://127.0.0.1:8000/docs. The batch launchers use the same local-only defaults.

Do not expose either server using public interfaces, tunnels, port forwarding or a reverse proxy. The API checks the actual peer, Host and Origin; proxy headers must remain disabled. These guards are not login or tenant isolation.

## Optional local models

The optional ML versions capture the existing environment and retain known advisory debt; review [the audit](docs/audits/PHASE1_BASELINE.md) before installing them.

~~~powershell
python -m pip install torch==2.12.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-models.txt
python -m scripts.download_models
~~~

The download command requires internet and explicitly downloads the configured embedding/reranker models into the user's Hugging Face cache. Runtime loading uses `local_files_only=True` and CPU. Set `USE_LOCAL_MODELS=false` in `.env` to choose TF-IDF. Missing packages or failed model loads are visible in `model_status` and the UI. The real transformer inference path and its RAM use/accuracy were not verified in this audit.

## Workflow and privacy

Upload PDF/DOCX/UTF-8 TXT/MD (maximum 5 MiB), or paste up to 100,000 characters. Binary CVs use a randomly named temporary directory; successful and failed extraction both remove it. Client filenames are never used as storage paths. Empty/scanned/encrypted/invalid documents return a safe error. DOCX expanded content is bounded to 20 MiB. This is not a malware scanner or parser sandbox.

CV text stays in the current Streamlit session or is returned to the local API caller. Use **Clear CV and analysis** to clear the active UI input/results, or close the session. SQLite saves job details, score, status, notes and timestamps; it does not save the CV. Neither SQLite nor model caches are encrypted. Ignored legacy uploads from older versions are not automatically deleted: review `app/data/uploads/` locally and remove personal files yourself.

Only search terms/locations and configured source credentials go to job sources; CV text is not part of connector requests. Avoid putting private details in search terms. The optional LLM settings are placeholders, not an implemented external writing backend.

## API

| Route | Behavior |
|---|---|
| `GET /health` | Liveness; does not test sources or models |
| `POST /analyze-text` | Validates PipelineRequest and returns analysis, source diagnostics and model status |
| `POST /analyze-file` | Same search constraints; multipart CV with safe extraction |
| `POST /drafts/{job_id}` | Reruns the supplied search and drafts for that ID; 404 if absent |
| `POST /save/{job_id}` | Reruns search and saves that ID; 404 if absent |
| `GET /applications` | Lists this installation's shared local tracker |

Draft/save API calls can lose an ID when live results change; they have no server-side search session. Streamlit operates on its current result snapshot. Repeated saves can create duplicate tracker rows. There is no auto-application or external submission.

## Search and scoring limits

Unknown/invalid/future publication dates fail the verified-fresh filter; no posting timestamp is invented. Google CSE results lack verified publication/location metadata and will normally be filtered out. Jooble update time is not treated as publication time. Empty results may therefore be legitimate; inspect diagnostics.

Local query matching is case-insensitive keyword-any matching with AND/OR tokens ignored, not a Boolean query language. Location matching requires explicit location/country evidence, or explicit worldwide/Europe remote eligibility. Missing country data and city-only locations may reduce recall. Sources are sampled with bounded calls, not exhaustively crawled.

Fit is a heuristic index, not a hiring probability. The base weights are 35% skills, 25% role, 15% experience, 15% reranker, 6% semantic and 4% education, followed by existing bonuses, category floors and caps. The floors can inflate weak matches. Phase 1 preserves them for a measured baseline: see [scoring limitations](docs/SCORING.md).

## Verification

~~~powershell
python -m scripts.check
python -m scripts.smoke_local
python -m pip_audit --progress-spinner off
~~~

`scripts.check` runs compilation, lint, dependency consistency, tracked-file safety checks and offline tests. Tests block live HTTP/external sockets, use fixed connector responses and clock, and isolate SQLite from user data. AppTest exercises the Streamlit workflow; TestClient exercises API routes. The separate smoke command starts real local servers and checks their health.

Exact observed commands, results, intermediate failures, advisory findings and unresolved work are in [PHASE1_BASELINE.md](docs/audits/PHASE1_BASELINE.md). GitHub Actions runs offline checks on Windows/Linux with Python 3.10/3.12; its advisory dependency report is explicitly nonblocking because known dependency debt remains. A CI configuration is not evidence that hosted runs passed.

See [architecture](docs/ARCHITECTURE.md), [source health contract](docs/SOURCE_HEALTH.md) and [local deployment notes](docs/PRODUCTION_NOTES.md). ATS/source expansions, scoring recalibration, authentication and public deployment are deferred.
