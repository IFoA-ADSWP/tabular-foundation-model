# Task List

A **curated subset** of GitHub issues — these 28 rows, not the full backlog (the tracker holds 355).
Reconciled against the tracker on **2026-11-21**; update a row when its issue changes state.

| Status | # | Title | Assignee |
|--------|---|-------|----------|
| 🔲 | #775 | Version-drift re-test: TabPFN v4 on the count and severity cells — **run complete 2026-12-13**, write-up in master report §25: v4 beats v3.5 and LightGBM on 60/60 folds of `freMTPL2freq`, `bemtl97_amount`, `spanish_motor_freq`, `spanish_motor_severity` (seeds 42/7/123); open until its pull request merges | — |
| ✅ | #238 | Pilot runs take their experiment from the registry, not five sites in code — PR #316 | scotthawes |
| ✅ | #264 | The registry declares the row-size axis the size sweep varies — PR #311 | scotthawes |
| ✅ | #239 | A run records its declared and resolved model version, and flags a mismatch — PR #295 | scotthawes |
| ✅ | #230 | Declare the frontier suite's experiments in one committed registry — PR #254 | — |
| ✅ | #186 | Version-drift re-test: TabPFN 3.5 on the v3_default underperformance cases — **the tiers landed**: regression/count (§16), the classification calibration tiers (§17 `eudirectlapse`, §18–§20 `ausprivauto0405` / `norauto` / `bemtl97`), both post-claim leak fixes (§21 `bemtl16`, §22 `bemtl97_amount`), the §23 size sweep (9/9 cells) and the four v3 frontier wins re-tested on v3.5 with none lost (§24) arrive on `main` with the v3.5 stack landing (spec #640; PR #645) | Mako-120 |
| ✅ | #82 | B8 Exercise version-drift re-test policy (dry run) — **superseded by #186**, which executed §15 live after a real trigger fired; closed | — |
| 🔲 | #125 | Fine-tuning negative-result audit — null-control Stage A harness (W1 confound) + power/dose/scale remediation; gates #85/#81 | scotthawes, Mako-120 |
| ✅ | #— | Repository migrated to IFoA-ADSWP/tabular-foundation-model — full history, 123 issues+PRs (numbering preserved), wiki, collaborator access; open PR recreated as #124; old fork retained as read-only archive | scotthawes |
| ✅ | #123 | Add insurance-native alternative metrics (Gamma/Tweedie deviance, MAE) with fold-level SEs to regression benchmarks | Mako-120 |
| ✅ | #122 | Persist per-fold test predictions for retrospective re-scoring (`--save-predictions`) — PR #149 | — |
| ✅ | #57 | Clean up main junk commits (f0bf230, 5264ec1) — **closed as not planned**: both are content-neutral ancestors of `main`, so removing them needs a force-push, which branch protection, the no-force-push rule and the history-preserving migration all rule out; "leave in place, documented" is the option taken | — |
| ✅ | #56 | Merge PR #51 + post-merge verification — merged 2026-08-04 (31d40a5); registry check clean | — |
| ✅ | #55 | Version-drift re-test policy for the benchmark verdict — PR #62 | — |
| ✅ | #54 | TabPFN levers in the parsimony framework — fine-tuning, HPO, ensembling — assessment shipped (PR #63) | — |
| ✅ | #53 | Regime characterization — why does TabPFN win lapse at 53.5K but lose frequency/severity? — PR #61 | — |
| ✅ | #52 | Conclusion & adoption guidance for the TabPFN benchmark — PR #61 | — |
| ✅ | #35 | Pipeline for Insurance/Actuarial Predictions — 5/5 criteria done (#47–#50 + #46 generic CLI) | scotthawes |
| ✅ | #46 | Pipeline: CLI entrypoint (dataset path + target column) — PR #65 | — |
| 🔲 | #29 | Funding Request #2 | Cillian-Williamson |
| 🔲 | #28 | Funding Request #1 | Cillian-Williamson |
| ✅ | #27 | Review TabArena (frontier benchmark D1–D5 + v1-suite + regression Phase 2) — MERGED to main via PR #51; follow-ups #52–#57. AUC/Brier rescore addendum implemented 2026-08-06 (spec 4e7912c, code + §14.11 9037b26) | scotthawes |
| ✅ | #27a | Spanish motor portfolio extension — MERGED via PR #51 (freq + severity frontiers, 5-fold lapse settlement: TabPFN AUC 0.7553 vs LGBM 0.7500) | scotthawes |
| ✅ | #26 | List Available Foundational Models — closed on GitHub | scotthawes |
| 🔲 | #25 | Draft Insurance/Actuarial Use Cases — task mapping exists in frontier spec §8 + report §14; formal use-case doc pending | Mako-120 |
| ✅ | #24 | Dataset Selection CASDatasets — delivered via PR #51 (7 CASdatasets + Spanish motor, leak fixes) | Cillian-Williamson |
| 🔲 | #22 | Access to GPUs — blocked | scotthawes |
| ✅ | #20 | Add Max as collaborator — closed on GitHub | Karol-Gawlowski |
