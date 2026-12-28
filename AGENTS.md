# tabular-foundation-model — Agent Instructions

## Canonical test command

./scripts/bootstrap_dev.sh && .venv/bin/pytest tests/ -q

The bootstrap builds `.venv` from `requirements.lock`; it is idempotent, so running it every
session is cheap. `pytest` on `PATH` is not the repository's environment — a bare `pytest tests/ -q`
can run on pandas 3 / numpy 2 and produce failures that are the environment, not the change.

The bootstrap also installs the pinned `tfm-harness` package (private git tag `v0.1.3`).
Authenticate with a read-only PAT in `TFM_HARNESS_TOKEN`, or point `TFM_HARNESS_PATH` at a local
`tfm-harness` checkout while developing. The evidence-kernel modules in `src/` are thin
re-export shims; change the package in `IFoA-ADSWP/tfm-harness`, not the shim.

Run it and iterate until it passes before reporting work as done. A failing gate
means the task is not finished — do not claim completion on an unverified change.

Local environment, workload duration, worktree creation and the traps that look like bugs:
`docs/DEVELOPMENT_ENVIRONMENT.md`.

## Worktrees

A harness-created worktree may arrive with an unrelated commit and almost no files; the symptom is
`ModuleNotFoundError` from a test, not an obvious wrong-tree error. Create one with
`./scripts/new_worktree.sh <branch>`, or reset a harness worktree to `origin/main` and confirm
`tests/conftest.py` exists before the first edit.

When the branch is merged, remove its worktree and local branch with
`./scripts/remove_worktree.sh <branch|path>` (or sweep eligible trees with `--stale`). Each checkout
was ~856 MB when measured with `du -sh` on 2026-12-27, so deleting the tree is part of done.

## Plans

Write docs/plans/<task>.md before non-trivial work: what you intend to change and
why. Commit it with the change.

## Conventions

Python research repo (TabPFN vs actuarial baselines). The gate is CI, and CI is
**eight checks, not one** — a change that passes pytest can still fail the others:

- `ruff check scripts/ src/ tests/`
- `pytest tests/ -q`
- `shellcheck --severity=warning scripts/gpu_helpers/*.sh`
- `./scripts/check.sh evidence` — `outputs/` and `results/` unchanged, or the PR labelled
  `evidence-change`
- `./scripts/check.sh doclinks` — every reference in `docs/` resolves (plans and archives
  are citations, and the git-ignored run trees describe a shape)
- `./scripts/check.sh docstatus` — every report in the three tiers states whether it is
  current, historical or proposed
