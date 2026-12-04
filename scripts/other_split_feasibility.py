"""Can the model tell the proposed OTHER_ERROR subtypes apart? A cheap check before any labelling.

    python scripts/other_split_feasibility.py

Draft subtypes come from the annotator notes and the first failing test (analyze_other_error.py
collect), never from a model:
- FORMAT: output text is wrong while the computation may be right (case, spacing, separators,
  prompts or debug prints, output sent to a file, wrong printf specifier, prints nothing);
- EDGE: the general method is right and one special input is not handled (n = 1, ties, a single
  row, a sentinel answer such as -1 instead of 0);
- REST: everything else (wrong formula or algorithm, a different problem).
For each draft subtype, a one-vs-rest XGBoost on the served feature list, grouped by problem cluster
(3 folds), gives the out-of-fold ROC AUC and the precision at 50% recall. Only training rows.
"""
from __future__ import annotations

import csv
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DS = ROOT / "data" / "misconception_dataset"

FORMAT_NOTE = re.compile(
    r"debug|prompt|\bcase\b|upper|lower|yes/no|no/yes|yes vs|separator|spacing|\bspaces?\b|newline|freopen|hello world|"
    r"extra (text|output|line|print)|prints? (extra|text|labels?|messages?)|never prints|prints nothing|no output|"
    r"%l?[a-z] |%lo|octal|output text|format specifier|printf format|trailing|leading zero", re.I)
EDGE_NOTE = re.compile(
    r"special case|edge case|corner|\bties?\b|tie handling|single (row|column|element|value)|one row|n *== *[01]|"
    r"\b[a-z] *== *[01]\b|-1 instead of 0|instead of 0|not handled|unhandled|missing case|misses the case|"
    r"when (n|k|x|h|w|a|b) *(=|is) *[01]", re.I)


def draft(r: dict) -> str:
    text = " ".join(n.split("|", 1)[-1] for n in r["notes"])
    f = r.get("first") or {}
    s = f.get("signals") or {}
    fmt_exec = f.get("status") == "presentation" or any(s.get(k) for k in ("case_only", "space_only", "extra_leading_text",
                                                                           "extra_trailing_text", "punct_only"))
    if fmt_exec or FORMAT_NOTE.search(text):
        return "FORMAT"
    if EDGE_NOTE.search(text):
        return "EDGE"
    return "REST"


def main() -> int:
    import xgboost as xgb
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import StratifiedGroupKFold

    rows = [json.loads(line) for line in (DS / "cache" / "split_other" / "other_rows.jsonl").open(encoding="utf-8")]
    lab = {r["row_id"]: draft(r) for r in rows}
    print("draft subtypes:", dict(Counter(lab.values())), "by source:",
          {s: dict(Counter(lab[r["row_id"]] for r in rows if r["source"] == s)) for s in sorted({r["source"] for r in rows})})
    metrics = json.loads((DS / "models" / "metrics_v1.json").read_text(encoding="utf-8"))
    model = json.loads((DS / "models" / "xgb_execution_v1.json").read_text(encoding="utf-8")) if False else None
    sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
    from app.diagnosis.xgb_classifier import ModelClassifier
    feats = ModelClassifier.load("execution", DS / "models").features
    with (DS / "splits" / "splits.csv").open(newline="", encoding="utf-8") as fh:
        cluster = {r["row_id"]: r["cluster_id"] for r in csv.DictReader(fh)}
    X, y, g, ids = [], [], [], []
    with (DS / "features" / "features.csv").open(newline="", encoding="utf-8") as fh:
        for rec in csv.DictReader(fh):
            if rec["row_id"] in lab:
                X.append([float(rec[f]) if rec.get(f) not in (None, "", "nan", "NaN") else math.nan for f in feats])
                y.append(lab[rec["row_id"]])
                g.append(cluster[rec["row_id"]])
                ids.append(rec["row_id"])
    X = np.array(X)
    for sub in ("FORMAT", "EDGE"):
        t = np.array([v == sub for v in y], dtype=int)
        p = np.zeros(len(t))
        for tr, va in StratifiedGroupKFold(3, shuffle=True, random_state=7).split(X, t, g):
            m = xgb.XGBClassifier(n_estimators=200, max_depth=4, learning_rate=0.1, subsample=0.7, colsample_bytree=0.5,
                                  min_child_weight=5, reg_lambda=10, gamma=0.5, verbosity=0)
            m.fit(X[tr], t[tr])
            p[va] = m.predict_proba(X[va])[:, 1]
        order = np.argsort(-p)
        hits = np.cumsum(t[order])
        k = int(np.searchsorted(hits, math.ceil(0.5 * t.sum())))
        print(f"{sub}: {t.sum()} of {len(t)}  OOF AUC {roc_auc_score(t, p):.3f}  precision at 50% recall {hits[k] / (k + 1):.2f}"
              f"  (base rate {t.mean():.2f})")
        top = Counter()
        bst = xgb.XGBClassifier(n_estimators=200, max_depth=4, learning_rate=0.1, subsample=0.7, colsample_bytree=0.5,
                                min_child_weight=5, reg_lambda=10, gamma=0.5, verbosity=0).fit(X, t)
        imp = bst.get_booster().get_score(importance_type="gain")
        best = sorted(imp.items(), key=lambda kv: -kv[1])[:8]
        print("   top features:", [feats[int(k[1:])] for k, _ in best])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
