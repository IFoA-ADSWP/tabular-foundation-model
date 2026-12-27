# Own prior, continued pretraining and adaptation — what is actually available, what it costs, and whether to build it

> **Status:** discovery note, 14 December 2026. It changes no earlier verdict; it re-opens a
> question earlier passes closed on licence/compute grounds and answers it with costs.
> **Evidence labels.** External: **verified (full text)** / **verified (abstract)** /
> **verified (snippet)** / **verified (primary file)** / **vendor** / **unverified**. Local: named
> evidence file + model era. Cost and compute figures are **estimates** unless a source prints them.
> **Reading rule.** A v3 number is not evidence about v3.5; a licence is about the *weights*, not the
> repository; a TabArena Elo delta is not an insurance result.

---

## 1. Executive recommendation — what is worth building and what is not

**The open question is not "can we train a prior" — that was answered (F32, closed). The question
is whether any *licence-clean, cheap* adaptation route produces something the current programme
cannot already get from a frozen TabICLv2 plus a depth-3 GBDT.** On the evidence below the answer
is: three small things are worth building (PEFT, a distillation student, and a one-hour closure
run), and everything else is a no.

| # | Bet | Verdict | Why |
|---|---|---|---|
| 1 | **Own prior / synthetic prior from scratch** | **No** | The prior line is closed on the only axis it had (zero-inflation at 98.7% of the Bayes ceiling, F32); the residual axis is a feature-set ceiling (F30). A nano-scale prior is a known negative (F34: 0.807 vs RF 0.934). Full pretraining is 24.5 H100-days for a question already answered. |
| 2 | **Continued pretraining of a permissive checkpoint (TabICLv2) on an insurance-shaped prior** | **Not now** | The only direct external evidence (CreditICL) reports **+0.0030 mean PD ROC-AUC for TabICLv2** and **−0.0321 LGD R² for TabPFN-3** at 1,500 updates — small, mixed. Re-open only after the tail metric is repaired (F37/F38 both UNRESOLVED). |
| 3 | **PEFT / DiagScale on TabICLv2** | **Build (small)** | Cheapest strong form of adaptation, licence-clean (BSD-3), and testable at ≤1% of full-FT cost. It is also the only adaptation arm that can be run without a licence breach. Expected effect small (+0.0035 AUC anchor, v3). |
| 4 | **Distillation from TabICLv2 to a CPU student** | **Build (medium)** | The only path that yields a *shippable* artefact with a permissive teacher. Published recipe retains 96.5% of teacher AUC at 1.9 ms. Student never beats teacher — the prize is deployment, not accuracy. |
| 5 | **One GPU-hour nano-prior closure run** | **Build (cheap, expects a no-go)** | The cheapest way to replace "we assume an insurance prior fails at small scale" with a measured result. Predicts failure; the value is the closure. |

**The one-line answer.** Do not build a prior. Build the **licence-clean adaptation arm** (PEFT on
TabICLv2) and the **distillation student**; spend one GPU-hour on the nano-prior closure; treat
continued pretraining as blocked on a metric, not on compute.

**What we should not build, stated plainly.**

- **A TabPFN-3.5-derived model of any kind.** The weights are non-commercial, the grant is revocable
  and non-transferable, and it explicitly excludes training, fine-tuning or distilling other models
  for commercial use (`LICENSING.md`, verified 2026-10-02). Every derivative inherits it.
- **A zero-inflation prior.** F32: the released checkpoint extracts 0.699 against a calibrated 0.708
  Bayes ceiling (98.7%) with no training. There is nothing left to teach on that axis.
- **A from-scratch TabPFN-scale pretraining run.** 24.5 H100 GPU-days ≈ $1,200–$7,000 rented; for a
  hypothesis F32 has closed.
- **A nanoTabPFN-scale model as a deliverable.** 356k parameters, 0.807 ROC on `uslapseagent` against
  CatBoost 0.944 (F6) and RF 0.934 (F34). The size premise is dead, independent of the prior.
- **Any production plan whose student or adapter descends from a non-commercial weight set.**

---

## 2. Model, licence and adaptation landscape

Two licence facts are load-bearing and both are easy to get wrong: the **code licence is not the
weight licence**, and a **derivative inherits the restriction**. The table separates them.

