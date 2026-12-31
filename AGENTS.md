# Agent guide: payment-reconciliation-engine

For coding agents and new contributors. This file is a map. It links to the authoritative documents and does not repeat them.

## What this repository is
`reconciliation-service` proves that the cash the settlement platform expects really arrived. It matches bank-statement lines against completed settlements with deterministic, bounded algorithms. What it cannot match becomes an exception; an E2A agent may *propose* a resolution, and deterministic rules decide whether the proposal may be executed. It is an architecture reference implementation with no production claims.

## Where the truth lives
| Question | Authoritative document |
|---|---|
| What must the system do? (use cases UC, business rules BR, acceptance criteria AC) | [docs/requirements/REQUIREMENTS.md](docs/requirements/REQUIREMENTS.md) |
| What must always hold? (invariants I-1 to I-8) and how is the system built? | [docs/design/RECONCILIATION_DESIGN.md](docs/design/RECONCILIATION_DESIGN.md), section 4.2 for the invariants |
| Why was it built this way? Security, operations | [docs/engineering/](docs/engineering/) |
| Event and tool interfaces | [contracts/](contracts/) |
| Which requirement or invariant is enforced where, and verified by which test? | [specs/](specs/README.md) |
| Framework rules (lifecycle, idempotency, governed actions) | The E2A [engineering constitution](https://github.com/subhamviky/e2a-framework/blob/main/docs/constitution.md) (principles C-1 to C-9, each tied to its enforcement), the [calibration principle](https://github.com/subhamviky/e2a-framework/blob/main/reference/calibration-principle.md) and the framework design documents. Applications inherit these principles and may add their own; they may not weaken them. |

The requirements file is a v1 baseline of the AWS build. The design document and README describe the current system, including the Google Cloud variant. If documents disagree, say so in your change and fix the documentation; do not pick silently.

## How code is written here
Full standard: [coding standard](https://github.com/subhamviky/e2a-framework/blob/main/docs/coding-standard.md). Names for this service: [`coding_convention.toml`](reconciliation-service/coding_convention.toml).

State
- Pass request data through parameters: `ctx` (read-only) and a typed state. Never store it on `self`.
- `self` holds only what belongs to the class for its whole life: clients, stores, limits, settings, locks.
- Return one result. If a method handles several items, return `data`, `failed_keys` and `messages`.
- At most five parameters besides `self` and `ctx`. Above that, use a typed state or a frozen dataclass.
- Never rename an E2A hook parameter, a state field, or a stored or public name.

Names
- keys: `order_keys` | table: `order_list` | table by key: `orders_by_key`
- structure: `order_state` or `order` | changed by the method: `order_draft` | context: `ctx`
- output: `result.data`, `result.failed_keys`, `result.messages`
- local: `total_amount` | class-wide: `self._limits` | constant: `MAX_ITEMS`
- No single letters or generic names such as `data`, `raw` or `item` for parameters.

Working order
1. Read the requirement or invariant. If behaviour changes, change that text first and get it agreed.
2. Write the code and the test, and link them in [`specs/`](specs/README.md).
3. Update the README, design documents and changelog.
4. Run the verify commands below.

Existing code: apply this to what you add or change. Do not rename other code on the way.

## Rules for changes
1. **Spec first.** Read the use case, rules and invariants your change touches. If behaviour changes, change the requirement or design document in the same change.
2. **Never weaken an invariant.** I-1 to I-8 are not tuned per feature. An exception needs a new decision record and a changed invariant, reviewed by a person.
3. **A model proposes; rules decide.** No model output changes state without `validate` against current state, both when stored and again when executed (I-5). Never let an agent post to the ledger.
4. **Search is bounded.** A truncated search is AMBIGUOUS, never "no match". Do not raise bounds to hide ambiguity.
5. **Reuse the framework.** Claims, consumers, leases and identity come from E2A. Do not re-implement them.
6. **Every acceptance criterion has a test.** Add or update the test, then update [specs/traceability.toml](specs/traceability.toml) and [specs/invariants.toml](specs/invariants.toml).
7. **No secrets, project IDs, account IDs or personal data** in code, docs, tests or logs. Do not copy limits or amounts into new documents; refer to the requirement.

## Verify before you finish
```bash
python tools/validate_specs.py                              # links between specs, code and tests
python -m unittest discover -s tools -p "test_validate_specs.py"
python tools/validate_skills.py                             # if you touched skills/
(cd reconciliation-service && poetry install && poetry run pytest -q && poetry run python -m e2a.conformance --strict src)
aidlc-verify --project reconciliation-service --base origin/main   # the gate every pull request runs (needs a2c-framework installed)
```
The gate fails a change to `.a2c/` records or dependency declarations unless a maintainer applies the `aidlc:regeneration` label, and a change to infrastructure unless they apply `aidlc:allow-infra`. Do not apply these labels yourself.
Run only what your change touches, but `validate_specs.py` is cheap and should always pass.

## Known gaps
`python tools/validate_specs.py` prints invariants and requirements with no test and the reason. Currently it reports none; a passing link check still does not prove a test exercises an invariant, so review the mapping when you change either side.
