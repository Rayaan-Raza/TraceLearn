"""Score a model candidate on REAL training-side rows, grouped out-of-fold, through the served runtime.

    python scripts/eval_candidate_oof.py run data/misconception_dataset/candidates/served.json
    python scripts/eval_candidate_oof.py compare

Phase 0 of docs/MODEL_IMPROVEMENT_PLAN.md. Every later change to the model is judged by this
harness, never by the held-out split.

A candidate is data (a JSON file):

    {"name": "served",            # report name
     "variant": "execution",      # which served variant's feature list to start from
     "profile": "plain_reg",      # trainer profile (train_xgb_misconception.PROFILES)
     "balance": "none",           # plain-family class balance: none | sqrt | full
     "synthetic_multiplier": 1.0, # weight of every synthetic row
     "synthetic_class_weight": {},# extra weight on synthetic rows of one class (P1)
     "exclude_prefixes": null,    # synthetic row-id prefixes left out (null = trainer default)
     "synthetic_cap": null,       # {"ratio": 3, "min_real": 20}: at most ratio x real synthetic rows
                                  # per class, for classes with min_real real rows or more (P1)
     "drop_features": [],         # features removed from the variant's list (P1, P2)
     "drop_rule_only": false,     # train without the rows of the rule-only classes (RULE_ONLY_CLASSES);
                                  # they are still scored, so the real rows stay paired
     "real_augment": null,        # {"target": 60, "max_factor": 2, "k": 5, "swap": 0.5, "weight": 0.5}:
                                  # per fold, new rows for rare classes made from pairs of that fold's
                                  # REAL training rows (train_xgb_misconception.augment_real_rows)
     "split_classes": null,       # {"CPP_OUTPUT_FORMAT": "CPP_OTHER_ERROR"}: train these classes split out of
                                  # their parent. Without it, rows labelled with a split class are folded
                                  # back into the parent, so every candidate sees the same rows. Paired
                                  # comparisons use the parent taxonomy; `split_view` scores the new class.
     "bar_min_precision": null,   # cross_fit bars: the precision a class must reach (tune_class_thresholds
                                  # MIN_PRECISION, default 0.5); a higher floor keeps a class silent unless
                                  # it is reliable
     "two_stage": false,          # stage 1: misconception vs OTHER_ERROR (binary); stage 2: which named class,
                                  # trained on the named rows only. P(OTHER) = 1 - p1, P(c) = p1 * p2(c); the
                                  # result goes through the same calibration, bars and runtime
     "extra_features": null,      # CSV (row_id + columns) of features not in features.csv; its columns are
                                  # added to the feature list, NaN where a row has none
     "lane_weight": null,         # {"repair_verified": 0.3, "learned_pairs": 1.0}, or per lane {class: w, "*": w}:
                                  # weight multiplier (0 = row left out) on the
                                  # execution-verified lanes (label_source repair_verified) and on the generated
                                  # buggy/fine pairs (stu-lp-*), so the balanced lanes can count less than
                                  # in-domain rows
     "prior_correction": null,    # {"tau": 1.0, "alpha": 5}: logit adjustment for a rebalanced training set.
                                  # Each fold's probabilities are multiplied by (pi_real / pi_train) ** tau
                                  # and renormalised: pi_train is the fold's weighted training class mass,
                                  # pi_real the class frequency of the fold's real (scored-kind) training rows,
                                  # add-alpha smoothed so a class with few real rows is damped, not erased
     "add_features": [],          # features added to the served variant's list (schema 1.3 printing signals)
     "include_prefixes": [],      # row-id prefixes taken off train_xgb_misconception.PLAIN_EXCLUDED_PREFIXES
                                  # for this candidate: the opt-in lanes, e.g. ["stu-tb-"] (two-bug lane,
                                  # lane name "two_bug" in lane_weight)
     "extra_rows": null,          # {"csv": "<path>", "weight": 1.0}: rows from other problems added to
                                  # every fold's training set and never scored (row_id, label,
                                  # problem_id, then features; build_codenet_verified_rows.py)
     "calibration": "served",     # served | refit: temperature and threshold
     "bars": "served",            # served | none | cross_fit | {class: bar}
     "include_dev_gold": false,   # also train and score on the dev-gold rows (training-side)
     "rule_mode": "override",     # override | fallback (xgb_classifier.RULE_MODES): override = a rule stage that
                                  # fires replaces the classifier's answer (served); fallback = the classifier's
                                  # named answer stands and the rule stages run only when it abstains or says
                                  # OTHER_ERROR. `rule_contest` counts, per stage, the rows a rule would fire on
                                  # and who decided them
     "run_records": true,         # narrow-repair evidence from cache/counterfactual/evidence_extra.jsonl
     "folds": 3, "repeats": 3, "seed": 7}

How: the rows the candidate trains on (train split, plus dev-gold if asked, filtered the way the
trainer filters its profile) are split into folds by problem cluster, 3 folds x 3 repeats. Each
row gets an out-of-fold probability from every repeat. Each repeat's probabilities, and their
mean over the repeats, then go through `runtime_decision` row by row, the same function the backend
and the held-out evaluator call: applicability rules, the class rule, repair-first and narrow-repair
stages, the threshold and the per-class bars, and the missing-feature abstention. Nothing is
re-implemented here, so the score is the served system's, not the classifier's alone.

What it reports, on real rows (the selection score) and, beside it, on all rows:
- macro-F1 per repeat (mean and spread) and on the mean of the repeats (the figure earlier
  reports quote); an abstention counts as a miss;
- per class precision, recall and F1, Wilson 95% intervals on precision and recall, support,
  and "not estimable" when the real support is under 10;
- false alarm on real OTHER_ERROR rows (flagged as a misconception, abstentions not counted);
- for each rule stage, how often it fired on real and synthetic rows and how often it was right.

`bars: "served"` reuses the bars in calibrator.json. They were fitted on these same out-of-fold
rows by `tune_class_thresholds.py`, so that score is slightly optimistic. `cross_fit` refits
them for each fold on the other folds' rows only, which is the honest setting for a new
candidate.

Writes data/misconception_dataset/reports/candidates/<name>.json; `compare` writes
candidates.md from every JSON there. The held-out test split is never read.

`run --data-rev <git revision>` scores on the labels, splits and features committed at that revision
instead of the working tree (e.g. to rerun a result written before a dataset change, paired with it);
the result records the resolved commit.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import train_xgb_misconception as T  # noqa: E402
from eval_blind_test import wilson  # noqa: E402
from eval_heldout_rows import load_run_records  # noqa: E402

from backend.app.diagnosis.xgb_classifier import (  # noqa: E402
    OTHER_LABEL,
    RULE_MODES,
    ModelClassifier,
    mask_rule_only,
    rescale,
    runtime_decision,
    staged_rule_override,
)

DS = ROOT / "data" / "misconception_dataset"
OUT = DS / "reports" / "candidates"
RUN_RECORDS = DS / "cache" / "counterfactual" / "evidence_extra.jsonl"
ABSTAIN = "ABSTAIN"
MIN_SUPPORT = 10
DEFAULTS: dict[str, Any] = {
    "variant": "execution", "profile": None, "balance": "none", "synthetic_multiplier": 1.0,
    "synthetic_class_weight": {}, "exclude_prefixes": None, "synthetic_cap": None, "drop_features": [],
    "drop_rule_only": False, "real_augment": None, "include_prefixes": [], "extra_rows": None, "split_classes": None, "add_features": [], "bar_min_precision": None, "two_stage": False, "extra_features": None,
    "lane_weight": None, "prior_correction": None,
    "calibration": "served", "bars": "served", "include_dev_gold": False, "run_records": True,
    "rule_mode": "override",
    "folds": 3, "repeats": 3, "seed": 7,
}
SPLITS = ("train", "dev_gold")
# Classes split out of a parent on this branch (scripts/merge_dataset.SPLIT_TARGETS).
SPLIT_PARENT = {"CPP_OUTPUT_FORMAT": "CPP_OTHER_ERROR"}


# ------------------------------------------------------------------ candidate and rows

def load_candidate(path: Path | str | dict) -> dict[str, Any]:
    spec = dict(path) if isinstance(path, dict) else json.loads(Path(path).read_text(encoding="utf-8"))
    unknown = sorted(set(spec) - set(DEFAULTS) - {"name", "note"})
    if unknown:
        raise ValueError(f"unknown candidate keys: {unknown}")
    if "name" not in spec:
        raise ValueError("a candidate needs a name")
    cand = {**DEFAULTS, **spec}
    if cand["rule_mode"] not in RULE_MODES:
        raise ValueError(f"rule_mode must be one of {RULE_MODES}, not {cand['rule_mode']!r}")
    return cand


def configure_trainer(cand: dict[str, Any], served_profile: str) -> str:
    """Set the trainer's module-level profile, balance and exclusions; return the profile name."""
    profile = cand["profile"] or served_profile
    T.set_profile(profile)
    T.set_balance(cand["balance"])
    if cand["exclude_prefixes"] is not None:
        T.PLAIN_EXCLUDED_PREFIXES = tuple(cand["exclude_prefixes"])
    return profile


