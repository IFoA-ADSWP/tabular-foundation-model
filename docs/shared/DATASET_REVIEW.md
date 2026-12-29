# Dataset review — lapse, frequency and severity

> **Status:** current — supplementary analysis, 2026-12-04. Descriptive only; it owns no verdict.

**Question.** Which datasets has the programme used, for which task, and what is known and unknown
about each? This is the index the four existing sources never formed: `data/README.md` for
provenance and licence, the benchmark spec for targets and drop lists,
`scripts/infra/prepare_insurance_datasets.py` for transforms and leak exclusions, and
[`FINETUNING_RESULTS_MATRIX.md`](FINETUNING_RESULTS_MATRIX.md) for verdicts.

**Answer.** Five task families draw on fourteen files. Lapse and claim occurrence are the
classification family; frequency and severity are the count and amount regressions; a fifth group
holds the non-claim regression targets the benchmark used. Completeness is high outside two known
structures — the sparse injury-type columns in Aus. Auto BI, and the coarse tables whose identical
rows inflate a duplicate count. The real risks are provenance (several in-tree files have no
recorded source), one unresolved licence, and columns that encode the outcome or the observation
window rather than a policy attribute.

## Ownership

This note **computes** the descriptive columns below from the committed CSVs and **quotes**
everything else:

- verdicts belong to [`FINETUNING_RESULTS_MATRIX.md`](FINETUNING_RESULTS_MATRIX.md) and
  [`tabpfn_vs_gbdt_baselines_finetuning.md`](../experiments/frontier-benchmark/tabpfn_vs_gbdt_baselines_finetuning.md);
- licence status belongs to [`data/README.md`](../../data/README.md);
- transforms and leak exclusions belong to
  [`prepare_insurance_datasets.py`](../../scripts/infra/prepare_insurance_datasets.py);
- the machine-readable copy of Tables 1 and 2 is
  [`dataset_review.csv`](../analyses/data/dataset_review.csv).

Regenerate with `python scripts/analyses/dataset_review.py`; `--check` fails on drift and runs in
CI (`tests/test_dataset_review.py`).

## Task families

| Family | Question it answers | Datasets | Verdict owner |
| --- | --- | --- | --- |
| Lapse | Will this policy lapse or surrender? | EU Direct Lapse, COIL 2000, US Lapse Agent, Spanish Motor Lapse | frontier §14.10–§14.11; Phase 2 |
| Claim occurrence | Will this policy have a claim (or take up this cover)? | Aus. Vehicle, freMTPL2 Binary, Norauto, beMTPL97, beMTPL16 | frontier §14, §19–§22 |
| Frequency | How many claims? | freMTPL2 Frequency, Spanish Motor Frequency | fair test; frontier §14.8 |
| Severity | How much per claim or per claiming policy? | freMTPL2 Severity, Spanish Motor Severity | fair test |
| Regression | Other continuous targets used for benchmark breadth | vehicle value, income, density, pure premium, claim amount, aggregate claim | frontier regression |

## Verdicts by dataset

One row per dataset, not per task pair. The decision words are the owners'; this note adds no
number. Section numbers refer to the master report for §14 and to
[`tabpfn_vs_gbdt_baselines_finetuning.md`](../experiments/frontier-benchmark/tabpfn_vs_gbdt_baselines_finetuning.md)
for §16 onward. A dash means the programme has no cell for that dataset, not that the cell was null.

| Dataset | Benchmark evidence | Fine-tuning |
| --- | --- | --- |
| EU Direct Lapse | §17 — the published v3 loss did not reproduce | equivalence |
| COIL 2000 | §14.11 — AUC #1 of nine methods | stopped on resolution |
| US Lapse Agent | §14.11 — AUC #1 of nine methods | gain, with the feature-set caveat below |
| Spanish Motor Lapse | §14.10 — lapse win on every fold | equivalence; no log-loss record |
| Aus. Vehicle | §14.11 — AUC #1 of nine methods | — |
| freMTPL2 Binary | earlier four-dataset suite (v2 era) | — |
| Norauto | §19 — v3.5 reverses the LightGBM loss; an exposure-aware GLM edges it | — |
| beMTPL97 | §20 — v3.5 reverses the LightGBM loss | — |
| beMTPL16 | §21 — leak fixed; ranks first on all five metrics | — |
| freMTPL2 Frequency | §16 — still a loss on the count axis | Go |
| Spanish Motor Frequency | §16 — not separable from LightGBM | inconclusive |
| freMTPL2 Severity | §22 — no model beats the mean much | No-go |
| Spanish Motor Severity | off-frontier in the frontier suite | inconclusive |
| Aus. Auto BI | regression breadth, no adoption claim | — |

