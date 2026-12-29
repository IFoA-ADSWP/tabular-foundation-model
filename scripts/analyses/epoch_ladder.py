#!/usr/bin/env python3
"""The epoch ladder's verdict, from a run's four Arms (#761).

    python scripts/analyses/epoch_ladder.py --historical
    python scripts/analyses/epoch_ladder.py --spec ladder.json

An **epoch ladder** is the same target run at `A_raw` and at 3, 10 and 30 fine-tuning epochs on
paired seeds. This module answers, per target: what each arm's mean metric is, what the contrasts
`30 − raw`, `30 − 10` and `10 − 3` are with a 95 % interval, what the frozen rule (#672) says, and
what **shape** the ladder has. It prints one JSON summary and exposes the same arithmetic as
`build_summary`, so a result note, the paper matrix, or the frequency ladder (#762) can consume it
without a second implementation.

Method, as the committed result note (`docs/experiments/pilot2-phase2/EPOCH_LADDER_RESULT.md`)
applies it:

* per seed, a target's metric is the mean over that seed's folds;
* a contrast is the paired **absolute** difference `M_high − M_low` per seed;
* the interval is t-based on the paired differences, `df = n_seeds − 1` — the note's dated
  deviation from the pre-registered bootstrap, reproduced rather than re-chosen here;
* a relative contrast is expressed against **the lower-epoch arm's mean** (`raw` for `30 − raw`,
  `10` for `30 − 10`, `3` for `10 − 3`), from the absolute interval's endpoints, so it matches the
  note to the printed digit. A higher-is-better metric (AUC) is reported absolute, never relative.

Sign convention. Every contrast also carries an **improvement**: positive means the later arm is
better, whatever the metric's direction. `better: "lower"` flips the sign of `M_high − M_low`;
`better: "higher"` leaves it. The frozen rule then has no metric-specific branches:

* **CONFIRMED** — `30 − raw` improvement excludes zero helpful, and `30 − 10` improvement does not
  exclude zero harmful;
* **REFUTED** — `30 − raw` improvement excludes zero harmful, or `30 − 10` does the same (the
  falsifier);
* **UNRESOLVED** — otherwise.

**Shape is separate** (#711). It reads `10 − 3` only: `non-monotone` when that improvement
excludes zero harmful, `monotone` when it excludes zero helpful, `flat` when it covers zero.
`shape_ok` mirrors it and a failed shape never changes the verdict; it bars a dose-response claim
and must be reported beside the bar.

"Noise band" is the interval's zero-covering region, matching the frozen protocol's own
clarification ("a 95 % interval that excludes zero in the harmful direction fails it"). No
separate MDE is invented.

Inputs are committed captures only. A slot is
`<run>/<target_dir>/<arm>/seed<seed>_fold<fold>/meta.json`, and its value is the record's own
`verdict_metric_value` (checked against `verdict_metric`) or, where the record declares no verdict
metric, the field named by `metric` — so the severity captures and the `eudirectlapse` launches
share one reader. `--historical` reproduces the three committed #672 verdicts; `--spec` takes a
JSON target list for another ladder. No network, no paid run.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy import stats

_REPO = Path(__file__).resolve().parents[2]

#: The ladder's four registered arms, in epoch order.
ARMS = ("A_raw", "B_ft3", "B_ft10", "B_ft30")
BASELINE = "A_raw"
#: Arm -> fine-tuning epochs. `A_raw` is the control.
EPOCHS = {"A_raw": 0, "B_ft3": 3, "B_ft10": 10, "B_ft30": 30}
#: The frozen rule's three comparisons: (high epoch, low epoch).
EFFECT = ("B_ft30", "A_raw")
DOSE = ("B_ft30", "B_ft10")
SHAPE = ("B_ft10", "B_ft3")
#: Every contrast the result note publishes, in its reading order.
CONTRASTS = (("B_ft30", "A_raw"), ("B_ft3", "A_raw"), ("B_ft30", "B_ft3"), ("B_ft30", "B_ft10"),
             ("B_ft10", "B_ft3"))
ALPHA = 0.05
TOOL_VERSION = "epoch-ladder/1"

_SLOT = re.compile(r"^seed(?P<seed>\d+)_fold(?P<fold>None|\d+)$")


class LadderRefused(ValueError):
    """A capture, or a set of records, that cannot support a paired ladder reading."""


@dataclass(frozen=True)
class TargetInput:
    """One target's records and the identity a citation needs.

    `records` are `{arm, seed, fold, metric, value}` dicts. `fold` is `None` for a target run as
    one split per seed. `better` is `"lower"` or `"higher"`; it is the only metric-specific input
    the rule needs.
    """

    name: str
    dataset: str
    metric: str
    better: str
    records: tuple[dict, ...]
    unit: str | None = None
    run_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.better not in ("lower", "higher"):
            raise LadderRefused(f"{self.name}: better must be 'lower' or 'higher', got {self.better!r}")


def _metric_value(record: dict, metric: str, meta: Path) -> float:
    """The value the record itself declares for `metric`, refused when it names another one."""
    declared = record.get("verdict_metric")
    if declared:
        if declared != metric:
            raise LadderRefused(f"{meta}: records verdict_metric {declared!r}, not {metric!r}")
        value = record.get("verdict_metric_value")
    else:
        value = record.get(metric)
    if value is None:
        raise LadderRefused(f"{meta}: no value for {metric!r}")
    return float(value)


def load_slots(run_dir: Path, target_dir: str, metric: str) -> tuple[dict, ...]:
    """Every captured slot of the four registered arms, as analysis records.

    A slot's arm comes from its directory and is checked against the record. Slots outside the
    four registered arms (a row-scaling arm, say) are not part of a ladder and are skipped; a
    failed slot refuses rather than entering the mean as a plausible number.
    """
    run_dir = Path(run_dir)
    records = []
    for meta in sorted((run_dir / target_dir).glob("*/seed*_fold*/meta.json")):
        slot = _SLOT.match(meta.parent.name)
        if slot is None:
            raise LadderRefused(f"{meta}: slot name is not seed<seed>_fold<fold>")
        record = json.loads(meta.read_text(encoding="utf-8"))
        arm = record.get("arm") or meta.parent.parent.name
        if arm != meta.parent.parent.name:
            raise LadderRefused(
                f"{meta}: record says arm {arm!r} but the directory says {meta.parent.parent.name!r}"
            )
        if arm not in ARMS:
            continue
        if record.get("status") not in (None, "success"):
            raise LadderRefused(f"{meta}: status is {record['status']!r}, not a captured slot")
        fold = None if slot["fold"] == "None" else int(slot["fold"])
        records.append(
            {
                "arm": arm,
                "seed": int(slot["seed"]),
                "fold": fold,
                "metric": metric,
                "value": _metric_value(record, metric, meta),
            }
        )
    if not records:
        raise LadderRefused(f"{run_dir / target_dir}: no captured slots")
    return tuple(records)


def _load_target(
    name: str,
    dataset: str,
    metric: str,
    better: str,
    unit: str | None,
    runs: tuple[tuple[Path, str], ...],
) -> TargetInput:
    records: list[dict] = []
    run_ids = []
    for path, target_dir in runs:
        records.extend(load_slots(path, target_dir, metric))
        run_ids.append(Path(path).name)
    return TargetInput(
        name=name,
        dataset=dataset,
        metric=metric,
        better=better,
        unit=unit,
        records=tuple(records),
        run_ids=tuple(run_ids),
    )


def historical_targets(root: Path | None = None) -> tuple[TargetInput, ...]:
    """The three committed #672 ladders, from `EPOCH_LADDER_RESULT.md`'s evidence block."""
    root = Path(root) if root is not None else _REPO
    launches = (
        "20261121T055128Z",
        "20261121T070014Z",
        "20261121T080738Z",
        "20261121T084033Z",
    )
    return (
        _load_target(
            "eudirectlapse",
            "eudirectlapse",
            "roc_auc",
            "higher",
            None,
            tuple((root / "outputs/gpu-pilot/runs" / run, "eudirectlapse") for run in launches),
        ),
        _load_target(
            "severity_french",
            "freMTPL2sev",
            "rmse",
            "lower",
            "claim",
            ((root / "results/20261121T153848Z", "freMTPL2sev"),),
        ),
        _load_target(
            "severity_spanish",
            "spanish_motor_severity",
            "weighted_rmse",
            "lower",
            "claiming_policy",
            ((root / "results/20261121T232424Z", "spanish_motor_severity"),),
        ),
    )


