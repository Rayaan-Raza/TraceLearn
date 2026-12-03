"""Derived tests for a CodeNet problem without a hand-written input generator.

    wsl python3 scripts/codenet_generic_tests.py rank    [--cn-root ~/codenet/Project_CodeNet]
    wsl python3 scripts/codenet_generic_tests.py extract --top 400 [--archive .../Project_CodeNet.tar.gz]
    wsl python3 scripts/codenet_generic_tests.py tests   [--only p1,p2] [--workers 11]

`scripts/mine_codenet_verified.py tests` needs a generator per problem (`codenet_generators.py`).
This builder needs none, so it scales to any problem with statement samples:

1. rank: AtCoder problems with score <= 300 and an English statement that have sample cases and
   are not refused (`mine_codenet_verified.refused_problems`), ordered by how many same-user C++
   (Wrong Answer / Runtime Error / Time Limit Exceeded) -> Accepted pairs their metadata holds.
   Written to cache/codenet_verified/generic_ranking.csv.
2. extract: the C++ submissions of the top `--top` ranked problems that are not yet on disk, from
   the full archive in one pass (`tar --wildcards`).
3. tests: the inputs are the statement's samples plus perturbed copies of them. Integers that count
   the entries of a following line or the number of following lines stay fixed or shrink (the line
   is cut to match); every other integer is redrawn within the range the samples show at the same
   place, or set to a small edge value (the range's ends, 0, 1, 2). Strings are kept. Expected
   outputs follow `mine_codenet_verified.build_tests`: up to 9 distinct accepted C++ submissions
   that reproduce every sample output here vote, and an input is kept only when at least 5 of them
   finish and all agree. A problem is kept when every sample survives and at least 12 tests remain.
   Tests go to cache/codenet_verified/tests/<pid>.json.gz (the format the miners read); problems
   that already have a test file are skipped.

No label, model or human judgement is read. Raw code stays in the git-ignored cache.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from mine_codenet_verified import (MIN_REFS, N_REFS, OUT, canon, distinct, refused_problems,  # noqa: E402
                                   samples, submissions)

SEED = 20261203
N_PERTURBED = 40
MIN_TESTS = 12
MAX_TESTS = 36
BATCH = 12  # problems whose references run in one process pool
INT = re.compile(r"-?\d{1,18}")
PAIR_STATUSES = ("Wrong Answer", "Runtime Error", "Time Limit Exceeded")
RANKING = OUT / "generic_ranking.csv"
REPORT = OUT / "tests_report_generic.json"
ARCHIVE = Path("/mnt/g/TraceLearn/Datasets_RAW/codenet_full/Project_CodeNet.tar.gz")


# ------------------------------------------------------------------ perturbation

def _lines(text: str) -> list[list[str]]:
    return [ln.split() for ln in text.strip("\n").split("\n")]


def structure(lines: list[list[str]]) -> dict[tuple[int, int], tuple[str, int]]:
    """Integers that size what follows: (line, col) -> ("row", target line) when the next line has
    exactly that many entries, or ("lines", first line) when that many lines follow with one shape.
    Integers equal to the length of a later string are kept as ("len", -1)."""
    out = {}
    strings = {len(t) for ln in lines for t in ln if not INT.fullmatch(t)}
    for li, ln in enumerate(lines):
        for ci, tok in enumerate(ln):
            if not INT.fullmatch(tok):
                continue
            c = int(tok)
            if c <= 0:
                continue
            if li + 1 < len(lines) and len(lines[li + 1]) == c and c > 1:
                out[(li, ci)] = ("row", li + 1)
            elif c >= 1 and li + c < len(lines) + 1 and li + 1 < len(lines) and \
                    len({len(x) for x in lines[li + 1: li + 1 + c]}) == 1 and len(lines[li + 1: li + 1 + c]) == c and \
                    (li + 1 + c == len(lines) or c > 1):
                out[(li, ci)] = ("lines", li + 1)
            elif c in strings:
                out[(li, ci)] = ("len", -1)
    return out


def _key(lines, li, ci, struct) -> tuple:
    """Where an integer sits, comparable across samples: entries of a counted row share one key."""
    for (sl, _), (kind, tgt) in struct.items():
        if kind == "row" and tgt == li:
            return ("row", li)
        if kind == "lines" and tgt <= li < tgt + int(lines[sl][_]):
            return ("lines", ci)
    return ("at", li, ci)


def ranges(samps: list[str]) -> dict[tuple, tuple[int, int]]:
    seen = defaultdict(list)
    for s in samps:
        lines = _lines(s)
        st = structure(lines)
        for li, ln in enumerate(lines):
            for ci, tok in enumerate(ln):
                if INT.fullmatch(tok) and (li, ci) not in st:
                    seen[_key(lines, li, ci, st)].append(int(tok))
    return {k: (min(v), max(v)) for k, v in seen.items()}


def alphabet(samps: list[str]) -> str:
    """Characters of the samples' non-integer tokens (the strings' alphabet)."""
    return "".join(sorted({c for s in samps for t in s.split() if not INT.fullmatch(t) for c in t} | {"0", "1"}))


def _mutate(tok: str, rng: random.Random, alpha: str, cut: bool) -> str:
    """Redraw some characters from the alphabet, keeping each one's kind (lower, upper, digit, other)."""
    kinds = {}
    for c in alpha + tok:
        kinds.setdefault(c.islower() * 1 + c.isupper() * 2 + c.isdigit() * 3, set()).add(c)
    out = [rng.choice(sorted(kinds[c.islower() * 1 + c.isupper() * 2 + c.isdigit() * 3])) if rng.random() < 0.35 else c
           for c in tok]
    if cut and len(out) > 1 and rng.random() < 0.5:
        out = out[:rng.randint(1, len(out) - 1)]
    return "".join(out)


