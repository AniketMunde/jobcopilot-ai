# Employer registry investigation

Checked 2026-12-21. The source of truth is [config/company_registry.json](../../config/company_registry.json): **48 candidates investigated, 5 enabled (4 Greenhouse, 1 Lever), 3 Ashby relationships verified but restricted**. The requested 15 enabled boards across three ATS providers was not reached. Ashby public-posting aggregation is unsupported by its integration guidance; the remaining candidates lack an approved, verified board connection in this audit. No guessed identifiers were enabled.

Investigation means inspecting or attempting the official careers URL, not proving an API exists. Unavailable pages remain unverified. A null board ID does not assert that the employer has no ATS. Geographic scope is deliberately empty where no structured eligibility evidence was verified; a company's country is not a vacancy's eligibility. For manual-only records, the date records the investigation date, not approval of automated retrieval.

## Enabled relationship evidence

| Employer | Official origin of relationship | Observed provider URL | Retrieval evidence |
|---|---|---|---|
| Anthropic | [Official careers](https://www.anthropic.com/careers/jobs) | [Observed greenhouse board/post](https://job-boards.greenhouse.io/anthropic/jobs/4980436008) | Public documented GET; live listing retrieved 2026-12-21. |
| Tenstorrent | [Official careers](https://tenstorrent.com/careers) | [Observed greenhouse board/post](https://job-boards.greenhouse.io/tenstorrent/jobs/5309734007) | Public documented GET; live listing retrieved 2026-12-21. |
| Monzo | [Official careers](https://monzo.com/careers) | [Observed greenhouse board/post](https://job-boards.greenhouse.io/monzo) | Public documented GET; live listing retrieved 2026-12-21. |
| ANYbotics | [Official careers](https://www.anybotics.com/about-us/careers/) | [Observed lever board/post](https://jobs.lever.co/anybotics/a9b799c5-61d9-41a2-a093-9529edcd9bd4) | Public documented GET; live listing retrieved 2026-12-21. |
| Contentful | [Official careers](https://www.contentful.com/careers/) | [Observed greenhouse board/post](https://job-boards.greenhouse.io/contentful/jobs/8356206) | Public documented GET; live listing retrieved 2026-12-21. |

The official employer page's outgoing ATS link establishes identity. Provider documentation establishes the supported read interface; neither establishes a blanket licence to redistribute employer content. Robot checks and transport failures can still restrict an enabled board on a particular run. Lever initially failed its robots check, then succeeded in the next bounded run; no policy bypass was used.

## Full candidate disposition

All non-enabled records remain selectable for diagnostics/manual inspection, without authorizing retrieval. Exact aliases are validated for ambiguity; fuzzy company names never establish ownership.

| ID | Employer / official careers evidence | Industry | Provider / verified board | Status |
|---|---|---|---|---|
| `apple` | [Apple](https://www.apple.com/careers/) | consumer hardware | Unverified | manual_only |
| `google` | [Google](https://www.google.com/about/careers/applications/) | AI and technology | Unverified | manual_only |
| `microsoft` | [Microsoft](https://careers.microsoft.com/) | AI and technology | Unverified | manual_only |
| `amazon` | [Amazon](https://www.amazon.jobs/) | cloud and technology | Unverified | manual_only |
| `nvidia` | [NVIDIA](https://www.nvidia.com/en-us/about-nvidia/careers/) | semiconductor | Unverified | manual_only |
| `siemens` | [Siemens](https://www.siemens.com/global/en/company/jobs.html) | manufacturing | Unverified | manual_only |
| `bosch` | [Bosch](https://www.bosch.com/careers/) | manufacturing | Unverified | manual_only |
| `bmw` | [BMW](https://www.bmwgroup.jobs/) | automotive | Unverified | manual_only |
| `mercedes-benz` | [Mercedes-Benz](https://jobs.mercedes-benz.com/) | automotive | Unverified | manual_only |
| `sap` | [SAP](https://jobs.sap.com/) | enterprise technology | Unverified | manual_only |
| `infineon` | [Infineon](https://www.infineon.com/careers/) | semiconductor | Unverified | unverified |
| `deepl` | [DeepL](https://www.deepl.com/careers/) | AI | Unverified | manual_only |
| `mistral` | [Mistral AI](https://mistral.ai/careers/) | AI | ashby / `mistral.ai` | restricted |
| `helsing` | [Helsing](https://helsing.ai/jobs) | AI and robotics | Unverified | manual_only |
| `celonis` | [Celonis](https://careers.celonis.com/) | European technology | Unverified | manual_only |
| `abb` | [ABB](https://careers.abb/global/en) | robotics and manufacturing | Unverified | manual_only |
| `kuka` | [KUKA](https://www.kuka.com/en-de/careers) | robotics | Unverified | manual_only |
| `dlr` | [DLR](https://www.dlr.de/en/careers) | research | Unverified | manual_only |
| `dfki` | [DFKI](https://www.dfki.de/en/web/career) | AI research | Unverified | unverified |
| `fraunhofer` | [Fraunhofer](https://www.fraunhofer.de/en/jobs-and-career.html) | research | Unverified | manual_only |
| `max-planck` | [Max Planck Society](https://www.mpg.de/jobboard) | research | Unverified | manual_only |
| `tum` | [Technical University of Munich](https://www.tum.de/en/about-tum/careers-and-jobs) | university | Unverified | manual_only |
| `rwth` | [RWTH Aachen University](https://www.rwth-aachen.de/go/id/kbag/lidx/1) | university | Unverified | unverified |
| `kit` | [Karlsruhe Institute of Technology](https://www.pse.kit.edu/karriere) | university | Unverified | unverified |
| `eth` | [ETH Zurich](https://jobs.ethz.ch/) | university | Unverified | manual_only |
| `heidelberg` | [Heidelberg University](https://www.uni-heidelberg.de/en/university/working-at-heidelberg-university/job-market) | university | Unverified | unverified |
| `linear` | [Linear](https://linear.app/careers) | European technology | Unverified | manual_only |
| `langchain` | [LangChain](https://www.langchain.com/careers) | AI | Unverified | manual_only |
| `elevenlabs` | [ElevenLabs](https://elevenlabs.io/careers) | AI | Unverified | manual_only |
| `synthesia` | [Synthesia](https://www.synthesia.io/careers) | AI | Unverified | manual_only |
| `cohere` | [Cohere](https://cohere.com/careers) | AI | Unverified | manual_only |
| `openai` | [OpenAI](https://openai.com/careers/search/) | AI | ashby / `openai` | restricted |
| `anthropic` | [Anthropic](https://www.anthropic.com/careers/jobs) | AI | greenhouse / `anthropic` | Enabled: local public read |
| `graphcore` | [Graphcore](https://www.graphcore.ai/jobs) | semiconductor | Unverified | manual_only |
| `tenstorrent` | [Tenstorrent](https://tenstorrent.com/careers) | semiconductor | greenhouse / `tenstorrent` | Enabled: local public read |
| `cerebras` | [Cerebras](https://www.cerebras.ai/open-positions) | semiconductor | Unverified | manual_only |
| `spotify` | [Spotify](https://www.lifeatspotify.com/jobs) | European technology | Unverified | manual_only |
| `monzo` | [Monzo](https://monzo.com/careers) | European technology | greenhouse / `monzo` | Enabled: local public read |
| `anybotics` | [ANYbotics](https://www.anybotics.com/about-us/careers/) | robotics | lever / `anybotics` | Enabled: local public read |
| `nuro` | [Nuro](https://www.nuro.ai/careers) | robotics and automotive | Unverified | manual_only |
| `contentful` | [Contentful](https://www.contentful.com/careers/) | European technology | greenhouse / `contentful` | Enabled: local public read |
| `canonical` | [Canonical](https://canonical.com/careers) | European technology | Unverified | manual_only |
| `datadog` | [Datadog](https://careers.datadoghq.com/) | technology | Unverified | manual_only |
| `palantir` | [Palantir](https://www.palantir.com/careers/) | AI | Unverified | manual_only |
| `qonto` | [Qonto](https://qonto.com/en/careers) | European technology | Unverified | manual_only |
| `personio` | [Personio](https://www.personio.com/about-personio/careers/) | European technology | Unverified | manual_only |
| `cloudflare` | [Cloudflare](https://www.cloudflare.com/careers/jobs/) | technology | Unverified | manual_only |
| `shield` | [Shield AI](https://shield.ai/careers/) | robotics | ashby / `shield` | restricted |

## Registry changes

Use `COMPANY_REGISTRY_PATH` to supply a reviewed JSON file, or edit the checked-in registry and rerun tests. Each enabled entry requires a stable ID, official domain, careers URL, supported provider, observed board token/region, public-read policy, verification date, employer-domain evidence URL, observed ATS URL and provider policy reference. The validator rejects duplicate IDs, ambiguous aliases, duplicate enabled board identities and evidence/token mismatches. It cannot itself prove the historical outgoing link; a reviewer must inspect the referenced employer page.

An employer domain can differ from its careers domain while disabled (for example a separate recruitment brand). Enabling requires appropriate employer-domain evidence, rather than weakening verification to accept an unrelated page. No network lookups occur merely by loading the registry. Ashby cannot be enabled through configuration: a separately reviewed partner integration is deferred.

The global/EU Lever region chooses the documented API host; it does not imply residence, work authorization or vacancy geography. Default closure policy `never` avoids automatic closure from weak absence evidence. See [timestamp/status semantics](TIMESTAMP_SEMANTICS.md) and [source policy matrix](SOURCE_CAPABILITY_MATRIX.md).