def targets_from_spec(path: Path) -> tuple[TargetInput, ...]:
    """A target list from JSON, for a ladder that is not the #672 preset.

    Relative run paths resolve against the spec file's own directory, so a committed spec and the
    captures it names travel together.
    """
    path = Path(path)
    spec = json.loads(path.read_text(encoding="utf-8"))
    base = path.resolve().parent
    targets = []
    for entry in spec.get("targets", ()):
        runs = []
        for run in entry["runs"]:
            run_path = Path(run["path"])
            if not run_path.is_absolute():
                run_path = base / run_path
            runs.append((run_path, run["target_dir"]))
        targets.append(
            _load_target(
                entry["name"],
                entry.get("dataset", entry["name"]),
                entry["metric"],
                entry["better"],
                entry.get("unit"),
                tuple(runs),
            )
        )
    if not targets:
        raise LadderRefused(f"{path}: no targets in the spec")
    return tuple(targets)


def _interval(values: np.ndarray) -> tuple[float, float, float, float, float]:
    """Mean, 95 % t-interval bounds, SD and t for paired differences."""
    n = len(values)
    if n < 2:
        raise LadderRefused(f"{n} paired seed(s): an interval needs at least 2")
    mean = float(np.mean(values))
    sd = float(np.std(values, ddof=1))
    root = float(np.sqrt(n))
    half = float(stats.t.ppf(1 - ALPHA / 2, n - 1)) * sd / root
    t = float(mean / (sd / root)) if sd > 0 else 0.0
    return mean, float(mean - half), float(mean + half), sd, t


