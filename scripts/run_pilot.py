#!/usr/bin/env python3
"""
Fine-tuning pilot: step-by-step execution for CLI.

Usage:
    python scripts/run_pilot.py                          # all datasets, all arms, default config
    python scripts/run_pilot.py --dataset coil2000       # one dataset
    python scripts/run_pilot.py --aggregate              # aggregate results
    python scripts/run_pilot.py --epochs 30              # epoch ladder (library default is 30)
    python scripts/run_pilot.py --seeds 42,43,44 --folds 5
    python scripts/run_pilot.py --rung P1c               # scale rung (see RUNG presets)

Pilot 2 additions (see docs/experiments/pilot2-phase2/FINETUNING_PREREQUISITES.md):
  PR-1  run manifest written per invocation and per arm
  PR-3  fine-tuned weights saved + sha256 (--save-models)
  PR-4  matched-inference-context assertion between the two TabPFN arms
  PR-5  LODO exclusion assertion for pooled/transfer arms
  PR-6  dataset and split fingerprints (sha256 + index hash)
  PR-7  `epochs` as a first-class, recorded factor
"""
import sys
import os
import json
from functools import lru_cache
import time
import argparse
import subprocess
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import torch
from sklearn.model_selection import train_test_split, StratifiedKFold
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier

# Ensure repo imports work (handle both __file__ and piped execution)
if "__file__" in dir():
    REPO_ROOT = Path(__file__).resolve().parents[1]
else:
    REPO_ROOT = Path(os.getcwd())
sys.path.insert(0, str(REPO_ROOT))

# Provenance lives in `src/provenance.py` since #211, so the pilot and the diagnostics
# (D1-D5) share one implementation of the fingerprint, the matched-context assertion and
# the record writer instead of each spelling them differently. The same `<repo>/src` path
# `scripts/analyse_pilot.py` uses for `paired_analysis`.
sys.path.insert(0, str(REPO_ROOT / "src"))

from provenance import (
    experiment_section,
    ARM_RECORD_SCHEMA_VERSION,
    BASELINE_TABPFN_ARM,
    PILOT_RUN_SCHEMA_VERSION,
    FT_ARMS,
    DataSource,
    assert_matched_context,
    code_section,
    dataset_fingerprint as _shared_dataset_fingerprint,
    inference_context_rows,
    model_section,
    provenance_block,
    sha256_array,
    sha256_file as _sha256_file,
    split_rule,
    split_section,
)
from experiment_spec import (  # noqa: E402
    RegistryError,
    arm_epoch_budget,
    load_registry,
)
from model_version import checkpoint_mismatch, expected_checkpoint, explicit_model_path  # noqa: E402

# The arm record's layout is `provenance.ARM_RECORD_SCHEMA_VERSION` (3 since #241) and the
# invocation manifest's is `provenance.PILOT_RUN_SCHEMA_VERSION` (2): one definition each, in
# the module whose reader dispatches on them, so a writer cannot bump a version the reader has
# not been taught. The manifest and `meta.FAILED.json` carry no provenance block, so they keep
# their own version rather than inheriting the arm record's.

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
# `epochs` is the real fine-tuning budget. The shipped trainer's default is 30;
# we default to 3 to preserve R1 parity, and the ladder is {3, 10, 30}.
#
# `context_samples` is LEGACY: it was never a TabPFN parameter and is used by
# NEITHER arm. Arm A fits on all training rows; arm B's trainer subsamples via
# `n_finetune_ctx_plus_query_samples` (default 50000, inert at our sizes). It is
# retained only so the record can show it was carried forward and is unused --
# see FINE_TUNING_PILOT_RESULTS.md §5d.4.
DEFAULT_CONFIG = {
    "epochs": 3,
    # P8: the budget test must measure the TRAINING BUDGET, not whatever early stopping allowed.
    # Pinned off for every fine-tuning arm, and recorded, so a ladder rung cannot silently become
    # "as far as patience got" while its manifest claims 30 epochs.
    "early_stopping": False,
    "n_estimators": 2,
    "learning_rate": 1e-5,
    "fit_mode": "batched",
    "context_samples": 64,  # UNUSED by both arms -- recorded as such
}

LEGACY_UNUSED_KEYS = ("context_samples",)

# Scale rungs (PILOT_2_DESIGN.md §4.3). None = use the file as-is (full).
RUNG = {
    "P1a": {"train_size": 2000, "test_size": 1000},
    "P1b": {"train_size": 5000, "test_size": 2000},
    "P1c": {"train_size": None, "test_size": None},  # full data
}

DEFAULT_SEED = 42
SEEDS = [DEFAULT_SEED]
TRAIN_SIZE = 2000
TEST_SIZE = 1000

# The registry the pilot reads when it is given an experiment id (#238). One file serves
# both runners; the pilot reads its own experiment kind from it.
REGISTRY_TOML = REPO_ROOT / "scripts" / "eval" / "insurance_benchmark_v1" / "experiments.toml"

DATASETS = {
    "coil2000": {"file": "coil2000.csv", "target": "CARAVAN"},
    "uslapseagent": {"file": "uslapseagent.csv", "target": "surrender"},
    "eudirectlapse": {"file": "eudirectlapse.csv", "target": "lapse"},
    "spanish_motor_lapse": {
        "file": "spanish_motor_lapse.csv",
        "target": "LapseB",
        # Post-outcome columns: both describe claims during the policy year whose end state is
        # the label. The readiness study measured 0.023 AUC from them and P2 requires their
        # exclusion (#444). Applied by `load_dataset`, recorded by `dataset_fingerprint`.
        "drop": ("N_claims_year", "Cost_claims_year"),
    },
}

DATA_DIR = REPO_ROOT / "data" / "raw"
OUTPUT_DIR = REPO_ROOT / "outputs" / "finetune" / "pilot"
# The experiment this run named and its declared config, or None (#238). Set once in
# main(); read by the record writer, so the artifact states declared beside resolved.
DECLARED_EXPERIMENT: dict | None = None

# Where the datasets come from. `main` is a MOVING reference: if a CSV changes on that
# branch, a re-run silently gets different bytes -- the content fingerprint can only
# tell you it changed, it cannot recover the original. Pin it for a reproducible run:
#
#     export TFM_DATA_REF=<commit-sha>
#
# The ref and the resolved URL are recorded per dataset, so a run states exactly where
# its bytes came from.
DATA_REPO = os.environ.get("TFM_DATA_REPO", "IFoA-ADSWP/tabular-foundation-model")
DATA_REF = os.environ.get("TFM_DATA_REF", "main")


# ---------------------------------------------------------------------------
# Fingerprints, versions, hashes  (PR-6, PR-1)
# ---------------------------------------------------------------------------
def _git_info():
    def run(*args):
        try:
            return subprocess.run(
                ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, timeout=10
            ).stdout.strip()
        except Exception:
            return None

    porcelain = run("status", "--porcelain") or ""
    tracked_changes = [
        ln for ln in porcelain.splitlines() if ln[:2].strip() and not ln.startswith("??")
    ]
    # A recorded SHA only describes the code that ran if no TRACKED file was changed.
    # Untracked files are excluded on purpose: the box's own bootstrap writes data and
    # artefacts into the clone, and counting those would mark every real run dirty.
    # The directories that actually affect a result are what matter.
    code_changes = [
        ln for ln in tracked_changes
        if ln[3:].split("/")[0] in ("scripts", "src", "tests", "configs")
    ]
    return {
        "branch": run("rev-parse", "--abbrev-ref", "HEAD"),
        "commit_sha": run("rev-parse", "HEAD"),
        "dirty": bool(tracked_changes),
        "dirty_note": (
            "tracked files modified; commit_sha does NOT describe the code that ran"
            if tracked_changes else None
        ),
        "modified_tracked_files": sorted(ln[3:] for ln in tracked_changes)[:20],
        "modified_code_files": sorted(ln[3:] for ln in code_changes)[:20],
        "untracked_count": sum(1 for ln in porcelain.splitlines() if ln.startswith("??")),
    }


def _host_info():
    info = {
        "hostname": os.uname().nodename,
        "cpu_ram_gb": None,
        "gpu_count": 0,
    }
    try:
        if hasattr(os, "sysconf") and "SC_PAGE_SIZE" in dir(os):
            info["cpu_ram_gb"] = round(
                os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9, 1
            )
    except Exception:
        pass
    if torch.cuda.is_available():
        info.update(
            {
                "gpu_count": torch.cuda.device_count(),
                "gpu_name": torch.cuda.get_device_name(0),
                "vram_gb": round(torch.cuda.get_device_properties(0).total_memory / 1e9, 1),
                "cuda_version": getattr(torch.version, "cuda", None),
            }
        )
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
        if out:
            info["driver_version"] = out.splitlines()[0]
    except Exception:
        pass
    return info


def declared_drop(name):
    """The leak-drops a dataset declaration applies, before encoding and in the record.

    One declaration, read by both `load_dataset` and `dataset_fingerprint`, so the matrix a run
    trains on and the `drop` its record names cannot drift apart (#241, #444).
    """
    return tuple(DATASETS[name].get("drop") or ())


