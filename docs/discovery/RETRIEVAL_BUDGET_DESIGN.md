# Bounded adaptive retrieval

Phase 2 divided the candidate budget equally and stopped each board at its slice. Five boards under a 500-record budget could normalize only 304 records despite remaining capacity, and an unrelated prefix could hide a relevant later vacancy. Phase 2B separates raw responses, inspected records, normalized records, catalog identities, eligible records, ranking candidates and final display.

## Allocation and continuation

Sources are initially interleaved by provider. Each selected source receives a fair initial allowance: a feasible minimum plus a proportional share using its reviewed registry priority (weight `1 + priority`). All sources have default priority zero. The effective per-source maximum is the smaller of `per_board_limit` and the configured global fraction when multiple sources are selected. Default maximum share is 60%; it may be raised explicitly, including to 100% for coverage evaluation.

Unused capacity is redistributed across sources whose buffered response or documented next page can continue. Continuation increases a cumulative normalized-record target, reusing the existing in-run buffer/client; it does not refetch prior pages or manufacture new request capacity. Each source retains one cumulative diagnostic/snapshot, so SourceRun rows are not duplicated by rounds. Request, deadline, page, byte and raw-scan budgets are never reset by redistribution.

The global record budget counts normalized observations before cross-source deduplication. Duplicate observations can therefore consume capacity; this is reported, not called exhaustive recall. Quotas may remain unused when sources are empty/failed, pagination is capped, or the per-source diversity maximum is reached. The latter is visible as `source_diversity_cap`. If fewer record slots than sources exist, unstarted sources receive `record_budget_exhausted` diagnostics.

## Query-aware processing

An explicit source synchronization (`action="sync"`) normalizes the bounded published source pool without query truncation. Refresh-and-search may use an inexpensive conservative HTML-text preview and metadata predicate before full BeautifulSoup normalization. Relevant late records can pass even after many unrelated raw entries; unrelated records do not consume the normalized-candidate allowance. Final sanitized records are checked again. A raw-scan ceiling and response-byte ceiling still apply.

Greenhouse returns a whole board; no unsupported server search is invented. Lever uses documented skip/limit and both region hosts. Jobicy may receive a bounded `tag`: comma-separated OR alternatives include every supported local alias, with unquoted words using provider AND semantics (a conservative superset of local phrase matching). Structured role selections override query text consistently. Complex conjunctions, punctuation, non-ASCII aliases and expressions exceeding the documented 140-character limit remain local. Cursors preserve filters. This sends explicit job-search keywords only, never CV data. Live validation used wildcard synchronization; live server-tag filtering remains unverified, with deterministic coverage in tests. See [Jobicy's documented filters](https://jobicy.com/jobs-rss-feed).

Snapshots excluding records through query prefiltering, or truncated normalized snapshots, have `complete=false`. Only complete, uncached, successful whole-board evidence can support absence handling. Default absence marks possibly stale; optional closure requires two complete absences spanning 24 hours. Late workers cannot write the catalog. Source failures preserve healthy snapshots and existing catalog records.

## Controls and metrics

| Control | Default / range | Purpose |
|---|---|---|
| retrieval_limit | 500 / 1–5000 | Global normalized observation budget |
| per_board_limit | 500 / 1–2000 | Per-source maximum, additionally subject to diversity share |
| source_minimum | 1 / 1–100 | Feasible initial allocation floor |
| max_source_fraction | 0.6 / 0.1–1 | Explicit diversity/resource maximum |
| raw_scan_limit | 20000 / 100–100000 | Per-source raw entries inspected |
| max_requests | 40 / 1–200 | Shared attempts including robots/retries |
| max_pages | 5 / 1–20 | Provider traversal ceiling |
| response_budget_mb | 64 / 1–128 | Shared decompressed response/cached-envelope bytes |
| deadline_seconds | 30 / 0.1–120 | Network task acceptance budget, not end-to-end CPU deadline |
| considered_limit | 10000 / 1–20000 | Catalog rows examined after coarse SQL filtering |
| scored_limit | 200 / 1–2000 | Lightweight-selected pool passed toward legacy scoring |
| max_jobs | UI/API final display cap | Applied after scoring, not before relevance selection |

`retrieved` counts raw items from decoded pages, including prospect entries later excluded. `scanned`, `prefiltered` and `normalized` explain processing. `accepted_catalog` counts unique canonical IDs ingested; `new_to_system` and `changed` describe insertion/version activity, not publication. `unique_filtered` is eligible catalog records, which can include earlier syncs. `selected_for_ranking`, `actually_scored` and `displayed` are distinct. These are not one additive funnel. A changed canonical payload can result from source resolution within a run, not necessarily an employer editing a vacancy.

Tests cover late relevance, adaptive redistribution, diversity caps, healthy-result retention, bounded pagination/request/byte budgets, safe cursor URLs and incomplete snapshots never closing jobs. No ranking accuracy improvement is claimed.
