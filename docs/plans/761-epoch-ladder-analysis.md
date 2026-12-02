# #761 — a reusable epoch-ladder analysis, proved on the #672 verdicts

**Status:** current — plan, 2026-12-02. **Ticket:** #761 (under the frequency-ladder spec #760).

## What this changes

Adds one public analysis path for an epoch ladder: `scripts/analyses/epoch_ladder.py`.

- A loader reads a run's per-arm / per-seed / per-fold records from the committed `meta.json`
  slots (`<run>/<target_dir>/<arm>/seed<seed>_fold<fold>/meta.json`). It reads the value the
  record declares (`verdict_metric` + `verdict_metric_value`, else the named metric field), so the
  same reader serves the severity captures and the `eudirectlapse` launches without a second code
  path.
- `analyse(target)` returns, per target: the arm means, the contrasts `30−raw`, `30−10`, `10−3`
  (plus `3−raw` and `30−3` for completeness), a t-based 95 % interval over the paired seeds, the
  frozen verdict and a separate `shape` field.
- `build_summary(targets)` returns the machine-readable JSON a result note or the paper matrix can
  consume. `main` exposes it as `--json`, with `--historical` reproducing #672 and `--spec` taking
  a JSON target list so another ladder (the frequency ladder, #760/#762) needs no second
  implementation.

## Why the arithmetic is this arithmetic

The committed result note (`docs/experiments/pilot2-phase2/EPOCH_LADDER_RESULT.md`) is the
acceptance bar, and it pins the method:

- per seed, the metric is the mean over that seed's folds;
- a contrast is the paired **absolute** difference `M_high − M_low` per seed;
- the 95 % interval is t-based on those 20 paired differences (df = 19), a dated deviation from
  the frozen bootstrap;
- a relative contrast is expressed against the **lower-epoch arm's mean** (raw for `30−raw`,
  10 for `30−10`, 3 for `10−3`), computed from the absolute interval's endpoints;
- AUC is reported as an absolute difference, never a percentage.

Checked against the note before writing the tests: French arm means reproduce to five decimals and
French `30−raw` is `+1.37 % [+0.61, +2.12]`; Spanish `30−raw` is `−1.29 % [−2.08, −0.50]`;
`eudirectlapse` `30−raw` is `+0.00205 [−0.0047, +0.0089]`; the three verdicts are REFUTED /
CONFIRMED / UNRESOLVED. The Spanish `10−3` upper bound computes to `+1.779 %` (rounds to `+1.78`),
while the result note's table prints `+1.79`; the #672 comment prints `+1.78`. The test asserts
the arithmetic (`+1.78`) and the discrepancy is reported on the ticket rather than absorbed by a
loosened tolerance.

## The rule, in one sign convention

Every contrast is also carried as an **improvement** — positive means the later arm is better,
whatever the metric's direction. `better: lower` flips the sign of `M_high − M_low`;
`better: higher` leaves it. The frozen rule then has no metric-specific branches:

- **CONFIRMED** — `30−raw` improvement interval excludes zero helpful, and `30−10` improvement
  does not exclude zero harmful.
- **REFUTED** — `30−raw` excludes zero harmful, or `30−10` excludes zero harmful (the falsifier).
- **UNRESOLVED** — otherwise.

`shape` is the separate #711 clause, read from `10−3` only: `non-monotone` when the improvement
interval excludes zero harmful, `monotone` when it excludes zero helpful, `flat` when it covers
zero. `shape_ok` mirrors that (false only for `non-monotone`). A failed shape never changes the
verdict.

"Noise band" is the interval's zero-covering region, matching the frozen protocol's own
clarification ("a 95 % interval that excludes zero in the harmful direction fails it"). No
separate MDE is invented; the note's method is the interval.

## Tests (the seams)

Both tests sit at the public path, never at private helpers:

1. **Synthetic panels** through `analyse` / `build_summary`: monotone rising, plateau, inverted,
   bar-pass with a broken `10−3`, the `30−10` falsifier, and an AUC (higher-is-better) monotone
   case. Each asserts the verdict and the shape field.
2. **Historical reproduction** through the same public function and the `--historical` CLI: the
   three #672 verdicts, the note's arm means and every published contrast, from committed
   captures only. No network, no paid run.
3. **The generic CLI** (`--spec`) on a temporary synthetic capture, proving another target can be
   analysed without touching the module.

## Checks run before reporting

- `./scripts/check.sh ruff`
- `.venv/bin/pytest tests/test_epoch_ladder.py -q`
- `.venv/bin/pytest tests/ -q` (feasible in this repo; run it)
- `./scripts/check.sh doclinks` (this plan and the module docstring add paths)
