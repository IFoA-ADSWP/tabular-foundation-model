# Plan — S2 signed, block-aware TFM-vs-GLM attribution comparison on `eudirectlapse` (#800)

**Status:** Current — corrected host v3 run recorded (2026-12-15).
**Origin:** issue #800 (Study B / S2).
**Design inputs:** `docs/experiments/diagnostics/d5_eudirectlapse_explanation.md` and
`docs/plans/d2-feature-importance.md`. The pre-registered method is restated below and in the
script.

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
- **Encoding.** The two arms share one one-hot design: categoricals are one-hot encoded with
  the first sorted level as the reference level dropped; numeric columns are unchanged. The
  full one-hot width is 63 columns (9 numeric + 54 levels); dropping one reference level per
  categorical gives 54 fitted design columns. Both arms see the same design on every fold.
- **TFM arm.** `v3_default` TabPFN, regenerated for this study from the local checkpoint. The
  v2.5 D2 table is a test fixture only and is never read as this run's attribution. Attribution
  is held-out permutation importance (absolute drop in ROC AUC, three repeats) summed over the
  source feature's design columns and averaged over folds. Direction is kept separate: the sign
  of the feature–prediction Spearman correlation on the held-out rows multiplies the absolute
  design-column drop to form the signed attribution. Magnitude never takes a negative value.
- **GLM arm.** The benchmark's `logisticglm` (`LogisticRegression(penalty=None, solver="lbfgs",
  max_iter=20000, random_state=0)`) on the shared one-hot design, fitted on the same rows and
  folds. Every fold records its iteration count and convergence. Raw coefficients and
  training-SD-standardised coefficients are recorded per feature (summed over the feature's
  design columns); standardised absolute magnitude is the block attribution (raw magnitude is
  a sensitivity column).
- **No token spend.** The TFM arm is the local checkpoint route only; no hosted API call is made.

## Feature blocks — pre-registered before looking at importance

Blocks are assigned from variable roles, before any model is fitted:

1. The premium block is explicitly named: `prem_final`, `prem_last`, `prem_market`,
   `prem_pure`. Its maximum pairwise |r| is 0.990542 and max VIF is 92.84955 on `prem_final`.
2. Remaining features are grouped by variable role: `policyholder` (`polholder_*`), `policy`
   (`policy_age`, `policy_nbcontract`, `policy_caruse`, `prem_freqperyear`), and `vehicle`
   (`vehicl_*`).
3. Any unknown feature stays a singleton block.

The artifact records the correlation matrix, per-feature VIF, the role rule, and the block
assignment before any attribution or coefficient is added. Correlation is used for the premium
correlation/VIF record and within-block diagnostics, not to invent the role blocks.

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

## Execution amendment — host v3 run (2026-12-15)

**What ran.** The corrected study ran in the repository's locked environment with the local
`v3_default` checkpoint on the host CPU; no hosted API call was made and no token was spent. The
GLM used the benchmark `logisticglm` specification (`penalty=None`, raised `max_iter`) on the
shared 54-column one-hot design and converged on 5/5 folds through the scikit-learn backend. One
run directory under `results/` records the command, clean revision, environment pins, dataset
SHA-256 and artifact path. The block pre-registration (premium block explicitly named;
`prem_final`–`prem_pure` r = 0.990542; max VIF 92.84955 on `prem_final`) was recorded before any
attribution.

**Earlier UNTESTED run (historical record, kept unedited).** The preserved earlier run was
produced where the TFM arm was unavailable: it records `tfm.status = untested` and an
`UNTESTED` verdict. Its artifact predates the provenance fix and still stamps
`n_estimators: 1` / `fit_mode` although no model was constructed, and its README/artifact retain
container paths and the old wording that called it the current run artifact. It remains in
`results/` unedited as the historical environment record, not as this study's result.

**A defect that run corrected.** When the TFM arm was absent, the block table still assigned
alphabetical `tfm_block_rank` values and marked three blocks `is_top_block: true`, which reads as
a ranking that was never computed. The table now leaves the rank null, sets `is_top_block` false
and preserves the pre-registered block order; a test pins it. The manifest's `dirty` flag also
ignores the untracked run directory the script itself creates, so a clean revision can be
recorded.

The exact run command is recorded in the Result section below. Every table in the run stays at
the fixed 2,000-row cap.

## Review corrections applied (2026-12-15)

The code review of PR #801 found four implementation defects and several record defects. This
section records the corrections implemented before the final host run.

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
5. **Fix the record.** Remove the ghost run row from the index; keep index ordering and count
   correct. Write repository-relative artifact and dataset paths where possible. Ensure a new run
   records a clean revision (`dirty: false`) because code is committed before the run. State the
   exact run command in the result section and mark the earlier host run superseded.

The correction must not change the pre-registered row cap, dataset hash, folds, seed, or bar.

## Result — corrected host v3 run (2026-12-15)

The corrected run is recorded in `results/INDEX.md` as a `diagnostics` / `eudirectlapse` run; its
manifest records a clean revision (`dirty: false`), the locked package pins (`numpy` 1.26.4,
`pandas` 2.3.3, `scikit-learn` 1.6.1, `scipy` 1.17.1, `tabpfn` 8.5.0, `tabpfn-client` 0.3.3,
`torch` 2.13.0), repository-relative paths and the `.venv/bin/python` invocation. The manifest
omits the `keys.env` source line because that file can hold credentials; this run made no hosted
call.

**Exact run command (locked environment, local checkpoint only; no hosted call).**

```bash
set -a; source ~/.config/tfm/keys.env; set +a
RUN_ID=$(date -u +%Y%m%dT%H%M%SZ)
SSL_CERT_FILE="$(.venv/bin/python -c 'import certifi; print(certifi.where())')" \
TABPFN_MODEL_PATH="$HOME/.cache/tabpfn/tabpfn-v3-classifier-v3_default.ckpt" \
  .venv/bin/python -u scripts/diagnostics/s2_attribution.py --run-id "$RUN_ID"
