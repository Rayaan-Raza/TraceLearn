from __future__ import annotations
from sqlalchemy.orm import Session, joinedload
from backend.app.analysis.evidence_models import EvidenceRecord
from backend.app.db.models import Problem, TestCase, TestResult, TestType
from backend.app.diagnosis.cpp_mapping import code_for_diagnostic_tag
from backend.app.diagnosis.taxonomy import M02_INDEX_VALUE

# `TestResult.error_type` of a run that did not finish normally (`execution.cpp_runner`); a wrong
# answer is "AssertionError".
STOPPED_ERRORS = frozenset({"Timeout", "RuntimeError", "MemoryLimitExceeded"})


class TestAnalyzer:
    def analyze(self, db: Session, submission_id: int) -> list[EvidenceRecord]:
        items: list[EvidenceRecord] = []
        rows = (
            db.query(TestResult, TestCase)
            .join(TestCase, TestResult.test_case_id == TestCase.id)
            .options(joinedload(TestResult.test_case).joinedload(TestCase.problem))
            .filter(TestResult.submission_id == submission_id)
            .all()
        )
        swap = m02_output_check(rows)
        if swap:
            # Information, not support: the swap alone was right on 12 of 35 bank v2 programs (7 of 11
            # on problems without an M02 test), so it only confirms a failing M02 diagnostic test below.
            items.append(EvidenceRecord(
                source_type="test", evidence_code="OUTPUT_INDEX_VALUE_SWAP", direction="neutral", weight=0.0,
                description="the first failing test printed a position where the value was expected, or the reverse",
            ))
        for tr, tc in rows:
            if tr.passed:
                continue
            code = f"TEST_{tc.test_type.value.upper()}_FAIL"
            if tc.test_type == TestType.DIAGNOSTIC and tc.diagnostic_tag:
                code = f"DIAGNOSTIC_{tc.diagnostic_tag.upper()}_FAIL"
                # The tag alone is ambiguous: both banks hold `upper_boundary`
                # under a different target, so the problem language decides.
                mid = code_for_diagnostic_tag(_language_of(tc), tc.diagnostic_tag)
                if mid == M02_INDEX_VALUE and swap is False:
                    # m02_check=output: other bugs (an index past the end, a wrong formula) fail the
                    # same position tests, so without the swap this failure names nothing.
                    items.append(EvidenceRecord(
                        source_type="test", evidence_code=code + "_UNCONFIRMED", direction="neutral", weight=0.0,
                        description=f"diagnostic test failed: {tc.diagnostic_tag} (output shows no index/value swap)",
                        details={"test_case_id": tc.id},
                    ))
                    continue
                if mid:
                    items.append(EvidenceRecord(
                        source_type="test", evidence_code=code, misconception_id=mid,
                        direction="support", weight=0.0,
                        description=f"diagnostic test failed: {tc.diagnostic_tag}",
                        # `stopped`: the program crashed or timed out rather than printing a wrong
                        # answer (`confidence.MODEL_MASKED_CLASSES` needs it for MISSING_BASE_CASE).
                        details={"test_case_id": tc.id, "stopped": tr.error_type in STOPPED_ERRORS},
                    ))
            else:
                items.append(EvidenceRecord(
                    source_type="test", evidence_code=code, direction="neutral", weight=0.0,
                    description=f"{tc.test_type.value} test failed: {tc.name}",
                    details={"test_case_id": tc.id},
                ))

        by_tag: dict[tuple[str | None, str], list[bool]] = {}
        for tr, tc in rows:
            if tc.test_type == TestType.DIAGNOSTIC and tc.diagnostic_tag:
                by_tag.setdefault((_language_of(tc), tc.diagnostic_tag), []).append(tr.passed)
        for (language, tag), passes in by_tag.items():
            if any(passes) and not all(passes):
                mid = code_for_diagnostic_tag(language, tag)
                items.append(EvidenceRecord(
                    source_type="test", evidence_code="DIAGNOSTIC_CONFLICTING_OUTCOMES",
                    misconception_id=mid, direction="conflict", weight=0.0,
                    description=f"diagnostic tests disagree for tag {tag}",
                    details={"tag": tag},
                ))
        if rows and all(tr.passed for tr, _ in rows):
            # Positive evidence that the program is correct. Without it the
            # fusion step cannot tell "every test passed" from "nothing ran".
            items.append(EvidenceRecord(
                source_type="test", evidence_code="TEST_ALL_PASSED",
                direction="neutral", weight=0.0,
                description=f"all {len(rows)} tests passed",
            ))
        return items


def _language_of(tc: TestCase) -> str | None:
    problem: Problem | None = tc.problem
    return problem.language if problem else None


def m02_output_check(rows) -> bool | None:
    """None when `m02_check` is off or there is no failing test with stdin; else whether the first
    failing test (in test order) shows an index/value swap (`execution.index_value_swap`)."""
    import json

    from backend.app.config import settings
    from tracelearn_features.execution import index_value_swap

    if settings.m02_check != "output":
        return None
    from backend.app.analysis.run_record import test_order_key

    failing = sorted(((tr, tc) for tr, tc in rows if not tr.passed), key=lambda x: test_order_key(x[1]))
    if not failing:
        return None
    tr, tc = failing[0]
    try:
        stdin = (json.loads(tc.input_json or "{}") or {}).get("stdin")
        expected = json.loads(tc.expected_output_json or "null")
        actual = json.loads(tr.actual_output_json or "null")
    except (ValueError, AttributeError):
        return None
    if not isinstance(stdin, str):
        return None
    return index_value_swap(stdin, str(expected or ""), str(actual or ""))
