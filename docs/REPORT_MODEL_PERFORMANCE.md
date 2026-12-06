# Misconception model: per-class performance, class imbalance, and how a prediction is made

Written 2026-12-06 for the project report. Served system: XGBoost `execution` model `8860b506`
(`plain_reg` profile), runtime `MODEL_RULE_MODE=fallback`, `M02_CHECK=output`, fusion
`model_first`. Sources for every number are listed at the end.

No language model takes part in a prediction. Agents were used only to write student-style
programs and to label data. The prediction itself is made by an XGBoost classifier, with
program-analysis rules as a fallback.

## 1. How performance is measured

We measure on three test sets, and each answers a different question:

| Test set | What it is | What it tells us |
|---|---|---|
| **Held-out real code** | 662 real student programs (PROGPedia, CodeStream, CodeNet) on 22 problems that were never used in training | how the model does on code from outside our course |
| **Bank benchmark v2** | 326 buggy programs on 39 of our own bank problems, none of them a training row; 184 of them contain two bugs | how it does on the problems our students actually attempt |
| **Simulated classroom** | 150 attempts by six agent-written "students" (78 buggy, 30 failing for other reasons, 42 correct), sent through the real backend | whether the whole system, learner memory included, behaves sensibly end to end |

Some caveats apply to all three sets:
- Every figure is agreement with recorded labels, not independently established truth.
- The held-out set has been scored many times during development, so read its figures as
  estimates.
- One problem supplies 42% of the held-out rows. That is why we also report a problem-weighted
  macro-F1, which counts every problem once.
- The classroom is agent-written. It checks behaviour; it is not an accuracy estimate.

## 2. Per-class results

### 2.1 Held-out real code (served system, 662 programs)

| Class | Programs | Named | Correct | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| LOOP_BOUNDARY | 15 | 13 | 12 | 0.92 | 0.80 | **0.86** |
| ASSIGN_VS_COMPARE | 3 | 3 | 3 | 1.00 | 1.00 | **1.00** |
| ARRAY_BOUNDS | 96 | 55 | 53 | 0.96 | 0.55 | 0.70 |
| INT_OVERFLOW | 9 | 7 | 5 | 0.71 | 0.56 | 0.63 |
| UNINITIALIZED_VAR | 16 | 8 | 5 | 0.63 | 0.31 | 0.42 |
| STALE_EXIT | 4 | 2 | 1 | 0.50 | 0.25 | 0.33 |
| OFF_BY_ONE | 35 | 4 | 4 | 1.00 | 0.11 | *0.21* |
| RANGE_CHECK | 24 | 3 | 2 | 0.67 | 0.08 | *0.15* |
| OTHER_ERROR | 460 | 518 | 431 | 0.83 | 0.94 | 0.88 |

**Overall:**

| Measure | Value |
|---|---|
| Precision when it names a misconception | **0.89** (85 of 95) |
| Recall over all misconceptions | 0.42 (85 of 202) |
| False alarms on OTHER_ERROR programs | 1.1% (5 of 460) |
| Abstains (UNCERTAIN) | 7.7% |
| Problem-weighted macro-F1 | **0.68** (always answering OTHER_ERROR scores 0.47) |

MISSING_BASE_CASE and WRONG_LOOP_DIR do not appear in this set: real students in our sources
almost never make these two bugs. ASSIGN_VS_COMPARE (3 programs) and STALE_EXIT (4) are too rare
here to rank. Their confidence intervals run from about 0.1 to 1.0.

### 2.2 Bank benchmark v2 (our own problems, served system, 326 programs)

| Class | Programs | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| WRONG_LOOP_DIR | 11 | 1.00 | 1.00 | **1.00** |
| M03_MISSING_RETURN (rules) | 20 | 1.00 | 1.00 | **1.00** |
| ASSIGN_VS_COMPARE | 32 | 0.94 | 1.00 | **0.97** |
| LOOP_BOUNDARY | 47 | 0.94 | 0.98 | **0.96** |
| UNINITIALIZED_VAR | 18 | 0.94 | 0.94 | **0.94** |
| STALE_EXIT | 32 | 0.88 | 0.88 | 0.88 |
| RANGE_CHECK | 19 | 0.84 | 0.84 | 0.84 |
| ARRAY_BOUNDS | 15 | 0.64 | 0.60 | 0.62 |
| M02_INDEX_VALUE (rules) | 23 | 0.43 | 0.39 | *0.41* |
| OFF_BY_ONE | 27 | 0.14 | 0.04 | *0.06* |
| OTHER_ERROR | 80 | 0.81 | 0.55 | 0.66 |
| MISSING_BASE_CASE, INT_OVERFLOW | 1 each | | | too few to score |

