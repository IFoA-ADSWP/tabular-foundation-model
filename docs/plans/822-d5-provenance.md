# Plan — D5 model-version provenance through the shared resolver (#822)

**Status:** implemented — 2026-12-27. **Scope:** `scripts/diagnostics/d5_eudirectlapse.py` and its tests; no run or evidence change.

## What

- `tabpfn_provenance` now uses the shared `model_version.explicit_model_path()` (env → repo
  `.env` → `TABPFN_ENV_FILE`) and asks `tabpfn.model_loading.resolve_model_version` /
  `resolve_model_path` for the label and the resolved checkpoint file, exactly as the package
  does. It no longer parses a filename or infers `v2_5` from `tabpfn.__version__`; it also
  records `resolution_reason` when the package helpers cannot resolve.
- `_local_model_path` validates the value before the local constructor: a real `.ckpt` file or
  `"auto"` is accepted; a hosted label such as `v3_default` or a missing path is refused with a
  named `SystemExit` explaining the local package needs a file path. `main` reads its default
  through `explicit_model_path()` instead of `os.environ`.
- Tests cover the shared resolver + package-label seam, `auto` resolving through the package
  default, hosted-label refusal, and `main` taking the path from the shared resolver.

## Why

From the #463 retrospective review of #455 (and the #822 issue): `tabpfn_provenance` labelled
`v3_default` iff the filename contained it, otherwise recorded the basename as the version, and
inferred `v2_5` from `tabpfn.__version__.startswith("6.")`; a missing path still labelled
`v3_default`, and a hosted label passed via `TABPFN_MODEL_PATH` crashed the local constructor
deep in the package. It also duplicated env resolution instead of using `explicit_model_path()`.

## Verification

- `pytest tests/test_d5_eudirectlapse.py -q` (54 passed).
- `ruff check` on the changed Python; `./scripts/check.sh doclinks`, `docstatus`, `evidence`.
