# Agent Project Builder: current state and maintenance checkpoint

**Updated 1 January 2027** for #81 to #83 and the HTTP input and access log fixes; **updated 25 December 2026** for the other changes listed in the next section and the statements below that cite #77; the rest was **observed 20 December 2026**. Source baseline for that observation: [master after PR #67](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/2ebb4d85a5f7d58795684b288d7a2fe02a137682). This is a dated observation, not a live status service. Refresh Git, PR, CI and release state using [AGENTS.md](../AGENTS.md) before work. The 20 December review used remote GitHub source and history; no local checkout or target deployment access.

## Update: 24 December 2026 to 1 January 2027

Baseline for this update: master at [3abe3b2](https://github.com/AdityaSreevatsaK/agent-project-builder/commit/3abe3b2ba9b6b7f39051ad4d4e05b9a7dce31561). The changes below are **merged only**. No release, deployment or live-provider check was made or verified as part of this update.

| Change | Merged as | Post-merge CI |
| --- | --- | --- |
| [#72](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/72): generated-app protection is enforced by route and fails closed | [39c0a9b](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/39c0a9b4a5ad4d9534a24938c18cfec90bf16d6e) | [Run 51530496156](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51530496156): all five jobs passed |
| [#71](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/71): LlamaIndex RAG indexes every term of permitted passages | [78c82d8](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/78c82d808e78ad28ac0104367e6f1f3bd5c3f5ca) | [Run 51532830090](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51532830090): all five jobs passed |
| [#68](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/68): TruffleHog secret scanner updated to 3.100.2 | [a50518a](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/a50518aedb100fb98111598252a2210f35cecadb) | [Run 51556483974](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51556483974): all five jobs passed |
| [#70](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/70): shorter GitHub Actions retention and less redundant storage | [fe5b186](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/fe5b186b19dd826a1523d87eb6b8b195c5971e60) | [Run 51559235082](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51559235082): all five jobs passed |
| [#74](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/74): SPDX licence metadata in all packages and templates | [dfdfc83](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/dfdfc83e7b312f52b0bd3e22c0caafcf57358ab5) | [Run 51564653365](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51564653365): all five jobs passed |
| [#73](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/73): December fixes recorded and setup guidance corrected | [4e9576e](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/4e9576e15c7c005f42f8c9b3f7fd43a8b11d9d36) | [Run 51643605951](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51643605951): all five jobs passed; [secret scan](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51643605895) passed |
| [#75](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/75): secret checks search all logs, and the LlamaIndex keyword logger is silenced | [dfb41a0](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/dfb41a066531058d2a4036a991e3abefe97d4af5) | [Run 51645932970](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51645932970): all five jobs passed; [secret scan](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51645932990) passed |
| [#76](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/76): #73 and #75 recorded as merged, and the audit finding confirmed | [d74a19e](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/d74a19e2162cb6dec8af570fd2af6c787745a281) | [Run 51745650560](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51745650560): all five jobs passed; [secret scan](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51745650549) passed |
| [#77](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/77): RAG settings and safe document ingestion in Studio and `agentkit build` | [70cca7e](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/70cca7eb0d6f429dd8fe69a866faaa933d7aa09c) | [Run 51748084017](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51748084017): all five jobs passed; [secret scan](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51748083888) passed |
| [#78](https://github.com/AdityaSreevatsaK/agent-project-builder/pull/78): Studio RAG settings and document ingestion recorded as merged (documentation only) | [feab9f8](https://github.com/AdityaSreevatsaK/agent-project-builder/commit/feab9f8fdfea03c9294e520717215318c5b4bd0e) | [Run 51752536679](https://github.com/AdityaSreevatsaK/agent-project-builder/actions/runs/51752536679): passed |
| [#79](https://github.com/AdityaSreevatsaK/agent-project-builder/pull/79): product renamed to Agent Project Builder in documentation and displayed text | [1d89eae](https://github.com/AdityaSreevatsaK/agent-project-builder/commit/1d89eae30c7245e5c1fee931a4998e76f56e79ee) | [Run 51759154210](https://github.com/AdityaSreevatsaK/agent-project-builder/actions/runs/51759154210): passed |
| [#80](https://github.com/AdityaSreevatsaK/agent-project-builder/pull/80): release evidence consolidated and wording simplified (documentation only) | [7781d38](https://github.com/AdityaSreevatsaK/agent-project-builder/commit/7781d38ff3025937aae68cb5883400c9a834a420) | [Run 51762053699](https://github.com/AdityaSreevatsaK/agent-project-builder/actions/runs/51762053699): all five jobs passed |
| [#81](https://github.com/AdityaSreevatsaK/agent-project-builder/pull/81): references updated for the repository rename (documentation only) | [05914f1](https://github.com/AdityaSreevatsaK/agent-project-builder/commit/05914f13656cfa3ddd99c9302be265439b46169f) | [Run 51782670002](https://github.com/AdityaSreevatsaK/agent-project-builder/actions/runs/51782670002): all five jobs passed |
| [#82](https://github.com/AdityaSreevatsaK/agent-project-builder/pull/82): TruffleHog secret scanner updated to 3.101.0 | [3abe3b2](https://github.com/AdityaSreevatsaK/agent-project-builder/commit/3abe3b2ba9b6b7f39051ad4d4e05b9a7dce31561) | [Run 52816569405](https://github.com/AdityaSreevatsaK/agent-project-builder/actions/runs/52816569405): all five jobs passed |
| [#83](https://github.com/AdityaSreevatsaK/agent-project-builder/pull/83): projects built with your own documents use them by default | [f895164](https://github.com/AdityaSreevatsaK/agent-project-builder/commit/f895164482f95c2fc2dd2b4fa3534f1a962143d3) | [Run 53125925608](https://github.com/AdityaSreevatsaK/agent-project-builder/actions/runs/53125925608): all five jobs passed |

**Existing generated projects do not update themselves.** For #72, adopt the current `app/foundation.py` and add the `require_security_decision` dependency to the inference handler in `app/main.py`; see [existing projects](security/hardened-profile.md#enforcement-and-existing-projects). For the HTTP input and access log fixes below, adopt the current `app/foundation.py`. For #71 and #75, LlamaIndex RAG projects also need the current `app/retrieval.py`. RAG projects built with your own documents before the documents default changed still start with the sample: set `AET_KNOWLEDGE_PATH=data/documents.jsonl`, and `AET_TOP_K` to your chosen number, in the environment or in `.env`.

**RAG settings and documents (#77):** for `langgraph-rag` and `llamaindex-rag`, Studio and `agentkit build` can set the number of passages retrieved per question (top-k, 1 to 5) and use your own `.md` or `.txt` files. The [pull request CI](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51745987947) ran the Chromium workflow on Linux and Windows with Python 3.12, including two managed builds and an answer from an uploaded document. Limits, with details in the [Studio guide](studio/README.md#rag-settings-and-your-own-documents):

- **Mock-tested only:** this shows that retrieval works, not how well a live model would answer.
- **Size:** at most 200 passages of up to 600 characters, which is about 120 KB of ordinary text across all files.
- **Search:** matches only the letters a-z and the digits 0-9, so questions in other scripts find nothing.
- **Storage:** Studio holds the documents in memory until they are removed or replaced, or Studio closes. The generated project keeps their text in `data/documents.jsonl`, which its `.gitignore` and `.dockerignore` exclude by default. A copy of the whole folder still contains it.
- **Running a project by hand:** projects generated since the documents default changed (1 January 2027) use your documents and top-k by default, without a `.env`; `AET_KNOWLEDGE_PATH` and `AET_TOP_K` override them. If the documents file is missing, the app returns HTTP 503 instead of using the sample.

**HTTP input and access logs (1 January 2027, this change):** applies to all four templates, in local and hardened mode.

- **Logs:** uvicorn's access log, which recorded client addresses and query strings, is switched off however the app is started.
- **Invalid input:** `NaN` and lone surrogates return 422 instead of 503, and 422 replies no longer repeat the input.
- **Large bodies:** requests over 64 KiB return 413 without being read in full.

**Product renamed (25 December 2026):** Agentic Engineering Toolkit (AET) is now **Agent Project Builder**. Only the wording changed; see [ADR-0019](decisions/0019-agent-project-builder-name.md).

**Repository renamed (25 December 2026):** `agentic-engineering-toolkit` is now [`agent-project-builder`](https://github.com/AdityaSreevatsaK/agent-project-builder). GitHub redirects old links and clone addresses, so earlier records here keep them. The `agentkit` command, package names and `AET_` settings are unchanged.

Open at the time of writing:

- [Issue #50](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/issues/50): external production controls and validation gates.
- Dependency audit finding in `llamaindex-rag`, described below.

**Dependency audit:** the `dependency-vulnerability-audit` workflow, which is not a required check, failed in all four of its 24 December runs, on the pull requests for #70 ([51551176179](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51551176179), [51556599300](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51556599300)) and #74 ([51554889007](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51554889007), [51559288982](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51559288982)). Each time only the `llamaindex-rag` job failed, with "Found 1 known vulnerability in 1 package"; the other three templates passed. The last scheduled run on master, [50808878294](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/50808878294) on 21 December, passed.

- **Confirmed cause:** `dependency-audit.json` from run 51559288982 lists exactly one finding, Pillow 13.0.0 (CVE-2026-137940, GHSA-rr9w-vmjp-9cg9), with no fixed version recorded. The passing 21 December run resolved the same Pillow version. Whether generated projects are affected in practice has not been assessed.
- **Next step:** check whether Pillow 13.1.0 is on PyPI. Third-party advisory trackers name it as the first fixed version, but third-party reports from 22 and 23 December said it was not yet published there; PyPI itself has not been checked. Once it is available, upgrade `llamaindex-rag` and rerun the audit.

## Product and evolution

Agent Project Builder (AET) creates ready-to-run AI agent projects, with tests included. It began as a local-first generator with mock/Ollama and read-only Doctor. M4–M10 added demonstration, portable-provider and quality-kit assets; M11 refocused the active product on scaffolding. M12–M19 added LangGraph RAG, native Strands and LlamaIndex, shared app foundations, optional native cloud adapters, isolated tests and pilot protocols. November audit remediation (#51, #58, #60) strengthened RAG, security and reference-image supply chain. December #63–#67 added local Studio without replacing the CLI, and #77 added RAG settings and document ingestion to both. Preserve historical packages and tests; they are maintenance/compatibility assets, not the active evaluation roadmap. AEA is an independent evaluation/regression library; optional evaluation of a generated app is a consumer relationship, not a mandatory runtime dependency.

## Implementation and evidence

| Capability | State | Boundary |
| --- | --- | --- |
| Python package 0.8.0; agentkit list/new/doctor | Merged; offline verified | Python >=3.11 declared; CI verifies 3.11/3.12 Linux and Windows; atomic publish unsupported elsewhere |
| Four templates, 23 declared provider pairs | Merged; offline verified | LangGraph tool-agent and BM25 RAG; real offline Strands SDK tool loop; LlamaIndex keyword RAG. Mock everywhere, Ollama except Strands, optional OpenAI/Azure/Anthropic/Bedrock |
| Shared build/Studio lifecycle (#63) | Merged; offline verified | Plan, approval, generation, Doctor, optional mock venv/install/pip check/pytest/HTTP smoke |
| Journal and cancellation (#64) | Merged; offline verified | Last job only; interruption detection, owned subprocesses; no automatic resume; abrupt Linux termination may leave children |
| Interpreter and configuration selection (#65) | Merged; offline verified | Explicit trusted paths/opt-in PATH discovery; no automatic Python/model installation |
| Managed mock sessions (#66) | Merged; offline verified | Newest verified project in current process only; private authenticated loopback, 30-minute limit, no question journal; no arbitrary project execution |
| Cloud example fields (#67) | Merged; PR CI verified | Shared schema, CLI and dynamic browser fields, import/export; writes only .env.example, no credentials or paid inference; post-merge CI must be rechecked |
| Local RAG | Merged; offline verified | Bounded JSONL, lexical retrieval and cache invalidation; LangGraph ingestion CLI; top-k and document ingestion in Studio and `agentkit build` (#77), mock-tested only; semantic retrieval not implemented |
| Hardened API and deployment preparation | Merged; reference verified | Optional tenant bearer auth, tenant corpora, process-local quotas, sanitized logs, target lock/digest tooling; not enterprise certification |
| Independent adoption, actual cloud inference, production deployment | Not verified | See issue #50 and adoption protocol; no measured productivity claim |

## Architecture and maintenance map

- Root setuptools package (packaging dependency, packaged templates and Studio assets): src/aet_scaffolder/{cli,registry,generator,validator}.py. Atomic staging and no-replace publication; read-only Doctor supports manifest-less legacy projects and is not a runtime probe.
- lifecycle.py is common to build and Studio. interpreters.py, processes.py and job_store.py handle trusted interpreter selection, owned execution and local status. studio.py serves loopback HTTP, packaged HTML/CSS/JS, bearer session and strict Host/Origin; managed_agent.py proxies fixed mock endpoints using a separate child token. provider_settings.py allows only schema-listed non-secret fields. rag_corpus.py validates top-k and turns documents into bounded passages (#77).
- Each emitted app is independent: FastAPI/Pydantic settings, uvicorn, framework-native modules, optional provider extras, tests, README, Docker reference, own CI. No AET/AEA runtime dependency. Registry and per-template pyproject/config are authoritative for exact dependency ranges.
- See [deep dive](../PROJECT_DEEP_DIVE.md), [Studio guide](studio/README.md), [provider settings](provider-configuration.md), [security](security/hardened-profile.md), [reproducible deployment](reproducible-deployment.md), and [legacy assets](legacy-assets.md).

## Development and verification

Use an isolated Python environment; install the root package with python -m pip install -e . and pytest for root tests. Run python -m pytest tests -q. Use agentkit list --json to check combinations; agentkit build NAME --provision previews, --execute explicitly authorises writes/downloads. See the [beginner runbook](END_TO_END_RUNBOOK.md) for copy-paste Windows examples and the [detailed runbook](END_TO_END_RUNBOOK_DETAILED.md) for manual setup. Use fresh environments per generated app; use mock and synthetic data. See the actual ci.yml for tool pins and commands, scripts/isolated_install_smoke.py for isolation, scripts/studio_browser_smoke.py --managed for browser acceptance (Playwright/Chromium required), and scripts/prepare_deployment.py for lock/digest workflows.

Required gates: four Windows/Linux Python 3.11/3.12 smoke jobs and Ruff/mypy/Bandit quality; review final-head checks and resolved conversations. Existing CI also verifies standalone legacy wheels, 23-pair matrix, deep-event cases, Windows corpus races, four Docker reference apps, real isolated lifecycle and Chromium on both Python 3.12 legs. No live provider calls in default CI. Separate workflows cover dependency advisories, boundary versions, full-history secret scan, reference image lock/build/SBOM/CVE scan, and manually authorised live smoke.

| Evidence | Observed result |
| --- | --- |
| [PR #66 post-merge CI](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/49013671433) / [secret scan](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/49013671346) | Passed |
| [PR #67 final-head CI](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/49016321212) / [secret scan](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/49016321313) | Five jobs and both Chromium checks passed; merged at baseline above |
| [Reference image #60](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/46174887992) | Reference authentication, fixable High/Critical CVE gate and SBOM verified historically |
| [Issue #50](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/issues/50) | Open external deployment and independent validation gates |
| [PR #68](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/68) | Open dependency-scanner maintenance at discovery; not included in baseline |

Earlier release evidence is consolidated in the [15 November 2026 release evidence](release/release-evidence-2026-11-15.md) and the [M19 architecture review](release/architecture-review-m19.md). No GitHub release was listed at discovery. No target deployment was independently verified; deployment API inaccessible via current connector. Reference CI container is not an operational deployment. Check current run conclusions and artefact expiry rather than relying on historical evidence links.

## Actions maintenance

See [Actions housekeeping](testing/actions-housekeeping.md) for retention, verification and operational cleanup rules: 1 day for the legacy synthetic bundle, 7 days for test and diagnostic evidence, 14 days for resolved dependency versions and the weekly dependency audit, and 90 days for the reference-image SBOM. Housekeeping changes preserve required checks, all test execution, secret/advisory/compatibility checks and deployment preparation; no live provider calls or additional storage/compute purchases.

## Lessons and next work

- Windows concurrent pip failures led to sequential isolated installations; Windows atomic corpus swaps required narrow reader retries and repeated race testing. Preserve strict response/writer completion checks. See docs/testing.
- Reference image vulnerability checks found fixable Debian package CVEs; patched base packages and reverified image/SBOM/authentication. Do not extrapolate to target images.
- Branch reconciliation #67 required combining the non-overlapping managed-agent baseline and retesting final-head browser/CI. Never merge on superseded evidence.
- Studio keeps local trust explicit: no sandbox, no arbitrary commands, no secret collection, no automatic resume or overwrite; process-group containment does not survive every crash. Generated files remain after failure.
- Next, all planned only: configurable tools, then structured output, then deployment profiles and additional templates/multi-agent composition. See [roadmap](roadmap.md). Keep external adoption and target readiness separate: authorised independent reviewer, live-provider budgets/credentials, actual identity/ingress/egress/distributed limits, target image and model-level red team remain outstanding.
- Maintain current-state record and owner-authorised private coordination records after material changes. Do not publish private evidence or sensitive paths.
