"""The applicability gates give the same answer in evaluation and in serving.

Evaluation reads `features.csv`; serving builds features with `model_runner.code_features`
from the submission and its run record. A gate that reads a block only one of them fills
(the dataset's `tests.*` and `runtime.*` blocks, for example) rules classes out in one and
not in the other, and evaluated precision stops being what students get
(docs/PARALLEL_WORK_PLAN.md, F1). These tests pin that every gate, served or candidate,
reads only blocks the served path fills.
"""
import csv
import json
from functools import lru_cache
from pathlib import Path

import pytest

from backend.app.analysis.model_runner import code_features
from backend.app.diagnosis.applicability import ruled_out
from backend.app.diagnosis.xgb_classifier import DEFAULT_MODELS_DIR

DATASET = Path(DEFAULT_MODELS_DIR).parent
FIXTURE = Path(__file__).parent / "fixtures" / "cpp_recovery_run_records.json"
SOURCE = """#include <iostream>
int f(int n) { if (n <= 0) return 0; return n + f(n - 1); }
int main() { int a[5] = {0}; int n; std::cin >> n; for (int i = 0; i <= n; i++) a[i % 5] += i;
  if (n = 3) std::cout << f(n) << std::endl; return 0; }
"""


@lru_cache(maxsize=1)
def served_blocks() -> frozenset[str]:
    """Feature blocks the served path fills for a compiled, failing C++ program."""
    record = next(iter(json.loads(FIXTURE.read_text(encoding="utf-8")).values()))
    features = code_features(SOURCE, "cpp", {"compile_warnings": ""}, record)
    return frozenset(name.partition(".")[0] for name, value in features.items() if value is not None)


def _rows():
    def num(v):
        return None if v in ("", "nan", "NaN") else float(v)
    with (DATASET / "features" / "features.csv").open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            yield row["row_id"], {k: num(v) for k, v in row.items() if "." in k}


def test_the_served_path_fills_the_blocks_the_gates_are_allowed_to_read():
    blocks = served_blocks()
    assert {"evidence", "repair", "semantics", "static", "warnings"} <= blocks
    # The dataset's own execution blocks are not built at serving time.
    assert not blocks & {"tests", "runtime"}


@pytest.mark.parametrize("execution_gates", [False, True], ids=["served", "candidate"])
def test_gates_agree_between_features_csv_and_the_served_blocks(execution_gates):
    blocks = served_blocks()
    checked, disagree = 0, []
    for row_id, feats in _rows():
        served = {k: v for k, v in feats.items() if k.partition(".")[0] in blocks}
        if ruled_out(feats, execution_gates) != ruled_out(served, execution_gates):
            disagree.append(row_id)
        checked += 1
    assert checked >= 600
    assert disagree == [], f"{len(disagree)} rows disagree, e.g. {disagree[:5]}"


def test_served_gates_never_rule_out_array_bounds_or_base_case_from_execution_evidence():
    # Everything observed and nothing shown: only the candidate gates may rule these out.
    quiet = {"static.loop_count": 1, "static.array_decl_count": 1, "semantics.recursion": 1,
             "semantics.base_case": 1, "semantics.index_is_bound": 0, "semantics.idx_plus1": 0,
             "semantics.idx_minus1": 0, "warnings.array_bounds": 0, "warnings.infinite_recursion": 0,
             "evidence.ff_crash": 0, "evidence.fr_crash": 0, "evidence.ff_timeout": 0,
             "evidence.fr_timeout": 0, "evidence.sa_avail": 1, "evidence.sa_oob": 0, "evidence.sa_so": 0}
    assert not {"CPP_ARRAY_BOUNDS", "CPP_MISSING_BASE_CASE"} & set(ruled_out(quiet))
    assert {"CPP_ARRAY_BOUNDS", "CPP_MISSING_BASE_CASE"} <= set(ruled_out(quiet, execution_gates=True))


def test_candidate_gates_stay_silent_when_the_run_was_not_observed():
    structure = {"static.loop_count": 1, "static.array_decl_count": 1, "semantics.recursion": 1,
                 "semantics.base_case": 1, "semantics.index_is_bound": 0}
    assert not {"CPP_ARRAY_BOUNDS", "CPP_MISSING_BASE_CASE"} & set(ruled_out(structure, execution_gates=True))
