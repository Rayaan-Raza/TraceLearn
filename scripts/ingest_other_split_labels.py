"""Turn the OUTPUT_FORMAT annotations into split decisions (`annotations/label_split_decisions.jsonl`).

    python scripts/ingest_other_split_labels.py

Inputs, per pool (`train`, `heldout`): the two annotators' files under
`review/agent_labels_of/{A,B}` (`heldout_A`, `heldout_B` for the held-out pool), the adjudicator's
files under `C` / `heldout_C`, and the pool's private `key.json` (item -> row) in the cache.

Rule: an item becomes `CPP_OUTPUT_FORMAT` when A and B both say so, or when they disagree and the
blind adjudicator C says so. Every other outcome leaves the row `CPP_OTHER_ERROR`; named-class or
UNCERTAIN answers never relabel anything here (that needs the human review route in
`label_review_decisions.jsonl`).

Writes `annotations/label_split_decisions.jsonl` (row_id, from, label, how, item_id, provenance)
and `review/agent_labels_of/consensus.json` with agreement statistics. Provenance is explicit:
two annotator agents of the same model plus a blind adjudicator, not independent human review.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DS = ROOT / "data" / "misconception_dataset"
REVIEW = DS / "review" / "agent_labels_of"
FORMAT, OTHER = "CPP_OUTPUT_FORMAT", "CPP_OTHER_ERROR"
SIGNED = ("agent consensus: two annotator agents (same model, separate runs, blind to each other) and a blind "
          "adjudicator on disagreements; review/OUTPUT_FORMAT_PROTOCOL.md; not independent human review")
POOLS = {"train": ("A", "B", "C"), "heldout": ("heldout_A", "heldout_B", "heldout_C")}


def load(folder: Path) -> dict[str, list]:
    out: dict[str, list] = {}
    for f in sorted(folder.glob("*.json")):
        out.update(json.loads(f.read_text(encoding="utf-8")))
    return out


def kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[c] * cb[c] for c in set(a) | set(b)) / n ** 2
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def main() -> int:
    decisions, report = [], {}
    for pool, (da, db, dc) in POOLS.items():
        key = json.loads((DS / "cache" / "split_other" / f"pool_{pool}" / "key.json").read_text(encoding="utf-8"))
        A, B, C = load(REVIEW / da), load(REVIEW / db), load(REVIEW / dc)
        missing = sorted(set(key) - set(A) | set(key) - set(B))
        if missing:
            raise SystemExit(f"{pool}: {len(missing)} item(s) lack an A or B label, e.g. {missing[:3]}")
        disagree = [i for i in key if A[i][0] != B[i][0]]
        unresolved = [i for i in disagree if i not in C]
        if unresolved:
            raise SystemExit(f"{pool}: {len(unresolved)} disagreement(s) without an adjudication, e.g. {unresolved[:3]}")
        how = Counter()
        for item, rid in sorted(key.items()):
            if A[item][0] == B[item][0]:
                label, rule = A[item][0], "A=B"
            else:
                label, rule = C[item][0], "C"
            if label == FORMAT:
                decisions.append({"row_id": rid, "from": OTHER, "label": FORMAT, "how": rule, "pool": pool,
                                  "item_id": item, "basis": "agent_consensus", "signed_off_by": SIGNED})
            how[f"{rule}:{label}"] += 1
        fa = [A[i][0] == FORMAT for i in key]
        fb = [B[i][0] == FORMAT for i in key]
        report[pool] = {
            "items": len(key), "agree": len(key) - len(disagree), "disagree": len(disagree),
            "kappa_all_labels": round(kappa([A[i][0] for i in key], [B[i][0] for i in key]), 3),
            "kappa_format_vs_not": round(kappa([str(x) for x in fa], [str(x) for x in fb]), 3),
            "format_A": sum(fa), "format_B": sum(fb), "format_both": sum(x and y for x, y in zip(fa, fb)),
            "outcome": dict(how),
            "identical_notes": sum(A[i][2].strip().lower() == B[i][2].strip().lower() for i in key),
        }
    out = DS / "annotations" / "label_split_decisions.jsonl"
    out.write_text("".join(json.dumps(d) + "\n" for d in decisions), encoding="utf-8", newline="\n")
    (REVIEW / "consensus.json").write_text(json.dumps(report, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=1))
    print(f"{len(decisions)} rows -> {FORMAT} ({out.name})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
