# Phase 2B coverage, retrieval and performance audit

Observed 2026-12-24 UTC (review handover completed separately; original measurements retain their observation dates). This audit records implementation evidence and unmet goals; it does not claim production readiness. No Phase 3 work was started.

## Accepted baseline and scope

The actual checkout is `jobcopilot_ai_project_v5_2_quality_fix/jobcopilot_ai` inside the supplied workspace. Stage 0 inspected the repository, branch/history, clean working tree and the complete [Phase 1](PHASE1_BASELINE.md) and [Phase 2](PHASE2_OFFICIAL_DISCOVERY.md) audits before application edits. Starting commit was exactly `31cf5786e205fc33c2e826836766be3d36e36767` on `audit/phase2-official-job-discovery`. Draft [PR #2](https://github.com/AniketMunde/jobcopilot-ai/pull/2) is unmerged. A fresh `audit/phase2b-coverage-optimization` branch was created from that accepted commit. Main was not modified; no existing PR was merged.

Baseline `.venv-audit/Scripts/python.exe -m scripts.check`: compile, Ruff, dependency consistency and tracked-file safety exited0; **173 passed, 13 warnings in7.05s**. `scripts.smoke_local` returned API `/health`200 and Streamlit `/_stcore/health`200. No new blocking baseline failure was observed. Existing dependency debt was reviewed rather than interpreted as a clean security baseline.

The Phase 2 final-head [run50856467441](https://github.com/AniketMunde/jobcopilot-ai/actions/runs/50856467441) was rechecked: Ubuntu3.10 job156966626517, Ubuntu3.12 job156966626553, Windows3.12 job156966626519 and Windows3.10 job156966626715 were all successful. The advisory report job156966625900 was separate and nonblocking. Prior evidence is not silently relabeled as Phase2B verification.

Preserved architecture: FastAPI, Streamlit, local SQLite catalog/tracker, rule-based parsing, TF-IDF and optional local CPU models, sequential workflow, separately tested LangGraph builder and template drafts. No runtime dependency, model, scoring weight, calibration floor or cap was changed. No submission, messaging, unrestricted scraper, private API or public multiuser deployment was added. Personal CVs, credentials, owner databases and ignored files were preserved; only isolated evaluation data was created.

## Prioritized findings and root causes

| Priority / finding | Evidence and consequence | Disposition |
|---|---|---|
| High: equal source slices wasted capacity and truncated before relevance | Late151st relevant fixture was hidden behind150 unrelated records; other boards can exhaust or fail below quota | Adaptive resumable allocation; cheap safe predicates before full HTML parsing; regression tests |
| High: network search, candidate selection and display were coupled | Repeating a query required retrieval; final display cap could define the scoring pool | Separate sync, no-network catalog search, considered/scored/display limits and counters |
| High: catalog repeated ORM work | Controlled baseline cold SQL5N+2; per-job get/flush, repeated identity/URL parsing and observation loads dominate profile | Batched observations/version inserts, deferred flush, lazy identity index, unchanged-hash/projection reuse |
| High: unsupported sources could not justify broader coverage |150 candidates attempted but only98 readable; Ashby partner restriction persists; employment publication APIs are not read licenses | Fixed verified endpoints only; ten boards enabled;51-source inventory with blockers/manual links |
| High: strict recent European coverage remains poor | Germany AI/ML24h=0; DACH/NL data7d=0; Lever original dates unknown | Preserve null/future exclusion; explicit freshness modes and honest zero results; no invented dates |
| High: security/dependency debt remains | Fresh advisory report93 entries/nine packages | Report openly; no public deployment; coordinated graph/ML upgrades deferred |
| Medium: newly added source/query paths need defensive limits | XML/cursor/byte/pacing/duplicate-selection and unsafe URL cases | DTD/entity/NUL rejection, fixed pagination, global bytes, persisted attempts, validation and tests |
| Medium: source selection drift in catalog search | Both-scope search included feeds not selected; wildcard shortcut ignored explicit role/country/city filters | Exact feed restriction and structured-filter prefilter fixes with regression tests |
| Medium: metadata and identity remain incomplete |18/100 sample missing locations;17 unknown companies; one apparent cross-source duplicate survives conservative identity | Document missing evidence; do not broaden unsafe merges or fabricate fields |
| Medium: broad catalog searches exceed latency goal |10k wildcard p95=2.430s; some real multi-alias replay queries also>1s | Unmet target recorded; portable SQL projection retained without inaccurate universal subsecond claim |
| Low: checks walked private/runtime data trees | Audit-cache ACLs caused compile/Ruff traversal warnings despite exit0 | Compile every source subtree and exclude runtime `app/data` traversal explicitly; no code component disabled |

## Actual implementation

Greenhouse and Lever remain the official connector families. Five additional employer relationships were verified through literal official career evidence: Canonical, Palantir, Cloudflare, Intrinsic and N26. Eight GH/two Lever boards are enabled. A provisional GitLab `gitlabcrm` board returned22 prospect entries and zero vacancies and was disabled; no substitute ID was guessed. All Ashby entries remain hard-disabled. [Employer evidence](../sources/EMPLOYER_REGISTRY.md) lists all150 candidates and exact blockers. Geographic scopes contain only explicit country codes observed in bounded metadata, not corporate home-country inference; empty means unknown.

Arbeitnow and Remotive were revalidated; Jobicy and We Work Remotely were added with deterministic synthetic fixtures, attribution, source IDs/URLs, bounded parsing, publication provenance and partial diagnostics. All four had permitted live GET validation. Jobicy/WWR source publication is not employer-original evidence. WWR company remains unknown when absent. Jobicy cursor filters are retained; safe bounded server keyword pushdown includes all supported aliases and role overrides. Live keyword pushdown and EU Lever were not exercised. Research/academic feed implementation remains pending permission review; the official DAAD PhDGermany RSS is an observed next-step lead, not an enabled connector.

Source synchronization is CV-free. Catalog-only returns zero current HTTP requests and labels health as last recorded sync. A small additive `catalog_search_documents` table is backfilled in500-row batches under existing schema version1; tests preserve application rows and reject unknown future versions. No destructive migration/cleanup ran against owner data. Portable casefolded SQL `instr` filtering precedes exact phrase/location/time predicates; FTS5 was investigated/probed but is not required. Title evidence tiers and employer round-robin select a bounded scoring pool; legacy scoring then applies the final display limit. This selector has no validated accuracy gain.

Adaptive quota continuation reuses the same source buffer/pages/client without resetting request/deadline/byte limits. Defaults retain fair allocation, explicit source minimum,60% maximum share, bounded raw scans, pages and concurrency. The coverage experiment explicitly used100% max-share and larger budgets. Capped sources and unused capacity remain observable; normalized duplicates can still consume capacity. Older/cached/secondary observations cannot advance or roll back official verification improperly. Only complete uncached preferred-source snapshots can support absence; query exclusions/partial results cannot close jobs.

The UI adds source scope/feed/company/industry controls, countries/cities/remote eligibility, sync versus catalog-only, separate budgets, four freshness modes and24/48/72h/7/14/30d windows. Available mode disables its time control. Counts, persisted-health dates, empty reasons and partial warnings are visible. Existing CV upload/clear, drafts and tracker tests remain. API adds `/sources/sync` and `/catalog/search` alongside existing endpoints. Details: [budget contract](../discovery/RETRIEVAL_BUDGET_DESIGN.md), [catalog architecture](../discovery/CATALOG_SEARCH_ARCHITECTURE.md), [health contract](../SOURCE_HEALTH.md), [timestamp semantics](../sources/TIMESTAMP_SEMANTICS.md), [actual architecture](../ARCHITECTURE.md), [unchanged scoring limitations](../SCORING.md).

## Security and policy review

Production transport accepts fixed approved HTTPS provider endpoints only, no arbitrary employer/user URL fetch, no redirects and bounded responses. A shared decompressed byte budget includes cache/robots reads. XML rejects DTD/entities/NUL and bounds items; HTML becomes text; unsafe URLs and even empty userinfo are rejected. Request/page/raw/concurrency/deadline bounds remain. Native DNS/request cancellation is cooperative, not a hard full-pipeline deadline. Jobicy host pacing and Remotive rolling-day attempt history persist; cache-control restrictions and refresh intervals are honored. The source contract exposes restrictions/failed/partial/empty rather than suppressing them.

Opt-in research/link tools additionally validate public DNS targets, fixed registry inputs and bounded GETs. They do not prove DNS pinning or application acceptance. No restricted redirect, denied robots or partner policy was bypassed. [Provider policies](../sources/PROVIDER_ACCESS_POLICIES.md) and [51-source review](../sources/PHASE2B_PROVIDER_REVIEW.json) distinguish permission, implementation and live evidence. Recruitee now requires a documented career token; AMS/Swiss publication and EURAXESS import interfaces are not open discovery exports.

Phase1 upload cleanup/limits and loopback peer/Host/Origin checks remain tested. No CV leaves for job sources; Jobicy can receive explicit job-role terms only. No CV/query field enters the catalog. SQLite/cache/session contents remain unencrypted and dependent on OS permissions. Local guards are not authentication or isolation. No owner upload was removed. Existing tests cover temporary-CV cleanup on success/failure; malware scanning and public deployment remain outside scope.

Fresh command: `.venv-audit/Scripts/python.exe -m pip_audit --cache-dir app/data/phase2b_evaluation/audit_cache --format=json --output app/data/phase2b_evaluation/dependency_audit.json --progress-spinner off` exited1: **93 known advisory entries in9 installed packages**. Names/counts: langchain-core11, langgraph3, langgraph-checkpoint6, langgraph-sdk3, langsmith5, orjson8, Pillow43, pip12, pytest2. [Compact snapshot](dependencies/phase2b-py312.json) preserves IDs/fix versions. Prior Phase2 had88/nine; changed advisory data does not imply five dependencies were added or five exploitable paths proved. No runtime requirements changed. The sandbox network/cache attempt failed, then the authorized retry produced this report. CI advisories remain explicitly nonblocking, not hidden.

## Live and controlled measurements

[Live report](../evaluation/PHASE2B_LIVE_VALIDATION.md): one permitted bounded sync yielded4,312 raw,4,286 normalized,41 merged observations and4,245 unique records in33.074s;33 source requests,0 cache hits,3.277s catalog ingest. Thirteen of15 attempted sources were successful or valid empty; two feeds reached page caps. Official URLs2,173/4,245; original timestamps1,832/4,245. Source requests are distinct from the separate30-link audit. The original provisional eleven-board evidence is preserved; final configuration has ten boards. Canonical payload changes17 describe source resolution, not necessarily employer edits.

Realistic eligible counts: A Germany AI/ML24h0; B DACH/NL data7d0; C research7d0/30d1; D Germany robotics/embedded/CV available4; E Germany student/intern/graduate7d1; F explicit Europe remote72h0. WildcardG4,245 is coverage only, not relevance success.100 actual metadata rows were inspected across57 employer/company keys;30 independent official-page GETs yielded24 HTTP200+title,6 unverified redirects.24 readable pages contained employer text,18 contained literal location. Full country/category/freshness-stratified ground truth, remote correctness and semantic consistency remain unverified. A potential unmerged duplicate was explicitly recorded; the implemented identity check returning zero pairs is not claimed as zero leakage.

[Controlled benchmark](../evaluation/PHASE2B_PERFORMANCE_BENCHMARK.md) uses matching corpus hashes and separate temporary DBs, not nonidentical live runs.10k cold median76.994s->2.837s; warm42.241s->0.598s; selective p9550.162s->0.701s; wildcard2.430s fails the one-second goal. Warm-profile Python peak97,989,783->79,185,135bytes, not RSS/model RAM.50% cold-ingest reduction met at every size. The10k baseline's nonlinear slowdown/resource variation is retained, not generalized into universal speedup. Single synthetic workflow500 inputs/200 scored/40 displayed took0.918s, matching0.597s and AppTest0.359s; these are not real browser/transformer benchmarks.

## Exact reproducible verification

Windows11 build26300; CPython3.12.10 `.venv-audit`, CPython3.10.11 `.venv`. Controlled machine CPU:13th Gen Intel Core i5-13500H,12 cores/16 logical processors (read-only CIM query; installed RAM was not captured in displayed output). Tests isolate SQLite, clocks and public services and forbid external HTTP/sockets. CI installation/advisory tools need package/advisory network access; the test suite itself does not. No test/model downloads or credentials are required during tests.

| Command from repository root | Observed result |
|---|---|
| Baseline `.venv-audit/Scripts/python.exe -m scripts.check` | exit0;173 passed,13 warnings,7.05s |
| Final `.venv-audit/Scripts/python.exe -m scripts.check` | exit0;225 passed,13 warnings,6.32s; compile/Ruff/pip/safety passed |
| Final `.venv/Scripts/python.exe -m scripts.check` | exit0;225 passed,7 warnings,8.88s; compile/Ruff/pip/safety passed |
| `.venv-audit/Scripts/python.exe -m scripts.smoke_local` | exit0;API200,Streamlit200 |
| `.venv/Scripts/python.exe -m scripts.smoke_local` | exit0;API200,Streamlit200 |
| `.venv-audit/Scripts/python.exe -m pytest -q tests/test_phase2b.py` (earlier targeted run) |50 passed,7 warnings,3.43s;two later cases included in full225 |
| `python -m scripts.validate_phase2b --catalog-only --as-of 2026-12-24T22:42:00.999564Z --output app/data/phase2b_evaluation/catalog_scenarios_final.json` | exit0;4,245 persisted jobs;0 HTTP; final ten enabled; scenario counts above |
| `python -m scripts.investigate_employers --live --limit 170 --max-requests 400` | exit0 authorized run;150 attempts,318 requests,98 readable |
| `python -m scripts.validate_phase2b --live --links 30` | exit0 authorized run;results above |
| Controlled benchmarks / workflow profile | exit0;exact commands and all repeats in benchmark document |
| Fresh dependency advisory command above | exit1;93 entries/nine packages, not passed |

There are **52 additional deterministic cases** without weakening/removing the original173. Inline synthetic feed/scale fixtures are explicitly labeled. Coverage includes new feed schemas/XML/cursors, policy/rate/byte limits, adaptive redistribution/diversity/failure retention, late relevance, catalog-only no-network, additive projection migration, date boundaries/DST, aliases/countries/cities/remote, selected-feed isolation, role override, candidate/display separation, stale observations, safe URLs and API/Streamlit workflows. Existing tests retain upload cleanup, tracker data, drafts, model fallback and scoring characterization. Warnings are upstream deprecations, not silently filtered.

An initial full225 run emitted traversal warnings because externally owned audit-cache directories were under runtime `app/data`; it still exited0. The source-only traversal fix above was followed by the clean-output full checks recorded in the table. A metadata probe was correctly blocked by Arbeitnow's refresh interval; it was not bypassed. Sandbox live restrictions were not counted as provider policy denials. Final staged safety and hosted outcomes are recorded in the handover entry below.

## Before/after handover

| Measure | Accepted Phase2 | Phase2B observed |
|---|---|---|
| Employers investigated |48 candidates |150 attempted;98 readable |
| Enabled employer boards |5 |10 (30-50 goal unmet) |
| Live ATS families |2 |2;EU Lever unverified;Ashby restricted |
| Optional free feeds live checked |2 implemented optional;separate evidence limited |4:Arbeitnow,Remotive,Jobicy,WWR |
| Industry coverage |AI,technology,semiconductor,robotics concentrated |22 registry labels;6 enabled labels,still mostly technology/robotics |
| Country coverage |Not established as market coverage |18 explicit country codes observed;DE160,AT3,CH99,NL51;city-only unknowns retained |
| Unique live jobs |965 repeat sample |4,245 under larger/different scope;not paired recall |
| Realistic24h results |Not measured |Germany AI/ML0 |
| Realistic7d results |Not measured |Data0,research0,student/graduate1 |
| Source success |Five-board repeat succeeded |13/15 successful-or-empty;2 page-capped |
| Application-link checks |12/12 HTTP/title |24/30 HTTP/title;6 redirects unverified |
| Original timestamps |941/965 |1,832/4,245 |
| Live latency |38-116s nonidentical runs |33.074s different scope/budgets;no paired speedup |
| Controlled10k cold/warm ingest |76.994/42.241s |2.837/0.598s |
| Controlled10k search p95 |50.162s selective |0.701s selective;2.430s wildcard |
| Warm-profile Python peak |97,989,783bytes |79,185,135bytes;RSS unverified |
| Automated tests |173 |225 |
| Advisory entries/packages |88/9 |93/9;requirements unchanged |
| Hosted checks |Four matrix jobs successful at accepted head |See observed handover checks below |
| Branch |audit/phase2-official-job-discovery |audit/phase2b-coverage-optimization |
| Commit |31cf5786e205fc33c2e826836766be3d36e36767 |Implementation `f44378d89fd0c98b21db8744e902ca3659349881` |
| Draft PR |[#2](https://github.com/AniketMunde/jobcopilot-ai/pull/2) |[#3](https://github.com/AniketMunde/jobcopilot-ai/pull/3), draft against Phase2 |

## Acceptance and Phase3A recommendation

**VERIFIED:** original functionality/regressions, deterministic added cases, both local startup probes, four public feeds/two ATS, no-network search, exact predicates and controlled performance evidence.

**IMPLEMENTED:** broader reviewed registry, permitted feeds, adaptive retrieval, separated catalog search/selection, additive projection/batch ingestion, controls/diagnostics and honest source/scoring documentation.

**FAILED OR UNMET:**30-50 enabled-board goal; broad recent Germany/Europe coverage; universal subsecond search; fully balanced independently labeled quality audit; corpus-wide duplicate/metadata correctness; dependency remediation. Candidate URLs returning404/denied/blocked remain disabled leads, not failed production integrations.

**UNVERIFIED:** real local-transformer latency/RAM/relevance; EU Lever live; Jobicy keyword live filtering; work authorization; successful application acceptance; all unsupported/manual source permissions; full semantic/remote metadata truth and process-wide peak memory.

**DEFERRED:** permission-backed additional ATS/academic/public-employment feeds, coordinated dependency upgrades/authentication/isolation, broader identity/location evidence and separately scoped ranking evaluation. No Phase3A/3B implementation, training or recalibration occurred.

**NO-GO for production or claiming a broadly covered European recent-job product. Conditional GO for a separately approved, offline Phase3A evaluation project only:** freeze this measured discovery baseline, use consented/deidentified CV/job pairs with independent held-out relevance labels, report raw/calibrated legacy comparisons and keep discovery gaps/advisories explicit. That recommendation does not authorize beginning Phase3 here or enabling restricted sources.

## Hosted verification and review handover (2026-12-28 UTC)

Implementation commit: **`f44378d89fd0c98b21db8744e902ca3659349881`**. Draft [PR #3](https://github.com/AniketMunde/jobcopilot-ai/pull/3) targets `audit/phase2-official-job-discovery` at the accepted Phase2 commit, not main. Neither parent PR was merged. The implementation working tree was clean after commit/push; only this subsequent evidence update is documentation. Scoring, runtime requirements and original test files have no implementation diff.

Both the implementation [push run52286090983](https://github.com/AniketMunde/jobcopilot-ai/actions/runs/52286090983) and [PR run52286237606](https://github.com/AniketMunde/jobcopilot-ai/actions/runs/52286237606) completed successfully. All four push-job logs were inspected. [Structured CI evidence](PHASE2B_CI_RESULTS.json) preserves the observed filtered log lines and individual job links.

| Hosted environment | Job ID | Actual test summary | Startup probes |
|---|---:|---|---|
| Ubuntu Python3.10 |161697824704 |225 passed,7 warnings in4.83s |API200,Streamlit200 |
| Ubuntu Python3.12 |161697824363 |225 passed,13 warnings in5.59s |API200,Streamlit200 |
| Windows Python3.10 |161697823776 |225 passed,7 warnings in28.97s |API200,Streamlit200 |
| Windows Python3.12 |161697824446 |225 passed,13 warnings in26.31s |API200,Streamlit200 |

Compilation, Ruff, dependency consistency and tracked-file safety also passed in every matrix job. The hosted advisory log independently reported **93 known entries in9 packages**, actual step exit1; `continue-on-error` explains why that advisory job is green. This is not a clean dependency audit. [Advisory job](https://github.com/AniketMunde/jobcopilot-ai/actions/runs/52286090983/job/161697824475).

Final staged safety and whitespace checks exited0; all20 JSON files present before the CI-evidence addition parsed, and all local relative documentation links resolved. No personal CV, credentials, SQLite file, public raw response body or unauthorized description dataset was staged. Source/live measurements remain the dated2026-12-24 observations; CI does not refresh live vacancy or permission evidence. The final documentation head is verified through the current draft PR checks after this handover update; it does not alter implementation results above.
