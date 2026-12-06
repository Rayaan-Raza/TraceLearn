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
sh scripts/classroom_sim/replay.sh ../tl-before . ../classroom_runs   # WSL; about 1.5 hours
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

## Step 2: a fresh cohort of student agents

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

### How the cohort was built (2026-12-05)

Files are in `scripts/classroom_sim/cohort2/`.

**Authors.** Each author agent worked in a folder outside the repository. The folder held only:
- the student view of the 40 problems;
- the labels table (`LABELS.md`, the label and meaning columns of `docs/TAXONOMY.md`, without
  the model columns);
- `ANNOTATION_GUIDELINE.md`;
- a checker that runs **visible** tests only.

Each was told to read nothing else.

| Student | Persona | Repeated misconception (×3, then shown learned) |
|---|---|---|
| aisha | complete beginner | OFF_BY_ONE |
| bruno | strong but careless | STALE_EXIT |
| chen | learned Python first | INT_OVERFLOW |
| dara | finds recursion confusing | MISSING_BASE_CASE |
| emil | reuses earlier solutions too closely | M02_INDEX_VALUE |
| farah | careful, but gets conditions and bounds subtly wrong | RANGE_CHECK |

Each student wrote 25 attempts: 13 named, 5 OTHER and 7 CORRECT. Each student's named quota covers
seven classes, so the cohort has 6-8 attempts for every class.

**Gate.** The first gate rejected 6 of 150 attempts as "bug passes every test":
- five ARRAY_BOUNDS attempts used a fixed array too small for n = 100000, but the bank's hidden
  tests never use n that large;
- one OTHER attempt failed only on negative odd input, which the tests do not include.

The authors replaced only those six attempts with bugs that fail a visible test. The second gate
passed all 150.

**Blind label check** (`blind_check.py`). A fresh agent labelled the 108 failing attempts. It saw
only the code, the fix and the problem, shuffled, with no label, note, student or order. It agreed
with the authors on **108/108**, and every class was 1.00.
- No comment hints at the mistake. Three comments contain the word "range", all harmless.
- So the agreement means the programs are clean single-mistake programs. They are easier to label
  than real student code. It does not mean the labels are beyond question.
- No attempt was dropped.

**The cohort:** 150 attempts.
- **Named:** 78. The classes: RANGE_CHECK 8; INT_OVERFLOW, OFF_BY_ONE, MISSING_BASE_CASE and M02 7
  each; the other seven classes 6 each.
- **OTHER_ERROR:** 30.
- **CORRECT:** 42.
- **Similarity to training:** median 0.39 (max Jaccard to a training program); 12 attempts are
  at 0.8 or above.

**Freeze.** sha256, computed before the run started (`cohort2/FROZEN.sha256`):

```
0f31f61ca6f291621bb68c30c7934d69cbe00e4a54e1d4865ccf33113e39bb36  verified.json
e8b2308478c9f1e23a27efbdb5d2599003c12041562f7ec95a589b949c2ee72b  student_aisha.json
edf46cbaaadaba0ab186c6f67b88a1cb73e236bde06de8ddf12ec3909bb65ef5  student_bruno.json
4c9ff248934bb7f20ceb6cb89d7f075ce83853a520fcdbb17dc5310abef1acb9  student_chen.json
3db26fd147591d65e66e2a0464f6319a7d7f71d4c7615149df0dafc7fab52dab  student_dara.json
1e13fb4e567902ee311c9a97c092731065d3b03c28ba2b6f3b668bcd3eb6522e  student_emil.json
c0068fd6ee1f526327dd391d0cc3d99f9c5042200bfea5cac75c044238c8990d  student_farah.json
```

Provenance:
- `cohort2/authoring/` holds the authors' and the blind labeller's briefs, the labels table and the
  visible-test checker;
- `cohort2/generators/` holds the scripts the authors wrote their files with. They may predate the
  six gate replacements: the `student_*.json` files are the record;
- `cohort2/blind_items.json`, `blind_labels.json` and `blind_key.json` hold the blind check.

Run once:

```
sh scripts/classroom_sim/replay.sh ../tl-before . ../classroom_runs_cohort2 \
   --attempts=$PWD/scripts/classroom_sim/cohort2/verified.json
```

## Results (step 1, 2026-12-05)

