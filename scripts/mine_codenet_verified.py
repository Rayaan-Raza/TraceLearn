"""Mine real CodeNet bugs whose class is proven by one passing edit.

    wsl python3 scripts/mine_codenet_verified.py tests --cn-root /mnt/g/TraceLearn/Datasets_RAW/codenet_full/extract/Project_CodeNet
    wsl python3 scripts/mine_codenet_verified.py mine  --cn-root ... [--per-problem 200] [--workers 11]
    wsl python3 scripts/mine_codenet_verified.py summary

1. tests: per problem (`codenet_generators.GENERATORS`), the statement's samples plus seeded
   generated inputs. The expected output is the answer every one of up to 9 accepted C++
   submissions gives (CodeNet verdict metadata); a submission votes only if it reproduces every
   sample output here. An input they do not all agree on, or that fewer than 5 of them finish,
   is dropped. A problem is dropped when the agreed answer differs
   from a statement sample output or fewer than 12 tests remain.
2. mine: "Wrong Answer" and "Runtime Error" C++ submissions, de-duplicated by normalised code,
   run through `counterfactual_evidence.evidence_for` (the same runner and edit operators as every
   training row). A row is kept as `verified` when it fails a derived test and EXACTLY ONE class's
   first-set edit passes every test (`cf.classes[c].fix_all`). Its class is that class.

No label, model or human judgement is read. Raw code stays in the git-ignored cache (CodeNet
code is not redistributed). Problems reserved for the confirmatory set or already used are refused.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
import random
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

import codenet_generators as G  # noqa: E402

DS = ROOT / "data" / "misconception_dataset"
OUT = DS / "cache" / "codenet_verified"
SEED = 20261129
N_GENERATED = 24
N_REFS, MIN_REFS, MIN_TESTS = 9, 5, 12
MAX_CODE = 6000
COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)


def norm_key(code: str) -> str:
    return hashlib.md5(re.sub(r"\s+", "", COMMENT.sub("", code)).encode()).hexdigest()


def canon(out: str) -> str:
    return "\n".join(line.rstrip() for line in (out or "").replace("\r\n", "\n").strip().split("\n"))


def refused_problems() -> set[str]:
    """Confirmatory candidates (reserved or excluded) and problems already in the dataset."""
    out = {r["problem_id"] for r in csv.DictReader((DS / "confirmatory" / "candidates_v1.csv").open(encoding="utf-8"))}
    idx = DS / "annotations" / "codenet_index.csv"
    if idx.exists():
        out |= {r["source_record_id"].split(":")[1].split("/")[0] for r in csv.DictReader(idx.open(encoding="utf-8"))}
    return out


def samples(cn: Path, pid: str) -> list[dict]:
    import html
    text = (cn / "problem_descriptions" / f"{pid}.html").read_text(encoding="utf-8", errors="replace")
    pres = [html.unescape(re.sub(r"<[^>]+>", "", p)) for p in re.findall(r"(?is)<pre[^>]*>(.*?)</pre>", text)]
    heads = re.findall(r"(?i)Sample (Input|Output)\s*\d+", text)
    n = len(heads) // 2 if heads else 0
    blocks = pres[-2 * n:] if n else []
    return [{"input": blocks[2 * k].strip() + "\n", "output": blocks[2 * k + 1].strip()} for k in range(n)]


def submissions(cn: Path, pid: str, statuses: set[str]) -> list[dict]:
    rows = []
    with (cn / "metadata" / f"{pid}.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["language"] == "C++" and r["status"] in statuses:
                rows.append(r)
    return rows


def read_code(cn: Path, pid: str, sid: str) -> str | None:
    f = cn / "data" / pid / "C++" / f"{sid}.cpp"
    return f.read_text(encoding="utf-8", errors="replace") if f.exists() else None


def distinct(cn: Path, pid: str, rows: list[dict], k: int, rng: random.Random) -> list[dict]:
    rows = list(rows)
    rng.shuffle(rows)
    out, seen = [], set()
    for r in rows:
        code = read_code(cn, pid, r["submission_id"])
        if not code or len(code) > MAX_CODE:
            continue
        key = norm_key(code)
        if key in seen:
            continue
        seen.add(key)
        out.append({"sid": r["submission_id"], "status": r["status"], "code": code, "sha": key})
        if len(out) >= k:
            break
    return out


def build_tests(a) -> int:
    from sandbox_runner import RunConfig, run_many
    cfg = RunConfig(warnings_pass=False, sanitizer_pass=False, valgrind_pass=False, double_run=False,
                    stop_after_timeouts=3, keep_stdout_bytes=4000)
    refused = refused_problems()
    (OUT / "tests").mkdir(parents=True, exist_ok=True)
    rpath = OUT / "tests_report.json"
    report = json.loads(rpath.read_text(encoding="utf-8")) if rpath.exists() else {}
    for pid, gen in sorted(G.GENERATORS.items()):
        if pid in refused:
            raise SystemExit(f"{pid} is reserved or already used")
        if a.only and pid not in a.only.split(","):
            continue
        samp = samples(a.cn_root, pid)
        gr = random.Random(f"{SEED}-{pid}")
        inputs = [s["input"] for s in samp] + [gen(gr, i) for i in range(N_GENERATED)]
        refs = distinct(a.cn_root, pid, submissions(a.cn_root, pid, {"Accepted"}), N_REFS, random.Random(f"{SEED}-ref-{pid}"))
        probe = [{"input": x, "output": ""} for x in inputs]
        runs = list(run_many([(s["code"], "cpp", probe) for s in refs], cfg, workers=a.workers))
        outs = []
        for r in runs:
            if not (r.get("compile") or {}).get("ok"):
                continue
            by = {x.get("idx"): x for x in (r.get("tests") or {}).get("results", [])}
            outs.append([canon(by[i].get("stdout_head", "")) if i in by and by[i].get("status") not in
                         ("timeout", "crash", "output_limit", "skipped", None) and not by[i].get("stdout_truncated") else None
                         for i in range(len(inputs))])
        # A reference votes only if it reproduces every statement sample under this runner (one
        # "Accepted" p02641 submission prints nothing here).
        outs = [o for o in outs if all(o[k] == canon(s["output"]) for k, s in enumerate(samp))]
        tests, dropped = [], 0
        for i, x in enumerate(inputs):
            got = [o[i] for o in outs if o[i] is not None]
            if len(got) >= MIN_REFS and len(set(got)) == 1:
                tests.append({"input": x, "output": got[0]})
            else:
                dropped += 1
        bad = [k for k, s in enumerate(samp) if not any(t["input"] == s["input"] and t["output"] == canon(s["output"]) for t in tests)]
        ok = bool(samp) and not bad and len(tests) >= MIN_TESTS
        report[pid] = {"samples": len(samp), "refs_compiled": len(outs), "tests": len(tests), "dropped_inputs": dropped,
                       "bad_samples": bad, "kept": ok}
        print(pid, report[pid], flush=True)
        if ok:
            with gzip.open(OUT / "tests" / f"{pid}.json.gz", "wt", encoding="utf-8") as fh:
                json.dump(tests, fh)
    rpath.write_text(json.dumps(report, indent=1, sort_keys=True), encoding="utf-8")
    print("kept", sum(v["kept"] for v in report.values()), "of", len(report))
    return 0


def verdict(rec: dict) -> str | None:
    classes = (rec.get("cf") or {}).get("classes") or {}
    hits = [c for c, v in classes.items() if (v or {}).get("fix_all")]
    return hits[0] if len(hits) == 1 else None


def _job(job: dict) -> dict:
    import counterfactual_evidence as CF
    rec = CF.evidence_for(job)
    rec.update({"problem": job["problem"], "source_record_id": job["source_record_id"], "sha": job["sha"],
                "codenet_status": job["codenet_status"]})
    results = ((rec.get("tests") or {}).get("results")) or []
    rec["fails"] = any(r.get("status") != "pass" for r in results)
    rec["verified_class"] = verdict(rec) if rec["fails"] else None
    return rec


def mine(a) -> int:
    out = OUT / "evidence.jsonl"
    done = set()
    if out.exists():
        done = {json.loads(line)["row_id"] for line in out.open(encoding="utf-8") if line.strip()}
    jobs = []
    for f in sorted((OUT / "tests").glob("p*.json.gz")):
        pid = f.name.split(".")[0]
        if a.only and pid not in a.only.split(","):
            continue
        tests = json.load(gzip.open(f, "rt", encoding="utf-8"))
        subs = distinct(a.cn_root, pid, submissions(a.cn_root, pid, {"Wrong Answer", "Runtime Error"}), a.per_problem,
                        random.Random(f"{SEED}-wa-{pid}"))
        for s in subs:
            rid = f"cnv-{pid}-{s['sid']}"
            if rid in done:
                continue
            jobs.append({"row_id": rid, "code": s["code"], "lang": "cpp", "tests": tests, "label": None, "problem": pid,
                         "source": "CODENET_VERIFIED", "source_record_id": f"codenet:{pid}/C++/{s['sid']}.cpp",
                         "sha": s["sha"], "codenet_status": s["status"]})
    random.Random(SEED).shuffle(jobs)
    print("to run", len(jobs), Counter(j["problem"] for j in jobs).most_common(3), flush=True)
    t0, kept = time.monotonic(), Counter()
    with out.open("a", encoding="utf-8", newline="\n") as fh, ProcessPoolExecutor(max_workers=a.workers) as ex:
        futures = [ex.submit(_job, j) for j in jobs]
        for n, fut in enumerate(as_completed(futures), 1):
            rec = fut.result()
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
            if rec.get("verified_class"):
                kept[rec["verified_class"]] += 1
            if n % 50 == 0 or n == len(jobs):
                print(f"{n}/{len(jobs)} {time.monotonic() - t0:.0f}s verified {sum(kept.values())} {dict(kept)}", flush=True)
    return 0


def summary(a) -> int:
    recs = [json.loads(line) for line in (OUT / "evidence.jsonl").open(encoding="utf-8") if line.strip()]
    print("records", len(recs), "compiled", sum(bool(r.get("compiled")) for r in recs), "fail", sum(bool(r.get("fails")) for r in recs))
    c = Counter(r["verified_class"] for r in recs if r.get("verified_class"))
    print("verified", sum(c.values()), dict(c.most_common()))
    multi = Counter(len([k for k, v in ((r.get("cf") or {}).get("classes") or {}).items() if (v or {}).get("fix_all")]) for r in recs if r.get("fails"))
    print("number of classes whose edit passes everything, over failing rows:", dict(sorted(multi.items())))
    per = Counter((r["problem"], r["verified_class"]) for r in recs if r.get("verified_class"))
    for (p, k), n in sorted(per.items()):
        print(f"  {p} {k} {n}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["tests", "mine", "summary"])
    ap.add_argument("--cn-root", type=Path, default=Path("/mnt/g/TraceLearn/Datasets_RAW/codenet_full/extract/Project_CodeNet"))
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--per-problem", type=int, default=200)
    ap.add_argument("--only", default="", help="comma list of problem ids")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    return {"tests": build_tests, "mine": mine, "summary": summary}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
