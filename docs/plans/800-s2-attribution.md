# Plan — S2 signed, block-aware TFM-vs-GLM attribution comparison on `eudirectlapse` (#800)

**Status:** Current — pre-registration and GLM arm executed; TFM arm blocked in the offline container (2026-12-15).
**Origin:** issue #800 (Study B / S2).
**Design inputs:** `docs/experiments/diagnostics/d5_eudirectlapse_explanation.md` and
`docs/plans/d2-feature-importance.md`. The two `docs/shared/explainability_*` documents named by
the ticket were not present in this worktree; the pre-registered method is therefore restated
below and in the script so the run does not depend on an absent file.

## Question and pre-registered bar

The D2 comparison read a top-ten Jaccard of 0.54 between TabPFN and the GLM as a feature
disagreement, but the premium block (`prem_final`, `prem_last`, `prem_market`, `prem_pure`) is
collinear: `prem_final`–`prem_pure` r = 0.990542 (reported as 0.991) and the D1 max VIF is
92.848884 (92.8). S2 tests whether the apparent disagreement is a collinearity artefact of
feature-level ranks or a genuine disagreement about which blocks the models rely on.

- **Bar.** Block-level Spearman between TFM attribution totals and GLM coefficient magnitudes
  >= 0.8, with signed agreement on the top blocks.
- **Falsifier / collinearity branch.** If block Spearman >= 0.8 **and** within-block rank
  agreement is no better than chance (one-sided exact permutation p >= 0.05), record the
  top-ten Jaccard as a collinearity artefact rather than a genuine feature disagreement.
- **Genuine-disagreement branch.** If block Spearman < 0.8, record genuine block-level rank
  disagreement.
- **Signed branch.** Any opposite sign between TFM and GLM on a top block is reportable.

## Working set and models

- **Fixed 2,000-row working set**, stratified from the 23,060-row `eudirectlapse` table (seed
  42); five stratified folds over those rows. Every table in the artifact states the 2,000-row
  cap.
- **TFM arm.** `v3_default` TabPFN, regenerated for this study. The v2.5 D2 table is a test
  fixture only and is never read as this run's attribution. Attribution is held-out permutation
  importance (drop in ROC AUC, three repeats) averaged over folds; direction is the sign of the
  feature–prediction Spearman correlation on the held-out rows.
