#!/usr/bin/env python3
"""Summarise a paid run's log without printing its payload (#604).

    python3 scripts/gpu_helpers/summarise_run.py [TARGET] [--last N] [--follow]

TARGET is a `.log` file, a `run_<stamp>.json` record, a run directory, or a run id
under `--outdir` (default `$VAST_OUTDIR` or `outputs/gpu-pilot`). With no target the
newest log in `logs/` is summarised.

Read-only: one pass by default, `--follow` to watch a live launch. It prints only the
phase, elapsed time (and against `--ceiling-minutes` when given), chunks sealed
against chunks declared per payload, any stall / suspension warning, cost and terminal
outcome from the run record when present, and the last N non-payload lines. It never
prints a base64 payload line, even when a marker is glued to its tail.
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
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTDIR = REPO_ROOT / "outputs" / "gpu-pilot"

INFO_RE = re.compile(r"__ARTIFACTS_INFO__\s+(.*)$")
CHUNK_RE = re.compile(
    r"__ART_CHUNK__\s+seq=(\d+)/(\d+)(?:\s+payload=(\S+))?(?:\s+lines=(\d+))?"
)
PASS_RE = re.compile(r"^########## ARTIFACT PASS (\d+)/(\d+) done")
RESULT_RE = re.compile(
    r"^########## BOOTSTRAP RESULT outcome=([a-z]+) rc=(\d+) reason=(.*) ##########$"
)
STAMP_RE = re.compile(r"(\d{8}T\d{6}Z)")
WARNING_RE = re.compile(
    r"(?i)\b(warning|stall|stalled|suspen|did not report|written nothing)\b"
)
PROGRESS_RE = re.compile(r"(it/s|s/it|\d+%\|)")
FIT_RE = re.compile(r"^########## (ARM|EXPERIMENT|BENCHMARK|FAIRTEST)\b")
KV_RE = re.compile(r"(\w+)=(\S+)")
BASE64_RUN_RE = re.compile(r"[A-Za-z0-9+/]{60,}={0,2}")
MAX_LINE = 240
MAX_WARNINGS = 20


@dataclass
class Payload:
    declared: int | None = None
    sealed: set[int] = field(default_factory=set)
    chunked: bool = False
    ended: bool = False

    def counts(self) -> tuple[int, int | str]:
        if self.declared is None:
            return (1, 1) if self.ended else (0, "?")
        return len(self.sealed), self.declared


@dataclass
class Chunk:
    payload: str
    seq: int
    want: int | None
    seen: int = 0


@dataclass
class Summary:
    outcome: str = ""
    outcome_rc: str = ""
    outcome_reason: str = ""
    phase: str = "starting (no fit or emit marker yet)"
    payloads: dict[str, Payload] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    last_lines: deque[str] = field(default_factory=lambda: deque(maxlen=15))


def _short(text: str, limit: int = MAX_LINE) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _has_payload(text: str) -> bool:
    """True when a line carries a payload chunk, not just a marker."""
    if "__ART__" in text:
        return True
    for match in BASE64_RUN_RE.finditer(text):
        run = match.group(0)
        if any(ch in "+/=" for ch in run) or any(ch.isupper() for ch in run):
            return True
    return False


def _safe(text: str, limit: int = MAX_LINE) -> str:
    """Redact payload chunks before a line can reach the summary."""
    text = text.replace("\r", " ").replace("\n", " ")
    if "__ART__" in text:
        text = text.split("__ART__", 1)[0] + "[payload omitted]"

    def replace(match: re.Match[str]) -> str:
        run = match.group(0)
        if any(ch in "+/=" for ch in run) or any(ch.isupper() for ch in run):
            return "[payload omitted]"
        return run

    text = BASE64_RUN_RE.sub(replace, text)
    return _short(text, limit)


def _number(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _payload(summary: Summary, name: str) -> Payload:
    return summary.payloads.setdefault(name, Payload())


def summarise(log_path: Path, last: int = 15) -> Summary:
    """One read-only pass over a run log. Never keeps a payload line."""
    summary = Summary(last_lines=deque(maxlen=max(0, last)))
    active_payload: str | None = None
    current_chunk: Chunk | None = None

    def seal_current() -> None:
        nonlocal current_chunk
        if current_chunk is None:
            return
        if current_chunk.want is None or current_chunk.seen >= current_chunk.want:
            _payload(summary, current_chunk.payload).sealed.add(current_chunk.seq)
        current_chunk = None

    with open(log_path, encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            line = raw.rstrip("\r\n")
            if not line:
                continue
            payload_line = _has_payload(line)

            # ---- markers, including ones glued to a payload line's tail (#566) ----
            info = INFO_RE.search(line)
            if info:
                fields = dict(KV_RE.findall(info.group(1)))
                name = _safe(fields.get("payload", "whole"), 60)
                payload = _payload(summary, name)
                active_payload = name
                if "chunks" in fields:
                    chunks = fields["chunks"]
                    payload.declared = int(chunks) if chunks.isdigit() else None
                elif payload.declared is None:
                    payload.declared = 1
                summary.phase = "emit (transporting chunks or payload)"

            chunk = CHUNK_RE.search(line)
            if chunk:
                seal_current()
                seq, total = int(chunk.group(1)), int(chunk.group(2))
                name = _safe(chunk.group(3) or active_payload or "whole", 60)
                want = int(chunk.group(4)) if chunk.group(4) else None
                payload = _payload(summary, name)
                payload.chunked = True
                if payload.declared is None:
                    payload.declared = total
                active_payload = name
                current_chunk = Chunk(name, seq, want)
                summary.phase = "emit (transporting chunks or payload)"

            if current_chunk is not None and payload_line:
                current_chunk.seen += 1
                if (
                    current_chunk.want is not None
                    and current_chunk.seen >= current_chunk.want
                ):
                    seal_current()

            if "__ART_CHUNK_END__" in line:
                seal_current()

            if "__ARTIFACTS_END__" in line:
                seal_current()
                if active_payload is not None:
                    payload = _payload(summary, active_payload)
                    payload.ended = True
                    if not payload.chunked and payload.declared in (None, 1):
                        payload.sealed.add(1)
                summary.phase = "emit (payload end seen)"

            match = RESULT_RE.match(line)
            if match:
                summary.outcome = match.group(1)
                summary.outcome_rc = match.group(2)
                summary.outcome_reason = _safe(match.group(3), 160)
                summary.phase = f"done (outcome={summary.outcome})"

            match = PASS_RE.match(line)
            if match:
                summary.phase = f"emit (pass {match.group(1)}/{match.group(2)} done)"

            if line.startswith("########## REEMIT"):
                summary.phase = (
                    "emit (re-emit incomplete)"
                    if "INCOMPLETE" in line
                    else "emit (re-emit of sealed captures)"
                )

            if FIT_RE.match(line):
                if any(tag in line for tag in ("EXITED", "INCOMPLETE", "FAILED")):
                    summary.phase = "fits (a step exited or failed; see tail)"
                else:
                    summary.phase = "fits"

            if line.startswith("Finetuning Epoch") or line.startswith("Epoch "):
                if not summary.outcome:
                    summary.phase = "fits"

            if line == "BOOTSTRAP FINISHED" and not summary.outcome:
                summary.phase = "finished (no terminal result marker)"

            # ---- payload lines never enter the tail or warnings ----
            if payload_line:
                if WARNING_RE.search(line):
                    warning = _safe(line)
                    if (
                        warning not in summary.warnings
                        and len(summary.warnings) < MAX_WARNINGS
                    ):
                        summary.warnings.append(warning)
                continue

            if line.startswith("Finetuning Epoch") or PROGRESS_RE.search(line):
                continue

            if WARNING_RE.search(line):
                warning = _safe(line)
                if (
                    warning not in summary.warnings
                    and len(summary.warnings) < MAX_WARNINGS
                ):
                    summary.warnings.append(warning)

            summary.last_lines.append(_safe(line))

    return summary


def _record_for(log_path: Path) -> tuple[dict | None, str | None]:
    """The matching `run_<stamp>.json` beside the log, if the launcher has written it."""
    name = log_path.stem
    roots = []
    if log_path.parent.name == "logs":
        roots.append(log_path.parent.parent)
    roots.append(log_path.parent)
    for root in roots:
        record_path = root / f"run_{name}.json"
        if not record_path.is_file():
            continue
        try:
            data = json.loads(record_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            return None, f"{record_path} unreadable ({type(exc).__name__})"
        if not isinstance(data, dict):
            return None, f"{record_path} is not a JSON object"
        return data, None
    return None, None


def _format_seconds(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}h {minutes:02d}m {secs:02d}s"
    if minutes:
        return f"{minutes}m {secs:02d}s"
    return f"{secs}s"


def _elapsed(record: dict, log_path: Path, ceiling_minutes: float | None) -> str:
    elapsed: float | None = None
    live = False
    wall = _number(record.get("wall_seconds"))
    if wall is not None:
        elapsed = wall
    else:
        t_create = _number(record.get("t_create"))
        t_end = _number(record.get("t_end"))
        if t_create is not None and t_end is not None:
            elapsed = max(0.0, t_end - t_create)
        elif t_create is not None:
            elapsed = max(0.0, time.time() - t_create)
            live = True
        else:
            stamp = STAMP_RE.search(log_path.stem)
            if stamp:
                try:
                    started = datetime.strptime(
                        stamp.group(1), "%Y%m%dT%H%M%SZ"
                    ).replace(tzinfo=timezone.utc)
                except ValueError:
                    started = None
                if started is not None:
                    elapsed = max(0.0, time.time() - started.timestamp())
                    live = True
    if elapsed is None:
        text = "unknown (no run record or timestamped log name)"
    else:
        text = _format_seconds(elapsed) + (" (live)" if live else "")

    ceiling = ceiling_minutes
    if ceiling is None:
        ceiling = _number(record.get("poll_minutes")) or _number(
            record.get("ceiling_minutes")
        )
    if ceiling is not None and ceiling > 0:
        if elapsed is not None:
            pct = 100.0 * elapsed / (ceiling * 60.0)
            text += f" / ceiling {ceiling:g}m ({pct:.0f}%)"
        else:
            text += f" / ceiling {ceiling:g}m"
    return text


def resolve_target(target: str | None, outdir: Path) -> Path:
    """Resolve a log path, record path, run directory or run id to one log file."""
    if target is None:
        logs = sorted((outdir / "logs").glob("*.log"))
        if not logs:
            raise FileNotFoundError(f"no logs under {outdir / 'logs'}")
        return logs[-1]

    path = Path(target).expanduser()
    if path.suffix == ".log":
        if not path.is_file():
            raise FileNotFoundError(f"log file not found: {path}")
        return path
    if path.is_dir():
        candidates = []
        if (path / "logs").is_dir():
            candidates.extend(sorted((path / "logs").glob("*.log")))
        candidates.extend(sorted(path.glob("*.log")))
        if not candidates:
            raise FileNotFoundError(f"no .log files in {path}")
        return candidates[-1]
    if path.is_file():
        if path.suffix == ".json":
            stamp = path.stem[4:] if path.stem.startswith("run_") else path.stem
            for candidate in (
                path.parent / "logs" / f"{stamp}.log",
                path.parent / f"{stamp}.log",
            ):
                if candidate.is_file():
                    return candidate
            raise FileNotFoundError(f"no log for record {path}")
        raise ValueError(f"unsupported file type: {path}")

    for candidate in (outdir / "logs" / f"{path}.log", outdir / f"{path}.log"):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"no log for run id {target!r} under {outdir}")


def render(
    log_path: Path,
    summary: Summary,
    record: dict | None,
    record_error: str | None = None,
    ceiling_minutes: float | None = None,
) -> str:
    record = record or {}
    lines = [f"=== paid run {log_path.stem} ===", f"log: {log_path}"]
    lines.append(f"phase: {summary.phase}")
    lines.append(f"elapsed: {_elapsed(record, log_path, ceiling_minutes)}")
    if record_error:
        lines.append(f"record unreadable: {record_error}")

    if summary.payloads:
        lines.append("chunks:")
        for name, payload in summary.payloads.items():
            sealed, declared = payload.counts()
            lines.append(f"  {_safe(name, 60)}: sealed {sealed}/{declared}")
    else:
        lines.append("chunks: none declared in the log")

    outcome = record.get("outcome") or summary.outcome
    if outcome:
        reason = _safe(str(record.get("outcome_reason") or summary.outcome_reason), 160)
        rc = record.get("bootstrap_rc") or summary.outcome_rc
        detail = f"outcome: {outcome}"
        if rc not in (None, ""):
            detail += f" (rc={rc})"
        if reason:
            detail += f" - {reason}"
        lines.append(detail)
    elif record_error:
        lines.append("outcome: unknown (record unreadable)")
    elif record:
        lines.append(
            "outcome: not recorded (run record predates #425 or launch not settled)"
        )
    else:
        lines.append("outcome: not yet reported")

    cost = _number(record.get("est_cost_usd"))
    if cost is not None:
        lines.append(f"cost: ${cost:.4f} (est_cost_usd)")
    elif record_error:
        lines.append("cost: unknown (record unreadable)")
    elif record:
        lines.append("cost: unknown (record has no est_cost_usd)")
    else:
        lines.append("cost: unknown (run record is written at launch exit)")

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
        "--ceiling-minutes",
        type=float,
        default=None,
        help="poll ceiling to compare elapsed time against (default: from the record if present)",
    )
    parser.add_argument(
        "--follow",
        action="store_true",
        help="redraw every --interval seconds until Ctrl-C",
    )
    parser.add_argument(
        "--interval", type=float, default=10.0, help="seconds between --follow redraws"
    )
    args = parser.parse_args(argv)
    if args.last < 0:
        parser.error("--last must be >= 0")
    if args.interval <= 0:
        parser.error("--interval must be > 0")
    if args.ceiling_minutes is not None and args.ceiling_minutes <= 0:
        parser.error("--ceiling-minutes must be > 0")

    try:
        log_path = resolve_target(args.target, Path(args.outdir).expanduser())
    except (FileNotFoundError, ValueError) as exc:
        print(f"summarise_run.py: {exc}", file=sys.stderr)
        return 2

    try:
        while True:
            summary = summarise(log_path, last=args.last)
            record, record_error = _record_for(log_path)
            if args.follow and sys.stdout.isatty():
                print("\033[2J\033[H", end="")
            print(
                render(
                    log_path,
                    summary,
                    record,
                    record_error=record_error,
                    ceiling_minutes=args.ceiling_minutes,
                )
            )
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
