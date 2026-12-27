#!/usr/bin/env python3
"""Summarise a paid run's log without printing its payload (#604).

    python3 scripts/gpu_helpers/summarise_run.py [TARGET] [--last N] [--follow]

TARGET is a `.log` file, a `run_<stamp>.json` record, a run directory, or a run id
under `--outdir` (default `$VAST_OUTDIR` or `outputs/gpu-pilot`). With no target the
newest log in `logs/` is summarised.

Read-only: one pass by default, `--follow` to watch a live launch. It prints only the
phase, elapsed time, chunks sealed against chunks declared per payload, any stall /
suspension warning, cost and terminal outcome from the run record when present, and
the last N non-payload lines. It never prints a `__ART__` base64 chunk line.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTDIR = REPO_ROOT / "outputs" / "gpu-pilot"

INFO_RE = re.compile(r"^__ARTIFACTS_INFO__\s+(.*)$")
CHUNK_RE = re.compile(r"^__ART_CHUNK__\s+seq=(\d+)/(\d+)(?:\s+payload=(\S+))?")
PASS_RE = re.compile(r"^########## ARTIFACT PASS (\d+)/(\d+) done")
RESULT_RE = re.compile(
    r"^########## BOOTSTRAP RESULT outcome=([a-z]+) rc=(\d+) reason=(.*) ##########$"
)
WARNING_RE = re.compile(
    r"(?i)\b(warning|stall|stalled|suspen|did not report|written nothing)\b"
)
PROGRESS_RE = re.compile(r"(it/s|s/it|\d+%\|)")
FIT_RE = re.compile(r"^########## (ARM|EXPERIMENT|BENCHMARK|FAIRTEST)\b")
EMIT_RE = re.compile(r"^(########## EMIT\b|__ARTIFACTS_INFO__|__ART_CHUNK__)")
KV_RE = re.compile(r"(\w+)=(\S+)")
MAX_LINE = 240
MAX_WARNINGS = 20


@dataclass
class Payload:
    declared: int | None = None
    sealed: set[int] = field(default_factory=set)
    ended: bool = False

    def counts(self) -> tuple[int, int | str]:
        if self.declared is None:
            return (1, 1) if self.ended else (0, "?")
        return len(self.sealed), self.declared


@dataclass
class Summary:
    outcome: str = ""
    outcome_rc: str = ""
    outcome_reason: str = ""
    phase: str = "starting (no fit or emit marker yet)"
    pass_seen: tuple[int, int] | None = None
    payloads: dict[str, Payload] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    last_lines: deque[str] = field(default_factory=lambda: deque(maxlen=15))
    sealed_chunks: int = 0
    total_lines: int = 0
    saw_finished: bool = False


def _short(text: str, limit: int = MAX_LINE) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _payload(summary: Summary, name: str) -> Payload:
    return summary.payloads.setdefault(name, Payload())


def summarise(log_path: Path, last: int = 15) -> Summary:
    """One read-only pass over a run log. Never keeps a payload line."""
    summary = Summary(last_lines=deque(maxlen=max(0, last)))
    active_payload: str | None = None
    current_chunk: tuple[str, int] | None = None

    with open(log_path, encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            line = raw.rstrip("\r\n")
            if not line:
                continue
            summary.total_lines += 1

            if line.startswith("__ART__"):
                # The payload itself: base64 chunks are never summarised or printed.
                continue

            if line == "BOOTSTRAP FINISHED":
                summary.saw_finished = True
                if not summary.outcome:
                    summary.phase = "finished (no terminal result marker)"
                summary.last_lines.append(line)
                continue

            info = INFO_RE.match(line)
            if info:
                fields = dict(KV_RE.findall(info.group(1)))
                name = fields.get("payload", "whole")
                payload = _payload(summary, name)
                active_payload = name
                if "chunks" in fields and fields["chunks"].isdigit():
                    payload.declared = int(fields["chunks"])
                summary.phase = "emit (transporting chunks or payload)"
                if line not in summary.last_lines:
                    summary.last_lines.append(_short(line))
                continue

            chunk = CHUNK_RE.match(line)
            if chunk:
                seq, total, name = chunk.group(1), chunk.group(2), chunk.group(3) or "whole"
                payload = _payload(summary, name)
                active_payload = name
                if payload.declared is None:
                    payload.declared = int(total)
                current_chunk = (name, int(seq))
                summary.phase = "emit (transporting chunks or payload)"
                summary.last_lines.append(_short(line))
                continue

            if line == "__ART_CHUNK_END__":
                if current_chunk is not None:
                    name, seq = current_chunk
                    _payload(summary, name).sealed.add(seq)
                    summary.sealed_chunks += 1
                    current_chunk = None
                summary.last_lines.append(line)
                continue

            if line == "__ARTIFACTS_END__":
                if active_payload is not None:
                    _payload(summary, active_payload).ended = True
                summary.phase = "emit (payload end seen)"
                summary.last_lines.append(line)
                continue

            match = RESULT_RE.match(line)
            if match:
                summary.outcome = match.group(1)
                summary.outcome_rc = match.group(2)
                summary.outcome_reason = match.group(3)
                summary.phase = f"done (outcome={summary.outcome})"
                summary.last_lines.append(_short(line))
                continue

            match = PASS_RE.match(line)
            if match:
                summary.pass_seen = (int(match.group(1)), int(match.group(2)))
                summary.phase = f"emit (pass {match.group(1)}/{match.group(2)} done)"
                summary.last_lines.append(_short(line))
                continue

            if line.startswith("########## REEMIT:"):
                summary.phase = "emit (re-emit of sealed captures)"
                summary.last_lines.append(_short(line))
                continue

            if FIT_RE.match(line):
                summary.phase = "fits"
                summary.last_lines.append(_short(line))
                continue

            if line.startswith("Finetuning Epoch") or line.startswith("Epoch "):
                if summary.phase not in ("done (outcome=ran)",) and not summary.outcome:
                    summary.phase = "fits"
                # Progress bars are noise for the tail summary.
                if PROGRESS_RE.search(line):
                    continue

            if PROGRESS_RE.search(line):
                continue

            if line.startswith("##########"):
                summary.last_lines.append(_short(line))

            if WARNING_RE.search(line) and len(summary.warnings) < MAX_WARNINGS:
                warning = _short(line)
                if warning not in summary.warnings:
                    summary.warnings.append(warning)

            # Keep a short, useful tail: markers, results, and other non-payload lines.
            if not line.startswith("__ART") and (EMIT_RE.match(line) or not PROGRESS_RE.search(line)):
                if not summary.last_lines or summary.last_lines[-1] != _short(line):
                    summary.last_lines.append(_short(line))

    return summary


def _record_for(log_path: Path) -> dict:
    """The matching `run_<stamp>.json` beside the log, if the launcher has written it."""
    name = log_path.stem
    roots = []
    if log_path.parent.name == "logs":
        roots.append(log_path.parent.parent)
    roots.append(log_path.parent)
    for root in roots:
        record = root / f"run_{name}.json"
        if record.is_file():
            try:
                return json.loads(record.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return {}
    return {}


def _format_seconds(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}h {minutes:02d}m {secs:02d}s"
    if minutes:
        return f"{minutes}m {secs:02d}s"
    return f"{secs}s"


def _elapsed(record: dict) -> str:
    wall = record.get("wall_seconds")
    if isinstance(wall, (int, float)):
        return _format_seconds(wall)
    t_create = record.get("t_create")
    t_end = record.get("t_end")
    if isinstance(t_create, (int, float)) and isinstance(t_end, (int, float)):
        return _format_seconds(t_end - t_create)
    if isinstance(t_create, (int, float)):
        return f"{_format_seconds(time.time() - t_create)} (live)"
    return "unknown (no run record yet)"


def resolve_target(target: str | None, outdir: Path) -> Path:
    """Resolve a log path, record path, run directory or run id to one log file."""
    if target is None:
        logs = sorted((outdir / "logs").glob("*.log"), key=lambda p: p.stat().st_mtime)
        if not logs:
            raise FileNotFoundError(f"no logs under {outdir / 'logs'}")
        return logs[-1]

    path = Path(target).expanduser()
    if path.is_dir():
        logdir = path / "logs" if (path / "logs").is_dir() else path
        logs = sorted(logdir.glob("*.log"), key=lambda p: p.stat().st_mtime)
        if not logs:
            raise FileNotFoundError(f"no .log files in {path}")
        return logs[-1]
    if path.is_file():
        if path.suffix == ".log":
            return path
        if path.suffix == ".json":
            stamp = path.stem[4:] if path.stem.startswith("run_") else path.stem
            for candidate in (path.parent / "logs" / f"{stamp}.log", path.parent / f"{stamp}.log"):
                if candidate.is_file():
                    return candidate
            raise FileNotFoundError(f"no log for record {path}")
        raise ValueError(f"unsupported file type: {path}")

    for candidate in (outdir / "logs" / f"{path}.log", outdir / f"{path}.log"):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"no log for run id {target!r} under {outdir}")


def render(log_path: Path, summary: Summary, record: dict) -> str:
    lines = [f"=== paid run {log_path.stem} ===", f"log: {log_path}"]
    lines.append(f"phase: {summary.phase}")
    lines.append(f"elapsed: {_elapsed(record)}")

    if summary.payloads:
        lines.append("chunks:")
        for name, payload in summary.payloads.items():
            sealed, declared = payload.counts()
            lines.append(f"  {name}: sealed {sealed}/{declared}")
    else:
        lines.append("chunks: none declared in the log")

    outcome = record.get("outcome") or summary.outcome
    if outcome:
        reason = record.get("outcome_reason") or summary.outcome_reason
        rc = record.get("bootstrap_rc") or summary.outcome_rc
        detail = f"outcome: {outcome}"
        if rc not in (None, ""):
            detail += f" (rc={rc})"
        if reason:
            detail += f" - {reason}"
        lines.append(detail)
    elif record:
        lines.append("outcome: not recorded (run record predates #425 or launch not settled)")
    else:
        lines.append("outcome: not yet reported")

    cost = record.get("est_cost_usd")
    if isinstance(cost, (int, float)):
        lines.append(f"cost: ${cost:.4f} (est_cost_usd)")
    else:
        lines.append("cost: unknown (no run record yet)")

    if summary.warnings:
        lines.append("warnings:")
        lines.extend(f"  ! {warning}" for warning in summary.warnings)
    else:
        lines.append("warnings: none")

    lines.append(f"--- last {len(summary.last_lines)} non-payload line(s) ---")
    if summary.last_lines:
        lines.extend(summary.last_lines)
    else:
        lines.append("(none)")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Summarise a paid run's log without printing its base64 payload."
    )
    parser.add_argument(
        "target",
        nargs="?",
        help="log file, run_<stamp>.json record, run directory, or run id (default: newest log)",
    )
    parser.add_argument(
        "--outdir",
        default=os.environ.get("VAST_OUTDIR", str(DEFAULT_OUTDIR)),
        help="gpu-pilot output directory (default: $VAST_OUTDIR or outputs/gpu-pilot)",
    )
    parser.add_argument(
        "--last", type=int, default=15, help="number of tail non-payload lines to show"
    )
    parser.add_argument(
        "--follow", action="store_true", help="redraw every --interval seconds until Ctrl-C"
    )
    parser.add_argument(
        "--interval", type=float, default=10.0, help="seconds between --follow redraws"
    )
    args = parser.parse_args(argv)
    if args.last < 0:
        parser.error("--last must be >= 0")

    try:
        log_path = resolve_target(args.target, Path(args.outdir).expanduser())
    except (FileNotFoundError, ValueError) as exc:
        print(f"summarise_run.py: {exc}", file=sys.stderr)
        return 2

    try:
        while True:
            summary = summarise(log_path, last=args.last)
            record = _record_for(log_path)
            if args.follow and sys.stdout.isatty():
                print("\033[2J\033[H", end="")
            print(render(log_path, summary, record))
            if not args.follow:
                return 0
            sys.stdout.flush()
            time.sleep(args.interval)
    except KeyboardInterrupt:
        return 0
    except OSError as exc:
        print(f"summarise_run.py: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