def perturb(sample: str, rng: random.Random, rg: dict, mode: str, alpha: str = "01") -> str:
    lines = _lines(sample)
    st = structure(lines)
    # shrink one count and cut what it counts
    if mode == "shrink" and st:
        (li, ci), (kind, tgt) = rng.choice(sorted(st.items()))
        c = int(lines[li][ci])
        if kind in ("row", "lines") and c > 1:
            n = rng.randint(1, c - 1)
            lines[li][ci] = str(n)
            if kind == "row":
                lines[tgt] = lines[tgt][:n]
            else:
                del lines[tgt + n: tgt + c]
            st = structure(lines)
    # a string may be cut only when no integer gives its length
    cut = mode == "shrink" and not any(kind == "len" for kind, _ in st.values())
    for li, ln in enumerate(lines):
        for ci, tok in enumerate(ln):
            if (li, ci) in st:
                continue
            word = not INT.fullmatch(tok) or (mode == "chars" and len(tok) >= 2 and set(tok) <= set("01"))
            if word:
                if rng.random() < (0.9 if mode == "chars" else 0.5):
                    ln[ci] = _mutate(tok, rng, alpha, cut)
                continue
            if mode == "chars":
                continue
            v = int(tok)
            lo, hi = rg.get(_key(lines, li, ci, st), (v, v))
            lo, hi = min(lo, v), max(hi, v)
            edges = sorted({lo, hi, *(x for x in (0, 1, 2) if lo <= x <= max(hi, 2) and (x > 0 or lo <= 0))})
            if mode == "edge":
                ln[ci] = str(rng.choice(edges))
            elif mode == "high":
                ln[ci] = str(hi if rng.random() < 0.7 else rng.randint(lo, hi))
            elif rng.random() < 0.6:
                ln[ci] = str(rng.randint(lo, hi) if rng.random() < 0.8 else rng.choice(edges))
    return "\n".join(" ".join(ln) for ln in lines) + "\n"


def candidate_inputs(samp: list[dict], pid: str, n: int = N_PERTURBED) -> list[str]:
    rng = random.Random(f"{SEED}-{pid}")
    rg = ranges([s["input"] for s in samp])
    alpha = alphabet([s["input"] for s in samp])
    out, seen = [], {s["input"] for s in samp}
    modes = ["mix", "mix", "edge", "shrink", "high", "mix", "shrink", "edge", "chars"]
    for i in range(n * 4):
        if len(out) >= n:
            break
        x = perturb(samp[i % len(samp)]["input"], rng, rg, modes[i % len(modes)], alpha)
        if x not in seen and len(x) < 200_000:
            seen.add(x)
            out.append(x)
    return out


