"""Per-test profile for the schema 1.5 `outcome` block (`tracelearn_features.execution.outcome_features`).

One small module with no dependencies, so the live run-record worker (which copies a fixed list of
scripts into the sandbox, `backend/app/analysis/run_record.WORKER_FILES`) and the offline backfill
(`build_outcome_features.py`, which also runs on Windows, where `sandbox_runner` cannot be imported)
compute the same profile from the same tests.
"""
from __future__ import annotations

import re

_FIRST_INT = re.compile(r"-?\d+")


def test_size(stdin: str) -> float:
    """A test's size: the input's first integer (usually n), else its token count."""
    m = _FIRST_INT.search(stdin or "")
    return float(m.group(0)) if m else float(len((stdin or "").split()))


def line_count(text: str) -> int:
    """Lines in an output, the way `sandbox_runner.compare` splits them (trailing blank lines dropped)."""
    lines = [ln.rstrip() for ln in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return len(lines)


def test_profile(tests: list[dict]) -> list[dict]:
    """Per test, aligned with the run record's results: its size and the expected output's line count."""
    return [{"size": test_size(t.get("input") or ""), "exp_lines": line_count(t.get("output") or "")} for t in tests]
