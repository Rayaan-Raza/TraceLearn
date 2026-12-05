"""Run a student file's programs on the VISIBLE tests only (what a student could run).

    wsl -e python3 check_visible.py out/student_<name>.json

For each attempt: whether `code` passes the visible tests, and whether `fixed_code` does.
A bug may pass the visible tests (hidden tests can still catch it); a fix and a CORRECT
program should pass them.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
probs = {p["id"]: p for p in json.load(open(os.path.join(HERE, "problems_student_view.json"), encoding="utf8"))["problems"]}


def run(code, pid):
    if not code:
        return "-"
    with tempfile.TemporaryDirectory() as d:
        src, exe = os.path.join(d, "a.cpp"), os.path.join(d, "a")
        open(src, "w").write(code)
        c = subprocess.run(["g++", "-std=c++17", "-O2", src, "-o", exe], capture_output=True, text=True)
        if c.returncode:
            return "COMPILE_ERROR: " + c.stderr.strip().splitlines()[0][:160]
        bad = []
        for i, t in enumerate(probs[pid]["visible_tests"]):
            try:
                r = subprocess.run([exe], input=t["stdin"], capture_output=True, text=True, timeout=3)
                got = r.stdout
            except subprocess.TimeoutExpired:
                got = "<timeout>"
            if got.split() != t["expected_output"].split():
                bad.append(i)
        n = len(probs[pid]["visible_tests"])
        return "pass" if not bad else f"fails {len(bad)}/{n} visible"


d = json.load(open(sys.argv[1], encoding="utf8"))
for a in d["attempts"]:
    if a["problem"] not in probs:
        print(a["seq"], a["problem"], "UNKNOWN PROBLEM")
        continue
    print(f'{a["seq"]:>3} {a["problem"]} {a["label"]:<22} code: {run(a["code"], a["problem"]):<28} fix: {run(a.get("fixed_code"), a["problem"])}')
