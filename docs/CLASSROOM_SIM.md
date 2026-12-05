# Simulated classroom (2026-12-05)

Agent-written "students" submit C++ programs to the bank problems, one attempt after another,
through the real backend (`SubmissionService.run_and_analyze`). Every diagnosis, hint and learner
state comes from production code with its production defaults. This checks that the whole
pipeline works: run records, model, rules, fusion, learner memory and hints.

**What it is not.** It is not an accuracy estimate. The programs and labels come from author
agents writing bank-style code, close to bank benchmark v2. On real held-out student code the
served model is right about 9 times in 10 when it names a bug, but finds only about 4 in 10
(`docs/MODEL_LOG.md`, 2026-12-05). Agents only *write* programs. Misconceptions are still
predicted only by the rules and the trained classifier.

Files: `scripts/classroom_sim/`.

| File | What it does |
|---|---|
| `student_<name>.json` | One student's attempts in order: problem, intended label, a note, code, and a fix |
| `generators/` | The scripts that wrote them (provenance; seven students) |
| `verify.py` | Runs every attempt on the bank's full tests: a bug must fail and its fix must pass; a correct program must pass. Also measures similarity to training programs. Writes `verified.json` |
| `classroom.py` | Runs `verified.json` through a checkout's backend, in order per student, on a fresh database |
| `score.py` | Compares runs on the attempts they share |
| `student_view.py` | What a new student agent may see: statement, formats, constraints, examples, visible tests |

## Step 1: replay the November classroom, before against after

The classroom of `docs/6-nov.md` section 18 (seven students, 177 attempts) was lost with a
temporary folder. It was rebuilt by replaying the original sessions' file writes.
`verify.py` reproduces its similarity profile exactly (median 0.41; 18 attempts at 0.8 or above).
**174 of 177** attempts now pass verification, against 161 in November: the bank's tests have
improved since, and they now catch, for example, the CP09 overflow bugs.

The 174 attempts:

| Label | Attempts |
|---|---:|
| Named misconceptions | 92 |
| OTHER_ERROR | 37 |
| Correct | 45 |

Three runs on the same attempts, each with its checkout's own defaults:

| Run | Code | Rule mode | M02 check | WRONG_LOOP_DIR rule |
|---|---|---|---|---|
| `before` | base `e344590`, the served system before 2026-12-05 | override | off | needs fix_all |
| `after` | `feat/split-other-error` | fallback | output | widened |
| `rules` | `after`, with `MODEL_DIAGNOSIS=off` | — | output | — |

Model 8860b506 in all of them.

```
git worktree add --detach ../tl-before e344590
sh scripts/classroom_sim/replay.sh ../tl-before . ../classroom_runs   # WSL; about 2-3 hours
python scripts/classroom_sim/score.py <run dir> before after rules --out reports/classroom_replay.md
```

**What to read:**
- **Right name on named bugs** and **precision of named calls**.
- **False accusations** on OTHER failures and on correct programs.
- **Learner memory:**
  - real misconceptions tracked;
  - false entries;
  - repeated misconceptions marked PERSISTENT.
- **The attempts whose diagnosis changed**, and who decided them.
- **The targets of 2026-12-05.** In November, WRONG_LOOP_DIR was right on 1 of 6, and 9 of 35
  OTHER failures were named, mostly as M02/M03. Both should improve.

## Step 2: a fresh cohort of student agents (planned, after step 1)

The 174 attempts were looked at while the system was developed, so a new cohort gives an
unbiased view.

1. **Authors.** Six new author agents, each a different student:
   - persona: a beginner, a careless strong student, one who learned another language first,
     and so on;
   - 25 attempts each on the bank problems, in order;
   - each gets only `problems_student_view.json`, the misconception definitions
     (`ANNOTATION_GUIDELINE.md` and `docs/TAXONOMY.md`) and a target mix;
   - no training data, no generators, no classifier output, no repair operators, and none of
     this document's results.
2. **Mix per student:**
   - about 13 attempts with a named misconception, about 5 other failures and about 7 correct
     programs;
   - every class appears in the cohort, with at least 4 attempts per class. WRONG_LOOP_DIR,
     MISSING_BASE_CASE, M02 and M03 are included;
   - one or two misconceptions repeat on two or more problems (to test PERSISTENT), and one is
     fixed later (to test RESOLVED).

   Each attempt records the intended label, a one-line note and a fixed version.
3. **Gate.** `verify.py`: a bug fails, its fix passes, and a correct program passes.
4. **Blind label check.** A second agent labels each failing attempt from the code and its fix
   alone. Attempts where the two disagree are dropped. A class under 0.8 agreed precision is
   reported but not scored. This is the same check as the bank v2 and two-bug lanes.
5. **Freeze.** The sha256 of the verified attempts is written here before any run.
6. **Run once** through `before` and `after`, scored with `score.py`, and reported here. Nothing
   is tuned on the result. A change it suggests is checked on bank v2 and the real-row guard
   (EVAL_PROTOCOL section 5), not on this cohort.

## Results

Pending. The first replay (2026-12-05) stopped after about 30 of 174 attempts per run, when WSL shut down. A run cannot resume part-way, because learner memory depends on submission order. It has to be rerun in full.
