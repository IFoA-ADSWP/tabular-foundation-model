# Plan — worktree cleanup after merge

**Status:** implemented — 2026-12-27. **Scope:** `scripts/remove_worktree.sh`, `scripts/new_worktree.sh` message, tests and worktree docs; no run or evidence change.

## What

The 2026-12-27 retro found 14 session worktrees left behind after squash merges: a `git worktree
list` showed 22 registered trees and `du -sh` measured ~12 GB under
`tabular-foundation-model-worktrees/`. `new_worktree.sh` only creates; `gh pr merge --delete-branch`
cannot delete a branch checked out in a worktree; and the repo's worktree docs have no removal
step.

- Add `scripts/remove_worktree.sh <branch|path>`: removes a clean registered worktree and its local
  branch once the remote branch is gone and either the branch is already an ancestor of
  `origin/main` (explicit removal only), or it was pushed (`origin` upstream present), has no local
  commits beyond its remote-tracking ref, and its remote branch was deleted — with a `gh` merged-PR
  fallback when the tracking ref was pruned, matching the local branch tip to a merged PR's
  `headRefOid` (or an ancestor when the object exists locally). It refuses the main worktree, locked/detached trees,
  tracked or untracked non-ignored changes, branches with unpushed commits and branches whose
  remote still exists. Ignored files such as `.DS_Store` and `.venv` are removed with the tree.
  The remote-deleted path cannot distinguish a squash merge from a closed PR whose branch was
  deleted; both qualify.
- Add `--stale`: sweep clean registered worktrees using only the pushed/remote-deleted evidence, not
  ancestry — a fresh worktree at `origin/main` is clean and ancestral but has no work to sweep.
- Add a cleanup reminder to `new_worktree.sh`'s output and document removal in
  `docs/DEVELOPMENT_ENVIRONMENT.md`, `AGENTS.md`, `CONTRIBUTING.md` and `scripts/README.md`. The
  merge workflow ends by deleting the session worktree. Cross-repo resume/workload/global steering
  lives outside this repository and is not part of this change.

## Why

A `du -sh` measurement on 2026-12-27 put each session checkout at ~856 MB (`results/` ~518 MB,
`scripts/` ~214 MB, `data/` ~92 MB; a local `.venv` adds more), accumulating silently. Cleanup is a
completion criterion, not a memory exercise.

## Amendment — macOS metadata recreation (2026-12-28)

The first merged cleanup still hit a race on its own worktree: macOS Finder recreated `.DS_Store`
while `git worktree remove` was deleting the tree, so the final rmdir failed after git had
deregistered it and left the directory behind. `remove_one` now runs plain `git worktree remove`
(no `--force`); on failure it falls back only if git has already deregistered the worktree, then
removes the residual directory with up to five `rm -rf` attempts and `git worktree prune` before
deleting the branch. A still-registered failure refuses. Both paths are pinned by
`test_falls_back_when_git_deregisters_then_leaves_the_directory` and
`test_refuses_when_git_worktree_remove_fails_but_the_tree_is_still_registered`.

## Verification

- Tests at the CLI seam: `tests/test_remove_worktree.py` uses temporary git repositories and a bare
  remote to pin removal by branch/path, ignored-file cleanup, ancestry-only explicit removal,
  refusal of dirty/main/locked/detached/unpushed/remote-present cases, pruned-tracking fallback and
  `--stale` selection (red before green).
- `shellcheck --severity=warning scripts/*.sh`, `ruff`, `doclinks`, `docstatus`, `evidence`,
  `./scripts/check.sh`.
