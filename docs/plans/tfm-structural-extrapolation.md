# Plan — structural extrapolation of tabular foundation models in loss reserving

**Status:** Proposed — note written 2026-12-14; it authorises no run, spend or ticket.
**Origin:** the research brief and the paper audit of
[`IFoA-ADSWP/tfm_benchmarking_finetuning`](https://github.com/IFoA-ADSWP/tfm_benchmarking_finetuning),
inspected at commit `52daa692bb0c418b0a921b61dbd1b7e534a7907d` (2026-12-08). The question was how
to move beyond a benchmark-and-fine-tuning paper into a next contribution with a distinct claim,
rather than another model sweep.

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
| **Reserving structural extrapolation** — depth bias, tail coverage, ordered conformal, depth-aware repair | Not in the paper; sibling `tabpfn-reserving` repo has 464 real triangles and a measured failure | High | High | Medium | **Flagship** |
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

**Flagship: structural extrapolation of TFMs in loss reserving, with coverage repair.**

It is the only option that combines:

- a **measured, mechanistic failure** — TabPFN-3.5 was closer than Chain Ladder on only 38.8% of
  464 paired real-triangle units; 90/95% interval coverage was 78.0%/84.7%; 13.8% of outcomes sat
  above the 95% bound against 1.5% below; per-step bias was +3.2% (se 0.36%) where the model
  extrapolates;
- **real actuarial data** — 464 paired units from 639 usable real triangles drawn from 775
  containers (CAS Loss Reserve Database, `clrd`, `IncurLoss`, last three diagonals held out);
- a **clear repair path** — depth-aware training/features, conditional calibration, ordered
  conformal intervals, cross-triangle context;
- a **contribution the field does not have** — our search found no published TFM evaluation on
  real loss triangles and no measured interval coverage for a learning method in reserving;
- a result that is valuable whether it succeeds or fails — positive: a calibrated structural
  repair; negative: a well-characterised failure mode with a benchmark.

The paper's own open questions are mostly extensions of fine-tuning and practice. This direction
is outside the paper and deeper than it: the paper asks whether the model ranks and predicts;
this asks whether the model respects the structure actuarial decisions depend on.

## 4. Draft research spec — to be reviewed, not yet pre-registered

**Working title:** *Depth, tails and trust: structural extrapolation failure of tabular foundation
models in loss reserving*.

### Core question

Can a tabular foundation model produce a reserve estimate whose bias and interval coverage remain
valid as the recursion deepens, and can a structure-aware intervention repair the measured failure?

### Hypotheses

- **H1 — depth mechanism:** exposing the model to deep steps — training across anchors and/or a
  horizon feature — reduces the measured per-step bias and improves coverage.
- **H2 — uncertainty mechanism:** ordered/clustered conformal calibration restores finite-sample
  coverage where exchangeable conformal assumptions fail.
- **H3 — point performance:** if the distribution is genuinely repaired, the closer-than-Chain-Ladder
  rate rises above 50% with a cluster-robust CI excluding 50%.
- **H0 / negative:** if neither depth-aware nor ordered-conformal repairs coverage and depth slope,
  the TFM is a diagnostic ranker, not a reserve model — a publishable negative result.

### Data and units

- 464 paired units `(triangle, anchor, horizon)` from 639 usable real triangles drawn from 775
  containers; CAS Loss Reserve Database (`clrd`, `IncurLoss`), last three diagonals held out.
- Pin the environment and model era: TabPFN-3.5 family, `tabpfn` 9.0.0 / `chainladder` 0.10.1;
  record exact checkpoint and hashes.
- Freeze the unit list and container/cluster IDs **before** the repaired arms run.
- Inference must use a **container-level cluster bootstrap** — the existing ±2.3pp binomial SE
  treats up to three anchors per triangle and ~257 containers as independent. The partial draft
  explicitly says this is a correction the next analysis owes the existing headline numbers.

### Arms and experiments

1. **Baseline reproduction:** current self-conditioned TabPFN-3.5, Chain Ladder, Mack and ODP
   bootstrap on the frozen units.
2. **Depth-aware arm:** a model/horizon intervention that exposes deep steps across anchors or
   conditions on horizon; not a generic hyperparameter sweep.
3. **Conditional calibration arm:** calibrate on emitted horizon, triangle size, disagreement with
   Chain Ladder and interval width; include a feature-permutation control.
4. **Ordered / clustered conformal arm:** EnbPI-style sequential residuals or a multi-step/copula
   variant; plain split conformal is not sufficient because exchangeability is violated.
5. **Cross-triangle context:** only after leakage guardrails; later-stage exploratory arm.

### Primary endpoints

- **Coverage:** 90% and 95% interval coverage, plus upper-tail miss rate (nominal 2.5% above the
  95% bound).
- **Depth bias:** slope of bias against depth; target is at least a halving of the measured +3.2%
  per-step slope.
- **Interval score** at 90/95 and pinball/log score where available.
- **Point accuracy secondary:** closer-than-Chain-Ladder rate, median absolute error, median move
  off Chain Ladder.

### Decision rule

Adopt a repair as successful when:

- 90/95 coverage lands within **2 SE of nominal** under the container-level cluster bootstrap;
  **and**
- the depth slope is **at least halved**; **or**
- for point performance, the closer-than-CL rate is **above 50%** with the cluster-robust CI
  excluding 50%.

If coverage improves only under conformal while the depth slope is unchanged, report it as a
**calibration patch, not a structural repair**.

Power warning: the available 464 units can resolve roughly **4–6pp on coverage** and **~2.3pp on
paired rate**. Do not claim smaller effects; pre-register that boundary.

### Leakage and validity guards

- Split by container/triangle, never by row; no same-triangle anchors shared between train and
  evaluation.
- No future actuals or hindsight diagonals in training/context; last three diagonals remain
  hold-out.
- Pre-register primary endpoint and decision rule; no post-hoc threshold tuning.
- Report all arms, including failures; treat the 464 units as clustered, not independent.

### Compute and licence

- At the measured ~13.4 s/unit, one 464-unit pass is roughly **1.7 CPU-hours**; multiple arms
  multiply that. The 8 GB M1 can run the baseline and conformal analyses; training across anchors
  may require a short GPU/hosted run.
- TabPFN-3.5 weights are non-commercial: this is **research evidence**, not a deployable product.
  Any production follow-on needs a permissive model or agreement.
- No new data purchase is required; the main dependency is confirming the sibling reserving
  repo's unit list and container metadata are accessible and reproducible.

### What would change the recommendation

- A repair that restores coverage and halves the depth slope → pursue a full structural-reliability
  benchmark and method paper.
- A repair that fixes coverage but not depth → calibration paper; depth failure remains the
  headline.
- No repair → negative paper on structural extrapolation; move to exposure extrapolation as the
  next testbed.
- A new permissive frontier model with native uncertainty controls → rerun the same frozen
  protocol across families.

## 5. Evidence trail and boundary

- Paper repository: [`IFoA-ADSWP/tfm_benchmarking_finetuning`](https://github.com/IFoA-ADSWP/tfm_benchmarking_finetuning),
  inspected at commit `52daa692bb0c418b0a921b61dbd1b7e534a7907d`. The manuscript lives under
  `paper/manuscript/`; the paper's gap register is `ARCHIVE.md`.
- Reserving measurements: sibling `tabpfn-reserving` repo, `results/fleet/FINDINGS.md`,
  `results/fleet/COVERAGE.md`, `results/runs/20260918-023600_depth-bias/FINDINGS.md`,
  `results/runs/20260919-three-method-coverage/FINDINGS.md`, `results/runs/20260919-pricing/pricing.md`.
- The 2026-12-14 DeerFlow reserving deep-dive draft in the trial worktree
  (`briefs/context/07-reserving-small-data-deep-dive-partial.md`) wrote the executive answer,
  literature review and §3 failure-mode evidence, then hit the 3M-token ceiling before the detailed
  fair-test design (§4). This note's spec is a draft derived from the written portion and the
  measured results; it must be checked against the sibling repo before pre-registration.

## 6. What this note does not do

No run, no spend, no ticket and no new measurement. It records the paper audit, the option
landscape, the recommended flagship and a draft spec so the direction is not re-argued from
memory. If pursued, turn this into a pre-registered protocol with the exact unit list, container
metadata and environment pins confirmed first.
