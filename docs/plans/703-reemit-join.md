# Plan — a re-emit joins an emission already in progress

**Status:** Current — implemented with this change, 2026-12-14.
**Origin:** #703. A restarted re-emit rebooted a box that was already mid-pass, replaying 79
chunks already held (~53 minutes, ~$0.37).

## What was wrong

`reemit_captures.sh` had one trigger: reboot the kept instance so its onstart re-runs the re-emit
guard. The box has no exec channel (SSH is refused and `vastai execute` is narrow), so a reboot was
the only reliable trigger when the path was written. It is the wrong choice when this launch is
already emitting: the reboot rewinds the emitter to chunk 1 and spends the transfer budget on
duplicates.

## The fix

Before rebooting, the pre-flight tail is inspected for two markers from the latest boot block:
a `########## REEMIT: N sealed` line (the only place N is learnable) and an
`EMIT`/`__ARTIFACTS_INFO__` marker. When both are present, the driver probes the tail twice and
compares a content checksum:

- **Window advancing** — join the emission: `EXPECTED` is set from the sealed count, the poll loop
  merges and verifies the chunks already on the wire, and no reboot is issued.
- **Window idle or marker absent** — reboot exactly as before.

`mock_vastai.sh` models a boot marker that advances on reboot only (`base + reboots`) and caches
each boot's emission so an idle mock box has a stable tail; `MOCK_MID_EMIT=1` models an advancing
one. The boot-marker model is what keeps the content probe from treating readonly marker stamps or
gzip headers as an advancing emission.

**Keeping the marker in the tail (#703 review fix).** The original `REEMIT: N sealed` line and
`EMIT` marker are printed once at the head, so on a real ~150k-line pass they scroll out of the
8,000-line tail after a few chunks. `reemit_on_box.sh` now passes `TFM_REEMIT_SEALED` and
`TFM_REEMIT_STAMP` to `emit_artifacts.sh`, which re-prints the `REEMIT`/`EMIT` markers plus the
`__ARTIFACTS_INFO__` declaration before every chunk. A restarted driver therefore sees them in the
tail throughout the pass, and `EXPECTED` stays set from the pre-flight join even if they later
scroll away. A pre-heartbeat box whose original header already scrolled out cannot be joined
because the log API only serves a tail, so it still reboots as before.

## Verification

- `.venv/bin/pytest tests/test_reemit_captures.py -q` — 23 passed.
- New tests cover a mid-emit box (asserts no `reboot instance` call), an idle box with a visible
  marker (still reboots), the no-marker path asserting a reboot, markers scrolling out after the
  pre-flight, a >64 KB log block, repeated heartbeat markers with the original head gone, and the
  box-side repeated markers/info per chunk.
- `.venv/bin/pytest tests/ -q --ignore=tests/test_check_script.py` — 1073 passed, 4 skipped.
- `./scripts/check.sh` ruff, shellcheck, evidence, doclinks, docstatus, citation and verdict pass.
- Full `./scripts/check.sh` in a bootstrapped worktree hits the pre-existing
  `tests/test_check_script.py` `.venv/bin`-shadows-`PATH` loop; filed separately against #747 and
  unrelated to this change.

## Out of scope

No change to the launch path, the onstart payload, capture verification, or the reboot fallback.
