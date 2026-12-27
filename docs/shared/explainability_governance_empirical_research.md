# Empirical explainability and governance for TFMs in insurance — candidate studies

> **Status:** proposed — discovery note, 14 December 2026; reviewed and amended 2026-12-27 (#783).
> Builds past the prior governance synthesis with a bounded web pass and a targeted re-read of the
> local evidence. No new measurement is reported: every number below is either a local result with
> its file named, or an external claim with a label.
>
> **Labels.** External: **verified (primary/full text)** — source page fetched and the claim read
> there; **verified (abstract/snippet)** — identifier resolved and claim read in returned abstract
> or snippet, body not read; **vendor** — first-party claim, not replicated; **unverified** — lead
> only. Local: **repo** — a file in a mounted repository, cited as `[L#]`. Sources are numbered
> `[R#]` in §6.1 and `[L#]` in §6.2.
>
> **Scope of the web pass this session:** six searches and four fetches
> ([R1], [R2], [R3], plus the announced Annex IV page); prior-synthesis sources are marked
> "prior pass" and were not re-fetched.

---

## 1. Executive answer — the best empirical research bets

**The single most ownable study is about the context, not the model.** A TFM's deployed mechanism is
the in-context sample; its explanation is therefore a *statement about a particular context*. The
repository has never measured what happens to that statement when the context is resampled, made
collinear, or shifted — and the one importance measurement it does have (D2) is permutation
importance on held-out rows with the context held intact [L2], which is not the LOCO/exact-retraining
object the literature advertises [R1]. That gap is specific, falsifiable, CPU-affordable, and no
published insurance study covers it.

Ranked, the four candidates are:

| # | Study | Question | Why it is the bet | Cost |
|---|---|---|---|---|
| 1 | **S1 — context-stability and fidelity** | Does a TFM's attribution survive resampling of the context it is computed from? | First measurement on insurance data; distinguishes context-LOCO from permutation importance; uses only local data and a local checkpoint | 1–3 CPU-days, $0 |
| 2 | **S2 — TFM vs GLM agreement** | Does the TFM tell the same *signed* risk story as the incumbent GLM on the same portfolio? | Cheapest study we have: builds directly on the 405-row D2 table [L3]; turns the 0.54 Jaccard into an explained result rather than a reported one | 1–2 days, $0 |
| 3 | **S4 — replay, drift and OOD flags** | Can a score be replayed from a pinned context, and does a version bump move it? | The governance file as a *tested* artefact, not a checklist; pairs with the existing §17–§20/§24–§25 paired tests and reserving coverage evidence [L6]; residual §16 cells need absent `v3_default` predictions | 2–3 days; existing-array checks $0, residual predictions need separate approval |
| 4 | **S3 — proxy reliance on the one protected attribute** | Does dropping gender change the TFM's use of proxies, and more than the GLM's? | Possible only on `eudirectlapse`/`uslapseagent`; cannot be a UK postcode/name study | 1–2 days, $0 |

**The one thing to stop saying.** "The toolkit exists; the acceptance evidence does not" is still
true after this pass. The nearest external empirical study is a *non-insurance* fairness benchmark of
TabPFN, whose own finding is that fairness improvements are "moderate and inconsistent" [R2] — so it
does not close the insurance gap, and it is the strongest reason to run S1/S2 before claiming
anything about explanation quality.

**The recommendation.** Run S2 first (one day, reuses committed evidence), then S1 as the paper,
with S4 as a second section and S3 as a limited, explicitly caveated arm. Do *not* frame the paper
as an assurance framework: a framework with no measured component is a literature review. The
publishable object is an empirical validation study of explanation stability and agreement for one
pinned model version on one named portfolio.

---

## 2. What the prior synthesis established vs what remains unevidenced

**Established (argument grounded in primary sources, not a finding about TFM behaviour).** The prior
synthesis established: the method families and their mechanisms — exact-retraining Shapley and LOCO
are feasible because removing a feature is an edit to the context, not a refit [R1]; GAM and kernel
heads exist as transparent architectures [R15], [R19]; zero-shot attribution and vendor tooling
exist [R16], [R18]; conformal wrappers exist [R17]; the licensing and availability landscape; and the
regulatory map — AI Act Annex III 5(c) names life/health natural-person pricing as high-risk [R4],
the high-risk application date moved to **2 December 2027** under Reg. (EU) 2026/1744 [R5], and
EIOPA, PRA, FCA, NAIC, ASB, NIST and GDPR Art. 22 each add a requirement. It also recorded, from
the archive, that **the paper contains no explainability, fairness or regulatory assessment** [L5,
verbatim: "The archive contains no explainability, fairness or regulatory assessment; those would be
argument, not findings"].

**Established by measurement in the repository (small, and narrower than it looks).**

- **D2** ran permutation importance (shuffle a held-out column, re-score) for TabPFN / GLM / LGBM on
  a fixed 2,000-row subsample per anchor and reported a top-ten Jaccard of **0.54** between TabPFN
  and the GLM on `eudirectlapse` [L1, §2; L2]. Two qualifications are load-bearing: the run used
  **v2.5** (the package's `auto` resolves to a v2.5 checkpoint), not v3 or v3.5 [L3, `model_resolved_version`],
  and the design says explicitly "**Permutation importance on held-out rows, not refits** … a refit
  per feature would be features × repeats context preparations" [L2]. So the one existing
  "explanation" is a *prediction-sensitivity* measure, not LOCO.
- **The 0.54 is partly a collinearity artefact.** On the same 23,060 rows the premium block is one
  column to three decimals: `prem_final`–`prem_pure` correlation **0.991**, max VIF **92.8**,
  feature:row ratio 0.0027, 18 features (9 numeric, 9 categorical), 63 columns after one-hot,
  target entropy 0.552 bits [L1, §2]. A permutation importance that splits credit between two
  0.99-correlated columns has not found two different risk drivers.
- **D5 is a power lesson, not an explanation result.** Sixty-six seeds of the diagnostic at a
  2,000-row cap put the linear-vs-TabPFN gap at +0.0054 ± 0.0033, 95% interval [−0.0012, +0.0120],
  TabPFN ahead on 29/66 seeds; the five-seed run had reported +0.0205, roughly four-fold inflated
  [L1, §4]. Any explanation-stability design that reports a handful of draws will repeat that error.
- **The commentary on the 0.54 has already been corrected once**: #651 notes that a Jaccard of 0.54
  and a Jaccard of 0.11 are not on comparable scales because Jaccard depends on how many features
  there were to overlap, and the figure must be read against the chance-overlap baseline [L10].

**Unevidenced — the list this brief is about.** None of the following is measured in any mounted
repository, and none was found in the literature pass:

1. **Explanation stability** of a TFM under context bootstrap, collinearity, or distribution shift.
2. **Explanation fidelity** — whether the attribution is faithful to the model (deletion/insertion
   behaviour, sum-to-delta), rather than merely computable.
3. **Agreement with the incumbent** — signed comparison of TFM attribution with GLM coefficients on
   one portfolio; the frontier note names this silence [L7, §5].
4. **Context reproducibility** — whether a score can be replayed from a context snapshot and a
   pinned version; no measurement exists.
5. **Version-bound behaviour** — paired version tests exist for the datasets in §17–§20/§24–§25,
   while the §16 regression/count cells outside `bemtl97_amount` seed 42 remain unpaired
   (`v3_default` per-fold predictions absent) [L8, §16.6, §17–§20, §24–§25].
6. **OOD flagging and conditional coverage** for TFM intervals on insurance data; the one coverage
   measurement is in reserving, on triangles not policies [L6].
7. **Subgroup calibration and proxy reliance** — no protected-attribute analysis exists in the
   archive [L5]; D2 is a whole-sample ranking, not a subgroup object.
8. **Explanation drift** and **contestability** — no artefact or measurement.
9. **Reserving attribution** — no TFM reserving evaluation at all, only interval coverage [L6].
10. **What a regulator or auditor accepted** — nothing found; not a computable question on this asset
    base without a conversation.

**The methodological point the prior synthesis blurred.** It treats "in-context Shapley/LOCO is
exact" and "the repository measured a 0.54 Jaccard" as if they answered one question. They do not:
LOCO edits the *context* (cheap in an in-context model, and the deployed object), while D2 edited
the *held-out query* (a different object, and what a conventional permutation importance measures).
Separating these two is the first experiment in S1 and one of its publishable contributions.

---

## 3. Candidate studies

Each is written as a pre-registration sketch: question, units, model, method, metric and decision
rule, cost, licence/data constraint, strongest realistic claim, no-go. All four use local CPU and
committed data; none needs a paid API.

### S1 — Context-stability and fidelity of TFM attributions (the paper)

**Falsifiable question.** For a pinned TFM on one insurance portfolio, does the attribution of a
feature survive (i) resampling the context the prediction is computed from, (ii) a collinear block
of features, and (iii) a shift in the query distribution — and does context-LOCO agree with the
query-permutation importance that D2 measured? The null is that the attribution is a property of
the model, so it should be stable across contexts.

**Units, data, models.** `eudirectlapse` (23,060 rows, 18 features, 12.8% lapse) and
`spanish_motor_freq` (53,502 rows, 21 columns, 11.1% claims > 0) [L4], with D2's 2,000-row working
set for cost control [L2]. Model: `v3_default` local checkpoint (tabpfn 8.5.0, 212 MB, sha256
recorded), with a `logisticglm` comparator on the same folds. **Version pin is the claim, not a
detail**: the only existing importance table is v2.5 [L3].

**Method.** Four attribution objects per fit, held distinct:
1. **context-LOCO** — remove one feature *from the context rows*, leaving the refitted model's
   weight vector alone (an in-context edit, the deployed object) [R1];
2. **query-permutation** — D2's object: shuffle one column of the held-out query [L2];
3. **in-context Shapley** — marginal contribution over a bounded permutation sample (exact over
   18 features is 2^18 coalitions, so a pre-registered permutation budget, not all subsets);
4. **GLM coefficient** — the incumbent's signed parameter, standardised for comparability.
Bootstrap the context **B = 50** times at the fixed context size (start 1,500 rows; revisit only if
power fails), with one fixed query set and one fixed seed per bootstrap index. Report the between-
bootstrap variance of the importance vector, not one draw.

**Primary metric and decision rule (pre-registered).** *Rank stability* — Spearman of the global
importance vector across bootstraps, and top-ten Jaccard against the **chance-overlap** baseline,
not against 0 [L10]. *Fidelity* — sum-to-delta error and a deletion/insertion curve on the query
set. *Method gap* — mean absolute difference between context-LOCO and query-permutation on the same
fit. Rule: stability is **established** only if the bootstrap interval of the median Spearman
excludes the chance baseline and the top-ten Jaccard exceeds chance by ≥ 2×; otherwise the finding
is "TFM attribution is not stable at this context size", which is itself the publishable result.
A *verdict is inconclusive*, not positive, if the MDE exceeds the floor — the D5 lesson: five
seeds reported +0.0205, sixty-six reported +0.0054 [L1, §4].

**Cost and feasibility.** One 1,500-row fit on CPU is 46 s on MPS, 21 s at v2.5 [L1, §1]; the D2
measurement A puts one 500-row prediction call at 27.7 s and ten stacked calls at 84.6 s [L2].
B = 50 × (1 + 18 features) calls at ~30 s is roughly 8–10 CPU-hours plus fitting — one working
day on the 8 GB M1, $0. Hosted v3.5 is available but not needed.

**Licence / data constraints.** Data: `eudirectlapse` and `freMTPL2*` are CASdatasets under GPL (≥ 2)
at package level [L4]; Spanish has **unverified** provenance and licence [L4] — use it only with the
unverified status stated in every table. Model weights are **non-commercial** (v2.5–v3.5), so the
result is research evidence, not a deployment; derivatives inherit. No personal data leaves the box.

**Strongest realistic claim.** "The first measurement of in-context attribution stability and
fidelity for a tabular foundation model on an insurance portfolio, showing that the explanation a
model-risk committee would receive is a property of the sampled context; and a demonstration that
context-LOCO and query-permutation measure different objects." Not: "TFM explanations are stable",
not "unstable" before the interval is computed.

**What makes it a no-go.** The bootstrap interval on Spearman does not separate from the chance
baseline and the MDE cannot be tightened within a CPU-week (then the honest output is a null with a
power statement, not a paper); or the v3 checkpoint cannot be loaded reproducibly; or the London
context (1,500 rows) is too small for stable ranks by construction and the full 23,060-row fit is
hours per fit [L1, §6].

---

### S2 — Does the TFM tell the same signed risk story as the GLM? (the cheapest, sits under S1)

**Falsifiable question.** On one portfolio, do the TFM's attributions and the GLM's coefficients
agree in **sign and rank**; and does any disagreement concentrate in the collinear block rather than
in the risk drivers? Null: agreement is uniform across the feature set.

**Units, data, models.** The same two portfolios; the 405-row D2 importance table [L3] as the
starting object, regenerated at v3 on the fixed 2,000-row set. GLM: the benchmark's `logisticglm`,
unpenalised with the convergence budget raised [L2]. Model version: `v3_default`; the existing table
is v2.5 and must be relabelled before comparison.

**Method.** Compute three agreements on the same fit: (a) Spearman over all features; (b) top-ten
Jaccard against chance [L10]; (c) **block-level** agreement where a block is a set of features with
|r| > 0.9 — the premium block on `eudirectlapse` has `prem_final`–`prem_pure` r = 0.991 and max VIF
92.8 [L1, §2] — summing importance inside the block before ranking.

**Decision rule.** The prior reading is that the 0.54 is partly a collinearity artefact [L1, §2].
Falsify or confirm: if block-level Spearman ≥ 0.8 and within-block rank agreement is no better than
chance, the disagreement is a collinearity artefact and the paper says so; if block-level agreement
is low, the TFM and the GLM genuinely rank risk differently and the deployment question changes.
Report the signed coefficient alongside the attribution for every top feature: an attribution with
the opposite sign to the GLM coefficient is an actuarially reportable event.

**Cost.** 1–2 days; a re-fit of three families on a 2,000-row subsample is about 45 minutes of CPU
with `coil2000` dominating at 85 features [L2], and it was already run once at v2.5.

**Licence / data constraints.** Same as S1. The Spanish block is unverified, so pre-register
`eudirectlapse` as the primary and Spanish as a replication with its status flagged.

**Strongest realistic claim.** "A signed, block-aware comparison of TFM attribution with GLM
coefficients on identical folds, showing whether the reported disagreement is a collinearity
artefact — the comparison the insurance literature names as future work" [L7, §5].

**No-go.** The values are not comparable without standardisation across a 63-column one-hot design
[a GLM coefficient is per level]; if the block definition is contested, pre-register it from the
correlation matrix before looking at importance.

---

### S3 — Proxy reliance and subgroup calibration on the one protected attribute the data contains

**Falsifiable question.** On `eudirectlapse` and `uslapseagent`, does removing an explicitly
protected attribute change the TFM's reliance on correlated proxies more than it changes the GLM's,
and are subgroup calibration gaps larger for the TFM? Null: the attribute removal has the same
effect on both models.

**Units, data, models.** `eudirectlapse` carries `polholder_gender` (Male/Female) and proxies
(vehicle region, policy/vehicle age, premium block) [L9]; `uslapseagent` carries `gender` [L11].
These are the only protected-attribute fields in the archive; there is **no postcode, name or
language field**, and no UK book. Models: v3_default TFM and the logistic GLM on identical folds.

**Method.** Two arms per model: attribute included, attribute dropped. Measure (a) attribution share
of the proxies and of the attribute; (b) subgroup calibration (Brier, ECE by sex) and the size of
the gap; (c) the change in the score distribution for the protected group when the attribute is
dropped — a "flip" rate; (d) the same for the GLM. The comparison is the *difference-in-difference*:
does the TFM lose more subgroup calibration than the GLM when the attribute is removed?

**Decision rule.** A gap is reportable only if the paired bootstrap interval over folds excludes
zero at a pre-registered floor (use the repository's 2% floor convention); equality is not claimed
from a wide interval.

**Cost.** 1–2 days, $0; two datasets × two models × two arms.

**Licence / data constraints and honest limit.** The legal question is jurisdiction-specific — EU
gender-neutral pricing derives from the Gender Directive as interpreted in *Test-Achats*, and UK
practice differs — but **no primary legal text for that was fetched this session**, so it is marked
**unverified** and must not be quoted as a requirement. What can be said without it: the archive
holds one sex field on one portfolio, so this is a *demonstration of the measurement*, not a fairness
finding about a UK book.

**Strongest realistic claim.** "A pre-registered subgroup-calibration and proxy-reliance comparison
of a TFM and a GLM on the only protected attribute available, with the data's limits stated." It
cannot support a claim about postcode, name or language proxies.

**No-go.** If subgroup counts are too small for an interval to exclude zero at the floor; or if the
licence of the Spanish portfolio (unverified) blocks publishing its subgroup cells.

---

### S4 — Replay, version drift and OOD flags: the governance file as a tested artefact

**Falsifiable question.** Can a TFM score be replayed exactly from a pinned context and version
(hash equality), does a version bump move scores beyond a pre-registered floor, and do the model's
own intervals/quantiles have the coverage they claim?

**Units, data, models.** The `test_index.npy` mappings in the v3/v4 captures [L12] and the per-fold
arrays behind the version tables [L8]. Paired version tests already exist for `eudirectlapse`
(§17, extended §17.9), the Tier 3 calibration datasets (§18–§20), the four frontier datasets (§24)
and the four regression cells re-tested on v4 (§25); the residual unpaired cells are §16's
regression/count tier outside `bemtl97_amount` seed 42 [L8, §16.6]. Coverage evidence from the
reserving repository measures **interval coverage of reserving triangles** — Mack, ODP bootstrap
and the model all under-cover, with Mack the worst at 90/95 (74.6% / 79.3% vs the model's 78.0% /
84.7%) [L6] — and is **not** a policy-level conformal result; it is the template, not the finding.

**Method.** (a) Replay: hash the context, the version, the preprocessing and the seed; recompute a
fold and require bit-equality with the committed array. (b) Version delta: paired per-fold delta on
the residual §16 cells, using the existing §17–§20/§24–§25 pairs as controls and checking the
explanation-layer replay/context drift those tables do not cover [L8]. (c) OOD flag: for each
feature, the share of query rows outside the context range, and the score gap for those rows.
(d) Coverage: nominal vs empirical coverage of the model's quantiles, and conformal prediction as a
wrapper where exchangeability is assumed [R17].

**Decision rule.** Replay either holds or it does not — a binary. A version delta above the floor is
a **model change requiring re-validation**, not a patch (the archive's 1–22% release-move statement
is the prior for the magnitude; verify against the per-fold arrays rather than quote it). Coverage
below nominal by more than 2 SE is a finding that intervals cannot be a substitute for validation.

**Cost.** 2–3 days for a hash check, range check and coverage table on existing arrays ($0); the
residual §16 paired cells need their absent `v3_default` per-fold predictions generated, a paid API
run (or local fit) not authorised here.

**Strongest realistic claim.** "A replay and drift harness that turns four governance assertions —
version pinning, context reproducibility, OOD flagging, coverage — into pass/fail evidence on a real
TFM, completing the residual paired cells and the explanation-layer replay checks." Note: this is an
*empirical study of governance properties*, not an assurance framework.

**No-go.** If the per-fold arrays are not byte-intact or the `test_index` join fails, replay cannot be
proven and the section reduces to a checklist. If only the aggregate deltas survive, the residual
paired cells remain unpaired and must not be claimed as tested.

---

## 4. Governance and regulatory evidence map — obligation → concrete artefact → whether we can produce it

The prior synthesis mapped regimes to principles. This maps each obligation to (i) the **artefact**
an auditor, model-risk committee or examiner would actually read, (ii) the **test** that makes it
evidence rather than assertion, and (iii) whether the asset base can produce it now.

### 4.1 The map

| Source (label) | What it requires in effect | Concrete artefact | The empirical test that turns it into evidence | Can we produce it? |
|---|---|---|---|---|
| **EU AI Act Annex III 5(c)** [R4] | Life/health, natural-person risk assessment and pricing is high-risk | Classification record with the Annex III citation; intended-purpose statement | n/a — a scope determination, documented under Art. 6(4) | **Yes**, as a document; not a measurement |
| **Art. 13 transparency / instructions for use** [R4] | Outputs interpretable by the deployer; capabilities, limitations, accuracy metrics stated | Instructions-for-use pack; interpretation guide naming the explanation object (local vs global) | Fidelity + stability of the named explanation object (§S1) | **Yes for S1/S2**; no accuracy-on-our-book number exists for a partner portfolio |
| **Art. 14 human oversight** [R4] | A person can "correctly interpret the output, taking into account the interpretation tools" | Oversight design: who sees the attribution, override rate, automation-bias training record | Override rate and explanation-use study with handlers | **No** — needs a human/partner setting; nothing local measures it |
| **Annex IV technical documentation** [R3] | Version identity; methods incl. recourse to third-party pre-trained systems; validation procedures; metrics incl. potentially discriminatory impacts; test logs dated and signed | Model card + data card + validation report + test log, **each versioned** | Replay from pinned context; paired version test (§S4) | **Yes** for version/replay/drift; **partly** for discriminatory impacts (S3 only) |
| **Art. 27 FRIA** [R4]* | Deployer fundamental-rights impact assessment where the deployer class applies | FRIA record with affected groups and mitigations | Subgroup error and calibration table (§S3) | **Partly** — one protected field, one portfolio |
| **Reg. (EU) 2026/1744** [R5] | Pushes Annex III high-risk duties to **2 Dec 2027** (Annex I to 2 Aug 2028) | The same file, with a date-stamped compliance plan | n/a — a date, not a test | **Yes** as a calendar fact |
| **EIOPA Opinion EIOPA-BoS-25-360** [R6] | Maps AI governance onto existing Solvency II / IDD / data-protection duties; risk-based, proportionate | Governance-body minutes; model inventory entry; outsourcing register; existing ORSA/model-risk file | Model-inventory risk tier; outsourcing chain documented | **Yes** as documents; the Opinion's detailed principles were read via secondary summaries in the prior pass (**verified (snippet)**), so quote clauses after re-reading the text |
| **PRA SS1/23** [R7] | Five principles incl. independent validation and "all model types, vendor models included" | Model-risk policy with the TFM tiered; validation report by a party independent of the builder | Replay by a second party from the pinned context (§S4) | **Yes** — S4 is precisely the independent-validation artefact, on the supplied data |
| **FCA Consumer Duty** [R8] | Outcomes: fair value, consumer understanding, consumer support | Customer-facing reason statement; complaint/override log | Readability and actionability of the reason; complaint rate | **No** — needs customer/partner data and a human study |
| **NAIC AI Model Bulletin** [R9] | Written AI Systems Program; board accountability; validation and bias testing; third-party oversight | AI Systems Program file; third-party AI due-diligence record; bias-test log | Vendor due-diligence checklist; subgroup tests (§S3) | **Partly** — the due-diligence record is a document we can template and populate for the model we use; bias test limited to S3 |
| **ASOP 56** [R10] | Documentation of model design, data, assumptions, limitations (technology-neutral) | Model documentation section keyed to ASOP 56 §3.7 | n/a — documentation completeness | **Yes** — this is a writing task, and it is the cheapest artefact to produce |
| **NIST AI RMF 1.0 / AI 600-1** [R11] | Voluntary map/measure/manage structure | A crosswalk from our artefacts to MEASURE/ MANAGE functions | Maps to S1/S4 results | **Yes** as a crosswalk |
| **GDPR Art. 22** [R12] | Right not to be subject to solely automated decisions with significant effects; human intervention and contest | Contestability procedure; human-review record; plain-language reason | Does a human review exist that can change the outcome? | **No** — organisational, not local data |

*Art. 27's deployer classes: the prior synthesis marks this **verified (snippet)** — confirm against
the final text for the specific use before quoting it as applying to a private insurer.

### 4.2 Which governance claims are currently unevidenced

- **Version pinning and reproducibility.** Stated as principle; no replay test exists. The archive
  *does* have the raw material (test indices, checkpoint hashes, seeds) — so this is the one claim
  that moves from assertion to evidence cheaply, in S4.
- **"A release moves behaviour 1–22%"** — a repo statement used as a prior; paired version tests now
  exist for §17–§20/§24–§25, but §25.4 shows today's v3.5 outputs differ on three of four datasets
  (cause not identified; the pattern fits 16 Sep–8 Oct 2026) and the §16 cells outside
  `bemtl97_amount` seed 42 remain unpaired [L8]. Quote only same-day pairs, not a release-move
  magnitude.
- **OOD flagging.** No measurement of what share of query rows sit outside the context range, nor
  what the model does there. S4 computes it from rows already on disk.
- **Uncertainty intervals as a governance control.** The only coverage evidence is on **reserving
  triangles** (Mack, ODP bootstrap and the model all under-cover; at 90/95 Mack 74.6%/79.3% vs the
  model 78.0%/84.7%) [L6] — that is a strong *template* and a warning, but it is not a policy-level
  conformal result, and the exchangeability assumption fails under time ordering and portfolio mix.
- **Human oversight and contestability.** No artefact, no measurement, and none can be produced
  locally: it needs a handler or a customer.
- **Third-party API opacity.** The prior synthesis is right that a hosted TFM is a subcontracting
  chain (insurer → lab → cloud). It is *not* evidenced by anything in the archive; the only thing we
  have is the licence and availability catalogue — the weights we measured are non-commercial and
  derivatives inherit [L5]. The governance file must record licence text and hash; that is a
  document, not a study.
- **Fairness / proxy discrimination.** Nothing in the archive [L5]. The one protected field available
  is `polholder_gender` in `eudirectlapse` and `gender` in `uslapseagent` [L11]. No postcode, name or
  language field exists in the local datasets, so a UK-realistic proxy study (postcode → ethnicity,
  name → ethnicity) cannot be run here.

### 4.3 What would make a credible paper

The prior synthesis leaves three shapes open: an empirical validation study, a tested assurance
framework, or a benchmark of explanation/governance properties. On this asset base:

- **Credible now:** an **empirical validation study** — S1 (stability/fidelity) + S2 (agreement with
  the incumbent GLM) + S4 (replay, drift, OOD) on one pinned model version and one named portfolio.
  That is a finding about model behaviour, which is what the literature is missing [L7, §5].
- **Not credible now:** an **assurance framework** with no measured component — that is a literature
  review wearing a framework's clothes. It becomes credible only *after* S1/S4 give it measured
  components.
- **Credible as a companion:** a **benchmark of governance properties** across versions (S4's
  explanation-layer replay plus residual paired cells) — existing runs already cover the paired
  cells in §17–§20/§24–§25; the remaining work is the replay/explanation check and the §16 residual.

---

## 5. Recommendation and no-go list

### 5.1 Recommended sequence

1. **S2 first — one day, $0.** Re-fit the three families on the fixed 2,000-row subsample at
   `v3_default`, recompute the signed, block-aware agreement with the GLM. It is the cheapest thing
   that can be published and it converts the repository's only existing number (0.54, v2.5,
   permutation) into a labelled result. It also supplies the comparator arm S1 needs.
2. **S1 second — the paper.** Context-bootstrap stability and fidelity of context-LOCO vs
   query-permutation vs in-context Shapley, on two portfolios, one pinned version, B = 50, with a
   pre-registered chance baseline and the D5 power rule. This is the ownable contribution: no
   published insurance study measures it [L7, §5].
3. **S4 as the governance section.** Replay hash check, the residual paired version cells and
   explanation-layer replay, OOD range flag and an interval-coverage table. It turns version
   pinning, context reproducibility and OOD flagging into pass/fail evidence — the artefacts the
   governance map in §4 needs.
4. **S3 only as a caveated arm.** One protected field, one portfolio; a demonstration of the
   measurement, never a fairness finding about a real book.

Do **not** write an assurance framework as the headline contribution until S1/S4 exist; a framework
with no measured component is a literature review in a table.

### 5.2 No-go list

| No-go | Why |
|---|---|
| **A UK proxy-discrimination study (postcode/name/language → ethnicity)** | No such field exists in any local dataset; needs partner data and a legal basis. Report as an access requirement, not a study. |
| **An "explanation method benchmark" across many models** | Only one family is CPU-viable on the 8 GB box (TabICL v2: 14.4 min for 32,643 rows from a 1,000-row context; contexts ≥25k SIGKILL, #687). A one-model benchmark is not a benchmark. |
| **A reserving explanation study** | There is no TFM reserving model to explain; the reserving repo has interval coverage on 464 triangles, not a policy-level model. Coverage there is a *template*, not a result. |
| **Report v2.5 importance as v3/v3.5 evidence** | D2 ran v2.5; the record says `model_resolved_version: v2.5` [L3]. Any re-use must be relabelled or rerun. |
| **Quote "1–22% release move" as a finding** | It is a repo prior; paired tests exist for §17–§20/§24–§25 but the §16 cells outside `bemtl97_amount` seed 42 are unpaired and §25.4 shows today's v3.5 outputs differ on three of four datasets (cause not identified) [L8]. Quote same-day pairs, not a magnitude. |
| **Claim fairness properties from S3 alone** | One sex field on two motor/lapse portfolios; no protected-attribute analysis exists in the archive [L5]. The external fairness study of TabPFN is non-insurance and finds improvements "moderate and inconsistent" [R2]. |
| **Claim "TFM explanations are more/less stable" before the interval** | That is the hypothesis S1 tests; five-seed estimates proved four-fold wrong at this effect size [L1, §4]. |
| **Use Spanish data as a primary arm** | Its provenance and licence are unverified [L4]; use only with the status stated in every table. |
| **Deploy on the measured weights commercially** | v2.5–v3.5 are non-commercial, derivatives inherit [L5]; research evidence only. |

### 5.3 Access requirements that would open the closed doors

- A licensed or partner portfolio with at least one realistic proxy field (postcode band, language,
  distribution channel) and a protected attribute for a **UK/EU-relevant fairness study**.
- Provider cooperation for **reproducible inference**: pinned version, frozen context, weights or an
  audited API with version guarantee — without which "third-party API opacity" stays an assertion.
- A regulator/auditor conversation (PRA/PRA model-risk, EIOPA, a state DOI) to establish what an
  acceptable explanation artefact is; that acceptance criterion is not published anywhere.
- A second CPU-viable model family (Kumo Tabular is commercially licensed and has a documented
  ≤60,000-row ceiling; CPU speed unverified) to turn a one-model result into a comparison.

---

## 6. Source list

### 6.1 External sources (this pass and the prior pass)

| # | Source | Identifier / URL | Label |
|---|---|---|---|
| R1 | Interpretable Machine Learning for TabPFN (Rundel et al., 2024) | [arXiv:2403.10923](https://arxiv.org/abs/2403.10923) | **verified (primary)** — abstract read this pass: in-context Shapley avoids approximate retraining; LOCO feasible for large transformers; package `tabpfn_iml` |
| R2 | Causal Pre-training Under the Fairness Lens: An Empirical Study of TabPFN (Liu, 2026) | [arXiv:2601.17912](https://arxiv.org/abs/2601.17912), Proc. WWW '26 | **verified (primary)** — abstract: fairness gains "moderate and inconsistent", particularly under MNAR covariate shift; non-insurance |
| R3 | EU AI Act Annex IV — technical documentation referred to in Art. 11(1) | [AI Act Service Desk](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-4) | **verified (primary)** — fetched: version identity, third-party pre-trained recourse, validation/testing procedures incl. discriminatory impacts, dated/signed test logs |
| R4 | EU AI Act — Annex III 5(c); Arts. 6, 13, 14, 27 | [Annex III](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3) · [Art. 6](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-6) · [Art. 13](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-13) · [Art. 14](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-14) | **verified (primary)** in the prior pass (quoted here from it); Art. 27 **verified (snippet)** |
| R5 | Regulation (EU) 2026/1744 — Digital Omnibus on AI (Annex III duties to 2 Dec 2027) | [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng) | **verified (primary)** in the prior pass |
| R6 | EIOPA Opinion on AI governance and risk management, EIOPA-BoS-25-360 (6 Aug 2025) | [EIOPA](https://www.eiopa.europa.eu/publications/opinion-artificial-intelligence-governance-and-risk-management_en) | **verified (primary)** for existence/scope/date; detailed principles read via secondary summaries (**verified (snippet)**) |
| R7 | PRA SS1/23 — Model risk management principles for banks | [PRA](https://www.bankofengland.co.uk/prudential-regulation/publication/2023/may/model-risk-management-principles-for-banks-ss) | **verified (primary)** in the prior pass |
| R8 | FCA Consumer Duty | [FCA](https://www.fca.org.uk/firms/consumer-duty) | **verified (primary)** in the prior pass |
| R9 | NAIC Model Bulletin "Use of AI Systems by Insurers" (4 Dec 2023) + adoption map (as of 1 Apr 2026) | [NAIC map](https://content.naic.org/sites/default/files/cmte-h-big-data-artificial-intelligence-wg-map-ai-model-bulletin.pdf) | **verified (primary)** for existence; bulletin content **verified (snippet)** |
| R10 | ASOP No. 56, Modeling | [ASB](https://www.actuarialstandardsboard.org/asops/modeling-3/) | **verified (primary)** in the prior pass |
| R11 | NIST AI RMF 1.0 and AI 600-1 GenAI Profile | [NIST](https://www.nist.gov/itl/ai-risk-management-framework) | **verified (primary)** in the prior pass |
| R12 | GDPR Article 22 | [gdpr-info.eu](https://gdpr-info.eu/art-22-gdpr/) | **verified (snippet)** |
| R13 | Stability of feature attribution: contrasting supervised and other models (2026) | [ScienceDirect S0304383525007050](https://www.sciencedirect.com/science/article/pii/S0304383525007050) | **verified (abstract/snippet)** — a methodological warning on SHAP attribution stability; relevant to S1's fidelity design |
| R14 | Stability Bands for Feature Attribution (2026) | [arXiv:2611.25238](https://arxiv.org/html/2611.25238v1) | **verified (snippet)** — cooperative-game stability concepts applied to attribution; a possible second metric for S1 |
| R15 | GAMformer | [arXiv:2410.04560](https://arxiv.org/abs/2410.04560) | **verified (snippet)** (prior pass) |
| R16 | ExplainerPFN | [arXiv:2601.23068](https://arxiv.org/abs/2601.23068) | **verified (snippet)** (prior pass) |
| R17 | Conformal prediction / conditional coverage for TFMs | [arXiv:2609.34887](https://arxiv.org/abs/2609.34887) | **verified (snippet)** (prior pass) |
| R18 | Prior Labs interpretability documentation | [docs.priorlabs.ai](https://docs.priorlabs.ai/capabilities/interpretability) | **vendor** |
| R19 | KernelICL | [arXiv:2602.02162](https://arxiv.org/abs/2602.02162) | **verified (snippet)** (prior pass) |
| R20 | TabPFN model licence / model versions | [Prior Labs models](https://docs.priorlabs.ai/models) | **vendor** |

### 6.2 Local sources (mounted repositories; **repo**)

| # | File | What it is cited for |
|---|---|---|
| L1 | `docs/experiments/diagnostics/d5_eudirectlapse_explanation.md` | 0.54 Jaccard context; premium-block correlations 0.991; VIF 92.8; 66-seed +0.0054 ± 0.0033 vs five-seed +0.0205; 1,500-row fit 46 s MPS |
| L2 | `docs/plans/d2-feature-importance.md` | D2 design: permutation on held-out rows, not refits; 2,000-row cap; batching timings (27.7 s / 84.6 s); `fit_with_cache` broken |
| L3 | `docs/analyses/data/d2_importance.csv` | v2.5 (`model_resolved_version: v2.5`) importance rows; 405 rows |
| L4 | `data/README.md` | dataset sizes, row counts, licence table (CASdatasets GPL ≥ 2; Spanish unverified) |
| L5 | `paper/manuscript/4.3-discussion-practice.tex` | "the archive contains no explainability, fairness or regulatory assessment; those would be argument, not findings" |
| L6 | `tabpfn-reserving` repository, readiness note | interval coverage on 464 reserving triangles: Mack 74.6/79.3 vs model 78.0/84.7 at 90/95 |
| L7 | `docs/shared/tfm_insurance_literature_frontier.md` §5 | "Still open. No published study measures explanation stability for a TFM on insurance data…"; licences |
| L8 | `docs/experiments/frontier-benchmark/tabpfn_vs_gbdt_baselines_finetuning.md` §16.6, §17–§20, §24–§25 | §16 regression/count paired test remains unpaired outside `bemtl97_amount` seed 42; paired v3→v3.5/v4 tests exist in §17–§20/§24–§25 |
| L9 | `data/raw/eudirectlapse.csv` | `polholder_gender`; premium block; `vehicl_region` |
| L10 | `docs/plans/651-diagnostics-chance.md` | Jaccard must be read against chance-overlap baseline |
| L11 | `data/raw/uslapseagent.csv` | `gender` column |
| L12 | `results/*/…/test_index.npy` | row-join maps for v3/v4 captures |
| L13 | `tfm_benchmarking_finetuning` repo: `ARCHIVE.md`; `4.4-discussion-limitations.tex` | archive gap statements; version-bound results |

*Labels: **verified (primary)** = official/primary page fetched and claim read there; **verified
(abstract/snippet)** = identifier resolved, claim read from returned abstract/snippet; **vendor** =
first-party claim not independently replicated; **unverified** = lead only; **repo** = mounted
repository file, not an external verification.*

---

*Prepared 14 December 2026. No new measurement is reported; every number names its file and model
era. Candidate studies are proposals, not results.*