def _contrast(target: TargetInput, per_seed: dict[str, np.ndarray], arm_means: dict[str, float],
              high: str, low: str) -> dict:
    """One contrast: the paired absolute difference, its interval, and the improvement reading."""
    differences = per_seed[high] - per_seed[low]
    mean, low_ci, high_ci, sd, t = _interval(differences)
    sign = -1.0 if target.better == "lower" else 1.0
    improvement = sign * mean
    improvement_ci = sorted((sign * low_ci, sign * high_ci))

    relative = relative_ci = None
    if target.better == "lower":
        # Relative to the lower-epoch arm's mean, from the absolute endpoints, as the note does.
        base = arm_means[low]
        relative = mean / base * 100.0
        relative_ci = [low_ci / base * 100.0, high_ci / base * 100.0]

    if improvement_ci[0] > 0:
        direction = "helpful"
    elif improvement_ci[1] < 0:
        direction = "harmful"
    else:
        direction = "unresolved"

    return {
        "high": high,
        "low": low,
        "high_epochs": EPOCHS[high],
        "low_epochs": EPOCHS[low],
        "n_seeds": int(len(differences)),
        "absolute": mean,
        "ci": [low_ci, high_ci],
        "sd": sd,
        "t": t,
        "relative_from": low if target.better == "lower" else None,
        "relative_percent": relative,
        "relative_percent_ci": relative_ci,
        "improvement": improvement,
        "improvement_ci": improvement_ci,
        "direction": direction,
    }


