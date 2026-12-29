#!/usr/bin/env bash
# scripts/check.sh — the single definition of this repository's checks.
#
#   ./scripts/check.sh              # run every check
#   ./scripts/check.sh ruff         # run one
#
# CI invokes this script with a check name; a human runs it with no arguments.
# That shared definition is the point: the workflow must not restate a command,
# or the two drift and "passes locally" stops meaning anything.
#
# Exit codes: 0 all passed · 1 a check failed · 2 usage · 3 a tool is missing.
# With no argument every check runs, even when a tool is missing: one absent binary
# must not hide the checks after it. A real failure (1) outranks a missing tool (3).
#
# issue #257, spec #252.
set -uo pipefail

root="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [ -z "$root" ]; then
  echo "check.sh: not inside a git repository" >&2
  exit 2
fi
cd "$root" || exit 2

# Resolve tools from the repository's own environment (#636) without shadowing
# an explicitly supplied caller PATH (#780). AGENTS.md names `.venv/bin/pytest`
# as the canonical test command, so `env PATH=/usr/bin:/bin ./scripts/check.sh
# ruff` must find `.venv/bin/ruff`, and the system python3 (which lacks the
# lock's packages) must not win over the venv interpreter. But #747's plain
# prepend shadowed the fake-tool shims tests/test_check_script.py puts on PATH
# and made `check.sh pytest` recurse. Order instead: caller entries that are
# not standard system directories (shims, user dirs) > `.venv/bin` > system
# directories. A caller shim still wins; a bare system PATH still finds the venv.
if [ -x "$root/.venv/bin/python3" ]; then
  _venv_bin="$root/.venv/bin"
  _caller_path="" _system_path=""
  _old_ifs="$IFS"; IFS=:
  for _entry in $PATH; do
    case "$_entry" in
      "$_venv_bin"|"") ;;
      /usr/bin|/bin|/usr/sbin|/sbin|/usr/local/bin|/usr/local/sbin)
        _system_path="${_system_path:+$_system_path:}$_entry" ;;
      *)
        _caller_path="${_caller_path:+$_caller_path:}$_entry" ;;
    esac
  done
  IFS="$_old_ifs"; unset _old_ifs _entry
  if [ -n "$_caller_path" ]; then
    PATH="$_caller_path:$_venv_bin"
  else
    PATH="$_venv_bin"
  fi
  [ -n "$_system_path" ] && PATH="$PATH:$_system_path"
  export PATH
  unset _venv_bin _caller_path _system_path
fi

# Deliberately pinned, and cited rather than silent. The GPU helpers carry four
# pre-existing SC2012/SC2016 findings that are intentional (arm names expanded
# into fixed glob paths, and a bootstrap decoded on the far side of a pipe).
# At default severity they fail every run on style, which is how a lint gate
# gets disabled. Raise this floor only after those four are fixed.
SHELLCHECK_SEVERITY="warning"

need() { # need <binary> <install hint>
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "check.sh: required tool '$1' is not installed — $2" >&2
    exit 3
  fi
}

run_ruff() {
  need ruff "run ./scripts/bootstrap_dev.sh to create .venv, or install ruff on PATH"
  echo "== ruff"
  ruff check scripts/ src/ tests/
}

run_pytest() {
  need pytest "run ./scripts/bootstrap_dev.sh to create .venv, or install pytest on PATH"
  echo "== pytest"
  pytest tests/ -q
}

