# Splitting CPP_OTHER_ERROR: the CPP_OUTPUT_FORMAT class

Branch `feat/split-other-error`. Status: experiment, not served. Section 7 has the results and the
decision.

## 1. Why

CPP_OTHER_ERROR was 1,606 of the real failing programs (train 998, dev-gold 139, held-out 460,
iid 9), about six times the largest named class. Rebalancing, reweighting, augmentation,
fallback rules, relabelling and new input features had all failed to give a reliable gain
(`docs/MODEL_LOG.md`, `docs/WEAK_CLASS_STRATEGY.md`).

One idea had not been tried: OTHER_ERROR is a grab bag, and part of it may be a real, separate kind
of mistake. If so, giving that part its own class makes OTHER_ERROR smaller without forcing a
program into a class it does not belong to. Labelling programs into the existing named classes
to even out the counts was rejected: those labels would be wrong, and the earlier review found 1
real relabel in 105 proposals.

## 2. What is inside OTHER_ERROR (training rows only)

`scripts/analyze_other_error.py collect` gathered every annotator note on the 998 real
OTHER_ERROR training rows (990 have notes), plus the first failing test of each row's run record,
with the expected output recovered from the problem's tests. No held-out row was read for this
design step.

Recurring themes in the notes (a row can have several):

| Theme | Rows | Examples from the notes |
|---|---:|---|
| wrong formula or algorithm | 419 | "wrong greedy cover", "360/x instead of 360/gcd" |
| output text or format | 306 | "debug prints", "prints YES/NO instead of Yes/No", "freopen redirects output", "no separator" |
| data-structure logic | 116 | "counts merges not inversions" |
| solves a different problem | 82 | "solves a different problem (2019 remainder)" |
| reads input wrongly | 53 | "scanf without &", "reads inputs in wrong order" |
| missing special case | 40 | "no special case for one row/column", "prints -1 instead of 0" |
| precision, timeout, incomplete | 39, 25, 15 | |

Execution alone (first failing test) showed 142 rows whose difference is case only, spacing only,
extra text around the right answer, or the runner's `presentation` status; 123 of them also have a
format note.

## 3. Which subclasses the model can actually learn

`scripts/other_split_feasibility.py` drafted subtypes from the notes and execution signals
(never from a model) and asked, with grouped 3-fold out-of-fold XGBoost on the served features,
whether each can be told apart from the rest of OTHER_ERROR:

| Draft subtype | Rows | OOF ROC AUC | Precision at 50% recall | Base rate |
|---|---:|---:|---:|---:|
| output format | 323 | 0.858 | 0.82 | 0.32 |
| missing special case | 19 | 0.496 | 0.02 | 0.02 |

Output format is learnable even before any feature was written for it. A missing special case is
rare in the notes and not separable (chance-level AUC), so it stays in OTHER_ERROR. The remaining
themes are what OTHER_ERROR should mean: the computation itself is wrong.

## 4. The class definition

`CPP_OUTPUT_FORMAT`: **the first failing test fails only because of how the answer is printed.** If
the student fixed only the printing, changing no computation, that test would pass. This
includes the following:
- text, case or spelling;
- spacing, separators and line breaks;
- prompts, labels, debug lines and extra printed values;
- the printf conversion;
- printing to a file (`freopen`) or `stderr`;
- never printing a value the program had already computed correctly.

It follows the guideline's first-failing-test rule. The full protocol, with decision steps, is
`data/misconception_dataset/review/OUTPUT_FORMAT_PROTOCOL.md`.

## 5. Labelling

Pools (`scripts/build_other_split_pool.py`):
- Blind items with neutral ids show the first failing test (input, expected, observed), the code
  and the statement.
- No note, draft subtype or rule output is shown.
- The item-to-row key stays in the git-ignored cache.

Each pool holds the candidate rows plus a 20% random audit sample of the rest, which measures what
the candidate filter misses:

| Pool | Items | Candidates | Audit sample |
|---|---:|---:|---:|
| train | 506 | 383 | 123 of 615 |
| held-out (dev-gold, test, test-iid) | 367 | 307 | 60 of 301 |

Annotators: two agents, A and B, labelled every item alone, and a blind adjudicator C decided the
disagreements without seeing A's or B's answers. `scripts/ingest_other_split_labels.py` applies
this rule: a row becomes OUTPUT_FORMAT when A and B agree, or when C says so on a disagreement.
Named-class and UNCERTAIN answers relabel nothing here.

