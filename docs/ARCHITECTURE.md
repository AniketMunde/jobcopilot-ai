# Actual architecture after Phase 1

Streamlit and FastAPI share Python services; Streamlit does not call FastAPI over HTTP. SQLite is one installation-wide application tracker.

## Analysis flow

`run_pipeline` executes these functions in order:

1. Resume intelligence: regex/taxonomy parsing of CV text.
2. Job search: configured API/feed connectors, request-scoped health diagnostics, final filters/deduplication.
3. Job parsing: taxonomy skills, approximate years/seniority and description sentence extraction.
4. Matching: per-job heuristic/TF-IDF or optional cached model scoring; experience filtering.
5. Career intelligence: current-result skill counts, gap suggestions and heuristic track readiness.
6. Market trend function: counts and averages over the current result sample.
7. Application tracker function: suggested actions and IDs, without database writes.
8. Daily discovery function: a report dictionary, without scheduling or history comparison.

`build_langgraph()` builds the same analysis chain separately. Node/state name collisions discovered by tests are fixed. The app still calls the sequential path, regardless of the legacy `ENABLE_LANGGRAPH` setting. There are no autonomous tools, LLM agents, graph checkpoint persistence or cloud workers.

## Application flow

`run_application_pipeline` copies the analysis state, validates the requested ID, then executes gap analysis, resume suggestions and template cover-letter/outreach generation. An explicit missing ID raises an error instead of choosing another job. Suggestions retain original bullet claims; missing evidence uses visible placeholders. They require human review.

The UI stores the generated state by selected ID so drafts survive ordinary reruns. New searches clear previous analysis. Clear CV and analysis resets active input/results. The API's draft/save routes rerun their request's search and can return 404 if a live result disappears. No server-side search-session storage was added.

## Boundaries

- Shared upload service checks bytes, extension, MIME, PDF signature, DOCX structure/expanded size and extracted text size. Temporary binary files are closed before parsing on Windows and removed on every normal exception/success path.
- PDF documents use context managers to release handles.
- Request-size limits run before multipart parsing, including chunked requests. API schema errors omit input values; unexpected pipeline errors log only exception type.
- API accepts actual loopback peers and local Host/same Origin, without trusting forwarding headers. Launchers disable proxy interpretation and access logging.
- Streamlit binds to loopback in checked-in config, retains CSRF/CORS protection, limits uploads and disables usage telemetry.
- Tracker uses SQLAlchemy parameters and stores job fields, score/status/notes/timestamps. No CV table or per-user ownership exists. Local OS file permissions are the privacy boundary.
- Historical SQLite records and uploads remain the owner's responsibility; no destructive migration or deletion was performed.

## Model gateway

Settings load from environment or root `.env` consistently. Model loading is cached once per process, on CPU, and restricted to existing local files. The explicit download script handles network downloads. Model status distinguishes disabled, missing package, load failure and loaded. In the loaded path BGE supplies cosine embeddings and MiniLM supplies pairwise cross-encoder scores. In fallback both signals use TF-IDF cosine; empty-vocabulary input returns zero.

Scoring runs per candidate, rather than a corpus-wide retrieval/reranking benchmark. There is no labeled evaluation set, validated probability calibration, feedback learning or ranking-quality metric. See [the precise formula and limitations](SCORING.md).

## Connector path

The registry includes six real connectors. Credentialless optional connectors report skipped; partial credentials or 401/403 report configuration error. Other errors and timeouts propagate to the search aggregator and become structured diagnostics. RSS is fetched with Requests timeouts and parsed from bytes. No direct LinkedIn/Indeed scraper exists.

The final aggregator enforces verified freshness, safe HTTP(S) links, local keyword-any matching, evidence-based location matching and conservative URL/title-company-location deduplication. It normalizes source metadata on copied jobs. See [the health contract](SOURCE_HEALTH.md).

## Nonfeatures and constraints

No authentication, multiuser isolation, public deployment, automatic submissions, automated email, recruiter CRM, ATS integration, OCR, antivirus, scheduler, job history/change detection, status-editing UI or implemented optional LLM backend. The daily report script is a one-shot command writing job-summary JSON, not CV text. Any scheduler must be configured by the owner.

Known dependency advisories remain, especially the legacy graph/ML stack. Phase 1 tests functional behavior locally and offline; it makes no production-readiness claim.
