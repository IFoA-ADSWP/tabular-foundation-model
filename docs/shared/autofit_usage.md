# Autofit usage guidance — what the plugin is for

> **Status:** current — guidance, 2026-12-04. No runs, no verdicts.

**Question.** What should this project use the Prior Labs Autofit plugin for, and what must it not
be used for? **Answer.** Hypothesis generation and triage. It is not an evidence source, and no
number from it belongs in a report.

## What it is

Autofit runs one loop on **one CSV with one target**: set up the problem and locked folds, score a
plain TabPFN baseline, add a set of known-good configurations, then an LLM agent proposes one
feature or preprocessing change at a time, scores it, keeps the best, and ensembles the survivors.
It ships as a Claude Code plugin, a CLI, a Python package and an MCP server.

Its scorer is **TabPFN-4 through the Prior Labs API** (`v4_default`), so every experiment uploads
rows and is metered. A local adapter can replace the Claude Code agent process with
`opencode run`; it changes only the agent loop, not the scorer. That adapter lives outside this
repository and is not part of the evidence pipeline.

## What it cannot do

| Limitation | Consequence |
| --- | --- |
| No committed captures or run ids | A run cannot be cited in `docs/`; the citation check has nothing to accept |
| Scores TabPFN-4, not `v3_default`/`v3.5_default` | Its numbers cannot sit beside a repo verdict as one table |
| One seed per experiment, one score | No interval; the run-to-run spread is unknown |
| Compares only against plain TabPFN | It cannot answer a GLM, GBDT or actuarial-baseline question |
| No exposure offset | Frequency targets cannot be modelled as rates |
| Regression metrics are RMSE/MAE/R2 only | Poisson deviance needs a custom metric file; not native |
| Cannot fine-tune weights | The fine-tuning lane is a different tool and a different era |
| Only adds features and complexity | It cannot support a parsimony claim or a deployment decision |

## The three legitimate uses

1. **Feature-idea generator.** Harvest the experiment diffs — each is a `train.py` plus a one-line
   description — and test the ideas in the repository's own `v3.5` harness. The agent proposes;
   the repo's folds and statistics decide.
2. **Data-quality scout.** The loop has to inspect the data to design experiments, so it can surface
   columns that encode the outcome or the observation window. Verify every flag against the
   committed CSV before it becomes a statement; the plugin's claim is a lead, not a finding.
3. **Headroom screen.** Before a benchmark or fine-tuning campaign on a new table, run a small
   budget against the session's own baseline. No movement is a cheap reason not to invest.

## Where it fits in this project

Tiers are judgements about fit for the three uses above, not about the scientific interest of the
task. Dataset facts, licences and leak exclusions are owned by [`data/README.md`](../../data/README.md);
verdicts by [`FINETUNING_RESULTS_MATRIX.md`](FINETUNING_RESULTS_MATRIX.md).

### Tier A — a good fit

| Task | Dataset and target | Why |
| --- | --- | --- |
| Claim occurrence | `coil2000`, `CARAVAN` | High-dimensional survey data; semantic aggregates are plausible |
| Claim occurrence | `bemtl16`, liability-claim indicator | Clean leak state; interpretable columns; real headroom |
| Severity | `freMTPL2sev`, `log(ClaimAmount)` | RMSE is native; the two-part structure is an open question |
| Zero-inflated amount | `bemtl97`, `log1p(amount)` | The repo already records that the mean is hard to beat |

### Tier B — a fit with a stated limitation

| Task | Dataset and target | Limitation |
| --- | --- | --- |
| Claim occurrence | `norauto`, claim indicator | Six coarse columns; a small idea space |
| Regression breadth | `ausautoBI8999`, `AggClaim` | Undocumented source; sparse injury fields |
| Frequency | `freMTPL2freq`, `ClaimNb` | No offset and no native deviance; large uploads |
| Frequency | `spanish_motor_freq`, `N_claims_year` | Same as above, plus an unverified licence (#737) — do not upload |

### Tier C — do not use it

| Task | Reason |
| --- | --- |
| The canonical classification verdicts | Settled and near ceiling |
| The datasets already screened here | No feature beat the base |
| Any Spanish motor target | Licence unresolved (#737) |
| Fine-tuning | Different tool, local weights, different era |
| Deployment or parsimony | It only adds complexity and exports a pickle |

## Protocol for a run

1. Use the **strongest available agent model**; a weak model makes a null ambiguous between "no
   lift" and "no ideas".
2. Budget **5–10 experiments**, five folds, a fixed working directory **outside the repository**,
   and a cost cap.
3. Give the agent units, collection process and what the target means; withhold nothing that a
   pricing team would know.
4. Harvest the diffs. Reject anything leaky, dataset-specific, or not portable as pandas.
5. Re-test the survivors in the repository harness, on its folds, at its model version.
6. Write an **exploratory note**, not a verdict, and record the agent model and budget.

## Evidence rules

- A number from a run is not evidence until its capture is committed. None is.
- Never place a TabPFN-4 result beside a `v3`/`v3.5` result as one table; the version panel rule
  applies.
- A scout flag is verified against the data before it is written down. The `DJIA`/`allcause` flags
  in that dataset were confirmed that way, from the CSV and the committed D2 export, not from the
  agent's description.
- The plugin's report is an audit trail of the tool's work, not a project result.

## Relation to the tools we already have

- **D2 importance** attributes a fitted model; Autofit does not.
- **D5** tests a mechanism on `eudirectlapse`; Autofit cannot.
- **The fine-tuning harness** changes weights; Autofit cannot.
- **AutoTabPFN / post-hoc ensembles** are the local, no-agent way to ensemble; Autofit's ensemble is
  a convenience, not a new capability.
- **`tabpfn-client`** can reuse the same Prior Labs token for a plain script, without the agent.

## Decision

Keep Autofit as a **sandbox instrument**: a feature-idea generator, a data-quality scout and a
headroom screen. It owns no result and no report. When a scout produces a lead, the repository's
own harness turns it into evidence — or discards it.