# ------------------------------------------------------------------ commands

def safe_samples(cn: Path, pid: str) -> list[dict]:
    try:
        return samples(cn, pid)
    except IndexError:  # sample headings without matching <pre> blocks
        return []


def _score(text: str) -> int | None:
    m = re.search(r"Score\s*:\s*<var>\s*(\d+)\s*</var>", text)
    return int(m.group(1)) if m else None


def cmd_rank(a) -> int:
    refused = refused_problems()
    out = []
    for f in sorted((a.cn_root / "problem_descriptions").glob("p*.html")):
        pid = f.stem
        meta = a.cn_root / "metadata" / f"{pid}.csv"
        if pid in refused or not meta.exists():
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        sc = _score(text)
        if sc is None or sc > a.max_score or "Problem Statement" not in text or not safe_samples(a.cn_root, pid):
            continue
        by_user = defaultdict(list)
        n_cpp = 0
        with meta.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["language"] == "C++":
                    n_cpp += 1
                    by_user[r["user_id"]].append((int(r["date"]), r["status"]))
        pairs = 0
        for ss in by_user.values():
            ss.sort()
            for i in range(1, len(ss)):
                if ss[i][1] == "Accepted":
                    pairs += ss[i - 1][1] in PAIR_STATUSES
                    break
        out.append({"problem": pid, "score": sc, "cpp_submissions": n_cpp, "pairs": pairs})
    out.sort(key=lambda r: (-r["pairs"], r["problem"]))
    with RANKING.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print(len(out), "eligible problems; pairs in top 100/300/500:",
          [sum(r["pairs"] for r in out[:k]) for k in (100, 300, 500)])
    return 0


def ranked(top: int) -> list[str]:
    return [r["problem"] for r in csv.DictReader(RANKING.open(encoding="utf-8"))][:top]


MEMBER = re.compile(r"Project_CodeNet/data/(p\d{5})/C\+\+/(s\d{6,12}\.cpp)")


def cmd_extract(a) -> int:
    """One streaming pass over the archive (`pigz -dc | tarfile`), writing only the C++ files of the
    wanted problems. A problem counts as on disk when it has one file per C++ metadata row, so a
    problem cut short by an interrupted pass is extracted again. Only names matching MEMBER are
    written, so the archive cannot place a file anywhere else."""
    import tarfile
    n_cpp = {r["problem"]: int(r["cpp_submissions"]) for r in csv.DictReader(RANKING.open(encoding="utf-8"))}

    def on_disk(p):
        d = a.cn_root / "data" / p / "C++"
        return d.exists() and sum(1 for _ in d.iterdir()) >= n_cpp[p]

    want = {p for p in ranked(a.top) if not on_disk(p)}
    print("to extract", len(want), flush=True)
    if not want:
        return 0
    proc = subprocess.Popen(["pigz", "-dc", str(a.archive)], stdout=subprocess.PIPE, bufsize=1 << 20)
    written, seen = Counter(), 0
    with tarfile.open(fileobj=proc.stdout, mode="r|") as tf:
        for m in tf:
            tf.members = []  # tarfile keeps every header it has read: 14M of them do not fit in memory
            seen += 1
            if seen % 1_000_000 == 0:
                print(f"{seen} members, {sum(written.values())} files in {len(written)} problems", flush=True)
            if not m.isfile():
                continue
            hit = MEMBER.fullmatch(m.name)
            if not hit or hit.group(1) not in want:
                continue
            out = a.cn_root / "data" / hit.group(1) / "C++" / hit.group(2)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(tf.extractfile(m).read())
            written[hit.group(1)] += 1
    proc.wait()
    print("wrote", sum(written.values()), "files for", len(written), "problems;",
          "complete:", sum(on_disk(p) for p in want), "of", len(want))
    return 0