```

where `RUN_ID` is the UTC timestamp naming the run directory under `results/`.

- **Verdict: `genuine_rank_disagreement`.** Block-level Spearman is **0.2**, below the 0.8 bar.
  Top-ten Jaccard is **0.538462** against the chance baseline **0.384615** (p = 0.184218; the
  disagreement is not explained by the block bar).
- **Top finding / actuarial-review flag.** The top block `vehicle` has opposite signs: TFM sign
  **+1** (magnitude **0.126716**) against GLM sign **-1** (magnitude **3.204445**). This is
  reportable and flagged for actuarial review; the artifact/README carry
  `actuarial_review_required: true`.
- TFM test AUC (five folds) is **0.542984**; GLM test AUC is **0.567932**; both arms use the
  same fixed 2,000-row working set and the shared 54-column one-hot design (63 full one-hot width).
- Block ranks: `vehicle` 1, `policyholder` 2 (same sign), `policy` 3 (same sign), `premium` 4
  (same sign). GLM top-ten ordering uses the same absolute standardised magnitude as the feature
  ranks.
- Within-block rank agreement is better than chance only in `policyholder` (one-sided exact
  permutation p = 0.041667, Spearman 0.9); `vehicle` p = 0.066667, `policy` p = 0.166667,
  `premium` p = 0.958333. This diagnostic does not change the verdict because the block-level bar
  failed.
- The result is on the fixed **2,000-row working set**, not the full 23,060-row table. TFM
  attribution is held-out permutation importance with magnitude and sign kept separate; GLM
  attribution uses training-SD-standardised coefficients. Raw-coefficient sensitivity and per-fold
  convergence are in the artifact.

The preserved earlier UNTESTED run is a separate historical environment record (not this study's
result). The superseded pre-review host run (ordinal codes, raw signed drops used as magnitudes)
was removed from the current results tree.

