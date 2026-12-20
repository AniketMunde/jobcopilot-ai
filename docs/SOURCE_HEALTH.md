# Source connector health contract

`search_jobs(...)` returns a list-compatible `SearchResults` with a `.diagnostics` list scoped to that call. The job-search agent copies diagnostics into `state["source_diagnostics"]`; both API analysis responses and the Streamlit diagnostics table expose them. No global mutable health state is used.

Each enabled registry source produces one diagnostic, even if the global display limit has already been reached.

| Field | Meaning |
|---|---|
| source | Registry connector name |
| status | One of the six states below |
| reason | Safe machine-readable reason; never raw provider text/exception URL |
| received | Jobs returned by connector after its internal filtering |
| accepted | Unique jobs accepted by the final aggregator, before global max_jobs truncation |
| rejected | Returned jobs rejected by freshness/location/query/link checks |
| duplicates | Returned jobs excluded as duplicates |
| elapsed_ms | Observed per-source execution duration, not a latency guarantee |

## States

| Status | Meaning | Example reason |
|---|---|---|
| successful | At least one job accepted from this source | matching_jobs |
| empty | No accepted jobs, with no request error | no_matching_jobs / filtered_or_duplicate_jobs |
| skipped | Required credentials entirely absent | credentials_not_configured |
| timeout | Requests connect/read timeout | request_timeout |
| configuration_error | Partial required credentials, or HTTP 401/403 | incomplete_credentials / http_403 |
| failed | Other HTTP, connection, payload/parse or unexpected source error | http_429 / source_error |

Sources raise errors rather than converting them to empty lists. Missing credentials remain backward-compatible empty returns when a connector is called directly; the aggregator is responsible for configuration diagnostics. Application/UI paths use the aggregator.

Multi-request connector searches currently fail as a unit: an error on a later country/feed/page may discard earlier results for that source. This is observable as failure, not a successful partial result. Per-request partial-result health, retry/backoff, pagination completeness and a global search deadline are deferred.

An empty result does not prove a provider has no jobs. Connector-level date filtering may already have removed records, and provider coverage/quota can be limited. Received/rejected counters do not count raw provider records removed inside connectors.

## Freshness and metadata

Only publication dates satisfying `now - freshness_hours <= posted_at <= now` are verified fresh. Unknown/invalid values remain None; future timestamps fail. Numeric seconds/milliseconds and timezone-normalized ISO/RFC dates are supported. Invalid/out-of-range dates do not crash the source.

Verified fresh describes this app's date-evidence predicate, not independent confirmation of the provider's metadata. Naive source timestamps are interpreted as UTC.

Google CSE search recency is not publication evidence: results retain None dates and unknown location rather than copying the requested search location. They normally yield no accepted verified-fresh results. Jooble's `updated` is not used as a posting date. This reduces coverage intentionally without fabricating timestamps.

Country/source metadata is not used to store experience labels. Experience is an explicit `experience_label` on copied match jobs. Source is set to the actual connector name in final results.

## Query, location, URLs and deduplication

The final local query filter splits terms, ignores AND/OR case-insensitively and accepts any whole keyword match. It is not a Boolean parser; provider query semantics differ. Remotive fetches its bounded feed once and filters locally rather than sending an unsupported Boolean string.

Selected locations require explicit text evidence. Europe Remote requires remote plus Europe/worldwide/anywhere evidence; a generic Remote value does not prove Europe eligibility. Country-only filters may drop city-only records without country evidence. Work authorization/time zone/hybrid eligibility is not verified.

Only absolute HTTP(S) URLs without credentials, control characters, local/private numeric hosts or invalid ports are displayed. Domains are not DNS-resolved, checked for reputation or guaranteed to remain public. Invalid links become empty and are rejected by the aggregator.

URL comparison lowercases scheme/host, preserves path case and identity query values, removes fragments and common tracking parameters. Same URL or same normalized title/company/location is treated as duplicate. Distinct openings with identical metadata may still be collapsed; different locations are preserved unless the same URL is repeated.

## Sources and access

| Source | Access | Limitations |
|---|---|---|
| Arbeitnow | Public API, one request, 20 s timeout | Feed sample; country may be absent |
| Remotive | Public API, one request, 20 s timeout | Remote eligibility comes from source text |
| Berlin Startup Jobs | Three configured public RSS feeds, each 20 s timeout | Parsed feeds; title-derived company is approximate/Unknown |
| Adzuna | APP_ID + APP_KEY; supported country API calls, 25 s timeout each | Bounded first page; unsupported locations may fall back to DE before final filtering |
| Jooble | API key, selected-location calls, 25 s timeout each | Publication date may be missing; updated-only jobs fail freshness |
| Google CSE | API key + search engine ID, 20 s timeout per page | Snippets, not verified dates/location or full descriptions |

These are existing API/feed integrations, not new ATS integrations. Live availability, quota, credentials and current permission/terms for a particular user's access were not verified in Phase 1. There is no access-control bypass, direct LinkedIn/Indeed scraping or automatic external submission. The sample connector is explicitly test/demo-only and the production search path does not include it.