| Pool | A = B | Kappa (format vs not) | Format (A, B, both) | Adjudicated | To OUTPUT_FORMAT |
|---|---:|---:|---|---:|---:|
| train | 499 / 506 | 0.970 | 182, 187, 181 | 7 (5 format) | 186 |
| held-out | 355 / 367 | 0.953 | 138, 134, 132 | 12 (6 format) | 138 |

Limits, stated plainly:
- **Reproducibility, not independent review.** A, B and C are separate runs of the same model, so
  their agreement shows the protocol is applied consistently. It is not the agreement of
  independent human judges.
- **Identical notes.** 105 of the 506 training note pairs are word for word the same; most are
  short stock phrases such as "passes 11/11, no failing test".
- **The hard pattern is the missing `else`.** The program prints the right answer and then a
  second, wrong one. The protocol counts an extra printed value as format; a control-flow reading is
  also defensible. Most disagreements were of this kind (held-out OF-HE0173, 0175, 0320, 0330).
- **The audit sample shows the filter misses little.** 2 of 123 audited training rows were format
  (1.6%), so about 10 format programs among the 615 non-candidate training rows remain labelled
  OTHER_ERROR.
- **Some rows are not judgeable.** Rows whose stored run passes every test, about 20, got
  UNCERTAIN and stay OTHER_ERROR.

## 6. Features the model needs for the class (schema 1.3)

Without features that look at the printing, the class could only be learnt indirectly. New
features:
- `evidence.case_only`: the output equals the expected output ignoring case. Computed by
  `sandbox_runner/compare.py format_signals`, on the first failing test.
- `evidence.alnum_equal`: equal ignoring case, spaces and punctuation.
- `evidence.expected_inside`: the expected tokens appear, contiguous, inside longer output.
- `evidence.alpha_extra`: the output has a word made of letters where none is expected.
- `evidence.fr_fmt`: the share of failing tests whose difference is only in the printing.
- `source.out_stmts`, `out_text_lits`, `freopen`, `uses_cerr`: output statements, printed string
  literals that hold a word, output redirected to a file, and printing to stderr.

The `evidence.*` signals are computed on the first 200 characters of each output. That is exactly
the `stdout_head` a run record keeps, so a stored record and a live run give the same value.
`scripts/add_format_signals.py` added them to the stored records without re-running anything.
First it re-ran the stored comparison on every non-truncated result: 2,936 records were filled
with 0 mismatches. The backfill went into this worktree's own copy of the run records; main's
cache is unchanged.

## 7. Results

### 7.1 The dataset after the split

`scripts/merge_dataset.py` applies the split decisions after dedupe (`apply_split_decisions`).
Applying them before dedupe changed which code twin was kept (30 rows lost, 7 gained). After
dedupe, the merge matches main:
- the same 3,697 rows and the same `splits.csv`;
- the only label changes are the 324 OTHER_ERROR → OUTPUT_FORMAT moves;
- every old feature value is identical except 189 float cells, which differ by at most 9e-16
  (log10 on Windows against Linux).

Real rows per split:

| Split | OTHER_ERROR | OUTPUT_FORMAT | Largest named class |
|---|---:|---:|---|
| train | 812 | 186 | ARRAY_BOUNDS 92 |
| dev-gold | 109 | 24 | ARRAY_BOUNDS 39 |
| test (held-out) | 355 | 99 | ARRAY_BOUNDS 103 |

The OTHER_ERROR share of the trainer's class mass falls from 0.518 to 0.439. The trainer's
"class mass at most 15%" check still fails, as it does for the served model.

### 7.2 Grouped out-of-fold, training problems (`reports/candidates_split/split_candidates.md`)

All candidates use refitted calibration and cross-fitted bars. Paired comparisons are made in the
old taxonomy: OUTPUT_FORMAT counts as OTHER_ERROR in both truth and prediction. So the question is
whether the 10 named classes got better or worse.

| Candidate | What | Estimable macro-F1 vs reference (95%) | False alarm vs reference | OUTPUT_FORMAT F1 (P / R) |
|---|---|---|---|---|
| s0_ref | served configuration, no split | — | 0.064 | — |
| s1_split_feat | split + 9 printing features | +0.008 (−0.019, +0.088) | −0.004 | **0.79** (0.75 / 0.83) |
| s2_split_only | split, served features | +0.009 (−0.018, +0.090) | −0.009 | 0.68 (0.58 / 0.82) |
| s3_feat_only | printing features, no split | +0.011 (−0.002, +0.062) | −0.004 | — |
| s4_split_mined_ablated | s1 + 225 mined CodeNet bugs, proof hidden | +0.004 (−0.031, +0.082) | −0.015 | 0.77 |
| s5_split_mined_measured | s1 + 225 mined CodeNet bugs, as measured | −0.019 (−0.066, +0.003) | −0.021 | 0.77 |