| Model / checkpoint | Weights licence | Train / adapt legally? | Capacity | Params | Local / CPU | Label |
|---|---|---|---|---|---|---|
| **TabPFN-3.5** (Base/Plus/Thinking/Fast-α) | **Non-commercial** model licence; derivatives inherit | Benchmarking internal only. No fine-tune for production; grant excludes commercial fine-tuning/distillation | 1M rows; 20,000 cols | ~58.3M backbone (TabPFN-3, arXiv:2610.12005) | local `tabpfn` package; CPU slow | vendor docs, verified 2026-10-02 (`LICENSING.md`) |
| **TabPFN-3 / 2.6 / 2.5** | Non-commercial | as above | ≤1M (3.x) | — | local | vendor, verified |
| **TabPFN v2** | **Apache 2.0 + attribution**; derivative must be named starting with "TabPFN" | Fine-tune/distil permitted with attribution and naming | ~10k rows class | ~128M (local README) | local | verified 2026-10-02 |
| **TabPFN-4** | **API-only at launch**; open weights "to come" | No self-host, no fine-tune; hosted API takes `sample_weight`, `zero_inflated`, `group_col` | 10M rows; 23,000 cols; 20.48B cells; Thinking 1.1M | — | no | vendor, verified 2026-12-14 |
| **TabICLv2** | **BSD-3-Clause** (repo `LICENSE`, read in this pass) | **Yes — pretraining and fine-tuning code shipped** (`pip install tabicl[pretrain]`, `tabicl[finetune]`) | 500k rows (CPU/disk offload); 2,000 cols | 27.6M | CPU works; 25k-row context SIGKILLed on 8 GB | verified (primary file); arXiv:2602.11139 (abstract) |
| **TabICL v1** | MIT (catalogue entry; superseded) | yes | — | — | — | catalogue (local), undated |
| **Kumo Tabular** (S/M/L) | **OpenMDW-1.1, commercial use permitted** | yes | **≤60,000 rows × ≤100 cols** pretraining range | 27M / 61M / 214M; 999 quantiles | docs carry a GPU sizing guide; CPU unverified | vendor, verified 2026-12-14 |
| **LimiX-2** | **Non-commercial** | research only | — | ~400M | no | vendor |
| **TabFM** | code Apache 2.0; **weights non-commercial** | research only | — | 1.64B | JAX CPU (OOM on 8 GB, local note) | catalogue + local note |
| **TabDPT / Turbo** | **Apache 2.0** | yes | — | — | efficient, CPU-feasible | catalogue |
| **TabSwift** | **Apache 2.0** | yes | — | — | designed for CPU | catalogue / HF card |
| **TabSTAR** | Apache 2.0 | yes | small datasets, text features | — | CPU | catalogue |
| **Mitra / Mitra-v2** | research-only | research only | — | 77M (v2) | not practical | catalogue |
| **Nori-30M** | non-commercial | research only | — | 30M | CPU | catalogue |
| **SAP-RPT-0SS** | "open-source" | — | — | — | CPU | catalogue (licence terms unverified) |

**Reading the table.**

1. **Three models are both strong and licence-clean for training: TabICLv2 (BSD-3), Kumo Tabular
   (OpenMDW-1.1), and the Apache-2.0/CPU family (TabDPT, TabSwift).** Only TabICLv2 ships the
   pretraining and fine-tuning entry points that a continued-pretraining experiment needs. Kumo
   is the only frontier-class commercial licence, but its ≤60k×100 pretraining range excludes
   `freMTPL2freq` (678k rows) and `bemtl97_amount` at full size — it is a candidate only on the
   small targets.