**Overall:**
- Problem-weighted macro-F1 is **0.79**.
- Precision when it names a class is 0.84.
- On the 59 single-edit template programs it is right 95% of the time. On the 184 two-bug
  programs the figure is 63%.

When each program's solution style is held out of training, the macro-F1 is 0.80. That run
retrains the model and uses today's data. Per-class F1 in that run:

| Class | F1 |
|---|---:|
| UNINITIALIZED_VAR | 0.97 |
| RANGE_CHECK | 0.84 |
| STALE_EXIT | 0.68 |
| ARRAY_BOUNDS | 0.50 |
| OFF_BY_ONE | 0.50 |
| M02 | 0.28 |

### 2.3 Simulated classroom (150 attempts, served settings)

| Class | Buggy attempts | Named correctly |
|---|---:|---:|
| ASSIGN_VS_COMPARE, LOOP_BOUNDARY, STALE_EXIT, UNINITIALIZED_VAR | 6 each | 6 of 6 each |
| INT_OVERFLOW | 7 | 7 |
| RANGE_CHECK | 8 | 8 |
| M03_MISSING_RETURN | 6 | 5 |
| OFF_BY_ONE | 7 | 4 |
| WRONG_LOOP_DIR | 6 | 3 |
| ARRAY_BOUNDS | 6 | 1 |
| MISSING_BASE_CASE | 7 | 1 (see note) |
| M02_INDEX_VALUE | 7 | 0 |

**Overall:**
- It names the right misconception on 53 of 78 buggy attempts, and is right on 74% of the calls
  it makes.
- It never accuses a correct program (0 of 42).
- It accuses 9 of the 30 programs that fail for other reasons, 5 of them as M03.

Note on MISSING_BASE_CASE: these figures were recorded before the 2026-12-06 fix (section 5,
step 5). After the fix, three of the six missed attempts were resubmitted and are now named
MISSING_BASE_CASE. The cohort has not been rescored as a whole.

## 3. Why some classes are strong

The strong classes have one thing in common: the bug leaves a trace that belongs to that class
alone, and the trace looks the same on every problem.

- **LOOP_BOUNDARY** (real 0.86, bank 0.96, classroom 6/6). The run record tries small single
  edits and records which ones fix the program. Changing `<=` to `<` in a loop condition, or the
  reverse, is a very specific repair. When that edit alone makes the failing test pass, the
  evidence is strong whatever the problem. Its per-class bar (0.20) lets the model name it even
  when OTHER_ERROR is slightly more probable.
- **ASSIGN_VS_COMPARE** (real 3/3, bank 0.97, classroom 6/6). `if (x = 5)` triggers a g++ warning
  (`-Wparentheses`). The `semantics.*` features also detect `=` inside a condition directly, and the
  repair "turn `=` into `==`" passes the tests. Three independent signals agree.
- **UNINITIALIZED_VAR** (bank 0.94-0.97, classroom 6/6). Reading an uninitialised variable makes
  the output change between runs (`repair.uninit_differs`), and compiler warnings and the
  initialise-it repair back this up.
- **ARRAY_BOUNDS precision** (real 0.96). AddressSanitizer reports an out-of-bounds access
  directly, so when the model names this class it is nearly always right.
- **WRONG_LOOP_DIR and M03_MISSING_RETURN** (bank 1.00). Rules decide these classes, not the
  classifier. WRONG_LOOP_DIR fires only when reversing the loop fixes the failing test without
  breaking a passing one. M03 has a compiler warning (`-Wreturn-type`) and its own diagnostic
  tests.
- **INT_OVERFLOW** (classroom 7/7). UndefinedBehaviorSanitizer reports signed overflow, and the
  "widen to `long long`" repair confirms it.

## 4. Why some classes are weak

- **OFF_BY_ONE** (real recall 0.11, bank 0.06, classroom 4/7). This is the weakest class, for
  three reasons:
  - **No trace of its own.** The program prints a number that is one too big or too small, which
    is what a LOOP_BOUNDARY bug, a wrong formula or a misread problem also do. A "±1" repair
    makes many unrelated bugs pass a single test, so the model learned not to trust it.
  - **The class boundary is fuzzy even for people.** In the blind review, 3 of 20 OFF_BY_ONE
    decoys were read as LOOP_BOUNDARY or ARRAY_BOUNDS by the annotators.
  - **The model prefers silence to a wrong accusation.** When it names OFF_BY_ONE on real code it
    is right (4 of 4), but it rarely does. No per-class bar for OFF_BY_ONE passed the tuning
    checks. On the bank most OFF_BY_ONE programs also carry a second bug, which hides the
    off-by-one signal.
