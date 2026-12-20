# Connectors

Six existing real connectors are registered: Arbeitnow, Remotive, Berlin Startup Jobs RSS, Adzuna, Jooble and Google CSE. The latter three require credentials. SampleConnector is for explicit tests/demos and is not included in the live application search path.

Implementations return JobPosting records and raise HTTP/timeout/parse errors to the search aggregator. The aggregator supplies request-scoped diagnostics and final validation. See [SOURCE_HEALTH.md](../../docs/SOURCE_HEALTH.md) for the contract and observed limitations.

Tests use synthetic fixtures under tests/fixtures with HTTP mocked. No fixture data is presented as a real vacancy. No new ATS integrations, access-control bypasses or direct LinkedIn/Indeed scraping are included.
