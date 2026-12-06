"""The schema 1.5 `outcome` block (`execution.outcome_features`, contract C4)."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from outcome_profile import line_count  # noqa: E402
from outcome_profile import test_profile as profile_of  # noqa: E402
from outcome_profile import test_size as size_of  # noqa: E402

from tracelearn_features.execution import OUTCOME_SITES, execution_blocks, op_site, outcome_features  # noqa: E402
from tracelearn_features.schema import FEATURE_BLOCKS  # noqa: E402


def _diff(actual: list[str], expected: list[str]) -> dict:
    """The fields of `sandbox_runner.compare.compare_output` the block reads (that package needs POSIX)."""
    prefix = 0
    for x, y in zip(actual, expected):
        if x != y:
            break
        prefix += 1
    d = {"actual_tokens": len(actual), "expected_tokens": len(expected), "prefix_tokens": prefix,
         "token_count_delta": len(actual) - len(expected)}
    if len(actual) == len(expected):
        try:
            deltas = [int(a) - int(e) for a, e in zip(actual, expected) if a != e]
        except ValueError:
            deltas = None
        if deltas:
            d["numeric_deltas"] = deltas
            d["all_deltas_pm1"] = all(abs(v) == 1 for v in deltas)
    return d


def _record(cases: list[tuple[str, str, str]], cf: dict | None = None) -> dict:
    """cases: (input, expected, actual). A test passes when actual == expected."""
    results = []
    for i, (_, exp, act) in enumerate(cases):
        if act == exp:
            results.append({"idx": i, "status": "pass", "stdout_head": act[:200]})
        else:
            results.append({"idx": i, "status": "wrong", "stdout_head": act[:200], "diff": _diff(act.split(), exp.split())})
    rec = {"compiled": True, "n_tests": len(cases), "tests": {"results": results},
           "test_profile": profile_of([{"input": i, "output": e} for i, e, _ in cases])}
    if cf is not None:
        rec["cf"] = cf
    return rec


def test_block_names_match_the_schema_and_contract_c4():
    names = set(FEATURE_BLOCKS["outcome"])
    assert {"fail_at_min", "fail_at_max", "fail_extreme_share", "pass_interior_fail_boundary", "len_delta_pm1_share",
            "lines_delta", "last_token_only", "first_token_only", "num_delta_pm1_all", "num_delta_sign",
            "delta_grows_with_size", "first_diff_pos_norm", "partial_fix_share", "truncated"} <= names
    assert {f"partial_site_{s}" for s in OUTCOME_SITES} <= names
    rec = _record([("1\n", "1\n", "2\n"), ("5\n", "15\n", "15\n"), ("9\n", "45\n", "44\n")],
                  cf={"classes": {"CPP_LOOP_BOUNDARY": {"fix_first_noreg": 1, "best_gain": 0.34, "ops": ["loop_cmp_<_to_<="]}}})
    assert set(outcome_features(rec)) <= names


def test_profile_helpers():
    assert size_of("5\n1 2 3 4 5\n") == 5.0
    assert size_of("abc def ghi") == 3.0
    assert line_count("a\r\nb\n\n") == 2
    assert profile_of([{"input": "3", "output": "x\ny\n"}]) == [{"size": 3.0, "exp_lines": 2}]


def test_boundary_failures_with_the_middle_passing():
    # sum 1..n printed one short at the smallest and the largest input only
    rec = _record([("1\n", "1\n", "0\n"), ("4\n", "10\n", "10\n"), ("6\n", "21\n", "21\n"), ("9\n", "45\n", "44\n")])
    f = outcome_features(rec)
    assert f["fail_at_min"] == 1.0 and f["fail_at_max"] == 1.0
    assert f["fail_extreme_share"] == 1.0
    assert f["pass_interior_fail_boundary"] == 1.0
    assert f["num_delta_sign"] == -1.0 and f["num_delta_pm1_all"] == 1.0
    assert f["last_token_only"] == 1.0 and f["first_token_only"] == 1.0
    assert f["len_delta_pm1_share"] == 0.0 and f["lines_delta"] == 0.0 and f["truncated"] == 0.0


def test_delta_growing_with_size_and_a_middle_failure():
    rec = _record([("2\n", "4\n", "4\n"), ("10\n", "100\n", "90\n"), ("20\n", "400\n", "380\n"), ("40\n", "1600\n", "1560\n")])
    f = outcome_features(rec)
    assert f["delta_grows_with_size"] == 1.0
    assert f["fail_at_min"] == 0.0 and f["fail_at_max"] == 1.0
    assert f["fail_extreme_share"] == pytest.approx(1 / 3)
    assert f["pass_interior_fail_boundary"] == 0.0


def test_one_extra_token_and_extra_lines():
    rec = _record([("3\n", "1 2 3\n", "1 2 3\n4\n"), ("1\n", "1\n", "1\n2\n"), ("2\n", "1 2\n", "1 2\n")])
    f = outcome_features(rec)
    assert f["len_delta_pm1_share"] == 1.0
    assert f["lines_delta"] == 1.0
    assert f["last_token_only"] == 0.0
    assert "num_delta_sign" not in f  # no aligned numbers to compare


def test_size_features_need_a_profile_and_two_sizes():
    rec = _record([("1\n", "1\n", "2\n"), ("1\n", "1\n", "1\n")])
    f = outcome_features(rec)
    assert "fail_at_min" not in f and "pass_interior_fail_boundary" not in f
    rec = _record([("1\n", "1\n", "2\n"), ("3\n", "3\n", "3\n")])
    del rec["test_profile"]
    f = outcome_features(rec)
    assert "fail_at_min" not in f and "lines_delta" not in f
    assert f["num_delta_sign"] == 1.0


def test_cut_outputs_are_counted_and_not_read_for_lines():
    long_out = " ".join(["7"] * 150) + "\n"
    rec = _record([("1\n", "1\n", long_out), ("2\n", "2\n", "2\n")])
    f = outcome_features(rec)
    assert f["truncated"] == 1.0
    assert "lines_delta" not in f


def test_partial_repair_site_and_share():
    cf = {"classes": {
        "CPP_OFF_BY_ONE": {"fix_first_noreg": 1, "best_gain": 0.25, "ops": ["index_+1_added", "init_0_to_1"]},
        "CPP_RANGE_CHECK": {"fix_first_noreg": 0, "best_gain": 0.5, "ops": ["if_cmp_<_to_<="]},
        "CPP_LOOP_BOUNDARY": {"fix_first_noreg": 1, "best_gain": 0.0, "ops": ["loop_cmp_<_to_<="]},
    }}
    rec = _record([("1\n", "1\n", "2\n"), ("2\n", "2\n", "3\n"), ("3\n", "3\n", "3\n"), ("4\n", "4\n", "4\n")], cf=cf)
    f = outcome_features(rec)
    # OFF_BY_ONE wins: the largest gain among classes that break nothing
    assert f["partial_site_index"] == 1.0 and f["partial_site_init"] == 1.0
    assert f["partial_site_loop_header"] == 0.0 and f["partial_site_condition"] == 0.0
    # best edit of any class: 0.5 of 4 tests = 2 more passes, out of 2 failing tests
    assert f["partial_fix_share"] == 1.0


def test_no_failing_test_or_no_run_gives_nothing():
    assert outcome_features(_record([("1\n", "1\n", "1\n")])) == {}
    assert outcome_features(None) == {}
    assert execution_blocks({"compiled": False}) == {}


def test_op_sites_cover_the_repair_vocabulary():
    assert op_site("loop_cmp_<=_to_<") == "loop_header"
    assert op_site("bound_minus_1_added") == "loop_header"
    assert op_site("reverse_loop_direction") == "loop_header"
    assert op_site("if_cmp_>_to_>=") == "condition"
    assert op_site("assign_to_eq") == "condition"
    assert op_site("add_guard") == "condition"
    assert op_site("index_-1_removed") == "index"
    assert op_site("enlarge_v_100_to_1100") == "index"
    assert op_site("init_sum_0") == "init"
    assert op_site("output_+1_removed") == "output"
    assert op_site("int_to_long_long") is None


def test_values_are_finite_shares_signs_or_clipped():
    rec = _record([("1\n", "1\n", "9\n"), ("2\n", "2 2\n", "1\n2\n3\n4\n5\n6\n7\n8\n"), ("3\n", "3\n", "3\n")])
    for k, v in outcome_features(rec).items():
        assert math.isfinite(v), k
        assert -5.0 <= v <= 5.0, k