- **RANGE_CHECK on real code** (recall 0.08, but 0.84 on the bank). In real code a range-check bug
  usually means a wrong constant or a missing condition from the problem statement. The program
  prints a wrong answer like any OTHER_ERROR. On the bank the bugs are closer to what the narrow
  repair targets (`x >= 1 || x <= 10`), so a rule can prove them. Generated RANGE_CHECK mutants
  were removed from training: with them, precision on real code fell to 0.31 and false alarms
  rose to 3.9%.
- **M02_INDEX_VALUE** (bank 0.41, classroom 0/7). The classifier has no class for M02; only rules
  name it.
  - On "find the first position" problems, printing the index where the value was expected (or
    the reverse) gives output that looks like a STALE_EXIT bug. The model confidently names
    STALE_EXIT, and its named answer wins.
  - A diagnostic test alone is not enough evidence: it was right on only 12 of 35 programs. So
    M02 is now named only when the output shows an actual index/value swap. That cut false
    alarms, but it leaves M02 recall low.
- **ARRAY_BOUNDS recall** (real 0.55, bank 0.62, classroom 1/6). The sanitizer sees only accesses
  that leave valid memory. An access one element too far that lands on another variable, or that
  the tests never reach, gives a plain wrong answer with no report. The model then has nothing
  that points to arrays.
- **UNINITIALIZED_VAR and STALE_EXIT on real code** (F1 0.42 and 0.33). These rows are few (16 and
  4). Outside code also often hides the effect: a variable that happens to be zero on the test
  machine gives the same output on every run.

## 5. How we dealt with the class imbalance

### 5.1 The problem

| Data | Largest class | Smallest class | Ratio |
|---|---|---|---:|
| Revert-point model (2026-11-09), 1,349 training rows | OTHER_ERROR, 741 rows (more than half) | WRONG_LOOP_DIR, 11 rows | 67 : 1 |
| Real student rows only | OTHER_ERROR, 812 | MISSING_BASE_CASE, 2; WRONG_LOOP_DIR, 1 | up to 812 : 1 |

### 5.2 What did not work

Changing how often the classes appear, without adding new information, did not help. Every one
of these improved the training-side scores and then failed on unseen code:

| Attempt | What happened on unseen code |
|---|---|
| Class weights (sqrt and full) | Rare classes were named more often but less precisely. One model with sqrt weights flagged 31% of OTHER programs on two held-out problems, against 3% for the baseline. |
| Oversampling or capping with prior correction | Failed held-out. |
| Real-row augmentation | +0.017 out of fold, then failed held-out. |
| Generated mutants for rare classes (CodeNet RANGE_CHECK mutants) | Taught patterns that real code does not share. |

### 5.3 What the served system does

Five measures, together:

1. **More realistic rows for the rare classes.** Bank problems were solved in four beginner
   solution styles. One verified bug per class was injected into each, and every injected bug was
   checked by running the bank tests: 587 bank rows. We added labelled CodeNet failures and
   mutants, without the RANGE_CHECK mutants. The served training mix:

   | Class | Rows |
   |---|---:|
   | OTHER_ERROR | 1,249 |
   | OFF_BY_ONE | 228 |
   | LOOP_BOUNDARY | 167 |
   | RANGE_CHECK | 130 |
   | ARRAY_BOUNDS | 123 |
   | STALE_EXIT | 119 |
   | UNINITIALIZED_VAR | 119 |
   | ASSIGN_VS_COMPARE | 119 |
   | INT_OVERFLOW | 108 |
   | WRONG_LOOP_DIR | 74 |
   | MISSING_BASE_CASE | 39 |

   OTHER_ERROR went from more than half of the rows to under half. The worst ratio went from 67:1
   to 32:1.
2. **Per-class decision bars instead of one global threshold.** A class is named when its own
   probability clears its own bar, even if OTHER_ERROR is more probable:

   | Class | Bar |
   |---|---:|
   | ARRAY_BOUNDS | 0.50 |
   | INT_OVERFLOW | 0.20 |
   | LOOP_BOUNDARY | 0.20 |
   | UNINITIALIZED_VAR | 0.55 |

   The bars were fitted on out-of-fold predictions over the training problems only. A bar was
   kept only if it held precision and did not lower macro-F1.
3. **Problem-independent evidence.** The `repair.*` features record, for each class, which single
   small edits make the failing test pass. "Changing `<=` to `<` fixes it" means the same on every
   problem, so a rare class does not need many examples of its own to be recognised.
4. **Rule-only classes for the two classes with almost no real data.** The classifier does not
   name MISSING_BASE_CASE and WRONG_LOOP_DIR: their probability is folded into OTHER_ERROR.
   Execution-checked rules decide them instead:
   - MISSING_BASE_CASE: an endless-recursion warning, or the base-case repair fixing a program that
     crashed or timed out;
   - WRONG_LOOP_DIR: the loop-reversal repair.

   On the bank these rules score 11/11 for WRONG_LOOP_DIR, and they are right on 397 of 408 fires
   on the training data.
