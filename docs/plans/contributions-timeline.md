# Plan — cross-repository contributions timeline

**Status:** implemented — 2026-12-21 (initial map). **Scope:** documentation only; no code, runs, spend
or evidence change.

## What

Add [`docs/CONTRIBUTIONS_TIMELINE.md`](../CONTRIBUTIONS_TIMELINE.md) as a snapshot of research milestones
across the `IFoA-ADSWP` tabular-foundation-model repositories, and link it from `docs/README.md` and the
plans index.

The page covers:

- the seven repositories in scope: `tabular-foundation-model`, `tabpfn-reserving`,
  `nano-tabpfn-speedrun`, `tfm-benchmarking-finetuning`, `tfm-harness`, `tfm-explainability` and the
  supporting `fm4sd` corpus fork;
- one chronological master table of milestones (reports, results, verdicts, releases, paper packages,
  shared evidence-infrastructure steps and conference/talk dissemination), each with date, repository
  (or the `ADSWP TFM programme` pseudo-repository), milestone and commit/tag/PR/document/event
  evidence;
- repository-level entry points and known open items at the snapshot date;
- the commands used to refresh the map from git and GitHub.

## Why

The programme now spans several repositories and multiple model-version eras. A reader cannot see from
any single repository when the benchmark, reserving, speedrun, paper archive, evidence-harness and
explainability lines landed relative to one another. This page is the first single map; it also records
the scope decision (milestone-level, ADSWP TFM family plus the supporting literature fork; personal repos
and people-level attribution excluded).

## Rules used

- Milestone granularity, not every commit.
- Dates are the result/document date recorded by the owning repository where one exists, otherwise the
  commit/tag date; the evidence column exposes dates that differ from a later merge date.
- Every row cites a commit, tag, PR/issue, owning document or event page (or, for a private local
  record such as the 24 Nov York Actuarial Society date, names the programme record and its limits);
  this page never becomes the authority for a number or verdict.
- Model versions remain owned by the repositories' version records; the timeline only names them where the
  milestone itself depends on the version transition.

## Verification

- `./scripts/check.sh doclinks` — the new page and index links resolve.
- `./scripts/check.sh docstatus` — existing report tiers and the plans index remain consistent.
- No `src/`, `tests/`, `scripts/`, `outputs/` or `results/` changes.
