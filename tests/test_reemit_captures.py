"""A kept instance re-emits its captures without re-fitting (#568).

`severity_french` was fitted, sealed, and then lost: the launcher died before it could pull, and
every later poll read a window that had scrolled past the payload's header, so the capture could
not be ordered or hash-verified. The box was kept, because the fits are the expensive half -- but
keeping it bought nothing, there was no way to ask it again.

There is no exec channel (`vastai execute` runs only ls/rm/du; SSH keys are refused by the team
context). The instance LIFECYCLE is one, and it was measured on 2026-11-21: a restart re-runs the
launch's onstart against the same disk. These tests drive the real launcher and the real driver
against `mock_vastai.sh`, so nothing is provisioned and nothing is spent.

  1. A refused launch leaves its instance; `--fairtest reemit` restores the same captures from it
     without creating an instance or fitting anything.
  2. The re-emit refuses BEFORE rebooting when the box's log has no EMIT marker, naming what it
     looked for.
  3. The bootstrap's sealed-capture fast path emits and does NOT fit or reach the GPU check.
  4. A partial seal re-fits only the missing target.
  5. A box already mid-emit is joined (merged and verified without rebooting); an idle box
     still reboots.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from tests.test_pilot2_seed_passthrough import _launch, _payload_after_launch

GH = Path(__file__).resolve().parents[1] / "scripts" / "gpu_helpers"
BOOTSTRAP = GH / "bootstrap_pilot.sh"


def _target_tree(tmp_path, count=4):
    """`count` sealed v4 captures, laid out as the box leaves them under results/."""
    from tests.test_chunked_capture_transport import _slot

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from run_capture import build_capture, render_capture

    tree = tmp_path / "captures"
    ids = [f"20261112T09000{index}Z" for index in range(count)]
    for run_id in ids:
        run = tree / run_id
        run.mkdir(parents=True)
        _slot(run, 0)
        (run / "capture.json").write_text(render_capture(build_capture(run)))
    return tree, ids


def test_reemit_restores_the_captures_without_creating_or_fitting(tmp_path):
    """The whole point: the same four captures, from the box that already fitted them."""
    tree, ids = _target_tree(tmp_path)

    state, result = _launch(
        tmp_path,
        "--fairtest", "reemit",
        "--instance", "55500011",
        "--poll-minutes", "1",
        extra_env={
            "MOCK_OUTPUT_TREE": str(tree),
            "MOCK_PER_TARGET": "1",
            "MOCK_EMIT_MARKERS": "1",
            "TFM_CHUNK_LINES": "3",
            "TFM_CHUNK_PAUSE": "0",
            "TFM_CHUNK_REPEAT": "1",
            "TFM_CHUNK_PASSES": "1",
            "REEMIT_POLL_SECONDS": "0",
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    results = tmp_path / "repo" / "results"
    assert sorted(path.name for path in results.iterdir()) == sorted(ids), combined
    for run_id in ids:
        assert (results / run_id / "capture.json").is_file(), combined

    # The recovery used the lifecycle, not a new box: one reboot, no create, and it released it.
    assert (state / "reboot_attempts").read_text().strip() == "1", combined
    assert not (state / "created.txt").exists(), "re-emit created an instance"
    assert (state / "destroyed.txt").read_text().strip() == "55500011", combined
    assert "Rebooting instance 55500011." in combined, combined


def test_reemit_joins_an_emission_already_in_progress(tmp_path):
    """A box mid-pass is merged and verified, not rebooted back to chunk 1 (#703)."""
    tree, ids = _target_tree(tmp_path)

    state, result = _launch(
        tmp_path,
        "--fairtest", "reemit",
        "--instance", "55500011",
        "--poll-minutes", "1",
        extra_env={
            "MOCK_OUTPUT_TREE": str(tree),
            "MOCK_PER_TARGET": "1",
            "MOCK_MID_EMIT": "1",
            "TFM_CHUNK_LINES": "3",
            "TFM_CHUNK_PAUSE": "0",
            "TFM_CHUNK_REPEAT": "1",
            "TFM_CHUNK_PASSES": "1",
            "REEMIT_POLL_SECONDS": "0",
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    results = tmp_path / "repo" / "results"
    assert sorted(path.name for path in results.iterdir()) == sorted(ids), combined
    assert not (state / "reboot_attempts").exists(), combined
    assert "Rebooting instance" not in combined, combined
    assert "joining the emission already in progress" in combined, combined
    assert (state / "destroyed.txt").read_text().strip() == "55500011", combined


def test_join_keeps_the_sealed_count_after_the_markers_leave_the_window(tmp_path):
    """Hard 1: EXPECTED comes from the pre-flight join, not a later poll re-reading the head."""
    tree, ids = _target_tree(tmp_path)

    state, result = _launch(
        tmp_path,
        "--fairtest", "reemit",
        "--instance", "55500011",
        "--poll-minutes", "1",
        extra_env={
            "MOCK_OUTPUT_TREE": str(tree),
            "MOCK_PER_TARGET": "1",
            "MOCK_MID_EMIT": "1",
            "MOCK_JOIN_MARKERS_SCROLL": "1",
            "MOCK_NO_HEARTBEATS": "1",
            "TFM_CHUNK_LINES": "3",
            "TFM_CHUNK_PAUSE": "0",
            "TFM_CHUNK_REPEAT": "1",
            "TFM_CHUNK_PASSES": "1",
            "REEMIT_POLL_SECONDS": "0",
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    results = tmp_path / "repo" / "results"
    assert sorted(path.name for path in results.iterdir()) == sorted(ids), combined
    assert not (state / "reboot_attempts").exists(), combined
    assert "joining the emission already in progress" in combined, combined


def test_join_detects_the_marker_at_the_head_of_a_large_window(tmp_path):
    """Hard 2: a multi-megabyte block must not SIGPIPE the marker grep under pipefail."""
    tree, ids = _target_tree(tmp_path)

    state, result = _launch(
        tmp_path,
        "--fairtest", "reemit",
        "--instance", "55500011",
        "--poll-minutes", "1",
        extra_env={
            "MOCK_OUTPUT_TREE": str(tree),
            "MOCK_PER_TARGET": "1",
            "MOCK_MID_EMIT": "1",
            "MOCK_NO_HEARTBEATS": "1",
            "MOCK_LOG_PADDING_LINES": "400",
            "TFM_CHUNK_LINES": "3",
            "TFM_CHUNK_PAUSE": "0",
            "TFM_CHUNK_REPEAT": "1",
            "TFM_CHUNK_PASSES": "1",
            "REEMIT_POLL_SECONDS": "0",
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    results = tmp_path / "repo" / "results"
    assert sorted(path.name for path in results.iterdir()) == sorted(ids), combined
    assert not (state / "reboot_attempts").exists(), combined
    assert "joining the emission already in progress" in combined, combined


def test_join_finds_repeated_heartbeat_markers_when_the_header_scrolled_out(tmp_path):
    """Hard 3: a deep mid-pass tail carries repeated markers, not the original head."""
    tree, ids = _target_tree(tmp_path)

    state, result = _launch(
        tmp_path,
        "--fairtest", "reemit",
        "--instance", "55500011",
        "--poll-minutes", "1",
        extra_env={
            "MOCK_OUTPUT_TREE": str(tree),
            "MOCK_PER_TARGET": "1",
            "MOCK_MID_EMIT": "1",
            "MOCK_SCROLLED_HEAD": "1",
            "TFM_CHUNK_LINES": "3",
            "TFM_CHUNK_PAUSE": "0",
            "TFM_CHUNK_REPEAT": "1",
            "TFM_CHUNK_PASSES": "1",
            "REEMIT_POLL_SECONDS": "0",
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    results = tmp_path / "repo" / "results"
    assert sorted(path.name for path in results.iterdir()) == sorted(ids), combined
    assert not (state / "reboot_attempts").exists(), combined
    assert "joining the emission already in progress" in combined, combined


def test_reemit_reboots_an_idle_box_even_when_the_marker_is_visible(tmp_path):
    """The marker alone is not enough: a frozen window is an idle box and still reboots."""
    tree, ids = _target_tree(tmp_path)

    state, result = _launch(
        tmp_path,
        "--fairtest", "reemit",
        "--instance", "55500011",
        "--poll-minutes", "1",
        extra_env={
            "MOCK_OUTPUT_TREE": str(tree),
            "MOCK_PER_TARGET": "1",
            "MOCK_EMIT_MARKERS": "1",
            "TFM_CHUNK_LINES": "3",
            "TFM_CHUNK_PAUSE": "0",
            "TFM_CHUNK_REPEAT": "1",
            "TFM_CHUNK_PASSES": "1",
            "REEMIT_POLL_SECONDS": "0",
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    results = tmp_path / "repo" / "results"
    assert sorted(path.name for path in results.iterdir()) == sorted(ids), combined
    assert (state / "reboot_attempts").read_text().strip() == "1", combined
    assert "Rebooting instance 55500011." in combined, combined
    assert "joining the emission already in progress" not in combined, combined


def test_reemit_refuses_before_rebooting_when_the_box_sealed_nothing(tmp_path):
    """Refusing is free and names both things it looked for; the alternative is a paid re-fit."""
    tree, _ = _target_tree(tmp_path)

    state, result = _launch(
        tmp_path,
        "--fairtest", "reemit",
        "--instance", "55500011",
        "--poll-minutes", "1",
        extra_env={"MOCK_OUTPUT_TREE": str(tree), "MOCK_PER_TARGET": "1", "MOCK_NO_PAYLOAD": "1"},
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 2, combined
    assert "REFUSING" in combined, combined
    assert "results/<run id>/capture.json" in combined, combined
    assert "__ART__" in combined, combined
    assert not (state / "reboot_attempts").exists(), "the box was rebooted before the refusal"
    assert not (state / "destroyed.txt").exists(), "the refusal destroyed the instance"


def test_reemit_proceeds_when_the_tail_has_chunks_but_no_emit_marker(tmp_path):
    """The tail of a real emission is chunk lines; the markers left the window long ago.

    The first cut required an `EMIT` marker and would have refused on exactly the box it exists
    for. This mock emits the payload from the start and adds the markers only after the reboot, so
    the pre-flight sees a chunk-only tail.
    """
    tree, ids = _target_tree(tmp_path)

    state, result = _launch(
        tmp_path,
        "--fairtest", "reemit",
        "--instance", "55500011",
        "--poll-minutes", "1",
        extra_env={
            "MOCK_OUTPUT_TREE": str(tree),
            "MOCK_PER_TARGET": "1",
            "MOCK_MARKERS_AFTER_REBOOT": "1",
            "TFM_CHUNK_LINES": "3",
            "TFM_CHUNK_PAUSE": "0",
            "TFM_CHUNK_REPEAT": "1",
            "TFM_CHUNK_PASSES": "1",
            "REEMIT_POLL_SECONDS": "0",
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    results = tmp_path / "repo" / "results"
    assert sorted(path.name for path in results.iterdir()) == sorted(ids), combined
    assert (state / "reboot_attempts").read_text().strip() == "1", combined
    assert "joining the emission already in progress" not in combined, combined
    assert (state / "destroyed.txt").read_text().strip() == "55500011", combined


def test_reemit_sizes_its_ceiling_from_the_target_count(tmp_path):
    """The default must cover the transfer: ~18 min per target, and the first cut counted polls."""
    tree, _ = _target_tree(tmp_path)

    _, result = _launch(
        tmp_path,
        "--fairtest", "reemit",
        "--instance", "55500011",
        extra_env={
            "MOCK_OUTPUT_TREE": str(tree),
            "MOCK_PER_TARGET": "1",
            "MOCK_EMIT_MARKERS": "1",
            "TFM_CHUNK_LINES": "3",
            "TFM_CHUNK_PAUSE": "0",
            "TFM_CHUNK_REPEAT": "1",
            "TFM_CHUNK_PASSES": "1",
            "REEMIT_POLL_SECONDS": "0",
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    # 15 + 30 * 4 targets, from the driver's own rule -- not the launcher's 40-minute launch default.
    assert "ceiling 135 min" in combined, combined


def test_a_stale_partial_line_does_not_destroy_a_box_that_is_reemitting(tmp_path):
    """The log accumulates across restarts, so an earlier boot's PARTIAL can still be in the tail.

    Destroying on it would kill the box mid-re-emit over a line from before the reboot.
    """
    tree, ids = _target_tree(tmp_path)

    state, result = _launch(
        tmp_path,
        "--fairtest", "reemit",
        "--instance", "55500011",
        "--poll-minutes", "1",
        extra_env={
            "MOCK_OUTPUT_TREE": str(tree),
            "MOCK_PER_TARGET": "1",
            "MOCK_EMIT_MARKERS": "1",
            "MOCK_STALE_PARTIAL": "1",
            "TFM_CHUNK_LINES": "3",
            "TFM_CHUNK_PAUSE": "0",
            "TFM_CHUNK_REPEAT": "1",
            "TFM_CHUNK_PASSES": "1",
            "REEMIT_POLL_SECONDS": "0",
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    assert "Destroying the box" not in combined, combined
    results = tmp_path / "repo" / "results"
    assert sorted(path.name for path in results.iterdir()) == sorted(ids), combined


def test_reemit_requires_an_instance_and_yes(tmp_path):
    """`--fairtest reemit` without `--instance` is a mistake, not a request for a new box."""
    state, result = _launch(tmp_path, "--fairtest", "reemit", "--poll-minutes", "1")
    combined = result.stdout + result.stderr

    assert result.returncode == 2, combined
    assert "--instance" in combined, combined
    assert not (state / "created.txt").exists()
    assert not (state / "reboot_attempts").exists()


def test_the_onstart_payload_keeps_its_headroom_under_the_api_ceiling(tmp_path):
    """The inlined bootstrap is gzipped into a field the API caps at 16,384 bytes (#3471).

    The launcher refuses above 16,000. #568's first cut took the payload to 16,568 -- over the cap,
    so EVERY launch would have failed at create with nothing local to blame. A recovery path is not
    worth a launch that cannot start, so the headroom is a test, not a comment.
    """
    payload = _payload_after_launch(
        tmp_path, "--fairtest", "primary", "--poll-minutes", "240"
    ).encode()

    assert len(payload) < 16000, (
        f"the onstart payload is {len(payload)} bytes; the launcher refuses above 16,000 and the "
        "API above 16,384. Move code out of bootstrap_pilot.sh rather than trimming it."
    )


# --------------------------------------------------------------------------
# The naming rule the launch, the box-side check and the driver share
# --------------------------------------------------------------------------
def test_run_ids_follow_the_launchs_own_offset_rule(tmp_path):
    """`<stamp> + i seconds`, which is what `run_fair_test.py --run-id-offset` writes.

    If this drifts, a sealed capture stops being recognised and the recovery silently refits.
    """
    sys.path.insert(0, str(GH))
    from fairtest_run_ids import run_ids

    assert run_ids("20261121T120000Z", 4) == [
        "20261121T120000Z",
        "20261121T120001Z",
        "20261121T120002Z",
        "20261121T120003Z",
    ]
    # Across a minute boundary, because an offset is seconds, not a decimal digit.
    assert run_ids("20261121T120058Z", 3)[-1] == "20261121T120100Z"


def test_the_run_id_cli_prints_one_id_per_line_and_one_for_an_offset(tmp_path):
    script = GH / "fairtest_run_ids.py"
    every = subprocess.run(
        [sys.executable, str(script), "--stamp", "20261121T120000Z", "--count", "3"],
        capture_output=True, text=True, check=True,
    )
    assert every.stdout.split() == [
        "20261121T120000Z", "20261121T120001Z", "20261121T120002Z",
    ]

    one = subprocess.run(
        [sys.executable, str(script), "--stamp", "20261121T120000Z", "--offset", "2"],
        capture_output=True, text=True, check=True,
    )
    assert one.stdout.strip() == "20261121T120002Z"


# --------------------------------------------------------------------------
# The box side: the bootstrap's sealed-capture guard
# --------------------------------------------------------------------------
STUB_NVIDIA_SMI = "#!/bin/bash\necho 'NVIDIA RTX A6000, 49140 MiB, 550.54'\n"

# Every python3 call is a no-op EXCEPT the run-id arithmetic, which the target loop needs in
# order to recognise an already-sealed directory. `-c` scripts are all either that arithmetic or
# a paid-work probe the stub is meant to pass without doing anything.
STUB_PYTHON3 = (
    "#!/bin/bash\n"
    'if [ "${1:-}" = "-c" ]; then\n'
    '  case "${2:-}" in\n'
    '    *datetime*) exec __PYTHON__ "$@" ;;\n'
    '    *) exit 0 ;;\n'
    "  esac\n"
    "fi\n"
    'case "${1:-}" in\n'
    '  *fairtest_run_ids.py) exec __PYTHON__ "$@" ;;\n'
    "esac\n"
    'for a in "$@"; do\n'
    '  case "$a" in\n'
    '    *run_fair_test.py*) printf "%s\\n" "$*" >> "$TFM_TEST_ARGV" ;;\n'
    "  esac\n"
    "done\n"
    "exit 0\n"
).replace("__PYTHON__", sys.executable)

# Only `git clone --branch <b> <url> <dir>` matters: the "remote" is a fixture tree.
STUB_GIT = (
    "#!/bin/bash\n"
    'if [ "${1:-}" = "clone" ]; then\n'
    '  for last; do :; done\n'
    '  mkdir -p "$last"\n'
    '  cp -R "$TFM_TEST_TREE"/. "$last"/\n'
    "fi\n"
    "exit 0\n"
)

STUB_EMITTER = (
    "#!/bin/bash\n"
    'echo "__ARTIFACTS_INFO__ bytes=0 sha256=- lines=0 files=0"\n'
    'echo EMITTED "$1"\n'
    'exit "${MOCK_EMITTER_EXIT:-0}"\n'
)


def _stub_box(tmp_path, sealed_count, unrelated=0):
    """A fake box whose clone holds `sealed_count` sealed captures for the launch's stamp.

    `unrelated` adds captures named by a DIFFERENT stamp -- the repository's own committed
    `results/` tree, which a fresh clone carries. They must never satisfy a launch.
    """
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    for name, body in (
        ("nvidia-smi", STUB_NVIDIA_SMI),
        ("python3", STUB_PYTHON3),
        ("git", STUB_GIT),
    ):
        (stubs / name).write_text(body)
        (stubs / name).chmod(0o755)

    tree = tmp_path / "remote"
    (tree / "scripts" / "gpu_helpers").mkdir(parents=True)
    (tree / "scripts" / "run_fair_test.py").write_text("# stub\n")
    (tree / "scripts" / "gpu_helpers" / "fetch_weights.py").write_text("# stub\n")
    (tree / "scripts" / "gpu_helpers" / "emit_artifacts.sh").write_text(STUB_EMITTER)
    # The real box-side files: a copy, so the test exercises what the box would run.
    for helper in ("reemit_on_box.sh", "fairtest_run_ids.py"):
        (tree / "scripts" / "gpu_helpers" / helper).write_text((GH / helper).read_text())
    for index in range(sealed_count):
        run = tree / "results" / f"20261112T09000{index}Z"
        run.mkdir(parents=True)
        (run / "capture.json").write_text("{}")
    for index in range(unrelated):
        run = tree / "results" / f"20251101T12{index:04d}Z"
        run.mkdir(parents=True)
        (run / "capture.json").write_text("{}")

    record = tmp_path / "fit-argv.txt"
    record.write_text("")
    return stubs, tree, record


def _run_bootstrap(tmp_path, sealed_count, unrelated=0):
    stubs, tree, record = _stub_box(tmp_path, sealed_count, unrelated=unrelated)
    env = {
        "PATH": f"{stubs}:/usr/bin:/bin:/usr/sbin:/sbin",
        "HOME": str(tmp_path / "home"),
        "TABPFN_TOKEN": "pk_stub_not_a_real_token",
        "WORKDIR": str(tmp_path / "workspace" / "tfm"),
        "FAIRTEST": "primary",
        "TFM_RUN_STAMP": "20261112T090000Z",
        "TFM_FAIRTEST_TARGETS": "frequency_french frequency_spanish severity_french severity_spanish",
        "TFM_TEST_TREE": str(tree),
        "TFM_TEST_ARGV": str(record),
        "TFM_CHUNK_LINES": "0",
    }
    (tmp_path / "home").mkdir()
    result = subprocess.run(
        ["bash", str(BOOTSTRAP)],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        cwd=str(tmp_path),
    )
    return result, record


def test_a_fully_sealed_box_reemits_and_never_fits(tmp_path):
    """The recovery is the emit path alone: no GPU check, no deps, no runner invocation."""
    result, record = _run_bootstrap(tmp_path, sealed_count=4)
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    assert "REEMIT: 4 sealed capture(s)" in combined, combined
    assert combined.count("########## EMIT ") == 4, combined
    # The paid half is what must be skipped: no dependency install, no weights, no fit.
    assert "--- installing deps" not in combined, "the fast path reached the paid work"
    assert "PREFLIGHT" not in combined, "the fast path reached the paid work"
    assert "########## FAIRTEST primary" not in combined, combined
    assert record.read_text() == "", f"a fit was invoked on a sealed box: {record.read_text()}"


def test_the_repositorys_own_captures_never_count_as_this_launchs(tmp_path):
    """The blocking defect the first cut shipped: a fresh clone carries 37 committed captures.

    Counting `results/*/capture.json` found a full set on a box that had fitted nothing, so every
    primary launch skipped its fit and returned someone else's captures. The launch's ids are its
    stamp plus one second per target; anything else is not this launch.
    """
    result, record = _run_bootstrap(tmp_path, sealed_count=0, unrelated=37)
    combined = result.stdout + result.stderr

    assert "REEMIT:" not in combined, combined
    assert "########## EMIT " not in combined, combined
    assert len(record.read_text().splitlines()) == 4, "the launch did not fit its own targets"


def test_a_partial_seal_declines_and_falls_through_to_the_normal_path(tmp_path):
    """A partly-sealed box is NOT re-emitted: the on-box check declines, loudly.

    Re-emitting a subset would hand the launcher fewer captures than it expects, and the verify
    would refuse them anyway. The fallback is a normal boot, which fits the launch again -- costly,
    so the PARTIAL line says so rather than leaving it to be inferred from a bill.
    """
    result, record = _run_bootstrap(tmp_path, sealed_count=3)
    combined = result.stdout + result.stderr

    assert "PARTIAL: 3 of 4 capture(s) sealed" in combined, combined
    # The normal path ran: one fit invocation per target. The sealed captures are still sent (the
    # loop emits any target whose capture exists), but they were fitted again -- which is why a
    # partial seal is a costly fallback rather than a recovery.
    assert len(record.read_text().splitlines()) == 4, record.read_text()
    assert combined.count("########## EMIT ") == 3, combined


def test_reemit_stops_when_the_box_starts_fitting_again(tmp_path):
    """An old box (or a partly-sealed one) takes the normal path. Do not wait out a paid re-fit.

    The reboot is what triggers the fit, so the driver cannot prevent it -- but it must notice, say
    so, keep the box, and stop. Polling for thirty minutes would look like a slow transfer while the
    instance billed through a second full launch.
    """
    tree, _ = _target_tree(tmp_path)

    state, result = _launch(
        tmp_path,
        "--fairtest", "reemit",
        "--instance", "55500011",
        "--poll-minutes", "1",
        extra_env={
            "MOCK_OUTPUT_TREE": str(tree),
            "MOCK_PER_TARGET": "1",
            "MOCK_EMIT_MARKERS": "1",
            "MOCK_FITTING": "1",
            "REEMIT_POLL_SECONDS": "0",
        },
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 1, combined
    assert "started its dependency install" in combined or "PARTLY sealed" in combined, combined
    # The default is to stop the paid re-fit, not to walk away from it: leaving the box running
    # would bill for a second full launch while the operator reads a "kept" message.
    assert "Destroying the box" in combined, combined
    assert (state / "destroyed.txt").read_text().strip() == "55500011", combined


def _run_on_box(tmp_path, sealed_count, unrelated=0, emitter_exit=0):
    """Run the on-box script exactly as the bootstrap does: cwd is the clone."""
    box = tmp_path / "box"
    (box / "scripts" / "gpu_helpers").mkdir(parents=True)
    (box / "scripts" / "gpu_helpers" / "emit_artifacts.sh").write_text(STUB_EMITTER)
    (box / "scripts" / "gpu_helpers" / "emit_artifacts.sh").chmod(0o755)
    for helper in ("reemit_on_box.sh", "fairtest_run_ids.py"):
        (box / "scripts" / "gpu_helpers" / helper).write_text((GH / helper).read_text())
    for index in range(sealed_count):
        run = box / "results" / f"20261112T09000{index}Z"
        run.mkdir(parents=True)
        (run / "capture.json").write_text("{}")
    for index in range(unrelated):
        run = box / "results" / f"20251101T12{index:04d}Z"
        run.mkdir(parents=True)
        (run / "capture.json").write_text("{}")
    env = {
        **os.environ,
        "MOCK_EMITTER_EXIT": str(emitter_exit),
        "TFM_CHUNK_LINES": "0",
        "TFM_RUN_STAMP": "20261112T090000Z",
        "TFM_FAIRTEST_TARGETS": "frequency_french frequency_spanish severity_french severity_spanish",
    }
    return subprocess.run(
        ["bash", "scripts/gpu_helpers/reemit_on_box.sh"],
        env=env,
        cwd=str(box),
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_the_on_box_check_emits_every_sealed_capture(tmp_path):
    result = _run_on_box(tmp_path, sealed_count=4)
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    assert combined.count("########## EMIT ") == 4, combined
    assert combined.count("EMITTED ") == 4, combined


def test_the_on_box_reemit_repeats_markers_and_info_with_each_chunk(tmp_path):
    """The box keeps the join marker in the tail while a long chunked emission scrolls."""
    box = tmp_path / "box"
    (box / "scripts" / "gpu_helpers").mkdir(parents=True)
    for helper in ("reemit_on_box.sh", "emit_artifacts.sh", "fairtest_run_ids.py"):
        target = box / "scripts" / "gpu_helpers" / helper
        target.write_text((GH / helper).read_text())
    for index in range(4):
        run = box / "results" / f"20261112T09000{index}Z"
        run.mkdir(parents=True)
        (run / "capture.json").write_text(os.urandom(2000).hex())
    env = {
        **os.environ,
        "TFM_CHUNK_LINES": "2",
        "TFM_CHUNK_PAUSE": "0",
        "TFM_CHUNK_REPEAT": "1",
        "TFM_CHUNK_PASSES": "1",
        "TFM_RUN_STAMP": "20261112T090000Z",
        "TFM_FAIRTEST_TARGETS": "frequency_french frequency_spanish severity_french severity_spanish",
    }
    result = subprocess.run(
        ["bash", "scripts/gpu_helpers/reemit_on_box.sh"],
        env=env,
        cwd=str(box),
        capture_output=True,
        text=True,
        timeout=60,
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    assert combined.count("########## REEMIT: 4 sealed capture(s)") > 1, combined
    assert combined.count("########## EMIT ") > 4, combined
    assert combined.count("__ARTIFACTS_INFO__") > 4, combined


def test_the_on_box_check_ignores_captures_from_another_stamp(tmp_path):
    result = _run_on_box(tmp_path, sealed_count=0, unrelated=37)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "########## EMIT " not in result.stdout, result.stdout


def test_the_on_box_check_reports_an_emit_failure_distinctly(tmp_path):
    """Exit 2 is "do not fit": the box has the captures, so a re-fit would pay twice."""
    box_result = _run_on_box(tmp_path, sealed_count=4, emitter_exit=1)

    assert box_result.returncode == 2, box_result.stdout + box_result.stderr
    assert "REEMIT INCOMPLETE" in box_result.stderr, box_result.stderr


def test_the_on_box_check_declines_an_empty_or_partial_box(tmp_path):
    """Exit 1 is the contract the bootstrap branches on: 'do not skip the fit'."""
    empty = _run_on_box(tmp_path / "empty", sealed_count=0)
    assert empty.returncode == 1, empty.stdout + empty.stderr
    assert "########## EMIT " not in empty.stdout, empty.stdout
    assert "PARTIAL" not in empty.stdout, "a first boot is not a partial launch"

    partial = _run_on_box(tmp_path / "partial", sealed_count=3)
    assert partial.returncode == 1, partial.stdout + partial.stderr
    assert "PARTIAL: 3 of 4" in partial.stdout, partial.stdout
    assert "########## EMIT " not in partial.stdout, partial.stdout