5. **A regularised model** (`plain_reg`: depth 4, strong L2, subsampling). The unregularised
   model fitted the training rows at macro-F1 0.99 but scored 0.48 out of fold, which is
   memorising rather than learning. The regularised model fits at 0.80 and scores 0.53.

### 5.4 The balanced dataset (2026-12-04)

We then built a dataset in which OTHER_ERROR is at most 4.69 times any class, down from 812. It
adds:
- 3,124 execution-verified real fix pairs: buggy and fixed versions of real programs, labelled by
  the student's own fix;
- 349 generated buggy/fine pairs for MISSING_BASE_CASE and WRONG_LOOP_DIR.

The generated pairs were blind-reviewed by two annotators who agreed on 60 of 60, with label
precision 0.95 and 1.00.

The best model trained on it uses logit adjustment back to the course's class mix. It was level
with the current model, not better:
- out of fold: −0.008, with an interval of −0.087 to +0.010;
- on the bank benchmark: macro-F1 0.963 against 0.964.

Under our evaluation protocol a candidate with no gain is not served, so the served model is still
`8860b506`. The balanced dataset is kept for future training. The lesson matches section 5.2:
outside fix pairs change the class mix, but they do not bring the in-course information that the
rare classes need.

## 6. How a prediction is made now

```
student submits ──► tests run in the sandbox ──► student sees test results at once
   │
   ├─ passes every test? ──► no misconception, the model is not called
   │
   ├─ 1. run record: compile with sanitizers and warnings, run the tests, try single
   │     small edits for each class and record which edits fix the failing test
   │     ──► 187 features (code shape, code patterns, compiler warnings, test and
   │          sanitizer evidence, repair evidence)
   │
   ├─ 2. class rules for the two rule-only classes decide first
   │     (MISSING_BASE_CASE, WRONG_LOOP_DIR): the model cannot name them
   │
   ├─ 3. XGBoost classifier
   │     • abstains if more than 25% of features are missing
   │     • names a class whose probability clears 0.63, or the class's own bar
   │     • otherwise OTHER_ERROR
   │
   ├─ 4. only if the model abstains or says OTHER_ERROR: repair rules
   │     • exactly one class's repair passes every test ──► that class
   │     • else exactly one narrow repair does ──► that class
   │
   ├─ 5. fusion (model first)
   │     • model names a class ──► that is the diagnosis
   │     • model says OTHER_ERROR ──► UNCERTAIN + teacher review, unless
   │          – the rules found M02/M03 (no model class), or
   │          – the rules found MISSING_BASE_CASE / WRONG_LOOP_DIR and that
   │            class's diagnostic test crashed or timed out
   │     • model abstains ──► weighted vote of the rule evidence
   │
   └─ 6. learner state update (NEW, PERSISTENT, IMPROVING, RESOLVED, RECURRED,
         REQUIRES_TEACHER_REVIEW); an UNCERTAIN diagnosis changes nothing
```

Three design choices follow from the results above:

- **Precision over recall.** A wrong accusation teaches the student something false and pollutes
  the learner memory. So the system says UNCERTAIN, and asks for teacher review, rather than
  guess. This is why precision is about 0.9 on real code while recall is about 0.4.
- **Model first, rules as fallback.** The classifier's named answer is not overruled. Rules speak
  only where the model has no class (M02, M03, and the two rule-only classes) or where it has
  nothing to say. Compared with rules alone in the classroom, this raises correct names from 34 to
  53 of 78 and precision from 0.56 to 0.74.
- **Every named class comes with a reason.** That reason is a sanitizer report, a compiler
  warning, a repair that fixes the program, or a probability above a bar fitted on training
  data. A teacher can check it.

## Sources

| Figure | File |
|---|---|
| Held-out real code | `data/misconception_dataset/reports/heldout_compare_wld_fallback.json` (run `wld_fallback`, full runtime) and `heldout_eval.md` |
| Bank benchmark v2 | `scripts/eval_bank_benchmark.py score --v2`, run 2026-12-06 with the served model; style-held-out figures from `--hold-out-styles --retrain-rest` the same day |
| Classroom | `reports/classroom_cohort2.md`; method in `docs/CLASSROOM_SIM.md` |
| Imbalance history | `docs/MODEL_LOG.md` (2026-11-09, 11-14, 11-15, 12-04), `docs/CLASS_BALANCE_RESEARCH.md` sections 1 and 12, `data/misconception_dataset/reports/class_balance.md` |
| Pipeline | `docs/MODEL_GUIDE.md` section 3, `backend/app/diagnosis/xgb_classifier.py`, `backend/app/diagnosis/confidence.py` |
