# Phase 2 live discovery evaluation

Observed on **2026-12-21**, Windows 11 build 26300, AMD64, CPython 3.12.10, lightweight `.venv-audit`. No model weights, CVs, applications or external messages were used. This is a local discovery baseline, not a ranking benchmark or service-level guarantee.

## Commands and separation from offline tests

From the repository root:

```powershell
.venv-audit/Scripts/python.exe -m scripts.validate_live --live --links 12
.venv-audit/Scripts/python.exe -m scripts.validate_live --live --links 12 --output app/data/live_validation/results-after.json
```

Each invocation makes two retrieval passes with a maximum of 40 requests **per pass**, 3 workers, 5 pages/board, 10-second socket timeout, 90-second network deadline, 1 retry, 5,000 candidate ceiling and 1,000/board. The 12-link GET check has a separate ceiling of 29 requests including robots and a cooperative 120-second sample deadline. No redirects, denial bypass or submissions. `--live` is mandatory. The evaluator writes only its isolated `app/data/live_validation/catalog.db` and cache; it never opens the owner's tracker. Repeating the command reuses that evaluation catalog. Live HTTP is forbidden in the normal test suite.

The first sandboxed invocation returned zero jobs because network policy prevented robot checks (5 restricted attempted sources); that is an environment failure, not evidence that the five providers denied permission. The authorized network invocation succeeded. Ashby was never contacted.

## Observed retrieval

Structured evidence: [initial run](PHASE2_LIVE_INITIAL.json), [repeat run](PHASE2_LIVE_REPEAT.json), and [50 real listing metadata records](PHASE2_LISTING_SAMPLE.json). JSON contains public IDs/links/timestamps and short metadata only; no descriptions, recruiter contacts, private inputs or credentials.

| Measure | Initial first pass | Initial second pass | Repeat first pass | Repeat second pass |
|---|---:|---:|---:|---:|
| Unique displayed listings (`*`, no location restriction) | 942 | 966 | 965 | 965 |
| Parsed | 942 | 966 | 965 | 965 |
| Deterministic duplicates removed | 0 | 0 | 0 | 0 |
| Newly inserted | 942 | 24 | 0 | 0 |
| Content changes | 0 | 0 | 0 | 0 |
| Network requests including robots | 6 | 6 | 4 | 4 |
| Response-cache hits | 0 | 0 | 1 | 1 |
| Complete successful sources | 4/5 | 5/5 | 5/5 | 5/5 |
| Elapsed inside discovery | 87.903 s | 37.828 s | 82.870 s | 115.950 s |

Initial first pass: Anthropic 722, Contentful 16, Monzo 64 and Tenstorrent 140; ANYbotics was restricted because its robots check could not be verified. The immediately following bounded pass obtained a successful public Lever response with 24 jobs. Repeat: Anthropic 721, other Greenhouse boards unchanged, Lever 24 from valid persistent cache. The one-record change is an actual changing source snapshot; no fabricated count correction was made. Default policy only marks a missing listing possibly stale, not closed.

