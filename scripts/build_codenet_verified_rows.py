"""Feature rows for the verified CodeNet bugs (`mine_codenet_verified.py`), built the merge's way.

    python scripts/build_codenet_verified_rows.py --cn-root G:/TraceLearn/Datasets_RAW/codenet_full/extract/Project_CodeNet

Each verified record becomes a CodeNet-lane row (as `ingest_codenet_labels.py` writes them) and
goes through the same steps as `merge_dataset.merge`: `normalize_row` on the resolved code, then
`execution_blocks` and `runner_warnings` from its run record, then `flatten_features`. Writes to
the git-ignored cache:

- `rows.jsonl`: the lane rows (label = the one class whose edit passes every test);
- `features.csv`: row_id, label, problem_id, then every feature, as measured;
- `features_ablated.csv`: the same rows with the proving class's repair counts set to 0 before the
  features are computed, so the row looks like the cases the served runtime hands the classifier
  (no single first-set edit passes everything; `repair_override` does not fire).

These rows are training material for the out-of-fold harness (`extra_rows`); they are never scored.
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from scripts.merge_dataset import flatten_features  # noqa: E402
from tracelearn_features.execution import execution_blocks  # noqa: E402
from tracelearn_features.normalize import normalize_row, runner_warnings  # noqa: E402
from tracelearn_features.schema import feature_names  # noqa: E402

DS = ROOT / "data" / "misconception_dataset"
OUT = DS / "cache" / "codenet_verified"


def lane_row(rec: dict) -> dict:
    if rec.get("problem_id"):
        # An in-domain learned mutant (scripts/learned_mutants.py): its own problem and source.
        full = rec["problem_id"]
        src = full.split("-")[1]
        return {
            "row_id": rec["row_id"], "dataset_source": "LEARNED_MUTANT", "source_record_id": rec["row_id"],
            "source_code_path": None, "submission_id": None, "problem_id": full, "problem_cluster": None,
            "language": "cpp", "label": rec["verified_class"], "label_source": "learned_mutation",
            "label_confidence": 0.9, "label_status": "real_fix_pattern_replayed", "secondary_labels": [],
            "verdict": None, "verified_by_execution": True,
            "audit": {"key": "learned_mutant", "template": rec.get("template"), "pipeline": "scripts/learned_mutants.py"},
            "meta": {}, "static": None, "warnings": None, "runtime": None, "tests": None, "cpg": None,
            "context": {"source": src, "problem": full.split("-", 2)[2]},
            "test_source": "problem_tests", "evidence_vocab": "sandbox_runner",
            "taxonomy_version": "tl-cpp-v2", "schema_version": "1.1",
        }
    pid = rec["problem"]
    return {
        "row_id": rec["row_id"], "dataset_source": "CODENET", "source_record_id": rec["source_record_id"],
        "source_code_path": rec["source_record_id"].split(":", 1)[1], "submission_id": None,
        "problem_id": f"tl-codenet-{pid}", "problem_cluster": f"tl-codenet-{pid}", "language": "cpp",
        "label": rec["verified_class"], "label_source": "execution_verified", "label_confidence": 0.9,
        "label_status": "single_edit_passes_all_tests", "secondary_labels": [],
        "verdict": rec.get("codenet_status"), "verified_by_execution": True,
        "audit": {"key": "codenet_verified", "rule": "exactly one class's first-set edit passes every derived test",
                  "pipeline": "scripts/mine_codenet_verified.py"},
        "meta": {"code_norm_md5": rec.get("sha")},
        "static": None, "warnings": None, "runtime": None, "tests": None, "cpg": None,
        "context": {"source": "codenet", "problem": pid},
        "test_source": "derived_consensus", "evidence_vocab": "sandbox_runner",
        "taxonomy_version": "tl-cpp-v2", "schema_version": "1.1",
    }


def ablate(rec: dict) -> dict:
    """The record with the proving class's edit counted as not found."""
    out = copy.deepcopy(rec)
    v = ((out.get("cf") or {}).get("classes") or {}).get(rec["verified_class"])
    if v is None:          # a class with no repair operators (CPP_OUTPUT_FORMAT): nothing to hide
        return out
    for k in ("fix_first", "fix_first_noreg", "fix_all"):
        v[k] = 0
    v["best_gain"] = 0.0
    return out


def build(row: dict, rec: dict, code: str) -> dict:
    row = normalize_row(row, code=code)
    for name, block in execution_blocks(rec).items():
        row[name] = block
    w = runner_warnings(rec, "cpp")
    if w is not None:
        row["warnings"] = w
    return row


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cn-root", type=Path, required=True)
    ap.add_argument("--src", type=Path, default=OUT / "evidence.jsonl",
                    help="run records with verified_class (default: the single-edit miner's)")
    ap.add_argument("--out-dir", type=Path, default=OUT)
    a = ap.parse_args()
    out = a.out_dir
    out.mkdir(parents=True, exist_ok=True)
    recs = [json.loads(line) for line in a.src.open(encoding="utf-8") if line.strip()]
    recs = [r for r in recs if r.get("verified_class")]
    rows, measured, ablated = [], [], []
    for rec in recs:
        if rec.get("code"):
            code = rec["code"]          # a learned mutant carries its own code
        else:
            rel = rec["source_record_id"].split(":", 1)[1]
            code = (a.cn_root / "data" / rel).read_text(encoding="utf-8", errors="replace")
        row = lane_row(rec)
        rows.append(row)
        measured.append(build(row, rec, code))
        ablated.append(build(row, ablate(rec), code))
    names = feature_names()
    with (out / "rows.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    for name, built in (("features.csv", measured), ("features_ablated.csv", ablated)):
        pid = {r["row_id"]: r["problem_id"] for r in built}
        with (out / name).open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["row_id", "label", "problem_id"] + names, lineterminator="\n")
            w.writeheader()
            for flat in flatten_features(built):
                w.writerow({**flat, "problem_id": pid[flat["row_id"]]})
    print(f"{len(rows)} verified rows -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
