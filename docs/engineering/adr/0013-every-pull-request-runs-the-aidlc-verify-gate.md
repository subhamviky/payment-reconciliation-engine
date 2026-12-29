# ADR 0013: Every pull request runs the `aidlc-verify` gate; coding agents get standing context

- **Status:** Accepted (22 December 2026; A2C v1.10.0)
- **Date:** 2026-12-21
- **Deciders:** repository owner

## Context

AI-DLC generated the service's scaffold, and the domain logic was completed afterwards. Later changes can come from a person, from `aidlc-change`, or from a managed coding agent (Claude Code, OpenAI Codex, the GitHub Copilot coding agent, Gemini CLI). Until now only `aidlc-change` ran A2C's checks; a change made any other way was checked by the test suite alone, which does not notice a regenerated record, a new dependency or a conformance regression that the tests do not cover.

## Options considered

A) Rely on the test suite and review. B) Require every change to go through `aidlc-change`. C) Run the same checks on every pull request in CI, whoever wrote it, and give coding agents generated standing context (`AGENTS.md`, `CLAUDE.md`, Copilot instructions) so they know the rules before they start.

## Decision

C. `.github/workflows/aidlc-verify.yml` runs `aidlc-verify --project reconciliation-service --base origin/main` on every pull request. A change to `.a2c/` records or dependency declarations needs the `aidlc:regeneration` label; a change to infrastructure needs `aidlc:allow-infra`. Only maintainers apply them. The standing context comes from `aidlc-build --upgrade` and is recorded in the A2C manifest.

## Consequences

- The gate and the test suite are both required; neither replaces the other.
- Standing context is guidance; the gate is what enforces.
- Field trial (21 December 2026, synthetic data): PR #39 held for the label, PR #40 passed, PR #41 (adds `rapidfuzz`) failed the gate as intended. This proves the rules on this repository, not the quality of any agent's changes.
- The workflow is pinned to the A2C release tag (v1.10.0); a later A2C release is adopted by moving the pin in a pull request.

## Update, 29 December 2026: A2C v1.21.0

- The workflow moves from v1.10.0 to v1.21.0. It now needs `pull-requests: read`, because the gate asks GitHub who set a label, and when.
- A label counts only when a maintainer who did not open the pull request set it after the last push. The repository variable `AIDLC_SOLE_MAINTAINER` is the exception for one person; it is not meant for normal use.
- Code of the pull request (Maven, an install command) runs in a job of its own, `project-code`, with a token that only reads. The check to require is `aidlc-verify / verify`.
- The records in `.a2c/` did not have to change.
