#!/usr/bin/env python3
"""Pre-flight record for a regression version-drift re-test: versions, labels and quotes, no fit.

Master report §15.3 step 1 says to record versions before running. #222 did that by hand in
`results/issue-222-preflight/preflight.json`; this script writes the same shape, so the next
re-test does not depend on someone remembering which fields it had.

For each dataset and each `model_path` label it computes the runner's real fold shapes
(`load_Xy` + `make_folds("kfold", 5, seed)`, exactly as `run_frontier_benchmark.py --regression`
splits) and asks `tabpfn_client.estimate_cost` for one quote per fold. `estimate_cost` sends only
row and column counts: it uploads no data and uses no quota (§18.7). It is given zero arrays of
the right shape, so no feature value leaves the machine even by accident. No model is fitted.

`estimate_cost` takes the bare model version (`v4`), while `model_path` takes the alias
(`v4_default`) — the two are not interchangeable (§16.1). The record also states whether the
installed client lists each label as an accepted `model_path`; a label it does not list is
refused here rather than discovered mid-run.

Usage (from the venv that will run the re-test):
    python scripts/eval/insurance_benchmark_v1/preflight_version_retest.py \\
        freMTPL2freq bemtl97_amount --versions v3.5_default v4_default \\
        --out results/v4-retest-preflight
"""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_frontier_benchmark as fb  # noqa: E402

PACKAGES = ("tabpfn-client", "scikit-learn", "lightgbm", "catboost", "xgboost", "numpy", "pandas")
N_FOLDS = 5


def regression_entry(name: str) -> dict:
    """The runner's entry for one registered regression dataset; anything else is refused."""
    registry = fb.load_registry(fb.EXPERIMENTS_TOML)
    dataset = registry.datasets.get(name)
    if dataset is None or dataset.mode != fb.REGRESSION:
        known = ", ".join(d.name for d in fb.datasets_by_mode(registry, fb.REGRESSION))
        raise SystemExit(f"{name!r} is not a registered regression dataset; known: {known}")
    return fb.dataset_entry(dataset)


def fold_shapes(ds: dict, seed: int) -> tuple[list[tuple[int, int]], int]:
    """(train rows, test rows) per fold and the column count, as the runner will split them."""
    X, _ = fb.load_Xy(ds, regression=True)
    folds = list(fb.make_folds("kfold", N_FOLDS, seed).split(X))
    return [(len(tr), len(te)) for tr, te in folds], X.shape[1]


def bare_version(label: str) -> str:
    """`v4_default` -> `v4`: the form `estimate_cost` takes."""
    return label.removesuffix("_default")


def quote(estimate_cost: Callable[..., Any], name: str, label: str,
          shapes: list[tuple[int, int]], n_cols: int) -> dict:
    per_fold, inputs, pricing = [], None, None
    for n_train, n_test in shapes:
        r = estimate_cost(np.zeros((n_train, n_cols)), np.zeros((n_test, n_cols)),
                          model_version=bare_version(label), operation="predict")
        per_fold.append(int(r.estimated_cost))
        pricing = r.pricing_version
        inputs = r.inputs.model_dump(mode="json") if hasattr(r.inputs, "model_dump") else r.inputs
    return {
        "dataset": name,
        "task": "regression",
        "rows": sum(shapes[0]),
        "features": n_cols,
        "model_path": label,
        "model_version": bare_version(label),
        "fold_shapes": [list(s) for s in shapes],
        "per_fold": per_fold,
        "total": sum(per_fold),
        "pricing_version": pricing,
        "inputs": inputs,
    }


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=fb.REPO, capture_output=True, text=True).stdout.strip()


def _versions() -> dict[str, str]:
    out = {}
    for name in PACKAGES:
        try:
            out[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            out[name] = "not installed"
    return out


def build_record(datasets: list[str], labels: list[str], seed: int, *,
                 estimate_cost: Callable[..., Any], get_api_usage: Callable[[], str],
                 available_models: list[str]) -> dict:
    """The whole record. The client is passed in, so a test can run this with no network."""
    unknown = [label for label in labels if label not in available_models]
    if unknown:
        raise SystemExit(f"the installed client does not list {unknown} as a model_path; "
                         f"it lists: {', '.join(available_models)}")
    entries = [regression_entry(name) for name in datasets]  # refuse a bad name before any call
    quotes = []
    for ds in entries:
        shapes, n_cols = fold_shapes(ds, seed)
        quotes.extend(quote(estimate_cost, ds["name"], label, shapes, n_cols) for label in labels)
    return {
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_commit": _git("rev-parse", "HEAD"),
        "git_branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "python": platform.python_version(),
        "interpreter": sys.executable,
        "packages": _versions(),
        "model_paths": labels,
        "model_paths_listed_by_client": True,
        "seed": seed,
        "split": f"KFold({N_FOLDS}, shuffle=True, random_state={seed})",
        "api_usage_before": get_api_usage(),
        "quotes": quotes,
        "total_quoted": sum(q["total"] for q in quotes),
        "note": "estimate_cost sends row and column counts only: no data uploaded, no quota used. "
                "A quote does not guarantee model access; no model was fitted.",
    }


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("datasets", nargs="+", metavar="DATASET", help="registered regression datasets")
    ap.add_argument("--versions", nargs="+", metavar="LABEL", required=True,
                    help="model_path labels to quote, e.g. v3.5_default v4_default")
    ap.add_argument("--seed", type=int, default=42, help="the runner's --seed (default 42)")
    ap.add_argument("--out", type=Path, required=True, help="directory for preflight.json")
    args = ap.parse_args(argv)

    import tabpfn_client
    from tabpfn_client import TabPFNRegressor

    from src.api_key import load_api_key

    load_api_key()
    record = build_record(
        args.datasets, args.versions, args.seed,
        estimate_cost=tabpfn_client.estimate_cost,
        get_api_usage=tabpfn_client.get_api_usage,
        available_models=list(TabPFNRegressor.list_available_models()),
    )
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / "preflight.json"
    path.write_text(json.dumps(record, indent=2) + "\n")
    for q in record["quotes"]:
        print(f"  {q['dataset']:24} {q['model_path']:14} {q['total']:>12,}  {q['pricing_version']}")
    print(f"  {'total':39} {record['total_quoted']:>12,}\nwrote {path}")
    return path


if __name__ == "__main__":
    main()
