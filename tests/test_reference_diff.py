"""Reference-guided evidence (scripts/reference_diff.py) and the schema 1.4 feature blocks."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import reference_diff as R  # noqa: E402
from tracelearn_features import execution as E  # noqa: E402
from tracelearn_features.schema import feature_names  # noqa: E402

REF = """#include <iostream>
using namespace std;
int main(){ int n; cin>>n; int s=0; for(int i=0;i<n;i++){ s+=i; } cout<<s<<endl; return 0; }"""
STUDENT = """#include <iostream>
using namespace std;
int main() {
  int count; cin >> count;   // read
  int total = 0;
  for (int k = 0; k <= count; k++) { total += k; }
  std::cout << total << endl;
  return 0;
}"""


def test_alignment_maps_names_and_finds_the_loop_boundary_hunk():
    got = R.analyse(STUDENT, [REF])
    assert got["n_refs"] == 1 and got["sim"] > 0.8
    classes = [h["cls"] for h in got["hunks"]]
    assert "LOOP_BOUNDARY" in classes
    lb = next(h for h in got["hunks"] if h["cls"] == "LOOP_BOUNDARY")
    assert lb["in_loop_header"]
    # the transplant is the student's own program with only the operator changed
    assert "k  <  count" in lb["code"] and "total" in lb["code"] and "// read" in lb["code"]


def test_reverse_program_puts_the_student_hunk_into_the_reference():
    student, _ = R.lex(STUDENT)
    ref_toks, ref_spans = R.lex(REF)
    ref, mapping = R.align_names(student, ref_toks, with_map=True)
    ops = R.hunks(student, ref)
    back = {s: r for r, s in mapping.items()}
    k = next(i for i, op in enumerate(ops) if R.hunk_class(student, ref, op)[0] == "LOOP_BOUNDARY")
    prog = R.reverse_program(REF, ref_spans, ref, student, ops, {k}, back)
    assert "i <= n" in prog.replace("  ", " ") and "s+=i" in prog   # reference names kept
    assert R.reverse_program(REF, ref_spans, ref, student, ops, set(), back) == REF


def test_own_code_and_empty_pool_give_no_reference():
    assert R.analyse(STUDENT, []) is None
    assert R.analyse(STUDENT, [STUDENT]) is None


def test_join_keeps_scope_operator_together():
    assert R.join(["std", ":", ":", "cout"]) == "std :: cout"


def test_reference_features_shape_and_schema():
    ref = {"sim": 0.9, "n_hunks": 3, "ref_passes_first": True, "culprits": [1],
           "hunks": [{"cls": "OTHER_ERROR", "size": 2}, {"cls": "LOOP_BOUNDARY", "size": 1, "in_loop_header": True,
                                                         "compiled": True, "fix_first": True, "fix_all": True},
                     {"cls": "UNCLASSIFIED", "size": 9}]}
    f = E.reference_features(ref)
    assert f["cul_loop_boundary"] == 1 and f["cul_one"] == 1 and f["cul_loop_hdr"] == 1
    assert f["fwd_loop_boundary_all"] == 1 and f["fwd_other_error_all"] == 0 and f["fwd_n_all"] == 1
    assert f["hk_unclassified"] == 1
    names = set(feature_names())
    assert {f"ref.{k}" for k in f} <= names
    assert E.reference_features(None) == {}


def test_bank_features_tag_shares_and_output_checks():
    record = {"tags": [None, "value_not_position", "value_not_position", "print_in_place_of_return"],
              "io": [["3\n5 7 9\n", "7\n"], ["3\n5 7 9\n", "7\n"], ["3\n4 8 2\n", "2\n"], ["1\n", "1\n"]],
              "tests": {"results": [{"idx": 0, "status": "pass"}, {"idx": 1, "status": "wrong", "stdout_head": "1\n"},
                                    {"idx": 2, "status": "pass"}, {"idx": 3, "status": "wrong", "stdout_head": "1\n1\n"}]}}
    f = E.bank_features(record)
    assert f["tf_m02"] == 0.5 and f["tf_m03"] == 1.0 and f["tf_untagged"] == 0.0
    assert f["idx_val"] == 1.0        # printed position 1 where the value 7 (= xs[1]) was expected
    assert f["twice"] == 0.0
    assert E._printed_twice("1\n", "1\n1\n")
    assert {f"bank.{k}" for k in f} <= set(feature_names())
    assert E.bank_features({"tests": record["tests"]}) == {}


def test_bank_tag_groups_match_the_backend_mapping():
    from backend.app.diagnosis.cpp_mapping import TAG_TO_CODE
    cpp = TAG_TO_CODE["cpp"]
    assert set(cpp) == set(E.BANK_TAG_GROUP)
    by_group: dict[str, set] = {}
    for tag, g in E.BANK_TAG_GROUP.items():
        by_group.setdefault(g, set()).add(cpp[tag])
    assert all(len(v) == 1 for v in by_group.values()) and len(by_group) == 8


def test_repair_features_obo_kinds_and_narrow():
    cf = {"classes": {"CPP_OFF_BY_ONE": {"fix_first": 1, "fix_first_noreg": 1, "fix_all": 1, "best_gain": 0.5,
                                         "compiled": 3, "ops": ["output_+1_removed"]}}}
    f = E.repair_features(cf, {"classes": {"CPP_STALE_EXIT": {"fix_all": 1, "ops": ["while_add_update"]}}})
    assert f["obo_output"] == 1 and f["obo_index"] == 0
    assert f["nw_stale_exit_all"] == 1 and f["nw_range_check_all"] == 0
    assert "nw_stale_exit_all" not in E.repair_features(cf)
    assert {f"repair.{k}" for k in f} <= set(feature_names())


def test_live_and_offline_reference_evidence_agree_on_bank_programs():
    """Parity: the live worker (`evidence_for` with `references` and `tags` in the job) and the offline
    pass (`ref_evidence_for` on stored results, tags joined at merge) give the same `ref` and `bank`
    features. Needs the sandbox (Linux, g++)."""
    import json
    import shutil

    import pytest
    pytest.importorskip("fcntl")
    if not shutil.which("g++"):
        pytest.skip("no g++")
    import counterfactual_evidence as C
    import student_specs_a
    from build_reference_pool import bank_pool

    bank = {p["id"]: p for p in C._load_bank()}
    pool = bank_pool()
    checked = 0
    for pid in ("CP01", "CP06", "CP11"):
        prob = bank[pid]
        tests = [{"input": t["stdin"], "output": t["expected_output"]} for t in prob["test_cases"]]
        tags = [t.get("diagnostic_tag") for t in prob["test_cases"]]
        base = student_specs_a.SPECS[pid]["A"]
        refs = [r["code"] for r in pool[f"bank-{pid}"] if r["user"] != "bank:A"]
        # a one-token bug in style A: flip the first `<` loop comparison, or the first `==`
        bug = base.replace(" < ", " <= ", 1) if " < " in base else base.replace("==", "=", 1)
        live = C.evidence_for({"row_id": "live", "code": bug, "lang": "cpp", "tests": tests,
                               "references": refs, "tags": tags})
        if not live.get("compiled") or all(r["status"] == "pass" for r in live["tests"]["results"]):
            continue
        off = C.ref_evidence_for({"row_id": "off", "code": bug, "lang": "cpp", "tests": tests,
                                  "results": live["tests"]["results"], "references": refs})
        assert json.dumps(off["ref"], sort_keys=True) == json.dumps(live["ref"], sort_keys=True)
        offline_record = {**live, "ref": off["ref"], **C.bank_io(tests, tags)}
        assert E.execution_blocks(offline_record) == E.execution_blocks(live)
        checked += 1
    assert checked >= 2
