# Plan — structural extrapolation of tabular foundation models in loss reserving

**Status:** Proposed — note written 2026-12-14; it authorises no run, spend or ticket.
**Origin:** the research brief and the paper audit of
[`IFoA-ADSWP/tfm_benchmarking_finetuning`](https://github.com/IFoA-ADSWP/tfm_benchmarking_finetuning),
inspected at commit `52daa692bb0c418b0a921b61dbd1b7e534a7907d` (2026-12-08), followed by an audit of
[`IFoA-ADSWP/tabpfn-reserving`](https://github.com/IFoA-ADSWP/tabpfn-reserving) at commit
`275004e1b35658cce27cd3e0766e438bbd64262c` (2026-11-14). The question was how to move beyond a
benchmark-and-fine-tuning paper into a next contribution with a distinct claim, rather than another
model sweep.

## 1. What the paper already owns

The paper is *Tabular Foundation Models for Actuarial Prediction: Benchmarking and Fine-Tuning*
(British Actuarial Journal submission). Its three result lines are:

1. **Default benchmark (§3.1).** Nine default methods on twelve insurance targets, release
   `v3.5_default`, seed 42, five folds. TabPFN's log loss is at or below the best registered
   baseline on all six classification targets by 0.4–4.2% (paired p ≤ 0.003), and it is first on
   AUC and PR-AUC on all six. It loses `freMTPL2freq` significantly (0.30125 vs LightGBM 0.29113,
   p = 0.0004, 0/5 folds) and is inseparable on `spanish_motor_freq` (p = 0.47). Severity/value
   splits: one win (`ausautoBI8999`), one tie (`ausprivauto0405_vehvalue`), two losses on
   zero-inflated targets.
2. **Fine-tuning (§3.2–§3.3).** One small gain on `uslapseagent` (+0.0035 ROC AUC; paired log-loss
   −0.0058), two bounded nulls, one precision-gate stop. Frequency pooled +6.85% Go; French
   per-claim severity −0.92% No-go; Spanish severity inconclusive. The severity dose ladder improves
   Spanish severity when claim-weighted but flips sign per policy.
3. **Metric-dependence finding (§3.1.4, §3.2).** On zero-inflated counts, MAE is minimised by
   predicting zero, so TabPFN's apparent MAE win is under-prediction, not skill; deviance remains
   the comparison metric.

The paper's decision rule is a **conditional preference, not a replacement**: default TabPFN is
preferable when data is scarce (roughly ≤5,000 rows, classification) or when classification/lapse
performance is well above the linear floor; the count model at scale is excluded; severity splits
by structure; and where a fitted-coefficient story is required, prefer the GLM.

### What the paper says is missing

- **No tuned baselines:** "no method was tuned" — the comparison is against competent defaults,
  not the best each family can do.
- **Version-bound:** benchmark is `v3.5`; fine-tuning cells are `v3`; targets moved 1–22% between
  releases.
- **One split seed** for classification except three datasets re-run at seeds 7 and 123; all splits
  are random, no out-of-time validation.
- **Portfolio, not sample:** twelve targets across nine datasets.
- **Evidence gaps:** no captured Spanish fine-tuning cell, missing anchor prediction arrays,
  missing imbalance caches, no capture for the ladder's `eudirectlapse` row, some rows resolve only
  to aggregate result files, seven of nine datasets lack a verified licence/access route.
- **`uslapseagent` caveat:** `allcause` (competing death outcome) and `DJIA` (censoring proxy)
  remain in the feature set; the paper records this in a footnote. The paired delta is unaffected;
  the absolute level is compromised.
- **No premium / pure-premium product**, no frequency × severity product model, no reserving, no
  fairness analysis, no explainability or regulatory assessment.
- **Pooled transfer** was designed and never run; the paper names it as the largest open question
  the fine-tuning work leaves.
- **Licence:** the measured weights are non-commercial; the paper supports research evidence, not
  deployment.

## 2. Option landscape

Scored qualitatively against uniqueness/ownability, expected benefit, feasibility with available
data/compute/licences, and what the option produces (paper, benchmark, tool, or cleaner answer).

| Option | Relationship to the paper | Unique / ownable | Benefit | Feasibility | Verdict |
|---|---|---:|---:|---:|---|
| **Reserving structural extrapolation** — depth bias, tail coverage, threshold-ladder / conformal repair | Not in the paper; sibling `tabpfn-reserving` repo has 464 units across 257 real triangles and a measured failure | High | High | Medium | **Flagship** |
| **Exposure proportionality and out-of-range extrapolation** | Paper finds exposure-aware GLM nuances but never tests extrapolation | Medium–High | High | High | Strong second chapter |
| **Ordered / clustered conformal and distributional calibration** | Paper has Brier/coverage caveats but no conformal, CRPS or interval-score programme | Medium | Medium–High | High | Best quick add-on |
| **Structural reliability benchmark / failure atlas** | Extends the paper from accuracy benchmarking to validity/stress testing | High if packaged with data + mechanisms | High | High effort | Paper vehicle / umbrella |
| **Pooled transfer** — the paper's named largest open question | Direct fine-tuning sequel | Medium | Medium–High | Medium; v3-only path, data/licence | Defer as flagship; possible later sequel |
| **Tuned baselines + paired v3-vs-v3.5 test + TabPFN-4** | Validity guardrail to the paper's default benchmark | Low | High validity | High | Guardrail, not contribution |
| **Proper scoring + frequency×severity product / pure premium** | Paper explicitly leaves the product model untested | Low–Medium | High practice relevance | High | Supporting evaluation |
| **Fairness / proxy bias analysis** | Paper names it as future work | Medium–High | High governance value | Low–Medium: missing protected attributes | Data-gated |
| **Explanation stability / validation study** | Paper says the archive contains no explainability or regulatory assessment | Medium | High governance value | Low–Medium | Separate governance paper |
| **Temporal / grouped drift robustness** | Paper admits all splits are random | Medium | High relevance | Low: no temporal insurance dataset | Park until data exists |
| **Cross-triangle / fleet-context adaptation** | High-ceiling extension of the reserving thesis | High | Potentially high | Medium–High; leakage risk | After the flagship |
| **Test-time compute / context curation** | External 2026 frontier | Low–Medium | Medium | Medium | Fast-follower; not flagship |
| **Second family / hybrid / distillation / RealMLP** | Model comparison and production routes | Low–Medium | Low–Medium | GPU/licence constraints | Defer |
| **More fine-tuning / hurdle / zero-inflated / imbalance** | Paper tested or ruled out these levers | Low | Low | High | Stop |

## 3. Recommendation

**Flagship: structural extrapolation of TFMs in loss reserving, with a cluster-robust evidence
base and targeted level/tail repair.**

It is the only option that combines:

- a **measured, mechanistic failure** — TabPFN-3.5 was closer than Chain Ladder on only 38.8% of
  464 paired fleet evaluations; 90/95% interval coverage was 78.0%/84.7%; 13.8% of outcomes sat
  above the 95% bound against 1.5% below; per-step bias was +3.2% (se 0.36%) where the model
  extrapolates;
- **real actuarial data** — 464 paired evaluations across 257 unique triangles, drawn from 639
  usable triangles out of 775 containers scanned (CAS Loss Reserve Database, `clrd`, `IncurLoss`,
  last three diagonals held out; horizons 177 one-step, 148 two-step, 139 three-step);
- a **clear repair path already articulated in the sibling repo** — R1 exposure-anchored level,
  R3 threshold-ladder distribution, and later the depth/horizon, cross-triangle-context and
  embedding-detector arms;
- a **contribution the field does not have** — the repo's prior-art pass found no published TFM
  evaluation on real loss triangles and no measured interval coverage for a learning method in
  reserving;
- a result that is valuable whether it succeeds or fails — positive: a calibrated structural
  repair; negative: a well-characterised failure mode with a benchmark.

The paper's own open questions are mostly extensions of fine-tuning and practice. This direction
is outside the paper and deeper than it: the paper asks whether the model ranks and predicts;
this asks whether the model respects the structure actuarial decisions depend on.

## 4. Draft research spec — audited against `tabpfn-reserving`, not yet pre-registered

**Working title:** *Depth, tails and trust: structural extrapolation failure of tabular foundation
models in loss reserving*.

### Core question

Can a tabular foundation model produce a reserve estimate whose level, bias and interval coverage
remain valid as the projection deepens, and can the repairs already implied by the sibling repo's
diagnosis move the measured failure beyond its pre-registered noise floor?

### What the repo audit corrected

- The fleet has **464 paired evaluations across 257 unique triangles** (not 464 independent
  triangles; horizons are nested within triangle and up to three per triangle). The existing
  binomial SEs (≈±2.3pp) treat these units as independent; the next analysis owes a
  **triangle-level cluster bootstrap**.
- The repo already carries a stopping rule and a ranked set of remaining arms in
  `docs/experiments.md` §6 and `results/remodel/FINDINGS.md`:
  - **R1 — exposure-anchored level:** predict the correction to a Bornhuetter–Ferguson/CapeCod
    prior rather than to Chain Ladder. This is the only untested lever the stopping rule covers.
  - **R3 — threshold ladder / distributional classification:** rebuild the distribution from
    survival-curve thresholds placed where the risk margin is read.
  - **R5 / #10 — cross-triangle context:** fleet-as-context with five pre-registered leakage rules;
    the highest-ceiling arm.
  - **R6 — two-stage decomposition:** predicted level × predicted development shape (a transfer,
    weaker evidence than R1).
  - **R7 — Thinking mode:** the vendor's documented mode for grouped/time-ordered data; hosted
    and token-metered.
  - Open supporting issues: **#18** depth/horizon repair, **#23** embedding-based OOD detector,
    **#15** joint correlation structure, **#11** regime map.
- Already closed or falsified: configuration/tuning, paid vs incurred column, bounded target
  (R2), in-triangle row expansion, unconditional widening, speed. Do not re-run these.

### Hypotheses and pre-registered reads

| Arm | Hypothesis | Bar / expectation | Falsifier |
|---|---|---|---|
| **H0 — cluster-robust recount** | The 464-unit headline rates are unchanged in point estimate but their confidence intervals widen once clustered by triangle | Reproduce the recorded point estimates from primitives; report cluster-bootstrap intervals and paired differences by triangle | Point estimates change, or cluster inference changes a verdict; record as a correction, do not silently recompute |
| **H1 — R1 exposure-anchored level** | Moving the prior to premium × a-priori loss ratio × %developed stops the model overriding a stable level | Paired closer-than-CL rate rises above the recorded **38.8% ± 2.3pp** noise floor; median move off Chain Ladder falls from **141.8%**; paired null becomes **BF's own reserve**, not Chain Ladder | Paired rate stays inside the 38.8% ± 2.3pp band → level-anchoring family is dead and dropped, not re-tuned |
| **H2 — R3 threshold ladder** | A threshold ladder built from the model's own survival curve fixes the too-short upper tail before any widening | 90/95 coverage lands within **2 binomial SE (≈2.2pp at n=464)** of nominal before widening | 95% coverage stays ≤86%, or pinball/CRPS is no better than the recorded bar-bins route → ladder buys nothing and A4 is closed |
| **H3 — R5 cross-triangle context** (later) | The deviation from Chain Ladder is learnable from other triangles, not from 6–33 own rows | Pre-registered §5.4 bar plus the mandatory `abc` replication cell | Cross-triangle null scores better than self-fit → guard broken, stop and fix |

### Data and units

- 464 paired units `(triangle, anchor, horizon)` across **257 unique triangles**; 639 usable
  triangles out of 775 containers scanned; CAS Loss Reserve Database (`clrd`, `IncurLoss`), last
  three diagonals held out; horizons 177/148/139 at one/two/three steps.
- Freeze the unit list and its hash before any repaired arm runs. Cluster inference is by
  **triangle ID** (257 clusters), not by row.
- Environment pins: `tabpfn==9.0.0` (TabPFN-3.5 family), `chainladder==0.10.1`, `numpy==2.5.3`,
  `pandas==2.3.3`; record checkpoint hashes and run manifests.
- Existing headline references: `results/fleet/FINDINGS.md`, `results/fleet/COVERAGE.md`,
  `results/fleet/CALIBRATION.md`, `results/runs/20260919-three-method-coverage/FINDINGS.md`,
  `results/runs/20260918-023600_depth-bias/FINDINGS.md`,
  `results/remodel/FINDINGS.md`.

### Sequence

1. **H0 — freeze cohort and cluster-robust recount.** Reproduce the 464-unit rates from
   primitives; add triangle-level cluster bootstrap to coverage, closer-than-CL rate and depth
   slope. This is the first ticket and the gate for everything else.
2. **H1 — R1 exposure-anchored level.** Cheapest substantive arm (~0.85–1.7h CPU). Pair against
   BF's own reserve; primary point metric is the paired closer-than-CL rate. Report coverage at
   90/95 as secondary (the distribution claim remains H2's).
3. **H2 — R3 threshold ladder.** ~6h CPU for a nine-rung ladder; pair against the recorded
   bar-bins route. Primary: 90/95 coverage and pinball/CRPS.
4. **Then, conditionally:** **#18** depth/horizon repair, **#10/R5** fleet-as-context (only after
   R1–R3 are read; highest leakage risk), **#23** embedding-based detector, **#15** joint
   correlation structure for the tail, **#11** regime map.
5. **Conformal is a new registration, not an edit.** If ordered/clustered conformal is added, it
   must be pre-registered against R3's result and the cluster bootstrap, not slipped into R3.

### Leakage and validity guards

- Anchor-time assertion: every feature and context row observable as of the anchor; last three
  diagonals remain hold-out; no future actuals in training/context.
- Split by triangle, never by row; no same-triangle anchors shared across any learned arm.
- For R5, all five leakage rules (R1–R5) in `docs/experiments.md` §2 remain binding.
- Do not claim an effect inside the triangle-cluster noise floor. The repo's pre-registered bars
  stay fixed; a moved bar is a new ticket, not an edit.
- Report all arms, including failures; do not re-tune a closed route (R2, row expansion,
  configuration, paid column, widening, speed).

### Compute and licence

- Recorded fleet coverage run: **104.2 min for 464 units**; R1 ≈0.85–1.7h CPU; R3 ≈6h CPU on a
  nine-rung ladder; cluster recount minutes. No API tokens for local runs; R7/Thinking is hosted
  and token-metered.
- TabPFN-3.5 weights are non-commercial: research evidence only, not deployment. Data rights
  remain a separate submission blocker in the sibling repo (#27); do not describe outputs as a
  deployable product.

### What would change the recommendation

- **H0:** point estimates reproduce and cluster intervals do not overturn the headline rates →
  proceed with H1/H2; if they do overturn a verdict, record the correction and re-read the paper's
  reserving claims before any repair.
- **H1:** paired rate moves beyond the noise floor and median move off CL falls → level repair is
  live; if not, drop the exposure-anchored level family.
- **H2:** coverage inside 2 SE of nominal at 90/95 with better pinball/CRPS → distribution repair
  is live; if not, the bar-bins distribution remains the honest failure and #10/#18/#23 take
  priority.
- No repair moves the measured failure → negative structural-extrapolation paper; move to
  exposure extrapolation or a detector claim (#23), not to a new fine-tuning campaign.

## 5. Evidence trail and boundary

- Paper repository: [`IFoA-ADSWP/tfm_benchmarking_finetuning`](https://github.com/IFoA-ADSWP/tfm_benchmarking_finetuning),
  inspected at commit `52daa692bb0c418b0a921b61dbd1b7e534a7907d`. The manuscript lives under
  `paper/manuscript/`; the paper's gap register is `ARCHIVE.md`.
- Reserving repository: [`IFoA-ADSWP/tabpfn-reserving`](https://github.com/IFoA-ADSWP/tabpfn-reserving),
  inspected at commit `275004e1b35658cce27cd3e0766e438bbd64262c`. Key files: `docs/experiments.md`
  §5–§6, `docs/readiness.md`, `results/fleet/FINDINGS.md`, `results/fleet/COVERAGE.md`,
  `results/fleet/CALIBRATION.md`, `results/runs/20260918-023600_depth-bias/FINDINGS.md`,
  `results/runs/20260919-three-method-coverage/FINDINGS.md`, `results/remodel/FINDINGS.md`,
  `results/prior-art/FINDINGS.md`.
- The 2026-12-14 DeerFlow reserving deep-dive draft in the trial worktree
  (`briefs/context/07-reserving-small-data-deep-dive-partial.md`) wrote the executive answer,
  literature review and §3 failure-mode evidence, then hit the 3M-token ceiling before the detailed
  fair-test design. This note's spec is corrected against the actual sibling repository, not the
  partial draft's tentative wording.

## 6. What this note does not do

No run, no spend, no ticket and no new measurement. It records the paper audit, the option
landscape, the recommended flagship and an audited draft spec so the direction is not re-argued
from memory. If pursued, turn this into a pre-registered protocol with the exact frozen unit list,
triangle cluster IDs, environment pins and signed-off bars confirmed first.
