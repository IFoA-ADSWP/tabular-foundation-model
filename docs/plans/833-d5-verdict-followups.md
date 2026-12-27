# Plan — D5 verdict edge follow-ups (#833)

**Status:** implemented — 2026-12-27. **Scope:** `scripts/diagnostics/d5_eudirectlapse.py` and its tests; no run or evidence change.

## What

- **JSON-safe intervals and bounds**: one `_nullable_round` helper maps NaN to `None`, and every
  interval (`benchmark_interval`, `engineered_interval`, `authored_interval`) and
  single-seed-undefined field (`se_delta`, gap fractions) uses it. `_mean_and_interval` returns
  NaNs for empty or one-seed input without calling `.mean()` on an empty array.
- **Insufficient seeds**: fewer than two engineered or authored seeds returns an explicit
  insufficient-seed verdict/`None` closure instead of a conclusion from an undefined interval;
  `authored_closes_gap` is `None` (not `False`) when its interval is undefined.
- **Circular coverage labels**: the engineered parity and small-residual branches no longer say
  "supported at this resolution" or "partly supported"; they say the circular engineered feature
  is not evidence of feature coverage.
- **Authored-only verdict**: checks `authored_closes_gap` before concluding the summary closes an
  established gap; a non-closing authored summary reports that it does not close the gap. The
  linear return now carries `benchmark_interval`, `benchmark_gap_direction` and
  `benchmark_gap_favours_linear`.
- **Negative seeds**: `_regime_seeds` parses signed ranges and refuses any negative seed with a
  named `SystemExit`.

## Why

Follow-up soft findings from the #463 review of #823 (filed as #833). The 66-seed record path
could emit non-standard NaN JSON tokens, a one-seed path could claim a closed interval or parity,
the engineered labels implied non-circular feature coverage, the authored-only linear branch
ignored whether the authored summary closed the gap, and negative explicit seeds reached sklearn
as an uncaught error.

## Verification

- `pytest tests/test_d5_eudirectlapse.py -q` (69 passed) with repo-pinned numpy/pandas/sklearn/scipy.
- `ruff check` on both changed Python files; `./scripts/check.sh doclinks`, `docstatus`, `evidence`.
