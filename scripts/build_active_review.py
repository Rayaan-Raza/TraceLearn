"""Active-learning review: new real programs most likely to be a weak class, for human raters.

    wsl python3 scripts/build_active_review.py pool  [--per-problem 40]
    wsl python3 scripts/build_active_review.py run   [--workers 11]
    wsl python3 scripts/build_active_review.py score
    wsl python3 scripts/build_active_review.py package [--per-class 25] [--controls 20]

Why (docs/CLASS_BALANCE_RESEARCH.md section 8): the weak classes are missed because there are few
real labelled examples of them on our own problems. Labelling at random finds few, since most
failing programs are OTHER_ERROR. Active learning asks the current model where they probably are.

1. pool: failing C/C++ submissions (wrong answer or runtime error) on the TRAINING problems that
   have real rows (CodeStream, ProgPedia, CodeNet; never dev-gold, test or confirmatory problems),
   whose normalised code is not already in the dataset. At most `--per-problem` per problem, fixed
   seed, distinct by normalised code.
2. run: run records through `counterfactual_evidence.evidence_for`, the dataset's own runner.
3. score: feature rows built the merge's way (`build_codenet_verified_rows.build`), then the best
   candidate model (`models_split_p08`, OUTPUT_FORMAT split, 0.8 bar floor) gives class
   probabilities and its runtime decision.
4. package: for each weak class (RANGE_CHECK, OFF_BY_ONE, UNINITIALIZED_VAR, LOOP_BOUNDARY), the
   programs the runtime would NOT name as that class, ranked by that class's probability (the
   model's misses are what labels can fix), plus random controls. A blind rater package, as in
   PR #43: rater/ (sheet, programs, statements, first failing test; neutral ids, no label, no
   model output) and coordinator/ (private key with the model's scores, seed).

Everything is written under the git-ignored cache: raw programs are not redistributable.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import os
import random
import re
import secrets
import shutil
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts", ROOT / "backend"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

DS = ROOT / "data" / "misconception_dataset"
OUT = DS / "cache" / "active_review"
SEED = 20261201
WEAK = ("CPP_RANGE_CHECK", "CPP_OFF_BY_ONE", "CPP_UNINITIALIZED_VAR", "CPP_LOOP_BOUNDARY")
COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)
CHOICES = ("OFF_BY_ONE | LOOP_BOUNDARY | ARRAY_BOUNDS | INT_OVERFLOW | UNINITIALIZED_VAR | RANGE_CHECK | "
           "ASSIGN_VS_COMPARE | STALE_EXIT | MISSING_BASE_CASE | WRONG_LOOP_DIR | OUTPUT_FORMAT | OTHER_ERROR | UNCERTAIN")


def norm_key(code: str) -> str:
    return hashlib.md5(re.sub(r"\s+", "", COMMENT.sub("", code or "")).encode()).hexdigest()


def cmd_pool(a) -> int:
    import merge_dataset as M
    from codestream_common import load_submissions
    from learned_mutants import training_problems
    rng = random.Random(SEED)
    probs = training_problems()
    rows = [json.loads(line) for line in (DS / "annotations" / "labels.jsonl").open(encoding="utf-8") if line.strip()]
    index = M.load_index(a.index_csv)
    index.update(M.load_index(DS / "annotations" / "codenet_index.csv"))
    ref = M.prefetch_csv_refs(rows, index, a.raw_root)
    known = set()
    for r in rows:
        if r["dataset_source"] == "SYNTHETIC":
            continue
        x = dict(r)
        x["source_code_path"] = index.get(r.get("source_record_id") or "") or r.get("source_code_path")
        code = M.resolve_code(x, a.raw_root, ref_index=ref)
        if code:
            known.add(norm_key(code))
    cands: dict[str, list[dict]] = defaultdict(list)
    for s in load_submissions(a.raw_root):
        pid = s.problem_id if s.problem_id.startswith("tl-") else f"tl-codestream-{s.problem_id}"
        if pid in probs and s.verdict in ("Wrong Answer", "Runtime Error") and s.code:
            cands[pid].append({"code": s.code, "ref": f"codestream:{s.submission_id}", "lang": s.language})
    for pid in [p for p in probs if p.startswith("tl-progpedia-")]:
        num = pid.split("-")[-1]
        for root in (a.raw_root / "progpedia", a.raw_root / "progpedia (1)"):
            if (root / num).is_dir():
                for verdict in ("WRONG_ANSWER", "RUNTIME_ERROR"):
                    d = root / num / verdict
                    if not d.is_dir():
                        continue
                    names = sorted(os.listdir(d))
                    rng.shuffle(names)
                    for name in names[: a.per_problem * 3]:
                        sub = d / name
                        fs = [f for f in sub.glob("*") if f.suffix in (".c", ".cpp", ".cc")] if sub.is_dir() else []
                        if fs:
                            cands[pid].append({"code": fs[0].read_text(errors="replace"), "ref": f"progpedia:{num}/{verdict}/{name}/{fs[0].name}",
                                               "lang": "c" if fs[0].suffix == ".c" else "cpp"})
                break
    for pid in [p for p in probs if p.startswith("tl-codenet-")]:
        num = pid.split("-")[-1]
        meta = a.cn_meta / f"{num}.csv"
        bad = [r["submission_id"] for r in csv.DictReader(meta.open(encoding="utf-8"))
               if r["language"] == "C++" and r["status"] in ("Wrong Answer", "Runtime Error")]
        rng.shuffle(bad)
        d = a.raw_root / "Project_CodeNet" / "Project_CodeNet" / "data" / num / "C++"
        for sid in bad[: a.per_problem * 3]:
            f = d / f"{sid}.cpp"
            if f.exists():
                cands[pid].append({"code": f.read_text(errors="replace"), "ref": f"codenet:{num}/C++/{sid}.cpp", "lang": "cpp"})
    OUT.mkdir(parents=True, exist_ok=True)
    out, stats = [], Counter()
    for pid in probs:
        items = cands.get(pid, [])
        rng.shuffle(items)
        seen, kept = set(), 0
        for it in items:
            k = norm_key(it["code"])
            if k in known or k in seen or len(it["code"]) > 6000:
                stats["already_in_dataset" if k in known else "duplicate_or_long"] += 1
                continue
            seen.add(k)
            out.append({**it, "problem_id": pid, "row_id": "ar-" + k[:16]})
            kept += 1
            if kept >= a.per_problem:
                break
        stats[pid.split("-")[1]] += kept
    with (OUT / "pool.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for x in out:
            fh.write(json.dumps(x) + "\n")
    print(len(out), "programs in the pool", dict(stats), "over", len(probs), "training problems")
    return 0


def _run(job: dict) -> dict:
    import counterfactual_evidence as CF
    rec = CF.evidence_for({"row_id": job["row_id"], "code": job["code"], "lang": job["lang"], "tests": job["tests"]})
    rec["problem_id"] = job["problem_id"]
    return rec


def cmd_run(a) -> int:
    import counterfactual_evidence as CF
    import progpedia_oracle_tests as oracle
    from codestream_common import load_problems
    pool = [json.loads(line) for line in (OUT / "pool.jsonl").open(encoding="utf-8")]
    out = OUT / "evidence.jsonl"
    done = {json.loads(line)["row_id"] for line in out.open(encoding="utf-8") if line.strip()} if out.exists() else set()
    cs = load_problems(a.raw_root)
    bank = {f"bank-{p['id']}" if not str(p["id"]).startswith("bank-") else p["id"]: p for p in CF._load_bank()}
    synth2 = CF._synth2_tests()
    tests, jobs = {}, []
    for p in pool:
        if p["row_id"] in done:
            continue
        if p["problem_id"] not in tests:
            tests[p["problem_id"]] = CF._tests_for(p["problem_id"], cs, bank, synth2, oracle.load_tests)
        if tests[p["problem_id"]]:
            jobs.append({**p, "tests": tests[p["problem_id"]]})
    print("to run", len(jobs), flush=True)
    t0 = time.monotonic()
    with out.open("a", encoding="utf-8", newline="\n") as fh, ProcessPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(_run, j) for j in jobs]
        for n, f in enumerate(as_completed(futs), 1):
            fh.write(json.dumps(f.result()) + "\n")
            fh.flush()
            if n % 100 == 0 or n == len(jobs):
                print(f"{n}/{len(jobs)} {time.monotonic() - t0:.0f}s", flush=True)
    return 0


def cmd_score(a) -> int:
    from build_codenet_verified_rows import build
    from scripts.merge_dataset import flatten_features
    from app.diagnosis.xgb_classifier import ModelClassifier, runtime_decision
    pool = {p["row_id"]: p for p in map(json.loads, (OUT / "pool.jsonl").open(encoding="utf-8"))}
    recs = [json.loads(line) for line in (OUT / "evidence.jsonl").open(encoding="utf-8") if line.strip()]
    model = ModelClassifier.load("execution", DS / a.models)
    scored = []
    for rec in recs:
        res = ((rec.get("tests") or {}).get("results")) or []
        if not rec.get("compiled") or not any(x.get("status") != "pass" for x in res):
            continue
        p = pool[rec["row_id"]]
        src = p["problem_id"].split("-")[1]
        row = {"row_id": rec["row_id"], "dataset_source": "ACTIVE_POOL", "problem_id": p["problem_id"], "language": p["lang"],
               "label": None, "static": None, "warnings": None, "runtime": None, "tests": None, "cpg": None,
               "context": {"source": src, "problem": p["problem_id"].split("-", 2)[2]}, "evidence_vocab": "sandbox_runner"}
        flat = flatten_features([build(row, rec, p["code"])])[0]
        feats = {k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in flat.items() if k not in ("row_id", "label")}
        d = runtime_decision(model, feats, None)
        probs = dict(d.probabilities or {})
        scored.append({"row_id": rec["row_id"], "problem_id": p["problem_id"], "ref": p["ref"], "decision": d.top_label,
                       "abstained": d.abstained, "source_stage": d.decision_source, "probs": probs})
    with (OUT / "scored.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for s in scored:
            fh.write(json.dumps(s) + "\n")
    dec = Counter("ABSTAIN" if s["abstained"] else s["decision"] for s in scored)
    print(len(scored), "failing programs scored; runtime decisions:", dict(dec.most_common()))
    for c in WEAK:
        hi = sum(1 for s in scored if s["decision"] != c and s["probs"].get(c, 0) >= 0.2)
        print(f"  {c}: not named but P >= 0.2 on {hi}")
    return 0


def cmd_package(a) -> int:
    scored = [json.loads(line) for line in (OUT / "scored.jsonl").open(encoding="utf-8")]
    pool = {p["row_id"]: p for p in map(json.loads, (OUT / "pool.jsonl").open(encoding="utf-8"))}
    ev = {json.loads(line)["row_id"]: json.loads(line) for line in (OUT / "evidence.jsonl").open(encoding="utf-8") if line.strip()}
    pkg = OUT / "package"
    seed_file = pkg / "coordinator" / "seed.txt"
    seed_file.parent.mkdir(parents=True, exist_ok=True)
    if not seed_file.is_file():
        seed_file.write_text(str(secrets.randbits(64)), encoding="utf-8")
    seed = int(seed_file.read_text(encoding="utf-8"))
    chosen, used = [], set()
    for c in WEAK:
        # Programs the model names as c: confirming them adds real rows fastest (precision ~0.8).
        named = sorted((s for s in scored if not s["abstained"] and s["decision"] == c and s["row_id"] not in used),
                       key=lambda s: -s["probs"].get(c, 0))[: a.named]
        for s in named:
            chosen.append({**s, "group": f"named:{c[4:]}", "target_p": round(s["probs"].get(c, 0), 4)})
            used.add(s["row_id"])
        # Its most likely misses: what new labels can teach it.
        missed = sorted((s for s in scored if (s["abstained"] or s["decision"] != c) and s["row_id"] not in used),
                        key=lambda s: -s["probs"].get(c, 0))[: a.per_class - len(named)]
        for s in missed:
            chosen.append({**s, "group": f"missed:{c[4:]}", "target_p": round(s["probs"].get(c, 0), 4)})
            used.add(s["row_id"])
    rest = [s for s in scored if s["row_id"] not in used]
    rng = random.Random(seed)
    for s in rng.sample(rest, min(a.controls, len(rest))):
        chosen.append({**s, "group": "control", "target_p": None})
    rng.shuffle(chosen)
    for i, s in enumerate(chosen, 1):
        s["item_id"] = f"AL-{i:03d}"
    import counterfactual_evidence as CF
    import progpedia_oracle_tests as oracle
    from codestream_common import load_problems
    cs = load_problems(a.raw_root)
    bank = {f"bank-{p['id']}" if not str(p["id"]).startswith("bank-") else p["id"]: p for p in CF._load_bank()}
    synth2 = CF._synth2_tests()
    rater, coord = pkg / "rater", pkg / "coordinator"
    if rater.exists():
        shutil.rmtree(rater)
    for f in ("programs", "statements", "tests"):
        (rater / f).mkdir(parents=True)
    pids = sorted({s["problem_id"] for s in chosen})
    random.Random(seed + 1).shuffle(pids)
    neutral = {pid: f"P{i:02d}" for i, pid in enumerate(pids, 1)}
    from build_other_split_pool import codenet_statement
    for pid, name in neutral.items():
        text = ""
        if pid.startswith("tl-codestream-"):
            prob = cs.get(pid) or cs.get(pid.replace("tl-codestream-", ""))
            text = prob.statement if prob else ""
        elif pid.startswith("tl-codenet-"):
            text = codenet_statement(a.cn_stmt_root, pid.split("-")[-1])
        else:
            for d in oracle.problem_dirs(a.raw_root, pid):
                if (d / "statement.md").exists():
                    text = (d / "statement.md").read_text(encoding="utf-8", errors="replace")
                    break
        (rater / "statements" / f"{name}.txt").write_text(text or "(statement not available)", encoding="utf-8")
    tests_of = {}
    cut = lambda t: (t or "").replace("\r\n", "\n")[:400]
    fields = ["item_id", "problem", "statement", "program", "first_failing_test", "first_failing_input", "expected_output",
              "actual_output_head", "rater_label", "cause_line", "rater", "note"]
    with (rater / "blind_sheet.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for s in chosen:
            p = pool[s["row_id"]]
            ext = "c" if p["lang"] == "c" else "cpp"
            (rater / "programs" / f"{s['item_id']}.{ext}").write_text(p["code"], encoding="utf-8", newline="")
            res = ((ev[s["row_id"]].get("tests") or {}).get("results")) or []
            f0 = next((x for x in res if x.get("status") != "pass"), {})
            if p["problem_id"] not in tests_of:
                tests_of[p["problem_id"]] = CF._tests_for(p["problem_id"], cs, bank, synth2, oracle.load_tests)
            tests = tests_of[p["problem_id"]] or []
            idx = f0.get("idx")
            t = tests[idx] if idx is not None and idx < len(tests) else None
            if t:
                (rater / "tests" / f"{s['item_id']}.in").write_text(t["input"], encoding="utf-8", newline="")
                (rater / "tests" / f"{s['item_id']}.expected").write_text(str(t["output"]), encoding="utf-8", newline="")
            passed = sum(x.get("status") == "pass" for x in res)
            w.writerow({"item_id": s["item_id"], "problem": neutral[p["problem_id"]], "statement": f"statements/{neutral[p['problem_id']]}.txt",
                        "program": f"programs/{s['item_id']}.{ext}",
                        "first_failing_test": f"#{idx} ({passed}/{len(res)} tests pass)" if idx is not None else "",
                        "first_failing_input": cut(t["input"]) if t else "", "expected_output": cut(str(t["output"])) if t else "",
                        "actual_output_head": cut(f0.get("stdout_head")), "rater_label": "", "cause_line": "", "rater": "", "note": ""})
    with (coord / "key.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["item_id", "row_id", "ref", "problem_id", "problem", "group", "target_p",
                                           "model_decision", "decision_stage"], lineterminator="\n")
        w.writeheader()
        for s in sorted(chosen, key=lambda s: s["item_id"]):
            w.writerow({"item_id": s["item_id"], "row_id": s["row_id"], "ref": s["ref"], "problem_id": s["problem_id"],
                        "problem": neutral[s["problem_id"]], "group": s["group"], "target_p": s["target_p"],
                        "model_decision": "ABSTAIN" if s["abstained"] else s["decision"], "decision_stage": s["source_stage"]})
    groups = Counter(s["group"] for s in chosen)
    (rater / "README.md").write_text(f"""# Label review (round 2): instructions for raters

