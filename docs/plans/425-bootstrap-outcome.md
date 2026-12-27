# Plan — a failed bootstrap reaches the launcher as a failure (#425)

**Status:** implemented — 2026-12-27. **Scope:** paid-run path only (`bootstrap_pilot.sh`, `vast_run.sh`, mock and tests); no paid run.

## What

Make the box report its own outcome and make the launcher act on it, instead of treating
`BOOTSTRAP FINISHED` as success:

- `scripts/gpu_helpers/bootstrap_pilot.sh` — the EXIT trap emits a terminal
  `########## BOOTSTRAP RESULT outcome=<ran|refused|failed> rc=<n> reason=<text> ##########`
  line before `BOOTSTRAP FINISHED`. `ran` on a clean exit; `refused` for deliberate stops
  before work (mode/argument/GPU/clone checks, preflight licence/weights failure, with the
  preflight reason named); `failed` for work that did not complete (benchmark or gate
  non-zero, incomplete fair-test primary targets, re-emit failure).
- `scripts/gpu_helpers/vast_run.sh` — parses the terminal result after the poll sees
  `BOOTSTRAP FINISHED`. A missing marker, an unrecognised marker, a non-`ran` outcome, or a
  non-zero result rc sets `RUN_RC=1` and prints a `REFUSING:` line naming the outcome and
  reason (fail closed). Over ssh the bootstrap's own exit status is the result. The outcome
  and reason are written to the run record as `outcome` / `outcome_reason`; the ledger
  migrates as for any new record field (#416).
- `scripts/gpu_helpers/mock_vastai.sh` — emits a clean `ran` result by default, with
  overrides (`MOCK_BOOTSTRAP_OUTCOME`, `MOCK_BOOTSTRAP_RC`, `MOCK_BOOTSTRAP_REASON`,
  `MOCK_NO_RESULT`) so tests can model refused, failed, missing and malformed results.
- `docs/REPRODUCIBILITY_RUNBOOK.md` — records the terminal result marker and the two new
  record fields.

## Why

Measured 2026-11-04: a box whose bootstrap refused at the weight fetch (`PREFLIGHT FAILED`)
printed the same `BOOTSTRAP FINISHED` marker as a clean run, and the launcher's success
condition was that string — so the launcher exited 0 and a dead batch looked like a clean
one. The only signal was `verified=0`, which a legitimately sparse batch also produces.
The 2026-11-11 triage brief covering #423 and #425 named a terminal result marker and a
fail-closed launcher as the fix; #423's leak-preflight half landed in PR #704, leaving this
half. #425's acceptance list is the contract.

## Verification

- New `tests/test_bootstrap_outcome.py`: clean launch records `ran` and exits 0; refused /
  failed / missing / unrecognised / duplicate result markers and `ran`-with-non-zero-rc all
  exit non-zero and record outcome and reason; a stalled box kept for its capture keeps the
  stall reason; a refused payload records `failed`, not `ran`; the real bootstrap emits
  `refused` with the preflight reason on a stubbed preflight failure, `failed` for a benchmark
  or gate child exiting 2/3 (not `refused`), and `ran` on a clean benchmark exit.
- `pytest tests/test_bootstrap_outcome.py tests/test_pilot2_seed_passthrough.py
  tests/test_benchmark_probe_path.py tests/test_launch_ceilings.py tests/test_gpu_ledger.py -q`
- `shellcheck --severity=warning scripts/gpu_helpers/*.sh` and `./scripts/check.sh` green.
