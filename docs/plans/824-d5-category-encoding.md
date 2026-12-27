# Plan — fit D5 category codes on train and map test through them (#824)

**Status:** implemented — 2026-12-27. **Scope:** `scripts/diagnostics/d5_eudirectlapse.py` and its tests; no run or record change.

## What

- Add `fit_codes(frame)` to capture the category vocabulary per non-numeric feature column from
  the training rows (the same sorted-vocabulary order `.astype("category")` produced).
- `coded(frame, categories=None)` applies a supplied vocabulary to encode a frame; a single-frame
  call still fits its own. Unseen and missing values map to 0 (the benchmark's `fillna` rule).
- `regime_frame("engineered")` fits the vocabulary on train and encodes train and test through it.
- `run_regimes` fits the vocabulary on `train_r` once per seed/regime and encodes `train_r` and
  `test_r` with that shared codebook.

## Why

From the #463 retrospective review of #451 (filed as #824): `coded()` ran `astype("category")`
independently on the 1,500-row train and 500-row test halves. Each half built its own sorted
vocabulary, so a level absent from one half shifted every later code and test-only levels became
codes the train model never saw — feeding misaligned categoricals to the linear and TabPFN arms
and `glm_logit`. D2 already fits on train only (`encode_features`).

## Verification

- New tests in `tests/test_d5_eudirectlapse.py`: train vocabulary keeps test codes aligned when a
  level is missing from test; unseen/test-only and missing levels map to 0.
- `pytest tests/test_d5_eudirectlapse.py -q`; `ruff check` on the changed Python; `./scripts/check.sh`.
