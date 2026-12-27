"""A failed bootstrap reaches the launcher as non-zero, with its reason in the record (#425).

Measured 2026-11-04: a box whose bootstrap refused at the weight fetch (`PREFLIGHT FAILED`)
still printed the same `BOOTSTRAP FINISHED` marker as a clean run, and the launcher's success
condition was that string -- so `=== done (rc=0) ===` reached the driver and a whole batch's
compute was silently discarded. The only signal left was `verified=0`, which a legitimately
empty batch also produces.

The box now emits a terminal `BOOTSTRAP RESULT outcome=... rc=... reason=...` line before
`BOOTSTRAP FINISHED`; the launcher sets its exit status from it, fails closed on a missing or
unrecognised result, and writes `outcome` / `outcome_reason` into the run record.
"""

from __future__ import annotations

import json

from tests.test_benchmark_probe_path import _run_bootstrap
from tests.test_pilot2_seed_passthrough import _launch


def _record(tmp_path):
    records = sorted((tmp_path / "returned").glob("run_*.json"))
    assert len(records) == 1, records
    return json.loads(records[0].read_text())


def test_a_clean_launch_records_ran_and_exits_zero(tmp_path):
    _, result = _launch(tmp_path, "--arms", "A_raw")
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    assert "bootstrap outcome: ran (rc=0)" in combined, combined
    record = _record(tmp_path)
    assert record["outcome"] == "ran"
    assert record["outcome_reason"] == "completed"
    assert record["bootstrap_rc"] == "0"

    header = (tmp_path / "returned" / "run_ledger.csv").read_text().splitlines()[0].split(",")
    assert "outcome" in header and "outcome_reason" in header


def test_a_refused_bootstrap_fails_the_launch_and_records_the_reason(tmp_path):
    reason = "preflight failed: weights/licence unavailable (rc=1)"
    _, result = _launch(
        tmp_path,
        "--arms", "A_raw",
        extra_env={
            "MOCK_BOOTSTRAP_OUTCOME": "refused",
            "MOCK_BOOTSTRAP_RC": "3",
            "MOCK_BOOTSTRAP_REASON": reason,
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode != 0, combined
    assert "REFUSING: bootstrap reported outcome=refused rc=3" in combined, combined
    assert reason in combined, combined
    record = _record(tmp_path)
    assert record["outcome"] == "refused"
    assert record["outcome_reason"] == reason
    assert record["bootstrap_rc"] != "0"


def test_a_failed_bootstrap_fails_the_launch(tmp_path):
    reason = "benchmark regressor-fit exited rc=1"
    _, result = _launch(
        tmp_path,
        "--arms", "A_raw",
        extra_env={
            "MOCK_BOOTSTRAP_OUTCOME": "failed",
            "MOCK_BOOTSTRAP_RC": "1",
            "MOCK_BOOTSTRAP_REASON": reason,
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode != 0, combined
    assert "REFUSING: bootstrap reported outcome=failed rc=1" in combined, combined
    record = _record(tmp_path)
    assert record["outcome"] == "failed"
    assert record["outcome_reason"] == reason


def test_a_missing_result_marker_fails_closed(tmp_path):
    _, result = _launch(
        tmp_path,
        "--arms", "A_raw",
        extra_env={"MOCK_NO_RESULT": "1"},
    )
    combined = result.stdout + result.stderr

    assert result.returncode != 0, combined
    assert "no terminal result marker" in combined, combined
    record = _record(tmp_path)
    assert record["outcome"] == "failed"
    assert "no terminal result marker" in record["outcome_reason"]


def test_an_unrecognised_result_marker_fails_closed(tmp_path):
    _, result = _launch(
        tmp_path,
        "--arms", "A_raw",
        extra_env={
            "MOCK_BOOTSTRAP_OUTCOME": "halted",
            "MOCK_BOOTSTRAP_RC": "0",
            "MOCK_BOOTSTRAP_REASON": "not a known outcome",
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode != 0, combined
    assert "unrecognised bootstrap result marker" in combined, combined
    record = _record(tmp_path)
    assert record["outcome"] == "failed"
    assert "unrecognised terminal result marker" in record["outcome_reason"]


def test_a_ran_result_with_a_nonzero_rc_fails_closed(tmp_path):
    _, result = _launch(
        tmp_path,
        "--arms", "A_raw",
        extra_env={
            "MOCK_BOOTSTRAP_OUTCOME": "ran",
            "MOCK_BOOTSTRAP_RC": "1",
            "MOCK_BOOTSTRAP_REASON": "completed",
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode != 0, combined
    assert "REFUSING: bootstrap reported outcome=ran rc=1" in combined, combined
    record = _record(tmp_path)
    assert record["outcome"] == "failed"
    assert "claimed ran but rc=1" in record["outcome_reason"]


def test_the_bootstrap_reports_a_preflight_refusal_and_its_reason(tmp_path):
    """The real bootstrap, on a stubbed box whose preflight fails, names the refusal."""
    result, _, _ = _run_bootstrap(tmp_path, TFM_TEST_FAIL_PREFLIGHT="1")
    combined = result.stdout + result.stderr

    assert result.returncode == 3, combined
    assert "########## PREFLIGHT FAILED (rc=1) ##########" in combined, combined
    assert (
        "########## BOOTSTRAP RESULT outcome=refused rc=3 "
        "reason=preflight failed: weights/licence unavailable (rc=1) ##########"
        in result.stdout
    ), combined
    assert "BOOTSTRAP FINISHED" in result.stdout, combined


def test_the_bootstrap_reports_ran_on_a_clean_exit(tmp_path):
    result, _, _ = _run_bootstrap(tmp_path, BENCHMARK="regressor-fit")
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    assert (
        "########## BOOTSTRAP RESULT outcome=ran rc=0 reason=completed ##########"
        in result.stdout
    ), combined