def dataset_fingerprint(name, *, frame=None, drop=None, source=None):
    """Pilot adapter over `provenance.dataset_fingerprint` (PR-6, moved by #211).

    Which file and which target a dataset *name* means, and which ref this run pinned, are
    this runner's declarations -- not facts `src/provenance.py` can know. The mechanics of the
    fingerprint (hash, shape, balance, recorded source) are shared with the diagnostics; the
    binding is six lines here. #241 narrowed the shared helper to a frame plus target and drop
    columns, so this adapter reads the file (or takes the frame the caller already loaded) and
    passes it on.

    `drop` comes from the dataset declaration unless the caller names its own, so the leak-drops
    a run actually applied are recorded by the runner that applied them. A dataset with no
    declaration drop records `[]`; a declared drop is read through `declared_drop`, the same
    helper `load_dataset` uses, so the record and the matrix share one declaration. The entry's
    `columns` and `n_cols` describe the source file, not the encoded matrix.

    A table that is not on disk is STATE, not an error: the shared helper returns
    `exists: false` rather than omitting the dataset, so a run that could not find its data is
    legible.
    """
    info = DATASETS[name]
    path = DATA_DIR / info["file"]
    if drop is None:
        drop = declared_drop(name)
    return _shared_dataset_fingerprint(
        name,
        frame=frame,
        target=info["target"],
        drop=drop,
        path=path,
        repo_root=REPO_ROOT,
        source=source
        or DataSource(
            url=data_source_url(info["file"]),
            repo=DATA_REPO,
            ref=DATA_REF,
            ref_is_pinned=DATA_REF != "main",
        ),
    )


def _checkpoints():
    """Record the checkpoint file(s) actually on disk.

    docs/MODEL_VERSIONS.md requires the weights ID, not just the pip version:
    "tabpfn==2.6.0 is the pip package, not the model." The resolved cache file
    is the only reliable proof of which weights ran.
    """
    roots = [
        Path.home() / ".cache" / "tabpfn",
        Path.home() / "Library" / "Caches" / "tabpfn",
    ]
    found = []
    for root in roots:
        if root.is_dir():
            found += sorted(p.name for p in root.glob("*.ckpt"))
    return found


def _assert_expected_checkpoint():
    """Refuse a launch whose cached weights are not the line it claims to run.

    `auto` is honest about *intent* and silent about *outcome*: `TABPFN_PIN` decides which package
    runs, the package decides what `auto` loads, and the record says `auto` either way. D15 had to
    correct a draft that claimed a pin the run did not have, and a breadth cell that silently moved
    from v3 to another line would be compared against the anchor as if it were the same model.

    Empty means nobody asked; the paid-path bootstrap sets it, so a launch that skips the assertion
    records `expected_checkpoint: null` rather than passing for a check it never ran.
    """
    expected = expected_checkpoint()
    if not expected:
        return None
    reason = checkpoint_mismatch(_checkpoints(), expected)
    if reason is not None:
        raise SystemExit(
            f"\nREFUSING: this launch claims to run {expected!r} and cannot confirm it. {reason}.\n"
            "  The breadth specification says a cell that ran a different model line is not "
            "comparable with the anchor (docs/experiments/pilot2-phase2/FINETUNING_BREADTH_SPEC.md)."
        )
    return expected


def _weights_provenance():
    """The gated checkpoint this run used: which file, and its hash.

    `checkpoints` (below) records the FILENAME of whatever .ckpt is on disk, which is
    an assertion that the right weights were used, not proof of which bytes they were.
    The fetch step (scripts/gpu_helpers/fetch_weights.py) computes the sha256 and drops
    it here via TFM_WEIGHTS_MANIFEST, so the hash reaches the audit record instead of
    stopping at the log.
    """
    info = {
        "path": None,
        "sha256": None,
        "bytes": None,
        "cached_before": None,
        "downloaded": None,
        "source": None,
        "manifest_file": os.environ.get("TFM_WEIGHTS_MANIFEST"),
    }
    path = os.environ.get("TFM_WEIGHTS_MANIFEST")
    if path and os.path.exists(path):
        try:
            with open(path) as f:
                w = json.load(f)
            info.update(
                path=w.get("target_path"),
                sha256=w.get("sha256"),
                bytes=w.get("bytes"),
                cached_before=w.get("cached"),
                downloaded=w.get("downloaded"),
                source=w.get("repo_id"),
            )
        except Exception as e:
            info["error"] = f"{type(e).__name__}: {e}"
    return info


def _container_provenance():
    """The container this run happened in.

    The image is chosen at run time from the host's CUDA capability, so it is a moving
    part -- it must be recorded where the audit record lives, not only in the runner's
    own JSON. The runner interpolates these into the onstart environment.
    """
    keys = {
        "image_ref": "TFM_IMAGE_REF",
        "run_stamp": "TFM_RUN_STAMP",
        "machine_id": "TFM_MACHINE_ID",
        "host_id": "TFM_HOST_ID",
    }
    return {k: (os.environ.get(v) or None) for k, v in keys.items()}


def _runtime_versions():
    """Record the stack that produced a result.

    TabPFN changes its default checkpoint and fine-tuning API across majors,
    so a metric without the producing version is not reproducible.
    """
    import platform

    versions = {
        "python": platform.python_version(),
        "torch": torch.__version__,
        "numpy": np.__version__,
    }
    # These four can change a RESULT, not just a log line:
    #   tabpfn   -- the fine-tuning API and default checkpoint
    #   sklearn  -- the split, the scaler, LogisticRegression defaults, the metrics
    #   pandas   -- loading and one-hot encoding, i.e. the feature matrix itself
    #   catboost -- arm F. If it is absent the arm silently falls back to
    #               RandomForestClassifier, so its presence must be recorded, not assumed.
    for mod_name, key in (
        ("tabpfn", "tabpfn"),
        ("sklearn", "scikit-learn"),
        ("pandas", "pandas"),
        ("catboost", "catboost"),
    ):
        try:
            versions[key] = getattr(__import__(mod_name), "__version__", "unknown")
        except Exception:
            versions[key] = None
    return versions


@lru_cache(maxsize=1)
def pinned_model_path() -> str | None:
    """The model path an operator set, resolved once; None means the library's own default.

    One resolution per run, so the record and every estimator read the same value. `None` is a
    finding, not a failure: a label like `v3_default` is not a valid `model_path`, and passing one
    failed every arm of the 2026-10-31 smoke (#285).
    """
    return explicit_model_path()


def _model_provenance(weights=None, versions=None):
    """The model the record is about: the RESOLVED version, and the hash that corroborates it.

    No pilot record has ever carried a version, so two pilot numbers from different model eras
    are indistinguishable today. `weights_sha256` alone cannot fix it: a hash cannot be mapped
    back to a version label without reading docs/MODEL_VERSIONS.md and guessing. The resolver
    is env-first (src/model_version.py), so a re-test under TABPFN_MODEL_PATH is recorded as
    the version it actually used rather than the one the baseline assumes.
    """
    pinned = pinned_model_path()
    return model_section(
        # "auto" is the honest label when nothing was pinned: the library chose, and the record
        # must not borrow the baseline's name for a choice nobody made (#285).
        version="auto" if pinned is None else pinned,
        version_source="auto" if pinned is None else "pinned",
        weights_sha256=(weights or {}).get("sha256"),
        client_version=(versions or {}).get("tabpfn"),
    )


def _code_provenance(git=None, versions=None):
    """The code that ran: commit, whether that commit describes it, the stack, the image."""
    git = _git_info() if git is None else git
    return code_section(
        git_sha=git.get("commit_sha") or None,
        dirty=bool(git.get("dirty")),
        runtime=versions,
        image=_container_provenance().get("image_ref"),
    )


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def data_source_url(filename, repo=None, ref=None):
    """Resolved URL for a dataset, so the manifest states where the bytes came from."""
    return (
        f"https://raw.githubusercontent.com/{repo or DATA_REPO}/"
        f"{ref or DATA_REF}/data/raw/{filename}"
    )


def download_file(filename, repo=None, ref=None):
    url = data_source_url(filename, repo, ref)
    dest = DATA_DIR / filename
    if dest.exists():
        return True
    print(f"Downloading {filename}...", end=" ", flush=True)
    import urllib.request

    try:
        urllib.request.urlretrieve(url, dest)
        print("OK")
        return True
    except Exception as e:
        print(f"FAILED: {e}")
        return False


def check_data():
    missing = []
    for name, info in DATASETS.items():
        path = DATA_DIR / info["file"]
        if not path.exists():
            missing.append(info["file"])
    if missing:
        print(f"Missing data files: {missing}")
        print("Downloading from GitHub...")
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        for f in missing:
            download_file(f)
        still_missing = []
        for name, info in DATASETS.items():
            if not (DATA_DIR / info["file"]).exists():
                still_missing.append(info["file"])
        if still_missing:
            print(f"ERROR: Could not download: {still_missing}")
            return False
    return True


