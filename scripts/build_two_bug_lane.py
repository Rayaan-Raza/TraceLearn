"""Two-bug training lane (tier0g): programs with two interacting bugs, on training bases only.

    wsl python3 scripts/build_two_bug_lane.py build --workers 3
    wsl python3 scripts/build_two_bug_lane.py review-build       # blind sheets + key
    python scripts/build_two_bug_lane.py review-score            # reads review/agent_labels_tb/{A,B}

Bank benchmark v2 (`eval_bank_benchmark.py build --v2`, docs/BANK_BENCHMARK_V2.md) showed the model
never saw a program with two bugs: two-bug accuracy 0.56, and OFF_BY_ONE / WRONG_LOOP_DIR lost when a
second bug hid the output their evidence needs. This lane makes such programs the same way v2 does,
so training sees what the benchmark measures:

1. single edits on a base that passes every bank test: the bank class operators
   (`build_bank_synthetic.OPERATORS`) and the learned fix-pair templates (`learned_mutants`, not
   their OFF_BY_ONE ones, which the bank v2 review dropped);
   each must fail the bank tests in a way that fits its class (`failure_fits`);
2. two verified edits of different classes on one base, both applied (`bank_benchmark_v2.combine`);
3. the label is the class whose single repair fixes the first failing test of the two-bug program
   (`bank_benchmark_v2.two_bug_label`); OTHER_ERROR when the failure needs both bugs.

The bases are the bank's style C and D solutions (`student_specs_c.SPECS_CD`), which only the
training lanes use. Never styles A or B or the reference solution: those are the benchmark.

Writes annotations/tier0g_bank_two_bug.jsonl (row ids `stu-tb-cpNN-{c|d}NN`), one proof per row in
annotations/mutant_proofs/tb-*.json, and reports/two_bug_lane_report.md. A program already in the
dataset (`known_code`) is never written again.

Blind check before any training use, as for bank v2 (review/BANK_V2_REVIEW_PROTOCOL.md, the
two-bug rule): `review-build` samples 20 rows per label plus real CodeNet fix pairs as decoys;
two agent reviewers label every item alone; `review-score` keeps a label at precision >= 0.8 on
the items both agree on, and writes the labels to drop to review/agent_labels_tb/lane_precision.json.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

DS = ROOT / "data" / "misconception_dataset"
OUT = DS / "annotations" / "tier0g_bank_two_bug.jsonl"
PROOFS = DS / "annotations" / "mutant_proofs"
REPORT = DS / "reports" / "two_bug_lane_report.md"
SEED = 20261205
REVIEW = DS / "cache" / "two_bug_lane" / "review"
LABELS = DS / "review" / "agent_labels_tb"
REVIEW_PER_CLASS, REVIEW_DECOYS, REVIEW_SHARD = 20, 12, 25
KEEP_PRECISION = 0.8
TEMPLATES_PER_CLASS = 6
TEMPLATE_CLASSES_DROPPED = ("CPP_OFF_BY_ONE",)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--workers", type=int, default=3)
    b.add_argument("--pairs-per-base", type=int, default=12, help="two-bug programs tried per base")
    b.add_argument("--per-class", type=int, default=60, help="rows kept per label")
    b.add_argument("--per-base", type=int, default=2, help="rows kept per label and base")
    b.add_argument("--out", type=Path, default=OUT)
    rb = sub.add_parser("review-build")
    rb.add_argument("--cn-root", type=Path, default=Path.home() / "codenet" / "Project_CodeNet")
    sub.add_parser("review-score")
    a = ap.parse_args(argv)
    if a.cmd == "review-build":
        return review_build(a.cn_root)
    if a.cmd == "review-score":
        return review_score()
    return build(a)


def build(a: argparse.Namespace) -> int:

    import bank_benchmark_v2 as V
    import build_bank_synthetic as G
    import eval_bank_benchmark as E
    import learned_mutants as L
    from build_student_synthetic import make_row
    from make_learned_pairs import applicable
    from student_specs_c import SPECS_CD

    tests = G.load_bank()
    bases = {(pid, key): code for pid, spec in SPECS_CD.items() for key, code in spec.items() if key in ("C", "D")}
    base_runs = E._run_all({k: (k[0], c) for k, c in bases.items()}, tests, a.workers)
    good = sorted(k for k, r in base_runs.items() if r.get("compiled") and r.get("passed") == r.get("total"))
    print(f"bases {len(bases)}, passing every bank test {len(good)}", flush=True)
    templates = json.loads(E.TEMPLATES.read_text(encoding="utf-8"))
    rng = random.Random(SEED)
    known = G.known_code() if a.out == OUT else set()

    singles: dict[tuple, dict] = {}
    for pid, style in good:
        base = bases[(pid, style)]

        def add(label, kind, code, before, after):
            if code == base or not G.label_possible(label, base):
                return
            key = (pid, style, label, G.norm(code))
            singles.setdefault(key, {"label": label, "kind": kind, "code": code, "before": before, "after": after})

        for label, op in G.OPERATORS.items():
            if label != V.OTHER:
                for code, before, after in E._safe(op, base)[:G.PER_OPERATOR]:
                    add(label, op.__name__, code, before, after)
        found = E._safe(lambda c: L.apply_templates(c, templates), base)
        rng.shuffle(found)
        per_cls = Counter()
        for cls, code, ti in found:
            # The learned OFF_BY_ONE templates read as LOOP_BOUNDARY to both blind reviewers of bank
            # v2 (4 of 10 agreed; docs/BANK_BENCHMARK_V2.md), so they are not used as components.
            if cls not in (V.OTHER, *TEMPLATE_CLASSES_DROPPED) and per_cls[cls] < TEMPLATES_PER_CLASS:
                per_cls[cls] += 1
                add(cls, f"t{ti}", code, "template", f"t{ti}")
    runs = E._run_all({k: (k[0], it["code"]) for k, it in singles.items()}, tests, a.workers)
    ok = {k: it for k, it in singles.items() if E._fails(k[2], runs[k])}
    print(f"single edits {len(singles)}, verified {len(ok)}", Counter(V.short(k[2]) for k in ok), flush=True)

    by_base = defaultdict(list)
    for k in ok:
        by_base[(k[0], k[1])].append(k)
    pairs = {}
    for (pid, style), keys in sorted(by_base.items()):
        base = bases[(pid, style)]
        keys.sort()
        cands = [(x, y) for i, x in enumerate(keys) for y in keys[i + 1:] if x[2] != y[2]]
        rng.shuffle(cands)
        made = 0
        for x, y in cands:
            if made >= a.pairs_per_base:
                break
            code = V.combine(base, V.edit_of(base, ok[x]["code"]), V.edit_of(base, ok[y]["code"]))
            if code is None or G.norm(code) in known or any(G.norm(code) == G.norm(c) for c in pairs.values()):
                continue
            pairs[(x, y)] = code
            made += 1
    pair_runs = _run_pairs(E, pairs, tests, a.workers)
    verified = []
    for (x, y), code in pairs.items():
        r = pair_runs[(x, y)]
        if not r.get("compiled"):
            continue
        label = V.two_bug_label(x[2], y[2], runs[x].get("statuses") or [], runs[y].get("statuses") or [],
                                r.get("statuses") or [])
        if not E._fails(label, r) or not applicable(label, code):
            continue
        verified.append(((x, y), code, label, r))
    print(f"two-bug programs run {len(pairs)}, verified {len(verified)}",
          Counter(V.short(v[2]) for v in verified), flush=True)

    rng.shuffle(verified)
    per_class, per_base, index, rows = Counter(), Counter(), Counter(), []
    for (x, y), code, label, r in sorted(verified, key=lambda v: (v[0][0][0], v[0][0][1], rng.random())):
        pid, style = x[0], x[1]
        if per_class[label] >= a.per_class or per_base[(label, pid, style)] >= a.per_base:
            continue
        per_class[label] += 1
        per_base[(label, pid, style)] += 1
        idx = index[(pid, style)]
        index[(pid, style)] += 1
        ex, ey = ok[x], ok[y]
        note = f"{V.short(x[2])}: {ex['before']} -> {ex['after']} || {V.short(y[2])}: {ey['before']} -> {ey['after']}"
        row = make_row(pid, style, idx, label, note[:300], code, bases[(pid, style)],
                       f"{ex['before']} || {ey['before']}", f"{ex['after']} || {ey['after']}", r)
        row["row_id"] = f"stu-tb-{pid.lower()}-{style.lower()}{idx:02d}"
        row["source_record_id"] = f"two_bug:{pid}:{style}:{idx}"
        row["mutation_op"] = f"two_bug_{V.short(x[2]).lower()}+{V.short(y[2]).lower()}"
        row["secondary_labels"] = sorted({x[2], y[2]} - {label})
        row["firing_functions"] = ["two_bug_combination"]
        row["pipeline_run_id"] = "build_two_bug_lane/1.0.0"
        row["repair"]["components"] = [x[2], y[2]]
        rows.append(row)
    rows.sort(key=lambda r: r["row_id"])
    a.out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    if a.out == OUT:
        PROOFS.mkdir(parents=True, exist_ok=True)
        for old in PROOFS.glob("tb-*.json"):
            old.unlink()
        for r in rows:
            proof = {"run_id": r["row_id"], "seed_submission_id": r["seed_ref"], "problem_id": r["problem_id"],
                     "operator": r["mutation_op"], "label": r["label"], "seed_sha256": r["repair"]["base_sha256"],
                     "mutant_sha256": r["static"]["source_code_sha256"],
                     "tests_passed": r["runtime"]["tests_passed"], "tests_total": r["runtime"]["tests_total"],
                     "inverse_edit": r["repair"]}
            (PROOFS / f"tb-{r['row_id']}.json").write_text(json.dumps(proof, indent=1) + "\n", encoding="utf-8",
                                                          newline="\n")
        _report(rows, len(good), len(ok), len(pairs), len(verified))
    print(f"kept {len(rows)}: {dict(sorted(Counter(V.short(r['label']) for r in rows).items()))}")
    return 0


def _run_pairs(E, pairs: dict, tests: dict, workers: int) -> dict:
    return E._run_all({k: (k[0][0], c) for k, c in pairs.items()}, tests, workers)


def _report(rows: list[dict], n_bases: int, n_single: int, n_pairs: int, n_verified: int) -> None:
    by_label = Counter(r["label"] for r in rows)
    by_comp = Counter(tuple(r["repair"]["components"]) for r in rows)
    lines = ["# Two-bug training lane (tier0g)", "",
             "Generated by `scripts/build_two_bug_lane.py`. Do not edit by hand.", "",
             f"- Bases (styles C/D, passing every bank test): {n_bases}.",
             f"- Verified single edits: {n_single}; two-bug programs run: {n_pairs}; verified: {n_verified}.",
             f"- Rows kept: {len(rows)} on {len({r['problem_id'] for r in rows})} problems.", "",
             "| Label | Rows | Problems |", "|---|---:|---:|"]
    for lab, n in sorted(by_label.items()):
        lines.append(f"| {lab} | {n} | {len({r['problem_id'] for r in rows if r['label'] == lab})} |")
    lines += ["", "Component pairs (most common):", ""]
    lines += [f"- {a} + {b}: {n}" for (a, b), n in by_comp.most_common(15)]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def review_build(cn_root: Path) -> int:
    """Blind sheets in the bank v2 format: the problem's tests in run order, the edit back to the
    base (both bugs), and the buggy program. The draft label and the components are never shown."""
    import difflib

    import eval_bank_benchmark as E

    rng = random.Random(SEED)
    rows = [json.loads(line) for line in OUT.open(encoding="utf-8") if line.strip()]
    by_label = defaultdict(list)
    for r in rows:
        by_label[r["label"]].append(r)
    from student_specs_c import SPECS_CD
    items = []
    for lab, group in sorted(by_label.items()):
        rng.shuffle(group)
        for r in group[:REVIEW_PER_CLASS]:
            pid, style = r["problem_id"][len("bank-"):], r["row_id"].split("-")[3][0].upper()
            items.append({"row": r["row_id"], "draft": lab, "kind": "generated", "problem": pid,
                          "bug": r["static"]["source_code"], "fix": SPECS_CD[pid][style]})
    dec = []
    for name in ("accepted.jsonl", "accepted_wide.jsonl"):
        f = DS / "cache" / "fix_pairs_codenet" / name
        if f.exists():
            dec += [json.loads(line) for line in f.open(encoding="utf-8") if line.strip()]
    rng.shuffle(dec)
    per_dec = Counter()
    for p in dec:
        if sum(per_dec.values()) >= REVIEW_DECOYS or per_dec[p["verified_class"]] >= max(1, REVIEW_DECOYS // 4):
            continue
        base = cn_root / "data" / p["problem"] / "C++"
        try:
            bug = (base / f"{p['buggy']}.cpp").read_text(errors="replace")
            fix = (base / f"{p['fixed']}.cpp").read_text(errors="replace")
        except OSError:
            continue
        per_dec[p["verified_class"]] += 1
        items.append({"row": p["row_id"], "draft": p["verified_class"], "kind": "decoy", "problem": None,
                      "bug": bug, "fix": fix})
    rng.shuffle(items)
    REVIEW.mkdir(parents=True, exist_ok=True)
    for old in REVIEW.glob("shard_*.txt"):
        old.unlink()
    bank = {p["id"]: p for p in E._bank()}
    blocks, key = [], {}
    for n, it in enumerate(items, 1):
        item = f"TB-{n:04d}"
        d = "".join(difflib.unified_diff(it["bug"].splitlines(True), it["fix"].splitlines(True), "buggy", "correct", n=2))
        if it["problem"]:
            p = bank[it["problem"]]
            tl = "".join(f"  {i}. stdin {t['stdin'].strip()[:70]!r} -> expected {t['expected_output'].strip()[:40]!r}\n"
                         for i, t in enumerate(p["test_cases"], 1))
            head = f"--- problem: {p['title']}. Tests, in the order they run:\n{tl}"
        else:
            head = "--- problem: (an online-judge task; its tests are not shown)\n"
        blocks.append(f"===== {item}\n{head}--- the edit that makes it correct (unified diff, buggy -> correct):\n"
                      f"{d[:2500]}\n--- buggy program:\n{it['bug'][:2600]}\n")
        key[item] = {k: it[k] for k in ("row", "draft", "kind")}
    for i in range(0, len(blocks), REVIEW_SHARD):
        (REVIEW / f"shard_{i // REVIEW_SHARD + 1:02d}.txt").write_text("\n".join(blocks[i:i + REVIEW_SHARD]),
                                                                        encoding="utf-8", newline="\n")
    (REVIEW / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8", newline="\n")
    print(f"{len(items)} items in {-(-len(items) // REVIEW_SHARD)} shards:",
          dict(Counter((v["kind"], v["draft"]) for v in key.values())))
    return 0


def review_score() -> int:
    """Per label, the share of agreed labels (A = B) that equal the draft; a label below 0.8 is dropped."""
    key = json.loads((REVIEW / "key.json").read_text(encoding="utf-8"))
    lab = {}
    for who in ("A", "B"):
        lab[who] = {}
        for f in sorted((LABELS / who).glob("*.json")):
            lab[who].update(json.loads(f.read_text(encoding="utf-8")))
    per = defaultdict(Counter)
    agree = 0
    for item, k in key.items():
        x, y = (lab["A"].get(item) or [None])[0], (lab["B"].get(item) or [None])[0]
        g = f"{k['kind']}:{k['draft']}"
        if x is None or y is None:
            per[g]["missing"] += 1
        elif x != y:
            per[g]["A!=B"] += 1
        elif x == k["draft"]:
            per[g]["right"] += 1
        else:
            per[g][f"wrong:{x}"] += 1
        agree += x is not None and x == y
    report, dropped = {}, []
    for g, c in sorted(per.items()):
        decided = sum(v for kk, v in c.items() if kk == "right" or kk.startswith("wrong"))
        p = round(c["right"] / decided, 3) if decided else None
        report[g] = {"precision_on_agreed": p, **dict(c)}
        if g.startswith("generated"):
            report[g]["keep"] = p is not None and p >= KEEP_PRECISION
            if not report[g]["keep"]:
                dropped.append(g.split(":", 1)[1])
    out = {"items": len(key), "A=B": agree, "per_class": report, "dropped": dropped}
    LABELS.mkdir(parents=True, exist_ok=True)
    (LABELS / "lane_precision.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
