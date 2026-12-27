# Plan — close the box-environment seam the audit missed (#827)

**Status:** implemented — 2026-12-27. **Scope:** `scripts/gpu_helpers/vast_run.sh` forwarding list, the environment audit tests; no run or evidence change.

## What

- **Audit readers properly.** `tests/test_pilot2_seed_passthrough.py` now scans the files the box
  actually reads beyond `bootstrap_pilot.sh` and `run_pilot.py`: `fetch_weights.py`, and the real
  model-version implementation (`tfm_harness.model_version` behind the `src/model_version.py`
  shim). The Python scanner is AST-based and resolves module-level string constants
  (`_ENV_KEY`, `EXPECTED_CHECKPOINT_ENV`); the shell scanner uses shlex so comments and quoted
  strings no longer count as reads.
- **Forward operator settings the box honours.** `vast_run.sh` now forwards `TABPFN_MODEL_PATH`,
  `TABPFN_ENV_FILE`, `HF_TOKEN` and `HUGGINGFACE_HUB_TOKEN`; `XDG_CACHE_HOME` is listed as
  box-OS environment (not forwarded — a laptop path points nowhere on the rented box).
  Forwarding preserves an operator setting; the value must still be box-resolvable (a label for
  the hosted client, a path/file the box can see for the local package). The test harness strips
  ambient credentials before building an onstart payload so no live token reaches a temp capture.
- **Stop forwarding `TFM_WEIGHTS_MANIFEST`.** It is box-computed: `bootstrap_pilot.sh` writes
  `/tmp/tfm_weights.json` and exports the variable itself, overwriting any forwarded operator
  path. It moves to the audit's `_BOX_COMPUTED` list so the pass-through loop no longer offers a
  control the box would silently replace.
- Tests assert the audit sees the readers (including `fetch_weights.py` and the model-version
  source), comments/strings are not reads, operator env values appear in the generated onstart
  payload, and `TFM_WEIGHTS_MANIFEST` is box-computed not forwarded.

## Why

From the #463 retrospective review of #456 (filed as #827): the seam audit regexed only two files
and counted comments as reads, missing `TABPFN_MODEL_PATH`/`TABPFN_ENV_FILE`/
`TFM_EXPECT_CHECKPOINT` and `fetch_weights.py`'s variables (and never asserted the generated
onstart payload); `TFM_WEIGHTS_MANIFEST` was forwarded then unconditionally overwritten by
bootstrap.

## Verification

- `pytest tests/test_pilot2_seed_passthrough.py -q` (28 passed).
- `shellcheck --severity=warning scripts/gpu_helpers/*.sh`; `ruff check`; `./scripts/check.sh`.
