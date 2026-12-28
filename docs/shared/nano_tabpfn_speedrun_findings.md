# What the nanoTabPFN speedrun established — a synthesis of 39 findings

> **Status:** current — cross-repo synthesis, 2026-12-17 (issue #813). It measures nothing and
> runs nothing; every finding belongs to `nano-tabpfn-speedrun` and is cited by its finding ID
> (F1–F39). No hosted TabPFN `v3_default` arm is involved: the owning models are **TabICLv2**
> (`soda-inria/tabicl`, arXiv 2602.11139) and **nanoTabPFN** (arXiv 2511.03634). TabPFN figures
> quoted in F6/F8 are reference points from this repository's earlier benchmark, not paired arms.

**The question.** Can a domain-shaped synthetic prior beat a generic one at nano scale — and can
an open-weight tabular foundation model cover lapse, claim frequency and claim severity on
insurance data?

**The answer, in one paragraph.** The prior line is **closed**: the released TabICLv2 checkpoint
already extracts the learnable zero-inflation signal at the Bayes bound with no training (F32), and
the residual axis — conditional severity magnitude — is a feature-set ceiling (F30). **TabICLv2
wins lapse** on paired evidence (F8, F11), and survives a configuration check (F39). For
**severity and frequency** a depth-3 GBDT is measurably better than TabICL on the Spanish tail at
12,000 rows (F16, F17, F23, F27), while a two-step TabICL model beats a single-stage GBDT on every
metric except p99, where it ties (F31). The load-bearing weakness is that **severity and frequency
rest on one table** — 53,502 Spanish policies (F21, F28).

| Question | Answer | Evidence | Confidence |
|---|---|---|---|
| Can a bespoke insurance prior help? | **No — closed** on the measured axes | F14, F19, F20, F30, F32 | Good where measured |
| Lapse (classification) | **TabICLv2** beats a depth-3 GBDT | F8, F11, F39 | Good — 3 of 4 tables; `coil2000` UNTESTED (F39) |
| Severity tail (p99) | **GBDT** beats TabICL at 12,000 rows; two-step TabICL ties on p99, wins lift@1% | F16, F17, F23, F27, F31 | Moderate — **one table** |
| Claim frequency (count) | Same table and same claim events as severity | F21, F30 | Moderate — same table |
| Is nanoTabPFN competitive? | **No** | F6, F7, F34 | Good on the tested table; F34 gaps are upper bounds |

Every finding is from an executed run on the author's machine; none is quoted from a paper or a
leaderboard. **`UNRESOLVED` means measured and could not decide. `UNTESTED` means not run.**

## 1. Lapse — TabICLv2 wins, with error bars

- **F8:** TabICLv2 is open-weight and BSD-3-Clause, and beats a depth-3 GBDT on the paired
  comparison: uslapseagent 0.9452 vs 0.9339 (+0.0113), eudirectlapse 0.5862 vs 0.5671 (+0.0191) at
  3,000 rows, 3 trials, `n_estimators=4`, CPU. Caveats: both tables capped at 3,000 rows, no PR AUC,
  one seed for the margins.
- **F11:** with error bars, TabICL is significant on **3 of 4 tables** and tied on the fourth —
  F10's "every table" was overstated.
- **F39 (the configuration check):** Audit 3 corrected itself — `n_estimators` is TabICL's ensemble
  size, so the repo ran TabICL at half its default while the GBDT ran `max_iter=300` (three times
  its default). On 8 paired trials across three tables with a GBDT tuned per trial (25 configs ×
  5-fold CV), Arm A (repo vs repo) reproduces F11's verdict: signs **3/3**, significant **2/3**.
  Arm B (TabICL at the library default vs tuned GBDT) stays positive and significant on the same
  two tables. B − A is numerically negative on all three but **every CI contains zero** — "tuning
  the baseline shrinks TabICL's lead" is **UNRESOLVED**, not a null and not a confirmed shrink.
  `coil2000` was killed under the wide-table cap and is **UNTESTED**. Consequence: F11 stands at
  standard configuration; the provisional marker is cleared.
- **F12:** the classification prior gap is **monotone single-feature structure, not interactions**
  — classification-only (`max_classes=2`), it does not transfer to regression.

## 2. The prior hypothesis is closed

- **F14:** TabICL's regression prior generates **exactly zero zeros in 200 of 200 tables**, while
  real insurance severity/frequency is 89–95% zeros. A real, specifically located defect.
- **F19/F20:** a zero-inflated prior is buildable — the safe region is broad (20 of 180 configs
  contiguous; F19's "knife-edge" was withdrawn in F20 as a grid artefact). But **learnability is
  the constraint**: a generator that zeroes rows at random is uninformative (AUC 0.494 vs null
  0.491); feature-linked zeros calibrated to the real tables (~0.68 zero-AUC) carry **+0.202** of
  learnable signal — real, and a third of the toy +0.505 that perfect separability suggested.
- **F18/F21:** distribution shape is not the lever. A correctly shaped Tweedie GLM reaches 0.186
  against the GBDT's 0.247, and the standard two-part model reaches 0.266. A prior would have to
  make TabICL a better **learner**, not a better-shaped one.
- **F30:** the residual axis is a feature-set ceiling — conditional severity magnitude is **~5%
  explainable** (best R² +0.047 across three model families and every splitter). The claim
  **indicator** carries the signal (AUC 0.708; top 500 by P(claim) have mean severity 3.67× overall
  at a 40% claim rate).
- **F32:** the decisive result — with no training, TabICL reaches **0.699 against a calibrated
  0.708 ceiling on feature-linked zero-inflation (98.7% of the learnable signal)**, beating GBDT
  (0.650). The random-mask null is at chance (0.496). There is nothing left for a custom prior to
  add on that axis, so **the prior line is closed, not deferred**, and GPU prior retraining is not
  justified.
- **F25:** the sibling zero-inflation study ([ZERO_INFLATION_TABPFN.md](../experiments/zero-inflation/ZERO_INFLATION_TABPFN.md),
  PR #189) independently confirms marginal-easy / conditional-hard — TabPFN v3.5 matches
  purpose-built ZINB-GLMs — but its generator draws the zero mask independently of covariates (the
  null arm), and it has no GBDT arm.

## 3. Severity and frequency — the deliverable and the tail

- **One table.** `spanish_motor_freq.csv` is `spanish_motor_severity.csv` with the target swapped:
  same 53,502 policies, 20 columns row-for-row identical, same 5,950 claim events (F21, F30).
  Every local candidate was audited (F28: 42 targets across 15 files) — **exactly one usable
  independent severity table exists**, the one in use. Two targets in `bemtl97` were later found
  to leak the target; `spanish_motor_severity` has no leaks, so F13–F27 stand. Spanish `p99` is
  trustworthy (the cliff sits above it); `max` and `p99.9` are not.
- **F13/F15:** the top 1% of claims were predicted at ~0.26 of true size; the full 53,502-row test
  needs a ~32 GB buffer on this machine, blocking the volume test by hardware.
- **F16/F17:** row count is not the explanation. TabICL's tail shortfall is **invariant** to rows
  (0.294 → 0.260 over 8× data) while the GBDT improves (−0.082) and **crosses over** it (0.247 vs
  0.260 at 12,000 rows). The crossover survives `n_estimators=4` (agrees within 0.002).
- **F23:** the old "±0.03 noise floor" is **withdrawn** — it compared paired deltas against
  unpaired spread. With 8 paired trials the bar is **0.2483 ± 0.0114** and all severity gaps
  resolve: TabICL +0.0126 [+0.0059, +0.0205], hurdle +0.0145 [+0.0088, +0.0211], Tweedie −0.0638
  [−0.0773, −0.0508]. Nothing reverses; the earlier results gain error bars.
- **F27/F26:** **F26 is retracted** — it varied rows and estimator budget together and attributed
  the difference to one. F23 reproduces at its exact configuration (+0.0140 [+0.0056, +0.0226]).
  Row count is the variable; estimator budget is not. Allstate was never a refutation (it ran at
  3,000 rows, where the effect does not exist on Spanish either); the 12,000-row Allstate
  replication was abandoned on the 8-core box (one completed trial reversed the sign, n=1 — a hint
  the crossover may be table-specific, not a result).
- **F31 — the severity/frequency deliverable:** two-step TabICL (TabICL classifier × TabICL
  regressor on the 5,950 claimants) beats single-stage GBDT on indicator AUC (+0.014), log-loss
  (−0.42), Gini (+0.025), Poisson deviance (−0.028) and lift@1% (+0.31); it **ties on p99** (0.250
  vs 0.247, UNRESOLVED) — the F30 magnitude ceiling. Use this where the need is triage/ranking;
  a depth-3 GBDT remains the transparent, cheap choice and is measurably better on the tail.
- **F33 — second-country indicator replication:** freMTPL2 (France, 678k policies, 9 features), 8
  paired trials at 12,000 rows: TabICL wins the claim indicator by **+0.0623 AUC** [+0.0333,
  +0.0913], t=+4.22, 8/8 positive; lift@1% +1.65 [+0.59, +2.70]. Real but modest and per-trial
  deltas run +0.011 to +0.136. **The tail does not resolve**: p99 delta −0.1229 [−0.2574, +0.0117].
  The tail leg is **UNTESTED**, and this is not a replication of F30/F31 (fewer features, different
  country and claim rate).
- **F36/F37/F38 — the tail number, decomposed:** the 0.26-vs-0.72 seam is **training population,
  not metric** (F36: training on claimants moves tail ratio +0.24 to +0.56, all four arms
  significant; scoring population moves it only 0.01–0.09, sign inconsistent). F30's 0.72
  is conditional on its evaluation subset, not an unreachable oracle; whether a deployable
  configuration reaches it is **UNTESTED**. Removing all magnitude features moves the ratio by
  −0.0004 [−0.0061, +0.0052], p=0.859 — **UNRESOLVED** (F37). Shuffling the indicator's alignment
  moves it by −0.0002 [−0.0059, +0.0056], p=0.9455 — **UNRESOLVED**; an oracle contrast resolves
  at +0.5657 [+0.5498, +0.5816] but changes scale and information together, so no accuracy claim
  follows (F38). Both accuracy legs remain unresolved; the evidence is *consistent with* p99
  tracking the prediction vector's marginal shape/scale. `p99` at `test_cap=2000` rests on ~20
  values — hence the wide intervals.

## 4. Packaging — what a saved TabICL model is (F35)

Round-trip save → fresh process → load → predict reproduces predictions **exactly** (max|diff|
0.000e+00), and two independent fits reproduce exactly. The deliverable is shippable — with a
structural caveat: **a saved TabICL model is the training data, not weights**. No weights-only
artifact exists because `predict()` needs the context at load time. The default save is 6.17 MiB,
of which 6.15 MiB is the training rows; `save_kv_cache=False` removes exactly one byte; enabling
the KV cache yields ~1,400× the raw data.

## 5. Negative results — nanoTabPFN is not competitive

- **F6:** nanoTabPFN (356k parameters) reaches 0.8071 where CatBoost reaches 0.9440 and TabPFN
  0.9466 — the "smaller model matches TabPFN" premise is false. The insurance prior's own effect
  is +0.0097 ROC (one seed), far too small.
- **F7:** the low-data escape route is false too: flat at ~0.74 across 50–1,500 rows while a
  depth-3 tree climbs to 0.92.
- **F34:** nanoTabPFN also loses to **its own paper's baselines** on F6's exact split (8 seeds):
  random forest 0.9342, kNN 0.9086, decision tree 0.8208 vs Arm B 0.8071 (one seed). Two baselines
  beat it cleanly; the decision tree's gap is inside noise. The comparison is not paired and both
  F6 arms are non-converged, so the gaps are **upper bounds**; the paper's own experiment is not
  contradicted. F6's verdict stands; its stated basis did not.

## 6. Method lessons — arguably the more valuable output

The project produced several findings about measurement itself, enforced by its process:

- **Paired tests, not summaries.** Never compare models by a ratio of means across trials; report
  the paired difference and its CI (F33). Compare paired deltas against the spread of the delta,
  not the unpaired spread of one model (F23 withdrew the noise floor for this). A pre-registered
  bar must be quoted from the finding that established it, not copied from a sibling script (F33).
- **Enumerate every differing setting** before attributing a disagreement to one (F27).
- **A conclusion must be checked against the numbers printed beside it.** Twelve instances of a
  conclusion asserted against its own output were caught, including a Tweedie sweep with
  byte-identical results and a silent loader target substitution (F18, F21, F29; see CONCLUSIONS.md
  §5). A benchmark that measured nothing must exit non-zero (F15).
- **Never infer a target, encoding or denominator — declare it or raise** (F13, F14). Integer
  categoricals silently learn a false ordering (F4); 1% NaN poisons the forward pass (F1).
- **Retractions are kept in place.** F26 is retracted in full by F27; F9's "wide tables lose" was
  withdrawn as an under-tuned ensemble (F10); F19's knife-edge was withdrawn as a grid artefact
  (F20). A `replace_all` patch corrupted CONCLUSIONS.md from 349 to 2,575 lines while content
  checks passed; the guard now checks document shape (F29).

## 7. What remains open, and what we would not claim

1. **Replication is the top action and is externally blocked:** a second uncapped severity table
   from a new data source (F28). Allstate is the candidate (F24), but the 12,000-row run was
   abandoned on this machine (F27).
2. **The metric question was decided as capital/reserving**, so p99 is the right target — and the
   data does not support p99 decisions: full-table-trained models do not predict the top 1% better
   than ~0.25 of true size (F36 qualifies: whether a deployable configuration reaches 0.72 is
   UNTESTED). For triage, ship the two-step TabICL and prioritise lift@1%.
3. **Open cells:** F37/F38 accuracy legs are UNRESOLVED; F39's `coil2000` is UNTESTED and the
   margin change is UNRESOLVED; F34's gaps are upper bounds from an unpaired, single-seed arm.
4. **Do not cite F26.** Do not call any result on a second severity table a replication of
   F30/F31 unless it matches their task; Allstate has zero zeros, so it replicates the crossover,
   not the zero-inflation argument (F24).
5. **No per-prediction interpretability** from any model here is solved; a GBDT still explains an
   individual premium better (findings index, "Still open").

## Sources and ownership

Every number and verdict above belongs to `nano-tabpfn-speedrun`: its findings index (39 entries,
F1–F39), CONCLUSIONS.md, ROADMAP.md, DISTILLATION.md, and the individual finding files with their
runs. This note restates them for readers of this repository and owns no number of its own.
Related here: [levers_assessment.md](levers_assessment.md) carries the prior-line row and
cross-repo caveat; the sibling frequency/severity verdict lives in
[freq_sev_fair_test_result.md](../experiments/fair-test-freq-sev/freq_sev_fair_test_result.md) and
is independent evidence, not a substitute. The source repository is private
(`IFoA-ADSWP/nano-tabpfn-speedrun`); the owning documents are its findings index and CONCLUSIONS.md.
