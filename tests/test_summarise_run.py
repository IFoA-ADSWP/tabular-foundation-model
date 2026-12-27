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
FIXTURE = (
    REPO_ROOT / "tests" / "fixtures" / "summarise_run" / "20261113T095502Z.log.txt"
)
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
    assert "cost: unknown (run record is written at launch exit)" in out
    assert "(live)" in out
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


def _base(p):
    return f"__ART__{p}"


def test_glued_end_markers_are_recognised(tmp_path):
    """Real logs glue markers to the last payload line (#566); both must be parsed."""
    payload = "QUFB" * 16 + "=="
    text = "\n".join(
        [
            "__ARTIFACTS_INFO__ bytes=10 sha256=abc lines=4 files=1 chunks=2",
            "__ART_CHUNK__ seq=1/2 payload=p1 lines=2",
            _base(payload),
            _base(payload),
            "__ART_CHUNK_END__",
            "__ART_CHUNK__ seq=2/2 payload=p1 lines=2",
            _base(payload),
            _base(payload) + "__ART_CHUNK_END__",
            "__ARTIFACTS_END__",
            "BOOTSTRAP FINISHED",
        ]
    )
    log = _install(tmp_path, text=text, record=False)

    result = _run(str(log))

    assert result.returncode == 0, result.stderr
    assert "p1: sealed 2/2" in result.stdout
    assert payload not in result.stdout


def test_a_chunk_seals_on_its_declared_line_count_even_without_an_end_marker(tmp_path):
    """A window that loses the end marker still has a complete chunk by `lines=k`."""
    payload = "QUFB" * 16 + "=="
    text = "\n".join(
        [
            "__ARTIFACTS_INFO__ bytes=10 sha256=abc lines=2 files=1 chunks=1",
            "__ART_CHUNK__ seq=1/1 payload=p1 lines=2",
            _base(payload),
            _base(payload),
            # truncated here: no CHUNK_END, no ARTIFACTS_END, no result
        ]
    )
    log = _install(tmp_path, text=text, record=False)

    result = _run(str(log))

    assert result.returncode == 0, result.stderr
    assert "p1: sealed 1/1" in result.stdout


def test_repeated_chunks_across_passes_count_once_per_sequence(tmp_path):
    payload = "QUFB" * 16 + "=="
    text = "\n".join(
        [
            "__ARTIFACTS_INFO__ bytes=10 sha256=abc lines=2 files=1 chunks=2",
            "__ART_CHUNK__ seq=1/2 payload=p1 lines=1",
            _base(payload),
            "__ART_CHUNK_END__",
            "__ART_CHUNK__ seq=1/2 payload=p1 lines=1",
            _base(payload),
            "__ART_CHUNK_END__",
            "__ART_CHUNK__ seq=2/2 payload=p1 lines=1",
            _base(payload),
            "__ART_CHUNK_END__",
            "__ARTIFACTS_END__",
        ]
    )
    log = _install(tmp_path, text=text, record=False)

    result = _run(str(log))

    assert result.returncode == 0, result.stderr
    assert "p1: sealed 2/2" in result.stdout


def test_multi_payload_counts_are_per_payload(tmp_path):
    payload = "QUFB" * 16 + "=="
    text = "\n".join(
        [
            "__ARTIFACTS_INFO__ bytes=10 sha256=abc lines=2 files=1 payload=first chunks=2",
            "__ART_CHUNK__ seq=1/2 payload=first lines=1",
            _base(payload),
            "__ART_CHUNK_END__",
            "__ARTIFACTS_END__",
            "__ARTIFACTS_INFO__ bytes=10 sha256=abc lines=2 files=1 payload=second chunks=1",
            "__ART_CHUNK__ seq=1/1 payload=second lines=1",
            _base(payload) + "__ART_CHUNK_END__",
            "__ARTIFACTS_END__",
        ]
    )
    log = _install(tmp_path, text=text, record=False)

    result = _run(str(log))

    assert result.returncode == 0, result.stderr
    assert "first: sealed 1/2" in result.stdout
    assert "second: sealed 1/1" in result.stdout


