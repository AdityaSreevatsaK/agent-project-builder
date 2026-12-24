# AET current state and maintenance checkpoint

**Updated 24 December 2026** for the changes listed in the next section; the rest was **observed 20 December 2026**. Source baseline for that observation: [master after PR #67](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/2ebb4d85a5f7d58795684b288d7a2fe02a137682). This is a dated observation, not a live status service. Refresh Git, PR, CI and release state using [AGENTS.md](../AGENTS.md) before work. The 20 December review used remote GitHub source and history; no local checkout or target deployment access.

## Update: 24 December 2026

Baseline for this update: master at [78c82d8](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/78c82d808e78ad28ac0104367e6f1f3bd5c3f5ca). The changes below are **merged only**. No release or deployment was made or verified as part of this update.

| Change | Merged as | Post-merge CI |
| --- | --- | --- |
| [#72](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/72): generated-app protection is enforced by route and fails closed | [39c0a9b](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/39c0a9b4a5ad4d9534a24938c18cfec90bf16d6e) | [Run 51530496156](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51530496156): all five jobs passed |
| [#71](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/71): LlamaIndex RAG indexes every term of permitted passages | [78c82d8](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/78c82d808e78ad28ac0104367e6f1f3bd5c3f5ca) | [Run 51532830090](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/51532830090): all five jobs passed |

**Existing generated projects do not update themselves.** For #72, adopt the current `app/foundation.py` and add the `require_security_decision` dependency to the inference handler in `app/main.py`; see [existing projects](security/hardened-profile.md#enforcement-and-existing-projects). For #71, LlamaIndex RAG projects also need the current `app/retrieval.py`.

Open at the time of writing:

- [PR #68](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/68): TruffleHog secret-scanner version bump.
- [PR #70](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/70): GitHub Actions storage and retention.
- [Issue #50](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/issues/50): external production controls and validation gates.
- In progress: log-check coverage and SPDX licence metadata.

## Product and evolution

AET (Agentic Engineering Toolkit) began as a local-first generator with mock/Ollama and read-only Doctor. M4–M10 added demonstration, portable-provider and quality-kit assets; M11 refocused the active product on scaffolding. M12–M19 added LangGraph RAG, native Strands and LlamaIndex, shared app foundations, optional native cloud adapters, isolated tests and pilot protocols. November audit remediation (#51, #58, #60) strengthened RAG, security and reference-image supply chain. December #63–#67 added local Studio without replacing the CLI. Preserve historical packages and tests; they are maintenance/compatibility assets, not the active evaluation roadmap. AEA is an independent evaluation/regression library; optional evaluation of a generated app is a consumer relationship, not a mandatory runtime dependency.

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
| Local RAG | Merged; offline verified | Bounded JSONL, lexical retrieval and cache invalidation; LangGraph ingestion CLI; Studio ingestion/top-k UI and semantic retrieval not implemented |
| Hardened API and deployment preparation | Merged; reference verified | Optional tenant bearer auth, tenant corpora, process-local quotas, sanitized logs, target lock/digest tooling; not enterprise certification |
| Independent adoption, actual cloud inference, production deployment | Not verified | See issue #50 and adoption protocol; no measured productivity claim |

## Architecture and maintenance map

- Root setuptools package (packaging dependency, packaged templates and Studio assets): src/aet_scaffolder/{cli,registry,generator,validator}.py. Atomic staging and no-replace publication; read-only Doctor supports manifest-less legacy projects and is not a runtime probe.
- lifecycle.py is common to build and Studio. interpreters.py, processes.py and job_store.py handle trusted interpreter selection, owned execution and local status. studio.py serves loopback HTTP, packaged HTML/CSS/JS, bearer session and strict Host/Origin; managed_agent.py proxies fixed mock endpoints using a separate child token. provider_settings.py allows only schema-listed non-secret fields.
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

No GitHub release was listed at discovery. No target deployment was independently verified; deployment API inaccessible via current connector. Reference CI container is not an operational deployment. Check current run conclusions and artefact expiry rather than relying on historical evidence links.

## Actions maintenance

See [Actions housekeeping](testing/actions-housekeeping.md) for retention, verification and operational cleanup rules: 1 day for the legacy synthetic bundle, 7 days for test and diagnostic evidence, 14 days for resolved dependency versions and the weekly dependency audit, and 90 days for the reference-image SBOM. Housekeeping changes preserve required checks, all test execution, secret/advisory/compatibility checks and deployment preparation; no live provider calls or additional storage/compute purchases.

## Lessons and next work

- Windows concurrent pip failures led to sequential isolated installations; Windows atomic corpus swaps required narrow reader retries and repeated race testing. Preserve strict response/writer completion checks. See docs/testing.
- Reference image vulnerability checks found fixable Debian package CVEs; patched base packages and reverified image/SBOM/authentication. Do not extrapolate to target images.
- Branch reconciliation #67 required combining the non-overlapping managed-agent baseline and retesting final-head browser/CI. Never merge on superseded evidence.
- Studio keeps local trust explicit: no sandbox, no arbitrary commands, no secret collection, no automatic resume or overwrite; process-group containment does not survive every crash. Generated files remain after failure.
- Next: RAG configuration and safe ingestion, configurable tools/structured output, deployment profiles and additional templates/multi-agent composition. See [roadmap](roadmap.md). Keep external adoption and target readiness separate: authorised independent reviewer, live-provider budgets/credentials, actual identity/ingress/egress/distributed limits, target image and model-level red team remain outstanding.
- Maintain current-state record and owner-authorised private coordination records after material changes. Do not publish private evidence or sensitive paths.
