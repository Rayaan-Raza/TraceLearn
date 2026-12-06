"""Schema 1.5 `outcome` features for the cached training run records, without running any program.

    wsl python3 scripts/build_outcome_features.py --raw-root /mnt/g/TraceLearn/Datasets_RAW

The `outcome` block (`tracelearn_features.execution.outcome_features`, contract C4 of
docs/PARALLEL_WORK_PLAN.md) reads every failing test's diff, which the cached run records already
hold, and a per-test profile (input size, expected line count) that records written before
schema 1.5 lack. This script rebuilds that profile from each problem's tests, with the same
function the live worker uses (`outcome_profile.test_profile`), attaches it to the record and calls
`execution_blocks`, the function serving calls. A profile is attached only when the problem's tests
line up with the record (same count), so a record whose tests cannot be matched keeps the
size-based features missing rather than wrong.

Writes `features/features_v15_candidate.csv` (row_id + every outcome.* column, in schema order) and
`features/features_v15_candidate_inputs.csv` (the same without `execution.OUTCOME_NOT_MODEL_INPUTS`,
whose missingness marks the lane), the `extra_features` file of the R2 candidates. `features.csv` is not touched: Phase 1 does not
regenerate it (docs/PARALLEL_WORK_PLAN.md section 5). Synthetic S2 problems get sizes but no
expected line counts, because their expected outputs come from running the reference program.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from outcome_profile import test_profile  # noqa: E402

from tracelearn_features.execution import OUTCOME_NOT_MODEL_INPUTS, execution_blocks  # noqa: E402
from tracelearn_features.schema import FEATURE_BLOCKS  # noqa: E402

DS = ROOT / "data" / "misconception_dataset"
OUT = DS / "features" / "features_v15_candidate.csv"
COLUMNS = [f"outcome.{k}" for k in FEATURE_BLOCKS["outcome"]]
INPUT_COLUMNS = [c for c in COLUMNS if c.split(".", 1)[1] not in OUTCOME_NOT_MODEL_INPUTS]


def family(problem_id: str) -> str:
    return problem_id.split("-")[1] if problem_id.startswith(("tl-", "synth2-")) else problem_id.split("-")[0]


class Tests:
    """Each problem's tests, loaded once, in the order the run records used them."""

    def __init__(self, raw_root: Path, cs1_root: Path):
        self.raw_root, self.cs1_root = raw_root, cs1_root
        self.cache: dict[str, list[dict] | None] = {}
        self._loaders = None

    def _load(self):
        if self._loaders is None:
            import counterfactual_evidence as C
            from codestream_common import load_problems
            from progpedia_oracle_tests import load_tests
            bank = {f"bank-{p['id']}" if not str(p["id"]).startswith("bank-") else p["id"]: p for p in C._load_bank()}
            self._loaders = (C, load_problems(self.raw_root), bank, C._synth2_tests(), load_tests)
        return self._loaders

    def get(self, pid: str) -> list[dict] | None:
        if pid not in self.cache:
            self.cache[pid] = self._fetch(pid)
        return self.cache[pid]

    def _fetch(self, pid: str) -> list[dict] | None:
        if pid.startswith("tl-itsp-"):
            return self._itsp(pid[len("tl-itsp-"):])
        if pid.startswith("tl-introclass-"):
            return self._introclass(pid[len("tl-introclass-"):])
        C, cs, bank, synth2, load_tests = self._load()
        if pid.startswith("synth2-"):
            p = synth2.get(pid[len("synth2-"):])
            # Sizes only: the expected outputs come from running the reference program.
            return [{"input": s, "output": None} for s in p["tests"] if isinstance(s, str)] if p else None
        return C._tests_for(pid, cs, bank, synth2, load_tests)

    def _itsp(self, pid: str) -> list[dict] | None:
        from mine_cs1_fix_pairs import itsp_tests
        return itsp_tests(self.cs1_root, pid) or None

    def _introclass(self, prob: str) -> list[dict] | None:
        from mine_cs1_fix_pairs import introclass_tests
        return introclass_tests(self.cs1_root, prob) or None


def profile_for(record: dict, tests: list[dict] | None) -> list[dict] | None:
    results = (record.get("tests") or {}).get("results") or []
    if not tests or len(tests) != record.get("n_tests") or len(results) != len(tests):
        return None
    prof = test_profile([{"input": t.get("input") or "", "output": t.get("output") or ""} for t in tests])
    for p, t in zip(prof, tests):
        if t.get("output") is None:
            p["exp_lines"] = None
    return prof


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw-root", type=Path, required=True)
    ap.add_argument("--cs1-root", type=Path, help="default: <raw-root>/cs1_pairs")
    ap.add_argument("--run-records", type=Path, default=DS / "cache" / "counterfactual" / "evidence.jsonl")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()

    labels = {}
    for line in (DS / "annotations" / "labels.jsonl").open(encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            labels[r["row_id"]] = r
    with (DS / "features" / "features.csv").open(encoding="utf-8", newline="") as fh:
        row_ids = [r["row_id"] for r in csv.DictReader(fh)]
    wanted = set(row_ids)
    records: dict[str, dict] = {}
    for line in args.run_records.open(encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            if r.get("row_id") in wanted:
                records[r["row_id"]] = r

    tests = Tests(args.raw_root, args.cs1_root or args.raw_root / "cs1_pairs")
    stats: Counter = Counter()
    out_rows = []
    for rid in row_ids:
        pid = labels.get(rid, {}).get("problem_id", "")
        fam = family(pid)
        rec = records.get(rid)
        values: dict[str, float] = {}
        if rec is None:
            stats[(fam, "no_record")] += 1
        else:
            rec = dict(rec)
            try:
                prof = profile_for(rec, tests.get(pid))
            except Exception as exc:  # noqa: BLE001  one problem's tests must not stop the rest
                stats[(fam, f"tests_error:{type(exc).__name__}")] += 1
                prof = None
            if prof is not None:
                rec["test_profile"] = prof
            stats[(fam, "profile" if prof is not None else "no_profile")] += 1
            values = execution_blocks(rec).get("outcome", {})
            stats[(fam, "outcome")] += bool(values)
        out_rows.append([rid] + ["" if (v := values.get(c.split(".", 1)[1])) is None or (isinstance(v, float) and math.isnan(v))
                                 else repr(float(v)) for c in COLUMNS])

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["row_id"] + COLUMNS)
        w.writerows(out_rows)
    keep = [0] + [1 + COLUMNS.index(c) for c in INPUT_COLUMNS]
    inputs = args.out.with_name(args.out.stem + "_inputs.csv")
    with inputs.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["row_id"] + INPUT_COLUMNS)
        w.writerows([row[i] for i in keep] for row in out_rows)
    print(f"wrote {len(out_rows)} rows to {args.out} and {inputs.name}")
    for fam in sorted({f for f, _ in stats}):
        print(f"  {fam:<12}" + "  ".join(f"{k}={v}" for (f, k), v in sorted(stats.items()) if f == fam))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
