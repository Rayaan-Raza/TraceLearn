# Bank benchmark v2 (2026-12-04)

A harder, more realistic benchmark on the 40 bank problems (`data/cpp_diagnostics/problems.json`).
The owner made the bank problems this round's primary target (2026-12-04). This benchmark is the
target metric for the reference-guided features and the model-first runtime work.

    wsl python3 scripts/eval_bank_benchmark.py build --v2 --workers 6 --pairs-per-base 40 --per-problem 4
    wsl python3 scripts/eval_bank_benchmark.py records --v2 --workers 6          # resumable, about an hour
    wsl python3 scripts/eval_bank_benchmark.py review build --v2                 # blind sheets + key
    python scripts/eval_bank_benchmark.py review score --v2                      # reads review/agent_labels_bb2/
    wsl python3 scripts/eval_bank_benchmark.py score --v2 --hold-out-styles \
        --report data/misconception_dataset/reports/bank_benchmark_v2.md

Programs, records and review sheets live in `cache/bank_benchmark_v2/` (git-ignored, regenerable).
The reviewer labels (`review/agent_labels_bb2/`), the protocol (`review/BANK_V2_REVIEW_PROTOCOL.md`)
and the report are committed.

## Why

v1 (273 single-edit bugs, one clean operator edit per program) scores accuracy 0.948 and macro-F1
0.959 with the solution style held out, on the balanced data of `323982d`. It is saturated: a better
model has no room to show. v1 also uses the same operators that built the training rows of styles C/D.

## What v2 is

**Bases** (unchanged from v1):
- styles A and B (`student_specs_a.py`, `student_specs_b.py`) and each problem's reference solution;
- never styles C/D, which are training lanes (`tier0e`, `tier0f`, and the two-bug lane `tier0g`);
- comments stripped: the reference solutions carry a `// Target misconception: CPP-M0x` header that
  no student writes;
- 118 of 120 bases pass every bank test.

**Bugs.** Every program compiles, fails at least one bank test in the way its class needs
(`build_bank_synthetic.failure_fits`), and is not already a dataset row (`known_code`). There are
four sources (`scripts/bank_benchmark_v2.py`):

| Source | What it is | Label |
|---|---|---|
| `template` | the learned edit templates of real CodeNet student fixes (`learned_mutants.apply_templates`), at most 6 per class and base | the template's class |
| `two_bug` | two verified single edits of different classes in one program (operators and templates as components) | the class whose single-edit repair alone makes the first failing test pass; if neither or both do, OTHER_ERROR |
| `near_miss` | OTHER_ERROR bugs that look like a misconception: a wrong formula (an operator between two names, never `± 1`, never in a loop header or an index), output in the wrong order (two printed items, or two branch strings, swapped), a missing case (an `else if` branch, or an early print-and-return special case, outside any recursion) | OTHER_ERROR |
| `m02_m03` | value vs position (`M02_INDEX_VALUE`): `pos = i` ↔ `pos = v[i]`, `<< v[e]` ↔ `<< e`. Print vs return (`M03_MISSING_RETURN`): a non-recursive function whose caller uses its value prints the result and returns 0 (or also returns it). Plus the bank's own CPP-M02/M03 variant programs | the rule-only code |

The two-bug label needs no extra runs. Repairing edit 1 leaves the program with only edit 2,
whose statuses the single-edit run already has. The two-bug programs are where the model meets
interacting bugs; 60% of them come out OTHER_ERROR, because the first failure needs both bugs.

**Caps** (seed 20261204): at most 4 programs per class and problem, and 40 per class and source.
Student styles are taken before reference solutions. The bank variant programs are always kept.

## Build result

1,115 single-edit programs were run, and 1,191 two-bug combinations (922 verified). After the
caps, **366 programs on 39 problems**; 326 are scored after the review below.

