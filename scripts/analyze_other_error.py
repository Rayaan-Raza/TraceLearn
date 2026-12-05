"""What is inside CPP_OTHER_ERROR: annotator notes plus execution signals, per real row.

    wsl python3 scripts/analyze_other_error.py collect --raw-root /mnt/g/TraceLearn/Datasets_RAW [--splits train]
    python scripts/analyze_other_error.py report

collect: for every real OTHER_ERROR row in the chosen splits (default train only, so the design of
any new class never reads a held-out row), gathers
- every annotator note the row has (row audit, and each annotator's own file under review/), and
- the first failing test from the row's run record (cache/counterfactual/evidence.jsonl): status,
  observed output, and the expected output from the problem's tests, with cheap comparisons
  (case-only difference, whitespace-only, extra leading text, float closeness, timeout, crash).
Writes cache/split_other/other_rows.jsonl (git-ignored: it holds program output).

report: counts of note themes (keyword groups) and execution signals, and how they overlap.
No model, rule output or label other than OTHER_ERROR itself is read.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

DS = ROOT / "data" / "misconception_dataset"
OUT = DS / "cache" / "split_other"
REVIEW_DIRS = ("agent_labels", "agent_labels_cn", "agent_labels_cs2")
OTHER = "CPP_OTHER_ERROR"


def annotator_notes() -> dict[str, list[str]]:
    """item_id -> notes from every annotator file under review/ (A, B, C, reader...)."""
    out: dict[str, list[str]] = {}
    for d in REVIEW_DIRS:
        for f in sorted((DS / "review" / d).glob("*/*.json")):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
            if not isinstance(data, dict):
                continue
            for item, v in data.items():
                if isinstance(v, list) and len(v) >= 3 and isinstance(v[2], str):
                    out.setdefault(item, []).append(f"{f.parent.name}: {v[0]} | {v[2]}")
                elif isinstance(v, dict) and isinstance(v.get("note"), str):
                    out.setdefault(item, []).append(f"{f.parent.name}: {v.get('label')} | {v['note']}")
    return out


def row_notes(row: dict, by_item: dict[str, list[str]]) -> list[str]:
    notes = []
    a = row.get("audit") or {}
    for k in ("A", "B", "C"):
        v = a.get(k)
        if isinstance(v, list) and len(v) >= 3 and v[2]:
            notes.append(f"{k}: {v[0]} | {v[2]}")
    if a.get("note"):
        notes.append(f"consensus: {a['note']}")
    item = a.get("item_id") or (row.get("review") or {}).get("item_id")
    for n in by_item.get(item or "", []):
        if n not in notes:
            notes.append(n)
    return notes


def _floats(tokens: list[str]) -> list[float] | None:
    try:
        return [float(t) for t in tokens]
    except ValueError:
        return None


def compare(observed: str, expected: str) -> dict:
    o, e = observed.strip(), expected.strip()
    ot, et = o.split(), e.split()
    sig = {
        "case_only": o != e and o.lower() == e.lower(),
        "space_only": o != e and ot == et,
        "empty": not o,
        "extra_leading_text": len(ot) > len(et) > 0 and ot[-len(et):] == et,
        "extra_trailing_text": len(ot) > len(et) > 0 and ot[:len(et)] == et,
        "punct_only": o != e and re.sub(r"[^\w]", "", o.lower()) == re.sub(r"[^\w]", "", e.lower()),
    }
    fo, fe = _floats(ot), _floats(et)
    sig["numeric"] = fe is not None
    if fo is not None and fe is not None and len(fo) == len(fe) and fo != fe:
        rel = max(abs(x - y) / max(1.0, abs(y)) for x, y in zip(fo, fe))
        sig["float_close"] = rel < 1e-3 and any("." in t for t in et + ot)
        sig["max_rel_err"] = rel
    sig["text_answer"] = fe is None and bool(et)
    return sig


def collect(a) -> int:
    import counterfactual_evidence as CF
    from codestream_common import load_problems
    from progpedia_oracle_tests import load_tests

    with (DS / "splits" / "splits.csv").open(newline="", encoding="utf-8") as fh:
        split = {r["row_id"]: r["split"] for r in csv.DictReader(fh)}
    keep = set(a.splits.split(","))
    rows = [json.loads(line) for line in (DS / "annotations" / "labels.jsonl").open(encoding="utf-8") if line.strip()]
    rows = [r for r in rows if r["label"] == OTHER and r["dataset_source"] != "SYNTHETIC" and split.get(r["row_id"]) in keep]
    recs = {}
    for line in (DS / "cache" / "counterfactual" / "evidence.jsonl").open(encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            recs[r["row_id"]] = r
    by_item = annotator_notes()
    cs = load_problems(a.raw_root)
    bank = {f"bank-{p['id']}" if not str(p["id"]).startswith("bank-") else p["id"]: p for p in CF._load_bank()}
    synth2 = CF._synth2_tests()
    tests_of: dict[str, list | None] = {}
    OUT.mkdir(parents=True, exist_ok=True)
    n_sig = 0
    with (OUT / "other_rows.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            pid = r["problem_id"]
            if pid not in tests_of:
                try:
                    tests_of[pid] = CF._tests_for(pid, cs, bank, synth2, load_tests)
                except Exception:  # noqa: BLE001
                    tests_of[pid] = None
            rec = recs.get(r["row_id"]) or {}
            res = ((rec.get("tests") or {}).get("results")) or []
            fails = [x for x in res if x.get("status") != "pass"]
            out = {"row_id": r["row_id"], "source": r["dataset_source"], "problem": pid, "split": split.get(r["row_id"]),
                   "notes": row_notes(r, by_item), "compiled": rec.get("compiled"),
                   "n_tests": len(res), "n_fail": len(fails),
                   "statuses": dict(Counter(x.get("status") for x in fails))}
            if fails:
                f0 = fails[0]
                out["first"] = {"idx": f0.get("idx"), "status": f0.get("status"), "observed": (f0.get("stdout_head") or "")[:200]}
                tests = tests_of.get(pid)
                if tests and f0.get("idx") is not None and f0["idx"] < len(tests) and f0.get("status") in ("wrong", "presentation"):
                    exp = str(tests[f0["idx"]].get("output") or "")
                    out["first"]["expected"] = exp[:200]
                    out["first"]["signals"] = compare(f0.get("stdout_head") or "", exp)
                    n_sig += 1
            fh.write(json.dumps(out, ensure_ascii=False) + "\n")
    print(f"{len(rows)} OTHER_ERROR rows ({','.join(sorted(keep))}); {n_sig} with a compared first failure -> {OUT / 'other_rows.jsonl'}")
    return 0


# Note themes: regexes over the lower-cased annotator notes. A row can match several.
THEMES = {
    "output_format": r"\bcase\b|yes/no|no/yes|upper|lower|format|spacing|space|newline|prompt|print(s|ed|ing)? (extra|debug|text|label|message)|"
                     r"debug|extra (output|text|line|print)|wrong (text|message|string)|missing (newline|space)|precision|decimal|setprecision|%\.|printf format|output text",
    "precision": r"precision|decimal|rounding|round|float|double|setprecision|%\.\d|truncat",
    "edge_case": r"edge|special case|n *== *[01]|n=1|n=0|zero case|empty|single (element|value)|corner|tie|ties|equal case|when [a-z] *==",
    "wrong_formula": r"formula|wrong (math|calculation|computation|arithmetic)|computes|miscalculat|wrong (answer|result) (formula|logic)|"
                     r"wrong condition|logic|misread|wrong approach|algorithm|greedy|brute|wrong (rule|criteria|comparator|ordering)",
    "different_problem": r"different problem|wrong problem|solves (another|a different)|misunderst|misread",
    "input_reading": r"scanf|cin|reads? (wrong|only|the wrong)|input format|reading|getline|&",
    "timeout": r"timeout|time limit|too slow|tle|o\(n\^?2\)|infinite|never terminat",
    "incomplete": r"incomplete|unfinished|stub|missing (output|part|case)|only prints|prints only|partial|not implemented|hardcod",
    "data_structure": r"sort|sorted|stack|queue|map|set|struct|list|array (logic|handling)|merge|binary search|binsearch",
}


def report(a) -> int:
    rows = [json.loads(line) for line in (OUT / "other_rows.jsonl").open(encoding="utf-8") if line.strip()]
    print(f"rows {len(rows)}  by source {dict(Counter(r['source'] for r in rows))}")
    print(f"with notes {sum(bool(r['notes']) for r in rows)}")
    theme = Counter()
    for r in rows:
        text = " ".join(n.split("|", 1)[-1] for n in r["notes"]).lower()
        r["themes"] = [t for t, rx in THEMES.items() if re.search(rx, text)]
        theme.update(r["themes"] or ["(none)"])
    print("note themes:", dict(theme.most_common()))
    st = Counter((r.get("first") or {}).get("status") for r in rows)
    print("first failing status:", dict(st))
    sig = Counter()
    for r in rows:
        for k, v in ((r.get("first") or {}).get("signals") or {}).items():
            if v is True:
                sig[k] += 1
    print("first-failure signals:", dict(sig.most_common()))
    fmt_exec = [r for r in rows if any(((r.get("first") or {}).get("signals") or {}).get(k) for k in
                                       ("case_only", "space_only", "extra_leading_text", "extra_trailing_text", "punct_only"))
                or (r.get("first") or {}).get("status") == "presentation"]
    fmt_note = [r for r in rows if "output_format" in r["themes"]]
    print(f"format by execution {len(fmt_exec)}, by notes {len(fmt_note)}, both {len({x['row_id'] for x in fmt_exec} & {x['row_id'] for x in fmt_note})}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["collect", "report"])
    ap.add_argument("--raw-root", type=Path, default=Path("/mnt/g/TraceLearn/Datasets_RAW"))
    ap.add_argument("--splits", default="train")
    a = ap.parse_args()
    return {"collect": collect, "report": report}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
