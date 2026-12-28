#!/usr/bin/env bash
# Remove a worktree and its local branch after the branch is done (merged or abandoned).
#
#   ./scripts/remove_worktree.sh <branch|path>   # remove one worktree
#   ./scripts/remove_worktree.sh --stale         # sweep eligible stale worktrees
#
# A clean worktree is eligible when its branch is already an ancestor of origin/main, or was
# pushed to origin and the remote branch is now gone with no local commits beyond the
# remote-tracking ref. The second case is how a squash-merged PR is recognised: its branch is
# not an ancestry ancestor of main, but its remote branch has been deleted.
#
# It refuses the main worktree, locked or detached worktrees, dirty trees, branches with
# unpushed commits, and branches whose remote branch still exists.

set -euo pipefail

usage() {
  cat <<'EOF'
usage: remove_worktree.sh <branch|path>
       remove_worktree.sh --stale

Removes a clean registered worktree and deletes its local branch once the branch is merged:
already an ancestor of origin/main, or pushed to origin with the remote branch gone and no
local commits beyond the remote-tracking ref.

  <branch|path>  remove that worktree
  --stale        sweep all eligible clean worktrees, keeping dirty/unmerged ones and printing why
EOF
}

die() {
  echo "remove_worktree: $*" >&2
  exit 1
}

