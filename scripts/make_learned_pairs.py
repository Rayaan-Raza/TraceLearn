"""Realistic buggy/fine pairs for the classes still short of the 5x balance target.

    wsl python3 scripts/make_learned_pairs.py [--workers 8] [--margin 1.1] [--per-problem 12]

Plan step 3a (docs/CLASS_BALANCE_RESEARCH.md section 11). For each class that
`class_balance_report.py` says is still short (OTHER_ERROR real rows / 5 minus the class's real and
realistic rows), build pairs from correct ("fine") programs and keep the fine side as the seed:

1. Bank problems (the 40 the product shows): solutions of styles C and D (`student_specs_c.SPECS_CD`)
   that pass every bank test. Never styles A, B or the reference solutions: the bank benchmark
   (`scripts/eval_bank_benchmark.py`) is built on those.
2. Bug, most realistic first: a learned template from a real student fix whose context matches
   (`learned_mutants.apply_templates`, `cache/learned_mutants/templates.json`). For a class with no
   template (STALE_EXIT, MISSING_BASE_CASE, WRONG_LOOP_DIR) the class's bank operator
   (`build_bank_synthetic.OPERATORS`) places the bug.
3. Kept only if the buggy program compiles and fails the way the class must
   (`build_bank_synthetic.failure_fits`: STALE_EXIT times out, MISSING_BASE_CASE crashes or times
   out), its code is new, and caps hold: one pair per solution and class, `--per-problem` per
   problem and class.
4. Training problems: the verified learned mutants of `scripts/learned_mutants.py`
   (`cache/learned_mutants/accepted.jsonl`: the accepted program passes, the mutant fails) become
   rows too, capped the same way.

Output: `annotations/tier0f_learned_pairs.jsonl` (rows `stu-lp-*`, dataset_source SYNTHETIC,
label_source synthetic, verified_by_execution, seed_ref = the fine program), one proof per row in
`annotations/mutant_proofs/lp-*.json` (the merge's G1 orphan check), and
`reports/learned_pairs_report.md`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import build_bank_synthetic as B  # noqa: E402
from build_student_synthetic import run_tests  # noqa: E402

DS = ROOT / "data" / "misconception_dataset"
OUT = DS / "annotations" / "tier0f_learned_pairs.jsonl"
PROOFS = DS / "annotations" / "mutant_proofs"
REPORT = DS / "reports" / "learned_pairs_report.md"
# The fine (correct) program of each pair. Accepted CodeNet programs are raw source, research only and
# not redistributable, so they live in the git-ignored cache; the committed row keeps only the hash
# (`seed_ref`, `repair.base_sha256`).
FINE = DS / "cache" / "learned_pairs" / "fine_code.jsonl"


def load_fine() -> dict[str, str]:
    return {r["row_id"]: r["fine_code"] for r in map(json.loads, FINE.open(encoding="utf-8"))} if FINE.exists() else {}
SEED = 20261203


def _job(args):
    key, code, tests = args
    try:
        return key, run_tests(code, tests)
    except Exception as exc:  # noqa: BLE001
        return key, {"compiled": False, "error": str(exc)}


def row(pid_full: str, tag: str, idx: int, label: str, op: str, code: str, base: str, res: dict) -> dict:
    sha = hashlib.sha256(code.encode()).hexdigest()
    return {
        "row_id": f"stu-lp-{tag}-{idx:03d}", "dataset_source": "SYNTHETIC",
        "source_record_id": f"learned_pair:{pid_full}:{tag}:{idx}", "problem_id": pid_full, "problem_cluster": None,
        "language": "cpp", "label": label, "label_source": "synthetic", "label_confidence": 0.9, "secondary_labels": [],
        "verdict": None, "firing_functions": ["learned_pair"], "seed_ref": f"fine:{hashlib.sha256(base.encode()).hexdigest()[:16]}",
        "mutation_op": op, "verified_by_execution": True,
        "repair": {"op": "inverse_edit", "note": "fine program kept as seed", "base_sha256": hashlib.sha256(base.encode()).hexdigest()[:16]},
        "meta": {"user_id_hash": None, "attempt_index": None, "timestamp": None, "prev_submission_id": None,
                 "fine_code": base},   # moved to FINE by write_outputs
        "static": {"source_code": code, "source_code_sha256": sha},
        "warnings": {"compile_warnings": res.get("warnings", "")},
        "runtime": {"tests_passed": res.get("passed"), "tests_failed": (res.get("total") or 0) - (res.get("passed") or 0),
                    "tests_total": res.get("total"), "sanitizer_ok": None},
        "tests": {}, "cpg": {}, "context": {},
        "pipeline_run_id": "make_learned_pairs/1.0.0", "taxonomy_version": "tl-cpp-v2", "schema_version": "1.1",
    }


def applicable(label: str, code: str) -> bool:
    """The served runtime's applicability check (backend/app/diagnosis/applicability.py) on the buggy
    program's own features: a row whose label the runtime rules out (e.g. MISSING_BASE_CASE with no
    recursive call it can see) could never be predicted, and contradicts the dataset contract
    (backend/tests/test_applicability.py)."""
    from backend.app.analysis.model_runner import code_features
    from backend.app.diagnosis.applicability import ruled_out
    return label not in ruled_out(code_features(code, "cpp"))


RET_TYPES = r"(?:int|long long|long|ll|LL|i64|int64_t|unsigned long long|ull|unsigned|void|bool|double|auto|string|size_t)"
BASE_IF = r"\bif\s*\([^{};]*\)\s*(?:\{\s*return\b[^;]*;\s*\}|return\b[^;]*;)"


def recursive_functions(code: str) -> list[tuple[int, int]]:
    """Bodies (open brace, close brace) of functions that call themselves."""
    out = []
    for f in re.finditer(rf"\b{RET_TYPES}\s+([A-Za-z_]\w*)\s*\([^)]*\)\s*\{{", code):
        name = f.group(1)
        body = B.A._brace_body(code, f.end() - 1)
        if body and name != "main" and re.search(rf"\b{name}\s*\(", code[body[0] + 1:body[1]]):
            out.append(body)
    return out


def m_missing_base_broad(code: str) -> list[str]:
    """`build_bank_synthetic.m_missing_base` with CodeNet's return types (`ll`, `auto`, ...): a
    recursive function loses one `if (...) return ...;` stopping case."""
    out = []
    for b0, b1 in recursive_functions(code):
        for m in re.finditer(BASE_IF, code[b0:b1]):
            s, e = b0 + m.start(), b0 + m.end()
            out.append(code[:s] + code[e:])
    return out


def recursive_pairs(a, want: int, seen: set, rng, per_class: Counter, per_prob: Counter,
                    scan: int = 600, per_problem_fine: int = 4) -> list[dict]:
    """MISSING_BASE_CASE pairs from accepted CodeNet programs that recurse, on every train problem
    with derived tests (the general pools hold almost no recursion)."""
    import csv as _csv
    import gzip as _gzip
    label = "CPP_MISSING_BASE_CASE"
    clusters = {r["problem_id"] for r in _csv.DictReader((DS / "splits" / "codenet_clusters.csv").open(encoding="utf-8"))
                if r["split"] == "train"}
    fine, ftests = {}, {}
    for tf in sorted((DS / "cache" / "codenet_verified" / "tests").glob("p*.json.gz")):
        pid = tf.name.split(".")[0]
        meta = a.cn_meta / f"{pid}.csv"
        if f"tl-codenet-{pid}" not in clusters or not meta.exists():
            continue
        acc = [r["submission_id"] for r in _csv.DictReader(meta.open(encoding="utf-8"))
               if r["language"] == "C++" and r["status"] == "Accepted"]
        rng.shuffle(acc)
        n = 0
        for sid in acc[:scan]:
            f = a.cn_root / "data" / pid / "C++" / f"{sid}.cpp"
            if not f.exists():
                continue
            code = f.read_text(errors="replace")
            if len(code) > 4000 or B.norm(code) in seen or not m_missing_base_broad(code):
                continue
            fine[(pid, sid)] = code
            n += 1
            if n >= per_problem_fine:
                break
        if n:
            ftests[pid] = [{"stdin": t["input"], "expected_output": t["output"]}
                           for t in json.load(_gzip.open(tf, "rt", encoding="utf-8"))][:16]
    with ProcessPoolExecutor(a.workers) as ex:
        ok_fine = {k for k, r in ex.map(_job, [(k, c, ftests[k[0]]) for k, c in fine.items()])
                   if r.get("compiled") and r.get("passed") == r.get("total")}
    cands = []
    for (pid, sid) in sorted(ok_fine):
        muts = m_missing_base_broad(fine[(pid, sid)])
        rng.shuffle(muts)
        for code in muts[:2]:
            h = B.norm(code)
            if h not in seen:
                seen.add(h)
                cands.append(((pid, sid, len(cands)), code, fine[(pid, sid)]))
    with ProcessPoolExecutor(a.workers) as ex:
        res = dict(ex.map(_job, [(c[0], c[1], ftests[c[0][0]]) for c in cands]))
    rows, used = [], set()
    rng.shuffle(cands)
    for k, code, base in cands:
        pid, sid, _ = k
        r = res[k]
        if not (r.get("compiled") and r.get("passed") != r.get("total") and B.failure_fits(label, r.get("statuses") or [])):
            continue
        if want <= 0 or (pid, sid) in used or per_prob[(pid, label)] >= a.per_problem:
            continue
        want -= 1
        used.add((pid, sid))
        per_class[label] += 1
        per_prob[(pid, label)] += 1
        rows.append(row(f"tl-codenet-{pid}", f"cn{pid}", per_class[label], label,
                        "lp_class_operator_missing_base_case", code, base, r))
    print(f"recursive fine programs {len(fine)} over {len(ftests)} problems, passing {len(ok_fine)}, "
          f"candidates {len(cands)}, kept {len(rows)}", flush=True)
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--margin", type=float, default=1.1, help="make this times the rows still needed")
    ap.add_argument("--per-problem", type=int, default=12)
    ap.add_argument("--cn-root", type=Path, default=Path.home() / "codenet" / "Project_CodeNet")
    ap.add_argument("--cn-meta", type=Path, default=Path("/mnt/g/TraceLearn/Datasets_RAW/codenet_full/extract/Project_CodeNet/metadata"))
    ap.add_argument("--cn-programs", type=int, default=40, help="accepted programs sampled per CodeNet problem")
    ap.add_argument("--cn-problems", type=int, default=60,
                    help="CodeNet problems used as the fine-program pool (fewest tests first: a looping mutant runs each to timeout)")
    ap.add_argument("--classes", default="", help="comma list of classes to fill (default: every class still short)")
    ap.add_argument("--rec-scan", type=int, default=600, help="accepted programs scanned per problem for recursion")
    ap.add_argument("--rec-fine", type=int, default=4, help="recursive fine programs kept per problem")
    ap.add_argument("--filter-only", action="store_true",
                    help="only recheck the rows already in tier0f with the runtime applicability check and rewrite")
    ap.add_argument("--recursive-only", action="store_true",
                    help="keep the rows already in tier0f and add only the recursive MISSING_BASE_CASE stage")
    a = ap.parse_args(argv)

    import class_balance_report as CBR
    from learned_mutants import OUT as LM, apply_templates, norm_key
    from student_specs_c import SPECS_CD

    rep = CBR.report()
    need = {r["class"]: math.ceil(r["needed_for_target"] * a.margin) for r in rep["classes"] if r["needed_for_target"] > 0}
    if a.classes:
        want = {c if c.startswith("CPP_") else f"CPP_{c}" for c in a.classes.split(",")}
        need = {k: v for k, v in need.items() if k in want}
    print("still needed per class:", {k[4:]: v for k, v in need.items()}, flush=True)
    templates = json.loads((LM / "templates.json").read_text(encoding="utf-8"))
    tests = B.load_bank()
    seen = B.known_code()
    if a.filter_only:
        rows = [json.loads(line) for line in OUT.open(encoding="utf-8") if line.strip()]
        return write_outputs(a, rows, need, "filter-only run: earlier rows rechecked")
    if a.recursive_only:
        rows = [json.loads(line) for line in OUT.open(encoding="utf-8") if line.strip()]
        per_class = Counter(r["label"] for r in rows)
        per_prob = Counter((r["problem_id"].split("-")[-1], r["label"]) for r in rows)
        seen |= {B.norm(r["static"]["source_code"]) for r in rows}
        seen |= {B.norm(r["meta"]["fine_code"]) for r in rows if r["meta"].get("fine_code")}   # one pair per fine program
        mbc = "CPP_MISSING_BASE_CASE"
        rows += recursive_pairs(a, need.get(mbc, 0) - per_class[mbc], seen, random.Random(SEED + per_class[mbc]),
                                per_class, per_prob, scan=a.rec_scan, per_problem_fine=a.rec_fine)
        return write_outputs(a, rows, need, "recursive-only run: earlier rows kept")
    bases = {(pid, key): code for pid, spec in SPECS_CD.items() for key, code in spec.items()}
    with ProcessPoolExecutor(a.workers) as ex:
        good = {k for k, r in ex.map(_job, [(k, c, tests[k[0]]) for k, c in bases.items()])
                if r.get("compiled") and r.get("passed") == r.get("total")}
    print(f"bank C/D solutions {len(bases)}, passing every test {len(good)}", flush=True)

    rng = random.Random(SEED)
    cands = []
    for pid, key in sorted(good):
        base = bases[(pid, key)]
        learned = [(c, m) for c, m, _ in apply_templates(base, templates)]
        for label in need:
            muts = [(m, "learned_template") for c, m in learned if c == label]
            if not muts and label in B.OPERATORS and B.label_possible(label, base):
                try:
                    muts = [(m[0], "bank_operator") for m in B.OPERATORS[label](base)]
                except Exception:  # noqa: BLE001
                    muts = []
            rng.shuffle(muts)
            for code, how in muts[:3]:
                h = B.norm(code)
                if h in seen or code == base:
                    continue
                seen.add(h)
                cands.append(((pid, key, label, how, len(cands)), code, base))
    with ProcessPoolExecutor(a.workers) as ex:
        results = dict(ex.map(_job, [(c[0], c[1], tests[c[0][0]]) for c in cands]))

    rows, per_class, per_base, per_prob = [], Counter(), Counter(), Counter()
    order = list(cands)
    rng.shuffle(order)
    order.sort(key=lambda c: c[0][3] != "learned_template")      # learned templates first
    for (pid, key, label, how, _), code, base in order:
        r = results[(pid, key, label, how, _)]
        if not (r.get("compiled") and r.get("passed") != r.get("total") and B.failure_fits(label, r.get("statuses") or [])):
            continue
        if per_class[label] >= need[label] or per_base[(pid, key, label)] or per_prob[(pid, label)] >= a.per_problem:
            continue
        per_class[label] += 1
        per_base[(pid, key, label)] += 1
        per_prob[(pid, label)] += 1
        rows.append(row(f"bank-{pid}", f"{pid.lower()}{key.lower()}", per_class[label], label,
                        f"lp_{how}_{label[4:].lower()}", code, base, r))
    # training-problem learned mutants (already execution-verified)
    for line in (LM / "accepted.jsonl").open(encoding="utf-8"):
        m = json.loads(line)
        label, pid = m["verified_class"], m["problem_id"]
        if label not in need or per_class[label] >= need[label] or per_prob[(pid, label)] >= a.per_problem:
            continue
        h = B.norm(m["code"])
        if h in seen:
            continue
        seen.add(h)
        res = m.get("tests") or {}
        per_class[label] += 1
        per_prob[(pid, label)] += 1
        rows.append(row(pid, "tr" + hashlib.md5(pid.encode()).hexdigest()[:6], per_class[label], label,
                        f"lp_learned_template_{label[4:].lower()}", m["code"], m.get("original") or "",
                        {"passed": res.get("passed"), "total": res.get("total")}))
    # CodeNet problems already in the dataset (train clusters) with derived tests: their accepted
    # submissions are fresh fine programs for the classes the bank and training pools cannot fill.
    short = [lab for lab in need if per_class[lab] < need[lab]]
    if short and a.cn_root.is_dir():
        import csv as _csv
        import gzip as _gzip
        clusters = {r["problem_id"] for r in _csv.DictReader((DS / "splits" / "codenet_clusters.csv").open(encoding="utf-8"))
                    if r["split"] == "train"}
        tdir = DS / "cache" / "codenet_verified" / "tests"
        fine, ftests = {}, {}
        pool = [tf for tf in sorted(tdir.glob("p*.json.gz")) if f"tl-codenet-{tf.name.split('.')[0]}" in clusters]
        pool = sorted(pool, key=lambda tf: (len(json.load(_gzip.open(tf, "rt", encoding="utf-8"))), tf.name))[: a.cn_problems]
        for tf in pool:
            pid = tf.name.split(".")[0]
            meta = a.cn_meta / f"{pid}.csv"
            if not meta.exists():
                continue
            acc = [r["submission_id"] for r in _csv.DictReader(meta.open(encoding="utf-8"))
                   if r["language"] == "C++" and r["status"] == "Accepted"]
            rng.shuffle(acc)
            ftests[pid] = [{"stdin": t["input"], "expected_output": t["output"]}
                           for t in json.load(_gzip.open(tf, "rt", encoding="utf-8"))]
            n = 0
            for sid in acc:
                f = a.cn_root / "data" / pid / "C++" / f"{sid}.cpp"
                if not f.exists():
                    continue
                code = f.read_text(errors="replace")
                if len(code) > 4000 or B.norm(code) in seen:
                    continue
                fine[(pid, sid)] = code
                n += 1
                if n >= a.cn_programs:
                    break
        with ProcessPoolExecutor(a.workers) as ex:
            ok_fine = {k for k, r in ex.map(_job, [(k, c, ftests[k[0]]) for k, c in fine.items()])
                       if r.get("compiled") and r.get("passed") == r.get("total")}
        cn_cands = []
        for (pid, sid) in sorted(ok_fine):
            base = fine[(pid, sid)]
            learned = [(c, m) for c, m, _ in apply_templates(base, templates)]
            for label in short:
                muts = [(m, "learned_template") for c, m in learned if c == label]
                if not muts and label in B.OPERATORS and B.label_possible(label, base):
                    try:
                        muts = [(m[0], "class_operator") for m in B.OPERATORS[label](base)]
                    except Exception:  # noqa: BLE001
                        muts = []
                rng.shuffle(muts)
                for code, how in muts[:2]:
                    h = B.norm(code)
                    if h in seen or code == base:
                        continue
                    seen.add(h)
                    cn_cands.append(((pid, sid, label, how, len(cn_cands)), code, base))
        with ProcessPoolExecutor(a.workers) as ex:
            cn_res = dict(ex.map(_job, [(c[0], c[1], ftests[c[0][0]]) for c in cn_cands]))
        rng.shuffle(cn_cands)
        cn_cands.sort(key=lambda c: c[0][3] != "learned_template")
        for k, code, base in cn_cands:
            pid, sid, label, how, _ = k
            r = cn_res[k]
            if not (r.get("compiled") and r.get("passed") != r.get("total") and B.failure_fits(label, r.get("statuses") or [])):
                continue
            if per_class[label] >= need[label] or per_base[(pid, sid, label)] or per_prob[(pid, label)] >= a.per_problem:
                continue
            per_class[label] += 1
            per_base[(pid, sid, label)] += 1
            per_prob[(pid, label)] += 1
            rows.append(row(f"tl-codenet-{pid}", f"cn{pid}", per_class[label], label,
                            f"lp_{how}_{label[4:].lower()}", code, base, r))
        print(f"codenet fine programs {len(fine)}, passing {len(ok_fine)}, candidates {len(cn_cands)}", flush=True)
    # MISSING_BASE_CASE needs a recursive function, which few programs in the pools above have.
    mbc = "CPP_MISSING_BASE_CASE"
    if mbc in need and per_class[mbc] < need[mbc] and a.cn_root.is_dir():
        rows += recursive_pairs(a, need[mbc] - per_class[mbc], seen, rng, per_class, per_prob,
                                scan=a.rec_scan, per_problem_fine=a.rec_fine)
    return write_outputs(a, rows, need, f"Bank C/D solutions passing every test: {len(good)}; candidates run: {len(cands)}.")


def write_outputs(a, rows: list[dict], need: dict, note: str) -> int:
    before = len(rows)
    rows = [r for r in rows if applicable(r["label"], r["static"]["source_code"])]
    if len(rows) < before:
        print(f"applicability: {before - len(rows)} rows dropped (the runtime rules their label out)", flush=True)
        note += f" {before - len(rows)} rows dropped by the runtime applicability check."
    # unique row ids
    seen_ids = Counter()
    for r in rows:
        seen_ids[r["row_id"]] += 1
        if seen_ids[r["row_id"]] > 1:
            r["row_id"] += f"-{seen_ids[r['row_id']]}"
    rows.sort(key=lambda r: r["row_id"])
    fine = load_fine()
    for r in rows:
        code = r["meta"].pop("fine_code", None)
        if code is not None:
            fine[r["row_id"]] = code
    FINE.parent.mkdir(parents=True, exist_ok=True)
    FINE.write_text("".join(json.dumps({"row_id": r["row_id"], "fine_code": fine[r["row_id"]]}) + "\n"
                            for r in rows if r["row_id"] in fine), encoding="utf-8", newline="\n")
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    PROOFS.mkdir(parents=True, exist_ok=True)
    for old in PROOFS.glob("lp-*.json"):
        old.unlink()
    for r in rows:
        proof = {"run_id": r["row_id"], "seed_submission_id": r["seed_ref"], "problem_id": r["problem_id"],
                 "operator": r["mutation_op"], "label": r["label"], "seed_sha256": r["repair"]["base_sha256"],
                 "mutant_sha256": r["static"]["source_code_sha256"], "tests_passed": r["runtime"]["tests_passed"],
                 "tests_total": r["runtime"]["tests_total"]}
        (PROOFS / f"lp-{r['row_id']}.json").write_text(json.dumps(proof, indent=1) + "\n", encoding="utf-8", newline="\n")
    by = Counter(r["label"] for r in rows)
    how = Counter((r["label"], r["mutation_op"].split("_")[1]) for r in rows)
    lines = ["# Learned buggy/fine pairs", "", "Generated by `scripts/make_learned_pairs.py`. Do not edit by hand.", "",
             f"- Still needed (with margin {a.margin}): " + ", ".join(f"{k[4:]} {v}" for k, v in need.items()),
             f"- {note}", "",
             "| Class | Rows | Bank problems | From learned templates |", "|---|---:|---:|---:|"]
    for k, v in sorted(by.items()):
        probs = len({r["problem_id"] for r in rows if r["label"] == k})
        lt = sum(n for (lab, h), n in how.items() if lab == k and h == "learned")
        lines.append(f"| {k[4:]} | {v} | {probs} | {lt} |")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"rows {len(rows)}: {dict(sorted(Counter(r['label'][4:] for r in rows).items()))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
