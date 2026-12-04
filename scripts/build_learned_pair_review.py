"""Blind review of the generated buggy/fine pairs (tier0f, `stu-lp-*`): does each class's generator
make bugs of that class?

    wsl python3 scripts/build_learned_pair_review.py [--per-class 20] [--decoys 20]
    python scripts/build_learned_pair_review.py score

build: `--per-class` pairs per generated class from annotations/tier0f_learned_pairs.jsonl, plus
`--decoys` real fix pairs of OTHER classes (cache/fix_pairs_codenet/accepted*.jsonl), shuffled
together, so a reviewer cannot tell the class from which sheet an item is on. Each item shows the
buggy program and the edit that makes it correct (unified diff, buggy -> correct), with no class.
Written to cache/learned_pairs_review/ (shards and a private key.json).

score: reads review/agent_labels_lp/{A,B}/*.json (item -> [class, confidence, note]) and reports, per
generated class, how often the agreed label (A = B) equals the generator's class. Plan rule: keep a
class's generator only at 0.8 or above. Decoy accuracy is reported as the control.
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import random
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DS = ROOT / "data" / "misconception_dataset"
OUT = DS / "cache" / "learned_pairs_review"
LABELS = DS / "review" / "agent_labels_lp"
SEED = 20261204
SHARD = 30


def diff(bug: str, fix: str) -> str:
    return "".join(difflib.unified_diff(bug.splitlines(True), fix.splitlines(True), "buggy", "correct", n=2))


def build(a) -> int:
    rng = random.Random(SEED)
    rows = [json.loads(line) for line in (DS / "annotations" / "tier0f_learned_pairs.jsonl").open(encoding="utf-8")]
    fine = {r["row_id"]: r["fine_code"] for r in map(json.loads, (DS / "cache" / "learned_pairs" / "fine_code.jsonl")
                                                     .open(encoding="utf-8"))}
    by = defaultdict(list)
    for r in rows:
        r["meta"]["fine_code"] = r["meta"].get("fine_code") or fine[r["row_id"]]
        by[r["label"]].append(r)
    items = []
    for lab in sorted(by):
        pool = list(by[lab])
        rng.shuffle(pool)
        for r in pool[: a.per_class]:
            items.append({"row": r["row_id"], "draft": lab, "kind": "generated",
                          "bug": r["static"]["source_code"], "fix": r["meta"]["fine_code"]})
    gen_classes = set(by)
    dec = []
    for name in ("accepted.jsonl", "accepted_wide.jsonl"):
        f = DS / "cache" / "fix_pairs_codenet" / name
        if f.exists():
            dec += [json.loads(line) for line in f.open(encoding="utf-8")]
    dec = [p for p in dec if p["verified_class"] not in gen_classes]
    rng.shuffle(dec)
    per_dec = Counter()
    cap = max(1, a.decoys // 5)
    for p in dec:
        if sum(per_dec.values()) >= a.decoys or per_dec[p["verified_class"]] >= cap:
            continue
        base = a.cn_root / "data" / p["problem"] / "C++"
        try:
            bug = (base / f"{p['buggy']}.cpp").read_text(errors="replace")
            fix = (base / f"{p['fixed']}.cpp").read_text(errors="replace")
        except OSError:
            continue
        per_dec[p["verified_class"]] += 1
        items.append({"row": p["row_id"], "draft": p["verified_class"], "kind": "decoy", "bug": bug, "fix": fix})
    rng.shuffle(items)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("shard_*.txt"):
        old.unlink()
    blocks, key = [], {}
    for n, it in enumerate(items, 1):
        item = f"LP-{n:04d}"
        blocks.append(f"===== {item}\n--- the edit that makes it correct (unified diff, buggy -> correct):\n"
                      f"{diff(it['bug'], it['fix'])[:1800]}\n--- buggy program:\n{it['bug'][:2600]}\n")
        key[item] = {k: it[k] for k in ("row", "draft", "kind")}
    for i in range(0, len(blocks), SHARD):
        (OUT / f"shard_{i // SHARD + 1:02d}.txt").write_text("\n".join(blocks[i:i + SHARD]), encoding="utf-8", newline="\n")
    (OUT / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8", newline="\n")
    print(f"{len(items)} items in {-(-len(items) // SHARD)} shards:",
          dict(Counter((v["kind"], v["draft"][4:]) for v in key.values())))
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
        g = f"{k['kind']}:{k['draft']}"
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
    for g, c in sorted(per.items()):
        decided = sum(v for kk, v in c.items() if kk == "right" or kk.startswith("wrong"))
        prec = round(c["right"] / decided, 3) if decided else None
        report[g] = {"precision_on_agreed": prec, **dict(c),
                     **({"keep": prec is not None and prec >= 0.8} if g.startswith("generated") else {})}
    out = {"items": len(key), "A=B": agree, "per_class": report}
    LABELS.mkdir(parents=True, exist_ok=True)
    (LABELS / "generator_precision.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", nargs="?", default="build", choices=["build", "score"])
    ap.add_argument("--cn-root", type=Path, default=Path(os.path.expanduser("~/codenet/Project_CodeNet")))
    ap.add_argument("--per-class", type=int, default=20)
    ap.add_argument("--decoys", type=int, default=20)
    a = ap.parse_args()
    return {"build": build, "score": score}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
