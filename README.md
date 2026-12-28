# JobCopilot AI

Local single-user job discovery, CV analysis and ranking using Streamlit, FastAPI, SQLite and optional CPU transformer models. This is a prototype with measured limitations, not production ready.

## Working implementation

- Employer-first discovery through documented Greenhouse and Lever public GET interfaces, without paid keys. A reviewed JSON registry contains 150 investigation candidates (98 career pages readable in the bounded audit), ten enabled boards (eight Greenhouse, two Lever). Both providers were live validated; Ashby has an offline parser but live aggregation is restricted by its partner guidance.
- Persistent catalog with stable IDs, source observations, versions, discovery runs and conservative stale/closure evidence. Separate CV-free source sync and no-network catalog search use an additive search projection and bounded candidate selection. Existing application tracker data is preserved.
- Bounded concurrent retrieval, robots/policy checks, page/record/request budgets, retry/429 handling, HTTP-aware cache and structured diagnostics. Optional Arbeitnow, Remotive, Jobicy and We Work Remotely feeds retain attribution and are off in the default official-only scope. All four were live validated.
- Explicit phrase OR / AND search, German/English aliases, required skills, employment/workplace filters, evidence-based locations and separate publication/repost/new-to-catalog modes.
- Rule-based CV/job parsing and heuristic TF-IDF ranking. Optional cached BGE embeddings/MiniLM cross-encoder run locally on CPU; real inference and ranking quality remain unverified.
- Template cover letters/outreach text and conservative CV suggestions for human review, plus a local saved-application list. Nothing is submitted or sent externally.

Streamlit calls Python services directly; FastAPI is optional. The normal workflow is a sequential chain of named functions. A separately tested LangGraph builder exists, but is not the normal execution path. There is no background scheduler, authentication, user isolation or implemented external LLM writing backend.

## Windows setup and local startup

Run from the repository root. Python 3.10/3.12 are covered by regression checks; prefer 3.12 for a new lightweight environment.

```powershell
py -3.12 -m venv .venv
.venv/Scripts/Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
python -m scripts.check
python -m scripts.init_db
python -m streamlit run app/ui/streamlit_app.py --server.address 127.0.0.1
# Optional API in a second terminal:
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

Open http://127.0.0.1:8501 or http://127.0.0.1:8000/docs. Checked-in launchers retain loopback defaults. Do not expose these servers through public interfaces, tunnels, port forwarding or a reverse proxy: peer/Host/Origin checks are not authentication or tenant isolation.

Main dependencies run TF-IDF without PyTorch/model weights. Direct versions are pinned; `requirements-lock-windows-py312.txt` captures the audited lightweight Windows environment, not a hashed cross-platform lock. Known advisory debt remains; see [Phase 1](docs/audits/PHASE1_BASELINE.md) and [Phase 2 exposure review](docs/audits/PHASE2_OFFICIAL_DISCOVERY.md).

## Discovery settings

In the sidebar, select employers (empty means enabled boards), source scope, freshness mode, locations and optional filters. `available` includes unknown publication dates and is the default. Verified original publication excludes unknown dates; last publication can include reposts; new to catalog means first local discovery, not a newly published job. A time window applies to the selected dated mode. A country filter may reject city-only records when country evidence is missing. A company's home country never proves eligibility.

Query examples: `data engineer OR data analyst`, `research scientist AND Python`, `working student`, `PhD`, or `*` for broad retrieval. Unquoted adjacent words form a phrase. AND binds within OR alternatives; parentheses and NOT are not supported. Required skills use whole boundaries (C++ is preserved; R does not match Director). Aliases are a small documented vocabulary, not multilingual understanding.

Choose refresh-and-search, catalog-only search, or the CV-free source-sync button. Retrieval (default 500 normalized observations), catalog rows considered (10,000), candidates scored (200), and final display are separate limits. Adaptive quotas redistribute unused capacity, preserve buffered pagination and enforce a default 60% maximum source share. Cheap query predicates precede full HTML processing. The lightweight selector uses title phrase evidence and employer round-robin before unchanged scoring. Raw/page/request/byte limits can still exclude later records; partial coverage is visible. Provider/date/source indicators and diagnostics explain partial and empty results. Catalog presence is not a guarantee of vacancy availability.

Use [config/company_registry.json](config/company_registry.json), or `COMPANY_REGISTRY_PATH`, for reviewed employer settings. `DISCOVERY_CACHE_DIR` changes the public-response cache location. Never enable a guessed board ID. See [employer evidence](docs/sources/EMPLOYER_REGISTRY.md), [policy matrix](docs/sources/SOURCE_CAPABILITY_MATRIX.md), [health contract](docs/SOURCE_HEALTH.md) and [timestamp semantics](docs/sources/TIMESTAMP_SEMANTICS.md).

The six previous connectors remain available through explicit analysis option `discovery.mode="legacy"`. They retain Phase 1 semantics, not the new retrieval/policy guarantees. Adzuna/Jooble/Google credentials do not silently enable them in employer-first mode. Berlin RSS aggregation permission is unverified. Google Custom Search is closed to new customers and has a documented upcoming discontinuation; no new default depends on it.

## SQLite migration and existing data

Stop local servers before maintenance. Back up your configured SQLite file locally first (with the processes stopped), preserving its privacy. `DATABASE_URL` still defaults to `sqlite:///app/data/jobcopilot.db`.

