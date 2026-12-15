#!/usr/bin/env python3
"""S2 -- signed, block-aware TFM-vs-GLM attribution comparison on eudirectlapse (#800).

Usage:
    python scripts/diagnostics/s2_attribution.py --run-id 20261214T120000Z
    python scripts/diagnostics/s2_attribution.py --run-id ... --model-path /path/to/tabpfn-v3-classifier-v3_default.ckpt

The question is whether D2's top-ten Jaccard of 0.54 between TabPFN and the GLM is a
collinearity artefact or a genuine disagreement about the features a model relies on. The
premium columns (`prem_final`, `prem_last`, `prem_market`, `prem_pure`) are near-duplicates:
`prem_final`-`prem_pure` r = 0.990542 (reported as 0.991), and D1 measured a max VIF of
92.848884 (92.8). S2 pre-registers feature blocks from variable roles before looking at any
attribution (premium explicit; policyholder, policy and vehicle role blocks), then compares
TFM and GLM attributions at block level on a shared one-hot design.

Pre-registered bar and falsifier:

* block-level Spearman >= 0.8 between TFM attribution totals and GLM coefficient magnitudes;
* if the block bar holds AND within-block rank agreement is no better than chance (one-sided
  exact permutation p >= 0.05), the top-ten Jaccard is recorded as a collinearity artefact;
* if block-level agreement is low (< 0.8), record genuine rank disagreement;
* any opposite sign between TFM and GLM on a top block is reportable.

Working set: a fixed 2,000-row stratified subsample of the 23,060-row `eudirectlapse` table,
with five stratified folds over those rows. Every table written by this script states the
2,000-row cap. Both arms see the same rows and folds.

The TFM arm is regenerated for this study on `v3_default`; the v2.5 D2 table is never read as
this run's attribution. The GLM arm is the benchmark's `logisticglm` with a raised iteration
budget (`penalty=None`, `max_iter=20000`); each fold records its iteration count and whether
it converged. No hosted API is called -- the TFM route is the local checkpoint only.

The script uses only the standard library for its statistics and falls back to a pure-Python
Newton-IRLS logistic fit when scikit-learn is absent. The fallback records its backend in the
artifact; it is the same unpenalised logistic maximum-likelihood problem. When `tabpfn` (and
its NumPy dependency) is unavailable the TFM arm is recorded as UNTESTED rather than
fabricated or borrowed from the v2.5 record.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
import platform
import random
import shlex
import subprocess
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]

DIAGNOSTIC = "s2_attribution"
DATASET = "eudirectlapse"
TARGET = "lapse"
DATA_FILE = _REPO / "data" / "raw" / "eudirectlapse.csv"

SUBSAMPLE_CAP = 2000
N_FOLDS = 5
DEFAULT_SEED = 42
N_REPEATS = 3
PERMUTATION_BATCH = 10
TOP_K = 10
TOP_BLOCKS = 3
BLOCK_CORRELATION_THRESHOLD = 0.5
WITHIN_BLOCK_ALPHA = 0.05
BLOCK_SPEARMAN_BAR = 0.8
GLM_MAX_ITER = 20000

PREMIUM_COLUMNS = ("prem_final", "prem_last", "prem_market", "prem_pure")
POLICY_ROLE_COLUMNS = ("policy_age", "policy_nbcontract", "policy_caruse", "prem_freqperyear")
EXPECTED_PREMIUM_CORRELATION = 0.990542
EXPECTED_MAX_VIF = 92.848884

KEY_PACKAGES = (
    "numpy",
    "pandas",
    "scipy",
    "scikit-learn",
    "torch",
    "tabpfn",
    "tabpfn-client",
)


class TfmUnavailable(RuntimeError):
    """The local TFM arm cannot run in this environment."""


# ---------------------------------------------------------------------------
# Small numeric helpers (stdlib only)
# ---------------------------------------------------------------------------
def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _sigmoid(value):
    if value >= 0:
        z = math.exp(-value)
        return 1.0 / (1.0 + z)
    z = math.exp(value)
    return z / (1.0 + z)


def _mean(values):
    values = list(values)
    return sum(values) / len(values) if values else float("nan")


def _std(values, ddof=0):
    values = list(values)
    if len(values) <= ddof:
        return 0.0
    mean = _mean(values)
    return math.sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - ddof))


def _round(value, digits=6):
    if value is None:
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return round(float(value), digits)


def _sign(value, tol=1e-12):
    if value is None:
        return None
    if abs(value) <= tol:
        return 0
    return 1 if value > 0 else -1


def _rank_average(values):
    """Ranks 1..n with ties averaged, matching the standard Spearman definition."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(values):
        j = i
        while j + 1 < len(values) and values[order[j + 1]] == values[order[i]]:
            j += 1
        average = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = average
        i = j + 1
    return ranks


def _pearson(a, b):
    if len(a) != len(b) or len(a) < 2:
        return None
    ma, mb = _mean(a), _mean(b)
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    if va <= 1e-15 or vb <= 1e-15:
        return None
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    return cov / math.sqrt(va * vb)


def spearman(a, b):
    if len(a) != len(b) or len(a) < 2:
        return None
    return _pearson(_rank_average(a), _rank_average(b))


def roc_auc(y_true, scores):
    """Rank-based ROC AUC with average ranks for ties."""
    pos = sum(1 for y in y_true if y == 1)
    neg = len(y_true) - pos
    if pos == 0 or neg == 0:
        return None
    ranks = _rank_average(scores)
    rank_sum_pos = sum(r for r, y in zip(ranks, y_true) if y == 1)
    return (rank_sum_pos - pos * (pos + 1) / 2.0) / (pos * neg)


def _solve_linear(matrix, rhs):
    """Gaussian elimination with partial pivoting; returns None on a singular matrix."""
    n = len(matrix)
    augmented = [list(matrix[i]) + [rhs[i]] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(augmented[r][col]))
        if abs(augmented[pivot][col]) < 1e-14:
            return None
        if pivot != col:
            augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        pivot_value = augmented[col][col]
        for j in range(col, n + 1):
            augmented[col][j] /= pivot_value
        for row in range(n):
            if row == col:
                continue
            factor = augmented[row][col]
            if factor == 0.0:
                continue
            for j in range(col, n + 1):
                augmented[row][j] -= factor * augmented[col][j]
    return [augmented[i][n] for i in range(n)]


def _invert_matrix(matrix):
    n = len(matrix)
    inverse = []
    for col in range(n):
        rhs = [1.0 if row == col else 0.0 for row in range(n)]
        solution = _solve_linear(matrix, rhs)
        if solution is None:
            return None
        inverse.append(solution)
    return [[inverse[col][row] for col in range(n)] for row in range(n)]


# ---------------------------------------------------------------------------
# Data and encoding
# ---------------------------------------------------------------------------
def load_dataset(path=DATA_FILE, target=TARGET):
    """Read the CSV and build the pre-registered one-hot design.

    Categoricals are one-hot encoded with the first sorted level as the reference level dropped.
    Numeric columns are unchanged. Both arms see the same design columns. The full one-hot width
    (all levels, before dropping references) is recorded for the D1-style profile comparison.
    """
    path = Path(path)
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        columns = list(reader.fieldnames or [])
        rows = list(reader)
    if target not in columns:
        raise SystemExit(f"target column {target!r} is not in {path}: {columns}")

    feature_names = [c for c in columns if c != target]
    numeric_features = []
    for column in feature_names:
        values = [row[column] for row in rows if row.get(column, "") not in ("", None)]
        try:
            [float(v) for v in values]
        except (TypeError, ValueError):
            continue
        if values:
            numeric_features.append(column)
    categorical_features = [c for c in feature_names if c not in numeric_features]

    categories_by_feature = {}
    for column in categorical_features:
        categories_by_feature[column] = sorted(
            {row[column] for row in rows if row.get(column, "") not in ("", None)}
        )

    design_columns = []
    design_sources = []
    feature_design_indices = {}
    reference_levels = {}
    for column in feature_names:
        feature_design_indices[column] = []
        if column in numeric_features:
            feature_design_indices[column].append(len(design_columns))
            design_columns.append(column)
            design_sources.append(column)
        else:
            categories = categories_by_feature[column]
            reference_levels[column] = categories[0] if categories else None
            for level in categories[1:]:
                feature_design_indices[column].append(len(design_columns))
                design_columns.append(f"{column}={level}")
                design_sources.append(column)

    encoded = []
    y = []
    for row in rows:
        vector = []
        for column in feature_names:
            raw = row.get(column, "")
            if column in numeric_features:
                vector.append(float(raw) if raw not in ("", None) else 0.0)
            else:
                for level in categories_by_feature[column][1:]:
                    vector.append(1.0 if raw == level else 0.0)
                # The reference level is encoded by all-zero indicators.
        encoded.append(vector)
        y.append(int(float(row[target])))

    one_hot_width = len(numeric_features) + sum(
        len(categories_by_feature[c]) for c in categorical_features
    )
    return {
        "path": path,
        "columns": columns,
        "feature_names": feature_names,
        "numeric_features": numeric_features,
        "categorical_features": categorical_features,
        "categories_by_feature": categories_by_feature,
        "reference_levels": reference_levels,
        "design_columns": design_columns,
        "design_sources": design_sources,
        "feature_design_indices": feature_design_indices,
        "one_hot_width": one_hot_width,
        "n_design_columns": len(design_columns),
        "encoded": encoded,
        "y": y,
        "raw_rows": rows,
    }