def cmd_tests(a) -> int:
    from sandbox_runner import RunConfig, run_many
    cfg = RunConfig(warnings_pass=False, sanitizer_pass=False, valgrind_pass=False, double_run=False,
                    stop_after_timeouts=3, keep_stdout_bytes=4000)
    refused = refused_problems()
    (OUT / "tests").mkdir(parents=True, exist_ok=True)
    report = json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.exists() else {}
    if a.only:
        pids = a.only.split(",")
    else:
        pids = sorted(p.name for p in (a.cn_root / "data").iterdir() if (p / "C++").exists())
    n_cpp = {r["problem"]: int(r["cpp_submissions"]) for r in csv.DictReader(RANKING.open(encoding="utf-8"))} \
        if RANKING.exists() else {}
    complete = lambda p: p not in n_cpp or sum(1 for _ in (a.cn_root / "data" / p / "C++").iterdir()) >= n_cpp[p]
    todo = [p for p in pids if p not in refused and not (OUT / "tests" / f"{p}.json.gz").exists()
            and (a.redo or p not in report) and complete(p)]
    print("problems to build", len(todo), flush=True)
    for b in range(0, len(todo), BATCH):
        batch = []
        for pid in todo[b:b + BATCH]:
            samp = safe_samples(a.cn_root, pid)
            if not samp:
                report[pid] = {"samples": 0, "kept": False}
                continue
            inputs = [s["input"] for s in samp] + candidate_inputs(samp, pid)
            refs = distinct(a.cn_root, pid, submissions(a.cn_root, pid, {"Accepted"}), N_REFS,
                            random.Random(f"{SEED}-ref-{pid}"))
            batch.append((pid, samp, inputs, refs))
        jobs = [(s["code"], "cpp", [{"input": x, "output": ""} for x in inputs]) for _, _, inputs, refs in batch for s in refs]
        runs = iter(run_many(jobs, cfg, workers=a.workers))
        for pid, samp, inputs, refs in batch:
            outs = []
            for _ in refs:
                r = next(runs)
                if not (r.get("compile") or {}).get("ok"):
                    continue
                by = {x.get("idx"): x for x in (r.get("tests") or {}).get("results", [])}
                outs.append([canon(by[i].get("stdout_head", "")) if i in by and by[i].get("status") not in
                             ("timeout", "crash", "output_limit", "skipped", None) and not by[i].get("stdout_truncated") else None
                             for i in range(len(inputs))])
            outs = [o for o in outs if all(o[k] == canon(s["output"]) for k, s in enumerate(samp))]
            tests, dropped = [], 0
            for i, x in enumerate(inputs):
                got = [o[i] for o in outs if o[i] is not None]
                if len(got) >= MIN_REFS and len(set(got)) == 1 and len(tests) < MAX_TESTS + len(samp):
                    tests.append({"input": x, "output": got[0]})
                else:
                    dropped += 1
            bad = [k for k, s in enumerate(samp) if not any(t["input"] == s["input"] and t["output"] == canon(s["output"]) for t in tests)]
            ok = not bad and len(tests) >= MIN_TESTS
            report[pid] = {"samples": len(samp), "refs_voting": len(outs), "tests": len(tests), "dropped_inputs": dropped,
                           "bad_samples": bad, "kept": ok, "builder": "generic"}
            print(pid, report[pid], flush=True)
            if ok:
                with gzip.open(OUT / "tests" / f"{pid}.json.gz", "wt", encoding="utf-8") as fh:
                    json.dump(tests, fh)
        REPORT.write_text(json.dumps(report, indent=1, sort_keys=True), encoding="utf-8")
    print("kept", sum(bool(v.get("kept")) for v in report.values()), "of", len(report))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["rank", "extract", "tests"])
    ap.add_argument("--cn-root", type=Path, default=Path(os.path.expanduser("~/codenet/Project_CodeNet")))
    ap.add_argument("--archive", type=Path, default=ARCHIVE)
    ap.add_argument("--max-score", type=int, default=300)
    ap.add_argument("--top", type=int, default=400)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--only", default="")
    ap.add_argument("--redo", action="store_true", help="rebuild problems the report already lists as dropped")
    a = ap.parse_args()
    return {"rank": cmd_rank, "extract": cmd_extract, "tests": cmd_tests}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
