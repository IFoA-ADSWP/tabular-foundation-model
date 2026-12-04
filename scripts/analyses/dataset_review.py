#!/usr/bin/env python3
"""Generate the dataset review tables, or check the committed copies (#772).

The review is descriptive. It computes rows, missingness, duplicates, constant columns and the
target's balance or scale from the committed CSVs, and one generic data-quality rule for binary
targets: a single value of one column covering at least 10% of the rows with a 0% or 100% target
rate. That rule recovers sibling-target leaks and temporal proxies without a bespoke check per
dataset.

It quotes no verdict: the fine-tuning results matrix and the frontier evidence own those.

Usage:
    python scripts/analyses/dataset_review.py
    python scripts/analyses/dataset_review.py --check
"""
from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
RAW = REPO / "data" / "raw"
CSV_OUT = REPO / "docs" / "analyses" / "data" / "dataset_review.csv"
DOC = REPO / "docs" / "shared" / "DATASET_REVIEW.md"

BEGIN = "<!-- BEGIN GENERATED: dataset-review -->"
END = "<!-- END GENERATED: dataset-review -->"
SEPARATOR_MASS = 0.10
MAX_SEPARATORS = 4

# One entry per dataset-target pair the programme has used. `licence` quotes data/README.md;
# `owner` names the document that owns the verdict, where one exists. `subset` and `divisor`
# describe the modelled rows; `display` names the target the task actually models.
REGISTRY = [
    # Classification — lapse
    dict(stem="eudirectlapse", label="EU Direct Lapse", family="Lapse", target="lapse",
         kind="binary", display="lapse", source="CASdatasets (CRAN)",
         licence="GPL (>= 2), package-level", owner="frontier §14.10; D5"),
    dict(stem="coil2000", label="COIL 2000 (NL)", family="Lapse", target="CARAVAN",
         kind="binary", display="CARAVAN", source="OpenML 298",
         licence="per OpenML; not verified here", owner="frontier §14"),
    dict(stem="uslapseagent", label="US Lapse Agent", family="Lapse", target="surrender",
         kind="binary", display="surrender", source="in-tree, undocumented",
         licence="unverified", owner="frontier §14.11; Phase 2 anchor"),
    dict(stem="spanish_motor_lapse", label="Spanish Motor Lapse", family="Lapse", target="LapseB",
         kind="binary", display="LapseB", source="colleague upload",
         licence="unverified (#737)", owner="frontier §14.10"),
    # Classification — claim occurrence / take-up
    dict(stem="ausprivauto0405", label="Aus. Vehicle (AU)", family="Claim occurrence", target="ClaimOcc",
         kind="binary", display="ClaimOcc", source="CASdatasets mirror",
         licence="GPL (>= 2), package-level", owner="frontier §14"),
    dict(stem="freMTPL2freq_binary", label="freMTPL2 Binary (FR)", family="Claim occurrence",
         target="ClaimIndicator", kind="binary", display="ClaimIndicator",
         source="derived from freMTPL2freq", licence="inherits freMTPL2freq", owner="frontier §14"),
    dict(stem="norauto", label="Norauto (FR)", family="Claim occurrence", target="NbClaim",
         kind="binary", display="NbClaim > 0", source="in-tree, undocumented",
         licence="unverified", owner="frontier §19"),
    dict(stem="bemtl97", label="beMTPL97 (BE)", family="Claim occurrence", target="claim",
         kind="binary", display="claim", source="in-tree, undocumented",
         licence="unverified", owner="frontier §20"),
    dict(stem="bemtl16", label="beMTPL16 (BE)", family="Claim occurrence",
         target="number_of_liability_claims", kind="binary", display="number_of_liability_claims > 0",
         source="in-tree, undocumented", licence="unverified", owner="frontier §21"),
    # Frequency
    dict(stem="freMTPL2freq", label="freMTPL2 Frequency (FR)", family="Frequency", target="ClaimNb",
         kind="count", display="ClaimNb", source="CASdatasets (CRAN)",
         licence="GPL (>= 2), package-level", owner="frontier §14.8; fair test"),
    dict(stem="spanish_motor_freq", label="Spanish Motor Frequency", family="Frequency",
         target="N_claims_year", kind="count", display="N_claims_year",
         source="colleague upload", licence="unverified (#737)", owner="fair test"),
    # Severity
    dict(stem="freMTPL2sev", label="freMTPL2 Severity (FR)", family="Severity", target="ClaimAmount",
         kind="continuous", display="ClaimAmount (per claim)", source="CASdatasets (CRAN)",
         licence="GPL (>= 2), package-level", owner="fair test"),
    dict(stem="spanish_motor_severity", label="Spanish Motor Severity", family="Severity",
         target="Cost_claims_year", subset="Cost_claims_year > 0",
         kind="continuous", display="Cost_claims_year (claiming policies)", source="colleague upload",
         licence="unverified (#737)", owner="fair test"),
    # Other regression targets
    dict(stem="ausprivauto0405", label="Aus. Vehicle (AU)", family="Regression", target="VehValue",
         kind="continuous", display="VehValue", source="CASdatasets mirror",
         licence="GPL (>= 2), package-level", owner="frontier regression"),
    dict(stem="coil2000", label="COIL 2000 (NL)", family="Regression", target="MINKGEM",
         kind="continuous", display="MINKGEM", source="OpenML 298",
         licence="per OpenML; not verified here", owner="frontier regression"),
    dict(stem="freMTPL2freq_binary", label="freMTPL2 Binary (FR)", family="Regression", target="Density",
         kind="continuous", display="Density", source="derived from freMTPL2freq",
         licence="inherits freMTPL2freq", owner="frontier regression"),
    dict(stem="eudirectlapse", label="EU Direct Lapse", family="Regression", target="prem_pure",
         kind="continuous", display="prem_pure", source="CASdatasets (CRAN)",
         licence="GPL (>= 2), package-level", owner="regression benchmark"),
    dict(stem="bemtl97", label="beMTPL97 (BE)", family="Regression", target="amount",
         kind="continuous", display="log1p(amount)", source="in-tree, undocumented",
         licence="unverified", owner="frontier §22"),
    dict(stem="ausautoBI8999", label="Aus. Auto BI (AU)", family="Regression", target="AggClaim",
         kind="continuous", display="AggClaim", source="in-tree, undocumented",
         licence="unverified", owner="frontier regression"),
]

