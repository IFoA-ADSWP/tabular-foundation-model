# Plan — D5 explanation cleanup (#825)

**Status:** implemented — 2026-12-27. **Scope:** documentation and the D5 script docstring; no numbers, runs or evidence change.

## What

- `docs/experiments/diagnostics/d5_eudirectlapse_explanation.md`: fix the verdict typo
  ("does not establishedly exist"); split the mixed-seed §4 table into separate five-seed and
  sixty-six-seed tables so every row subtracts; correct the version-boundary and reproduction
  wording to the package-resolved provenance (#822), the full checkpoint sha256, the repo
  environment (`bootstrap_dev.sh`, `fetch_weights.py`, cache paths) and the two-regime runtime;
  mark the status line as prose-cleaned.
- `scripts/diagnostics/d5_eudirectlapse.py`: replace the stale "local package is 6.4.1 / no V3
  checkpoint / never quote v2.5 beside v3" docstring paragraph with the actual version boundary
  (pin was a pin; v3 loaded via tabpfn 8.5.0, ADR 0003 provenance; v2.5 and v3 tables separate);
  say "regimes below" rather than "three regimes" and name the authored regime.
- `docs/plans/d5-eudirectlapse.md`: add an amendment recording that the original Verification
  bullet named tests (monotonicity, write-once, premium-split leakage) that were never written;
  list what the committed D5 suite actually covers.

## Why

The #455/#456 retrospective review (#463) filed #825 for stale v2.5 prose, a withdrawn `glm_top5`
verdict still appearing as tested, a stale "three changes" count, mixed-seed table arithmetic, a
truncated checkpoint hash and an under-specified reproduction; later edits had already removed
some of those (the §5/§6 `glm_top5` rows, section order and "two/three" count), and this pass
closes the remainder.

## Verification

- `./scripts/check.sh doclinks` (130 documents, 0 broken), `docstatus` (112/112), `evidence`
  unchanged.
- `ruff check scripts/diagnostics/d5_eudirectlapse.py` passes; docstring-only code change.