def stratified_subsample(y, cap, seed):
    """A fixed stratified subsample of row indices, deterministic for the seed."""
    if cap > len(y):
        raise SystemExit(f"cap {cap} exceeds available rows {len(y)}")
    by_class = {}
    for index, label in enumerate(y):
        by_class.setdefault(int(label), []).append(index)
    total = len(y)
    allocated = {}
    remaining = cap
    classes = sorted(by_class)
    for position, cls in enumerate(classes):
        share = len(by_class[cls]) / total
        if position == len(classes) - 1:
            count = remaining
        else:
            count = min(len(by_class[cls]), int(round(cap * share)))
            remaining -= count
        allocated[cls] = count
    rng = random.Random(seed)
    chosen = []
    for cls in classes:
        pool = list(by_class[cls])
        rng.shuffle(pool)
        chosen.extend(pool[: allocated[cls]])
    chosen.sort()
    return chosen


def stratified_folds(indices, y, n_folds, seed):
    """Round-robin stratified fold assignment over the fixed working-set indices."""
    if n_folds < 2:
        raise SystemExit("n_folds must be at least 2")
    rng = random.Random(seed)
    assignment = {}
    for cls in sorted({int(y[i]) for i in indices}):
        class_indices = [i for i in indices if int(y[i]) == cls]
        rng.shuffle(class_indices)
        for position, index in enumerate(class_indices):
            assignment[index] = position % n_folds
    folds = []
    for fold in range(n_folds):
        test = [i for i in indices if assignment[i] == fold]
        train = [i for i in indices if assignment[i] != fold]
        folds.append((train, test))
    return folds


def univariate_auc(encoded, y, feature_index):
    column = [row[feature_index] for row in encoded]
    value = roc_auc(y, column)
    if value is None:
        return 0.5
    return value if value >= 0.5 else 1.0 - value


# ---------------------------------------------------------------------------
# Pre-registered variable-role blocks
# ---------------------------------------------------------------------------
def correlation_matrix(rows, numeric_features):
    columns = {
        column: [float(row[column]) for row in rows if row.get(column, "") not in ("", None)]
        for column in numeric_features
    }
    matrix = {a: {} for a in numeric_features}
    for i, a in enumerate(numeric_features):
        for b in numeric_features[i:]:
            value = _pearson(columns[a], columns[b])
            if a == b:
                value = 1.0
            matrix[a][b] = _round(value, 6)
            matrix[b][a] = matrix[a][b]
    return matrix


def variance_inflation(matrix, numeric_features):
    if len(numeric_features) < 2:
        return {}, None, None, "fewer than two numeric features"
    corr = [
        [1.0 if matrix[a][b] is None and a == b else float(matrix[a][b]) for b in numeric_features]
        for a in numeric_features
    ]
    inverse = _invert_matrix(corr)
    if inverse is None:
        return {}, None, None, "correlation matrix is singular"
    vif = {name: _round(inverse[i][i], 6) for i, name in enumerate(numeric_features)}
    if any(value is None or value <= 0 for value in vif.values()):
        return {}, None, None, "non-positive variance"
    max_feature = max(vif, key=vif.get)
    return vif, vif[max_feature], max_feature, None


def _union_find_groups(features, correlation, threshold):
    parent = {f: f for f in features}

    def find(item):
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i, a in enumerate(features):
        for b in features[i + 1 :]:
            value = correlation.get(a, {}).get(b)
            if value is not None and abs(value) >= threshold:
                union(a, b)
    groups = {}
    for feature in features:
        groups.setdefault(find(feature), []).append(feature)
    return [sorted(group) for group in groups.values()]


def _max_off_diagonal(matrix, features):
    values = []
    for i, a in enumerate(features):
        for b in features[i + 1 :]:
            if matrix.get(a, {}).get(b) is not None:
                values.append(abs(matrix[a][b]))
    return _round(max(values), 6) if values else None


def preregister_blocks(feature_names, numeric_features, rows):
    """Assign blocks from variable roles before any model fit.

    The premium block is explicitly named. Remaining features are grouped by the dataset's
    variable roles: policyholder (``polholder_*``), policy (contract/payment-frequency columns),
    and vehicle (``vehicl_*``). Unknown features remain singleton blocks. The correlation matrix
    is computed for the premium correlation/VIF record and within-block diagnostics; it does not
    invent the role blocks.
    """
    matrix = correlation_matrix(rows, numeric_features)
    vif, max_vif, max_vif_feature, vif_reason = variance_inflation(matrix, numeric_features)

    blocks = []
    premium_present = [c for c in PREMIUM_COLUMNS if c in feature_names]
    if premium_present:
        blocks.append({
            "block": "premium",
            "features": list(premium_present),
            "rule": "explicitly pre-registered; near-collinear premium columns",
            "max_abs_correlation": _max_off_diagonal(matrix, premium_present),
        })

    role_groups = [
        (
            "policyholder",
            [f for f in feature_names if f.startswith("polholder_")],
            "variable role block: policyholder columns (polholder_*)",
        ),
        (
            "policy",
            [f for f in feature_names if f in POLICY_ROLE_COLUMNS],
            "variable role block: policy columns (contract, usage, payment frequency)",
        ),
        (
            "vehicle",
            [f for f in feature_names if f.startswith("vehicl_")],
            "variable role block: vehicle columns (vehicl_*)",
        ),
    ]
    grouped = set(premium_present)
    for label, group, rule in role_groups:
        group = sorted(group)
        if not group:
            continue
        blocks.append({
            "block": label,
            "features": group,
            "rule": rule,
            "max_abs_correlation": _max_off_diagonal(matrix, group),
        })
        grouped.update(group)

    for feature in feature_names:
        if feature in grouped:
            continue
        blocks.append({
            "block": feature,
            "features": [feature],
            "rule": "singleton",
            "max_abs_correlation": None,
        })

    premium_matrix = None
    if len(premium_present) >= 2:
        premium_matrix = {
            a: {b: matrix[a][b] for b in premium_present} for a in premium_present
        }
    max_abs = None
    if numeric_features:
        values = [
            abs(matrix[a][b])
            for i, a in enumerate(numeric_features)
            for b in numeric_features[i + 1 :]
            if matrix[a][b] is not None
        ]
        max_abs = max(values) if values else None

    premium_pair = None
    if "prem_final" in premium_present and "prem_pure" in premium_present:
        premium_pair = matrix["prem_final"]["prem_pure"]

    return {
        "row_cap": SUBSAMPLE_CAP,
        "correlation_rows": len(rows),
        "rule": (
            "premium block explicitly named; remaining features grouped by variable role "
            "(policyholder, policy, vehicle) before any model fit; unknown features singleton; "
            "correlation matrix retained for premium/VIF and within-block diagnostics"
        ),
        "premium_definition": {
            "columns": list(PREMIUM_COLUMNS),
            "prem_final_prem_pure_r": premium_pair,
            "expected_prem_final_prem_pure_r": EXPECTED_PREMIUM_CORRELATION,
            "max_vif": max_vif,
            "max_vif_feature": max_vif_feature,
            "vif_reason": vif_reason,
            "expected_max_vif": EXPECTED_MAX_VIF,
            "premium_correlation_matches_expected": (
                premium_pair is not None
                and abs(abs(premium_pair) - EXPECTED_PREMIUM_CORRELATION) < 1e-6
            ),
            "max_vif_matches_expected": (
                max_vif is not None and abs(max_vif - EXPECTED_MAX_VIF) < 0.01
            ),
            "matrix": premium_matrix,
            "note": (
                "the premium columns are near-duplicates (r=0.991) and carry the dataset's max "
                "VIF of 92.8; this block was fixed before seeing any importance"
            ),
        },
        "correlation_matrix": matrix,
        "max_abs_feature_correlation": _round(max_abs, 6),
        "max_vif": max_vif,
        "max_vif_feature": max_vif_feature,
        "vif_by_feature": vif,
        "blocks": blocks,
    }


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def _log_likelihood(design, y, beta):
    total = 0.0
    for row, label in zip(design, y):
        eta = _dot(row, beta)
        if eta >= 0:
            total += label * eta - eta - math.log1p(math.exp(-eta))
        else:
            total += label * eta - math.log1p(math.exp(eta))
    return total


