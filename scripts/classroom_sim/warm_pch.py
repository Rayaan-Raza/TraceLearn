"""Warm the sandbox PCH cache for a checkout before a classroom run (docs/CLASSROOM_SIM.md, run notes).

    # from the checkout root, in the same WSL session as the run (/tmp is wiped when WSL restarts):
    python3 <this repo>/scripts/classroom_sim/warm_pch.py VERIFIED.json [N]

Checkouts older than the sandbox_runner/pch.py fix try to build <bits/stdc++.h>.gch inside the
run-record worker, under a 64 MB file-size cap: the compiler is killed every time, and on WSL each
kill leaves a ~300 MB crash dump on the Windows drive. Running N failing attempts once with the
sandbox limits off builds the PCH for every flag set the worker uses; diagnoses are not recorded.
"""
import json
import os
import sys

verified, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8
db_file = "/tmp/tl_prebuild_pch.db"
if os.path.exists(db_file):
    os.remove(db_file)
os.environ.update({"DATABASE_URL": f"sqlite:///{db_file}", "APP_ENV": "development", "SANDBOX_MODE": "none",
                   "MODEL_ASYNC": "false"})
sys.path.insert(0, os.getcwd())
import backend.app.execution.sandbox as S  # noqa: E402

S._prlimit_path = lambda: None
S._limits = lambda *a, **k: (lambda: None)

from backend.app.db.database import SessionLocal, init_db  # noqa: E402
from backend.app.db.models import Student  # noqa: E402
from backend.app.db.seed import run_seed  # noqa: E402
from backend.app.services.submission_service import SubmissionService  # noqa: E402

init_db()
db = SessionLocal()
run_seed(db)
db.commit()
attempts = [a for a in json.load(open(verified, encoding="utf8")) if a["verdict"] == "ok" and a["label"] != "CORRECT"]
# The PCH is only built for a program that includes <bits/stdc++.h>: use those first.
attempts.sort(key=lambda a: "bits/stdc++.h" not in a["code"])
seen, pick = set(), []
for a in attempts:  # one failing attempt per problem, up to n
    if a["problem"] not in seen:
        seen.add(a["problem"])
        pick.append(a)
s = Student(display_name="sim-pch", is_synthetic=True)
db.add(s)
db.commit()
svc = SubmissionService()
for a in pick[:n]:
    sub = svc.create_submission(db, s.id, a["problem"], a["code"], is_synthetic=True)
    svc.run_and_analyze(db, sub.id)
    print("warmed", a["problem"], flush=True)
os.remove(db_file)