```powershell
# With the application stopped, choose an unused local backup name:
Copy-Item -LiteralPath app/data/jobcopilot.db -Destination app/data/jobcopilot-before-phase2.db
python -m scripts.init_db
```

Skip the copy for a new installation with no database. Adjust the path for a custom DATABASE_URL and do not overwrite an existing backup. Startup also runs the same idempotent additive migration. It creates catalog tables/schema version 1 plus the additive `catalog_search_documents` projection, with bounded backfill, without altering or deleting the existing `applications` table. Unknown future catalog versions are rejected. There is no downgrade/drop command; use the backup with the older application if rollback is needed. Tests verify existing tracker rows survive repeated migration. Development tests/live evaluation use separate temporary/evaluation databases; owner data was not migrated during the audit.

## API

| Route | Behavior |
|---|---|
| `GET /health` | Liveness only, not source/model readiness |
| `POST /sources/sync` | CV-free bounded synchronization; ignores search filters, returns ingestion diagnostics |
| `POST /catalog/search` | No-network search of persisted catalog with selection/limit statistics |
| `POST /discover` | CV-free employer-first discovery; query/locations/hours/max_jobs and `options` |
| `GET /catalog/employers` | Registry evidence/status, including disabled records |
| `GET /catalog/jobs`, `/catalog/jobs/{id}` | Persisted canonical listings; list limit up to 100 |
| `GET /catalog/runs` | Run statistics; limit up to 50 |
| `POST /analyze-text` | CV analysis and ranking with nested `discovery` options |
| `POST /analyze-file` | Same flow; optional multipart `discovery_json` |
| `POST /drafts/{job_id}`, `/save/{job_id}` | New `job_` canonical IDs read the catalog without another live search; CV locally parsed/scored |
| `GET /applications` | Shared local saved-application tracker |

Example CV-free request:

```json
{"query":"research scientist AND Python","locations":["Germany"],"max_jobs":20,"options":{"employer_ids":["anthropic"],"freshness_mode":"available"}}
```

Use canonical IDs returned by discovery, not secondary source IDs. Missing catalog IDs return 404. Pre-catalog IDs retain the old search-again compatibility path. Persisted jobs can be stale/closed: review their status and official page before acting. Repeated saves can create duplicate tracker rows. There is no external submission or messaging.

## CV privacy and local models

PDF/DOCX/UTF-8 TXT/MD uploads are limited to 5 MiB; pasted text to 100,000 characters. Random temporary binary files/directories are cleaned on successful and failed parsing; filenames never become storage paths. DOCX expanded content is bounded to 20 MiB. Empty/scanned/encrypted/invalid documents return safe errors. This is not a malware scanner/parser sandbox.