- `./scripts/check.sh citation` — every run id cited in `docs/` has a capture manifest
  covering its arms and seeds (#364); pre-rule runs are exempt in
  `docs/analyses/legacy_citations.txt`
- `./scripts/check.sh verdict` — the verdict tool reproduces the null band the decision log
  cites, so the code and the document cannot drift apart (#398)

Run all eight with `./scripts/check.sh`, or one with
`./scripts/check.sh ruff|pytest|shellcheck|evidence|doclinks|docstatus|citation|verdict`. The script is the single definition;
`.github/workflows/ci.yml` calls it for each separate job. A missing tool exits non-zero
rather than skipping a check.

`scripts/gpu_helpers/*.sh` is the **paid-run path** — it runs on rented boxes, mid-run, at
cost. A syntax error there is expensive and happens away from your terminal. Run shellcheck
before touching it. To see what a running launch is doing, read it with
`scripts/gpu_helpers/watch_run.sh` rather than polling by hand. A transfer that failed does not
need a re-fit: `--fairtest reemit --instance ID` reboots the kept box and its onstart re-sends the
sealed captures (`vastai execute` and SSH cannot do this).

**Version pinning is load-bearing.** Legacy reports were produced against TabPFN v2 era;
current verdicts are split across three model lines — canonical classification on `v3_default`
(`tabpfn-client` 0.3.3), the regression/count and re-test tiers on `v3.5_default` (0.6.0), and
four regression cells on `v4_default` (0.11.4). One claim, one era, stated: a claim may also
stand on another era — the zero-inflation study records `tabpfn-client` 0.5.3 — only when its
document states the era it was measured with. `docs/MODEL_VERSIONS.md` records the timeline
and what flipped. Never mix version eras in a claim — a number is only meaningful against the
version it was measured with.

`requirements.lock` exists alongside `requirements.txt`; use the lock.

Doc-heavy repo: `TASKS.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `docs/` with a roadmap and a
dashboard. Treat those as tracked artifacts — if a change makes one stale, update it.

**Cross-repository history.** `docs/CONTRIBUTIONS_TIMELINE.md` maps dated milestones and conference
talks across the ADSWP TFM programme, including `tfm-benchmarking-finetuning`, `tfm-harness`,
`tfm-explainability` and the supporting `fm4sd` corpus.

**Data hygiene.** `data/`, `outputs/`, `catboost_info/`, `legacy/` and `notebooks/` hold
experiment outputs. Do not treat them as source; do not regenerate or delete them casually.

**Tests can reach the real runner.** Some tests call `main()` to prove a guard fires. When
one stops firing, the test does not fail: it fits a dataset for minutes and writes
`results/<timestamp>/`. `tests/conftest.py` now fails the session when run artifacts appear,
so trust it before `git status`.

**A PR body closes issues by substring.** "Does not close #304" closed #304: any
`close`/`closes`/`closed` keyword anywhere in the body, negation included, closes on merge. Write
`Refs #N` unless you mean it.

**Plans are claims.** If a plan names a verification command or an "empty diff", run it in the
same commit that carries the plan.

## Review

Every change is reviewed before merge, in a fresh context, against the plan and the
judgement calls in `CODING_STANDARDS.md`.

**Review is a convention, not a GitHub gate** (#463). Branch protection on `main` requires the
eight CI checks and an up-to-date branch, but `required_approving_review_count` is 0: a green
`MERGEABLE/CLEAN` pull request has passed CI, not review. What replaces the gate is a
**recorded** review: before merge, the pull request carries (as a PR comment or in its body) a
fresh-context review of the diff against the plan and `CODING_STANDARDS.md`, stating either
"reviewed, no findings" or each finding and whether it is fixed in the PR before merge or filed
as an issue; findings are never fixed silently on `main`. A review pass over a merged change
records its outcome on the tracking issue (#463 records the five-PR retroactive pass). This keeps
the convention checkable in the pull-request history without requiring a second collaborator's
approval.

## Branch protection — admin, once

Two settings on `main`. A pull request cannot apply or verify either, so they stay a setup
step for a repository admin. **Applied 2026-11-12.** Measured both ways with a throwaway
pull request: with the settings off it read `MERGEABLE/CLEAN` having never run `ci.yml`;
with them on it reads `BLOCKED` before any check runs and `CLEAN` only once all eight have
passed. The eight contexts are bound to the GitHub Actions app, so a check by another app
with the same name does not satisfy them.

1. **Require status checks to pass before merging**, selecting all eight jobs `ci.yml`
   schedules — ruff, pytest, shellcheck, evidence, doclinks, docstatus, citation, verdict.
   A red run then keeps the merge button disabled.
2. **Require branches to be up to date before merging.** Without it a stale pull request
   reads `MERGEABLE/CLEAN` and the merge fails on conflicts instead; measured 2026-10-31 on
   #347, where `main` had advanced three commits and the squash-merge was refused. With it,
   the pull request shows `BEHIND` and waits for a refresh instead of failing late.

A pull request whose base is another pull request's branch — a stack — is not covered: the
protection is on `main`, so the top of a stack can still read `CLEAN` while its parent is
red. Check the parent before merging the child.

## Agent skills

### Issue tracker

GitHub issues on `IFoA-ADSWP/tabular-foundation-model`; external PRs are triaged only when the author is not a collaborator. See `docs/issue-tracker.md`.

### Triage labels

Five state roles — `needs-triage`, `needs-info`, `ready-to-build`, `needs-decision`, `wontfix` — plus one category; the state pair was renamed 2026-11-11. Mapping: the Vocabulary section of `docs/issue-tracker.md`.

### Domain docs

Single-context: `GLOSSARY.md` for vocabulary and `docs/adr/` for decisions; index at `docs/README.md`.

## Research workflow

Research and engineering work take different lanes: protocol tickets, pre-registered bars, and four verdicts are defined in `docs/agents/research-workflow.md`.
