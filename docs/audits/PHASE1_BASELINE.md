# Phase 1 stabilization baseline

Audit date: 2026-12-20. Repository: AniketMunde/jobcopilot-ai. This is a local functional/security audit, **not a production-readiness certification**.

## Scope, branch and environment

The workspace root is not a Git repository. The actual checkout is `jobcopilot_ai_project_v5_2_quality_fix/jobcopilot_ai`; an older sibling copy and ZIP are not the target checkout.

The local branch initially was `main` at `a8102f1`, with only an untracked IDE `.idea/vcs.xml`. Initial tree/configuration inspection identified the target checkout, then a fresh `audit/phase1-stabilization` branch was created before edits. The complete review covered tracked source, configuration, scripts, tests and documentation. GitHub main was newer at `f360f131cfbc1b9fbbd2a3264fcddafa806e2692` (README-only change). The feature branch was fast-forwarded to it before application edits. Main was not committed to or merged into.

No applicable AGENTS.md was found. No parallel agents were used. Personal .env/CV/database contents were not read or added to Git. One ignored legacy PDF and an ignored SQLite database were present in the checkout; they were preserved. The older sibling copy also remains untouched.

| Environment | Observed |
|---|---|
| OS | Windows, PowerShell; CPU execution |
| Existing interpreter | `.venv/Scripts/python.exe`, CPython 3.10.11 |
| Fresh interpreter | `.venv-audit/Scripts/python.exe`, CPython 3.12.10 |
| Global Python | 3.12.10 |
| Git | 2.54.0.windows.1 |
| GitHub CLI | Not installed; connected GitHub tools available |
| Baseline pytest/FastAPI/Streamlit | 8.3.4 / 0.115.6 / 1.41.1 |
| Post-fix FastAPI/Starlette/Streamlit | 0.162.5 / 1.7.0 / 1.54.0 |
| NumPy/PyArrow compatibility pair | 1.26.4 / 24.0.0 |

[ENVIRONMENT_PY312.txt](ENVIRONMENT_PY312.txt) records the clean installed versions. [requirements-lock-windows-py312.txt](../../requirements-lock-windows-py312.txt) captures the Windows Python 3.12 lightweight development environment. The optional model stack remains separately installable and retains advisory debt. The lock is not hashed or verified on every platform.

## Exact observed baseline commands

Commands ran from the target repository root. Tests were executed before application edits; the remote README update did not change code or tests.

| Command | Observed result |
|---|---|
| `.venv/Scripts/python.exe -m pytest -q` | **2 passed, 5 warnings in 250.26s**, exit 0 |
| `.venv/Scripts/python.exe -m compileall -q app tests scripts` | No output; compilation succeeded |
| `.venv/Scripts/python.exe -c "import app.main; import app.ui.streamlit_app"` | **Failed at app.main import**, RuntimeError requiring python-multipart; UI import was not reached |
| `.venv/Scripts/python.exe -m pip check` | No broken requirements found; exit 0; this did not detect the missing runtime dependency |
| `.venv/Scripts/python.exe -c "import app.ui.streamlit_app"` | Exit 0 with Streamlit missing ScriptRunContext/bare-mode warnings; not an interactive UI verification |

No pre-existing dedicated API/Streamlit smoke-test script or CI workflow existed. API startup could not succeed with the missing multipart dependency.

Additional pre-edit direct probes used `USE_LOCAL_MODELS=false` and imported the named functions:

| Probe | Before result | Root cause |
|---|---|---|
| `is_fresh(None, 24)` | True | Unknown dates explicitly accepted |
| `allowed_by_experience_filter(job, JobRequirements(years_required=8), "5+ years")` | False | Exact string equality against inferred 8+ band |
| `_calibrate_fit(20, AI_profile, AI_job, ["LLM","RAG"], 40, 40)` | 76 | Category floor independent of raw blend |
| `_calibrate_fit(20, AI_profile, AI_job, ["LLM"], 0, 0)` | 58 | Floor applied before weak-signal cap |

The profile in these controlled probes had LLM, RAG and LangChain; the job title was AI Engineer. These are synthetic mathematical checks, not job or applicant outcome metrics.

## Prioritized findings and disposition

