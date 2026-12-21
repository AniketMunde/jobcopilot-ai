> Historical Phase 1/source notes. For the current employer-first implementation and restrictions, use [README](../README.md), [architecture](ARCHITECTURE.md) and [Phase 2 source matrix](sources/SOURCE_CAPABILITY_MATRIX.md). Legacy connector presence does not establish current retrieval permission.

# Existing job sources

The registry contains Arbeitnow, Remotive, Berlin Startup Jobs public feeds, and optional credentialed Adzuna, Jooble and Google CSE APIs. There are no Phase 2 ATS integrations or direct LinkedIn/Indeed scrapers.

Configure optional credentials in root .env using .env.example. Absent credentials are skipped and partial credentials or 401/403 responses are reported as configuration errors. Source failures are visible in the API state and Streamlit diagnostics table.

Verified freshness requires a known publication timestamp. Google CSE normally lacks one; Jooble updated time is not a publication timestamp. Missing country/date evidence can reduce recall. Source/API search coverage, pagination and quota are limited; no live source-quality or availability claim was verified during this audit.

See [the source health contract](SOURCE_HEALTH.md) for all statuses, counters, timeout behavior, filters and per-source limitations. Use approved API/feed access according to the provider's current terms and your credentials. No access restriction bypass is implemented.
