# Agent Project Builder: guidance for repository-aware coding agents

**Start here:** [PROJECT_DEEP_DIVE.md](PROJECT_DEEP_DIVE.md) is the comprehensive, source-grounded architecture and maintenance reference. It covers product objectives, the entire repository structure, four generated applications, 23 declared template/provider configurations, the CLI/generator/Doctor, framework-native model integrations, API contracts, RAG corpus rules, caching, security, CI evidence, extension procedures, limitations and troubleshooting. **Read the relevant sections before changing code.** The running source code and tests take precedence over explanatory prose.

## Project identity

- **Product:** Agent Project Builder, previously Agentic Engineering Toolkit (AET). It creates ready-to-run AI agent projects and is not an agent-evaluation platform. "AET" remains the short code in these documents and in settings and package names. The repository is `agent-project-builder`, renamed from `agentic-engineering-toolkit`.
- **CLI:** `agentkit list`, `agentkit new`, `agentkit doctor`, `agentkit build`, `agentkit studio`; tested Python 3.11/3.12 on Linux/Windows.
- **Templates:** `tool-agent`, `langgraph-rag`, `strands-agent`, `llamaindex-rag`. Choose only supported provider combinations from `src/aet_scaffolder/registry.py`.
- **Default:** deterministic local `mock`. Do not introduce paid inference, credentials, network requirements or real customer records into CI.
- **Generated applications:** each is a self-contained, independently installable Python project. AET must not become a required shared runtime dependency.
- **Separate project:** Agent Engineering Accelerator (AEA) owns agent evaluation, statistical regression and LLM judging. Keep AET's focus separate.
- **Status:** CI-verified offline engineering prototype and controlled-pilot candidate, not a security-certified production platform. No independently measured productivity savings or multi-team adoption claims.

## Mandatory session discovery and handover

Before substantial work, read this file, [current state](docs/CURRENT_STATE.md), the relevant deep-dive sections and source/test contracts. Refresh actual Git state, not the dated snapshot alone:

- In a local checkout inspect git status --short, git branch --show-current, git log -10 --oneline and relevant diffs; fetch remote refs without resetting or overwriting uncommitted work. In connector-only sessions inspect remote default/active refs and record local working-tree state as unavailable.
- Inspect open issues/PRs, branch divergence, recent merged commits, final-head CI jobs, reviews and branch protection. Identify overlapping tasks before editing. Inspect manifests, template entry points, runtime dependencies, deployment workflow and actual deployment/release evidence. Mark inaccessible or unavailable observations explicitly.
- Label each material capability as implemented, verified (name the environment and evidence), partial/source-only, planned, or historical/deprecated. Separately record merged, released and deployed status. A green mock test is not live-provider or production evidence. Current source, tests and observed Git state take precedence over historical docs and AI summaries; correct discrepancies with evidence.
- At closure update affected docs and this repository's dated current-state record, linking exact source commit, PR, relevant CI runs, gaps and next actions. Reconcile the corresponding project passport, registry purpose, and integration contracts in the owner-authorised private Engineering Control Centre, using its own reviewed PR/CI process. Record coordination PR/commit and status privately; if access is unavailable report the blocker. Do not publish private coordination URLs, policies, credentials or sensitive evidence here.
- Preserve existing security and publication boundaries. Never bypass required gates or claim a deployment that has not been verified. No repeated approval is needed for routine non-sensitive changes within an authorised task; escalate material security, disclosure, expenditure, destructive or production actions.

## Contribution protocol

1. Inspect the latest `master`, relevant files, open PRs/issues and accepted ADRs. Check the [deep dive](PROJECT_DEEP_DIVE.md) for architecture and source pointers.
2. Make narrowly scoped changes on a feature branch and PR. The protected `master` requires **five** CI checks (Ubuntu/Windows × Python 3.11/3.12, plus Ruff/mypy/Bandit quality) and resolved conversations.
3. Preserve the legacy `agentkit` contract, manifest-less pre-M11 Project Doctor support, generated API schemas, safe names, no-overwrite semantics and bundled wheel templates.
   - Project publication must stay atomic and non-replacing: Linux uses `renameat2(RENAME_NOREPLACE)`, Windows uses non-replacing rename; fail closed on unsupported local filesystems rather than using a racy fallback.
