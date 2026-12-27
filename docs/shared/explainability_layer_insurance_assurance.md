# Explainability-layer assurance for insurance use

### Sufficiency criteria, obligation → artefact → test map, toolkit report schema, and an acceptance protocol

> **Status:** proposed — focused research note, 14 December 2026; reviewed and amended 2026-12-27 (#783).
> Companion to `explainability_governance_empirical_research.md` (the discovery note) and
> `explainability_layer_methods_and_evaluation.md` (methods and evaluation report). This note
> reports **no new measurement**. It converts the obligation map of the discovery note (§4) into
> acceptance criteria, a report schema and a validation protocol, and it tightens five readings
> against the primary text fetched this pass.
>
> **Labels.** External: **verified (primary)** — the official page was fetched and the claim read
> there this pass (or in the prior pass, marked); **verified (snippet)** — identifier resolved and
> the claim read in a returned abstract/snippet, body not read; **vendor** — first-party claim,
> not replicated; **unverified** — lead only. Local: **repo** — a mounted repository file, cited
> by path; local numbers always name the file and the model era.
>
> **Bounded live pass this session:** EU AI Act Annex III, Art. 6, Art. 13, Art. 14, Art. 27 and
> Annex IV; Regulation (EU) 2026/1744; EIOPA's Opinion page; PRA SS1/23; FCA Consumer Duty; ASOP
> 56; two arXiv abstracts (2403.10923, 2611.25238). The NAIC bulletin PDF and the EIOPA PDF did
> not resolve; those claims keep their prior-pass snippet label.

---

## 1. Executive answer

### 1.1 What "sufficient for insurance use" means

"Sufficient for insurance use" is not a property of a model, and it is not a synonym for
"explainable". It is a property of a **named use** supported by a **bounded evidence file**. An
insurer does not need a model that is explainable in the abstract; it needs to be able to show,
for a specific decision role, that a specific explanation object was produced from a pinned model
and a hashed context, that it faithfully reconstructs the score, that it survives the perturbations
the portfolio will actually experience, that a second party can replay it, and that the human who
is accountable can interpret and override it.

That gives an operational definition:

> **An explainability/assurance layer is sufficient for use U at tier T when five gates are met at
> the threshold T requires, and the report prints the claim boundary that goes with them.**

The gates are deliberately separate because the repository and the literature routinely conflate
them. A model can have a computable attribution that is not faithful; a faithful attribution that
is not stable; a stable attribution that cannot be replayed; and a replayable attribution that no
human can act on. Passing one gate says nothing about the next.

| Gate | Question it answers | Evidence that closes it | The failure it catches | Automatable? |
|---|---|---|---|---|
| **G1 Object** | Is the explanation an object that actually produced the score? | The object is named (context-LOCO, query-permutation, in-context Shapley, architectural head) and its edit is defined | Generic SHAP on a surrogate that is not the deployed mechanism | Yes |
| **G2 Fidelity** | Does the object reconstruct the score, and does its sign match domain truth? | Sum-to-delta residual; deletion/insertion curve; sign concordance with the incumbent GLM | Attribution that sums to the wrong delta; a top driver with the wrong sign | Yes (sign test needs the incumbent) |
| **G3 Stability** | Does the effect survive resampling the context, collinear blocks, and a version bump? | Bootstrap interval on rank correlation; top-k Jaccard against chance; paired version delta | An explanation that is a property of the sampled context, not of the risk | Yes |
| **G4 Replay** | Can a second party reproduce score and explanation? | Bit-exact replay from version + context hash + seed; paired version test | An API that changes underneath the insurer; a "result" that cannot be regenerated | Yes |
| **G5 Use** | Can the named role interpret, challenge and override? | Review record; override rate; comprehension test; contest route | An explanation that is correct and unusable; fully automated decision with no human route | **No** — needs a human |
| **Boundary** (standing) | Is the claim printed with its limits and expiry? | Claim-boundary block; prohibited-use list; conditions | A report asserting more than its evidence | Yes |

The gates are not binary across all uses. The threshold rises with **consequence** (what happens
if the explanation is wrong) and **automation** (who acts on it). A challenger model in shadow
mode needs G1 and G4 and little else. A component that advises a human needs G1–G4 plus calibration
and an OOD flag. A primary engine needs all five, plus the boundary, at a level no TFM currently
reaches. §5 turns this into tiers.

### 1.2 The object is the first requirement, and it is not "SHAP"

A TFM's deployed mechanism is the **context**, not a coefficient vector. Four objects are commonly
called "the explanation", and they answer four different questions:

| Object | What is edited | The question it answers | What it is not |
|---|---|---|---|
| **Context-LOCO** | A feature is removed from the *context rows*; the weights are untouched | "What would this model say if this column were unavailable in its in-context sample?" | Not a causal effect; not a coefficient; not a query-level sensitivity |
| **Query-permutation** | A column is shuffled in the *held-out query* | "How sensitive is this prediction to this input?" | Not LOCO; not the deployed mechanism (D2's object) |
| **In-context Shapley** | Marginal contribution over coalitions of context features | "How is this prediction divided among features, given this context?" | Local to the context; a budget, not all 2^p coalitions |
| **Architectural head** (GAM shape function, kernel sample weights) | Nothing — the model is built to be decomposable | "What is the fitted shape of this feature?" | Not post-hoc; requires a different model |

The repository's only importance table is **query-permutation at v2.5** (405 rows; the record's
`model_resolved_version: v2.5` — `docs/analyses/data/d2_importance.csv`; design in
`docs/plans/d2-feature-importance.md`, which says explicitly "permutation importance on held-out
rows, not refits"). The top-ten Jaccard of **0.54** between TabPFN and the GLM is therefore a
statement about query-permutation, not about context-LOCO — and the diagnostics note records that
it is partly a collinearity artefact, with `prem_final`–`prem_pure` **r = 0.991** and max VIF
**92.8** (`docs/experiments/diagnostics/d5_eudirectlapse_explanation.md` §2). A report that says
"SHAP" without naming the object is not auditable, because the four objects would give a
committee four different, non-interchangeable answers.

The same point is why the method paper matters: in-context learning makes context-editing Shapley
and LOCO feasible because removing a feature is a change to the context, not a refit
([arXiv:2403.10923](https://arxiv.org/abs/2403.10923), *verified (abstract, this pass)*).

### 1.3 What the toolkit must output

One evidence base, four audience projections. The toolkit's output is not a dashboard; it is a
**report** whose every field is bound to a test result, with views rendered from it for:

- **Model-risk committee.** One-page sufficiency statement (use, tier, five gate verdicts), global
  signed effects with stability intervals, block-level agreement with the incumbent, replay
  status, and the conditions under which the evidence expires.
- **Underwriter / claims handler.** A **local record per decision**: top-k signed effects, base
  value, sum-to-delta residual, OOD flag, counterfactual where available, and the review/override
  control. Not a raw attribution vector.
- **Customer.** A plain-language reason *derived from* the local record (not the vector), the
  actionable lever, and the contest route.
- **Auditor / regulator.** The **evidence ledger**: every claim mapped to an artefact, a hash, a
  model version, a dataset hash, a date and a pass/fail status.

A JSON report can serve all four if it is structured as one evidence base with projections. The
failure mode the schema is designed against is the "demo": a plot that cannot be traced to a test,
a metric with no version pin, a claim with no file.

### 1.4 What "sufficient" is not

- **Not "the model is interpretable."** A TFM is not; the explanation is post-hoc, and the report
  must say so. Architectural heads (GAMformer [R19], KernelICL [R20]) are a different route with a
  different evidence burden.
- **Not "the explanation exists."** Computable ≠ faithful ≠ stable ≠ replayable. Those are four
  tests.
- **Not "regulatory compliant."** No regulator has accepted a TFM explanation; conformity is a
  legal process that consumes evidence, not a property the toolkit can assert.
- **Not use-case invariant.** Life/health pricing and claims triage are different evidentiary
  standards (§2).
- **Not permanent.** Evidence is version-bound and context-bound; a release reopens the file.

### 1.5 Bottom line

On the repository's assets today, the layer can be made **sufficient for a Tier 1 challenger** on
one portfolio: it can name the object, compute a global signed effect, and — once the report
prototype is built — replay from a pinned context. It **cannot** be sufficient for a primary
engine: G2 and G3 have no measured evidence on this asset base, G5 needs humans and partner data,
and the licence is non-commercial (`tfm_benchmarking_finetuning`, `paper/manuscript/4.3-discussion-practice.tex`:
"The weights measured here are non-commercial, and adapted or distilled derivatives remain
non-commercial"). The same paper records that the archive contains no explainability, fairness or
regulatory assessment; that gap is why the layer is a proposal, not a finding. The fastest way to
make the definition real is a small sequence: signed agreement first, then the stability study
(the paper), then the report/replay harness (§5.4).

---

## 2. Use-case evidence requirements

Sufficiency is not one bar. The same evidence item can be mandatory in one use and irrelevant in
another. The axis is **consequence × automation**: what happens if the explanation is wrong, and
who acts on it.

### 2.1 The five use cases and what binds each

| Use case | Consequence if the explanation is wrong | AI Act status | Other-binding instruments | Tier ceiling today |
|---|---|---|---|---|
| **Pricing / underwriting — life & health, natural persons** | High: price, access, protected attributes | **Annex III 5(c) high-risk** — "risk assessment and pricing in relation to natural persons in the case of life and health insurance" [R1]; from 2 Dec 2027 [R7] | Art. 6(3)–(4), 13, 14, 27, Annex IV; GDPR Art. 22; Solvency II model risk; discrimination law | **Tier 1**; Tier 2 needs partner data |
| **Pricing / underwriting — motor, property, commercial** | Medium–high: price and cover terms | Not Annex III 5(c) | Solvency II model risk; FCA Consumer Duty (UK); discrimination law; GDPR | **Tier 1** |
| **Claims triage / fraud** | High for the individual: delay, denial, referral | Not listed in 5(c); other routes possible | GDPR Art. 22 where solely automated; NAIC market-conduct where adopted; FCA | **Tier 1** — actionability gap |
| **Reserving / capital** | High: balance sheet, capital | Not listed | Solvency II internal-model change control; model-risk policy | **None** — no TFM reserving model exists |
| **Customer-facing decision support** | Medium: advice, not decision | Art. 13/14 if part of a high-risk system | FCA Consumer Duty; GDPR Art. 22 | **Tier 0/1** |

The AI Act scope is narrow and precise: **life and health, natural persons, risk assessment and
pricing** [R1]. Motor, property, commercial, claims triage and reserving are not named in 5(c),
though they remain subject to prudential, conduct and data-protection law. Read the scope before
reading the obligations: an insurer that assumes "all insurance is high-risk" will over-build one
use and under-build the one that is actually named.

### 2.2 Requirement × use-case matrix

Legend: **●** required evidence; **◐** required where the condition is met (e.g. solely automated,
subgroup reportable); **○** good practice; **—** not applicable. The last column names the test
that produces the evidence (§5.2, tests T1–T8).

| Requirement | L&H pricing | P&C pricing | Claims triage | Reserving / capital | Customer support | Test that produces it |
|---|:---:|:---:|:---:|:---:|:---:|---|
| Global **signed** effects | ● | ● | ◐ | ● | ○ | Context-LOCO / in-context Shapley, bootstrap interval |
| Local signed attribution | ● | ● | ● | ○ | ● | Per-decision record: top-k, base value |
| Mechanism fidelity (sum-to-delta, deletion/insertion) | ● | ● | ● | ◐ | ○ | Reconstruction residual; perturbation curve |
| Sign agreement with incumbent GLM | ● | ● | ◐ | ● | ○ | Sign concordance, block-level Spearman |
| Context stability | ● | ◐ | ◐ | ○ | — | Context bootstrap; rank correlation; top-k Jaccard vs chance |
| Fairness / proxy analysis | ● | ● | ◐ | — | ○ | Subgroup error, proxy share, attribute-drop flip |
| Uncertainty / calibration | ● | ● | ● | ● | ◐ | Coverage vs nominal; ECE/Brier by group |
| OOD / extrapolation | ● | ● | ◐ | ● | — | Out-of-range share; score gap |
| Version reproducibility | ● | ● | ● | ● | ● | Replay hash; paired version delta |
| Human oversight / contestability | ● | ◐ | ● | ◐ | ● | Review record, override rate, comprehension |
| Audit trail / evidence ledger | ● | ● | ● | ● | ● | Claim → artefact → hash binding |
| Counterfactual / actionable reason | ○ | ○ | ● | — | ● | "What would change the decision" record |

Three readings of the matrix matter. **Global signed effects** are the first thing a committee
asks for and the one thing a TFM does not have in closed form — so the requirement is heaviest
where the model's own coefficients are absent and the decision is individual (L&H, P&C). **Fairness
is not one test**: subgroup calibration, proxy reliance and attribute-drop flips are three
different measurements, and this asset base can run only the last two on one sex field. **Reserving
is not a variant of pricing**: the object is a triangle-level aggregate, so local attribution is
not applicable and the governance question is internal-model change control.

### 2.3 Automatable, human, and impossible with public data

| Class | Items |
|---|---|
| **Automatable and reproducible from local assets** | Replay and hash equality; sum-to-delta; deletion/insertion; context-bootstrap stability; calibration and coverage; OOD range flags; subgroup metrics where the field exists; paired version delta; evidence-ledger integrity |
| **Requires a human or partner** | Comprehension of the explanation; actionability of a reason; override rate; contestability; the legal fairness judgment; sign-off; independent validation by a second party; regulator acceptance; monitoring of handler behaviour |
| **Cannot be produced with public data** | A UK/EU-realistic proxy study (postcode/name/language → ethnicity); a life/health pricing book; commercial-lines data; a TFM reserving model on a real portfolio; customer complaint data; broker/agent behaviour |

The third row is not a to-do list for the toolkit; it is the **access requirement**. A report that
marks these fields `not_run — requires partner data` is more auditworthy than one that fills them
with a proxy or a public surrogate. The schema (§4) makes that an explicit value, not an omission.

---

## 3. Obligation → artefact → empirical test map

The prior note's map (09 §4) lined regimes to principles. This one lines each obligation to the
document an examiner actually reads, the test that makes it evidence, and an honest statement of
whether the asset base can produce it. The last two columns are the point of the table.

### 3.1 Bindingness ladder

| Label | Meaning | Instruments |
|---|---|---|
| **B1 — Binding law** | Enforceable, with a date | AI Act (Annex III 5(c); Arts. 6, 13, 14, 27; Annex IV) as amended by Reg. (EU) 2026/1744; GDPR Art. 22; FCA Consumer Duty (UK) |
| **B2 — Supervisory expectation** | Not a statute; a supervisor will ask | EIOPA-BoS-25-360; Solvency II internal-model change control |
| **B3 — Professional standard** | Binds the actuary, not the firm | ASOP 56 |
| **B4 — Market-conduct model** | Model law; binds only where a state adopts it | NAIC AI Model Bulletin |
| **B5 — Voluntary** | A common language, not an obligation | NIST AI RMF 1.0 / AI 600-1 |
| **B1\* — Bank-only** | Binding on banks, **not insurers** | PRA SS1/23 — read as the expectation *shape*, not as an obligation |

### 3.2 The map

| Source (label) | Bindingness | Obligation in effect | Artefact the examiner reads | Empirical test | Produce now? | Honest limitation |
|---|---|---|---|---|---|---|
| **AI Act Annex III 5(c)** [R1] | B1, from 2 Dec 2027 [R7] | Life/health, natural-person risk assessment and pricing is high-risk | Classification record with the Annex III citation; intended-purpose statement | None — a scope determination, documented under Art. 6(4) | **Yes**, as a document | Scope is narrow; motor/property/commercial are out |
| **AI Act Art. 6(3)–(4)** [R2] | B1 | Derogation for narrow procedural / preparatory tasks, **but always high-risk where the system performs profiling of natural persons**; derogation must be documented | Art. 6(4) assessment with the profiling finding | Is a per-person score produced and used to price? (design test) | **Yes** | A life/health pricing model that profiles individuals cannot use the derogation |
| **Art. 13(1), 13(3)(b)(iv), (vii)** [R3] | B1 | Sufficient transparency to let deployers interpret output; instructions must state the **technical capability to provide information relevant to explain the output**, and **information to enable deployers to interpret the output** | Instructions-for-use pack; interpretation guide naming the explanation object and its limits | Fidelity + stability of the named object (§5.4); reviewer comprehension test | **Partly** — S1/S2 | Two different obligations: provider-side capability vs deployer-side interpretation |
| **Art. 13(3)(b)(ii), (v)** [R3] | B1 | Accuracy level and metrics; performance on specific groups "when appropriate" | Accuracy table; subgroup metrics | Subgroup calibration/error table | **Partly** — one sex field | No partner book; no postcode/name proxies |
| **Art. 14(4)(c), (d)** [R4] | B1 | A person can **correctly interpret** the output "taking into account, for example, the interpretation tools and methods available", and can override or stop it | Oversight design; who sees which explanation field; override and stop procedure | Override rate; comprehension study with handlers | **No** — needs people | No local measurement of explanation use exists |
| **Art. 27(1)** [R5] | B1, deployer duty | Deployers of Annex III **5(b) and 5(c)** systems must perform a fundamental-rights impact assessment before first use | FRIA record: affected groups, risks, mitigation, oversight, complaint mechanism | Subgroup error and calibration table; affected-group analysis | **Partly** — one protected field | Applies to a private life/health pricing insurer; not only public bodies |
| **Annex IV 1(a), 2(a), 2(g)** [R6] | B1 | Version identity; recourse to **third-party pre-trained systems** and how they were integrated; validation/testing procedures; metrics incl. **potentially discriminatory impacts**; **test logs dated and signed** | Model card + data card + validation report + signed test log, **each versioned** | Replay from pinned context; paired version test | **Yes** for version/replay; **partly** for discriminatory impacts | The "dated and signed" element is a process, not a file |
| **Annex IV 2(e)** [R6] | B1 | Technical documentation must include an **assessment of the human oversight measures needed**, including the technical measures to facilitate interpretation of outputs | Oversight assessment section mapping each explanation field to an oversight action | Does the reviewer use the field? (study) | **Design only** | This puts the explanation layer *inside* the Annex IV file, not in a separate deck |
| **Reg. (EU) 2026/1744** [R7] | B1, dates | Annex III high-risk duties apply from **2 December 2027**; Annex I from 2 August 2028 | Same file, with a date-stamped plan | None — a date | **Yes** as a calendar fact | Delay does not remove Solvency II / FCA duties that bite earlier |
| **EIOPA-BoS-25-360** [R8] | B2 | Clarifies the insurance-sector principles for AI governance and risk management; risk-based and proportionate; maps onto Solvency II, IDD, data protection | Governance-body minutes; model-inventory entry; outsourcing register; ORSA/model-risk file | Model-inventory risk tier; outsourcing chain documented | **Yes** as documents | Detailed principles read via prior-pass summaries, not the full Opinion |
| **PRA SS1/23** [R9] | B1\*, banks only | Five principles: identification/classification, governance, development/use, **independent validation**, risk mitigants; applies to "all types of models … whether developed in-house or externally (including vendor models), regardless of technology" | Model-risk policy with the TFM tiered; validation report by a party independent of the builder | Second-party replay from the pinned context | **Yes** — S4 is the artefact | Formally applies to UK banks/building societies/investment firms; insurers read it as shape |
| **Solvency II internal models** [R10] | B2 | Model change, documentation and validation expectations where the TFM enters an internal model or ORSA | Change-control record; validation report | Same replay + paired version delta | **Design only** | No TFM reserving/pricing internal-model evidence exists |
| **FCA Consumer Duty** [R11] | B1, UK | Outcomes: fair value, consumer understanding, consumer support | Customer-facing reason; complaint/override log | Readability and actionability of a reason | **No** — needs customers | Not a formula; an outcomes test an insurer must evidence |
| **NAIC AI Model Bulletin** [R12] | B4, state-adopted | Written **AI Systems Program**; board accountability; validation and bias testing; oversight of third-party AI | AI Systems Program file; third-party due-diligence record; bias-test log | Due-diligence checklist; subgroup tests | **Partly** | Bulletin text read via prior-pass snippet; model law, not law in itself |
| **ASOP 56** [R13] | B3 | Documentation of design, data, assumptions, limitations (technology-neutral) | Model documentation keyed to ASOP 56 §3.7 | Documentation completeness | **Yes** | Binds the actuary, not the firm; cheapest artefact to produce |
| **NIST AI RMF 1.0 / AI 600-1** [R14] | B5 | Map / measure / manage structure | Crosswalk from our artefacts to MEASURE / MANAGE | Maps to S1/S4 results | **Yes** as a crosswalk | Voluntary; a filing cabinet, not a test |
| **GDPR Art. 22** [R15] | B1 | Right not to be subject to a solely automated decision with legal or similarly significant effect; human intervention and contest | Contestability procedure; human-review record; plain-language reason | Does human review exist that can change the outcome? | **No** — organisational | "Solely automated" and "similarly significant" are case-specific judgments |

### 3.3 What the map changes against the prior synthesis

Five readings this pass tighten the earlier note:

1. **FRIA is not optional for a private life/health pricing insurer.** Art. 27(1) names
   "deployers of high-risk AI systems referred to in points 5(b) and (c) of Annex III" [R5]. The
   prior note carried this as snippet-only and cautioned that the deployer class might not include
   a private insurer; the article text answers it. 5(c) deployers are in scope.
2. **The profiler bar is absolute.** Art. 6(3) second subparagraph: an Annex III system "shall
   always be considered to be high-risk where the AI system performs profiling of natural
   persons" [R2]. A life/health model that prices individuals is a profiler; the derogation is
   unavailable, and the Art. 6(4) documentation is a finding, not an escape.
3. **The explanation layer is inside the Annex IV file.** Annex IV 2(e) requires an assessment of
   human oversight measures "including an assessment of the technical measures needed to facilitate
   the interpretation of the outputs" [R6]. That is a documentation obligation for the explanation
   layer itself, not just Art. 13 instructions.
4. **Art. 13 splits two obligations that are usually conflated.** 13(3)(b)(iv) is the provider's
   technical capability to give information relevant to explaining the output; 13(3)(b)(vii) is
   information enabling the deployer to interpret it [R3]. The toolkit can produce the first; the
   second is a deployment and training task. A report that only emits a vector satisfies neither.
5. **SS1/23 is a bank statement.** Its scope paragraph is explicit about UK-incorporated banks,
   building societies and PRA-designated investment firms [R9]. It remains the clearest public
   statement of what "independent validation" means, and insurers will be held to the same shape
   under Solvency II — but it is not the insurer obligation the prior note implied.

### 3.4 The map's holes

The rows where **no test exists** and no local asset can produce one are the honest gaps: Art. 14
(needs handlers), Art. 27 (one protected field), FCA Consumer Duty (needs customers), GDPR Art. 22
(organisational), NAIC bias log (one field). A map whose "empirical test" column is empty is a
reading list; the table above is only useful where the test column names something a second party
could run. Those five rows are the boundary of what this asset base can evidence.


---

## 4. Toolkit report schema and MVP

### 4.1 One evidence base, four projections

The report is a single JSON object, `assurance_report.v1`, with a required header, an evidence
ledger, and four rendered views. Every numeric field is an object of the form
`{value, unit, interval, n, test_id, status}`; a bare number is a schema violation because it
cannot be traced to a test. Every `test_id` resolves in the ledger to a run record with a model
version, dataset hash, context hash, seed, date and pass/fail.

The design rule: **no claim without a ledger row, no ledger row without a version and a hash.**

### 4.2 Schema

```
assurance_report.v1
├── report:        {id, created_utc, author, schema_version, status: draft|reviewed|signed}
├── model_identity {provider, family, version_requested, version_resolved, checkpoint_sha256,
│                   licence_name, licence_url, licence_hash, commercial_use: yes|no|unknown,
│                   weights_or_api, api_version_pinning: yes|no|unknown, training_data_provenance}
├── use:           {use_case, line_of_business, jurisdiction[], intended_use, prohibited_use[],
│                   tier: 0-3, ai_act_classification: {annex_iii_point|null, high_risk: yes|no,
│                   derogation: {invoked, basis, profiling_found}}, deployer_role, accountable_smf}
├── context:       {snapshot_id, sha256, n_train, n_query, split_rule, seed,
│                   preprocessing_version, feature_list, feature_hash, target_definition,
│                   excluded_fields[], leakage_checks[]}
├── timing:        {train_period, test_period, temporal_split: yes|no,
│                   context_hashes_by_fold[]}
├── global_effects:{object: context_loco|in_context_shapley|gam_head|kernel_weights,
│                   features: [{name, signed_effect, interval, rank, rank_interval,
│                              sign, block_id, coef_sign: pos|neg|na}],
│                   aggregation: mean|median,
│                   stability: {bootstrap_B, spearman_median, spearman_interval,
│                               topk_jaccard, chance_baseline, n},
│                   agreement_with_incumbent: {spearman, block_spearman, sign_concordance,
│                               topk_jaccard}, method_gap_vs_query_perm: {mad, n}}
├── local_record:  {decision_id, query_sha256, score, base_value, topk_effects[],
│                   sum_to_delta_residual, fidelity_curve: {deletion_auc, insertion_auc},
│                   counterfactual: {available, feature, from, to, delta}, ood_flag,
│                   ood_features[], review: {reviewer_id, reviewed_at, decision,
│                   override: yes|no, reason_code}, contest_route}
├── uncertainty:   {target_level, method: quantile|conformal|ensemble,
│                   coverage: {nominal, empirical, n, interval},
│                   calibration: {ece, brier, by_group[]},
│                   exchangeability_assumption, failure_mode_stated}
├── fairness:      {protected_fields[], proxies_tested[], 
│                   subgroup_metrics: [{group, n, ece, brier, tpr, fpr}],
│                   proxy_share_before_after: {feature, share_in, share_out},
│                   attribute_drop_flip: {group, flip_rate, interval},
│                   legal_basis, status: run|not_run|not_possible}
├── ood:           {feature_ranges[], query_out_of_range_share, score_gap_out_of_range,
│                   n, status}
├── validation:    {synthetic_ground_truth: {present, design, recovery_metric},
│                   incumbent_glm: {spec, same_folds: yes|no, comparison},
│                   paired_version: {from, to, delta, interval, n_folds},
│                   replay: {bit_exact: yes|no, n_runs, artifact_id}}
├── provenance:    {data_sources[], licences[], third_party_dependencies[],
│                   subcontracting_chain[], dpia_ref, fria_ref}
├── monitoring:    {change_triggers[], score_drift_metric, explanation_drift_metric,
│                   override_rate, complaint_rate, last_review, next_review, expiry_condition}
├── claim_boundary:{claims_allowed[], claims_prohibited[], conditions[], expiry,
│                   limits[]}
├── evidence_ledger: [{test_id, claim, artifact_path, sha256, model_version,
│                   dataset_sha256, run_id, executed_utc, result: pass|fail|not_run,
│                   reviewer}]
└── views:         {committee: ..., handler: ..., customer: ..., auditor: ...}
```

Field notes that matter for auditability:

- **`version_resolved` is separate from `version_requested`.** The repository's D2 record carries
  both, and the resolved value is `v2.5` while the request resolved through an `auto` path
  (`docs/analyses/data/d2_importance.csv`). A report that records only the request will overstate
  the era. The version is the checkpoint hash, not the friendlier name.
- **`context.sha256` is the object that makes the explanation replayable.** It covers the exact
  training rows (ordered), preprocessing, and feature list. Without it, "replay" is a promise.
- **`global_effects.object` is mandatory and enumerates the four objects.** It is the field that
  prevents the "SHAP" ambiguity of §1.2.
- **`fairness.status` has three values.** `not_possible` is a first-class outcome: no postcode,
  name or language field exists in any mounted dataset, so a UK-realistic proxy study is
  `not_possible`, not `pending`.
- **`claim_boundary` is generated, not written by hand.** It is derived from the ledger: a claim
  whose supporting test has `result: not_run` cannot appear in `claims_allowed`.
- **`expiry_condition` is explicit.** "Expires on any version change, context refresh, or
  portfolio-mix shift > the monitoring trigger" — evidence is time- and version-bound.

### 4.3 Minimum viable toolkit (MVP) vs advanced

| Capability | MVP | Advanced |
|---|---|---|
| **Identity and version** | Checkpoint hash, resolved version, licence text + hash, commercial_use flag | Provider version-pinning contract, deprecation notice, escrow |
| **Use and classification** | Use case, tier, Annex III determination, prohibited use | Art. 27 FRIA, DPIA cross-reference, SMF sign-off |
| **Global effects** | Context-LOCO or in-context Shapley with a bootstrap interval; signed table | GAM/kernel head; block-level aggregation; interaction attribution |
| **Local explanation** | Per-decision record: top-k signed effects, base value, sum-to-delta residual | Counterfactuals, prototypes, actionable reasons per reason code |
| **Fidelity** | Sum-to-delta residual; deletion/insertion curve | Faithfulness benchmark vs synthetic ground truth |
| **Stability** | Context-bootstrap rank interval; top-k Jaccard vs chance | Version-drift monitoring; collinearity-block analysis |
| **Replay** | Hash the context/version/seed; recompute one fold; bit-exact check | Independent second-party replay; signed artifact |
| **Uncertainty** | Nominal vs empirical coverage; ECE/Brier | Conditional coverage; conformal wrapper with exchangeability diagnostic |
| **OOD** | Per-feature out-of-range share; score gap | Extrapolation stress tests; OOD-triggered abstention |
| **Fairness** | Subgroup metrics where a protected field exists; attribute-drop flip | Proxy discrimination study; intersectional; UK proxy fields |
| **Monitoring** | Change triggers; version-change re-validation rule | Explanation drift; override-rate monitoring; complaint linkage |
| **Report** | JSON + committee one-pager + evidence ledger | Four rendered views; customer reason; auditor pack |

The MVP is deliberately **four capabilities, not twelve**: identity, a signed global effect, a
local record with a fidelity residual, and a replay check. Everything else is an extension that
adds evidence for a tier; none of it substitutes for those four. A toolkit that ships twelve
dashboards and cannot replay a score from a hashed context is not an assurance layer.

### 4.4 What makes it useful to a model-risk committee

The committee does not want a data-science demo. It wants five sentences and the ability to check
them. The one-pager is therefore structured as:

1. **What this is.** Model, version, use, tier, jurisdiction.
2. **What we can show.** Global signed effects with intervals, and whether the sign agrees with
   the incumbent.
3. **What we cannot show.** Local stability, fairness on realistic proxies, human-use evidence —
   each with the reason and the access required.
4. **What would change the answer.** The stop conditions (§5.3).
5. **What we are not claiming.** The claim boundary, verbatim.

The design principle from the prior synthesis holds: the committee's three questions are "show me
the effects", "can you reproduce this number", and "who is accountable". The report answers the
second with the ledger and the context hash, the third with the accountable SMF and role, and the
first with the signed effect table — or it says plainly that the first cannot be answered at the
tier requested. A report that answers only the first is a demo.

---

## 5. Acceptance and validation protocol

### 5.1 The three gates a TFM must pass before it can be a challenger, a component, or a primary engine

| Gate | Challenger (Tier 1) | Component (Tier 2) | Primary engine (Tier 3) |
|---|---|---|---|
| **G1 Object** | Named and defined | Named; both global and local | Named; provider documents it (Art. 13(3)(b)(iv)) |
| **G2 Fidelity** | Sum-to-delta computed | + sign concordance with GLM | + deletion/insertion curve; + synthetic ground-truth recovery |
| **G3 Stability** | — | Context-bootstrap interval excludes chance | + version-stable; + collinearity block handled |
| **G4 Replay** | Bit-exact from pinned context | + second-party replay | + provider version guarantee; + audit trail per run |
| **G5 Use** | — | Handler can interpret the local record | + comprehension study; + override route; + contest log |
| **Uncertainty** | — | Coverage reported | + coverage at target; + conditional coverage diagnostic |
| **Fairness** | — | Subgroup metrics where available | + proxy study on the real book; + legal sign-off |
| **Boundary** | Prohibited-use list | + expiry condition | + regulator-facing evidence pack |

Tier 1 (challenger) is legitimate with G1 and G4 only; the model is in shadow mode and nothing
acts on it. Tier 2 (component) requires the model to advise a human, so the local record must be
interpretable and calibrated. Tier 3 (primary engine) is the full file, and on today's evidence
no TFM reaches it: G2 and G3 have no measurement in the repository or the literature, G5 needs a
human study, and the licence is non-commercial.

### 5.2 What the empirical evidence must show (acceptance tests)

Pre-register these before looking at the data; the D5 lesson (sixty-six seeds reported +0.0054 ±
0.0033, five seeds had reported +0.0205 — `docs/experiments/diagnostics/d5_eudirectlapse_explanation.md`)
is that a handful of draws inflates an effect roughly four-fold.

| Test | Design | Pass condition | Evidence of record |
|---|---|---|---|
| **T1 — sign concordance** | Same folds, TFM attribution vs GLM coefficient; signed, standardized | Top-k concordance above chance; no top driver with the opposite sign | S2 (§5.4) |
| **T2 — fidelity** | Sum-to-delta residual; deletion/insertion | Residual < 1e-6 of score; deletion curve monotone | S1 |
| **T3 — context stability** | Bootstrap context B = 50 at fixed size; one fixed query set and seed per index | Bootstrap interval of median Spearman excludes chance; top-k Jaccard ≥ 2× chance | S1 |
| **T4 — replay** | Hash context, version, preprocessing, seed; recompute one fold | Bit-exact equality | S4 |
| **T5 — version delta** | Replay the pinned explanation/context; paired version delta on any remaining unpaired cells (residual §16 regression/count tier, or explanation-layer checks on existing §17–§20/§24–§25 arrays) | Delta above pre-registered floor = model change requiring re-validation | S4 |
| **T6 — coverage** | Nominal vs empirical coverage of quantiles; conformal wrapper | Empirical within 2 SE of nominal, or the failure is reported | S4 |
| **T7 — OOD** | Share of query rows outside context range; score gap there | OOD share reported per feature; flagged rows excluded or escalated | S4 |
| **T8 — subgroup** | Brier/ECE by sex; attribute-drop flip rate | Gap interval excludes zero at the 2% floor | S3 |
| **T9 — toolkit validation** | Synthetic ground-truth recovery; replay/hash checks; red-team proxy test; reviewer study | Recovers known effects; replay repeats; reviewer reads the record correctly | §5.2, §4.3, §5.4 |

### 5.3 Stop conditions and no-go claims

A **stop** is a hard gate, not a finding. A report with any stop cannot be issued at the tier.

| Stop | Why it stops |
|---|---|
| **Licence does not permit commercial use** | Weights v2.5–v3.5 are non-commercial, derivatives inherit (`tfm_benchmarking_finetuning`, `paper/manuscript/4.3-discussion-practice.tex`) — research evidence, not deployment |
| **Replay not bit-exact** | Score cannot be reproduced; independent validation impossible |
| **Version not pinned** | The number is not an explanation of any deployed model |
| **Sign disagreement on a top driver** | An attribution with the opposite sign to the GLM coefficient is an actuarially reportable event, not a footnote |
| **`not_possible` fairness fields left blank** | A blank field reads as "passed"; the schema requires `not_possible` plus a reason |
| **Context hash absent** | The explanation is a property of an unrecorded sample |
| **Claim boundary missing** | The report cannot be read without knowing what it does not say |

The no-go claim list, carried from the prior note and tightened:

- "TFM explanations are stable" — the hypothesis T3 tests; not established.
- "TFM explanations are more stable / less stable than a GLM's" — no comparison exists.
- "TFM attributions agree with the GLM" — the 0.54 Jaccard is v2.5, query-permutation, and
  partly collinearity; it is not a signed concordance.
- "The explanation layer is compliant" — no regulator has accepted it.
- "The model is fair" — one sex field, no realistic proxy.
- "The toolkit is validated" — until T9 runs, the toolkit is a proposal.

### 5.4 The three studies that would make this real

**S1 — Context-stability and fidelity (the paper).**
*Falsifiable question:* for a pinned TFM on one portfolio, does the attribution survive (i)
context resampling, (ii) a collinear block, and (iii) a query shift — and does context-LOCO agree
with query-permutation? *Data:* `eudirectlapse` (23,060 rows, 18 features, 12.8% lapse — repo
`data/README.md`), `spanish_motor_freq` as a flagged replication. *Model:* `v3_default`, checkpoint
hash recorded; logistic GLM on the same folds. *Method:* B = 50 context bootstraps at 1,500 rows;
four objects held distinct (context-LOCO, query-permutation, in-context Shapley with a
pre-registered permutation budget, GLM coefficient); report between-bootstrap variance, not one
draw. *Metrics:* rank stability (Spearman), top-k Jaccard against the chance baseline, sum-to-delta,
deletion/insertion. *Cost:* 1–3 CPU-days, $0 (1,500-row fit 46 s on MPS; 21 s at v2.5 — D5 §1).
*Expected claim:* "the first measurement of in-context attribution stability and fidelity for a
TFM on an insurance portfolio". *No-go:* bootstrap interval does not separate from chance and the
MDE cannot be tightened within a CPU-week; or the checkpoint cannot be loaded reproducibly.

**S2 — Signed agreement with the incumbent GLM (the cheapest; reuse).**
*Falsifiable question:* on one portfolio, do the TFM's and the GLM's effects agree in sign and
rank, and does any disagreement concentrate in the collinear block? *Data:* the 405-row
`d2_importance.csv` regenerated at v3 on the fixed 2,000-row set; `prem_final`–`prem_pure` r =
0.991, max VIF 92.8 is the block definition, pre-registered from the correlation matrix. *Metrics:*
Spearman, top-ten Jaccard vs chance, block-level Spearman, signed top-feature table. *Cost:* 1–2
days, $0. *Expected claim:* a signed, block-aware comparison showing whether the reported
disagreement is a collinearity artefact. *No-go:* coefficients are per one-hot level and not
comparable without standardization.

**S4 — Replay, version drift and OOD: the governance file as a tested artefact.**
*Falsifiable question:* can a score be replayed exactly from a pinned context and version; does a
version bump move scores beyond a floor; do the model's intervals cover? *Data:* `test_index.npy`
mappings; the per-fold arrays behind the version tables. Paired version tests already exist for
`eudirectlapse` (§17, extended §17.9), the three Tier 3 calibration datasets (§18–§20), the four
frontier datasets (§24) and the four regression cells re-tested on v4 (§25); the residual unpaired
cells are §16's regression/count tier outside `bemtl97_amount` seed 42, whose `v3_default` per-fold
predictions are absent — `docs/experiments/frontier-benchmark/tabpfn_vs_gbdt_baselines_finetuning.md`
(§16.6, §17–§20, §24–§25). *Metrics:* bit-equality, paired per-fold delta, OOD range share,
coverage table. *Cost:* 2–3 days for replay/hash/OOD/coverage on existing arrays ($0); the residual
§16 paired cells need their absent `v3_default` predictions generated, a paid API run (or local
fit) not authorised here. *Expected claim:* "a replay and drift harness turning four governance
assertions into pass/fail evidence, completing the residual paired cells rather than claiming the
first version test". *No-go:* arrays not byte-intact or the index join fails.

These are the same three the discovery note proposed. Its headline table ranks S1 first, while its
§5.1 execution sequence puts **S2 first (one day), S1 as the paper, S4 as the governance section**;
this note follows that execution order. What this note adds is the acceptance framing: S2 is the
first row of the obligation map that can be closed with a measured test (Annex IV 2(g), "metrics …
potentially discriminatory impacts" and the Art. 13 accuracy statement both need a comparison, not a
claim), S4 is the only row that can produce a *replayable* artefact, and S1 is the only evidence
that answers the Art. 14 question the AI Act actually asks — whether the interpretation tools let a
person correctly interpret the output.


---

## 6. Feasibility, claim boundaries, missing access and sources

### 6.1 What would be a genuine contribution, and what is a literature review in a toolkit's clothes

Three shapes are open, and only one is credible on this asset base.

**Credible now — an empirical validation study.** S1 + S2 + S4 on one pinned version and one named
portfolio. The contribution is a *finding about model behaviour*: whether the explanation a
model-risk committee would receive is a property of the sampled context, and whether the TFM's
signed story matches the incumbent's. The literature names this exact silence (no published study
measures TFM explanation stability on insurance data, or compares its attribution with a GLM's on
the same portfolio — `docs/shared/tfm_insurance_literature_frontier.md` §5). A measured null is a
contribution; the D5 note is the model for how to report one.

**Credible as a companion — a benchmark of governance properties.** S4's replay hash, paired
version test and OOD range flag, run as a pass/fail harness. It is a *tested artefact*, not an
assurance framework.

**Not credible now — an assurance framework as the headline.** A framework with no measured
component is a literature review wearing a toolkit's clothes. That is the charge the discovery
note already made and it holds: the MVP in §4.3 is a proposal, and §5.4 is what would make it
evidence. The honest title of the present document is "acceptance criteria and a protocol", not
"a validated assurance layer".

The test for which one you are writing: **can a second party rerun a command and get your number?**
If yes, it is evidence. If no, it is an argument with citations. The report schema is designed so
that this test is visible on the page: every claim has a ledger row, and a ledger row with
`result: not_run` cannot support a claim.

### 6.2 Explicit no-go / claim-boundary list

| No-go claim | Why | What to say instead |
|---|---|---|
| "TFM explanations are stable / unstable" | S1 has not run; the only number is 0.54 on a different object | "Stability is the hypothesis under test; no measurement exists" |
| "The TFM agrees with the GLM" | 0.54 Jaccard is v2.5, query-permutation, partly collinearity | "Unsigned, unblocked, and at a different version" |
| "The toolkit is validated" | No synthetic ground-truth, replay or reviewer study has run | "The acceptance protocol is specified; the evidence is the next step" |
| "Compliant with the AI Act" | Conformity is a legal process; the Art. 14 human-use evidence cannot be produced locally | "Mapped to the obligations; five rows need human or partner evidence" |
| "Fair on protected attributes" | One sex field; no postcode/name/language field exists | "A subgroup measurement on one field; a proxy study needs partner data" |
| "Suitable as a primary engine" | G2, G3, G5 unmet; licence non-commercial | "Tier 1 challenger at most" |
| "Version-stable" | Paired version tests exist for §17–§20/§24–§25, but explanation-layer replay/drift and the residual §16 cells are unpaired | "Version pinning is required; drift is measured only where a pair exists, and no explanation-layer drift evidence exists" |
| "The 1–22% release move" | Repo prior, not a paired finding | Quote as a prior, not a result |
| "A UK proxy-discrimination study" | No such field in any mounted dataset | Report as an access requirement |

### 6.3 Missing access

| Missing | What it blocks | What it would unlock |
|---|---|---|
| **A licensed/partner portfolio with a realistic proxy field** (postcode band, language, channel) + a protected attribute | A UK/EU-relevant fairness study; the Art. 27 affected-group analysis | S3 upgraded from one sex field to a real proxy analysis |
| **Provider cooperation: pinned version, frozen context, weights or an audited API** | Reproducible inference; the "third-party API opacity" claim stays an assertion | G4 at Tier 2/3; Annex IV 2(a) recourse record |
| **A regulator / auditor conversation** (PRA model-risk, EIOPA, a state DOI) | No published acceptance criterion exists for an explanation artefact | The one thing that would tell us which report fields are actually read |
| **A second CPU-viable model family** | One-model results are not a comparison; TabICL v2 needs a GPU (14.4 min for 32,643 rows from a 1,000-row context; ≥25k contexts SIGKILL — repo `docs/experiments/tabarena/cpu_model_feasibility.md`) | A governance-property benchmark across versions and families |
| **Human handlers / customers** | Art. 14 comprehension, override rate, FCA reason readability | G5 at any tier |
| **A life/health or reserving book** | The two use cases where the obligation is heaviest | The only test that matters for Annex III 5(c) |

### 6.4 Feasibility verdict

The definition of sufficiency in §1 is deliverable as a **report schema and protocol today** and
as **evidence for a Tier 1 challenger** after roughly a week of CPU work (S2 one day, S1 one to
three days, S4 two to three days; all $0). It is not deliverable as **evidence for a Tier 2
component** until fairness and human-use evidence exist, and not deliverable as **a Tier 3
primary engine** without a partner book, a licence, and a regulator conversation. The single
highest-value next action is S2 — it is one day, it reuses committed evidence, and it closes the
first row of the obligation map with a measured test rather than a claim. The single most
important thing not to do is to describe the schema in §4 as an assurance framework before S1
and S4 supply a measured component.

---

## 7. Source list

### 7.1 External sources (this pass)

| # | Source | Identifier / URL | Label | Used for |
|---|---|---|---|---|
| R1 | EU AI Act, Annex III (high-risk list; point 5(c) insurance) | [AI Act Service Desk](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3) | **verified (primary)** | 5(c) scope: life/health, natural persons, risk assessment and pricing |
| R2 | EU AI Act, Article 6 (classification, derogation, profiling) | [Art. 6](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-6) | **verified (primary)** | 6(3) derogation; 6(4) documentation; absolute profiler bar |
| R3 | EU AI Act, Article 13 (transparency, instructions for use) | [Art. 13](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-13) | **verified (primary)** | 13(1); 13(3)(b)(ii),(iv),(v),(vii) |
| R4 | EU AI Act, Article 14 (human oversight) | [Art. 14](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-14) | **verified (primary)** | 14(4)(c) "correctly interpret"; 14(4)(d) override; 14(4)(e) stop |
| R5 | EU AI Act, Article 27 (FRIA) | [Art. 27](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-27) | **verified (primary)** | 27(1) applies to 5(b) and 5(c) deployers |
| R6 | EU AI Act, Annex IV (technical documentation) | [Annex IV](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-4) | **verified (primary)** | 1(a) version identity; 2(a) third-party recourse; 2(e) oversight assessment; 2(g) validation incl. discriminatory impacts, dated/signed logs |
| R7 | Regulation (EU) 2026/1744 — Digital Omnibus on AI | [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng) | **verified (primary)** | Annex III duties to 2 December 2027 (recital; article text on file) |
| R8 | EIOPA Opinion on AI governance and risk management (EIOPA-BoS-25-360, 6 Aug 2025) | [EIOPA](https://www.eiopa.europa.eu/publications/opinion-artificial-intelligence-governance-and-risk-management_en) | **verified (primary)** for scope/date; detail **verified (snippet)** | Risk-based, proportionate; maps onto Solvency II / IDD / data protection |
| R9 | PRA SS1/23 — Model risk management principles for banks | [PRA](https://www.bankofengland.co.uk/prudential-regulation/publication/2023/may/model-risk-management-principles-for-banks-ss) | **verified (primary)** | Five principles; all model types incl. vendor; scope is banks/building societies/investment firms |
| R10 | PRA internal models index (Solvency II model change) | [PRA](https://www.bankofengland.co.uk/prudential-regulation/prudential-and-resolution-policy-index/insurance/internal-models) | **verified (snippet)** | Internal-model change control as the operative route |
| R11 | FCA Consumer Duty | [FCA](https://www.fca.org.uk/firms/consumer-duty) | **verified (primary)** | Fair value, consumer understanding, consumer support — outcomes, not a formula |
| R12 | NAIC Model Bulletin "Use of AI Systems by Insurers" (4 Dec 2023) + adoption map | [NAIC map](https://content.naic.org/sites/default/files/cmte-h-big-data-artificial-intelligence-wg-map-ai-model-bulletin.pdf) | **verified (primary)** for map; bulletin content **verified (snippet)**, adopted PDF did not resolve this pass | AI Systems Program; board accountability; bias testing; third-party oversight |
| R13 | ASOP No. 56, Modeling | [ASB](https://www.actuarialstandardsboard.org/asops/modeling-3/) | **verified (primary)** | Documentation §3.7; technology-neutral |
| R14 | NIST AI RMF 1.0 / AI 600-1 | [NIST](https://www.nist.gov/itl/ai-risk-management-framework) | **verified (primary)** (prior pass) | Map/measure/manage crosswalk |
| R15 | GDPR Article 22 | [gdpr-info.eu](https://gdpr-info.eu/art-22-gdpr/) | **verified (snippet)** | Solely automated decisions; human intervention; contest |
| R16 | Interpretable Machine Learning for TabPFN (Rundel et al.) | [arXiv:2403.10923](https://arxiv.org/abs/2403.10923) | **verified (abstract, this pass)** | In-context Shapley avoids approximate retraining; LOCO feasible; `tabpfn_iml` |
| R17 | Stability Bands for Feature Attribution (Delbianco, 2026) | [arXiv:2611.25238](https://arxiv.org/abs/2611.25238) | **verified (abstract, this pass)** | Coalitional stability bands; a possible second metric for S1 |
| R18 | Prior Labs interpretability documentation | [docs.priorlabs.ai](https://docs.priorlabs.ai/capabilities/interpretability) | **vendor** (prior pass) | shapiq / PDP / ICE tooling — first-party claim, not replicated |
| R19 | GAMformer | [arXiv:2410.04560](https://arxiv.org/abs/2410.04560) | **verified (snippet)** (prior pass) | Architectural-head route named in §1.4 |
| R20 | KernelICL | [arXiv:2602.02162](https://arxiv.org/abs/2602.02162) | **verified (snippet)** (prior pass) | Retrieval/context-row attribution route named in §1.4 |

### 7.2 Local sources (mounted repositories)

| # | File | Cited for |
|---|---|---|
| L1 | `docs/experiments/diagnostics/d5_eudirectlapse_explanation.md` | 0.54 Jaccard context; r = 0.991; VIF 92.8; five-seed +0.0205 vs 66-seed +0.0054 ± 0.0033; 1,500-row fit 46 s MPS / 21 s v2.5; v2.5 overstated the gap |
| L2 | `docs/plans/d2-feature-importance.md` | D2 design: permutation on held-out rows, not refits; 2,000-row cap |
| L3 | `docs/analyses/data/d2_importance.csv` | `model_resolved_version: v2.5`; 405 rows; `model_version_requested` vs resolved |
| L4 | `data/README.md` | `eudirectlapse` 23,060 rows, 18 features, 12.8% lapse; licences (CASdatasets GPL ≥ 2; Spanish unverified) |
| L5 | `paper/manuscript/4.3-discussion-practice.tex` (in the `tfm_benchmarking_finetuning` repository) | "The archive contains no explainability, fairness or regulatory assessment" |
| L6 | `paper/manuscript/4.4-discussion-limitations.tex` (in the `tfm_benchmarking_finetuning` repository) | Fairness analysis on protected attributes named as future work |
| L7 | `tabpfn-reserving` repository, readiness note | Coverage on 464 reserving triangles: Mack 74.6/79.3 vs model 78.0/84.7 at 90/95; a template, not a policy-level result |
| L8 | `docs/experiments/frontier-benchmark/tabpfn_vs_gbdt_baselines_finetuning.md` §16.6, §17–§20, §24–§25 | §16 regression/count paired test remains unpaired outside `bemtl97_amount` seed 42; paired v3→v3.5/v4 tests exist in §17–§20/§24–§25 |
| L9 | `docs/shared/tfm_insurance_literature_frontier.md` §5 | "No published study measures explanation stability for a TFM on insurance data" |
| L10 | `docs/experiments/tabarena/cpu_model_feasibility.md` | TabICL v2: 14.4 min for 32,643 rows from a 1,000-row context; ≥25k contexts SIGKILL on 8 GB |
| L11 | `docs/analyses/data/README.md` | `model_resolved_version` column; why the resolved value matters |

### 7.3 Source labels

**verified (primary)** — official page fetched and the claim read there. **verified
(abstract/snippet)** — identifier resolved and the claim read in a returned abstract or snippet.
**vendor** — first-party claim about its own model, not independently replicated. **unverified**
— lead only. **repo** — a mounted repository file, not an external verification; numbers from it
name the file and the model era.

### 7.4 What this pass did not verify

- The **NAIC bulletin full text** — the PDF did not resolve; the AI Systems Program elements
  remain prior-pass snippet. Quote no clause number without re-fetching from NAIC.
- The **EIOPA Opinion's detailed principles** — existence, scope and date verified; the principle
  list was read through prior-pass summaries. Quote a principle only against EIOPA-BoS-25-360
  itself.
- **Colorado's AI insurance regulation** — unverified, not used.
- **TabPFN-4 and Kumo Tabular licence/hosting status** — from the prior landscape pass; re-check
  current terms before relying on them.
- **The "1–22% release move"** — a repository prior, not a paired finding; the paired tests now
  exist in the per-dataset sections named above, but the §16 cells outside `bemtl97_amount` seed 42
  remain unpaired, so quote only the same-day pairs and not a release-move magnitude.

---

*Prepared 14 December 2026. No new measurement is reported; every local number names its file and
model era. The acceptance protocol in §5 and the studies in §5.4 are proposals, not results.*