All three runs finished all 174 attempts. Full tables: `reports/classroom_replay.md`. These are
agreement with the author agents' labels on agent-written programs, not accuracy.

| Run | Right name on bugs | Precision of named calls | Accuses an OTHER failure | Accuses a correct program |
|---|---:|---:|---:|---:|
| before | 76/92 = 0.83 | 76/100 = 0.76 | 13/37 | 0/45 |
| **after** | **76/92 = 0.83** | **76/93 = 0.82** | **8/37** | 0/45 |
| rules only | 34/92 = 0.37 | 34/76 = 0.45 | 18/37 | 0/45 |

The same holds without the 18 attempts within 0.8 similarity of a training program (10 of them
bugs): after 67/82 right, precision 0.81; before 67/82, 0.74.

**What changed, before to after.** The same bugs are named right, and five fewer OTHER failures are
blamed on a misconception. 14 attempts changed:
- **6 now right:** OTHER failures that before named (M02 twice, RANGE_CHECK twice, LOOP_BOUNDARY,
  MISSING_BASE_CASE) are now UNCERTAIN.
- **1 now wrong:** an OTHER failure on CP25 is now named RANGE_CHECK.
- **7 wrong either way:**
  - the M02 bug on CP08, for four students, moves from OFF_BY_ONE to STALE_EXIT;
  - two OFF_BY_ONE bugs (CP13, CP11) go from a wrong name to UNCERTAIN;
  - one OFF_BY_ONE on CP22 moves from LOOP_BOUNDARY to ARRAY_BOUNDS.

The model decided all 14 of them.

**Learner memory.** Both runs track 54 of the 58 real misconceptions. After marks fewer repeated
misconceptions PERSISTENT (10/19 against 13/19), but each of the three it loses was built on a wrong
call in before:
- ravi's M02 and sam's MISSING_BASE_CASE became PERSISTENT only when an OTHER failure was blamed on them;
- lina's OFF_BY_ONE was first entered from an M02 bug named OFF_BY_ONE.

After has two more false entries (8 against 6): the CP08 M02 bugs named STALE_EXIT.

**Against the targets of 2026-12-05:**
- **OTHER failures named:** 13/37 before, 8/37 after (November: 9/35).
- **WRONG_LOOP_DIR:** 4/6 in both runs (November: 1/6).
  - All four hits are on CP11, decided by the narrow repair check.
  - The two misses (CP21, CP37) are UNCERTAIN in both runs: the widened class rule does not fire
    on them.
- **M02 is the weak class:** 3/7 in both runs. Its CP08 bugs are now named STALE_EXIT, which is the
  next thing to look at.

**Model against rules.** Rules alone name 34 of 92 bugs right and blame 18 of 37 OTHER failures. The
execution path (model and repair checks, both off in this run) is needed for INT_OVERFLOW,
OFF_BY_ONE, UNINITIALIZED_VAR and WRONG_LOOP_DIR (0 right with rules alone). The rules are better only on MISSING_BASE_CASE (4/5 against 2/5) and ARRAY_BOUNDS (1/1).

**Time.** Median 11.5 s per submission with the model, 1.4 s with rules alone. Both systems take
the same time.

### Run notes

The first two attempts died part-way, at about 30 and about 108 attempts, because the C: drive
filled up. The cause was a sandbox bug.
- **The bug.** The run-record worker runs under a 64 MB file-size limit, and on each submission it
  tried to build the precompiled `<bits/stdc++.h>` (100-120 MB). The compiler was killed by SIGXFSZ
  every time. Results were unaffected, because the compile falls back to the plain header, but
  submissions were slower. Under WSL, every kill also left a ~300 MB crash dump in
  `%LOCALAPPDATA%\Temp\wsl-crashes`.
- **The fix.** `sandbox_runner/pch.py` no longer builds a PCH under a file-size limit below 512 MB;
  a PCH built elsewhere is still used.
- **This run.** The two checkouts under test were left as they were. Instead, the PCH cache was
  warmed before the run, by running a few attempts with the limits off in the same WSL session.
  This changes speed only.

On Windows, keep the laptop on power. Standby pauses WSL, and on battery Windows can enter standby
even when sleep is blocked.

## Results (step 2, run once on 2026-12-05/06)

