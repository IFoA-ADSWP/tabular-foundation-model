# Plan — worktree cleanup after merge

**Status:** implemented — 2026-12-27. **Scope:** `scripts/remove_worktree.sh`, `scripts/new_worktree.sh` message, tests and worktree docs; no run or evidence change.

## What

The 2026-12-27 retro found 14 session worktrees left behind after squash merges: 22 registered
trees and ~12 GB under `tabular-foundation-model-worktrees/`. `new_worktree.sh` only creates;
`gh pr merge --delete-branch` cannot delete a branch checked out in a worktree; and the repo's
worktree docs have no removal step.

- Add `scripts/remove_worktree.sh <branch|path>`: removes a clean registered worktree and its local
  branch after the branch is merged — either already an ancestor of `origin/main`, or pushed
  (`origin` upstream present), not ahead of its local remote-tracking ref, and its remote branch is
  gone. It refuses dirty trees, the main worktree, locked/detached trees, branches with unpushed
  commits and branches whose remote still exists.
- Add `--stale`: sweep clean registered worktrees that pass the same safety checks. Detection uses
  remote-branch deletion plus no unpushed commits, not ancestry, because squash merges leave the
  branch outside `origin/main`'s history.
- Add a cleanup reminder to `new_worktree.sh`'s output and document removal in
  `docs/DEVELOPMENT_ENVIRONMENT.md`, `AGENTS.md` and `scripts/README.md`. The merge workflow ends
  by deleting the session worktree.

## Why

Unremoved worktrees hold a full checkout (~856 MB each: `results/` ~518 MB, `scripts/` ~214 MB,
`data/` ~92 MB; a local `.venv` adds more) and accumulate silently. Cleanup is a completion
criterion, not a memory exercise.

## Verification

- Tests at the CLI seam: `tests/test_remove_worktree.py` uses temporary git repositories and a bare
  remote to pin removal by branch/path, refusal of dirty/main/locked/unpushed/remote-present
  cases, and `--stale` selection (red before green).
- `shellcheck --severity=warning scripts/*.sh`, `ruff`, `doclinks`, `docstatus`, `evidence`,
  `./scripts/check.sh`.
