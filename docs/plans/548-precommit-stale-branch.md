# Plan — pre-commit hook usable on a stale branch (#548)

**Status:** Implemented with this change.
**Origin:** #548 (sibling of the #636 gate-resolution plan).

## What was already in place

The hook (`scripts/git-hooks/pre-commit.local`) already treats check.sh exit 2
("usage") as "this branch's check.sh does not know this check" and skips it with a
printed note, and it runs the evidence check with `EVIDENCE_PENDING=staged`. What
was missing: the merge-in-progress case, and any test pinning either half.

## The remaining gap

During an uncommitted merge of `origin/main`, everything main added under
`outputs/`/`results/` sits staged against the pre-merge HEAD, so staged-mode
evidence reports it as drift and the merge commit needs `EVIDENCE_CHANGE_OK=1` —
an escape meant for deliberate evidence changes, not merge artefacts (#548).

## The fix

In `staged` mode, when `MERGE_HEAD` exists, diff the index against `MERGE_HEAD`
instead of HEAD: paths whose staged content matches the incoming tree are the
merge itself, not drift; anything staged that differs from the incoming tree is
a genuine local change and still refused. Tests pin both halves: a stale
`check.sh` (no `citation`) lets an unrelated commit through with the skip named,
a merge commit goes through without the escape, and a genuine staged evidence
change is still refused.
