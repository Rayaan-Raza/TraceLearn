"""In-domain bugs made by replaying real student mistakes on our own training problems.

    wsl python3 scripts/learned_mutants.py templates
    wsl python3 scripts/learned_mutants.py generate --raw-root /mnt/g/TraceLearn/Datasets_RAW [--cap 12]
    wsl python3 scripts/learned_mutants.py verify [--workers 11]
    wsl python3 scripts/learned_mutants.py summary

Why (docs/CLASS_BALANCE_RESEARCH.md section 5.4): 1,432 real student-fixed bugs from other problems,
and generic operator mutants of our own problems, both left the classifier unchanged. This joins
the two: the edits are real student mistakes, and the programs are our training problems.

1. templates: from every accepted CodeNet fix pair (`cache/fix_pairs_codenet/accepted.jsonl`, the
   reviewed rules), the single contiguous token edit is read in reverse (accepted -> buggy), with
   K tokens of context on each side. Identifiers become ID and numbers other than 0, 1, 2 become NUM,
   so the template says where in code that kind of mistake was made, not which names were used.
   OUTPUT_FORMAT edits are left out (that class is already learnt).
2. generate: accepted programs of the training problems that have real rows (CodeNet, CodeStream,
   ProgPedia; never a dev-gold, test or confirmatory problem). Wherever a template's abstracted
   context matches, the edit is applied to the original text. At most `--cap` mutants per class
   per problem, one per program and class, distinct by normalised code.
3. verify: the accepted program must pass every derived test, and the mutant must compile and fail
   one, through `counterfactual_evidence.evidence_for` (the training rows' runner and repairs).

The label is the template's class. These rows are synthetic, made from real patterns; they are only
training material and are scored nowhere. Code stays in the git-ignored cache.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import json
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from mine_fix_pairs import TOK  # noqa: E402

DS = ROOT / "data" / "misconception_dataset"
OUT = DS / "cache" / "learned_mutants"
FIX = DS / "cache" / "fix_pairs_codenet" / "accepted.jsonl"
SEED = 20261130
K = 3
KEEP = {"if", "else", "for", "while", "do", "return", "int", "long", "short", "char", "double", "float", "bool",
        "unsigned", "signed", "void", "const", "auto", "cin", "cout", "endl", "printf", "scanf", "puts", "sizeof",
        "break", "continue", "true", "false", "main", "struct", "vector", "string", "ll", "int64_t", "size_t"}
COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)
SKIP_CLASSES = {"CPP_OUTPUT_FORMAT"}


def spans(code: str) -> list[tuple[str, int, int]]:
    """Tokens of `code` with their character spans; comments are blanked so offsets stay true."""
    blank = COMMENT.sub(lambda m: " " * len(m.group(0)), code)
    return [(m.group(0), m.start(), m.end()) for m in TOK.finditer(blank)]


def ab(t: str) -> str:
    if t.startswith('"'):
        return "STR"
    if t.startswith("'"):
        return "CHR"
    if re.fullmatch(r"\d+\.?\d*", t):
        return t if t in ("0", "1", "2") else "NUM"
    if re.fullmatch(r"[A-Za-z_]\w*", t):
        return t if t in KEEP else "ID"
    return t


def norm_key(code: str) -> str:
    return hashlib.md5(re.sub(r"\s+", "", COMMENT.sub("", code)).encode()).hexdigest()


def cmd_templates(a) -> int:
    recs = [json.loads(line) for line in FIX.open(encoding="utf-8") if line.strip()]
    lib: dict[tuple, Counter] = defaultdict(Counter)
    problems: dict[tuple, set] = defaultdict(set)
    skipped = Counter()
    for r in recs:
        if r["verified_class"] in SKIP_CLASSES:
            continue
        base = a.cn_root / "data" / r["problem"] / "C++"
        bug, fix = (base / f"{r['buggy']}.cpp").read_text(errors="replace"), (base / f"{r['fixed']}.cpp").read_text(errors="replace")
        tb, tf = [t for t, _, _ in spans(bug)], [t for t, _, _ in spans(fix)]
        ops = [o for o in difflib.SequenceMatcher(None, tf, tb, autojunk=False).get_opcodes() if o[0] != "equal"]
        if len(ops) != 1:
            skipped["not one edit"] += 1
            continue
        _, i1, i2, j1, j2 = ops[0]
        old, new = tf[i1:i2], tb[j1:j2]
        # The new tokens must be concrete, or copy the abstract token at the same place in `old`.
        repl = []
        for k, t in enumerate(new):
            if ab(t) == t or t.startswith(('"', "'")):
                repl.append(("lit", t))
            elif k < len(old) and ab(old[k]) == ab(t):
                repl.append(("copy", k))
            else:
                repl = None
                break
        if repl is None or i1 < K or i2 + K > len(tf):
            skipped["unmappable or at file edge"] += 1
            continue
        key = (tuple(ab(t) for t in tf[i1 - K:i1]), tuple(ab(t) for t in old), tuple(ab(t) for t in tf[i2:i2 + K]),
               json.dumps(repl))
        lib[key][r["verified_class"]] += 1
        problems[key].add(r["problem"])
    out = []
    for key, cls in lib.items():
        c, n = cls.most_common(1)[0]
        if n == sum(cls.values()):          # a context that always meant one class
            out.append({"left": key[0], "old": key[1], "right": key[2], "repl": json.loads(key[3]), "class": c,
                        "support": n, "problems": len(problems[key])})
    out.sort(key=lambda t: (-t["problems"], -t["support"]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "templates.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    print(len(out), "templates", dict(Counter(t["class"] for t in out)), "skipped", dict(skipped))
    print("templates seen on >= 2 problems:", sum(t["problems"] >= 2 for t in out))
    return 0


_INDEX: dict[int, tuple] = {}


def _index(templates: list[dict]) -> tuple[dict, list[int]]:
    """Templates keyed by their full abstracted window, and the window lengths in use."""
    key = id(templates)
    if key not in _INDEX:
        by: dict[tuple, list[int]] = defaultdict(list)
        for ti, t in enumerate(templates):
            by[tuple(t["left"]) + tuple(t["old"]) + tuple(t["right"])].append(ti)
        _INDEX[key] = (by, sorted({len(k) for k in by}))
    return _INDEX[key]


def apply_templates(code: str, templates: list[dict]) -> list[tuple[str, str, int]]:
    """[(class, mutant code, template index)] for every place a template matches `code`."""
    by, lengths = _index(templates)
    toks = spans(code)
    abs_ = [ab(t) for t, _, _ in toks]
    found = []
    for n in lengths:
        for p in range(0, len(toks) - n + 1):
            for ti in by.get(tuple(abs_[p:p + n]), ()):
                t = templates[ti]
                s = p + len(t["left"])
                e = s + len(t["old"])
                old_conc = [toks[q][0] for q in range(s, e)]
                new = [x[1] if x[0] == "lit" else old_conc[x[1]] for x in t["repl"]]
                if t["old"]:
                    a0, a1 = toks[s][1], toks[e - 1][2]
                    text = " ".join(new)
                else:
                    a0 = a1 = toks[s][1]
                    text = " ".join(new) + " "
                found.append((t["class"], code[:a0] + text + code[a1:], ti))
    return found


def accepted_programs(raw_root: Path, cn_meta: Path, problems: list[str], per_problem: int, rng: random.Random):
    """problem id -> list of accepted C/C++ programs (code strings)."""
    from codestream_common import load_submissions
    out: dict[str, list[str]] = defaultdict(list)
    cs = [p for p in problems if p.startswith("tl-codestream-")]
    if cs:
        for s in load_submissions(raw_root):
            pid = f"tl-codestream-{s.problem_id}" if not s.problem_id.startswith("tl-") else s.problem_id
            if pid in cs and s.verdict == "Accepted":
                out[pid].append(s.code)
    for pid in [p for p in problems if p.startswith("tl-progpedia-")]:
        num = pid.split("-")[-1]
        for root in (raw_root / "progpedia", raw_root / "progpedia (1)"):
            d = root / num / "ACCEPTED"
            if d.is_dir():
                subs = sorted(os.listdir(d))
                rng.shuffle(subs)
                for name in subs[: per_problem * 2]:   # read only what can be used (the drive is slow)
                    sub = d / name
                    fs = [f for f in sub.glob("*") if f.suffix in (".c", ".cpp", ".cc")] if sub.is_dir() else []
                    if fs:
                        out[pid].append(fs[0].read_text(errors="replace"))
                break
    for pid in [p for p in problems if p.startswith("tl-codenet-")]:
        num = pid.split("-")[-1]
        meta = cn_meta / f"{num}.csv"
        acc = {r["submission_id"] for r in csv.DictReader(meta.open(encoding="utf-8"))
               if r["language"] == "C++" and r["status"] == "Accepted"}
        d = raw_root / "Project_CodeNet" / "Project_CodeNet" / "data" / num / "C++"
        ids = sorted(acc)
        rng.shuffle(ids)
        for sid in ids[: per_problem * 2]:              # read only what can be used (the drive is slow)
            f = d / f"{sid}.cpp"
            if f.exists():
                out[pid].append(f.read_text(errors="replace"))
    for pid in out:
        progs = [c for c in out[pid] if len(c) <= 6000]
        rng.shuffle(progs)
        seen, keep = set(), []
        for c in progs:
            k = norm_key(c)
            if k not in seen:
                seen.add(k)
                keep.append(c)
            if len(keep) >= per_problem:
                break
        out[pid] = keep
    return out


def training_problems() -> list[str]:
    split = defaultdict(set)
    for r in csv.DictReader((DS / "splits" / "splits.csv").open(encoding="utf-8")):
        split[r["problem_id"]].add(r["split"])
    real = set()
    for line in (DS / "annotations" / "labels.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        if r["dataset_source"] != "SYNTHETIC":
            real.add(r["problem_id"])
    return sorted(p for p, s in split.items() if s == {"train"} and p in real)


def cmd_generate(a) -> int:
    templates = json.loads((OUT / "templates.json").read_text(encoding="utf-8"))
    rng = random.Random(SEED)
    probs = training_problems()
    progs = accepted_programs(a.raw_root, a.cn_meta, probs, a.programs, rng)
    out, stats = [], Counter()
    for pid in probs:
        by_cls: dict[str, list] = defaultdict(list)
        for pi, code in enumerate(progs.get(pid, [])):
            seen_cls = set()
            cands = apply_templates(code, templates)
            rng.shuffle(cands)
            for cls, mut, ti in cands:
                if cls in seen_cls:
                    continue
                seen_cls.add(cls)
                by_cls[cls].append({"problem": pid, "class": cls, "template": ti, "program": pi, "code": mut, "original": code})
        for cls, items in by_cls.items():
            rng.shuffle(items)
            seen, kept = set(), 0
            for it in items:
                k = norm_key(it["code"])
                if k in seen:
                    continue
                seen.add(k)
                out.append(it)
                kept += 1
                if kept >= a.cap:
                    break
            stats[cls] += kept
        stats["problems_with_programs"] += bool(progs.get(pid))
    with (OUT / "candidates.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for x in out:
            fh.write(json.dumps(x) + "\n")
    print(len(out), "candidates", dict(stats), "over", len(probs), "training problems")
    return 0


def _verify(job: dict) -> dict:
    import counterfactual_evidence as CF
    from sandbox_runner import RunConfig, run_submission
    orig = run_submission(job["original"], "cpp", job["tests"],
                          RunConfig(warnings_pass=False, sanitizer_pass=False, valgrind_pass=False, double_run=False))
    ores = ((orig.get("tests") or {}).get("results")) or []
    rec = CF.evidence_for({"row_id": job["row_id"], "code": job["code"], "lang": "cpp", "tests": job["tests"]})
    res = ((rec.get("tests") or {}).get("results")) or []
    rec.update({"problem_id": job["problem"], "verified_class": job["class"], "template": job["template"], "code": job["code"]})
    rec["original_passes"] = bool(ores) and all(x.get("status") == "pass" for x in ores)
    rec["mutant_fails"] = bool(rec.get("compiled")) and any(x.get("status") != "pass" for x in res)
    return rec


def cmd_verify(a) -> int:
    import counterfactual_evidence as CF
    import progpedia_oracle_tests as oracle
    from codestream_common import load_problems
    cands = [json.loads(line) for line in (OUT / "candidates.jsonl").open(encoding="utf-8")]
    cs = load_problems(a.raw_root)
    bank = {f"bank-{p['id']}" if not str(p["id"]).startswith("bank-") else p["id"]: p for p in CF._load_bank()}
    synth2 = CF._synth2_tests()
    tests = {}
    out = OUT / "evidence.jsonl"
    done = {json.loads(line)["row_id"] for line in out.open(encoding="utf-8") if line.strip()} if out.exists() else set()
    jobs = []
    for c in cands:
        rid = "lm-" + norm_key(c["code"])[:16]
        if rid in done:
            continue
        if c["problem"] not in tests:
            tests[c["problem"]] = CF._tests_for(c["problem"], cs, bank, synth2, oracle.load_tests)
        if not tests[c["problem"]]:
            continue
        jobs.append({**c, "row_id": rid, "tests": tests[c["problem"]]})
    print("to verify", len(jobs), "; problems without tests:", sorted(p for p, t in tests.items() if not t), flush=True)
    t0 = time.monotonic()
    with out.open("a", encoding="utf-8", newline="\n") as fh, ProcessPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(_verify, j) for j in jobs]
        for n, f in enumerate(as_completed(futs), 1):
            fh.write(json.dumps(f.result()) + "\n")
            fh.flush()
            if n % 100 == 0 or n == len(jobs):
                print(f"{n}/{len(jobs)} {time.monotonic() - t0:.0f}s", flush=True)
    return 0


def cmd_summary(a) -> int:
    recs = [json.loads(line) for line in (OUT / "evidence.jsonl").open(encoding="utf-8") if line.strip()]
    ok = [r for r in recs if r.get("original_passes") and r.get("mutant_fails")]
    print("records", len(recs), "kept (original passes, mutant fails)", len(ok))
    print("by class:", dict(Counter(r["verified_class"] for r in ok).most_common()))
    print("by problem source:", dict(Counter(r["problem_id"].split("-")[1] for r in ok)))
    print("repair rule names the same class:", sum(
        1 for r in ok if [c for c, v in ((r.get("cf") or {}).get("classes") or {}).items() if (v or {}).get("fix_all")] == [r["verified_class"]]))
    with (OUT / "accepted.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for r in ok:
            fh.write(json.dumps(r) + "\n")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["templates", "generate", "verify", "summary"])
    ap.add_argument("--cn-root", type=Path, default=Path(os.path.expanduser("~/codenet/Project_CodeNet")))
    ap.add_argument("--cn-meta", type=Path, default=Path("/mnt/g/TraceLearn/Datasets_RAW/codenet_full/extract/Project_CodeNet/metadata"))
    ap.add_argument("--raw-root", type=Path, default=Path("/mnt/g/TraceLearn/Datasets_RAW"))
    ap.add_argument("--cap", type=int, default=12)
    ap.add_argument("--programs", type=int, default=60, help="accepted programs sampled per problem")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args()
    return {"templates": cmd_templates, "generate": cmd_generate, "verify": cmd_verify, "summary": cmd_summary}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
