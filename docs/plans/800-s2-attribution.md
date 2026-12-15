# Plan — S2 signed, block-aware TFM-vs-GLM attribution comparison on `eudirectlapse` (#800)

**Status:** Current — code-review corrections in progress; the prior host result is superseded (2026-12-15).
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

**What did not run.** The environment recorded in `results/20261215T015806Z/manifest.json`
had no local v3 checkpoint and no scientific Python stack for the TFM arm. The run therefore
records `tfm.status = untested` and an `UNTESTED` verdict. The bar, the falsifier and the three
verdict branches are implemented and tested but are **not** evaluated; the script does not read
the v2.5 D2 table as this run's attribution and no TFM number was fabricated or borrowed.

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
within-block rank-agreement diagnostic.

## Review correction plan (2026-12-15)

The code review of PR #801 found four implementation defects and several record defects. This
section records the corrections before the code changes.

1. **Use the one-hot design.** Encode categoricals as one-hot levels with one explicit reference
   level dropped per categorical; keep numeric columns unchanged. The two arms share the design.
   Record the D1 one-hot width (`9 numeric + 54 levels = 63`) and the actual 54-column design
   (reference levels dropped) in `preprocessing`.
2. **Pre-register blocks by type/role, not only numeric connected components.** Keep `premium`
   explicit (`prem_final`, `prem_last`, `prem_market`, `prem_pure`). Group remaining features by
   the variable roles in the dataset documentation: `policyholder` (`polholder_*`), `policy`
   (`policy_age`, `policy_nbcontract`, `policy_caruse`, `prem_freqperyear`), and `vehicle`
   (`vehicl_*`). Any unknown feature stays a singleton block. Correlation is still used for the
   premium correlation/VIF record and within-block diagnostics, not to invent the role blocks.
3. **Use magnitudes for attribution magnitude and signs only for direction.** TFM block magnitude
   is the sum of `abs(permutation drop)` over the source feature's encoded columns. TFM signed
   total is the sum of `sign(direction) * abs(importance)`; a block sign is the sign of that sum.
   The rank uses magnitude. A negative permutation drop must not lower a block's magnitude or flip
   its direction. Within-block rank agreement uses the same magnitudes.
4. **Make the verdict branches honest.** The collinearity branch requires the block bar AND at
   least one multi-feature block tested for within-block rank agreement with no evidence better
   than chance. If the bar holds but no within-block test is possible, record `UNRESOLVED`; do not
   call it a collinearity artefact. Keep the mixed block-agreement/within-block-order branch
   documented as the outcome for a bar-met result with within-block order better than chance.
5. **Fix the record.** Remove the ghost `20261215T014609Z` index row; keep index ordering and count
   correct. Write repository-relative artifact and dataset paths where possible. Ensure a new run
   records a clean revision (`dirty: false`) because code is committed before the run. State the
   exact run command in the result section and mark the earlier host run superseded.

The correction must not change the pre-registered row cap, dataset hash, folds, seed, or bar.

## Superseded host v3 result (removed after review)

The earlier host v3 run was computed before the review corrections: it used ordinal categorical
codes and raw signed permutation values as magnitudes. It is superseded and is not part of the
current results tree; the corrected run is recorded below when complete.