def fit_logistic_pure(X, y, *, max_iter=GLM_MAX_ITER, tol=1e-9):
    """Unpenalised logistic MLE by Newton-IRLS, used when scikit-learn is unavailable."""
    n = len(X)
    d = len(X[0]) if n else 0
    design = [[1.0, *row] for row in X]
    k = d + 1
    beta = [0.0] * k
    converged = False
    iterations = 0
    for iteration in range(1, max_iter + 1):
        iterations = iteration
        probabilities = [_sigmoid(_dot(row, beta)) for row in design]
        gradient = [0.0] * k
        hessian = [[0.0] * k for _ in range(k)]
        for row, label, prob in zip(design, y, probabilities):
            weight = max(prob * (1.0 - prob), 1e-12)
            diff = label - prob
            for j in range(k):
                rj = row[j]
                gradient[j] += rj * diff
                wrj = weight * rj
                hj = hessian[j]
                for col in range(j, k):
                    hj[col] += wrj * row[col]
        for j in range(k):
            for col in range(j):
                hessian[j][col] = hessian[col][j]
            hessian[j][j] += 1e-12
        step = _solve_linear(hessian, gradient)
        if step is None:
            break
        old_ll = _log_likelihood(design, y, beta)
        scale = 1.0
        for _ in range(30):
            candidate = [beta[j] + scale * step[j] for j in range(k)]
            if _log_likelihood(design, y, candidate) >= old_ll - 1e-12:
                break
            scale *= 0.5
        beta = [beta[j] + scale * step[j] for j in range(k)]
        max_step = max(abs(s) * scale for s in step)
        max_grad = max(abs(g) for g in gradient) / n
        if max_step < tol or max_grad < tol:
            converged = True
            break
    return {
        "coef": beta[1:],
        "intercept": beta[0],
        "iterations": iterations,
        "max_iter": max_iter,
        "converged": bool(converged),
        "backend": "pure-python-newton-irls",
    }