CV text stays in the active Streamlit session or is returned to the local API caller. Clear CV and analysis resets active UI input/results. The catalog accepts job data/registry metadata only; no CV/query text is persisted there. Tracker stores job/score/status/notes/timestamps, not CVs. Neither SQLite nor caches are encrypted. Ignored legacy uploads are not deleted automatically; inspect personal files locally yourself. Employer-first source requests never include CV data. Jobicy can receive bounded explicit role keywords and aliases through its documented tag filter; other implemented providers use board/feed and page parameters. Query text is not persisted in the catalog or diagnostics. Explicit legacy mode can transmit search terms/locations and configured source credentials.

Optional models retain known advisory debt; review the audit before installing:

```powershell
python -m pip install torch==2.12.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-models.txt
python -m scripts.download_models
```

Downloading is explicit. Runtime loading uses local files only and CPU. Set `USE_LOCAL_MODELS=false` for TF-IDF. Missing dependencies/load failures are visible in model status/UI. Transformer latency, RAM and accuracy were not validated.

## Verification and limitations

```powershell
python -m scripts.check
python -m scripts.smoke_local
# Explicit opt-in; bounded public GETs, no CV/model/submission:
python -m scripts.validate_live --live --links 12
# Advisory dependency report (known findings may give nonzero exit):
python -m pip_audit --progress-spinner off
```

Checks compile/import, lint, dependency consistency, tracked-file safety and deterministic offline tests. Tests isolate SQLite, block external HTTP/sockets, fix clocks and mock services. API TestClient and Streamlit AppTest exercise workflow functionality; real-server smoke probes health only. CI runs Windows/Linux Python 3.10/3.12 without keys/model downloads; dependency advisories are reported separately and are explicitly nonblocking.

[Phase 2B audit](docs/audits/PHASE2B_COVERAGE_OPTIMIZATION.md), [live validation](docs/evaluation/PHASE2B_LIVE_VALIDATION.md) and [controlled performance](docs/evaluation/PHASE2B_PERFORMANCE_BENCHMARK.md) contain exact evidence. One permitted bounded sync yielded 4,245 unique listings, with original dates for 1,832; two feeds reached page caps. Germany AI/ML verified-original 24-hour search returned zero. Of 30 independent official-page GETs, 24 returned HTTP 200 with the expected title; six redirects remained unverified. These observations do not measure market recall, candidate relevance or application acceptance.

Synthetic 10,000-record cold ingestion median fell from 76.994s to 2.837s on the same laptop/corpus; selective warm-search p95 was 0.701s, wildcard p95 2.430s. Those SQLite-only measurements exclude network and ML. The 30-50 enabled-board goal remains unmet; academic feeds and other ATS need permission/identity work. A fresh advisory snapshot reports 93 entries in nine installed packages; no dependency remediation or public deployment readiness is claimed.

```powershell
# No network or personal CVs; synthetic fixtures, temporary databases:
python -m scripts.benchmark_discovery --label local --output app/data/phase2b_evaluation/benchmark.json
python -m scripts.profile_local_workflow
# Opt-in bounded public GETs; isolated evaluation catalog (do not repeat unnecessarily):
python -m scripts.validate_phase2b --live --links 30
# Reuse that catalog, no source/link HTTP; explicit clock makes dated scenarios reproducible:
python -m scripts.validate_phase2b --catalog-only --as-of 2026-12-24T22:42:00.999564Z
```

Scoring is unchanged: 35% skills, 25% role, 15% experience, 15% reranker, 6% semantic and 4% education, then existing bonuses/floors/caps. Floors can inflate weak matches. Fit is an index, not hiring probability. See [scoring limitations](docs/SCORING.md) and [architecture](docs/ARCHITECTURE.md). No ranking-quality metric, production readiness, public multiuser deployment or automatic applications are claimed.
