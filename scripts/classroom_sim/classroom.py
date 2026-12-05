"""Run the simulated classroom through the real backend, in submission order per student.

    # from the root of the checkout whose code is being run (its backend, model and defaults):
    python3 <this repo>/scripts/classroom_sim/classroom.py NAME OUT.jsonl [--rules-only] [--limit=N] [--attempts=VERIFIED.json]

Each attempt in `verified.json` (written by `verify.py`) is submitted with
`SubmissionService.run_and_analyze` on a fresh SQLite database, with the checkout's own production
defaults. Only the database, the sandbox mode and synchronous diagnosis are set here, so that a run
of an older checkout scores what that checkout served. `--rules-only` sets MODEL_DIAGNOSIS=off.

One JSON line per attempt (decision, model evidence, rule evidence, state changes, hint, time),
then a last line with every student's final learner states. Linux/WSL only (the sandbox).
History: docs/6-nov.md section 18 (first run, 161 attempts); docs/CLASSROOM_SIM.md.
"""
import json
import os
import sys
import time
from pathlib import Path

name, out_path = sys.argv[1], sys.argv[2]
rules_only = "--rules-only" in sys.argv[3:]
HERE = Path(__file__).resolve().parent
db_file = f"/tmp/tl_classroom_{name}.db"
if os.path.exists(db_file):
    os.remove(db_file)
os.environ.update({"DATABASE_URL": f"sqlite:///{db_file}", "APP_ENV": "development", "SANDBOX_MODE": "none",
                   "MODEL_ASYNC": "false"})
if rules_only:
    os.environ["MODEL_DIAGNOSIS"] = "off"
sys.path.insert(0, os.getcwd())
from backend.app.config import settings  # noqa: E402
from backend.app.db.database import SessionLocal, init_db  # noqa: E402
from backend.app.db.models import EvidenceItem, LearnerState, LearnerStateHistory, Student  # noqa: E402
from backend.app.db.seed import run_seed  # noqa: E402
from backend.app.services.submission_service import SubmissionService  # noqa: E402

init_db()
db = SessionLocal()
run_seed(db)
db.commit()
src = next((x.split("=", 1)[1] for x in sys.argv[3:] if x.startswith("--attempts=")), HERE / "verified.json")
attempts = [a for a in json.load(open(src, encoding="utf8")) if a["verdict"] == "ok" and not a.get("excluded")]
limit = next((int(x.split("=", 1)[1]) for x in sys.argv[3:] if x.startswith("--limit=")), None)   # smoke runs
if limit:
    attempts = sorted(attempts, key=lambda a: (a["student"], a["seq"]))[:limit]
students = {}
svc = SubmissionService()
cfg = {k: getattr(settings, k, None) for k in ("model_diagnosis", "model_variant", "model_run_records", "model_fusion",
                                               "model_rule_mode", "m02_check", "model_async")}
with open(out_path, "w", encoding="utf8") as fh:
    fh.write(json.dumps({"run": name, "cwd": os.getcwd(), "settings": cfg}) + "\n")
    for a in sorted(attempts, key=lambda a: (a["student"], a["seq"])):
        if a["student"] not in students:
            s = Student(display_name=f"sim-{a['student']}", is_synthetic=True)
            db.add(s)
            db.commit()
            students[a["student"]] = s.id
        t = time.time()
        sub = svc.create_submission(db, students[a["student"]], a["problem"], a["code"], is_synthetic=True)
        res = svc.run_and_analyze(db, sub.id)
        ev = db.query(EvidenceItem).filter_by(submission_id=sub.id).all()
        model = [json.loads(e.details_json or "{}") | {"code": e.evidence_code, "mid": e.misconception_id}
                 for e in ev if e.source_type.value == "model"]
        m = model[0] if model else {}
        hist = db.query(LearnerStateHistory).filter_by(submission_id=sub.id).all()
        cur, his = res.get("current_only") or {}, res.get("history_aware") or {}
        fh.write(json.dumps({
            "student": a["student"], "seq": a["seq"], "problem": a["problem"], "label": a["label"],
            "max_jaccard_to_training": a.get("max_jaccard_to_training"), "status": res.get("execution_status"),
            "current": cur.get("primary_misconception"), "current_conf": cur.get("primary_confidence"),
            "history": his.get("primary_misconception"), "review": his.get("requires_teacher_review"),
            "hint": (res.get("hint") or {}).get("text"),
            "model_code": m.get("code"), "model_mid": m.get("mid"), "model_top": m.get("top_label"),
            "model_p": m.get("top_probability"), "model_abstained": m.get("abstained"),
            "decision_source": m.get("decision_source"), "classifier_label": m.get("classifier_label"),
            "evidence": sorted({(e.evidence_code, e.direction.value, e.misconception_id)
                                for e in ev if e.source_type.value != "model"}, key=str),
            "state_changes": [(h.misconception_id, h.old_state.value, h.new_state.value) for h in hist],
            "seconds": round(time.time() - t, 1)}) + "\n")
        fh.flush()
    fh.write(json.dumps({"learner_states": {who: [(s.misconception_id, s.state.value, round(s.confidence, 2))
                                                  for s in db.query(LearnerState).filter_by(student_id=sid).all()]
                                            for who, sid in students.items()}}) + "\n")
print("done", name, len(attempts))
