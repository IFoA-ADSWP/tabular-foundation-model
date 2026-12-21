# Contributions Timeline — ADSWP tabular foundation model repositories

> **Status:** current — working timeline, started 2026-12-21. A dated map of research milestones across
> the `IFoA-ADSWP` tabular-foundation-model repositories, read from each repository's git history,
> tags/releases and committed documents on 2026-12-21.

**What this is.** One row per research milestone — a report, result, verdict, paper release, tagged
package, shared evidence-infrastructure step, or conference/talk milestone — across the repository
family. Each row names the repository (or `ADSWP TFM programme` for cross-repository dissemination),
the date the result, document or event records, and a commit/tag/owner document or event page to trace it.

**What this is not.** It is not a commit log, not an authorship ledger, and not a result authority.
Where this page paraphrases a finding, the owning document it names remains the authority. The model
version that produced a number still comes from [`MODEL_VERSIONS.md`](MODEL_VERSIONS.md) (or the owning
repository's version record) before any citation.

## Repositories in scope

| Repository | Role | Active period | State at 2026-12-21 |
| --- | --- | --- | --- |
| [`IFoA-ADSWP/tabular-foundation-model`](https://github.com/IFoA-ADSWP/tabular-foundation-model) | Main evidence base: benchmark, fine-tuning programme, diagnostics, data and literature reviews, shared evidence infrastructure | Mar 2026 → present | Active; current lines include `v3_default`, `v3.5_default` and `v4_default` (count/severity cells, §25) |
| [`IFoA-ADSWP/tabpfn-reserving`](https://github.com/IFoA-ADSWP/tabpfn-reserving) | Loss reserving as a prediction problem: full predictive distribution from TabPFN-3.5 | 17 Sep → 18 Dec 2026 | `v1.0.0` two-regime negative record; repair programme closed; no further experiments authorised on the tested regimes |
| [`IFoA-ADSWP/nano-tabpfn-speedrun`](https://github.com/IFoA-ADSWP/nano-tabpfn-speedrun) | nanoTabPFN feasibility and pretraining-floor research | 2–31 Oct 2026 (docs correction 18 Dec) | 39 findings; prior-pretraining line closed (F32); transfer verdicts recorded in `DISTILLATION.md` |
| [`IFoA-ADSWP/tfm-benchmarking-finetuning`](https://github.com/IFoA-ADSWP/tfm-benchmarking-finetuning) | Paper evidence archive, replication notebooks and manuscript snapshot for the British Actuarial Journal submission | 20 Nov → 17 Dec 2026 | Paper release `v1.5.0` (8 Dec) plus post-review corrections and rebuild (17 Dec) |
| [`IFoA-ADSWP/tfm-harness`](https://github.com/IFoA-ADSWP/tfm-harness) | Shared evidence kernel extracted from the main repository | 15–17 Dec 2026 | `v0.1.3`; installed as a pinned private package by `tabular-foundation-model` |
| [`IFoA-ADSWP/tfm-explainability`](https://github.com/IFoA-ADSWP/tfm-explainability) | Explanation and assurance layer for open-weight in-context TFMs; first slice on TabICLv2 and `eudirectlapse` | 15–18 Dec 2026 (pushed 21 Dec) | Protocol iteration stopped at `gpu_v8` partial-pass metric-suite evidence; Tier 1 archive, technical report and stakeholder summary committed |
| [`IFoA-ADSWP/fm4sd`](https://github.com/IFoA-ADSWP/fm4sd) | Supporting literature corpus, manifest and digests (fork of `borawhocodess/fm4sd`) | 7 Oct 2026 → present | Supporting only; reports no verdicts |

Excluded from this first map: personal TFM repositories (`scotthawes/fpl-tabpfn`,
`scotthawes/synthetic-loss-triangle`) and uncommitted working drafts.

## Master timeline

Dates use the result/document date recorded by the owning repository (its status line or run/release
date), or the event date for conference/talk milestones; otherwise the commit or tag date. Rows are
chronological. `ADSWP TFM programme` in the Repository column marks cross-repository dissemination
milestones rather than a single repository artefact.

| Date | Repository | Milestone | Evidence |
| --- | --- | --- | --- |
| 2026-03-29 | tabular-foundation-model | v2-era insurance benchmark and replication work begins: first multi-dataset benchmark, follow-up analysis and reproducibility appendix (TabPFN v2.0 via hosted API) | `09c26696`, `994d98f5` |
| 2026-04-09 | tabular-foundation-model | Round-1 paper *There's Life in the Old GLM Yet!* committed | `44a0b52a`; `docs/archive/papers/Theres-Life-in-the-Old-GLM-Yet.md` |
| 2026-04-30 | tabular-foundation-model | Round-2 replication notebook and configuration committed | `8485e915` |
| 2026-07-28 | tabular-foundation-model | TabArena review notes and tabular-foundation-model catalog added; repository onboarding cleanup | `d855777a`, `0a5ed78b`, `723778f1` |
| 2026-08-01 | tabular-foundation-model | Frontier benchmark v1 run (7 datasets, 8 models) and master report started | `ad4d9555`, `a247743c`; `docs/experiments/frontier-benchmark/tabpfn_vs_gbdt_baselines_finetuning.md` |
| 2026-08-03/04 | tabular-foundation-model | `v3_default` pinned; adoption guidance and regime characterization; master report §11–§14 | `87844a4a`, `a8870482` (#61), `5c148fe3`; `docs/experiments/frontier-benchmark/regime_characterization.md` |
| 2026-08-06 | tabular-foundation-model | AUC/Brier re-score (§14.11) and benchmark suite release `v8.2.0` | `9037b269`; tag `v8.2.0` |
| 2026-08-07 | tabular-foundation-model | Ranking robustness (§14.12), tuned-baseline finality test (§14.13), count/frequency classification reframe (§14.14) | `98a9f17a`, `c63658de`, `95ae76ab` |
| 2026-08-20/21 | tabular-foundation-model | Reserving-with-foundational-models report; meeting narrative and code walkthrough | `e51a4807`; `9ec79371` |
| 2026-08-22 | tabular-foundation-model | Paper snapshot tag cut | tag `paper-snapshot-2026-08-22` |
| 2026-09-05 | tabular-foundation-model | Model-version timeline and v2.6 validity banners published (#153) | `7e39bb7f`; `docs/MODEL_VERSIONS.md` |
| 2026-09-07/10 | ADSWP TFM programme | RSS International Conference 2026, Bournemouth (7–10 September) | [RSS 2026 conference](https://rss.org.uk/conference2026) |
| 2026-09-12 | tabular-foundation-model | R1 fine-tuning pilot complete: all four arms measured, arm B first ran on GPU; no reliable 3-pass gain | `docs/experiments/r1-pilot/FINE_TUNING_PILOT_RESULTS.md` |
| 2026-09-16/17 | tabular-foundation-model | `v3.5_default` version-drift re-tests: regression/count tier (§16) and first paired `v3` vs `v3.5` classification test on `eudirectlapse` (§17) | `docs/experiments/frontier-benchmark/tabpfn_vs_gbdt_baselines_finetuning.md` §§16–17 (#186) |
| 2026-09-17 | tabpfn-reserving | Repository initiated; brief, method, experiment programme and bars fixed before runs | commits `4dc9e72`, `7f8d41d`, `94aa5fe`; project docs `brief.md`, `method.md`, `experiments.md` |
| 2026-09-18 | tabpfn-reserving | First spike and production CLI; 775-triangle fleet bundled; readiness gap ledger opened (#1–#18) | `12e7f79`, `6ae586b`, `79379f0` |
| 2026-09-19 | tabpfn-reserving | Direct-arm result and field-level coverage finding: every method misses its own claim; first `v1` tag | `8896b9d`, `6020c89`; tag `v1` (`74c9994`) |
| 2026-09-24 | ADSWP TFM programme | IFoA AI and Emerging Technologies Symposium 2026, London | [IFoA symposium page](https://actuaries.org.uk/learn/events/2026/9/ai-and-emerging-technologies-symposium) |
| 2026-09-25 | tabular-foundation-model | Pilot 2 design, funded diagnostics and full fine-tuning pilot plan; Molnar research context added | `a94879b2` (#205), `fccdb010` (#207), `8ff81f18` (#206) |
| 2026-10-02 | nano-tabpfn-speedrun | Repository begun; findings F1–F22: nanoTabPFN is not competitive, TabICLv2 is the open-licence choice, regression prior emits no exact zeros, tail gap invariant to rows | commits `2be6dcf` through `5255eb6`, `1011367`, `e35932c`, `94dddc0` |
| 2026-10-03 | nano-tabpfn-speedrun | Findings F18–F22 and roadmap: GPU prior retraining is not the next step; severity and frequency share one table | `3ede0f2`, `4a46406`, `c2bd52b`; `ROADMAP.md` |
| 2026-10-04 | tabular-foundation-model | Zero-inflation study reported: TabPFN `v3.5_default` on synthetic zero-inflated counts (#159) | `docs/experiments/zero-inflation/ZERO_INFLATION_TABPFN.md` |
| 2026-10-07 | fm4sd | Fork diverges from upstream; research layer adds local corpus tooling, manifest and digests | `32f26d29` (#1) |
| 2026-10-07/08 | tabular-foundation-model | `v3.5_default` Tier 3 calibration re-tests (§18–§20); leak fixes and clean re-runs for `bemtl16` and `bemtl97_amount` (§21–§22); home-turf size sweep (§23) | master report §§18–23 (#186, #216) |
| 2026-10-18 | tabular-foundation-model | The four v3 frontier wins re-run on `v3.5_default`; no win lost (§24) | master report §24 (#222) |
| 2026-10-28 | fm4sd | Repository transferred to `IFoA-ADSWP` and references updated | `ed57b2be` |
| 2026-10-31 | tabular-foundation-model | Fine-tuning anchor failed to replicate; D11 stops the line; underpowered-design analysis; capture manifest, metric registry and rescore tool land | `4a1e9152` (#308), `6dccd844`, `ca9435ad` (#362), `d2ec2119` (#361) |
| 2026-10-31 | nano-tabpfn-speedrun | Findings extended through F39; `DISTILLATION.md` records transfer verdicts; two-step TabICL deliverable recorded (F31) | `ac503f0` (#13), `4f40c5d` (#24), `9caba10` (#25) |
| 2026-10-31 | fm4sd | Licence-verified shared corpus extracts published (`tabpfnv2`, `schemapile`; `tabssldataselect` pending); fetcher and invariant gates | `c9f0df4` (#30/#40), `2c28119` (#56) |
| 2026-11-04 | tabular-foundation-model | Fine-tuning replication passed on `uslapseagent` (+0.0035 AUC, 28 seeds); Phase 2 publishes and stops; D2 feature-attribution diagnostic | `8ef1ccdf` (#399), `6dd086cd` (#303); `docs/experiments/pilot2-phase2/finetuning_replication_result.md` |
| 2026-11-05/06 | tabular-foundation-model | Breadth closes: equivalence on `eudirectlapse`, no measurable gain on `spanish_motor_lapse`, `coil2000` stopped on resolution | `959e62ee`, `8423f038`, `f2332432` |
| 2026-11-07/08 | tabular-foundation-model | Phase 2 outcome published: small gain on one of four datasets, equivalences on two, one stopped on resolution | `dd1540b6` (#480), `7b73b1f9` (#502); `docs/experiments/pilot2-phase2/FINETUNING_PHASE2_OUTCOME.md` |
| 2026-11-10 | tabular-foundation-model | Regressor positive control passed; fair-test capture and runner path prepared | `2c0eb3d5` (#516); `docs/experiments/fair-test-freq-sev/regressor_positive_control.md` |
| 2026-11-12 | tabular-foundation-model | Frequency/severity fair test verdict: frequency **Go** (+6.85% pooled), severity not a task-level claim; distribution analysis shows no gain | `bb07e7a9` (#555), `e422f1a3`; `docs/experiments/fair-test-freq-sev/freq_sev_fair_test_result.md` |
| 2026-11-13 | tabular-foundation-model | Row-scaling arms: frequency win survives at 4× rows, severity null survives at scale | `a2af219a` (#572), `6df54b27`, `e1cfb6aa` |
| 2026-11-14 | tabular-foundation-model | Actuarial baseline result: No-go against CatBoost on all four targets at the registered budget; matched 10,000-row French frequency Inconclusive | `a33fa767` (#597); `docs/experiments/fair-test-freq-sev/actuarial_baseline_result.md` |
| 2026-11-20 | tabular-foundation-model | Generated fine-tuning runs ledger published | `fd3a58f7` (#665); `docs/experiments/pilot2-phase2/FINETUNING_RUNS_LEDGER.md` |
| 2026-11-20 | tfm-benchmarking-finetuning | Paper archive initialised: snapshot of main at `14bc10f`, Overleaf manuscript export and verification gate; tag `v1.0.0` | commits `aa55f89`, `51a6b22`, `966de28`; tag `v1.0.0` (`1380a0e`) |
| 2026-11-21 | tabular-foundation-model | Baseline conclusion and plain-language companion published; exposure-aware GLM follow-up (#695) | `c13faaaf` (#696); `docs/experiments/baseline-conclusion-2026-11/CONCLUSION.md` |
| 2026-11-22 | tabular-foundation-model | Epoch ladder result: the severity sign flips between the French and Spanish targets; post-hoc estimand diagnostic | `5d3d3685` (#672), `16d5215f`; `docs/experiments/pilot2-phase2/EPOCH_LADDER_RESULT.md` |
| 2026-11-22 | tabular-foundation-model | External literature frontier note for insurance tasks published (#716/#717) | `docs/shared/tfm_insurance_literature_frontier.md` |
| 2026-11-23 | tabular-foundation-model | Two-stage/hurdle TabPFN on zero-inflated counts **CONFIRMED** at all three dispersion levels (#662) | `2b2bf573` (#662, landed 9 Dec); `docs/experiments/zero-inflation/ZERO_INFLATION_HURDLE_RESULT.md` |
| 2026-11-23 | tabular-foundation-model | Paper-facing fine-tuning results matrix; classification calibration **CONFIRMED** (slope 0.941–1.005) | `56a9a3bf` (#739), `d82b82a7` (#745); `docs/shared/FINETUNING_RESULTS_MATRIX.md`, `docs/experiments/frontier-benchmark/calibration_classification.md` |
| 2026-11-24 | ADSWP TFM programme | York Actuarial Society event | Programme record (date supplied by the team, 2026-12-21); no public event page recorded |
| 2026-11-24/29 | tabular-foundation-model | Evidence budget accepted (#584/#694); Phase 2 primary log-loss estimand reported; training-row ladder added to matrix | `ce46300b`, `1d4e14d0`, `b61dce21` |
| 2026-12-02 | tfm-benchmarking-finetuning | Archive re-pin and cut to the paper's three lines; replication notebook layer added; manuscript snapshot committed | commits `2ebd95a` (v1.4.0), `4072020`, `d4898a7` |
| 2026-12-02 | ADSWP TFM programme | RSS Business & Industry Section presentation: “Tabular Foundation Models: A New Benchmark for Predictive Modelling?” — Dr Cillian Williamson and Scott Hawes, online, 14:00–15:00 UK | [RSS event page](https://rss.org.uk/training-events/events/events-2026/section-groups/tabular-foundation-models-a-new-benchmark-for-pred) |
| 2026-12-04 | tabular-foundation-model | Dataset review across lapse, frequency and severity published (#772/#773) | `98a8cb0e`; `docs/shared/DATASET_REVIEW.md` |
| 2026-12-04 | tfm-benchmarking-finetuning | Dataset review imported; `uslapseagent` caveat stated; proof PDF built in CI | commits `48b81cff`, `10e3c775`, `cfa9888b` |
| 2026-12-08 | tfm-benchmarking-finetuning | Paper release `v1.5.0`: fair-test frequency/severity results, omissions register, scoped lapse claims, rebuilt PDF | commit `52daa69`; tag `v1.5.0` |
| 2026-12-13 | tabular-foundation-model | TabPFN `v4_default` version-drift re-test on the count/severity cells: every `v3.5_default` loss becomes a win (§25, #775) | `4488e74f`; `docs/experiments/frontier-benchmark/tabpfn_vs_gbdt_baselines_finetuning.md` §25 |
| 2026-12-14 | tabular-foundation-model | Research discovery notes (explainability/governance; own-prior continued pretraining and adaptation) and structural-extrapolation research plan | `2fd88c09` (#782), `8505b643` (#778); `docs/shared/explainability_governance_empirical_research.md`, `docs/shared/own_prior_continued_pretraining_adaptation.md` |
| 2026-12-14 | tabular-foundation-model | Explainability-layer research reports: methods/evaluation reference design and insurance assurance criteria | `2d7885d6` (#794); `docs/shared/explainability_layer_insurance_assurance.md`, `docs/shared/explainability_layer_methods_and_evaluation.md` |
| 2026-12-14/17 | tabpfn-reserving | Structural-extrapolation repair programme closes: H0 464-unit cohort; R1 UNRESOLVED; R3/P2/P3/E2b REFUTED; embedding pilot UNRESOLVED; negative-measurement study frozen with hand-off and publication package | commits `0915cbb3`, `0575f036`, `b85be85a`, `47eb3c95`, `c05e7c55`, `c14960fe`, `bf53b656`, `84161de1` |
| 2026-12-15 | tabular-foundation-model | S2 signed block-aware TFM-vs-GLM attribution study: genuine rank disagreement (block-level Spearman 0.2 against the 0.8 bar) | `329bbb3f` (#800) |
| 2026-12-15 | tabular-foundation-model | Pinned `tfm-harness` v0.1.1 adopted as shared evidence kernel; re-export shims, capture schema v6 and duplication audit | `af344140` (#810); `docs/shared/harness-duplication-audit.md` |
| 2026-12-15 | tfm-harness | v0 evidence kernel extracted from main at `b61dce21`; tags `v0.1.0`/`v0.1.1`; made public under MIT; source-tree identity fixed | commits `c8c230d`, `65c1437`, `6298e14` |
| 2026-12-15 | tfm-explainability | Repository scaffolded; vertical-slice protocol (ADR 0001), context-LOCO Tier 1 slice on TabICLv2/`eudirectlapse`, CPU pilot and GPU probe/early runs | commits `8c738dbd`, `ea6716be`, `d454dbd2`, `55db74ec` |
| 2026-12-16 | tfm-explainability | `gpu_v6` passes all pre-registered primary explanation gates on `eudirectlapse` fold 0 and fresh SCM seeds; secondary block-level SCM truth passes on seed 606 only | commits `05bf0836`, `f6b76b24` |
| 2026-12-17 | tfm-explainability | `gpu_v7` metric-suite primary thresholds fail; CPU gate audit and metric-suite v2 implemented; `gpu_v6` evidence archived; reader guide and explainability demo | commits `11569678`, `31431396`, `9e3a5f30`, `c210df80`, `f97c7d32` |
| 2026-12-17 | tfm-harness | Returned to private under approved PAT (ADR 0003); maintenance review fixes released as `v0.1.2` and `v0.1.3`; main repo returns to private install and pins `v0.1.3` | commits `b684346`, `4f5374f`, `b3b763d`; main `1678b6ad` (#811), `ab3d4328` (#812) |
| 2026-12-17 | tfm-benchmarking-finetuning | Post-review correction pass, repository rename and rebuilt `main.pdf` | commits `69bc1a0`, `b3bba61`, `81ff334`, `22fe969` |
| 2026-12-18 | tfm-explainability | `gpu_v8` metric-suite v2: all three fresh SCM seeds pass all five axes; `eudirectlapse` and interaction fail only sign stability; protocol iteration stopped; stopping archive, supplements, interaction diagnostic, technical report and stakeholder summary committed | commits `563111b7`, `76e760e2`, `0de18fc1`, `9bba77c3` |
| 2026-12-18 | tabpfn-reserving | Individual-claims Q1 pilot **REFUTED / No-go**; `v1.0.0` released as the two-regime negative record (464 paired backtests; point estimate closer than Chain Ladder on 38.8%; intervals under-cover) | commit `1127c20`; tag `v1.0.0`; GitHub release notes |
| 2026-12-18 | nano-tabpfn-speedrun | Stale finding count corrected in `CONCLUSIONS.md` and `REFERENCES.md` (39 findings) | `415cba6` |

## Where to start in each repository

| Repository | Entry point | Outcome / status owner |
| --- | --- | --- |
| `tabular-foundation-model` | [`docs/README.md`](README.md) · [`docs/EXPERIMENTS.md`](EXPERIMENTS.md) | [`docs/REPORT_REGISTRY.md`](REPORT_REGISTRY.md) · [`docs/EVIDENCE_MAP.md`](EVIDENCE_MAP.md) · [`docs/MODEL_VERSIONS.md`](MODEL_VERSIONS.md) |
| `tabpfn-reserving` | [README.md](https://github.com/IFoA-ADSWP/tabpfn-reserving/blob/main/README.md) | [v1.0.0 release](https://github.com/IFoA-ADSWP/tabpfn-reserving/releases/tag/v1.0.0) · [two-regime negative record](https://github.com/IFoA-ADSWP/tabpfn-reserving/blob/main/docs/two-regime-negative-record.md) |
| `nano-tabpfn-speedrun` | [README.md](https://github.com/IFoA-ADSWP/nano-tabpfn-speedrun/blob/main/README.md) | [CONCLUSIONS.md](https://github.com/IFoA-ADSWP/nano-tabpfn-speedrun/blob/main/CONCLUSIONS.md) · [findings index](https://github.com/IFoA-ADSWP/nano-tabpfn-speedrun/blob/main/findings/README.md) · [DISTILLATION.md](https://github.com/IFoA-ADSWP/nano-tabpfn-speedrun/blob/main/DISTILLATION.md) |
| `tfm-benchmarking-finetuning` | [README.md](https://github.com/IFoA-ADSWP/tfm-benchmarking-finetuning/blob/main/README.md) | [ARCHIVE.md](https://github.com/IFoA-ADSWP/tfm-benchmarking-finetuning/blob/main/ARCHIVE.md) · [EVIDENCE_MAP.md](https://github.com/IFoA-ADSWP/tfm-benchmarking-finetuning/blob/main/docs/EVIDENCE_MAP.md) |
| `tfm-harness` | [README.md](https://github.com/IFoA-ADSWP/tfm-harness/blob/main/README.md) | [CHANGELOG.md](https://github.com/IFoA-ADSWP/tfm-harness/blob/main/CHANGELOG.md) · [maintenance status](https://github.com/IFoA-ADSWP/tfm-harness/blob/main/docs/plans/maintenance-review-fixes.md) |
| `tfm-explainability` | [README.md](https://github.com/IFoA-ADSWP/tfm-explainability/blob/main/README.md) | [READER_GUIDE.md](https://github.com/IFoA-ADSWP/tfm-explainability/blob/main/docs/READER_GUIDE.md) · [Tier 1 stopping point](https://github.com/IFoA-ADSWP/tfm-explainability/blob/main/docs/analyses/tier1-stopping-point.md) · [technical report](https://github.com/IFoA-ADSWP/tfm-explainability/blob/main/docs/analyses/tier1-technical-paper.md) |
| `fm4sd` | [README.md](https://github.com/IFoA-ADSWP/fm4sd/blob/main/README.md) | [PROVENANCE.md](https://github.com/IFoA-ADSWP/fm4sd/blob/main/PROVENANCE.md) · [summaries index](https://github.com/IFoA-ADSWP/fm4sd/blob/main/references/summaries/README.md) |

## Open items at the snapshot

- `tabular-foundation-model` PR #814 (`docs: synthesise the nano-tabpfn-speedrun findings (#813)`) was open,
  not merged, on 2026-12-21; the `nano-tabpfn-speedrun` findings are therefore mapped here but not yet
  synthesised into the main repository's front door.
- The timeline is milestone-level. Author- and role-level contribution history, personal repositories and
  working-paper drafts are not tracked here.
- Dates before this snapshot are from repository commits/doc status lines; a few documents use a result
  date earlier than their merge/commit date (for example the 2026-11-23 hurdle result landed in main on
  2026-12-09). The evidence column names both where it differs.

## How to keep it current

When a result, verdict, paper release, package tag or shared-infrastructure milestone lands, add one row
in date order with the repository, milestone and evidence (commit, tag, PR/issue, or owning document).
Useful reads:

```sh
git -C ../<repo> log --date=short --reverse --format='%ad %h %s'
git -C ../<repo> tag --sort=creatordate
gh release list -R IFoA-ADSWP/<repo>
gh api repos/IFoA-ADSWP/<repo>/commits --paginate --jq '.[] | [.commit.author.date[0:10], .sha[0:8], (.commit.message | split("\n")[0])] | @tsv'
```

Do not cite a number from this page; cite the owning document and its model version.
