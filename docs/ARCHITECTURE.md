# Actual local architecture

Phase 2B keeps FastAPI, Streamlit, SQLite and optional local CPU models. Streamlit calls Python services directly; it does not require the API. There is no public multiuser authentication, tenant isolation, scheduler, external LLM drafting backend, automated application or recruiter messaging.

## Discovery stages

1. **Source synchronization** (`POST /sources/sync`, or the UI refresh button) retrieves a bounded public job pool without CV input. Reviewed registry identities select Greenhouse/Lever boards. Optional Arbeitnow, Remotive, Jobicy and WWR feeds retain attribution. Ashby remains hard-disabled. Fixed HTTPS endpoints, robots/policy checks, no redirects, page/request/byte/deadline limits and persistent provider pacing constrain transport.
2. **Catalog search** (`POST /catalog/search`, `action=catalog_only`) uses persisted observations only. It makes no source or link HTTP requests and labels health as the last recorded sync. Refresh-and-search remains supported by `/discover` and analysis. Query-scoped refresh can preview text cheaply before full HTML parsing; it cannot establish complete-board absence.
3. **Lightweight candidate selection** first applies source, phrase/alias, skill, location, employment, remote and timestamp predicates. Title phrase-evidence tiers and employer round-robin select up to `scored_limit`; publication date alone does not choose the final display pool. `considered_limit` bounds the stable catalog scan. These are retrieval heuristics without validated relevance gains.
4. **Legacy ranking** parses requirements and uses the existing scoring formula/models without recalibration. Matching scores the selected pool and applies final `max_jobs` afterward. `actually_scored` and `displayed` are distinct counters.

[Adaptive budget design](discovery/RETRIEVAL_BUDGET_DESIGN.md) and [catalog search architecture](discovery/CATALOG_SEARCH_ARCHITECTURE.md) define exact controls. The default official scope has ten enabled boards among 150 investigation candidates, not 150 verified integrations. Both ATS and all four optional feeds had a permitted bounded live check. Additional sources remain manual, credentialed legacy-only, or policy-restricted; [the source matrix](sources/SOURCE_CAPABILITY_MATRIX.md) records each boundary.

## Catalog and identity

SQLite catalog tables store employers, canonical jobs, source observations, content versions, discovery runs and source diagnostics. Schema version 1 remains; Phase 2B adds `catalog_search_documents` and indexes with bounded 500-row projection backfill. No ALTER/DROP/tracker rewrite occurs. A future unknown catalog version is refused. Existing application rows survive repeated migration tests. Back up the configured database with servers stopped before upgrading; development used separate temporary/evaluation databases, not owner data.

Ingestion batches observation lookups and version inserts, defers flushes, builds identity candidates lazily and avoids unchanged description/index rewrites. A content hash controls versions. Stable IDs and exact provider/employer posting identity precede conservative URL/requisition/description evidence; distinct known requisitions and location/workplace variants are retained. Secondary feeds cannot refresh official verification or close official jobs. Older observations cannot roll observation/verification dates backward.

Only complete successful uncached preferred-source snapshots can establish absence. Default absence marks possibly stale; optional closure requires two complete absences spanning 24 hours. Partial/query-scoped/cached/failed snapshots never close missing records. The auxiliary projection uses portable SQLite `instr` filtering plus exact boundary predicates, not FTS5 tokenization. Local FTS5 availability was probed but no mandatory FTS extension was introduced. Broad searches still require bounded scans and may exceed one second.

## Analysis, drafts and UI state

`run_pipeline` is a sequential chain: resume parsing, discovery/catalog search, job requirements, existing matching, career intelligence, current-result market summaries, tracker suggestions and a daily report dictionary. None schedules work. `build_langgraph()` is separately tested; normal execution does not use it even if historical ENABLE_LANGGRAPH is set. No graph checkpoint/tracing backend was introduced.

Draft generation copies state and validates the selected ID. Template cover letters/outreach and CV suggestions require human review. New canonical `job_` draft/save requests read persisted jobs and locally reparse/score the CV without live discovery. Missing canonical IDs return 404; old IDs retain search-again compatibility. Streamlit keeps drafts per selected job, clears old analysis on a new search and supports clearing CV/session results. Repeated tracker saves can still duplicate application rows.

## Privacy and transport

Phase 1 upload size/type/expanded-DOCX limits, randomized temporary files, success/error cleanup and loopback peer/Host/Origin checks remain. No CV is sent to job sources or persisted in the catalog. Jobicy can receive explicit job-role keywords through its documented tag filter; catalog search is entirely local. Logs expose safe codes/exception types rather than CV contents/provider bodies. XML rejects DTD/entities/NUL and bounds items/response bytes; HTML is converted to text and safe URLs are validated. Fixed production endpoints prevent arbitrary employer/user URLs from becoming a generic fetcher. Separate opt-in research/link tools additionally reject nonpublic DNS resolutions; they are not a general DNS-pinning guarantee.

SQLite, source caches and UI sessions depend on local OS-account permissions and are unencrypted. No background retention scheduler exists. Restricted content is not fetched, cache-control is honored and source-specific pacing persists; public redistribution is not authorized by the prototype. Old personal uploads/ignored files were preserved. `scripts.check` compiles all application source subtrees and excludes runtime `app/data` from traversal, so private uploads and external audit caches are not inspected.

## Measured limits

No runtime dependencies/model replacements were added. Local 10,000-record synthetic cold ingestion median was 2.837s versus 76.994s before; selective warm-search p95 0.701s, wildcard 2.430s. Python allocated warm-profile memory fell from 97,989,783 to 79,185,135 bytes; this is not process RSS or a transformer RAM benchmark. Full live sync took 33.074s for 4,245 unique records under different sources/budgets than Phase 2; no paired live speedup is inferred. Strict Germany AI/ML 24-hour results were zero. Dependency advisory debt, market coverage, semantic relevance, work authorization, application acceptance and model quality remain unresolved. See [audit](audits/PHASE2B_COVERAGE_OPTIMIZATION.md), [live evidence](evaluation/PHASE2B_LIVE_VALIDATION.md), [performance](evaluation/PHASE2B_PERFORMANCE_BENCHMARK.md) and [unchanged scoring limitations](SCORING.md).
