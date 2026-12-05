"""Write what a student sees of the C++ bank: statement, formats, constraints, examples, visible tests.

    python scripts/classroom_sim/student_view.py OUT.json

Student agents get only this file and the misconception definitions. No hidden or diagnostic test,
no reference solution, no target misconception, no hint: those would tell an author what the
backend checks for.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KEEP = ("id", "title", "statement_markdown", "input_format", "output_format", "constraints", "examples", "difficulty")

bank = json.loads((ROOT / "data" / "cpp_diagnostics" / "problems.json").read_text(encoding="utf-8"))["problems"]
view = [{**{k: p.get(k) for k in KEEP},
         "visible_tests": [{"stdin": t["stdin"], "expected_output": t["expected_output"]}
                           for t in p["test_cases"] if t.get("db_type") == "visible"]}
        for p in bank]
Path(sys.argv[1]).write_text(json.dumps({"problems": view}, indent=1), encoding="utf-8")
print(len(view), "problems,", sum(len(p["visible_tests"]) for p in view), "visible tests")
