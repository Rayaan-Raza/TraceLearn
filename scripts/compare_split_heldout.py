"""Section-6 comparison of a split-taxonomy held-out run with the served run, in the old taxonomy.

    python scripts/compare_split_heldout.py --served pr17 --candidate split_fmt

`eval_heldout_rows.py report` refuses runs whose recorded labels differ, and a run scored after the
OTHER_ERROR split records `CPP_OUTPUT_FORMAT` where the served run recorded `CPP_OTHER_ERROR`. This
script maps every split class back to its parent (truth and predictions, both runs), joins the
runs on their shared rows, and scores them with `eval_heldout_rows.score_scope` in both scopes of
the merge rule (`docs/EVAL_PROTOCOL.md` section 6): all held-out rows, and without
`tl-progpedia-00000039`. It also reports the split class itself on the candidate's own labels.
It reads only run files already written; it does not run a model or read the test split again.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from eval_heldout_rows import per_class, score_scope  # noqa: E402

RUNS = ROOT / "data" / "misconception_dataset" / "reports" / "heldout_runs"
SPLIT_PARENT = {"CPP_OUTPUT_FORMAT": "CPP_OTHER_ERROR"}
BIG = "tl-progpedia-00000039"


def collapse(x: str) -> str:
    return SPLIT_PARENT.get(x, x)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--served", required=True)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "misconception_dataset" / "reports" / "heldout_split_compare.json")
    a = ap.parse_args()
    runs = {t: json.loads((RUNS / f"{t}.json").read_text(encoding="utf-8")) for t in (a.served, a.candidate)}
    by = {t: {r["row_id"]: r for r in run["rows"]} for t, run in runs.items()}
    shared = sorted(set(by[a.served]) & set(by[a.candidate]))
    bad = [rid for rid in shared if collapse(by[a.served][rid]["truth"]) != collapse(by[a.candidate][rid]["truth"])]
    if bad:
        raise SystemExit(f"labels differ beyond the split on {len(bad)} row(s), e.g. {bad[:3]}")
    rows = [{**by[a.candidate][rid], "truth": collapse(by[a.candidate][rid]["truth"])} for rid in shared]
    out = {"served": a.served, "candidate": a.candidate, "rows": len(rows), "scopes": {}}
    for scope, keep in (("all", lambda r: True), (f"without {BIG}", lambda r: r["problem"] != BIG)):
        idx = [i for i, r in enumerate(rows) if keep(r)]
        sub = [rows[i] for i in idx]
        systems = {}
        for t in (a.served, a.candidate):
            systems[f"{t}: full runtime"] = [collapse(by[t][shared[i]]["runtime"]["label"]) for i in idx]
            systems[f"{t}: classifier only"] = [collapse(by[t][shared[i]]["classifier"]["label"]) for i in idx]
        sc = score_scope(sub, systems)
        out["scopes"][scope] = {"n": sc["n"], "problems": sc["problems"],
                                "systems": {k: {m: v[m] for m in v if m not in ("per_class",)} for k, v in sc["systems"].items()},
                                "per_class": {k: v["per_class"] for k, v in sc["systems"].items()}}
    cand_rows = [by[a.candidate][rid] for rid in shared]
    truth = [r["truth"] for r in cand_rows]
    for system in ("runtime", "classifier"):
        pred = [r[system]["label"] for r in cand_rows]
        pc = per_class(truth, pred)
        out[f"split_class_{system}"] = {c: pc.get(c) for c in SPLIT_PARENT}
    a.out.write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    for scope, s in out["scopes"].items():
        print(f"## {scope}  (n={s['n']}, problems={s['problems']})")
        for name, v in s["systems"].items():
            keep = {k: v[k] for k in v if k in ("accuracy", "macro_f1_problem_weighted", "precision_when_flagged", "false_alarm_rate",
                                                "misconception_recall", "macro_f1")}
            print(f"  {name}: {json.dumps(keep)}")
    print("split class (candidate labels):", json.dumps({k: out[k] for k in out if k.startswith("split_class")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
