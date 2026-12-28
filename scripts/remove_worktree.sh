#!/usr/bin/env bash
# Remove a worktree and its local branch after the branch is done (merged or closed).
#
#   ./scripts/remove_worktree.sh <branch|path>   # remove one worktree
#   ./scripts/remove_worktree.sh --stale         # sweep eligible stale worktrees
#
# A clean worktree is eligible when its remote branch is gone and either:
#   - for an explicit <branch|path> removal, its branch is already an ancestor of origin/main; or
#   - it was pushed to origin and has no local commits beyond its remote-tracking ref (or `gh`
#     confirms a merged PR for that branch when the tracking ref was pruned).
#
# `--stale` uses only the pushed/remote-deleted path, never ancestry: a fresh worktree created at
# origin/main is clean and ancestral but has no work to sweep.
#
# The remote-deleted shape is how a squash-merged PR usually looks: its branch is not an
# ancestry ancestor of main, but its remote branch has been deleted. A closed PR whose remote
# branch was deleted is indistinguishable by git alone and also qualifies.
#
# It refuses the main worktree, locked or detached worktrees, tracked or untracked non-ignored
# changes, branches with unpushed commits, and branches whose remote branch still exists.
# Ignored files (for example `.DS_Store`, caches and `.venv`) are removed with the tree.

set -euo pipefail

