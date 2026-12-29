# Plan — dataset review across lapse, frequency and severity (#772)

**Status:** current — implemented, 2026-12-04.

## What

A supplementary, cross-campaign review of every dataset the programme has used, so future
research can see the data, its task, its provenance and its known defects in one place.

- `docs/shared/DATASET_REVIEW.md` — the analysis. Owns no new number; it quotes the dataset
  README, the fine-tuning results matrix and the frontier evidence, and reports measurements
  computed directly from the committed CSVs.
- `docs/analyses/data/dataset_review.csv` — the machine-readable inventory.
- `scripts/analyses/dataset_review.py` — regenerates the tables; `--check` fails on drift.
- `tests/test_dataset_review.py` — runs `--check` in CI.
- `docs/REPORT_REGISTRY.md` — one row.

## Why

The datasets are described in four places: `data/README.md` for provenance and licence, the
benchmark spec for target and drop lists, the fine-tuning results matrix for verdicts, and the
prepare script for transforms and leak exclusions. No single artifact lines them up by task
family, and two recent threads — the fine-tuning programme and the agentic feature search —
both needed exactly that view. The review is the missing index, not a new experiment.

## How the tables are made

The generator holds one registry entry per dataset-target pair and computes the descriptive
columns from `data/raw/*.csv`: rows, columns, missing cells, duplicate rows, constant columns,
and the target's class balance or scale. It also runs one generic rule for binary targets — a
single value of one column covering at least 10% of rows with a 0% or 100% target rate — and
records what it finds as a data-quality observation, not a verdict. This is how a temporal
proxy such as `uslapseagent`'s `DJIA` becomes visible without a bespoke check per dataset.

Every quoted number (verdicts, licences, drop lists) keeps its owning document; the review
restates none of them.

## Verification

- `python scripts/analyses/dataset_review.py --check`
- `.venv/bin/pytest tests/test_dataset_review.py -q`
- `./scripts/check.sh doclinks docstatus citation evidence ruff`

## Out of scope

- New runs, new captures, new verdicts.
- Any change to a dataset's `drop` list, licence status or benchmark spec.
- Resolving the Spanish portfolio's licence (#737).
- Re-deriving the fine-tuning or frontier numbers.

## Risks

- The separator rule is descriptive and will flag real structure as well as defects; the note
  states the rule and leaves adjudication to the owning dataset.
- A large CSV read makes the check slower than a pure-text check; the test is marked with its
  runtime if it becomes a problem.