2. **TabICLv2's licence is resolved.** The repository `LICENSE` at `main` is **BSD 3-Clause**
   (verified 2026-12-14 by direct read of the raw file, plus the repo README's "open source
   (including pre-training), with a permissive license"). This closes the contradiction recorded in
   `04-gaps-and-citations.md` — the web pass left it unverified while the local note said BSD-3;
   the primary file says BSD-3. The catalogue's "MIT" entry is stale for v2 and should be read as
   the v1 licence.
3. **The licence does not travel with a derivative.** TabPFN's non-commercial grant forbids
   "train, fine-tune, or distill other models for commercial use"; TabPFN-2's Apache grant adds a
   naming condition on derivatives. So "distil TabPFN into XGBoost" is a research artefact, not a
   shipping path. The commercially clean student is a TabICLv2 (or Kumo) student.
4. **CPU feasibility is the binding local constraint, not licence.** TabICLv2 took 14.4 minutes to
   predict 32,643 rows from a 1,000-row context and was SIGKILLed at ≥25,000-row contexts
   (`00-final-synthesis.md` §2, #687). A full-fold TFM comparison on the large targets is a GPU job
   on this hardware regardless of licence.

---

## 3. Training our own prior / synthetic prior — what it takes, and why not

### 3.1 What a TabPFN-like prior actually is

The prior is **source code, not stored data**. TabICL's `PriorDataset` synthesises an infinite
stream of tables on demand: a causal structure (`MLPSCM`, `TreeSCM`, `GraphSCM`), an output node
plus Gaussian noise, hyperparameters sampled by `HpSamplerList`; regression targets pass through
`Reg2Cls` when cast as classification (`PRIOR_RETRAINING.md`, verified from the `tabicl` source).
The consequence is measured: **0 of 200** sampled regression prior tables contain an exact zero,
against 89–95% in real severity/frequency (F14). That gap was the prior's only live argument, and
F32 closed it: the released checkpoint extracts the feature-linked zero signal at **0.699 against
a calibrated 0.708 Bayes ceiling (98.7%)** with no training, beating GBDT (0.650), with a
random-mask null at chance (0.496).

Three published recipes, three scales — this is the arithmetic that decides whether "own prior" is
a project or a hobby:

| Recipe | Compute | Output | Source |
|---|---|---|---|
| **TabPFN v2** | ~2,688 GPU-hours (Nature 637:319–326) | the 128M-parameter v2 prior | local README, citing Nature; unverified here |
| **TabICLv2** | **24.5 H100 GPU-days** = 588 H100-hours: stage 1 ≈ 20, stage 2 ≈ 2.5, stage 3 ≈ 2 | 27.6M-param v2 checkpoint; synthetic data engine + Muon optimizer | arXiv:2602.11139, verified (abstract/snippet) |
| **TabICL v1** | ~60 A100-days | v1 checkpoint | arXiv:2502.05564 era, vendor |
| **nanoTabPFN** | **~60 s on 1× RTX 2080 Ti**, 2,500 steps, batch 32; 356k params; 160,000× faster than v2 | an educational model, not a competitive one | arXiv:2511.03634, verified (abstract); local README |
| **nano speedrun** | 74 min / 80,576 datasets on an L40S; best 0.92 min / 3,648 datasets | a 0.82 mean ROC-AUC toy | arXiv:2606.03681, local README; unverified here |

**Cost arithmetic (estimates, 2026 H100 rental).** At the $2.60–$6.98/GPU-hour on-demand band and a
$3.25 September-2026 median (search snippets, 2026-12; treat as *vendor/press*, not a quote), 24.5
H100-days lands at **$1,530–$4,100** (median ≈ $1,910), before data-engineering time, evaluation, or
the second seed every respectable result needs (×2). A from-scratch TabPFN-v2-scale run (2,688
GPU-h) is **$7,000–$18,800** on the same band. These are **estimates**, not quotes: the pricing
sources are third-party aggregators. The point is the order of magnitude: **the compute is
affordable; the question is whether there is a question left to buy.**

### 3.2 Could a small insurance-specific prior be trained in budget?

The realistic budget is the 8 GB M1 or one rented GPU. Two paths:

**(a) nanoTabPFN path (Apache-2.0 code, prior dump from TabICL).** Trainable on CPU/1 GPU in
minutes. But the model is **not competitive**: 0.807 ROC on `uslapseagent` against CatBoost 0.944
and TabPFN 0.947 (F6), and it also loses to RF 0.934, kNN 0.909, a decision tree 0.821 (F34), with
the low-data hypothesis dead — flat 0.74 from 50 to 1,500 rows while the tree climbs to 0.92 (F7).
A prior that is only as good as a decision tree is not a foundation model; it is a hobby model.

**(b) TabICLv2 fine-tune path (BSD-3, `tabicl[finetune]`).** `tabicl` ships a `_finetune/`
classifier and regressor and a pretraining loader. This is **continued training of a released
checkpoint** (1,500 updates, not 24.5 H100-days), and the only variant with a permissive base. It
is not a from-scratch prior; it is adaptation, covered in §4.

**What would an insurance prior plausibly improve?** The candidate axes were enumerated and
measured in `nano-tabpfn-speedrun`: exposure/offset handling, zero-inflation, severity tails,
reserving, calibration, small-data transfer. Against those:

- **Zero-inflation** — closed (F32, 98.7% of the ceiling with no training).
- **Conditional magnitude / severity tail** — a feature-set ceiling (F30: ~5% of conditional
  variance explainable, best R² +0.047 across three families and every splitter); no prior reaches
  a feature-set bound.
- **Exposure/offset** — a *formulation* lever, not a prior lever; TabPFN-4 now exposes
  `sample_weight` / `zero_inflated` through the API (vendor) and GLM contrast work is on the
  critical path (`00-final-synthesis.md` §1).
- **Calibration** — no published TFM prior result; the vendor sells held-out NLL/CRPS calibration
  (*vendor*), an admission the default is not calibrated.
- **Small-data transfer** — power-limited: at 1,000 rows the MDE exceeds the 2% floor, cells are
  Inconclusive by construction (`00-final-synthesis.md` §1).

So the honest answer to "what would a small insurance prior improve" is: **nothing that is not
already closed or feature-bound**, unless a new axis is named. What is realistically new here would
be a *measurement*, not a model — e.g. a second uncapped severity table (F24 found Allstate), or a
reserving triangle evaluation where none exists. Scaling a prior to prove a scaling law is not new.

### 3.3 The one cheap thing worth doing: a closure run

The cheapest way to move from "assumed" to "measured" is one nanoTabPFN run with the F19/F20
insurance-shaped generator attached — feature-linked zeros calibrated to zero-AUC ≈ 0.68, not a
random mask (a random mask is uninformative, AUC 0.494 vs null 0.491, F20). Cost: **minutes on a
rented GPU or ~CPU-hours**, one seed, convergence-gated (F5 — the 25-step ablation was
inconclusive because neither arm converged). **Prediction: no-go** — the model is prior-capped at
binary ≤5-feature targets and 150 rows (F34), so it cannot express a 19-column, 53k-row severity
target. Its value is the closure, not the result. Do not spend more than a day on it.

---

## 4. Continued pretraining, adaptation and PEFT — the evidence, and what is actually new

### 4.1 What "continued pretraining" means for a TFM, and the only direct evidence

A tabular foundation model is fitted on a *prior over tasks*, not a corpus. "Continued
pretraining" therefore means further synthetic-task training from a released checkpoint — new
tasks from a domain generator, the same architecture and objective. The only direct published
dataset found is **CreditICL** (KU Leuven; repo `andreasgoethals/CreditICL`, README read
2026-12-14): training on synthetic credit-risk tables and measuring retention on
out-of-domain tasks.

Its numbers (**verified: README**) are sobering:

| Arm | PD ROC-AUC | LGD R² |
|---|---|---|
| TabICLv2, 100% credit tasks vs 0% continuation, 1,500 updates | **+0.0030** | **−0.0010** |
| TabPFN-3, same | **−0.0007** | **−0.0321** |

That is: replacing the generic prior entirely with a domain generator changed mean PD AUC by three
thousandths, and *hurt* LGD R² for TabPFN-3 by three hundredths. The variation was across datasets,
rates and checkpoints. This is the strongest available evidence that **domain continued pretraining
of a TFM is a small, mixed lever** — not that it is impossible, but that its effect on the mean is
of the same order as the fine-tuning lever already measured (+0.0035 AUC, v3, one anchor).

**Fine-tuning (the neighbouring lever) is measured small too.** Phase 2 classifier: `uslapseagent`
+0.0035 [+0.0027, +0.0043], log loss −0.0058; the other two classifiers equivalence; `coil2000`
stopped at an MDE above the floor (`00-final-synthesis.md` §2, v3_default). Frequency pooled
+6.85% (Go, 2% floor); French severity −0.92% (No-go); Spanish severity +1.64% (Inconclusive) —
**no task-level severity claim**. Fine-tuning moves the mean, not the distribution: pinball unchanged
on two targets, worse on two, and the count quantile head emits negative counts. Full fine-tuning is
reported to beat LoRA/embedding tuning for TabPFNv2 (`On Finetuning Tabular Foundation Models`,
arXiv:2506.08982, verified (abstract)); the same paper finds the mechanism is retrieval-sharpening
— the query–key dot products of test rows and in-context rows more accurately reflect target
similarity — and that on datasets with gradual temporal shifts and rich features the model is less
stable and prior methods remain better.

### 4.2 Catastrophic forgetting, calibration and OOD — what is known

- **Forgetting** is documented for LLM continued pretraining, not for TFMs; there is no tabular
  measurement found. The TFM mechanism (in-context retrieval, not weight-encoded facts) makes
  weight-level forgetting less mechanically likely but says nothing about test-time behaviour on
  out-of-domain tables — which CreditICL measured as the *out-of-domain* leg. Its retention test is
  the closest thing to an OOD result: small changes.
- **Calibration and OOD** are untested for adapted TFMs on insurance data; the governance note
  records no published stability/acceptance study
  (`explainability_governance_empirical_research.md` §2, §4.2). That is a gap, not a negative result.
- **The p99 metric is itself under repair.** F37 (magnitude) and F38 (indicator alignment) both
  returned CIs containing zero under an exact reproduction of F31's protocol — the tail ratio's
  trustworthiness is *UNRESOLVED*, and the metric's world is "consistent with tracking marginal
  shape and scale". Any adaptation experiment scored on p99 should be read with that caveat until
  the metric question closes.

### 4.3 PEFT: the cheapest adaptation that is licence-clean

The 2026 systematic study (`Test-Time Compute for Tabular Foundation Models`, arXiv:2610.12005,
verified (full text)) gives the cost/benefit directly:

| Method | Trainable fraction | Gain on TabArena | GPU-hours | Needs gradients? |
|---|---|---|---|---|
| **DiagScale** (per-head, per-dimension diagonal on attention logits) | **12,672 params / 0.022%** (TabPFN-3) | **+26 Elo** (+25 full FT) | **6.6** (7.7 full FT) | yes (weights) |
| **Full fine-tuning** | 100% | +25 Elo | 7.7 | yes |
| Aggregation (96 configs, greedy reducer) | — | −2.44% error | 247.5 | no (predictions only) |
| Uniform averaging | — | **+3.68%** (worse) | — | no |

DiagScale is the cheapest strong form of adaptation and nearly matches full FT. It needs **gradient
access to the weights** — so it is available on TabICLv2 (BSD-3, open `tabicl[finetune]`) and
infeasible on TabPFN-3.5/4 through the hosted API (no gradient endpoints). PEFT variants reported
elsewhere: "PEFT SFT combines LoRA adapters with supervised fine-tuning, achieving comparable
performance to full fine-tuning while reducing memory 60–80%" (TabTune library, snippet —
**unverified**); KnowsTFM uses low-rank adaptation with KG-derived attention priors for small TFMs
(arXiv abstract, June 2026, **verified (abstract)**). Memory savings are the point — on 8 GB the
0.022% parameter arm is the only fine-tuning scale that fits.

### 4.4 Test-time adaptation / retrieval / memory

These are the axes that do not touch weights and are therefore licence-neutral:

- **Aggregation across contexts** — averaging predictions from k disjoint row-subsets is not
  covered by the "ensembling closed" finding (that was `n_estimators` capped at 8). But uniform
  averaging of the same 96 configs *increased* error by 3.68%; only a selective, out-of-fold greedy
  reducer helped (−2.44%) (arXiv:2610.12005). Design with a reducer or don't do it.
- **Retrieval** — attention-guided retrieval is the paper's method but needs attention access (not
  available); a kNN retrieval in feature space is a **proxy**, must be fold-local (leakage
  assertion), and must be compared to a *random same-size context*, not the full context.
