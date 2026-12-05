import json, os, subprocess
d = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(d, "..", "student_omar.json"), encoding="utf8"))
P = {p["id"]: p for p in json.load(open(os.path.join(d, "..", "problems_student_view.json"), encoding="utf8"))["problems"]}
extra = {"CP09": [("100000\n", "333328333350000\n")], "CP02": [("3\n-5 -9 -2\n", "-2\n")],
         "CP08": [("4\n3 1 3 2\n3\n", "0\n")], "CP05": [("1\n", "IN\n")], "CP22": [("4\n1 2 3 4\n2\n", "7\n")]}
def wsl(p): return "/mnt/" + p[0].lower() + p[2:].replace("\\", "/")
for a in S["attempts"]:
    for kind in ("code", "fixed_code"):
        src = a[kind]
        if src is None: continue
        fn = os.path.join(d, f"s{a['seq']}_{kind}.cpp")
        open(fn, "w", newline="\n").write(src)
        exe = wsl(fn)[:-4]
        r = subprocess.run(["wsl", "bash", "-lc", f"g++ -std=c++17 -O2 '{wsl(fn)}' -o '{exe}' 2>&1"], capture_output=True, text=True)
        if r.returncode: print(a["seq"], kind, "COMPILE FAIL", r.stdout); continue
        res = []
        for t in P[a["problem"]]["visible_tests"] + [{"input": i, "expected_output": o} for i, o in extra.get(a["problem"], [])]:
            r = subprocess.run(["wsl", "bash", "-lc", f"'{exe}'"], input=t["input"], capture_output=True, text=True, timeout=10)
            res.append(r.stdout.strip() == t["expected_output"].strip())
        print(a["seq"], a["problem"], a["label"], kind, res)
