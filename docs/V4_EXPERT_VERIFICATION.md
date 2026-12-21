> Historical version notes. These claims are not Phase 1 audit evidence and may be superseded. See [the current audit](audits/PHASE1_BASELINE.md), [architecture](ARCHITECTURE.md) and [scoring limitations](SCORING.md).

# JobCopilot AI v4 Expert Verification

## Fixes made from user testing

1. **Resume Intelligence Agent improved**
   - Extracts skills by category instead of a flat weak list.
   - Detects quantified/action achievements.
   - Detects certifications and experience band.
   - Shows a human-readable UI plus raw JSON.

2. **Career Intelligence Agent improved**
   - No longer blindly ranks generic skills such as Excel first when better technical skills exist.
   - Separates top market skills, strategic missing skills, already-strong skills, skill categories, source mix, and score distribution.
   - Generates a recommendation based on the best matching job and repeated skill gaps.

3. **Application content improved**
   - Cover letter is more job-specific and includes responsibilities, matched skills, achievements, and honest growth gaps.
   - LinkedIn message is more recruiter-friendly.
   - Resume suggestions now include targeted summary, experience/project bullets, and an honest learning-gap warning.

4. **Experience-level filtering added**
   - UI filter: Any, 0-2 years, 2-3 years, 3-5 years, 5+ years.
   - Uses extracted job years when available and seniority words when years are not explicit.
   - Unknown jobs are not hidden because many job boards omit years.

5. **Clickable job URLs added**
   - Ranked jobs table now uses Streamlit LinkColumn.
   - Deep match page has an original job link.
   - Application tracker links are clickable.

## Remaining production limitations

- Google CSE, Adzuna, and Jooble keys are still required for strong real-time coverage.
- Direct LinkedIn/Indeed scraping is intentionally not included because it is not production-safe.
- The local model path is CPU-safe for 12GB RAM, but first model download needs internet and can take time.
- Generated resume suggestions remain honest and do not fabricate missing skills.

## Recommended next v5 upgrades

- Add Apify/BrightData optional connectors for LinkedIn, StepStone, Xing, and BerlinStartupJobs.
- Store search history and daily discovery snapshots.
- Add DOCX export for tailored resume and cover letter.
- Add recruiter CRM and application email reminders.
