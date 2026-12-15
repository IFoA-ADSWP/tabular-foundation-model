# S2 attribution run — 20261215T191558Z

> **Status:** run artifact. **Row cap:** every table in this run is on the fixed **2000-row** working set (1599 train / 401 test per fold, 5 folds, seed 42).

- **Verdict:** `genuine_rank_disagreement`
- **Reading:** block-level Spearman 0.2 is below the 0.8 bar: record genuine rank disagreement rather than a collinearity artefact; OPPOSITE SIGN on top block(s) ['vehicle'] -- reportable and flagged for actuarial review
- **Dataset SHA-256:** `c05777d10cdc18f55b2562f732212ddb61d8ffe56c9403f2b352cde008098850`
- **Artifact:** `artifact.json` (`results/20261215T191558Z/artifact.json`)
- **No token spend:** yes (local route only)

## Pre-registered blocks (variable roles)

_All blocks below use the 2000-row cap for the attribution tables; blocks are assigned by variable role before fitting. The correlation matrix on 23,060 rows is retained for premium/VIF and within-block diagnostics._

| block | features | size | max_abs_r | row_cap |
| --- | --- | --- | --- | --- |
| premium | prem_final, prem_last, prem_market, prem_pure | 4 | 0.990542 | 2000 |
| policyholder | polholder_BMCevol, polholder_age, polholder_diffdriver, polholder_gender, polholder_job | 5 |  | 2000 |
| policy | policy_age, policy_caruse, policy_nbcontract, prem_freqperyear | 4 | 0.066282 | 2000 |
| vehicle | vehicl_age, vehicl_agepurchase, vehicl_garage, vehicl_powerkw, vehicl_region | 5 | 0.598112 | 2000 |


Premium block: `prem_final`–`prem_pure` r = 0.990542; max VIF = 92.84955 (prem_final).

## Feature attributions

_All values in this table are on the 2000-row working set._

| feature | block | row_cap | univariate_auc | tfm_importance | tfm_importance_fold_sd | tfm_direction_correlation | tfm_direction | tfm_signed_attribution | tfm_rank | glm_coef_raw | glm_coef_standardized | glm_abs_standardized | glm_sign_fold_agreement | glm_rank |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| polholder_age | policyholder | 2000 | 0.521864 | 0.003622 | 0.000909 | -0.745592 | -1 | -0.0027 | 14 | -0.006641 | -0.082029 | 0.082029 | 1 | 14 |
| polholder_BMCevol | policyholder | 2000 | 0.5396 | 0.024809 | 0.016711 | -0.760637 | -1 | -0.018871 | 2 | -0.60509 | -0.205883 | 0.205883 | 1 | 9 |
| polholder_diffdriver | policyholder | 2000 | 0.51903 | 0.022878 | 0.009391 | 0.59703 | 1 | 0.013659 | 3 | 2.4129 | -0.183358 | 0.48279 | 0.8 | 6 |
| polholder_gender | policyholder | 2000 | 0.526322 | 0.006194 | 0.004414 | 1 | 1 | 0.006194 | 12 | 0.19952 | 0.095321 | 0.095321 | 1 | 13 |
| polholder_job | policyholder | 2000 | 0.507848 | 0.002089 | 0.002598 | 0.675061 | 1 | 0.00141 | 17 | -0.055789 | -0.0275 | 0.0275 | 0.8 | 18 |
| policy_age | policy | 2000 | 0.527168 | 0.01237 | 0.008168 | -1 | -1 | -0.01237 | 8 | -0.034486 | -0.109097 | 0.109097 | 1 | 12 |
| policy_caruse | policy | 2000 | 0.529207 | 0.014634 | 0.011414 | -0.337475 | -1 | -0.004938 | 7 | -2.44975 | -0.884859 | 0.884859 | 0.8 | 4 |
| policy_nbcontract | policy | 2000 | 0.526219 | 0.003505 | 0.003516 | 0.36555 | 1 | 0.001281 | 16 | 0.056306 | 0.046436 | 0.046436 | 1 | 17 |
| prem_final | premium | 2000 | 0.518136 | 0.002083 | 0.00173 | 1 | 1 | 0.002083 | 18 | 0.006112 | 1.29162 | 1.29162 | 1 | 2 |
| prem_freqperyear | policy | 2000 | 0.524692 | 0.019947 | 0.006166 | -0.417693 | -1 | -0.008332 | 6 | -0.998014 | -0.349089 | 0.349089 | 1 | 8 |
| prem_last | premium | 2000 | 0.519717 | 0.009777 | 0.009563 | 1 | 1 | 0.009777 | 9 | -0.000577 | -0.130539 | 0.130539 | 0.8 | 11 |
| prem_market | premium | 2000 | 0.529064 | 0.004556 | 0.00351 | 1 | 1 | 0.004556 | 13 | -0.000237 | -0.047379 | 0.047379 | 0.6 | 16 |
| prem_pure | premium | 2000 | 0.515037 | 0.00356 | 0.001942 | 1 | 1 | 0.00356 | 15 | -0.005513 | -1.07536 | 1.07536 | 1 | 3 |
| vehicl_age | vehicle | 2000 | 0.554167 | 0.008893 | 0.007197 | -1 | -1 | -0.008893 | 10 | -0.015471 | -0.055339 | 0.055339 | 1 | 15 |
| vehicl_agepurchase | vehicle | 2000 | 0.53237 | 0.008883 | 0.004966 | -1 | -1 | -0.008883 | 11 | -0.030824 | -0.151567 | 0.151567 | 1 | 10 |
| vehicl_garage | vehicle | 2000 | 0.515553 | 0.021316 | 0.008911 | 0.259206 | 1 | 0.005525 | 4 | -2.04845 | -0.457862 | 0.469619 | 0.6 | 7 |
| vehicl_powerkw | vehicle | 2000 | 0.520732 | 0.020747 | 0.002336 | 0.2133 | 1 | 0.004425 | 5 | -5.46601 | -0.370023 | 0.61412 | 1 | 5 |
| vehicl_region | vehicle | 2000 | 0.522703 | 0.066878 | 0.020434 | 0.384146 | 1 | 0.025691 | 1 | -7.0738 | -1.812 | 1.9138 | 1 | 1 |


