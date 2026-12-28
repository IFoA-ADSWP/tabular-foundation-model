"""`scripts/diagnostics/s2_attribution.py`: blocks, signed comparison, verdict and run artifact.

The TFM arm is injected in most tests -- the point under test is the pre-registered arithmetic,
not whether this machine has TabPFN. The one end-to-end artifact test also injects a tiny
predictor, so the run is fast and deterministic and still exercises the real writer.

Run:  python -m pytest tests/test_s2_attribution.py -v
"""

from __future__ import annotations

import csv
import importlib.util
import json
import random
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "diagnostics" / "s2_attribution.py"


@pytest.fixture(scope="module")
def s2():
    spec = importlib.util.spec_from_file_location("s2_attribution", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["s2_attribution"] = module
    spec.loader.exec_module(module)
    return module


def _synthetic_rows(n=80):
    rng = random.Random(7)
    rows = []
    for i in range(n):
        p = rng.gauss(0, 1)
        rows.append({
            "prem_final": 100 + 10 * p + rng.gauss(0, 0.1),
            "prem_last": 90 + 9 * p + rng.gauss(0, 0.1),
            "prem_market": 80 + 8 * p + rng.gauss(0, 0.1),
            "prem_pure": 70 + 7 * p + rng.gauss(0, 0.1),
            "vehicl_age": rng.randint(0, 30),
            "vehicl_agepurchase": 0.0,
            "kind": rng.choice(["a", "b", "c"]),
            "lapse": int(rng.random() < 0.2),
        })
        rows[-1]["vehicl_agepurchase"] = rows[-1]["vehicl_age"] + rng.gauss(0, 2)
    return rows


def test_chance_overlap_is_the_documented_baseline(s2):
    assert s2.chance_overlap(18, 10) == pytest.approx(0.384615, abs=1e-6)
    assert s2.chance_overlap(10, 10) == 1.0
    assert s2.chance_overlap(9, 10) == 1.0


def test_hypergeometric_overlap_p_falls_as_overlap_rises(s2):
    low = s2.hypergeometric_overlap_p(18, 10, 3)
    high = s2.hypergeometric_overlap_p(18, 10, 9)
    assert low > high
    assert high < 0.01


def test_subsample_is_exactly_capped_and_stratified(s2):
    y = [1] * 200 + [0] * 800
    indices = s2.stratified_subsample(y, 200, seed=42)
    assert len(indices) == 200
    assert sum(y[i] for i in indices) == 40
    assert indices == s2.stratified_subsample(y, 200, seed=42)


def test_folds_cover_each_working_row_once(s2):
    y = [1] * 100 + [0] * 300
    indices = s2.stratified_subsample(y, 200, seed=42)
    folds = s2.stratified_folds(indices, y, 5, seed=42)
    tests = [index for _, test in folds for index in test]
    assert sorted(tests) == sorted(indices)
    assert len(tests) == len(set(tests))
    for train, test in folds:
        assert set(train).isdisjoint(test)
        assert set(train) | set(test) == set(indices)


def test_premium_block_is_explicit_and_vehicle_role_is_discovered(s2):
    rows = _synthetic_rows()
    features = list(rows[0])
    features.remove("lapse")
    numeric = [f for f in features if f != "kind"]
    prereg = s2.preregister_blocks(features, numeric, rows)
    blocks = {block["block"]: block["features"] for block in prereg["blocks"]}
    assert blocks["premium"] == list(s2.PREMIUM_COLUMNS)
    assert blocks["vehicle"] == ["vehicl_age", "vehicl_agepurchase"]
    assert prereg["premium_definition"]["prem_final_prem_pure_r"] is not None


def test_real_blocks_use_the_dataset_role_groups(s2):
    data = s2.load_dataset()
    prereg = s2.preregister_blocks(
        data["feature_names"], data["numeric_features"], data["raw_rows"]
    )
    blocks = {block["block"]: block["features"] for block in prereg["blocks"]}
    assert set(blocks) == {"premium", "policyholder", "policy", "vehicle"}
    assert blocks["premium"] == list(s2.PREMIUM_COLUMNS)
    assert "polholder_diffdriver" in blocks["policyholder"]
    assert "prem_freqperyear" in blocks["policy"]
    assert "vehicl_region" in blocks["vehicle"]


def test_load_dataset_builds_one_hot_design_and_records_reference_levels(s2):
    data = s2.load_dataset()
    assert data["one_hot_width"] == 63
    assert len(data["feature_names"]) == 18
    assert len(data["design_columns"]) == 54
    assert len(data["encoded"][0]) == 54
    assert len(data["reference_levels"]) == 9
    prem_final_index = data["feature_design_indices"]["prem_final"][0]
    assert data["design_columns"][prem_final_index] == "prem_final"
    assert len(data["feature_design_indices"]["polholder_gender"]) == 1
    assert len(data["feature_design_indices"]["vehicl_region"]) == 13


def test_premium_real_correlation_and_vif_are_the_named_values(s2):
    data = s2.load_dataset()
    prereg = s2.preregister_blocks(
        data["feature_names"], data["numeric_features"], data["raw_rows"]
    )
    assert prereg["premium_definition"]["prem_final_prem_pure_r"] == pytest.approx(
        0.990542, abs=1e-6
    )
    assert prereg["max_vif"] == pytest.approx(92.8, abs=0.1)
    assert prereg["max_vif_feature"] == "prem_final"


def test_exact_within_block_p_value_for_four_features(s2):
    perfect = s2.within_block_permutation_p(1.0, 4)
    assert perfect["method"] == "exact"
    assert perfect["p_value"] == pytest.approx(1 / 24, abs=1e-6)
    assert perfect["p_value"] < s2.WITHIN_BLOCK_ALPHA
    two = s2.within_block_permutation_p(1.0, 2)
    assert two["p_value"] == pytest.approx(0.5)
    assert two["p_value"] >= s2.WITHIN_BLOCK_ALPHA


def _comparison_inputs(s2, glm_premium_order):
    features = ["p1", "p2", "p3", "p4", "v1", "v2", "s1", "s2"]
    blocks = [
        {"block": "premium", "features": ["p1", "p2", "p3", "p4"], "rule": "explicit"},
        {"block": "vehicle_age", "features": ["v1", "v2"], "rule": "component"},
        {"block": "s1", "features": ["s1"], "rule": "singleton"},
        {"block": "s2", "features": ["s2"], "rule": "singleton"},
    ]
    tfm_importance = [4.0, 3.0, 2.0, 1.0, 2.0, 1.0, 0.5, 0.25]
    tfm_direction = [1, 1, 1, 1, 1, 1, 1, 1]
    premium_glm = [glm_premium_order[f] for f in ["p1", "p2", "p3", "p4"]]
    glm_std = premium_glm + [2.0, 1.0, 0.5, 0.25]
    return blocks, features, tfm_importance, tfm_direction, glm_std, list(glm_std)


def test_collinearity_branch_when_block_bar_holds_and_within_ranks_are_chance(s2):
    # Within premium the TFM and GLM orders are exactly reversed, so the exact p is 1.0.
    args = _comparison_inputs(s2, {"p1": 1.0, "p2": 2.0, "p3": 3.0, "p4": 4.0})
    result = s2.compare_attributions(*args)
    assert result["block_spearman"] == pytest.approx(1.0)
    assert result["verdict"]["verdict"] == "collinearity_artefact"
    assert "collinearity artefact" in result["verdict"]["reading"]
    within = {row["block"]: row for row in result["within_block_rank_agreement"]}
    assert within["premium"]["p_value"] == pytest.approx(1.0)
    assert within["premium"]["better_than_chance"] is False


def test_genuine_disagreement_branch_when_block_spearman_is_low(s2):
    blocks = [
        {"block": "a", "features": ["a"], "rule": "singleton"},
        {"block": "b", "features": ["b"], "rule": "singleton"},
        {"block": "c", "features": ["c"], "rule": "singleton"},
        {"block": "d", "features": ["d"], "rule": "singleton"},
    ]
    # TFM block reliance runs one way and GLM coefficient magnitude the other.
    result = s2.compare_attributions(
        blocks, ["a", "b", "c", "d"], [4.0, 3.0, 2.0, 1.0], [1, 1, 1, 1],
        [1.0, 2.0, 3.0, 4.0], [1.0, 2.0, 3.0, 4.0],
    )
    assert result["block_spearman"] < 0.8
    assert result["verdict"]["verdict"] == "genuine_rank_disagreement"


def test_absent_tfm_marks_no_block_top_and_keeps_preregistered_order(s2):
    blocks = [
        {"block": "b", "features": ["b"], "rule": "singleton"},
        {"block": "a", "features": ["a"], "rule": "singleton"},
        {"block": "c", "features": ["c"], "rule": "singleton"},
        {"block": "d", "features": ["d"], "rule": "singleton"},
    ]
    coefficients = {"a": 1.0, "b": 2.0, "c": 3.0, "d": 4.0}
    rows = s2.evaluate_blocks(blocks, None, coefficients, None, coefficients)
    assert [row["block"] for row in rows] == ["b", "a", "c", "d"]
    assert all(row["tfm_block_rank"] is None for row in rows)
    assert all(row["is_top_block"] is False for row in rows)


def test_opposite_sign_on_a_top_block_is_reportable(s2):
    args = list(_comparison_inputs(s2, {"p1": 1.0, "p2": 2.0, "p3": 3.0, "p4": 4.0}))
    # Flip every GLM premium coefficient: the premium block sign is now opposite the TFM block.
    args[4] = [-1.0, -2.0, -3.0, -4.0, 2.0, 1.0, 0.5, 0.25]
    args[5] = list(args[4])
    result = s2.compare_attributions(*args)
    assert "premium" in result["verdict"]["opposite_sign_top_blocks"]
    assert result["verdict"]["opposite_sign_reportable"] is True
    assert result["verdict"]["actuarial_review_required"] is True
    assert "OPPOSITE SIGN" in result["verdict"]["reading"]
    assert "actuarial review" in result["verdict"]["reading"]


def _write_synthetic_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _fake_tfm(X_train, y_train, model_path, seed):
    def predict(rows):
        return [0.2 + 0.6 * (1 if row[0] > 0 else 0) for row in rows]
    return predict


def _synthetic_classification_csv(tmp_path, n=2050):
    rng = random.Random(11)
    rows = []
    for _ in range(n):
        signal = rng.gauss(0, 1)
        rows.append({
            "signal": signal,
            "noise": rng.gauss(0, 1),
            "kind": rng.choice(["a", "b", "c"]),
            "lapse": int(signal + rng.gauss(0, 1) > 0),
        })
    data_path = tmp_path / "synthetic.csv"
    _write_synthetic_csv(data_path, rows)
    return data_path


def test_run_writes_every_table_with_the_cap_and_refuses_overwrite(s2, tmp_path):
    data_path = _synthetic_classification_csv(tmp_path)

    root = tmp_path / "results"
    argv = ["--run-id", "R1", "--data", str(data_path), "--root", str(root)]
    assert s2.main(argv, tfm_builder=_fake_tfm) == 0
    run_dir = root / "R1"
    assert {path.name for path in run_dir.iterdir()} == {
        "artifact.json", "manifest.json", "README.md",
        "feature_table.csv", "block_table.csv", "fold_table.csv",
    }
    artifact = json.loads((run_dir / "artifact.json").read_text())
    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert artifact["row_cap"] == 2000
    assert artifact["measurements"]["subsample"]["rows_sampled"] == 2000
    assert artifact["measurements"]["no_token_spend"] is True
    assert manifest["row_cap"] == 2000
    assert manifest["command"]
    assert manifest["environment_pins"]["python"]
    assert Path(manifest["artifact_path"]).name == "artifact.json"
    assert artifact["measurements"]["glm"]["all_folds_converged"] is True

    for table in ("feature_table.csv", "block_table.csv", "fold_table.csv"):
        with open(run_dir / table, newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            assert "row_cap" in reader.fieldnames
            assert {row["row_cap"] for row in reader} == {"2000"}

    with pytest.raises(SystemExit, match="refusing to overwrite"):
        s2.main(argv, tfm_builder=_fake_tfm)


def test_run_without_tfm_records_untested_and_no_top_blocks(s2, tmp_path):
    data_path = _synthetic_classification_csv(tmp_path)
    root = tmp_path / "results"

    def unavailable(*_args, **_kwargs):
        raise s2.TfmUnavailable("tabpfn is not installed in this test environment")

    argv = ["--run-id", "U1", "--data", str(data_path), "--root", str(root)]
    assert s2.main(argv, tfm_builder=unavailable) == 0
    artifact = json.loads((root / "U1" / "artifact.json").read_text())
    measurements = artifact["measurements"]
    assert measurements["verdict"]["verdict"] == "UNTESTED"
    assert measurements["tfm"]["status"] == "untested"
    assert measurements["comparison"]["block_spearman"] is None
    assert all(row["tfm_importance"] is None for row in measurements["features_table"]["rows"])
    assert all(row["tfm_block_rank"] is None for row in measurements["blocks_table"]["rows"])
    assert all(row["is_top_block"] is False for row in measurements["blocks_table"]["rows"])


def test_block_magnitude_uses_absolute_importance_and_signed_direction(s2):
    blocks = [
        {"block": "premium", "features": ["p1", "p2"], "rule": "explicit"},
        {"block": "other", "features": ["o1"], "rule": "singleton"},
    ]
    tfm_importance = {"p1": -0.4, "p2": 0.1, "o1": 0.05}
    tfm_direction = {"p1": 1, "p2": -1, "o1": 1}
    glm_abs = {"p1": 0.2, "p2": 0.3, "o1": 0.05}
    glm_signed = {"p1": 0.2, "p2": 0.3, "o1": 0.05}
    rows = s2.evaluate_blocks(blocks, tfm_importance, glm_abs, tfm_direction, glm_signed)
    premium = next(row for row in rows if row["block"] == "premium")
    assert premium["tfm_importance_total"] == pytest.approx(0.5)
    assert premium["tfm_signed_total"] == pytest.approx(0.3)
    assert premium["tfm_sign"] == 1
    assert premium["tfm_block_rank"] == 1


def test_unresolved_when_block_bar_holds_but_no_multi_feature_block_can_be_tested(s2):
    blocks = [
        {"block": name, "features": [name], "rule": "singleton"}
        for name in ("a", "b", "c", "d")
    ]
    result = s2.compare_attributions(
        blocks, ["a", "b", "c", "d"], [4.0, 3.0, 2.0, 1.0], [1, 1, 1, 1],
        [4.0, 3.0, 2.0, 1.0], [4.0, 3.0, 2.0, 1.0],
    )
    assert result["block_spearman"] == pytest.approx(1.0)
    assert result["verdict"]["verdict"] == "UNRESOLVED"
    assert "collinearity artefact" not in result["verdict"]["verdict"]


def test_glm_top_k_uses_absolute_magnitude_and_matches_feature_rank_order(s2):
    blocks = [
        {"block": "a", "features": ["a1", "a2"], "rule": "role"},
        {"block": "b", "features": ["b1"], "rule": "singleton"},
    ]
    features = ["a1", "a2", "b1"]
    tfm_importance = {"a1": 1.0, "a2": 0.0, "b1": 2.0}
    tfm_direction = {"a1": 1, "a2": 1, "b1": 1}
    # Per-feature signed sums and absolute magnitudes diverge for multi-column features.
    glm_signed = {"a1": 0.6, "a2": -0.5, "b1": 0.55}
    glm_abs = {"a1": 1.1, "a2": 1.0, "b1": 0.55}
    result = s2.compare_attributions(
        blocks,
        features,
        tfm_importance,
        tfm_direction,
        glm_signed,
        glm_signed,
        tfm_signed={f: tfm_direction[f] * tfm_importance[f] for f in features},
        glm_abs_standardized=glm_abs,
    )
    assert result["top_ten_overlap"]["glm_top_k"] == ["a1", "a2", "b1"]
    assert result["blocks"][0]["tfm_block_rank"] == 1


def test_dirty_status_ignores_only_the_run_directory(s2):
    assert s2.status_is_dirty("?? results/RUN1/\n", ["results/RUN1"]) is False
    assert s2.status_is_dirty("?? notes.txt\n?? results/RUN1/\n", ["results/RUN1"]) is True
    assert s2.status_is_dirty(" M scripts/diagnostics/s2_attribution.py\n", ["results/RUN1"]) is True


def test_untested_provenance_does_not_claim_model_construction_fields(s2):
    provenance = s2.tfm_provenance(None, model_constructed=False)
    assert provenance["n_estimators"] is None
    assert provenance["fit_mode"] is None