- **GLM arm.** The benchmark's `logisticglm` (`LogisticRegression(penalty=None, solver="lbfgs",
  max_iter=20000, random_state=0)`) on the benchmark encoding (sorted category codes, missing
  to 0), fitted on the same rows and folds. Every fold records its iteration count and
  convergence. Raw coefficients and training-SD-standardised coefficients are recorded; signs
  are identical, and standardised magnitudes are the scale-free attribution used for block
  magnitudes (raw magnitudes are a sensitivity column).
- **No token spend.** The TFM arm is the local checkpoint route only; no hosted API call is made.

## Feature blocks — pre-registered before looking at importance

Blocks are computed from the feature correlation matrix and VIF alone, before any model is
fitted:

1. The premium block is explicitly named: `prem_final`, `prem_last`, `prem_market`,
   `prem_pure`. Its maximum pairwise |r| is 0.990542 and max VIF is 92.848884.
2. Numeric features whose |r| >= 0.5 are grouped by connected components (this adds the
   two-feature `vehicl_age` / `vehicl_agepurchase` block, r = 0.598112).
3. Remaining numeric features and every categorical feature are singleton blocks.

The artifact records the correlation matrix, per-feature VIF, the threshold rule, and the block
assignment before any attribution or coefficient is added.

## Measurements

- **Block-level Spearman:** Spearman over all blocks between total TFM importance and total
  |GLM standardised coefficient|. The raw-coefficient variant is recorded as a sensitivity.
- **Top-ten Jaccard:** TFM and GLM top-ten sets, Jaccard index, and the chance-overlap baseline
  for two independent 10-subsets of 18 features (`k^2/N / (2k - k^2/N)` = 0.384615).
- **Signed agreement per top block:** sign of the TFM signed block attribution against the sign
  of the summed GLM coefficient for each top block; opposite signs are flagged.
- **Within-block rank agreement:** Spearman of TFM vs |GLM coefficient| ranks inside each
  multi-feature block, with an exact permutation null (one-sided p-value; Monte Carlo above
  seven features).

## Artifact and reproduction

The script is `scripts/diagnostics/s2_attribution.py`. One run writes a new directory under
`results/<run_id>/` containing `artifact.json`, `manifest.json` (command, revision, environment
pins, dataset hash, artifact path), the CSV tables (`feature_table.csv`, `block_table.csv`,
`fold_table.csv`), and a `README.md`. An existing run directory is refused, never overwritten.
No committed evidence is modified.

## Tests and verification

- `tests/test_s2_attribution.py` covers the pure seams without fitting TabPFN: stratified cap
  and folds, block pre-registration and premium constants, chance-overlap formula, signed
  agreement, exact within-block permutation p-values, the three verdict branches, the
  2,000-row cap in every table, refusal to overwrite a run directory, and the UNTESTED branch
  (no block may be ranked or marked top when the TFM arm is absent).
- `./scripts/check.sh` (or the applicable checks in this environment) plus `ruff` and the full
  `pytest` suite where the locked environment is available.

## Amendment — execution status in the offline analysis container (2026-12-15)

**What ran.** The pre-registration and the benchmark `logisticglm` specification
(`penalty=None`, raised `max_iter`) on the fixed 2,000-row working set (five stratified folds,
seed 42); because scikit-learn is absent here the fit ran through the script's pure-Python
Newton-IRLS fallback, which solves the same unpenalised logistic MLE and records its backend.
A new run directory under `results/` records the command, revision, environment pins, dataset
SHA-256 and artifact path. The GLM converged on 5/5 folds. The block pre-registration (premium
block explicitly named; `prem_final`–`prem_pure` r = 0.990542; max VIF 92.84955 on
`prem_final`) was computed from the correlation matrix before any attribution.

**What did not run.** The `v3_default` TFM arm could not be regenerated in this container: it
has no NumPy, pandas, scikit-learn, SciPy, torch or `tabpfn`, no network egress (PyPI, GitHub
and Debian mirrors time out), and no local v3 checkpoint. The run therefore records
`tfm.status = untested` and an `UNTESTED` verdict. The bar, the falsifier and the three verdict
branches are implemented and tested but are **not** evaluated; the v2.5 D2 table was not read as
this run's attribution and no TFM number was fabricated or borrowed.

**A defect this run corrected.** When the TFM arm was absent, the block table still assigned
alphabetical `tfm_block_rank` values and marked three blocks `is_top_block: true`, which reads as
a ranking that was never computed. The table now leaves the rank null, sets `is_top_block` false
and preserves the pre-registered block order; a test pins it. The manifest's `dirty` flag also
ignores the untracked run directory the script itself creates, so a clean revision can be
recorded.

**Completion command (locked environment, local checkpoint only; no hosted call).**

```bash
TABPFN_MODEL_PATH=/path/to/tabpfn-v3-classifier-v3_default.ckpt \
  .venv/bin/python scripts/diagnostics/s2_attribution.py --run-id <new-utc-run-id>
```

That run must leave every table at the fixed 2,000-row cap and will evaluate block-level
Spearman, top-ten Jaccard against the chance baseline, signed agreement per top block and the
within-block rank-agreement diagnostic. The two `docs/shared/explainability_*` documents named
by #800 are absent from this worktree; the method is restated here and in the script so the run
does not depend on an absent file.

## Result — completed host v3 run (2026-12-15)

The local v3 checkpoint ran on the host with the locked environment. The new run is listed in
`results/INDEX.md` and retains the earlier `UNTESTED` run as its own record.

- **Verdict: `genuine_rank_disagreement`.** Block-level Spearman is **0.450549**, below the 0.8
  bar. Top-ten Jaccard is **0.666667** against the chance baseline **0.384615**.
- TFM test AUC (five folds) is **0.542029**; GLM test AUC is **0.574007**; both arms use the
  same fixed 2,000-row working set.
- Top TFM blocks are `polholder_BMCevol`, `vehicle_age` and `prem_freqperyear`; all three agree
  in sign with the GLM. No top block has an opposite sign.
- The premium block ranks **14th** for the TFM and **1st** for the GLM; its opposite sign is not
  a top-block sign report. Within-block rank agreement is better than chance only in the
  premium block (`p = 0.5` in the two-feature vehicle block; singleton blocks have no within-block
  rank test).
- This result is on the fixed 2,000-row working set, not the full 23,060-row table. The TFM
  attribution is held-out permutation importance with the sign taken from the feature-prediction
  Spearman correlation.

