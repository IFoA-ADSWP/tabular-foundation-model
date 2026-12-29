"""analyze_regression_retest.py compares any two model versions, not only v3 against v3.5.

The script hardcoded `v3_default` / `v3.5_default` and looked its dataset up in the runner's
`REG_DATASETS`, which #235 replaced with `experiments.toml`, so it failed before reading a store.
The v4 re-test needs it to compare `v3.5_default` with a v4 label without touching the committed
v3-vs-v3.5 CSVs. Synthetic stores keep every test offline; one test re-derives a committed CSV
from its committed stores, which is the promise that the default pair still means what it did.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_HERE = Path(__file__).resolve().parents[1] / "scripts/eval/insurance_benchmark_v1"
_METHODS = ("lgbm", "poissonglm", "tabpfn")


@pytest.fixture(scope="module")
def mod(load_script):
    return load_script("analyze_regression_retest_under_test", _HERE / "analyze_regression_retest.py")


@pytest.fixture
def sandbox(mod, tmp_path, monkeypatch):
    """Stores read from, and CSVs written to, a temporary directory instead of the repository."""
    monkeypatch.setattr(mod.fb, "PREDICTIONS_DIR", tmp_path)
    monkeypatch.setattr(mod, "HERE", tmp_path)
    return tmp_path


def write_store(directory: Path, ds: str, version: str, *, seed: int = 42, tabpfn_shift: float = 0.0,
                y_shift: float = 0.0) -> None:
    """Five folds of a count target; baselines identical across versions, only TabPFN moves."""
    rng = np.random.default_rng(0)
    arrays = {}
    for k in range(5):
        y = rng.poisson(0.3, size=40).astype(np.float32) + y_shift
        arrays[f"test_idx__fold{k}"] = np.arange(k * 40, (k + 1) * 40)
        arrays[f"y_true__fold{k}"] = y
        for i, m in enumerate(_METHODS):
            arrays[f"{m}__fold{k}"] = np.full(40, 0.25 + 0.05 * i, dtype=np.float32)
        arrays[f"tabpfn__fold{k}"] = arrays[f"tabpfn__fold{k}"] + np.float32(tabpfn_shift)
    np.savez(directory / f"{ds}__seed{seed}__{version}.npz", **arrays)


def test_the_default_pair_keeps_the_committed_name(mod, sandbox):
    assert mod.output_path("x", "v3_default", "v3.5_default", 42).name == "version_retest_x.csv"


def test_any_other_pair_or_seed_gets_its_own_name(mod, sandbox):
    assert (mod.output_path("x", "v3.5_default", "v4_default", 42).name
            == "version_retest_x__v3.5_default_vs_v4_default.csv")
    assert (mod.output_path("x", "v3_default", "v3.5_default", 7).name
            == "version_retest_x__v3_default_vs_v3.5_default_seed7.csv")


def test_a_new_pair_is_analysed_under_its_own_labels(mod, sandbox):
    write_store(sandbox, "spanish_motor_freq", "v3.5_default")
    write_store(sandbox, "spanish_motor_freq", "v4_default", tabpfn_shift=-0.05)

    out = mod.main(["spanish_motor_freq", "--versions", "v3.5_default", "v4_default"])

    assert out.name == "version_retest_spanish_motor_freq__v3.5_default_vs_v4_default.csv"
    assert not (sandbox / "version_retest_spanish_motor_freq.csv").exists()
    rows = pd.read_csv(out)
    assert set(rows["a"]) == {"v4", "v3.5"}
    head = rows[(rows["a"] == "v4") & (rows["b"] == "v3.5") & (rows["metric"] == "poisson_deviance")]
    assert len(head) == 1 and head["n_folds"].item() == 5


def test_the_seed_picks_the_stores(mod, sandbox):
    write_store(sandbox, "spanish_motor_freq", "v3.5_default", seed=7)
    write_store(sandbox, "spanish_motor_freq", "v4_default", seed=7)

    out = mod.main(["spanish_motor_freq", "--versions", "v3.5_default", "v4_default", "--seed", "7"])

    assert out.name.endswith("_seed7.csv")
    assert set(pd.read_csv(out)["seed"]) == {7}


def test_runs_on_different_rows_are_refused(mod, sandbox):
    write_store(sandbox, "spanish_motor_freq", "v3.5_default")
    write_store(sandbox, "spanish_motor_freq", "v4_default", y_shift=1.0)

    with pytest.raises(AssertionError, match="y_true__fold0 differs"):
        mod.main(["spanish_motor_freq", "--versions", "v3.5_default", "v4_default"])


def test_the_same_version_twice_is_refused(mod, sandbox):
    with pytest.raises(SystemExit):
        mod.main(["spanish_motor_freq", "--versions", "v4_default", "v4_default"])


def test_a_classification_dataset_is_refused_by_name(mod, sandbox):
    with pytest.raises(SystemExit, match="not a registered regression dataset"):
        mod.main(["coil2000"])


def test_the_default_pair_reproduces_the_committed_csv(mod, tmp_path, monkeypatch):
    """§24's ausautoBI8999 analysis, re-derived from its committed stores, byte for byte."""
    committed = (_HERE / "version_retest_ausautoBI8999.csv").read_bytes()
    monkeypatch.setattr(mod, "HERE", tmp_path)

    out = mod.main(["ausautoBI8999"])

    assert out.read_bytes() == committed
