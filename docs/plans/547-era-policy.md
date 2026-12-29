# Plan — state the permitted claim eras in AGENTS.md (#547)

**Status:** implemented — 2026-12-27. **Scope:** documentation only; no code, runs or evidence change.

## What

Record the rule the 2026-11-21 decision on #547 adopted — **one claim, one era, stated** — where
agents read it:

- `AGENTS.md`, "Version pinning is load-bearing": state the three model lines current verdicts
  are split across (`v3_default` / `tabpfn-client` 0.3.3 for canonical classification,
  `v3.5_default` / 0.6.0 for the regression/count and re-test tiers, `v4_default` / 0.11.4 for
  four regression cells), and that a claim may stand on another era when its document states
  the era it was measured with (the zero-inflation study records 0.5.3); eras are never mixed
  within a claim.
- `requirements.txt`: the inline comment on `tabpfn-client==0.3.3` stops claiming *every*
  benchmark verdict is stamped to 0.3.3; the pin itself is unchanged.

## Why

The decision on #547 (2026-11-21) settled that the zero-inflation claim may stand on
`tabpfn-client` 0.5.3, era-stamped, and named three edits it implied. Two already landed with
the zero-inflation study (#735, after #189's branch was not merged): `docs/REPORT_REGISTRY.md`
and `docs/experiments/zero-inflation/` record 0.5.3, and the `requirements.txt` pin stays
0.3.3. The `AGENTS.md` wording still named only 0.3.3 as the stamped era, implying any other
era disqualifies a claim.

## Verification

- `./scripts/check.sh doclinks` and `./scripts/check.sh docstatus` pass.
- `git diff` touches `AGENTS.md`, `requirements.txt`, `CHANGELOG.md`, this plan and the plans index only.