## Block comparison

_All values in this table are on the 2000-row working set._

| block | features | size | row_cap | tfm_block_rank | is_top_block | tfm_importance_total | glm_abs_coef_total | tfm_signed_total | glm_signed_total | tfm_sign | glm_sign | signed_agreement | opposite_sign |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| vehicle | ["vehicl_age", "vehicl_agepurchase", "vehicl_garage", "vehicl_powerkw", "vehicl_region"] | 5 | 2000 | 1 | True | 0.126716 | 3.20445 | 0.017866 | -2.84679 | 1 | -1 | False | True |
| policyholder | ["polholder_BMCevol", "polholder_age", "polholder_diffdriver", "polholder_gender", "polholder_job"] | 5 | 2000 | 2 | True | 0.059591 | 0.893523 | -0.000308 | -0.403449 | -1 | -1 | True | False |
| policy | ["policy_age", "policy_caruse", "policy_nbcontract", "prem_freqperyear"] | 4 | 2000 | 3 | True | 0.050456 | 1.38948 | -0.024359 | -1.29661 | -1 | -1 | True | False |
| premium | ["prem_final", "prem_last", "prem_market", "prem_pure"] | 4 | 2000 | 4 | False | 0.019976 | 2.5449 | 0.019976 | 0.038343 | 1 | 1 | True | False |


## Per-fold fits

_All values in this table are on the 2000-row working set._

| fold | row_cap | n_train | n_test | glm_iterations | glm_max_iter | glm_converged | glm_backend | glm_auc | tfm_auc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 2000 | 1599 | 401 | 12769 | 20000 | True | sklearn.LogisticRegression(penalty=None,lbfgs) | 0.636489 | 0.564856 |
| 1 | 2000 | 1600 | 400 | 12704 | 20000 | True | sklearn.LogisticRegression(penalty=None,lbfgs) | 0.568627 | 0.534243 |
| 2 | 2000 | 1600 | 400 | 12663 | 20000 | True | sklearn.LogisticRegression(penalty=None,lbfgs) | 0.503343 | 0.500309 |
| 3 | 2000 | 1600 | 400 | 12734 | 20000 | True | sklearn.LogisticRegression(penalty=None,lbfgs) | 0.558177 | 0.566605 |
| 4 | 2000 | 1601 | 399 | 12734 | 20000 | True | sklearn.LogisticRegression(penalty=None,lbfgs) | 0.573022 | 0.548907 |


## Method notes

- TFM: `ok`
- GLM: scikit-learn LogisticRegression(penalty=None, solver='lbfgs'); backend `sklearn.LogisticRegression(penalty=None,lbfgs)`; converged on 5/5 folds.
- Block-level Spearman: 0.2; top-ten Jaccard: 0.538462; chance baseline: 0.384615.
- Actuarial review required: True (top block(s): vehicle)
