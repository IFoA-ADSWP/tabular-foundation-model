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

## Verification

- `.venv/bin/pytest tests/test_reemit_captures.py -q` — 19 passed.
- New tests cover a mid-emit box (asserts no `reboot instance` call), an idle box with a visible
  marker (still reboots), and the no-marker path asserting a reboot.
- `.venv/bin/pytest tests/ -q --ignore=tests/test_check_script.py` — 1073 passed, 4 skipped.
- `./scripts/check.sh` ruff, shellcheck, evidence, doclinks, docstatus, citation and verdict pass.
- Full `./scripts/check.sh` in a bootstrapped worktree hits the pre-existing
  `tests/test_check_script.py` `.venv/bin`-shadows-`PATH` loop; filed separately against #747 and
  unrelated to this change.

## Out of scope

No change to the launch path, the onstart payload, capture verification, or the reboot fallback.
