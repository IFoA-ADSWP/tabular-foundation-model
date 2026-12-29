# Plan — make review a recorded convention, and clear the five-PR review debt (#463)

**Status:** implemented — 2026-12-27. **Scope:** process documentation and a retrospective review pass; no code or evidence change.

## What

- `.github/PULL_REQUEST_TEMPLATE.md`: align the review checklist line with the convention (review
  outcome recorded in a PR comment or the body; drop "or the review is the PR itself").
- `AGENTS.md` "Review": state plainly that review is a convention rather than a GitHub gate
  (`main` branch protection requires the eight CI checks and an up-to-date branch, but
  `required_approving_review_count` is 0), and define what makes it checkable: before merge the
  PR carries a fresh-context review of the diff against the plan and `CODING_STANDARDS.md`,
  stating either "reviewed, no findings" or each finding plus whether it is fixed or filed as an
  issue; findings are filed as issues; a pass over a merged change records its outcome on #463.
- Five-PR review-debt pass: fresh-context reviews of the merged PRs #451, #452, #454, #455 and
  #456 (the 2026-11-06 PRs merged on green CI alone), with the outcome recorded on each PR and
  summarised on #463. Findings become issues rather than silent fixes on `main`.

## Why

#463 names a standing instruction everyone including the agent bypassed, and an unenforced rule
that reads like a control. The maintainer chose (2026-12-27) the convention route over requiring
an approving review.

## Verification

- `./scripts/check.sh doclinks`, `docstatus`, `evidence` pass.
- The five review outcomes are recorded as PR comments and in a #463 comment; any findings are
  linked as issues.
