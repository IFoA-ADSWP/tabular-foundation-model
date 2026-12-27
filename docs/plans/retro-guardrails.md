# Plan — retro guardrails: staged-only evidence check in the pre-commit hook

**Status:** implemented — 2026-12-21. **Scope:** local check tooling and docs only; no evidence change.

## What

Add an `EVIDENCE_PENDING` mode to `./scripts/check.sh evidence` and use it in the repo pre-commit hook:

- `worktree` (default) keeps the existing behaviour: committed drift and pending worktree/index drift
  both fail, so a manual or CI run still sees everything.
- `staged` restricts pending drift to `git diff --cached` — the commit about to be made. The pre-commit
  hook passes `EVIDENCE_PENDING=staged`, so unrelated edits already sitting in the working tree under
  `outputs/` or `results/` do not refuse an unrelated commit.
- An unknown value is a named failure rather than a silent fallback.

## Why

The 2026-12-21 session hit the local pre-commit gate with a pre-existing modified
`results/20261121T153848Z/.DS_Store` that was never staged. `./scripts/check.sh evidence` read it from
`git status --porcelain`, so both docs commits were refused and had to use `--no-verify`. The CI job is
unaffected (clean checkouts), but the local hook should judge the staged commit, not unrelated dirt.

## Verification

- New tests in `tests/test_check_script.py`: staged mode ignores an unstaged evidence edit, staged mode
  still refuses a staged edit, and an unknown mode fails.
- `pytest tests/test_check_script.py -q` and `./scripts/check.sh evidence` (with `EVIDENCE_PENDING=staged`
  in the hook) pass locally.
- `./scripts/check.sh doclinks` and `./scripts/check.sh docstatus` pass.