4. For template changes, update the declarative registry, emitted files, Docker/CI/docs as applicable, generated tests and root regression tests. All templates should work with mock inference without secrets.
5. For provider changes, use framework-native SDK integrations, optional dependency extras, safe environment configuration and injected fake-SDK tests. **No live billable model calls in automated CI.**
6. Protect privacy: no secrets/client data in code, PRs or Actions artifacts; no raw prompts/answers/exception messages in request logs; no unauthenticated public API deployment.
7. Verify real results before reporting success. Distinguish generation, Doctor, SDK fakes, mock ASGI tests, actual live inference, independent trials and production security.
   - Four-image Docker smoke runs only in the existing Ubuntu/Python 3.11 CI job. Bind containers to loopback; verify both actual HTTP mock probes and the recorded evidence before claiming Docker coverage.
   - All four Windows/Linux Python 3.11/3.12 CI jobs install each generated template in a **fresh separate virtualenv**, run per-app pytest and mock ASGI probes, verify `pip check`, and retain dependency resolutions. For local diagnostics, run sequentially with `python -m scripts.isolated_install_smoke --json-out isolated-installations.json --versions-dir isolated-resolved`; CI uses `--jobs 2` only on Ubuntu; Windows retains sequential `--jobs 1` after a concurrent pip-install failure. All installations and probes remain intact. See [CI timing investigation](docs/testing/ci-efficiency-2026-11-14.md).
   - The Windows/Python 3.12 job repeats **both generated RAG templates** under mock inference (eight fresh trials each, 16 total) and retains only categorical writer/reader and HTTP-status diagnostics. Their `knowledge.py` loaders retry narrowly defined transient Windows file-access errors, never invalid JSONL/symlinks; do not weaken strict 200-response/writer-completion assertions. Read [the first investigation](docs/testing/windows-corpus-race-hardening-2026-11-14.md) and [the reader-side follow-up](docs/testing/rag-atomic-read-hardening-2026-11-14.md) before changing this harness.
   - Changes to root/generated dependency manifests or the dependency-audit workflow also trigger the existing online advisory audit on PRs. Review its JSON and `pip freeze` evidence: editable local AET packages are explicitly skipped by PyPI advisory lookups. See [14 November 2026 audit](docs/testing/dependency-security-audit-2026-11-14.md).
8. Merge only after final-head checks pass. Do not bypass or weaken branch protection, silently delete historical work or mix changes with AEA.

## Studio preview

- `agentkit studio` and `agentkit build` use the shared lifecycle in `lifecycle.py`.
- Keep Studio loopback-only, authenticated, origin-checked and limited to a trusted launch workspace. No arbitrary shell operations, overwrites or live inference. Provider example settings must remain allowlisted and credential-free; never treat a persisted journal as permission to execute. Preserve explicit plan approval, owned subprocess cancellation, managed mock-agent authentication and browser acceptance tests. See [Studio boundaries](docs/studio/README.md).

## Actions storage and zero-cost maintenance

- Inspect actual workflow/run/artefact/cache inventory and account usage when accessible, before material CI changes and at handover. Use [Actions housekeeping](docs/testing/actions-housekeeping.md) for policy and safe cleanup.
- Retention: legacy synthetic bundle 1 day; test and diagnostic evidence 7 days; resolved dependency versions and dependency-audit evidence 14 days; reference-image SBOM 90 days. Any other period needs a documented reason. Preserve evidence cited by audits, release decisions, investigations and active PRs; preserve all required checks and recovery paths.
- Avoid duplicate uploads, persistent caches without measured benefit, redundant executions and paid runners/providers. Cancel only superseded runs where safe; retry failed jobs rather than rerun successful jobs. Never purchase capacity.
- Before deletion verify exact repository, resource IDs, completion/ref, age, citations and current need; inventory before/after and report actual bytes removed separately from estimates. No automatic deletion with privileged PR code; use existing authorised Actions-write access or guarded owner CLI. If blocked, record unknowns and owner actions, not fabricated savings.
- Reconcile material housekeeping and observed evidence privately with the Engineering Control Centre per standing handover requirements.

## Source map

- Generator / manifest / contracts: `src/aet_scaffolder/{cli,generator,registry,validator}.py`.
- Generated template code: `src/aet_scaffolder/templates/`.
- Root and per-template tests: `tests/` and each template's `tests/`.
- Root CI: `.github/workflows/ci.yml`. Dependency audit: `.github/workflows/dependency-audit.yml`.
- Detailed test/evidence limitations: `docs/testing/` and `docs/release/`.
- Product boundary: `docs/decisions/0011-scaffolder-focus.md`. Product name: `docs/decisions/0019-agent-project-builder-name.md`.
- Security and licensing: `SECURITY.md`, `LICENSE`, `NOTICE`.

**Consult [PROJECT_DEEP_DIVE.md](PROJECT_DEEP_DIVE.md) for the technical details; this short file deliberately avoids duplicating the full reference.**
