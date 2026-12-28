# S2 attribution run — 20261215T015806Z

> **Status:** current run artifact. **Row cap:** every table in this run is on the fixed **2000-row** working set (1599 train / 401 test per fold, 5 folds, seed 42).

- **Verdict:** `UNTESTED`
- **Reading:** the TFM arm could not be regenerated in this environment, so the pre-registered bar and falsifier were not evaluated
- **Dataset SHA-256:** `c05777d10cdc18f55b2562f732212ddb61d8ffe56c9403f2b352cde008098850`
- **Artifact:** `artifact.json` (`/workspace/results/20261215T015806Z/artifact.json`)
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
| polholder_age | block_polholder_age | 2000 | 0.521864 |  |  |  |  |  |  | -0.002861 | -0.035266 | 0.035266 | 1 | 15 |
| polholder_BMCevol | polholder_BMCevol | 2000 | 0.543941 |  |  |  |  |  |  | -0.211146 | -0.119635 | 0.119635 | 1 | 8 |
| polholder_diffdriver | polholder_diffdriver | 2000 | 0.504158 |  |  |  |  |  |  | 0.017602 | 0.022124 | 0.022124 | 0.8 | 18 |
| polholder_gender | polholder_gender | 2000 | 0.526322 |  |  |  |  |  |  | 0.229997 | 0.109936 | 0.109936 | 1 | 10 |
| polholder_job | polholder_job | 2000 | 0.507848 |  |  |  |  |  |  | -0.10764 | -0.053066 | 0.053066 | 1 | 13 |
| policy_age | block_policy_age | 2000 | 0.527168 |  |  |  |  |  |  | -0.039941 | -0.126286 | 0.126286 | 1 | 7 |
| policy_caruse | policy_caruse | 2000 | 0.530333 |  |  |  |  |  |  | -0.430812 | -0.156177 | 0.156177 | 1 | 4 |
| policy_nbcontract | block_policy_nbcontract | 2000 | 0.526219 |  |  |  |  |  |  | 0.064525 | 0.053306 | 0.053306 | 1 | 12 |
| prem_final | premium | 2000 | 0.518136 |  |  |  |  |  |  | 0.004421 | 0.934288 | 0.934288 | 1 | 1 |
| prem_freqperyear | prem_freqperyear | 2000 | 0.534198 |  |  |  |  |  |  | -0.120018 | -0.154619 | 0.154619 | 1 | 5 |
| prem_last | premium | 2000 | 0.519717 |  |  |  |  |  |  | -0.000629 | -0.142138 | 0.142138 | 0.8 | 6 |
| prem_market | premium | 2000 | 0.529064 |  |  |  |  |  |  | -0.000172 | -0.034508 | 0.034508 | 0.6 | 16 |
| prem_pure | premium | 2000 | 0.515037 |  |  |  |  |  |  | -0.003435 | -0.670167 | 0.670167 | 1 | 2 |
| vehicl_age | vehicle_age | 2000 | 0.554167 |  |  |  |  |  |  | -0.008471 | -0.030323 | 0.030323 | 0.8 | 17 |
| vehicl_agepurchase | vehicle_age | 2000 | 0.53237 |  |  |  |  |  |  | -0.037116 | -0.182484 | 0.182484 | 1 | 3 |
| vehicl_garage | vehicl_garage | 2000 | 0.510713 |  |  |  |  |  |  | 0.028012 | 0.051032 | 0.051032 | 0.8 | 14 |
| vehicl_powerkw | vehicl_powerkw | 2000 | 0.530968 |  |  |  |  |  |  | -0.026604 | -0.110564 | 0.110564 | 1 | 9 |
| vehicl_region | vehicl_region | 2000 | 0.507877 |  |  |  |  |  |  | -0.022507 | -0.077276 | 0.077276 | 1 | 11 |


## Block comparison

_All values in this table are on the 2000-row working set._

| block | features | size | row_cap | tfm_block_rank | is_top_block | tfm_importance_total | glm_abs_coef_total | tfm_signed_total | glm_signed_total | tfm_sign | glm_sign | signed_agreement | opposite_sign |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| premium | ["prem_final", "prem_last", "prem_market", "prem_pure"] | 4 | 2000 |  | False |  | 1.7811 |  | 0.087476 |  | 1 |  |  |
| block_polholder_age | ["polholder_age"] | 1 | 2000 |  | False |  | 0.035266 |  | -0.035266 |  | -1 |  |  |
| block_policy_age | ["policy_age"] | 1 | 2000 |  | False |  | 0.126286 |  | -0.126286 |  | -1 |  |  |
| block_policy_nbcontract | ["policy_nbcontract"] | 1 | 2000 |  | False |  | 0.053306 |  | 0.053306 |  | 1 |  |  |
| vehicle_age | ["vehicl_age", "vehicl_agepurchase"] | 2 | 2000 |  | False |  | 0.212807 |  | -0.212807 |  | -1 |  |  |
| polholder_BMCevol | ["polholder_BMCevol"] | 1 | 2000 |  | False |  | 0.119635 |  | -0.119635 |  | -1 |  |  |
| polholder_diffdriver | ["polholder_diffdriver"] | 1 | 2000 |  | False |  | 0.022124 |  | 0.022124 |  | 1 |  |  |
| polholder_gender | ["polholder_gender"] | 1 | 2000 |  | False |  | 0.109936 |  | 0.109936 |  | 1 |  |  |
| polholder_job | ["polholder_job"] | 1 | 2000 |  | False |  | 0.053066 |  | -0.053066 |  | -1 |  |  |
| policy_caruse | ["policy_caruse"] | 1 | 2000 |  | False |  | 0.156177 |  | -0.156177 |  | -1 |  |  |
| prem_freqperyear | ["prem_freqperyear"] | 1 | 2000 |  | False |  | 0.154619 |  | -0.154619 |  | -1 |  |  |
| vehicl_garage | ["vehicl_garage"] | 1 | 2000 |  | False |  | 0.051032 |  | 0.051032 |  | 1 |  |  |
| vehicl_powerkw | ["vehicl_powerkw"] | 1 | 2000 |  | False |  | 0.110564 |  | -0.110564 |  | -1 |  |  |
| vehicl_region | ["vehicl_region"] | 1 | 2000 |  | False |  | 0.077276 |  | -0.077276 |  | -1 |  |  |


## Per-fold fits

_All values in this table are on the 2000-row working set._

| fold | row_cap | n_train | n_test | glm_iterations | glm_max_iter | glm_converged | glm_backend | glm_auc | tfm_auc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 2000 | 1599 | 401 | 8 | 20000 | True | pure-python-newton-irls | 0.572239 |  |
| 1 | 2000 | 1600 | 400 | 7 | 20000 | True | pure-python-newton-irls | 0.564919 |  |
| 2 | 2000 | 1600 | 400 | 7 | 20000 | True | pure-python-newton-irls | 0.567167 |  |
| 3 | 2000 | 1600 | 400 | 8 | 20000 | True | pure-python-newton-irls | 0.563683 |  |
| 4 | 2000 | 1601 | 399 | 7 | 20000 | True | pure-python-newton-irls | 0.601476 |  |


## Method notes

- TFM: `untested` — local tabpfn arm unavailable: ModuleNotFoundError: No module named 'numpy'
- GLM: benchmark logisticglm: LogisticRegression(penalty=None, solver='lbfgs', max_iter=20000, random_state=0); backend `pure-python-newton-irls`; converged on 5/5 folds.
- Block-level Spearman: None; top-ten Jaccard: None; chance baseline: None.
