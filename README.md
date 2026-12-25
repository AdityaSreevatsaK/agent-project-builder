# Agent Project Builder

**Create ready-to-run AI agent projects, with tests included.**

Generate and test Python agent projects across several frameworks, without rebuilding the same starter code each time.

Previously called **Agentic Engineering Toolkit (AET)**, in a repository named `agentic-engineering-toolkit`. "AET" remains as the short code in settings and package names.

**Testing it for the first time?** [Run the local developer trial](docs/adoption/independent-trial.md). Generate a RAG app, run its tests and check two answers using sample data.

For a guided demo of the other templates, use the [Windows walkthrough](docs/END_TO_END_RUNBOOK.md).

**Graphical preview:** [Agent Project Builder Studio](docs/studio/README.md) launches locally using `agentkit studio --workspace .`. It can generate all registered templates, configure non-secret provider examples, set RAG top-k and add local documents, provision/test mock projects and run interactive mock-agent sessions. The existing CLI remains available.

## What can it create?

| Template | What it demonstrates |
| --- | --- |
| **Tool Agent** (LangGraph) | A working API with a synthetic order-status tool |
| **LangGraph RAG** | Find answers in sample documents, with BM25 search |
| **AWS Strands Agent** | A real Strands SDK tool loop using a scripted local model |
| **LlamaIndex RAG** | Native keyword search over a sample knowledge base |

Each starter includes its own Python project, API, tests, configuration examples and local development Docker reference.

## Providers

Every template runs with **mock inference** without an API key. Supported optional integrations include **Ollama, OpenAI, Azure OpenAI, Anthropic and AWS Bedrock**, depending on the template. The guide explains which combinations work. Live models require separate provider access and may incur charges.

## Engineering status

- Working **local-first engineering prototype**, not a production-ready agent platform.
- Four template types, with Windows/Linux Python 3.11/3.12 automated tests.
- [Current implementation, verification and remaining gates](docs/CURRENT_STATE.md).
- [GitHub Actions results](https://github.com/AdityaSreevatsaK/agent-project-builder/actions).

Generated APIs default to an unauthenticated local profile; an opt-in hardened profile adds tenant bearer keys, isolated RAG corpora and process-local request limits, but is not production-certified. Human time savings, independent adoption and multi-team reuse have **not** yet been verified.

## Documentation

- **[Simple beginner's guide](docs/END_TO_END_RUNBOOK.md)**: open PowerShell, paste commands and follow the PASS messages.
- [Detailed manual runbook](docs/END_TO_END_RUNBOOK_DETAILED.md): individual terminal steps, troubleshooting, optional providers and Docker.
- [Current roadmap](docs/roadmap.md) and [provider configuration](docs/provider-configuration.md).
- [Architecture and complete project reference](PROJECT_DEEP_DIVE.md).
- [Contributor and coding-agent guidance](AGENTS.md).
- [Independent usability trial protocol](docs/adoption/README.md).

Agent Project Builder is distributed under the [Apache License 2.0](LICENSE). The separate Agent Engineering Accelerator (AEA) handles evaluation and regression testing; Agent Project Builder focuses on **project scaffolding**.

See [hardened profile guidance](docs/security/hardened-profile.md) for deployment controls and limitations.

For production-oriented reproducibility, see [hashed locks and digest-pinned deployment images](docs/reproducible-deployment.md). For manually authorised, paid provider contract tests, see `.github/workflows/live-provider-smoke.yml`. Neither is part of the default offline demonstration.