- **Context expansion** — synthetic rows/CutMix had "no consistent gain" outside the distillation
  recipe. Deprioritise as a standalone lever.

**What is genuinely new here versus another generic fine-tuning arm?** Two candidates: (i) a
**licence-clean insurance adaptation** on TabICLv2, where no published insurance result exists;
(ii) **PEFT/DiagScale on a TFM at insurance scale**, which would be the first such report. A
plain fine-tuning arm repeats a measured +0.0035 effect. A plain continued-pretraining arm repeats
CreditICL. Neither is worth a GPUs' worth of spend without a sharper question.

---

## 5. Minimal experiments, falsifiers and go/no-go

All four follow the programme's fair-test shape: paired per-fold per-seed relative improvement,
paired t over five folds; Go = CI excludes zero and point ≥ floor, No-go = CI upper bound below the
floor, Inconclusive otherwise. Floors are the target's pre-registered 2% unless named.

### X1 — Licence-clean PEFT (DiagScale) on TabICLv2, lapse target

- **Hypothesis (falsifiable).** A 0.02%-parameter DiagScale adapter on TabICLv2 improves ROC AUC
  on `uslapseagent` over the frozen checkpoint by ≥ the 2% floor, with a paired CI excluding zero.
- **Data:** `uslapseagent` (29,317 rows, 4 cols, 35.9% prevalence) — the one classifier cell with a
  measured +0.0035 fine-tuning anchor; hold `spanish_motor_lapse` as the replication.
