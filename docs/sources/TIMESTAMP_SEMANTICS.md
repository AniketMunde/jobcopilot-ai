# Publication, observation and removal evidence

Checked against provider documentation on 2026-12-21 and expanded on 2026-12-24. All parsed timestamps are UTC-aware. Invalid, missing and out-of-range values remain null. Naive input is interpreted as UTC. A future date cannot satisfy a freshness window.

| Field | Evidence and meaning |
|---|---|
| `original_published_at` | Explicit original/first publication only. Greenhouse `first_published`, when supplied. Never `updated_at`. |
| `last_published_at` | Explicit last publication; Ashby `publishedAt` in offline fixtures, optional feed publication dates. May represent a repost. |
| `source_updated_at` | Explicit modification timestamp such as Greenhouse `updated_at`. Never publication evidence. |
| `posted_at` | Backward-compatible original publication field for official parsers. Null for Lever creation-only and Ashby last-publication-only responses. |
| `first_seen_at` | First local insertion into this catalog. Not original publication; preserved across reruns and process restarts. |
| `last_seen_at` | Latest observed response timestamp among retained observations. Cached responses keep their original fetch timestamp. |
| `last_verified_at` | Latest uncached observation/check of the preferred source, including a complete absence check. Read alongside listing status. A secondary aggregator cannot refresh an official listing's verification. |
| `timestamp_provenance` | Field-to-provider evidence; Lever `createdAt` is retained as creation-only provenance, never promoted to publication. |

See [Greenhouse](https://docs.greenhouse.io/job-board.html), [Lever](https://github.com/lever/postings-api) and [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api). Ashby parsing is tested offline; live aggregation remains restricted by its [integration guidance](https://developers.ashbyhq.com/docs/integration-partners).

## Search modes

- `available` (default): observed listings, including unknown dates; excludes known closed records. This is not a verified-fresh filter or a guarantee a vacancy is still open.
- `verified_publication`: requires `now - hours <= original_published_at <= now`. Unknown dates fail.
- `last_published`: applies the same window to `last_published_at`; visibly allows reposts. Unknown dates fail.
- `new_to_system`: applies the window to `first_seen_at`. A years-old vacancy first discovered today is new to this catalog, not recently published.

The legacy discovery mode retains Phase 1's strict `posted_at` filter. Jooble modification time and Google recency/snippets are not original publication evidence. Changing mode does not backfill invented dates.

Phase 2B adds 24/48/72-hour, 7/14/30-day UI windows. Available mode disables that control. Jobicy `pubDate` and WWR RSS `pubDate` are source publication evidence only, not verified employer-original publication. An explicit Jobicy expiry excludes an expired listing; no expiry is invented when absent. Jobicy's documented feed window/delay and Remotive's delay constrain completeness independently of local freshness logic. Catalog-only searching neither refreshes verification nor makes HTTP requests. Older observations cannot roll `last_seen_at` or `last_verified_at` backward. Tests include exact cutoffs, unknown/future dates, cached observations and both Europe/Berlin DST transitions.

## Listing status

An observed official listing is `active`; an unmatched aggregator listing may remain `unknown`. A complete, successful, uncached source snapshot can mark an absent listing `possibly_stale`. The default employer closure policy is `never`: absence does not automatically close it. Optional `two_complete_snapshots` requires at least two complete absence observations spanning 24 hours. An independently verified official observation at least as recent prevents that inference. Seeing an official listing again reactivates it.

Timeout, failure, 429, denied policy, board-level 404/410, partial pagination and mixed cached snapshots never support removal. Board unavailable and individual job closed are different states. This conservative policy can retain stale jobs; no application-availability claim follows from catalog presence.