run_shellcheck() {
  need shellcheck "brew install shellcheck, or apt-get install shellcheck"
  echo "== shellcheck (severity >= ${SHELLCHECK_SEVERITY})"
  # shellcheck disable=SC2086  # globs are deliberate: the paid-run scripts and the repo's own
  shellcheck --severity="${SHELLCHECK_SEVERITY}" scripts/*.sh scripts/gpu_helpers/*.sh
}

# The two trees that hold committed experiment evidence. A change here is not forbidden,
# but it must be deliberate: deleting a tracked log or rewriting a record is how evidence
# stops matching the claim that cites it. Raised by the 2026-10-30 retro, after a commit
# deleted seven tracked logs under outputs/ while its own plan asserted the diff was empty.
EVIDENCE_TREES=(outputs results)

run_evidence() {
  local base="${EVIDENCE_BASE:-origin/main}"
  echo "== evidence (${EVIDENCE_TREES[*]} unchanged vs ${base})"
  if ! git rev-parse --verify -q "${base}^{commit}" >/dev/null 2>&1; then
    # Not a missing tool (3): the comparison could not be made. A check that cannot run is a
    # failed check, not an absent binary.
    echo "check.sh: cannot compare evidence: '${base}' is not a commit here." >&2
    echo "  Fetch it (git fetch origin main) or set EVIDENCE_BASE." >&2
    return 1
  fi

  # Committed drift *and* pending drift. A staged `git add -A` of a deleted log is invisible to
  # a commit-range diff, which is exactly how one such deletion reached a commit. Untracked
  # files are excluded on purpose: mock runs write scratch under outputs/ every time.
  # EVIDENCE_PENDING=staged limits "pending" to the index: the pre-commit hook judges what the
  # commit will carry, not unrelated edits already sitting in the worktree.
  local changed pending
  changed="$(git diff --name-status "${base}"...HEAD -- "${EVIDENCE_TREES[@]}")"
  case "${EVIDENCE_PENDING:-worktree}" in
    worktree)
      pending="$(git status --porcelain --untracked-files=no -- "${EVIDENCE_TREES[@]}")"
      ;;
    staged)
      # Mid-merge (#548): staged-versus-HEAD is mostly the merge itself — everything
      # the incoming branch added sits staged against the pre-merge HEAD. Diffing the
      # index against MERGE_HEAD instead leaves only staged content that differs from
      # the incoming tree, which is a genuine local change and still drift.
      if git rev-parse -q --verify MERGE_HEAD >/dev/null 2>&1; then
        pending="$(git diff --cached --name-status MERGE_HEAD -- "${EVIDENCE_TREES[@]}")"
      else
        pending="$(git diff --cached --name-status -- "${EVIDENCE_TREES[@]}")"
      fi
      ;;
    *)
      echo "check.sh: unknown EVIDENCE_PENDING='${EVIDENCE_PENDING:-}' (expected worktree or staged)" >&2
      return 1
      ;;
  esac
  if [ -z "$changed" ] && [ -z "$pending" ]; then
    echo "evidence trees unchanged"
    return 0
  fi

  if [ "${EVIDENCE_CHANGE_OK:-0}" = "1" ]; then
    echo "evidence trees CHANGED — allowed by EVIDENCE_CHANGE_OK=1:"
    [ -n "$changed" ] && printf '%s\n' "$changed"
    [ -n "$pending" ] && printf '%s\n' "$pending"
    return 0
  fi

  echo "evidence trees CHANGED — these hold committed experiment evidence:" >&2
  [ -n "$changed" ] && printf '%s\n' "$changed" >&2
  [ -n "$pending" ] && printf '%s\n' "$pending" >&2
  echo "  A deletion or rewrite here is evidence drift; a deliberate one is a decision." >&2
  echo "  Locally: EVIDENCE_CHANGE_OK=1 ./scripts/check.sh evidence" >&2
  echo "  CI: add the 'evidence-change' label to the pull request." >&2
  return 1
}

# References in docs/, outside the citation tiers (plans, archive) and outside the
# git-ignored run trees. A plan cites a file as history; a document that says a run writes
# outputs/<dir>/manifest.json describes a shape. Neither is a promise the tree can keep.
run_doclinks() {
  need python3 "run ./scripts/bootstrap_dev.sh to create .venv, or install Python 3 on PATH"
  echo "== doclinks (references in docs/, citations skipped)"
  python3 scripts/check_doc_links.py --dir docs --dir .opencode
}

# Every report in the three tiers must say what it is: current, historical, proposed.
# Without that, a reader cannot tell the design as built from a plan since overtaken.
run_docstatus() {
  need python3 "run ./scripts/bootstrap_dev.sh to create .venv, or install Python 3 on PATH"
  echo "== docstatus (every report states what it is)"
  python3 scripts/check_doc_status.py
}

run_citation() {
  need python3 "run ./scripts/bootstrap_dev.sh to create .venv, or install Python 3 on PATH"
  echo "== citation (every cited run has a capture)"
  python3 scripts/check_citations.py --root .
}

run_verdict() {
  need python3 "run ./scripts/bootstrap_dev.sh to create .venv, or install Python 3 on PATH"
  echo "== verdict (the null band matches the committed analysis)"
  # The band the decision log cites is 0.010; the tool must still produce it from the anchor.
  python3 scripts/analyses/verdict.py --run results/20261031T021845Z --reps 1000 --expect-band 0.010
}

usage() {
  echo "usage: $(basename "$0") [ruff|pytest|shellcheck|evidence|doclinks|docstatus|citation|verdict|all]" >&2
  exit 2
}

run_check() { # run_check <ruff|pytest|shellcheck|evidence|doclinks|docstatus|citation|verdict>
  case "$1" in
    ruff)       run_ruff ;;
    pytest)     run_pytest ;;
    shellcheck) run_shellcheck ;;
    evidence)   run_evidence ;;
    doclinks)   run_doclinks ;;
    citation)   run_citation ;;
    docstatus)  run_docstatus ;;
    verdict)    run_verdict ;;
  esac
}

case "${1:-all}" in
  ruff|pytest|shellcheck|evidence|doclinks|docstatus|citation|verdict) run_check "$1" ;;
  all)
    status=0
    missing=0
    for check in ruff pytest shellcheck evidence doclinks docstatus citation verdict; do
      # The subshell is load-bearing: need() exits 3 when a tool is absent, and without
      # it that exit would end the script and hide every check after this one.
      ( run_check "$check" )
      case $? in
        0) ;;
        3) missing=1 ;;
        *) status=1 ;;
      esac
    done
    [ "$status" -eq 0 ] || exit 1
    [ "$missing" -eq 0 ] || exit 3
    exit 0
    ;;
  *) usage ;;
esac
