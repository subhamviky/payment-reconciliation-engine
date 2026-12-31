# Reconciliation — Requirements

**Repository:** `payment-reconciliation-engine` (renamed from `aws-reconciliation-engine`) · **Status:** v1 baseline (framework-consumption build, AWS target)

> **Authority.** This document is the requirements baseline: use cases (UC), business rules (BR) and acceptance criteria (AC) keep their IDs. The invariants (I-n) are defined in the [design document](../design/RECONCILIATION_DESIGN.md#42-invariants). The links from these IDs to code and tests are in [`specs/`](../../specs/README.md) and checked by `tools/validate_specs.py`. This baseline describes the AWS build; the Google Cloud variant (Firestore, Pub/Sub) is described in the README and the design document. Where they differ, the design document describes the current system; the difference is a documentation fix, not a licence to ignore either.

| | |
|---|---|
| **Purpose** | Proves that the cash the settlement platform says should arrive really arrived. It matches bank-statement lines (actual cash) against completed settlements (expected cash) with deterministic, bounded algorithms. What it cannot match becomes an exception; an E2A agent proposes a resolution, and deterministic rules decide whether that proposal may be executed. |
| **Service** | `reconciliation-service` (Python 3.12, FastAPI on AWS Lambda via Mangum, DynamoDB, SQS) |
| **Cloud target** | AWS, as Terraform only (Lambda, HTTP API, SQS + DLQ, DynamoDB, EventBridge schedule, Secrets Manager, CloudWatch Logs). Tested with a mock provider **and applied for real to a local moto server** in CI. |
| **Changes from the original spike** | `POST /payments` with a status flip becomes real matching (exact, FIFO, many-to-one) against the settlement event feed. LangGraph and Bedrock RAG become one E2A agent behind E2A's `SimulatedLLMService` (no model access). The "conditional locking" of the spike becomes one DynamoDB transaction per match. The vendored AWS CLI and the live `ap-south-1` deployment are dropped: infrastructure is code, applied to moto. |

---

## 1. Context

```text
 financial-settlement-platform                          bank
 settlement-service                                     statement file
 GET /api/v1/events (feed)                              (lines as JSON)
        ▲                                                     │ POST /api/v1/statements
        │ EventBridge rate(5 minutes)                         ▼
┌───────┴──────────────── reconciliation-service (one Lambda) ───────────────────────────┐
│ lambda_entry.handler                                                                   │
│   source aws.events ─► poll_settlements: durable cursor ─► OPEN items (expected cash)  │
│   HTTP (Mangum)     ─► FastAPI routers ─► SQS queue  (or direct, without QUEUE_URL)    │
│   SQS batch         ─► reconcile(line), one record at a time, partial batch failures   │
│                                                                                        │
│ reconcile(line):                                                                       │
│   1 store the line once (conditional put)                                              │
│   2 duplicate?  DSA UNION_FIND over payment identity ─────────────► DUPLICATE          │
│   3 Matcher:    EXACT ─► FIFO ─► SUBSET (DSA KNAPSACK_01 + SUBSETS)                    │
│   4 match       ONE DynamoDB transaction: items OPEN@version, line not matched         │
│   5 otherwise   UNMATCHED / AMBIGUOUS + nearest items (DSA LOWER_BOUND)                │
│                    │                                                                   │
│                    ▼                                                                   │
│   ExceptionTriageAgent (G2C skeleton on the installed E2A BaseAgent)                   │
│     PROPOSES one action ─► validate() (rules, current state) ─► stored proposal        │
│                                                                                        │
│ POST /exceptions/{line}/accept ─► re-validate ─► conditional execute ─► confirm        │
└──────────────┬─────────────────────────────────────────────────────────────────────────┘
               ▼
       DynamoDB single table  (open items · lines · exceptions · feed cursor)
       SQS dead-letter queue  (messages that failed max_receive_count times)
```

*Probabilistic intelligence proposes; deterministic controls authorize, execute and confirm.*

---

## 2. Use cases

| ID | Use case | Actor | Outcome |
|---|---|---|---|
| UC-1 | Learn the expected cash | EventBridge schedule | Every `settlement.completed` event becomes exactly one open item on the payee account |
| UC-2 | Submit a bank statement | Treasury operations, a bank-file adapter (later) | Each line is reconciled once: MATCHED, or an exception with a proposal |
| UC-3 | Review exceptions | Operations | Open exceptions with kind, detail, candidates, the agent's proposal, whether the rules accepted it, and why |
| UC-4 | Accept a proposal | Operations | The proposal is re-checked against the current state and executed, or refused with a reason |
| UC-5 | Look up a line | Operations, O2C agent (later) | The line's status, match type, matched settlements and write-off |

---

## 3. Business rules

| ID | Rule |
|---|---|
| BR-1 | **Expected cash.** Only `settlement.completed` events create open items: account = `payee_account`, amount, currency, `settled_at` = `occurred_at`. One open item per `settlement_id`, however often the event is delivered. |
| BR-2 | **Feed position.** The cursor in the feed is stored durably and only moves forward (conditional write on the old position). |
| BR-3 | **Ingestion.** A bank line is stored once per `line_id`. A redelivered line has no effect (`ALREADY_RECEIVED`). |
| BR-4 | **Duplicate payment.** Two lines are the same payment if they have the same `bank_txn_id`, or the same amount, currency, value date, counterparty account and reference. Lines are clustered with DSA `UNION_FIND`; a line whose cluster contains an earlier line is a DUPLICATE of the earliest one. |
| BR-5 | **Candidates.** A line can only match OPEN items of its counterparty account and currency. Money is `Decimal`, compared in cents, never `float`. |
| BR-6 | **Matching order.** (1) EXACT: the reference is an open settlement id with the same amount. (2) FIFO: the oldest open item with the same amount. (3) SUBSET (many-to-one): open items that add up exactly to the amount. |
| BR-7 | **Bounded search.** SUBSET looks at the 9 oldest smaller items. DSA `KNAPSACK_01` first decides whether an exact sum exists; only then does DSA `SUBSETS` enumerate, with an enumeration limit of 1,000. The smallest subset wins, ties go to the oldest items. A truncated enumeration, or no exact sum while more candidates exist than were examined, is **AMBIGUOUS**, never "no match". |
| BR-8 | **Atomic match.** A match is ONE DynamoDB transaction: every item must still be OPEN at the version that was read, and the line must not be matched yet. Otherwise nothing changes. |
| BR-9 | **Exceptions.** A line that is not matched becomes an exception of kind UNMATCHED, AMBIGUOUS or DUPLICATE, with up to 3 nearest open items as candidates (DSA `LOWER_BOUND` on the sorted amounts). |
| BR-10 | **The agent proposes, nothing more.** Allowed actions: `MATCH`, `MATCH_WITH_WRITE_OFF`, `REFUND_DUPLICATE`, `REQUEST_REMITTANCE`. Its answer must be JSON with an allowed action and only candidate settlement ids; anything else scores 0 and falls back to `REQUEST_REMITTANCE`. |
| BR-11 | **The rules authorize** (`validate`, against the current state): `REQUEST_REMITTANCE` is always allowed. `REFUND_DUPLICATE` only for a DUPLICATE. `MATCH` only if the items are OPEN, of this account and currency, and add up exactly. `MATCH_WITH_WRITE_OFF` only for exactly one such item and a difference of at most **5.00** (the write-off limit). A refused proposal is recorded with the reason and replaced by `REQUEST_REMITTANCE`. |
| BR-12 | **Execution.** Accepting re-validates the stored proposal against the state at that moment (`422` if refused), executes it with the conditional transaction of BR-8 (`409` if another writer got there first), and confirms that the items are MATCHED before the exception is RESOLVED. |
| BR-13 | **Auditability.** Each exception keeps the agent's own proposal, whether the rules accepted it and why, and the proposal that will be executed. |
| BR-14 | **Runs over several items.** When one settlement event or one ledger posting of a run fails, the run finishes the others and reports each failed key with a message (the event id or line id, and the kind of error, never its content). The feed cursor does not move past a run with a failed event, so the event is read again. |

### States

```text
line:       RECEIVED ──► MATCHED
               └──────► EXCEPTION ──► MATCHED            (accepted MATCH / MATCH_WITH_WRITE_OFF)
                             └──────► REFUND_REQUESTED   (accepted REFUND_DUPLICATE)
open item:  OPEN ──► MATCHED          (version + 1 on every change)
exception:  OPEN ──► RESOLVED | WAITING_REMITTANCE
```

---

## 4. Interfaces

### 4.1 HTTP API (API Gateway HTTP API → Lambda → FastAPI)

| Method and path | Purpose and responses |
|---|---|
| `POST /api/v1/statements` — body: JSON array of bank lines | `202` `{mode, results}`. `mode` is `sqs` in AWS (results are `QUEUED`) or `direct` without `QUEUE_URL` (results are the reconciliation outcomes) |
| `POST /api/v1/settlements/poll` | Poll the settlement feed now: `{ingested}`; with `failed_keys` and `messages` when an event failed (BR-14) |
| `POST /api/v1/ledger/retry` | Retry pending ledger postings: `{posted}`; with `failed_keys` and `messages` when a posting failed (BR-14) |
| `GET /api/v1/lines/{line_id}` | `200` the stored line · `404` |
| `GET /api/v1/exceptions?status=OPEN` | Exception cases, optionally by status |
| `POST /api/v1/exceptions/{line_id}/accept` | `200` `{line_id, status, resolution}` · `422` refused by the rules or no open exception · `409` concurrent change |
| `GET /health` | Liveness |

### 4.2 Lambda events (one handler: `reconciliation_service.lambda_entry.handler`)

| Event | Handling |
|---|---|
| SQS batch (`eventSource` `aws:sqs`) | Each record is one bank line. A failing record is reported in `batchItemFailures` and retried alone; after `max_receive_count` (5) it moves to the DLQ. |
| EventBridge scheduled event (`source` `aws.events`) | Poll the feed, retry pending ledger postings and reconcile the dead letters. A failed item is reported under `ingest_failures` or `ledger_failures` (BR-14) |
| Anything else | API Gateway request through Mangum |

### 4.3 Contracts

| Contract | Role here | Owner |
|---|---|---|
| `contracts/vendor/settlement-event.v1.schema.json` | **Consumed.** A copy of the producer's schema. CI job `contract-drift` fails when it differs from the owner's `main`. | financial-settlement-platform |
| `contracts/statements/bank-statement-line.v1.schema.json` | **Owned.** A bank line: `line_id`, `bank_txn_id`, `value_date`, `amount` (string, two decimals), `currency`, `counterparty_account`, `reference` (optional). | this repository |

---

## 5. Data (one DynamoDB table, `pk` / `sk`)

| Item | `pk` | `sk` | Main attributes |
|---|---|---|---|
| Open item | `OPEN#<tenant>#<account>` | `ITEM#<settlement_id>` | amount, currency, settled_at, status, version, matched_line |
| Bank line | `LINE#<tenant>` | `<line_id>` | the line, status, match_type, matched_settlements, write_off |
| Exception | `EXC#<tenant>` | `<line_id>` | kind, detail, candidates, agent_proposal, agent_proposal_valid, validation_reason, proposal, status, resolution |
| Feed cursor | `CURSOR#<tenant>` | `settlement-feed` | position |

Billing on demand, point-in-time recovery and encryption at rest are on (`infra/dynamodb.tf`).

---

## 6. Non-functional requirements

| NFR | Requirement | Mechanism |
|---|---|---|
| Idempotency | Events, lines and matches take effect once under at-least-once delivery | Conditional puts (`attribute_not_exists`), conditional cursor, transactional match |
| Consistency | An open item is never matched twice; a line is never half-matched | One `TransactWriteItems` per match with version conditions; only a lost condition counts as a race, every other cancellation reason is raised |
| Reliable intake | One bad message never blocks a batch; poison messages are kept | `ReportBatchItemFailures`, SQS DLQ with 14-day retention |
| Resilience | A failing settlement feed is retried with backoff, then fails fast | A2C-generated `call_with_resilience` (circuit breaker, bounded jittered retry) |
| Bounded computation | Matching cost is bounded for any input | DSA enumeration limit and candidate cap; truncation reported, not hidden |
| AI governance | No model output reaches state without rule validation and confirmation | BR-10 to BR-12; agent fallback below `min_confidence` |
| Tenancy | All keys are tenant-scoped; the agent refuses a call without a tenant | Key design; `ExceptionTriageAgent._apply_policy` |
| Security | Least privilege, no secrets in code | The generated role policy (queue, logs, secret) plus a policy for this table only; Secrets Manager; secret scan in AI-DLC Phase C |
| Observability | Health endpoint; structured logs | `/health`; A2C-generated observability module; CloudWatch log group |
| Cost | Every model call's tokens and cost are recorded | E2A `SimulatedLLMService` usage accounting |

---

## 7. How the framework family is consumed

| Framework | Used for | Where |
|---|---|---|
| **AI-DLC** (`ai_dlc_pipeline.py`) | Builds the service from one request file in one governed run | `aidlc/requests/reconciliation-service.json` → `aidlc-scaffold` workflow |
| **P0** | Poetry project, FastAPI `main.py`, Dockerfile, Makefile, first test, dev container | Phase A |
| **G2C** | `ExceptionTriageAgent` skeleton on the **installed** E2A `BaseAgent` (*Case 2A*) | Phase A; hooks then implemented by hand |
| **A2C** | Spec, AWS Terraform (Lambda, SQS + DLQ, HTTP API, secret, logs) and its test, NFR modules | Phase B; `call_with_resilience` used by the feed client |
| **E2A runtime** | `BaseAgent.run` lifecycle (policy, inference via `config['llm_service']`, evaluation, fallback), `SimulatedLLMService` | `agents/`, `services/llm.py` |
| **E2A patterns** | Propose → authorize → execute → confirm; conditional commit; effectively-once effects | `recon_service.py`, `repository.py` |
| **DSA** | `UNION_FIND` (duplicates), `KNAPSACK_01` (feasibility), `SUBSETS` (bounded enumeration), `LOWER_BOUND` (nearest candidates) | `services/matching.py` |

---

## 8. Acceptance criteria

Every criterion is an automated test that CI runs.

| ID | Criterion | Test |
|---|---|---|
| AC-1 | A reference and amount match is EXACT, even when an older item has the same amount | `test_exact_by_reference_wins_over_older_equal_amount` |
| AC-2 | Without a reference, the oldest equal-amount item is matched (FIFO) | `test_fifo_takes_the_oldest_equal_amount` |
| AC-3 | Many-to-one: the smallest subset that adds up exactly is matched; the other items stay OPEN | `test_subset_finds_the_smallest_combination`, `test_many_to_one_payment` |
| AC-4 | No exact sum is UNMATCHED; a truncated search is AMBIGUOUS | `test_no_combination_is_unmatched_not_ambiguous`, `test_a_search_stopped_by_its_bound_is_ambiguous` |
| AC-5 | Nearest candidates come from `LOWER_BOUND`, ordered by distance | `test_nearest_uses_lower_bound_and_orders_by_distance` |
| AC-6 | Duplicates are found by clustering and point to the earliest line | `test_duplicate_cluster_returns_the_earliest_line` |
| AC-7 | Polling is idempotent and keeps a durable cursor | `test_poll_is_idempotent_and_keeps_a_durable_cursor` |
| AC-8 | A match changes items and line together; a redelivered line has no effect | `test_exact_match_and_redelivery` |
| AC-9 | A duplicate payment gets a valid refund proposal, which can be executed | `test_duplicate_payment_gets_a_valid_refund_proposal` |
| AC-10 | A short payment within the write-off limit is matched with a write-off once accepted | `test_short_payment_within_the_limit_is_matched_with_write_off` |
| AC-11 | The agent's write-off beyond the limit is refused by the rules, recorded with the reason, and replaced by a remittance request; the item stays OPEN | `test_agent_write_off_beyond_the_limit_is_refused_by_the_rules` |
| AC-12 | Accepting re-validates against the current state (`422`), and a lost conditional write is a conflict (`409`) that changes nothing | `test_accept_revalidates_against_current_state`, `test_concurrent_change_between_validation_and_execution` |
| AC-13 | An unusable model answer falls back to `REQUEST_REMITTANCE`; a refund is refused for a non-duplicate | `test_invalid_model_output_falls_back_to_remittance`, `test_refund_is_refused_for_a_non_duplicate` |
| AC-14 | The Lambda handler: a poison SQS record is reported alone; the schedule polls; HTTP goes through Mangum | `test_lambda_entry.py` |
| AC-15 | The HTTP API: statement → exception → accept; `422` on a second accept; `404` for an unknown line | `test_api.py` |
| AC-16 | The events the tests use satisfy the vendored settlement contract; statement examples and serialised lines satisfy the statement contract | `test_contracts.py`; CI `contract-drift` |
| AC-17 | AWS Terraform passes `fmt`, `validate` and `terraform test` with a mock provider (DynamoDB keys and PITR, handler, tenant, schedule, partial batch failures, DLQ retention) | CI `terraform` |
| AC-18 | `terraform apply` creates the stack on moto (18 resources), the real handler reconciles a line through the created queue and table, and `terraform destroy` removes it | CI `terraform-apply-moto` (`SMOKE PASSED`) |
| AC-19 | A run over several items finishes the others when one fails, reports the failed keys with a message each, and keeps the feed cursor until every event of the page is ingested | `test_partial_runs.py` |

---

## 9. Out of scope for v1 (backlog)

- Bank file formats (camt.053, MT940): an adapter that turns a file into bank lines.
- Posting write-offs and refunds to the ledger (a settlement-service command); v1 records them on the line and the exception.
- One-to-many matching (one open item paid by several lines), partial payments carried forward, FX.
- Authentication and roles for accepting proposals; an approval UI.
- A real model provider behind `config['llm_service']`.
- A Lambda package build and a deployment to a real AWS account.
