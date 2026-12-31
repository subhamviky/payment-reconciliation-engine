# Cloud-Native Payment Reconciliation Engine

**Related concrete-agent implementation reference:** [Business case, use cases, HLD/LLD, security, tests and evidence limits](https://github.com/subhamviky/e2a-managed-providers/blob/main/docs/design/CONCRETE_AGENTS_DESIGN.md).

**Reading paths by role:** [applied AI architect or specialist solutions architect, forward deployed or applied AI engineer, or agentic AI platform architect, including charges, settlement and payment platforms](https://github.com/subhamviky/enterprise-agentic-showcase/blob/main/docs/PORTFOLIO_ARCHITECTURE_AND_NAVIGATION.md#start-here-choose-a-reading-path) — one shared professional foundation, three routes through the repositories.

**See it in action:** [follow one order from payment to a closed reconciliation exception](https://subhamviky.github.io/enterprise-agentic-showcase/payments-reconciliation/) (a recorded run on Google Cloud, synthetic data).

> Proves that the cash the settlement platform says should arrive really arrived. Bank-statement
> lines are matched against completed settlements with deterministic, bounded algorithms; what
> cannot be matched becomes an exception that an AI agent triages and deterministic rules decide.

> **Renamed** from `aws-reconciliation-engine` on 24 November 2026: the engine is cloud-neutral (AWS, and Google Cloud since hub design note GCP-01). The state before the change is tagged `pre-gcp-2026`. Old URLs redirect.

<!-- e2a-docs-link -->

**Framework documentation:** this project is built on E2A. [Enterprise-to-Agentic (E2A) Framework](https://subhamviky.github.io/e2a-docs/) · [E2A Core](https://subhamviky.github.io/e2a-docs/core/) · [E2A CQRS](https://subhamviky.github.io/e2a-docs/cqrs/)

<!-- /e2a-docs-link -->

<!-- design-docs-link -->

**Design documents:** [this repository's design documents, Markdown and PDF](#design-documents) · [every design document across the portfolio](https://github.com/subhamviky/subhamviky/blob/main/DESIGN_DOCUMENTS.md)

<!-- /design-docs-link -->

## From spike to frameworks to project

This repository went through three stages. Each one is kept, so the path can be followed.

| Stage | Where | What happened |
|---|---|---|
| **1. Architectural spike** | branch [`spike/v1-original`](https://github.com/subhamviky/payment-reconciliation-engine/tree/spike/v1-original) (tag `spike-v1`) | A serverless spike on AWS (API Gateway, Lambda, SQS, DynamoDB) testing idempotent asynchronous processing, with an agentic layer (LangGraph, Bedrock RAG) planned on top. The serverless patterns held; the open question was how an agent could act on financial records without being trusted with them. |
| **2. Frameworks** | [E2A](https://github.com/subhamviky/e2a-framework) ([challenges handled](https://github.com/subhamviky/e2a-framework#challenges-handled-at-a-glance)) · [A2C · G2C · P0](https://github.com/subhamviky/a2c-framework) ([challenges handled](https://github.com/subhamviky/a2c-framework#challenges-handled-at-a-glance)) · [Capability-Oriented DSA](https://github.com/subhamviky/capability-oriented-dsa) | The answer became E2A's rule (*probabilistic intelligence proposes; deterministic controls authorize, execute and confirm*); bounded, governed algorithms became Capability-Oriented DSA; scaffolding became the AI-DLC pipeline. |
| **3. Completed project** | **`main`** (this branch) | The spike rebuilt by **consuming** those frameworks: scaffolded by the AI-DLC pipeline, matching on governed DSA calls, exception triage on an E2A agent. |

### What changed between the spike and `main`

| In the spike | In `main` | Framework that made the difference |
|---|---|---|
| `POST /payments` with a status change | Real matching of bank lines against the settlement event feed: exact, FIFO, many-to-one, duplicate clusters | DSA `KNAPSACK_01`, bounded `SUBSETS` (truncation is AMBIGUOUS, never "no match"), `LOWER_BOUND`, `UNION_FIND` |
| Conditional locking per record | One DynamoDB transaction per match: every item OPEN at the version read, or nothing changes | E2A conditional commit |
| LangGraph + Bedrock (planned) | One E2A agent behind a simulated model; it only proposes, rules re-validate against current state, execution is conditional and confirmed | E2A `BaseAgent`, `SimulatedLLMService` |
| Not part of the spike | Accepted write-offs and refunds are posted to the settlement ledger exactly once (idempotency key per bank line, retried while pending) | E2A typed outcomes; settlement adjustments API |
| Deployed to one AWS region (ap-south-1) | Terraform tested with a mock provider and **applied to a local moto server in CI**, then smoke-tested through the real Lambda handler | A2C-generated AWS landing zone |

## Google Cloud — hub design note GCP-01

The same service runs on Google Cloud next to AWS; the cloud is chosen by configuration, not code:

| | AWS (`reconciliation-service/infra`) | Google Cloud (`reconciliation-service/infra/gcp`) |
|---|---|---|
| State | DynamoDB (`ReconRepository`) | Firestore (`FirestoreReconRepository`): the same operations, one transaction per match |
| E2A claims and lease | DynamoDB | Firestore (`recon_e2a`) |
| Bank lines | SQS → Lambda (`SQSLambdaBatch`) | Pub/Sub push → `POST /pubsub/bank-lines` (`PubSubPushDelivery`, E2A v1.10.0) |
| Schedule | EventBridge → Lambda | Cloud Scheduler → `POST /jobs/scheduled` |
| Compute | Lambda | Cloud Run, scale to zero, one instance |

On Cloud Run, IAM verifies every caller's Google ID token and the service reads it (`E2A_IDENTITY_SOURCE=gcp_cloud_run`, E2A v1.11.0): the deployment grants each caller, person or service, the tenant and its roles (`identity_subject_roles` in `infra/gcp`), and calls to settlement-service carry this service's own ID token. The triage agent's model follows `E2A_PROVIDER_PROFILE`: the simulated model by default, or Gemini through the Gemini Developer API (`gemini_api`; the image built with `--build-arg POETRY_EXTRAS=gemini`).

`RECON_STATE_BACKEND=firestore` selects Firestore; `PUBSUB_LINES_TOPIC` and `GOOGLE_CLOUD_PROJECT` select Pub/Sub. The values in [`deploy/gcp/binding.vars`](deploy/gcp/binding.vars) are placeholders (a deployment's real values are kept outside the repository). **Verified in the cloud on 25 November 2026:** the service ran on Cloud Run in a real Google Cloud project; a statement of two lines crossed Pub/Sub and was decided asynchronously (one matched, one exception), and the GenAI assistant read both through the service routes. CI runs every test a second time on the Firestore emulator and plans `infra/gcp` against a mock provider.

## The project

| Service | Stack | Role |
|---|---|---|
| `reconciliation-service` | Python 3.12, FastAPI on AWS Lambda (Mangum), DynamoDB, SQS + DLQ, EventBridge | Matches bank-statement lines against completed settlements, clusters duplicate payments, triages exceptions, posts accepted write-offs and refunds to the ledger |

**Its place in the landscape:** reads the event feed of [financial-settlement-platform](https://github.com/subhamviky/financial-settlement-platform) (its contract is vendored and checked for drift) and posts adjustments back to its ledger; [order-to-cash-agentic-ai](https://github.com/subhamviky/order-to-cash-agentic-ai) reports the open exceptions to finance users.

## Shared framework capabilities

The current service pins [E2A v1.28.0](https://github.com/subhamviky/e2a-framework/tree/v1.28.0) and optional managed providers v0.7.0. [`build_triage_llm`](reconciliation-service/src/reconciliation_service/services/llm.py) delegates provider-profile selection to `e2a.build_profile_llm`, while retaining reconciliation-specific simulation rules and lazy provider binding. Deterministic matching, exception policy, idempotency and posting authority remain unchanged; the service has no need for `PagedIndex`.

[Current framework compatibility guide](https://github.com/subhamviky/e2a-framework/blob/main/docs/adaptive-compatibility.md).

## Design

The full HLD and LLD, with diagrams and a PDF copy, is in [`docs/design/`](docs/design/RECONCILIATION_DESIGN.md).

## Evidence

Verified in CI (`reconciliation-ci`) on every push: the test suite (DynamoDB and SQS mocked by moto), the contract drift check, Terraform `fmt`/`validate`/`test`, and `terraform apply` + smoke test + `destroy` against a moto server. The three projects also run together in the `landscape-demo` workflow of order-to-cash-agentic-ai. This is an architecture reference implementation: it has not been deployed to an AWS account, and it makes no production claims.

## Specifications and agent guide

[`AGENTS.md`](AGENTS.md) tells a coding agent or a new contributor which documents are authoritative, the rules for changes and the checks to run. The requirements are in [`docs/requirements/`](docs/requirements/REQUIREMENTS.md), the invariants in the [design document](docs/design/RECONCILIATION_DESIGN.md#42-invariants), and [`specs/`](specs/README.md) links each of them to the code and tests. `tools/validate_specs.py` runs in CI (`specs-ci`) and fails when a link breaks.

## How code is written here

Work is spec first: a change of behaviour starts with its requirement or invariant and its test. Methods take request data as parameters (`ctx` and typed state), never from `self`, and names follow one convention, set in [`coding_convention.toml`](reconciliation-service/coding_convention.toml) (`e2a-default`, `block` from 14 January 2027). The [coding standard](https://github.com/subhamviky/e2a-framework/blob/main/docs/coding-standard.md) applies to new and changed code; existing code is not renamed on the way. The pull request gate checks changed Python functions against it: until 14 January 2027 it warns, and from then it fails the pull request.

## Skills

An advisory, read-only [skill](skills/README.md), [`explain-payment-variance`](skills/explain-payment-variance/SKILL.md), turns this engine's matching rules into a reusable investigation procedure. It is proposed: an initial activation check has been run, but the quality of its advice is not validated; matching, claims and approval stay in the service and its tests.

## Branches and tags

| Branch / tag | Purpose |
|---|---|
| `main` | The completed project, built on the framework family. |
| `spike/v1-original` · tag `spike-v1` | The architectural spike, frozen. `spike-v1` is the untouched snapshot. |
| `aidlc/reconciliation-service` | The scaffold exactly as the AI-DLC pipeline generated it. |

**Changes after the build:** the service carries standing context for coding agents (`AGENTS.md`, `CLAUDE.md` and Copilot instructions, generated by A2C), and every pull request runs the A2C [`aidlc-verify`](.github/workflows/aidlc-verify.yml) gate, whoever wrote the change: a person, `aidlc-change` or a managed coding agent. A field trial on synthetic data held one pull request for a maintainer's label, passed one and failed one that added a dependency ([design, Section 13.1](docs/design/RECONCILIATION_DESIGN.md#131-changes-after-the-build-the-aidlc-verify-gate)). It is pinned to A2C v1.21.0.

**What building it fed back:** A2C v1.2.0 proved `aidlc-build --upgrade` on the reconciliation service; A2C v1.7.0 made retries safe by default, so the ledger client declares its call idempotent. See [the services the AI-DLC pipeline scaffolded and what each changed](https://github.com/subhamviky/a2c-framework#used-to-build-the-finance-portfolio-and-what-each-build-changed).

<!-- design-docs:begin -->
## Design documents

Each design document is Markdown here, with a PDF copy to view or download where one exists.

| Document | Read | PDF |
|---|---|---|
| Reconciliation engine design (HLD and LLD) | [Markdown](docs/design/RECONCILIATION_DESIGN.md) | [View](docs/design/Reconciliation_Design_Document.pdf) · [Download](https://github.com/subhamviky/payment-reconciliation-engine/raw/main/docs/design/Reconciliation_Design_Document.pdf) |
| **Records:** Engineering records (ADRs, security, operations) | [Folder](docs/engineering/) | [View](docs/engineering/Payment_Reconciliation_Engine_Engineering_Records.pdf) · [Download](https://github.com/subhamviky/payment-reconciliation-engine/raw/main/docs/engineering/Payment_Reconciliation_Engine_Engineering_Records.pdf) |

Every design document across the portfolio, in one table: [design document index](https://github.com/subhamviky/subhamviky/blob/main/DESIGN_DOCUMENTS.md).
<!-- design-docs:end -->