FAMILY_ORDER = ["Lapse", "Claim occurrence", "Frequency", "Severity", "Regression"]


def _target(entry: dict, frame: pd.DataFrame) -> pd.Series:
    values = frame[entry["target"]]
    if entry.get("divisor"):
        values = pd.to_numeric(values, errors="coerce") / pd.to_numeric(
            frame[entry["divisor"]], errors="coerce"
        )
    if entry["display"].endswith("> 0"):
        values = (pd.to_numeric(values, errors="coerce") > 0).astype(int)
    if entry["display"].startswith("log1p"):
        values = np.log1p(pd.to_numeric(values, errors="coerce"))
    if entry["kind"] == "binary":
        return values.astype(int)
    return pd.to_numeric(values, errors="coerce")


def _summary(values: pd.Series, kind: str) -> str:
    values = values.dropna()
    if kind == "binary":
        return f"{values.mean():.1%} positive (n={len(values):,})"
    if kind == "count":
        return f"mean {values.mean():.3g}, {(values == 0).mean():.0%} zero"
    q1, median, q3 = values.quantile([0.25, 0.5, 0.75])
    zero = f"; {(values == 0).mean():.0%} zero" if (values == 0).mean() > 0.05 else ""
    return f"median {median:.3g} (IQR {q1:.3g}-{q3:.3g}){zero}"


def _separators(frame: pd.DataFrame, target: pd.Series) -> list[str]:
    """Values of one column covering >= 10% of rows with an all-0 or all-1 target rate."""
    found: list[tuple[float, str]] = []
    n = len(frame)
    for column in frame.columns:
        series = frame[column]
        if series.nunique(dropna=False) > 60:
            continue
        grouped = pd.DataFrame({"v": series, "y": target}).groupby("v", dropna=False)["y"]
        sizes, rates = grouped.size(), grouped.mean()
        for value, size in sizes.items():
            if size / n < SEPARATOR_MASS:
                continue
            rate = rates.loc[value]
            if rate in (0.0, 1.0):
                label = str(value).replace("|", "/")
                found.append((size / n, f"{column}={label} -> {rate:.0%} (n={size:,})"))
    found.sort(reverse=True)
    return [text for _, text in found[:MAX_SEPARATORS]]


