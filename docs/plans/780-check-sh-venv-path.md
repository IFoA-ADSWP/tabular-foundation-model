# Plan — check.sh venv fallback must not shadow a caller's PATH (#780)

**Status:** Implemented with this change, 2026-12-28.
**Origin:** #780 (successor to #636; folds in #636's unmet bootstrap-hint item).

## What was wrong

`scripts/check.sh` prepended `$root/.venv/bin` to `PATH` (#747, for #636), so the fake
`pytest`/`ruff` shims `tests/test_check_script.py` puts first on `PATH` were shadowed by the
real tools and `check.sh pytest` recursed on a bootstrapped worktree.

## The fix

Order `PATH` as: caller entries that are not standard system directories (test shims
included) > `$root/.venv/bin` > system directories. A caller shim still wins, while a
bootstrapped worktree still finds `ruff`/`pytest`/`python3` with no `PATH` help
(`env PATH=/usr/bin:/bin ./scripts/check.sh ruff`) — and the system `python3`, which
lacks the lock's packages, no longer wins over the venv interpreter (a plain append
broke the `verdict` check that way).
`need()` hints for the venv tools now name `./scripts/bootstrap_dev.sh` instead of
`pip install …` (#636's residual item); `shellcheck` keeps its system-package hint.

The missing-tool tests now run the copied script in a throwaway git repo with no `.venv`,
which is the no-venv-clone case the acceptance names — in a bootstrapped checkout the
venv legitimately supplies the tool, so "absent" cannot be tested there.

## Verification

- `.venv/bin/pytest tests/test_check_script.py -q` — passes, no recursion.
- `env PATH=/usr/bin:/bin ./scripts/check.sh ruff` — passes with `.venv` present.
- `./scripts/check.sh pytest` — completes in the bootstrapped worktree.
- `bash -n scripts/check.sh`; shellcheck on `scripts/check.sh`.