- **Model:** `TabICLClassifier` v2.2.0 checkpoint, BSD-3; DiagScale per arXiv:2610.12005 (freeze
  weights, learn per-head zero-initialised diagonal multipliers on Q–K logits); 1,500 updates;
  seeds ×2; 5 folds.
- **Baselines (all on identical folds):** frozen TabICLv2; tuned depth-3 GBDT; the measured
  +0.0035 full-FT anchor (v3, not v3.5 — read as a reference, not a comparator).
- **Metric:** ROC AUC primary; log loss secondary; paired Δ and CI per fold.
- **Cost:** CPU/GPU hours, not days — 12,672–27,600 trainable params is a 8 GB-feasible arm;
  estimate ≤ 1 GPU-hour per seed on a rented H100, or CPU-many-hours.
- **Licence gate:** TabICLv2 BSD-3 — pass. No TabPFN weights anywhere in the arm.
- **Expected novelty:** first insurance-domain PEFT report on a TFM; a null is still publishable.
- **Strongest claim if Go:** "A 0.02%-parameter adapter matches a full fine-tune on an insurance
  lapse target with a permissive licence — adaptation is affordable at 8 GB."
- **Falsifier / no-go:** paired CI contains zero, or point < 2% floor → PEFT is not a lever;
  fall back to X2/X3 and **stop**.

