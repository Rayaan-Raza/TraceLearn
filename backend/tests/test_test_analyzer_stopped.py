"""`TestAnalyzer` marks a failing diagnostic test that crashed or timed out (`stopped`)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from backend.app.analysis.test_analyzer import TestAnalyzer as Analyzer
from backend.app.db.models import TestType as Kind


class _Query:
    def __init__(self, rows):
        self.rows = rows

    def join(self, *a, **k):
        return self

    def options(self, *a, **k):
        return self

    def filter(self, *a, **k):
        return self

    def all(self):
        return self.rows


def _row(error_type, tag="base_case"):
    case = SimpleNamespace(id=f"t-{error_type}", test_type=Kind.DIAGNOSTIC, diagnostic_tag=tag,
                           name="d", problem=SimpleNamespace(language="cpp"), input_json="{}",
                           expected_output_json="null")
    result = SimpleNamespace(passed=False, error_type=error_type, actual_output_json="null")
    return result, case


@pytest.mark.parametrize("error_type, stopped", [("Timeout", True), ("RuntimeError", True),
                                                  ("MemoryLimitExceeded", True), ("AssertionError", False)])
def test_failing_diagnostic_test_records_whether_it_stopped(monkeypatch, error_type, stopped):
    from backend.app.config import settings

    monkeypatch.setattr(settings, "m02_check", "off")
    db = SimpleNamespace(query=lambda *a, **k: _Query([_row(error_type)]))
    recs = [r for r in Analyzer().analyze(db, 1) if r.evidence_code == "DIAGNOSTIC_BASE_CASE_FAIL"]
    assert len(recs) == 1
    assert recs[0].misconception_id == "CPP_MISSING_BASE_CASE"
    assert recs[0].details["stopped"] is stopped


def _visible(error_type):
    case = SimpleNamespace(id="v", test_type=Kind.VISIBLE, diagnostic_tag=None, name="v",
                           problem=SimpleNamespace(language="cpp"), input_json="{}", expected_output_json="null")
    return SimpleNamespace(passed=False, error_type=error_type, actual_output_json="null"), case


def _support(rows, monkeypatch):
    from backend.app.config import settings

    monkeypatch.setattr(settings, "m02_check", "off")
    db = SimpleNamespace(query=lambda *a, **k: _Query(rows))
    return [r for r in Analyzer().analyze(db, 1) if r.direction == "support"]


def test_every_test_crashed_names_no_misconception(monkeypatch):
    # A null pointer crashes every test; the boundary test failing tells nothing about loop bounds.
    assert _support([_row("RuntimeError", "upper_boundary"), _visible("RuntimeError")], monkeypatch) == []


@pytest.mark.parametrize("error_type", ["Timeout", "RuntimeError"])
def test_every_test_stopped_still_supports_a_missing_base_case(monkeypatch, error_type):
    recs = _support([_row(error_type, "base_case"), _visible(error_type)], monkeypatch)
    assert [r.misconception_id for r in recs] == ["CPP_MISSING_BASE_CASE"]


def test_a_crash_with_other_tests_answering_still_counts(monkeypatch):
    recs = _support([_row("RuntimeError", "upper_boundary"), _visible("AssertionError")], monkeypatch)
    assert [r.misconception_id for r in recs] == ["CPP_LOOP_BOUNDARY"]


@pytest.mark.parametrize("error_type, tag, kept", [
    ("RuntimeError", "index_equal_to_size", "CPP_ARRAY_BOUNDS"),   # an index past the end crashes
    ("Timeout", "exit_condition_not_updated", "CPP_STALE_EXIT"),   # an exit test never updated hangs
    ("Timeout", "index_equal_to_size", None),                      # a hang says nothing about bounds
    ("RuntimeError", "exit_condition_not_updated", None),          # a crash says nothing about a stale exit
    ("RuntimeError", "above_range", None),
])
def test_every_test_stopped_keeps_only_the_misconception_that_stop_is_a_symptom_of(monkeypatch, error_type, tag, kept):
    recs = _support([_row(error_type, tag), _visible(error_type)], monkeypatch)
    assert [r.misconception_id for r in recs] == ([kept] if kept else [])
