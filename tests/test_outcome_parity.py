"""The `outcome` block is the same through the training path and through serving (R2, contract C4).

Training: a cached run record written before schema 1.5 gets its test profile from the problem's
tests (`build_outcome_features.profile_for`), then `execution_blocks`. Serving: the live worker writes
the profile itself (`counterfactual_evidence.evidence_for` -> `outcome_profile.test_profile`) and
`model_runner.code_features` reads the record. Both must give the same numbers.
"""
from __future__ import annotations

import csv
import gzip
import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_outcome_features import COLUMNS, profile_for  # noqa: E402
from outcome_profile import test_profile as profile_of  # noqa: E402

from backend.app.analysis.model_runner import code_features  # noqa: E402
from tracelearn_features.execution import execution_blocks  # noqa: E402

DS = ROOT / "data" / "misconception_dataset"
CACHE = DS / "cache" / "counterfactual" / "evidence.jsonl"
CANDIDATE = DS / "features" / "features_v15_candidate.csv"
SOURCE = ('#include <iostream>\nint main(){int n;std::cin>>n;long long s=0;for(int i=1;i<n;i++)s+=i;'
          'std::cout<<s<<std::endl;return 0;}\n')
TESTS = [{"input": "1\n", "output": "1\n"}, {"input": "3\n", "output": "6\n"}, {"input": "5\n", "output": "15\n"}]


def _record_without_profile() -> dict:
    def wrong(i, act, exp):
        return {"idx": i, "status": "wrong", "stdout_head": f"{act}\n",
                "diff": {"actual_tokens": 1, "expected_tokens": 1, "prefix_tokens": 0, "token_count_delta": 0,
                         "numeric_deltas": [act - exp], "all_deltas_pm1": abs(act - exp) == 1}}
    return {"row_id": "live", "compiled": True, "n_tests": 3,
            "tests": {"results": [wrong(0, 0, 1), wrong(1, 3, 6), wrong(2, 10, 15)]},
            "cf": {"first": 0, "classes": {"CPP_LOOP_BOUNDARY": {"n": 1, "compiled": 1, "fix_first": 1, "fix_first_noreg": 1,
                                                                 "fix_all": 1, "best_gain": 1.0, "ops": ["loop_cmp_<_to_<="]}}}}


def _served(record: dict) -> dict[str, float | None]:
    feats = code_features(SOURCE, "cpp", {"compile_warnings": ""}, record)
    return {c: feats.get(c) for c in COLUMNS}


def _same(a, b) -> bool:
    a = math.nan if a is None else float(a)
    b = math.nan if b is None else float(b)
    return (math.isnan(a) and math.isnan(b)) or abs(a - b) < 1e-9


def test_one_program_gives_the_same_outcome_block_in_training_and_serving():
    training = _record_without_profile()
    training["test_profile"] = profile_for(training, TESTS)
    trained = {f"outcome.{k}": v for k, v in execution_blocks(training)["outcome"].items()}

    live = _record_without_profile()
    live["test_profile"] = profile_of(TESTS)  # what evidence_for writes
    served = _served(live)

    assert trained, "the program fails tests, so the block is not empty"
    for c in COLUMNS:
        assert _same(trained.get(c), served[c]), (c, trained.get(c), served[c])
    assert served["outcome.fail_at_min"] == 1.0 and served["outcome.delta_grows_with_size"] == 1.0
    assert served["outcome.partial_site_loop_header"] == 1.0


def test_a_record_whose_tests_do_not_line_up_gets_no_profile():
    rec = _record_without_profile()
    assert profile_for(rec, TESTS[:2]) is None
    assert profile_for(rec, None) is None


def test_outcome_block_is_absent_from_the_served_model_until_a_candidate_wins():
    names = json.loads((DS / "models" / "metrics_v1.json").read_text(encoding="utf-8"))["execution"]["features"]
    assert not [n for n in names if n.startswith("outcome.")]


def _bank_tests() -> dict[str, list[dict]]:
    data = json.loads((ROOT / "data" / "cpp_diagnostics" / "problems.json").read_text(encoding="utf-8"))
    problems = data["problems"] if isinstance(data, dict) and "problems" in data else data
    out = {}
    for p in problems:
        pid = p["id"] if str(p["id"]).startswith("bank-") else f"bank-{p['id']}"
        out[pid] = [{"input": t["stdin"], "output": t["expected_output"]} for t in p["test_cases"]]
    return out


def _codenet_tests(pid: str) -> list[dict] | None:
    path = DS / "oracle_tests" / "codenet" / f"{pid[len('tl-codenet-'):]}.json.gz"
    return json.load(gzip.open(path, "rt", encoding="utf-8")) if path.exists() else None


@pytest.mark.skipif(not CACHE.exists(), reason="the evidence cache is generated, and gitignored")
def test_committed_candidate_features_match_the_served_path_on_cached_records():
    """The committed candidate file was built from cached records; serving the same record reproduces it."""
    labels = {}
    for line in (DS / "annotations" / "labels.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        labels[r["row_id"]] = r["problem_id"]
    stored = {r["row_id"]: r for r in csv.DictReader(CANDIDATE.open(encoding="utf-8", newline=""))}
    bank = _bank_tests()
    checked = {"bank": 0, "codenet": 0}
    for line in CACHE.open(encoding="utf-8"):
        rec = json.loads(line)
        pid = labels.get(rec["row_id"], "")
        kind = "bank" if pid.startswith("bank-") else "codenet" if pid.startswith("tl-codenet-") else None
        if kind is None or checked[kind] >= 20 or rec["row_id"] not in stored or not rec.get("compiled"):
            continue
        tests = bank.get(pid) if kind == "bank" else _codenet_tests(pid)
        if not tests or len(tests) != rec.get("n_tests"):
            continue
        rec["test_profile"] = profile_of(tests)
        served = _served(rec)
        row = stored[rec["row_id"]]
        for c in COLUMNS:
            assert _same(None if row[c] == "" else float(row[c]), served[c]), (rec["row_id"], c, row[c], served[c])
        checked[kind] += 1
        if all(v >= 20 for v in checked.values()):
            break
    assert checked == {"bank": 20, "codenet": 20}