def fit_logistic_glm(X, y, *, max_iter=GLM_MAX_ITER):
    """The benchmark's logisticglm (penalty=None, lbfgs, max_iter raised), with pure fallback."""
    try:
        import numpy as np
        from sklearn.linear_model import LogisticRegression
    except ModuleNotFoundError:
        return fit_logistic_pure(X, y, max_iter=max_iter)
    model = LogisticRegression(
        penalty=None, solver="lbfgs", max_iter=max_iter, random_state=0
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model.fit(np.asarray(X, dtype=np.float64), np.asarray(y, dtype=np.int64))
    iterations = int(max(int(v) for v in np.atleast_1d(model.n_iter_)))
    return {
        "coef": [float(v) for v in model.coef_[0]],
        "intercept": float(model.intercept_[0]),
        "iterations": iterations,
        "max_iter": max_iter,
        "converged": iterations < max_iter,
        "backend": "sklearn.LogisticRegression(penalty=None,lbfgs)",
    }


def _package_version(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def tfm_provenance(model_path, *, model_constructed=True):
    requested = model_path or os.environ.get("TABPFN_MODEL_PATH") or None
    label = None
    if requested:
        if "v3_default" in str(requested):
            label = "v3_default"
        elif "v2.5" in str(requested) or "v2_5" in str(requested):
            label = "v2_5"
        else:
            label = Path(str(requested)).name
    else:
        label = "auto"
    checkpoint_sha = None
    if requested and Path(requested).is_file():
        checkpoint_sha = _sha256_file(Path(requested))
    return {
        "requested_model_path": _display_path(requested) if requested else "auto",
        "resolved_version": label,
        "checkpoint": Path(str(requested)).name if requested else None,
        "checkpoint_sha256": checkpoint_sha,
        "package_version": _package_version("tabpfn"),
        "n_estimators": 1 if model_constructed else None,
        "fit_mode": "fit_preprocessors" if model_constructed else None,
        "no_hosted_call": True,
    }


def default_tfm_builder(X_train, y_train, model_path, seed):
    """Fit the local v3_default TabPFN and return a predictor over row lists."""
    try:
        import numpy as np
        from tabpfn import TabPFNClassifier
    except ModuleNotFoundError as error:
        raise TfmUnavailable(
            f"local tabpfn arm unavailable: {type(error).__name__}: {error}"
        ) from error
    if not model_path or "v3_default" not in Path(str(model_path)).name:
        raise TfmUnavailable(
            "no local v3_default checkpoint path: pass --model-path or set TABPFN_MODEL_PATH "
            "to the tabpfn-v3-classifier-v3_default.ckpt file"
        )
    kwargs = {
        "n_estimators": 1,
        "random_state": seed,
        "fit_mode": "fit_preprocessors",
        "device": "cpu",
        "ignore_pretraining_limits": True,
    }
    if model_path:
        kwargs["model_path"] = model_path
    model = TabPFNClassifier(**kwargs)
    model.fit(np.asarray(X_train, dtype=np.float64), np.asarray(y_train, dtype=np.int64))

    def predict(rows):
        probabilities = model.predict_proba(np.asarray(rows, dtype=np.float64))
        return [float(v) for v in probabilities[:, 1]]

    return predict


def permutation_importance(predict, X, y, *, n_repeats, seed, batch_size=PERMUTATION_BATCH):
    """Mean drop in ROC AUC when one feature column is shuffled, on held-out rows.

    Prediction calls can carry several permuted copies; this is throughput only. The random
    shuffles are exactly the same as the one-copy loop.
    """
    baseline = roc_auc(y, predict(X))
    if baseline is None:
        raise SystemExit("held-out rows carry a single class; AUC is undefined")
    n_features = len(X[0]) if X else 0
    rng = random.Random(seed)
    per_feature = [[] for _ in range(n_features)]
    tasks = []
    for _ in range(n_repeats):
        for feature in range(n_features):
            permuted = [list(row) for row in X]
            column = [row[feature] for row in permuted]
            rng.shuffle(column)
            for row, value in zip(permuted, column):
                row[feature] = value
            tasks.append((feature, permuted))
    batch_size = max(1, int(batch_size))
    for start in range(0, len(tasks), batch_size):
        batch = tasks[start : start + batch_size]
        stacked = [row for _, matrix in batch for row in matrix]
        scores = predict(stacked)
        width = len(X)
        for position, (feature, _) in enumerate(batch):
            chunk = scores[position * width : (position + 1) * width]
            score = roc_auc(y, chunk)
            per_feature[feature].append(baseline - score)
    return {
        "baseline_auc": baseline,
        "importance": [_mean(values) for values in per_feature],
        "std": [_std(values) for values in per_feature],
    }


# ---------------------------------------------------------------------------
# Comparisons
# ---------------------------------------------------------------------------
def chance_overlap(features, top=TOP_K):
    """Expected Jaccard of two independent top-k sets drawn from N features."""
    if features <= 0:
        return None
    k = min(top, features)
    shared = k * k / features
    return _round(shared / (2 * k - shared), 6)


def hypergeometric_overlap_p(features, top, shared):
    """One-sided P(overlap >= shared) for two independent top-k subsets of N features."""
    k = min(top, features)
    if shared <= 0:
        return 1.0
    numerator_total = math.comb(features, k)
    tail = 0
    for x in range(shared, k + 1):
        remaining = features - k
        draws = k - x
        if 0 <= draws <= remaining:
            tail += math.comb(k, x) * math.comb(remaining, draws)
    return _round(tail / numerator_total, 6) if numerator_total else None


def within_block_permutation_p(observed_rho, n, *, seed=DEFAULT_SEED, mono_cap=10000):
    """One-sided permutation p-value for a Spearman correlation of n ranks."""
    if observed_rho is None or n < 2:
        return {"p_value": None, "null_mean": None, "null_sd": None, "method": "undefined"}
    from itertools import permutations

    def rho_for(order):
        ranks_a = list(range(1, n + 1))
        return _pearson(ranks_a, list(order))

    if n <= 7:
        values = [rho_for(order) for order in permutations(range(1, n + 1))]
        method = "exact"
    else:
        rng = random.Random(seed)
        values = []
        for _ in range(mono_cap):
            order = list(range(1, n + 1))
            rng.shuffle(order)
            values.append(rho_for(order))
        method = "monte_carlo"
    tolerance = 1e-12
    count = sum(1 for value in values if value is not None and value >= observed_rho - tolerance)
    p_value = count / len(values) if values else None
    return {
        "p_value": _round(p_value, 6),
        "null_mean": _round(_mean(values), 6) if values else None,
        "null_sd": _round(_std(values), 6) if values else None,
        "n_null": len(values),
        "method": method,
    }


def evaluate_blocks(blocks, tfm_importance, glm_abs_coef, tfm_direction, glm_coef, tfm_signed=None):
    """Block table plus within-block and signed diagnostics.

    TFM importance is a magnitude (absolute permutation drop). Direction enters only through
    the signed attribution; a negative raw drop must never reduce a block's magnitude.
    """
    rows = []
    for block in blocks:
        features = block["features"]
        tfm_magnitude = (
            {f: abs(tfm_importance[f]) for f in features} if tfm_importance else {}
        )
        tfm_total = sum(tfm_magnitude.values()) if tfm_importance else None
        glm_total = sum(abs(glm_abs_coef[f]) for f in features) if glm_abs_coef else None
        if tfm_signed is not None:
            tfm_signed_total = sum(tfm_signed[f] for f in features)
        elif tfm_importance and tfm_direction:
            tfm_signed_total = sum(
                (tfm_direction[f] or 0) * tfm_magnitude[f] for f in features
            )
        else:
            tfm_signed_total = None
        glm_signed_total = sum(glm_coef[f] for f in features) if glm_coef else None
        tfm_block_sign = _sign(tfm_signed_total) if tfm_signed_total is not None else None
        glm_block_sign = _sign(glm_signed_total) if glm_signed_total is not None else None
        signed_agreement = None
        opposite = None
        if tfm_block_sign is not None and glm_block_sign is not None:
            if tfm_block_sign != 0 and glm_block_sign != 0:
                signed_agreement = tfm_block_sign == glm_block_sign
                opposite = tfm_block_sign != glm_block_sign
        within = None
        if len(features) >= 2 and tfm_importance and glm_abs_coef:
            tfm_values = [tfm_magnitude[f] for f in features]
            glm_values = [abs(glm_abs_coef[f]) for f in features]
            rho = spearman(tfm_values, glm_values)
            null = within_block_permutation_p(rho, len(features))
            within = {
                "spearman": _round(rho, 6),
                "p_value": null["p_value"],
                "null_mean": null["null_mean"],
                "null_sd": null["null_sd"],
                "n_null": null.get("n_null"),
                "method": null["method"],
                "better_than_chance": bool(
                    rho is not None and rho > 0 and null["p_value"] is not None
                    and null["p_value"] < WITHIN_BLOCK_ALPHA
                ),
            }
        rows.append({
            "row_cap": SUBSAMPLE_CAP,
            "block": block["block"],
            "features": features,
            "size": len(features),
            "rule": block["rule"],
            "max_abs_correlation": block.get("max_abs_correlation"),
            "tfm_importance_total": _round(tfm_total, 6) if tfm_total is not None else None,
            "glm_abs_coef_total": _round(glm_total, 6) if glm_total is not None else None,
            "tfm_signed_total": _round(tfm_signed_total, 6) if tfm_signed_total is not None else None,
            "glm_signed_total": _round(glm_signed_total, 6) if glm_signed_total is not None else None,
            "tfm_sign": tfm_block_sign,
            "glm_sign": glm_block_sign,
            "signed_agreement": signed_agreement,
            "opposite_sign": opposite,
            "within_block_rank_agreement": within,
        })
    if not any(row["tfm_importance_total"] is not None for row in rows):
        # No TFM arm: an absent ranking must not read as an alphabetical one, and no block
        # can be a "top" block. Keep the pre-registered order.
        for row in rows:
            row["tfm_block_rank"] = None
            row["is_top_block"] = False
        return rows
    ranked = sorted(
        rows,
        key=lambda row: (
            row["tfm_importance_total"] is None,
            -(row["tfm_importance_total"] or 0.0),
            row["block"],
        ),
    )
    for position, row in enumerate(ranked, 1):
        row["tfm_block_rank"] = position
        row["is_top_block"] = position <= TOP_BLOCKS
    return ranked


def compare_attributions(
    blocks,
    features,
    tfm_importance,
    tfm_direction,
    glm_coef_standardized,
    glm_coef_raw,
    tfm_signed=None,
    glm_abs_standardized=None,
):
    tfm_importance = dict(zip(features, tfm_importance)) if isinstance(tfm_importance, list) else tfm_importance
    tfm_direction = dict(zip(features, tfm_direction)) if isinstance(tfm_direction, list) else tfm_direction
    glm_std = dict(zip(features, glm_coef_standardized)) if isinstance(glm_coef_standardized, list) else glm_coef_standardized
    glm_raw = dict(zip(features, glm_coef_raw)) if isinstance(glm_coef_raw, list) else glm_coef_raw
    if isinstance(tfm_signed, list):
        tfm_signed = dict(zip(features, tfm_signed))
    if glm_abs_standardized is None:
        glm_abs = {f: abs(v) for f, v in glm_std.items()}
    elif isinstance(glm_abs_standardized, list):
        glm_abs = dict(zip(features, glm_abs_standardized))
    else:
        glm_abs = glm_abs_standardized

    block_rows = evaluate_blocks(
        blocks,
        tfm_importance,
        glm_abs,
        tfm_direction,
        glm_std,
        tfm_signed=tfm_signed,
    )

    tfm_block_totals = [
        row["tfm_importance_total"] for row in block_rows if row["tfm_importance_total"] is not None
    ]
    glm_block_totals = [
        row["glm_abs_coef_total"] for row in block_rows if row["glm_abs_coef_total"] is not None
    ]
    block_spearman = None
    if len(tfm_block_totals) >= 3 and len(tfm_block_totals) == len(glm_block_totals):
        block_spearman = spearman(tfm_block_totals, glm_block_totals)

    glm_raw_abs = {f: abs(v) for f, v in glm_raw.items()}
    raw_by_block = {
        block["block"]: sum(glm_raw_abs[f] for f in block["features"]) for block in blocks
    }
    raw_totals = [
        raw_by_block[row["block"]] for row in block_rows
        if row["tfm_importance_total"] is not None
    ]
    raw_spearman = None
    if len(raw_totals) == len(tfm_block_totals) and len(raw_totals) >= 3:
        raw_spearman = spearman(tfm_block_totals, raw_totals)

    tfm_order = sorted(features, key=lambda f: (-abs(tfm_importance[f]), f))
    glm_order = sorted(features, key=lambda f: (-glm_abs[f], f))
    top_tfm = tfm_order[:TOP_K]
    top_glm = glm_order[:TOP_K]
    shared = sorted(set(top_tfm) & set(top_glm))
    union = set(top_tfm) | set(top_glm)
    jaccard = len(shared) / len(union) if union else None
    chance = chance_overlap(len(features), TOP_K)
    overlap = {
        "row_cap": SUBSAMPLE_CAP,
        "top_k": TOP_K,
        "n_features": len(features),
        "tfm_top_k": top_tfm,
        "glm_top_k": top_glm,
        "shared": shared,
        "only_tfm": [f for f in top_tfm if f not in shared],
        "only_glm": [f for f in top_glm if f not in shared],
        "jaccard": _round(jaccard, 6),
        "chance_overlap_baseline": chance,
        "observed_over_chance": _round(jaccard / chance, 4) if jaccard is not None and chance else None,
        "overlap_p_value": hypergeometric_overlap_p(len(features), TOP_K, len(shared)),
        "chance_formula": "(k^2/N) / (2k - k^2/N), two independent k-subsets of N features",
    }

    top_blocks = [row for row in block_rows if row["is_top_block"]]
    opposite_top = [row["block"] for row in top_blocks if row["opposite_sign"]]
    multi_blocks = [row for row in block_rows if row["size"] >= 2]
    tested_multi_blocks = [
        row for row in multi_blocks if row["within_block_rank_agreement"] is not None
    ]
    within_better = [
        row["block"] for row in tested_multi_blocks
        if row["within_block_rank_agreement"]["better_than_chance"]
    ]
    bar_met = block_spearman is not None and block_spearman >= BLOCK_SPEARMAN_BAR
    if bar_met:
        if not tested_multi_blocks:
            verdict_name = "UNRESOLVED"
            reading = (
                f"block-level Spearman {block_spearman:.3f} >= {BLOCK_SPEARMAN_BAR}, but no "
                "multi-feature block could be tested for within-block rank agreement; "
                "a collinearity artefact is not established"
            )
        elif not within_better:
            verdict_name = "collinearity_artefact"
            reading = (
                f"block-level Spearman {block_spearman:.3f} >= {BLOCK_SPEARMAN_BAR} and "
                "within-block rank agreement is no better than chance; the "
                f"{jaccard:.3f} top-ten Jaccard (chance baseline {chance:.3f}) is a "
                "collinearity artefact, not a genuine feature disagreement"
            )
        else:
            verdict_name = "block_agreement_with_within_block_order"
            reading = (
                f"block-level Spearman {block_spearman:.3f} >= {BLOCK_SPEARMAN_BAR}; "
                f"within-block order is better than chance in {within_better}"
            )
    else:
        verdict_name = "genuine_rank_disagreement"
        reading = (
            f"block-level Spearman {block_spearman if block_spearman is None else round(block_spearman, 3)} "
            f"is below the {BLOCK_SPEARMAN_BAR} bar: record genuine rank disagreement rather than a "
            "collinearity artefact"
        )
    if opposite_top:
        reading += (
            f"; OPPOSITE SIGN on top block(s) {opposite_top} -- reportable and flagged "
            "for actuarial review"
        )

    verdict = {
        "row_cap": SUBSAMPLE_CAP,
        "verdict": verdict_name,
        "reading": reading,
        "bar": {
            "block_spearman_min": BLOCK_SPEARMAN_BAR,
            "within_block_alpha": WITHIN_BLOCK_ALPHA,
            "bar_met": bar_met,
        },
        "top_blocks": [row["block"] for row in top_blocks],
        "opposite_sign_top_blocks": opposite_top,
        "opposite_sign_reportable": bool(opposite_top),
        "actuarial_review_required": bool(opposite_top),
        "within_block_better_than_chance_blocks": within_better,
        "limitations": [
            f"all values are on the fixed {SUBSAMPLE_CAP}-row working set, not the full 23,060-row table",
            "TFM attribution is held-out permutation importance (unsigned magnitude) paired with the "
            "sign of the feature-prediction Spearman correlation for the signed comparison",
            "GLM magnitudes use training-SD-standardised coefficients; raw coefficients are reported "
            "as a sensitivity and their signs are identical",
        ],
    }
    return {
        "row_cap": SUBSAMPLE_CAP,
        "block_spearman": _round(block_spearman, 6),
        "block_spearman_raw_glm": _round(raw_spearman, 6),
        "top_ten_overlap": overlap,
        "blocks": block_rows,
        "within_block_rank_agreement": [
            {
                "row_cap": SUBSAMPLE_CAP,
                "block": row["block"],
                "features": row["features"],
                **(row["within_block_rank_agreement"] or {}),
            }
            for row in multi_blocks
        ],
        "signed_agreement": [
            {
                "row_cap": SUBSAMPLE_CAP,
                "block": row["block"],
                "is_top_block": row["is_top_block"],
                "features": row["features"],
                "tfm_signed_total": row["tfm_signed_total"],
                "glm_signed_total": row["glm_signed_total"],
                "tfm_sign": row["tfm_sign"],
                "glm_sign": row["glm_sign"],
                "signed_agreement": row["signed_agreement"],
                "opposite_sign": row["opposite_sign"],
            }
            for row in block_rows
        ],
        "verdict": verdict,
    }


# ---------------------------------------------------------------------------
# Study runner
# ---------------------------------------------------------------------------
def _sha256_file(path, chunk=1 << 20):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def _stable_json_sha(value):
    payload = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def environment_pins():
    packages = {name: _package_version(name) for name in KEY_PACKAGES}
    lock_pins = {}
    lock_path = _REPO / "requirements.lock"
    if lock_path.is_file():
        for line in lock_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "==" not in stripped:
                continue
            name, version = stripped.split("==", 1)
            name = name.split(";")[0].strip()
            if name in KEY_PACKAGES:
                lock_pins[name] = version.split(";")[0].strip()
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": packages,
        "requirements_lock_pins": lock_pins,
        "numpy_available": importlib.util.find_spec("numpy") is not None,
        "pandas_available": importlib.util.find_spec("pandas") is not None,
        "scikit_learn_available": importlib.util.find_spec("sklearn") is not None,
        "tabpfn_available": importlib.util.find_spec("tabpfn") is not None,
    }


def status_is_dirty(status_text, ignored_untracked=()):
    """True when status contains changes other than the named untracked run directory."""
    if status_text is None:
        return None
    ignored = [str(path).strip("/") for path in ignored_untracked]
    for line in status_text.splitlines():
        if not line.strip():
            continue
        if line.startswith("?? ") and ignored:
            raw = line[3:].strip().strip('"').rstrip("/")
            if any(raw == path or raw.startswith(path + "/") for path in ignored):
                continue
        return True
    return False


def git_revision(ignore_untracked=()):
    def run(*args):
        try:
            completed = subprocess.run(
                ["git", *args],
                cwd=_REPO,
                capture_output=True,
                text=True,
                timeout=10,
            )
        except Exception:
            return None
        if completed.returncode != 0:
            return None
        return completed.stdout.strip()

    commit = run("rev-parse", "HEAD")
    branch = run("rev-parse", "--abbrev-ref", "HEAD")
    # Only the run directory this script creates is ignored; any other untracked work keeps the
    # record dirty, so a manifest cannot claim a clean revision beside unrelated scratch files.
    status = run("status", "--porcelain")
    return {
        "commit": commit or None,
        "branch": branch or None,
        "dirty": status_is_dirty(status, ignore_untracked),
    }


def _glm_predictions(fit, X):
    coef = fit["coef"]
    intercept = fit["intercept"]
    return [_sigmoid(intercept + _dot(coef, row)) for row in X]


def _display_path(path):
    """Use a repository-relative path when possible; never leak a host path by accident."""
    candidate = Path(path)
    try:
        return str(candidate.resolve().relative_to(_REPO.resolve()))
    except Exception:
        return candidate.name


def _display_command_path(value):
    """Keep recorded paths short and portable: repo-relative, then $HOME-relative."""
    text = str(value)
    try:
        return str(Path(text).absolute().relative_to(_REPO))
    except ValueError:
        pass
    home = str(Path.home())
    if text == home:
        return "$HOME"
    if text.startswith(home + os.sep):
        return "$HOME/" + text[len(home) + 1 :]
    return text


def _command_string(argv):
    """Record the invocation without secrets, keeping the local env route explicit."""
    parts = []
    for key in ("TABPFN_MODEL_PATH", "SSL_CERT_FILE"):
        value = os.environ.get(key)
        if value:
            parts.append(f"{key}={_display_command_path(value)}")
    if argv is None:
        original = list(getattr(sys, "orig_argv", []) or [])
        rest = original[1:] if len(original) >= 2 else [sys.argv[0], *sys.argv[1:]]
    else:
        rest = ["scripts/diagnostics/s2_attribution.py", *argv]
    executable_label = _display_command_path(sys.executable)
    if executable_label == sys.executable and not Path(sys.executable).is_relative_to(_REPO):
        executable_label = "python"
    parts.append(executable_label)
    parts.extend(shlex.quote(str(part)) for part in rest)
    return " ".join(parts)


def run_study(
    *,
    data_path=DATA_FILE,
    seed=DEFAULT_SEED,
    n_folds=N_FOLDS,
    repeats=N_REPEATS,
    cap=SUBSAMPLE_CAP,
    model_path=None,
    tfm_builder=None,
    glm_fitter=None,
):
    """Run both arms on the fixed 2,000-row working set and return the measurements."""
    data = load_dataset(data_path, TARGET)
    dataset_name = Path(data_path).stem or DATASET
    features = data["feature_names"]
    design_columns = data["design_columns"]
    feature_design_indices = data["feature_design_indices"]
    encoded = data["encoded"]
    y = data["y"]
    numeric_features = data["numeric_features"]

    preregistration = preregister_blocks(features, numeric_features, data["raw_rows"])
    if cap != SUBSAMPLE_CAP:
        raise SystemExit(
            f"this study is pre-registered at the {SUBSAMPLE_CAP}-row working set; got cap={cap}"
        )
    indices = stratified_subsample(y, cap, seed)
    folds = stratified_folds(indices, y, n_folds, seed)
    subsample = {
        "row_cap": cap,
        "cap_rows": cap,
        "rows_available": len(y),
        "rows_sampled": len(indices),
        "n_folds": n_folds,
        "seed": seed,
        "train_rows_per_fold": len(folds[0][0]),
        "test_rows_per_fold": len(folds[0][1]),
        "subsample_index_sha256": _stable_json_sha(indices),
        "note": (
            f"attribution and coefficients are estimated on the fixed {cap}-row eudirectlapse "
            f"working set ({len(folds[0][0])} train / {len(folds[0][1])} test per fold x "
            f"{n_folds} folds, seed {seed}); the full 23,060-row table was not fitted"
        ),
    }

    fold_rows = []
    glm_fold_fits = []
    tfm_fold_importances = []
    tfm_fold_directions = []
    tfm_fold_aucs = []
    glm_fold_aucs = []
    glm_train_sds = []
    tfm_status = "ok"
    tfm_reason = None
    tfm_provider = tfm_builder or default_tfm_builder

    for fold_index, (train_indices, test_indices) in enumerate(folds):
        X_train = [encoded[i] for i in train_indices]
        y_train = [y[i] for i in train_indices]
        X_test = [encoded[i] for i in test_indices]
        y_test = [y[i] for i in test_indices]

        fit = (glm_fitter or fit_logistic_glm)(X_train, y_train)
        glm_fold_fits.append(fit)
        glm_probabilities = _glm_predictions(fit, X_test)
        glm_auc = roc_auc(y_test, glm_probabilities)
        glm_fold_aucs.append(glm_auc)
        glm_train_sds.append(
            [_std([row[j] for row in X_train]) for j in range(len(design_columns))]
        )
        tfm_auc = None

        if tfm_status == "ok":
            try:
                predictor = tfm_provider(X_train, y_train, model_path, seed)
                tfm_scores = predictor(X_test)
                tfm_auc = roc_auc(y_test, tfm_scores)
                tfm_fold_aucs.append(tfm_auc)
                permutation = permutation_importance(
                    predictor, X_test, y_test, n_repeats=repeats, seed=seed + fold_index
                )
                tfm_fold_importances.append(permutation["importance"])
                directions = []
                for column_index in range(len(design_columns)):
                    column = [row[column_index] for row in X_test]
                    rho = spearman(column, tfm_scores)
                    directions.append(0.0 if rho is None else rho)
                tfm_fold_directions.append(directions)
            except TfmUnavailable as error:
                tfm_status = "untested"
                tfm_reason = str(error)

        fold_rows.append({
            "row_cap": cap,
            "fold": fold_index,
            "n_train": len(train_indices),
            "n_test": len(test_indices),
            "test_index_sha256": _stable_json_sha(test_indices),
            "glm_iterations": fit.get("iterations"),
            "glm_max_iter": fit.get("max_iter", GLM_MAX_ITER),
            "glm_converged": fit.get("converged"),
            "glm_backend": fit.get("backend"),
            "glm_auc": _round(glm_auc, 6),
            "tfm_auc": _round(tfm_auc, 6),
        })

    glm_design_raw = [
        _mean(fit["coef"][j] for fit in glm_fold_fits) for j in range(len(design_columns))
    ]
    glm_design_standardized = [
        _mean(glm_fold_fits[k]["coef"][j] * glm_train_sds[k][j] for k in range(len(folds)))
        for j in range(len(design_columns))
    ]
    glm_coef_raw = [
        sum(glm_design_raw[j] for j in feature_design_indices[feature])
        for feature in features
    ]
    glm_coef_standardized = [
        sum(glm_design_standardized[j] for j in feature_design_indices[feature])
        for feature in features
    ]
    glm_abs_standardized = [
        sum(abs(glm_design_standardized[j]) for j in feature_design_indices[feature])
        for feature in features
    ]
    glm_sign_agreement = []
    for j, feature in enumerate(features):
        mean_coef = glm_coef_raw[j]
        direction = _sign(mean_coef)
        if direction in (None, 0):
            glm_sign_agreement.append(None)
        else:
            same = sum(
                1
                for fit in glm_fold_fits
                if _sign(sum(fit["coef"][k] for k in feature_design_indices[feature])) == direction
            )
            glm_sign_agreement.append(_round(same / len(folds), 6))

    block_of = {
        feature: block["block"]
        for block in preregistration["blocks"]
        for feature in block["features"]
    }
    working_encoded = [encoded[i] for i in indices]
    working_y = [y[i] for i in indices]
    feature_rows = []
    for j, feature in enumerate(features):
        design_indices = feature_design_indices[feature]
        univariate_values = [
            univariate_auc(working_encoded, working_y, k) for k in design_indices
        ]
        feature_rows.append({
            "row_cap": cap,
            "feature": feature,
            "block": block_of[feature],
            "n_design_columns": len(design_indices),
            "univariate_auc": _round(max(univariate_values), 6) if univariate_values else 0.5,
            "glm_coef_raw": _round(glm_coef_raw[j], 6),
            "glm_coef_standardized": _round(glm_coef_standardized[j], 6),
            "glm_abs_standardized": _round(glm_abs_standardized[j], 6),
            "glm_sign_fold_agreement": glm_sign_agreement[j],
        })

    tfm_importance = None
    tfm_direction_signs = None
    tfm_signed_attribution = None
    if tfm_status == "ok" and tfm_fold_importances:
        tfm_fold_feature_magnitudes = []
        tfm_fold_feature_signed = []
        for fold_importance, fold_directions in zip(tfm_fold_importances, tfm_fold_directions):
            fold_magnitudes = []
            fold_signed = []
            for feature in features:
                design_indices = feature_design_indices[feature]
                fold_magnitudes.append(
                    sum(abs(fold_importance[k]) for k in design_indices)
                )
                fold_signed.append(
                    sum(
                        (_sign(fold_directions[k]) or 0) * abs(fold_importance[k])
                        for k in design_indices
                    )
                )
            tfm_fold_feature_magnitudes.append(fold_magnitudes)
            tfm_fold_feature_signed.append(fold_signed)
        tfm_importance = [
            _mean([fold_values[j] for fold_values in tfm_fold_feature_magnitudes])
            for j in range(len(features))
        ]
        tfm_signed_attribution = [
            _mean([fold_values[j] for fold_values in tfm_fold_feature_signed])
            for j in range(len(features))
        ]
        tfm_importance_fold_sd = [
            _std([fold_values[j] for fold_values in tfm_fold_feature_magnitudes], ddof=1)
            if len(tfm_fold_feature_magnitudes) > 1 else 0.0
            for j in range(len(features))
        ]
        tfm_direction_values = [
            (tfm_signed_attribution[j] / tfm_importance[j]) if tfm_importance[j] > 0 else 0.0
            for j in range(len(features))
        ]
        tfm_direction_signs = [_sign(value) or 0 for value in tfm_signed_attribution]
        for j, row in enumerate(feature_rows):
            row["tfm_importance"] = _round(tfm_importance[j], 6)
            row["tfm_importance_fold_sd"] = _round(tfm_importance_fold_sd[j], 6)
            row["tfm_direction_correlation"] = _round(tfm_direction_values[j], 6)
            row["tfm_direction"] = tfm_direction_signs[j]
            row["tfm_signed_attribution"] = _round(tfm_signed_attribution[j], 6)
    else:
        for row in feature_rows:
            row["tfm_importance"] = None
            row["tfm_importance_fold_sd"] = None
            row["tfm_direction_correlation"] = None
            row["tfm_direction"] = None
            row["tfm_signed_attribution"] = None

    tfm_order = sorted(
        range(len(features)),
        key=lambda j: (
            feature_rows[j]["tfm_importance"] is None,
            -(feature_rows[j]["tfm_importance"] or 0.0),
            features[j],
        ),
    )
    glm_order = sorted(
        range(len(features)),
        key=lambda j: (-glm_abs_standardized[j], features[j]),
    )
    tfm_ranks = {features[j]: position for position, j in enumerate(tfm_order, 1)}
    glm_ranks = {features[j]: position for position, j in enumerate(glm_order, 1)}
    for row in feature_rows:
        row["tfm_rank"] = tfm_ranks[row["feature"]] if tfm_importance is not None else None
        row["glm_rank"] = glm_ranks[row["feature"]]

    tfm_block = {
        "row_cap": cap,
        "status": tfm_status,
        "reason": tfm_reason,
        "provenance": tfm_provenance(
            model_path,
            model_constructed=(tfm_status == "ok" and tfm_builder is None),
        ),
        "importance_method": (
            "held-out permutation importance (sum of absolute drops in ROC AUC over the "
            "feature's one-hot design columns)"
        ),
        "repeats": repeats,
        "signed_direction_method": (
            "sign of feature-prediction Spearman on held-out rows, multiplied by absolute "
            "permutation drop per one-hot design column then summed to the source feature"
        ),
        "test_auc_mean": _round(_mean(tfm_fold_aucs), 6) if tfm_fold_aucs else None,
        "test_auc_folds": [_round(value, 6) for value in tfm_fold_aucs],
        "importance": (
            {features[j]: _round(tfm_importance[j], 6) for j in range(len(features))}
            if tfm_importance is not None else None
        ),
        "signed_attribution": (
            {features[j]: _round(tfm_signed_attribution[j], 6) for j in range(len(features))}
            if tfm_signed_attribution is not None else None
        ),
        "design_importance": (
            {
                design_columns[j]: _round(_mean(fold_values[j] for fold_values in tfm_fold_importances), 6)
                for j in range(len(design_columns))
            }
            if tfm_fold_importances else None
        ),
    }

    glm_backends = sorted(
        {fit.get("backend") for fit in glm_fold_fits if fit.get("backend")}
    )
    if glm_backends == ["pure-python-newton-irls"]:
        glm_estimator_used = "pure-python Newton-IRLS unpenalised logistic MLE"
    elif glm_backends == ["sklearn.LogisticRegression(penalty=None,lbfgs)"]:
        glm_estimator_used = "scikit-learn LogisticRegression(penalty=None, solver='lbfgs')"
    else:
        glm_estimator_used = ", ".join(glm_backends) or None

    glm_block = {
        "row_cap": cap,
        "estimator": (
            "benchmark logisticglm: LogisticRegression(penalty=None, solver='lbfgs', "
            f"max_iter={GLM_MAX_ITER}, random_state=0)"
        ),
        "estimator_used": glm_estimator_used,
        "backend": (
            glm_backends[0] if len(glm_backends) == 1 else (glm_backends or None)
        ),
        "backends": glm_backends,
        "all_folds_converged": bool(all(fit.get("converged") for fit in glm_fold_fits)),
        "converged_folds": sum(1 for fit in glm_fold_fits if fit.get("converged")),
        "n_folds": len(glm_fold_fits),
        "solver_folds": [
            {
                "row_cap": cap,
                "fold": index,
                "iterations": fit.get("iterations"),
                "max_iter": fit.get("max_iter", GLM_MAX_ITER),
                "converged": fit.get("converged"),
                "backend": fit.get("backend"),
            }
            for index, fit in enumerate(glm_fold_fits)
        ],
        "test_auc_mean": _round(_mean(glm_fold_aucs), 6) if glm_fold_aucs else None,
        "test_auc_folds": [_round(value, 6) for value in glm_fold_aucs],
        "coefficients_raw": {
            features[j]: _round(glm_coef_raw[j], 6) for j in range(len(features))
        },
        "coefficients_standardized": {
            features[j]: _round(glm_coef_standardized[j], 6) for j in range(len(features))
        },
        "design_coefficients_raw": {
            design_columns[j]: _round(glm_design_raw[j], 6) for j in range(len(design_columns))
        },
        "design_coefficients_standardized": {
            design_columns[j]: _round(glm_design_standardized[j], 6)
            for j in range(len(design_columns))
        },
        "coefficient_sign_fold_agreement": {
            features[j]: glm_sign_agreement[j] for j in range(len(features))
        },
    }

    if tfm_importance is not None:
        comparison = compare_attributions(
            preregistration["blocks"],
            features,
            tfm_importance,
            tfm_direction_signs,
            glm_coef_standardized,
            glm_coef_raw,
            tfm_signed=tfm_signed_attribution,
            glm_abs_standardized=glm_abs_standardized,
        )
        block_rows = comparison["blocks"]
    else:
        block_rows = evaluate_blocks(
            preregistration["blocks"],
            None,
            {f: v for f, v in zip(features, glm_abs_standardized)},
            None,
            {f: v for f, v in zip(features, glm_coef_standardized)},
        )
        comparison = {
            "row_cap": cap,
            "block_spearman": None,
            "block_spearman_raw_glm": None,
            "top_ten_overlap": None,
            "blocks": block_rows,
            "within_block_rank_agreement": [],
            "signed_agreement": [],
            "verdict": {
                "row_cap": cap,
                "verdict": "UNTESTED",
                "reading": (
                    "the TFM arm could not be regenerated in this environment, so the "
                    "pre-registered bar and falsifier were not evaluated"
                ),
                "bar": {
                    "block_spearman_min": BLOCK_SPEARMAN_BAR,
                    "within_block_alpha": WITHIN_BLOCK_ALPHA,
                    "bar_met": None,
                },
                "top_blocks": [],
                "opposite_sign_top_blocks": [],
                "opposite_sign_reportable": False,
                "actuarial_review_required": False,
                "within_block_better_than_chance_blocks": [],
                "limitations": [
                    f"all values are on the fixed {cap}-row working set, not the full table",
                    f"TFM arm unavailable: {tfm_reason}",
                ],
            },
        }

    measurements = {
        "row_cap": cap,
        "question": (
            "is the TFM-vs-GLM feature disagreement a premium-block collinearity artefact or "
            "genuine rank disagreement"
        ),
        "dataset": {
            "name": dataset_name,
            "target": TARGET,
            "path": _display_path(data_path),
            "sha256": _sha256_file(data_path),
            "rows": len(y),
        },
        "subsample": subsample,
        "preprocessing": {
            "row_cap": cap,
            "regime": (
                "one-hot categoricals with the first sorted level as reference (dropped); "
                "numeric columns unchanged; both arms share the same design"
            ),
            "note": (
                "the full one-hot width is 63 columns before dropping references; the fitted "
                "design has 54 columns (one reference level dropped per categorical feature)"
            ),
            "n_features": len(features),
            "n_features_after_one_hot": data["one_hot_width"],
            "n_design_columns": data["n_design_columns"],
            "numeric_features": numeric_features,
            "categorical_features": data["categorical_features"],
            "reference_levels": data["reference_levels"],
            "design_columns": design_columns,
            "feature_design_indices": feature_design_indices,
        },
        "preregistration": preregistration,
        "tfm": tfm_block,
        "glm": glm_block,
        "features": feature_rows,
        "features_table": {"row_cap": cap, "rows": feature_rows},
        "blocks_table": {"row_cap": cap, "rows": block_rows},
        "folds_table": {"row_cap": cap, "rows": fold_rows},
        "comparison": comparison,
        "verdict": comparison["verdict"],
        "no_token_spend": True,
    }
    return {
        "measurements": measurements,
        "feature_rows": feature_rows,
        "block_rows": block_rows,
        "fold_rows": fold_rows,
        "artifact": {
            "diagnostic": DIAGNOSTIC,
            "dataset": dataset_name,
            "target": TARGET,
            "row_cap": cap,
            "measurements": measurements,
        },
    }


# ---------------------------------------------------------------------------
# Writing the run artifact
# ---------------------------------------------------------------------------
def _write_csv(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=columns, extrasaction="ignore", lineterminator="\n"
        )
        writer.writeheader()
        for row in rows:
            flat = {}
            for key in columns:
                value = row.get(key)
                if isinstance(value, (list, dict)):
                    value = json.dumps(value, sort_keys=True, separators=(",", ":"))
                if isinstance(value, bool):
                    value = "true" if value else "false"
                flat[key] = value
            writer.writerow(flat)


def _markdown_table(rows, columns):
    if not rows:
        return "_no rows_\n"
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    for row in rows:
        cells = []
        for column in columns:
            value = row.get(column)
            if isinstance(value, (list, dict)):
                value = json.dumps(value, sort_keys=True)
            if isinstance(value, float):
                value = f"{value:.6g}"
            cells.append("" if value is None else str(value))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def write_run_artifacts(run_dir, result, *, run_id, command_argv, created_utc=None):
    run_dir = Path(run_dir)
    if run_dir.exists():
        raise SystemExit(f"refusing to overwrite an existing run directory: {run_dir}")
    run_dir.mkdir(parents=True)
    created_utc = created_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        ignore_untracked = [
            run_dir.resolve().relative_to(_REPO.resolve()).as_posix()
        ]
    except ValueError:
        ignore_untracked = []
    artifact = {
        **result["artifact"],
        "run_id": run_id,
        "created_utc": created_utc,
        "command": command_argv,
        "revision": git_revision(ignore_untracked=ignore_untracked),
        "environment_pins": environment_pins(),
    }
    artifact_path = run_dir / "artifact.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    manifest = {
        "run_id": run_id,
        "diagnostic": DIAGNOSTIC,
        "created_utc": created_utc,
        "command": command_argv,
        "revision": artifact["revision"],
        "environment_pins": artifact["environment_pins"],
        "dataset": result["artifact"]["dataset"],
        "dataset_sha256": result["measurements"]["dataset"]["sha256"],
        "row_cap": result["artifact"]["row_cap"],
        "artifact_path": _display_path(artifact_path),
        "status": result["measurements"]["verdict"]["verdict"],
        "no_token_spend": True,
    }
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    feature_columns = [
        "feature", "block", "row_cap", "univariate_auc",
        "tfm_importance", "tfm_importance_fold_sd", "tfm_direction_correlation",
        "tfm_direction", "tfm_signed_attribution", "tfm_rank",
        "glm_coef_raw", "glm_coef_standardized", "glm_abs_standardized",
        "glm_sign_fold_agreement", "glm_rank",
    ]
    block_columns = [
        "block", "features", "size", "row_cap", "tfm_block_rank", "is_top_block",
        "tfm_importance_total", "glm_abs_coef_total", "tfm_signed_total",
        "glm_signed_total", "tfm_sign", "glm_sign", "signed_agreement", "opposite_sign",
    ]
    fold_columns = [
        "fold", "row_cap", "n_train", "n_test", "glm_iterations", "glm_max_iter",
        "glm_converged", "glm_backend", "glm_auc", "tfm_auc",
    ]
    _write_csv(run_dir / "feature_table.csv", result["feature_rows"], feature_columns)
    _write_csv(run_dir / "block_table.csv", result["block_rows"], block_columns)
    _write_csv(run_dir / "fold_table.csv", result["fold_rows"], fold_columns)

    measurements = result["measurements"]
    verdict = measurements["verdict"]
    subsample = measurements["subsample"]
    cap_line = (
        f"**Row cap:** every table in this run is on the fixed **{measurements['row_cap']}-row** "
        f"working set ({subsample['train_rows_per_fold']} train / {subsample['test_rows_per_fold']} test "
        f"per fold, {subsample['n_folds']} folds, seed {subsample['seed']})."
    )
    lines = [
        f"# S2 attribution run — {run_id}",
        "",
        f"> **Status:** run artifact. {cap_line}",
        "",
        f"- **Verdict:** `{verdict['verdict']}`",
        f"- **Reading:** {verdict['reading']}",
        f"- **Dataset SHA-256:** `{measurements['dataset']['sha256']}`",
        f"- **Artifact:** `artifact.json` (`{_display_path(artifact_path)}`)",
        "- **No token spend:** yes (local route only)",
        "",
        "## Pre-registered blocks (variable roles)",
        "",
        f"_All blocks below use the {measurements['row_cap']}-row cap for the attribution tables; "
        f"blocks are assigned by variable role before fitting. The correlation matrix on "
        f"{measurements['dataset']['rows']:,} rows is retained for premium/VIF and within-block "
        f"diagnostics._",
        "",
        _markdown_table(
            [
                {
                    "block": block["block"],
                    "features": ", ".join(block["features"]),
                    "size": len(block["features"]),
                    "max_abs_r": block["max_abs_correlation"],
                    "row_cap": measurements["row_cap"],
                }
                for block in measurements["preregistration"]["blocks"]
            ],
            ["block", "features", "size", "max_abs_r", "row_cap"],
        ),
        "",
        f"Premium block: `prem_final`–`prem_pure` r = "
        f"{measurements['preregistration']['premium_definition']['prem_final_prem_pure_r']}; "
        f"max VIF = {measurements['preregistration']['max_vif']} "
        f"({measurements['preregistration']['max_vif_feature']}).",
        "",
        "## Feature attributions",
        "",
        f"_All values in this table are on the {measurements['row_cap']}-row working set._",
        "",
        _markdown_table(result["feature_rows"], feature_columns),
        "",
        "## Block comparison",
        "",
        f"_All values in this table are on the {measurements['row_cap']}-row working set._",
        "",
        _markdown_table(result["block_rows"], block_columns),
        "",
        "## Per-fold fits",
        "",
        f"_All values in this table are on the {measurements['row_cap']}-row working set._",
        "",
        _markdown_table(result["fold_rows"], fold_columns),
        "",
        "## Method notes",
        "",
        f"- TFM: `{measurements['tfm']['status']}`"
        + (f" — {measurements['tfm']['reason']}" if measurements["tfm"].get("reason") else ""),
        f"- GLM: {measurements['glm'].get('estimator_used') or measurements['glm']['estimator']}; "
        f"backend `{measurements['glm']['backend']}`; converged on "
        f"{measurements['glm']['converged_folds']}/{measurements['glm']['n_folds']} folds.",
        f"- Block-level Spearman: {measurements['comparison']['block_spearman']}; "
        f"top-ten Jaccard: "
        f"{(measurements['comparison']['top_ten_overlap'] or {}).get('jaccard')}; "
        f"chance baseline: "
        f"{(measurements['comparison']['top_ten_overlap'] or {}).get('chance_overlap_baseline')}.",
        f"- Actuarial review required: "
        f"{verdict.get('actuarial_review_required', False)}"
        + (
            f" (top block(s): {', '.join(verdict['opposite_sign_top_blocks'])})"
            if verdict.get("opposite_sign_top_blocks") else ""
        ),
        "",
    ]
    (run_dir / "README.md").write_text("\n".join(lines), encoding="utf-8")
    return artifact_path


