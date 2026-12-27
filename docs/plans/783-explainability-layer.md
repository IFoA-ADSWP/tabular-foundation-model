# Plan — review and integrate the explainability-layer research reports (#783)

**Status:** implemented — 2026-12-27. **Scope:** docs only; no run, code, implementation or spend.

## What

The two research reports added by PR #794 (`docs/shared/explainability_layer_methods_and_evaluation.md`
and `docs/shared/explainability_layer_insurance_assurance.md`), and the discovery note they build on
(`docs/shared/explainability_governance_empirical_research.md`), cover both #783 tracks — the LLM →
tabular-TFM transfer map, evaluation matrix and reference design; and insurance sufficiency gates,
report schema and acceptance protocol. A fresh review found citation and scoping defects, not missing
research. This amendment:

- fixes the missing companion filenames (`explainability_governance_empirical_research.md`), the
  methods report's local-source table (including `L13` = `docs/experiments/tabarena/cpu_model_feasibility.md`)
  and the protected-attribute statement (`polholder_gender` and `gender` are the same attribute type);
- corrects the local-model label from "TabPFN-3.5" to TabPFN v3 (`v3_default`, `tabpfn 8.5.0`) and
  states the timing context (`coil2000`, 85 features, 1,500-row context, `n_estimators=1`);
- re-scopes S4/Study C/T5 and the no-go list across all three notes against the paired version
  tests already in master report §17–§20/§24–§25; the residual unpaired cells are §16's
  regression/count tier outside `bemtl97_amount` seed 42, and their absent `v3_default` predictions
  need separate approved generation (the $0 scope is existing-array/explanation checks only);
- fixes the licence citation point, study-order wording, T9's protocol pointer and the
  KernelICL/GAMformer identifiers;
- marks all three notes **proposed**, registers them in `docs/REPORT_REGISTRY.md`, adds their rows
  to `docs/README.md`, fixes the same-origin stale pointer in
  `own_prior_continued_pretraining_adaptation.md`, and records the reviewed design in the plan index
  and CHANGELOG.

## Why

#783 remained open after PR #794 for review. The reports are a coherent research programme and
reference design, but stale backticked filenames and a stale paired-test premise would have been
quoted without this pass; both tracks are now reviewed and discoverable. No run, implementation or
spend is authorised by this plan.

## Verification

- `./scripts/check.sh doclinks`, `docstatus`, `citation`, `evidence`.
- Fresh review of the amended reports; no code changed.
