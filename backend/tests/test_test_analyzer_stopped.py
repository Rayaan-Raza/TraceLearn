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