def build() -> tuple[list[dict], list[dict]]:
    frames: dict[str, pd.DataFrame] = {}
    rows: list[dict] = []
    flags: list[dict] = []
    for entry in REGISTRY:
        stem = entry["stem"]
        if stem not in frames:
            frames[stem] = pd.read_csv(RAW / f"{stem}.csv", low_memory=False)
        base = frames[stem]
        frame = base.query(entry["subset"]).copy() if entry.get("subset") else base
        target = _target(entry, frame)
        rows.append({
            "dataset": entry["label"],
            "file": f"{stem}.csv",
            "task": entry["family"],
            "target": entry["display"],
            "kind": entry["kind"],
            "rows": len(frame),
            "columns": frame.shape[1],
            "target_summary": _summary(target, entry["kind"]),
            "missing_cells": int(frame.isna().sum().sum()),
            "duplicate_rows": int(frame.duplicated().sum()),
            "constant_columns": ";".join(
                c for c in frame.columns if frame[c].nunique(dropna=False) <= 1
            ),
            "source": entry["source"],
            "licence": entry["licence"],
            "verdict_owner": entry["owner"],
        })
        if entry["kind"] == "binary":
            for text in _separators(frame.drop(columns=[entry["target"]], errors="ignore"), target):
                flags.append({
                    "dataset": entry["label"], "file": f"{stem}.csv",
                    "target": entry["display"], "flag": text,
                })
    return rows, flags


def _table(rows: list[dict]) -> str:
    lines = [
        "| Task | Dataset | Target | Rows | Cols | Target summary | Missing cells | Duplicate rows | Licence |",
        "| --- | --- | --- | ---: | ---: | --- | ---: | ---: | --- |",
    ]
    for row in sorted(rows, key=lambda r: (FAMILY_ORDER.index(r["task"]), r["dataset"], r["target"])):
        lines.append(
            f"| {row['task']} | {row['dataset']} | `{row['target']}` | {row['rows']:,} | "
            f"{row['columns']} | {row['target_summary']} | {row['missing_cells']:,} | "
            f"{row['duplicate_rows']:,} | {row['licence']} |"
        )
    return "\n".join(lines)


def _flags_table(flags: list[dict]) -> str:
    if not flags:
        return "_No separator flags at the stated rule._"
    lines = [
        "| Dataset | Target | Single-value group (>= 10% of rows, target rate 0% or 100%) |",
        "| --- | --- | --- |",
    ]
    for flag in flags:
        lines.append(f"| {flag['dataset']} | `{flag['target']}` | {flag['flag']} |")
    return "\n".join(lines)


def render_body(rows: list[dict], flags: list[dict]) -> str:
    return (
        f"{BEGIN}\n\n### Table 1 — dataset and task inventory\n\n{_table(rows)}\n\n"
        f"### Table 2 — single-value separator flags\n\n"
        f"Rule: one value of one column covers at least 10% of the rows and its target rate is "
        f"0% or 100%. Descriptive only; the owning dataset decides what it means.\n\n"
        f"{_flags_table(flags)}\n\n{END}"
    )


def csv_text(rows: list[dict]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def main(argv: list[str]) -> int:
    check = "--check" in argv
    rows, flags = build()
    body = render_body(rows, flags)
    table_csv = csv_text(rows)

    if check:
        doc = DOC.read_text()
        if BEGIN not in doc or END not in doc:
            print(f"{DOC}: generated markers missing", file=sys.stderr)
            return 1
        committed = doc.split(BEGIN, 1)[1].split(END, 1)[0]
        expected = body.split(BEGIN, 1)[1].split(END, 1)[0]
        ok = True
        if committed.strip() != expected.strip():
            print(f"{DOC}: generated tables have drifted; re-run the script", file=sys.stderr)
            ok = False
        if CSV_OUT.read_text() != table_csv:
            print(f"{CSV_OUT}: table has drifted; re-run the script", file=sys.stderr)
            ok = False
        if ok:
            print("dataset review: tables match")
        return 0 if ok else 1

    CSV_OUT.parent.mkdir(parents=True, exist_ok=True)
    CSV_OUT.write_text(table_csv)
    doc = DOC.read_text()
    if BEGIN in doc and END in doc:
        head, rest = doc.split(BEGIN, 1)
        _, tail = rest.split(END, 1)
        doc = head + body + tail
    else:
        doc = doc.rstrip() + "\n\n" + body + "\n"
    DOC.write_text(doc)
    print(f"{DOC}: tables written; {CSV_OUT.name} written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
