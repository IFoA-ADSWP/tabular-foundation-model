#!/usr/bin/env python3
"""Print the seed count a declared pilot experiment runs when --seeds is omitted (#826).

`vast_run.sh` sizes its poll-window guard before provisioning. When the caller names an
experiment without `--seeds`, `run_pilot.py` resolves the whole declared range, so the
launcher must count that range from the same registry rather than assuming one seed.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from experiment_spec import load_registry  # noqa: E402

REGISTRY = REPO_ROOT / "scripts" / "eval" / "insurance_benchmark_v1" / "experiments.toml"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: declared_seeds.py EXPERIMENT", file=sys.stderr)
        return 2
    try:
        experiment = load_registry(REGISTRY).pilot_experiment(args[0])
    except Exception as exc:  # RegistryError / unknown experiment
        print(f"FATAL: {exc}", file=sys.stderr)
        return 2
    print(len(experiment.seeds))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
