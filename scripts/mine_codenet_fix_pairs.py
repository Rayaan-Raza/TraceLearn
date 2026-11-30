"""Real bugs labelled by the student's own fix, from CodeNet: same-user Wrong Answer -> Accepted pairs.

    wsl python3 scripts/mine_codenet_fix_pairs.py pairs  [--cn-root ~/codenet/Project_CodeNet] [--cap 15]
    wsl python3 scripts/mine_codenet_fix_pairs.py verify [--workers 11]
    wsl python3 scripts/mine_codenet_fix_pairs.py summary

Extends `scripts/mine_fix_pairs.py` (ProgPedia / CodeStream attempt pairs, commit 63470af) to
CodeNet, after FixEval and Codeflaws (docs/CLASS_BALANCE_RESEARCH.md). The label comes from the
edit that fixed the program, read with that script's token labeller (`mine_fix_pairs.classify`:
one contiguous token edit), plus two rules it lacks:

- CPP_INT_OVERFLOW: every edit only widens an integer type (`int` -> `long long` / `long` /
  `int64_t`), or adds a `(long long)` cast or an `LL` suffix;
- CPP_OUTPUT_FORMAT (split class, docs/OTHER_ERROR_SPLIT.md): one edit that changes only printed
  text with no digit changed, or adds `endl` / `"\\n"` / a space to an output statement, or deletes
  a `freopen` call.

A pair the labeller calls CPP_OTHER_ERROR is not used: the aim is real rows for the named classes.

1. pairs: for every problem with derived tests (`cache/codenet_verified/tests`), each user's C++
   submissions sorted by time; the user's first Accepted after a Wrong Answer or Runtime Error forms
   the pair. At most `--cap` pairs per class per problem (fixed seed). Reserved or used problems are
   refused.
2. verify: the buggy program runs through `counterfactual_evidence.evidence_for` (the training rows'
   runner and repairs) and must fail a derived test; the accepted program must pass every derived
   test. The accepted program is the buggy one plus the labelled edit, so that edit fixes every
   failing test.

Rule precision is then measured by blind review before any row is used. Raw code stays in the
git-ignored cache.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import gzip
import json
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from mine_fix_pairs import classify as token_classify, tokens  # noqa: E402

DS = ROOT / "data" / "misconception_dataset"
TESTS = DS / "cache" / "codenet_verified" / "tests"
OUT = DS / "cache" / "fix_pairs_codenet"
SEED = 20261130
WIDE = {("int",): {("long", "long"), ("long",), ("int64_t",), ("ll",), ("LL",), ("long", "long", "int")}}
OUT_TOKENS = {"cout", "printf", "puts"}


def _ops(old: list[str], new: list[str]):
    return [o for o in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes() if o[0] != "equal"]


def _is_widening(old: list[str], new: list[str], op) -> bool:
    tag, i1, i2, j1, j2 = op
    a, b = tuple(old[i1:i2]), tuple(new[j1:j2])
    if tag == "replace" and b in WIDE.get(a, set()):
        return True
    if tag == "insert" and b in {("(", "long", "long", ")"), ("1LL", "*"), ("(", "ll", ")")}:
        return True
    if tag == "replace" and len(a) == len(b) == 1 and re.fullmatch(r"\d+", a[0]) and b[0] in (a[0] + "LL", a[0] + "ll"):
        return True
    return False


def _statement_tokens(toks: list[str], at: int) -> list[str]:
    lo = at
    while lo > 0 and toks[lo - 1] not in (";", "{", "}"):
        lo -= 1
    hi = at
    while hi < len(toks) and toks[hi] not in (";", "{", "}"):
        hi += 1
    return toks[lo:hi]


def _is_output_only(old: list[str], new: list[str], op) -> bool:
    tag, i1, i2, j1, j2 = op
    a, b = old[i1:i2], new[j1:j2]
    stmt = set(_statement_tokens(old, i1))
    if not stmt & OUT_TOKENS and not (tag == "delete" and "freopen" in a):
        return False
    if tag == "delete" and "freopen" in a:
        return True
    lits = lambda xs: [x for x in xs if x.startswith('"')]
    if tag == "replace" and a and b and all(x.startswith('"') for x in a + b):
        da, db = re.sub(r"\D", "", "".join(a)), re.sub(r"\D", "", "".join(b))
        return da == db
    if tag == "insert" and b and set(b) <= {"<<", "endl", '"\\n"', '" "', "'\\n'", "' '"}:
        return True
    return bool(lits(a + b)) and False


def label(buggy: str, fixed: str) -> tuple[str, str] | None:
    """(class, reason) for a fix, or None when it is not one of the named classes."""
    old, new = tokens(buggy), tokens(fixed)
    ops = _ops(old, new)
    if not ops or len(ops) > 4:
        return None
    if all(_is_widening(old, new, op) for op in ops):
        return "CPP_INT_OVERFLOW", "integer type widened"
    if len(ops) == 1 and _is_output_only(old, new, ops[0]):
        return "CPP_OUTPUT_FORMAT", "only printed text changed"
    r = token_classify(old, new)
    if r and r[0] != "CPP_OTHER_ERROR":
        return r
    return None


def cmd_pairs(a) -> int:
    from mine_codenet_verified import refused_problems
    refused = refused_problems()
    rng = random.Random(SEED)
    OUT.mkdir(parents=True, exist_ok=True)
    out, stats = [], Counter()
    for t in sorted(TESTS.glob("p*.json.gz")):
        pid = t.name.split(".")[0]
        if pid in refused:
            raise SystemExit(f"{pid} is reserved or already used")
        subs = defaultdict(list)
        with (a.cn_root / "metadata" / f"{pid}.csv").open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["language"] == "C++":
                    subs[r["user_id"]].append((int(r["date"]), r["status"], r["submission_id"]))
        by_class = defaultdict(list)
        for user, ss in sorted(subs.items()):
            ss.sort()
            for i in range(1, len(ss)):
                if ss[i][1] != "Accepted":
                    continue
                if ss[i - 1][1] in ("Wrong Answer", "Runtime Error"):
                    fa = a.cn_root / "data" / pid / "C++" / f"{ss[i - 1][2]}.cpp"
                    fb = a.cn_root / "data" / pid / "C++" / f"{ss[i][2]}.cpp"
                    if fa.exists() and fb.exists():
                        ca, cb = fa.read_text(errors="replace"), fb.read_text(errors="replace")
                        stats["pairs"] += 1
                        if len(ca) <= 6000:
                            r = label(ca, cb)
                            if r:
                                by_class[r[0]].append({"problem": pid, "user": user, "buggy": ss[i - 1][2],
                                                       "fixed": ss[i][2], "buggy_status": ss[i - 1][1],
                                                       "draft": r[0], "reason": r[1]})
                break   # the user's first Accepted ends the streak
        for k, items in sorted(by_class.items()):
            stats[f"candidates:{k}"] += len(items)
            rng.shuffle(items)
            out += items[: a.cap]
    rng.shuffle(out)
    with (OUT / "pairs.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for x in out:
            fh.write(json.dumps(x) + "\n")
    print(dict(stats))
    print("kept", len(out), dict(Counter(x["draft"] for x in out)))
    return 0


def _verify(job: dict) -> dict:
    import counterfactual_evidence as CF
    from sandbox_runner import RunConfig, run_submission
    rec = CF.evidence_for({"row_id": job["row_id"], "code": job["code"], "lang": "cpp", "tests": job["tests"]})
    fixed = run_submission(job["fixed_code"], "cpp", job["tests"],
                           RunConfig(warnings_pass=False, sanitizer_pass=False, valgrind_pass=False, double_run=False))
    res = ((rec.get("tests") or {}).get("results")) or []
    fres = ((fixed.get("tests") or {}).get("results")) or []
    rec.update({k: job[k] for k in ("problem", "draft", "reason", "buggy", "fixed", "source_record_id")})
    rec["buggy_fails"] = any(x.get("status") != "pass" for x in res)
    rec["fixed_passes"] = bool(fres) and all(x.get("status") == "pass" for x in fres)
    classes = (rec.get("cf") or {}).get("classes") or {}
    hits = [c for c, v in classes.items() if (v or {}).get("fix_all")]
    rec["repair_override"] = hits[0] if len(hits) == 1 else None
    return rec


def cmd_verify(a) -> int:
    pairs = [json.loads(line) for line in (OUT / "pairs.jsonl").open(encoding="utf-8")]
    out = OUT / "evidence.jsonl"
    done = {json.loads(line)["row_id"] for line in out.open(encoding="utf-8") if line.strip()} if out.exists() else set()
    tests, jobs = {}, []
    for p in pairs:
        rid = f"cfp-{p['problem']}-{p['buggy']}"
        if rid in done:
            continue
        if p["problem"] not in tests:
            tests[p["problem"]] = json.load(gzip.open(TESTS / f"{p['problem']}.json.gz", "rt", encoding="utf-8"))
        base = a.cn_root / "data" / p["problem"] / "C++"
        jobs.append({**p, "row_id": rid, "tests": tests[p["problem"]],
                     "code": (base / f"{p['buggy']}.cpp").read_text(errors="replace"),
                     "fixed_code": (base / f"{p['fixed']}.cpp").read_text(errors="replace"),
                     "source_record_id": f"codenet:{p['problem']}/C++/{p['buggy']}.cpp"})
    print("to verify", len(jobs), flush=True)
    t0 = time.monotonic()
    with out.open("a", encoding="utf-8", newline="\n") as fh, ProcessPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(_verify, j) for j in jobs]
        for n, f in enumerate(as_completed(futs), 1):
            fh.write(json.dumps(f.result()) + "\n")
            fh.flush()
            if n % 100 == 0 or n == len(jobs):
                print(f"{n}/{len(jobs)} {time.monotonic() - t0:.0f}s", flush=True)
    return 0


# Sub-rules kept after blind review (review/agent_labels_fp/rule_precision.json, 2026-11-30): a sub-rule
# is kept when two annotators' agreed label equals the draft on at least 80% of its sample. Dropped:
# "constant moved by one" outside an `if` (4/7), "condition constant" (0/5, reviewers call it
# OFF_BY_ONE), and both WRONG_LOOP_DIR sub-rules (5/15).
ACCEPTED_REASONS = ("loop operator", "integer type", "initialiser added", "assignment in", "array size",
                    "only printed", "+/-1 added", "+/-1 removed", "condition operator")


def accepted(rec: dict) -> bool:
    return bool(rec.get("buggy_fails") and rec.get("fixed_passes")) and rec.get("reason", "").startswith(ACCEPTED_REASONS)


def cmd_accept(a) -> int:
    """Write the accepted, execution-verified pairs as run records with `verified_class` (the input of
    `build_codenet_verified_rows.py --src`)."""
    recs = [json.loads(line) for line in (OUT / "evidence.jsonl").open(encoding="utf-8") if line.strip()]
    keep = [dict(r, verified_class=r["draft"]) for r in recs if accepted(r)]
    with (OUT / "accepted.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for r in keep:
            fh.write(json.dumps(r) + "\n")
    print("accepted", len(keep), dict(Counter(r["draft"] for r in keep).most_common()),
          "problems", len({r["problem"] for r in keep}),
          "repair rule already names", sum(r["repair_override"] == r["draft"] for r in keep))
    return 0


def cmd_summary(a) -> int:
    recs = [json.loads(line) for line in (OUT / "evidence.jsonl").open(encoding="utf-8") if line.strip()]
    ok = [r for r in recs if r.get("buggy_fails") and r.get("fixed_passes")]
    print("records", len(recs), "verified (buggy fails, fix passes)", len(ok), "problems", len({r["problem"] for r in ok}))
    print("by draft class:", dict(Counter(r["draft"] for r in ok).most_common()))
    print("repair rule already names the same class:",
          dict(Counter(r["draft"] for r in ok if r["repair_override"] == r["draft"]).most_common()))
    print("failed verification:", dict(Counter((r["draft"], "buggy passes" if not r.get("buggy_fails") else "fix fails")
                                               for r in recs if not (r.get("buggy_fails") and r.get("fixed_passes")))))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["pairs", "verify", "summary", "accept"])
    ap.add_argument("--cn-root", type=Path, default=Path(os.path.expanduser("~/codenet/Project_CodeNet")))
    ap.add_argument("--cap", type=int, default=15)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args()
    return {"pairs": cmd_pairs, "verify": cmd_verify, "summary": cmd_summary, "accept": cmd_accept}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
