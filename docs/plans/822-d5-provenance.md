# Plan — D5 model-version provenance through the shared resolver (#822)

**Status:** implemented — 2026-12-27. **Scope:** `scripts/diagnostics/d5_eudirectlapse.py` and its tests; no run or evidence change.

## What

- `tabpfn_provenance` now uses the shared `model_version.explicit_model_path()` (env → repo
  `.env` → `TABPFN_ENV_FILE`) and asks `tabpfn.model_loading.resolve_model_version` /
  `resolve_model_path` for the label and the resolved checkpoint file, exactly as the package
  does. It no longer parses a filename itself or infers `v2_5` from `tabpfn.__version__`; it also
  records `resolution_reason` when the package helpers cannot resolve. An explicit
  `model_path="auto"` is preserved: it asks the package for its default and ignores the env path.
- `_local_model_path` normalises the value before the local constructor and refuses only a
  bare hosted-client label such as `v3_default` (a clear `SystemExit` naming the local package's
  filename/path or `auto`); a bare cached `.ckpt` filename, a not-yet-downloaded path and
  `"auto"` are accepted because the package resolves/downloads them. `main` reads its default
  through `explicit_model_path()` instead of `os.environ`; `--skip-regimes` does not refuse a
  hosted label since no model is constructed.
- Tests cover the shared resolver + package-label seam, `auto` resolving through the package
  default and ignoring env when explicit, hosted-label refusal, acceptance of bare filenames and
  not-yet-downloaded paths, `--model-path` precedence, and `--skip-regimes` staying model-free.

## Why

From the #463 retrospective review of #455 (and the #822 issue): `tabpfn_provenance` labelled
`v3_default` iff the filename contained it, otherwise recorded the basename as the version, and
inferred `v2_5` from `tabpfn.__version__.startswith("6.")`; a missing path still labelled
`v3_default`, and a hosted label passed via `TABPFN_MODEL_PATH` crashed the local constructor
deep in the package. It also duplicated env resolution instead of using `explicit_model_path()`.

## Verification

- `pytest tests/test_d5_eudirectlapse.py -q` (54 passed).
- `ruff check` on the changed Python; `./scripts/check.sh doclinks`, `docstatus`, `evidence`.