| Priority | Finding/evidence | Disposition |
|---|---|---|
| P0 | API routes and tracker have no authentication or ownership; SQLite is shared by the installation. Initial bind defaults did not protect Streamlit from accidental network exposure. | **FIXED local boundary**: checked-in loopback UI config, actual-peer/Host/Origin checks, proxy interpretation disabled in launchers. **DEFERRED** authentication/tenant isolation; public/proxied deployment unsupported. |
| P0 | API used delete=False temporary files without unlinking. UI persisted uploaded.name under app/data/uploads, enabling filename/path misuse and retention. PDF handles were not explicitly closed. | **FIXED** shared bounded extraction, private random temporary directories, context-managed PDF, cleanup on success/failure, no client filename as path, no new upload persistence. Legacy ignored files preserved for owner review. |
| P1 | CV inputs lacked server byte/type limits, extracted-text limits and safe parser errors. Default validation/uncaught errors could expose input or exception content. | **FIXED** 5 MiB file and streamed request bound, types/MIME/signature checks, 20 MiB DOCX expansion bound, 100,000 character CV limit, safe validation errors, sanitized error-type logging. Not an antivirus or native parser sandbox. |
| P1 | FastAPI import failed because python-multipart was absent. `pip check` still passed. | **FIXED** explicit multipart dependency plus API imports/startup regression checks. |
| P1 | A fresh install resolved PyArrow 26.0.1 with NumPy 1.26.4 and then Streamlit failed rendering a table. | **FIXED** pin PyArrow 24.0.0; fresh-environment workflow passes. |
| P1 | Connector and aggregator broad exceptions became empty lists; missing keys indistinguishable from no jobs; RSS had no explicit HTTP timeout. | **FIXED** errors propagate to six-state request-scoped diagnostics; bounded Requests RSS fetch; credential/config/timeout/failure reasons visible to API/UI. |
| P1 | Unknown dates passed freshness; Google metadata copied requested locations; Jooble updated timestamps treated as posting dates. | **FIXED** unknown/future/invalid dates fail verified freshness; no invented posting/location metadata; Jooble updated-only records excluded. |
| P1 | Query replacement could corrupt words containing OR/AND; short terms and location handling were inconsistent. Remotive ignored selected locations; Arbeitnow broadly admitted location mismatches. | **FIXED** shared keyword-any and location predicates; filtering before public-feed result caps; country-code normalization. Full Boolean semantics and eligibility inference remain deferred. |
| P1 | URL identity was lowercased including case-sensitive paths; unsafe URLs could be displayed; duplicates could survive tracking query variants. | **FIXED** HTTP(S) link validation, path-case-preserving URL identity and tracking-parameter normalization. Title/company/location dedup remains heuristic. |
| P1 | Experience was appended to country by mutating the source JobPosting; repeated matching could compound metadata. | **FIXED** copied match jobs and explicit experience_label. 5+ aggregate filtering fixed. |
| P1 | C++/C# job skills could be missed by trailing word boundaries; description substrings such as stakeholders/internal could infer seniority. | **FIXED** punctuation-aware boundaries and title-based whole-word seniority. Extraction remains heuristic. |
| P1 | Invalid selected job IDs could fall back to the first match; application pipeline mutated the caller's state; drafts disappeared on reruns. | **FIXED** explicit missing-ID errors/404, copied draft state, selection-scoped UI draft persistence. API draft/save still rerun live search. |
| P1 | Generated text could insert generic skills, experience and impact claims unsupported by the CV. | **FIXED** unsupported fallback claims replaced by visible evidence placeholders; bullet suggestions preserve original claims without appending tools/metrics. Human review still required. |
| P1 | Scoring calibration floors inflate weak matches; documentation contained conflicting formulas. | **VERIFIED/DOCUMENTED** exact formula and floor probes; algorithm/thresholds preserved, no calibration-quality claim. See [SCORING.md](../SCORING.md). |
| P1 | `build_langgraph()` failed because career_intelligence and market_trends node names collided with state keys. Normal app path was sequential despite broader orchestration claims. | **FIXED** noncolliding nodes, graph-versus-sequential offline regression. README explains actual use. |
| P1 | Model settings read os.environ separately from Settings, ignoring .env model options. Constructors could fetch weights during normal ranking and silently fall back. Empty TF-IDF vocabulary raised. | **FIXED** unified Settings, cache-only CPU constructors, observable status, safe empty-vocabulary result; explicit download command honors configured names. Real model inference unverified. |
| P1 | Significant dependency advisory debt, including legacy graph/model packages and old web stack. | **PARTLY FIXED** focused web/upload/template/dotenv updates; remaining advisories explicitly retained and reported. No claim of dependency safety. |
| P2 | Demo referenced the obsolete drafts key; daily script missing-file branch attempted to read the same missing file. Docs claimed scheduling/status editing/new-job detection that are absent. | **FIXED** script keys/error path and accurate docs. Scheduling/history/status-edit UI remain deferred. |
| P2 | Repeated saves create duplicate tracker rows; DB has no user isolation/deletion UI or encryption. | **DOCUMENTED/DEFERRED** local-only trusted installation; no destructive migration or product redesign. |

