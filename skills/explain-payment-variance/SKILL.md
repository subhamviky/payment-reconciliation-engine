---
name: explain-payment-variance
description: Explain why a bank statement line did not match a settlement, and recommend a next step, separating verified facts from inference. Use when someone supplies an unmatched, ambiguous or duplicate bank line with open settlement items, or asks why a payment is short, over or missing. Produces the case type, the difference, candidate matches with evidence, what is inferred, and a next action. Never posts or approves.
---

# Explain a payment variance

## When to use
- A bank line is unmatched, ambiguous or looks like a duplicate, and someone asks why.
- A payment is short, over, or has no settlement to go with it.
- Reviewing how an exception was classified or what was proposed.

## When not to use
- Reviewing the ledger postings of a settlement: use `check-ledger-integrity` (settlement repository).
- Reviewing a write-off or refund proposal: use `review-adjustment-request`.
- Deciding whether a repeated item is a duplicate or a revision: use `distinguish-duplicate-from-revision`.

## Procedure
1. **Establish the line:** id, tenant, account, currency, amount, value date, counterparty, reference and status. Note what is missing.
2. **Filter the candidates:** open items of the same currency, already limited to the line's account. A candidate outside that set is not a candidate.
3. **Place the line in one of the matcher's cases:**
   - *exact:* the reference equals a settlement id and the amount agrees;
   - *oldest-first:* the oldest open item with the same amount;
   - *combination:* several open items that add up to the amount (a bounded search);
   - *ambiguous:* the search stopped at its bound, or "not found" was reached with the candidates capped;
   - *unmatched:* no candidate after a complete search;
   - *duplicate:* another line carries the same bank transaction id, or the same amount, currency, value date, counterparty account and reference.
4. **Work out the difference** against the nearest candidates (nearest by amount, then oldest). State whether the line is short, over, or has no candidate, and by how much.
5. **Separate facts from inference.** What the records show (amounts, statuses, ids) is verified and cited. A cause such as "probably a bank fee" is an inference: label it as one.
6. **Do not turn a truncated search into "no match",** and do not choose between ambiguous candidates arbitrarily. Say the answer is not established and what would settle it.
7. **Recommend one next action:** request remittance information; propose an adjustment (a write-off covers only a shortfall, within the policy limit, and needs a second person); hold for a duplicate decision; or escalate. Name the evidence behind it.
8. **Say what is out of scope** when it applies: one open item paid by several bank lines (split payments), partial payments carried forward, currency conversion and bank file parsing are not handled, and guessing at them is not allowed.

## Boundaries
- Read-only. This skill does not match, accept, post or approve anything. The matching transaction, its version conditions, the claim on each line and the policy validation own the state.
- A model's proposal is never accepted unvalidated, and neither is this skill's: the system validates before storing it and again before executing it.
- Do not copy limits or sample amounts into the answer; name the policy that owns them.

## References
- [Invariants](../../docs/design/RECONCILIATION_DESIGN.md#42-invariants)
- [The matcher and duplicates](../../docs/design/RECONCILIATION_DESIGN.md#82-matcher-and-duplicates)
- [The exception triage agent](../../docs/design/RECONCILIATION_DESIGN.md#85-exceptiontriageagent-e2a-baseagent-g2c-skeleton)
- [Consistency, concurrency and failures](../../docs/design/RECONCILIATION_DESIGN.md#10-consistency-concurrency-and-failures)
- [Non-goals](../../docs/design/RECONCILIATION_DESIGN.md#33-non-goals)
- [Governed agent design (E2A skill)](https://github.com/subhamviky/e2a-framework/blob/main/skills/design-governed-agent/SKILL.md)

## Evidence
Proposed skill behavior (unvalidated). The matching rules and invariants are documented and tested in the service, and the same investigation is performed by the reference assistant on synthetic data; an initial activation check on one host and model has been run (see [the evaluation](../EVALUATION.md)), but the quality of the advice has not been validated.

Example prompts that should activate it: "Why is this bank line unmatched?"; "This payment is short; what are the candidates?" Prompts that should not: "Post the write-off."; "Parse this bank file."
