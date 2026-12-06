"""Bank benchmark v2 helpers (scripts/bank_benchmark_v2.py): edits, two-bug labels, operators, scoring."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]

import bank_benchmark_v2 as V  # noqa: E402

LB, UN, OTHER = "CPP_LOOP_BOUNDARY", "CPP_UNINITIALIZED_VAR", "CPP_OTHER_ERROR"


def test_strip_comments_keeps_strings():
    code = '// Target misconception: CPP-M02\nint main() { /* x */ puts("a // b"); char c = \'/\'; } // end\n'
    out = V.strip_comments(code)
    assert "Target" not in out and "/* x */" not in out and "end" not in out
    assert '"a // b"' in out and "'/'" in out


def test_edit_of_and_combine_round_trip():
    base = "int s = 0;\nfor (int i = 0; i < n; i++) s += a[i];\n"
    m1 = base.replace("i < n", "i <= n")
    m2 = base.replace("int s = 0;", "int s;")
    e1, e2 = V.edit_of(base, m1), V.edit_of(base, m2)
    assert base[:e1[0]] + e1[2] + base[e1[1]:] == m1
    both = V.combine(base, e1, e2)
    assert both == base.replace("i < n", "i <= n").replace("int s = 0;", "int s;")
    assert V.combine(base, e1, e1) is None          # overlapping edits do not combine


@pytest.mark.parametrize("only1, only2, both, want", [
    # The first failing test (index 1) passes once edit 1 is repaired (only2 passes it): edit 1's class.
    (["pass", "wrong", "pass"], ["pass", "pass", "wrong"], ["pass", "wrong", "wrong"], LB),
    # It passes once edit 2 is repaired: edit 2's class.
    (["wrong", "pass"], ["pass", "wrong"], ["pass", "wrong"], UN),
    # The failure needs both bugs: neither repair alone fixes it.
    (["pass", "pass"], ["pass", "pass"], ["wrong", "pass"], OTHER),
    # Either repair alone fixes it: ambiguous.
    (["pass"], ["pass"], ["wrong"], OTHER),
])
def test_two_bug_label(only1, only2, both, want):
    assert V.two_bug_label(LB, UN, only1, only2, both) == want


def test_first_failure():
    assert V.first_failure(["pass", "timeout", "wrong"]) == 1
    assert V.first_failure(["pass"]) is None


def test_wrong_formula_skips_loops_indexes_and_constants():
    code = "int main() {\n    for (int i = 0; i < n * 2; i++) s += a[i + k];\n    int r = a * b + 1;\n    cout << r;\n}\n"
    muts = V.m_wrong_formula(code)
    afters = {after for _, _, after in muts}
    assert afters == {"* -> +"}                     # `a * b` only: not the loop, not `+ 1`, not `i + k`
    assert "int r = a + b + 1;" in muts[0][0]


def test_wrong_order_swaps_printed_items_and_branch_strings():
    code = 'cout << lo << " " << hi << endl;\nif (x % 2 == 0) cout << "EVEN"; else cout << "ODD";\n'
    muts = [m[0] for m in V.m_wrong_order(code)]
    assert any('cout << hi << " " << lo' in m for m in muts)
    assert any('cout << "ODD"; else cout << "EVEN"' in m for m in muts)


def test_missing_case_not_in_recursion_or_input_checks():
    code = ("int f(int n) {\n    if (n == 0) { cout << 1; return 1; }\n    return n * f(n - 1);\n}\n"
            "int main() {\n    if (!(cin >> n)) { cout << 0; return 0; }\n    if (n < 0) { cout << \"NONE\"; return 0; }\n"
            "    if (a) x = 1;\n    else if (b) x = 2;\n    else x = 3;\n}\n")
    muts = V.m_missing_case(code)
    removed = [before for _, before, _ in muts]
    assert any(b.startswith("else if (b)") for b in removed)
    assert any("NONE" in b for b in removed)
    assert not any("n == 0" in b or "cin" in b for b in removed)


def test_index_value_both_directions():
    code = ("int main() {\n  int pos = -1;\n  for (int i = 0; i < n; i++) {\n    if (v[i] == t) { pos = i; break; }\n  }\n"
            "  cout << pos << endl;\n  cout << v[v.size() - 2] << endl;\n}\n")
    afters = {after for _, _, after in V.m_index_value(code)}
    assert "pos = v[i];" in afters                  # the value stored where the position belongs
    assert "<< (v.size() - 2)" in afters            # the position printed where the value belongs


def test_print_return_needs_a_caller_and_no_recursion():
    code = ("#include <iostream>\nusing namespace std;\nint twice(int x) {\n    return 2 * x;\n}\n"
            "int main() {\n    int x;\n    cin >> x;\n    cout << twice(x) << endl;\n}\n")
    muts = V.m_print_return(code)
    assert len(muts) == 2
    assert "{ cout << 2 * x << endl; return 0; }" in muts[0][0]
    assert "{ cout << 2 * x << endl; return 2 * x; }" in muts[1][0]
    rec = code.replace("return 2 * x;", "if (x == 0) return 0;\n    return twice(x - 1) + 2;")
    assert V.m_print_return(rec) == []
    assert V.m_print_return(code.replace("cout << twice(x) << endl;", "cout << 2 * x << endl;")) == []


def test_cap_select_caps_and_keeps_variants():
    items = [{"label": LB, "problem": "CP01", "source": "template", "base": "A"} for _ in range(5)]
    items += [{"label": LB, "problem": f"CP{i:02d}", "source": "template", "base": "B"} for i in range(2, 9)]
    items += [{"label": V.M02, "problem": "CP13", "source": "m02_m03", "base": "V", "keep_all": True} for _ in range(4)]
    kept = V.cap_select(items, per_problem=2, per_source_class=5, seed=1)
    lb = [k for k in kept if k["label"] == LB]
    assert len(lb) == 5 and sum(k["problem"] == "CP01" for k in lb) <= 2
    assert sum(k["label"] == V.M02 for k in kept) == 4


def test_problem_weighted_macro_f1():
    # CP01 has 3 programs, all right; CP02 has 1, wrong. Unweighted recall 0.75, weighted 0.5.
    pairs = [(LB, LB)] * 3 + [(OTHER, LB)]
    probs = ["CP01"] * 3 + ["CP02"]
    w = V.problem_weights(probs)
    assert w == [1 / 3] * 3 + [1.0]
    assert V.prf(pairs, LB)[1] == pytest.approx(0.75)
    assert V.prf(pairs, LB, w)[1] == pytest.approx(0.5)


def test_summary_counts_false_alarms_and_abstention():
    pairs = [(LB, LB), (None, UN), (UN, OTHER), (OTHER, OTHER), (V.M02, V.M02)]
    s = V.summary(pairs, ["a", "b", "c", "d", "e"])
    assert s["false_alarm_other"] == pytest.approx(0.5)
    assert s["abstained"] == pytest.approx(0.2)
    assert s["precision_named"] == pytest.approx(2 / 3)     # LB right, UN wrong, M02 right


def test_fused_label_only_takes_rule_only_codes():
    assert V.fused_label(OTHER, V.M03) == V.M03
    assert V.fused_label(None, V.M02) == V.M02
    assert V.fused_label(LB, "CPP_RANGE_CHECK") == LB
    assert V.fused_label(None, "uncertain") is None


def test_fused_label_keeps_masked_classes_over_other_only():
    base = "CPP_MISSING_BASE_CASE"
    assert V.fused_label(OTHER, base) == base
    assert V.fused_label(None, base) is None
    assert V.fused_label(LB, base) == LB


def test_masked_classes_match_the_served_sets():
    from backend.app.diagnosis.confidence import MODEL_MASKED_CLASSES
    from backend.app.diagnosis.xgb_classifier import RULE_ONLY_CLASSES

    assert set(V.MASKED) == set(MODEL_MASKED_CLASSES) == set(RULE_ONLY_CLASSES)


def test_diagnostic_failures():
    tests = [{"db_type": "visible", "diagnostic_tag": None},
             {"db_type": "diagnostic", "diagnostic_tag": "value_not_position"},
             {"db_type": "diagnostic", "diagnostic_tag": "value_not_position"}]
    assert V.diagnostic_failures(tests, ["wrong", "pass", "wrong"]) == [("value_not_position", True),
                                                                      ("value_not_position", False)]


def test_fused_primary_keeps_m02_only_when_the_model_names_nothing(monkeypatch):
    pytest.importorskip("sqlalchemy")
    pytest.importorskip("yaml")
    import eval_bank_benchmark as E

    monkeypatch.chdir(ROOT)   # the evidence weights path is relative to the repository
    tests = [{"db_type": "visible", "diagnostic_tag": None},
             {"db_type": "diagnostic", "diagnostic_tag": "value_not_position"},
             {"db_type": "diagnostic", "diagnostic_tag": "value_not_position"}]
    row = {"static": [], "statuses": ["wrong", "wrong", "wrong"]}
    assert E._fused_primary(row, tests, OTHER, 0.9) == V.M02          # model: none of my classes -> rules keep M02
    assert E._fused_primary(row, tests, None, 0.0) == V.M02           # model abstained -> points decide
    assert E._fused_primary(row, tests, LB, 0.9) == LB                # model-first: a named class wins
    passing = {"static": [], "statuses": ["wrong", "pass", "pass"]}
    assert E._fused_primary(passing, tests, OTHER, 0.9) != V.M02     # no diagnostic failure, no M02


def test_fused_primary_m02_output_check(monkeypatch):
    """M02_CHECK=output: a failing M02 test counts only with the index/value swap; the swap alone names nothing."""
    pytest.importorskip("sqlalchemy")
    pytest.importorskip("yaml")
    import eval_bank_benchmark as E
    from backend.app.config import settings

    monkeypatch.chdir(ROOT)
    monkeypatch.setattr(settings, "m02_check", "output")
    tests = [{"db_type": "visible", "diagnostic_tag": None},
             {"db_type": "diagnostic", "diagnostic_tag": "value_not_position"}]
    fail = ["wrong", "wrong"]
    assert E._fused_primary({"static": [], "statuses": fail, "features": {"bank.idx_val": 1.0}}, tests, OTHER, 0.9) == V.M02
    assert E._fused_primary({"static": [], "statuses": fail, "features": {"bank.idx_val": 0.0}}, tests, OTHER, 0.9) != V.M02
    no_m02_test = [{"db_type": "visible", "diagnostic_tag": None}, {"db_type": "hidden", "diagnostic_tag": None}]
    assert E._fused_primary({"static": [], "statuses": fail, "features": {"bank.idx_val": 1.0}},
                            no_m02_test, OTHER, 0.9) != V.M02