Readings:
- The new class is learnable on real code: F1 0.79 out of fold. Without the printing features it
  is 0.68 and pulls in many more OTHER_ERROR programs (100 against 50), so the features matter.
- No candidate moves the 10 named classes by more than the noise; every interval spans 0. INT_OVERFLOW
  rises from 0.88 to 0.92 with the split, and the others stay within ±0.02.
- The 225 verified CodeNet bugs (`scripts/mine_codenet_verified.py`; 156 of them INT_OVERFLOW) add
  nothing. Taken as measured they are worse: the served runtime of that date (override mode)
  already named these cases by rule (`repair_override`), so they teach the classifier cases it
  never decided. Since 2026-12-05 the runtime is model-first (`MODEL_RULE_MODE=fallback`), and
  the repair rule runs only on abstain or OTHER_ERROR.

### 7.3 Held-out read (one-shot, logged in `reports/holdout_evaluations.jsonl`)

`s1_split_feat` was the finished candidate. It was trained on the split merge
(`models_split/`, profile `plain_reg`, model 66021425133a0a7c), its bars were tuned on the train
split only (`scripts/tune_class_thresholds.py`), and it was scored once:
`eval_heldout_rows.py run --confirm-one-shot --tag split_fmt`.

`scripts/compare_split_heldout.py` compares it with the served run (`pr17`, model 8860b506) in the
old taxonomy, in both scopes of the section-6 rule:

| Full runtime | Served (pr17) | Split (split_fmt) | Section 6 |
|---|---:|---:|---|
| Problem-weighted macro-F1, all 662 rows | 0.679 | 0.715 | higher: met |
| … without tl-progpedia-00000039 | 0.695 | 0.733 | higher: met |
| Precision when naming a misconception, all | 0.895 (85/95) | 0.803 (98/122) | not lower: **failed** |
| … without 00000039 | 0.806 | 0.769 | **failed** |
| False alarm on OTHER_ERROR, all | 0.011 (5/460) | 0.037 (17/460) | not higher: **failed** |
| … without 00000039 | 0.017 | 0.031 | **failed** |
| Misconception recall, all | 0.421 | 0.485 | — |
| Accuracy, all | 0.776 | 0.799 | — |

On its own held-out labels, OUTPUT_FORMAT scores F1 0.62: precision 0.67, recall 0.57, on 107 rows.
That is lower than the 0.79 out of fold.

**Decision: not merged, not served.** The split model finds more real misconceptions and scores
higher macro-F1, but it names a misconception wrongly more often, which the merge rule does not
allow. The same pattern sank the p6 candidate (precision 0.895 → 0.858, false alarm 5 → 9). Every
retrain so far has landed on a different operating point from the served model, so the
false-alarm rise may come from the retrain, the new threshold and the bars rather than from the
split itself. This read cannot tell those apart, and no second read was taken to find out.

### 7.4 Second candidate: stricter per-class bars (designed after the first read)

The first read failed on precision and false alarms. The per-class bars were tuned with a precision
floor of 0.5 (`tune_class_thresholds.MIN_PRECISION`), which lets a class fire on weak evidence.
A new harness key, `bar_min_precision`, and a tuner flag, `--min-precision`, raise that floor.
Each split candidate is scored beside an unsplit reference with the same floor, so the effect of
the floor and the effect of the split can be told apart. All of this is training-side evidence;
the first held-out read was not examined row by row.

| Candidate (out of fold) | False alarm | Precision when naming | Recall | Estimable macro-F1 | OUTPUT_FORMAT F1 |
|---|---:|---:|---:|---:|---:|
| s0_ref (floor 0.5) | 64/998 | 0.687 | 0.558 | 0.608 | — |
| s0_ref_p08 (floor 0.8, no split) | 24/998 | 0.805 | 0.526 | 0.611 | — |
| s6_split_feat_p07 | 31/998 | 0.757 | 0.547 | 0.643 | 0.78 |
| **s6_split_feat_p08** | **27/998** | **0.782** | **0.545** | **0.639** | 0.73 |

Paired comparisons:
- s6_split_feat_p08 against s0_ref: macro-F1 +0.027 (−0.004, +0.111); false alarm −0.037
  (−0.064, −0.009).
