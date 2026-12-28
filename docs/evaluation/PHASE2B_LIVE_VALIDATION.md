# Phase 2B permitted live validation

Observed 2026-12-24 UTC on Windows/Python 3.12.10. This is actual public vacancy metadata, not synthetic jobs or candidate relevance. No CV, model inference, application submission or recruiter contact was used. Source sync and all catalog searches used a dedicated ignored evaluation database. Raw descriptions, source bodies and that database are not committed.

## Method and evidence

[Original live JSON](PHASE2B_LIVE_RESULTS.json) preserves the actual run; [final no-network scenarios](PHASE2B_CATALOG_SCENARIOS.json) use the final ten-board registry and explicit reference clock `2026-12-24T22:42:00.999564Z`. The latter makes zero HTTP requests and preserves source observation times. Original live configuration provisionally had eleven boards; GitLab `gitlabcrm` returned only prospect entries and is now disabled. Original evidence is not rewritten.

```powershell
python -m scripts.validate_phase2b --live --links 30
python -m scripts.validate_phase2b --catalog-only --as-of 2026-12-24T22:42:00.999564Z --output app/data/phase2b_evaluation/catalog_scenarios_final.json
```

Live sync: both scopes; four optional feeds; global 5,000 normalized observations; per source 2,000; maximum source fraction explicitly 1 for coverage characterization; 100 shared source attempts; five pages; three workers; eight-second socket timeout; 120-second cooperative network deadline; 20,000 considered and 2,000 selected. Link checking has a separate bounded budget. Do not compare these limits to default 500/60% settings as identical work. Repeating live validation is opt-in and must honor persistent cache/refresh/rate markers. The sandbox run failed with environment network restrictions and yielded zero records; it was not counted as provider failure. Authorized retry below is the actual observation.

## Actual synchronization

| Measurement | Observed |
|---|---:|
| Raw provider items received | 4,312 |
| Normalized observations | 4,286 |
| Prospect/nonvacancy records excluded | 26 |
| Duplicate observations merged | 41 |
| Unique catalog records accepted/new | 4,245 |
| Canonical payload versions changed during source resolution | 17 |
| Source HTTP attempts including robots | 33 |
| Response cache hits | 0 |
| Engine elapsed wall time | 33.074 s |
| Catalog ingest time | 3.277 s |
| Successful or valid-empty attempted sources | 13/15 (86.7%) |
| Page-capped sources retaining healthy records | 2/15 |
| Known employer-original timestamps | 1,832/4,245 (43.16%) |
| Last-source publication timestamps | 2,072/4,245 (48.81%) |
| Official application URL / verified employer records | 2,173/4,245 (51.19%) |

The 17 changed payloads are canonical/source-resolution activity, not evidence of 17 employer edits. Thirteen successful-or-empty outcomes includes the prospect-only valid-empty board; it is not thirteen job-bearing employer boards. No source HTTP failure occurred in the authorized sync, but pagination means the run is **partial**.

| Source | Raw | Normalized | Status / reason |
|---|---:|---:|---|
| greenhouse:anthropic | 736 | 736 | successful / public_board_snapshot |
| greenhouse:canonical | 319 | 318 | successful / public_board_snapshot |
| greenhouse:cloudflare | 543 | 543 | successful / public_board_snapshot |
| greenhouse:contentful | 12 | 12 | successful / public_board_snapshot |
| greenhouse:gitlab | 22 | 0 | empty / valid_empty_board |
| greenhouse:intrinsic | 7 | 4 | successful / public_board_snapshot |
| greenhouse:monzo | 63 | 63 | successful / public_board_snapshot |
| greenhouse:n26 | 17 | 17 | successful / public_board_snapshot |
| greenhouse:tenstorrent | 140 | 140 | successful / public_board_snapshot |
| jobicy | 500 | 500 | partial / pagination_limit |
| lever:anybotics | 26 | 26 | successful / public_board_snapshot |
| lever:palantir | 315 | 315 | successful / public_board_snapshot |
| wwr | 100 | 100 | successful / public_feed_snapshot |
| arbeitnow | 1500 | 1500 | partial / pagination_limit |
| remotive | 12 | 12 | successful / public_feed_snapshot |

Canonical provider distribution: lever 341, greenhouse 1,832, wwr 99, remotive 12, arbeitnow 1,461, jobicy 500. Cross-source resolution means provider totals differ from raw source normalization. Arbeitnow and Jobicy stopped after five pages, not complete feeds. Source-order preference was broadened after this run to treat all four feeds consistently; no claim that the original live run exercised that later guard. Stronger byte/attempt guards and keyword pushdown were verified offline, not through another unnecessary live crawl.

## Realistic scenarios

All scenarios reused the same 4,245-record catalog and made zero additional source requests. `available` comparison ignores dates to measure location/role eligibility before the chosen window. Original publication is strict; unknowns/future dates never qualify. Full configurations, selected IDs, distributions and health are in JSON. No AI fit scoring was performed.

