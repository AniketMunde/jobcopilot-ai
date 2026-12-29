# Scoring baseline and limitations

Phase 2 and Phase 2B preserve this Phase 1 scoring baseline without changing calibration. Phase 2B adds a separate lightweight catalog candidate selector (title phrase evidence and employer round-robin) and separates candidates scored from results displayed. That selector has no validated relevance gain. Phase 1 changes explanations, deterministic fallback behavior and tests. None of these phases retunes the weights, thresholds, title bonuses, category floors or score cap in scoring.py.

## Actual formula

```text
raw_fit = 0.35*skills + 0.25*role + 0.15*experience
        + 0.15*reranker + 0.06*semantic + 0.04*education
fit = _calibrate_fit(raw_fit, ...)
```

The previous architecture formula (45/35/20) and model document formula (32/24/18/14/8/4) did not match the implementation. This document replaces those claims.

Skills combine required and preferred taxonomy terms equally. HIGH_SIGNAL skills receive weight 1.35; exact overlap receives full weight, fuzzy token-set matches at least 78 receive 0.55 weight. No parsed job skills produces a score of 62 rather than zero. Aliases may still count related skills separately.

Experience: unspecified job years gives 82; unknown CV years gives 68 or 55 depending on required years; sufficient years gives 100, otherwise ratio score with a 35 floor. Education defaults to 82 when job requirements are unspecified. These defaults provide positive scores without verified evidence.

Role uses cosine similarity plus 18 for each overlapping role group, capped at 100. Title alignment can add 8 for AI, 7 for engineering, 6 for analyst alignment, and another 6 for AI-resume/title hints.

## Existing calibration behavior

- AI-like titles plus at least 3 relevant CV skills: floor `74 + min(10, matched_count)`.
- Data-engineering-like titles plus at least 3 relevant CV skills: floor `70 + min(10, matched_count)`.
- Analyst/BI-like titles plus at least 3 relevant CV skills: same 70-based floor.
- Calibration receives exact **and fuzzy/weak** matches as matched_count.
- If semantic and reranker are both below 35 and calibration matched_count is at most 1, the result is capped at 58.
- Final score is clamped to 0–96 and rounded to two decimals.

These are product heuristics with no demonstrated statistical calibration. The sigmoid applied to cross-encoder logits is also not a validated CV/job-fit probability.

## Direct observed probes

With a controlled CV containing LLM, RAG and LangChain:

| Job title | Raw fit | Model signals | Matched count | Final |
|---|---:|---|---:|---:|
| AI Engineer | 20 | semantic 40, reranker 40 | 2 | 76 |
| AI Engineer | 20 | semantic 0, reranker 0 | 1 | 58 |
| Retail Manager | 20 | semantic 40, reranker 40 | 2 | 76 |

The first two were run directly before edits; all three are now characterization tests. The Retail example demonstrates that substring `ai` inside `retail` can activate AI calibration. These are synthetic mathematical probes, not measured application outcomes. Title boundary fixes and calibration removal need a separately reviewed scoring change with ranking fixtures/labels.

## Interpretation limits

- Fit is an index, not a probability, ATS result, likelihood of interview, or validated measure of candidate competence.
- A high floor can overwhelm poor job-specific evidence and experience mismatch.
- TF-IDF is fitted per query/job pair. In fallback, semantic and reranker are the same signal, counted twice in the blend.
- Description snippets, taxonomy aliases, fuzzy matches and truncation can distort overlap.
- Negation, mandatory versus optional skills, years ranges, unrelated numeric years and degree equivalence are heuristic.
- CV experience inference can confuse education/project dates with employment; its current-year fallback is hard-coded in legacy parsing.
- Single-character/short terms and substring role heuristics can create false positives. Punctuation-aware job skill extraction was fixed for C++/C#; full extraction quality is unmeasured.
- Career readiness percentages and fit buckets are also heuristics. Current-result skill counts describe only the fetched sample.
- Real BGE/MiniLM inference, RAM/latency and ranking quality remain unverified. No precision, recall, NDCG or applicant success metric is claimed.

A future scoring phase should use consented/deidentified CV/job pairs, labeled relevance, held-out ranking evaluation and explicit comparisons of raw versus calibrated scores. No new arbitrary threshold was introduced here.
