"""Count how often each rule stage is right, split by where the row's label came from.

`RULE_STAGE_PRECISION` in `backend/app/diagnosis/xgb_classifier.py` pools every row, and most of
its rows are synthetic, so the confidence a teacher sees for a rule decision mostly says how the
rule does on generated programs (docs/PARALLEL_WORK_PLAN.md, F6). This script recounts each
stage on training-side rows (train and dev_gold, never the held-out split) in three groups:

- real:      real student code with a human or agent-consensus label (the harness's "real");
- verified:  real code labelled by an execution-verified repair (label_source repair_verified);
- synthetic: generated programs (dataset_source SYNTHETIC).

A stage "fires" on a row when `staged_rule_override` names a class for it, whatever the
classifier says (the same counting as `RULE_STAGE_PRECISION`). Narrow repairs need the cached
second-set evidence (`cache/counterfactual/evidence_extra.jsonl`, untracked); without it the
narrow stage cannot fire and the script says so.

    python scripts/count_rule_stage_precision.py [--run-records PATH] [--json OUT]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.diagnosis.xgb_classifier import staged_rule_override  # noqa: E402

DS = ROOT / "data" / "misconception_dataset"
GROUPS = ("real", "verified", "synthetic")
SPLITS = ("train", "dev_gold")


def provenance(label_row: dict) -> str:
    if label_row.get("dataset_source") == "SYNTHETIC":
        return "synthetic"
    if label_row.get("label_source") == "repair_verified":
        return "verified"
    return "real"


def load_run_records(path: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    if path.exists():
        for line in path.open(encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                if r.get("cf_extra") is not None:
                    out[r["row_id"]] = {"cf_narrow": r["cf_extra"]}
    return out


def count(run_records: dict[str, dict]) -> dict[str, dict[str, list[int]]]:
    labels = {}
    for line in (DS / "annotations" / "labels.jsonl").open(encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            labels[r["row_id"]] = r
    with (DS / "splits" / "splits.csv").open(encoding="utf-8", newline="") as fh:
        split = {r["row_id"]: r["split"] for r in csv.DictReader(fh)}

    def num(v: str) -> float | None:
        return None if v in ("", "nan", "NaN") else float(v)

    tally: dict[str, dict[str, list[int]]] = defaultdict(lambda: {g: [0, 0] for g in GROUPS})
    with (DS / "features" / "features.csv").open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            rid = row["row_id"]
            if split.get(rid) not in SPLITS or rid not in labels:
                continue
            features = {k: num(v) for k, v in row.items() if "." in k}
            hit = staged_rule_override(features, run_records.get(rid))
            if hit is None:
                continue
            label, stage = hit
            cell = tally[stage][provenance(labels[rid])]
            cell[0] += int(label == labels[rid]["label"])
            cell[1] += 1
    return {stage: dict(groups) for stage, groups in tally.items()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-records", type=Path, default=DS / "cache" / "counterfactual" / "evidence_extra.jsonl")
    ap.add_argument("--json", type=Path, help="also write the counts here")
    args = ap.parse_args()
    records = load_run_records(args.run_records)
    if not records:
        print(f"note: no narrow-repair records at {args.run_records}; the narrow_repair stage cannot fire")
    counts = count(records)
    print(f"{'stage':<14}" + "".join(f"{g:>14}" for g in GROUPS) + f"{'pooled':>14}")
    for stage in ("class_rule", "repair", "narrow_repair"):
        cells = counts.get(stage, {g: [0, 0] for g in GROUPS})
        pooled = [sum(cells[g][0] for g in GROUPS), sum(cells[g][1] for g in GROUPS)]
        print(f"{stage:<14}" + "".join(f"{f'{k}/{n}':>14}" for k, n in (cells[g] for g in GROUPS))
              + f"{f'{pooled[0]}/{pooled[1]}':>14}")
    if args.json:
        args.json.write_text(json.dumps(counts, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
