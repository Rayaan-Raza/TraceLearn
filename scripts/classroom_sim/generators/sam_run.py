import json, subprocess, os, glob
here = os.path.dirname(os.path.abspath(__file__))
P = {p["id"]: p for p in json.load(open(os.path.join(here, "..", "problems_student_view.json"), encoding="utf8"))["problems"]}
extra = {
    "CP09": [("100000\n", str(sum(i*i for i in range(100000))) + "\n")],
    "CP34": [("10 18\n", "1000000000000000000\n")],
    "CP05": [("1\n", "IN\n")],
    "CP02": [("2\n-5 -3\n", "-3\n")],
    "CP13": [("3\n9 9 2\n", "2\n"), ("2\n5 5\n", "NONE\n")],
    "CP30": [("ab cd ef\n", "OK\n")],
    "CP01": [("1000\n", "499500\n")],
}
wd = subprocess.run(["wsl", "wslpath", here.replace("\\", "/")], capture_output=True, text=True).stdout.strip()
for b in sorted(glob.glob(os.path.join(here, "*.bin"))):
    name = os.path.basename(b)
    pid = name.split("_")[1].split(".")[0]
    tests = [(t["input"], t["expected_output"]) for t in P[pid]["visible_tests"]] + extra.get(pid, [])
    res = []
    for inp, exp in tests:
        try:
            r = subprocess.run(["wsl", "bash", "-c", f"cd '{wd}' && timeout 2 ./{name}"], input=inp, capture_output=True, text=True, timeout=10)
            ok = r.stdout.strip() == exp.strip()
            res.append("P" if ok else ("T" if r.returncode == 124 else "F"))
        except Exception:
            res.append("T")
    print(name, "".join(res))