def analyse(target: TargetInput) -> dict:
    """One target's arm means, contrasts, verdict and shape, from its records."""
    records = list(target.records)
    if not records:
        raise LadderRefused(f"{target.name}: no records")

    by_slot: dict[tuple[str, int, object], float] = {}
    for record in records:
        key = (record["arm"], int(record["seed"]), record["fold"])
        if key in by_slot:
            raise LadderRefused(f"{target.name}: duplicate slot {key}")
        by_slot[key] = float(record["value"])

    arms = {key[0] for key in by_slot}
    missing = [arm for arm in ARMS if arm not in arms]
    if missing:
        raise LadderRefused(f"{target.name}: no records for {', '.join(missing)}")
    extra = sorted(arms - set(ARMS))
    if extra:
        raise LadderRefused(f"{target.name}: unregistered arm(s) {', '.join(extra)} in a ladder")

    seeds = sorted({key[1] for key in by_slot})
    if len(seeds) < 2:
        raise LadderRefused(f"{target.name}: {len(seeds)} seed(s); a paired interval needs at least 2")

    per_seed: dict[str, np.ndarray] = {}
    folds_seen: set = set()
    for arm in ARMS:
        values = []
        for seed in seeds:
            folds = sorted(
                (key[2] for key in by_slot if key[0] == arm and key[1] == seed),
                key=lambda fold: -1 if fold is None else fold,
            )
            if not folds:
                raise LadderRefused(f"{target.name}: {arm} has no slot on seed {seed}")
            for other in ARMS:
                other_folds = {key[2] for key in by_slot if key[0] == other and key[1] == seed}
                if other_folds != set(folds):
                    raise LadderRefused(
                        f"{target.name}: seed {seed} has folds {sorted(folds)} on {arm} but "
                        f"{sorted(other_folds)} on {other}; the folds must pair"
                    )
            folds_seen.update(folds)
            values.append(float(np.mean([by_slot[(arm, seed, fold)] for fold in folds])))
        per_seed[arm] = np.asarray(values)

    arm_means = {arm: float(np.mean(per_seed[arm])) for arm in ARMS}
    contrasts = {
        f"{high}-{low}": _contrast(target, per_seed, arm_means, high, low)
        for high, low in CONTRASTS
    }

    effect = contrasts[f"{EFFECT[0]}-{EFFECT[1]}"]
    dose = contrasts[f"{DOSE[0]}-{DOSE[1]}"]
    shape_step = contrasts[f"{SHAPE[0]}-{SHAPE[1]}"]

    effect_helpful = effect["improvement_ci"][0] > 0
    effect_harmful = effect["improvement_ci"][1] < 0
    dose_harmful = dose["improvement_ci"][1] < 0
    if effect_harmful or dose_harmful:
        verdict = "REFUTED"
    elif effect_helpful:
        verdict = "CONFIRMED"
    else:
        verdict = "UNRESOLVED"

    if shape_step["improvement_ci"][1] < 0:
        shape = "non-monotone"
    elif shape_step["improvement_ci"][0] > 0:
        shape = "monotone"
    else:
        shape = "flat"

    ordered = sorted(
        records,
        key=lambda record: (
            ARMS.index(record["arm"]),
            int(record["seed"]),
            -1 if record["fold"] is None else int(record["fold"]),
        ),
    )
    return {
        "name": target.name,
        "dataset": target.dataset,
        "metric": target.metric,
        "better": target.better,
        "unit": target.unit,
        "run_ids": list(target.run_ids),
        "seeds": seeds,
        "folds": sorted(folds_seen, key=lambda fold: -1 if fold is None else fold),
        "n_seeds": len(seeds),
        "df": len(seeds) - 1,
        "arm_means": arm_means,
        "per_seed": [
            {"arm": arm, "seed": seed, "value": float(per_seed[arm][index])}
            for arm in ARMS
            for index, seed in enumerate(seeds)
        ],
        "records": [
            {
                "arm": record["arm"],
                "seed": int(record["seed"]),
                "fold": record["fold"],
                "metric": target.metric,
                "value": float(record["value"]),
            }
            for record in ordered
        ],
        "contrasts": contrasts,
        "bar": {
            "effect": f"{EFFECT[0]}-{EFFECT[1]}",
            "effect_helpful": effect_helpful,
            "effect_harmful": effect_harmful,
            "dose": f"{DOSE[0]}-{DOSE[1]}",
            "dose_harmful": dose_harmful,
        },
        "verdict": verdict,
        "shape": shape,
        "shape_ok": shape != "non-monotone",
        "shape_contrast": f"{SHAPE[0]}-{SHAPE[1]}",
    }


def build_summary(targets: tuple[TargetInput, ...] | list[TargetInput]) -> dict:
    """The machine-readable summary: one entry per target, plus the method that produced it."""
    targets = tuple(targets)
    if not targets:
        raise LadderRefused("no targets to analyse")
    return {
        "tool_version": TOOL_VERSION,
        "method": {
            "interval": "paired t",
            "alpha": ALPHA,
            "contrast": "high_epoch - low_epoch, per seed, folds averaged first",
            "relative_base": "the lower-epoch arm's mean (relative metrics only)",
            "improvement": "positive means the later arm is better",
        },
        "targets": {target.name: analyse(target) for target in targets},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--historical", action="store_true", help="reproduce the #672 ladders")
    source.add_argument("--spec", type=Path, help="a JSON target list for another ladder")
    parser.add_argument("--root", type=Path, default=_REPO, help="repo root for --historical")
    args = parser.parse_args(argv)

    try:
        targets = historical_targets(args.root) if args.historical else targets_from_spec(args.spec)
        print(json.dumps(build_summary(targets), indent=2))
    except LadderRefused as exc:
        print(f"epoch-ladder: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
