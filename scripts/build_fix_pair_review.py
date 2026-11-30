"""Blind review sample of the CodeNet fix pairs, to measure each diff rule's precision.

    wsl python3 scripts/build_fix_pair_review.py [--per-class 15]
    python scripts/build_fix_pair_review.py score

build: a fixed-seed sample of `--per-class` pairs per draft class from
cache/fix_pairs_codenet/pairs.jsonl. Each item shows the statement, the buggy program and the
student's own fix as a unified diff, with no draft class. It is written to
cache/fix_pairs_codenet/review/ as shards, statements.md and a private key.json.

score: reads two annotators' files (review/agent_labels_fp/{A,B}/*.json), takes their consensus
(A = B), and reports per draft class how often the consensus equals the draft, which is the rule's
precision.
"""
from __future__ import annotations

import argparse
import difflib
import html
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DS = ROOT / "data" / "misconception_dataset"
SRC = DS / "cache" / "fix_pairs_codenet"
OUT = SRC / "review"
LABELS = DS / "review" / "agent_labels_fp"
SEED = 20261130
SHARD = 45


def statement(cn: Path, pid: str) -> str:
    f = cn / "problem_descriptions" / f"{pid}.html"
    if not f.exists():
        return ""
    t = f.read_text(encoding="utf-8", errors="replace")
    i = t.rfind("Problem Statement")
    body = t[i:] if i >= 0 else t
    j = body.find("Sample Input")
    body = body[:j] if j > 0 else body
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", html.unescape(re.sub(r"<[^>]+>", " ", body)))).strip()[:1500]


def build(a) -> int:
    pairs = [json.loads(line) for line in (SRC / "pairs.jsonl").open(encoding="utf-8")]
    by = defaultdict(list)
    for p in pairs:
        by[p["draft"]].append(p)
    rng = random.Random(SEED)
    sample = []
    for k in sorted(by):
        items = list(by[k])
        rng.shuffle(items)
        sample += items[: a.per_class]
    rng.shuffle(sample)
    OUT.mkdir(parents=True, exist_ok=True)
    blocks, key, stmts = [], {}, {}
    for n, p in enumerate(sample, 1):
        item = f"FP-{n:04d}"
        base = a.cn_root / "data" / p["problem"] / "C++"
        bug = (base / f"{p['buggy']}.cpp").read_text(errors="replace")
        fix = (base / f"{p['fixed']}.cpp").read_text(errors="replace")
        diff = "".join(difflib.unified_diff(bug.splitlines(True), fix.splitlines(True), "buggy", "fixed", n=2))
        blocks.append(f"===== {item} | problem {p['problem']} | verdict before the fix: {p['buggy_status']}\n"
                      f"--- the student's fix (unified diff, buggy -> accepted):\n{diff[:1800]}\n"
                      f"--- buggy program:\n{bug[:2600]}\n")
        key[item] = {"row": f"cfp-{p['problem']}-{p['buggy']}", "draft": p["draft"]}
        stmts.setdefault(p["problem"], statement(a.cn_root, p["problem"]))
    for i in range(0, len(blocks), SHARD):
        (OUT / f"shard_{i // SHARD + 1:02d}.txt").write_text("\n".join(blocks[i:i + SHARD]), encoding="utf-8", newline="\n")
    (OUT / "statements.md").write_text("\n".join(f"## {p}\n{t}\n" for p, t in sorted(stmts.items())), encoding="utf-8", newline="\n")
    (OUT / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8", newline="\n")
    print(f"{len(blocks)} items, {-(-len(blocks) // SHARD)} shards, per class {dict(Counter(p['draft'] for p in sample))}")
    return 0


def score(a) -> int:
    key = json.loads((OUT / "key.json").read_text(encoding="utf-8"))
    lab = {}
    for who in ("A", "B"):
        lab[who] = {}
        for f in sorted((LABELS / who).glob("*.json")):
            lab[who].update(json.loads(f.read_text(encoding="utf-8")))
    per = defaultdict(Counter)
    agree = 0
    for item, k in key.items():
        x, y = lab["A"].get(item, [None])[0], lab["B"].get(item, [None])[0]
        if x is None or y is None:
            per[k["draft"]]["missing"] += 1
            continue
        agree += x == y
        if x != y:
            per[k["draft"]]["A!=B"] += 1
        elif x == k["draft"]:
            per[k["draft"]]["right"] += 1
        else:
            per[k["draft"]][f"wrong:{x}"] += 1
    report = {}
    for k, c in sorted(per.items()):
        decided = sum(v for kk, v in c.items() if kk == "right" or kk.startswith("wrong"))
        report[k] = {"precision_on_agreed": round(c["right"] / decided, 3) if decided else None, **dict(c)}
    out = {"items": len(key), "A=B": agree, "per_rule": report}
    (LABELS / "rule_precision.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", nargs="?", default="build", choices=["build", "score"])
    ap.add_argument("--cn-root", type=Path, default=Path(os.path.expanduser("~/codenet/Project_CodeNet")))
    ap.add_argument("--per-class", type=int, default=15)
    a = ap.parse_args()
    return {"build": build, "score": score}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
