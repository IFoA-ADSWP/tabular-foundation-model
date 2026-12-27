# Plan — seed-range guards on the paid path and pilot runner (#826)

**Status:** implemented — 2026-12-27. **Scope:** `scripts/gpu_helpers/vast_run.sh`, new read-only `scripts/gpu_helpers/declared_seeds.py`, `scripts/run_pilot.py`, tests; no run or evidence change.

## What

- `scripts/gpu_helpers/declared_seeds.py`: prints the seed count of a declared pilot experiment
  from the committed registry (using `src/experiment_spec.py`), the watchdog for `vast_run.sh`.
- `scripts/gpu_helpers/vast_run.sh`: when `--experiment` is set and `--seeds` is omitted, the
  poll-window guard counts the declared range (not 1), or refuses before provisioning if the
  count cannot be read.
- `scripts/run_pilot.py`: `_parse_seeds` refuses duplicate seeds (e.g. `--seeds 331,331`) with a
  named error; the manifest's null-`preregistration` comment now states what null actually means
  (no declared multi-seed pre-registration: no declared experiment, or a single-seed declaration;
  an ad-hoc multi-seed run is allowed and carries null).
- Tests: declared-cell poll refusal in `tests/test_pilot2_seed_passthrough.py`; duplicate seeds
  and the ad-hoc manifest in `tests/test_pilot_registry.py`; every committed pilot experiment
  carrying a preregistration has its file on disk in `tests/test_experiment_spec.py`.

## Why

From the retrospective review of #452 for #463 (filed as #826): `vast_run.sh` counted
`SEED_COUNT=1` whenever `--seeds` was omitted, while #452 made an omitted `--seeds` against a
multi-seed declaration run the whole range. `vast_run.sh --experiment
spanish_motor_lapse_cell` therefore passed the guard (1 seed) and ran 26 seeds past its poll
window. The CLI pilot path also accepted duplicate seeds, and the manifest comment overclaimed
what `preregistration: null` meant.

## Verification

- `pytest tests/test_pilot2_seed_passthrough.py tests/test_pilot_registry.py
  tests/test_experiment_spec.py -q`.
- `shellcheck --severity=warning scripts/gpu_helpers/*.sh`; `ruff check`; `./scripts/check.sh`.