def load_dataset(name, target_col, max_rows=None):
    """Load and encode a dataset.

    A dataset declaration may carry leak-drops; they are applied here, before encoding, through
    the same `declared_drop` helper `dataset_fingerprint` records, so the matrix a run trains on
    and the `drop` its record names share one declaration (#241, #444). A declared drop whose
    column is absent fails closed rather than silently leaving a leak in the matrix.

    Note (PR-6): the row cap is a *uniform* sample, not stratified, so the sampled
    class balance can differ from the population. This is recorded in the
    fingerprint rather than hidden.
    """
    path = DATA_DIR / f"{name}.csv"
    df = pd.read_csv(path)
    drop = declared_drop(name)
    absent = [column for column in drop if column not in df.columns]
    if absent:
        raise ValueError(
            f"{name}: declared drop column(s) {absent} are not in {path.name}; "
            "a declared leak-drop that is not applied is a leak"
        )
    sampled = False
    if max_rows is not None and len(df) > max_rows:
        df = df.sample(n=max_rows, random_state=DEFAULT_SEED)
        sampled = True
    y = df[target_col].values.astype(int)
    X = (
        pd.get_dummies(df.drop(columns=[target_col, *drop]), drop_first=False)
        .fillna(0)
        .values.astype(np.float64)
    )
    return X, y, {"row_cap": max_rows, "row_cap_applied": sampled, "rows_loaded": int(len(df))}


def assert_context_is_training_only(
    context_idx,
    test_idx,
    *,
    allowed_idx=None,
    label="inference context",
):
    """Refuse an inference context that contains test rows (PILOT_2_DESIGN 3.1).

    The other half of the leakage guarantee. `assert_no_test_contamination` proves the test rows
    are absent from everything FITTED on; this proves they are absent from what the model is
    CONDITIONED on, which is the same failure by a different route -- a context carrying test
    rows would not raise anywhere, it would simply improve the metrics.

    `allowed_idx` is the set the context is permitted to draw from, and it is deliberately a
    parameter rather than an assumption: for the in-domain arms it is the training split, but for
    a **pooled** arm it must be `pool(T)`, so a pooled arm must pass its own allowance rather than
    inherit the training split's. Passing the wrong allowance here would make the check vacuous
    while still reporting success, which is why the recorded `context_allowed_checked` says
    whether a bound was checked at all.
    """
    ctx = np.asarray(context_idx).ravel()
    test = np.asarray(test_idx).ravel()
    out = {
        "n_context": int(ctx.size),
        "context_test_disjoint": True,
        "context_allowed_checked": allowed_idx is not None,
    }

    overlap = np.intersect1d(ctx, test, assume_unique=False)
    if overlap.size:
        raise ValueError(
            f"CONTEXT CONTAMINATION: {overlap.size} test row(s) appear in the {label} "
            f"(first: {overlap[:5].tolist()}). The model would be conditioned on rows it is "
            f"being scored on -- the leak PILOT_2_DESIGN.md 3.1 forbids."
        )

    if allowed_idx is not None:
        allowed = np.asarray(allowed_idx).ravel()
        if ctx.size and not np.isin(ctx, allowed).all():
            raise ValueError(
                f"CONTEXT OUT OF BOUNDS: {label} contains rows outside the supplied allowance "
                f"-- a context may only draw from rows its arm owns."
            )
    return out


def assert_no_test_contamination(train_idx, test_idx, dropped_idx=None, pool_idx=None,
                                 context_idx=None, allowed_idx=None):
    """Refuse a split in which test rows could reach fitting (PR-10).

    The mirror of the PR-5 pool assertion. `build_pool` proves the transfer target is
    absent from its own pool; this proves the test rows are absent from everything the
    model is fitted on. Both are cheap set operations, and both are RECORDED rather than
    assumed -- "disjoint by construction" is this project's least reliable category of
    guarantee. The inference context is precisely where a future change (pooling, a
    refit on the full dataset) could pull test rows in silently, and nothing else would
    notice: the metrics would simply improve.

    WHAT THIS CAN AND CANNOT PROVE. It proves the split WE construct is clean -- the
    indices we hand to each arm. It cannot prove anything about the reserve the library's
    trainer carves out internally for early stopping, because that happens inside the
    library on the rows we pass in; the guarantee there is that we pass ONLY training
    rows, and the fact that must be recorded (not asserted) is the trainer's
    `validation_split_ratio`, via the effective config in each arm's record.

    Raises on:
      * a test row in the training indices          -- the ordinary leak
      * a test row in the dropped remainder         -- defensive; that remainder is rows
        discarded by the train-size cap, and it must not be test rows either
      * any index outside `pool_idx`, when supplied -- a split may only use rows it owns
    """
    train = np.asarray(train_idx).ravel()
    test = np.asarray(test_idx).ravel()
    out = {
        "train_test_disjoint": True,
        "dropped_test_disjoint": True,
        "n_dropped": 0,
        "context_source": "train_split_only",
        "checked": "constructed_split_only",
    }

    overlap = np.intersect1d(train, test, assume_unique=False)
    if overlap.size:
        raise ValueError(
            f"TEST CONTAMINATION: {overlap.size} test row(s) appear in the training "
            f"indices (first: {overlap[:5].tolist()}). No metric from this split is "
            f"reportable -- this is the leakage PILOT_2_DESIGN.md 3.1 forbids."
        )

    if dropped_idx is not None:
        dropped = np.asarray(dropped_idx).ravel()
        d_overlap = np.intersect1d(dropped, test, assume_unique=False)
        if d_overlap.size:
            raise ValueError(
                f"TEST CONTAMINATION: {d_overlap.size} test row(s) appear in the dropped "
                f"remainder (first: {d_overlap[:5].tolist()})."
            )
        out["n_dropped"] = int(dropped.size)

    if pool_idx is not None:
        pool = np.asarray(pool_idx).ravel()
        for label, arr in (("training", train), ("test", test),
                           ("dropped", np.asarray(dropped_idx).ravel()
                            if dropped_idx is not None else np.empty(0, dtype=int))):
            if arr.size and not np.isin(arr, pool).all():
                raise ValueError(
                    f"SPLIT OUT OF BOUNDS: {label} indices contain rows outside the "
                    f"supplied pool -- a split may only use rows it owns."
                )

    if context_idx is not None:
        out.update(assert_context_is_training_only(context_idx, test, allowed_idx=allowed_idx))
        out["context_source"] = "explicit_indices_checked"
    else:
        # The claim is structural, not verified: say so, rather than reporting the
        # reassuring string without the check behind it.
        out["context_indices_supplied"] = False
    return out


def make_split(X, y, *, seed, train_size, test_size, fold=None, n_folds=None):
    """Produce a train/test split plus its fingerprint (PR-6).

    Two modes:
      * fold is None  -> single holdout split, train_size/test_size honoured
      * fold is given -> StratifiedKFold on all rows; train_size/test_size ignored
    """
    dropped_idx = None
    pool_idx = np.arange(len(y))
    if fold is not None:
        skf = StratifiedKFold(n_splits=n_folds, shuffle=True, random_state=seed)
        folds = list(skf.split(X, y))
        train_idx, test_idx = folds[fold]
    else:
        n_test = test_size if test_size is not None else max(int(0.3 * len(y)), 1)
        idx_all = np.arange(len(y))
        train_idx, test_idx = train_test_split(
            idx_all, test_size=n_test, random_state=seed, stratify=y
        )
        if train_size is not None and len(train_idx) > train_size:
            # The rows not kept as training data are the validation reserve. They are
            # RETAINED (not discarded) so that PR-10 can assert them disjoint from test
            # and a subset of train -- an unrecorded reserve is how "the model saw 90%
            # of the rows" becomes invisible in a like-for-like comparison.
            train_idx, dropped_idx = train_test_split(
                train_idx,
                train_size=train_size,
                random_state=seed,
                stratify=y[train_idx],
            )

    train_idx = np.sort(np.asarray(train_idx))
    test_idx = np.sort(np.asarray(test_idx))
    if dropped_idx is not None:
        dropped_idx = np.sort(np.asarray(dropped_idx))

    # PR-10: fatal before any arm runs, exactly like the PR-4 context assertion.
    # The context half is checked rather than asserted in prose: every arm implemented today
    # conditions on its training split, so it is passed explicitly here. A pooled arm
    # (C/D/R_random) draws its context from pool(T) instead and must pass that allowance
    # itself -- see assert_context_is_training_only.
    contamination = assert_no_test_contamination(
        train_idx, test_idx, dropped_idx, pool_idx,
        context_idx=train_idx, allowed_idx=train_idx,
    )

    fp = {
        "policy": "stratified_kfold" if fold is not None else "holdout_then_train_cap",
        "seed": seed,
        "fold": fold,
        "n_folds": n_folds,
        # #241: the fold construction recorded as a RULE. A description string is prose that
        # two different constructions can share; a constructor plus its parameters is
        # comparable, so a fold change shows up as a rule change rather than as a metric move.
        "rule": (
            split_rule("StratifiedKFold", n_splits=n_folds, shuffle=True, random_state=seed)
            if fold is not None
            else split_rule(
                "train_test_split",
                test_size=n_test,
                train_size=train_size,
                random_state=seed,
                stratify="y",
            )
        ),
        "n_train": int(len(train_idx)),
        "n_test": int(len(test_idx)),
        "pos_train": int(y[train_idx].sum()),
        "pos_test": int(y[test_idx].sum()),
        "train_index_sha256": sha256_array(train_idx),
        "test_index_sha256": sha256_array(test_idx),
        "test_rows_excluded_from_fit": True,
        # PR-10: recorded, not assumed.
        # PR-10: the rows dropped by the train-size cap, fingerprinted so the
        # selection step is visible rather than implied by the row counts.
        "n_dropped": int(dropped_idx.size) if dropped_idx is not None else 0,
        "dropped_index_sha256": (
            sha256_array(dropped_idx) if dropped_idx is not None else None
        ),
        "leakage_assertion": contamination,
    }
    return X[train_idx], X[test_idx], y[train_idx], y[test_idx], train_idx, test_idx, fp