def test_payload_on_a_prefixed_line_or_a_warning_is_never_printed(tmp_path):
    long_b64 = "QUFB" * 20 + "=="
    text = "\n".join(
        [
            "WARNING: no caffeinate assertion found __ART__" + long_b64,
            "some output: " + long_b64,
            "########## BOOTSTRAP RESULT outcome=ran rc=0 reason=completed ##########",
            "__ART__" + long_b64,
        ]
    )
    log = _install(tmp_path, text=text, record=False)

    result = _run(str(log), "--last", "20")

    assert result.returncode == 0, result.stderr
    assert long_b64 not in result.stdout
    assert "some output:" not in result.stdout
    assert "payload omitted" in result.stdout
    assert result.stdout.count("payload omitted") <= 3


def test_malformed_or_non_object_json_does_not_crash(tmp_path):
    log = _install(tmp_path, record=False)
    (tmp_path / f"run_{STAMP}.json").write_text("{not json")
    bad = _run(str(log))
    assert bad.returncode == 0, bad.stderr
    assert "record unreadable" in bad.stdout

    (tmp_path / f"run_{STAMP}.json").write_text("[]")
    not_object = _run(str(log))
    assert not_object.returncode == 0, not_object.stderr
    assert "not a JSON object" in not_object.stdout


def test_string_timestamps_in_the_record_are_parsed(tmp_path):
    log = _install(tmp_path, record=False)
    (tmp_path / f"run_{STAMP}.json").write_text(
        json.dumps(
            {
                "run_id": STAMP,
                "t_create": "1700000000",
                "t_end": "1700003725",
                "est_cost_usd": "1.25",
            }
        )
    )

    result = _run(str(log))

    assert result.returncode == 0, result.stderr
    assert "elapsed: 1h 02m 05s" in result.stdout
    assert "cost: $1.2500 (est_cost_usd)" in result.stdout


def test_live_elapsed_from_the_log_stamp_and_ceiling_option(tmp_path):
    log = _install(tmp_path, record=False)

    result = _run(str(log), "--ceiling-minutes", "60")

    assert result.returncode == 0, result.stderr
    assert "(live)" in result.stdout
    assert "/ ceiling 60m" in result.stdout
    assert "%)" in result.stdout


def test_a_missing_explicit_log_path_names_the_path(tmp_path):
    missing = tmp_path / "nope.log"
    result = _run(str(missing))
    assert result.returncode == 2
    assert "log file not found" in result.stderr
    assert str(missing) in result.stderr


def test_default_newest_log_is_chosen(tmp_path):
    _install(tmp_path)
    newer = tmp_path / "logs" / "20261114T000000Z.log"
    newer.write_text("BOOTSTRAP FINISHED\n")

    result = _run("--outdir", str(tmp_path))

    assert result.returncode == 0, result.stderr
    assert "=== paid run 20261114T000000Z ===" in result.stdout


def test_a_directory_with_a_log_but_empty_logs_subdir_still_works(tmp_path):
    (tmp_path / "logs").mkdir()
    (tmp_path / f"{STAMP}.log").write_text("BOOTSTRAP FINISHED\n")

    result = _run(str(tmp_path))

    assert result.returncode == 0, result.stderr
    assert f"=== paid run {STAMP} ===" in result.stdout


def test_no_matching_log_is_a_usage_error(tmp_path):
    result = _run("does-not-exist", "--outdir", str(tmp_path))

    assert result.returncode == 2
    assert "no log for run id" in result.stderr


def test_help_documents_usage():
    result = _run("--help")

    assert result.returncode == 0, result.stderr
    assert "Summarise a paid run's log" in result.stdout
    assert "--follow" in result.stdout
    assert "--ceiling-minutes" in result.stdout
