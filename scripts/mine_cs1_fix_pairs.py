"""CS1 student-fix pairs from ITSP and IntroClass: new intro-course C problems with labelled bugs.

    wsl python3 scripts/mine_cs1_fix_pairs.py pairs  [--root /mnt/g/TraceLearn/Datasets_RAW/cs1_pairs]
    wsl python3 scripts/mine_cs1_fix_pairs.py verify [--workers 11]
    wsl python3 scripts/mine_cs1_fix_pairs.py summary

Sources (docs/CLASS_BALANCE_RESEARCH.md section 10), cloned from GitHub into the git-ignored raw folder:
- ITSP (github.com/jyi/ITSP, MIT): 661 `<id>_buggy.c` / `<id>_correct.c` pairs from IIT Kanpur's CS-101,
  74 problems in `dataset/Lab-*/<problem>/`, tests in `dataset/test/in|out.<problem>.<k>.txt`. The
  correct file is a later save by the same student that passes every test.
- IntroClass (github.com/ProgramRepair/IntroClass, BSD-3-Clause): 6 intro C assignments; each
  student repository holds numbered versions `<problem>/<repo>/<nnn>/<problem>.c`; tests in
  `<problem>/tests/{blackbox,whitebox}/<k>.in|out`. Consecutive versions form candidate pairs.

1. pairs: the fix is labelled with `mine_codenet_fix_pairs.label` (the token labeller, plus the
   INT_OVERFLOW and OUTPUT_FORMAT rules). Only the sub-rules kept after blind review are used
   (`mine_codenet_fix_pairs.ACCEPTED_REASONS`).
2. verify: as C programs through `counterfactual_evidence.evidence_for`. The buggy version must fail
   a test and the fixed one must pass all of them.

Rows are new problems (`tl-itsp-<id>`, `tl-introclass-<name>`), so they never share a problem with
a scored row. Code stays in the git-ignored cache.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from mine_codenet_fix_pairs import ACCEPTED_REASONS, label  # noqa: E402

DS = ROOT / "data" / "misconception_dataset"
OUT = DS / "cache" / "cs1_fix_pairs"


def itsp_tests(root: Path, pid: str) -> list[dict]:
    d = root / "ITSP" / "dataset" / "test"
    tests, k = [], 1
    while (d / f"in.{pid}.{k}.txt").exists():
        tests.append({"input": (d / f"in.{pid}.{k}.txt").read_text(errors="replace"),
                      "output": (d / f"out.{pid}.{k}.txt").read_text(errors="replace")})
        k += 1
    return tests


def introclass_tests(root: Path, prob: str) -> list[dict]:
    tests = []
    for kind in ("blackbox", "whitebox"):
        d = root / "IntroClass" / prob / "tests" / kind
        if d.is_dir():
            for f in sorted(d.glob("*.in"), key=lambda x: int(re.sub(r"\D", "", x.stem) or 0)):
                o = f.with_suffix(".out")
                if o.exists():
                    tests.append({"input": f.read_text(errors="replace"), "output": o.read_text(errors="replace")})
    return tests


def cmd_pairs(a) -> int:
    out, stats = [], Counter()
    for lab in sorted((a.root / "ITSP" / "dataset").glob("Lab-*")):
        for pdir in sorted(x for x in lab.iterdir() if x.is_dir()):
            for bug in sorted(pdir.glob("*_buggy.c")):
                fix = bug.with_name(bug.name.replace("_buggy.c", "_correct.c"))
                if not fix.exists():
                    continue
                stats["itsp_pairs"] += 1
                r = label(bug.read_text(errors="replace"), fix.read_text(errors="replace"))
                if r and r[1].startswith(ACCEPTED_REASONS):
                    out.append({"source": "itsp", "problem_id": f"tl-itsp-{pdir.name}", "native": pdir.name,
                                "buggy": str(bug.relative_to(a.root)), "fixed": str(fix.relative_to(a.root)),
                                "draft": r[0], "reason": r[1]})
    ic = a.root / "IntroClass"
    for prob in ("checksum", "digits", "grade", "median", "smallest", "syllables"):
        for repo in sorted(x for x in (ic / prob).iterdir() if x.is_dir() and x.name != "tests"):
            versions = sorted(v for v in repo.iterdir() if v.is_dir() and v.name.isdigit())
            for v1, v2 in zip(versions, versions[1:]):
                f1, f2 = v1 / f"{prob}.c", v2 / f"{prob}.c"
                if not (f1.exists() and f2.exists()):
                    continue
                stats["introclass_pairs"] += 1
                r = label(f1.read_text(errors="replace"), f2.read_text(errors="replace"))
                if r and r[1].startswith(ACCEPTED_REASONS):
                    out.append({"source": "introclass", "problem_id": f"tl-introclass-{prob}", "native": prob,
                                "buggy": str(f1.relative_to(a.root)), "fixed": str(f2.relative_to(a.root)),
                                "draft": r[0], "reason": r[1]})
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "pairs.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for x in out:
            fh.write(json.dumps(x) + "\n")
    print(dict(stats), "labelled", len(out), dict(Counter((x["source"], x["draft"]) for x in out)))
    return 0


def _verify(job: dict) -> dict:
    import counterfactual_evidence as CF
    from sandbox_runner import RunConfig, run_submission
    rec = CF.evidence_for({"row_id": job["row_id"], "code": job["code"], "lang": "c", "tests": job["tests"]})
    fixed = run_submission(job["fixed_code"], "c", job["tests"],
                           RunConfig(warnings_pass=False, sanitizer_pass=False, valgrind_pass=False, double_run=False))
    res = ((rec.get("tests") or {}).get("results")) or []
    fres = ((fixed.get("tests") or {}).get("results")) or []
    rec.update({k: job[k] for k in ("problem_id", "draft", "reason", "source", "code")})
    rec["verified_class"] = job["draft"]
    rec["buggy_fails"] = bool(rec.get("compiled")) and any(x.get("status") != "pass" for x in res)
    rec["fixed_passes"] = bool(fres) and all(x.get("status") == "pass" for x in fres)
    return rec


def cmd_verify(a) -> int:
    pairs = [json.loads(line) for line in (OUT / "pairs.jsonl").open(encoding="utf-8")]
    out = OUT / "evidence.jsonl"
    done = {json.loads(line)["row_id"] for line in out.open(encoding="utf-8") if line.strip()} if out.exists() else set()
    tests, jobs = {}, []
    for p in pairs:
        rid = "cs1-" + re.sub(r"[^\w]+", "-", p["buggy"])[-60:]
        if rid in done:
            continue
        if p["problem_id"] not in tests:
            tests[p["problem_id"]] = (itsp_tests(a.root, p["native"]) if p["source"] == "itsp"
                                      else introclass_tests(a.root, p["native"]))
        if not tests[p["problem_id"]]:
            continue
        jobs.append({**p, "row_id": rid, "tests": tests[p["problem_id"]],
                     "code": (a.root / p["buggy"]).read_text(errors="replace"),
                     "fixed_code": (a.root / p["fixed"]).read_text(errors="replace")})
    print("to verify", len(jobs), flush=True)
    t0 = time.monotonic()
    with out.open("a", encoding="utf-8", newline="\n") as fh, ProcessPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(_verify, j) for j in jobs]
        for n, f in enumerate(as_completed(futs), 1):
            fh.write(json.dumps(f.result()) + "\n")
            fh.flush()
            if n % 50 == 0 or n == len(jobs):
                print(f"{n}/{len(jobs)} {time.monotonic() - t0:.0f}s", flush=True)
    return 0


def cmd_summary(a) -> int:
    recs = [json.loads(line) for line in (OUT / "evidence.jsonl").open(encoding="utf-8") if line.strip()]
    ok = [r for r in recs if r.get("buggy_fails") and r.get("fixed_passes")]
    print("records", len(recs), "verified", len(ok), "problems", len({r["problem_id"] for r in ok}))
    print("by class:", dict(Counter(r["verified_class"] for r in ok).most_common()))
    print("by source:", dict(Counter(r["source"] for r in ok)))
    with (OUT / "accepted.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for r in ok:
            fh.write(json.dumps(r) + "\n")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["pairs", "verify", "summary"])
    ap.add_argument("--root", type=Path, default=Path("/mnt/g/TraceLearn/Datasets_RAW/cs1_pairs"))
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args()
    return {"pairs": cmd_pairs, "verify": cmd_verify, "summary": cmd_summary}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