The same dataset can appear twice above the model level: `eudirectlapse`, `coil2000`,
`ausprivauto0405` and `freMTPL2freq_binary` also carry a regression target in Table 1. Those
regression cells are benchmark-only and have no fine-tuning result.

## Risk columns

Not a drop prescription — a list of the columns a future experiment must decide about, with the
owner that settled each one.

| Column | Dataset | What it is, and when it is known | May it train? | Owner |
| --- | --- | --- | --- | --- |
| `allcause` | US Lapse Agent | death, a competing event; known at the end of the observation | **No** | Table 2; D2 |
| `DJIA` | US Lapse Agent | market index; one value identifies the censoring group | No without a temporal split | Table 2; `FINETUNING_EXPERIMENT_REFERENCE.md` |
| `duration` | US Lapse Agent | years in force; known at observation | Yes | `run_pilot.py` (no drop) |
| `Date_lapse` | Spanish motor | termination date; post-outcome | **No** | prepare script |
| `N_claims_history`, `R_Claims_history` | Spanish motor | current-year claim history | **No** | prepare script |
| `Cost_claims_year` | Spanish motor | sibling target of the frequency view | No, when predicting frequency or lapse | prepare script |
| `claim`, `nclaims`, `amount` | beMTPL97 | three outcomes of one claim event | Only the one being predicted | prepare script; §22 |
| `claim_responsibility_rate` | beMTPL16 | set after the accident | **No** | #216 |
| `Exposure` | freMTPL2 | time at risk | Yes, but not as an offset in this stack | `data/README.md` |
| `IDpol` | freMTPL2 severity | policy join key | No | prepare script |
| `policy_year` | beMTPL16 | panel year; the last year per contract is kept | No | prepare script |

## Provenance and licence

The licence table in [`data/README.md`](../../data/README.md) is the authority and is not restated
here. Three positions matter for future work:

- **CASdatasets files** carry GPL (>= 2) at the *package* level, which is not a warranty about the
  data's own terms.
- **The Spanish portfolio's origin is unnamed**, so its licence is deliberately unverified (#737).
  Do not treat it as cleared because an experiment ran.
- **Several in-tree files have no recorded source** (US Lapse Agent, Norauto, beMTPL97, beMTPL16,
  Aus. Auto BI). They carry results without provenance, which is a gap to close, not a permission.

## Leak and sibling-target map

Transforms are owned by
[`prepare_insurance_datasets.py`](../../scripts/infra/prepare_insurance_datasets.py); this table
names the exclusion each dataset needs, so a review of results can check it in one place.

