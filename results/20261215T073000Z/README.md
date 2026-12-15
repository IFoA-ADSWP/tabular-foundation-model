# S2 attribution run — 20261215T073000Z

> **Status:** current run artifact. **Row cap:** every table in this run is on the fixed **2000-row** working set (1599 train / 401 test per fold, 5 folds, seed 42).

- **Verdict:** `genuine_rank_disagreement`
- **Reading:** block-level Spearman 0.451 is below the 0.8 bar: record genuine rank disagreement rather than a collinearity artefact
- **Dataset SHA-256:** `c05777d10cdc18f55b2562f732212ddb61d8ffe56c9403f2b352cde008098850`
- **Artifact:** `artifact.json` (`/Users/Scott/projects/tabular-foundation-model-worktrees/feat-800-s2-attribution-draft/results/20261215T073000Z/artifact.json`)
- **No token spend:** yes (local route only)

## Pre-registered blocks (correlation matrix)

_All blocks below use the 2000-row cap for the attribution tables; the correlation pre-registration was measured on 23,060 rows._

| block | features | size | max_abs_r | row_cap |
| --- | --- | --- | --- | --- |
| premium | prem_final, prem_last, prem_market, prem_pure | 4 | 0.990542 | 2000 |
| block_polholder_age | polholder_age | 1 |  | 2000 |
| block_policy_age | policy_age | 1 |  | 2000 |
| block_policy_nbcontract | policy_nbcontract | 1 |  | 2000 |
| vehicle_age | vehicl_age, vehicl_agepurchase | 2 | 0.598112 | 2000 |
| polholder_BMCevol | polholder_BMCevol | 1 |  | 2000 |
| polholder_diffdriver | polholder_diffdriver | 1 |  | 2000 |
| polholder_gender | polholder_gender | 1 |  | 2000 |
| polholder_job | polholder_job | 1 |  | 2000 |
| policy_caruse | policy_caruse | 1 |  | 2000 |
| prem_freqperyear | prem_freqperyear | 1 |  | 2000 |
| vehicl_garage | vehicl_garage | 1 |  | 2000 |
| vehicl_powerkw | vehicl_powerkw | 1 |  | 2000 |
| vehicl_region | vehicl_region | 1 |  | 2000 |


Premium block: `prem_final`–`prem_pure` r = 0.990542; max VIF = 92.84955 (prem_final).

## Feature attributions

_All values in this table are on the 2000-row working set._

| feature | block | row_cap | univariate_auc | tfm_importance | tfm_importance_fold_sd | tfm_direction_correlation | tfm_direction | tfm_signed_attribution | tfm_rank | glm_coef_raw | glm_coef_standardized | glm_abs_standardized | glm_sign_fold_agreement | glm_rank |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| polholder_age | block_polholder_age | 2000 | 0.521864 | -0.002177 | 0.006231 | -0.200199 | -1 | 0.002177 | 12 | -0.002916 | -0.035948 | 0.035948 | 1 | 15 |
| polholder_BMCevol | polholder_BMCevol | 2000 | 0.543941 | 0.009103 | 0.00695 | -0.250159 | -1 | -0.009103 | 1 | -0.211904 | -0.120064 | 0.120064 | 1 | 8 |
| polholder_diffdriver | polholder_diffdriver | 2000 | 0.504158 | -0.001748 | 0.003407 | 0.054461 | 1 | -0.001748 | 11 | 0.017211 | 0.021632 | 0.021632 | 0.8 | 18 |
| polholder_gender | polholder_gender | 2000 | 0.526322 | 0.003346 | 0.003729 | 0.098472 | 1 | 0.003346 | 6 | 0.229173 | 0.109542 | 0.109542 | 1 | 10 |
| polholder_job | polholder_job | 2000 | 0.507848 | 0.000179 | 0.003794 | -0.080625 | -1 | -0.000179 | 9 | -0.108162 | -0.053323 | 0.053323 | 1 | 12 |
| policy_age | block_policy_age | 2000 | 0.527168 | 0.000993 | 0.005382 | -0.266109 | -1 | -0.000993 | 7 | -0.039665 | -0.125419 | 0.125419 | 1 | 7 |
| policy_caruse | policy_caruse | 2000 | 0.530333 | 0.00437 | 0.011425 | -0.332322 | -1 | -0.00437 | 4 | -0.434326 | -0.157453 | 0.157453 | 1 | 4 |
| policy_nbcontract | block_policy_nbcontract | 2000 | 0.526219 | -0.003808 | 0.006585 | 0.087852 | 1 | -0.003808 | 15 | 0.064013 | 0.052915 | 0.052915 | 1 | 13 |
| prem_final | premium | 2000 | 0.518136 | -0.001019 | 0.001678 | 0.109721 | 1 | -0.001019 | 10 | 0.004416 | 0.933317 | 0.933317 | 1 | 1 |
| prem_freqperyear | prem_freqperyear | 2000 | 0.534198 | 0.004497 | 0.011243 | -0.151337 | -1 | -0.004497 | 3 | -0.120215 | -0.154873 | 0.154873 | 1 | 5 |
| prem_last | premium | 2000 | 0.519717 | -0.004541 | 0.008084 | 0.112373 | 1 | -0.004541 | 16 | -0.000631 | -0.14266 | 0.14266 | 0.8 | 6 |
| prem_market | premium | 2000 | 0.529064 | -0.006891 | 0.005348 | 0.194938 | 1 | -0.006891 | 17 | -0.000174 | -0.035019 | 0.035019 | 0.6 | 16 |
| prem_pure | premium | 2000 | 0.515037 | -0.002337 | 0.004736 | 0.09229 | 1 | -0.002337 | 13 | -0.003428 | -0.668686 | 0.668686 | 1 | 2 |
| vehicl_age | vehicle_age | 2000 | 0.554167 | 0.003587 | 0.009991 | -0.331252 | -1 | -0.003587 | 5 | -0.008612 | -0.030827 | 0.030827 | 0.8 | 17 |
| vehicl_agepurchase | vehicle_age | 2000 | 0.53237 | 0.005173 | 0.006834 | -0.163428 | -1 | -0.005173 | 2 | -0.037117 | -0.182485 | 0.182485 | 1 | 3 |
| vehicl_garage | vehicl_garage | 2000 | 0.510713 | -0.007367 | 0.006983 | -0.012962 | -1 | 0.007367 | 18 | 0.027809 | 0.050662 | 0.050662 | 0.8 | 14 |
| vehicl_powerkw | vehicl_powerkw | 2000 | 0.530968 | 0.00072 | 0.006138 | -0.078226 | -1 | -0.00072 | 8 | -0.026648 | -0.110747 | 0.110747 | 1 | 9 |
| vehicl_region | vehicl_region | 2000 | 0.507877 | -0.002775 | 0.027437 | -0.118401 | -1 | 0.002775 | 14 | -0.022647 | -0.077757 | 0.077757 | 1 | 11 |