| Class | template | two_bug | near_miss | m02_m03 | Total |
|---|---:|---:|---:|---:|---:|
| ARRAY_BOUNDS | | 15 | | | 15 |
| ASSIGN_VS_COMPARE | 13 | 19 | | | 32 |
| INT_OVERFLOW | 1 | | | | 1 |
| LOOP_BOUNDARY | 30 | 17 | | | 47 |
| MISSING_BASE_CASE | | 1 | | | 1 |
| OFF_BY_ONE | ~~40~~ (dropped, see review) | 27 | | | 27 |
| RANGE_CHECK | 15 | 4 | | | 19 |
| STALE_EXIT | | 32 | | | 32 |
| UNINITIALIZED_VAR | | 18 | | | 18 |
| WRONG_LOOP_DIR | | 11 | | | 11 |
| OTHER_ERROR | | 40 | 40 | | 80 |
| M02_INDEX_VALUE | | | | 23 | 23 |
| M03_MISSING_RETURN | | | | 20 | 20 |

INT_OVERFLOW and MISSING_BASE_CASE are nearly absent. Few bank solutions have the shape these
bugs need: 9 and 7 verified single edits in all. Their two-bug programs almost never fail the
first test on that bug (an overflow shows only on the large, late tests). v1 still covers both
classes.

## Blind label check

`review build --v2`: 20 programs per class, spread round-robin over the class's sources, and every
program for a class with fewer than 20. They are mixed with 20 real CodeNet fix pairs as decoys
(`cache/fix_pairs_codenet/accepted*.jsonl`, at most 4 per class), shuffled, 225 items in 9 shards.
Each item shows only:
- the problem title and its tests in run order (needed for the first-failing-test rule; the class
  is not shown);
- the edit back to the base (a unified diff);
- the buggy program.

Two agent reviewers, A and B, each labelled all 225 items alone under
`review/BANK_V2_REVIEW_PROTOCOL.md` (the agent protocol plus M02/M03 and the two-bug rule).

- **Agreement:** A = B on 215 of 225.
- **Decoys:** all 19 agreed decoys labelled with their verified class.

| Class | Agreed right / agreed | Precision | Keep |
|---|---:|---:|---|
| ARRAY_BOUNDS | 14/14 | 1.00 | yes |
| ASSIGN_VS_COMPARE | 20/20 | 1.00 | yes |
| INT_OVERFLOW | 1/1 | 1.00 | yes |
| LOOP_BOUNDARY | 18/18 | 1.00 | yes |
| MISSING_BASE_CASE | 1/1 | 1.00 | yes |
| OFF_BY_ONE | 11/18 | **0.61** | template source dropped |
| RANGE_CHECK | 18/18 | 1.00 | yes |
| STALE_EXIT | 19/19 | 1.00 | yes |
| UNINITIALIZED_VAR | 17/18 | 0.94 | yes |
| WRONG_LOOP_DIR | 9/9 | 1.00 | yes |
| OTHER_ERROR | 19/20 | 0.95 | yes |
| M02_INDEX_VALUE | 18/20 | 0.90 | yes |
| M03_MISSING_RETURN | 20/20 | 1.00 | yes |

**OFF_BY_ONE.**
- **Templates:** 4 of 10 agreed. Both reviewers read the learned OFF_BY_ONE templates, mostly a
  loop bound `i < n` → `i < n - 1`, as LOOP_BOUNDARY. The CodeNet fix pairs behind those
  templates were labelled OFF_BY_ONE, so the boundary between the two classes is drawn
  differently there.
- **Two-bug:** the OFF_BY_ONE programs pass (7/8 = 0.875).
- **Decision:** `review score` writes `dropped: [[CPP_OFF_BY_ONE, template]]` to
  `review/agent_labels_bb2/generator_precision.json`. `score --v2` leaves those 40 programs out.

## Scoring

`score --v2` runs every program through the live path. The run record (`build_run_record`) and
`code_features` are the same as for a real submission. Then the system decides in serving order:
- the rule stages, then the classifier with its threshold and bars (`_decision`, shared with v1);
- M02 and M03 have no model class, so for them the answer is the rule engine's diagnosis:
  `confidence.fuse_diagnosis` (model-first, as served) over three things:
  - the static evidence (`CppStaticAnalyzer`);
  - the bank's diagnostic test failures (`TestAnalyzer`'s records);
  - the model decision as its evidence record.
- Under model-first a rule-only code survives only when the classifier says OTHER_ERROR or
  abstains. On any other problem's program, an M02/M03 diagnosis counts as a false alarm.

Reported:
- per class: precision, recall, F1, and F1 with each problem weighted once;
- problem-weighted macro-F1 (each program weighs 1 / programs of its problem, so no problem
  dominates);