The frozen cohort was run once: 150 attempts in each of `before`, `after` and `rules`. Full tables:
`reports/classroom_cohort2.md`. These figures measure agreement with the author agents' labels.
The blind check confirmed the labels. They are not an accuracy estimate.

| Run | Right name on bugs | Precision of named calls | Accuses an OTHER failure | Accuses a correct program |
|---|---:|---:|---:|---:|
| before | 53/78 = 0.68 | 53/80 = 0.66 | 13/30 | 0/42 |
| **after** | **53/78 = 0.68** | **53/72 = 0.74** | **9/30** | 0/42 |
| rules only | 34/78 = 0.44 | 34/61 = 0.56 | 11/30 | 0/42 |

Without the 12 attempts within 0.8 similarity of a training program: before 47/71, precision
0.64; after 47/71, precision 0.71.

**The step 1 pattern holds on unseen students.**
- The same bugs are named right.
- Fewer OTHER failures are blamed.
- No correct program is accused.

11 attempts changed between before and after: 4 are now right, none is now wrong, and 7 are wrong
either way. The model decided all of them.

**The fresh cohort is harder than the November replay.** 0.68 of bugs are named right here,
against 0.83 there. That fits a cohort the system was never tuned on.

**Where it fails** (per class, after; rules only in brackets):

| Class | Right | What happens |
|---|---:|---|
| M02_INDEX_VALUE | 0/7 (0/7) | The three CP08 bugs are named STALE_EXIT, even by rules alone. On CP37/39/40 the result is UNCERTAIN |
| CPP_MISSING_BASE_CASE | 1/7 (**6/7**) | The classifier is confident these are OTHER_ERROR (0.81-0.95). The bank's base-case diagnostic names them when rules run alone, but neither system lets it override the model. Step 1 showed the same (2/5 against 4/5) |
| CPP_ARRAY_BOUNDS | 1/6 (1/6) | Unsized or too-small vectors are mostly UNCERTAIN; one is named M02 |
| CPP_WRONG_LOOP_DIR | 3/6 (0/6) | |
| CPP_OFF_BY_ONE | 4/7 (0/7) | |

Every other class is 5/6 or better: INT_OVERFLOW 7/7, UNINITIALIZED_VAR 6/6, RANGE_CHECK 8/8,
STALE_EXIT 6/6, LOOP_BOUNDARY 6/6, ASSIGN_VS_COMPARE 6/6, M03 5/6.

**False accusations in after (9).** Five are M03 on CP20/CP19 OTHER failures: a GCD returning the
wrong variable, and `true`/`false` printed for 1/0. On these the classifier says OTHER, and the M03
rule fallback names M03. The rest are M02 2, RANGE_CHECK 1 and OFF_BY_ONE 1.

**Learner memory.**
- Real misconceptions tracked: after 37/43, before 39/43.
- Repeated misconceptions marked PERSISTENT: after 14/29, before 17/29.

As in step 1, the difference comes from wrong calls in before. Before's M02 entries for bruno,
chen and emil came from M02 named on ARRAY_BOUNDS and OTHER attempts. Bruno's OFF_BY_ONE came from
an M02 bug named OFF_BY_ONE. After never names M02 right, so it never tracks it. False entries:
after 8, before 7, rules only 14.

**Time.** Median 11.8 s per submission (after), 12.3 s (before), 1.6 s (rules only).

**What this suggests.** None of this is tuned on the cohort; each change goes through bank v2 and
the real-row guard (EVAL_PROTOCOL section 5):
1. Let the bank's base-case diagnostic decide MISSING_BASE_CASE (a rule-only class) when the model
   says OTHER. **Done 2026-12-06** (MODEL_LOG); bank v2 is unchanged, and the cohort was not rerun.
2. Stop the M03 fallback from firing on any wrong return value in a function problem.
3. M02 on "first position" problems (CP08), which is named STALE_EXIT.

**Run note.** The PCH warm-up picked six attempts without `<bits/stdc++.h>`, so it built nothing.
The before checkout, which is older than the `pch.py` fix, crashed rebuilding the PCH on each
stdc++ attempt until the cache was warmed by hand during the run, at about 00:08. Results are
unchanged: a failed PCH falls back to the plain header. `warm_pch.py` now picks stdc++ programs
first.
