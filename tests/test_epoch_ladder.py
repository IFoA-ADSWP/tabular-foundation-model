"""The epoch ladder's public analysis path (#761): the frozen rule, the shape clause, and #672.

Two seams, both public:

* `analyse` / `build_summary` — records in, verdict and shape out. The synthetic panels below fix
  the metric levels so the expected verdict is derivable by hand; they assert the verdict and the
  shape field, never a private helper or a recomputation of the interval.
* the `--historical` and `--spec` CLI paths — the same function behind a machine-readable JSON
  summary. The historical case reads only committed captures: no network, no paid run.

The one place the note and the arithmetic disagree is recorded where it is asserted: the Spanish
`10−3` upper bound computes to +1.779 % (rounds to +1.78), while the result note's table prints
+1.79 (the #672 comment prints +1.78). The test asserts the arithmetic, not the typo.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "analyses" / "epoch_ladder.py"

ARMS = ("A_raw", "B_ft3", "B_ft10", "B_ft30")
SEEDS = tuple(range(1001, 1021))


@pytest.fixture(scope="module")
def ladder(load_script):
    return load_script("epoch_ladder", SCRIPT)


def _panel(module, levels: dict[str, float], *, better: str = "lower", jitter: float = 0.002):
    """Twenty paired seeds, two folds, a zero-mean wiggle per arm so the differences vary.

    The wiggle's mean is exactly zero per arm, so a level difference is the contrast's point
    estimate. The two folds carry opposite offsets, so a seed's fold mean is its level + wiggle
    and the fold axis does not move any contrast.
    """
    phase = {"A_raw": 1.0, "B_ft3": 1.3, "B_ft10": 0.7, "B_ft30": 1.1}
    pattern = [1.0, -1.0] * 10
    records = []
    for index, seed in enumerate(SEEDS):
        for arm in ARMS:
            value = levels[arm] + jitter * pattern[index] * phase[arm]
            for fold, offset in ((0, 0.01), (1, -0.01)):
                records.append(
                    {
                        "arm": arm,
                        "seed": seed,
                        "fold": fold,
                        "metric": "rmse" if better == "lower" else "roc_auc",
                        "value": value + offset,
                    }
                )
    return module.TargetInput(
        name="synthetic",
        dataset="synthetic",
        metric="rmse" if better == "lower" else "roc_auc",
        better=better,
        unit=None,
        records=tuple(records),
        run_ids=("synthetic",),
    )


def _result(module, levels, **kwargs):
    return module.analyse(_panel(module, levels, **kwargs))


def test_monotone_rising_ladder_is_confirmed_and_monotone(ladder):
    """Every rung helps and 10 beats 3: the bar holds and the shape clause passes."""
    result = _result(ladder, {"A_raw": 1.00, "B_ft3": 0.99, "B_ft10": 0.985, "B_ft30": 0.98})

    assert result["verdict"] == "CONFIRMED"
    assert result["shape"] == "monotone"
    assert result["shape_ok"] is True
    assert result["contrasts"]["B_ft30-A_raw"]["improvement"] > 0


def test_plateau_is_unresolved_and_flat(ladder):
    """No rung differs from raw: the interval covers zero and the shape is flat, not a pass."""
    result = _result(ladder, {"A_raw": 1.0, "B_ft3": 1.0, "B_ft10": 1.0, "B_ft30": 1.0})

    assert result["verdict"] == "UNRESOLVED"
    assert result["shape"] == "flat"
    assert result["shape_ok"] is True


def test_inverted_ladder_is_refuted_and_non_monotone(ladder):
    """More epochs is worse, so the falsifier fires and 10 is worse than 3."""
    result = _result(ladder, {"A_raw": 1.00, "B_ft3": 1.02, "B_ft10": 1.04, "B_ft30": 1.06})

    assert result["verdict"] == "REFUTED"
    assert result["shape"] == "non-monotone"
    assert result["shape_ok"] is False


def test_bar_pass_with_a_broken_shape_is_confirmed_but_non_monotone(ladder):
    """30 beats raw and 10, but 10 is worse than 3: the #711 defect, reported separately."""
    result = _result(ladder, {"A_raw": 1.00, "B_ft3": 1.00, "B_ft10": 1.02, "B_ft30": 0.95})

    assert result["verdict"] == "CONFIRMED"
    assert result["shape"] == "non-monotone"
    assert result["shape_ok"] is False


def test_a_harmful_30_minus_10_hits_the_falsifier(ladder):
    """30 beats raw but loses to 10 beyond the band: the dose part of the bar fails."""
    result = _result(ladder, {"A_raw": 1.00, "B_ft3": 1.00, "B_ft10": 0.90, "B_ft30": 0.95})

    assert result["verdict"] == "REFUTED"
    assert result["shape"] == "monotone"
    assert result["contrasts"]["B_ft30-B_ft10"]["improvement_ci"][1] < 0


