# Source connector health contract

Employer-first `discover_jobs` returns a list-compatible `DiscoveryResults` with diagnostics, statistics, run ID and provider coverage. The analysis agent copies these into state; `/discover`, `/sources/sync`, `/catalog/search`, analysis responses and Streamlit expose them. Source snapshots are persisted in SQLite per run. No global mutable health result is reused across requests.

## Employer-first statuses

Status describes retrieval/policy, independently of local query acceptance. A successful board can have zero locally accepted jobs; that is not a request failure. Every selected board has a diagnostic, including quotas/deadlines/policy restrictions. Default runs additionally explain restricted Ashby/Berlin and absent optional credentials.

| Status | Meaning / example reason |
|---|---|
| `successful` | Valid source processing with listed/locally prefiltered vacancies; inspect `complete` separately |
| `empty` | Complete valid empty board; `valid_empty_board` |
| `skipped` | No credentials or exhausted request/record scheduling opportunity; safe reason explains |
| `disabled` | Explicitly disabled employer or configured legacy integration not enabled in this mode |
| `restricted` | Policy not approved, robots denied/unverified, HTTP 401/403 or redirect not followed |
| `configuration_error` | Incomplete required credential configuration |
| `timeout` | Socket/global network deadline; healthy other sources retained |
| `partial` | Healthy records retained but schema/page/record/request limit or later request failed |
| `rate_limited` | HTTP 429 or persisted provider cooldown; retry-after retained |
| `unavailable` | Connection failure or board 404/410, not individual job closure |
| `failed` | Invalid JSON/schema/server or unexpected sanitized source error |

If a later failure follows healthy records, status can be `partial` with the precise failure reason (including 429/deadline). A restricted endpoint is never bypassed. Unknown raw exception/provider bodies are not exposed; diagnostics contain safe codes, not credentials/CV text.

## Fields and counters

| Field | Meaning |
|---|---|
| source/provider/employer_id | Stable connector/board identity; feed employer_id may be null |
| status/reason | Explicit state and safe machine-readable cause |
| received | Raw items received in decoded pages, before parsing/filtering (not all provider vacancies) |
| accepted | Catalog candidates passing local filters before global display cap; can overlap another source |
| rejected | Malformed records plus canonical candidates rejected by local filters; not a raw accounting identity |
| duplicates | Repeated/cross-source observations merged by this ingest |
| complete | Safe complete snapshot, independent of user query; false for malformed/capped/paginated partials |
| from_cache/fetched_at | Any-page cache flag and oldest snapshot fetch time; mixed cached snapshots cannot support absence |
| requests/cache_hits | Actual source-client network attempts including robots/retries, and valid response-cache hits |
| elapsed_ms | Source fetch/parse duration; not an end-to-end guarantee |
| scanned/prefiltered/normalized/continuations | Raw records inspected, cheaply excluded, fully normalized and resumed allocation rounds |
| network_ms/json_decode_ms/html_parse_ms/normalization_ms | Per-source timing; concurrent sums overlap wall time and normalization includes HTML |
| retry_after_seconds | Observed provider/backoff delay where relevant |

Run statistics distinguish `retrieved` raw items, `parsed` normalized observations, `accepted_catalog` unique IDs ingested, `deduplicated` merged observations, `new_to_system`, `changed`, `catalog_total`, `considered`, `unique_filtered`, `selected_for_ranking`, `actually_scored` and `displayed`. New/changed describe ingestion, not original publication or confirmed employer edits. Eligibility can include earlier syncs. They are intentionally not an additive funnel. `catalog_ingest_ms`, `catalog_search_ms`, `candidate_selection_ms` and analysis `scoring_ms` expose processing costs; source timing sums are not additive wall time.

Catalog-only returns `requests=0`, `network_refresh=false`, `health_scope=last_recorded_sync`. Its diagnostics retain historical request/fetched-at values from the last sync; provider `network_sources_attempted=0` describes this current search. Do not interpret persisted diagnostics as new HTTP. `query_source_candidates_before_window` and `missing_original_dates_before_window` precede date filtering. SQL applies dated windows before exact location/eligibility checks, so `location_eligible` there is after the coarse window; live evaluation separately runs available-mode search for the pre-window location denominator.

Empty reasons distinguish no catalog, no query/source candidates, all missing original dates, no publication in the window and no eligible filter matches. Retrieval restrictions/budgets remain visible alongside that reason; a nonempty catalog is never called exhaustive.
`partial` is true for a capped candidate scan/selection or failed/incomplete selected sources, including an enabled board whose robots/policy check could not be verified. Expected default-policy exclusions for non-enabled Ashby/Berlin do not make an otherwise complete enabled-board run partial. Provider coverage reports investigated identities with that provider, enabled boards, complete successful/empty sources and actual network attempts; it does not imply market coverage or recall.

## Safe removal, filters and policy

Only complete successful/empty uncached preferred-source snapshots can supply absence evidence. Failed/partial/cached sources cannot close missing jobs. A secondary unverified feed cannot refresh an official listing's status or verification date. Default absence marks possibly stale; optional closure needs two complete snapshots spanning 24 hours. [Timestamp semantics](sources/TIMESTAMP_SEMANTICS.md) defines original publication, last publication, modification and discovery independently.

Local search uses explicit OR alternatives of AND phrases; whole skill boundaries and a small alias set are supported. Location matching requires explicit source text/structured codes, and remote eligibility remains conservative. Safe HTTP(S) display URL validation excludes credentials/local numeric hosts; official links additionally require the reviewed employer domain or matching provider board. DNS/reputation, work authorization and application acceptance are not verified. Deduplication preserves distinct requisitions and city/workplace variants; approximate titles alone never establish identity.

Public transport is bounded and GET-only, with robots checks, allowlisted HTTPS endpoints, no redirects and response-size caps. Cache and 429 cooldown persist across runs; no-store/no-cache/private are honored. Provider minimum refresh intervals survive a process restart even when response caching is forbidden. Remotive additionally persists attempt history (four attempts per rolling day, at least 31 seconds apart); Jobicy uses at least one-second host pacing. Shared response-byte budgets include cached envelopes and robots. No CV text enters source requests. Jobicy may receive bounded explicit role terms/aliases via its documented tag filter; complex expressions remain local. The other implemented public sources use board/feed/page parameters. See [policy/access matrix](sources/SOURCE_CAPABILITY_MATRIX.md).

## Explicit legacy compatibility

`discovery.mode="legacy"` on analysis retains the six Phase 1 connectors and `SearchResults` health schema: successful/empty/skipped/timeout/configuration_error/failed. Those counters reflect connector-level filtering; local legacy query uses keyword-any with operators ignored; verified `posted_at` freshness is mandatory. Later-page failures can discard earlier source data. Legacy transport does not gain Phase 2 concurrency/cache/deadline/policy approval. `/discover` supports employer-first only and rejects legacy mode. Credentials do not silently select legacy paths.

Historical Phase 1 behavior/evidence is preserved in [its audit](audits/PHASE1_BASELINE.md). No direct LinkedIn/Indeed scraper, access-control bypass, submission or messaging endpoint is used.
