# ADR-0019: Name the product Agent Project Builder

**Status:** Accepted
**Date:** 25 December 2026

## Context

The product was called Agentic Engineering Toolkit (AET), and also Agent Project Scaffolder. Neither name makes its purpose obvious to a new reader.

## Decision

The public product name is **Agent Project Builder**, with the tagline "Create ready-to-run AI agent projects, with tests included." The local graphical interface is **Agent Project Builder Studio**.

"AET" remains as the short code in settings, package and repository names, and as shorthand in maintainer documents.

## What stays unchanged

- The `agentkit` command, the `aet_scaffolder` package and the `aet-scaffolder` distribution name.
- `AET_` settings, the `.aet-studio` directory and `.aet-template.json` manifests.
- The repository name and URLs.
- NOTICE and LICENSE files, and package author metadata.
- Earlier ADRs and dated evidence, which keep the names used when they were written.
- The product scope set by [ADR-0011](0011-scaffolder-focus.md).

## Consequences

- Existing installations, settings and generated projects need no change. READMEs in projects generated earlier keep the old name.
- The public name and the identifiers now differ, so the README and the deep dive state the earlier name once.