- precision when the system names a class, false alarm on OTHER_ERROR, abstention, and accuracy
  per source.

`--hold-out-styles` retrains the execution model without the bank training rows of style A (then B)
and scores that style's programs, as v1 does (the retraining is the same function, `_held_out_probs`).
Programs on the reference solutions and the bank variants are scored by the served model: no
training row was built from them.

Options added on 2026-12-04/05:
- **Rule mode.** The decision follows `MODEL_RULE_MODE` as served (`_decision`, the same order as
  `xgb_classifier.runtime_decision`): `override` runs the rule stages first; `fallback` runs them
  only when the classifier abstains or says OTHER_ERROR.
- **M02 check.** `M02_CHECK=output` applies the served M02 check.
- **`records --v2 --context`:** builds the records with the problem's references (minus the
  program's own base) and test tags, as the live pipeline does since schema 1.4.
- **`--records`:** scores a records file other than the benchmark's own.
- **`--add-prefixes`:** adds feature blocks or single features to the hold-out retrains.
- **`--retrain-rest`:** scores the reference-solution and variant programs with a retrain on every
  training row, rather than the served model, so both sides of a before/after use one feature list.

## Results

Served model `8860b506160e` (`reports/bank_benchmark_v2.md`), 326 programs on 39 problems:

| | v1, style held out | v2, served | **v2, style held out** |
|---|---:|---:|---:|
| Accuracy | 0.948 | 0.681 | 0.675 |
| Macro-F1 | 0.959 | 0.686 | 0.688 |
| Problem-weighted macro-F1 | — | 0.711 | **0.709** |
| Precision when it names a class | 0.994 | 0.817 | 0.806 |
| False alarm on OTHER_ERROR | 0/40 | 0.237 | 0.250 |
| Abstained | 0.024 | 0.141 | 0.132 |

Per class, solution style held out (the number to quote):

| Class | Programs | Problems | Precision | Recall | F1 | F1, problem-weighted |
|---|---:|---:|---:|---:|---:|---:|
| ARRAY_BOUNDS | 15 | 7 | 0.67 | 0.40 | 0.50 | 0.48 |
| ASSIGN_VS_COMPARE | 32 | 14 | 1.00 | 1.00 | 1.00 | 1.00 |
| INT_OVERFLOW | 1 | 1 | 0.50 | 1.00 | 0.67 | 0.83 |
| LOOP_BOUNDARY | 47 | 19 | 0.98 | 0.94 | 0.96 | 0.97 |
| MISSING_BASE_CASE | 1 | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| OFF_BY_ONE | 27 | 12 | 0.41 | 0.26 | 0.32 | 0.25 |
| RANGE_CHECK | 19 | 13 | 0.84 | 0.84 | 0.84 | 0.80 |
| STALE_EXIT | 32 | 12 | 0.80 | 0.62 | 0.70 | 0.73 |
| UNINITIALIZED_VAR | 18 | 7 | 0.95 | 1.00 | 0.97 | 0.96 |
| WRONG_LOOP_DIR | 11 | 4 | 0.00 | 0.00 | 0.00 | 0.00 |
| OTHER_ERROR | 80 | 28 | 0.69 | 0.57 | 0.63 | 0.81 |
| M02_INDEX_VALUE (rules) | 23 | 13 | 0.33 | 0.39 | 0.36 | 0.39 |
| M03_MISSING_RETURN (rules) | 20 | 5 | 1.00 | 1.00 | 1.00 | 1.00 |

By source (held out):
- **template:** accuracy 0.949. Single real-pattern edits are still easy.
- **two_bug:** accuracy 0.560, precision when named 0.706. This is where the room is.
- **near_miss:** accuracy 0.800. 2 of 40 got a named class; the rest are abstentions.
- **m02_m03:** accuracy 0.674.

**What fails** (served model, confusion counts):
- **WRONG_LOOP_DIR (0/11):** 8 are called OTHER_ERROR. In a two-bug program the reversed loop is
  one of two edits, and the WRONG_LOOP_DIR class rule needs reversed output that the second bug
  hides.
