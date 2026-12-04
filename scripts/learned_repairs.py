"""Learned repairs: real student fixes, applied as repair operators to every program.

    wsl python3 scripts/learned_repairs.py templates
    wsl python3 scripts/learned_repairs.py run --raw-root /mnt/g/TraceLearn/Datasets_RAW [--workers 11] [--limit N]
    python scripts/learned_repairs.py features        # -> cache/learned_repairs/features.csv

Why (docs/CLASS_BALANCE_RESEARCH.md section 8): on the weak classes the classifier's knowledge comes
from the repair evidence (`repair.*`, scripts/repair_verify.py). Its misses are rows where those
hand-written operators never find the bug: RANGE_CHECK operators produced no candidate on 68% of
the missed rows, and OFF_BY_ONE candidates fixed the first failing test on only 16% of them.

The 1,432 reviewed CodeNet student fixes (`cache/fix_pairs_codenet/accepted.jsonl`) give a second
operator set. Each fix's single token edit, with K tokens of context on the BUGGY side (identifiers
-> ID, numbers other than 0-2 -> NUM), becomes "in this context, students fixed a <class> bug like
this". For a program, every matching template yields a candidate; per class at most `CAP`
candidates, the templates seen on most problems first, measured with
`counterfactual_evidence._measure` (compile, first failing test, then all tests; the same budget
rules). No label is read.

features: per class `lrep.<cls>_tried`, `_fix_first` (capped at 3), `_fix_all`, and `lrep.n_fix_all`.
These are NaN when the row has no run record or no failing test.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import json
import os
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from learned_mutants import FIX, K, ab, norm_key, spans  # noqa: E402

DS = ROOT / "data" / "misconception_dataset"
OUT = DS / "cache" / "learned_repairs"
CAP = 8
CLASSES = ("CPP_LOOP_BOUNDARY", "CPP_OFF_BY_ONE", "CPP_ARRAY_BOUNDS", "CPP_UNINITIALIZED_VAR", "CPP_INT_OVERFLOW",
           "CPP_ASSIGN_VS_COMPARE", "CPP_RANGE_CHECK")
SHORT = {c: c[4:].lower() for c in CLASSES}


def cmd_templates(a) -> int:
    recs = [json.loads(line) for line in FIX.open(encoding="utf-8") if line.strip()]
    lib, probs = defaultdict(Counter), defaultdict(set)
    for r in recs:
        if r["verified_class"] not in CLASSES:
            continue
        base = a.cn_root / "data" / r["problem"] / "C++"
        bug, fix = (base / f"{r['buggy']}.cpp").read_text(errors="replace"), (base / f"{r['fixed']}.cpp").read_text(errors="replace")
        tb, tf = [t for t, _, _ in spans(bug)], [t for t, _, _ in spans(fix)]
        ops = [o for o in difflib.SequenceMatcher(None, tb, tf, autojunk=False).get_opcodes() if o[0] != "equal"]
        if len(ops) != 1:
            continue
        _, i1, i2, j1, j2 = ops[0]
        old, new = tb[i1:i2], tf[j1:j2]
        repl = []
        for k, t in enumerate(new):
            if ab(t) == t or t.startswith(('"', "'")):
                repl.append(("lit", t))
            elif k < len(old) and ab(old[k]) == ab(t):
                repl.append(("copy", k))
            else:
                repl = None
                break
        if repl is None or i1 < K or i2 + K > len(tb):
            continue
        key = (tuple(ab(t) for t in tb[i1 - K:i1]), tuple(ab(t) for t in old), tuple(ab(t) for t in tb[i2:i2 + K]), json.dumps(repl))
        lib[key][r["verified_class"]] += 1
        probs[key].add(r["problem"])
    out = []
    for key, cls in lib.items():
        c, n = cls.most_common(1)[0]
        if n == sum(cls.values()):
            out.append({"left": key[0], "old": key[1], "right": key[2], "repl": json.loads(key[3]), "class": c,
                        "support": n, "problems": len(probs[key])})
    out.sort(key=lambda t: (-t["problems"], -t["support"]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "templates.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    print(len(out), "repair templates", dict(Counter(t["class"] for t in out)))
    return 0


def candidates(code: str, templates: list[dict]) -> dict[str, list]:
    """Per class, up to CAP distinct repaired programs, best-supported templates first."""
    from learned_mutants import apply_templates
    out: dict[str, list] = defaultdict(list)
    seen = set()
    for cls, fixed, ti in sorted(apply_templates(code, templates), key=lambda x: x[2]):
        if len(out[cls]) >= CAP:
            continue
        k = norm_key(fixed)
        if k in seen or fixed == code:
            continue
        seen.add(k)
        out[cls].append(SimpleNamespace(code=fixed, op=f"lrep{ti}"))
    return out


def _job(job: dict) -> dict:
    import counterfactual_evidence as CF
    templates = json.loads((OUT / "templates.json").read_text(encoding="utf-8"))
    results = job["results"]
    before = {r["idx"]: r["status"] for r in results}
    first = next((i for i in sorted(before) if before[i] not in ("pass", "skipped")), None)
    rec = {"row_id": job["row_id"], "first": first, "classes": {}}
    if first is None:
        return rec
    w = CF._Work(job["tests"])
    t0 = time.monotonic()
    out: dict = {}
    try:
        cands = candidates(job["code"], templates)
        for cls in CLASSES:
            rec["classes"][cls] = CF._measure(w, cands.get(cls, []), "cpp", job["tests"], first, before,
                                              t0 + CF.TIME_BUDGET_S, out)
    finally:
        w.close()
    rec["budget_hit"] = bool(out.get("budget_hit"))
    rec["seconds"] = round(time.monotonic() - t0, 2)
    return rec


def cmd_run(a) -> int:
    import counterfactual_evidence as CF
    import merge_dataset as M
    import progpedia_oracle_tests as oracle
    from codestream_common import load_problems
    rows = [json.loads(line) for line in (DS / "annotations" / "labels.jsonl").open(encoding="utf-8") if line.strip()]
    split = {r["row_id"]: r["split"] for r in csv.DictReader((DS / "splits" / "splits.csv").open(encoding="utf-8"))}
    recs = {}
    for line in (DS / "cache" / "counterfactual" / "evidence.jsonl").open(encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            recs[r["row_id"]] = r
    out = OUT / "evidence.jsonl"
    done = {json.loads(line)["row_id"] for line in out.open(encoding="utf-8") if line.strip()} if out.exists() else set()
    index = M.load_index(a.index_csv)
    index.update(M.load_index(DS / "annotations" / "codenet_index.csv"))
    ref = M.prefetch_csv_refs(rows, index, a.raw_root)
    cs = load_problems(a.raw_root)
    bank = {f"bank-{p['id']}" if not str(p["id"]).startswith("bank-") else p["id"]: p for p in CF._load_bank()}
    synth2 = CF._synth2_tests()
    tests_of: dict = {}
    order = {"train": 0, "dev_gold": 1, "test": 2, "test_iid": 2}
    jobs = []
    for r in sorted(rows, key=lambda r: (order.get(split.get(r["row_id"]), 3), r["dataset_source"] == "SYNTHETIC", r["row_id"])):
        rid = r["row_id"]
        rr = recs.get(rid) or {}
        results = ((rr.get("tests") or {}).get("results")) or []
        if rid in done or not results:
            continue
        if r["dataset_source"] == "SYNTHETIC":
            code = (r.get("static") or {}).get("source_code")
        else:
            x = dict(r)
            x["source_code_path"] = index.get(r.get("source_record_id") or "") or r.get("source_code_path")
            code = M.resolve_code(x, a.raw_root, ref_index=ref)
        if not code:
            continue
        pid = r["problem_id"]
        if pid not in tests_of:
            try:
                tests_of[pid] = CF._tests_for(pid, cs, bank, synth2, oracle.load_tests)
            except Exception:  # noqa: BLE001
                tests_of[pid] = None
        tests = tests_of[pid]
        if not tests or len(tests) != len(results):
            continue
        jobs.append({"row_id": rid, "code": code, "tests": tests, "results": results})
        if a.limit and len(jobs) >= a.limit:
            break
    print("to run", len(jobs), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    with out.open("a", encoding="utf-8", newline="\n") as fh, ProcessPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(_job, j) for j in jobs]
        for n, f in enumerate(as_completed(futs), 1):
            fh.write(json.dumps(f.result()) + "\n")
            fh.flush()
            if n % 100 == 0 or n == len(jobs):
                print(f"{n}/{len(jobs)} {time.monotonic() - t0:.0f}s", flush=True)
    return 0


def cmd_features(a) -> int:
    recs = [json.loads(line) for line in (OUT / "evidence.jsonl").open(encoding="utf-8") if line.strip()]
    cols = [f"lrep.{SHORT[c]}_{k}" for c in CLASSES for k in ("tried", "fix_first", "fix_all")] + ["lrep.n_fix_all"]
    with (OUT / "features.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["row_id"] + cols)
        for r in recs:
            if r.get("first") is None or not r.get("classes"):
                continue
            row, n_all = [r["row_id"]], 0
            for c in CLASSES:
                v = r["classes"].get(c) or {}
                row += [float(v.get("compiled", 0) > 0), min(v.get("fix_first", 0), 3), min(v.get("fix_all", 0), 1)]
                n_all += v.get("fix_all", 0) > 0
            w.writerow(row + [n_all])
    print("features for", len(recs), "rows ->", OUT / "features.csv")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["templates", "run", "features"])
    ap.add_argument("--cn-root", type=Path, default=Path(os.path.expanduser("~/codenet/Project_CodeNet")))
    ap.add_argument("--raw-root", type=Path, default=Path("/mnt/g/TraceLearn/Datasets_RAW"))
    ap.add_argument("--index-csv", type=Path,
                    default=Path("/mnt/c/Users/rayaan/Desktop/Trace_Learn/TraceLearn/data/Data_from_Datasets/intermediate/normalized/submissions/submissions.csv"))
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    return {"templates": cmd_templates, "run": cmd_run, "features": cmd_features}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
