import json, os, subprocess, sys
D = os.path.dirname(os.path.abspath(__file__))
probs = {p["id"]: p for p in json.load(open(os.path.join(D, "..", "problems_student_view.json"), encoding="utf8"))["problems"]}
data = json.load(open(os.path.join(D, "..", "student_ravi.json"), encoding="utf8"))
extra = {"CP05": [("1\n", "IN\n")], "CP08": [("3\n1 2 3\n7\n", "NOT FOUND\n")], "CP09": [("100000\n", "333328333350000\n")],
         "CP15": [("3\n1 1 1\n1\n", "3\n")], "CP16": [("3\n3 1 2\n", "2\n")], "CP24": [("3\n1 2 3\n-1\n", "OUT_OF_RANGE\n")],
         "CP25": [("-5\n", "INVALID\n"), ("59\n", "F\n")], "CP27": [("99\n", "LIQUID\n"), ("1\n", "LIQUID\n")],
         "CP28": [("65\n", "8\n"), ("5\n", "0\n"), ("17\n", "7\n")], "CP14": [("3\n3 2 1\n1\n", "1\n")], "CP02": [("0\n", "NONE\n")]}
def run(code, tag):
    src = os.path.join(D, tag + ".cpp")
    open(src, "w", encoding="utf8", newline="\n").write(code)
    wsrc = subprocess.check_output(["wsl", "wslpath", "-a", src.replace("\\", "/")], text=True).strip()
    r = subprocess.run(["wsl", "bash", "-lc", f"g++ -std=c++17 -O2 '{wsrc}' -o '{wsrc}.out' 2>&1"], capture_output=True, text=True)
    if r.returncode: return None, r.stdout
    return wsrc + ".out", ""
def passes(exe, tests):
    res = []
    for inp, exp in tests:
        try:
            r = subprocess.run(["wsl", exe], input=inp, capture_output=True, text=True, timeout=5)
            res.append(r.stdout.strip() == exp.strip())
        except subprocess.TimeoutExpired:
            res.append(False)
    return res
for a in data["attempts"]:
    p = probs[a["problem"]]
    tests = [(t["input"], t["expected_output"]) for t in p["visible_tests"]] + extra.get(a["problem"], [])
    exe, err = run(a["code"], f"s{a['seq']}")
    r1 = passes(exe, tests) if exe else "CE " + err[:200]
    line = f"{a['seq']:2} {a['problem']} {a['label']:22} code={r1}"
    if a["fixed_code"]:
        exe2, err2 = run(a["fixed_code"], f"s{a['seq']}f")
        line += f" fixed={passes(exe2, tests) if exe2 else 'CE '+err2[:200]}"
    print(line, flush=True)
