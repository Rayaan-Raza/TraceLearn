"""WSL: check every attempt against the bank's full tests. A labelled bug must fail and its fix must pass; CORRECT must pass.
Also: similarity to training programs (the model trained on stu-cp*), so overlap can be ruled out.

    python3 scripts/classroom_sim/verify.py [COHORT_DIR]   # from the repo root; default: this folder

Reads COHORT_DIR/student_*.json, writes COHORT_DIR/verified.json."""
import glob
import json
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = ["."]
from sandbox_runner import RunConfig, run_submission  # noqa: E402

HERE = Path(__file__).parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
CFG = RunConfig(sanitizer_pass=False, valgrind_pass=False, double_run=False, stop_after_timeouts=1)
bank = {p["id"]: [{"input": t["stdin"], "output": t["expected_output"]} for t in p["test_cases"]]
        for p in json.load(open("data/cpp_diagnostics/problems.json", encoding="utf8"))["problems"]}


def passes(code, pid):
    r = run_submission(code, "cpp", bank[pid], CFG)
    t = r.get("tests") or {}
    if not (r.get("compile") or {}).get("ok"):
        return "no_compile"
    return "all_pass" if t.get("all_passed") else "fails"


def check(a):
    if a["problem"] not in bank:
        return "bad_problem"
    got = passes(a["code"], a["problem"])
    if a["label"] == "CORRECT":
        return "ok" if got == "all_pass" else f"correct_but_{got}"
    if got != "fails":
        return f"bug_{got}"
    if not a.get("fixed_code"):
        return "no_fix"
    fx = passes(a["fixed_code"], a["problem"])
    return "ok" if fx == "all_pass" else f"fix_{fx}"


def shingles(c, k=5):
    t = re.findall(r"[A-Za-z_]\w*|\d+|\S", re.sub(r"//.*|/\*.*?\*/", " ", c, flags=re.S))
    return {tuple(t[i:i + k]) for i in range(max(len(t) - k + 1, 0))}


if __name__ == "__main__":
    att = []
    for f in sorted(glob.glob(str(SRC / "student_*.json"))):
        d = json.load(open(f, encoding="utf8"))
        for a in d["attempts"]:
            att.append({**a, "student": d["student"]})
    with ProcessPoolExecutor(10) as ex:
        verdicts = list(ex.map(check, att))
    train = [r["static"]["source_code"] for r in map(json.loads, open("data/misconception_dataset/annotations/tier0b_student_synthetic.jsonl", encoding="utf8"))]
    TS = [shingles(c) for c in train]
    for a, v in zip(att, verdicts):
        a["verdict"] = v
        s = shingles(a["code"])
        a["max_jaccard_to_training"] = round(max((len(s & t) / len(s | t) for t in TS if s | t), default=0), 3)
    json.dump(att, open(SRC / "verified.json", "w", encoding="utf8"), indent=1)
    print("attempts", len(att), Counter(verdicts))
    print("by student", {s: Counter(a["verdict"] for a in att if a["student"] == s) for s in sorted({a["student"] for a in att})})
    print("labels (verified)", Counter(a["label"] for a in att if a["verdict"] == "ok"))
    jj = sorted(a["max_jaccard_to_training"] for a in att)
    print("max Jaccard to training: median", jj[len(jj) // 2], "p90", jj[int(len(jj) * .9)], ">=0.8:", sum(j >= .8 for j in jj))
    for a in att:
        if a["verdict"] != "ok":
            print("  REJECT", a["student"], a["seq"], a["problem"], a["label"], a["verdict"])
