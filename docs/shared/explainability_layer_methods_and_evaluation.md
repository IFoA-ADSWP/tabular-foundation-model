# Explainability layer for insurance tabular foundation models — methods, evaluation, reference design

> **Status:** proposed — methods and evaluation research report, 14 December 2026; reviewed and amended 2026-12-27 (#783).
> Builds directly on `explainability_governance_empirical_research.md` (candidate studies S1–S4; PR #782)
> and its prior-synthesis source list; it does not redo the literature survey. **No new measurement is
> reported.** Every local number names its evidence file and model era. Every external claim carries an
> identifier and one label: **verified (abstract)** — the abstract page was fetched this session and the
> claim read there; **vendor** — first-party claim, not independently replicated; **repo** — a file in a
> mounted repository; **unverified** — lead only, no identifier resolved.
>
> **Scope of the web pass this session:** 11 primary papers/abstracts and one vendor documentation page.
> No regulatory source was re-fetched; the regulatory map in the discovery note stands unchanged.

---

## 1. Executive answer — what to test, and what to build, in what order

**The layer is an evaluation harness with a reporting shell, not a plotting library.** The binding
constraint is not that explanations can be computed — shapiq, permutation importance, PDP/ICE and
context ablation all run today on a hosted or local TabPFN [R8, R9] — it is that no local document
defines what a *good* explanation is for an in-context model, and the one measurement that exists
(permutation importance on held-out rows, top-ten Jaccard 0.54 against a GLM) was taken on a
different explanation object than the one the in-context literature advertises [L1, L2].

**The object is the snapshot.** A TFM has no coefficient vector. Its deployed mechanism is a
*context* — the training rows supplied at inference — and its prediction for a query is a function of
`(model_version, context, query)`. An attribution computed on one context is therefore a statement
about **that context**, not about "the model". The layer must carry `context_hash` in every
explanation record and must define three distinct scopes (local-to-query, snapshot-level, and
model-level as the limit over contexts drawn from the deployment distribution). Conflating them is
the failure that makes an explanation unreproducible in a model-risk review.

**Which LLM ideas genuinely transfer — and which do not:**

| Transfer verdict | Methods | Why |
|---|---|---|
| **Direct transfer (same object)** | Context-subset ablation / context attribution [R1]; comprehensiveness and sufficiency as *evaluation* metrics [R2]; faithfulness-vs-plausibility as a design rule [R3] | In a TFM the context is a set of rows; removing a row or a feature block is an edit to the context, exactly the operation context attribution performs. No refit is needed. |
| **Transfer with modification** | Leave-one-out at the feature-block level; counterfactual search [R5]; deletion/insertion curves [R2]; stability-under-resampling | Feature-level edits must respect the schema, blocks and admissible ranges; the "token" unit has no analogue. |
| **Does not transfer** | Token/positional attribution; attention-weight saliency [R4]; SAE/mechanistic probes; gradient saliency [R7] | There are no tokens in a tabular row, and attention over rows/features is a mechanism, not a rationale. With the *hosted* client there are no gradients or attention at all; with open weights the object still does not match the deployed in-context mechanism. |
| **Evaluation practice only, not method** | Disagreement between explainers as a warning [R10]; sanity checks against a random baseline [R6]; remove-and-retrain fidelity [R11] | Useful as controls; each must be rebuilt for a tabular in-context model. |

**What to test first, in order:**

1. **A synthetic ground-truth harness** (Study A). An insurance-like SCM with known signed effects,
   a collinear premium block, and a null feature. Without it, every "fidelity" number is a
   self-consistency check of the explainer against the model it explains, which is circular.
2. **The transfer test.** Does the LLM evaluation protocol (comprehensiveness/sufficiency) recover
   the known SCM effects, and does it agree with the tabular-specific baseline (exact in-context
   LOCO / Shapley)? This is cheap, falsifiable, and decides which evaluation metrics the layer keeps.
3. **S1 context stability, extended** — variance decomposition of an attribution across context
   bootstrap, query sample and seed. Report rank stability against chance. This is the paper.
4. **S4 replay, version drift, OOD flags** — the governance section; mostly mechanical on committed
   arrays.
5. **Only then the layer MVP**: global signed block-level effects with bootstrap intervals, local
   context-LOCO with an interval, an OOD flag, a hash-bound record.

**What not to build now:** an attention/saliency view, any mechanistic/SAE module, a human-utility
study, a multi-model benchmark, a fairness layer. None has local evidence, and the first two require
weights and a GPU budget the programme does not have.

---

## 2. Transfer map: LLM method → tabular TFM validity → feasibility → failure mode

### 2.1 The structural difference the map has to respect

In an LLM, the context is a token sequence with order and position, and the model's explanation
literature is about *which spans* drove a generated statement [R1]. In a TFM the context is an
i.i.d. set of rows with a fixed schema, and the query is a row from the same distribution. Three
consequences drive every row of the table below:

- **The edit is real, not approximate.** Removing a feature from the context is a schema edit to the
  sample, not a retraining; removing a row is a data edit. This is why in-context Shapley and LOCO
  are "exact" in a sense that SHAP on a GBDT is not [R8, L1].
- **There is no sequence to attribute.** "Position 7 of the prompt" has no tabular analogue; the
  analogue of a span is a **feature block** (e.g. the premium block) or a **context row**.
- **Attention is over rows and features, not over tokens.** A readout can be produced from open
  weights, but whether attention weights are a faithful explanation is contested in the LLM case
  [R4]. Treating them as one here would import a contested claim into a new domain.

### 2.2 The map

| # | LLM method | What it does in the LLM | Validity for an in-context tabular TFM | Feasibility | Principal failure mode |
|---|---|---|---|---|---|
| 1 | **Leave-one-out / context-LOCO** (remove one covariate from the context) | Drop a span or a feature; reread the model | **Valid, and the deployed object.** Cost is `F` forward passes per fit, no retraining [R8] | Hosted: `F` calls. Local: `F` fits. 18 features × 1,500-row fit ~46 s on MPS [L1] | Correlated features split credit; the model may have been trained with a fixed feature count, so the edit is off-distribution |
| 2 | **Context-subset ablation / context Shapley** (ContextCite) | Random subsets of context spans, regression fit to their marginal contributions [R1] | **Valid at row and block level.** This is the natural analogue for context-row attribution and for block-level Shapley | Hosted: batch calls. A subset sample of `S` draws × `F` blocks — budgeted, not 2^F | Exponential-in-features if exact; correlated blocks; subset masks are off-manifold |
| 3 | **Query permutation importance** (the D2 object) | Shuffle an input column and re-score | **Valid but a different object.** Edits the *query*, not the context. Measures prediction sensitivity of a fitted snapshot [L2] | Cheap: `features × repeats` predictions against one fit; batching 27.7 s → 84.6 s for ten copies [L2] | Collinearity (0.991 block) makes the ranking a credit-splitting artefact [L1]; not the deployed mechanism |
| 4 | **Attention-weight saliency** | Read attention over tokens | **Not valid as explanation without a test.** Whether attention *is* an explanation is contested in the LLM literature, and the defences require specialised diagnostics [R4]; in a tabular TFM the attention is over rows and features, not tokens, so a readout explains the mechanism, not the decision | Open weights only; hosted API exposes none | Misattributes; the same attention pattern can serve different computations |
| 5 | **Gradient saliency / integrated gradients** | Gradient of output w.r.t. input embeddings | **Not valid as explanation of the deployed mechanism.** Gradients w.r.t. a one-hot query column describe the forward pass, not the context dependence [R7] | Open weights only; embedded input layer is not the tabular feature space | Gradient-based attribution ignores the in-context mechanism entirely |
| 6 | **Retrieval / prototype attribution** (KernelICL; nearest context rows) | Cite the retrieved spans; sample weights | **Valid as data attribution.** A TFM's "retrieval" is its context; leave-one-row-out or kernel weights give sample-level evidence | Hosted: leave-one-row-out is `N` calls — expensive; kernel weights need a kernel head (KernelICL [R13]) | Sample attribution is not a rationale; near-duplicate rows dominate |
| 7 | **Counterfactual / contrastive explanation** | Minimal edit to the prompt that flips the output [R5] | **Valid with constraints.** Must be restricted to feasible, admissible edits and to feature blocks | Hosted: search over edits, many calls. Local: same | Ill-posed on mixed types and blocks; the "smallest change" is arbitrary; recourse must be actionable, not merely proximal |
| 8 | **Mechanistic probes / sparse autoencoders** | Decompose activations into features | **Not transferable now.** Tabular feature space is not a token vocabulary; probes require architecture work | Open weights + GPU. The 8 GB M1 cannot host the analysis | Cost far exceeds value; no insurance-relevant finding |
| 9 | **Comprehensiveness / sufficiency** (ERASER) | Does removing the rationale drop the prediction; does keeping it suffice [R2] | **Valid as an evaluation metric**, with a tabular deletion convention | Computable from any model that accepts edits | Wins over random are weak; saturation; correlated features make removal ambiguous |
| 10 | **Deletion/insertion curves** | Rank features, delete top-k, measure drop | **Valid**; the closest thing to a fidelity curve for tabular | Cheap per curve; `k` forward passes | "Optimal" ordering is model-defined, so the curve can be maximised by any explainer that ranks by deletion |
| 11 | **Faithfulness vs plausibility** [R3] | Distinguish whether an explanation reflects the model vs whether it looks right | **Directly transferable as a design rule**: the layer must not score an explanation by whether an actuary finds it plausible | n/a — a rule | Plausible-but-unfaithful explanations are the default failure in insurance review |
| 12 | **Disagreement between explainers** [R10] | Different post-hoc methods disagree | **Directly transferable as a control**: report the spread across methods, not one | Cheap: two methods on the same fit | Practitioners resolve disagreement ad hoc; the layer must not |
| 13 | **Sanity checks against a random baseline** [R6] | Compare saliency or rerun with shuffled labels | **Directly transferable**: every metric is reported against chance overlap, not against zero | Free | The D2/Jaccard lesson (0.54 read without a chance baseline) is the local instance [L10] |
| 14 | **Remove-and-retrain fidelity** [R11] | Retrain on removed features to define importance | **The tabular analogue is context-LOCO**, not retraining: deleting a feature from the context is the exact intervention | Fits are cheap here | Confuses "importance" with "effect of retraining" — the two differ when features are correlated |

### 2.3 What the table resolves

**The "exact Shapley" claim needs a qualifier.** The in-context literature's contribution is that
Shapley and LOCO avoid approximate *retraining* [R8]. That is true and valuable. It does not make
the values exact about the *model*: they are exact about a *given context*. A `context_hash`-bound
attribution with a bootstrap interval is the honest object; a bare Shapley vector presented as "the
model's explanation" is not.

**Feature-level vs context-level attribution are different questions.** "Which feature drives this
lapse score?" is a feature-attribution question answered by context-LOCO or Shapley. "Which
training rows drive this score?" is a data-attribution question answered by leave-one-row-out or a
kernel head [R8]. The layer should expose both and never let a report label one as the other.

**Blocks, not single columns, are the unit when features are collinear.** The local premium block
(`prem_final`–`prem_pure` r = 0.991, max VIF 92.8 [L1]) means a per-feature attribution is partly an
arbitration inside a block. Block-level Shapley — treat a block as one player — is the defensible
object; within-block ranking is a diagnostic, not a finding.

**Mixed types and schema edits.** Removing a categorical level from the context changes the column's
cardinality; removing a numeric feature changes the schema. TabPFN's preprocessing tolerates this
in the sklearn API but the edit is off-distribution. The layer must record whether the edit was a
*drop* (remove column), a *mask* (set to a constant/sentinel) or a *reshape* (model-conditional
expectation), because these give different attributions and only one is the deployed mechanism.


---

## 3. The explanation object, and what the layer must distinguish

### 3.1 Five candidate objects, one per question

"An explanation" is underspecified until the object and the question are named. For an insurance
TFM the layer should support exactly five objects, each answering a distinct question a model-risk
committee or an actuary actually asks:

| Object | Question answered | Unit | Scope | Method | Local evidence |
|---|---|---|---|---|---|
| **Global signed effect** | "What does the model think this variable does, on this book?" | Feature or block, with sign | Model-level (aggregated over a deployment context distribution) | Block-level context-Shapley averaged over query rows, or a GAM-head shape function | None; D2 is a ranking, not a signed effect [L2] |
| **Local attribution** | "Why this score for this policy?" | Feature or block for one query | Local-to-query, conditioned on one context | Context-LOCO, in-context Shapley | None |
| **Context-row attribution** | "Which training rows make this score?" | Context row | Snapshot-level | Leave-one-row-out, kernel weights, subset ablation | None; nearest is KernelICL sample weights [R13] (prior pass) |
| **Counterfactual / prototype** | "What would change this decision, and what does it resemble?" | Feasible edit or neighbour | Local, with admissibility constraints | Constrained search; nearest context rows | None |
| **Stability / evidence bundle** | "How much should I trust any of the above?" | Interval, rank-vs-chance, OOD flag | Tied to the object | Bootstrap over context, query, seed; range check | None |

Two distinctions are load-bearing and are the ones the prior synthesis blurred:

- **The model's explanation vs an explanation of one context snapshot.** A TFM has no parameter
  vector to read. `θ` is a prior over functions fitted to synthetic tasks and held fixed at
  inference; the predictive function is `f(· ; C)` where `C` is the context. A global statement
  ("age increases lapse risk") is an average of `f(· ; C)` over the contexts `C` that the deployment
  would actually supply, so it needs an *explicit sampling distribution over contexts* — the
  bootstrap/bootstrap-of-context design — and an interval. A local statement is conditioned on the
  actual `C` that produced the score and is only meaningful with its `context_hash`. Reporting the
  first without the sampling design, or the second without the hash, is the reproducibility failure
  that S1 and S4 exist to prevent.
- **Attribution is not a reason.** A Shapley vector states which features moved the score; it does
  not state what an underwriter should do, whether the feature is lawfully usable, or what change
  the customer could make. Counterfactual explanations are closer to an actionable reason [R5];
  that is why the layer exposes both objects and never labels an attribution as a "reason".

### 3.2 Mixed types, collinearity, correlated proxies, blocks

- **Mixed-type features.** A categorical level has no ordering; a numeric feature has no finite
  support. A context edit must declare its convention: `drop` (remove the column), `mask` (set to
  a sentinel), `reshape` (model-conditional expectation over the context). These three give
  different numbers and only `drop` on the *context* is the deployed in-context intervention.
- **Collinearity.** Per-feature attribution inside a `|r| > 0.9` block is an arbitration, not a
  finding. The layer ranks and reports **blocks**, with within-block detail as a diagnostic. The
  local instance is the premium block (`prem_final`–`prem_pure` r = 0.991, max VIF 92.8 [L1]).
- **Correlated proxies.** A proxy (region, vehicle age, premium band) carries information about a
  protected attribute. The layer must report proxy-block attribution and a **drop-one-block
  contrast** for a designated sensitive-adjacent block, explicitly labelled as a *reliance measure*,
  never as a discrimination finding. The archive's protected attribute is sex, recorded as
  `polholder_gender` in `eudirectlapse` and `gender` in `uslapseagent` [L9]; the prior note's no-go
  list for UK postcode/name studies stands.
- **Blocks are pre-registered, not post-hoc.** A block is defined from the correlation matrix and
  the data dictionary *before* the attribution is seen, and the block definition is hashed with the
  record. Otherwise the analyst can choose blocks to make a result.
- **Local vs global scope.** Global must be stated as "an average over the context distribution",
  with the distribution named. Local must carry the context hash. The layer's default global object
  is the block-level average over `B` bootstrap contexts with a percentile interval.

---

## 4. Evaluation matrix and ground-truth design

### 4.1 Why ground truth is the gating requirement

Fidelity tests that compare an explanation to the model it explains are **circular**: a
comprehensiveness score says whether deleting the top-ranked features drops the score, which is
true by construction for any method that ranks by deletion. The LLM literature's own resolution is
to separate **faithfulness** (does the explanation reflect the model's actual computation) from
**plausibility** (does it look right to a human) [R3], and to measure against a random baseline
rather than zero [R6]. In a tabular setting there is a better ground truth available than in NLP:
we can *build* the data-generating process.

**Three ground-truth tiers, in order of strength:**

1. **Synthetic SCM with known effects (the primary harness).** Simulate an insurance-like portfolio
   where the true log-odds is an authored function of a small set of features: one strong
   monotone effect (e.g. a risk score), one weak effect, one **null** feature, one **collinear
   pair** (a block), one **pure proxy** (a feature correlated with the risk score but with no
   direct effect), and one **interaction**. The truth is the authored coefficient vector; the
   data-generating process is known, so a method can be scored on whether it recovers the *signed*
   effects, not merely their order. This is the only design where "faithful to the model" and
   "faithful to the data-generating process" can be measured separately.
2. **Semi-synthetic with a GLM incumbent.** Fit a GLM on a real portfolio (`eudirectlapse`, 23,060
   rows, 18 features, 12.8% lapse [L1, L4]); the GLM's signed coefficients are the comparator, not
   ground truth. Agreement in sign and block-level rank is evidence that the TFM is telling the
   same *risk story*; disagreement is the object of Study B, not a fidelity failure.
3. **Real data with no ground truth.** Only stability, reproducibility, OOD behaviour and
   agreement are measurable. **No fidelity claim is admissible on real data**, and the layer's
   report must carry a `ground_truth: none` tag that downgrades the claim.

### 4.2 The evaluation matrix

Columns: **property**, **metric**, **null/control**, **threshold / decision rule**, **data requirement**.

| # | Property | Metric | Null / control | Threshold / decision rule | Data requirement |
|---|---|---|---|---|---|
| E1 | **Coverage of known effects** (does it find the true drivers?) | Recall@k and signed-rank correlation against the authored SCM coefficient vector | Permuted-label model; random ranking | Recall@k must exceed the hypergeometric chance overlap by ≥ 2× | Synthetic SCM (tier 1) |
| E2 | **Sign correctness** (does it get the direction right?) | Fraction of features whose sign matches the authored effect, conditional on |effect| > floor | Permuted-label model | ≥ 0.9 of the non-null effects, and no sign error on the strongest effect | SCM (tier 1) |
| E3 | **Null-feature control** (does it invent signal?) | Attribution share of the known-null feature | Uniform share `1/F`; shuffled-label run | Null's share must not exceed its chance share by more than the bootstrap interval allows | SCM (tier 1) |
| E4 | **Fidelity to the model** (not just to the DGP) | Comprehensiveness and sufficiency [R2] on a tabular deletion convention; sum-to-delta error | Random rationale of the same size | Comprehension/sufficiency must beat the random-rationale baseline; sum-to-delta error < 1% of score range for Shapley-family methods | Any model |
| E5 | **Deletion/insertion curve** | Area between the deletion curve of the ranked order and the random-order curve | Random feature order | Area > 0 with a bootstrap interval excluding 0 | Any model |
| E6 | **Stability under context bootstrap** | Between-bootstrap Spearman of the global vector; top-ten Jaccard vs chance | Chance-overlap baseline; one fixed context | Median Spearman's interval excludes chance and Jaccard ≥ 2× chance | Real or SCM; `B = 50` contexts |
| E7 | **Seed stability** | Variance of the attribution across model seeds at fixed context | Same model, no bootstrap | Seed variance must be reported beside context variance; if seed variance > context variance, the instability is the model's randomness, not the context's | Multiple seeds — the D5 lesson: 5 seeds inflated an effect 4-fold [L1] |
| E8 | **Agreement with the incumbent** | Block-level Spearman and signed agreement with GLM coefficients | Chance overlap; within-block rank agreement | Block-level Spearman ≥ 0.8 with within-block no better than chance ⇒ collinearity artefact, not a different risk story | Real portfolio + converged GLM [L2] |
| E9 | **Explainability of disagreement** | Share of rank disagreement concentrated in collinear blocks | Uniform share across features | If disagreement share in blocks > their feature share, it is a collinearity effect | Real portfolio with correlation block [L1] |
| E10 | **Model version / replay** | Bit-equality of a replayed score from a hashed context; paired version delta | Same version, replayed | Replay is binary; a version delta above the floor is a model change requiring re-validation | Committed arrays [L8] |
| E11 | **OOD behaviour** | Share of query rows outside the context range; score gap on those rows | In-range rows | Score gap on out-of-range rows must be reported; no explanation is claimed for them | Any data |
| E12 | **Counterfactual validity** | Feasibility rate (edit lies in the admissible set); flip rate; proximity | Random feasible edit | A counterfactual is valid only if it is feasible and flips the decision; report both rates | Any model + schema |
| E13 | **Attribution stability under collinearity** | Spearman of the per-feature vector *within* a block across bootstrap | Chance | Within-block rank agreement is a diagnostic, not a result; report it, do not threshold it | Block structure |
| E14 | **Method disagreement** | Rank correlation between two methods on the same fit (context-LOCO vs Shapley vs permutation) | Identical methods (must give 1.0) | Report the spread; a spread above the bootstrap interval is a method-choice warning [R10] | Any model |

### 4.3 Thresholds: what is defensible, and what must be pre-registered

Thresholds in E1–E3 are **design choices**, not discovered constants; they must be pre-registered
before the SCM harness is run, and the SCM must be run on a **held-out seed** distinct from the seed
used to pick them. The one rule that is not a choice: every metric that has a chance baseline is
reported **relative to chance**, never relative to zero. The local precedent is the Jaccard 0.54
figure that was read for months without its chance baseline [L10].

**What cannot be claimed on real data:** fidelity (E4–E5) has no independent reference; sign
correctness (E2) has no authored truth; coverage (E1) has no ground-truth driver set. On real data
the admissible claims are **stability (E6–E7), agreement (E8), reproducibility (E10), OOD (E11)**
and **reported disagreement (E14)** — all of which are *properties of the explanation*, not claims
that it is *correct*. The layer's report must print the `ground_truth` tag next to every metric so
that a reader cannot mistake the two.

### 4.4 The circularity guard, stated once

An explanation method that is evaluated only by deletion/insertion on the same model is measuring
its own definition. The guard is threefold: (i) the SCM tier where the true effect is known
independently of any model; (ii) a random-rationale baseline for every fidelity metric; (iii) a
**label-permutation control** — refit on permuted labels and require the metric to fall to chance
(it must, or the metric is picking up leakage). The repository's D2 already runs the
label-permutation control on its importance pipeline [L2]; the layer inherits that requirement and
extends it to the ground-truth tier.


---

## 5. Reference architecture for the explainability layer

### 5.1 Inputs and outputs

**Inputs (all required, all hashed):**

| Input | Why it is mandatory | Failure if absent |
|---|---|---|
| `model` + `model_version` + checkpoint sha256 | the explanation is version-bound; a release moves behaviour [L8] | an explanation that cannot be attached to a version is not evidence |
| `context` snapshot (rows, schema, dtypes) + `context_hash` | the context *is* the deployed mechanism | a local explanation without a context is unreproducible |
| `query` rows | the explanation is conditioned on them | a "global" claim with no query sample is an average over nothing |
| `data_schema` (types, ranges, categorical levels) | edits must be schema-valid | an invalid counterfactual, or a mask that encodes missingness |
| `feature_blocks` (pre-registered, hashed) | collinearity makes per-feature attribution an arbitration | analyst chooses blocks to fit the result |
| `explain_config` (method, budget, seeds, bootstrap `B`, deletion convention) | the metric is a function of the convention | numbers are not comparable across runs |

**Outputs (one record, one JSON object per explanation):**

- **Global signed block effects** — vector over blocks, with sign, plus a bootstrap percentile
  interval and the `B` it came from.
- **Local attribution for a query row** — vector over blocks (or features), plus an interval and
  the `context_hash` it is conditioned on.
- **Context-row attribution** — top-k context rows and their leave-one-out weight, where computed
  (KernelICL [R13] or subset ablation), labelled as *data attribution*, never as a feature effect.
- **Counterfactual / prototype evidence** — a feasible edit that flips the decision, with a
  feasibility flag and a proximity measure; nearest context rows if a prototype is requested.
- **Stability intervals** — between-bootstrap Spearman, top-ten Jaccard vs chance, seed variance
  beside context variance.
- **OOD / uncertainty flags** — share of query rows outside the context range, score gap on those
  rows, and, where the model emits quantiles, the nominal-vs-empirical coverage.
- **Report + hash** — `{model_version, context_hash, schema_hash, blocks_hash, config, seed,
  metric_results, ground_truth_tag, created_at}`. The hash is the artefact the governance file
  binds to.

### 5.2 Minimal API

```
explain(
    model, context, queries,
    schema, blocks, config
) -> ExplanationRecord

# config.method in {"context_loco", "context_shapley", "permutation", "pdp_ice", "counterfactual"}
# config.scope  in {"local", "snapshot", "model"}   # "model" requires a context distribution
# config.budget: {"subsets": int, "bootstraps": int, "seeds": int, "top_k": int}
```

The API returns a record, not a plot. Plotting is a downstream view over the record; this is what
keeps the record auditable and the figures reproducible. The one non-negotiable signature is
`scope="model"`, which refuses to run without a named context distribution and an explicit
`B` — that is the guard against the conflation in §3.1.

### 5.3 What must be logged

Each record logs, in the same object: `model_version` and `checkpoint_sha256`; `context_hash` and
context size; `schema_hash`; `blocks_hash`; `config` verbatim (method, budget, deletion convention,
bootstrap `B`, seed list); `metric_results` with the `ground_truth_tag` for each; the array of
scores the explanation was computed from; and a `created_at` timestamp. This mirrors the repository's
provenance record convention — a record states the experiment, and the label is derived from the
checkpoint that actually loaded, not from what was asked for [L1, L2]. It integrates with the
existing harness by writing through the same record-writer path (the D2 record shape), so an
explanation record sits beside the benchmark records rather than in a new store.

### 5.4 Where each method can run

| Method | Hosted `tabpfn-client` | Local TabPFN v3 (`v3_default`; non-commercial) | TabICL v2 (MIT; CPU slow) | Cost note |
|---|---|---|---|---|
| Context-LOCO / context-Shapley | ✅ (per-call; budget by `F × B`) | ✅ | ✅ | hosted: one call per context edit; local: one fit per edit |
| Query permutation importance | ✅ (batched) | ✅ | ✅ | cheap: `features × repeats` predictions against one fit |
| PDP / ICE | ✅ | ✅ | ✅ | scales with grid × samples |
| Counterfactual search | ✅ (many calls) | ✅ | ✅ | budgeted by search iterations |
| Leave-one-row-out (context rows) | ⚠️ expensive (`N` calls) | ✅ (small `N`) | ✅ | use subset ablation, not exact LOOR, above a few hundred rows |
| Attention / gradient saliency | ❌ (no gradients or attention exposed) | ⚠️ weights, but a contested object | ⚠️ same | not in MVP |
| Mechanistic probes / SAE | ❌ | ❌ on 8 GB M1 | ⚠️ | 8 GB M1 cannot host the analysis; needs a rented GPU |

**Feasibility numbers from the local record.** A 1,500-row fit is 46 s on MPS at v3, 21 s at v2.5
[L1, §1]; on `coil2000` (85 features, 1,500-row context, `n_estimators=1`, D2's `tabpfn 6.4.1`/v2.5
run) one 500-row prediction call is 27.7 s, and ten stacked permuted copies 84.6 s
[L2, measurement A]. TabICL v2 on CPU: one
fold of 163,212 rows with a 1,000-row context took 862 s to predict (26 ms/query row), and contexts
≥ 25,000 rows were SIGKILLed on the 8 GB box [L13]. That last number is why a multi-model
explanation benchmark is not in scope: the second family cannot run at a realistic context size on
the available hardware.

### 5.5 Validation-first build order

**Build first (validated by Study A):**

1. `context_loco` and `context_shapley` over pre-registered blocks — the deployed object and its
   subset generalisation.
2. The bootstrap harness: `B` contexts, `S` query samples, `K` seeds; report the variance
   decomposition.
3. The record + hash + report writer, and the chance baseline for every rank metric.
4. The SCM generator and the evaluation matrix rows E1–E5, E12–E14.

**Build only if a study validates it:**

5. Global signed effect as a first-class output — only if Study A shows the SCM effects are
   recovered and Study B shows block-level agreement with the GLM is interpretable.
6. Counterfactual / prototype module — only if E12 (feasibility and flip rate) shows it can produce
   feasible edits on mixed-type, block-structured data.
7. Context-row attribution — only if KernelICL-style weights [R13] or subset ablation give a stable
   top-k on the local portfolio.
8. OOD flag — cheap and independent; can ship with MVP (it is a range check, not an explanation).

**Do not build (MVP or after):**

- Attention/saliency view, gradient attribution, SAE/mechanistic probes — no valid tabular object,
  or requires weights and GPU budget the programme does not have.
- Human-utility / readability study — needs a handler or customer; not a local measurement (the
  governance map already marks Art. 14 oversight as "No — needs a human/partner setting").
- Multi-model explainability benchmark — only one family is CPU-viable at a usable context size
  [L13]. (GAMformer [R12] is a different architectural route, not a post-hoc bridge.)
- Fairness layer — one protected attribute type (sex) on two portfolios; the no-go list stands.
- An "assurance framework" headline — a framework with no measured component is a literature review
  (the prior note's own conclusion).

---

## 6. Concrete studies

All three build on S1/S2/S4 and are scoped so that they can run on the local box with committed data
and, for the SCM, a synthetic generator that is a few hundred lines of code. Study A is the transfer
study; Study B extends S2 and Study C extends S4. The S1 context-stability protocol remains the
paper study in the discovery note and the assurance companion, and runs after Study A decides which
evaluation metrics the layer keeps.

### Study A — Does an LLM-derived evaluation protocol recover known effects, and does it agree with the tabular-specific baseline? (the transfer study)

**Falsifiable question.** On a synthetic insurance-like SCM with authored signed effects, does a
comprehensiveness/sufficiency protocol built from LLM evaluation practice [R2] rank the true drivers
correctly, and does it agree with the tabular-specific baseline (in-context context-Shapley /
context-LOCO [R8])? Null: the two protocols rank the same features the same way and both recover
the authored effects.

**Units / data.** A synthetic SCM: 5,000 rows, 12 features — one strong monotone risk score, one
weak effect, one null feature, one collinear pair forming a "premium" block (`r` targeted at 0.95),
one proxy correlated with the risk score but with zero direct effect, one interaction; binary
outcome with ~10% prevalence. Two seeds: one to fix the design, one held out for the test.

**Models.** Local TabPFN v3 (`v3_default`, tabpfn 8.5.0, sha256 recorded) and a logistic GLM on
the same folds; TabICL v2 as a second family only if it fits the context size, otherwise the study
is one-family and says so.

**Methods compared.** (a) Comprehensiveness/sufficiency on a `drop`-column deletion convention;
(b) in-context Shapley over blocks with a pre-registered subset budget; (c) context-LOCO;
(d) permutation importance on the query (the D2 object); (e) a random-rationale baseline.

**Primary metric / decision rule.** E1 Recall@k and E2 sign-correctness against the authored
vector. Decision: the LLM-derived protocol is **admissible** only if it beats the random baseline
by ≥ 2× on Recall@k *and* does not sign-error the strongest effect; **equivalent** to the tabular
baseline if the difference in Recall@k has a bootstrap interval covering zero; **inferior** if the
interval excludes zero in the baseline's favour.

**Controls.** Label-permutation control (metric must fall to chance); null-feature share (E3);
seed variance beside context variance (E7); the held-out SCM seed.

**Cost.** ~1–2 CPU-days, $0. The SCM fits are small (5,000 rows); the expensive part is the
subset budget, capped at a pre-registered `S`.

**Licence.** Synthetic data; TabPFN weights non-commercial (research only); the result is research
evidence, not a deployment.

**Expected claim.** "On a synthetic insurance-like SCM, an LLM-derived faithfulness protocol
recovers (or fails to recover) authored signed effects, and agrees (or does not) with the
in-context Shapley baseline." This is the study that decides which evaluation metrics the layer
keeps.

**No-go.** The LLM-derived protocol is indistinguishable from the baseline at the achievable
budget, *and* neither beats random on E1 — then the honest output is "neither protocol is validated
on this SCM", and the layer ships stability/replay only. If the SCM's effects are not recovered by
*any* method including the GLM comparator, the SCM is too hard and is redesigned, not reported.

### Study B — Does the TFM tell the same signed risk story as the GLM at block level? (S2 extended)

**Falsifiable question.** On `eudirectlapse`, do the TFM's block-level attributions and the GLM's
block-level coefficients agree in sign and rank, and does disagreement concentrate in the collinear
premium block? Null: agreement is uniform across blocks.

**Units / data.** `eudirectlapse` (23,060 rows, 18 features, 12.8% lapse, 9 numeric / 9 categorical,
63 columns after one-hot, premium block `prem_final`–`prem_pure` r = 0.991, max VIF 92.8 [L1, L4]);
the fixed 2,000-row working set for cost control [L2]. The D2 405-row table is v2.5
(`model_resolved_version: v2.5`) and must be regenerated at `v3_default` before comparison [L3].

**Models.** `v3_default` TabPFN and the benchmark's converged `logisticglm` (unpenalised,
`max_iter` raised to 20,000; `eudirectlapse` converges at 3,423 [L2]).

**Methods compared.** (a) Block-level Spearman of importance vs coefficient; (b) top-ten Jaccard
against chance [L10]; (c) signed agreement per top block; (d) within-block rank agreement as a
diagnostic (E13).

**Primary metric / decision rule.** If block-level Spearman ≥ 0.8 and within-block rank agreement
is no better than chance, the 0.54 is a collinearity artefact and the paper says so; if block-level
agreement is low, the TFM and the GLM genuinely rank risk differently. An attribution with the
opposite sign to the GLM coefficient on a top block is an actuarially reportable event.

**Controls.** Chance baseline; GLM convergence flag; the 2,000-row cap stated in every table; the
v2.5 → v3 relabelling.

**Cost.** 1–2 days, $0 (the three-family refit on a 2,000-row subsample is ~45 minutes of CPU [L2]).

**Licence.** Data: `eudirectlapse` CASdatasets GPL ≥ 2 [L4]; weights non-commercial; research only.

**Expected claim.** "A signed, block-aware comparison of TFM attribution with GLM coefficients on
identical folds, showing whether the reported disagreement is a collinearity artefact — the
comparison the insurance literature names as future work." Not: "the TFM agrees with the GLM" or
"the TFM is better".

**No-go.** The comparison is not comparable without standardisation across the 63-column one-hot
design (a GLM coefficient is per level); if the block definition is contested, pre-register it from
the correlation matrix before looking at importance.

### Study C — Replay, version drift and OOD flags (S4, governance section)

**Falsifiable question.** Can a TFM score be replayed exactly from a pinned context and version,
does a version bump move scores beyond a pre-registered floor, and do the model's quantiles have the
coverage they claim?

**Units / data.** The `test_index.npy` mappings in the v3/v4 captures and the per-fold arrays behind
the version tables. Paired version tests already exist for `eudirectlapse` (§17, extended in §17.9),
the three Tier 3 calibration datasets (§18–§20), the four frontier datasets (§24) and the four
regression cells re-tested on v4 (§25) [L8]. The residual unpaired cells are the §16 regression/count
tier outside `bemtl97_amount` seed 42, whose `v3_default` per-fold predictions are absent [L8, §16.6].
Reserving coverage evidence (Mack 74.6%/79.3% vs model 78.0%/84.7% at 90/95 on 464 triangles) is a
*template*, not a policy-level result [L6].

**Methods compared.** (a) Replay hash equality; (b) paired version delta on the residual §16 cells,
using the existing §17–§20/§24–§25 pairs as controls; (c) OOD range flag (share of query rows
outside the context range and the score gap there); (d) nominal-vs-empirical quantile coverage,
conformal wrapper where exchangeability is assumed (conformal coverage, prior pass of
`explainability_governance_empirical_research.md`).

**Primary metric / decision rule.** Replay is binary (holds or not). A version delta above the floor
is a model change requiring re-validation, not a patch. Coverage below nominal by more than 2 SE is
a finding that intervals cannot substitute for validation.

**Cost.** 2–3 days for the hash/replay, range and coverage checks on existing arrays ($0); the
residual §16 paired cells need their absent `v3_default` per-fold predictions generated, which is a
paid API run (or a local fit) not authorised by this plan and not part of the $0 scope.

**Licence.** Committed data and weights; research only.

**Expected claim.** "A replay and drift harness that turns version pinning, context reproducibility,
OOD flagging and coverage into pass/fail evidence on a real TFM, completing the residual paired
version cells rather than claiming the first version test (already §17–§20, §24–§25)."

**No-go.** If the per-fold arrays are not byte-intact or the `test_index` join fails, replay cannot
be proven and the section reduces to a checklist; the residual §16 cells stay unpaired unless their
`v3_default` predictions are generated, and must not be claimed as tested from aggregate deltas.


---

## 7. Source list

External sources cited above. All abstract pages were fetched this session; **verified (abstract)**
means the claim was read on the arXiv abstract page, not the full body. Local `[L#]` labels are **repo**,
not external verification, and are scoped to this report's table below; the companion assurance note
defines its own local labels.

| # | Source | Identifier / URL | Label |
|---|---|---|---|
| R1 | Cohen-Wang et al., *ContextCite: Attributing Model Generation to Context* | [arXiv:2409.00729](https://arxiv.org/abs/2409.00729) | verified (abstract) |
| R2 | DeYoung et al., *ERASER: A Benchmark to Evaluate Rationalized NLP Models* | [arXiv:1911.03429](https://arxiv.org/abs/1911.03429) | verified (abstract) |
| R3 | Jacovi & Goldberg, *Towards Faithfully Interpretable NLP Systems* | [arXiv:2004.03685](https://arxiv.org/abs/2004.03685) | verified (abstract) |
| R4 | Wiegreffe & Pinter, *Attention is not not Explanation* | [arXiv:1908.04626](https://arxiv.org/abs/1908.04626) | verified (abstract) |
| R5 | Wachter, Mittelstadt & Russell, *Counterfactual Explanations without Opening the Black Box* | [arXiv:1711.00399](https://arxiv.org/abs/1711.00399) | verified (abstract) |
| R6 | Adebayo et al., *Sanity Checks for Saliency Maps* | [arXiv:1810.03292](https://arxiv.org/abs/1810.03292) | verified (abstract) |
| R7 | Sundararajan, Taly & Yan, *Axiomatic Attribution for Deep Networks* (Integrated Gradients) | [arXiv:1703.01365](https://arxiv.org/abs/1703.01365) | verified (abstract) |
| R8 | Rundel et al., *Interpretable Machine Learning for TabPFN* | [arXiv:2403.10923](https://arxiv.org/abs/2403.10923) | verified (abstract) |
| R9 | Prior Labs, *Interpretability* documentation | [docs.priorlabs.ai](https://docs.priorlabs.ai/capabilities/interpretability) | vendor |
| R10 | *The Disagreement Problem in Explainable Machine Learning: A Practitioner's Perspective* | [arXiv:2202.01602](https://arxiv.org/abs/2202.01602) | verified (abstract) |
| R11 | Hooker et al., *A Benchmark for Interpretability Methods in Deep Neural Networks* | [arXiv:1806.10758](https://arxiv.org/abs/1806.10758) | verified (abstract) |
| R12 | GAMformer | [arXiv:2410.04560](https://arxiv.org/abs/2410.04560) | verified (snippet) (prior pass) |
| R13 | KernelICL | [arXiv:2602.02162](https://arxiv.org/abs/2602.02162) | verified (snippet) (prior pass) |

Also fetched but not relied on in the text: Lundberg & Lee, *A Unified Approach to Interpreting
Model Predictions* (SHAP), [arXiv:1705.07874](https://arxiv.org/abs/1705.07874) — verified
(abstract); no claim in this report rests on it.

### 7.2 Local sources (repo; labels scoped to this report)

| # | File | Cited for |
|---|---|---|
| L1 | `docs/experiments/diagnostics/d5_eudirectlapse_explanation.md` | 0.54 Jaccard context; r = 0.991; VIF 92.8; v2.5/v3 timings; seed-count lesson |
| L2 | `docs/plans/d2-feature-importance.md` | D2 permutation design; 2,000-row cap; `coil2000` 27.7 s / 84.6 s measurement A |
| L3 | `docs/analyses/data/d2_importance.csv` | D2 405 rows at `model_resolved_version: v2.5` |
| L4 | `data/README.md` | `eudirectlapse` 23,060 rows, 18 features, 12.8% lapse; licences |
| L6 | `tabpfn-reserving` readiness note (sibling repository) | reserving coverage 464 triangles, Mack vs model at 90/95 |
| L8 | `docs/experiments/frontier-benchmark/tabpfn_vs_gbdt_baselines_finetuning.md` | §16.6 residual unpaired cells; §17–§20, §24–§25 paired version tests |
| L9 | `data/raw/eudirectlapse.csv`, `data/raw/uslapseagent.csv` | `polholder_gender` and `gender` protected attribute |
| L10 | `docs/plans/651-diagnostics-chance.md` | Jaccard must be read against a chance-overlap baseline |
| L13 | `docs/experiments/tabarena/cpu_model_feasibility.md` | TabICL v2 CPU timing and ≥25k-context SIGKILL on 8 GB |