- s6_split_feat_p08 against s0_ref_p08, which isolates the split: +0.024 (−0.0004, +0.098); false
  alarm +0.003 (−0.012, +0.024).

The floor cuts false alarms by more than half at a small recall cost, and the split adds about
+0.024 on top of it.

The candidate is the `models_split` model with bars re-tuned at a 0.8 floor on the train split
(`models_split_p08/`). Its bars are ARRAY_BOUNDS 0.45, INT_OVERFLOW 0.15, OUTPUT_FORMAT 0.3 and
UNINITIALIZED_VAR 0.5. It had one held-out read (`split_fmt_p08`), logged; the comparison is in
`reports/heldout_split_compare_p08.json`.

| Full runtime | Served (pr17) | split_fmt | **split_fmt_p08** | Section 6 |
|---|---:|---:|---:|---|
| Problem-weighted macro-F1, all | 0.679 | 0.715 | **0.707** | higher: met |
| … without 00000039 | 0.695 | 0.733 | **0.725** | met |
| Precision when naming, all | 0.895 | 0.803 | **0.862** (94/109) | not lower: **failed** |
| … without 00000039 | 0.806 | 0.769 | **0.766** | **failed** |
| False alarm, all | 5/460 | 17/460 | **8/460** | not higher: **failed** |
| … without 00000039 | 5/290 | 9/290 | **8/290** | **failed** |
| Misconception recall, all | 0.421 | 0.485 | **0.465** | — |
| OUTPUT_FORMAT precision / recall | — | 0.67 / 0.57 | **0.84 / 0.45** | — |

**Decision: still not merged.** The stricter bars removed most of the extra false alarms (17 → 8)
and kept most of the gain: macro-F1 +0.028 and recall +0.044 against the served model, with 8 more
real misconceptions found than the served model, at 3 more false alarms. The precision intervals
overlap (0.785–0.915 against 0.817–0.942), but section 6 asks for "not lower", not "not
significantly lower", so it fails. No further held-out read was taken: reading again to close a
3-row gap would tune the model to the held-out set. The remaining routes are a team decision on
whether this trade is acceptable, and the confirmatory set (Gate 6) as the independent check.

## 8. What this leaves

- The labels (`annotations/label_split_decisions.jsonl`), the protocol, the features and the merge
  support are reusable. A future candidate that keeps the served model's operating point (its
  threshold and bars, with OUTPUT_FORMAT gated by a high bar of its own) would test the split
  without the retrain confound. That candidate needs its own single held-out read.
- Serving the class also needs a hint template (`backend/app/hints/templates.py`), a frontend label
  (`frontend/src/lib/labels.ts`) and the backend taxonomy (`backend/app/diagnosis/taxonomy.py`).
  None of these are changed on this branch.
- The 2x class-ratio target is not met. Over real training rows, OTHER_ERROR (812) is still about
  9x the largest named class.

## 9. Files

| What | Where |
|---|---|
| Analysis and feasibility | `scripts/analyze_other_error.py`, `scripts/other_split_feasibility.py` |
| Pools, protocol, labels | `scripts/build_other_split_pool.py`, `review/OUTPUT_FORMAT_PROTOCOL.md`, `review/agent_labels_of/`, `scripts/ingest_other_split_labels.py`, `annotations/label_split_decisions.jsonl` |
| Class and merge | `tracelearn_features/taxonomy.py`, `label_mapping.csv`, `features/label_defining_features.json`, `scripts/merge_dataset.py` (`apply_split_decisions`) |
| Features (schema 1.3) | `sandbox_runner/compare.py` (`format_signals`), `tracelearn_features/execution.py` (`output_features`, `fr_fmt`), `tracelearn_features/schema.py`, `features/FEATURE_SCHEMA.md`, `scripts/add_format_signals.py` |
| Harness | `scripts/eval_candidate_oof.py` (`split_classes`, `add_features`, `extra_rows`), `candidates/s*.json`, `reports/candidates_split/` |
| Held-out | `models_split/`, `reports/heldout_runs/split_fmt.json`, `scripts/compare_split_heldout.py`, `reports/heldout_split_compare.json` |
| Mining | `scripts/mine_codenet_verified.py`, `scripts/codenet_generators.py`, `scripts/build_codenet_verified_rows.py` (branch `feat/mine-real-bugs`) |

Raw program code, run records and pool shards stay in the git-ignored cache (CodeNet, PROGPedia and
CodeStream code are not redistributable).
