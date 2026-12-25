# Agent Project Builder roadmap

The reusable asset is **Agent Project Builder** (short code: AET), not an evaluation framework. AEA remains a distinct project.

| Milestone | Outcome | Acceptance evidence |
| --- | --- | --- |
| M11: Product refocus | Scaffolder-only positioning, registry, template-aware Doctor, historical preservation | Existing commands and generated apps still pass; legacy Doctor fallback; four green CI jobs |
| M12: LangGraph RAG | Runnable LangGraph application with bounded JSONL ingestion, BM25 lexical retrieval and evidence-based answers | Self-contained sample corpus, local ingestion and query instructions, offline mock tests, fake Ollama tests and generated-app CI |
| M13: AWS Strands | Runnable SDK Agent and annotated tool, deterministic offline Strands event model and opt-in Bedrock mode | Offline real-SDK tool invocation, fake Bedrock construction, generated API tests and four-platform CI |
| M14: Application foundations | Add configuration validation, sanitised JSON request logs, request IDs, honest readiness, generated CI and non-root container reference to all three templates | Generated tests, Doctor and wheel packaging on four OS/Python jobs, plus Docker build smoke |
| M15: Adoption validation | Prepare an independent hand-off, actual HTTP/corpus-change exercise, privacy-safe reviewer notes and reusable machine preflight | Four-platform preflight CI, accepted protocol and documentation; **external participant results remain pending** |
| M16: Cloud LLM providers for LangGraph | Optional OpenAI, Azure OpenAI, Anthropic and AWS Bedrock SDK adapters for both LangGraph templates; mock/Ollama unchanged | Faked SDK/config/API tests, Doctor checks, source packaging and four OS/Python CI jobs; no paid API calls |
| M17: Strands native cloud models | Strands-native OpenAI and Anthropic and official Azure OpenAI client injection; offline mock and Bedrock retained | Faked SDK construction, real offline Strands tool-loop tests, legacy Doctor checks, generated-app CI and four OS/Python smoke jobs; no paid API calls |
| M18: Native LlamaIndex RAG | Add a separate framework-native keyword retrieval scaffold with offline mode and optional cloud/loopback model synthesis | Generated app exercises real LlamaIndex retrieval, bounded source loading, API contract, fake provider SDKs and all four OS/Python CI jobs |
| M19: Pilot adoption readiness | Reproducible four-template mock HTTP/corpus-change smoke, independently executable fresh-user walkthrough and architecture/evidence pack | Four-platform CI checks for real generated-app ASGI probes; independent engineer results, real team adoption and human productivity savings remain future evidence gates |

## Current Studio roadmap

The merged Studio baseline and exact verification are tracked in [CURRENT_STATE.md](CURRENT_STATE.md). Milestones below are implementation priorities, not release promises.

| Phase | State | Acceptance / next gate |
| --- | --- | --- |
| P0 reliability | Partial | Portable names and existing atomic generator verified; trusted workspace only, abrupt Linux termination and full execution budgets remain limited |
| P1 shared lifecycle | Verified offline | Registry-backed CLI planner, generator, Doctor, trusted interpreter catalogue and non-secret configuration |
| P2 Studio builder | Verified offline | Browser review/approval, generation, mock provisioning, tests and HTTP smoke on Windows/Linux |
| P3 execution resilience | Partial | Last-job journal, cancellation and managed mock sessions verified; resumable execution and crash containment not complete |
| P4 configuration depth | Partial | Cloud example settings, RAG top-k and bounded local document ingestion implemented and mock-tested; configurable tools, structured output and deployment profiles planned |
| P5 wider templates | Planned | Additional templates and multi-agent orchestration only with runnable acceptance and compatibility evidence |
| P6 independent adoption and enterprise | Pending external evidence | Independent fresh-user trials, matched time study and issue #50 target controls; no release/production claim |

Prioritise configurable tools, then structured outputs; use actual generated-app tests and browser checks. Independent adoption and issue #50 are separate workstreams.

## M15 pilot result boundary

The M15 pilot kit is [documented](adoption/README.md) and can be exercised entirely offline, but **independent engineer validation cannot be checked in by the AET author**. The owner must invite real reviewers (with appropriate authorisation) to gather actual outcomes. Existing M4/M8 matched-trial protocols remain the only basis for future developer-time claims. Any further templates should be driven by observed adoption problems and independently validated needs.

## Work boundaries

**In scope:** project and source templates, sensible defaults, documentation, dependency packaging, application test scaffolds, developer-facing validation, reproducible generation, and deployability foundations.

**Out of scope:** AEA-style LLM evaluation pipelines, statistical significance testing, LLM-as-judge, advanced regression dashboards, quality-gate engines and fabricated benchmarking claims.

## Design constraints

- Keep the existing tool-agent template and old generated projects working.
- All milestones use feature branches and PRs, with four successful OS/Python CI combinations plus the quality job required before merge.
- Avoid mandatory paid model calls, cloud accounts or external credentials in normal CI.
- Templates must be **runnable implementations**, not empty folders or architectural sketches.
- Maintain provenance of M1-M10 without actively extending legacy evaluation packages.
- Keep the repository public only with reviewed material; employer/client information still requires separate authorisation.

## Evidence for reuse

Passing tests establishes implementation integrity, not team adoption or saved engineering time. Future promotion evidence should distinguish verified code delivery, independent reproductions, authorised adoption and measured gains. Track each separately and do not infer later categories from earlier ones.
