# Changelog

Newest first. [Keep a Changelog](https://keepachangelog.com). Released by commit and Cloud Run revision.

## 1 January 2027: E2A v1.30.0 and A2C v1.25.1
### Changed
- Pin `e2a-framework` and `e2a-adapters` to `v1.30.0`, `e2a-managed-providers` to `v0.8.2`, and A2C workflows (`aidlc-scaffold.yml`, `aidlc-verify.yml`) to `v1.25.1`.

## 1 January 2027
### Changed
- Move A2C reusable workflows (`aidlc-scaffold.yml`, `aidlc-verify.yml`) to `v1.25.0`.

## 31 December 2026: CODEOWNERS
### Added
- `.github/CODEOWNERS` (`* @subhamviky`) so changes to `coding_convention.toml`, CI and service files require owner review when enabled in a branch ruleset.

## 31 December 2026: the gate will block
### Changed
- **From 14 January 2027 the `aidlc-verify` gate fails a pull request** whose changed Python functions miss the coding standard (`enforcement = "block"`). Until then it reports, as before.
- `aidlc-scaffold` moves to A2C v1.24.0, so new code is generated in the convention the gate checks.
- The gate moves to A2C v1.24.0. `specs-ci` runs on every pull request, so it can be made a required check.

## 31 December 2026
### Changed
- **One failed item no longer stops a run** (BR-14). The settlement poll and the ledger retry finish the other items and report the failed keys with a message each; the feed cursor stays while an event of the page fails. Before, the first failure ended the run with an error: now the scheduled run succeeds, so watch the error log and the `ingest_failures` and `ledger_failures` of its answer. Without a failure the answers are as before.
- The triage agent's run state is typed (`TriageState`), and its hooks have complete types. Names that did not follow the coding standard are renamed: `Matcher.nearest(open_item_list)`, `duplicate_of(line_list)`, both repositories' `add_open_item(open_item)` and `match(open_item_list)`, and four private helpers. No behaviour, stored key, field, API or event changed.
- The `aidlc-verify` workflow moves to A2C v1.22.1, so the gate now checks changed Python functions against `coding_convention.toml` (`warn`). `aidlc-scaffold` stays on v1.21.0.

### Added
- `reconciliation-service/coding_convention.toml` (`e2a-default`, `warn`) and the rules of the [coding standard](https://github.com/subhamviky/e2a-framework/blob/main/docs/coding-standard.md) in `AGENTS.md`, the README and the design document. No service code changed, and nothing is checked against the convention yet.
- `tests/test_stored_contracts.py`: stored keys, document ids, field names, idempotency keys, the bank line fingerprint and the triage agent's state fields, compared with literal values.

## 29 December 2026
### Changed
- Pin E2A to v1.28.0 (its adapters stay at 1.17.0, from the same tag), optional managed providers to v0.7.0 and `capability-oriented-dsa` to v0.3.2. No service code changed.
- From DSA v0.3.1 and v0.3.2, for the matcher: a sum over more than 28 digits is exact, and a search that a bound cut short always says so. Amounts of normal length match as before.
- From managed providers v0.7.0, when the Gemini profile is used: e-mail addresses, card numbers and phone numbers are masked in log entries too. A numeric identifier of 13 to 19 digits can be masked with them.
- The `aidlc-verify` and `aidlc-scaffold` workflows move to A2C v1.21.0. A label is now an allowance only when a maintainer who did not open the pull request set it after the last push.

## 28 December 2026
### Changed
- Pin E2A to v1.27.0, its adapters to 1.17.0 (same tag) and optional managed providers to v0.6.1. No service code changed.

## 24 December 2026
### Changed
- Pin E2A to v1.22.0, its adapters to 1.14.0 (same tag) and optional managed providers to v0.4.1. No service code changed.
- From the same releases, for the consumer: a result that the store cannot hold completes the message instead of blocking it, and an error for one message no longer stops the next ones.
- A service token goes only to the exact scheme, host and port that is configured. A tool without a transport is refused instead of reporting a success, and retrieval needs a tenant.
- Pin E2A to v1.20.2, its adapters to 1.13.1 (same tag) and optional managed providers to v0.3.3. No service code changed.
- The DynamoDB and Firestore stores now recognise their own write when the database's answer was lost, so a saved write is not reported as a conflict. Each write stores one extra field; existing data needs no change.
- From the same releases, for the consumer: a dead letter without a key or a tenant is not replayed any more. It stays in the dead-letter queue and is reported in `unresolved` on every run.

## 22 December 2026
### Added
- **The published API contract (`reconciliation-service/api/`):**
  - `openapi.json` is the app's own OpenAPI document, written by `scripts/export_openapi.py`.
  - `examples.json` holds ten synthetic requests: statement lines, a short payment, the settlement poll and ledger retry, lines and exceptions, accepting a proposal, and the `/service/v1` calls another service makes.
  - `tests/test_api_contract.py` fails while the committed document differs from the app's. It also checks that the routes it finds are the documented operations, and that every example's parameters are documented and its body is accepted by the route's own model, without running a handler.
  - The showcase's API request builder reads both files at a pinned commit.

## 19 December 2026
### Changed
- Pin E2A and adapters to v1.18.0 and optional managed providers to v0.2.7. `build_triage_llm` keeps its simulated rules and delegates profile selection to `e2a.build_profile_llm`.

## 28 November 2026
### Added
- Engineering records (`docs/engineering/`).

## 27 November 2026 (GCP-02 Phase B)
### Added
- Correlation id: one JSON log line per request carrying `X-Correlation-Id`.
### Fixed
- Resolving with an adjustment consumes the settlement's open item (found by the cloud scenario: open items piled up and the current run's settlement fell out of the candidates).

## 26 November 2026 (GCP-02 Phase A)
### Added
- `POST /service/v1/exceptions/{line_id}/resolve`: close an exception only when the ledger shows the adjustment.

## 25 November 2026 (GCP-01)
### Added
- Google Cloud deployment: Cloud Run, Firestore repository, Pub/Sub push delivery, scheduled run.

## Earlier
- The completed project rebuilt from the spike on the E2A and A2C frameworks (AWS reference deployment).
