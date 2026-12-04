"""scripts/class_balance_report.py on a tiny dataset and on the merged data."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]

import class_balance_report as CBR  # noqa: E402


def _write(ds: Path, rows: list[dict]) -> None:
    (ds / "annotations").mkdir(parents=True)
    (ds / "splits").mkdir()
    (ds / "annotations" / "labels.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (ds / "splits" / "splits.csv").write_text(
        "row_id,problem_id,cluster_id,split\n" + "".join(f"{r['row_id']},p,p,train\n" for r in rows), encoding="utf-8")


def test_ratios_count_real_and_realistic_separately(tmp_path):
    rows = [{"row_id": f"pg-{i}", "dataset_source": "PROGPEDIA", "label": "CPP_OTHER_ERROR", "label_status": "agent_consensus"}
            for i in range(10)]
    rows += [{"row_id": "pg-a", "dataset_source": "PROGPEDIA", "label": "CPP_OFF_BY_ONE", "label_status": "agent_consensus"},
             {"row_id": "cnx-fp-x", "dataset_source": "CODENET", "label": "CPP_OFF_BY_ONE", "label_status": "repair_verified",
              "label_source": "repair_verified"},
             {"row_id": "stu-lp-1", "dataset_source": "SYNTHETIC", "label": "CPP_OFF_BY_ONE", "label_source": "synthetic"},
             {"row_id": "mut-1", "dataset_source": "SYNTHETIC", "label": "CPP_OFF_BY_ONE", "label_source": "synthetic"}]
    _write(tmp_path, rows)
    rep = CBR.report(tmp_path, "train", 5.0)
    obo = next(r for r in rep["classes"] if r["class"] == "CPP_OFF_BY_ONE")
    assert (obo["real_labelled"], obo["real_verified"], obo["realistic_synthetic"], obo["other_synthetic"]) == (1, 1, 1, 1)
    assert obo["ratio_real"] == 5.0 and round(obo["ratio_with_realistic"], 2) == 3.33
    assert rep["target_met_real"] is False          # classes with no rows at all are infinitely short


def test_report_runs_on_the_merged_data():
    rep = CBR.report()
    assert rep["other_error_real"] > 0 and len(rep["classes"]) >= 10
