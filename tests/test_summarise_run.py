"""The paid-run log summariser (#604).

The 2026-11-13 row-scaling launch needed `tail`/`grep` over a 464-line container log — mostly
`__ART__` base64 — to answer "is it stuck?". This tool answers it in one cheap read-only view
without ever printing a payload line.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "gpu_helpers" / "summarise_run.py"
FIXTURE = REPO_ROOT / "tests" / "fixtures" / "summarise_run" / "20261113T095502Z.log.txt"
STAMP = "20261113T095502Z"


def _run(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=30,
    )


def _install(tmp_path, text=None, record=True):
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    log = logs / f"{STAMP}.log"
    log.write_text(text if text is not None else FIXTURE.read_text())
    if record:
        (tmp_path / f"run_{STAMP}.json").write_text(
            json.dumps(
                {
                    "run_id": STAMP,
                    "wall_seconds": 3725,
                    "est_cost_usd": 1.25,
                    "bootstrap_rc": "0",
                    "outcome": "ran",
                    "outcome_reason": "completed",
                }
            )
        )
    return log


def test_one_pass_summarises_the_fixture_without_any_payload(tmp_path):
    log = _install(tmp_path)

    result = _run(str(log), "--last", "8")

    assert result.returncode == 0, result.stderr
    out = result.stdout
    assert "=== paid run 20261113T095502Z ===" in out
    assert "phase: done (outcome=ran)" in out
    assert "severity_french: sealed 3/3" in out
    assert "elapsed: 1h 02m 05s" in out
    assert "outcome: ran (rc=0) - completed" in out
    assert "cost: $1.2500 (est_cost_usd)" in out
    assert "WARNING: no caffeinate assertion found" in out
    assert "artifact" not in out.lower() or "ARTIFACT PASS 1/2" in out
    # Never a payload line, and progress-bar noise is not in the tail.
    assert "__ART__" not in out
    assert "QUFBQUFB" not in out
    assert "it/s" not in out
    assert "loss=0.3712" not in out


def test_a_truncated_log_summarises_without_crashing(tmp_path):
    full = FIXTURE.read_text()
    # Cut inside chunk 2: chunk 1 sealed, chunk 2 started but never ended, no result.
    cut = full.index("__ART__Q0NDQ0ND") + len("__ART__Q0NDQ0ND")
    log = _install(tmp_path, text=full[:cut], record=False)

    result = _run(str(log))

    assert result.returncode == 0, result.stderr
    out = result.stdout
    assert "phase: emit" in out
    assert "severity_french: sealed 1/3" in out
    assert "outcome: not yet reported" in out
    assert "cost: unknown (no run record yet)" in out
    assert "__ART__" not in out
    assert "Q0NDQ0ND" not in out


def test_a_run_id_or_directory_resolves_under_outdir(tmp_path):
    _install(tmp_path)

    by_id = _run(STAMP, "--outdir", str(tmp_path))
    assert by_id.returncode == 0, by_id.stderr
    assert "=== paid run 20261113T095502Z ===" in by_id.stdout

    by_dir = _run(str(tmp_path))
    assert by_dir.returncode == 0, by_dir.stderr
    assert "=== paid run 20261113T095502Z ===" in by_dir.stdout


def test_a_record_path_resolves_to_its_log(tmp_path):
    _install(tmp_path)

    result = _run(str(tmp_path / f"run_{STAMP}.json"))

    assert result.returncode == 0, result.stderr
    assert "=== paid run 20261113T095502Z ===" in result.stdout


def test_a_pre_425_record_without_outcome_says_so(tmp_path):
    text = "__ARTIFACTS_INFO__ bytes=0 sha256=- lines=0 files=0\n__ARTIFACTS_END__\nBOOTSTRAP FINISHED\n"
    log = _install(tmp_path, text=text, record=False)
    (tmp_path / f"run_{STAMP}.json").write_text(
        json.dumps({"run_id": STAMP, "bootstrap_rc": "0", "est_cost_usd": 0.33})
    )

    result = _run(str(log))

    assert result.returncode == 0, result.stderr
    assert "outcome: not recorded" in result.stdout
    assert "not yet reported (rc=" not in result.stdout
    assert "whole: sealed 1/1" in result.stdout
    assert "cost: $0.3300 (est_cost_usd)" in result.stdout


def test_a_log_without_a_terminal_result_is_finished_not_in_progress(tmp_path):
    text = "__ARTIFACTS_INFO__ bytes=0 sha256=- lines=0 files=0\n__ARTIFACTS_END__\nBOOTSTRAP FINISHED\n"
    log = _install(tmp_path, text=text, record=False)

    result = _run(str(log))

    assert result.returncode == 0, result.stderr
    assert "finished (no terminal result marker)" in result.stdout
    assert "outcome: not yet reported" in result.stdout


def test_no_matching_log_is_a_usage_error(tmp_path):
    result = _run("does-not-exist", "--outdir", str(tmp_path))

    assert result.returncode == 2
    assert "no log for run id" in result.stderr


def test_help_documents_usage():
    result = _run("--help")

    assert result.returncode == 0, result.stderr
    assert "Summarise a paid run's log" in result.stdout
    assert "--follow" in result.stdout