def test_higher_is_better_mirrors_the_direction(ladder):
    """AUC rises with epochs: the same rule, with the improvement sign mirrored."""
    result = _result(
        ladder,
        {"A_raw": 0.630, "B_ft3": 0.632, "B_ft10": 0.634, "B_ft30": 0.636},
        better="higher",
        jitter=0.001,
    )

    assert result["verdict"] == "CONFIRMED"
    assert result["shape"] == "monotone"
    assert result["better"] == "higher"
    effect = result["contrasts"]["B_ft30-A_raw"]
    assert effect["relative_percent"] is None  # AUC is reported absolute, never a percentage


def test_the_summary_names_its_arm_seed_fold_and_metric(ladder):
    """Every input record survives into the JSON with the identity a citation needs."""
    result = _result(ladder, {"A_raw": 1.00, "B_ft3": 0.99, "B_ft10": 0.985, "B_ft30": 0.98})

    assert len(result["records"]) == len(SEEDS) * len(ARMS) * 2
    first = result["records"][0]
    assert first["metric"] == "rmse"
    assert {"arm", "seed", "fold", "metric", "value"} <= set(first)
    assert result["seeds"] == list(SEEDS)
    assert result["folds"] == [0, 1]


def test_missing_arms_and_duplicate_slots_are_refused(ladder):
    """A ladder that cannot pair every arm on a seed is refused, not averaged around."""
    panel = _panel(ladder, {"A_raw": 1.0, "B_ft3": 0.99, "B_ft10": 0.985, "B_ft30": 0.98})
    incomplete = ladder.TargetInput(
        name="synthetic",
        dataset="synthetic",
        metric="rmse",
        better="lower",
        records=tuple(r for r in panel.records if r["arm"] != "B_ft10"),
        run_ids=("synthetic",),
    )
    with pytest.raises(ladder.LadderRefused, match="B_ft10"):
        ladder.analyse(incomplete)

    duplicated = ladder.TargetInput(
        name="synthetic",
        dataset="synthetic",
        metric="rmse",
        better="lower",
        records=panel.records + (panel.records[0],),
        run_ids=("synthetic",),
    )
    with pytest.raises(ladder.LadderRefused, match="duplicate"):
        ladder.analyse(duplicated)


# --- the acceptance bar: the committed #672 captures -------------------------------------------

HISTORICAL = ("severity_french", "severity_spanish", "eudirectlapse")


@pytest.fixture(scope="module")
def historical(ladder):
    return ladder.build_summary(ladder.historical_targets(REPO))["targets"]


def _percent(contrast: dict) -> tuple[float, float, float]:
    low, high = contrast["relative_percent_ci"]
    return contrast["relative_percent"], low, high


@pytest.mark.parametrize(
    ("target", "verdict"),
    [("severity_french", "REFUTED"), ("severity_spanish", "CONFIRMED"), ("eudirectlapse", "UNRESOLVED")],
)
def test_the_three_committed_verdicts_reproduce(historical, target, verdict):
    assert historical[target]["verdict"] == verdict


def test_the_spanish_ladder_is_confirmed_with_a_broken_shape(historical):
    """The note's defect: the bar holds at 30 and 10 is worse than 3 beyond the band."""
    spanish = historical["severity_spanish"]

    assert spanish["shape"] == "non-monotone"
    assert spanish["shape_ok"] is False
    # French's 10−3 interval covers zero, so its shape is flat, not broken.
    assert historical["severity_french"]["shape"] == "flat"
    assert historical["eudirectlapse"]["shape"] == "flat"


def test_the_french_severity_arm_means_and_contrasts_reproduce(historical):
    french = historical["severity_french"]

    assert french["metric"] == "rmse"
    assert french["better"] == "lower"
    assert french["arm_means"]["A_raw"] == pytest.approx(1.11991, abs=5e-5)
    assert french["arm_means"]["B_ft3"] == pytest.approx(1.21031, abs=5e-5)
    assert french["arm_means"]["B_ft10"] == pytest.approx(1.19613, abs=5e-5)
    assert french["arm_means"]["B_ft30"] == pytest.approx(1.13521, abs=5e-5)
    assert french["n_seeds"] == 20 and french["df"] == 19

    effect = _percent(french["contrasts"]["B_ft30-A_raw"])
    assert tuple(round(value, 2) for value in effect) == (1.37, 0.61, 2.12)
    assert round(_percent(french["contrasts"]["B_ft3-A_raw"])[0], 2) == 8.07
    assert tuple(round(value, 2) for value in _percent(french["contrasts"]["B_ft10-B_ft3"])) == (
        -1.17,
        -4.09,
        1.75,
    )
    assert tuple(round(value, 2) for value in _percent(french["contrasts"]["B_ft30-B_ft10"])) == (
        -5.09,
        -8.03,
        -2.15,
    )