def main(argv=None, *, root=None, tfm_builder=None, glm_fitter=None):
    parser = argparse.ArgumentParser(description="S2 signed block-aware attribution comparison.")
    parser.add_argument("--run-id", default=None, help="new results run directory name")
    parser.add_argument("--root", type=Path, default=_REPO / "results", help="results root")
    parser.add_argument("--data", type=Path, default=DATA_FILE, help="eudirectlapse CSV")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="sample/fold seed")
    parser.add_argument("--repeats", type=int, default=N_REPEATS, help="permutation repeats")
    parser.add_argument("--model-path", default=None, help="local v3_default checkpoint path")
    args = parser.parse_args(argv)

    if args.seed != DEFAULT_SEED:
        raise SystemExit(f"the pre-registered working-set seed is {DEFAULT_SEED}")
    run_id = args.run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    command_argv = _command_string(argv)
    result = run_study(
        data_path=args.data,
        seed=args.seed,
        repeats=args.repeats,
        model_path=args.model_path or os.environ.get("TABPFN_MODEL_PATH"),
        tfm_builder=tfm_builder,
        glm_fitter=glm_fitter,
    )
    run_root = Path(root) if root is not None else args.root
    artifact_path = write_run_artifacts(
        run_root / run_id,
        result,
        run_id=run_id,
        command_argv=command_argv,
    )
    verdict = result["measurements"]["verdict"]
    print(f"{DIAGNOSTIC}: {artifact_path}")
    print(f"  verdict: {verdict['verdict']}")
    print(f"  {verdict['reading']}")
    print(f"  row cap: {result['measurements']['row_cap']}")
    if result["measurements"]["comparison"].get("block_spearman") is not None:
        print(
            "  block Spearman:",
            result["measurements"]["comparison"]["block_spearman"],
            "| top-ten Jaccard:",
            result["measurements"]["comparison"]["top_ten_overlap"]["jaccard"],
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
