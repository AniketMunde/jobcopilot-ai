# Provider access policy and enforcement

Reviewed 2026-12-24. The [capability matrix](SOURCE_CAPABILITY_MATRIX.md) and [51-source structured review](PHASE2B_PROVIDER_REVIEW.json) distinguish documentation, intended-use permission, implementation and live evidence. Source status is not inferred from free jobseeker access. No contacts or partner requests were sent.

## Runtime boundary

- Application retrieval is GET-only with a fixed HTTPS hostname/path allowlist. Registry input selects a reviewed board token, never an arbitrary URL. No internal ATS interfaces, applications, credential guessing or restricted-site scraping.
- Greenhouse/Lever require official employer-to-board evidence before enablement. Employer countries/industries do not establish posting eligibility. Their public interfaces are used locally; no blanket right to publish employer descriptions is asserted.
- Ashby is blocked by configuration, connector and transport. Its [partner guidance](https://developers.ashbyhq.com/docs/integration-partners) remains the reason. No public API calls were made.
- Arbeitnow/Remotive remain optional. Jobicy and We Work Remotely were added only after their primary API/feed guidance supported the intended use and a bounded live read succeeded. Required source names/URLs survive canonical merging and appear in the UI.
- Browser redirects are not authorization. Runtime API redirects and audit-link redirects are not followed. Unverified/denied robots never cause a fallback to HTML or another host. Six application-link checks therefore remain unverified, rather than being labeled broken or successful.

The public [Jobicy guidance](https://jobicy.com/jobs-rss-feed) permits discovery products and attributed processing; paid direct-ATS links are unused. The [WWR feed guidance](https://weworkremotely.com/remote-job-rss-feed) permits feed use with backlink. Their timestamps remain source publication, not assumed employer-original publication. XML rejects DTD/entities/NUL and is processed under HTTP byte bounds. Expiry is preserved when explicitly supplied and excluded by search. Neither rolling-window absence nor failed refresh means closed.

## Resource, caching and retention controls

Transport enforces a global HTTP request/network deadline and a shared processed-byte budget (64 MiB by default, configurable 1–128), in addition to the 20 MiB per-response cap and 256 kB robots cap. Cached-envelope reads also consume the shared byte budget. Record scans, normalized candidates, pages, workers and per-source share are independently bounded. Normalization buffers are released when exhausted. Network/DNS cancellation remains cooperative; downstream catalog/scoring CPU is separately measured, not covered by the network deadline.

No-store/no-cache/private/max-age are respected for response caching. Local catalog history is separate application storage, not a response-cache freshness claim. Successful feed refresh minimums and provider attempt pacing persist across processes. Remotive's conservative client budget includes failed attempts (four per rolling day, at least 31 seconds apart); healthy cached responses remain readable without another request. Jobicy uses at least one-second spacing, stricter than its documented maximum. Arbeitnow/WWR use local hourly refresh minima. These client choices are not invented provider quotas.

No automatic destructive retention/deletion migration was introduced. Known closed/expired records are excluded; historical observations remain local, with source status visible. Old Jobicy records outside its discovery window need status revalidation before assuming current availability; implementing a scheduled status/retention job remains deferred. Disabling a source stops requests and does not erase the owner's saved history. Public multiuser or commercial redistribution would require a separate rights/retention review.

Opt-in research/link-audit commands add public-DNS checks and fixed request/size ceilings. They inspect configured public URLs, record redirects rather than following external ones, save no career-page HTML, and never enable registry entries automatically. DNS checks are an additional guard, not a claim of fully pinned DNS or a general-purpose URL proxy. No such URL-fetching route is exposed by FastAPI.

## Remaining integration plan

1. Review the 150 employer investigation dispositions. Prioritize readable official career pages with clear public ATS relationships; dynamic pages and external redirects need manual identity evidence. Never infer a board token from an employer name. GitLab's observed CRM board contained only prospect entries and is disabled.
2. Obtain appropriate account/partner permissions for Recruitee, Teamtailor, SmartRecruiters, Workable and tenant APIs before implementing readers. Posting/import APIs are not job-export grants. No unavailable credentials are treated as validated.
3. Pursue official employment-service feed agreements for BA/EURES/AMS/Swiss/UWV as applicable. Existing portal visibility or a publication API does not establish bulk export permission.
4. Investigate DAAD's officially linked PhDGermany RSS and institution-specific academic feeds: confirm current schema, intended reuse, caching/retention and rate policies, then perform a separately bounded live check. EURAXESS XML import support is not an export grant. Academic coverage remains a material gap.
5. Keep LinkedIn/Indeed/StepStone/XING/Wellfound/WTTJ/Remote OK manual-only or restricted until an approved read interface and terms are established. Do not substitute reverse-engineered endpoints or a scraping vendor.

Mandatory runtime dependencies are unchanged. The new advisory report finds 93 entries across nine packages; functional CI success is not a clean dependency-security result. Local access/upload protections remain required; authentication/isolation/public deployment are outside this phase.
