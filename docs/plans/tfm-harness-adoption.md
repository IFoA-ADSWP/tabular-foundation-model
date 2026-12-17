# Plan — adopt pinned tfm-harness as the shared evidence kernel

**Status:** current

## What

Extract the evidence kernel (`provenance`, `run_capture`, `capture_reader`, `metrics`,
`rescore`, `model_version`) into the private MIT repository
[`IFoA-ADSWP/tfm-harness`](https://github.com/IFoA-ADSWP/tfm-harness) at tag `v0.1.3`
(source commit `b61dce21564d6999035475ac12b10dccd1bd7c09`), and make this repository its
first live consumer:

- pin `tfm-harness @ v0.1.3` in `requirements.txt` and `scripts/bootstrap_dev.sh`
  (private HTTPS tag authenticated by the read-only `TFM_HARNESS_TOKEN` PAT secret on CI
  install steps; `requirements.lock` keeps the public dependency set and `tfm-harness` is
  installed separately above the lock at the same pinned tag; local work may set
  `TFM_HARNESS_PATH` to an editable checkout);
- replace the six local modules with thin re-export shims at the old `src/` paths, so
  both flat (`from provenance import ...`) and package (`from src.provenance import ...`)
  imports keep working while old commits remain reproducible;
- update new-record/new-capture contract behavior: `provenance_block` adds an optional
  `provenance.harness = {version, commit}` section; method-axis capture manifests write
  schema v6 with top-level `harness_version` and `harness_commit`; legacy captures v1-v5
  stay readable and untouched;
- keep committed-evidence golden/CLI tests here against the installed package; portable
  unit tests move to tfm-harness;
- record the 2026-12-15 duplication audit in `docs/shared/harness-duplication-audit.md`
  and leave `nano-tabpfn-speedrun`, the paper snapshot and the Vast.ai helper copies
  untouched (TFM is canonical source for the helper trio).

## Why

The active TFM projects share naming and workflow but not one evidence contract:
`tabular-foundation-model` owned the only live kernel, the paper repo carries a frozen
snapshot, and `tfm-explainability`/`tabpfn-reserving` are the named future adopters.
The programme chose a deliberate future-facing extraction now so those projects have
one contract rather than forking it later.

## Verification

- `tfm-harness`: `ruff check .` + `pytest -q` pass; wheel build bakes `__version__` and
  `__commit__`.
- This repo: `.venv/bin/pytest tests/ -q` and `./scripts/check.sh` pass with
  `TFM_HARNESS_TOKEN` or `TFM_HARNESS_PATH` configured; portable unit
  tests live in `tfm-harness` and `tests/test_record_contract.py`,
  `tests/test_rescore_*.py`, `tests/test_fair_test_runner.py` and
  `tests/test_check_citations.py` exercise the shims and changed schema.
- No committed file under `results/` or `outputs/` changes.

## Out of scope

- Removing the shims or rewriting all imports; runtime adapters in explainability or
  reserving; generalising TFM/actuarial compatibility defaults; external product framing.

## Amendment — 2026-12-17

The org approved the read-only fine-grained PAT after the 2026-12-16 visibility workaround
(ADR 0002 in `tfm-harness`). `tfm-harness` returned to private and TFM restored the
authenticated install; no package version, code or record-contract changes.


## Amendment — 2026-12-17 (v0.1.3)

Maintenance review fixes released as `tfm-harness` `v0.1.3`: source-only commit
fallback, built-wheel identity test, legacy v1 capture test, bool schema refusal,
reader weight-rule alignment, v6 wording, adopter-note corrections and the
`REGRESSION_METRICS` name. Both pins here advance to `v0.1.3`; no contract or
schema-version changes.
