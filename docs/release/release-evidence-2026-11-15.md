# AET release evidence: 15 November 2026

> **Historical snapshot:** This record is anchored to commit `78a6dd6`, before the integrated security and deployment changes merged in [PR #51](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/51). Present-day `master` includes optional tenant authentication, RAG data isolation and build safeguards. The production approval, real-provider and independent-adoption limitations still apply. See [Issue #50](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/issues/50).

**Evidence cutoff:** 15 November 2026 (Asia/Kolkata). **Source commit:** [`78a6dd6`](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/commit/78a6dd601bb5dd948ec8086cab46b7e5dd676825). **Product:** AET Agent Project Scaffolder, v0.8.0. **Data:** synthetic only.

## Status

Working offline prototype, suitable for technical architecture review and for preparing a controlled, authorised, synthetic-data pilot. **Not suitable for production deployment.** A passing pipeline is not an approval by a technical owner or a security authority.

| Area | Status on 15 November 2026 | Boundary |
| --- | --- | --- |
| Scaffold/framework implementation | **Verified as a working offline prototype** | Generated applications, CLI/Doctor, independent installation and automated CI |
| Automated functional and negative-case quality | **Verified for the stated synthetic/mock scope** | See the evidence register below |
| Production/security/cloud suitability | **Not established** | Generated APIs are unauthenticated; keep them local and in controlled conditions |

### Not yet established

- **Approved reuse:** no authorised technical owner has reviewed and accepted AET for a specified use.
- **Measured impact:** a study protocol and analyser exist, but there are no valid human timing observations. Generation timings and CI duration do not measure developer time.
- **Usability for unfamiliar engineers:** no independent trial has been run. Author self-tests are preparation only.
- **Adoption by other teams:** none confirmed. Template counts, CI environments and repository activity are not evidence of adoption.

## What is built

- **One developer entry point:** `agentkit list`, `agentkit new` and read-only `agentkit doctor`, with declarative template/provider compatibility and safe, non-overwriting atomic publication.
- **Four self-contained application starters:** `tool-agent` (LangGraph deterministic synthetic order routing), `langgraph-rag` (BM25 lexical RAG), `strands-agent` (real Strands SDK loop with scripted mock model), and `llamaindex-rag` (native LlamaIndex keyword RAG). No shared AET runtime dependency is required by generated applications.
- **Configurable integration choices:** mock mode for every starter; Ollama where supported; optional framework-native OpenAI, Azure OpenAI, Anthropic and/or Bedrock integrations by template. Offline SDK fakes test configuration and constructor wiring; **no live hosted-provider inference is validated**.
- **Developer foundations:** per-template tests and CI, typed configuration, local FastAPI health/readiness endpoints, sanitised structured logging, bounded synthetic JSONL RAG files, non-root development Docker examples and Apache-2.0 distribution materials.
- **Clear boundary:** agent evaluation and regression scoring are separate concerns, not features of the AET scaffolder.

## Verified evidence register

Every number below is scoped to the cited execution. Counts across different environments are repetitions of tests, **not distinct use cases or human adopters**.

| Result | Measured evidence | Primary source and limits |
| --- | --- | --- |
| Latest merged `master` passes all protected CI checks | **5/5 successful:** Ruff/mypy/Bandit, Windows Python 3.11/3.12, Ubuntu Python 3.11/3.12 | [Post-merge run #43630438965](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/43630438965), at `78a6dd6` |
| Registry configurations are exercised offline | **23/23** declared template/provider pairs on each of **four** OS/Python legs, **92 environment-pair executions** | `comprehensive-matrix-*` artefacts in [run #43630438965](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/43630438965); configured cloud choices are forced to mock for the HTTP probes |
| Adversarial and concurrency acceptance passes | **716/716** synthetic scenarios per OS/Python leg, **2,864 environment-scenario executions** | `deep-event-*` JSON/CSV/manifest artefacts in the same run; bounded requests, not sustained load or full application-security assessment |
| Windows corpus-swap regression stress passes | **16/16** fresh Windows Python 3.12 trials: 8 LangGraph + 8 LlamaIndex | `corpus-race-stress-windows-2025-py3.12` artefact and [run logs](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/43630438965), using mock inference. An earlier intermittent failure motivated [PR #41](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/41) and [PR #42](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/42); these runs do not prove all races impossible |
| New generated projects genuinely install in separate environments | **Four independently installed/tested virtual environments on each of four legs**, **16 isolated installs** | `isolated-install-*` artefacts, per-app `pytest`, `pip check`, mock ASGI probes and `pip freeze` captured in [run #43630438965](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/43630438965) |
| Container examples build and answer local HTTP probes | **Four Docker images**, Ubuntu Python 3.11 job only | Log passes for all four template names in [run #43630438965](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/43630438965); loopback only, mock, dev images, not production deployment |
| Resolved third-party packages had no reported public advisories at scan time | Four Linux Python 3.12 resolved environments; **381 environment-specific third-party package entries, 0 advisories**, `pip check` 4/4 | [Dependency audit #43587760145](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/actions/runs/43587760145) and [dated security report](../testing/dependency-security-audit-2026-11-14.md). Repeated packages are counted per environment, eight local package entries are skipped; **not a security certification or perpetual clearance** |
| Source/packaging correctness and publication safety have regression evidence | Cross-platform CI and narrowly scoped direct Linux publication race fixture | [PR #37](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/37), [engineering notes](../testing/atomic-publication-docker-2026-11-14.md); filesystem/platform limitations remain |
| CI scheduling has been benchmarked without deleting tests | Linux isolated-install stage improved in one comparison: Ubuntu 3.11 **65.5s to 60.8s**, Ubuntu 3.12 **70.0s to 47.0s** | [PR #40](https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit/pull/40), [timing analysis](../testing/ci-efficiency-2026-11-14.md). Windows remains sequential, runner noise exists, **no measured overall workflow speed-up or human setup saving** |

**Evidence provenance:** GitHub workflow IDs, job names, source SHA and artefact names are supplied so reviewers can reproduce the classification. GitHub artefacts have finite retention; follow original runs before expiry. Test code and docs are in the public repository, but successful automation is not independent end-user acceptance.

## Risks, limitations and required controls

1. **Network / tenancy:** Generated APIs have no authentication or tenancy policy. Bind to `127.0.0.1`. Do not publish to public ingress or use customer datasets.
2. **Provider integrations:** SDK configuration and injected doubles establish wiring, not approved cloud deployment, identity permissions, retry behaviour under real service faults, billing limits or LLM answer quality.
3. **Retrieval and data access:** RAG is bounded lexical/keyword retrieval over synthetic local JSONL. It has no semantic vector search, document-level ACL, multi-tenant data separation or enterprise content governance.
4. **Supply chain:** Advisory checks are time- and environment-specific, currently Linux/Python 3.12; generated dependencies are version-ranged rather than a universal immutable lock, so future resolutions may differ. Re-audit before releases.
5. **Windows corpus race:** Writer and reader now use bounded Windows-specific transient-access retries, retaining strict failures on malformed data. The actual historical race has a plausible reader-side cause supported by post-#41 diagnostics, but no proof it can never recur. Preserve stress test and sanitised categorical failure fields.
6. **IP, permissions and privacy:** This is a public repository. Approval for organisational use, ownership/licensing review and permitted data handling are separate prerequisites, never inferred from the Apache licence.

## Follow-up work

| Task | Acceptance |
| --- | --- |
| Freeze a review baseline: commit or release candidate, CI run IDs, current limitations and all four template examples | Reproducible reviewed SHA, no hidden paid inference, green required CI |
| Run a **self-operated** Windows walkthrough in mock mode without WSL, using the [end-to-end runbook](../END_TO_END_RUNBOOK.md) | Generated RAG service starts; `/ask` works before and after a synthetic corpus change; all tests pass; observations labelled **author-run** |
| Run the [fresh-user walkthrough](fresh-user-walkthrough.md) with an independent engineer, using the [private observation form](reviewer-notes-template.md) | Genuine outcome recorded, including incomplete attempts and interventions |
| Run the [paired productivity study](../benchmarks/study_protocol.md) with authorised participants | Only supported, reviewed aggregates are reported |

The last two tasks depend on independent participants and are unscheduled. Do not add templates without a concrete usability defect or an approved adopter request.

**Record boundary:** No stakeholder approval, independent human trial, production certification, measured labour saving or cross-team adoption is asserted here. Update the register only from new verifiable evidence.
