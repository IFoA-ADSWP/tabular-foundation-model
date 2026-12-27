# Plan — D5 verdict and record edges (#823)

**Status:** implemented — 2026-12-27. **Scope:** `scripts/diagnostics/d5_eudirectlapse.py` and its tests; no run or evidence change.

## What

- **Benchmark gap classification**: `_benchmark_direction(low, high)` separates an established linear
  gap (`linear`), an established reversed gap (`tabpfn`), a zero-covering interval (`straddles`) and
  fewer than two seeds (`unknown`). `verdict()` and the authored-only path return distinct
  conclusions/reasons for reversed vs straddling vs single-seed intervals; a reversed interval no
  longer claims "covers zero". `gap_closed_fraction` is computed only for an established positive
  benchmark gap (None otherwise), including the authored and engineered records.
- **t interval**: `_mean_and_interval` computes the two-sided 95% critical value with
  `scipy.stats.t.ppf(0.975, n - 1)` for the actual degrees of freedom, instead of falling back to
  1.96 for n > 11.
- **Seed flags**: `_regime_seeds` treats an explicit `--regime-seeds ""`, `","`, `"42,,44"` or
  non-numeric tokens as a named `SystemExit`; `--seed-range ""` likewise refuses.
- **`--skip-regimes` record**: records `seed=CV_SEED` (the ladder's fixed split seed) and
  `measurements["seeds"] = []` rather than the unused regime seeds.
- **Coverage label**: the engineered-regime `high < 0` branch is relabelled to say TabPFN overtakes
  when given the linear model's fitted log-odds, and that this is not evidence of feature coverage
  (the feature is circular; the authored regime is the non-circular test).

## Why

From the #463 retrospective review of #451/#456 (filed as #823). The original verdict treated a
reversed benchmark interval as zero-covering and emitted a nonsensical closed fraction (~1.28),
used a normal 1.96 critical value for every df > 10, silently accepted empty/non-numeric seed lists,
dropped the skip-regimes split seed and listed seeds that never ran, and labelled a circular
engineered overtake as supported feature coverage.

## Verification

- `pytest tests/test_d5_eudirectlapse.py -q` (50 passed) with repo-pinned numpy/pandas/sklearn/scipy.
- `ruff check` on both changed Python files; `./scripts/check.sh doclinks`, `docstatus`, `evidence`.