def test_the_spanish_severity_arm_means_and_contrasts_reproduce(historical):
    spanish = historical["severity_spanish"]

    assert spanish["metric"] == "weighted_rmse"
    assert spanish["unit"] == "claiming_policy"
    assert spanish["arm_means"]["A_raw"] == pytest.approx(0.65053, abs=5e-5)
    assert spanish["arm_means"]["B_ft3"] == pytest.approx(0.65122, abs=5e-5)
    assert spanish["arm_means"]["B_ft10"] == pytest.approx(0.65929, abs=5e-5)
    assert spanish["arm_means"]["B_ft30"] == pytest.approx(0.64214, abs=5e-5)

    assert tuple(round(value, 2) for value in _percent(spanish["contrasts"]["B_ft30-A_raw"])) == (
        -1.29,
        -2.08,
        -0.50,
    )
    assert round(_percent(spanish["contrasts"]["B_ft3-A_raw"])[0], 2) == 0.11
    assert tuple(round(value, 2) for value in _percent(spanish["contrasts"]["B_ft30-B_ft10"])) == (
        -2.60,
        -3.47,
        -1.73,
    )
    # 10 − 3 is non-monotone: 10 is worse. The note's table prints 1.79 for the upper bound;
    # the arithmetic is 1.779 %, and the #672 comment prints 1.78.
    assert tuple(round(value, 2) for value in _percent(spanish["contrasts"]["B_ft10-B_ft3"])) == (
        1.24,
        0.70,
        1.78,
    )
    assert tuple(round(value, 2) for value in _percent(spanish["contrasts"]["B_ft30-B_ft3"])) == (
        -1.39,
        -2.42,
        -0.37,
    )


def test_the_eudirectlapse_contrast_reproduces(historical):
    lapse = historical["eudirectlapse"]

    assert lapse["metric"] == "roc_auc"
    assert lapse["better"] == "higher"
    assert lapse["folds"] == [None]  # one split per seed, not folds
    assert lapse["arm_means"]["A_raw"] == pytest.approx(0.6308, abs=5e-5)
    assert lapse["arm_means"]["B_ft30"] == pytest.approx(0.6329, abs=5e-5)

    effect = lapse["contrasts"]["B_ft30-A_raw"]
    assert effect["absolute"] == pytest.approx(0.00205, abs=5e-5)
    assert effect["ci"][0] == pytest.approx(-0.0047, abs=5e-5)
    # The note prints +0.0089; the arithmetic is +0.008847, which is +0.0088 at four decimal
    # places — the note double-rounds through +0.00885. Assert the arithmetic, not the typo.
    assert round(effect["ci"][1], 5) == 0.00885
    assert round(effect["t"], 2) == 0.63
    assert effect["relative_percent"] is None


def test_the_historical_cli_emits_machine_readable_json(ladder, capsys):
    assert ladder.main(["--historical", "--root", str(REPO)]) == 0
    summary = json.loads(capsys.readouterr().out)

    assert set(summary["targets"]) == set(HISTORICAL)
    assert summary["tool_version"] == "epoch-ladder/1"
    record = summary["targets"]["severity_spanish"]["records"][0]
    assert record["metric"] == "weighted_rmse"
    assert {"arm", "seed", "fold", "value"} <= set(record)


def test_the_spec_cli_analyses_another_target(ladder, tmp_path, capsys):
    """The frequency ladder can hand this a spec; no code change and no second implementation."""
    run = tmp_path / "run"
    values = {
        1: {"A_raw": 1.000, "B_ft3": 0.991, "B_ft10": 0.984, "B_ft30": 0.979},
        2: {"A_raw": 0.998, "B_ft3": 0.989, "B_ft10": 0.986, "B_ft30": 0.981},
        3: {"A_raw": 1.002, "B_ft3": 0.990, "B_ft10": 0.985, "B_ft30": 0.980},
    }
    for seed, per_arm in values.items():
        for arm, value in per_arm.items():
            slot = run / "frequency_synthetic" / arm / f"seed{seed}_fold0"
            slot.mkdir(parents=True)
            (slot / "meta.json").write_text(
                json.dumps(
                    {
                        "arm": arm,
                        "seed": seed,
                        "fold": 0,
                        "status": "success",
                        "verdict_metric": "poisson_deviance",
                        "verdict_metric_value": value,
                    }
                )
            )
    spec = tmp_path / "spec.json"
    spec.write_text(
        json.dumps(
            {
                "targets": [
                    {
                        "name": "frequency_synthetic",
                        "dataset": "freMTPL2freq",
                        "metric": "poisson_deviance",
                        "better": "lower",
                        "unit": "policy",
                        "runs": [{"path": str(run), "target_dir": "frequency_synthetic"}],
                    }
                ]
            }
        )
    )

    assert ladder.main(["--spec", str(spec)]) == 0
    summary = json.loads(capsys.readouterr().out)
    target = summary["targets"]["frequency_synthetic"]

    assert target["metric"] == "poisson_deviance"
    assert target["unit"] == "policy"
    assert target["verdict"] == "CONFIRMED"
    assert target["n_seeds"] == 3
    assert target["arm_means"]["A_raw"] == pytest.approx(1.000, abs=1e-9)
