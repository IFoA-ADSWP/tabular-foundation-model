# Harness duplication audit — active TFM repositories

> **Status:** historical audit (2026-12-15). No TabPFN arm is involved; this is a code
> ownership decision, not a model result.

## Findings

Repository state on 2026-12-15:

- `tabular-foundation-model` (public, active) owned the live evidence kernel:
  provenance/record contract, capture manifest writer/reader, rescore, metrics and model
  version resolver.
- `tfm_benchmarking_finetuning` (private, paper archive) is a frozen snapshot of this
  repository at source commit `b61dce21` (2026-12-02); its 89 identical files are not an
  independent implementation.
- `tfm-explainability` (private, active) owns its own report schema, hashing helpers and
  `ModelAdapter` contract; it has no copied evidence-kernel code. The only cross-repo
  duplication between two active repos is the three-file Vast.ai helper trio
  (`pick_image.py`, `select_offer.py`, `vast_watchdog.sh`, ~300 lines) copied into
  explainability.
- `tabpfn-reserving` (public, dormant since 2026-11-14) has its own Apache-2.0 package,
  informal provenance and check-figures tooling; no duplicated kernel code.
- `nano-tabpfn-speedrun` (private, concluded) is frozen with bespoke verification and
  findings-index gates that share a design pattern, not code.

## Decision

The two-live-consumer trigger was not met by current duplication alone, so the decision
was taken deliberately to create private `IFoA-ADSWP/tfm-harness` now as a small
future-facing evidence kernel (see `docs/plans/tfm-harness-adoption.md`). Revisit the
scope if no second project adopts the package by the time the next active maintenance
pass lands, or if the compatibility defaults become a burden.

The Vast.ai helper copies stay as copies with TFM named canonical source; remove that
duplication only if a third consumer appears or the copies drift. Nano's verification
tools stay frozen.

## Evidence

- TFM vs paper snapshot: `ARCHIVE.md` in `tfm_benchmarking_finetuning` names source
  commit `b61dce21`; shared files trace to snapshot commit `51a6b22`.
- Explainability copy documented in the vast GPU probe plan of the sibling `tfm-explainability` repository.
- Per-module dependency and test map for the extracted kernel recorded in the
  tfm-harness plan and tests.