### X2 — Distillation of TabICLv2 into a CPU XGBoost student (shipping path)

- **Hypothesis.** A student trained on full-context teacher targets (Recipe B, arXiv:2610.01435,
  verified (full text)) retains ≥95% of the teacher's verdict metric on the same folds and beats a
  *tuned* GBDT fitted on true labels.
- **Data:** `uslapseagent` (classifier) and one regression target with a resolvable MDE; policy-
  grouped folds. CutMix synthetic queries at 2:1 (the paper's operating point).
- **Model:** teacher TabICLv2 (BSD-3); student XGBoost at library defaults, no HPO. Latency measured
  per 1k rows (paper: 1.9 ms CPU, 79× teacher).
- **Baselines:** teacher on same folds; tuned GBDT on true labels; the paper's teacher-only vs
  OOF+label contrast (full-context beat OOF+label by 22.8–43.0 Elo across all four pairs).
- **Metric:** verdict metric retention ≥95% with CI excluding a loss > floor; student vs tuned GBDT.
- **Cost:** CPU + one-time teacher calls; estimate single-digit dollars per target at existing
  capture costs ($0.19–$0.33/run, `04-gaps-and-citations.md` §2.1).
- **Licence gate:** TabICLv2 BSD-3 — pass. Kumo is the alternate teacher inside ≤60k×100.
- **Expected novelty:** the only shippable route; an insurance distillation fidelity table does not
  exist.
- **Strongest claim if Go:** "A CPU student matches a BSD-3 teacher on an insurance lapse target —
  the non-commercial licence is no longer a deployment blocker."
- **Falsifier / no-go:** fidelity gap > floor, or student loses to tuned GBDT → report the fidelity
  number as the finding and do not ship.

### X3 — Continued pretraining on an insurance-shaped prior (scoped, expect a no)

- **Hypothesis.** Continuing TabICLv2 on a synthetic insurance prior (feature-linked zero-inflation
  calibrated to zero-AUC ≈ 0.68 + heavy-tail positive part) raises the p99 tail ratio on
  `spanish_motor_severity` above the 0.2483 ± 0.0114 paired bar without regressing lapse.
- **Data:** F19/F20 generator (built and validated) attached to the TabICLv2 fine-tune path;
  `spanish_motor_severity` (53,502 rows, 19 cols, 88.9% zeros); 1,500 updates; seeds ≥2.
- **Model:** TabICLv2 checkpoint, `tabicl[finetune]` regressor path.
- **Baselines:** frozen TabICLv2; depth-3 GBDT; the paired bar from F23 (0.2483 ± 0.0114).
- **Metric:** **tail ratio first** (p99 predicted / true), R² secondary; paired CI over ≥8 trials.
- **Cost:** 1,500 updates on a 27.6M-param TFM — order 1 GPU-hour per seed (estimate); well below
  the 24.5 H100-days of from-scratch.
- **Licence gate:** TabICLv2 BSD-3 — pass.
- **Expected novelty:** low — CreditICL already reports +0.0030 AUC / −0.0321 R²; this would test
  the tail axis, which no one has.
- **Strongest claim if Go:** "Insurance-shaped continued pretraining lifts a TFM's severity tail
  above the GBDT bar — the first tail result for a domain prior."
- **Falsifier / no-go:** tail ratio CI does not exclude 0.2483, or lapse regresses → close the
  prior line for good (it is already closed by F32; this is the belt-and-braces measurement).
- **Caveat carried:** the p99 metric is UNRESOLVED (F37/F38); a positive result here would be worth
  less than it looks until the metric question closes.

### X4 — One-hour nanoTabPFN closure run with the insurance-shaped generator

- **Hypothesis.** A nanoTabPFN (356k params) trained on the F19/F20 generator clears the 0.807
  ROC of F6 on `uslapseagent` by a meaningful margin.
- **Data:** `uslapseagent` (4 cols, binary target from other tables), prior = feature-linked
  zero-inflated generator, 2,500 steps, batch 32 (the published config).
- **Baseline:** F6 (0.807), and the paper's own baselines RF 0.934 / kNN 0.909 / DT 0.821 (F34);
  CatBoost 0.944.
- **Metric:** ROC AUC; convergence gate (F5) before interpreting.
- **Cost:** ~60 s on 1× RTX 2080 Ti (arXiv:2511.03634) — **under a dollar**.
- **Licence gate:** Apache-2.0 code, TabICL-derived prior (synthetic only) — pass.
- **Expected novelty:** none if it fails (predictable from F34); the value is replacing an
  assumption with a measurement.
- **Strongest claim if Go:** would be surprising and worth a second seed.
- **Falsifier / no-go:** ≤0.82 → close the small-prior line; do not escalate size.

| Test | Primary metric | Go | No-go | Cost (est.) |
|---|---|---|---|---|
| X1 PEFT | paired ROC AUC vs frozen | CI excludes 0, ≥2% | CI upper < floor | ≤1 GPU-h/seed |
| X2 distill | fidelity ≥95% + beats tuned GBDT | both | either fails | CPU + teacher calls |
| X3 continued pretraining | tail ratio vs 0.2483 | CI excludes bar, lapse flat | CI does not, or lapse regresses | ~1 GPU-h/seed |
| X4 nano closure | ROC AUC vs 0.807 | >0.90, 2 seeds | ≤0.82 | ~60 s |

---

## 6. Source list and direct no-go list

### 6.1 Sources (all identifiers resolved in this pass; none invented)

| Claim | Identifier | Label |
|---|---|---|
| TabICLv2: pretraining stage compute 20 + 2.5 + 2 = 24.5 H100 GPU-days; synthetic data engine; Muon; 27.6M params | [arXiv:2602.11139](https://arxiv.org/abs/2602.11139) (ICML 2026) | verified (abstract) |
| TabICLv2 licence = BSD-3-Clause; pretraining + fine-tuning code shipped; 500k rows; 2,000 features | [soda-inria/tabicl LICENSE](https://raw.githubusercontent.com/soda-inria/tabicl/main/LICENSE); [README](https://raw.githubusercontent.com/soda-inria/tabicl/main/README.md) | **verified (primary file)** |
| On Finetuning Tabular Foundation Models: full FT > LoRA/embedding; retrieval-sharpening mechanism; less stable under temporal drift; up to 50k rows | [arXiv:2506.08982](https://arxiv.org/abs/2506.08982) | verified (abstract) |
| DiagScale: 12,672 params (0.022%), +26 Elo vs +25 full FT, 6.6 vs 7.7 GPU-h; uniform averaging +3.68% error | [arXiv:2610.12005](https://arxiv.org/abs/2610.12005) | verified (full text) |
| Distillation recipe: full-context teacher targets, CutMix 2:1, beats OOF+label by 22.8–43.0 Elo; student ≤ teacher | [arXiv:2610.01435](https://arxiv.org/abs/2610.01435) | verified (full text) |
| Pocket Foundation Models: 1.9 ms CPU, 96.5% AUC, 51% of 153 datasets | [arXiv:2605.18654](https://arxiv.org/abs/2605.18654) | verified (abstract) |
| nanoTabPFN: 356k-param, ~60 s on 1× RTX 2080 Ti, 2,500 steps, 160,000× faster | [arXiv:2511.03634](https://arxiv.org/abs/2511.03634) | verified (abstract) |
| nanoTabPFN released checkpoint baseline / F6-F7 results | nano repo README, CONCLUSIONS | local |
| Kumo Tabular: OpenMDW-1.1, 27M/61M/214M, ≤60k×100 pretraining range | [NVIDIA docs](https://docs.nvidia.com/sdgm/structured-data-models/models/kumo-tabular); [HF](https://huggingface.co/nvidia/Kumo-Tabular) | vendor, verified |
| TabPFN-4 API: 10M rows, 23,000 cols; `sample_weight`/`zero_inflated`/`group_col`; API-only at launch | [docs.priorlabs.ai/models](https://docs.priorlabs.ai/models); [changelog](https://docs.priorlabs.ai/changelog/tabpfn-4) | vendor, verified |
| TabPFN non-commercial grant excludes commercial fine-tune/distillation; v2 Apache + attribution + naming | `LICENSING.md` | verified 2026-10-02 |
| CreditICL: +0.0030 PD AUC (TabICLv2), −0.0007 (TabPFN-3); −0.0321 LGD R² (TabPFN-3); 1,500 updates | [andreasgoethals/CreditICL README](https://raw.githubusercontent.com/andreasgoethals/CreditICL/main/README.md) | **verified (primary file)** |
| H100 rental $2.60–$6.98/h; $3.25 median Sep 2026 | third-party aggregators (snippet) | vendor/press, **estimate** |
| Towards foundation models for insurance risk modelling (review; foundation models for insurance) | [arXiv:2609.14576](https://arxiv.org/abs/2609.14576) | verified (abstract) |
| TabTune PEFT-LoRA comparable to full FT, 60–80% memory | search snippet | **unverified** |
| KnowsTFM low-rank + KG attention priors for small TFMs | arXiv abstract (Jun 2026) | verified (abstract) |
| TabICLv2 cpu: 14.4 min for 32,643 rows from 1,000-row context; ≥25k context SIGKILLed | `00-final-synthesis.md` §2 (#687) | local |
| F32 zero-inflation at 98.7% of Bayes ceiling; F30 ~5% explainable; F34 nano loses to RF/kNN/DT; F19/F20 generator | `CONCLUSIONS.md`, `ROADMAP.md` | local (model era TabICL v2 / nanoTabPFN) |

**What this pass did not verify.** The H100 price band is from aggregators, not a provider quote.
TabTune's PEFT numbers are snippet-only. "Mitra 77M matches 1.6B" and LimiX-2 Elo are vendor
tables. Kumo CPU speed is unmeasured. No insurance-domain continued-pretraining result was found —
CreditICL is credit, not insurance, and is the only direct synthetic-prior experiment found.

### 6.2 Direct no-go list

1. **TabPFN-3.5/4-derived training of any kind for a shippable artefact** — non-commercial,
   derivatives inherit, distillation for commercial use excluded; 3.5 is the default on first use.
2. **A zero-inflation prior** — F32: 98.7% of the Bayes ceiling already extracted, no training.
3. **From-scratch TabPFN-scale pretraining** — 24.5 H100-days for a closed hypothesis.
4. **nanoTabPFN as a deliverable** — 0.807 vs CatBoost 0.944 / RF 0.934; size premise dead (F6/F7/F34).
5. **Plain fine-tuning on TabPFN-3.5** — path cannot express 3.5; lever already measured small
   (+0.0035 AUC); PEFT report says full FT is the only competitive form and it needs weights.
6. **Continued pretraining as a headline claim** — CreditICL's +0.0030 AUC is the only direct
   evidence; no insurance result exists; the tail metric is UNRESOLVED (F37/F38).
7. **Kumo on the large targets** — ≤60k×100 pretraining range excludes `freMTPL2freq` (678k) and
   `bemtl97_amount` at full size; only a small-target probe.
8. **LimiX-2, Mitra, TabSTAR, Nori** — non-commercial / not practical / wrong shape / non-commercial.
9. **Context expansion (synthetic rows, CutMix) as a standalone lever** — no consistent gain;
   keep CutMix only inside the distillation recipe.
10. **TabICLv2 at full row counts on the 8 GB box** — 14.4 min for 32k rows; 25k-context SIGKILL is
    measured. GPU is the gate.
