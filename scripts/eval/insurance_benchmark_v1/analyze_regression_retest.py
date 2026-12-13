#!/usr/bin/env python3
"""Paired version-vs-version analysis for one regression dataset (issue #216; master report §22).
The regression counterpart of analyze_version_retest.py: it reads the per-fold
predictions written by `run_frontier_benchmark.py --regression --save-predictions` and
fits no hosted model — no API calls.

Inputs (predictions/), for `--versions OLD NEW` (default: v3_default v3.5_default):
    <ds>__seed<N>__<OLD>.npz    the older model, same-day run
    <ds>__seed<N>__<NEW>.npz    the newer model

Sections:
  1. Integrity: identical test folds and y_true across the two runs, and every
     non-TabPFN method's predictions bit-identical between them.
  2. Per-method fold means of the dataset's primary metric (metric_fn: RMSE or Poisson
     deviance) and MAE, plus a null model that predicts the training-fold mean. The folds
     partition the data, so each training fold's y is the other folds' y_true.
  3. Paired t over the 5 folds (df=4, two-sided): NEW against OLD, every harness method
     and the null model; OLD against the same references.

Regression splits are KFold(5, shuffle=True, random_state=SEED), and since #232 SEED is the
runner's --seed (default 42); `--seed` here picks which stores to read. Scoring is float64
from the stored float32 arrays.

Output (long format, same columns as analyze_version_retest.py):
    version_retest_<ds>.csv                    the default pair at seed 42 — the committed §22/§24 files
    version_retest_<ds>__<OLD>_vs_<NEW>.csv    any other pair, or another seed (_seed<N> appended),
                                               so a new comparison never overwrites a committed one

Usage:
    python scripts/eval/insurance_benchmark_v1/analyze_regression_retest.py bemtl97_amount
    python scripts/eval/insurance_benchmark_v1/analyze_regression_retest.py freMTPL2freq \
        --versions v3.5_default V4_LABEL
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_frontier_benchmark as fb  # noqa: E402

N_FOLDS = 5
SEED = 42
DEFAULT_VERSIONS = ("v3_default", "v3.5_default")


def load_store(ds_name: str, version: str, seed: int = SEED) -> dict[str, np.ndarray]:
    with np.load(fb.PREDICTIONS_DIR / f"{ds_name}__seed{seed}__{version}.npz") as d:
        return {k: d[k] for k in d.files}


def version_label(version: str) -> str:
    """`v3.5_default` -> `v3.5`: the label the committed CSVs carry in their a/b columns."""
    return version.removesuffix("_default")


def output_path(ds_name: str, old: str, new: str, seed: int) -> Path:
    """The committed name for the default pair at seed 42; a distinct name for anything else."""
    if (old, new) == DEFAULT_VERSIONS and seed == SEED:
        return HERE / f"version_retest_{ds_name}.csv"
    suffix = f"__{old}_vs_{new}" + ("" if seed == SEED else f"_seed{seed}")
    return HERE / f"version_retest_{ds_name}{suffix}.csv"


def regression_entry(name: str) -> dict:
    """The runner's dataset entry for one regression dataset, from the committed registry.

    The runner's module-level `REG_DATASETS` list was replaced by `experiments.toml` (#235), and
    this script still looked it up, so it failed before reading a store.
    """
    registry = fb.load_registry(fb.EXPERIMENTS_TOML)
    dataset = registry.datasets.get(name)
    if dataset is None or dataset.mode != fb.REGRESSION:
        known = ", ".join(d.name for d in fb.datasets_by_mode(registry, fb.REGRESSION))
        raise SystemExit(f"{name!r} is not a registered regression dataset; known: {known}")
    return fb.dataset_entry(dataset)


def fold_frame(store: dict, preds: list[np.ndarray], metric) -> pd.DataFrame:
    rows = []
    for k in range(N_FOLDS):
        y = store[f"y_true__fold{k}"].astype(np.float64)
        p = preds[k].astype(np.float64)
        rows.append({"primary": metric(y, p), "mae": float(np.mean(np.abs(y - p)))})
    return pd.DataFrame(rows)


def paired_rows(x: pd.DataFrame, ref: pd.DataFrame, **tags) -> list[dict]:
    """One row per metric for delta = x - ref (both metrics: lower is better)."""
    out = []
    for mt in ("primary", "mae"):
        d = x[mt].to_numpy() - ref[mt].to_numpy()
        out.append({**tags, "metric": mt, "a_mean": x[mt].mean(), "b_mean": ref[mt].mean(),
                    "delta": d.mean(), "p_paired": stats.ttest_rel(x[mt], ref[mt]).pvalue,
                    "a_better_folds": int((d < 0).sum()), "n_folds": len(d)})
    return out


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dataset")
    ap.add_argument("--versions", nargs=2, metavar=("OLD", "NEW"), default=list(DEFAULT_VERSIONS),
                    help="model_path labels of the two stores, older first "
                         "(default: v3_default v3.5_default)")
    ap.add_argument("--seed", type=int, default=SEED,
                    help="the runner's --seed, which names the stores (default 42)")
    args = ap.parse_args(argv)
    ds = regression_entry(args.dataset)
    metric = fb.metric_fn(ds)
    metric_name = ds.get("metric", "rmse")
    old_v, new_v = args.versions
    if old_v == new_v:
        ap.error("--versions needs two different labels")
    old_l, new_l = version_label(old_v), version_label(new_v)

    olds, news = load_store(ds["name"], old_v, args.seed), load_store(ds["name"], new_v, args.seed)
    methods = sorted({k.split("__")[0] for k in olds} - {"y_true", "test_idx"})

    # ---- 1. integrity ----
    for k in range(N_FOLDS):
        for key in (f"test_idx__fold{k}", f"y_true__fold{k}"):
            assert np.array_equal(olds[key], news[key]), f"{key} differs between the two runs"
    worst = max(np.abs(olds[f"{m}__fold{k}"].astype(np.float64) - news[f"{m}__fold{k}"]).max()
                for m in methods if m != "tabpfn" for k in range(N_FOLDS))
    print(f"=== {ds['name']}: integrity\n  test folds + y_true identical: yes; "
          f"max |baseline prediction diff| across runs = {worst:.3g} ({len(methods) - 1} methods)")

    # ---- 2. per-method fold scores, plus the null model ----
    ys = [olds[f"y_true__fold{k}"].astype(np.float64) for k in range(N_FOLDS)]
    null_preds = [np.full(len(ys[k]), np.concatenate([ys[j] for j in range(N_FOLDS) if j != k]).mean())
                  for k in range(N_FOLDS)]
    frames = {m: fold_frame(olds, [olds[f"{m}__fold{k}"] for k in range(N_FOLDS)], metric)
              for m in methods if m != "tabpfn"}
    frames["null (train mean)"] = fold_frame(olds, null_preds, metric)
    old = fold_frame(olds, [olds[f"tabpfn__fold{k}"] for k in range(N_FOLDS)], metric)
    new = fold_frame(news, [news[f"tabpfn__fold{k}"] for k in range(N_FOLDS)], metric)
    se = lambda s: s.std(ddof=1) / np.sqrt(len(s))  # noqa: E731
    print(f"\n=== {ds['name']}: fold means ({metric_name} on the stored scale; MAE) — lower is better")
    table = {f"tabpfn {new_l}": new, f"tabpfn {old_l}": old, **frames}
    for name, f in sorted(table.items(), key=lambda kv: kv[1]["primary"].mean()):
        print(f"  {name:18} {metric_name} {f['primary'].mean():.5f} ± {se(f['primary']):.5f}   "
              f"MAE {f['mae'].mean():.5f}")

    # ---- 3. paired tests ----
    rows: list[dict] = []
    for label, x, refs in ((new_l, new, {old_l: old, **frames}), (old_l, old, frames)):
        print(f"\n=== {ds['name']}: {label} − reference, paired t df=4 (folds where {label} is better)")
        for name, ref in refs.items():
            rs = paired_rows(x, ref, seed=args.seed, a=label, b=name)
            rows.extend(rs)
            print(f"  {name:18}" + "".join(
                f"   {r['metric']} {r['delta']:+.5f} p={r['p_paired']:.4f} {r['a_better_folds']}/5" for r in rs))

    out = output_path(ds["name"], old_v, new_v, args.seed)
    pd.DataFrame(rows).replace({"metric": {"primary": metric_name}}).to_csv(
        out, index=False, float_format="%.6g")
    print(f"\nwrote {out}")
    return out


if __name__ == "__main__":
    main()
