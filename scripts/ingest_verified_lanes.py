"""Ingest the execution-verified real-bug rows as training-only dataset lanes.

    wsl python3 scripts/ingest_verified_lanes.py [--raw-root /mnt/g/TraceLearn/Datasets_RAW]
        [--cn-root ~/codenet/Project_CodeNet]

Owner decision 2026-12-03 (docs/CLASS_BALANCE_RESEARCH.md section 11): execution-verified student
fixes count as real training rows, so that OTHER_ERROR is at most 5x the smallest class. Three
lanes, all from the git-ignored caches built by the mining scripts:

- tier1h_codenet_fixpairs.jsonl  `cnx-fp-*`  same-user Wrong Answer -> Accepted pairs labelled by the
  student's own edit under the blind-reviewed sub-rules (scripts/mine_codenet_fix_pairs.py);
- tier1i_codenet_verified.jsonl  `cnx-sv-*`  failing submissions where exactly one class's first-set
  repair passes every test (scripts/mine_codenet_verified.py);
- tier1j_cs1_fixpairs.jsonl      `cs1-*`     ITSP / IntroClass student-fix pairs (scripts/mine_cs1_fix_pairs.py);
- tier1k_codenet_fixpairs_wide.jsonl `cnx-fw-*` the wider fix-pair run over 490 more problems with
  generic derived tests (cache/fix_pairs_codenet/accepted_wide.jsonl, section 11 of the research doc).

Every row: `label_source = repair_verified`, `label_status = repair_verified` (label origin
`repair_verified`, reviewer `execution` in scripts/label_provenance.py), `verified_by_execution`,
and an audit naming the rule and pipeline. A submission that appears in two lanes is kept once when
the labels agree and dropped when they do not. Every problem is a new train-split cluster; a problem
reserved for the confirmatory set, already in the dataset, or in any dev/test split is refused.

Also written: annotations/codenet_index.csv rows for the CodeNet lanes (code copied from WSL into
`<raw-root>/Project_CodeNet/Project_CodeNet/data/`), annotations/external_index.csv for CS1 rows,
splits/codenet_clusters.csv and splits/cs1_clusters.csv rows, the derived CodeNet tests into
oracle_tests/codenet/, and the run records into this worktree's cache/counterfactual/evidence.jsonl
under the new row ids.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

DS = ROOT / "data" / "misconception_dataset"
ANN = DS / "annotations"
CACHE = DS / "cache"
COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)
RAW_CN = "Project_CodeNet/Project_CodeNet/data"
OWN_PREFIXES = ("cnx-fp-", "cnx-fw-", "cnx-sv-", "cs1-")
SIGNED = "execution-verified student fix (owner decision 2026-12-03 to count as real rows); not human review"


def norm_key(code: str) -> str:
    return hashlib.md5(re.sub(r"\s+", "", COMMENT.sub("", code or "")).encode()).hexdigest()


def base_row(row_id: str, source: str, srid: str, path: str, problem_id: str, lang: str, label: str,
             lane: str, rule: str, pipeline: str, code_key: str, problem_native: str) -> dict:
    return {
        "row_id": row_id, "dataset_source": source, "source_record_id": srid, "source_code_path": path,
        "submission_id": None, "problem_id": problem_id, "problem_cluster": None, "language": lang,
        "label": label, "label_source": "repair_verified", "label_confidence": 0.9,
        "label_status": "repair_verified", "secondary_labels": [], "verdict": "WRONG_ANSWER",
        "firing_functions": [], "firing_count": 0, "lf_evidence": [],
        "audit": {"key": lane, "rule": rule, "pipeline": pipeline, "signed_off_by": SIGNED},
        "seed_ref": None, "mutation_op": None, "repair": None, "verified_by_execution": True,
        "meta": {"code_norm_md5": code_key},
        "static": None, "warnings": None, "runtime": None, "tests": None, "cpg": None,
        "context": {"source": source.lower() if source != "CS1" else "cs1", "problem": problem_native},
        "test_source": "derived_consensus" if source == "CODENET" else "course_tests", "evidence_vocab": "sandbox_runner",
        "pipeline_run_id": f"ingest_verified_lanes/1.0.0:{lane}", "taxonomy_version": "tl-cpp-v2", "schema_version": "1.1",
    }


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()] if path.exists() else []


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw-root", type=Path, default=Path("/mnt/g/TraceLearn/Datasets_RAW"))
    ap.add_argument("--cn-root", type=Path, default=Path(os.path.expanduser("~/codenet/Project_CodeNet")))
    a = ap.parse_args()

    # Refused: the confirmatory candidates, and problems that already hold rows from OTHER lanes.
    # (mine_codenet_verified.refused_problems() also counts the problems this script added on an
    # earlier run, through codenet_index.csv, which would empty the lanes on a rerun.)
    refused = {r["problem_id"] for r in csv.DictReader((DS / "confirmatory" / "candidates_v1.csv").open(encoding="utf-8"))}
    for line in (ANN / "labels.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        if r["dataset_source"] == "CODENET" and not r["row_id"].startswith(OWN_PREFIXES):
            refused.add(r["source_record_id"].split(":")[1].split("/")[0])
    split_problems: dict[str, set] = {}
    for r in csv.DictReader((DS / "splits" / "splits.csv").open(encoding="utf-8")):
        split_problems.setdefault(r["problem_id"], set()).add(r["split"])
    existing_codes = set()
    for line in (ANN / "labels.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        if r["row_id"].startswith(OWN_PREFIXES):     # this script's own lanes: rebuilt below, not a duplicate
            continue
        k = (r.get("meta") or {}).get("code_norm_md5")
        if k:
            existing_codes.add(k)

    cands: list[tuple[dict, dict, str]] = []          # (row, run record, code)
    # CodeNet fix pairs
    for r in load_jsonl(CACHE / "fix_pairs_codenet" / "accepted.jsonl"):
        pid, sid = r["problem"], r["buggy"]
        code = (a.cn_root / "data" / pid / "C++" / f"{sid}.cpp").read_text(errors="replace")
        row = base_row(f"cnx-fp-{pid}-{sid}", "CODENET", f"codenet:{pid}/C++/{sid}.cpp", f"{RAW_CN}/{pid}/C++/{sid}.cpp",
                       f"tl-codenet-{pid}", "cpp", r["verified_class"], "codenet_fixpair", r.get("reason", ""),
                       "scripts/mine_codenet_fix_pairs.py", norm_key(code), pid)
        cands.append((row, r, code))
    # CodeNet fix pairs, wider run (generic derived tests, STALE_EXIT and UNINITIALIZED_VAR sub-rules)
    for r in load_jsonl(CACHE / "fix_pairs_codenet" / "accepted_wide.jsonl"):
        pid, sid = r["problem"], r["buggy"]
        code = (a.cn_root / "data" / pid / "C++" / f"{sid}.cpp").read_text(errors="replace")
        row = base_row(f"cnx-fw-{pid}-{sid}", "CODENET", f"codenet:{pid}/C++/{sid}.cpp", f"{RAW_CN}/{pid}/C++/{sid}.cpp",
                       f"tl-codenet-{pid}", "cpp", r["verified_class"], "codenet_fixpair_wide", r.get("reason", ""),
                       "scripts/mine_codenet_fix_pairs.py wide + scripts/codenet_generic_tests.py", norm_key(code), pid)
        cands.append((row, r, code))
    # CodeNet single-edit verified
    for r in load_jsonl(CACHE / "codenet_verified" / "evidence.jsonl"):
        if not r.get("verified_class"):
            continue
        pid, sid = r["problem"], r["source_record_id"].split("/")[-1][:-4]
        code = (a.cn_root / "data" / pid / "C++" / f"{sid}.cpp").read_text(errors="replace")
        row = base_row(f"cnx-sv-{pid}-{sid}", "CODENET", f"codenet:{pid}/C++/{sid}.cpp", f"{RAW_CN}/{pid}/C++/{sid}.cpp",
                       f"tl-codenet-{pid}", "cpp", r["verified_class"], "codenet_single_edit",
                       "exactly one class's first-set edit passes every derived test", "scripts/mine_codenet_verified.py",
                       norm_key(code), pid)
        cands.append((row, r, code))
    # CS1 fix pairs
    for r in load_jsonl(CACHE / "cs1_fix_pairs" / "accepted.jsonl"):
        code = r["code"]
        k = norm_key(code)
        rel = r["row_id"][4:]
        srid = f"cs1:{r['source']}:{rel}"
        row = base_row(f"cs1-{r['source']}-{k[:12]}", "CS1", srid, None, r["problem_id"], "c", r["verified_class"],
                       "cs1_fixpair", r.get("reason", ""), "scripts/mine_cs1_fix_pairs.py", k, r["problem_id"].split("-", 2)[2])
        cands.append((row, r, code))

    stats = Counter()
    by_code: dict[str, list] = {}
    for row, rec, code in cands:
        pid = row["problem_id"]
        native = pid.split("-")[-1]
        if native in refused or (pid in split_problems and split_problems[pid] - {"train"}):
            stats["refused_problem"] += 1
            continue
        if row["meta"]["code_norm_md5"] in existing_codes:
            stats["already_in_dataset"] += 1
            continue
        by_code.setdefault(row["meta"]["code_norm_md5"], []).append((row, rec, code))
    from backend.app.analysis.model_runner import code_features
    from backend.app.diagnosis.applicability import ruled_out
    kept = []
    for k, group in by_code.items():
        labels = {g[0]["label"] for g in group}
        if len(labels) > 1:
            stats["dropped_label_conflict"] += len(group)
            continue
        group.sort(key=lambda g: g[0]["row_id"])   # cnx-fp before cnx-sv: the student's own fix first
        row, _, code = group[0]
        if row["label"] in ruled_out(code_features(code, "c" if row["dataset_source"] == "CS1" else "cpp")):
            # the served runtime's applicability rules rule this label out for this program
            # (backend/tests/test_applicability.py): it could never be predicted, so it is not kept
            stats["dropped_not_applicable"] += len(group)
            continue
        kept.append(group[0])
        stats["duplicate_dropped"] += len(group) - 1

    lanes = {"codenet_fixpair": "tier1h_codenet_fixpairs.jsonl", "codenet_fixpair_wide": "tier1k_codenet_fixpairs_wide.jsonl",
             "codenet_single_edit": "tier1i_codenet_verified.jsonl",
             "cs1_fixpair": "tier1j_cs1_fixpairs.jsonl"}
    out_rows = {v: [] for v in lanes.values()}
    cn_index, ext_index, new_problems = [], [], {}
    ev_out = []
    for row, rec, code in kept:
        out_rows[lanes[row["audit"]["key"]]].append(row)
        new_problems[row["problem_id"]] = row["dataset_source"]
        if row["dataset_source"] == "CODENET":
            dst = a.raw_root / row["source_code_path"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists():
                dst.write_text(code, encoding="utf-8", newline="")
            cn_index.append({"source_record_id": row["source_record_id"], "source_code_path": row["source_code_path"],
                             "code_norm_md5": row["meta"]["code_norm_md5"]})
        else:
            rel = f"cs1_pairs/rows/{row['row_id']}.c"
            dst = a.raw_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(code, encoding="utf-8", newline="")
            row["source_code_path"] = rel
            ext_index.append({"source_record_id": row["source_record_id"], "source_code_path": rel,
                              "code_norm_md5": row["meta"]["code_norm_md5"]})
        ev = {k: v for k, v in rec.items() if k in ("compiled", "n_tests", "warnings", "tests", "runtime", "branch", "cf",
                                                     "cf_narrow", "seconds")}
        ev["row_id"] = row["row_id"]
        ev_out.append(ev)
        stats[f"kept:{row['label']}"] += 1

    for name, rows in out_rows.items():
        (ANN / name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    # codenet_index: keep existing rows, add new ones
    idx_path = ANN / "codenet_index.csv"
    old = list(csv.DictReader(idx_path.open(encoding="utf-8")))
    have = {r["source_record_id"] for r in old}
    with idx_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["source_record_id", "source_code_path", "code_norm_md5"], lineterminator="\n")
        w.writeheader()
        w.writerows(old + [r for r in cn_index if r["source_record_id"] not in have])
    with (ANN / "external_index.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["source_record_id", "source_code_path", "code_norm_md5"], lineterminator="\n")
        w.writeheader()
        w.writerows(ext_index)
    # clusters: one train cluster per new problem
    cl_path = DS / "splits" / "codenet_clusters.csv"
    lines = cl_path.read_text(encoding="utf-8").splitlines()
    have_cl = {ln.split(",")[0] for ln in lines[1:]}
    add = [f"{p},{p},train,0" for p, s in sorted(new_problems.items()) if s == "CODENET" and p not in have_cl]
    cl_path.write_text("\n".join(lines + add) + "\n", encoding="utf-8", newline="\n")
    (DS / "splits" / "cs1_clusters.csv").write_text(
        "problem_id,cluster_id,split,statement_len\n"
        + "".join(f"{p},{p},train,0\n" for p, s in sorted(new_problems.items()) if s == "CS1"), encoding="utf-8", newline="\n")
    # derived CodeNet tests (committed like the first 11 problems' tests)
    for p, s in new_problems.items():
        if s == "CODENET":
            src = CACHE / "codenet_verified" / "tests" / f"{p.split('-')[-1]}.json.gz"
            dst = DS / "oracle_tests" / "codenet" / src.name
            if src.exists() and not dst.exists():
                shutil.copyfile(src, dst)
    # run records into this worktree's evidence cache
    ev_path = CACHE / "counterfactual" / "evidence.jsonl"
    have_ev = {json.loads(line)["row_id"] for line in ev_path.open(encoding="utf-8") if line.strip()}
    with ev_path.open("a", encoding="utf-8", newline="\n") as fh:
        for ev in ev_out:
            if ev["row_id"] not in have_ev:
                fh.write(json.dumps(ev) + "\n")
    print(dict(stats))
    print({k: len(v) for k, v in out_rows.items()}, "new problems", len(new_problems))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
