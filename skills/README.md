# Skills

Portable, read-only skills about reconciliation, in the [Agent Skills format](https://agentskills.io/specification)
(`name`, `description`, then instructions). They work on data a person supplies (a bank line and open items) and need no
access to a running service.

| Skill | Use it to | Output |
|---|---|---|
| [`explain-payment-variance`](explain-payment-variance/SKILL.md) | explain why a bank line did not match and what to do next | the case type, the difference, candidates, facts versus inference, a next action |

Related: the settlement skills ([`check-ledger-integrity`, `review-adjustment-request`, `distinguish-duplicate-from-revision`](https://github.com/subhamviky/financial-settlement-platform/tree/main/skills)) and the design skills in [`e2a-framework`](https://github.com/subhamviky/e2a-framework/tree/main/skills).

## What a skill is and is not here
- **Procedural knowledge** for an agent or a person: when to apply it, the steps, what to refuse, where authority lives.
- **Not a control.** Matching transactions, version conditions, claims on each line, policy validation and approval are enforced by the service and its tests. A skill cannot match, accept or post anything.
- Reference practices for a synthetic reference application; not accounting or regulatory advice, and no compliance claim.
- No credentials, no service calls, no scripts.

## Evidence labels
The skill states its evidence kind. It is currently **proposed skill behaviour (unvalidated)**; an initial activation check is recorded in [EVALUATION.md](EVALUATION.md); the quality of the advice has not been validated.

## Install on Claude Code
Claude Code reads skills from `.claude/skills/<name>/SKILL.md` or `~/.claude/skills/<name>/SKILL.md`, not from a repository-root `skills/` folder. Keep this folder as the single source and link it:

```bash
mkdir -p ~/.claude/skills
for d in skills/*/; do ln -sfn "$(pwd)/$d" ~/.claude/skills/"$(basename "$d")"; done
```

## Checks
`python tools/validate_skills.py` verifies structure only: metadata, required sections, resolving links and anchors, no secrets, no copied amounts. The `skills-ci` workflow runs it on changes to `skills/`. It does not show that an agent activates or follows a skill.

## Evaluation

Activation results from a first matrix run (n=1, one host and model) are in [EVALUATION.md](EVALUATION.md). Answer quality is still unvalidated.