# ---------------------------------------------------------------------------
# Metrics  (log loss primary, per PILOT_2_DESIGN.md §3)
# ---------------------------------------------------------------------------
# Defined in `src/metrics.py` since #361, so the rescore tool and the run share one
# implementation and the registry names code that exists once. Re-exported here because
# tests and ad-hoc callers reach them through the runner.
from metrics import compute_metrics, expected_calibration_error  # noqa: E402,F401


# ---------------------------------------------------------------------------
# Effective configuration + matched context  (PR-4, PR-7)
# ---------------------------------------------------------------------------
def row_epochs(arm, n_train, config):
    """The fine-tuning budget actually applied, in ROW-PASSES (P11).

    An epoch is one pass over the training split, so the same epoch count means different amounts of
    training at different scales: 30 epochs is 60,000 row-passes at 2,000 rows and 150,000 at 5,000.
    Recording rows x epochs is what makes a future run at another scale comparable rather than merely
    similarly labelled -- and it uses the ARM's own budget, so a ladder rung reports its own rung.

    None for arms that are not fine-tuning arms. The unit does not apply to a raw or baseline arm,
    and reporting 0 would wrongly suggest such an arm trains on nothing.
    """
    if arm not in FT_ARMS:
        return None
    return int(n_train) * int(arm_epochs(arm, config))


def effective_config(arm, config):
    """Return the kwargs an arm will actually use, and the provenance of each.

    Guards the defect that made R1's metadata misleading: the same config dict was
    written for every arm, including keys no arm used.
    """
    kwargs, passed = {}, []

    if arm == BASELINE_TABPFN_ARM:
        kwargs = {
            "ignore_pretraining_limits": True,
            "n_estimators": config["n_estimators"],
            "fit_mode": config["fit_mode"],
            "inference_precision": "float32",
        }
        passed = ["n_estimators", "fit_mode"]
    elif arm in FT_ARMS:
        kwargs = {
            # PR-7: the real budget -- and for a ladder arm, ITS OWN budget, never the global.
            # Recording the global here would make a 30-epoch rung's record claim it ran 3.
            "epochs": arm_epochs(arm, config),
            # P8: recorded, because a declared epoch count means nothing if stopping cut it short.
            # .get, defaulting to the pinned value: a caller passing a partial config must get the
            # PIN, never the library's default, which is the whole point of P8.
            "early_stopping": config.get("early_stopping", DEFAULT_CONFIG["early_stopping"]),
            "learning_rate": config["learning_rate"],
            "n_estimators_finetune": config["n_estimators"],
        }
        passed = ["epochs", "learning_rate", "n_estimators", "early_stopping"]

    defaulted = [k for k in kwargs if k not in passed]
    unused = [k for k in LEGACY_UNUSED_KEYS if k in config]
    return {
        "arm": arm,
        "kwargs": kwargs,
        "passed_params": passed,
        "library_defaulted_params": defaulted,
        "legacy_config_keys_ignored": unused,
        "source_config": dict(config),
    }


# ---------------------------------------------------------------------------
# Pool construction  (PR-5)
# ---------------------------------------------------------------------------
def build_pool(target, pool_names, fingerprints):
    """Build a LODO pool for `target`, asserting the target is absent (PR-5).

    A transfer result is only meaningful if the target was provably not in the pool
    that trained the model. Asserted by name AND by content hash, in code.
    """
    if target in pool_names:
        raise AssertionError(
            f"LODO VIOLATION: target '{target}' appears in its own pool {pool_names}"
        )
    tfp = fingerprints.get(target, {}).get("sha256")
    overlap = [
        n
        for n in pool_names
        if tfp is not None and fingerprints.get(n, {}).get("sha256") == tfp
    ]
    if overlap:
        raise AssertionError(
            f"LODO VIOLATION: pool member(s) {overlap} have the same content hash as "
            f"target '{target}'"
        )
    return {
        "policy": "leave_one_dataset_out",
        "target": target,
        "pool_datasets": list(pool_names),
        "out_of_pool_asserted": True,
        "target_sha256": tfp,
    }


# ---------------------------------------------------------------------------
# Arms
# ---------------------------------------------------------------------------
def run_arm_a_raw(X_train, X_test, y_train, y_test, config):
    from tabpfn import TabPFNClassifier

    _kwargs = dict(
        ignore_pretraining_limits=True,
        device="cuda" if torch.cuda.is_available() else "cpu",
        n_estimators=config["n_estimators"],
        random_state=DEFAULT_SEED,
        inference_precision=torch.float32,
        fit_mode=config["fit_mode"],
    )
    # A label is not a filename: `model_path` is passed only when an operator set one (#285).
    _pin = pinned_model_path()
    if _pin is not None:
        _kwargs["model_path"] = _pin
    clf = TabPFNClassifier(**_kwargs)
    clf.fit(X_train, y_train)
    probs = clf.predict_proba(X_test)[:, 1]
    return probs, clf


def run_arm_b_in_domain(X_train, X_test, y_train, y_test, config):
    """Arm B: TabPFN fine-tuned on this dataset's own training split.

    Uses the SHIPPED fine-tuner rather than driving the model by hand. The
    hand-rolled version this replaces called ``clf.fit_from_preprocessed`` in a
    loop and then ``clf.predict_proba``, which raises:

        Invalid forward pass: Bad combination of inference mode
        (use_inference_mode=True), input X, or executor type
        (InferenceEngineBatchedNoPreprocessing)

    The model was left in batched-executor mode, which cannot serve a standard
    predict. It failed on all four datasets in 2-5 s with 50.8 GB of VRAM free,
    so arm B's long-standing "does not fit" story was never memory -- it was this
    call sequence.

    The old code also carried two silent-failure traps, both removed by using the
    library's own trainer:

    * ``optimizer = Adam(clf.model_.parameters()) if hasattr(clf, "model_") else
      None`` -- ``model_`` is created by ``_initialize_model_variables()``, which
      was itself called inside a bare ``except Exception: pass``. A failure there
      left ``optimizer=None``, so the loop called the fit method but took NO
      gradient step, and the arm would have reported numbers for a model that was
      never fine-tuned.
    * the loss/backward/step block was wrapped in ``except Exception: pass``,
      hiding any error in the one part of the arm that actually learns.

    CONFIG MAPPING -- PR-7 replaced the old `max_finetune_steps -> epochs` alias
    with a real `epochs` parameter. The library default is 30; R1 ran 3.

    Still a faithful record of what is NOT applied:
        context_samples -> not a TabPFN parameter; ignored by both arms.
    """
    from tabpfn.finetuning.finetuned_classifier import FinetunedTabPFNClassifier

    # P8: pass the pin explicitly. If it is ever enabled (not for this pilot), patience is passed
    # too -- the package takes the pair together and no default is assumed here.
    _pin = pinned_model_path()
    _ft_kwargs = dict(
        # The fine-tuner has no model_path of its own; it forwards classifier kwargs, so the pin
        # travels the same route the raw arm uses (#285) -- and only when one was set.
        **({"extra_classifier_kwargs": {"model_path": _pin}} if _pin is not None else {}),
        device="cuda" if torch.cuda.is_available() else "cpu",
        epochs=config["epochs"],
        learning_rate=config["learning_rate"],
        n_estimators_finetune=config["n_estimators"],
        random_state=DEFAULT_SEED,
        early_stopping=config.get("early_stopping", DEFAULT_CONFIG["early_stopping"]),
    )
    if config.get("early_stopping", DEFAULT_CONFIG["early_stopping"]):
        _ft_kwargs["early_stopping_patience"] = config.get("early_stopping_patience", 2)
    clf = FinetunedTabPFNClassifier(**_ft_kwargs)
    clf.fit(X_train, y_train)
    probs = clf.predict_proba(X_test)[:, 1]
    return probs, clf


def run_arm_e_glm(X_train, X_test, y_train, y_test, config=None):
    from sklearn.preprocessing import StandardScaler

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)
    clf = LogisticRegression(max_iter=1000, random_state=DEFAULT_SEED)
    clf.fit(X_train_s, y_train)
    probs = clf.predict_proba(X_test_s)[:, 1]
    return probs, clf


