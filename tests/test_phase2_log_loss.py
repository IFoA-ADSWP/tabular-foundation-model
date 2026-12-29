"""#769: the Phase 2 primary estimand, from the committed metrics only."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts/analyses/phase2_log_loss.py"


def _cells(load_script):
    module = load_script("phase2_log_loss", SCRIPT)
    return {row.name: row for row in module.rows()}


def test_the_anchor_reports_the_primary_gain(load_script):
    row = _cells(load_script)["uslapseagent"]
    assert row.n_seeds == 28
    assert row.delta == pytest.approx(-0.005815, abs=1e-6)
    assert row.ci_low == pytest.approx(-0.007123, abs=1e-6)
    assert row.ci_high == pytest.approx(-0.004507, abs=1e-6)
    assert row.seeds_worse == 0
    assert row.reading.startswith("better")


def test_eudirectlapse_is_indistinguishable_from_zero(load_script):
    row = _cells(load_script)["eudirectlapse"]
    assert row.n_seeds == 238
    assert row.delta == pytest.approx(-0.000002, abs=1e-6)
    assert row.ci_low < 0 < row.ci_high
    assert row.seeds_worse == 113
    assert row.reading.startswith("indistinguishable")


def test_spanish_is_not_carried_not_a_null(load_script):
    row = _cells(load_script)["spanish_motor_lapse"]
    assert row.n_seeds == 0
    assert row.reading.startswith("not carried")


def test_the_cli_emits_the_same_three_cells():
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--json"],
        capture_output=True,
        text=True,
        cwd=REPO,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert {cell["name"] for cell in payload["cells"]} == {
        "uslapseagent",
        "eudirectlapse",
        "spanish_motor_lapse",
    }
