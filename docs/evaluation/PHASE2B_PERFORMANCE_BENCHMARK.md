# Phase 2B controlled performance benchmark

Environment: Windows 11 `10.0.26300`, CPython3.12.10 (`.venv-audit`), 13th Gen Intel Core i5-13500H (12 cores/16 logical processors), local SQLite, recorded 2026-12-24 UTC. No network, CV or transformer inference was used. Source/public data counts below are a separate experiment. Uninstrumented timing and instrumented profile/memory passes are separate.

## Comparable corpus and protocol

The accepted Phase 2 class implementation was loaded at commit `31cf5786e205fc33c2e826836766be3d36e36767` before application edits; its already-running process retained those imported classes/functions throughout the baseline run. No module reload was used. The same deterministic corpus generator (version1), prebuilt jobs, temporary SQLite setup and repeated operations were used afterward. Four SHA-256 corpus fingerprints match exactly in the before/after JSON. Baseline script was introduced for measurement before product edits; its final version retains the compatibility path for a catalog without `.search()`. To reproduce the old side, use a separate checkout at that exact commit with the benchmark helper supplied from this branch; do not overwrite the current working tree or owner database.

Synthetic corpus: 500/1,000/5,000/10,000 jobs, 25 synthetic employers, four title groups, fixed explicit Germany/date evidence, approximately720-character descriptions, unique source IDs/requisitions/URLs. Search query `Machine Learning Engineer` matches25% and returns100. Before scans/loads the full catalog, then applies the same eligibility predicate; afterward coarse SQL precedes exact checks. Selection ordering now deliberately uses evidence/diversity rather than first100; no ranking accuracy inference follows. Query `*` is measured separately.

Three independent temporary databases per size: cold insert then identical warm replay; medians below. Twenty warm searches per size; p95 is nearest-rank `ceil(0.95*N)`. SQLite statement count is cold-ingest statements only. Separate cProfile/tracemalloc pass measures Python allocated peak for warm replay, not RSS, cold peak, model memory or total system use. No unrelated live process timing was substituted. All individual repeats/fingerprints are retained: [before](PHASE2B_PERFORMANCE_BEFORE.json), [after](PHASE2B_PERFORMANCE_AFTER.json), [wildcard](PHASE2B_PERFORMANCE_WILDCARD.json).

## Results in seconds

| Records | Cold before | Cold after | Cold reduction | Warm before | Warm after | Selective search p95 before | After |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 500 | 0.469521 | 0.130734 | 72.16% | 0.342601 | 0.025558 | 0.208473 | 0.041102 |
| 1,000 | 0.953422 | 0.256631 | 73.08% | 0.705060 | 0.049470 | 0.425282 | 0.080568 |
| 5,000 | 4.803437 | 1.362681 | 71.63% | 3.623345 | 0.270274 | 2.106497 | 0.365048 |
| 10,000 | 76.994451 | 2.837005 | 96.32% | 42.240657 | 0.597820 | 50.162487 | 0.701130 |

| Records | Cold SQL statements before / after | Warm-profile Python peak bytes before / after |
|---:|---:|---:|
| 500 | 2,502 / 8 | 5,015,164 / 4,256,510 |
| 1,000 | 5,002 / 10 | 9,695,792 / 8,112,151 |
| 5,000 | 25,002 / 26 | 48,394,963 / 40,841,120 |
| 10,000 | 50,002 / 46 | 97,989,783 / 79,185,135 |

The >=50% cold-ingest reduction goal is met at all four sizes on this corpus. The 10k baseline has a pronounced nonlinear slowdown: cold repeats60.019/76.994/86.225s and warm37.386/42.241/48.844s. These are observed values, retained rather than discarded; OS/storage/resource variability limits generalization. The smaller-size improvements and SQL/profile evidence corroborate less per-record work, but the huge10k ratio is not a universal speed guarantee.

The one-second warm-search p95 goal is met for the selective synthetic query (0.701130s), **unmet for10k wildcard (2.429574s)**. Wildcard used one ingest repetition and twenty searches, with the same10k fingerprint. Real multi-alias catalog replays also sometimes exceeded one second on only4,245 records; see [live evidence](PHASE2B_LIVE_VALIDATION.md). These are explicit remaining scan/normalization costs, not hidden passing results.

Python allocated warm-profile peak at10k decreased from97,989,783 to79,185,135bytes (19.19%); no unacceptable increase appeared in this particular measurement. An intermediate implementation reached about137MB; avoiding unchanged projection rewrites/repeated copies reduced it. Cold ingestion peak/process RSS were not measured, so laptop-wide memory acceptance and real transformer RAM remain unverified.

## Root causes and focused changes

[Before profile](PHASE2B_PROFILE_BEFORE.txt) showed repeated ORM flush/get operations, identity-key generation and URL normalization dominating warm replay:20,002 flush calls,20,000 gets,20,000 identity-key computations, approximately30million calls under profiling. Its instrumented275s ingest includes heavy profiling/tracemalloc overhead and must not be compared to uninstrumented42.241s as the same measurement.

[After profile](PHASE2B_PROFILE_AFTER.txt) has two flush calls and about1.56million calls, with bounded batch reads and unchanged-hash reuse. Observation lookups are batched in500s, job versions bulk inserted, identity indexes built lazily, unchanged descriptions/search projections reused, and observation rows loaded in bulk for search. Additive indexes and a casefolded SQL projection avoid materializing all unrelated jobs. SQLite FTS5 was available locally but not required; portable phrase/alias and C++ boundary behavior remains exact after coarse filtering. No model/scoring formula changed.

## Separate source/workflow timings

Actual one-sync wall time33.074s for4,312raw/4,286normalized/4,245unique; catalogingest3.277s. Aggregate source network33.317s, JSONdecode0.206s, HTMLparse7.353s, normalization8.873s. Workers run concurrently; normalization includes HTML; these components overlap and must not be added as a wall-time decomposition. Native DNS/request cancellation is cooperative; the network deadline is not a hard fullCPU pipeline deadline. Phase2 live38-116s used different boards/budgets/cache state, so **no paired live speedup** is claimed.

[Single synthetic workflow profile](PHASE2B_WORKFLOW_PROFILE.json):500fixed candidates,200selected,40displayed, local TF-IDF only, network forbidden. Pipeline0.917538s; resume0.007921s; requirements0.311323s; matching0.596815s; template draft0.006948s; populated Streamlit AppTest0.359311s. Discovery was mocked with the fixed corpus; it is not live ingestion. AppTest measures server-side setup/result rendering, not browser paint/end-user latency. No before/after workflow comparison or relevance metric is implied.

## Reproduction

```powershell
python -m scripts.benchmark_discovery --label phase2b-local --sizes 500 1000 5000 10000 --repeats 3 --search-repeats 20 --output app/data/phase2b_evaluation/benchmark.json
python -m scripts.benchmark_discovery --label wildcard-local --sizes 10000 --repeats 1 --search-repeats 20 --query "*" --output app/data/phase2b_evaluation/wildcard-local.json
python -m scripts.profile_local_workflow
```

Benchmarks are not CI pass/fail latency thresholds. Run on an otherwise idle machine, keep corpora/versions/limits identical, retain individual repeats and report resource variation. Future work can investigate indexed token search with correctness-preserving fallback and pagination, but should not weaken exact filters or current candidate limits to meet timing.
