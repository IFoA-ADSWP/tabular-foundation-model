"""The re-test pre-flight quotes the runner's real folds and sends no data (§15.3 step 1).

The client is stubbed and the data loader replaced, so nothing here reaches the API or needs
`data/raw/`. What is pinned: the quote is asked in the bare version form `estimate_cost` takes, on
the fold shapes the runner will actually use, with arrays that carry no feature values; and a
label or dataset the run could not use is refused before the first call.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

_HERE = Path(__file__).resolve().parents[1] / "scripts/eval/insurance_benchmark_v1"
_LISTED = ["v4_default", "v3.5_default", "v3_default", "auto"]


@pytest.fixture(scope="module")
def mod(load_script):
    return load_script("preflight_version_retest_under_test", _HERE / "preflight_version_retest.py")


@pytest.fixture
def synthetic_data(mod, monkeypatch):
    """103 rows and 7 columns for every dataset: odd sizes, so uneven folds show up."""
    monkeypatch.setattr(mod.fb, "load_Xy",
                        lambda ds, regression=False: (np.ones((103, 7)), np.ones(103)))


class FakeClient:
    def __init__(self):
        self.calls = []

    def estimate_cost(self, X_train, X_test, *, model_version, operation):
        self.calls.append((X_train, X_test, model_version, operation))
        return SimpleNamespace(estimated_cost=10_000, pricing_version="quota_v3",
                               inputs={"model_version": model_version})

    def usage(self):
        return "used 1 of 2"


def record(mod, client, datasets=("spanish_motor_freq",), labels=("v3.5_default", "v4_default")):
    return mod.build_record(list(datasets), list(labels), 42, estimate_cost=client.estimate_cost,
                            get_api_usage=client.usage, available_models=_LISTED)


def test_quotes_use_the_bare_version_and_the_runners_folds(mod, synthetic_data):
    client = FakeClient()

    rec = record(mod, client)

    expected = [(len(tr), len(te)) for tr, te in mod.fb.make_folds("kfold", 5, 42).split(np.ones((103, 7)))]
    assert [q["model_version"] for q in rec["quotes"]] == ["v3.5", "v4"]
    assert all(q["fold_shapes"] == [list(s) for s in expected] for q in rec["quotes"])
    assert {c[2] for c in client.calls} == {"v3.5", "v4"} and {c[3] for c in client.calls} == {"predict"}
    assert len(client.calls) == 2 * 5


def test_no_feature_value_is_sent(mod, synthetic_data):
    client = FakeClient()

    record(mod, client)

    assert all(not X_tr.any() and not X_te.any() for X_tr, X_te, _, _ in client.calls)
    assert all(X_tr.shape[1] == 7 for X_tr, _, _, _ in client.calls)


def test_totals_add_up(mod, synthetic_data):
    rec = record(mod, FakeClient(), datasets=("spanish_motor_freq", "bemtl97_amount"))

    assert [q["total"] for q in rec["quotes"]] == [50_000] * 4
    assert rec["total_quoted"] == 200_000
    assert rec["api_usage_before"] == "used 1 of 2"


def test_a_label_the_client_does_not_list_is_refused_before_any_call(mod, synthetic_data):
    client = FakeClient()

    with pytest.raises(SystemExit, match="does not list"):
        record(mod, client, labels=("v3.5_default", "v4_typo"))
    assert client.calls == []


def test_an_unregistered_or_classification_dataset_is_refused_before_any_call(mod, synthetic_data):
    client = FakeClient()

    with pytest.raises(SystemExit, match="not a registered regression dataset"):
        record(mod, client, datasets=("spanish_motor_freq", "coil2000"))
    assert client.calls == []
