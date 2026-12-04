"""Blind labelling pool for splitting CPP_OTHER_ERROR (`review/OUTPUT_FORMAT_PROTOCOL.md`).

    wsl python3 scripts/build_other_split_pool.py --raw-root /mnt/g/TraceLearn/Datasets_RAW \
        --codenet-root /mnt/g/TraceLearn/Datasets_RAW/codenet_full/extract/Project_CodeNet --splits train

Items: real OTHER_ERROR rows of the chosen splits. With --candidates-only, the rows whose notes or
first failure suggest an output problem (`other_split_feasibility.draft` = FORMAT), the rows with
empty or text output, plus a fixed random audit sample of the rest (so the miss rate can be
measured); otherwise all rows. Each item shows the first failing test (input, expected, observed),
the code and the statement. It shows no label, note, draft subtype or rule output.

Writes to the git-ignored cache (program code is not redistributable):
cache/split_other/pool_<tag>/shard_NN.txt, statements.md, and key.json (item -> row, private to the
coordinator; annotators must not open it).
"""
from __future__ import annotations

import argparse
import html
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from other_split_feasibility import draft  # noqa: E402

DS = ROOT / "data" / "misconception_dataset"
SEED = 20261130
SHARD = 50
AUDIT_FRACTION = 0.2


def clip(text: str, n: int) -> str:
    text = (text or "").replace("\r\n", "\n").strip("\n")
    return text if len(text) <= n else text[:n] + "\n...[cut]"


def codenet_statement(root: Path, pid: str) -> str:
    f = root / "problem_descriptions" / f"{pid}.html"
    if not f.exists():
        return ""
    text = f.read_text(encoding="utf-8", errors="replace")
    i = text.rfind("Problem Statement")
    body = text[i:] if i >= 0 else text
    j = body.find("Sample Input")
    body = body[:j] if j > 0 else body
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", html.unescape(re.sub(r"<[^>]+>", " ", body)))).strip()


def main() -> int:
    import counterfactual_evidence as CF
    import merge_dataset as M
    import progpedia_oracle_tests as oracle
    from codestream_common import load_problems

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw-root", type=Path, required=True)
    ap.add_argument("--codenet-root", type=Path, required=True)
    ap.add_argument("--splits", default="train")
    ap.add_argument("--candidates-only", action="store_true")
    ap.add_argument("--tag", default="train")
    ap.add_argument("--index-csv", type=Path,
                    default=ROOT / "data" / "Data_from_Datasets" / "intermediate" / "normalized" / "submissions" / "submissions.csv",
                    help="the git-ignored normalized submissions index (a worktree can point at the main checkout's)")
    a = ap.parse_args()

    other = {json.loads(line)["row_id"]: json.loads(line)
             for line in (DS / "cache" / "split_other" / "other_rows.jsonl").open(encoding="utf-8")}
    keep = set(a.splits.split(","))
    labels = {r["row_id"]: r for r in map(json.loads, (DS / "annotations" / "labels.jsonl").open(encoding="utf-8"))}
    chosen = [rid for rid, o in sorted(other.items()) if o["split"] in keep]
    rng = random.Random(f"{SEED}-{a.tag}")
    if a.candidates_only:
        cand, rest = [], []
        for rid in chosen:
            o = other[rid]
            f = o.get("first") or {}
            s = f.get("signals") or {}
            (cand if draft(o) == "FORMAT" or s.get("empty") or s.get("text_answer") or not f else rest).append(rid)
        audit = rng.sample(rest, round(AUDIT_FRACTION * len(rest)))
        chosen = cand + audit
        print(f"candidates {len(cand)}, audit sample {len(audit)} of {len(rest)}")
    rng.shuffle(chosen)

    index = M.load_index(a.index_csv)
    index.update(M.load_index(DS / "annotations" / "codenet_index.csv"))
    rows = [labels[rid] for rid in chosen]
    ref = M.prefetch_csv_refs(rows, index, a.raw_root)
    cs = load_problems(a.raw_root)
    bank = {f"bank-{p['id']}" if not str(p["id"]).startswith("bank-") else p["id"]: p for p in CF._load_bank()}
    synth2 = CF._synth2_tests()
    tests_of: dict[str, list | None] = {}
    out = DS / "cache" / "split_other" / f"pool_{a.tag}"
    out.mkdir(parents=True, exist_ok=True)
    blocks, key, stmts = [], {}, {}
    for n, r in enumerate(rows, 1):
        item = f"OF-{a.tag[:2].upper()}{n:04d}"
        rr = dict(r)
        rr["source_code_path"] = index.get(r.get("source_record_id") or "") or r.get("source_code_path")
        code = M.resolve_code(rr, a.raw_root, ref_index=ref) or ""
        if r["dataset_source"] == "CODENET" and not code:
            rel = (r.get("source_record_id") or "").split(":", 1)[-1]
            f = a.codenet_root / "data" / rel
            code = f.read_text(encoding="utf-8", errors="replace") if f.exists() else ""
        pid = r["problem_id"]
        if pid not in tests_of:
            tests_of[pid] = CF._tests_for(pid, cs, bank, synth2, oracle.load_tests)
        o = other[r["row_id"]]
        f = o.get("first") or {}
        tests = tests_of[pid] or []
        idx = f.get("idx")
        case = tests[idx] if idx is not None and idx < len(tests) else {}
        short = pid.split("-")[-1]
        blocks.append(
            f"===== {item} | problem {short} | tests passed {o['n_tests'] - o['n_fail']}/{o['n_tests']}\n"
            f"--- first failing test input:\n{clip(case.get('input', ''), 220)}\n"
            f"--- expected output:\n{clip(str(case.get('output', '')), 200)}\n"
            f"--- observed output (status {f.get('status')}):\n{clip(f.get('observed', ''), 200)}\n"
            f"--- code:\n{clip(code, 2600)}\n")
        key[item] = r["row_id"]
        if short not in stmts:
            if r["dataset_source"] == "CODENET":
                stmts[short] = codenet_statement(a.codenet_root, short)
            elif r["dataset_source"] == "CODESTREAM":
                prob = cs.get(pid) or cs.get(pid.replace("tl-codestream-", ""))
                stmts[short] = prob.statement if prob else ""
            else:
                stmts[short] = ""
                for d in oracle.problem_dirs(a.raw_root, pid):
                    if (d / "statement.md").exists():
                        stmts[short] = (d / "statement.md").read_text(encoding="utf-8", errors="replace")
                        break
    for i in range(0, len(blocks), SHARD):
        (out / f"shard_{i // SHARD + 1:02d}.txt").write_text("\n".join(blocks[i:i + SHARD]), encoding="utf-8", newline="\n")
    (out / "statements.md").write_text("\n".join(f"## {p}\n{clip(t, 1500)}\n" for p, t in sorted(stmts.items())),
                                       encoding="utf-8", newline="\n")
    (out / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8", newline="\n")
    print(f"{len(blocks)} items in {-(-len(blocks) // SHARD)} shards -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
