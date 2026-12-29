# Plan — prepare the TabPFN v4 version-drift re-test

**Status:** Current — the preparation is implemented with this change, 2026-12-08. The run is a paid
hosted launch, authorised by the owner on 2026-12-08 (Decisions, below). It ran on 2026-12-13
(Outcome, at the end); the write-up is master report §25.
**Origin:** #775. Prior Labs released TabPFN-4 on 2026-12-02, which fires the second trigger of the
re-test policy (master report §15.1). Precedent: #186 (v3.5, §16) and #222 (§24).

## Decisions — owner, 2026-12-08, recorded before any spend

1. **Spend authorised** for the whole scope below. The no-spend quote at seed 42 (`tabpfn-client`
   0.11.4, 2026-12-08) is 9,919,150 credits for both arms; three seeds make it about **29.8M**, of a
   180M limit. The quote is a floor: §16.7 found small-dataset quotes under-quoted.
2. **All four datasets run**, including the three whose licence is unverified (`spanish_motor_freq`
   and `spanish_motor_severity`, #737; `bemtl97_amount`, `data/README.md`). The write-up states that
   they ran as documented unknowns.
3. **Server-default ensembles**: 8 estimators for v3.5, 4 for v4. The runner keeps each default; the
   write-up states both, so the comparison reads as each model as shipped, not a matched ensemble.
4. **The committed v3.5 prediction stores are renamed before the run**, as §22 renamed its superseded
   set, so the client 0.6.0 stores and the fresh 0.11.4 stores both stay in the tree.
5. **Three seeds**: 42, 7 and 123, each a fresh pair of arms. Since #232 the regression folds follow
   `--seed`, so each seed is a different split; seed 42 is the one comparable with the committed
   v3.5 numbers.

## What the re-test is

`v3.5_default` against v4 on the four regression cells where TabPFN still loses or ties at v3.5, per
the #718 capture audit: `freMTPL2freq`, `bemtl97_amount`, `spanish_motor_severity`,
`spanish_motor_freq`. The design is §24.1's: both arms run fresh, on the same day, through
`run_frontier_benchmark.py --regression --save-predictions --seed 42 <dataset>`, so the test folds
and every non-TabPFN method's predictions are identical between the two arms and the model is the
only variable.

Out of scope: the policy-grouped fair-test cells, because TabPFN-4 is hosted-only and
`run_fair_test.py` uses the local package; and the classification tier, where every gap at v3.5 is
below 1% (#654).

## What this change does

1. **`analyze_regression_retest.py` takes the two versions as arguments.** It hardcoded
   `v3_default` against `v3.5_default`. `--versions OLD NEW` now defaults to that pair, so the
   committed v3-vs-v3.5 analyses reproduce byte for byte, and `--seed` defaults to 42. A non-default
   pair writes `version_retest_<ds>__<old>_vs_<new>.csv`, so the committed
   `version_retest_<ds>.csv` files are never overwritten.
2. **`preflight_version_retest.py` writes the pre-flight record before any fit.** #222's
   `results/issue-222-preflight/preflight.json` was assembled by hand; this script writes the same
   shape: UTC time, git commit and branch, interpreter, package versions, the `model_path` labels,
   the account's usage line, and one `estimate_cost` quote per dataset and version from the real
   fold shapes. `estimate_cost` uploads no data and uses no quota (§18.7). No fit is made.
3. **An isolated environment for the v4 client**, outside the lock. The repository `.venv` holds
   `tabpfn-client` 0.3.3, which every older verdict is stamped to, so `requirements.lock` is not
   touched. The v4 venv is git-ignored (`.venv*/`) and recorded by the pre-flight record.

## What the run must handle (not in the issue)

- **The committed v3.5 predictions would be overwritten.** The v3.5 arm writes
  `predictions/<ds>__seed42__v3.5_default.npz`, the path of the committed files, so the committed
  set is renamed first (Decision 4) and compared with the fresh one afterwards.
- **New run directories under `results/`** fail the `evidence` check unless the pull request is
  labelled `evidence-change`.
- **Afterwards:** §25 of the master report, `docs/MODEL_VERSIONS.md`, `docs/REPORT_REGISTRY.md`
  and `TASKS.md` (§15.3 steps 4–6).

## Verification

`./scripts/bootstrap_dev.sh && .venv/bin/pytest tests/ -q`, and `./scripts/check.sh`. Both new code
paths are tested offline: the analysis on synthetic prediction stores, the pre-flight with the
client stubbed, so no test reaches the API.

## Outcome — 2026-12-13

- **The run.** Six arms, seeds 42, 7 and 123, each v3.5 then v4, 12:16–18:48 UTC at commit
  `98a8cb0`. 29,757,450 credits, exactly the quote. One network drop during seed 123's v3.5 arm was
  absorbed by the client's re-polling; nothing was refitted.
- **The result** (§25). v4 beats v3.5 and LightGBM on all 60 folds. The three v3.5 losses become
  paired-significant wins at every seed, and the `spanish_motor_freq` tie becomes a win. MAE moves
  the other way: v4's predictions are much less biased low than v3.5's.
- **The renamed stores, compared** (Decision 4, §25.4). Today's v3.5 arm reproduces the committed
  `bemtl97_amount` store, but not the three September ones, whose means are lower today. The
  baselines reproduce exactly. The cause is not identified.
- **Done afterwards:** §25, `docs/MODEL_VERSIONS.md`, `docs/REPORT_REGISTRY.md`, `TASKS.md`, and
  a dated note on §24.5's fold statement, which predates #232.
