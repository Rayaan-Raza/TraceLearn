"""Add the schema-1.3 printing signals to stored run records, without re-running any program.

    wsl python3 scripts/add_format_signals.py --raw-root /mnt/g/TraceLearn/Datasets_RAW [--write]

`sandbox_runner.compare.compare_output` now also returns `format_signals` (case_only, alnum_equal,
expected_inside, alpha_extra). They are computed on the first 200 characters of the output and
the expected output, which is exactly the `stdout_head` a run record keeps, so a stored record can
get them by comparing its `stdout_head` with the problem's expected output. Live runs compute them
directly.

Parity check before anything is written: for every non-truncated stored result, re-running
`compare_output(stdout_head, expected)` must reproduce the stored status and every stored diff field.
A mismatch means the expected output is not the one the run used; that row is left without the new
signals and counted. Without --write it only reports.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

DS = ROOT / "data" / "misconception_dataset"
EVIDENCE = DS / "cache" / "counterfactual" / "evidence.jsonl"
KEYS = ("case_only", "alnum_equal", "expected_inside", "alpha_extra")
CHECKED = ("first_diff_line", "actual_tokens", "expected_tokens", "prefix_tokens", "empty_output", "token_count_delta",
           "all_deltas_pm1")


def main() -> int:
    import counterfactual_evidence as CF
    from codestream_common import load_problems
    from progpedia_oracle_tests import load_tests
    from sandbox_runner.compare import compare_output, format_signals

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw-root", type=Path, required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    problem = {}
    for line in (DS / "annotations" / "labels.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        problem[r["row_id"]] = r["problem_id"]
    cs = load_problems(a.raw_root)
    bank = {f"bank-{p['id']}" if not str(p["id"]).startswith("bank-") else p["id"]: p for p in CF._load_bank()}
    synth2 = CF._synth2_tests()
    tests_of: dict[str, list | None] = {}
    out_lines, n = [], Counter()
    for line in EVIDENCE.open(encoding="utf-8"):
        if not line.strip():
            continue
        rec = json.loads(line)
        n["records"] += 1
        pid = problem.get(rec["row_id"])
        results = ((rec.get("tests") or {}).get("results")) or []
        fails = [x for x in results if x.get("status") in ("wrong", "presentation") and isinstance(x.get("diff"), dict)]
        if fails and pid:
            if pid not in tests_of:
                try:
                    tests_of[pid] = CF._tests_for(pid, cs, bank, synth2, load_tests)
                except Exception:  # noqa: BLE001
                    tests_of[pid] = None
            tests = tests_of[pid]
            if not tests or len(tests) != rec.get("n_tests", len(tests)):
                n["no_tests"] += 1
            else:
                ok = True
                for x in fails:
                    head = x.get("stdout_head") or ""
                    exp = str(tests[x["idx"]].get("output") or "")
                    if len(head) < 200:          # not truncated: the stored comparison must reproduce
                        again = compare_output(head, exp)
                        if again["status"] != x["status"] or any(again.get(k) != x["diff"].get(k) for k in CHECKED):
                            ok = False
                            break
                if ok:
                    for x in fails:
                        x["diff"].update(format_signals(x.get("stdout_head") or "", str(tests[x["idx"]].get("output") or "")))
                    n["filled"] += 1
                else:
                    n["parity_mismatch"] += 1
        elif not fails:
            n["no_failure_to_compare"] += 1
        else:
            n["no_problem"] += 1
        out_lines.append(json.dumps(rec) + "\n")
    print(dict(n))
    if a.write:
        shutil.copyfile(EVIDENCE, EVIDENCE.with_suffix(".jsonl.pre_format"))
        EVIDENCE.write_text("".join(out_lines), encoding="utf-8", newline="\n")
        print(f"written {EVIDENCE} (backup {EVIDENCE.with_suffix('.jsonl.pre_format').name})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