def load_rows(cand: dict[str, Any], profile: str, ds: Path = DS) -> list[dict[str, Any]]:
    """The rows the candidate trains on: train split (and dev-gold if asked), the trainer's row filter."""
    meta = {}
    for line in (ds / "annotations" / "labels.jsonl").open(encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            meta[r["row_id"]] = r
    with (ds / "splits" / "splits.csv").open(newline="", encoding="utf-8") as fh:
        split = {r["row_id"]: (r["cluster_id"], r["split"]) for r in csv.DictReader(fh)}
    wanted = SPLITS if cand["include_dev_gold"] else ("train",)
    extra: dict[str, dict[str, float]] = {}
    if cand.get("extra_features"):
        with (ROOT / cand["extra_features"]).open(newline="", encoding="utf-8") as fh:
            for rec in csv.DictReader(fh):
                rid = rec.pop("row_id")
                extra[rid] = {k: float(v) for k, v in rec.items() if v not in ("", "nan", "NaN")}
    rows = []
    with (ds / "features" / "features.csv").open(newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        col = {f: i for i, f in enumerate(header)}
        for rec in reader:
            rid = rec[0]
            if rid not in split or split[rid][1] not in wanted:
                continue
            m = meta[rid]
            if profile in T.PLAIN_FAMILY and not (T.plain_row_selected(rid, m) or (
                    rid.startswith(tuple(cand["include_prefixes"] or ())) and rid.startswith(T.PLAIN_SYNTHETIC_PREFIXES))):
                continue
            feats = {f: (float(rec[col[f]]) if rec[col[f]] not in ("", "nan", "NaN") else math.nan)
                     for f in header[2:]}
            feats.update(extra.get(rid, {}))
            label = rec[1]
            if label in SPLIT_PARENT and label not in (cand["split_classes"] or {}):
                label = SPLIT_PARENT[label]
            rows.append({
                "row_id": rid, "label": label, "features": feats, "cluster": split[rid][0],
                "split": split[rid][1],
                # Execution-verified lanes (label_source repair_verified, ingest_verified_lanes.py) train but are
                # never scored: the selection score stays on the original in-domain real rows. Keyed on the
                # source, not the status: 12 human-labelled rows carry status repair_verified and stay scored.
                "real": m["dataset_source"] != "SYNTHETIC" and m.get("label_source") != "repair_verified",
                "label_confidence": float(m.get("label_confidence") or 0.6),
                "dataset_source": m["dataset_source"],
                "lane": ("repair_verified" if m.get("label_source") == "repair_verified"
                         else "learned_pairs" if rid.startswith("stu-lp-")
                         else "two_bug" if rid.startswith("stu-tb-") else None),
            })
    if cand["synthetic_cap"] is not None:
        rows = cap_synthetic(rows, cand["synthetic_cap"], cand["seed"])
    if cand["lane_weight"]:
        # Weight 0 leaves the row out entirely (a zero-weight row still shapes XGBoost's histogram
        # bins, so it is not the same as absent). Lane rows are never scored, so the scored rows stay paired.
        rows = [r for r in rows if lane_factor(r, cand) > 0]
    return rows


def cap_synthetic(rows: list[dict[str, Any]], cap: dict[str, Any], seed: int) -> list[dict[str, Any]]:
    """Keep at most `ratio` x real synthetic rows per class (`train_xgb_misconception.synthetic_cap_drop`)."""
    drop = T.synthetic_cap_drop([r["label"] for r in rows], [r["cluster"] for r in rows],
                                [r["real"] for r in rows], cap, seed)
    return [r for i, r in enumerate(rows) if i not in drop]


def weights(rows: list[dict[str, Any]], cand: dict[str, Any]) -> np.ndarray:
    import pandas as pd

    frame = pd.DataFrame({"label": [r["label"] for r in rows],
                          "label_confidence": [r["label_confidence"] for r in rows],
                          "dataset_source": [r["dataset_source"] for r in rows]})
    w, _ = T.compute_weights(frame, float(cand["synthetic_multiplier"]))
    extra = cand["synthetic_class_weight"] or {}
    if extra:
        w = w * np.array([1.0 if r["real"] else float(extra.get(r["label"], 1.0)) for r in rows])
    if cand["lane_weight"]:
        w = w * np.array([lane_factor(r, cand) for r in rows])
    return w


def lane_factor(row: dict[str, Any], cand: dict[str, Any]) -> float:
    """The `lane_weight` multiplier of one row: a number per lane, or per lane a {class: w, "*": default}."""
    lane = row.get("lane")
    spec = (cand["lane_weight"] or {}).get(lane, 1.0) if lane else 1.0
    if isinstance(spec, dict):
        return float(spec.get(row["label"], spec.get("*", 1.0)))
    return float(spec)


def extra_training_rows(cand: dict[str, Any], features: list[str], classes: list[str]):
    """(X, y, w, cluster) of the candidate's `extra_rows`: training-only rows, never scored. `cluster` is
    the row's problem cluster when its problem is in splits.csv (an in-domain row, e.g. a mutant of a
    training problem), else None; `oof_probabilities` adds an in-domain row only to folds whose training
    side holds that cluster, so no fold trains on rows of the problem it scores. Rule-only labels get
    weight 0 under `drop_rule_only`, as the scored rows do."""
    spec = cand["extra_rows"]
    if not spec:
        return np.zeros((0, len(features))), np.zeros(0, dtype=int), np.zeros(0), []
    cluster_of = {}
    with (DS / "splits" / "splits.csv").open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            cluster_of[r["problem_id"]] = r["cluster_id"]
    X, y, g = [], [], []
    with (ROOT / spec["csv"]).open(newline="", encoding="utf-8") as fh:
        for rec in csv.DictReader(fh):
            X.append([float(rec[f]) if rec.get(f) not in (None, "", "nan", "NaN") else math.nan for f in features])
            y.append(classes.index(rec["label"]))
            g.append(cluster_of.get(rec.get("problem_id") or ""))
    w = np.full(len(y), float(spec.get("weight", 1.0)))
    if cand["drop_rule_only"]:
        w = w * np.array([classes[k] not in T.RULE_ONLY_LABELS for k in y], dtype=float)
    return np.array(X, dtype=float).reshape(len(y), len(features)), np.array(y, dtype=int), w, g


def fit_predict(X_tr, y_tr, w_tr, X_ev, cand: dict[str, Any], classes: list[str]) -> np.ndarray:
    """One model, or with `two_stage` two: a binary misconception-vs-OTHER_ERROR model, and a model
    over the named classes trained on the named rows only, so OTHER_ERROR never competes with them.
    Both use the trainer's profile and weights."""
    n = len(classes)
    if not cand["two_stage"]:
        return T._fit_predict(X_tr, y_tr, w_tr, X_ev, cand["seed"], n)
    other = classes.index(OTHER_LABEL)
    from xgboost import XGBClassifier
    # The trainer's model is multi:softprob, which XGBoost refuses for two classes: the binary stage
    # uses binary:logistic with the same profile parameters.
    stage1 = XGBClassifier(**T.PROFILES[T._ACTIVE_PROFILE], objective="binary:logistic", eval_metric="logloss",
                           tree_method="hist", random_state=cand["seed"], n_jobs=1, verbosity=0)
    stage1.fit(X_tr, (y_tr != other).astype(int), sample_weight=w_tr)
    p1 = stage1.predict_proba(X_ev)[:, 1]
    named = y_tr != other
    p2 = T._fit_predict(X_tr[named], y_tr[named], w_tr[named], X_ev, cand["seed"], n)
    p2[:, other] = 0.0
    p2 = p2 / np.clip(p2.sum(axis=1, keepdims=True), 1e-12, None)
    out = p2 * p1[:, None]
    out[:, other] = 1.0 - p1
    return out


def prior_correct(p: np.ndarray, y_tr: np.ndarray, w_tr: np.ndarray, y_real: np.ndarray, n: int,
                  spec: dict[str, Any]) -> np.ndarray:
    """Logit adjustment (Menon et al. 2021, "Long-tail learning via logit adjustment"): the model was fit
    on a class mix pi_train that differs from the in-domain mix pi_real, so move each probability by
    (pi_real / pi_train) ** tau. pi_real is add-alpha smoothed: a class with almost no real rows
    (WRONG_LOOP_DIR, MISSING_BASE_CASE) is damped, not removed."""
    tau, alpha = float(spec.get("tau", 1.0)), float(spec.get("alpha", 5.0))
    pi_train = np.bincount(y_tr, weights=w_tr, minlength=n) + 1e-9
    pi_train = pi_train / pi_train.sum()
    pi_real = np.bincount(y_real, minlength=n).astype(float) + alpha
    pi_real = pi_real / pi_real.sum()
    q = p * (pi_real / pi_train) ** tau
    return q / np.clip(q.sum(axis=1, keepdims=True), 1e-12, None)


def oof_probabilities(rows, features: list[str], classes: list[str], cand: dict[str, Any]):
    """Per-repeat out-of-fold raw probabilities (repeats x rows x classes) and the fold of each row per repeat."""
    from sklearn.model_selection import StratifiedGroupKFold

    X = np.array([[r["features"].get(f, math.nan) for f in features] for r in rows], dtype=float)
    y = np.array([classes.index(r["label"]) for r in rows])
    groups = np.array([r["cluster"] for r in rows])
    w_all = weights(rows, cand)
    reps = np.zeros((cand["repeats"], len(rows), len(classes)))
    fold_of = np.zeros((cand["repeats"], len(rows)), dtype=int)
    real = np.array([r["real"] for r in rows])
    if cand["drop_rule_only"]:
        # Weight 0, the trainer's way (`train(drop_rule_only=True)`): the booster keeps one output
        # per class, so the served label encoder still matches, and those rows teach nothing.
        w_all = w_all * np.array([r["label"] not in T.RULE_ONLY_LABELS for r in rows], dtype=float)
    aug = cand["real_augment"]
    X_ex, y_ex, w_ex, g_ex = extra_training_rows(cand, features, classes)
    for rep in range(cand["repeats"]):
        splitter = StratifiedGroupKFold(cand["folds"], shuffle=True, random_state=cand["seed"] + rep)
        for k, (tr, va) in enumerate(splitter.split(X, y, groups)):
            X_tr, y_tr, w_tr = X[tr], y[tr], w_all[tr]
            if aug:
                X_new, y_new = T.augment_real_rows(X_tr, y_tr, real[tr], classes, aug,
                                                   cand["seed"] + 100 * rep + k)
                X_tr = np.vstack([X_tr, X_new])
                y_tr = np.concatenate([y_tr, y_new])
                w_tr = np.concatenate([w_tr, np.full(len(y_new), float(aug.get("weight", 0.5)))])
            if len(y_ex):
                train_clusters = set(groups[tr])
                m = np.array([c is None or c in train_clusters for c in g_ex], dtype=bool)
                X_tr = np.vstack([X_tr, X_ex[m]])
                y_tr, w_tr = np.concatenate([y_tr, y_ex[m]]), np.concatenate([w_tr, w_ex[m]])
            p = fit_predict(X_tr, y_tr, w_tr, X[va], cand, classes)
            if cand["prior_correction"]:
                p = prior_correct(p, y_tr, w_tr, y[tr][real[tr]], len(classes), cand["prior_correction"])
            reps[rep, va] = p
            fold_of[rep, va] = k
    return reps, fold_of, y


# ------------------------------------------------------------------ the served runtime on given probabilities

class PresetClassifier(ModelClassifier):
    """A ModelClassifier whose raw output is supplied, so `runtime_decision` can score out-of-fold rows.

    Only `_raw` is replaced: temperature, applicability, the threshold, the bars and every rule
    stage run exactly as they do in the backend.
    """

    def __init__(self, base: ModelClassifier, *, features: list[str], temperature: float,
                 threshold: float, class_thresholds: dict[str, float], classes: list[str] | None = None) -> None:
        super().__init__(variant=base.variant, booster=None, features=features, classes=classes or base.classes,
                         temperature=temperature, threshold=threshold, model_sha256="out-of-fold",
                         class_thresholds=class_thresholds)
        self.next_raw: np.ndarray | None = None

    def _raw(self, matrix: np.ndarray) -> np.ndarray:
        if self.next_raw is None:
            raise RuntimeError("PresetClassifier needs next_raw before predict")
        return np.asarray(self.next_raw, dtype=float).reshape(1, -1)


def decisions(clf: PresetClassifier, rows, raw: np.ndarray, records: dict[str, dict],
              bars_for_row: list[dict[str, float]] | None = None,
              rule_mode: str = "override") -> list[tuple[str, str]]:
    """(decided label or ABSTAIN, decision source) for each row."""
    out = []
    base_bars = dict(clf.class_thresholds)
    for i, r in enumerate(rows):
        clf.next_raw = raw[i]
        clf.class_thresholds = bars_for_row[i] if bars_for_row is not None else base_bars
        pred = runtime_decision(clf, r["features"], records.get(r["row_id"]), rule_mode=rule_mode)
        out.append((ABSTAIN if pred.abstained else pred.top_label, pred.decision_source))
    clf.class_thresholds = base_bars
    return out


# ------------------------------------------------------------------ metrics

def class_stats(truth: list[str], pred: list[str], cls: str) -> dict[str, Any]:
    tp = sum(t == cls and p == cls for t, p in zip(truth, pred))
    fp = sum(t != cls and p == cls for t, p in zip(truth, pred))
    fn = sum(t == cls and p != cls for t, p in zip(truth, pred))
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0
    p_lo, p_hi = wilson(tp, tp + fp)
    r_lo, r_hi = wilson(tp, tp + fn)
    return {
        "support": tp + fn, "flagged": tp + fp, "tp": tp,
        "precision": round(prec, 4), "precision_95": [_r(p_lo), _r(p_hi)],
        "recall": round(rec, 4), "recall_95": [_r(r_lo), _r(r_hi)],
        "f1": round(f1, 4), "estimable": tp + fn >= MIN_SUPPORT,
    }


def _r(x: float) -> float | None:
    return None if x is None or math.isnan(x) else round(x, 4)


def macro_f1(truth: list[str], pred: list[str]) -> float:
    """Mean F1 over the classes present in `truth`; an abstention is a miss."""
    def f1(cls: str) -> float:
        tp = sum(t == cls and p == cls for t, p in zip(truth, pred))
        miss = sum((t == cls) != (p == cls) for t, p in zip(truth, pred))
        return 2 * tp / (2 * tp + miss) if tp + miss else 0.0

    labels = sorted(set(truth))
    return float(np.mean([f1(c) for c in labels])) if labels else 0.0


def estimable_classes(truth: list[str]) -> list[str]:
    """Classes with at least MIN_SUPPORT rows in `truth`."""
    counts = Counter(truth)
    return sorted(c for c, n in counts.items() if n >= MIN_SUPPORT)


def macro_f1_over(truth: list[str], pred: list[str], classes: list[str]) -> float:
    """Mean F1 over a fixed class list (an abstention is a miss)."""
    if not classes:
        return 0.0
    vals = []
    for cls in classes:
        tp = sum(t == cls and p == cls for t, p in zip(truth, pred))
        miss = sum((t == cls) != (p == cls) for t, p in zip(truth, pred))
        vals.append(2 * tp / (2 * tp + miss) if tp + miss else 0.0)
    return float(np.mean(vals))


def false_alarm(truth: list[str], pred: list[str]) -> dict[str, Any]:
    other = [p for t, p in zip(truth, pred) if t == OTHER_LABEL]
    k = sum(p not in (OTHER_LABEL, ABSTAIN) for p in other)
    lo, hi = wilson(k, len(other))
    return {"k": k, "n": len(other), "value": round(k / len(other), 4) if other else None,
            "ci95": [_r(lo), _r(hi)]}


def stage_fires(rows, decided: list[tuple[str, str]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for stage in ("class_rule", "repair", "narrow_repair"):
        entry = {}
        for scope, keep in (("real", True), ("synthetic", False)):
            hits = [(r, d) for r, d in zip(rows, decided) if d[1] == stage and r["real"] == keep]
            right = sum(d[0] == r["label"] for r, d in hits)
            entry[scope] = {"fires": len(hits), "right": right,
                            "wrong_rows": sorted(r["row_id"] for r, d in hits if d[0] != r["label"])[:20]}
        out[stage] = entry
    return out


def rule_contest(rows, decided: list[tuple[str, str]], would: list[tuple[str, str] | None]) -> dict[str, Any]:
    """Per rule stage, on the rows where it WOULD fire (`staged_rule_override`, whatever the mode): who
    decided them and who was right. Under `override` the rule decides all of them; under `fallback` the
    classifier keeps the rows where it names a class, and `model_overrode` counts those where it names a
    different class from the rule, with how often each side was right there."""
    out: dict[str, Any] = {}
    for stage in ("class_rule", "repair", "narrow_repair"):
        entry = {}
        for scope, keep in (("real", True), ("synthetic", False)):
            idx = [i for i, w in enumerate(would) if w is not None and w[1] == stage and rows[i]["real"] == keep]
            kept = [i for i in idx if decided[i][1] == "model"]
            over = [i for i in kept if decided[i][0] != would[i][0]]
            entry[scope] = {
                "would_fire": len(idx),
                "rule_right": sum(would[i][0] == rows[i]["label"] for i in idx),
                "decided_by_rule": sum(decided[i][1] == stage for i in idx),
                "model_kept": len(kept),
                "model_kept_same": len(kept) - len(over),
                "model_overrode": len(over),
                "model_overrode_model_right": sum(decided[i][0] == rows[i]["label"] for i in over),
                "model_overrode_rule_right": sum(would[i][0] == rows[i]["label"] for i in over),
                "decision_right": sum(decided[i][0] == rows[i]["label"] for i in idx),
                "overrode_rows": sorted(f"{rows[i]['row_id']}: rule {would[i][0].removeprefix('CPP_')}, "
                                        f"model {decided[i][0].removeprefix('CPP_')}, truth "
                                        f"{rows[i]['label'].removeprefix('CPP_')}" for i in over)[:40],
            }
        out[stage] = entry
    return out


def score(rows, decided: list[tuple[str, str]], classes: list[str],
          would: list[tuple[str, str] | None] | None = None) -> dict[str, Any]:
    real = [i for i, r in enumerate(rows) if r["real"]]
    truth_r = [rows[i]["label"] for i in real]
    pred_r = [decided[i][0] for i in real]
    truth_a = [r["label"] for r in rows]
    pred_a = [d[0] for d in decided]
    return {
        "real_rows": len(real), "all_rows": len(rows),
        "macro_f1_real": round(macro_f1(truth_r, pred_r), 4),
        # The selection score from P1 on: classes with a single real row move the plain mean by 0.09
        # per prediction, so it averages only the classes with MIN_SUPPORT real rows or more.
        "macro_f1_real_estimable": round(macro_f1_over(truth_r, pred_r, estimable_classes(truth_r)), 4),
        "macro_f1_all": round(macro_f1(truth_a, pred_a), 4),
        "false_alarm_real_other": false_alarm(truth_r, pred_r),
        "abstain_rate_real": round(sum(p == ABSTAIN for p in pred_r) / max(len(pred_r), 1), 4),
        "per_class_real": {c: class_stats(truth_r, pred_r, c) for c in classes},
        "per_class_all": {c: class_stats(truth_a, pred_a, c) for c in classes},
        "rule_stages": stage_fires(rows, decided),
        "rule_contest": rule_contest(rows, decided, would) if would is not None else None,
    }


# ------------------------------------------------------------------ bars

def cross_fit_bars(clf: PresetClassifier, rows, raw: np.ndarray, folds: np.ndarray) -> list[dict[str, float]]:
    """Per row, the bars `tune_class_thresholds.tune` picks on the OTHER folds' rows only."""
    from tune_class_thresholds import tune

    from backend.app.diagnosis.applicability import move_ruled_out_mass, ruled_out

    calibrated = mask_rule_only(rescale(raw, clf.temperature), clf.classes)
    for i, r in enumerate(rows):
        out = ruled_out({k: (None if math.isnan(v) else v) for k, v in r["features"].items()})
        calibrated[i] = move_ruled_out_mass(calibrated[i], clf.classes, out)
    legacy = [(r["row_id"], r["label"], r["features"], r["real"]) for r in rows]
    per_row: list[dict[str, float]] = [{} for _ in rows]
    for k in sorted(set(folds.tolist())):
        fit = np.flatnonzero(folds != k)
        bars, _ = tune([legacy[i] for i in fit], calibrated[fit], clf.classes, clf.threshold)
        for i in np.flatnonzero(folds == k):
            per_row[i] = bars
    return per_row


# ------------------------------------------------------------------ run

def evaluate(cand: dict[str, Any], models_dir: Path = DS / "models", ds: Path = DS) -> dict[str, Any]:
    model = ModelClassifier.load(cand["variant"], models_dir)
    metrics = json.loads((models_dir / "metrics_v1.json").read_text(encoding="utf-8"))
    served_profile = (metrics.get("profile") or {}).get("name", "default")
    profile = configure_trainer(cand, served_profile)
    try:
        features = [f for f in model.features if f not in set(cand["drop_features"])]
        features += [f for f in cand["add_features"] if f not in features]
        if cand.get("extra_features"):
            with (ROOT / cand["extra_features"]).open(newline="", encoding="utf-8") as fh:
                features += [c for c in next(csv.reader(fh)) if c != "row_id" and c not in features]
        classes = list(model.classes) + [c for c in (cand["split_classes"] or {}) if c not in model.classes]
        rows = load_rows(cand, profile, ds)
        reps, fold_of, y = oof_probabilities(rows, features, classes, cand)
        # The served classifier never names a rule-only class (RULE_ONLY_CLASSES), so calibration
        # and bars are fitted on probabilities with that mass already on OTHER_ERROR.
        reps = mask_rule_only(reps, classes)
    finally:
        T.set_profile("default")
        T.set_balance("none")

    temperature, threshold = model.temperature, model.threshold
    if cand["calibration"] == "refit":
        from calibration import calibrate_variant

        real = np.array([r["real"] for r in rows])
        cal = calibrate_variant(list(reps), y, np.array([r["cluster"] for r in rows]), real, cand["seed"],
                                other_idx=classes.index(OTHER_LABEL))
        temperature, threshold = float(cal["temperature"]), float(cal["threshold"])
    elif cand["calibration"] != "served":
        raise ValueError(f"calibration must be served or refit, not {cand['calibration']!r}")

    bars_spec = cand["bars"]
    if cand["bar_min_precision"] is not None:
        import tune_class_thresholds as TCT
        TCT.MIN_PRECISION = float(cand["bar_min_precision"])
    fixed_bars = (model.class_thresholds if bars_spec == "served" else {} if bars_spec in ("none", "cross_fit")
                  else {str(k): float(v) for k, v in dict(bars_spec).items()})
    clf = PresetClassifier(model, features=features, temperature=temperature, threshold=threshold,
                           class_thresholds=fixed_bars, classes=classes)
    records = load_run_records(RUN_RECORDS) if cand["run_records"] else {}
    # What each rule stage would say, from the row's own evidence; the same in every repeat and mode.
    would = [staged_rule_override(r["features"], records.get(r["row_id"])) for r in rows]

    def run(raw: np.ndarray, folds: np.ndarray) -> tuple[dict[str, Any], list[tuple[str, str]]]:
        per_row = cross_fit_bars(clf, rows, raw, folds) if bars_spec == "cross_fit" else None
        decided = decisions(clf, rows, raw, records, per_row, cand["rule_mode"])
        return score(rows, decided, classes, would), decided

    per_repeat = [run(reps[k], fold_of[k])[0] for k in range(cand["repeats"])]
    pooled, pooled_decided = run(reps.mean(axis=0), fold_of[0])
    real_f1 = [s["macro_f1_real"] for s in per_repeat]
    est_f1 = [s["macro_f1_real_estimable"] for s in per_repeat]
    real_idx = [i for i, r in enumerate(rows) if r["real"]]
    all_f1 = [s["macro_f1_all"] for s in per_repeat]
    composition = Counter((r["label"], "real" if r["real"] else "synthetic") for r in rows)
    return {
        "candidate": cand,
        "served_model": {"variant": cand["variant"], "model_sha256": model.model_sha256[:12], "profile": served_profile},
        "rule_mode": cand["rule_mode"],
        "trained_profile": profile,
        "n_features": len(features),
        "temperature": temperature, "threshold": threshold,
        "bars": fixed_bars if bars_spec != "cross_fit" else "cross_fit (per fold)",
        "run_records": len(records),
        "rows": {"real": sum(r["real"] for r in rows), "synthetic": sum(not r["real"] for r in rows),
                 "by_split": dict(Counter(r["split"] for r in rows))},
        "composition": {c: {"real": composition[(c, "real")], "synthetic": composition[(c, "synthetic")]}
                        for c in classes},
        "summary": {
            "macro_f1_real_mean": round(float(np.mean(real_f1)), 4),
            "macro_f1_real_sd": round(float(np.std(real_f1, ddof=1)) if len(real_f1) > 1 else 0.0, 4),
            "macro_f1_real_per_repeat": real_f1,
            "macro_f1_real_pooled": pooled["macro_f1_real"],
            "macro_f1_real_estimable_pooled": pooled["macro_f1_real_estimable"],
            "macro_f1_real_estimable_mean": round(float(np.mean(est_f1)), 4),
            "macro_f1_real_estimable_sd": round(float(np.std(est_f1, ddof=1)) if len(est_f1) > 1 else 0.0, 4),
            "real_clusters": len({rows[i]["cluster"] for i in real_idx}),
            "macro_f1_all_mean": round(float(np.mean(all_f1)), 4),
            "macro_f1_all_pooled": pooled["macro_f1_all"],
            "false_alarm_real_other_pooled": pooled["false_alarm_real_other"],
        },
        "pooled": pooled,
        "per_repeat": [{k: s[k] for k in ("macro_f1_real", "macro_f1_real_estimable", "macro_f1_all",
                                          "false_alarm_real_other", "abstain_rate_real")} for s in per_repeat],
        # The mean-of-repeats decision on every real row, for paired comparisons between candidates.
        # In the parent taxonomy (a split class counts as its parent), so a split candidate and an
        # unsplit reference are compared on the same question.
        "real_predictions": {
            "row_id": [rows[i]["row_id"] for i in real_idx],
            "cluster": [rows[i]["cluster"] for i in real_idx],
            "truth": [SPLIT_PARENT.get(rows[i]["label"], rows[i]["label"]) for i in real_idx],
            "pred": [SPLIT_PARENT.get(pooled_decided[i][0], pooled_decided[i][0]) for i in real_idx],
        },
        "split_view": split_view(rows, pooled_decided, real_idx, cand) if cand["split_classes"] else None,
    }


def split_view(rows, decided, real_idx, cand) -> dict[str, Any]:
    """The split classes on real rows: per-class stats, and the confusion with their parent."""
    truth = [rows[i]["label"] for i in real_idx]
    pred = [decided[i][0] for i in real_idx]
    out: dict[str, Any] = {}
    for c, parent in cand["split_classes"].items():
        conf = Counter((t, p) for t, p in zip(truth, pred) if c in (t, p))
        out[c] = {"stats": class_stats(truth, pred, c),
                  "truth_split_pred": {p: n for (t, p), n in conf.items() if t == c},
                  "pred_split_truth": {t: n for (t, p), n in conf.items() if p == c and t != c}}
    out["macro_f1_real_estimable_split_taxonomy"] = round(macro_f1_over(truth, pred, estimable_classes(truth)), 4)
    return out


BOOTSTRAP = 2000
BOOTSTRAP_SEED = 20261122


def paired_difference(ref: dict[str, Any], cand: dict[str, Any], n: int = BOOTSTRAP,
                      seed: int = BOOTSTRAP_SEED) -> dict[str, Any]:
    """Candidate minus reference on the same real rows, with a cluster bootstrap 95% interval.

    The real rows come from few problem clusters (24 on the train split), so rows of one problem
    are not independent: whole clusters are resampled. The class list of the estimable macro-F1
    is fixed from the full rows, so every resample averages the same classes.
    """
    a, b = ref["real_predictions"], cand["real_predictions"]
    if a["row_id"] != b["row_id"]:
        raise ValueError("candidates were scored on different real rows")
    truth, pa, pb, clusters = a["truth"], a["pred"], b["pred"], a["cluster"]
    classes = estimable_classes(truth)

    def fa(pred, idx):
        other = [i for i in idx if truth[i] == OTHER_LABEL]
        return sum(pred[i] not in (OTHER_LABEL, ABSTAIN) for i in other) / max(len(other), 1)

    def stats(idx):
        t = [truth[i] for i in idx]
        return (macro_f1_over(t, [pb[i] for i in idx], classes) - macro_f1_over(t, [pa[i] for i in idx], classes),
                fa(pb, idx) - fa(pa, idx))

    by_cluster: dict[str, list[int]] = {}
    for i, c in enumerate(clusters):
        by_cluster.setdefault(c, []).append(i)
    names = sorted(by_cluster)
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n):
        idx = [i for j in rng.integers(0, len(names), len(names)) for i in by_cluster[names[j]]]
        draws.append(stats(idx))
    d = np.array(draws)
    point = stats(list(range(len(truth))))
    return {
        "macro_f1_estimable_diff": round(point[0], 4),
        "macro_f1_estimable_diff_95": [round(float(np.percentile(d[:, 0], 2.5)), 4),
                                       round(float(np.percentile(d[:, 0], 97.5)), 4)],
        "false_alarm_diff": round(point[1], 4),
        "false_alarm_diff_95": [round(float(np.percentile(d[:, 1], 2.5)), 4),
                                round(float(np.percentile(d[:, 1], 97.5)), 4)],
        "clusters": len(names), "resamples": n,
    }


def verdict(diff: dict[str, Any]) -> str:
    """Better only when the macro-F1 interval is above 0 and false alarm does not rise."""
    lo, hi = diff["macro_f1_estimable_diff_95"]
    if lo > 0 and diff["false_alarm_diff"] <= 0:
        return "better"
    if hi < 0:
        return "worse"
    return "no difference shown"


# ------------------------------------------------------------------ comparison table

def _cell(stats: dict[str, Any]) -> str:
    if not stats["estimable"]:
        return f"not estimable ({stats['support']})"
    return f"{stats['f1']:.2f} (R {stats['recall_95'][0]:.2f}-{stats['recall_95'][1]:.2f}, n={stats['support']})"


def compare(directory: Path = OUT, reference: str | None = None, prefix: str = "",
            name: str = "candidates.md") -> str:
    results = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(directory.glob(f"{prefix}*.json"))]
    ref = next((r for r in results if r["candidate"]["name"] == reference), None) if reference else None
    lines = ["# Candidates, grouped out-of-fold on real training-side rows", "",
             "Generated by `scripts/eval_candidate_oof.py compare`. Do not edit by hand.", "",
             "The selection score is real-row macro-F1 (mean and spread over the repeats); the all-row",
             "figure is shown beside it, never instead of it. A candidate counts as better only when it",
             "beats the served model by more than the spread of both (docs/MODEL_IMPROVEMENT_PLAN.md).", "",
             "| Candidate | Real rows | Real macro-F1 (mean ± sd) | Real macro-F1, mean of repeats | "
             "All-row macro-F1 | False alarm, real OTHER | Bars |",
             "|---|---|---|---|---|---|---|"]
    for r in results:
        s = r["summary"]
        fa = s["false_alarm_real_other_pooled"]
        lines.append(f"| {r['candidate']['name']} | {r['rows']['real']} | {s['macro_f1_real_mean']:.3f} ± "
                     f"{s['macro_f1_real_sd']:.3f} | {s['macro_f1_real_pooled']:.3f} | {s['macro_f1_all_pooled']:.3f} | "
                     f"{fa['value']} ({fa['k']}/{fa['n']}) | {r['candidate']['bars'] if isinstance(r['candidate']['bars'], str) else 'given'} |")
    if ref is not None:
        lines += ["", f"## Against `{reference}` (paired, same real rows)", "",
                  "Macro-F1 over the classes with at least 10 real rows, candidate minus reference, with a 95% "
                  "interval from resampling whole problem clusters. A candidate is better only when the "
                  "interval is above 0 and false alarm is not higher.", "",
                  "| Candidate | Estimable macro-F1 | Difference (95%) | False alarm difference (95%) | Verdict |",
                  "|---|---|---|---|---|"]
        for r in results:
            if r is ref or "real_predictions" not in r:
                continue
            d = paired_difference(ref, r)
            lines.append(f"| {r['candidate']['name']} | {r['summary']['macro_f1_real_estimable_pooled']:.3f} | "
                         f"{d['macro_f1_estimable_diff']:+.3f} ({d['macro_f1_estimable_diff_95'][0]:+.3f} to "
                         f"{d['macro_f1_estimable_diff_95'][1]:+.3f}) | {d['false_alarm_diff']:+.3f} "
                         f"({d['false_alarm_diff_95'][0]:+.3f} to {d['false_alarm_diff_95'][1]:+.3f}) | {verdict(d)} |")
    if results:
        classes = list(results[0]["pooled"]["per_class_real"])
        lines += ["", "## Per class on real rows (mean of repeats)", "",
                  f"F1, the 95% interval on recall, and the real support; under {MIN_SUPPORT} real rows the cell "
                  "reads \"not estimable\". The composition column is the first candidate's training rows.", "",
                  "| Class | Real / synthetic rows | " + " | ".join(r["candidate"]["name"] for r in results) + " |",
                  "|---|---|" + "---|" * len(results)]
        for c in classes:
            comp = results[0]["composition"][c]
            cells = [_cell(r["pooled"]["per_class_real"][c]) for r in results]
            lines.append(f"| {c.removeprefix('CPP_')} | {comp['real']} / {comp['synthetic']} | " + " | ".join(cells) + " |")
        lines += ["", "## Rule stages (mean of repeats)", "",
                  "| Candidate | Stage | Real fires (right) | Synthetic fires (right) | Wrong real rows |",
                  "|---|---|---|---|---|"]
        for r in results:
            for stage, e in r["pooled"]["rule_stages"].items():
                lines.append(f"| {r['candidate']['name']} | {stage} | {e['real']['fires']} ({e['real']['right']}) | "
                             f"{e['synthetic']['fires']} ({e['synthetic']['right']}) | "
                             f"{', '.join(e['real']['wrong_rows']) or '-'} |")
        contested = [r for r in results if r["pooled"].get("rule_contest")]
        if contested:
            lines += ["", "## Rule stages against the classifier (mean of repeats, real rows)", "",
                      "Rows where a stage would fire, whatever the rule mode. Under `override` the rule decides "
                      "them all; under `fallback` the classifier keeps the rows where it names a class. "
                      "\"Model overrode\" = it named a different class from the rule.", "",
                      "| Candidate | Mode | Stage | Would fire (rule right) | Decided by rule | Model kept, same class | "
                      "Model overrode (model right / rule right) | Decision right |",
                      "|---|---|---|---|---|---|---|---|"]
            for r in contested:
                for stage, e in r["pooled"]["rule_contest"].items():
                    x = e["real"]
                    lines.append(f"| {r['candidate']['name']} | {r.get('rule_mode', 'override')} | {stage} | "
                                 f"{x['would_fire']} ({x['rule_right']}) | {x['decided_by_rule']} | "
                                 f"{x['model_kept_same']} | {x['model_overrode']} ({x['model_overrode_model_right']} / "
                                 f"{x['model_overrode_rule_right']}) | {x['decision_right']} |")
    text = "\n".join(lines) + "\n"
    (directory / name).write_text(text, encoding="utf-8", newline="\n")
    return text


DATA_FILES = ("annotations/labels.jsonl", "splits/splits.csv", "features/features.csv")


def dataset_at(rev: str, into: Path) -> str:
    """Write the dataset files committed at `rev` under `into` (same layout as DS); return the commit."""
    import subprocess

    sha = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--verify", f"{rev}^{{commit}}"],
                         capture_output=True, text=True, check=True).stdout.strip()
    for name in DATA_FILES:
        blob = subprocess.run(["git", "-C", str(ROOT), "show", f"{sha}:{(DS / name).relative_to(ROOT).as_posix()}"],
                              capture_output=True, check=True).stdout
        (into / name).parent.mkdir(parents=True, exist_ok=True)
        (into / name).write_bytes(blob)
    return sha


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="score one candidate")
    r.add_argument("candidate", help="candidate JSON file")
    r.add_argument("--models-dir", default=str(DS / "models"))
    r.add_argument("--out", default=str(OUT))
    r.add_argument("--data-rev", help="score on the dataset committed at this git revision, not the working tree")
    c = sub.add_parser("compare", help="write candidates.md from every result")
    c.add_argument("--out", default=str(OUT))
    c.add_argument("--reference", help="candidate every other one is compared with, paired")
    c.add_argument("--prefix", default="", help="only results whose file name starts with this")
    c.add_argument("--name", default="candidates.md", help="output file name")
    a = ap.parse_args(argv)

    if a.cmd == "compare":
        print(compare(Path(a.out), a.reference, a.prefix, a.name))
        return 0
    cand = load_candidate(a.candidate)
    if a.data_rev:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            sha = dataset_at(a.data_rev, Path(tmp))
            result = evaluate(cand, Path(a.models_dir), Path(tmp))
        result["data_rev"] = sha
    else:
        result = evaluate(cand, Path(a.models_dir))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{cand['name']}.json"
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    s = result["summary"]
    print(f"{cand['name']}: real macro-F1 {s['macro_f1_real_mean']:.3f} ± {s['macro_f1_real_sd']:.3f} "
          f"(mean of repeats {s['macro_f1_real_pooled']:.3f}); all rows {s['macro_f1_all_pooled']:.3f}; "
          f"false alarm {s['false_alarm_real_other_pooled']['value']}; {result['rows']['real']} real rows -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