def run_arm_f_catboost(X_train, X_test, y_train, y_test, config=None):
    try:
        from catboost import CatBoostClassifier

        clf = CatBoostClassifier(iterations=200, verbose=0, random_state=DEFAULT_SEED)
        clf.fit(X_train, y_train)
        probs = clf.predict_proba(X_test)[:, 1]
        return probs, clf
    except ImportError:
        clf = RandomForestClassifier(n_estimators=100, random_state=DEFAULT_SEED)
        clf.fit(X_train, y_train)
        probs = clf.predict_proba(X_test)[:, 1]
        return probs, clf


# The epoch ladder (PILOT_2 step 0, the 7p probe). Each arm carries its OWN budget so the ladder
# runs as a single pass; a global `--epochs` cannot express it. The override lives here and is
# read by `effective_config`, so the RECORDED budget is the EXECUTED one -- a ladder arm that ran
# 30 epochs while its record said the global 3 would be exactly the silent mismatch this file
# keeps having to defend against.
ARM_EPOCH_OVERRIDES = {"B_ft3": 3, "B_ft10": 10, "B_ft30": 30}
LADDER_ARMS = ("B_ft3", "B_ft10", "B_ft30")


# Set when the run named a declared experiment: its arms' budgets, from the registry,
# replace the module's ladder table. None means "no declaration" and the table stands,
# which is what keeps an invocation without an id behaving as it did before (#238).
ARM_BUDGETS: dict[str, int] | None = None


def arm_epochs(arm, config):
    """The epoch budget an arm will actually run."""
    if ARM_BUDGETS is not None and arm in ARM_BUDGETS:
        return ARM_BUDGETS[arm]
    return ARM_EPOCH_OVERRIDES.get(arm, config["epochs"])


def resolved_config(arm, config):
    """The config an arm executes: the base, with its own budget applied (ADR 0004).

    A record that copied `declared` into `resolved` could never show a drift, which is the
    one thing the pair exists to show.
    """
    return {**config, "epochs": arm_epochs(arm, config)}


def _arm_b_at_epochs(epochs):
    """Arm B pinned to one epoch budget, for the ladder."""
    def _run(X_train, X_test, y_train, y_test, config):
        # A COPY: the caller's config is shared across every arm in the run, so mutating it
        # would leak this arm's budget into the next one.
        cfg = dict(config)
        cfg["epochs"] = epochs
        return run_arm_b_in_domain(X_train, X_test, y_train, y_test, cfg)

    _run.__name__ = f"arm_b_ft{epochs}"
    _run.__doc__ = f"Arm B at {epochs} epochs (the ladder's {epochs}-epoch rung)."
    return _run


ARMS = {
    "A_raw": run_arm_a_raw,
    "B_in_domain": run_arm_b_in_domain,
    "B_ft3": _arm_b_at_epochs(3),
    "B_ft10": _arm_b_at_epochs(10),
    "B_ft30": _arm_b_at_epochs(30),
    "E_glm": run_arm_e_glm,
    "F_catboost": run_arm_f_catboost,
}

# The two lists must not be able to drift apart: a ladder arm named but not registered would be
# silently skipped, and a registered arm with no override would run the global budget while
# claiming to be a rung.
assert set(ARM_EPOCH_OVERRIDES) == set(LADDER_ARMS), "ladder arms and their budgets disagree"
assert all(a in ARMS for a in LADDER_ARMS), "a ladder arm is not registered"
assert all(a in FT_ARMS for a in LADDER_ARMS), "a ladder arm is not treated as a fine-tuning arm"


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------
def save_model_artifact(clf, run_dir, arm):
    """Save the fitted model with a hash, or record why it could not be saved (PR-3)."""
    out = {"model_path": None, "model_sha256": None, "model_saved": False, "model_save_note": None}
    if clf is None:
        out["model_save_note"] = "no estimator object returned"
        return out
    try:
        from tabpfn import save_fitted_tabpfn_model

        path = run_dir / f"{arm}.tabpfn_fit"
        save_fitted_tabpfn_model(clf, path)
        if path.exists():
            out.update(
                {
                    "model_path": path.name,
                    "model_sha256": _sha256_file(path),
                    "model_saved": True,
                }
            )
        else:
            out["model_save_note"] = "save call returned but no file appeared"
    except Exception as e:  # recorded, never silent
        out["model_save_note"] = f"{type(e).__name__}: {e}"
    return out


def record_slot(output_dir, dataset, arm, seed, fold):
    """Where an arm-run record lives. ONE definition, deliberately.

    The overwrite guard and the writer MUST agree on this path. The previous guard checked
    `if folds is not None` while the writer checks `if fold is None and seed == DEFAULT_SEED`,
    so for a multi-seed run without folds the guard inspected a flat slot the writer never
    uses -- a guard that reports clean while the write clobbers something, which is worse
    than no guard because it is trusted.
    """
    if fold is None and seed == DEFAULT_SEED:
        return Path(output_dir) / dataset / arm
    return Path(output_dir) / dataset / arm / f"seed{seed}_fold{fold}"


def save_results(
    dataset,
    arm,
    metrics,
    y_prob,
    y_test,
    run_time,
    config,
    output_dir,
    *,
    seed,
    fold,
    n_folds,
    split_fp,
    dataset_fp,
    arm_fp,
    context_rows,
    context_note,
    extra=None,
    model_info=None,
    estimator_class=None,
    overwrite=False,
):
    """Write one arm-run record. Layout is legacy-compatible for the single-split case.

    REFUSES to replace an existing record unless `overwrite` is set. The CLI's pre-flight
    check is a courtesy that lists every clash up front; THIS is the enforcement, because
    the pre-flight only covers the CLI. An in-process caller -- a notebook, a test, an
    import -- reaches this function directly, and a 200/100 toy run reached it and replaced
    a committed record without anything complaining.
    """
    run_dir = record_slot(output_dir, dataset, arm, seed, fold)
    existing = run_dir / "meta.json"
    if existing.exists() and not overwrite:
        raise FileExistsError(
            f"REFUSING TO OVERWRITE: {existing} already exists. A record at this slot was "
            f"produced by an earlier run -- an ad-hoc run must not replace it. Re-run with "
            f"--overwrite to replace it deliberately, or --outdir to write elsewhere."
        )
    run_dir.mkdir(parents=True, exist_ok=True)

    np.save(run_dir / "predictions.npy", y_prob)
    np.save(run_dir / "ground_truth.npy", y_test)

    run_id = f"{dataset}_{arm}_seed{seed}" + (f"_fold{fold}" if fold is not None else "")

    # Collected once so the legacy top-level keys and the provenance block cannot disagree:
    # they hold the same objects, not two readings of the environment.
    versions = _runtime_versions()
    weights = _weights_provenance()
    git = _git_info()

    meta = {
        "schema_version": ARM_RECORD_SCHEMA_VERSION,
        "run_id": run_id,
        "dataset": dataset,
        "arm": arm,
        "seed": seed,
        "fold": fold,
        "n_folds": n_folds,
        "train_rows": split_fp["n_train"],
        # P11: the budget that drove the model, in row-passes, so a run at another scale can be
        # compared with this one instead of merely sharing a label.
        "row_epochs": row_epochs(arm, split_fp["n_train"], config),
        "test_rows": split_fp["n_test"],
        "device": "cuda" if torch.cuda.is_available() else "cpu",
        "device_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu",
        "run_time_seconds": run_time,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "success",
        "versions": versions,
        "checkpoints": _checkpoints(),
        # PR-1 provenance: WHICH weights (hash, not just filename) and WHICH container
        # (image, machine) -- both are moving parts a re-run has to be able to pin.
        "weights": weights,
        "container": _container_provenance(),
        # The estimator that ACTUALLY ran. Arm F silently falls back to a RandomForest
        # when catboost is unavailable, so the label alone is not evidence.
        "estimator_class": estimator_class,
        # PR-4: effective inference context, per arm
        "inference_context": {"rows": context_rows, "mechanism": context_note},
        # #241: the record contract. One block, four sections, key names defined once in
        # `src/provenance.py`, so the pilot states its provenance in the vocabulary the
        # diagnostics and the frontier runner are meant to share.
        "provenance": provenance_block(
            dataset=dataset_fp,
            split=split_section(
                n_folds=split_fp.get("n_folds", n_folds),
                seed=split_fp.get("seed"),
                sha256=split_fp.get("train_index_sha256"),
                rule=split_fp.get("rule"),
            ),
            model=_model_provenance(weights, versions),
            code=_code_provenance(git, versions),
            experiment=(
                experiment_section(
                    id=DECLARED_EXPERIMENT["id"],
                    model_version=DECLARED_EXPERIMENT["model_version"],
                    # The arm's budget is its own when one is declared, so `resolved`
                    # states what executed rather than repeating the base (ADR 0004).
                    declared=DECLARED_EXPERIMENT["config"],
                    resolved=resolved_config(arm, config),
                )
                if DECLARED_EXPERIMENT else None
            ),
        ),
        # PR-6. Retained alongside the block, pointing at the same objects: a reader of the
        # old layout keeps working, and cannot see two fingerprints that disagree.
        "dataset_fingerprint": dataset_fp,
        "split_fingerprint": split_fp,
        "predictions_sha256": sha256_array(y_prob),
        # PR-1 / PR-7: what this arm actually used
        "effective_config": arm_fp,
        # legacy key retained so existing readers do not break
        "config": dict(config),
        **metrics,
    }
    if model_info:
        meta.update(model_info)
    if extra:
        meta.update(extra)

    with open(run_dir / "meta.json", "w") as f:
        json.dump(meta, f, indent=2, default=str)

    return meta


