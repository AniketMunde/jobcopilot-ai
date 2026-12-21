# Actual architecture after Phase 2

Streamlit and FastAPI share Python services; the UI does not call FastAPI over HTTP. One installation-wide SQLite database holds the existing tracker plus an additive catalog. All servers remain local-only. No tenant isolation/authentication was added.

```mermaid
flowchart TD
  UI[Streamlit] --> Workflow[Sequential analysis workflow]
  API[FastAPI] --> Workflow
  API --> Discovery[Employer-first discovery]
  Workflow --> CV[Local resume parsing]
  Workflow --> Discovery
  Registry[Validated employer JSON] --> Discovery
  Discovery --> Transport[Bounded approved public GETs]
  Transport --> Providers[Greenhouse / Lever / optional public feeds]
  Discovery --> Catalog[SQLite catalog and source observations]
  Catalog --> Filter[Evidence-based filters]
  Filter --> Rank[Existing heuristic scoring]
  CV --> Rank
  Rank --> Drafts[Local templates for human review]
  API --> Saved[Canonical-ID draft/save lookup]
  Saved --> Catalog
```

## Discovery module

`app/discovery/models.py` defines strict employer/options/health schemas; `registry.py` loads reviewed configuration and rejects ambiguous identities. Enabling requires matching employer evidence, ATS board token, policy reference and date. The validator does not independently prove a historical career-site link. Ashby configuration cannot bypass its policy restriction.

`http.py` is a GET-only transport with fixed approved HTTPS hosts/paths, identified User-Agent, no redirects, no environment proxy inheritance, streamed response-byte ceiling, socket timeouts, shared request/network-deadline budget, bounded retries/backoff/jitter and persisted 429 cooldown. Robots checks are serialized per host and cached; denial/unavailable policy never falls back to another path. Cache honors no-store/no-cache/private/max-age; cached responses keep fetch time. Optional feeds also persist minimum refresh intervals. Public descriptions may exist in ignored cache/catalog files; they are not published or committed. Search terms/CVs/credentials are not accepted by this transport.

`ats.py` maps documented published Greenhouse/Lever responses into backward-compatible JobPosting fields and safe readable text. Prospect/talent pools and unlisted Ashby fixture records are excluded. Both Lever regions are implemented; only global is live validated. Ashby schema parsing is offline only; its public API is absent from the network allowlist. Optional `aggregators.py` handles Arbeitnow/Remotive with explicit attribution, unknown employer verification and separate source-publication semantics.

`engine.py` round-robins providers before submitting bounded worker tasks. Request/page/record limits differ from the final display count. Per-source quotas prevent an early large board consuming the candidate budget. Incomplete/malformed/paginated results preserve healthy parsed records and never claim complete removal evidence. Workers retrieve/parse only: the caller accepts completed batches and performs catalog writes, so late tasks cannot update/close jobs. Socket/DNS cancellation is cooperative; the network deadline is not a total parsing/catalog/ranking latency cap.

Official observations are ingested before optional aggregate observations. `identity.py` indexes possible matches but still checks conservative identity rules: known employer, stable provider ID, compatible requisition/title/location, canonical URL, or exact description/title/location across official/aggregate classes. Different explicit requisitions, city/workplace variants and known distinct same-provider IDs remain distinct. No fuzzy title-only merge. Ownership comes from reviewed employer evidence, not approximate names or HTTP 200. All source observations are retained; secondary feeds never demote/reactivate/reverify an official record.

`query.py` implements OR alternatives of AND phrases with a small bilingual alias vocabulary and punctuation-aware skill boundaries. Structured country evidence or explicit source location text is required; unknown countries/eligibility are not inferred from corporate geography. Composite source locations remain composite unless structured locations are supplied. Filtered accepted candidates are ranked before final display truncation. Source budgets still limit recall. See [health](SOURCE_HEALTH.md) and [timestamp semantics](sources/TIMESTAMP_SEMANTICS.md).

## SQLite catalog and migration

Schema version 1 adds `catalog_employers`, `catalog_jobs`, `job_source_observations`, `discovery_runs`, `source_run_results`, `job_versions` and `catalog_schema_versions`. Names avoid conflicts with legacy `applications`. `scripts.init_db`, API lifespan and UI startup run the same additive create-if-absent migration; unknown future versions are rejected. No ALTER/DROP/tracker rewrite occurs. Stop servers, back up the configured database and run `python -m scripts.init_db`; detailed commands are in README. Existing user databases/CVs were not changed during development/evaluation.

IDs derive deterministically from provider/employer/external ID, then remain canonical after merging. Idempotent observations preserve first-seen; meaningful payload hashes append versions only on changes. Uncached preferred-source checks update verification. Failed/partial/cached snapshots cannot close records. Default complete absence marks possibly stale; optional closure requires two complete uncached absences spanning 24 hours. Board 404/410 is unavailable, not job closed. Reappearing official records become active. See timestamp/status documentation for evidence limits.

The ORM implementation is intentionally small, but still does per-record work and some per-record observation reads. CPU/SQLite cost at larger catalogs and concurrent API searches remains a measured limitation, not a production scale design. No background refresh/retention scheduler is installed.

## CV analysis and application flow

`run_pipeline` sequentially executes resume parsing, discovery, job-requirement parsing, existing matching, career intelligence, market summaries, tracker suggestions and a daily report dictionary. None of the latter report functions schedules work or submits applications. `matching_agent` scores the retrieved accepted candidate pool, sorts it and caps final matches; display statistics reflect that cap. Scoring weights/calibration are unchanged. Current-result summaries are not market research.

`build_langgraph()` builds a separate equivalent chain; the normal workflow does not use it even if the historical ENABLE_LANGGRAPH setting is set. No graph checkpoint serializers, external LLM calls, tracing backend or autonomous tools were added.

`run_application_pipeline` copies state, validates the requested ID and generates gap suggestions/template drafts. Streamlit retains drafts by selected ID. New searches clear previous analysis. API draft/save reads new canonical `job_` IDs from the persisted catalog and locally reparses/scores the supplied CV, without repeating discovery. Missing canonical IDs return 404. Pre-catalog IDs keep a search-again compatibility fallback. Stale/closed catalog presence does not prove apply availability; repeated tracker saves may duplicate rows. No external messages or submissions occur.

## Privacy, dependencies and models

Phase 1 bounded upload service and local peer/Host/Origin guards remain. Random temporary CV files are closed before Windows parsing and cleaned on normal success/error paths; validation responses omit sensitive inputs, unexpected failures log only exception types. No CV/query field enters the catalog interface. Local SQLite/cache/session privacy depends on OS account access; data is not encrypted. Legacy uploads are left for the owner to review, never destroyed by migration.

Optional CPU models use local files only; explicit download command handles weight downloads. Missing/loading states are visible; TF-IDF remains runnable without PyTorch. There is no validated relevance dataset, probability calibration or real transformer RAM/latency benchmark. [Scoring documentation](SCORING.md) describes existing floors and known false positives.

No new runtime dependencies were added. Known graph/ML/transitive advisories remain; avoiding checkpoint deserialization/tracing does not prove them harmless. Plain JSON/HTML parsing still handles untrusted public content under bounds. CI tests functionality and reports advisory debt separately; it is not evidence of production security or readiness.