| Dataset | Exclusion or transform |
| --- | --- |
| Spanish motor | `Date_lapse`, `N_claims_history`, `R_Claims_history`, `Cost_claims_year` as a sibling target |
| beMTPL16 | claim attributes, responsibility rate (#216), contract id, panel collapsed to the last policy-year |
| beMTPL97 | the other two outcomes of the same claim event are dropped per task; `amount` is logged |
| US Lapse Agent | **none declared** — `allcause` (competing outcome) and `DJIA` (temporal proxy) both train |
| Aus. Auto BI | `AggClaim` logged |
| Norauto | claim count binarised to claim occurrence |
| freMTPL2freq / binary | exposure kept as a feature, not an offset |

Two properties are worth stating because they are easy to forget when a result is quoted:

- **Frequency is not claim occurrence.** The count target and its binary reframe are different
  tasks with different winners; a result on one does not transfer to the other.
- **Severity has two units.** French severity is per claim; Spanish severity is claim-weighted per
  claiming policy. There is no pooled severity number.

## Data quality

<!-- BEGIN GENERATED: dataset-review -->

### Table 1 — dataset and task inventory

| Task | Dataset | Target | Rows | Cols | Target summary | Missing cells | Duplicate rows | Licence |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| Lapse | COIL 2000 (NL) | `CARAVAN` | 9,822 | 86 | 6.0% positive (n=9,822) | 0 | 1,442 | per OpenML; not verified here |
| Lapse | EU Direct Lapse | `lapse` | 23,060 | 19 | 12.8% positive (n=23,060) | 0 | 0 | GPL (>= 2), package-level |
| Lapse | Spanish Motor Lapse | `LapseB` | 53,502 | 23 | 35.4% positive (n=53,502) | 0 | 3 | unverified (#737) |
| Lapse | US Lapse Agent | `surrender` | 29,317 | 11 | 37.9% positive (n=29,317) | 0 | 4 | unverified |
| Claim occurrence | Aus. Vehicle (AU) | `ClaimOcc` | 67,856 | 7 | 6.8% positive (n=67,856) | 0 | 1,232 | GPL (>= 2), package-level |
| Claim occurrence | Norauto (FR) | `NbClaim > 0` | 183,999 | 6 | 4.6% positive (n=183,999) | 0 | 148,555 | unverified |
| Claim occurrence | beMTPL16 (BE) | `number_of_liability_claims > 0` | 58,723 | 13 | 36.0% positive (n=58,723) | 0 | 0 | unverified |
| Claim occurrence | beMTPL97 (BE) | `claim` | 163,212 | 13 | 11.2% positive (n=163,212) | 0 | 12,919 | unverified |
| Claim occurrence | freMTPL2 Binary (FR) | `ClaimIndicator` | 50,000 | 11 | 5.0% positive (n=50,000) | 0 | 388 | inherits freMTPL2freq |
| Frequency | Spanish Motor Frequency | `N_claims_year` | 53,502 | 21 | mean 0.209, 89% zero | 0 | 3 | unverified (#737) |
| Frequency | freMTPL2 Frequency (FR) | `ClaimNb` | 678,013 | 12 | mean 0.0532, 95% zero | 0 | 0 | GPL (>= 2), package-level |
| Severity | Spanish Motor Severity | `Cost_claims_year (claiming policies)` | 5,950 | 21 | median 5.7 (IQR 4.6-6.78) | 0 | 0 | unverified (#737) |
| Severity | freMTPL2 Severity (FR) | `ClaimAmount (per claim)` | 26,444 | 2 | median 1.17e+03 (IQR 686-1.21e+03) | 0 | 235 | GPL (>= 2), package-level |
| Regression | Aus. Auto BI (AU) | `AggClaim` | 22,036 | 12 | median 9.54 (IQR 8.75-10.5) | 63,151 | 2 | unverified |
| Regression | Aus. Vehicle (AU) | `VehValue` | 67,856 | 7 | median 1.5 (IQR 1.01-2.15) | 0 | 1,232 | GPL (>= 2), package-level |
| Regression | COIL 2000 (NL) | `MINKGEM` | 9,822 | 86 | median 4 (IQR 3-4) | 0 | 1,442 | per OpenML; not verified here |
| Regression | EU Direct Lapse | `prem_pure` | 23,060 | 19 | median 301 (IQR 227-424) | 0 | 0 | GPL (>= 2), package-level |
| Regression | beMTPL97 (BE) | `log1p(amount)` | 163,212 | 13 | median 0 (IQR 0-0); 89% zero | 0 | 12,919 | unverified |
| Regression | freMTPL2 Binary (FR) | `Density` | 50,000 | 11 | median 391 (IQR 91-1.7e+03) | 0 | 388 | inherits freMTPL2freq |

### Table 2 — single-value separator flags

Rule: one value of one column covers at least 10% of the rows and its target rate is 0% or 100%. Descriptive only; the owning dataset decides what it means.

| Dataset | Target | Single-value group (>= 10% of rows, target rate 0% or 100%) |
| --- | --- | --- |
| US Lapse Agent | `surrender` | allcause=0 -> 0% (n=14,453) |
| US Lapse Agent | `surrender` | DJIA=-0.38 -> 0% (n=14,453) |
| beMTPL97 (BE) | `claim` | nclaims=0 -> 0% (n=144,936) |
| beMTPL97 (BE) | `claim` | nclaims=1 -> 100% (n=16,539) |

<!-- END GENERATED: dataset-review -->

A separator flag is descriptive. A value that covers a large share of rows and carries one target
rate is usually a time index, a product code, or a censoring rule, not a feature a pricing team
could deploy. The owning dataset decides whether to drop it; this note does not.

**What the rule recovered — three flags, three different things.**

- **A known sibling target.** `bemtl97`'s `nclaims` is one of the three outcomes of the same claim
  event, and the task drops it. The flag confirms the exclusion is load-bearing (#216, §22).
- **A competing outcome that is *not* dropped.** `uslapseagent`'s `allcause` is death, a competing
  event to surrender. It appears in the `drop` list of neither the benchmark spec
  ([`experiments.toml`](../../scripts/eval/insurance_benchmark_v1/experiments.toml), `drop = []`)
  nor the pilot declaration
  ([`run_pilot.py`](../../scripts/run_pilot.py)), so both the benchmark and the fine-tuning arms
  train on it. It is also the **top permutation-importance feature for GLM, LGBM and TabPFN** in
  the committed D2 export ([`d2_importance.csv`](../analyses/data/d2_importance.csv), v2.5 era). A
  model that is given the competing outcome is not a lapse model, whatever its AUC.
- **A temporal proxy.** `uslapseagent`'s `DJIA` flags the same rows as `allcause`, which is the
  signature of a censoring group: no death, no surrender, one constant index value. The repo
  already records that "DJIA carries temporal signal" with no date column to split on
  ([`FINETUNING_EXPERIMENT_REFERENCE.md`](../experiments/pilot2-phase2/FINETUNING_EXPERIMENT_REFERENCE.md)).

The consequence is narrow and important: a **paired** delta between two arms that share the same
feature set can still be valid, but the **absolute** level and any cross-model comparison on this
dataset describe outcome separation, not lapse prediction. Changing the `drop` list is a maintainer
decision; this review records the fact and the evidence.

## Reading Table 1

- **Duplicate rows are identical across every column.** In the coarse tables — Norauto has six
  columns — that is expected, not a defect, and the duplicate count is a property of the schema.
  Duplicates were not removed, and removing them would change the target balance.
- **Missing cells are structural in one file.** Aus. Auto BI's `InjType2`–`InjType5` are absent when
  a claim has no additional injury type; absence is information, not damage.
- **Two targets need their modelling transform to be read.** Spanish severity models
  `log(Cost/N)` per claiming policy, using the frequency view's count as the divisor; the file's
  `Cost_claims_year` covers all 53,502 policies and the task uses the 5,950 with a claim. French
  severity is per claim, on 26,444 claims. `beMTPL97` amount is `log1p` and 89% zero, which is why
  §22 reports that no model predicts it much better than its mean.

## Coverage gaps for future research

1. **No fine-tuning evidence beyond `v3_default`.** Every fine-tuning cell is v3_default; there is
   no v3.5 fine-tuning result. A v3 number is not evidence about v3.5.
2. **Claim-occurrence datasets beyond the canonical four have no fine-tuning cell.** Norauto,
   beMTPL97 and beMTPL16 carry benchmark verdicts but no arm-versus-arm fine-tuning test.
3. **The Spanish licence blocks claims.** Its results can be described; they cannot be published as
   an adoption case until #737 closes.
4. **`coil2000` has no measurable fine-tuning cell.** The design's floor is wider than any effect it
   could see; this is a design limit, not a null.
5. **One feature-set question is open.** `uslapseagent` declares no leak-drops: a competing outcome
   and a temporal proxy are in the training matrix. Any future claim on it should either drop them
   or state that they are present; the decision belongs to the dataset owner, not this review.
6. **The non-claim regression targets are benchmark-only.** Vehicle value, income, density and pure
   premium appear in the frontier regression suite but not in the fine-tuning programme; their
   results should not be read as fine-tuning evidence.

## Sources

- [`data/README.md`](../../data/README.md) — provenance, licence, dataset sizes.
- [`prepare_insurance_datasets.py`](../../scripts/infra/prepare_insurance_datasets.py) — transforms.
- [`experiments.toml`](../../scripts/eval/insurance_benchmark_v1/experiments.toml) — targets, drops,
  fold counts.
- [`FINETUNING_RESULTS_MATRIX.md`](FINETUNING_RESULTS_MATRIX.md) — cross-task fine-tuning verdicts.
- [`FINETUNING_PHASE2_OUTCOME.md`](../experiments/pilot2-phase2/FINETUNING_PHASE2_OUTCOME.md) — the
  lapse outcome.
- [`dataset_review.csv`](../analyses/data/dataset_review.csv) — the generated inventory.