- **OFF_BY_ONE (1/27):** 19 abstain. The classifier is unsure when an off-by-one meets a second bug.
- **M02_INDEX_VALUE (9/23 right):**
  - 9 are called OTHER_ERROR. Only 10 of the 23 sit on a problem whose bank has an M02
    diagnostic test (`value_not_position`, `value_not_index`, `duplicate_values`), and C++ has no
    static M02 rule, so on the other problems the rules cannot see it.
  - The rule also fires wrongly: 6 ARRAY_BOUNDS programs and 4 OTHER_ERROR programs on the M02
    problems get M02, because their bugs fail the same diagnostic tests and the classifier says
    OTHER_ERROR or abstains. That is a false alarm of the served fusion, not of the classifier.
- **M03 (20/20):** the diagnostic tests of CP03 and CP17–CP20 catch every print-instead-of-return.
- **OTHER_ERROR:** recall 0.57 (17 of 80 abstain). 18 get a named class: STALE_EXIT 4, M02 4,
  OFF_BY_ONE 4, others 1–2.

**How to use it.** Compare a candidate with `score --v2 --hold-out-styles --models-dir <dir>` (and
`--data-from` for its training data). Read three numbers: problem-weighted macro-F1, precision when
named, and false alarm, under the EVAL_PROTOCOL section 6 rule. The weak classes (WRONG_LOOP_DIR,
OFF_BY_ONE, M02, ARRAY_BOUNDS) leave room for a model gain to show.

## Results, 2026-12-05 (model-first, style held out)

Run: `MODEL_RULE_MODE=fallback M02_CHECK=output score --v2 --hold-out-styles --retrain-rest
--records records_v14.jsonl`, with `--add-prefixes` for the candidate's extra features. Reports:
`reports/bank_v2_candidates/`. Every row retrains the served recipe (8860b506's features and
profile, OUTPUT_FORMAT folded into OTHER_ERROR) without the held-out style. Background is in
`docs/MODEL_LOG.md`, 2026-12-05.

| Report | System | Problem-weighted macro-F1 | Precision when named | False alarm | Two-bug accuracy |
|---|---|---:|---:|---:|---:|
| S0 (before) | served features, old WRONG_LOOP_DIR rule | 0.742 | 0.825 | 0.225 | 0.587 |
| W0_base_wld | served features, new rule | 0.812 | 0.894 | 0.163 | 0.652 |
| **W8_r8_wld** | **+ reference culprits and bank output checks (r8)** | **0.845** | **0.913** | 0.188 | 0.734 |
| W8_r8_wld_m02off | r8, `M02_CHECK=off` | 0.856 | 0.872 | 0.250 | 0.723 |
| W9_r8_lane_wld | r8 + the two-bug lane (tier0g) | 0.831 | 0.912 | 0.212 | 0.761 |

- **WRONG_LOOP_DIR: 0/11 → 11/11.** The class rule now also fires when the loop reversal makes
  the first failing test pass without breaking a passing test (`repair.wrong_loop_dir_noreg`).
  It still does not fire if the output depends on uninitialised memory or if another class's
  repair passes every test. It fires before the classifier in either mode, and gives no false
  fire on the other 315 programs.
- **M02 output check (`M02_CHECK=output`).** A failing M02 diagnostic test counts only when the
  program's output shows the index/value swap. This raises precision when named (0.872 → 0.913)
  and cuts false alarm (0.250 → 0.188). The cost is 0.011 of macro-F1. M02 is now 4/4 right
  when named, with recall 0.17.
- **The two-bug lane** improves OFF_BY_ONE, OTHER_ERROR and two-bug accuracy, but lowers macro-F1
  and raises false alarm, so it is not used. Most of the macro drop is the bank's one
  INT_OVERFLOW program (one extra false INT_OVERFLOW answer moves its F1 from 1.00 to 0.83).

## Caveats

- Still synthetic: every bug is an edit of a correct solution, though the edits are real student
  patterns (templates), interacting bugs (two-bug) or plausible slips (near-misses).
- Problem coverage is uneven by design of the bank: M03 lives on 5 problems with functions, M02
  mostly on the position problems. The problem-weighted F1 keeps any one problem from deciding a
  class.
- The M02/M03 rule path depends on the bank's diagnostic tests (tags such as `value_not_position`).
  An M02 bug on a problem without such a test can only be caught by the static rules, which C++
  lacks for M02/M03.
