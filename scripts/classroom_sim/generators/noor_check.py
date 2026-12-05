import json, os, subprocess
D = os.path.dirname(os.path.abspath(__file__))
C = os.path.dirname(D)
probs = {p["id"]: p for p in json.load(open(os.path.join(C, "problems_student_view.json"), encoding="utf8"))["problems"]}
att = json.load(open(os.path.join(C, "student_noor.json"), encoding="utf8"))["attempts"]
extra = {
    "CP01": [("0\n", "0\n"), ("1000\n", "499500\n")],
    "CP02": [("0\n", "NONE\n")],
    "CP09": [("100000\n", str(sum(i*i for i in range(100000))) + "\n"), ("0\n", "0\n")],
    "CP11": [("2\n", "1\n0\n")],
    "CP13": [("1\n5\n", "NONE\n"), ("3\n9 9 2\n", "2\n"), ("0\n", "NONE\n")],
    "CP20": [("1000000000 999999999\n", "2\n")],
    "CP25": [("90\n", "A\n"), ("0\n", "F\n"), ("-1\n", "INVALID\n"), ("100\n", "A\n"), ("59\n", "F\n")],
    "CP28": [("65\n", "8\n"), ("5\n", "0\n"), ("17\n", "7\n"), ("64\n", "12\n")],
    "CP21": [("3\n1 2 3\n", "3 1 2\n")],
}
def run(code, tests, tag):
    src = os.path.join(D, tag + ".cpp")
    open(src, "w", newline="\n").write(code)
    wsrc = "/mnt/c" + src[2:].replace("\\", "/")
    wexe = wsrc[:-4]
    r = subprocess.run(["wsl", "bash", "-lc", f"g++ -std=c++17 -O2 '{wsrc}' -o '{wexe}' 2>&1"], capture_output=True, text=True)
    if r.returncode: return "COMPILE " + r.stdout[:200]
    fails = 0
    for inp, exp in tests:
        o = subprocess.run(["wsl", "bash", "-lc", f"timeout 2 '{wexe}'"], input=inp, capture_output=True, text=True).stdout
        if o.strip() != exp.strip(): fails += 1
    return f"{len(tests)-fails}/{len(tests)}"
for a in att:
    p = a["problem"]
    tests = [(t["input"], t["expected_output"]) for t in probs[p]["visible_tests"]] + extra.get(p, [])
    s = f'{a["seq"]:2} {p} {a["label"]:20} code={run(a["code"], tests, "c%d" % a["seq"])}'
    if a["fixed_code"]: s += " fixed=" + run(a["fixed_code"], tests, "f%d" % a["seq"])
    print(s)
