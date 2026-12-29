# Model Versions & Validity Timeline

> Read this before citing any number in this repo. Every finding is pinned to the TabPFN version that produced it — versions change behaviour, so findings do not automatically carry forward.
> Current pinned version is **v3_default (tabpfn-client 0.3.3)** for the canonical classification datasets, and **v3.5_default (tabpfn-client 0.6.0)** for the four regression/count datasets re-tested on 2026-09-16 (master report §16) and for `eudirectlapse`, re-tested on 2026-09-17 on both versions (§17; issue #186), and for the three Tier 3 calibration datasets — `ausprivauto0405`, `norauto`, `bemtl97` — re-tested on 2026-10-07 on both versions plus two more seeds (§18–§20). The published `eudirectlapse` loss (v3, AUC 0.6101) **did not reproduce** — see §17 before citing it. The `ausprivauto0405` calibration exception (§14.13.3) **does not hold on v3.5** — see §18. On `norauto`, v3.5 reverses the loss to LightGBM, but an exposure-aware GLM (not among the original baselines) edges both versions — see §19.4 before citing TabPFN as best on `norauto`. On `bemtl97`, v3.5 reverses the loss to LightGBM cleanly (§20). `bemtl16` and `bemtl97_amount` were re-run on both versions on 2026-10-08 after target-leak fixes (§21, §22, issue #216): cite those sections, not §14.x or §16, for them. The four frontier datasets where v3 won — `coil2000`, `uslapseagent`, `ausautoBI8999`, `ausprivauto0405_vehvalue` — were re-run on both versions on 2026-10-18 (§24, issue #222): no win was lost. The four regression cells where v3.5 still lost or tied — `freMTPL2freq`, `bemtl97_amount`, `spanish_motor_freq`, `spanish_motor_severity` — were re-run on **`v4_default`** (`tabpfn-client 0.11.4`) against a same-day v3.5 arm on 2026-12-13, seeds 42/7/123 (§25, issue #775): v4 beats v3.5 and LightGBM on every fold; the other eight datasets have not run on v4. The repo is therefore **split across three model lines** — check the per-artifact table below before citing any number. See `docs/archive/frontier-benchmark/TABPFN_BENCHMARK_SUMMARY.md`, master report §12.1 (version correction) and §15 (re-test policy). Legacy v2-era rows below are frozen and must not be cited as current.

## The rule

> **Do not trust a metric on a new TabPFN version until it is re-run.** Note the `Tested:` line on every report/table, and check this timeline for what changed.

New runs must record: model version (`tabpfn` / `tabpfn-client` + weights ID e.g. `v2.6` / `v3_default`), date, seed, dataset SHA. A registered experiment also records the version it **declared** beside the version execution **resolved**, plus `model_version_mismatch` (`true`/`false`/`null`). A run that covers several experiments (a sweep) names one literal only when they agree, and still flags drift if any of them differs; a **capture** records the declaration of its own dataset. `null` means nothing declared a version — an absence, not a pass (#239). Pattern to copy: this repo's `results/<run-dir>/manifest.json` + Version-Drift Re-Test Policy (trigger → scope → diff → addendum, master report §15, issue #55).

## Timeline — when we used what (with evidence)

| Used when | TabPFN model | API / package | Row cap (live-verified) | Evidence | Status |
|---|---|---|---|---|---|
| **Mar–Apr 2026: project work, all reports, replication, benchmarks** | **v2 era — v2.0 via API** | Hosted API; local package pin `tabpfn==2.6.0` is pip only; hosted runs used `tabpfn-client 0.2.8` | v2-era API (v2/v2.5 class: 50k rows — see successor §12 correction) | Paper: "reproducible using … TabPFN v2.0 API" + "We benchmarked TabPFN v2.0 via API (no GPU)" (`docs/archive/papers/Theres-Life-in-the-Old-GLM-Yet.md:62,71`); registry dates 2026-03-29 → 2026-04-07 | **Frozen. Paper + April numbers are v2.0.** |
| **Apr 2026: paper writing — referenced only, never run** | **v2.5 (not our benchmark)** | n/a | 50k rows (same v2 class) | Same Caveat #2: "v2.5 achieves improved in-context learning… enhanced robustness" — describes the newer release, not our runs | **Do not cite our numbers as v2.5.** |
| **(unrecorded — gap)** | **v2.6 weights existed (100k cap) but no manifest proves we ran them** | `tabpfn_2_6` on HuggingFace (see `docs/REPRODUCIBILITY_RUNBOOK.md`); no run manifest recorded weights ID | 100k rows (per successor §12 correction, verified 2026-08-04) | Absence of evidence: no manifest, no log cites v2.6 weights | **Treat April as v2.x. Never write "v2.6" without a manifest.** |
| **1–7 Aug 2026: successor frontier + benchmark suite** | **v3 (`v3_default`)** | `tabpfn-client 0.3.3`, `model_path="v3_default"` pinned post-hoc (runs used auto-selection resolving to v3) | 1M rows / 200M cells / 160 classes / 2,000 cols (live-verified 2026-08-04 via `/tabpfn/get_model_limits`) | Master report `experiments/frontier-benchmark/tabpfn_vs_gbdt_baselines_finetuning.md` (dated 2026-08-01, updated Aug 2/3/7; §12 correction 2026-08-04; §14.9 version note; §15 re-test policy); tags `paper-snapshot-2026-08-22`, `v8.2.0` | **Current for the canonical classification datasets.** The regression/count tier and `eudirectlapse` are superseded by the v3.5 rows below; the `eudirectlapse` loss recorded here did not reproduce (§17). |
| **16 Sep 2026: version-drift re-test — regression/count tier only** | **v3.5 (`v3.5_default`)** | `tabpfn-client 0.6.0`, `model_path="v3.5_default"` resolved via `src/model_version.py` (`TABPFN_MODEL_PATH`, defaults to `v3_default`); the **server default is now v3.5**, so an unpinned call no longer resolves to v3 | 1M rows / 200M cells / 160 classes / **20,000 cols** — 10× the v3 column cap (live-verified 2026-09-16 via `/tabpfn/get_settings`) | Master report **§16** (issue [#186](https://github.com/IFoA-ADSWP/tabular-foundation-model/issues/186)); 4 datasets × 5 folds, seed 42; per-fold predictions + manifests persisted under `predictions/` | **Current for `freMTPL2freq`, `spanish_motor_freq`, `spanish_motor_severity` only** (`bemtl97_amount`: superseded by the 8 Oct leak-fix re-run, §22). The canonical classification tiers are still v3 — do not cite v3.5 for those. Caveat: `scikit-learn` drifted 1.6.1 → 1.9.0, so the `ols` rows are **not** comparable to v3 (§16.4). |
| **17 Sep 2026: version-drift re-test — `eudirectlapse` classifier** | **v3 and v3.5, same day** (`v3_default` + `v3.5_default`) | `tabpfn-client 0.6.0`, both arms in one environment via `TABPFN_MODEL_PATH`; frontier harness (`--data`), not the TabArena lapse harness. Note `v3_default` is a server-side alias resolved to *its current default checkpoint*, so this v3 arm is not guaranteed to be the August checkpoint | unchanged | Master report **§17** (issue [#186](https://github.com/IFoA-ADSWP/tabular-foundation-model/issues/186)); 5 folds, seed 42, test folds identical to the published lapse benchmark (training data not — that harness held out a validation set); per-fold predictions for both arms under `predictions/` | **Current for `eudirectlapse`.** First genuine paired version test, extended to seeds 7 and 123 on 2026-10-08 (§17.9). The published v3 loss did not reproduce (§17.3); alias drift and fewer training rows are ruled out, leaving the TabArena wrapper (§17.4). |
| **14–17 Sep 2026: zero-inflation study (synthetic counts)** | **v3.5 (`v3.5_default`)**; first α=1.0 run v3 | `tabpfn-client 0.5.3`, `model_path="v3.5_default"` pinned in `scripts/eval/zero_inflation/models.py`. The first α=1.0 TabPFN rows (14–15 Sep) were scored unpinned, while the server default was still v3, and re-scored on v3.5 on 17 Sep | unchanged | [`experiments/zero-inflation/ZERO_INFLATION_TABPFN.md`](experiments/zero-inflation/ZERO_INFLATION_TABPFN.md) (issue [#159](https://github.com/IFoA-ADSWP/tabular-foundation-model/issues/159)); 3 α × 13 cells × 10 seeds; CSVs in `scripts/eval/zero_inflation/results/` | **Current for the zero-inflation study.** Synthetic data only — no insurance dataset. The v3 α=1.0 run (`results/alpha_1.0_v3/`) differs on zero-calibration, native-NLL failures and the gap to ZINB-GLM; cite only the v3.5 rows. |
| **23 Nov 2026: zero-inflation hurdle run (#662)** | **v3.5 (`v3.5_default`)** | `tabpfn-client 0.5.3` with local `tabpfn 8.5.0` (for the bar distribution), `model_path="v3.5_default"` pinned in `scripts/eval/zero_inflation/models.py`; paired against the September `tabpfn` rows | unchanged | [`experiments/zero-inflation/ZERO_INFLATION_HURDLE_RESULT.md`](experiments/zero-inflation/ZERO_INFLATION_HURDLE_RESULT.md); drift control `tabpfn_recheck` within 1.7e-4 nats of September per cell, not bit-exact | **Current for the hurdle extension.** Synthetic data only, same cells as the September study; a re-test on a later model is a new ticket. |
| **7 Oct 2026: version-drift re-test — Tier 3 calibration, `ausprivauto0405` + `norauto` + `bemtl97`** | **v3 and v3.5, same day** (seed 42), **v3.5** (seeds 7, 123) | `tabpfn-client 0.6.0`, `scikit-learn` 1.9.0, both arms via `TABPFN_MODEL_PATH` in an isolated venv; frontier harness, `--save-predictions` (fresh fits — no sweep reuse) | unchanged | Master report **§18** (`ausprivauto0405`), **§19** (`norauto`), **§20** (`bemtl97`) (issue [#186](https://github.com/IFoA-ADSWP/tabular-foundation-model/issues/186)); 5 folds × seeds 42/7/123 each; seeds 7/123 compare against committed August v3 folds (folds verified identical). Today's `v3_default` reproduces August's to ≤ 2.4e-5 log loss on all three datasets — **no alias drift** (§18.5, §19.5, §20.5) | **Current for the three Tier 3 datasets.** v3.5 improves log loss/Brier on every fold of all three; each published calibration loss reverses. `ausprivauto0405`: narrowly over the best GLM. `norauto`: beats LightGBM, but an exposure-aware GLM edges it (§19.4). `bemtl97`: clear win over LightGBM, AUC up too. |
| **8 Oct 2026: `bemtl16` re-run after its target-leak fix** | **v3 and v3.5, same day** (seed 42) | `tabpfn-client 0.6.0`, `scikit-learn` 1.9.0, frontier harness `--save-predictions`; data without `claim_responsibility_rate` (`data/raw/bemtl16.csv` SHA-256 `c07c8552…`) | unchanged | Master report **§21** (issue [#216](https://github.com/IFoA-ADSWP/tabular-foundation-model/issues/216)); 5 folds, seed 42 | **Current for `bemtl16`.** Every earlier `bemtl16` number includes the leak. Clean: TabPFN rank 1/9 on all five metrics under both versions; v3.5 improves log loss/Brier on 5/5 folds. |
| **8 Oct 2026: `bemtl97_amount` re-run after its target-leak fix** | **v3 and v3.5, same day** | `tabpfn-client 0.6.0`, `scikit-learn` 1.9.0, frontier harness `--regression --save-predictions`; `drop=["claim", "nclaims"]`, recorded in each prediction manifest | unchanged | Master report **§22** (issue [#216](https://github.com/IFoA-ADSWP/tabular-foundation-model/issues/216)); 5 folds, KFold seed 42 | **Current for `bemtl97_amount`.** Every earlier number (§4, §14.8, §16) includes `nclaims`. Clean: no model is much better than the mean; TabPFN loses RMSE by 1.4% (v3.5) / 2.6% (v3) because its mean predictions are biased low, while ranking on par or better. |
| **8 Oct 2026: home-turf size sweep on v3.5** | **v3.5** (default TabPFN arm) vs CatBoost / LightGBM / XGBoost refitted in the same run | `tabpfn-client 0.6.0`, `run_home_turf_size_sweep.py --tabpfn-default-only`; output `results/20261008-143926/` with a `model_version` column — the committed v3 sweep is untouched | unchanged | Master report **§23** (issue [#186](https://github.com/IFoA-ADSWP/tabular-foundation-model/issues/186)); 9 cells × 5 folds, same folds as §13 | **Current for the size sweep.** TabPFN wins 9/9 cells (v3: 8/9) and improves on v3 in every cell. The frontier now reuses sweep rows only from the model under test (§23.4). |
| **18 Oct 2026: the four v3 frontier wins on v3.5** | **v3 and v3.5, same day** (seed 42) | `tabpfn-client 0.6.0`, `scikit-learn` 1.9.0, frontier harness `--save-predictions` (`--regression` for the regression pair); versions and `estimate_cost` quotes recorded before any fit in `results/issue-222-preflight/preflight.json` | unchanged | Master report **§24** (issue [#222](https://github.com/IFoA-ADSWP/tabular-foundation-model/issues/222)); `coil2000`, `uslapseagent`, `ausautoBI8999`, `ausprivauto0405_vehvalue`, 5 folds each | **Current for these four datasets.** No win or frontier position lost; v3.5 is rank 1 on every metric of three of them. One secondary regression: `ausprivauto0405_vehvalue` MAE +0.005 on 5/5 folds, with RMSE unchanged. |
| **4 Nov 2026: D2 importance diagnostic** | **v2.5 (`v2.5_default`)** | local `tabpfn 6.4.1` | 2,000-row subsample | `tests/fixtures/diagnostics/d2_importance/20261104T1725Z-uslapseagent/record.json`; `docs/analyses/data/README.md` | **Current for that diagnostic only. Not a benchmark number; do not cite it as v3.** |
| **13 Dec 2026: v4 version-drift re-test — the four regression cells v3.5 lost or tied** | **v3.5 and v4, same day** (`v3.5_default` + `v4_default`), seeds 42/7/123 | `tabpfn-client 0.11.4` in an isolated venv outside `requirements.lock` (which keeps 0.3.3), `scikit-learn` 1.9.0, both arms via `TABPFN_MODEL_PATH`; server-default ensembles kept (8 estimators v3.5, 4 v4); versions and quotes recorded before any fit in `results/issue-775-preflight/seed*/preflight.json`. **v4 is hosted only** (released 2026-12-02; open weights announced for 2027) | not re-measured | Master report **§25** (issue [#775](https://github.com/IFoA-ADSWP/tabular-foundation-model/issues/775)); `freMTPL2freq`, `bemtl97_amount`, `spanish_motor_freq`, `spanish_motor_severity`, 5 folds × 3 seeds; per-fold predictions for both arms under `predictions/` | **Current for these four datasets on v4.** v4 beats v3.5 and LightGBM on 60/60 folds; the three v3.5 losses and the Spanish-frequency tie become wins. MAE moves the other way (v4's predictions are less biased low). Today's v3.5 arm does **not** reproduce §16's v3.5 means on three of the four datasets (§25.4), so cite v3.5 numbers for them from §25's same-day arm or §16 with that caveat. |

*2026-11-09 (#522): the Apr row above says "never run". That is true of Apr 2026 and the benchmark era, and the imperative there is scoped to the v2-era **benchmark** numbers. A v2.5 run exists — the 4 Nov row.*

**Pilot runs before #285 are not pinned.** Until 2026-10-30 the pilot constructed
`TabPFNClassifier` (the **local package**, not the hosted client) without `model_path`, so it took the
package's own `auto` resolution. What `auto` resolves to is *not recorded anywhere* in those runs: the
record states the repository's resolver label, which is intent, not observation. The v3.5 row below
records that the **hosted server** default moved to v3.5; whether a given local package's `auto`
followed that move depends on the package version, and nothing in the pilot's records establishes it.

#285 changed this twice. The first attempt passed `v3_default` — a **label** — to the local
package, which takes a file name, a path or `"auto"`; every arm of the 2026-10-31 smoke failed in
three seconds. The pilot now passes a path **only when an operator sets `TABPFN_MODEL_PATH`**, and
otherwise lets the library choose while recording `version: auto`, `version_source: auto`.

So a pilot record says `pinned:<value>` only when someone pinned, and `auto` when nobody did.
Treat earlier pilot labels as attribution by declaration rather than measurement; the anchor (D9)
re-baselines every run, so it is the first pilot whose numbers carry a version the record can
defend.

```mermaid
timeline
    Mar-Apr 2026 : v2.0 via API (our runs: reports, replication, benchmarks)
    Apr 2026 : v2.5 released (paper caveat; no benchmark run)
    Apr-Aug 2026 : v2.6 weights exist (100k cap, gap — no manifest)
    Aug 2026 : v3_default, client 0.3.3 (successor frontier, §12 correction Aug 4)
    Sep 2026 : v3.5_default, client 0.6.0 (regression/count re-test, §16; eudirectlapse v3 vs v3.5 paired, §17)
    Oct 2026 : Tier 3 calibration re-tests (ausprivauto0405, norauto, bemtl97), v3 vs v3.5 paired + 3 seeds (§18–§20); v3_default alias verified unchanged since Aug; bemtl16 and bemtl97_amount re-run after target-leak fixes (§21, §22); size sweep on v3.5, 9/9 cells (§23); the four v3 wins on v3.5, none lost (§24)
    Nov 2026 : v2.5 local checkpoint — D2 importance diagnostic
    Dec 2026 : v4_default, client 0.11.4 (hosted only) — the four regression cells v3.5 lost or tied, v3.5 vs v4 paired, 3 seeds (§25)
```

*2026-11-09 (#522): the Apr line above read "referenced in paper caveat, never run by us", and the diagram carried no Nov line. Both are corrected.*

Tags: `paper-snapshot-2026-08-22` (pre-hygiene baseline backing §14.x verdicts), `v8.2.0` (benchmark suite + version-drift policy).

## What flipped between v2-era and v3 (so you are not confused)

| Finding (v2-era, legacy work, Mar–Apr 2026) | v3 re-test (this repo, Aug 2026) |
|---|---|
| "TabPFN is a small-data specialist" (wins ≤10k rows) | Refined: best risk-ranker on 6/6 classification sets **including 163–184k rows** (AUC deltas +0.006–+0.033 over best GLM); small-data is a secondary strength, not its identity |
| Lapse tie: GLM 0.599 vs TabPFN raw 0.593, calibrated Brier 0.1080 best | `eudirectlapse` disclosed as **genuine classification loss** (TabPFN 0.6101 vs best GLM 0.6260, additive structure) — **did not reproduce in the frontier harness, §17.3 (2026-12-27); do not cite this figure**; Spanish lapse is the real win (0.7553 vs 0.7500, 5/5 folds) |
| Regression: mixed, needs finetune | Confirmed at scale: off parsimony frontier 5/12, all at ≥53.5k rows — prefer GBDT/GLM for count model; claim/no-claim *reframe* is TabPFN triage territory (AUC #1, p≈0.001) |
| Calibration: +0.87% Brier via isotonic | Holds, with two ~1e-4 paired-significant exceptions vs tuned baselines (see §14.13) |

## What flipped between v3 and v3.5 (Sep–Oct 2026)

| Finding (v3, Aug 2026) | v3.5 re-test (§16 2026-09-16, §17 2026-09-17, §18–§20 2026-10-07) |
|---|---|
| Off the parsimony frontier **5 of 12**, all at ≥53.5k rows | **4 of 12** — `spanish_motor_freq` moved onto the frontier |
| Spanish frequency signal is "tree-extractable only": LGBM 0.8916 vs TabPFN 0.9876 (§14.9) | **Falsified for this dataset**: 0.9031 vs 0.8916, paired p=0.47 — not statistically separable |
| `freMTPL2freq` 0.3877 vs LGBM 0.2911 (+33%) | 0.3013 (−22.3%), gap +0.0101 — still paired-significant (p=0.0004, 0/5 folds), so **improved, not competitive** |
| `bemtl97_amount` / `spanish_motor_severity` losses | Both improved (−3.7% / −1.4%) but remain paired-significant losses; LGBM still ~1.4× better on `bemtl97_amount`. **`bemtl97_amount`'s figures include a target leak (§22): clean, the loss is 1.4% (v3.5), not ~1.4×** |
| `eudirectlapse` is a **genuine classification loss**: TabPFN 0.6101 vs LR 0.6260, additive structure (§14.10, TabArena harness) | **Did not reproduce, even for v3** (§17). On identical folds in the frontier harness: v3 AUC 0.6331, v3.5 0.6367, one-hot LR 0.6271. Against that fair LR, v3 wins ranking and ties calibration; v3.5 wins all five metrics. Paired v3→v3.5: log loss, Brier and PR-AUC significantly better. Holds on seeds 7 and 123 (§17.9), except that v3's calibration tie becomes a narrow log-loss loss on seed 123. Cause of the August gap: not alias drift (§18.5), not fewer training rows (§17.4) — by elimination, the TabArena wrapper. **Do not cite as a model property.** |
| `ausprivauto0405`: the whole linear family beats TabPFN on log loss and Brier, seed-stable (§14.13.3) | **Does not hold on v3.5** (§18). Log loss 0.24026 → 0.23816 (p=0.0002, 5/5 folds), rank 5/9 → 1/9; holds on seeds 42/7/123. Beats one-hot LR, `glm_eng`, and one-hot LR + log(Exposure) — the last only narrowly (−0.0003 to −0.0004, p≈0.03–0.04). AUC unchanged within noise (still #1) |
| `v3_default` alias might resolve to a newer checkpoint than August's (§17.4) | **Not observed**: today's v3 matches August's per fold to ~1e-5 log loss on `ausprivauto0405`, `norauto` and `bemtl97` (§18.5, §19.5, §20.5), and to ≤ 1.3e-4 on `coil2000` and `uslapseagent`, with regression means within 7e-6 on `ausautoBI8999` and `ausprivauto0405_vehvalue` (§24.4) |
| `norauto`: TabPFN AUC #1 but loses log loss/Brier to LightGBM, 0.17619 vs 0.17518 (§14.11, §14.13.3) | **Loss reverses** (§19): v3.5 0.17446, beats LightGBM on 15/15 folds over seeds 42/7/123. **But** a one-hot GLM with log(`Expo`) — not among the original baselines — scores 0.17432, edging v3.5 on 13/15 folds and beating v3 on log loss/Brier (0/15) and, narrowly, AUC (§19.4). Baseline issue, not a version effect |
| `bemtl97`: TabPFN AUC #1 but rank 5/9 on log loss, behind LightGBM 0.34279 vs 0.34177 (§14.11, §14.13.3) | **Loss reverses** (§20): v3.5 0.34044, beats LightGBM on log loss/Brier/AUC on 15/15 folds over seeds 42/7/123; rank 1/9 on every seed. AUC also rises v3 → v3.5. The exposure-aware GLM (0.34209) trails LightGBM here, so no §19.4-style caveat |
| `bemtl16`: TabPFN lift@10% rank 3/9, behind LightGBM and CatBoost (§14.12.3) | **A target-leak artefact** (§21, #216): with `claim_responsibility_rate` removed, TabPFN is lift rank 1/9 under v3 (1.776 vs LightGBM 1.754) and v3.5 (1.769), and first on every other metric |
| Size sweep: TabPFN wins 8/9 cells; the one loss is `bemtl97` at full size, LightGBM by 0.001 (§13.2) | **9/9 on v3.5** (§23): the full-size `bemtl97` loss reverses (0.3404 vs 0.3418), and v3.5 improves on v3 in every cell |
| The four v3 frontier wins — `coil2000`, `uslapseagent`, `ausautoBI8999`, `ausprivauto0405_vehvalue` — TabPFN rank 1 on every metric (§14) | **All hold on v3.5** (§24): no win or frontier position lost, and v3.5 is better than v3 or tied on every frontier metric. The `uslapseagent` log loss / Brier and `ausautoBI8999` RMSE leads, within one SE on v3, are paired-significant on v3.5. Exception: `ausprivauto0405_vehvalue` MAE is worse on v3.5 (+0.005, 5/5 folds); its RMSE is unchanged and not separable from LightGBM under either version |

**The fine-tuning pilot pins `v3_default`, and cannot use v3.5 (2026-11-03).** D12 pins **v3_default**
for the replication on `uslapseagent` — the same line the anchor ran, now named in the record rather
than inferred from the checkpoint field. The pin matters because the library default is `auto` and the
**hosted server's** default has moved, so an unpinned run can no longer be *assumed* to be v3.

> **Corrected 2026-11-08.** The pin could not be carried: the launcher had no route for one (#402), and the
> replication resolved `version: auto` to `v3_default`. Read the paragraph above as the intent, not as a
> description of the run: the replication result states plainly that it was **unpinned**, and warns against
> the claim this paragraph makes. The line is right — v3_default is what ran — but "pinned" is not.

**v3.5 cannot be used for this work.** It exists on the **hosted client** line (`tabpfn-client 0.6.0`,
regression/count datasets). The local package at the pilot's version — `tabpfn 8.5.0`, the version the
anchor ran on — enumerates only `V2, V2_5, V2_6, V3` and exposes no v3.5 classifier checkpoint, and the
fine-tuning path is local-package only. A v3.5 pin is therefore **not expressible**, not merely
unwired. The pin also passes a **path, not a label** (#285, #345).

> **2026-11-09** (#522). "The local package" here is scoped to the **fine-tuning pilot** (`tabpfn 8.5.0`). The
> diagnostics ran on `tabpfn 6.4.1`, a different local-package line — see the 4 Nov row in the timeline.

**Until a classification run lands on a newer version, do not cite v3.5 for any classification
number.** #186 owns the gap. A number measured under `version: auto` in this repo resolved to v3 (the
anchor's checkpoint field) and must not be re-described as v3.5.

> **2026-11-15** (v3.5 stack landing). The gap this paragraph describes is the **pilot's** line:
> the hosted-client classification re-tests landed with the v3.5 stack — `eudirectlapse` (§17) and
> the three Tier 3 calibration datasets (§18–§20). Cite those sections for classification numbers
> on v3.5; the local-package fine-tuning route still cannot express a v3.5 pin.

## What flipped between v3.5 and v4 (Dec 2026)

| Finding (v3.5, Sep–Oct 2026) | v4 re-test (§25, 2026-12-13, same-day pairs, seeds 42/7/123) |
|---|---|
| `freMTPL2freq`: TabPFN loses Poisson deviance to LightGBM, 0/5 folds (§16) | **Reverses**: v4 0.2839 vs LightGBM 0.2911 at seed 42, 15/15 folds over three seeds |
| `bemtl97_amount`: TabPFN loses RMSE by 1.4% (§22) | **Reverses, narrowly**: 1.9927 vs 1.9955 at seed 42, 15/15 folds; the margin is about 0.14% |
| `spanish_motor_severity`: TabPFN loses RMSE, 0/5 folds (§16) | **Reverses**: 1.8262 vs 1.8372 at seed 42, 15/15 folds |
| `spanish_motor_freq`: TabPFN ties LightGBM (§16.3) | **Wins** every fold (p 0.002–0.036 per seed) |
| TabPFN's level on zero-inflated targets is biased low (§22.4) | Bias 40–48% low on v3.5; on v4 between 24% low and 5% high. So MAE gets **worse** on v4 while RMSE and deviance improve (§25.3) |
| `v3.5_default` measured 2026-09-16 (§16) | **Not reproduced on three datasets** by today's v3.5 arm: `freMTPL2freq` 0.3013 → 0.2972; the cause (alias or client 0.6.0 → 0.11.4) is not identified (§25.4) |

## Per-artifact validity (this repo)

| Artifact | Tested | TabPFN | Verdict |
|---|---|---|---|
| the v2-era reports in `docs/archive/` (registry `last_updated` 2026-04-04 → 2026-04-07) | Apr 2026 | v2 era (weights ID unrecorded) | v2-only; see banner on each report |
| `notebooks/adswp_project/REPLICATION_*` (seed 45, 70:30) | Apr 2026 | v2.0 via API (per paper) | Re-run on v3 before citing |
| `outputs/current/tables/*revalidation*.csv` (2026-04-05) | 2026-04-05 | v2 era | Superseded by this repo's frontier runs |
| `notebooks/baseline_experiments/01–08`, `scripts/*finetune*`, `scripts/run_*benchmark*` | Mar–Apr 2026 | v2 era | Methods reusable; numbers not portable |
| `docs/analyses/data/` — `d2_importance` | 2026-11-04 | v2.5, local `tabpfn 6.4.1` | **v2.5 only — do not cite as v3** |
| `docs/analyses/data/` — `d1_profiling` | 2026-11-07 | record labels `v3_default`; **no model is fitted** | the profile is the CSV's, not a model's — the version label attests the environment, not the numbers |

## What to do

1. **Citing old numbers?** Quote with version: "TabPFN v2.0 via API (Mar–Apr 2026): lapse AUC 0.593 vs GLM 0.599". Never write "v2.6" unless you have a manifest proving the weights ID — `tabpfn==2.6.0` is the pip package, not the model.
2. **Running today?** Install, run, and write a `manifest.json` (model, package, date, seed, dataset SHA). If on v3, compare against `archive/frontier-benchmark/TABPFN_BENCHMARK_SUMMARY.md`, not the legacy v2-era tables.
3. **Bumping versions?** Follow the re-test policy: trigger (new weights/client) → scope (canonical folds) → diff (paired per-fold tests) → addendum (append here + report header, never silently overwrite).

> **2026-11-09** (#522). Item 1's rule extends to v2.5: cite it only with a record naming the checkpoint.
