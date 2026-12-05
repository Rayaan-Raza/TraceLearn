"""Blind label check for a classroom cohort (docs/CLASSROOM_SIM.md, step 2.4).

    python scripts/classroom_sim/blind_check.py make COHORT_DIR OUT_DIR
        Writes OUT_DIR/blind_items.json: every verified failing attempt as {id, problem, code,
        fixed_code}, shuffled, with no label, note, student or order. A second agent labels them
        into OUT_DIR/blind_labels.json as {id: label}.
    python scripts/classroom_sim/blind_check.py compare COHORT_DIR OUT_DIR
        Marks each disagreement `"excluded": true` in COHORT_DIR/verified.json (classroom.py skips
        them) and prints agreement per author label. A class under 0.8 agreement is reported but
        not scored. CORRECT attempts pass tests and are not relabelled.
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

cmd, cohort, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
verified = json.load(open(cohort / "verified.json", encoding="utf8"))
key = lambda a: f'{a["student"]}-{a["seq"]}'  # noqa: E731
failing = [a for a in verified if a["verdict"] == "ok" and a["label"] != "CORRECT"]

if cmd == "make":
    ids = random.Random(20261205).sample(range(1000, 9999), len(failing))
    items = [{"id": f"x{i}", "problem": a["problem"], "code": a["code"], "fixed_code": a["fixed_code"]}
             for i, a in zip(ids, failing)]
    answer_key = {it["id"]: key(a) for it, a in zip(items, failing)}
    random.Random(7).shuffle(items)
    out.mkdir(parents=True, exist_ok=True)
    json.dump(items, open(out / "blind_items.json", "w", encoding="utf8"), indent=1)
    json.dump(answer_key, open(cohort / "blind_key.json", "w", encoding="utf8"), indent=1)
    print(len(items), "items written; key kept in", cohort / "blind_key.json")
elif cmd == "compare":
    ref = json.load(open(cohort / "blind_key.json", encoding="utf8"))
    got = json.load(open(out / "blind_labels.json", encoding="utf8"))
    blind = {ref[i]: lab for i, lab in got.items()}
    per, agree = Counter(), Counter()
    for a in verified:
        a.pop("excluded", None)
        if a["verdict"] == "ok" and a["label"] != "CORRECT":
            b = blind.get(key(a))
            a["blind_label"] = b
            per[a["label"]] += 1
            if b == a["label"]:
                agree[a["label"]] += 1
            else:
                a["excluded"] = True
    json.dump(verified, open(cohort / "verified.json", "w", encoding="utf8"), indent=1)
    total = sum(per.values())
    print(f"agreement {sum(agree.values())}/{total}")
    for c in sorted(per):
        r = agree[c] / per[c]
        print(f"  {c:<24} {agree[c]:>2}/{per[c]:<2} = {r:.2f}{'' if r >= 0.8 else '  (under 0.8: reported, not scored)'}")
    print("disagreements (author -> blind):", Counter((a["label"], a.get("blind_label")) for a in verified if a.get("excluded")).most_common())