## Regression and smoke coverage

Added fixtures are explicitly synthetic and only used for tests. Tests block Requests HTTP and external socket connections, fix the UTC clock, disable model downloads/tracing, mock all provider responses and isolate SQLite in temporary test storage.

Coverage includes:

- All six connectors: fixture parsing and timeout propagation; absent/partial/denied credentials; non-timeout failures; dedup and final filtering; public-feed filtering before truncation.
- Unknown/invalid/out-of-range/future dates, exact freshness boundary and timezone normalization; Jooble updated-only timestamp rejection.
- File size/type/MIME/content/encoding limits, DOCX expansion, actual PDF/DOCX extraction, safe filenames, text limits, temporary directory removal after both successful and failing parsing.
- API health, text/file analysis, schema validation, safe errors, request stream size, invalid IDs, drafts, save/list; remote peer, Host, Origin and spoofed-forwarding rejection.
- Streamlit AppTest initial rendering, search, draft generation, draft survival across reruns, tracker save and clearing input/state.
- 5+ experience filter, title seniority, C++/C# extraction, source/country immutability, deterministic fallback scores, calibration characterization, cache-only model arguments, .env model settings and module imports.
- LangGraph helper compilation/invocation compared with the sequential analysis path.

`python -m scripts.smoke_local` starts actual Uvicorn and Streamlit processes on temporary loopback ports with an isolated temporary database, requests health, then terminates both and removes temporary data. Observed output:

```text
api: GET /health -> 200
streamlit: GET /_stcore/health -> 200
```

This checks server startup/liveness, not live connectors, model quality or manual browser file selection. UI behavior is checked separately by AppTest.

## Exact post-fix commands and results

| Environment / command | Observed |
|---|---|
| Existing Python 3.10: `.venv/Scripts/python.exe -m scripts.check` | **PASS**: compilation, Ruff, pip check, tracked-file safety, **80 passed, 7 warnings in 3.25s** |
| Fresh setup: `python -m venv .venv-audit`, then `.venv-audit/Scripts/python.exe -m pip install -r requirements-dev.txt` | Install succeeded; first UI test revealed PyArrow runtime incompatibility |
| Fresh compatibility correction: `.venv-audit/Scripts/python.exe -m pip install pyarrow==24.0.0` | Installed successfully; pin added to requirements |
| Fresh Python 3.12: `.venv-audit/Scripts/python.exe -m scripts.check` | **PASS**: compilation, Ruff, pip check, tracked-file safety, **80 passed, 11 warnings in 3.19s** |
| Fresh Python 3.12: `.venv-audit/Scripts/python.exe -m scripts.smoke_local` | **PASS**, both real local health probes HTTP 200 |
| `git diff --check` | No whitespace errors; Windows LF/CRLF conversion notices only |

`scripts.check` is fail-fast and executes, in order:

```text
python -m compileall -q app scripts tests
python -m ruff check app scripts tests
python -m pip check
python -m scripts.safety_check
python -m pytest -q
```

Ruff checks syntax/runtime-error and F rules. Safety checks cover tracked runtime-data paths and a limited set of secret patterns; they are not a complete credential scanner. Tests import application modules; Streamlit runs through AppTest rather than a bare import.

Warnings remain visible: PyMuPDF/SWIG type deprecations, upstream OpenTelemetry logging API deprecation, Starlette's HTTPX TestClient deprecation and Python 3.12 datetime.utcnow deprecation in SQLAlchemy defaults. They do not fail tests. No warning suppression was added.

Intermediate implementation runs found/fixed a temporary generator syntax typo, oversized parameter-generated Windows test IDs, the uncaught-error logging boundary, both graph node collisions and the fresh PyArrow failure. The first new suite run had 2 failures/4 setup errors; the following shortened-ID run had 2 failures/71 passes; then 1 failure/72 passes; all are resolved in the final 80-test run. No component was silently disabled to make tests pass. TF-IDF is an explicit supported runtime mode; optional real transformer behavior is unverified.

Timings are test-process observations, **not application latency or ranking-quality benchmarks**. Baseline tests could attempt model network access; the new suite deliberately cannot. They should not be interpreted as a measured application speedup.

## Dependency evidence and unresolved safety debt

