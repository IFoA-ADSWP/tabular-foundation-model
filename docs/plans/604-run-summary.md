# Plan — summarise a paid run's log without reading it (#604)

**Status:** implemented — 2026-12-27. **Scope:** one read-only helper script, tests and docs; no launcher, transport or evidence change.

## What

Add `scripts/gpu_helpers/summarise_run.py`, a read-only one-pass view (optional `--follow`)
over a paid run's container log and, when present, its `run_<stamp>.json` record:

- accepts a `.log` file, a `run_<stamp>.json` record, a run directory (with `logs/`), or a run
  id under `--outdir` (`$VAST_OUTDIR` or `outputs/gpu-pilot`); default is the newest log;
- prints phase (fits / emit pass x/y / done / finished), elapsed (live from the run stamp when
  no record exists yet, and against `--ceiling-minutes` when given), chunks sealed against
  chunks declared per payload, any warning/stall/suspension line (redacted), cost and terminal
  outcome from the record, and the last N non-payload lines;
- reads markers glued to a payload line's tail and seals a chunk by its declared `lines=k`
  count as well as the end marker (#566);
- never prints a base64 payload line (prefix or content), and drops progress-bar noise from
  the tail.

## Why

The 2026-11-13 frequency row-scaling launch needed `tail`/`grep` over a 464-line log, mostly
`__ART__` base64 chunks, to answer "is it stuck?" — the exact question that matters when a box
is billing. `watch_run.sh` watches the launcher log and provider state (#432 extends that
view); it does not summarise the container log or chunk/payload progress.

## Verification

- `tests/test_summarise_run.py` (19 tests) covers a fixture log built from the 20261113T095502Z
  shape, a truncated log, glued end markers, sealing by declared line count, repeated chunks
  across passes, multi-payload counts, payloads in prefixed/warning lines, malformed/non-object
  JSON records, string timestamps, live elapsed/ceiling, run-id/directory/record path
  resolution, a directory with an empty `logs/` subdir, default newest, and a missing log error.
- Assertions confirm no payload/base64 text, no progress-bar noise, and correct chunk counts.
- `pytest tests/test_summarise_run.py -q`; `ruff check`; `./scripts/check.sh doclinks` and
  `docstatus`.