| Scenario / exact role query | Locations / mode | Available-mode role/location eligible | Coarse after time window, before exact location | Eligible / selected | Initial search ms | Final replay search ms |
|---|---|---:|---:|---:|---:|---:|
| A: Machine Learning Engineer OR AI Engineer OR Applied AI Engineer | Germany; verified_publication, 24h | 5 | 0 | 0 / 0 | 547 | 1062 |
| B: Data Scientist OR Data Engineer OR Analytics Engineer | Germany, Austria, Switzerland, Netherlands; verified_publication, 168h | 5 | 3 | 0 / 0 | 439 | 861 |
| C7: Research Scientist OR Research Engineer OR PhD | Germany, Europe; verified_publication, 168h | 51 | 0 | 0 / 0 | 619 | 1237 |
| C30: Research Scientist OR Research Engineer OR PhD | Germany, Europe; verified_publication, 720h | 51 | 12 | 1 / 1 | 652 | 1268 |
| D: Robotics Engineer OR Embedded Systems Engineer OR Computer Vision Engineer | Germany; available, 24h ignored | 4 | 11 | 4 / 4 | 705 | 1379 |
| E: Werkstudent OR Praktikum OR Graduate | Germany; verified_publication, 168h | 33 | 11 | 1 / 1 | 649 | 1274 |
| F: Machine Learning Engineer OR Software Engineer | remote explicitly Europe; verified_publication, 72h | 35 | 2 | 0 / 0 | 398 | 773 |
| G: * | all locations; available, 24h ignored | 4245 | 4245 | 4245 / 2000 | 864 | 861 |

A=0, B=0, C7=0, C30=1, D=4, E=1, F=0. G characterizes coverage only (4,245 eligible, 2,000 selected); it is not relevance success and selection is explicitly partial. SQL applies date windows before exact location checks; `location_eligible` inside search statistics therefore uses a post-window pool. The separate available-mode pass provides the pre-window denominator. Original live scenarios used their contemporaneous clock; the final fixed clock reproduces the eligible counts but is not a paired latency experiment. Several real multi-alias replay searches exceeded one second despite the selective synthetic benchmark meeting that goal.

## Metadata inspection and independent link checks

The [100-row inspection record](PHASE2B_METADATA_REVIEW.json) covers 100 distinct IDs across 57 employer/company keys. Provider sample: arbeitnow 18, greenhouse 18, jobicy 18, lever 17, remotive 12, wwr 17. It uses provider/employer round-robin, not a random representative sample. Country, category, freshness and remote strata are characterized but not fully balanced; this is a limitation against the requested full stratification.

Of 100 rows: 35 had verified official apply URLs; 18 had original dates; 65 had last-source dates; all 100 had nonempty normalized descriptions (availability only). All 18 sampled Arbeitnow rows had missing parsed location; 17 WWR rows had unknown company. Titles can include an employer prefix, which is not parsed into invented employer metadata. A follow-up Arbeitnow metadata probe was correctly blocked by its persisted refresh interval and was not bypassed; raw fields remain unverified. These missing fields restrict local filters and must not be interpreted as global eligibility.

Sample remote labels: 38 not-remote/unknown-workplace, 28 restricted-other, 23 worldwide, ten hybrid, one Europe. These are implemented predicate outputs, not independently verified remote/work-authorization truth. Sample explicit country codes covered only five countries (CA, US, GB, NL, BE); city-only Berlin records remain country-unknown. Population explicit evidence covered 18 country codes, including DE160, AT3, CH99 and NL51; counts can overlap multi-location jobs and are not country recall.

Identity predicate found zero duplicate pairs among 4,950 sample pairs, but inspection found **one potential unmerged Anthropic cross-source duplicate** (same company/title, Canada versus a more specific Canada location). This is a conservative-identity limitation, not zero duplicate leakage. A same-title ANYbotics pair has distinct locations and was retained. No unsafe broader merge was added without description/location evidence.

Thirty official URLs were independently fetched with identified GETs, robots checks, public-target validation, bounded bodies and no redirects: **24/30 HTTP 200 with expected title**; **6/30 unverified redirects**, three Cloudflare and three Intrinsic. These six are not proven broken links. All 24 readable pages contained expected employer text; **18/24** contained the literal expected location; six readable pages had unverified literal location; the six redirects were not assessed. No application form was submitted or acceptance tested.

Population remains concentrated: Anthropic-associated canonical records 738/4,245 (17.39%), Cloudflare543 and Canonical321. Company association from an exact alias does not make an aggregator record employer-verified. Scope is broader than Phase 2 but still strongly technological and not representative of the European job market.

## Boundaries

No corpus-wide precision/recall, semantic title/location/employer consistency rate, freshness annotation accuracy or remote misclassification rate can be claimed from this inspection. Offline predicates establish implementation behavior; external ground truth remains unverified. Zero strict recent searches, missing dates, feed delays (Remotive24h/Jobicy3h), Jobicy seven-day feed window, country-unknown city records, conservative duplicates and capped feeds are real coverage limits. Academic/research portals remain manual or pending reviewed-feed integration.