## Block comparison

_All values in this table are on the 2000-row working set._

| block | features | size | row_cap | tfm_block_rank | is_top_block | tfm_importance_total | glm_abs_coef_total | tfm_signed_total | glm_signed_total | tfm_sign | glm_sign | signed_agreement | opposite_sign |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| polholder_BMCevol | ["polholder_BMCevol"] | 1 | 2000 | 1 | True | 0.009103 | 0.120064 | -0.009103 | -0.120064 | -1 | -1 | True | False |
| vehicle_age | ["vehicl_age", "vehicl_agepurchase"] | 2 | 2000 | 2 | True | 0.00876 | 0.213312 | -0.00876 | -0.213312 | -1 | -1 | True | False |
| prem_freqperyear | ["prem_freqperyear"] | 1 | 2000 | 3 | True | 0.004497 | 0.154873 | -0.004497 | -0.154873 | -1 | -1 | True | False |
| policy_caruse | ["policy_caruse"] | 1 | 2000 | 4 | False | 0.00437 | 0.157453 | -0.00437 | -0.157453 | -1 | -1 | True | False |
| polholder_gender | ["polholder_gender"] | 1 | 2000 | 5 | False | 0.003346 | 0.109542 | 0.003346 | 0.109542 | 1 | 1 | True | False |
| block_policy_age | ["policy_age"] | 1 | 2000 | 6 | False | 0.000993 | 0.125419 | -0.000993 | -0.125419 | -1 | -1 | True | False |
| vehicl_powerkw | ["vehicl_powerkw"] | 1 | 2000 | 7 | False | 0.00072 | 0.110747 | -0.00072 | -0.110747 | -1 | -1 | True | False |
| polholder_job | ["polholder_job"] | 1 | 2000 | 8 | False | 0.000179 | 0.053323 | -0.000179 | -0.053323 | -1 | -1 | True | False |
| polholder_diffdriver | ["polholder_diffdriver"] | 1 | 2000 | 9 | False | -0.001748 | 0.021632 | -0.001748 | 0.021632 | -1 | 1 | False | True |
| block_polholder_age | ["polholder_age"] | 1 | 2000 | 10 | False | -0.002177 | 0.035948 | 0.002177 | -0.035948 | 1 | -1 | False | True |
| vehicl_region | ["vehicl_region"] | 1 | 2000 | 11 | False | -0.002775 | 0.077757 | 0.002775 | -0.077757 | 1 | -1 | False | True |
| block_policy_nbcontract | ["policy_nbcontract"] | 1 | 2000 | 12 | False | -0.003808 | 0.052915 | -0.003808 | 0.052915 | -1 | 1 | False | True |
| vehicl_garage | ["vehicl_garage"] | 1 | 2000 | 13 | False | -0.007367 | 0.050662 | 0.007367 | 0.050662 | 1 | 1 | True | False |
| premium | ["prem_final", "prem_last", "prem_market", "prem_pure"] | 4 | 2000 | 14 | False | -0.014788 | 1.77968 | -0.014788 | 0.086953 | -1 | 1 | False | True |


## Per-fold fits

_All values in this table are on the 2000-row working set._

| fold | row_cap | n_train | n_test | glm_iterations | glm_max_iter | glm_converged | glm_backend | glm_auc | tfm_auc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 2000 | 1599 | 401 | 3496 | 20000 | True | sklearn.LogisticRegression(penalty=None,lbfgs) | 0.572901 | 0.540225 |
| 1 | 2000 | 1600 | 400 | 3465 | 20000 | True | sklearn.LogisticRegression(penalty=None,lbfgs) | 0.5652 | 0.558571 |
| 2 | 2000 | 1600 | 400 | 3461 | 20000 | True | sklearn.LogisticRegression(penalty=None,lbfgs) | 0.567111 | 0.514242 |
| 3 | 2000 | 1600 | 400 | 3752 | 20000 | True | sklearn.LogisticRegression(penalty=None,lbfgs) | 0.563122 | 0.540761 |
| 4 | 2000 | 1601 | 399 | 3437 | 20000 | True | sklearn.LogisticRegression(penalty=None,lbfgs) | 0.601702 | 0.556344 |


## Method notes

- TFM: `ok`
- GLM: benchmark logisticglm: LogisticRegression(penalty=None, solver='lbfgs', max_iter=20000, random_state=0); backend `sklearn.LogisticRegression(penalty=None,lbfgs)`; converged on 5/5 folds.
- Block-level Spearman: 0.450549; top-ten Jaccard: 0.666667; chance baseline: 0.384615.
