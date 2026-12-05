import json, subprocess, os
base = r"C:\Users\rayaan\AppData\Local\Temp\claude\84b869785aff7fa7\6e3637b6-03d3-4f4e-b6e0-05b203f08677\scratchpad\classroom"
probs = {p["id"]: p for p in json.load(open(os.path.join(base, "problems_student_view.json"), encoding="utf8"))["problems"]}
d = json.load(open(os.path.join(base, "student_maya.json"), encoding="utf8"))
work = os.path.join(base, "maya_work")
extra = {"CP09": [("100000\n", "333328333350000\n")]}
def wsl(p): return "/mnt/c" + p[2:].replace("\\", "/")
for a in d["attempts"]:
    for kind, src in (("code", a["code"]), ("fixed", a["fixed_code"] or a["code"])):
        fn = os.path.join(work, f"s{a['seq']}_{kind}.cpp")
        open(fn, "w", newline="\n").write(src)
        exe = wsl(fn)[:-4]
        r = subprocess.run(["wsl", "bash", "-lc", f"g++ -std=c++17 -O2 '{wsl(fn)}' -o '{exe}'"], capture_output=True, text=True)
        if r.returncode: print(a["seq"], kind, "COMPILE FAIL", r.stderr[:300]); continue
        res = []
        tests = [(t["input"], t["expected_output"]) for t in probs[a["problem"]]["visible_tests"]] + extra.get(a["problem"], [])
        for inp, exp in tests:
            try:
                r = subprocess.run(["wsl", "bash", "-lc", f"timeout 2 '{exe}'"], input=inp, capture_output=True, text=True, timeout=10)
                res.append(r.stdout.strip() == exp.strip())
            except Exception:
                res.append(False)
        print(a["seq"], a["problem"], a["label"], kind, res)
