# Recall Delta

Recall Delta is a standalone GenLayer Intelligent Contract that identifies which inventory lots entered the scope of a published recall expansion. A warehouse or supplier contract can register two FDA notices once and query the resulting comparison for many lots.

The receipt describes the historical scope of the two publications. A `NO_MATCH` result only applies to that pair. The FDA pages used in the example now mark the case closed as a market withdrawal.

## Contract interface

| Method | Behavior |
| --- | --- |
| `register_expansion(original_slug, revised_slug)` | Verifies an FDA notice pair and returns the comparison ID. Pass each FDA URL's final path component. |
| `get_comparison(comparison_id)` | Returns the canonical JSON receipt or an empty string for an unknown ID. |
| `compare_lot(comparison_id, upc, lot, expiration)` | Checks an exact 12-digit UPC, lot code, and expiration in `MM/YY` format. |

| Result | Meaning |
| --- | --- |
| `NEWLY_COVERED` | The lot matches the expanded scope and was absent from the original scope. |
| `ALREADY_COVERED` | The lot matches the original scope. |
| `NO_MATCH` | The complete identity matches neither snapshot. |
| `REVIEW_REQUIRED` | The comparison is unknown or the lot identity is incomplete or malformed. |

## Evidence and consensus

1. The contract constructs URLs on the FDA recall notice route and fetches both pages with GenLayer's web API. A bounded HTML reader extracts the notice details and accepts a single-product table with explicit UPCs, lot codes, and expiration months. It expands only the combinations in each row.
2. Code checks the issuer, product, chronological order, and a strict scope expansion. The LLM reads both narratives and their tables to verify that the new notice consolidates the same recall and that the table fully specifies its scope. It must cite a verbatim excerpt from the new notice.
3. Every validator independently repeats the fetch, parsing, and semantic assessment. The equivalence rule requires identical canonical receipts. The evidence hashes cover normalized titles, dates, text, and scope, so a semantic disagreement or a source change rejects the proposal. Valid excerpts may vary.
4. The accepted receipt contains the schema version, issuer, product, relation, and two snapshots. Each snapshot holds its source URL, FDA publication date, SHA-256 evidence hash, and sorted scope. The receipt's SHA-256 is its ID. Repeating the same comparison yields the same ID. A changed source yields another ID, preserving the prior receipt.

Version 1 handles full expansions for one product. It requires exact lot codes and month-level expiration dates. Notices with scope corrections, merged cells, unsupported scope columns, or required attachments need separate review. [GenLayer Equivalence Principle](https://docs.genlayer.com/developers/intelligent-contracts/equivalence-principle)

## Verified Studionet deployment

The FDA comparison and lot queries below were verified against finalized state on GenLayer Studionet. The saved receipt contains six original and eight revised UPC, lot, and expiration combinations. [Deployed contract in GenLayer Explorer](https://explorer-studio.genlayer.com/address/0x4392E94A637Bd1816C5E806B36CBDCd2ac1b69D3)

Use this comparison ID with `get_comparison` or `compare_lot` on that deployment.

```text
56f6361bd5dfb0e2c3ab0c49c60ac974ee6d816d72f83d46ba344f52588151bf
```

## Reproduce the demo

Register the March 27 and April 10, 2026 FDA pages using these slugs. [Original FDA notice][original] · [Expanded FDA notice][revised]

```text
blueroot-health-issues-voluntary-allergy-alert-undeclared-egg-hazelnut-and-soy-vital-nutrients-aller
blueroot-health-expands-voluntary-allergy-alert-undeclared-egg-hazelnut-and-soy-vital-nutrients
```

Read `compare_lot` using the comparison ID returned by the registration transaction.

| UPC | Lot | Expiration | Expected |
| --- | --- | --- | --- |
| `693465000083` | `25E04` | `05/27` | `NEWLY_COVERED` |
| `693465524114` | `25E04` | `05/27` | `NEWLY_COVERED` |
| `693465000083` | `25E04-B` | `05/27` | `ALREADY_COVERED` |
| `693465000090` | `25E04` | `05/27` | `NO_MATCH` |
| `693465000083` | `25E04` | Empty | `REVIEW_REQUIRED` |

## Run locally

Requires Python 3.12+. The pinned testing suite supports the contract's GenVM 0.2 runner. The first run downloads the SDK from GenLayer's GitHub release.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
GENVM_VERSION=v0.2.16 genvm-lint check contracts/recall_delta.py
python -m pytest -q
```

The integration test runs five GLSim validators using local web and model fixtures. It checks that matching source copies reach agreement and that divergent copies result in five disagreement votes and an undetermined transaction. [GenLayer testing documentation](https://docs.genlayer.com/developers/intelligent-contracts/testing)

```sh
python -m pytest tests/integration -q
```

[original]: https://www.fda.gov/safety/recalls-market-withdrawals-safety-alerts/blueroot-health-issues-voluntary-allergy-alert-undeclared-egg-hazelnut-and-soy-vital-nutrients-aller
[revised]: https://www.fda.gov/safety/recalls-market-withdrawals-safety-alerts/blueroot-health-expands-voluntary-allergy-alert-undeclared-egg-hazelnut-and-soy-vital-nutrients
