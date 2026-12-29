#!/usr/bin/env python3
"""The Phase 2 primary estimand — paired log loss — where the metrics carry it (#769).

    python scripts/analyses/phase2_log_loss.py
    python scripts/analyses/phase2_log_loss.py --json

The statistical analysis plan names the paired difference in log loss as the primary estimand.
The Phase 2 outcome reports ROC AUC with a Brier veto and records that no log-loss figure was
computed. The committed metrics tables carry the column for two of the three lapse cells; this
reads them and computes the estimand without refitting anything.

Spanish `spanish_motor_lapse` is the exception: its committed records store no log loss, so the
cell is reported as **not carried**, not as a null and not with a proxy. The AUC result for that
cell stays with its owning analysis.

Sign: the table prints `B_ft30 − A_raw`, so **positive is worse** for a loss. The reading is the
interval's position against zero; no log-loss floor was registered, so this reports the estimand,
not a new verdict.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
ANCHOR = _REPO / "results/20261104T123839Z/pilot_metrics.parquet"
RESULTS = _REPO / "results"


@dataclass(frozen=True)
class Cell:
    name: str
    n_seeds: int
    raw_mean: float
    ft30_mean: float
    delta: float
    ci_low: float
    ci_high: float
    relative_percent: float
    seeds_worse: int
    reading: str
    source: str


def _read_anchor():
    import pandas as pd

    frame = pd.read_parquet(ANCHOR)
    return frame[frame["seed"].between(55, 82)]


def _read_eudirectlapse():
    import pandas as pd

    frames = []
    for path in sorted(RESULTS.glob("*/pilot_metrics.parquet")):
        frame = pd.read_parquet(path)
        if "eudirectlapse" in set(frame.get("dataset", [])):
            frames.append(frame)
    if not frames:
        raise SystemExit("no eudirectlapse metrics under results/")
    return pd.concat(frames, ignore_index=True)


def _paired(name: str, frame, source: str) -> Cell:
    from scipy import stats

    frame = frame[frame["arm"].isin(["A_raw", "B_ft30"])]
    pivot = frame.pivot_table(index="seed", columns="arm", values="log_loss", aggfunc="first").dropna()
    differences = pivot["B_ft30"] - pivot["A_raw"]
    n = len(differences)
    mean = float(differences.mean())
    sd = float(differences.std(ddof=1))
    half = float(stats.t.ppf(0.975, n - 1) * sd / (n ** 0.5))
    raw_mean = float(pivot["A_raw"].mean())
    low, high = mean - half, mean + half
    if low > 0:
        reading = "worse: the interval excludes zero harmful"
    elif high < 0:
        reading = "better: the interval excludes zero helpful"
    else:
        reading = "indistinguishable: the interval covers zero"
    return Cell(
        name=name,
        n_seeds=n,
        raw_mean=raw_mean,
        ft30_mean=float(pivot["B_ft30"].mean()),
        delta=mean,
        ci_low=low,
        ci_high=high,
        relative_percent=100.0 * mean / raw_mean,
        seeds_worse=int((differences > 0).sum()),
        reading=reading,
        source=source,
    )


def _spanish_gap() -> Cell:
    return Cell(
        name="spanish_motor_lapse",
        n_seeds=0,
        raw_mean=float("nan"),
        ft30_mean=float("nan"),
        delta=float("nan"),
        ci_low=float("nan"),
        ci_high=float("nan"),
        relative_percent=float("nan"),
        seeds_worse=0,
        reading="not carried: the committed records store no log_loss",
        source="outputs/gpu-pilot/ (metrics and per-seed records)",
    )


def rows() -> list[Cell]:
    return [
        _paired("uslapseagent", _read_anchor(), "results/20261104T123839Z/pilot_metrics.parquet"),
        _paired("eudirectlapse", _read_eudirectlapse(), "results/*/pilot_metrics.parquet (238 seeds)"),
        _spanish_gap(),
    ]


def _table(items: list[Cell]) -> str:
    headers = ["Cell", "n", "raw log loss", "ft30 log loss", "Δ (ft30 − raw)", "95% CI", "relative", "seeds worse", "Reading"]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in items:
        if row.n_seeds:
            cells = [
                f"`{row.name}`", str(row.n_seeds), f"{row.raw_mean:.6f}", f"{row.ft30_mean:.6f}",
                f"{row.delta:+.6f}", f"[{row.ci_low:+.6f}, {row.ci_high:+.6f}]",
                f"{row.relative_percent:+.3f}%", f"{row.seeds_worse}/{row.n_seeds}", row.reading,
            ]
        else:
            cells = [f"`{row.name}`", "—", "—", "—", "—", "—", "—", "—", row.reading]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true", help="emit the same table as JSON")
    args = parser.parse_args(argv)
    items = rows()
    if args.json:
        print(json.dumps({"cells": [asdict(row) for row in items]}, indent=2))
        return 0
    print(_table(items))
    print()
    print("Sign: positive Δ is worse. No log-loss floor was registered; this reports the estimand.")
    print("Spanish `spanish_motor_lapse` is not carried by its committed records, not a null.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