Commands used pip-audit 2.10.1 against installed environments, with advisory network access:

```text
.venv/Scripts/python.exe -m pip_audit --format=json --output baseline-dependencies.json --progress-spinner off
.venv/Scripts/python.exe -m pip_audit --format=json --output after-existing-dependencies.json --progress-spinner off
.venv-audit/Scripts/python.exe -m pip_audit --format=json --output after-clean-dependencies.json --progress-spinner off
```

All three exited **1 because advisories were found**, not because they passed. Compact evidence preserves every dependency/version and advisory ID/aliases/fix versions without copying advisory prose:

| Snapshot | Observed advisory entries | Affected packages | Qualification |
|---|---:|---:|---|
| [before.json](dependencies/before.json) | 270 | 27 | Existing environment, after installing audit tooling and missing python-multipart 0.0.22, before web dependency upgrades |
| [after-existing.json](dependencies/after-existing.json) | 234 | 21 | Same existing ML environment after focused updates |
| [after-clean.json](dependencies/after-clean.json) | 88 | 9 | Fresh lightweight Python 3.12 environment, after PyArrow pin |

Counts are scanner advisory entries, not exploit counts or severity measurements. The lightweight profile omits optional model packages, so its lower count is not evidence that the full original ML stack was remediated.

The clean remaining affected packages are langchain-core, langgraph, langgraph-checkpoint, langgraph-sdk, langsmith, orjson, pillow, pip and pytest. The installed ML environment has additional advisory debt. Graph serialization/checkpoint/SDK/tracing facilities are not used by the normal sequential app; that limits current exposure but does not remediate those packages. Orjson advisories report no fixed version in the scanner response. Pillow fixes require a version outside this pinned Streamlit release's supported range. Major graph/ML upgrades need separately tested compatibility work; they were not forced into this stabilization audit.

Focused fixes include FastAPI/Starlette, Requests, Streamlit, python-multipart, Jinja2 and python-dotenv. Upstream references checked include [Starlette release/security notes](https://www.starlette.io/release-notes/), [Requests credential disclosure advisory](https://github.com/advisories/GHSA-9hjg-9r4m-mvj7), and [multipart file-write advisory](https://github.com/advisories/GHSA-wp53-j4wj-2cfg). Actual installed-version audit snapshots, rather than those individual links alone, record the remaining debt.

CI runs checks/smoke on Windows and Linux with Python 3.10/3.12. Its dependency report is a separate, explicitly **nonblocking advisory job** that uploads JSON; it does not hide findings or turn advisory results into a safety pass. Hosted CI results must be checked on the pull request; local results alone do not verify hosted runs.

The first hosted [push run](https://github.com/AniketMunde/jobcopilot-ai/actions/runs/50638746817) passed both Linux check/smoke jobs. Windows 3.12 failed at pip check because installing into the runner's shared Python downgraded packaging to 24.2 (required by the legacy graph stack), conflicting with preinstalled pipx 1.21.3 requiring packaging>=26.3. The matrix then cancelled Windows 3.10. CI was corrected to create isolated virtual environments for every job, retain pip check and disable matrix fail-fast so independent results remain observable. This was an environment-isolation defect, not resolved by suppressing a test or removing a component.

## Verified / fixed / unverified / deferred boundary

**VERIFIED:** Original 2-test baseline, broken API import, unknown-date freshness defect, 5+ filter defect, score floors, shared unauthenticated tracker design, upload retention by code inspection, graph builder collisions, fresh dependency incompatibility, and final local/offline behavior described above.

**FIXED:** Focused startup/upload/privacy guards, source diagnostics, date semantics, demonstrated query/location/URL/experience/metadata defects, invalid draft selection/state persistence, unsupported fallback draft claims, graph helper, model configuration/loading behavior and inaccurate current documentation. Original tests are preserved and pass.

**UNVERIFIED:** Live source access/terms/quota/availability, credentialed APIs, real BGE/MiniLM inference/downloads and RAM usage, ranking accuracy or hiring outcomes, manual browser upload selection, comprehensive malware/secret assessment, and hosted CI until its run completes. No fabricated job data or outcome metrics were used.

**DEFERRED:** Phase 2 ATS integrations; ranking recalibration and labeled relevance evaluation; graph/ML dependency modernization; authentication/tenant isolation/public hosting; parser sandbox/antivirus/OCR; scheduling/history comparison; tracker status editing/idempotency/deletion; richer partial-source results/retries/global time budgets; and a cross-platform hashed dependency lock. No external submissions or messages were sent, and no merge was performed.
