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

--wide (2026-12-03): the same review for the wider run (`mine_codenet_fix_pairs.py --out
cache/fix_pairs_codenet/wide`). The sample is drawn per SUB-RULE, not per class, from that run's
pairs, for the sub-rules named by `--rules` (default: those not yet in
`ACCEPTED_REASONS` with at least 5 pairs). Items are `FW-nnnn`; the sheets go to
cache/fix_pairs_codenet/review_wide/ and the labels to review/agent_labels_fp_wide/{A,B}/.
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


def wide_pairs(a) -> dict[str, list[dict]]:
    """Pairs of the wide run (cache/fix_pairs_codenet/wide/pairs.jsonl), by sub-rule, drawn before the
    execution check like the first review."""
    sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
    from mine_codenet_fix_pairs import ACCEPTED_REASONS, reason_kind
    by = defaultdict(list)
    for p in map(json.loads, (SRC / "wide" / "pairs.jsonl").open(encoding="utf-8")):
        by[reason_kind(p["reason"])].append(p)
    rules = a.rules.split(",") if a.rules else [k for k, v in by.items()
                                                 if len(v) >= 5 and not k.startswith(ACCEPTED_REASONS)]
    return {k: by[k] for k in sorted(rules)}


def build(a) -> int:
    global OUT
    if a.wide:
        by = wide_pairs(a)
        OUT = SRC / "review_wide"
    else:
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
        item = f"{'FW' if a.wide else 'FP'}-{n:04d}"
        base = a.cn_root / "data" / p["problem"] / "C++"
        bug = (base / f"{p['buggy']}.cpp").read_text(errors="replace")
        fix = (base / f"{p['fixed']}.cpp").read_text(errors="replace")
        diff = "".join(difflib.unified_diff(bug.splitlines(True), fix.splitlines(True), "buggy", "fixed", n=2))
        blocks.append(f"===== {item} | problem {p['problem']} | verdict before the fix: {p['buggy_status']}\n"
                      f"--- the student's fix (unified diff, buggy -> accepted):\n{diff[:1800]}\n"
                      f"--- buggy program:\n{bug[:2600]}\n")
        key[item] = {"row": f"cfp-{p['problem']}-{p['buggy']}", "draft": p["draft"],
                     **({"rule": next(k for k, v in by.items() if p in v)} if a.wide else {})}
        stmts.setdefault(p["problem"], statement(a.cn_root, p["problem"]))
    for i in range(0, len(blocks), SHARD):
        (OUT / f"shard_{i // SHARD + 1:02d}.txt").write_text("\n".join(blocks[i:i + SHARD]), encoding="utf-8", newline="\n")
    (OUT / "statements.md").write_text("\n".join(f"## {p}\n{t}\n" for p, t in sorted(stmts.items())), encoding="utf-8", newline="\n")
    (OUT / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8", newline="\n")
    print(f"{len(blocks)} items, {-(-len(blocks) // SHARD)} shards, per class {dict(Counter(p['draft'] for p in sample))}")
    if a.wide:
        print("per sub-rule", dict(Counter(v["rule"] for v in key.values())), "available", {k: len(v) for k, v in by.items()})
    return 0


def score(a) -> int:
    global OUT, LABELS
    if a.wide:
        OUT, LABELS = SRC / "review_wide", DS / "review" / "agent_labels_fp_wide"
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
        g = k.get("rule", k["draft"]) if a.wide else k["draft"]
        if x is None or y is None:
            per[g]["missing"] += 1
            continue
        agree += x == y
        if x != y:
            per[g]["A!=B"] += 1
        elif x == k["draft"]:
            per[g]["right"] += 1
        else:
            per[g][f"wrong:{x}"] += 1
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
    ap.add_argument("--wide", action="store_true", help="sample the wide run per sub-rule (see the docstring)")
    ap.add_argument("--rules", default="", help="with --wide: comma list of sub-rules to sample")
    a = ap.parse_args()
    return {"build": build, "score": score}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
