"""A balanced benchmark on the product's 40 bank problems: build it, run it, score the system.

    wsl python3 scripts/eval_bank_benchmark.py build   [--per-class 40] [--per-problem 3]
    wsl python3 scripts/eval_bank_benchmark.py records [--workers 2]     # slow; resumable
    wsl python3 scripts/eval_bank_benchmark.py score   [--models-dir DIR] [--hold-out-styles]
    wsl python3 scripts/eval_bank_benchmark.py build --v2 / records --v2 / score --v2 [...] / review build|score --v2

Why: the held-out real problems have 0-4 rows for several classes, so they cannot say how the
system does on each misconception. The bank is what students attempt, so this measures every
class there.

build    One single-edit bug per class (`build_bank_synthetic.OPERATORS`) in the bank solutions the
         TRAINING rows were not built from differently: styles A and B (`student_specs_a/b.py`) and
         each problem's reference solution. Kept only if the solution passes every bank test, the
         buggy program fails one, and its code is not a dataset row. `benchmark.jsonl`.
records  Each program through the live path (`build_run_record` + `code_features`): the features
         and the narrow-repair evidence a real submission gets. `records.jsonl`.
score    Repair-first rule, narrow repairs, then the model with its bars. Per class precision,
         recall and F1. `--hold-out-styles` also retrains the execution model twice, each time
         without the bank training rows of one solution style, and scores that style's programs:
         the number to quote, because the served model has seen styles A and B with other bugs.

v2 (`--v2` on build, records and score; `review --v2 build|score`) is the harder benchmark of
`docs/BANK_BENCHMARK_V2.md`: the same bases, but bugs from learned student-fix templates, two-bug
programs, OTHER_ERROR near-misses and the rule-only M02/M03 codes (`bank_benchmark_v2.py`).
Files in `cache/bank_benchmark_v2/`.

Files live in `cache/bank_benchmark/` (not committed: regenerable). Read the scores as an upper
estimate: every bug is one clean edit to a correct solution, which is tidier than real attempts.
Give WSL a memory limit for `records`; a runaway student loop can exhaust it otherwise.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

DS = ROOT / "data" / "misconception_dataset"
HOME = DS / "cache" / "bank_benchmark"
BENCH, RECORDS = HOME / "benchmark.jsonl", HOME / "records.jsonl"
BANK = ROOT / "data" / "cpp_diagnostics" / "problems.json"
OTHER = "CPP_OTHER_ERROR"
SEED = 20261114
MAX_MISSING_SHARE = 0.25


def _bank() -> list[dict]:
    data = json.loads(BANK.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else data["problems"]


# ------------------------------------------------------------------ build

def _run(args):
    from build_student_synthetic import run_tests
    key, code, tests = args
    try:
        return key, run_tests(code, tests)
    except Exception as exc:  # noqa: BLE001
        return key, {"compiled": False, "error": str(exc)}


def build(per_class: int, per_problem: int, workers: int) -> int:
    import build_bank_synthetic as G
    import student_specs_a
    import student_specs_b

    specs = {**student_specs_a.SPECS, **student_specs_b.SPECS}
    tests, bases = {}, {}
    for p in _bank():
        tests[p["id"]] = [{"stdin": t["stdin"], "expected_output": t["expected_output"]} for t in p["test_cases"]]
        bases[(p["id"], "R")] = p["reference_solution_source"]
        for style in ("A", "B"):
            if style in specs.get(p["id"], {}):
                bases[(p["id"], style)] = specs[p["id"]][style]
    with ProcessPoolExecutor(workers) as ex:
        good = {k for k, r in ex.map(_run, [(k, c, tests[k[0]]) for k, c in bases.items()])
                if r.get("compiled") and r.get("passed") == r.get("total")}
    seen = G.known_code()
    cands = []
    for pid, style in sorted(good):
        for label, op in G.OPERATORS.items():
            try:
                muts = op(bases[(pid, style)])
            except Exception:  # noqa: BLE001
                muts = []
            for i, (code, before, after) in enumerate(muts[:G.PER_OPERATOR]):
                h = G.norm(code)
                if h not in seen and code != bases[(pid, style)] and G.label_possible(label, bases[(pid, style)]):
                    seen.add(h)
                    cands.append(((pid, style, label, i), code, before, after))
    with ProcessPoolExecutor(workers) as ex:
        res = dict(ex.map(_run, [(c[0], c[1], tests[c[0][0]]) for c in cands]))
    ok = [c for c in cands if res[c[0]].get("compiled") and res[c[0]].get("passed") != res[c[0]].get("total")
          and G.failure_fits(c[0][2], res[c[0]].get("statuses") or [])]
    random.Random(SEED).shuffle(ok)
    kept, n_class, n_cp = [], Counter(), Counter()
    for styles in (("A", "B"), ("R",)):   # student styles first, reference solutions fill the gaps
        for (pid, style, label, i), code, before, after in ok:
            if style in styles and n_class[label] < per_class and n_cp[(label, pid)] < per_problem:
                n_class[label] += 1
                n_cp[(label, pid)] += 1
                kept.append({"id": f"bk-{pid.lower()}-{style.lower()}-{label[4:].lower()}-{i}", "problem": pid, "base": style,
                             "label": label, "code": code, "before": before[:200], "after": after[:200]})
    HOME.mkdir(parents=True, exist_ok=True)
    BENCH.write_text("".join(json.dumps(k) + "\n" for k in kept), encoding="utf-8", newline="\n")
    print(f"solutions {len(bases)} (passing {len(good)}), candidates {len(cands)}, verified {len(ok)}, kept {len(kept)}")
    print({k[4:]: v for k, v in sorted(n_class.items())})
    return 0


# ---------------------------------------------------------------- records

def _record(args):
    os.environ.setdefault("SANDBOX_MODE", "none")
    from backend.app.analysis.model_runner import code_features, compiler_warnings
    from backend.app.analysis.run_record import build_run_record

    g, tests, context = args
    rr = build_run_record(g["code"], tests, context=context)
    slim = None
    if rr:
        cf = rr.get("cf") or {}
        slim = {"seconds": rr.get("seconds"), "tests": {k: (rr.get("tests") or {}).get(k) for k in ("passed", "total")},
                "cf_narrow": rr.get("cf_narrow"), "budget_hit": cf.get("budget_hit")}
    return {"id": g["id"], "problem": g["problem"], "base": g["base"], "label": g["label"],
            "features": code_features(g["code"], "cpp", compiler_warnings(g["code"]), rr), "record": slim}


def _context(g: dict, bank: dict, pool: dict) -> dict:
    """What a live submission on this problem gets (`run_record.context_for_submission`): the problem's
    correct programs, minus the base this bug was made from, and the test tags."""
    own = {"R": "bank:REF"}.get(g["base"], f"bank:{g['base']}")
    return {"references": [r["code"] for r in pool.get(f"bank-{g['problem']}", []) if r["user"] != own],
            "tags": [t.get("diagnostic_tag") for t in bank[g["problem"]]["test_cases"]]}


def _record_v2(args):
    """The v1 record, plus what the rule engine reads: static evidence, bank test statuses, the source."""
    from dataclasses import asdict

    from backend.app.analysis.cpp_static import CppStaticAnalyzer

    g = args[0]
    out = _record(args)
    out.update({"source": g["source"], "kind": g["kind"], "statuses": g["statuses"],
                "static": [asdict(r) for r in CppStaticAnalyzer().analyze(g["code"])]})
    return out


def records(workers: int, v2: bool = False, out: Path | None = None, with_context: bool = False) -> int:
    """`with_context`: pass the problem's correct programs and test tags as the live pipeline does
    (schema 1.4 `ref.*` and `bank.*`); `out` keeps such records apart from the plain ones."""
    from build_reference_pool import bank_pool
    bench, recs, fn = (BENCH2, RECORDS2, _record_v2) if v2 else (BENCH, RECORDS, _record)
    recs = out or recs
    bank = {p["id"]: p for p in _bank()}
    pool = bank_pool() if with_context else {}
    tests = {p["id"]: [{"input": t["stdin"], "output": t["expected_output"]} for t in p["test_cases"]] for p in _bank()}
    done = {json.loads(line)["id"] for line in recs.open(encoding="utf-8") if line.strip()} if recs.exists() else set()
    todo = [g for g in (json.loads(line) for line in bench.open(encoding="utf-8")) if g["id"] not in done]
    print(f"to run {len(todo)}, done {len(done)}", flush=True)
    with ProcessPoolExecutor(workers) as ex, recs.open("a", encoding="utf-8", newline="\n") as fh:
        jobs = [ex.submit(fn, (g, tests[g["problem"]], _context(g, bank, pool) if with_context else None)) for g in todo]
        for n, fut in enumerate(as_completed(jobs), 1):
            fh.write(json.dumps(fut.result()) + "\n")
            fh.flush()
            if n % 20 == 0 or n == len(todo):
                print(f"{n}/{len(todo)}", flush=True)
    return 0


# ------------------------------------------------------------------ score

def _table(pairs: list[tuple[str | None, str]], title: str) -> list[str]:
    from tune_class_thresholds import f1_of, macro_f1
    named = [(a, b) for a, b in pairs if a not in (None, OTHER)]
    other = sum(b == OTHER for _, b in pairs)
    right = sum(a == b for a, b in named)
    lines = [f"### {title}", "",
             f"{len(pairs)} programs. Accuracy {sum(a == b for a, b in pairs) / len(pairs):.3f}, macro-F1 {macro_f1(pairs):.3f}, "
             f"precision when it names a class {right}/{len(named)} = {right / max(len(named), 1):.3f}, "
             f"recall {right / max(sum(b != OTHER for _, b in pairs), 1):.3f}, "
             f"false alarms on OTHER_ERROR {sum(b == OTHER for _, b in named)}/{other}, "
             f"abstained {sum(a is None for a, _ in pairs) / len(pairs):.3f}.", "",
             "| Class | Programs | Precision | Recall | F1 |", "|---|---:|---:|---:|---:|"]
    for c in sorted({b for _, b in pairs}):
        pr, rc, f1, n = f1_of(pairs, c)
        lines.append(f"| {c[4:]} | {n} | {pr:.2f} | {rc:.2f} | {f1:.2f} |")
    return lines + [""]


def _decision(model, probs, row) -> tuple[str | None, float]:
    """(label or None when it abstains, the probability the decision reports), in serving order and
    in the served rule mode (`MODEL_RULE_MODE`, as `xgb_classifier.runtime_decision`): `override` runs
    the rule stages first; `fallback` runs the rule-only classes' class rule first, and the other
    stages only when the classifier abstains or says OTHER_ERROR."""
    import numpy as np

    from backend.app.config import settings
    from backend.app.diagnosis.applicability import move_ruled_out_mass, ruled_out
    from backend.app.diagnosis.xgb_classifier import (decide, mask_rule_only, rule_confidence, rule_only_hit,
                                                      staged_rule_override)

    fallback = settings.model_rule_mode == "fallback"
    if fallback:
        only = rule_only_hit(row["features"])
        if only:
            return only, rule_confidence("class_rule")
    else:
        hit = staged_rule_override(row["features"], row["record"])
        if hit:
            return hit[0], rule_confidence(hit[1])
    feats = row["features"]
    label, prob = None, 0.0
    if sum(feats.get(f) is None for f in model.features) / len(model.features) <= MAX_MISSING_SHARE:
        p = move_ruled_out_mass(np.asarray(probs, dtype=float), model.classes, ruled_out(feats))
        # As ModelClassifier.predict: the classifier never names a rule-only class.
        p = mask_rule_only(p, model.classes)
        idx, abstained = decide(p, model.classes, model.threshold, model.class_thresholds)
        label, prob = (None if abstained else model.classes[idx]), float(p[idx])
    if fallback and label in (None, "CPP_OTHER_ERROR"):
        hit = staged_rule_override(feats, row["record"])
        if hit:
            return hit[0], rule_confidence(hit[1])
    return label, prob


def _system(model, probs, row) -> str | None:
    return _decision(model, probs, row)[0]


def _held_out_probs(model, models_dir: Path, X, rows: list[dict], data_from: Path | None,
                    add_prefixes: tuple[str, ...] = (), rest: bool = False) -> dict:
    """Row index -> calibrated probabilities from the execution model retrained without the bank
    training rows of that row's solution style (styles A and B only).

    `add_prefixes`: the retrains also use these feature blocks (schema 1.4 `ref.`, `bank.`), so a
    before/after on the same rows and procedure measures what new evidence adds. `rest`: programs on
    other bases (reference solutions, bank variants) get a retrain on every training row with the same
    feature list, instead of the served model, which may lack the added features."""
    import numpy as np
    import pandas as pd
    import train_xgb_misconception as T

    from backend.app.diagnosis.xgb_classifier import rescale

    from tracelearn_features.schema import feature_names

    prof = json.loads((models_dir / "metrics_v1.json").read_text(encoding="utf-8")).get("profile") or {}
    T.set_profile(prof.get("name", "plain"))
    augment = prof.get("real_augment")
    feats = list(model.features) + [f for f in feature_names() if add_prefixes and f.startswith(add_prefixes)
                                    and f not in model.features]
    X = np.array([[r["features"].get(f) if r["features"].get(f) is not None else math.nan for f in feats] for r in rows],
                 dtype=float)
    src = data_from or DS   # --data-from: score training data other than this checkout's (a before/after)
    meta = {}
    for line in (src / "annotations" / "labels.jsonl").open(encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            meta[r["row_id"]] = r
    with (src / "splits" / "splits.csv").open(newline="", encoding="utf-8") as fh:
        split = {r["row_id"]: r["split"] for r in csv.DictReader(fh)}
    train = []
    with (src / "features" / "features.csv").open(newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        col = {f: i for i, f in enumerate(header)}
        for rec in reader:
            rid, m = rec[0], meta[rec[0]]
            if split[rid] not in ("train", "dev_gold") or not T.plain_row_selected(rid, m):
                continue
            # A class the scored model does not have (the OUTPUT_FORMAT split) trains as its
            # parent, OTHER_ERROR, as eval_candidate_oof folds split classes back.
            lab = rec[1] if rec[1] in model.classes else "CPP_OTHER_ERROR"
            train.append((rid, lab, [float(rec[col[f]]) if f in col and rec[col[f]] not in ("", "nan", "NaN")
                                     else math.nan for f in feats]))
    out = {}
    for style in ("A", "B", *(("rest",) if rest else ())):
        if style == "rest":
            keep, test = train, [i for i, r in enumerate(rows) if r["base"] not in ("A", "B")]
        else:
            keep = [t for t in train if not (t[0].startswith("stu-cp") and (meta[t[0]].get("seed_ref") or "").endswith(":" + style))]
            test = [i for i, r in enumerate(rows) if r["base"] == style]
        if not test:
            continue
        frame = pd.DataFrame({"label": [t[1] for t in keep],
                              "label_confidence": [float(meta[t[0]].get("label_confidence") or 0.6) for t in keep],
                              "dataset_source": [meta[t[0]]["dataset_source"] for t in keep]})
        w, _ = T.compute_weights(frame, 1.0)
        X_fit = np.array([t[2] for t in keep])
        y_fit = np.array([model.classes.index(t[1]) for t in keep])
        if augment:   # the trainer's real-row augmentation, as the model being scored was trained
            real = (frame["dataset_source"] != "SYNTHETIC").to_numpy()
            X_new, y_new = T.augment_real_rows(X_fit, y_fit, real, model.classes, augment, 7)
            X_fit, y_fit = np.vstack([X_fit, X_new]), np.concatenate([y_fit, y_new])
            w = np.concatenate([w, np.full(len(y_new), float(augment.get("weight", 0.5)))])
        probs = rescale(T._fit_predict(X_fit, y_fit, w, X[test], 7, len(model.classes)), model.temperature)
        out.update({i: probs[j] for j, i in enumerate(test)})
    return out


def score(models_dir: Path, hold_out_styles: bool, report: Path | None, data_from: Path | None = None,
          records_path: Path = RECORDS, add_prefixes: tuple[str, ...] = (), rest: bool = False) -> int:
    import numpy as np

    from backend.app.diagnosis.xgb_classifier import ModelClassifier, rescale

    rows = [json.loads(line) for line in records_path.open(encoding="utf-8")]
    model = ModelClassifier.load("execution", models_dir)
    X = np.array([[r["features"].get(f) if r["features"].get(f) is not None else math.nan for f in model.features] for r in rows], dtype=float)
    served = rescale(model._raw(X.astype(np.float32)), model.temperature)
    try:
        shown = Path(models_dir).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        shown = Path(models_dir).name
    lines = ["# Bank benchmark", "", "Generated by `scripts/eval_bank_benchmark.py score`. Do not edit by hand.", "",
             f"Model `{shown}` (execution, sha256 {model.model_sha256[:12]}, threshold {model.threshold}, "
             f"bars {model.class_thresholds}).", "",
             "Every bug is one clean edit to a correct bank solution, so these are upper estimates.", ""]
    lines += _table([(_system(model, served[i], r), r["label"]) for i, r in enumerate(rows)], "Served system, all programs")
    ref = [i for i, r in enumerate(rows) if r["base"] == "R"]
    if ref:
        lines += _table([(_system(model, served[i], rows[i]), rows[i]["label"]) for i in ref],
                        "Served system, programs built on reference solutions (not a training style)")
    if hold_out_styles:
        held = _held_out_probs(model, models_dir, X, rows, data_from, add_prefixes, rest)
        pairs = [(_system(model, held[i], rows[i]), rows[i]["label"]) for st in ("A", "B")
                 for i in range(len(rows)) if rows[i]["base"] == st]
        title = "Solution style held out of training (the number to quote)"
        lines += _table(pairs, title + (f", with {' '.join(add_prefixes)}" if add_prefixes else ""))
    text = "\n".join(lines)
    print(text)
    if report:
        report.write_text(text + "\n", encoding="utf-8", newline="\n")
    return 0


# --------------------------------------------------------------------- v2

HOME2 = DS / "cache" / "bank_benchmark_v2"
BENCH2, RECORDS2 = HOME2 / "benchmark.jsonl", HOME2 / "records.jsonl"
REVIEW2 = HOME2 / "review"
LABELS2 = DS / "review" / "agent_labels_bb2"
TEMPLATES = DS / "cache" / "learned_mutants" / "templates.json"
VARIANT_DIRS = (ROOT / "data" / "cpp_problems" / "variants", ROOT / "data" / "cpp_diagnostics" / "variants")
SEED2 = 20261204
COMPONENT = "component"   # a single edit used only inside a two-bug program


def _bases_v2() -> dict[tuple[str, str], str]:
    """(problem, style) -> code, comments stripped: styles A and B and the reference solution (R).
    Never styles C/D (`student_specs_c.SPECS_CD`): those are training lanes."""
    import bank_benchmark_v2 as V
    import student_specs_a
    import student_specs_b

    specs = {**student_specs_a.SPECS, **student_specs_b.SPECS}
    bases = {}
    for p in _bank():
        bases[(p["id"], "R")] = V.strip_comments(p["reference_solution_source"])
        for style in ("A", "B"):
            if style in specs.get(p["id"], {}):
                bases[(p["id"], style)] = V.strip_comments(specs[p["id"]][style])
    return bases


def _run_all(codes: dict, tests: dict, workers: int) -> dict:
    """key -> run_tests result for {key: (problem, code)}, each distinct program run once."""
    import build_bank_synthetic as G

    uniq = {}
    for key, (pid, code) in codes.items():
        uniq.setdefault((pid, G.norm(code)), (pid, code))
    with ProcessPoolExecutor(workers) as ex:
        res = dict(ex.map(_run, [(k, c, tests[pid]) for k, (pid, c) in uniq.items()], chunksize=4))
    return {key: res[(pid, G.norm(code))] for key, (pid, code) in codes.items()}


def _fails(label: str, r: dict) -> bool:
    import build_bank_synthetic as G
    return bool(r.get("compiled")) and r.get("passed") != r.get("total") and G.failure_fits(label, r.get("statuses") or [])


def build_v2(per_problem: int, per_source_class: int, pairs_per_base: int, workers: int) -> int:
    import build_bank_synthetic as G
    import learned_mutants as L

    import bank_benchmark_v2 as V

    tests = G.load_bank()
    bases = _bases_v2()
    base_runs = _run_all({k: (k[0], c) for k, c in bases.items()}, tests, workers)
    good = sorted(k for k, r in base_runs.items() if r.get("compiled") and r.get("passed") == r.get("total"))
    print(f"bases {len(bases)}, passing every bank test {len(good)}", flush=True)
    templates = json.loads(TEMPLATES.read_text(encoding="utf-8"))
    rng = random.Random(SEED2)
    known = G.known_code()

    singles = {}   # key -> item; one per (base, label, code)

    def add(pid, style, label, source, kind, code, before, after, keep_all=False):
        base = bases[(pid, style)] if style != "V" else bases[(pid, "R")]
        if code == base or not G.label_possible(label, base):
            return
        h = G.norm(code)
        key = (pid, style, label, source, h)
        if h not in known and key not in singles:
            singles[key] = {"problem": pid, "base": style, "label": label, "source": source, "kind": kind, "code": code,
                            "before": before[:200], "after": after[:200], "keep_all": keep_all}

    for pid, style in good:
        base = bases[(pid, style)]
        for label, op in G.OPERATORS.items():
            if label != OTHER:
                for code, before, after in _safe(op, base)[:G.PER_OPERATOR]:
                    add(pid, style, label, COMPONENT, op.__name__, code, before, after)
        found = _safe(lambda c: L.apply_templates(c, templates), base)
        rng.shuffle(found)
        per_cls = Counter()
        for cls, code, ti in found:
            if per_cls[cls] < 6:
                per_cls[cls] += 1
                add(pid, style, cls, "template", f"t{ti}", code, "template", f"t{ti}")
        for kind, code, before, after in _safe(V.m_near_miss, base):
            add(pid, style, OTHER, "near_miss", kind, code, before, after)
        for code, before, after in _safe(V.m_index_value, base):
            add(pid, style, V.M02, "m02_m03", "index_value", code, before, after)
        for code, before, after in _safe(V.m_print_return, base):
            add(pid, style, V.M03, "m02_m03", "print_return", code, before, after)
    for d in VARIANT_DIRS:   # the bank's own CPP-M02 / CPP-M03 variant programs, built on nothing
        for f in sorted(d.glob("CP*__CPP-M0[23]_*.cpp")):
            if "sanitize" in f.name:
                continue
            pid, code = f.name.split("__")[0], f.name.split("__")[1][:7]
            add(pid, "V", V.BANK_CODE[code], "m02_m03", "bank_variant",
                V.strip_comments(f.read_text(encoding="utf-8")), f.name, "(bank variant)", keep_all=True)
    print(f"single-edit programs {len(singles)}", Counter(k[3] for k in singles), flush=True)
    runs = _run_all({k: (it["problem"], it["code"]) for k, it in singles.items()}, tests, workers)
    ok = {k: it for k, it in singles.items() if _fails(it["label"], runs[k])}
    print("verified", Counter((k[3], V.short(k[2])) for k in ok), flush=True)

    # Two-bug programs: two verified single edits of different classes on one base.
    pairs = {}
    by_base = defaultdict(list)
    for k, it in ok.items():
        if it["source"] in (COMPONENT, "template") and it["label"] not in (OTHER, *V.RULE_ONLY):
            by_base[(it["problem"], it["base"])].append(k)
    for (pid, style), keys in sorted(by_base.items()):
        base = bases[(pid, style)]
        cands = [(a, b) for i, a in enumerate(keys) for b in keys[i + 1:] if a[2] != b[2]]
        rng.shuffle(cands)
        made = 0
        for a, b in cands:
            if made >= pairs_per_base:
                break
            ea, eb = V.edit_of(base, ok[a]["code"]), V.edit_of(base, ok[b]["code"])
            code = V.combine(base, ea, eb)
            if code is None or G.norm(code) in known:
                continue
            pairs[(a, b)] = code
            made += 1
    pair_runs = _run_all({k: (k[0][0], c) for k, c in pairs.items()}, tests, workers)
    two = []
    for (a, b), code in pairs.items():
        r = pair_runs[(a, b)]
        if not r.get("compiled"):
            continue
        label = V.two_bug_label(a[2], b[2], runs[a].get("statuses") or [], runs[b].get("statuses") or [], r.get("statuses") or [])
        if not _fails(label, r):
            continue
        it = ok[a]
        two.append(({"problem": it["problem"], "base": it["base"], "label": label, "source": "two_bug",
                     "kind": f"{V.short(a[2])}+{V.short(b[2])}", "code": code,
                     "before": f"{ok[a]['before']} || {ok[b]['before']}"[:200],
                     "after": f"{ok[a]['after']} || {ok[b]['after']}"[:200],
                     "components": [a[2], b[2]], "keep_all": False}, r))
    print("two-bug programs run", len(pairs), "verified", len(two), Counter(V.short(it["label"]) for it, _ in two),
          flush=True)

    items = []
    for k, it in ok.items():
        if it["source"] != COMPONENT:
            items.append({**it, "statuses": runs[k]["statuses"]})
    items += [{**it, "statuses": r["statuses"]} for it, r in two]
    seen, uniq = set(), []
    for it in sorted(items, key=lambda x: (x["source"], x["problem"], x["base"], x["kind"], x["code"])):
        h = G.norm(it["code"])
        if h not in seen:   # one label per program: the first source in name order keeps it
            seen.add(h)
            uniq.append(it)
    kept = V.cap_select(uniq, per_problem, per_source_class, SEED2)
    for it in kept:
        it["id"] = f"b2-{it['problem'].lower()}-{it['base'].lower()}-{it['source']}-{V.stable_id(it['code'])}"
        it["base_code"] = bases[(it["problem"], "R" if it["base"] == "V" else it["base"])]
        it.pop("keep_all", None)
    kept.sort(key=lambda x: x["id"])
    HOME2.mkdir(parents=True, exist_ok=True)
    BENCH2.write_text("".join(json.dumps(k) + "\n" for k in kept), encoding="utf-8", newline="\n")
    table = Counter((V.short(k["label"]), k["source"]) for k in kept)
    print(f"kept {len(kept)} programs on {len({k['problem'] for k in kept})} problems")
    for lab in sorted({k[0] for k in table}):
        print(f"  {lab:20s}", {s: table[(lab, s)] for s in V.SOURCES if table[(lab, s)]})
    return 0


def _safe(fn, code):
    try:
        return list(fn(code))
    except Exception:  # noqa: BLE001
        return []


def _fused_primary(row: dict, tests: list[dict], label: str | None, prob: float) -> str | None:
    """The rule engine's diagnosis (`confidence.fuse_diagnosis`, as served) for one program: the
    static evidence and bank test outcomes of the run, and the model decision as its evidence record."""
    from backend.app.analysis.evidence_models import EvidenceRecord
    from backend.app.config import settings
    from backend.app.diagnosis.confidence import fuse_diagnosis
    from backend.app.diagnosis.cpp_mapping import backend_code_for_model_label, code_for_diagnostic_tag

    from backend.app.diagnosis.taxonomy import M02_INDEX_VALUE

    recs = [EvidenceRecord(**d) for d in row.get("static") or []]
    # As TestAnalyzer under m02_check=output: the first failing test's index/value swap
    # (`bank.idx_val`, measured on the same test in the same order).
    swap = None
    # The swap is information only (as `TestAnalyzer`): it confirms a failing M02 test, names nothing.
    feats = row.get("features") or {}
    if settings.m02_check == "output" and feats.get("bank.idx_val") is not None:
        swap = bool(feats["bank.idx_val"])
        if swap:
            recs.append(EvidenceRecord("test", "OUTPUT_INDEX_VALUE_SWAP", "neutral", 0.0, ""))
    by_tag = defaultdict(list)
    for t, st in zip(tests, row["statuses"]):
        kind, tag = t.get("db_type") or "hidden", t.get("diagnostic_tag")
        if kind == "diagnostic" and tag:
            by_tag[tag].append(st == "pass")
            mid = code_for_diagnostic_tag("cpp", tag)
            if st != "pass" and mid == M02_INDEX_VALUE and swap is False:
                recs.append(EvidenceRecord("test", f"DIAGNOSTIC_{tag.upper()}_FAIL_UNCONFIRMED", "neutral", 0.0, ""))
            elif st != "pass" and mid:
                recs.append(EvidenceRecord("test", f"DIAGNOSTIC_{tag.upper()}_FAIL", "support", 0.0, "", mid,
                                           {"stopped": st in ("timeout", "crash")}))
        elif st != "pass":
            recs.append(EvidenceRecord("test", f"TEST_{kind.upper()}_FAIL", "neutral", 0.0, ""))
    for tag, passes in by_tag.items():
        if any(passes) and not all(passes):
            recs.append(EvidenceRecord("test", "DIAGNOSTIC_CONFLICTING_OUTCOMES", "conflict", 0.0, "",
                                       code_for_diagnostic_tag("cpp", tag)))
    if label is None:
        recs.append(EvidenceRecord("model", "MODEL_ABSTAINED", "neutral", 0.0, ""))
    elif backend_code_for_model_label(label) is None:
        recs.append(EvidenceRecord("model", "MODEL_OTHER_ERROR", "neutral", 0.0, ""))
    else:
        recs.append(EvidenceRecord("model", "MODEL_PREDICTION", "support", round(prob * settings.model_evidence_weight, 4), "",
                                   backend_code_for_model_label(label), {"top_probability": prob}))
    return fuse_diagnosis(recs)["primary"]


def _v2_lines(preds: list[str | None], rows: list[dict], title: str) -> list[str]:
    import bank_benchmark_v2 as V

    pairs = [(a, r["label"]) for a, r in zip(preds, rows)]
    probs = [r["problem"] for r in rows]
    s = V.summary(pairs, probs)
    w = V.problem_weights(probs)
    lines = [f"### {title}", "",
             f"{s['programs']} programs on {len(set(probs))} problems. Accuracy {s['accuracy']:.3f}, "
             f"macro-F1 {s['macro_f1']:.3f}, problem-weighted macro-F1 **{s['macro_f1_problem_weighted']:.3f}**, "
             f"precision when it names a class {s['precision_named']:.3f} ({s['named']} named), "
             f"false alarm on OTHER_ERROR {s['false_alarm_other']:.3f} (of {s['other_programs']}), "
             f"abstained {s['abstained']:.3f}.", "",
             "| Class | Programs | Problems | Precision | Recall | F1 | F1, problem-weighted |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for c in sorted({b for _, b in pairs}, key=lambda c: (c in V.RULE_ONLY, c == OTHER, c)):
        pr, rc, f1, n = V.prf(pairs, c)
        f1w = V.prf(pairs, c, w)[2]
        lines.append(f"| {V.short(c)}{' (rules)' if c in V.RULE_ONLY else ''} | {int(n)} | "
                     f"{len({r['problem'] for r in rows if r['label'] == c})} | {pr:.2f} | {rc:.2f} | {f1:.2f} | {f1w:.2f} |")
    lines += ["", "| Source | Programs | Accuracy | Precision when named (named) |", "|---|---:|---:|---:|"]
    for src in V.SOURCES:
        sel = [(a, b) for (a, b), r in zip(pairs, rows) if r["source"] == src]
        if sel:
            named = [(a, b) for a, b in sel if a not in (None, OTHER)]
            shown = f"{sum(a == b for a, b in named) / len(named):.3f} ({len(named)})" if named else "n/a (0)"
            lines.append(f"| {src} | {len(sel)} | {sum(a == b for a, b in sel) / len(sel):.3f} | {shown} |")
    return lines + [""]


def _dropped_generators() -> set[tuple[str, str]]:
    f = LABELS2 / "generator_precision.json"
    if not f.exists():
        return set()
    return {tuple(x) for x in json.loads(f.read_text(encoding="utf-8")).get("dropped", [])}


def score_v2(models_dir: Path, hold_out_styles: bool, report: Path | None, data_from: Path | None = None,
             records_path: Path | None = None, add_prefixes: tuple[str, ...] = (), rest: bool = False) -> int:
    import numpy as np

    import bank_benchmark_v2 as V
    from backend.app.diagnosis.xgb_classifier import ModelClassifier, rescale

    os.chdir(ROOT)   # the evidence weights are read from a path relative to the repository
    bank_tests = {p["id"]: p["test_cases"] for p in _bank()}
    dropped = _dropped_generators()
    all_rows = [json.loads(line) for line in (records_path or RECORDS2).open(encoding="utf-8") if line.strip()]
    rows = [r for r in all_rows if (r["label"], r["source"]) not in dropped]
    model = ModelClassifier.load("execution", models_dir)
    X = np.array([[r["features"].get(f) if r["features"].get(f) is not None else math.nan for f in model.features] for r in rows], dtype=float)
    served = rescale(model._raw(X.astype(np.float32)), model.temperature)

    def predict(probs_of) -> list[str | None]:
        out = []
        for i, r in enumerate(rows):
            label, p = _decision(model, probs_of(i), r)
            out.append(V.fused_label(label, _fused_primary(r, bank_tests[r["problem"]], label, p)))
        return out

    try:
        shown = Path(models_dir).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        shown = Path(models_dir).name
    lines = ["# Bank benchmark v2", "", "Generated by `scripts/eval_bank_benchmark.py score --v2`. Do not edit by hand.", "",
             f"Model `{shown}` (execution, sha256 {model.model_sha256[:12]}, threshold {model.threshold}, "
             f"bars {model.class_thresholds}).", "",
             "The system's answer is the served decision (rule stages, then the classifier with its bars). "
             "M02_INDEX_VALUE and M03_MISSING_RETURN have no model class: for them the answer is the rule engine's "
             "diagnosis (`confidence.fuse_diagnosis`, model-first, as served), which a rule-only code reaches only when "
             "the classifier says OTHER_ERROR or abstains. Problem-weighted: every bank problem counts once in total.", ""]
    if dropped:
        lines += [f"Left out after the blind label check (agreed precision under 0.8): "
                  f"{', '.join(f'{V.short(a)} from {b}' for a, b in sorted(dropped))} "
                  f"({len(all_rows) - len(rows)} programs).", ""]
    lines += _v2_lines(predict(lambda i: served[i]), rows, "Served system, all programs")
    if hold_out_styles:
        held = _held_out_probs(model, models_dir, X, rows, data_from, add_prefixes, rest)
        title = "Solution style held out of training (the number to quote)"
        lines += _v2_lines(predict(lambda i: held.get(i, served[i])), rows,
                           title + (f", with {' '.join(add_prefixes)}" if add_prefixes else ""))
        lines += ["Programs on styles A and B are scored by the execution model retrained without the bank training "
                  "rows of that style. Programs on the reference solutions (R) and the bank variants (V) are scored by "
                  + ("a retrain on every training row with the same feature list (--retrain-rest)." if rest else
                     "the served model: no training row was built from them."), ""]
    text = "\n".join(lines)
    print(text)
    if report:
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(text + "\n", encoding="utf-8", newline="\n")
    return 0


# ----------------------------------------------------------- v2 review

REVIEW_SHARD = 25


def review_v2_build(per_class: int, decoys: int, cn_root: Path) -> int:
    """Blind sheets: `per_class` programs per label (spread over its sources) and `decoys` real
    CodeNet fix pairs, shuffled; each shows the buggy program and the edit back to its base."""
    import difflib

    import bank_benchmark_v2 as V

    rng = random.Random(SEED2)
    bench = [json.loads(line) for line in BENCH2.open(encoding="utf-8")]
    items = []
    for lab, group_ in sorted(V.group(bench, lambda x: x["label"]).items()):
        by_src = V.group(group_, lambda x: x["source"])
        for g in by_src.values():
            rng.shuffle(g)
        order = sorted(by_src)
        picked = []
        while len(picked) < per_class and any(by_src[s] for s in order):   # round-robin over sources
            for s in order:
                if by_src[s] and len(picked) < per_class:
                    picked.append(by_src[s].pop())
        items += [{"row": x["id"], "draft": lab, "kind": "generated", "source": x["source"], "problem": x["problem"],
                   "bug": x["code"], "fix": x["base_code"]} for x in picked]
    dec = []
    for name in ("accepted.jsonl", "accepted_wide.jsonl"):
        f = DS / "cache" / "fix_pairs_codenet" / name
        if f.exists():
            dec += [json.loads(line) for line in f.open(encoding="utf-8") if line.strip()]
    rng.shuffle(dec)
    per_dec = Counter()
    for p in dec:
        if sum(per_dec.values()) >= decoys or per_dec[p["verified_class"]] >= max(1, decoys // 5):
            continue
        base = cn_root / "data" / p["problem"] / "C++"
        try:
            bug = (base / f"{p['buggy']}.cpp").read_text(errors="replace")
            fix = (base / f"{p['fixed']}.cpp").read_text(errors="replace")
        except OSError:
            continue
        per_dec[p["verified_class"]] += 1
        items.append({"row": p["row_id"], "draft": p["verified_class"], "kind": "decoy", "source": "codenet_fix_pair",
                      "problem": None, "bug": bug, "fix": fix})
    rng.shuffle(items)
    REVIEW2.mkdir(parents=True, exist_ok=True)
    for old in REVIEW2.glob("shard_*.txt"):
        old.unlink()
    bank = {p["id"]: p for p in _bank()}
    blocks, key = [], {}
    for n, it in enumerate(items, 1):
        item = f"BB-{n:04d}"
        d = "".join(difflib.unified_diff(it["bug"].splitlines(True), it["fix"].splitlines(True), "buggy", "correct", n=2))
        if it["problem"]:   # the tests in run order, so "the first failing test" can be worked out
            p = bank[it["problem"]]
            tl = "".join(f"  {i}. stdin {t['stdin'].strip()[:70]!r} -> expected {t['expected_output'].strip()[:40]!r}\n"
                         for i, t in enumerate(p["test_cases"], 1))
            head = f"--- problem: {p['title']}. Tests, in the order they run:\n{tl}"
        else:
            head = "--- problem: (an online-judge task; its tests are not shown)\n"
        blocks.append(f"===== {item}\n{head}--- the edit that makes it correct (unified diff, buggy -> correct):\n"
                      f"{d[:2000]}\n--- buggy program:\n{it['bug'][:2600]}\n")
        key[item] = {k: it[k] for k in ("row", "draft", "kind", "source")}
    for i in range(0, len(blocks), REVIEW_SHARD):
        (REVIEW2 / f"shard_{i // REVIEW_SHARD + 1:02d}.txt").write_text("\n".join(blocks[i:i + REVIEW_SHARD]),
                                                                         encoding="utf-8", newline="\n")
    (REVIEW2 / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8", newline="\n")
    print(f"{len(items)} items in {-(-len(items) // REVIEW_SHARD)} shards:",
          dict(Counter((v["kind"], v["draft"]) for v in key.values())))
    return 0


def review_v2_score() -> int:
    """Per generated class (and per source), the share of agreed labels (A = B) that equal the
    draft label. A class below 0.8 keeps only its sources at 0.8 or above; the rest are dropped."""
    import bank_benchmark_v2 as V

    key = json.loads((REVIEW2 / "key.json").read_text(encoding="utf-8"))
    lab = {}
    for who in ("A", "B"):
        lab[who] = {}
        for f in sorted((LABELS2 / who).glob("*.json")):
            lab[who].update(json.loads(f.read_text(encoding="utf-8")))
    per, per_src = defaultdict(Counter), defaultdict(Counter)
    agree = 0
    for item, k in key.items():
        x, y = (lab["A"].get(item) or [None])[0], (lab["B"].get(item) or [None])[0]
        for table, g in ((per, f"{k['kind']}:{k['draft']}"), (per_src, f"{k['kind']}:{k['draft']}:{k['source']}")):
            if x is None or y is None:
                table[g]["missing"] += 1
            elif x != y:
                table[g]["A!=B"] += 1
            elif x == k["draft"]:
                table[g]["right"] += 1
            else:
                table[g][f"wrong:{x}"] += 1
        agree += x is not None and x == y

    def prec(c: Counter) -> float | None:
        decided = sum(v for kk, v in c.items() if kk == "right" or kk.startswith("wrong"))
        return round(c["right"] / decided, 3) if decided else None

    report, dropped = {}, []
    for g, c in sorted(per.items()):
        p = prec(c)
        report[g] = {"precision_on_agreed": p, **dict(c)}
        if g.startswith("generated"):
            report[g]["keep"] = p is not None and p >= 0.8
            if not report[g]["keep"]:
                label = g.split(":", 1)[1]
                for gs, cs in per_src.items():
                    if gs.startswith(g + ":") and (prec(cs) is None or prec(cs) < 0.8):
                        dropped.append([label, gs.rsplit(":", 1)[1]])
    out = {"items": len(key), "A=B": agree, "per_class": report,
           "per_source": {g: {"precision_on_agreed": prec(c), **dict(c)} for g, c in sorted(per_src.items())},
           "dropped": dropped}
    LABELS2.mkdir(parents=True, exist_ok=True)
    (LABELS2 / "generator_precision.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--v2", action="store_true", help="the harder benchmark (cache/bank_benchmark_v2/)")
    b.add_argument("--per-class", type=int, default=None, help="v1: programs per class (40); v2: per class and source (40)")
    b.add_argument("--per-problem", type=int, default=3, help="programs per class and problem")
    b.add_argument("--pairs-per-base", type=int, default=8, help="v2: two-bug programs tried per solution")
    b.add_argument("--workers", type=int, default=4)
    r = sub.add_parser("records")
    r.add_argument("--v2", action="store_true")
    r.add_argument("--workers", type=int, default=2)
    r.add_argument("--out", type=Path, default=None, help="records file (default: the benchmark's own)")
    r.add_argument("--context", action="store_true",
                   help="pass the problem's correct programs (minus the bug's own base) and test tags, as the live "
                        "pipeline does since schema 1.4 (ref.* and bank.* features)")
    s = sub.add_parser("score")
    s.add_argument("--v2", action="store_true")
    s.add_argument("--models-dir", type=Path, default=DS / "models")
    s.add_argument("--hold-out-styles", action="store_true")
    s.add_argument("--records", type=Path, default=None, help="records file (default: the benchmark's own)")
    s.add_argument("--retrain-rest", action="store_true",
                   help="score reference-solution and variant programs with a retrain on every training row (same "
                        "feature list) instead of the served model; use for both sides of a before/after")
    s.add_argument("--add-prefixes", nargs="*", default=[], help="feature blocks added in the hold-out retrains, e.g. ref. bank.")
    s.add_argument("--report", type=Path, default=None, help="also write the tables to this markdown file")
    s.add_argument("--data-from", type=Path, default=None,
                   help="with --hold-out-styles: a directory holding annotations/labels.jsonl, splits/splits.csv and "
                        "features/features.csv to retrain on (default: this checkout's dataset)")
    v = sub.add_parser("review", help="v2 only: blind label check of the generators")
    v.add_argument("step", choices=["build", "score"])
    v.add_argument("--v2", action="store_true")
    v.add_argument("--per-class", type=int, default=20)
    v.add_argument("--decoys", type=int, default=20)
    v.add_argument("--cn-root", type=Path, default=Path(os.path.expanduser("~/codenet/Project_CodeNet")))
    a = ap.parse_args(argv)
    if a.cmd == "build":
        if a.v2:
            return build_v2(a.per_problem, a.per_class or 40, a.pairs_per_base, a.workers)
        return build(a.per_class or 40, a.per_problem, a.workers)
    if a.cmd == "records":
        return records(a.workers, a.v2, a.out, a.context)
    if a.cmd == "review":
        return review_v2_build(a.per_class, a.decoys, a.cn_root) if a.step == "build" else review_v2_score()
    if a.v2:
        return score_v2(a.models_dir, a.hold_out_styles, a.report, a.data_from, a.records, tuple(a.add_prefixes),
                        a.retrain_rest)
    return score(a.models_dir, a.hold_out_styles, a.report, a.data_from, a.records or RECORDS, tuple(a.add_prefixes),
                 a.retrain_rest)


if __name__ == "__main__":
    raise SystemExit(main())
