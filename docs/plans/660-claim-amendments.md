# Plan — apply the superseded-claim amendments the inventory names (#660)

**Status:** implemented — 2026-12-27. **Scope:** documentation only; no number, run or evidence change.

## What

Apply the "edit owed" amendments listed by the v3.5 claims inventory (#626, note on
`research/baseline-claims-inventory`) across the forward-facing documents that still carried a
withdrawn or superseded claim as current:

- Master report `docs/experiments/frontier-benchmark/tabpfn_vs_gbdt_baselines_finetuning.md`:
  §7.1 encoding limitation; §14.10 `eudirectlapse` note; §14.11.3 / §14.11.4 / §14.12.5 /
  §14.13.2 / §14.13.3 / §14.13.5 v3→v3.5 and nine-Method scope notes; §20.1 / §20.6 size-sweep
  refresh note.
- `docs/archive/frontier-benchmark/TABPFN_BENCHMARK_SUMMARY.md`: verdict scope (`norauto` AUC,
  calibration scope, lift count re-derived from §14.12.3 + §21.4), "How we tested it" encoding
  sentence, size-sweep v3.5 pointer, `ausprivauto0405_vehvalue` MAE exception.
- `docs/MASTER-REPORT-DIGEST.md`: §13 v3.5 pointer; §14.8/§14.15 leak notes; §14.10
  `eudirectlapse` withdrawal; §14.11/§14.12/§14.13 version and scope notes.
- `docs/experiments/frontier-benchmark/regime_characterization.md`: version-scope note, table
  class cells, §2(b) list, §2 note, §3 version note.
- `docs/MODEL_VERSIONS.md`: v2→v3 `eudirectlapse` figure marked not reproduced.
- `docs/KNOWLEDGE-PATH.md`: stage-4 verdict version/scope note.
- `docs/experiments/frontier-benchmark/benchmark_portfolio.md`: §3 `eudirectlapse` pointer, §5
  v3.5 size-sweep pointer.
- `docs/experiments/r1-pilot/FINE_TUNING_PILOT_RESULTS.md` §4 finding 2,
  `docs/archive/pilot2-phase2/PRE_FINETUNING_INVESTIGATIONS.md` E5,
  `docs/experiments/diagnostics/d5_eudirectlapse_explanation.md` §1: dated premise notes that the
  published `eudirectlapse` loss did not reproduce (§17.3).
- `docs/experiments/fair-test-freq-sev/baseline_method_specification.md` and
  `docs/experiments/frontier-benchmark/altmetrics_rescore_spec.md`: point the zero-inflation /
  alt-metric caution at §22.4/§22.6 instead of the leaky §14.8/§14.15 rows.

Each edit is a dated supersession/scope note or a pointer; the earlier text stays as the record of
what was run. Discharged rows (benchmark-summary caveats, MODEL_VERSIONS banner, §13/§14.7/§14.8/
§14.11.3/§14.12.3/§16 notes, regime footnotes †/‡, §18.8/§20.8) are not reopened.

## Why

The inventory marks 8 claims superseded and 12 withdrawn; several forward-facing documents still
asserted them as current. The conclusion (#632/#715) was already written; this closes the remaining
forward edits so a reader is routed to §17–§24 rather than the withdrawn v3 claims.

## Verification

- `./scripts/check.sh doclinks` — 130 documents, 0 broken references.
- `./scripts/check.sh docstatus` — 112/112 reports state status; indexes agree.
- `./scripts/check.sh evidence` — evidence trees unchanged.
- `git diff` touches documentation and plan/CHANGELOG only; no data or numbers change.
