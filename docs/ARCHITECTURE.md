# Architecture

## Agents

1. Resume Intelligence Agent — extracts profile, skills, roles, projects, education.
2. Job Search Agent — calls modular connectors and deduplicates jobs.
3. Job Understanding Agent — extracts required/preferred skills, seniority, experience and responsibilities.
4. Match Scoring Agent — combines skill overlap, semantic similarity, and experience fit.
5. Gap Analysis Agent — encoded in MatchResult: matched, weak, missing skills and explanation.
6. Resume Optimization Agent — generates truthful before/after suggestions using only CV content.
7. Application Agent — creates cover letter and LinkedIn message drafts.

## Why modular connectors?

Direct scraping of LinkedIn/Indeed is fragile and can violate platform terms. This project uses connector interfaces so production deployments can safely plug in approved APIs such as Apify actors, SerpAPI, Adzuna, or private job board partnerships.

## Scoring formula

```text
Fit = 45% skill_score + 35% semantic_score + 20% experience_score
```

This avoids basic ATS keyword counting while keeping the result explainable.

## Local performance

Default mode uses TF-IDF and rule-based extraction to run on a 12 GB laptop. Optional LLM providers can be added behind service interfaces without changing the product flow.
