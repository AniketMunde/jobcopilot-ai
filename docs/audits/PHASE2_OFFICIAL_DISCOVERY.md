# Phase 2 official discovery audit

Audit date: **2026-12-21**. Repository `AniketMunde/jobcopilot-ai`; branch `audit/phase2-official-job-discovery`, based on accepted Phase 1 commit `cd7cf34a7c6835243ac76328abb60e69cadac957`. No merge or commit to main. This phase preserves FastAPI, Streamlit, local optional models and the existing scoring algorithm.

## Stage 0 acceptance gate

The actual checkout is the nested `jobcopilot_ai_project_v5_2_quality_fix/jobcopilot_ai` directory, not its parent workspace. Phase 1 was on `audit/phase1-stabilization`; its draft [PR #1](https://github.com/AniketMunde/jobcopilot-ai/pull/1) remains separate. Phase 1 documentation, source/model/upload/API code, tests, dependencies and branch history were inspected before implementation.

The previously reported baseline of 80 passing tests did **not** reproduce unchanged: the first rerun observed **79 passed, 1 failed**. Berlin Startup Jobs performed a direct wall-clock cutoff in addition to shared freshness filtering; the fixed fixture clock and aged RSS record diverged. The focused fix removes the duplicate direct-clock cutoff and retains shared `is_fresh`. It was committed/pushed on the Phase 1 branch as `cd7cf34`, before creating this feature branch. Subsequent baseline: **80 passed, 11 warnings in 3.25 s**, compile/lint/pip/safety checks passed, API and Streamlit real-server health returned 200.

Hosted [Phase 1 push run 50807770051](https://github.com/AniketMunde/jobcopilot-ai/actions/runs/50807770051) was inspected: Windows 3.12 job 156797804715, Windows 3.10 job 156797805157, Ubuntu 3.10 job 156797805160 and Ubuntu 3.12 job 156797805209 all completed successfully. Dependency-report job 156797805128 also completed, but its audit step is advisory/nonblocking; workflow green does not mean dependencies have no known vulnerabilities.

No owner database, CV, credential file or legacy upload was inspected/removed/migrated for this phase. Tests/smokes use temporary databases; live evaluation uses a separate ignored evaluation database. Git staging was restricted to implementation, public registry/evidence, fixtures and documentation.

## Implemented changes and evidence

| Priority / finding | Root cause | Focused change and validation |
|---|---|---|
| P0 access-policy mismatch | A public Ashby endpoint was easy to mistake for authorization to aggregate | Current official [partner guidance](https://developers.ashbyhq.com/docs/integration-partners) explicitly does not support public-posting aggregation. Hard policy/config/transport gate; offline parser only, no live request. Restriction tests and visible diagnostics. |
| P1 default source provenance/coverage | Previous searches sampled aggregate feeds without verified employer relationships | Validated JSON registry: 48 investigated, five enabled proven boards. Greenhouse/global Lever live validated; EU Lever fixtures tested. Four official Greenhouse and one Lever board enabled; no guessed identifiers. |
| P1 ambiguous dates | Source creation/update/discovery could be confused with original publication | Separate original/last-published/update/first-seen/last-verified fields and provenance; unknown original dates fail verified mode. Lever creation never becomes publication. Synthetic fixtures plus 10 actual unknown dates all rejected. |
| P1 loss of source health/partial data | Serial legacy connector failures could discard earlier records or hide coverage | New bounded transport/engine retains healthy batches, reports 11 explicit statuses, handles 429/backoff/cache/robots/deadlines, and persists run diagnostics. Legacy path remains explicit and documented. |
| P1 false closure risk | Absence in incomplete/cached/failed snapshots is not removal evidence | Additive catalog migration; only complete uncached successful snapshots can mark stale. Default never closes. Optional two snapshots spanning 24 h; failures, board 404/410 and late workers cannot close jobs. Regression tests cover state transitions and tracker preservation. |
| P1 secondary-source authority | Aggregate observations could fail employer-scoped matching and overwrite official status/verification | Candidate index covers each record's employer, not just feed-level null ID. Secondary observations preserved without demoting/reactivating/reverifying official records. Official links preferred; adversarial merge/status tests. |
| P1 ambiguous identity | Similar titles/generic URLs could collapse distinct vacancies | Stable provider/employer IDs, explicit requisition conflict checks, compatible locations/workplace and exact evidence. No fuzzy title-only merging; distinct postings/requisitions/cities/reposts/tracking variants tested. |
| P2 repeated search during drafts/save | Live results could change between analysis and action | Canonical job IDs resolve persisted records; missing IDs 404. API test forbids the live pipeline while generating drafts/saving. Legacy pre-catalog IDs retain compatibility fallback. |
| P2 query/count correctness | Trailing AND was accepted; aliases normalized differently; duplicate removals counted twice | Strict OR-of-AND phrase grammar, shared alias normalization, clear invalid queries, single-count dedup metrics. Punctuation-aware skills, bilingual roles, employment/location/freshness regression tests. |
| P2 bounded parsing/performance | Repeated identity comparisons and full-page parsing despite quota | Candidate index plus early parsing caps; unrelated-record comparison count test. Large-catalog CPU/ORM cost remains measured and documented; no unsupported latency improvement claim. |

The UI adds minimal employer/source/freshness controls and source/count/verification indicators while preserving the previous workflow. Clear CV, upload cleanup, draft persistence, local-only API guards and previous assertions remain tested. Original fixture tests now intercept the new discovery service boundary as well as legacy search; connectors are exercised separately with deterministic fixtures, not disabled to obtain green tests.

No scoring weights, `_calibrate_fit` floors/bonuses/caps or model calibration were changed. The score remains an unvalidated heuristic index. [SCORING.md](../SCORING.md) retains exact formula, floor inflation/substring false-positive probes, duplicated fallback signal and unverified transformer inference limitations. No ranking relevance or hiring metric is invented.

## Reproducible local checks

Environment: AMD64 Windows build 26300; CPython **3.12.10** lightweight `.venv-audit`, CPython **3.10.11** existing optional-ML `.venv`. Tests explicitly disable local model loading/network downloads/tracing, isolate SQLite, set fixed clocks, and reject external HTTP/sockets. This validates fallback behavior, not real transformer inference.

Commands from the repository root:

```powershell
.venv-audit/Scripts/python.exe -m scripts.check
.venv-audit/Scripts/python.exe -m scripts.smoke_local
.venv/Scripts/python.exe -m scripts.check
.venv/Scripts/python.exe -m scripts.smoke_local
git diff --check
git diff --cached --check
```

`scripts.check` executes, in order, `compileall -q app scripts tests`, `ruff check app scripts tests`, `pip check`, `scripts.safety_check`, then `pytest -q`. It fails fast. Safety checks cover tracked files and limited credential patterns, now including JSON; they are not a complete secret scanner. No new runtime dependency was introduced.

Observed intermediate full run: **170 passed, 13 warnings in 5.33 s** on 3.12. Then complete check commands on both environments: **170 passed, 13 warnings in 22.61 s** (3.12) and **170 passed, 7 warnings in 31.47 s** (3.10); compile/lint/pip/safety passed in each. Both environments' real smoke commands returned `api: GET /health -> 200` and `streamlit: GET /_stcore/health -> 200`. These are liveness probes, not live-search/model tests. AppTest and TestClient separately exercise UI/API functionality.

Additional final schema/alias/explicit-policy/URL-credential regression checks were added after those runs; final results and hosted CI are recorded in the handover appendix below. Earlier development runs included a trailing-AND parser failure (fixed and regressed) and a test URL incorrectly using a legitimate employer subdomain (fixture corrected to an unrelated domain; validation was not weakened).

Warnings come from upstream FastAPI/Starlette telemetry/test-client deprecations, SWIG types, and legacy SQLAlchemy `datetime.utcnow` defaults on 3.12. They remain visible; no blanket warning suppression was added.

## Live baseline and limits

[Detailed live evaluation](../evaluation/PHASE2_LIVE_VALIDATION.md) and committed sanitized JSON separate actual observations from synthetic fixtures. Initial sandbox network failure was retried with authorized network access; no provider-denial bypass. Actual first pass retrieved 942 unique Greenhouse listings; second pass added 24 Lever records. Repeat returned 965 total (source snapshots changed), 965/965 official links, 941/965 explicit original dates and 24 unknown Lever originals. Twelve sampled official application pages returned 200 with matching titles. Independent source-page location content was assessable for five of 12 records and matched in all five; seven remain unverified. No obvious duplicate in the 12-record purposive review, but no corpus-wide duplicate precision/recall claim. A stratified 50-record metadata sample includes 10 unknown originals, all rejected by verified mode.

First traced retrieval: wall 87.9392 s, process CPU 84.75 s, Python allocation peak 80,986,694 bytes. Repeat traced first pass: 82.9648 s, CPU 75.9375 s, peak 82,381,368 bytes. Untraced passes varied to 115.950 s. These exclude models/process RSS/application acceptance. Cache behavior was actually measured (mostly uncached Greenhouse responses, valid Lever cache reuse), not assumed. Network budgets do not bound later catalog/filter/ranking CPU. Native request cancellation is cooperative; late workers cannot write catalog changes. Larger catalogs/concurrent API writes and default-budget latency remain performance work.

## Dependency exposure review

No dependency installation/upgrades were made for Phase 2. Last recorded Phase 1 advisory snapshots, re-inspected here: lightweight environment **88 advisory entries across 9 packages**, existing ML environment **234 across 21**. Counts are snapshot observations, not a new network audit or unique CVE count. See [lightweight snapshot](dependencies/after-clean.json), [existing snapshot](dependencies/after-existing.json) and Phase 1 audit for exact entries/fix constraints.

Relevant debt includes langchain-core, langgraph/checkpoint/sdk, langsmith, orjson, Pillow and tooling; ML environment additionally contains torch/transformers and other vulnerable transitive versions. The graph builder remains installed/tested, but the normal path does not deserialize graph checkpoints, use graph persistence, remote tracing or external LLMs. New discovery uses stdlib JSON plus BeautifulSoup readable-text parsing, fixed public endpoints and bounded bytes; no new serializer or image processing is introduced. This reduces exposure to some listed paths, not proof advisories are harmless. Untrusted public JSON/HTML and existing CV parsers still deserve patching/review. Pillow fixed-major compatibility and coordinated graph/ML upgrades are deferred to a separate tested dependency change. The advisory CI job stays explicitly nonblocking; public deployment remains inappropriate.

## Acceptance and Phase 3 recommendation

- **VERIFIED:** original regressions retained, deterministic new connector/catalog/filter/API/UI tests, real local liveness smokes, actual Greenhouse and global Lever retrieval, persisted stable IDs, migration preserving tracker rows, explicit unknown-date filtering, health/status/removal safeguards.
- **IMPLEMENTED:** reviewed registry, provenance schema, bounded employer-first retrieval, optional feed attribution, conservative dedup/catalog/versioning, canonical-ID API draft/save, minimal UI, docs/migration commands/opt-in evaluator.
- **FAILED / target unmet:** initial unchanged Phase 1 rerun (fixed before branching); first sandbox live attempt (environment); initial Lever robots check (subsequent legitimate attempt succeeded); 15 enabled boards/three live ATS not achieved. None is silently labeled success.
- **UNVERIFIED:** live Ashby/EU Lever/optional feeds/paid credentials, inaccessible employer investigations, seven independent location comparisons, comprehensive duplicate/location accuracy, work authorization, ranking quality, real transformer latency/RAM, process RSS and larger-catalog concurrency/performance.
- **DEFERRED:** Ashby partner feed/permission, additional authorized providers/boards, graph/ML dependency remediation, scoring calibration, broader frontend work, authentication/isolation/public deployment, scheduler, retention/scale review. Auto-applications and external messaging remain outside scope.

**NO-GO for declaring Phase 2 fully accepted or starting an unattended Phase 3 rollout.** The third-ATS access requirement and broader coverage remain blocked; significant dependency and performance limitations remain. **Conditional GO for separately scoped offline Phase 3 ranking research** using this frozen discovery baseline, consented/deidentified data and held-out relevance labels, with no live Ashby activation, calibration changes or production-readiness claim smuggled into this phase.

## Handover appendix

Final local `scripts.check` results after the schema/alias/policy/credential fixes:

| Environment | Result | Exact observed test summary |
|---|---|---|
| CPython 3.12.10 `.venv-audit` | compile/lint/pip/safety/tests all exit 0 | **173 passed, 13 warnings in 22.64 s** |
| CPython 3.10.11 `.venv` | compile/lint/pip/safety/tests all exit 0 | **173 passed, 7 warnings in 23.37 s** |

This is the original 80 tests plus 93 new deterministic cases. `git diff --check` and `git diff --cached --check` both exited 0. Real API/Streamlit smoke results above apply to both environments. A final UI wording correction removes the misleading ?fresh? heading from available/unknown-date results and labels fit as an index, with listing status visible; the two affected AppTest workflows were rerun separately: **2 passed, 9 warnings in 24.12 s**, followed by a successful Ruff check.

Historical live JSON deliberately retains the original initial-run `partial=false` flag even though Lever's restriction is visible in diagnostics. That aggregate-flag defect is fixed in final code and regression-tested; historical evidence is not rewritten to imply it was correct at observation time. No catalog source body, personal file, database or credentials are staged.

Implementation commit/PR and hosted checks are recorded in the subsequent handover entry. Main remains untouched and no PR is merged.


### Hosted verification and review handover

Implementation commit: **`57566aa544d45ce95d4cabb595aaf087a558946e`**. Draft [PR #2](https://github.com/AniketMunde/jobcopilot-ai/pull/2) targets `audit/phase1-stabilization` because Phase 1 PR #1 remains unmerged. Branch is `audit/phase2-official-job-discovery`; working tree was clean after the implementation commit. Main was not modified and neither PR was merged.

Both implementation [push run 50855216359](https://github.com/AniketMunde/jobcopilot-ai/actions/runs/50855216359) and [PR run 50855265159](https://github.com/AniketMunde/jobcopilot-ai/actions/runs/50855265159) completed successfully. Push-job logs were inspected, not inferred from workflow configuration:

| Hosted check | Test result | Smoke result |
|---|---|---|
| Ubuntu Python 3.10, job 156962277577 | 173 passed, 7 warnings in 3.87 s | API 200, Streamlit 200 |
| Ubuntu Python 3.12, job 156962277477 | 173 passed, 13 warnings in 4.37 s | API 200, Streamlit 200 |
| Windows Python 3.10, job 156962277429 | 173 passed, 7 warnings in 13.86 s | API 200, Streamlit 200 |
| Windows Python 3.12, job 156962277366 | 173 passed, 13 warnings in 15.41 s | API 200, Streamlit 200 |

Compilation, Ruff, dependency consistency and tracked-file safety also passed. [Structured CI evidence](PHASE2_CI_RESULTS.json) preserves filtered log observations and links. The current hosted advisory audit independently reported **88 known vulnerabilities in 9 packages**, exit 1, with its configured nonblocking behavior; [artifact](https://github.com/AniketMunde/jobcopilot-ai/actions/runs/50855265159/artifacts/17459539883). This is explicitly not a clean dependency-security result.

All local documentation links resolved; committed evaluation JSON parsed and the stratified sample contained exactly 50 unique IDs. The handover evidence update is documentation only; implementation test results above refer to the exact implementation SHA, and the PR exposes checks for its latest head. Outstanding policy/coverage/performance/dependency limitations and Phase 3 NO-GO/conditional offline GO remain unchanged.