The registry has 48 investigated employers, five enabled boards and two live-validated providers. The 15-board/three-ATS target is unmet. Three Ashby identities are known but live aggregation is restricted by [Ashby's partner guidance](https://developers.ashbyhq.com/docs/integration-partners).

## Link, location, duplicate and date review

- Initial sample: **12/12** official links returned HTTP 200 with the expected title, spread over the four successful Greenhouse employers. Repeat sample: **12/12**, covering all five employers including three Lever application pages. This tests readability, not application acceptance or ongoing availability; no forms were submitted.
- Official application-link coverage: **942/942** initially; **965/965** on repeat. Employer ownership is established by registry evidence plus matching ATS board URLs, not solely HTTP status.
- The auditor inspected the repeat sample's 12 title/employer/location/ID combinations. No obvious duplicate pair was found (**0/12 records flagged**). The two ANYbotics field-engineer postings have different provider IDs and San Francisco versus Zurich locations and correctly remain separate. This is a small purposive review, not estimated corpus precision/recall or human-labeled ground truth.
- Independent career-page content was accessible for **5/12** reviewed records through the research tool; their displayed location strings matched the catalog (**5/5 assessable**). Remaining seven content comparisons are **unverified**, despite the separate HTTP/title checks succeeding. Do not report 100% overall location accuracy.
- Independent location references: [Contentful Amsterdam](https://job-boards.greenhouse.io/contentful/jobs/8429646), [Contentful Dublin](https://job-boards.greenhouse.io/contentful/jobs/8356240), [Monzo UK locations](https://job-boards.greenhouse.io/monzo/jobs/8500417), [Tenstorrent multiple cities](https://job-boards.greenhouse.io/tenstorrent/jobs/5328900007), [Anthropic San Francisco](https://job-boards.greenhouse.io/anthropic/jobs/5515771008). Greenhouse may supply one composite location string; it is retained without inventing city/country fields. Text mentions of office requirements are not automatically parsed into structured workplace eligibility.
- Original publication completeness: **942/942** initially (Greenhouse explicitly supplied `first_published`); repeat **941/965 (97.51%)**. All 24 Lever records have unknown original publication. Source-update completeness on repeat is likewise 941/965. Last-publication field completeness is 0/965; update time is not copied into it.
- The original evaluator inspected its first 50 sorted records, which happened to have known original dates; its unknown-date rejection count of zero is not a failure or a meaningful unknown-date test. The additional stratified sample contains **50 unique real listings (10/employer), 10 unknown original dates, all 10 rejected by verified-publication mode**. This verifies the predicate on actual records, not independent correctness of provider dates. Offline fixtures exercise unknown/update-only/repost/future/window boundaries.
- Initial attempted-source failure fraction: **1/5 (20%)**, due to unverified Lever robots. Repeat: **0/4 actual network attempts**, with Lever successful from cache; total successful source snapshots 5/5. Expected restricted Ashby and unconfigured optional integrations are reported separately, not miscounted as attempted requests.

## Resource and cache observations

Initial first-pass wall time including setup around discovery: **87.9392 s**, process CPU **84.75 s**, Python allocation peak **80,986,694 bytes** with `tracemalloc`. Repeat first-pass wall **82.9648 s**, CPU **75.9375 s**, allocation peak **82,381,368 bytes**. These measurements include tracing overhead, parsing/filtering/catalog operations; they exclude link checking, model inference, process RSS and GPU memory. Machine-wide RAM/CPU utilization was not measured. The second pass is untraced; it still varied up to 115.950 s. No speedup claim is justified by these non-identical snapshots/cache conditions.

An offline `cProfile` replay of 966 persisted public jobs into a temporary catalog took **11.255 s** (11.128 profiler seconds, 3,317,146 calls). ORM operations and identity-key construction remain costs. A candidate index avoids all-pairs identity checks; a regression test proves 100 unrelated records require zero identity comparisons. Record quotas now stop ATS parsing at the configured cap. These changes do not eliminate all CPU/SQLite costs. Default retrieval is bounded to 500 candidates, unlike this full-board evaluation; its end-to-end latency has not been separately benchmarked.

Most Greenhouse responses were not reusable under their HTTP cache directives; the implementation respected that. Lever persisted a valid response and reused it across processes. Thus a warm pass is not equivalent to zero network requests. Cache/no-store, min-refresh intervals, persisted 429 cooldown and restart behavior have deterministic offline tests. No cached fetch is presented as newly verified.

Network deadlines stop new requests and acceptance of late workers. Native DNS/socket cancellation is cooperative; a request can run until its socket timeout. Catalog/filter/ranking work happens afterward, so the network deadline is **not an end-to-end latency cap**. Late workers have no catalog write access. Latency and larger-catalog concurrency remain limitations requiring a separate performance review.

## Unmeasured scope

No live Ashby or EU Lever validation, optional aggregate-feed revalidation, paid credentials, exhaustive employer coverage, global duplicate recall, reliable work authorization/geocoding, ranking relevance, transformer inference/RAM or applicant outcomes. No production readiness claim follows from these results.
