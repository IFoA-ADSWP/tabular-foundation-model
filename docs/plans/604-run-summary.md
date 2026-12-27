# Plan — summarise a paid run's log without reading it (#604)

**Status:** implemented — 2026-12-27. **Scope:** one read-only helper script, tests and docs; no launcher, transport or evidence change.

## What

Add `scripts/gpu_helpers/summarise_run.py`, a read-only one-pass view (optional `--follow`)
over a paid run's container log and, when present, its `run_<stamp>.json` record:

- accepts a `.log` file, a `run_<stamp>.json` record, a run directory (with `logs/`), or a run
  id under `--outdir` (`$VAST_OUTDIR` or `outputs/gpu-pilot`); default is the newest log;
- prints phase (fits / emit pass x/y / done / finished), elapsed, chunks sealed against chunks
  declared per payload, any warning/stall/suspension line, cost and terminal outcome from the
  record, and the last N non-payload lines;
- never prints a `__ART__` base64 chunk line and drops progress-bar noise from the tail.

## Why

The 2026-11-13 frequency row-scaling launch needed `tail`/`grep` over a 464-line log, mostly
`__ART__` base64 chunks, to answer "is it stuck?" — the exact question that matters when a box
is billing. `watch_run.sh` watches the launcher log and provider state (#432 extends that
view); it does not summarise the container log or chunk/payload progress.

## Verification

- `tests/test_summarise_run.py` (8 tests) covers a fixture log built from the 20261113T095502Z
  shape, a truncated log, a record without an outcome, a finished log with no terminal result,
  run-id/directory/record path resolution, and a missing log error.
- Assertions confirm no `__ART__` payload text, no progress-bar noise, and correct chunk counts.
- `pytest tests/test_summarise_run.py -q`; `ruff check`; `./scripts/check.sh doclinks` and
  `docstatus`.
