"""Correct programs per problem, for the reference-guided evidence (`reference_diff.py`).

    wsl python3 scripts/build_reference_pool.py --raw-root /mnt/g/TraceLearn/Datasets_RAW \
        --index-csv <main checkout>/data/Data_from_Datasets/intermediate/normalized/submissions/submissions.csv

Writes (git-ignored, raw code is research-only and not redistributable):
  cache/reference_pool/pool.jsonl        {problem_id, ref_id, user, tok_hash, code}
  cache/reference_pool/exclusions.jsonl  {row_id, users, tok_hashes}

Sources, C and C++ only:
  bank-CPxx      the reference solution and the four style bases A-D (`student_specs_*`)
  PROGpedia      submissions in an ACCEPTED folder (normalized index, correct == 1)
  CodeStream     final verdict Accepted
  CodeNet        metadata status Accepted, language C++

At most `--per-problem` references per problem and language, one per user, chosen with a fixed seed.

A row never sees a reference by its own student (a stuck student has no later accepted program of
their own) or the program it was made from (a synthetic mutant's base). `exclusions.jsonl` lists, per
labelled row, the users and token hashes to leave out; the row's own code is always left out too.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from reference_diff import lex  # noqa: E402

DS = ROOT / "data" / "misconception_dataset"
OUT = DS / "cache" / "reference_pool"
SEED = 20261204


def tok_hash(code: str) -> str:
    return hashlib.sha1(" ".join(lex(code)[0]).encode()).hexdigest()[:16]


def _rows() -> list[dict]:
    rows = []
    for path in sorted((DS / "annotations").glob("tier*.jsonl")):
        rows += [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]
    return rows


def _pg_user(record_id: str) -> str | None:
    m = re.match(r"\d+/[A-Z_]+/(\d+)_\d+/", record_id or "")
    return f"pg:{m.group(1)}" if m else None


def _cn_sub(record_id: str) -> tuple[str, str] | None:
    m = re.search(r"(p\d{5})/C\+\+/(s\d+)\.cpp", record_id or "")
    return (m.group(1), m.group(2)) if m else None


def bank_pool() -> dict[str, list[dict]]:
    import student_specs_a
    import student_specs_b
    from student_specs_c import SPECS_CD
    out = {}
    for f in sorted((ROOT / "data" / "cpp_diagnostics" / "solutions").glob("CP*.cpp")):
        pid = f.stem
        refs = [{"ref_id": f"bank:{pid}:REF", "user": "bank:REF", "lang": "cpp", "code": f.read_text(encoding="utf-8")}]
        for style, src in (("A", student_specs_a.SPECS), ("B", student_specs_b.SPECS), ("C", SPECS_CD), ("D", SPECS_CD)):
            code = (src.get(pid) or {}).get(style)
            if code:
                refs.append({"ref_id": f"bank:{pid}:{style}", "user": f"bank:{style}", "lang": "cpp", "code": code})
        out[f"bank-{pid}"] = refs
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw-root", type=Path, required=True)
    ap.add_argument("--index-csv", type=Path, required=True)
    ap.add_argument("--cn-root", type=Path, default=Path(os.path.expanduser("~/codenet/Project_CodeNet")))
    ap.add_argument("--per-problem", type=int, default=30)
    a = ap.parse_args()
    csv.field_size_limit(10 ** 9)
    rng = random.Random(SEED)
    rows = _rows()
    wanted = {r["problem_id"] for r in rows}
    cands: dict[str, list[dict]] = defaultdict(list)

    # PROGpedia, from the normalized index (paths relative to the raw root)
    with a.index_csv.open(encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["dataset_source"] != "PROGPEDIA" or r["correct"] != "1" or r["language"] not in ("c", "cpp"):
                continue
            if r["problem_id"] not in wanted:
                continue
            path = a.raw_root / r["source_code_path"]
            if not path.is_file():
                continue
            cands[r["problem_id"]].append({"ref_id": r["source_record_id"], "user": _pg_user(r["source_record_id"]),
                                           "lang": r["language"], "path": str(path)})

    # CodeStream
    from codestream_common import load_submissions
    cs_user, cs_hash_user = {}, {}
    for s in load_submissions(a.raw_root):
        cs_user[s.source_submission_id] = s.user_id
        cs_hash_user[hashlib.sha256(s.user_id.encode()).hexdigest()] = s.user_id
        if s.problem_id in wanted and s.verdict.strip().lower() == "accepted" and s.code:
            cands[s.problem_id].append({"ref_id": s.source_submission_id, "user": f"cs:{s.user_id}", "lang": s.language,
                                        "code": s.code})

    # CodeNet
    cn_user: dict[str, str] = {}
    for pid in sorted(p for p in wanted if p.startswith("tl-codenet-")):
        p = pid[len("tl-codenet-"):]
        meta = a.cn_root / "metadata" / f"{p}.csv"
        if not meta.is_file():
            continue
        with meta.open(encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                if r["language"] != "C++":
                    continue
                cn_user[r["submission_id"]] = r["user_id"]
                if r["status"] == "Accepted":
                    path = a.cn_root / "data" / p / "C++" / f"{r['submission_id']}.cpp"
                    cands[pid].append({"ref_id": f"{p}/{r['submission_id']}", "user": f"cn:{r['user_id']}", "lang": "cpp",
                                     "path": str(path)})

    pool: dict[str, list[dict]] = dict(bank_pool())
    for pid, lst in cands.items():
        rng.shuffle(lst)
        seen, kept = set(), []
        for c in lst:
            if sum(k["lang"] == c["lang"] for k in kept) >= a.per_problem:
                continue
            if (c["user"], c["lang"]) in seen:
                continue
            code = c.get("code")
            if code is None:
                try:
                    code = Path(c["path"]).read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
            if not code.strip():
                continue
            seen.add((c["user"], c["lang"]))
            kept.append({"ref_id": c["ref_id"], "user": c["user"], "lang": c["lang"], "code": code})
        pool[pid] = kept

    OUT.mkdir(parents=True, exist_ok=True)
    n = 0
    with (OUT / "pool.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for pid in sorted(pool):
            for ref in pool[pid]:
                fh.write(json.dumps({"problem_id": pid, **ref, "tok_hash": tok_hash(ref["code"])}) + "\n")
                n += 1

    # per-row exclusions
    fine = {}
    fp = DS / "cache" / "learned_pairs" / "fine_code.jsonl"
    if fp.exists():
        fine = {r["row_id"]: r["fine_code"] for r in map(json.loads, fp.open(encoding="utf-8"))}
    unresolved = defaultdict(int)
    with (OUT / "exclusions.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            rid, src = r["row_id"], r.get("source_record_id") or ""
            users, hashes = set(), set()
            if r["dataset_source"] == "PROGPEDIA":
                u = _pg_user(src)
                users |= {u} if u else set()
            elif r["dataset_source"] == "CODESTREAM" or rid.startswith("mut-"):
                if src in cs_user:
                    users.add(f"cs:{cs_user[src]}")
                h = ((r.get("meta") or {}).get("user_id_hash") or "")
                if h in cs_hash_user:
                    users.add(f"cs:{cs_hash_user[h]}")
            elif r["dataset_source"] == "CODENET" or rid.startswith("stu-cn-"):
                got = _cn_sub(src)
                if got and got[1] in cn_user:
                    users.add(f"cn:{cn_user[got[1]]}")
            m = re.match(r"stu-(?:tb-)?cp\d\d-([a-d])", rid)
            if m:
                users.add(f"bank:{m.group(1).upper()}")
            if rid in fine:
                hashes.add(tok_hash(fine[rid]))
            code = (r.get("static") or {}).get("source_code")
            if code:
                hashes.add(tok_hash(code))
            if not users and r["problem_id"] in pool and not rid.startswith(("stu-lp-", "stu-s2")):
                unresolved[rid.split("-")[0]] += 1
            fh.write(json.dumps({"row_id": rid, "users": sorted(users), "tok_hashes": sorted(hashes)}) + "\n")
    cover = defaultdict(int)
    for pid, lst in pool.items():
        cover["0" if not lst else "1-4" if len(lst) < 5 else "5+"] += 1
    print(f"{n} references for {len(pool)} problems; problems by pool size {dict(cover)}; "
          f"rows with no resolved user (by family) {dict(unresolved)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
