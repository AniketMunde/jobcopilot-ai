# Employer registry: observed Phase 2B coverage

Checked 2026-12-24. The registry has **150 investigation candidates, 98 readable career pages and ten enabled job-bearing boards** (eight Greenhouse, two Lever). These are different denominators. The bounded investigation used 318 requests including robots and allowed same-site redirects; 52 candidates were not readable under these constraints. Reading a career page does not grant aggregation rights. All unsupported employers remain disabled. The target of 30-50 enabled boards is **unmet**.

Machine evidence: [career investigation](../evaluation/PHASE2B_EMPLOYER_INVESTIGATION.json), [actual sync](../evaluation/PHASE2B_LIVE_RESULTS.json), [registry](../../config/company_registry.json). No raw pages or job descriptions are committed. Candidate career URLs that returned 404 remain investigation leads, not verified integrations.

## Enabled identities and evidence

Each enabled entry requires a stable ID, official domain/career URL, literal employer-to-board evidence, matching provider/board ID, policy evidence and verification date. Geographic scopes below contain only explicit country codes observed in the bounded live metadata; city-only/remote text is not converted into countries. Empty scope means unknown, not global. Industry labels are administrative registry classifications, not a standardized market taxonomy.

| Employer | Provider / board | Industry | Observed explicit countries | Official identity evidence |
|---|---|---|---|---|
| Anthropic | greenhouse / `anthropic` | AI | CA, CH, DE, ES, FR, GB, IE, IT, US | [career evidence](https://www.anthropic.com/careers/jobs); [observed board](https://job-boards.greenhouse.io/anthropic/jobs/4980436008) |
| Tenstorrent | greenhouse / `tenstorrent` | semiconductor | CA, CH, DE, ES, GB, PL, US | [career evidence](https://tenstorrent.com/careers); [observed board](https://job-boards.greenhouse.io/tenstorrent/jobs/5309734007) |
| Monzo | greenhouse / `monzo` | European technology | GB | [career evidence](https://monzo.com/careers); [observed board](https://job-boards.greenhouse.io/monzo) |
| ANYbotics | lever / `anybotics` | robotics | CH, US | [career evidence](https://www.anybotics.com/about-us/careers/); [observed board](https://jobs.lever.co/anybotics/a9b799c5-61d9-41a2-a093-9529edcd9bd4) |
| Contentful | greenhouse / `contentful` | European technology | DE, FR, GB, NL | [career evidence](https://www.contentful.com/careers/); [observed board](https://job-boards.greenhouse.io/contentful/jobs/8356206) |
| Canonical | greenhouse / `canonical` | European technology | CA, GB | [career evidence](https://canonical.com/careers); [observed board](https://job-boards.greenhouse.io/canonical) |
| Palantir | lever / `palantir` | AI | CA, DE, ES, FR, GB, PL | [career evidence](https://www.palantir.com/careers/); [observed board](https://jobs.lever.co/palantir) |
| Cloudflare | greenhouse / `cloudflare` | technology | unknown | [career evidence](https://www.cloudflare.com/careers/jobs/); [observed board](https://boards.greenhouse.io/cloudflare) |
| Intrinsic | greenhouse / `intrinsicrobotics` | robotics | unknown | [career evidence](https://www.intrinsic.ai/careers); [observed board](https://boards.greenhouse.io/intrinsicrobotics) |
| N26 | greenhouse / `n26` | European software | unknown | [career evidence](https://n26.com/en-eu/careers); [observed board](https://boards.greenhouse.io/n26) |

The five additions are Canonical, Palantir, Cloudflare, Intrinsic and N26. N26 links a Greenhouse embed with `for=n26`; Intrinsic links `intrinsicrobotics`. These IDs were observed, not inferred from company names. Existing five identities were retained and their public source retrieval repeated. Policy evidence for public local reading: [Greenhouse](https://docs.greenhouse.io/job-board.html), [Lever](https://github.com/lever/postings-api). No general redistribution license is inferred.

GitLab career evidence linked `gitlabcrm`. A provisional validation returned 22 prospect entries and zero actual vacancies. It is now **disabled**; the live report preserves the provisional eleven-board configuration honestly. No alternate GitLab board was guessed. Shield AI exposed multiple subsidiary/provider relationships; ambiguity and Ashby restrictions prevent enabling it. Ashby identities including DeepL, Linear, LangChain, Cohere, Cerebras and Qonto remain restricted regardless of a public page.

## Investigation outcomes

| Outcome | Employers |
|---|---:|
| external_redirect_manual_review | 3 |
| http_403 | 2 |
| http_404 | 17 |
| inspected_public_career_page | 98 |
| request_or_policy_unverified | 10 |
| robots_denied | 2 |
| robots_unverified | 18 |

## All candidates

Every candidate below has an explicit status. `inspected_public_career_page` only means a readable page under the research policy; provider permission and identity can still be unresolved. Null verification dates in the JSON mean no approved live board verification. See the JSON for domain, aliases, policy URL, notes and closure policy.

| Employer / official search link | Industry | Enabled | Provider / literal board if known | Career investigation | Policy |
|---|---|---|---|---|---|
| [Apple](https://www.apple.com/careers/) | consumer hardware | no | manual / unknown | inspected_public_career_page | manual_only |
| [Google](https://www.google.com/about/careers/applications/) | AI and technology | no | manual / unknown | robots_denied | unverified |
| [Microsoft](https://careers.microsoft.com/) | AI and technology | no | manual / unknown | robots_unverified | unverified |
| [Amazon](https://www.amazon.jobs/) | cloud and technology | no | manual / unknown | external_redirect_manual_review | unverified |
| [NVIDIA](https://www.nvidia.com/en-us/about-nvidia/careers/) | semiconductor | no | manual / unknown | inspected_public_career_page | manual_only |
| [Siemens](https://www.siemens.com/global/en/company/jobs.html) | manufacturing | no | manual / unknown | inspected_public_career_page | manual_only |
| [Bosch](https://www.bosch.com/careers/) | manufacturing | no | manual / unknown | inspected_public_career_page | manual_only |
| [BMW](https://www.bmwgroup.jobs/) | automotive | no | manual / unknown | external_redirect_manual_review | unverified |
| [Mercedes-Benz](https://jobs.mercedes-benz.com/) | automotive | no | manual / unknown | inspected_public_career_page | manual_only |
| [SAP](https://jobs.sap.com/) | enterprise technology | no | manual / unknown | inspected_public_career_page | manual_only |
| [Infineon](https://www.infineon.com/careers/) | semiconductor | no | manual / unknown | request_or_policy_unverified | unverified |
| [DeepL](https://www.deepl.com/careers/) | AI | no | ashby / DeepL | inspected_public_career_page | restricted |
| [Mistral AI](https://mistral.ai/careers/) | AI | no | ashby / mistral.ai | inspected_public_career_page | restricted |
| [Helsing](https://helsing.ai/jobs) | AI and robotics | no | manual / unknown | robots_unverified | unverified |
| [Celonis](https://careers.celonis.com/) | European technology | no | manual / unknown | inspected_public_career_page | manual_only |
| [ABB](https://careers.abb/global/en) | robotics and manufacturing | no | manual / unknown | inspected_public_career_page | manual_only |
| [KUKA](https://www.kuka.com/en-de/careers) | robotics | no | manual / unknown | inspected_public_career_page | manual_only |
| [DLR](https://www.dlr.de/en/careers) | research | no | manual / unknown | inspected_public_career_page | manual_only |
| [DFKI](https://www.dfki.de/en/web/career) | AI research | no | manual / unknown | http_404 | unverified |
| [Fraunhofer](https://www.fraunhofer.de/en/jobs-and-career.html) | research | no | manual / unknown | inspected_public_career_page | manual_only |
| [Max Planck Society](https://www.mpg.de/jobboard) | research | no | manual / unknown | inspected_public_career_page | manual_only |
| [Technical University of Munich](https://www.tum.de/en/about-tum/careers-and-jobs) | university | no | manual / unknown | inspected_public_career_page | manual_only |
| [RWTH Aachen University](https://www.rwth-aachen.de/go/id/kbag/lidx/1) | university | no | manual / unknown | http_404 | unverified |
| [Karlsruhe Institute of Technology](https://www.pse.kit.edu/karriere) | university | no | manual / unknown | inspected_public_career_page | manual_only |
| [ETH Zurich](https://jobs.ethz.ch/) | university | no | manual / unknown | inspected_public_career_page | manual_only |
| [Heidelberg University](https://www.uni-heidelberg.de/en/university/working-at-heidelberg-university/job-market) | university | no | manual / unknown | http_404 | unverified |
| [Linear](https://linear.app/careers) | European technology | no | ashby / linear | inspected_public_career_page | restricted |
| [LangChain](https://www.langchain.com/careers) | AI | no | ashby / langchain | inspected_public_career_page | restricted |
| [ElevenLabs](https://elevenlabs.io/careers) | AI | no | manual / unknown | inspected_public_career_page | manual_only |
| [Synthesia](https://www.synthesia.io/careers) | AI | no | manual / unknown | inspected_public_career_page | manual_only |
| [Cohere](https://cohere.com/careers) | AI | no | ashby / cohere | inspected_public_career_page | restricted |
| [OpenAI](https://openai.com/careers/search/) | AI | no | ashby / openai | request_or_policy_unverified | restricted |
| [Anthropic](https://www.anthropic.com/careers/jobs) | AI | yes | greenhouse / anthropic | request_or_policy_unverified | public_read_local_only |
| [Graphcore](https://www.graphcore.ai/jobs) | semiconductor | no | manual / unknown | inspected_public_career_page | manual_only |
| [Tenstorrent](https://tenstorrent.com/careers) | semiconductor | yes | greenhouse / tenstorrent | robots_unverified | public_read_local_only |
| [Cerebras](https://www.cerebras.ai/open-positions) | semiconductor | no | ashby / cerebras | inspected_public_career_page | restricted |
| [Spotify](https://www.lifeatspotify.com/jobs) | European technology | no | manual / unknown | inspected_public_career_page | manual_only |
| [Monzo](https://monzo.com/careers) | European technology | yes | greenhouse / monzo | inspected_public_career_page | public_read_local_only |
| [ANYbotics](https://www.anybotics.com/about-us/careers/) | robotics | yes | lever / anybotics | inspected_public_career_page | public_read_local_only |
| [Nuro](https://www.nuro.ai/careers) | robotics and automotive | no | manual / unknown | inspected_public_career_page | manual_only |
| [Contentful](https://www.contentful.com/careers/) | European technology | yes | greenhouse / contentful | robots_unverified | public_read_local_only |
| [Canonical](https://canonical.com/careers) | European technology | yes | greenhouse / canonical | inspected_public_career_page | public_read_local_only |
| [Datadog](https://careers.datadoghq.com/) | technology | no | manual / unknown | inspected_public_career_page | manual_only |
| [Palantir](https://www.palantir.com/careers/) | AI | yes | lever / palantir | inspected_public_career_page | public_read_local_only |
| [Qonto](https://qonto.com/en/careers) | European technology | no | ashby / qonto | inspected_public_career_page | restricted |
| [Personio](https://www.personio.com/about-personio/careers/) | European technology | no | manual / unknown | robots_unverified | unverified |
| [Cloudflare](https://www.cloudflare.com/careers/jobs/) | technology | yes | greenhouse / cloudflare | inspected_public_career_page | public_read_local_only |
| [Shield AI](https://shield.ai/careers/) | robotics | no | ashby / shield | inspected_public_career_page | restricted |
| [Aleph Alpha](https://aleph-alpha.com/careers/) | AI and technology | no | manual / unknown | http_404 | unverified |
| [Meta](https://www.metacareers.com/) | AI and technology | no | manual / unknown | inspected_public_career_page | manual_only |
| [IBM](https://www.ibm.com/careers) | AI and technology | no | manual / unknown | inspected_public_career_page | manual_only |
| [Salesforce](https://www.salesforce.com/company/careers/) | AI and technology | no | manual / unknown | inspected_public_career_page | manual_only |
| [Databricks](https://www.databricks.com/company/careers/open-positions) | AI and technology | no | manual / unknown | request_or_policy_unverified | unverified |
| [Snowflake](https://www.snowflake.com/en/careers/) | AI and technology | no | manual / unknown | http_404 | unverified |
| [Hugging Face](https://huggingface.co/join-us) | AI and technology | no | manual / unknown | inspected_public_career_page | manual_only |
| [AMD](https://careers.amd.com/) | semiconductor | no | manual / unknown | request_or_policy_unverified | unverified |
| [Intel](https://jobs.intel.com/) | semiconductor | no | manual / unknown | robots_unverified | unverified |
| [Qualcomm](https://careers.qualcomm.com/) | semiconductor | no | manual / unknown | robots_denied | unverified |
| [NXP](https://www.nxp.com/company/about-nxp/careers:CAREERS) | semiconductor | no | manual / unknown | inspected_public_career_page | manual_only |
| [ASML](https://www.asml.com/en/careers) | semiconductor | no | manual / unknown | inspected_public_career_page | manual_only |
| [Arm](https://careers.arm.com/) | semiconductor | no | manual / unknown | inspected_public_career_page | manual_only |
| [STMicroelectronics](https://www.st.com/content/st_com/en/about/careers.html) | semiconductor | no | manual / unknown | request_or_policy_unverified | unverified |
| [Texas Instruments](https://careers.ti.com/) | semiconductor | no | manual / unknown | robots_unverified | unverified |
| [Analog Devices](https://www.analog.com/en/our-company/careers.html) | semiconductor | no | manual / unknown | request_or_policy_unverified | unverified |
| [KLA](https://www.kla.com/careers) | semiconductor | no | manual / unknown | inspected_public_career_page | manual_only |
| [Volkswagen](https://www.volkswagen-karriere.de/en.html) | automotive | no | manual / unknown | inspected_public_career_page | manual_only |
| [Porsche](https://jobs.porsche.com/) | automotive | no | manual / unknown | inspected_public_career_page | manual_only |
| [Audi](https://www.audi.com/en/careers/) | automotive | no | manual / unknown | inspected_public_career_page | manual_only |
| [Continental](https://jobs.continental.com/) | automotive | no | manual / unknown | inspected_public_career_page | manual_only |
| [ZF](https://jobs.zf.com/) | automotive | no | manual / unknown | inspected_public_career_page | manual_only |
| [Schaeffler](https://jobs.schaeffler.com/) | automotive | no | manual / unknown | inspected_public_career_page | manual_only |
| [Valeo](https://www.valeo.com/en/career/) | automotive | no | manual / unknown | http_404 | unverified |
| [CARIAD](https://cariad.technology/de/en/careers.html) | automotive | no | manual / unknown | inspected_public_career_page | manual_only |
| [Mobileye](https://careers.mobileye.com/) | automotive | no | manual / unknown | inspected_public_career_page | manual_only |
| [Siemens Energy](https://jobs.siemens-energy.com/) | industrial engineering | no | manual / unknown | robots_unverified | unverified |
| [Schneider Electric](https://www.se.com/ww/en/about-us/careers/overview.jsp) | industrial engineering | no | manual / unknown | request_or_policy_unverified | unverified |
| [Festo](https://www.festo.com/group/en/cms/10171.htm) | industrial engineering | no | manual / unknown | robots_unverified | unverified |
| [Beckhoff](https://www.beckhoff.com/en-en/company/job-opportunities/) | industrial engineering | no | manual / unknown | inspected_public_career_page | manual_only |
| [Phoenix Contact](https://www.phoenixcontact.com/en-pc/career) | industrial engineering | no | manual / unknown | robots_unverified | unverified |
| [TRUMPF](https://www.trumpf.com/en_INT/career/) | industrial engineering | no | manual / unknown | http_404 | unverified |
| [Zeiss](https://www.zeiss.com/corporate/en/careers.html) | industrial engineering | no | manual / unknown | http_404 | unverified |
| [Rohde & Schwarz](https://www.rohde-schwarz.com/career/) | industrial engineering | no | manual / unknown | inspected_public_career_page | manual_only |
| [Honeywell](https://careers.honeywell.com/) | industrial engineering | no | manual / unknown | robots_unverified | unverified |
| [Agile Robots](https://www.agile-robots.com/en/career/) | robotics | no | manual / unknown | inspected_public_career_page | manual_only |
| [NEURA Robotics](https://neura-robotics.com/careers/) | robotics | no | manual / unknown | inspected_public_career_page | manual_only |
| [Universal Robots](https://www.universal-robots.com/careers/) | robotics | no | manual / unknown | inspected_public_career_page | manual_only |
| [Boston Dynamics](https://bostondynamics.com/careers/) | robotics | no | manual / unknown | inspected_public_career_page | manual_only |
| [Intrinsic](https://www.intrinsic.ai/careers) | robotics | yes | greenhouse / intrinsicrobotics | inspected_public_career_page | public_read_local_only |
| [Quantum Systems](https://quantum-systems.com/career/) | robotics | no | manual / unknown | inspected_public_career_page | manual_only |
| [Exotec](https://www.exotec.com/careers/) | robotics | no | manual / unknown | inspected_public_career_page | manual_only |
| [PAL Robotics](https://pal-robotics.com/careers/) | robotics | no | manual / unknown | inspected_public_career_page | manual_only |
| [Zalando](https://jobs.zalando.com/) | European software | no | manual / unknown | inspected_public_career_page | manual_only |
| [Delivery Hero](https://careers.deliveryhero.com/) | European software | no | manual / unknown | inspected_public_career_page | manual_only |
| [N26](https://n26.com/en-eu/careers) | European software | yes | greenhouse / n26 | inspected_public_career_page | public_read_local_only |
| [Revolut](https://www.revolut.com/careers/) | European software | no | manual / unknown | inspected_public_career_page | manual_only |
| [GitLab](https://about.gitlab.com/jobs/all-jobs/) | European software | no | greenhouse / gitlabcrm | inspected_public_career_page | manual_only |
| [JetBrains](https://www.jetbrains.com/careers/) | European software | no | manual / unknown | inspected_public_career_page | manual_only |
| [Elastic](https://jobs.elastic.co/) | European software | no | manual / unknown | inspected_public_career_page | manual_only |
| [commercetools](https://commercetools.com/careers) | European software | no | manual / unknown | inspected_public_career_page | manual_only |
| [TeamViewer](https://www.teamviewer.com/en/global/company/careers/) | European software | no | manual / unknown | request_or_policy_unverified | unverified |
| [Flix](https://www.flix.careers/) | European software | no | manual / unknown | inspected_public_career_page | manual_only |
| [Siemens Healthineers](https://jobs.siemens-healthineers.com/) | healthcare | no | manual / unknown | robots_unverified | unverified |
| [Philips](https://www.careers.philips.com/) | healthcare | no | manual / unknown | robots_unverified | unverified |
| [Roche](https://careers.roche.com/) | healthcare | no | manual / unknown | inspected_public_career_page | manual_only |
| [Bayer](https://www.bayer.com/en/career) | healthcare | no | manual / unknown | robots_unverified | unverified |
| [Merck](https://www.merckgroup.com/en/careers.html) | healthcare | no | manual / unknown | robots_unverified | unverified |
| [Medtronic](https://jobs.medtronic.com/) | healthcare | no | manual / unknown | request_or_policy_unverified | unverified |
| [B. Braun](https://www.bbraun.com/en/career.html) | healthcare | no | manual / unknown | inspected_public_career_page | manual_only |
| [Fresenius](https://www.fresenius.com/careers) | healthcare | no | manual / unknown | inspected_public_career_page | manual_only |
| [BioNTech](https://www.biontech.com/int/en/home/careers.html) | healthcare | no | manual / unknown | inspected_public_career_page | manual_only |
| [Boehringer Ingelheim](https://careers.boehringer-ingelheim.com/) | healthcare | no | manual / unknown | robots_unverified | unverified |
| [Corti](https://corti.ai/careers) | healthcare | no | manual / unknown | inspected_public_career_page | manual_only |
| [Helmholtz](https://www.helmholtz.de/en/career/) | research | no | manual / unknown | inspected_public_career_page | manual_only |
| [Leibniz Association](https://www.leibniz-gemeinschaft.de/en/careers/jobs) | research | no | manual / unknown | inspected_public_career_page | manual_only |
| [Forschungszentrum Juelich](https://www.fz-juelich.de/en/careers) | research | no | manual / unknown | inspected_public_career_page | manual_only |
| [CERN](https://careers.cern/) | research | no | manual / unknown | inspected_public_career_page | manual_only |
| [EMBL](https://www.embl.org/jobs/) | research | no | manual / unknown | external_redirect_manual_review | unverified |
| [LMU Munich](https://www.lmu.de/en/about-lmu/working-at-lmu/) | university | no | manual / unknown | inspected_public_career_page | manual_only |
| [University of Tuebingen](https://uni-tuebingen.de/en/university/job-vacancies/) | university | no | manual / unknown | http_404 | unverified |
| [University of Stuttgart](https://www.uni-stuttgart.de/en/university/careers/) | university | no | manual / unknown | http_404 | unverified |
| [TU Berlin](https://www.tu.berlin/en/working-at-tu-berlin/job-vacancies) | university | no | manual / unknown | http_403 | unverified |
| [TU Dresden](https://tu-dresden.de/stellenausschreibung) | university | no | manual / unknown | inspected_public_career_page | manual_only |
| [University of Bonn](https://www.uni-bonn.de/en/university/working-at-the-university) | university | no | manual / unknown | inspected_public_career_page | manual_only |
| [University of Freiburg](https://uni-freiburg.de/university/jobs/) | university | no | manual / unknown | http_404 | unverified |
| [University of Leipzig](https://www.uni-leipzig.de/en/university/working-at-leipzig-university/job-opportunities) | university | no | manual / unknown | inspected_public_career_page | manual_only |
| [Saarland University](https://www.uni-saarland.de/en/administration/jobs.html) | university | no | manual / unknown | inspected_public_career_page | manual_only |
| [Hasso Plattner Institute](https://hpi.de/en/career.html) | university | no | manual / unknown | http_404 | unverified |
| [EPFL](https://www.epfl.ch/about/working/) | university | no | manual / unknown | inspected_public_career_page | manual_only |
| [TU Delft](https://www.tudelft.nl/en/about-tu-delft/working-at-tu-delft) | university | no | manual / unknown | inspected_public_career_page | manual_only |
| [Allianz](https://careers.allianz.com/) | finance and consulting | no | manual / unknown | inspected_public_career_page | manual_only |
| [Munich Re](https://www.munichre.com/en/careers.html) | finance and consulting | no | manual / unknown | inspected_public_career_page | manual_only |
| [Swiss Re](https://careers.swissre.com/) | finance and consulting | no | manual / unknown | inspected_public_career_page | manual_only |
| [Deutsche Bank](https://careers.db.com/) | finance and consulting | no | manual / unknown | inspected_public_career_page | manual_only |
| [Commerzbank](https://www.commerzbank.de/group/careers/) | finance and consulting | no | manual / unknown | inspected_public_career_page | manual_only |
| [ING](https://www.ing.jobs/) | finance and consulting | no | manual / unknown | robots_unverified | unverified |
| [Deutsche Boerse](https://careers.deutsche-boerse.com/) | finance and consulting | no | manual / unknown | inspected_public_career_page | manual_only |
| [Accenture](https://www.accenture.com/careers) | finance and consulting | no | manual / unknown | inspected_public_career_page | manual_only |
| [Deloitte](https://www.deloitte.com/de/de/careers.html) | finance and consulting | no | manual / unknown | inspected_public_career_page | manual_only |
| [PwC](https://www.pwc.de/en/careers.html) | finance and consulting | no | manual / unknown | http_404 | unverified |
| [Capgemini](https://www.capgemini.com/careers/) | finance and consulting | no | manual / unknown | inspected_public_career_page | manual_only |
| [Nexthink](https://www.nexthink.com/careers) | European SMEs and technology | no | manual / unknown | robots_unverified | unverified |
| [SAP LeanIX](https://www.leanix.net/en/company/careers) | European SMEs and technology | no | manual / unknown | http_404 | unverified |
| [Enpal](https://www.enpal.de/karriere) | European SMEs and technology | no | manual / unknown | http_404 | unverified |
| [GitGuardian](https://www.gitguardian.com/careers) | European SMEs and technology | no | manual / unknown | http_403 | unverified |
| [Isar Aerospace](https://www.isaraerospace.com/careers) | European SMEs and technology | no | manual / unknown | http_404 | unverified |
| [Blacklane](https://www.blacklane.com/en/career/) | European SMEs and technology | no | manual / unknown | inspected_public_career_page | manual_only |
| [sennder](https://www.sennder.com/careers) | European SMEs and technology | no | manual / unknown | http_404 | unverified |
| [Forto](https://forto.com/en/careers/) | European SMEs and technology | no | manual / unknown | inspected_public_career_page | manual_only |
| [Applied Intuition](https://www.appliedintuition.com/careers) | European SMEs and technology | no | ashby / applied | inspected_public_career_page | restricted |
| [Anduril](https://www.anduril.com/careers/) | European SMEs and technology | no | manual / unknown | inspected_public_career_page | manual_only |

## Remaining integration plan

1. Seek employer-provided exports or documented publication access for Personio/SmartRecruiters/Workable, then verify each employer relationship and reuse terms before implementing. Current Recruitee documentation requires a career-site token; do not resurrect anonymous examples.
2. Review the official DAAD PhDGermany RSS documented in its own PDF, including permission/rate/cache terms, then fixtures and a bounded live check. EURAXESS XML import is not a discovery export. Academic coverage remains a real gap.
3. Ask permitted employers/public employment services for licensed feeds or documented read credentials. AMS and Swiss job-publication interfaces do not establish read access.
4. Resolve robots/network/redirect/404 leads manually through official pages. Do not retry denied endpoints, invent identifiers or substitute private APIs. Ashby needs a separate approved partner integration.

This list is not European market coverage. Most enabled official jobs are from a small technology/robotics/semiconductor subset; finance, automotive, health, manufacturing and academic candidates are mostly manual. Scope remains local single-user discovery, without applications or recruiter contact.
