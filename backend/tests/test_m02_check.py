"""m02_check=output: a failing M02 diagnostic test names M02 only with an index/value swap in the output."""
from __future__ import annotations

import json
from types import SimpleNamespace

from backend.app.analysis import test_analyzer as TA
from backend.app.config import settings
from backend.app.db.models import TestType
from tracelearn_features.execution import index_value_swap


def _row(tid, kind, stdin, expected, actual, passed, tag=None):
    tc = SimpleNamespace(id=tid, test_type=kind, input_json=json.dumps({"stdin": stdin}),
                         expected_output_json=json.dumps(expected), diagnostic_tag=tag)
    tr = SimpleNamespace(passed=passed, actual_output_json=json.dumps(actual))
    return tr, tc


def test_swap_detection_both_directions():
    assert index_value_swap("4\n5 7 9 2\n", "9\n", "2\n")        # printed position 2 (0-based) for value 9
    assert index_value_swap("4\n5 7 9 2\n", "2\n", "9\n")        # printed the value for position 2
    assert index_value_swap("4\n5 7 9 2\n", "9\n", "3\n")        # 1-based position
    assert not index_value_swap("4\n5 7 9 2\n", "9\n", "10\n")   # off by one, not a swap
    assert not index_value_swap("4\n5 7 9 2\n", "9\n", "9\n")


def test_off_by_default(monkeypatch):
    monkeypatch.setattr(settings, "m02_check", "off")
    rows = [_row("CP06-V1", TestType.VISIBLE, "3\n4 8 6\n", "8\n", "1\n", False)]
    assert TA.m02_output_check(rows) is None


def test_first_failing_test_in_bank_order_decides(monkeypatch):
    monkeypatch.setattr(settings, "m02_check", "output")
    swap = _row("CP06-D1", TestType.DIAGNOSTIC, "3\n4 8 6\n", "8\n", "1\n", False, "value_not_position")
    other = _row("CP06-V2", TestType.VISIBLE, "3\n4 8 6\n", "8\n", "7\n", False)
    # V2 runs before D1 in the bank's order, and its output is no swap
    assert TA.m02_output_check([swap, other]) is False
    assert TA.m02_output_check([swap]) is True
    assert TA.m02_output_check([_row("CP06-V1", TestType.VISIBLE, "1\n", "1\n", "1\n", True)]) is None