if [ $# -ne 1 ]; then
  usage >&2
  exit 2
fi
MODE="$1"

TOP="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [ -z "$TOP" ]; then
  die "not inside a git repository"
fi
git_common_dir() {
  git -C "$1" rev-parse --path-format=absolute --git-common-dir 2>/dev/null ||
    git -C "$1" rev-parse --git-common-dir
}
GIT_COMMON="$(git_common_dir "$TOP")"
case "$GIT_COMMON" in
  /*) ;;
  *) GIT_COMMON="$(cd "$TOP" && cd "$GIT_COMMON" && pwd -P)" ;;
esac
MAIN_ROOT="$(dirname "$GIT_COMMON")"
cd "$MAIN_ROOT"

BASE_REF="${WORKTREE_BASE_REF:-origin/main}"
if ! git rev-parse --verify --quiet "${BASE_REF}^{commit}" >/dev/null; then
  if git rev-parse --verify --quiet "main^{commit}" >/dev/null; then
    BASE_REF="main"
  else
    die "neither origin/main nor main exists; cannot check whether a branch is merged"
  fi
fi

worktree_records() {
  git worktree list --porcelain | awk '
    function emit() {
      if (path != "") printf "%s\t%s\t%s\n", path, branch, locked
    }
    /^worktree / {
      emit()
      path = substr($0, 10)
      branch = ""
      locked = 0
    }
    /^branch / {
      branch = substr($0, 8)
      sub(/^refs\/heads\//, "", branch)
    }
    /^detached$/ { branch = "" }
    /^locked/ { locked = 1 }
    END { emit() }
  '
}

check_branch_removable() {
  local branch="$1"
  local tracking ahead remote_out remote_cfg merge_cfg
  REASON=""

  if git merge-base --is-ancestor "refs/heads/$branch" "$BASE_REF" 2>/dev/null; then
    return 0
  fi

  remote_cfg="$(git config --get "branch.$branch.remote" || true)"
  merge_cfg="$(git config --get "branch.$branch.merge" || true)"
  if [ "$remote_cfg" != "origin" ] || [ "$merge_cfg" != "refs/heads/$branch" ]; then
    REASON="branch $branch has no origin upstream (never pushed, or not merged into $BASE_REF)"
    return 1
  fi

  tracking="refs/remotes/origin/$branch"
  if ! git show-ref --verify --quiet "$tracking"; then
    REASON="branch $branch has no local remote-tracking ref $tracking to prove no unpushed commits"
    return 1
  fi

  ahead="$(git rev-list --count "$tracking..refs/heads/$branch" 2>/dev/null || echo unknown)"
  if [ "$ahead" != "0" ]; then
    REASON="branch $branch has $ahead unpushed/unmerged commit(s) beyond $tracking"
    return 1
  fi

  if ! remote_out="$(git ls-remote --heads origin "$branch" 2>/dev/null)"; then
    REASON="could not query origin for $branch (remote branch status unknown)"
    return 1
  fi
  if [ -n "$remote_out" ]; then
    REASON="remote branch origin/$branch still exists"
    return 1
  fi
  return 0
}

remove_one() {
  local path="$1"
  local branch="$2"
  git worktree remove "$path"
  git branch -D "$branch" >/dev/null
  echo "removed worktree: $path (branch $branch)"
}

if [ "$MODE" = "--stale" ]; then
  removed=0
  kept=0
  while IFS=$'\t' read -r path branch locked; do
    [ -n "$path" ] || continue
    if [ "$path" = "$MAIN_ROOT" ]; then
      continue
    fi
    if [ "$locked" != "0" ]; then
      echo "kept: $path (locked)"
      kept=$((kept + 1))
      continue
    fi
    if [ -z "$branch" ]; then
      echo "kept: $path (detached HEAD)"
      kept=$((kept + 1))
      continue
    fi
    if [ -n "$(git -C "$path" status --porcelain --untracked-files=normal 2>/dev/null || echo dirty)" ]; then
      echo "kept: $path (dirty)"
      kept=$((kept + 1))
      continue
    fi
    if ! check_branch_removable "$branch"; then
      echo "kept: $path ($REASON)"
      kept=$((kept + 1))
      continue
    fi
    remove_one "$path" "$branch"
    removed=$((removed + 1))
  done < <(worktree_records)
  git worktree prune
  if [ "$removed" -eq 0 ]; then
    echo "remove_worktree: no eligible stale worktrees (kept $kept)"
  else
    echo "remove_worktree: removed $removed stale worktree(s), kept $kept"
  fi
  exit 0
fi

TARGET_PATH=""
TARGET_BRANCH=""

# A path argument must be a directory inside this same repository's worktree set.
if [ -d "$MODE" ] && git -C "$MODE" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  ARG_COMMON="$(git_common_dir "$MODE")"
  case "$ARG_COMMON" in
    /*) ;;
    *) ARG_COMMON="$(cd "$MODE" && cd "$ARG_COMMON" && pwd -P)" ;;
  esac
  if [ "$ARG_COMMON" = "$GIT_COMMON" ]; then
    TARGET_PATH="$(cd "$MODE" && pwd -P)"
  fi
fi
if [ -z "$TARGET_PATH" ]; then
  TARGET_BRANCH="$MODE"
fi

FOUND=0
LOCKED=0
FOUND_PATH=""
FOUND_BRANCH=""
while IFS=$'\t' read -r path branch locked; do
  [ -n "$path" ] || continue
  if [ -n "$TARGET_PATH" ]; then
    candidate_path="$(cd "$path" 2>/dev/null && pwd -P || true)"
    if [ "$candidate_path" = "$TARGET_PATH" ]; then
      FOUND=1
      LOCKED="$locked"
      FOUND_PATH="$path"
      FOUND_BRANCH="$branch"
      break
    fi
  elif [ "$branch" = "$TARGET_BRANCH" ]; then
    FOUND=1
    LOCKED="$locked"
    FOUND_PATH="$path"
    FOUND_BRANCH="$branch"
    break
  fi
done < <(worktree_records)

if [ "$FOUND" -ne 1 ]; then
  die "no registered worktree for '$MODE'"
fi
if [ "$FOUND_PATH" = "$MAIN_ROOT" ]; then
  die "refusing to remove the main worktree: $FOUND_PATH"
fi
if [ "$LOCKED" != "0" ]; then
  die "worktree is locked: $FOUND_PATH"
fi
if [ -z "$FOUND_BRANCH" ]; then
  die "worktree is detached; refusing to remove without a branch: $FOUND_PATH"
fi
if [ -n "$(git -C "$FOUND_PATH" status --porcelain --untracked-files=normal 2>/dev/null || echo dirty)" ]; then
  die "worktree is dirty (commit, stash or discard changes first): $FOUND_PATH"
fi
if ! check_branch_removable "$FOUND_BRANCH"; then
  die "$REASON"
fi

remove_one "$FOUND_PATH" "$FOUND_BRANCH"
git worktree prune