{len(chosen)} real student programs that failed at least one test. Fill a copy of `blind_sheet.csv`
alone and save it as `rater_<name>.csv`. For each row read `statement`, open `program`, and look at
the first failing test (`tests/<item_id>.in` and `.expected` hold it in full; the sheet cuts long text).

- `rater_label`: one of {CHOICES}. ANNOTATION_GUIDELINE.md section 2: the misconception that
  **causes** the first failing test. OUTPUT_FORMAT: the first failing test fails only because of
  how the answer is printed (review/OUTPUT_FORMAT_PROTOCOL.md).
- `cause_line`: the line you would change. `note`: required for OTHER_ERROR and UNCERTAIN.
- Work alone. Do not open any other file of this package, the labels file, the research documents,
  or any model output before you submit.
""", encoding="utf-8", newline="\n")
    (coord / "COORDINATOR.md").write_text(f"""# Coordinator notes (not for raters)

Groups: {dict(groups)}. `named:<class>` items are programs the best candidate model
(`models_split_p08`) names as that class (confirming them adds real rows fastest); `missed:<class>`
items are programs it would not name, ranked by that class's probability; controls are random pool
items. The
model's decision and score are in key.csv: do not show them to raters.

After both raters submit: agreement per group, and the yield (share of target items the raters label
as the target class) against the control rate. Rows both raters agree on are ingested as new
real training rows through `annotations/` with basis `human` and signed_off_by; disagreements go to
adjudication. Program text stays in this git-ignored folder.
""", encoding="utf-8", newline="\n")
    print(len(chosen), "items", dict(groups), "problems", len(neutral), "->", pkg)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["pool", "run", "score", "package"])
    ap.add_argument("--raw-root", type=Path, default=Path("/mnt/g/TraceLearn/Datasets_RAW"))
    ap.add_argument("--cn-meta", type=Path, default=Path("/mnt/g/TraceLearn/Datasets_RAW/codenet_full/extract/Project_CodeNet/metadata"))
    ap.add_argument("--cn-stmt-root", type=Path, default=Path("/mnt/g/TraceLearn/Datasets_RAW/codenet_full/extract/Project_CodeNet"))
    ap.add_argument("--index-csv", type=Path,
                    default=Path("/mnt/c/Users/rayaan/Desktop/Trace_Learn/TraceLearn/data/Data_from_Datasets/intermediate/normalized/submissions/submissions.csv"))
    ap.add_argument("--models", default="models_split_p08")
    ap.add_argument("--per-problem", type=int, default=40)
    ap.add_argument("--per-class", type=int, default=25)
    ap.add_argument("--named", type=int, default=15, help="per class, programs the model names as that class")
    ap.add_argument("--controls", type=int, default=20)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args()
    return {"pool": cmd_pool, "run": cmd_run, "score": cmd_score, "package": cmd_package}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