usage() {
  cat <<'EOF'
usage: remove_worktree.sh <branch|path>
       remove_worktree.sh --stale

Removes a clean registered worktree and deletes its local branch after it is done. The remote
branch must be gone; an explicit <branch|path> also accepts a branch already merged into
origin/main, while --stale requires pushed evidence (no local commits beyond the remote-tracking
ref, or gh confirming a merged PR when the tracking ref has been pruned).

Ignored files (for example .DS_Store, caches and .venv) are removed with the tree.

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
CALLER_PWD="$(pwd -P)"

TOP="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [ -z "$TOP" ]; then
  die "not inside a git repository"
fi

abs_common_dir() {
  local dir="$1" common
  common="$(git -C "$dir" rev-parse --path-format=absolute --git-common-dir 2>/dev/null ||
    git -C "$dir" rev-parse --git-common-dir)"
  case "$common" in
    /*) printf '%s\n' "$common" ;;
    *) printf '%s\n' "$(cd "$dir" && cd "$common" && pwd -P)" ;;
  esac
}

GIT_COMMON="$(abs_common_dir "$TOP")"
MAIN_ROOT="$(dirname "$GIT_COMMON")"
cd "$MAIN_ROOT"

BASE_REF="origin/main"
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
      if (path == "") return
      if (branch == "") branch = "(detached)"
      printf "%s\t%s\t%s\n", path, branch, locked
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
    /^detached$/ { branch = "(detached)" }
    /^locked/ { locked = 1 }
    END { emit() }
  '
}

is_dirty() {
  local path="$1"
  [ -n "$(git -C "$path" status --porcelain --untracked-files=normal 2>/dev/null || echo dirty)" ]
}

is_registered_worktree() {
  local target="$1" path _branch _locked
  while IFS=$'\t' read -r path _branch _locked; do
    [ "$path" = "$target" ] && return 0
  done < <(worktree_records)
  return 1
}

gh_pr_merged_heads() {
  local branch="$1" origin_url slug
  command -v gh >/dev/null 2>&1 || return 0
  origin_url="$(git remote get-url origin 2>/dev/null || true)"
  slug=""
  case "$origin_url" in
    https://github.com/*|git@github.com:*)
      slug="$(printf '%s' "$origin_url" |
        sed -E -e 's#^[a-zA-Z+]+://[^/]+/##' -e 's#^[^/]+:##' -e 's#(\.git)$##')"
      ;;
  esac
  if [ -n "$slug" ]; then
    gh pr list -R "$slug" --head "$branch" --state merged --limit 20 \
      --json headRefOid --jq '.[] | .headRefOid // empty' 2>/dev/null || true
  else
    gh pr list --head "$branch" --state merged --limit 20 \
      --json headRefOid --jq '.[] | .headRefOid // empty' 2>/dev/null || true
  fi
}

branch_matches_merged_pr_head() {
  local branch="$1" merged_heads="$2" local_sha head_sha
  local_sha="$(git rev-parse "refs/heads/$branch")"
  while IFS= read -r head_sha; do
    [ -n "$head_sha" ] || continue
    if [ "$local_sha" = "$head_sha" ]; then
      return 0
    fi
    if git cat-file -e "${head_sha}^{commit}" 2>/dev/null &&
      git merge-base --is-ancestor "$local_sha" "$head_sha" 2>/dev/null; then
      return 0
    fi
  done <<< "$merged_heads"
  return 1
}

check_branch_removable() {
  local branch="$1"
  local allow_ancestry="${2:-0}"
  local tracking ahead remote_out remote_cfg merge_cfg
  REASON=""

  if ! remote_out="$(git ls-remote --heads origin "$branch" 2>/dev/null)"; then
    REASON="could not query origin for $branch (remote branch status unknown)"
    return 1
  fi
  if [ -n "$remote_out" ]; then
    REASON="remote branch origin/$branch still exists"
    return 1
  fi

  if [ "$allow_ancestry" = "1" ] &&
    git merge-base --is-ancestor "refs/heads/$branch" "$BASE_REF" 2>/dev/null; then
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
    local merged_heads
    merged_heads="$(gh_pr_merged_heads "$branch")"
    if [ -n "$merged_heads" ]; then
      if branch_matches_merged_pr_head "$branch" "$merged_heads"; then
        return 0
      fi
      REASON="branch $branch has local commits not in the merged PR head"
      return 1
    fi
    REASON="branch $branch has no local remote-tracking ref $tracking and no merged PR confirmed"
    return 1
  fi

  ahead="$(git rev-list --count "$tracking..refs/heads/$branch" 2>/dev/null || echo unknown)"
  if [ "$ahead" != "0" ]; then
    REASON="branch $branch has $ahead unpushed/unmerged commit(s) beyond $tracking"
    return 1
  fi
  return 0
}

remove_one() {
  local path="$1"
  local branch="$2"
  local attempt=0
  # Only ignored files can remain after the dirty check; clear them so git can remove the tree.
  git -C "$path" clean -fdX >/dev/null 2>&1 || true
  if ! git worktree remove "$path" 2>/dev/null; then
    if is_registered_worktree "$path"; then
      echo "remove_worktree: git could not remove the registered worktree: $path" >&2
      return 1
    fi
    # On macOS, Finder can recreate .DS_Store while git is deleting the tree, making the final
    # rmdir fail after git has already deregistered the worktree. The tree passed the dirty and
    # branch checks above, so finish the residual directory removal.
    while [ -e "$path" ] && [ "$attempt" -lt 5 ]; do
      rm -rf -- "$path" 2>/dev/null || true
      attempt=$((attempt + 1))
      [ -e "$path" ] || break
      sleep 0.2
    done
    if [ -e "$path" ]; then
      echo "remove_worktree: could not remove residual directory: $path" >&2
      return 1
    fi
    git worktree prune
  fi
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
    if [ "$branch" = "(detached)" ]; then
      echo "kept: $path (detached HEAD)"
      kept=$((kept + 1))
      continue
    fi
    if is_dirty "$path"; then
      echo "kept: $path (dirty)"
      kept=$((kept + 1))
      continue
    fi
    if ! check_branch_removable "$branch" 0; then
      echo "kept: $path ($REASON)"
      kept=$((kept + 1))
      continue
    fi
    remove_one "$path" "$branch"
    removed=$((removed + 1))
  done < <(worktree_records)
  if [ "$removed" -eq 0 ]; then
    echo "remove_worktree: no eligible stale worktrees (kept $kept)"
  else
    echo "remove_worktree: removed $removed stale worktree(s), kept $kept"
  fi
  exit 0
fi

FOUND=0
LOCKED=0
FOUND_PATH=""
FOUND_BRANCH=""

# A branch argument wins over a same-named directory; otherwise treat it as a path.
while IFS=$'\t' read -r path branch locked; do
  [ -n "$path" ] || continue
  if [ "$branch" != "(detached)" ] && [ "$branch" = "$MODE" ]; then
    FOUND=1
    LOCKED="$locked"
    FOUND_PATH="$path"
    FOUND_BRANCH="$branch"
    break
  fi
done < <(worktree_records)

if [ "$FOUND" -ne 1 ]; then
  case "$MODE" in
    /*) CANDIDATE="$MODE" ;;
    *) CANDIDATE="$CALLER_PWD/$MODE" ;;
  esac
  if [ -d "$CANDIDATE" ] && git -C "$CANDIDATE" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    ARG_COMMON="$(abs_common_dir "$CANDIDATE")"
    if [ "$ARG_COMMON" = "$GIT_COMMON" ]; then
      TARGET_PATH="$(cd "$CANDIDATE" && pwd -P)"
      while IFS=$'\t' read -r path branch locked; do
        [ -n "$path" ] || continue
        candidate_path="$(cd "$path" 2>/dev/null && pwd -P || true)"
        if [ "$candidate_path" = "$TARGET_PATH" ]; then
          FOUND=1
          LOCKED="$locked"
          FOUND_PATH="$path"
          FOUND_BRANCH="$branch"
          break
        fi
      done < <(worktree_records)
    fi
  fi
fi

if [ "$FOUND" -ne 1 ]; then
  die "no registered worktree for '$MODE'"
fi
if [ "$FOUND_PATH" = "$MAIN_ROOT" ]; then
  die "refusing to remove the main worktree: $FOUND_PATH"
fi
if [ "$LOCKED" != "0" ]; then
  die "worktree is locked: $FOUND_PATH"
fi
if [ "$FOUND_BRANCH" = "(detached)" ]; then
  die "worktree is detached; refusing to remove without a branch: $FOUND_PATH"
fi
if is_dirty "$FOUND_PATH"; then
  die "worktree is dirty (commit, stash or discard changes first): $FOUND_PATH"
fi
if ! check_branch_removable "$FOUND_BRANCH" 1; then
  die "$REASON"
fi

remove_one "$FOUND_PATH" "$FOUND_BRANCH"