def write_run_manifest(manifest, output_dir):
    """Write the invocation-level manifest (PR-1)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    rid = manifest["run_id"]
    path = output_dir / f"manifest_{rid}.json"
    with open(path, "w") as f:
        json.dump(manifest, f, indent=2, default=str)
    print(f"\n[manifest] {path}")
    return path


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------
def run_single_dataset(
    ds_name,
    arms=None,
    *,
    config=None,
    seeds=None,
    overwrite=False,
    folds=None,
    train_size=TRAIN_SIZE,
    test_size=TEST_SIZE,
    save_models=False,
    fingerprints=None,
    run_ctx=None,
):
    """Run the selected arms for one dataset across seeds/folds.

    `arms` exists so the driver can run one arm per subprocess. A kernel
    OOM-kill takes down the whole interpreter, so arms sharing a process
    cannot be isolated with try/except -- the `except Exception` below never
    runs when the OOM killer fires.
    """
    config = config or dict(DEFAULT_CONFIG)
    seeds = seeds or [DEFAULT_SEED]
    arms = list(ARMS) if arms is None else arms

    if ds_name not in DATASETS:
        print(f"ERROR: Unknown dataset '{ds_name}'. Choose from: {list(DATASETS.keys())}")
        return []

    print(f"\n--- {ds_name} ({DATASETS[ds_name]['file']}) ---")
    max_rows = (train_size + test_size + 500) if (train_size and test_size) else None
    X, y, load_info = load_dataset(ds_name, DATASETS[ds_name]["target"], max_rows=max_rows)

    dataset_fp = (fingerprints or {}).get(ds_name) or dataset_fingerprint(ds_name)
    dataset_fp = dict(dataset_fp)
    dataset_fp["rows_used"] = int(len(y))
    dataset_fp["load_info"] = load_info
    dataset_fp["pos_rate_used"] = round(float(y.mean()), 6)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    results = []

    for seed in seeds:
        fold_list = [None] if not folds else list(range(folds))
        for fold in fold_list:
            X_tr, X_te, y_tr, y_te, tr_idx, te_idx, split_fp = make_split(
                X,
                y,
                seed=seed,
                train_size=train_size,
                test_size=test_size,
                fold=fold,
                n_folds=folds,
            )

            from sklearn.preprocessing import StandardScaler

            scaler = StandardScaler()
            X_tr_s = scaler.fit_transform(X_tr)
            X_te_s = scaler.transform(X_te)

            # PR-4: work out every arm's effective context BEFORE running, so a
            # mismatch is caught rather than reported.
            per_arm_ctx = {
                a: inference_context_rows(a, split_fp["n_train"]) for a in arms
            }
            assert_matched_context(per_arm_ctx)

            tag = f"seed{seed}" + (f"/fold{fold}" if fold is not None else "")
            print(f"  [{tag}] train={split_fp['n_train']} test={split_fp['n_test']}")

            for arm_name in arms:
                arm_fn = ARMS.get(arm_name)
                if arm_fn is None:
                    print(f"    {arm_name}... SKIPPED (unknown arm)")
                    continue
                arm_fp = effective_config(arm_name, config)
                ctx_rows, ctx_note = per_arm_ctx.get(arm_name, (None, None))
                print(f"    {arm_name}...", end=" ", flush=True)
                start = time.time()
                try:
                    probs, clf = arm_fn(X_tr_s, X_te_s, y_tr, y_te, config)
                    elapsed = time.time() - start
                    if probs is None:
                        print(f"FAILED ({elapsed:.1f}s)")
                        continue
                    metrics = compute_metrics(y_te, probs)

                    run_dir = (
                        OUTPUT_DIR / ds_name / arm_name
                        if (fold is None and seed == DEFAULT_SEED)
                        else OUTPUT_DIR / ds_name / arm_name / f"seed{seed}_fold{fold}"
                    )
                    run_dir.mkdir(parents=True, exist_ok=True)
                    model_info = (
                        save_model_artifact(clf, run_dir, arm_name)
                        if save_models
                        else {"model_saved": False, "model_save_note": "not requested (--save-models)"}
                    )

                    # What ran, not what was requested. Arm F falls back to a
                    # RandomForest when catboost is missing, and that substitution was
                    # previously invisible -- the row still said "F_catboost".
                    est_cls = f"{type(clf).__module__}.{type(clf).__name__}" if clf is not None else None
                    if arm_name == "F_catboost" and clf is not None and "CatBoost" not in type(clf).__name__:
                        print(
                            f"\n    !! SUBSTITUTION: arm {arm_name} ran {est_cls}, NOT CatBoost. "
                            f"The metrics below are a RandomForest's; do not report them as CatBoost."
                        )

                    meta = save_results(
                        ds_name,
                        arm_name,
                        metrics,
                        probs,
                        y_te,
                        elapsed,
                        config,
                        OUTPUT_DIR,
                        seed=seed,
                        fold=fold,
                        n_folds=folds,
                        split_fp=split_fp,
                        dataset_fp=dataset_fp,
                        arm_fp=arm_fp,
                        context_rows=ctx_rows,
                        context_note=ctx_note,
                        model_info=model_info,
                        estimator_class=est_cls,
                        overwrite=overwrite,
                    )
                    meta["_split_index_hash"] = split_fp["train_index_sha256"][:12]
                    results.append(meta)
                    print(
                        f"logloss={metrics['log_loss']:.4f} ROC={metrics['roc_auc']:.4f} "
                        f"ECE={metrics['ece']:.4f} ({elapsed:.1f}s)"
                    )
                except Exception as e:
                    elapsed = time.time() - start
                    print(f"ERROR: {type(e).__name__}: {e} ({elapsed:.1f}s)")
                    # Leave evidence. An arm that dies must not look like an arm that
                    # was never attempted -- that ambiguity is what cost time on R1.
                    fr = save_failure_record(
                        OUTPUT_DIR, ds_name, arm_name, seed, fold, config, e, elapsed
                    )
                    print(f"       recorded failure -> {fr}")

    return results


def save_failure_record(output_dir, dataset, arm, seed, fold, config, error, elapsed=None):
    """Record a FAILED arm as a record, not as an absence.

    When an arm raises, the success path simply never runs: no predictions.npy, no
    meta.json, nothing. Downstream that is indistinguishable from an arm that was never
    attempted -- and the R1 record's missing per-arm predictions were exactly that
    ambiguity, which took a separate investigation to resolve. This writes the failure
    into the same <dataset>/<arm>/[seed.._fold..] slot as a success, under a filename
    that cannot collide with it, so the gap is legible instead of silent.
    """
    run_dir = output_dir / dataset / arm
    if seed is not None and fold is not None:
        run_dir = run_dir / f"seed{seed}_fold{fold}"
    run_dir.mkdir(parents=True, exist_ok=True)
    rec = {
        "schema_version": PILOT_RUN_SCHEMA_VERSION,
        "status": "failed",
        "dataset": dataset,
        "arm": arm,
        "seed": seed,
        "fold": fold,
        "error": f"{type(error).__name__}: {error}",
        "error_type": type(error).__name__,
        "elapsed_seconds": round(elapsed, 3) if elapsed is not None else None,
        "failed_at": datetime.now(timezone.utc).isoformat(),
        "effective_config": dict(config),
        "container": _container_provenance(),
        "versions": _runtime_versions(),
    }
    path = run_dir / "meta.FAILED.json"
    path.write_text(json.dumps(rec, indent=2, default=str))
    return path


def report_incomplete(output_dir=None):
    """Surface runs that did not finish, and arms that failed.

    Two distinct states, both previously invisible:
      * a manifest still `status: running`  -> the process died mid-run (OOM, kill)
      * a `meta.FAILED.json` in an arm slot -> that arm raised an exception

    Neither is an error in itself. The point is that they are STATED rather than
    inferred from an absent file, which is the only way a reader can tell "this did not
    work" apart from "this was never tried".
    """
    out = Path(output_dir) if output_dir else OUTPUT_DIR
    incomplete, failed = [], []
    for mp in sorted(out.glob("manifest_*.json")):
        try:
            d = json.loads(mp.read_text())
        except Exception:
            incomplete.append((mp.name, "unparseable"))
            continue
        if d.get("status") != "success":
            incomplete.append((d.get("run_id", mp.stem), d.get("status")))
    for fp in sorted(out.rglob("meta.FAILED.json")):
        try:
            d = json.loads(fp.read_text())
            failed.append((d.get("dataset"), d.get("arm"), d.get("seed"), d.get("error")))
        except Exception:
            failed.append((str(fp), None, None, "unparseable"))

    print()
    if incomplete:
        print("INCOMPLETE RUNS (manifest not status=success) -- exclude from results:")
        for rid, st in incomplete:
            print(f"  {rid}: status={st}")
    if failed:
        print("FAILED ARMS (recorded, not silent):")
        for ds, arm, seed, err in failed:
            print(f"  {ds}/{arm} seed={seed}: {err}")
    if not incomplete and not failed:
        print("Completeness check: no incomplete runs, no failed arms.")
    return {"incomplete_runs": incomplete, "failed_arms": failed}


def aggregate_results(output_dir=None):
    """Aggregate all arm-run records into pilot_metrics.parquet.

    Globs recursively, so both the legacy `<dataset>/<arm>/meta.json` layout and
    the multi-seed `<dataset>/<arm>/seed*/fold*/meta.json` layout are collected.
    """
    output_dir = output_dir or OUTPUT_DIR
    print("\n" + "=" * 70)
    print("PILOT RESULTS SUMMARY")
    print("=" * 70)

    # State what is MISSING before summarising what is present.
    report_incomplete(output_dir)

    all_results = []
    for meta_path in sorted(output_dir.glob("**/meta.json")):
        try:
            with open(meta_path) as f:
                all_results.append(json.load(f))
        except Exception:
            continue

    if not all_results:
        print("No results found.")
        return

    df = pd.DataFrame(all_results)
    key = "log_loss" if "log_loss" in df.columns else "roc_auc"
    agg = "mean"
    pivot = df.pivot_table(index="dataset", columns="arm", values=key, aggfunc=agg)
    print(f"\n{key} (mean over seeds/folds):")
    print(pivot.to_string())

    if {"A_raw", "B_in_domain"} <= set(pivot.columns):
        pivot["delta_B_minus_A"] = pivot["B_in_domain"] - pivot["A_raw"]
        print(f"\nFine-tuning delta (B - A) on {key}:")
        print(pivot[["A_raw", "B_in_domain", "delta_B_minus_A"]].to_string())

    df.to_parquet(output_dir / "pilot_metrics.parquet", index=False)
    print(f"\nSaved: {output_dir / 'pilot_metrics.parquet'}")


class InvocationError(ValueError):
    """A command line that contradicts the experiment it names (#238)."""


def _parse_seeds(raw: str) -> list[int]:
    try:
        seeds = [int(part) for part in raw.split(",") if part.strip()]
    except ValueError:
        raise InvocationError(f"--seeds must be integers, got {raw!r}") from None
    if not seeds:
        raise InvocationError("--seeds must name at least one seed")
    duplicates = sorted({seed for seed in seeds if seeds.count(seed) > 1})
    if duplicates:
        raise InvocationError(f"--seeds lists seed(s) {duplicates} more than once")
    return seeds


def _config_dict(config) -> dict:
    """The experiment's base config as the dict the arm runners already take."""
    return {
        "epochs": config.epochs,
        "early_stopping": config.early_stopping,
        "n_estimators": config.n_estimators,
        "learning_rate": config.learning_rate,
        "fit_mode": config.fit_mode,
        "context_samples": config.context_samples,
    }


def _refuse(experiment_id: str, flag: str, declared, given) -> None:
    """A flag may repeat the declaration, but not contradict it -- naming both (#238)."""
    if given != declared:
        raise InvocationError(
            f"--experiment {experiment_id!r} declares {flag.replace('--', '').replace('-', '_')}"
            f" = {declared!r}, but {flag} = {given!r} was given; drop {flag}, or run without "
            f"--experiment"
        )


def resolve_invocation(args):
    """(dataset, arms, seeds, train_size, test_size, config) for this command line (#238).

    Without `--experiment` this is exactly the pre-#238 behaviour, from the module
    constants. With it, the registry owns those values and an explicit flag may repeat the
    declaration but not contradict it: two sources of truth is worse than a missing one.
    """
    seeds = None if args.seeds is None else _parse_seeds(args.seeds)
    arms = None
    if args.arms:
        arms = [arm.strip() for arm in args.arms.split(",") if arm.strip()]
        unknown = [arm for arm in arms if arm not in ARMS]
        if unknown:
            raise InvocationError(f"unknown arm(s) {unknown}; choose from {list(ARMS)}")

    if args.experiment is None:
        train_size, test_size = TRAIN_SIZE, TEST_SIZE
        if args.rung:
            preset = RUNG[args.rung]
            train_size, test_size = preset["train_size"], preset["test_size"]
        if args.train_size is not None:
            train_size = args.train_size
        if args.test_size is not None:
            test_size = args.test_size
        config = dict(DEFAULT_CONFIG)
        for key in ("epochs", "learning_rate", "n_estimators"):
            value = getattr(args, key)
            if value is not None:
                config[key] = value
        return (args.dataset, arms or list(ARMS), seeds or [DEFAULT_SEED], train_size,
                test_size, args.folds, config, None, None, None, None, None)

    registry = load_registry(REGISTRY_TOML)
    declared = registry.pilot_experiment(args.experiment)

    if args.dataset is not None:
        _refuse(declared.id, "--dataset", declared.dataset, args.dataset)
    if arms is not None:
        # A subset SELECTS within the declaration (the launcher runs one arm per process);
        # an arm the declaration does not name is a contradiction, not a selection.
        undeclared = [arm for arm in arms if arm not in declared.arms]
        if undeclared:
            raise InvocationError(
                f"--experiment {declared.id!r} does not declare arm(s) {undeclared}; "
                f"--arms selects within the declaration"
            )
    if seeds is not None:
        # A subset SELECTS within the declaration -- the launcher splits a probe across launches,
        # so each launch carries part of the declared range by design (#450). A seed the
        # declaration does not name is a contradiction, exactly as an undeclared arm is.
        undeclared = [seed for seed in seeds if seed not in declared.seeds]
        if undeclared:
            raise InvocationError(
                f"--experiment {declared.id!r} declares seeds {list(declared.seeds)}, but "
                f"--seeds named {undeclared} outside it; --seeds selects within the declaration"
            )
    if args.folds is not None:
        _refuse(declared.id, "--folds", declared.folds, args.folds)
    if args.train_size is not None:
        _refuse(declared.id, "--train-size", declared.train_size, args.train_size)
    if args.test_size is not None:
        _refuse(declared.id, "--test-size", declared.test_size, args.test_size)
    if args.rung:
        preset = RUNG[args.rung]
        _refuse(declared.id, "--rung",
                (declared.train_size, declared.test_size),
                (preset["train_size"], preset["test_size"]))
    for flag, key in (("--epochs", "epochs"), ("--learning-rate", "learning_rate"),
                      ("--n-estimators", "n_estimators")):
        given = getattr(args, key)
        if given is not None:
            _refuse(declared.id, flag, getattr(declared.config, key), given)

    budgets = {
        method.name: arm_epoch_budget(declared, method)
        for method in registry.pilot_methods_of(declared)
    }
    base_config = _config_dict(declared.config)
    return (declared.dataset, list(arms or declared.arms), list(seeds or declared.seeds),
            declared.train_size, declared.test_size, declared.folds,
            base_config, budgets, declared.id, base_config, declared.model_version,
            declared.preregistration)


def make_parser():
    parser = argparse.ArgumentParser(
        description=f"Fine-tuning pilot (arm record schema v{ARM_RECORD_SCHEMA_VERSION})"
    )
    parser.add_argument("--dataset", type=str, help="Run one dataset")
    parser.add_argument(
        "--experiment",
        type=str,
        default=None,
        help="Run the pilot experiment registered under this id in experiments.toml "
             "(#238): it owns the dataset, arms, seed, folds, row sizes and base config. "
             "A flag that repeats the declaration is accepted; one that contradicts it "
             "is refused.",
    )
    parser.add_argument(
        "--outdir",
        type=str,
        default=None,
        help="Where records are written (default: outputs/finetune/pilot). Use this for "
        "ad-hoc or dry runs so they cannot touch the committed experiment records.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Permit writing over existing records. Without it a run refuses to clobber.",
    )
    parser.add_argument(
        "--arms",
        type=str,
        help=f"Comma-separated arms to run (default: all). Choices: {','.join(ARMS)}",
    )
    parser.add_argument("--aggregate", action="store_true", help="Aggregate results")
    parser.add_argument(
        "--epochs",
        type=int,
        default=None,
        help="Fine-tuning passes (PR-7). Default: the experiment's, or 3 without one.",
    )
    parser.add_argument("--seeds", type=str, default=None,
                        help=f"e.g. 42,43,44 (default: the experiment's, or {DEFAULT_SEED})")
    parser.add_argument("--folds", type=int, default=None, help="Stratified k-fold count")
    parser.add_argument("--rung", type=str, choices=sorted(RUNG), help="Scale preset (P1a/P1b/P1c)")
    parser.add_argument("--train-size", type=int, default=None)
    parser.add_argument("--test-size", type=int, default=None)
    parser.add_argument("--learning-rate", type=float, default=None)
    parser.add_argument("--n-estimators", type=int, default=None)
    parser.add_argument(
        "--save-models", action="store_true", help="Persist fitted models with hashes (PR-3)"
    )
    parser.add_argument(
        "--assert-lodo-for",
        type=str,
        default=None,
        help="Dataset name; assert it is absent from the pool (PR-5)",
    )
    parser.add_argument(
        "--pool", type=str, default=None, help="Comma-separated pool datasets (PR-5)"
    )
    return parser


def main():
    parser = make_parser()
    args = parser.parse_args()

    global ARM_BUDGETS, DECLARED_EXPERIMENT
    try:
        (dataset, arms, seeds, train_size, test_size, folds, config, ARM_BUDGETS,
         experiment_id, declared_config, declared_version, preregistration) = resolve_invocation(args)
    except (InvocationError, RegistryError) as exc:
        parser.error(str(exc))
    DECLARED_EXPERIMENT = (
        {"id": experiment_id, "config": declared_config, "model_version": declared_version,
         "preregistration": preregistration}
        if experiment_id else None
    )
    rung_name = args.rung

    # ---------------- Reproducibility gates, before any work runs ----------------
    # 1. Route records elsewhere when asked, so an ad-hoc run cannot land in the tree
    #    that holds the committed experiment records. OUTPUT_DIR is read by the arm
    #    runner, the manifest writer and the aggregator, so it is set once, here.
    global OUTPUT_DIR
    if args.outdir:
        OUTPUT_DIR = Path(args.outdir).expanduser().resolve()

    # 2. Never silently clobber an existing record. An ad-hoc run written with the
    #    default path overwrote the committed R1 record for coil2000/E_glm and deleted
    #    the aggregate -- damage invisible until somebody opened the file. Refusing is
    #    the only failure mode that cannot lose data quietly.
    run_datasets = [dataset] if dataset else DATASETS
    run_arms = arms or list(ARMS)
    clashes = []
    for _ds in run_datasets:
        for _arm in run_arms:
            for _seed in seeds:
                # Same helper as the writer -- never a second copy of this rule.
                for _fold in (range(folds) if folds else [None]):
                    _slot = record_slot(OUTPUT_DIR, _ds, _arm, _seed, _fold)
                    if (_slot / "meta.json").exists():
                        _rel = _slot.relative_to(OUTPUT_DIR)
                        if _rel not in clashes:
                            clashes.append(_rel)
    if clashes and not args.overwrite:
        print(f"\nREFUSING TO OVERWRITE: {len(clashes)} existing record(s) would be replaced.")
        for _c in clashes[:10]:
            print(f"  {_c}/meta.json")
        if len(clashes) > 10:
            print(f"  ... and {len(clashes) - 10} more")
        print("  Re-run with --overwrite to replace them, or --outdir to write elsewhere.")
        raise SystemExit(2)

    # 3. A recorded SHA is only meaningful if no tracked file was modified. Untracked
    #    files are ignored (the box's own bootstrap writes data and artefacts into the
    #    clone, which would mark every real run dirty). On the box this is fatal
    #    (TFM_REQUIRE_CLEAN_TREE=1, set by the bootstrap): a real run must not record a
    #    SHA that does not describe its code. Locally it warns, because editing scripts
    #    is the normal state of a working tree.
    _git_now = _git_info()
    if _git_now.get("dirty"):
        print("\n!! WARNING: tracked files are modified, so commit_sha does NOT describe")
        print("!! the code about to run. The manifest records exactly which files differ.")
        for _f in (_git_now.get("modified_tracked_files") or [])[:5]:
            print(f"!!   {_f}")
        if os.environ.get("TFM_REQUIRE_CLEAN_TREE") == "1" and _git_now.get("modified_code_files"):
            print("\nFATAL: TFM_REQUIRE_CLEAN_TREE=1 and code under scripts/, src/ or tests/")
            print("is modified. A run whose provenance matters must have a clean tree.")
            for _f in (_git_now.get("modified_code_files") or [])[:5]:
                print(f"  {_f}")
            raise SystemExit(3)

    # 4. The weights this launch claims, before a single arm runs. Cheap, and the failure it
    #    catches is silent: `auto` resolves per package version, so a moved pin changes the model
    #    line while the record still says `auto`.
    _assert_expected_checkpoint()

    started = datetime.now(timezone.utc)
    run_id = started.strftime("%Y%m%dT%H%M%SZ")

    print("=" * 70)
    print("FINE-TUNING PILOT — arm record schema v%d" % ARM_RECORD_SCHEMA_VERSION)
    print("=" * 70)
    print(f"Run id:   {run_id}")
    print(f"Config:   {config}")
    print(f"Epochs:   {config['epochs']}  (library default 30; 3 = R1 parity)")
    print(f"Arms:     {arms or list(ARMS)}")
    print(f"Seeds:    {seeds}")
    print(f"Folds:    {args.folds}")
    print(f"Rung:     {rung_name or 'explicit/ad-hoc'}  train={train_size} test={test_size}")
    from tabpfn import TabPFNClassifier  # noqa: F401  (import cost measured once)

    print(f"Device:   {'cuda' if torch.cuda.is_available() else 'cpu'}")
    if torch.cuda.is_available():
        print(f"GPU:      {torch.cuda.get_device_name(0)}")
        print(f"VRAM:     {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")
    print()

    if not check_data():
        sys.exit(1)

    if args.aggregate:
        aggregate_results()
        return

    # Fingerprints for every dataset (PR-6), computed once and reused.
    fingerprints = {n: dataset_fingerprint(n) for n in DATASETS}

    pool_meta = None
    if args.pool:
        pool_names = [p.strip() for p in args.pool.split(",") if p.strip()]
        target = args.assert_lodo_for or (dataset or "")
        pool_meta = build_pool(target, pool_names, fingerprints)
        print(f"[LODO] target '{target}' asserted absent from pool {pool_names}")

    manifest = {
        "schema_version": PILOT_RUN_SCHEMA_VERSION,
        "run_id": run_id,
        "started_at": started.isoformat(),
        "status": "running",
        "git": _git_info(),
        "host": _host_info(),
        "env": _runtime_versions(),
        "checkpoints": _checkpoints(),
        # The line this launch ASSERTED it runs, checked before any arm started. null means nobody
        # asked, which must not read like a pass (D15, docs/experiments/pilot2-phase2/FINETUNING_BREADTH_SPEC.md).
        "expected_checkpoint": expected_checkpoint() or None,
        # Reproducibility inputs that were previously implicit or absent:
        "weights": _weights_provenance(),
        "container": _container_provenance(),
        "data_source": {
            "repo": DATA_REPO,
            "ref": DATA_REF,
            "ref_is_pinned_commit": DATA_REF != "main",
            "note": "ref 'main' is a MOVING branch; export TFM_DATA_REF=<sha> to pin",
        },
        "config": config,
        "epochs": config["epochs"],
        "legacy_config_keys_ignored": list(LEGACY_UNUSED_KEYS),
        "seeds": seeds,
        # The document a multi-seed declared design was fixed against (#450). null means no
        # declared multi-seed pre-registration: either the launch named no declared experiment
        # (an ad-hoc multi-seed run carries none), or it named a single-seed declaration, which
        # declares no seed count. A declared multi-seed experiment cannot parse without one (#826).
        "preregistration": (DECLARED_EXPERIMENT or {}).get("preregistration"),
        "folds": folds,
        "rung": rung_name,
        "train_size": train_size,
        "test_size": test_size,
        "arms": arms or list(ARMS),
        "datasets": [d for d in ([dataset] if dataset else DATASETS)],
        "dataset_fingerprints": fingerprints,
        "pool": pool_meta,
        "save_models": bool(args.save_models),
        # A dry run (mock vastai) must be distinguishable from a real one at the record
        # level, not only by whether someone remembers it was a mock.
        "dry_run": os.environ.get("TFM_DRY_RUN") == "1",
    }

    # Write the manifest BEFORE the first arm runs, with status "running". This is the
    # incomplete-run marker. R1's kill was an OOM, which takes the interpreter down
    # without running `finally`, so a manifest written only at the end never appeared at
    # all -- leaving an abandoned run indistinguishable from one that never started.
    # A manifest still saying "running", with no finished_at, is now a positive signal
    # that a run died. Every exit path rewrites it (success, failure, exception).
    manifest["pid"] = os.getpid()
    write_run_manifest(manifest, OUTPUT_DIR)

    try:
        if dataset:
            run_single_dataset(
                dataset,
                arms,
                config=config,
                seeds=seeds,
                overwrite=args.overwrite,
                folds=folds,
                train_size=train_size,
                test_size=test_size,
                save_models=args.save_models,
                fingerprints=fingerprints,
            )
        else:
            for ds_name in DATASETS:
                run_single_dataset(
                    ds_name,
                    arms,
                    config=config,
                    seeds=seeds,
                    overwrite=args.overwrite,
                    folds=folds,
                    train_size=train_size,
                    test_size=test_size,
                    save_models=args.save_models,
                    fingerprints=fingerprints,
                )
        manifest["status"] = "success"
    except Exception as e:
        manifest["status"] = "failed"
        manifest["error"] = f"{type(e).__name__}: {e}"
        raise
    finally:
        manifest["finished_at"] = datetime.now(timezone.utc).isoformat()
        write_run_manifest(manifest, OUTPUT_DIR)

    if not dataset:
        aggregate_results()


if __name__ == "__main__":
    main()
