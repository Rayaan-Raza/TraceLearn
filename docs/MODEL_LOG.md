# Model log

Full guide (getting, training, evaluating, confusion matrices): [`MODEL_GUIDE.md`](MODEL_GUIDE.md).

One entry per model worth keeping, newest first. Each entry names the commit that holds the model
files, how it was measured, and how to go back to it.

To restore a logged model (only the model folder changes; the code stays as it is):

```bash
git checkout <commit> -- data/misconception_dataset/models
```

The backend serves the `execution` variant only with `MODEL_DIAGNOSIS=on`, `MODEL_VARIANT=execution`
and `MODEL_RUN_RECORDS=on`.

Held-out results are generated, not typed. The current figures for the served model and for any
candidate are in [`reports/heldout_eval.md`](../data/misconception_dataset/reports/heldout_eval.md),
written by `scripts/eval_heldout_rows.py`. Tables in the entries below are the record of what was
measured at the time. Where an entry and the report disagree, the report is current.

---

## 2026-12-06: evaluation now scores what is served (R1; no model change, served behaviour unchanged)

Branch `rayaan/r1-gate-parity`, task R1 of [`PARALLEL_WORK_PLAN.md`](PARALLEL_WORK_PLAN.md) (flaws F1, F2, F5, F6). Model
files unchanged (`8860b506`). No served decision, confidence or hint level changes.

- **F1, gates.** The ARRAY_BOUNDS and MISSING_BASE_CASE applicability gates read the dataset's `tests.*` and
  `runtime.*` blocks, which `model_runner.code_features` never fills. In serving they could never rule a class
  out; in evaluation (`features.csv`) they ruled ARRAY_BOUNDS out on 596 of 7,280 rows and MISSING_BASE_CASE on
  77, including held-out `test` rows. They are now off, which is what has always been served, so evaluation and
  serving agree (`backend/tests/test_gate_parity.py`, which fails on the old code with 648 rows). **Expect every
  evaluated figure that went through the gates to move toward what students actually got: ARRAY_BOUNDS precision
  and false alarm especially. The served bars were fitted with the gates on; E1's rescore measures the effect.**
  A version that reads only fields both paths fill is kept as a candidate (`ruled_out(..., execution_gates=True)`),
  not served: it would rule ARRAY_BOUNDS out on 4,591 rows and 7 labelled rows by their own label.
- **F2, rule mode.** `runtime_decision` called without a mode now uses `settings.model_rule_mode` (`fallback`)
  instead of a hard-coded `override`. The backend always passed the setting; scripts that named no mode scored
  the old order.
- **F5, taxonomy.** The serving path refuses at load a model with a class `cpp_mapping` cannot name (for example a
  CPP_OUTPUT_FORMAT split model), instead of loading it and turning every such prediction into a silent
  rules-only diagnosis. A classifier failure now leaves a weightless `MODEL_ERROR` record, shown on the teacher
  page; it changes no diagnosis (`backend/tests/test_serving_contract.py`).
- **F6, rule evidence.** `RULE_STAGE_EVIDENCE` splits each rule stage's precision by label provenance, recounted
  by `scripts/count_rule_stage_precision.py` on train and dev_gold rows:

  | Stage | Real | Execution-verified | Synthetic | Pooled (served confidence, unchanged) |
  |---|---|---|---|---|
  | class rule | 0/1 | 0/8 | 398/400 | 397/408 in code; 398/409 recounted |
  | repair-first | 117/130 | 1,693/1,804 | 427/455 | 102/115 in code |
  | narrow repair | 24/28 | 0/0 | 30/37 | 36/42 in code |

  A rule decision now stores `evidence_basis` ("synthetic" under 10 real fires), and the teacher page marks the
  class rule's decisions "Rule evidence mostly synthetic". The served confidences still come from
  `RULE_STAGE_PRECISION`; replacing them with the recounts would change hint levels and is left for Phase 2.

---

## 2026-12-06: the rules may name MISSING_BASE_CASE over the classifier's OTHER (no model change)

**Why.** In the fresh classroom cohort, the bank's base-case diagnostic tests named 6 of 7
MISSING_BASE_CASE programs with rules alone, but only 1 of 7 when the classifier ran
(`CLASSROOM_SIM.md`, step 2). The classifier was confident each one was OTHER_ERROR (0.81-0.95).
- MISSING_BASE_CASE is rule-only. The classifier folds its probability into OTHER_ERROR
  (`mask_rule_only`), so that OTHER partly means "one of the classes I may not name".
- The model-first fusion still let it overrule the rules. It kept a rules answer only for M02/M03.

**Change.**
- `confidence.MODEL_MASKED_CLASSES` (= `xgb_classifier.RULE_ONLY_CLASSES`, held equal by a test):
  over the classifier's OTHER, the rules' answer for one of these classes stands when a failing
  diagnostic test of that class **stopped**, meaning it crashed or timed out (`TestAnalyzer`
  records `details.stopped`).
- Recursion that never reaches its base case does not print a wrong value. The model path's own
  class rule already requires a crash or timeout for the same reason.
- WRONG_LOOP_DIR has no diagnostic test, so in practice this is MISSING_BASE_CASE.

**Checks.** EVAL_PROTOCOL section 5; nothing was tuned on the cohort.

| Check | Without the fix | With the fix |
|---|---|---|
| Bank v2, served model | 0.792 | 0.792, identical report |
| Bank v2, style held out (same day) | 0.799 | 0.799, identical report |

- **Bank v2, served model:** every class is unchanged.
- **Bank v2, the first version of the fix (without "stopped"):** it named 2 wrong-answer programs on
  CP34 as MISSING_BASE_CASE (served macro-F1 0.769 → 0.730). That is why "stopped" was added.
  - On bank v2, only 3 programs have a base-case test that stopped: the one MISSING_BASE_CASE
    program, and two ASSIGN_VS_COMPARE programs (`if (n = 0)` in the base case).
  - The classifier names both ASSIGN_VS_COMPARE programs correctly, so the fusion never consults
    the rules for them.
- **Bank v2, style held out:** today's retrains give 0.799 where 2026-12-05 recorded 0.812 for the
  same configuration. The two runs differ on classes this change cannot touch, because the training
  data has changed since (the dataset manifest check also fails). Use same-day pairs.
- **Real-row guard and held-out real rows:** not affected, by construction. They score
  `runtime_decision` alone, and real problems have no bank diagnostic tests.
- **End to end:** three of the cohort's missed attempts (bruno 5, farah 8, dara 17), submitted
  through the backend, are now diagnosed MISSING_BASE_CASE and tracked in learner memory. The
  classifier still says OTHER. This is a check that the path works, not an evaluation.
- **Not mirrored in the benchmark:** when the classifier abstains, the served fusion lets the rules
  name any class. `bank_benchmark_v2.fused_label` counts an abstention as an abstention for every
  class but M02/M03. That gap predates this change.

---

## 2026-12-05: simulated classroom, before against after (no model change)

Agent-written students were submitted through the real backend, comparing the system served before
2026-12-05 (`e344590`) with the one served after (the entry below). Full method and tables:
[`CLASSROOM_SIM.md`](CLASSROOM_SIM.md). These numbers are agreement with the authors' labels on
agent-written programs, not accuracy.

**Replay of the November classroom** (174 attempts):

| Run | Right name on bugs | Precision of named calls | OTHER failures accused | Correct programs accused |
|---|---:|---:|---:|---:|
| before | 76/92 | 0.76 | 13/37 | 0/45 |
| after | 76/92 | 0.82 | 8/37 | 0/45 |
| rules only | 34/92 | 0.45 | 18/37 | 0/45 |

**The weak spots stay:**
- M02 is right on 3 of 7; its CP08 bugs are now named STALE_EXIT.
- WRONG_LOOP_DIR is right on 4 of 6.

**A fresh cohort** of six student agents was run once. It has 150 attempts, passed a blind label
check (108/108) and was frozen by sha256 before the run:

| Run | Right name on bugs | Precision of named calls | OTHER failures accused | Correct programs accused |
|---|---:|---:|---:|---:|
| before | 53/78 | 0.66 | 13/30 | 0/42 |
| after | 53/78 | 0.74 | 9/30 | 0/42 |
| rules only | 34/78 | 0.56 | 11/30 | 0/42 |

**Weak classes in after:**
- **M02:** 0/7.
- **MISSING_BASE_CASE:** 1/7, against 6/7 with rules alone. The classifier's confident OTHER call
  keeps the bank's base-case rule out.
- **ARRAY_BOUNDS:** 1/6.

Five of the nine false accusations are M03, from the rule fallback on function problems. These are
the next candidates; each is to be checked on bank v2 and the real-row guard.

**Sandbox fix.** The run also found a sandbox bug: the run-record worker tried to build the
precompiled `<bits/stdc++.h>` under its 64 MB file-size cap on every submission, and the compiler
was killed each time. `sandbox_runner/pch.py` no longer builds a PCH under a small cap.

---

## 2026-12-05: model-first runtime served, WRONG_LOOP_DIR rule widened, M02 output check (model files unchanged, 8860b506)

The owner chose model-first ("the model predicts the misconception and rules are as fallback").
The owner also made one exception: the class rules of the rule-only classes decide first. Bank
benchmark v2 became the primary target for bank-problem work, with the real out-of-fold rows as a
guard (EVAL_PROTOCOL section 5). Here is what changed in what is served:

- **`MODEL_RULE_MODE` default `override` → `fallback`** (`config.py`). The classifier's named
  answer stands. Repair-first and the narrow repairs run only when it abstains or says OTHER_ERROR.
- **Rule-only classes first.** In `fallback`, `runtime_decision` first asks `rule_only_hit`: a
  class-rule hit for WRONG_LOOP_DIR or MISSING_BASE_CASE decides before the classifier. The
  classifier cannot name these classes (`mask_rule_only`), so such a hit never overrides a
  prediction of the same class. `eval_bank_benchmark._decision` and `eval_candidate_oof` use the
  same order.
- **WRONG_LOOP_DIR rule widened** (`evidence_rule_override`). It used to fire only when reversing
  the loop passed every test, which never happens in a program with a second bug. It now also
  fires when all three of these hold:
  - the reversal passes the first failing test without breaking a passing one
    (`repair.wrong_loop_dir_noreg`);
  - the output does not depend on uninitialised memory (`repair.uninit_differs != 1`);
  - no other class's single repair passes every test.

  Results:
  - Bank v2: 0/11 → 11/11, with no false fire on the other 315 programs.
  - Train and dev-gold: the class rule is right on 397 of 408 fires. `RULE_STAGE_PRECISION["class_rule"]`
    is now (397, 408), recounted for both classes.
  - Real rows: the relaxed condition adds no real fire. The only real class-rule fire in the
    out-of-fold reports is still `bl-t2-tr-223`, which is queued for label review.
  - **Caveat:** the two guards were chosen on training rows. Bank v2 informed one choice: *not*
    adding a sanitizer guard, which would have dropped 4 of the 11. So 11/11 is slightly optimistic.
- **M02 output check, `M02_CHECK=output`** (new setting, default `output`). A failing M02
  diagnostic test supports M02 only when the first failing test printed an index where the value
  was expected, or the reverse (`execution.index_value_swap`). The swap alone no longer names M02
  (`test_analyzer`, now `direction="neutral"`): alone it was right on 12 of 35 programs.
  - Bank v2 (r8 features): precision when named goes from 0.872 to 0.913, and false alarm from
    0.250 to 0.188. Macro-F1 costs 0.011. M02 is right on 4 of its 4 named programs, with recall
    0.17.

To restore the old runtime: `MODEL_RULE_MODE=override M02_CHECK=off`. The WRONG_LOOP_DIR rule has
no switch.

### Held-out read (one-shot, logged): `wld_fallback`

`eval_heldout_rows.py run --confirm-one-shot --tag wld_fallback --rule-mode fallback` scored the
served model with the new code. `compare_split_heldout.py --served pr17 --candidate wld_fallback`
gives `reports/heldout_compare_wld_fallback.json`.

| Full runtime | Served (`pr17`, override) | `wld_fallback` | Section 6 |
|---|---:|---:|---|
| Problem-weighted macro-F1, all / without 00000039 | 0.679 / 0.695 | 0.680 / 0.696 | met / met |
| Precision when naming, all / without | 85/95 / 29/36 | 85/95 / 29/36 | met / met |
| False alarm, all / without | 5/460 / 5/290 | 5/460 / 5/290 | met / met |

On real held-out code the change is neutral. The 107 OUTPUT_FORMAT rows are scored as
OTHER_ERROR. The gain is on the bank problems.

### Candidates

**Bank v2**, model-first, style held out, `M02_CHECK=output`. Reports are in
`reports/bank_v2_candidates/W*.md`, and the table is in `docs/BANK_BENCHMARK_V2.md` ("Results,
2026-12-05"):
- served features with the new rule (W0): **0.812**, against 0.742 before the rule;
- r8's features (W8): **0.845**;
- r8 + the two-bug lane (W9): 0.831.

**Real out-of-fold guard.** The split taxonomy is in `reports/candidates_ref/candidates.md`,
against `s6_split_feat_p08_fallback`, rerun with the new rule: 0.524, false alarm 55/812. All
runs use 1,367 real rows and a paired cluster bootstrap.

| Candidate | What it adds to s6 | Real macro-F1 | Difference (95%) | False alarm | Verdict |
|---|---|---:|---|---:|---|
| r1 | full `ref.*` block | 0.488 | −0.023 | 0.0702 | worse |
| r2 | r1 + `bank.*` tag shares | 0.464 | | 0.053 | worse; real abstentions 259 → 607 (the tags exist only on bank rows, so they act as a fingerprint) |
| r4 | `repair.obo_*` / `nw_*` | 0.527 | | 0.087 | false alarm up |
| r6 | reference culprits | 0.526 | −0.008 (−0.123 to +0.011) | 0.0727 | no difference shown |
| r7 | bank output checks (`bank.idx_val`, `bank.twice`) | 0.524 | −0.011 (−0.037 to +0.005) | 0.0468 | no difference shown |
| r8 | r6 + r7 | 0.529 | −0.002 (−0.116 to +0.016) | 0.0727 | no difference shown |
| t1 | the two-bug lane | 0.532 | −0.014 (−0.050 to +0.013) | 0.0973 | false alarm +0.023 (+0.001 to +0.053) |
| t2 | r8 + the two-bug lane | 0.520 | −0.026 (−0.142 to −0.005) | 0.0653 | worse |

**r9: r8 in the served taxonomy (not served).** The backend has no OUTPUT_FORMAT class, so a
served r8 must train OUTPUT_FORMAT as OTHER_ERROR. Bank v2 `--retrain-rest` already scores it that
way, and the new trainer flag `--fold-split-classes` does the same. Its matched guard
(`reports/candidates_served_taxonomy/candidates.md`) is against `s6n_served_taxonomy`, which is
s6 folded the same way:

| Candidate | Real macro-F1 | Difference (95%) | False alarm | False alarm difference (95%) |
|---|---:|---|---:|---|
| s6n_served_taxonomy | 0.496 | | 12/998 | |
| r9_r8_served_taxonomy | 0.492 | −0.012 (−0.035 to +0.007) | 18/998 | +0.006 (+0.000 to +0.013) |

r9 lifts bank v2 (0.812 → 0.845), but its false alarm on real rows is higher: 6 more of 998, and the
paired interval does not go below 0. Section 5 rejects a candidate that fails the guard,
so r9 was not given a held-out read, and the served model files stay at 8860b506. The served
runtime gets the rule, the precedence and the M02 check (W0, 0.812). The r9 model trained in a
scratch folder (`models_r9/`, not committed).

### Two-bug training lane (`tier0g`, not used)

`scripts/build_two_bug_lane.py` built 136 two-bug programs on style C/D bases. It started from
345 verified singles and 219 verified pairs, kept 136, and 111 remained after merge dedupe. Each
row is labelled by the bug behind the first failing test.

- **Blind review:** A and B agree on 90 of 107. Every class has agreed precision of 0.8 or
  above, so nothing was dropped (`reports/two_bug_lane_report.md`).
- **Effect:** it lifts two-bug accuracy (0.734 → 0.761) and OFF_BY_ONE, but lowers bank v2 to
  0.831. On real rows it raises false alarm (t1) or macro-F1 is shown worse (t2).
- **Status:** the rows are in the dataset, all in `train`, and every existing row kept its split.
  `TL_PLAIN_EXCLUDE` leaves them out by default (`stu-cn-rc-,stu-tb-`).

### "Pair the model with the failed tests": measured, no second stage

The model already reads the failed tests:
- `evidence.*`: how the output differs;
- `repair.*`: which single edit fixes the first failing test;
- r8's culprits and output checks.

What was left was *which diagnostic tests* fail. On bank v2, the most-failed tag group names the
right class as follows:

| Class | Right |
|---|---|
| M03 | 20/20 |
| M02 | 10/23 |
| LOOP_BOUNDARY | 6/47 |
| ARRAY_BOUNDS | 1/15 |
| OFF_BY_ONE | 0/67 |
| STALE_EXIT | 0/32 |
| OTHER_ERROR | 0/80 |

Each bank problem probes one misconception, so the failing tags describe the problem, not the
bug. M02/M03 already use them through the rules (`fuse_diagnosis`, now with the output check). As
features, the tags failed the real-row guard (r2).

### Other changes

- **Feature schema 1.4:** `ref` and `bank` blocks, plus `repair.obo_*` / `nw_*`
  (`FEATURE_SCHEMA.md`).
- **Reference pool:** a git-ignored, research-only cache (`build_reference_pool.py`). Its exclusion
  pattern now also covers the two-bug rows (`stu-tb-cp*`).
- **Trainer:** `--execution-features` and `--fold-split-classes`.
- **Harness:** the `include_prefixes` key, the `two_bug` lane, and a rule mode for the bank scorer.

`make_dataset_manifest.py --check` reports drift. It already did at this branch's base: the
dataset changed on 2026-12-04 with no model change. The manifest still describes the data
8860b506 was trained on, and it is rewritten at the next retrain.

---

## 2026-12-04: model-first rule mode (`rule_mode=fallback`) measured; served default unchanged

Owner's rule (2026-12-04): "the model predicts the misconception and rules are as fallback".
Nothing served changes: `MODEL_RULE_MODE` defaults to `override`, the served model is still
8860b506, and the held-out split was not read. The switch is the owner's call.

- **The two modes** (`xgb_classifier.runtime_decision(..., rule_mode=...)`, `RULE_MODES`):
  - `override` (served): the first rule stage that fires (class rule, repair-first, narrow repair)
    replaces the classifier's answer.
  - `fallback`: the classifier runs and abstains if too many features are missing. If it then names
    a class that clears its threshold or bar (`decide`), that is the decision and no rule runs.
    Only when it abstains or says OTHER_ERROR do the rule stages run, in the same order, reported
    at the same `RULE_STAGE_PRECISION`.
- **Plumbing.** `MODEL_RULE_MODE` in `config.py` (read by `model_runner.predict_source`);
  `eval_heldout_rows.py run --rule-mode`; harness candidate key `rule_mode`. The harness now also
  writes `rule_contest`: for each stage, the real rows it would fire on and who decided them.
  `run --data-rev <rev>` scores on the dataset committed at a revision. `scripts/eval_bank_rule_mode.py`
  scores the bank benchmark through `runtime_decision` in either mode. In `override` mode it
  reproduces `eval_bank_benchmark.py score` exactly.
- **False alarm cannot change between the modes.** A real OTHER_ERROR row is flagged in either mode
  exactly when the classifier names a class or a rule fires. Only *which* class is named changes.

**Grouped out-of-fold, 1,367 real rows, paired cluster bootstrap** (`reports/candidates_balance/`,
`rule_mode_s6.md`, `rule_mode_b7.md`, `candidates.md`). Each fallback run is paired with an override
run made by the same code on the same data. s6 is scored on the data it was made on
(`--data-rev 323982d^` = 7a8c86d, 2,475 training rows). b7 is scored on today's balanced data.

| Recipe | Mode | Real macro-F1 (mean ± sd) | Estimable macro-F1 | Fallback minus override (95%) | False alarm | Real abstain |
|---|---|---|---|---|---|---|
| s6_split_feat_p08 | override (rerun) | 0.463 ± 0.003 | 0.631 | | 62/812 = 0.076 | 0.117 |
| s6_split_feat_p08 | fallback | 0.466 ± 0.002 | 0.634 | +0.003 (-0.012 to +0.018), no difference shown | 62/812 = 0.076 | 0.117 |
| b7_prior1_lanes_selective_p08 | override | 0.532 ± 0.005 | 0.629 | | 56/812 = 0.069 | 0.091 |
| b7_prior1_lanes_selective_p08 | fallback | 0.536 ± 0.004 | 0.634 | +0.006 (-0.013 to +0.023), no difference shown | 56/812 = 0.069 | 0.091 |

Against the committed reference `s6_split_feat_p08` (`compare --reference s6_split_feat_p08`):
b7 fallback is -0.002 (-0.082 to +0.021), false alarm -0.008. s6 fallback is -0.002 (-0.019 to
+0.013), false alarm +0.008. Both read "no difference shown". The committed s6 file was written by
the harness at 0980fbc: 0.465 real macro-F1, 0.639 estimable, 58 false alarms. A rerun on the same
rows with today's code gives 0.463, 0.631 and 62. So that +0.008 false alarm is code drift, not the
mode. The b7 file reproduces bit for bit.

**What happens to the rule rows** (real rows, mean of repeats; `rule_contest`).

| Recipe | Stage | Would fire (rule right) | Fallback: model names the same class | Model names another class (model right / rule right) | Rule still decides (right) | Right, override → fallback |
|---|---|---|---|---|---|---|
| s6 | repair-first | 124 (112) | 117 | 2 (1 / 1) | 5 (4) | 112 → 112 |
| s6 | narrow_repair | 26 (22) | 5 | 2 (1 / 1) | 19 (16) | 22 → 22 |
| s6 | class_rule | 1 (0) | 0 | 0 | 1 (0) | 0 → 0 |
| b7 | repair-first | 124 (112) | 110 | 2 (1 / 1) | 12 (7) | 112 → 112 |
| b7 | narrow_repair | 26 (22) | 3 | 5 (2 / 2) | 18 (17) | 22 → 22 |
| b7 | class_rule | 1 (0) | 0 | 0 | 1 (0) | 0 → 0 |

- Repair-first is right on 112 of 124 real rows. The classifier already names the same class on
  110 (b7) or 117 (s6) of them, because it reads the same repair features. It names a different
  class on 2 rows. It is right on one: cnx-00029, where repair says INT_OVERFLOW and the truth is
  UNINITIALIZED_VAR. The rule is right on the other: pgx-a00079, where the truth is OFF_BY_ONE and
  the model says OUTPUT_FORMAT. Net: 112 right in both modes.
- Narrow repair: b7 takes 5 rows from the rule and gets 2 right; the rule would have got 2. The
  fifth, pgx-a00368, is UNINITIALIZED_VAR, which neither names.
- On synthetic rows the model corrects the rules more often than it breaks them. b7 repair-first:
  1,544 → 1,591 of 1,642 right (it names another class on 67, right on 56, rule right on 9).
  Narrow: 30 → 35 of 37. This explains the higher all-row macro-F1 (b7 0.806 → 0.819).
- Under fallback the rules decide only rows the model gave up on. There their precision is lower
  than `RULE_STAGE_PRECISION` says: b7 repair-first 7 of 12 real, s6 4 of 5. Nothing was
  refitted, so a fallback rule decision still reports the override-era precision (0.82 for repair-first).

**Bank benchmark** (`scripts/eval_bank_rule_mode.py --hold-out-styles`, served model 8860b506,
273 programs). The tables are identical in both modes. Style held out of training: accuracy 0.948,
macro-F1 0.959, precision 161/162, false alarms 0/40, abstained 0.024. With the served model's own
probabilities, on every one of the 139 rule-fired programs where the classifier names a class, it
names the rule's class.

**Reading.** On real rows, making the model the primary decider costs nothing measurable and gains
nothing measurable: +0.003 and +0.006 estimable macro-F1, both intervals across 0, false alarm
identical. Where the model and repair-first disagree on real rows, each is right once. Under section
6 of `docs/EVAL_PROTOCOL.md` this is not an improvement (no macro-F1 gain shown). It is no
regression either, so the owner's rule can be adopted on its merits. If it is, the
`RULE_STAGE_PRECISION` confidences for fallback-only fires should be recounted on that subset.

---

## 2026-12-04: balanced dataset (OTHER_ERROR at most 4.69x every class); no model change

Branch `feat/split-other-error`. Full account in [`CLASS_BALANCE_RESEARCH.md`](CLASS_BALANCE_RESEARCH.md)
section 12.

- **Data.**
  - Four execution-verified lanes (3,124 student-fix rows, train only) and 349 reviewed generated
    buggy/fine pairs (MISSING_BASE_CASE, WRONG_LOOP_DIR).
  - The worst ratio of OTHER_ERROR to a class fell from 812 to 4.69. Merge: 7,169 rows, G7 clean.
- **Out of fold**, paired with `s6_split_feat_p08` on the same 1,367 real rows: training on
  everything is worse (estimable macro-F1 −0.044).
- **Best recipe, b7.** Logit adjustment back to the in-domain class mix, and no verified rows for
  LOOP_BOUNDARY, OUTPUT_FORMAT or INT_OVERFLOW.
  - Out of fold: −0.008 (−0.087 to +0.010), false alarm −0.008. No difference shown.
  - Bank benchmark, style held out: accuracy 0.953 (level), macro-F1 0.963 against 0.964,
    precision 0.994 against 0.988.
- **Decision.** No gain under section 6, so there is no held-out read. The served model stays
  `8860b506`; the branch's best candidate stays `s6_split_feat_p08`.

## 2026-11-30: CPP_OUTPUT_FORMAT split out of OTHER_ERROR (candidate 66021425 not served)

Branch `feat/split-other-error`. The full account is in [`OTHER_ERROR_SPLIT.md`](OTHER_ERROR_SPLIT.md).

- **New class.** CPP_OUTPUT_FORMAT: the first failing test fails only because of how the answer is
  printed. It came from the annotator notes on the 998 OTHER_ERROR training rows.
- **Labels.** Two annotator agents and a blind adjudicator (one model, separate runs) moved 324
  real rows: 186 train, 138 held-out. Kappa was 0.97 on train and 0.95 on held-out.
- **Features.** Nine schema-1.3 printing features, added to the stored records without re-running
  any program (0 parity mismatches).
- **Out of fold.** OUTPUT_FORMAT F1 0.79. The 10 named classes moved +0.008 (−0.019, +0.088),
  and false alarm went from 0.064 to 0.060.
- **Held-out, one read (`split_fmt`), old taxonomy, against pr17.** Problem-weighted macro-F1 rose
  from 0.679 to 0.715, and from 0.695 to 0.733 without 00000039. Precision fell from 0.895 to 0.803,
  and false alarm rose from 5/460 to 17/460. **Section 6 failed on precision and false alarm.**
  OUTPUT_FORMAT itself scored F1 0.62.
- **Mined CodeNet bugs.** The 225 verified bugs added on top of the split showed no difference
  (ablated +0.004) or were worse (as measured, −0.019).
- **Second candidate, `split_fmt_p08`.** Per-class bars need precision 0.8 on real out-of-fold
  training rows. The floor was designed after the first read, using training-side evidence.
  Out of fold: macro-F1 +0.027, and false alarm fell from 64 to 27 of 998.
  Held-out, one read: problem-weighted macro-F1 0.707 (0.725 without 00000039), recall 0.465,
  precision 0.862 against 0.895, false alarm 8/460 against 5/460. **Section 6 still fails, by 3
  false alarms.** No further read was taken.
- **Not served.** The served model stays 8860b506.

To reproduce: `git checkout feat/split-other-error`, then follow the files table in
`OTHER_ERROR_SPLIT.md`.

---

## 2026-11-23: rule-only classes, real-row augmentation (candidate 4fd55a25 not served)

A candidate for the served model. The training-side figures come first, then the one
development-set read and the bank benchmark. **Outcome: the model swap fails the section 6 rule
(precision and false alarm), and the bank benchmark is level.** The served model stays `8860b506`.
What merges is the code: the rule-only runtime, the `-Wreturn-type` guard, the training options
and the harness and benchmark fixes. The candidate's files stay at commit `f4b02d7`
(`git checkout f4b02d7 -- data/misconception_dataset/models`). With the served model under the
rule-only runtime, the bank benchmark is unchanged (style held out: accuracy 0.958, macro-F1 0.968,
0/40 false alarms). On real training-side rows the served model under this runtime is `p6_old_served`
(estimable macro-F1 0.635, false alarm 33/998). The development set was not read again for it: the
mask moves only the rule-only classes' probability, and no held-out row has either class.

**What changed:**

1. **MISSING_BASE_CASE and WRONG_LOOP_DIR are rule-only** (`RULE_ONLY_CLASSES`,
   `mask_rule_only` in `backend/app/diagnosis/xgb_classifier.py`). The classifier's probability
   for them goes to OTHER_ERROR, so only a rule stage can name them: the class rules, or the
   `for_run_downward` narrow repair with a reversed output. Real code shows these classes 3 times
   in about 2,600 rows, so nothing the classifier learns for them can be checked. Cost on real
   training rows: the one real MISSING_BASE_CASE row (`cnx-00219`) the classifier used to catch is
   now missed. Gain on the 7 estimable classes: none (+0.000, paired).
2. **`-Wreturn-type` guard on the base-case rule.** A recursive function that falls off its end
   without returning crashes the way a missing base case does. The one real wrong fire of that
   rule (`bl-tr-016`, "recursive calls not returned") had the warning, and none of the right fires
   did. Class-rule precision on train and dev-gold rows is now 115 of 117 (`RULE_STAGE_PRECISION`).
   The remaining real fire, `bl-t2-tr-223` (loop-direction repair passes, labelled OTHER_ERROR
   "algorithm"), needs a label review, not a rule change.
3. **Real-row augmentation for rare classes** (`augment_real_rows` in
   `scripts/train_xgb_misconception.py`, `--real-augment`). Inside every training fold, a class
   with fewer than 60 real rows gets up to twice as many new rows at weight 0.5. Each new row
   starts from one real row of the class and takes about half its feature values from one of that
   row's 5 nearest real neighbours of the same class. Every value and every missing-value pattern
   in a new row comes from a real program of that class. Synthetic rows are never parents, and
   OTHER_ERROR and the rule-only classes are not augmented.
4. **Options for later candidates:** `--drop-rule-only` (rule-only rows at weight 0, so the
   booster keeps 11 outputs), `--synthetic-cap`, and profiles `plain_reg3` and `plain_reg2`. The
   candidate harness and `tune_class_thresholds.py` apply each option the same way the trainer does.

**Candidates** (`reports/candidates/p6_candidates.md`, reference `p6_rule_only`, cross-fitted bars,
calibration refitted, estimable macro-F1 with a paired cluster bootstrap):

| Candidate | Difference (95%) | False alarm difference | Verdict |
|---|---|---|---|
| p6_aug60 (chosen) | +0.017 (-0.002 to +0.049) | -0.004 | no difference shown |
| same, fold seed 11 (`p6s11_candidates.md`) | +0.034 (+0.008 to +0.059) | -0.004 | better |
| p6_aug150_w1 | +0.028 (-0.019 to +0.053) | -0.021 | no difference shown; seed 11: +0.015, false alarm +0.012 |
| p6_cap1 (P1's cap) | +0.013 (+0.005 to +0.043) | -0.009 | better |
| p6_sqrt (sqrt class balance) | +0.014 (-0.009 to +0.030) | +0.000 | no difference shown |
| p6_reg3 / p6_reg2 (shallower trees) | +0.002 / -0.005 | -0.004 / -0.016 | no difference shown |
| p6_rule_only_drop | -0.004 (-0.045 to +0.010) | +0.002 | no difference shown |
| combinations (drop, cap, augment, reg3) | -0.022 to +0.017 | up to +0.090 | none better |

`p6_aug60` is the only setting that improves macro-F1 on both fold seeds without raising false
alarm on either. Stacking levers did worse than any one of them alone. RANGE_CHECK (0.31) and
OFF_BY_ONE (0.51) did not move in any candidate. Augmentation cannot add signal the features do
not carry, so P2 (features) is still the lever for those two.

**The candidate against the served model**, each with its own calibration and bars
(`p6_old_served`, `p6_new_served`; 1,367 real rows, mean of 3 repeats). Both use bars fitted on
these same out-of-fold rows, so both are optimistic by about the same amount:

| | Served (8860b506) | Candidate (4fd55a25) |
|---|---|---|
| Estimable macro-F1 (7 classes) | 0.635 | **0.652** (+0.017, 95% +0.004 to +0.035) |
| Macro-F1, all 11 classes | 0.462 | 0.532 |
| False alarm on real OTHER_ERROR | 0.033 (33/998) | 0.035 (35/998) |

| Class | Real rows | Served P / R / F1 | Candidate P / R / F1 |
|---|---|---|---|
| ARRAY_BOUNDS | 92 | 0.81 / 0.72 / 0.76 | 0.82 / 0.72 / 0.77 |
| INT_OVERFLOW | 66 | 0.92 / 0.91 / 0.92 | 0.90 / 0.92 / 0.91 |
| LOOP_BOUNDARY | 26 | 0.57 / 0.81 / 0.67 | 0.62 / 0.81 / 0.70 |
| OFF_BY_ONE | 92 | 0.78 / 0.38 / 0.51 | 0.78 / 0.38 / 0.51 |
| OTHER_ERROR | 998 | 0.89 / 0.83 / 0.86 | 0.89 / 0.82 / 0.86 |
| RANGE_CHECK | 27 | 1.00 / 0.19 / 0.31 | 1.00 / 0.19 / 0.31 |
| UNINITIALIZED_VAR | 55 | 0.83 / 0.27 / 0.41 | 0.64 / 0.42 / **0.51** |
| STALE_EXIT | 8 | not estimable (F1 0.31) | not estimable (0.29) |
| ASSIGN_VS_COMPARE | 1 | not estimable | not estimable |
| MISSING_BASE_CASE (rule) | 1 | not estimable | not estimable |
| WRONG_LOOP_DIR (rule) | 1 | not estimable | not estimable |

By the harness rule this is "no difference shown", not "better": macro-F1 rises with its interval
above 0, but false alarm is 2 rows in 998 higher. The gain is mostly UNINITIALIZED_VAR (recall 0.27
to 0.42) and LOOP_BOUNDARY.

Model: `execution` sha256 `4fd55a25c6e72297…`, profile `plain_reg`, temperature 1.0, threshold
0.63, bars ARRAY_BOUNDS 0.50, INT_OVERFLOW 0.15, LOOP_BOUNDARY 0.30, UNINITIALIZED_VAR 0.35. Trained
on 2,680 rows (train 2,475, dev-gold 205); the row ids are in `training_row_ids.txt`. Grouped
cross-validation macro-F1 is 0.805 ± 0.027 (served: 0.804 ± 0.022). The largest class still holds
more than 0.15 of training weight (G8 fails as before).

Reproduce:

```bash
python scripts/train_xgb_misconception.py --profile plain_reg --models-dir <dir> \
    --real-augment '{"target": 60, "max_factor": 2, "k": 5, "swap": 0.5, "weight": 0.5}'
python scripts/tune_class_thresholds.py --models-dir <dir> --write
```

Restore the candidate for a later comparison (the golden fixture then needs `make_model_golden.py`):

```bash
git checkout f4b02d7 -- data/misconception_dataset/models
```

**Development-set read (one, logged as `p6` in `holdout_evaluations.jsonl`, 662 rows).** Full
runtime, against the served `pr17` run, by the `EVAL_PROTOCOL.md` section 6 rule:

| Full runtime | pr17 (served) | p6 (this candidate) | Rule |
|---|---|---|---|
| Problem-weighted macro-F1, all rows | 0.679 | 0.684 | higher: met |
| Precision when it names a class, all rows | 0.895 (85/95) | 0.858 (91/106) | not lower: **failed** |
| False alarm on OTHER, all rows | 0.011 (5/460) | 0.020 (9/460) | not higher: **failed** |
| Without tl-progpedia-00000039 | 0.695 / 0.806 / 0.017 | 0.698 / 0.795 / 0.021 | same two failures |

Recall rises from 0.421 to 0.450 (85 to 91 of 202). Per-class F1 changes: ARRAY_BOUNDS 0.70 to 0.72,
LOOP_BOUNDARY 0.86 to 0.90, UNINITIALIZED_VAR 0.42 to 0.44, STALE_EXIT 0.33 to 0.29 (4 rows). The
others are unchanged: OFF_BY_ONE 0.21, RANGE_CHECK 0.15, INT_OVERFLOW 0.63, OTHER_ERROR 0.88.
**By the rule, the model swap does not merge.** The same direction as on the training side: more
recall bought with a few more false alarms.

**Bank benchmark** (`reports/bank_benchmark.md`, 273 verified single-edit bugs on the 40 bank
problems students see; the scorer now applies the rule-only mask and, for the style-held-out
retrain, the model's own augmentation):

| | 8860b506 | 4fd55a25 |
|---|---|---|
| All programs: accuracy / macro-F1 | 0.963 / 0.974 | 0.967 / 0.976 |
| False alarm on OTHER | 0/40 | 0/40 |
| Solution style held out: accuracy / macro-F1 | 0.958 / 0.968 | 0.958 / 0.968 |

The only difference is one more RANGE_CHECK program found. On bank code the rules decide 181 of 273
programs: repair-first 106, narrow repair 47, class rules 28. Every MISSING_BASE_CASE (7) and
WRONG_LOOP_DIR (21) program is caught by its class rule, so making those classes rule-only costs
nothing on the problems students attempt. The classifier decides 92: OTHER_ERROR 40,
LOOP_BOUNDARY 29, ARRAY_BOUNDS 13, and a few others.

---

## 2026-11-22: P1 synthetic-to-real candidates: no change to the served configuration

No new model. Twelve candidates from `docs/MODEL_IMPROVEMENT_PLAN.md` P1 were scored with
`scripts/eval_candidate_oof.py`, on the train split only; the held-out split was not read. Every
candidate uses the same setting: calibration refitted, bars cross-fitted and narrow-repair records
on. The reference `p1_base` is the served configuration in that setting. Full tables are in
[`reports/candidates/p1_candidates.md`](../data/misconception_dataset/reports/candidates/p1_candidates.md).

**Two changes to the measurement first, made after the first P1 run showed the problem:**

- **Macro-F1 over the estimable classes only.** The plain real-row macro-F1 averages 11 classes, and
  four of them have 1 to 8 real rows. One prediction on a one-row class moves it by 0.09. For
  example, `p1_base` scored 0.571 on the mean of the repeats but 0.497 to 0.568 per repeat. The
  selection score is now macro-F1 over the 7 classes with 10 or more real rows. The old figure stays
  in every report.
- **A paired cluster bootstrap replaces the spread over repeats.** The 1,367 real rows come from
  only 24 problem clusters, and on real rows alone the three repeats give the same partition. Each
  candidate is now compared with the reference on the same rows, with a 95% interval from
  resampling whole clusters (2,000 resamples). "Better" needs that interval above 0 and false
  alarm not higher.

Estimable macro-F1, candidate minus `p1_base` (0.608):

| Candidate | Change | Estimable macro-F1 | Difference (95%) | False alarm difference | Verdict |
|---|---|---|---|---|---|
| p1_cap_1 | at most 1 synthetic row per real row (classes with 20+ real rows) | 0.621 | +0.014 (+0.005 to +0.067) | -0.008 | better |
| p1_w_big_025 | synthetic weight 0.25 for the four classes with 50+ real rows | 0.623 | +0.015 (-0.007 to +0.088) | -0.006 | no difference shown |
| p1_w_big_000 | synthetic weight 0 for those four classes | 0.618 | +0.010 (-0.005 to +0.062) | -0.025 | no difference shown |
| p1_w_big_050 | synthetic weight 0.5 for those four classes | 0.614 | +0.007 (-0.002 to +0.078) | -0.003 | no difference shown |
| p1_drop_style | without six features that separate synthetic from real rows | 0.614 | +0.006 (-0.032 to +0.021) | -0.012 | no difference shown |
| p1_cap_3 | at most 3 synthetic rows per real row | 0.609 | +0.002 (-0.017 to +0.027) | -0.022 | no difference shown |
| p1_w_all_025 | every synthetic row at weight 0.25 | 0.608 | +0.001 (-0.012 to +0.071) | -0.014 | no difference shown |
| p1_drop_testcount | without `evidence.n` (the problem's test count) | 0.606 | -0.002 (-0.042 to +0.005) | -0.015 | no difference shown |
| p1_w_all_050 | every synthetic row at weight 0.5 | 0.576 | -0.031 (-0.056 to +0.042) | +0.030 | no difference shown |
| p1_real_only | real rows only | 0.571 | -0.036 (-0.074 to +0.015) | -0.027 | no difference shown |
| p1_drop_n_incr | without `evidence.n` and the `++` count | 0.584 | -0.024 (-0.063 to -0.003) | +0.063 | worse |

What it shows:

- **The P1 passing check is not met.** The check needs a clear gain, false alarm at 0.03 or less,
  and a narrower gap for two of OFF_BY_ONE, RANGE_CHECK and UNINITIALIZED_VAR. The only nominal
  "better" is `p1_cap_1` at +0.014, a third of the plan's +0.05. With 12 comparisons, about one
  would pass at the 95% level by chance alone. RANGE_CHECK has real F1 0.31 in every candidate, and
  OFF_BY_ONE stays between 0.49 and 0.53. Reweighting and capping synthetic rows do not move the
  weak classes.
- **Synthetic rows earn their place for LOOP_BOUNDARY.** Without them its real F1 falls from 0.59
  to 0.27. Over all estimable classes, real-only is not clearly worse.
- **Synthetic and real rows are told apart at AUC 0.977.**
  [`reports/shift_synthetic_real.md`](../data/misconception_dataset/reports/shift_synthetic_real.md)
  has the details. Inside a class the leading features are `evidence.n` (12 tests on a typical real
  row, 9 on a synthetic one) and the `++` count. Dropping `evidence.n` changes nothing measurable.
  Dropping the `++` count as well hurts and doubles false alarm, so that count carries real signal.
- **The intervals are wide because there are 24 real problem clusters.** Even a +0.05 gain could
  fail to clear them. That is a limit of the data, not of the harness.
- **Decision.** The served configuration stays. `p1_cap_1` is carried to P5 as an option, to be
  scored again beside whatever P2 and P3 produce. P2 (features) and P3 (real rows) are the levers
  for OFF_BY_ONE, RANGE_CHECK and UNINITIALIZED_VAR.
- **The baseline tables above were re-scored.** The P0 baselines were scored again to store their
  real-row decisions. Their figures are unchanged.

---

## 2026-11-22: P0 baseline on real rows (no model change)

No new model. This entry records the baseline that every later candidate in
`docs/MODEL_IMPROVEMENT_PLAN.md` is compared against, measured with the new harness
`scripts/eval_candidate_oof.py`. The harness runs grouped out-of-fold on the train split: 3 folds by
problem cluster, 3 repeats, 1,367 real and 1,107 synthetic rows. Each row goes through
`runtime_decision`. The held-out split was not read. Full tables are in
[`reports/candidates/candidates.md`](../data/misconception_dataset/reports/candidates/candidates.md).

| Candidate | Real macro-F1, per repeat (mean ± sd) | Real macro-F1, mean of repeats | All rows | False alarm, real OTHER |
|---|---|---|---|---|
| `served`: served bars, no narrow-repair records | 0.516 ± 0.034 | 0.495 | 0.805 | 0.033 (33/998) |
| `served_runtime`: plus narrow-repair records | 0.539 ± 0.037 | 0.522 | 0.813 | 0.034 (34/998) |
| `served_crossfit`: bars refitted per fold | 0.526 ± 0.034 | 0.506 | 0.804 | 0.070 (70/998) |

- **The P0 check passes.** `served` gives 0.495 on the mean of the repeats. That is the
  configuration the 15 Nov entry measured as 0.50 ± 0.03.
- **The served bars are optimistic.** They were fitted on these same out-of-fold rows.
  Refitting them per fold on the other folds keeps macro-F1, but false alarm doubles to 0.070.
  New candidates use `cross_fit`.
- **Narrow-repair records.** They come from the untracked cache
  `cache/counterfactual/evidence_extra.jsonl`. The narrow-repair stage fired on 26 real rows and
  was right on 22. It lifts OFF_BY_ONE real F1 from 0.33 to 0.51.
- **Class rules.** On real rows they fired twice, both wrong (`bl-t2-tr-223`, `bl-tr-016`). On
  synthetic rows they were right 86 of 87 times. This matches the plan's diagnosis (P4).
- **Classes too small to score.** ASSIGN_VS_COMPARE, MISSING_BASE_CASE and WRONG_LOOP_DIR have 1
  real row each and STALE_EXIT has 8, so the reports mark them "not estimable".
- **Real/synthetic split from the next retrain.** `metrics_v1.json` gains per-class out-of-fold
  scores split into real and synthetic rows (`per_class_real`, `per_class_synthetic`,
  `macro_f1_oof_real`). The served file is unchanged until then.

---

## 2026-11-22: Gate 4 decision: PR #17 merges (served model becomes 8860b506)

Decided by the rule in `docs/EVAL_PROTOCOL.md` section 6, written on 16 Nov before any of these
numbers existed, applied to the Gate 3 report (`reports/heldout_eval.md`, 662 shared rows of the
development set; reproduced to three decimals by Umaima on #21). Nothing in either model was
changed between that report and this decision.

| Full runtime | Problem-weighted macro-F1 | Precision when it names a class | False alarm on OTHER |
|---|---|---|---|
| audited (0af477c2), all rows | 0.627 | 0.804 (86/107) | 0.026 (12/460) |
| **#17 (8860b506), all rows** | **0.679** | **0.895 (85/95)** | **0.011 (5/460)** |
| audited, without tl-progpedia-00000039 | 0.641 | 0.683 (28/41) | 0.031 (9/290) |
| **#17, without tl-progpedia-00000039** | **0.695** | **0.806 (29/36)** | **0.017 (5/290)** |

Rule: higher problem-weighted macro-F1, precision not lower, false alarm not higher, in both
scopes. All six hold, so #17 merges. Row-weighted macro-F1 agrees (0.574 against 0.484; 0.541
against 0.480), so the 0.468 floor of the problem-weighted metric does not decide it.

What the decision does not establish, and what comes with the model:

- **Development evidence only.** The set has been scored many times, and the exclusion of the
  CodeNet RANGE_CHECK mutants (`stu-cn-rc-`) was chosen with its results (2026-11-14 and 11-15
  entries). The independent number is Gate 6, on the confirmatory set.
- **Recall is unchanged.** Named-class recall is 0.421 against 0.426 (85/202 against 86/202); #17
  abstains on 7.7% of rows against 0.5%. OFF_BY_ONE and RANGE_CHECK are still rarely caught.
- **Training composition:** 2,475 training rows, 1,367 real-source and 1,108 synthetic (44.8%,
  up from 40.7%), plus 205 dev-gold rows (`calibrator.json`, `variants.execution.fitted_on`). Row
  ids were not recorded (the model predates the trainer's row list); the manifest says so.
- **Deviations from the dataset master plan,** as listed in the protocol section 7: per-class
  bars (ARRAY_BOUNDS 0.50, INT_OVERFLOW 0.20, LOOP_BOUNDARY 0.20, UNINITIALIZED_VAR 0.55) where
  the plan allows one global threshold; the largest class holds 0.518 of training weight against
  a 0.15 cap; the RANGE_CHECK exclusion chosen with held-out results.
- **Served under the decision-source contract.** #17 was scored through its own code, which
  reported 1.0 for a rule decision. Merged onto main, its three rule stages report their measured
  precision instead: class rules 0.934 (126/129, mostly synthetic rows), repair-first 0.816
  (102/115), narrow repairs 0.722 (36/42). This changes no scored label: no rule decision in the
  run was cancelled by the missing-feature guard, the one place the old and new code differ. A
  narrow-repair decision now starts at hint level 1 (0.722 is under the 0.75 cut).
- **Run-record evidence was a stand-in.** The narrow repairs were scored from the 9 Nov second-set
  cache; the three narrow ops added on 15 Nov never fired in that evaluation.

Revert to the audited model (code stays; the rule stages stay; the bars come from the old
`calibrator.json`):

```bash
git checkout audit-2026-11-15 -- data/misconception_dataset/models
python scripts/make_model_golden.py
python scripts/make_dataset_manifest.py
```

---

## 2026-11-16: held-out report for both systems (no model change)

The held-out report now scores the classifier alone and the full runtime, through the same
`runtime_decision` the backend serves. It covers the served model and the PR #17 candidate on
the 662 rows both data versions share, overall, per class, per problem, and without
`tl-progpedia-00000039`. See `reports/heldout_eval.md`.

- The served model's classifier alone reproduces the supervisor's figures of 15 Nov: 75 of 104
  named predictions right, 75 of 204 named rows found, and 17 of 37 and 17 of 92 without
  problem 39.
- The served full runtime is right on 86 of 107 named predictions and finds 86 of 202 named rows
  (28 of 41 and 28 of 92 without problem 39). The repair-first rule decides 33 rows.
- Two development-set reads, both logged (`holdout_evaluations.jsonl`, tags `audited` and `pr17`).
- Problem-weighted macro-F1 has a floor of 0.468 on this set: 6 of the 22 problems have no named
  row, and always-OTHER scores 1.0 on each.

---

## 2026-11-16: rules for MISSING_BASE_CASE and WRONG_LOOP_DIR (same model files)

Real code almost never shows these two classes: 3 real rows in about 2,600, and none in the
held-out problems, so no model can be trained or scored on them with real data. They are now
decided by rules first (`evidence_rule_override` and `rule_override` in
`backend/app/diagnosis/xgb_classifier.py`); the model still names them when no rule fires.

| Rule | Dataset rows | Bank benchmark |
|---|---|---|
| MISSING_BASE_CASE: the compiler's `-Winfinite-recursion` warning | 43 of 43 right | 6 of 6 |
| MISSING_BASE_CASE: the base-case repair passes every test, the program recurses, and the first failing test crashed or timed out | 17 of 19 | 7 of 7 |
| (not used) the base-case repair passes with no crash or timeout | 4 of 14 | 0 of 1 |
| WRONG_LOOP_DIR: the downward-to-upward repair passes every test, also in a tie | 66 of 67 | 21 of 21 |
| WRONG_LOOP_DIR: the new upward-to-downward repair (`for_run_downward`) passes every test AND the output is the expected output reversed | no real row qualifies | not in the cached records |

- The rules were written from the class definitions and then counted; nothing was fitted. Nearly
  all of the evidence is synthetic, because that is the only evidence there is.
- A lone base-case repair (no crash, no timeout) used to name MISSING_BASE_CASE through the
  repair-first rule. It no longer does: it was right 4 times in 14.
- `for_run_downward` covers a task that wants the reverse order (bank CP11) written with an
  upward loop. On 2,233 real failing programs that edit made every test pass on up to 40, none
  of them WRONG_LOOP_DIR (33 were OTHER_ERROR), so it counts only with a reversed output, which
  none of those 40 printed.
- Scores are unchanged, because no rule fires on a held-out row and the bank programs of these
  classes were already right: held-out accuracy 0.778, macro-F1 0.582; bank 0.963 and 0.965.
- Checked through the live path: a recursion with no base case, a recursion that skips its base
  case for odd inputs, and an upward loop where the task wants a downward one all come out right.

Also measured, on grouped out-of-fold real training rows: lowering the OFF_BY_ONE bar does not
buy recall. From the current rule to a bar of 0.1, precision goes 0.77, 0.50 (0.5), 0.30 (0.3),
0.14 while recall goes 0.22, 0.23, 0.24, 0.27. The misses are not the model being cautious; the
features do not separate those programs from other wrong answers.

Two bank benchmark "errors" are label noise in the benchmark, not model errors: an off-by-one
edit that removes the `- 1` from a recursive call makes the recursion endless, and the system
calls that MISSING_BASE_CASE.

---

## 2026-11-15: regularised model on a wider bank + two more narrow repairs (served)

What changed, in the order it was done:

1. **Two more narrow repairs** (`scripts/repair_extra.py`, `NARROW_REPAIR_OPS`):
   `for_add_missing_step` (a `for` loop with no step whose body never writes the loop variable) for
   STALE_EXIT, and `range_test_swap_and_or` (`x >= 1 || x <= 10`: one variable tested from both
   sides with the wrong joiner) for RANGE_CHECK. On the 707 real CodeNet failures they had a
   candidate on 8 programs and fired on none; on the held-out rows they had a candidate on 68 and
   fired once, correctly.
2. **352 more bank training rows** (`annotations/tier0e_bank_student_cd.jsonl`, rows
   `stu-cpNN-cXX` / `-dXX`): two further beginner-style solutions per bank problem
   (`scripts/student_specs_c.py`), one injected bug per class
   (`scripts/build_bank_synthetic.py`), each verified by running the bank tests. Bank rows per
   class went from (A/B styles) INT_OVERFLOW 2, WRONG_LOOP_DIR 4, ARRAY_BOUNDS 8, STALE_EXIT 11 to
   10, 17, 15, 58. One generated row (`stu-cp26-c01`) was removed: its loop operator had matched
   the call `cost_for(` as a `for` loop, which `test_applicability` caught; the operators now
   require a real loop keyword. ARRAY_BOUNDS, INT_OVERFLOW and MISSING_BASE_CASE stay thin: few bank problems
   use fixed arrays, large values or recursion.
3. **Re-merge.** `merge_dataset.py` was run on the current lane files: 3,697 rows (3,352 before).
   Besides the 352 new rows it drops 7 old ones as `identical_code_tie` (identical programs whose
   labels disagree after the signed relabels of PR #11; the committed files had been edited by
   hand instead of re-merged). No label or split of a remaining row changed. The held-out test
   has 662 human-labelled rows (was 664).
4. **`plain_reg` profile** (`n_estimators=200, max_depth=4, learning_rate=0.1, subsample=0.7,
   colsample_bytree=0.5, min_child_weight=5, reg_lambda=10, gamma=0.5`), same rows and weights as
   `plain`. Why: on the real training rows `plain` fits at macro-F1 0.99 and scores 0.48 grouped
   out-of-fold; `plain_reg` fits at 0.80 and scores 0.53. Chosen among seven settings on two
   train-side checks only (grouped out-of-fold on real rows; bank programs with their solution
   style held out).
5. **The CodeNet RANGE_CHECK mutants are left out** (`PLAIN_EXCLUDED_PREFIXES = ("stu-cn-rc-",)`).
   With them the same profile named RANGE_CHECK at precision 0.31 on the held-out rows and raised
   false alarms to 3.9%; without them 1.00 and 1.5% (measured before the one-row correction above). This choice used held-out results (this
   entry and 2026-11-14), so it is not a blind one.

Served: `execution`, sha256 `8860b506160ed29c…`, temperature 1.0, abstain threshold 0.63, bars
ARRAY_BOUNDS 0.50, INT_OVERFLOW 0.20, LOOP_BOUNDARY 0.20, UNINITIALIZED_VAR 0.55. Trained on
2,680 rows (train 2,475, dev-gold 205); grouped cross-validation macro-F1 0.804 ± 0.022. On the
real out-of-fold rows alone the system scores macro-F1 0.50 with the bars (0.48 without); that
figure moved by 0.03 between two trainings that differed by one row, so read it as 0.50 ± 0.03.

**Bank benchmark** (`scripts/eval_bank_benchmark.py`, 273 verified single-edit bugs on the 40 bank
problems, none of them a training row; `reports/bank_benchmark.md`):

| System | Accuracy | Macro-F1 | Precision when it names one | Recall | False alarm on OTHER |
|---|---|---|---|---|---|
| 2026-11-14 system | 0.828 | 0.881 | 0.984 | 0.798 | 0/40 |
| + two repairs, old model | 0.967 | 0.970 | 0.991 | 0.961 | 0/40 |
| this entry | 0.963 | 0.965 | 0.982 | 0.957 | 0/40 |
| this entry, solution style held out of training | 0.953 | 0.943 | 0.976 | 0.942 | 0/40 |

Per class with the style held out (F1): ASSIGN_VS_COMPARE, INT_OVERFLOW, STALE_EXIT,
UNINITIALIZED_VAR, WRONG_LOOP_DIR 1.00; OTHER_ERROR 0.96; OFF_BY_ONE 0.95; LOOP_BOUNDARY 0.93;
RANGE_CHECK 0.90; ARRAY_BOUNDS 0.88; MISSING_BASE_CASE 0.75 (3 programs). These are upper
estimates: every bug is one clean edit to a correct solution, and the STALE_EXIT bugs have the
shape the new repair was written for.

**Held-out real problems** (662 rows, repair rules included in both columns):

| System | Accuracy | Macro-F1 | Precision when it names one | Recall | False alarm on OTHER | Abstain |
|---|---|---|---|---|---|---|
| old model (`0af477c2…`) | **0.816** | 0.525 | 0.807 (92/114) | 0.455 | 0.026 (12/460) | 0.003 |
| this entry | 0.778 | **0.582** | **0.896** (86/96) | 0.426 | **0.011** (5/460) | 0.077 |

Per class F1, old to new: ASSIGN_VS_COMPARE 0.86 to 1.00, LOOP_BOUNDARY 0.81 to 0.86, STALE_EXIT
0 to 0.33 (4 rows), OFF_BY_ONE 0.19 to 0.21, UNINITIALIZED_VAR 0.40 to 0.42, ARRAY_BOUNDS 0.73 to 0.70,
OTHER_ERROR 0.89 to 0.88; INT_OVERFLOW 0.63 and RANGE_CHECK 0.21 unchanged.

How to read it. The new model is more careful: when it names a misconception it is right more
often and it accuses fewer OTHER programs, but it abstains on 8% of outside programs (the rule
engine then decides), which is why plain accuracy is lower. Macro-F1 is +0.057, above the +0.05
the master plan calls meaningful, on a test set that has been scored many times; RANGE_CHECK and
OFF_BY_ONE on outside code are still caught about one time in ten. On the bank, which is what
students attempt, the two systems are level and both are far better than a week ago.

Revert to the previous model (code stays; the bars then come from the old `calibrator.json`):

```bash
git checkout <commit before this entry> -- data/misconception_dataset/models backend/tests/fixtures/model_golden.json
```

---

## 2026-11-14: per-class bars + narrow second-set repairs (same model files)

- The boosters are unchanged (execution sha256 `0af477c2…`, the 2026-11-09 revert point). Two
  decision rules were added around the model:
  1. **Per-class bars** (`class_thresholds` in `calibrator.json`, `decide` in
     `backend/app/diagnosis/xgb_classifier.py`): INT_OVERFLOW 0.15 and LOOP_BOUNDARY 0.15. A class
     that clears its bar is reported even when OTHER_ERROR is more probable. Fitted by
     `scripts/tune_class_thresholds.py` on grouped out-of-fold predictions over the training
     problems only (1,368 real rows); a bar is kept only at precision 0.5 or more, with a class F1
     gain and no macro-F1 loss. Out-of-fold macro-F1 0.467 to 0.480.
  2. **Narrow second-set repairs** (`NARROW_REPAIR_OPS`; the worker writes `cf_narrow`): when no
     first-set repair passes every test, four `repair_extra` edits may name a class
     (`enlarge_every_array`, `output_+-1_added`, `chained_compare_split_all`, `while_add_update`).
     Chosen from the cached second-set evidence on train + dev problems, where they were right on
     16/18, 17/21, 2/2 and 1/1 real rows. The rest of that set stays unused (it passes every test
     on many OTHER rows, see docs/6-nov.md section 16).
- Held-out problems, same 664 rows, repair-first rule included in every column:

| System | Accuracy | Macro-F1 | Precision when it names one | Recall | False alarm on OTHER |
|---|---|---|---|---|---|
| before | 0.804 | 0.480 | 0.796 (86/108) | 0.422 | 0.026 (12/460) |
| + bars | 0.807 | 0.492 | 0.793 (88/111) | 0.431 | 0.026 |
| + bars + narrow repairs | **0.812** | **0.513** | 0.798 (91/114) | 0.446 | 0.026 |

  Per class (F1 before to after): INT_OVERFLOW 0.53 to 0.63, LOOP_BOUNDARY 0.80 to 0.81,
  OFF_BY_ONE 0.14 to 0.19, RANGE_CHECK 0 to 0.15 (2 of 24), OTHER_ERROR 0.88 to 0.89; ARRAY_BOUNDS
  0.73, ASSIGN_VS_COMPARE 0.86, UNINITIALIZED_VAR 0.37 and STALE_EXIT 0 (4 rows) unchanged.
- How to read it: +0.033 macro-F1 is below the +0.05 the master plan calls meaningful, and this
  held-out set has been scored many times, so treat it as directional. It is kept because both
  rules were fixed on training problems, false alarms did not rise, and each named class comes
  with a reason (a bar, or the edit that passes every test).
- Deviations from the master plan (section 11): it allows one global threshold because dev-gold
  has about five rows per class; these bars are fitted on out-of-fold training rows instead.
- The narrow numbers come from cached evidence where the full second set ran first; live, only
  the narrow edits run, so a narrow edit can fire where an earlier wide edit used to stop the
  search. Expect slightly more narrow hits than measured.
- Revert: remove `class_thresholds` from `calibrator.json` (the model then uses the global
  threshold), and `git checkout <previous commit> -- backend/app/analysis/model_runner.py` to drop
  the narrow rule.

Also tried on 2026-11-13/14 and **not** served:

- Class weights (none / sqrt / full, real-only sqrt, OTHER down-weighted): "none" won on grouped
  cross-validation; the others raise rare-class recall and lower precision.
- Real-code mutants without the RANGE_CHECK ones (`stu-cn-*`, agent CodeNet rows removed):
  cross-validation macro-F1 0.79, but on the held-out rows at its own threshold (0.66) accuracy
  0.753, macro-F1 0.475, INT_OVERFLOW 0 of 9, 11% abstained. Roughly level with the served model
  at 0.44. With RANGE_CHECK mutants it flagged 58% of OTHER programs on the held-out CodeNet
  problems.
- Mining: 16,520 real CodeNet programs on 9 training problems gave 20 new repair-verified bugs
  (13 RANGE_CHECK, 6 ASSIGN_VS_COMPARE, 1 WRONG_LOOP_DIR); served model 15/20, mutant model 16/20.

---

## 2026-11-09: sqrt class weights + CodeNet data (rejected, not served)

- Trained on 2,185 rows: the revert-point data plus 707 agent-labelled CodeNet failures (9 training
  problems) and 268 verified single-edit CodeNet mutants for the rare classes, with sqrt class weights
  (picked over none/full by grouped cross-validation on the training problems only).
- Cross-validation looked better (execution macro-F1 0.765 vs 0.70), and the largest class fell from
  56% to 27% of the training weight.
- On the held-out problems it was worse than the revert point, on the same 664 rows:

| Model | Accuracy | Precision when it names one | Recall | False alarm on OTHER | Abstain |
|---|---|---|---|---|---|
| revert point (threshold 0.44) | **0.788** | 0.721 (75/104) | 0.368 | 0.026 | 0.008 |
| this model (its threshold 0.75) | 0.595 | 0.902 (74/82) | 0.363 | 0.015 | 0.307 |
| this model, no threshold | 0.762 | 0.608 (93/153) | 0.456 | 0.102 | 0 |

  On the two held-out CodeNet problems it flagged 31% of the OTHER programs (the revert point: 3%).
  The mutants and class weights taught patterns that real code does not share. Model sha256
  `8c7c9a7095ba3724…`; files not committed.

---

## 2026-11-09: plain profile, execution variant (revert point)

- Commit: the commit that adds this entry (`git log -- docs/MODEL_LOG.md`).
- Taxonomy tl-cpp-v2, 11 labels; trainer `scripts/train_xgb_misconception.py --profile plain`
  (no class weights); 1,349 training rows.
- Served variant: `execution` (temperature 1.4, abstain threshold 0.44).
- Grouped cross-validation on the training problems: macro-F1 0.70 (out of fold), 0.68 ± fold spread.

Held-out problems (525 real failing programs on 20 problems never seen in training; labels are the
independent annotator agents' consensus; `data/misconception_dataset/reports/heldout_eval.md`):

| System | Accuracy | Precision when it names a misconception | Misconception recall | False alarm on OTHER |
|---|---|---|---|---|
| Always OTHER_ERROR | 0.667 | – | 0.000 | 0.000 |
| **execution** | **0.785** | **0.807** (71/88) [0.71, 0.88] | 0.406 (71/175) | 0.026 (9/350) |
| best (old default) | 0.659 | 0.143 (1/7) | 0.006 | 0.014 |

With the two held-out CodeNet problems added (664 rows, 22 problems): accuracy 0.788, precision
0.721 (75/104), recall 0.368. On those CodeNet problems alone precision is 0.25 (4/16): the model
is weaker on problem styles it has not seen.

What it means: when this model names a misconception it agrees with the annotators about 4 times in 5,
but it names one for only about 2 in 5 of the programs that have one.

Through the real submission path with the shipped defaults (`model_first`, execution variant, run
records on): a simulated classroom of 7 students, 161 verified attempts. On the 116 failing attempts
it reached accuracy 0.759, precision 0.787 (63/80) and recall 0.778 (63/81). Across all 161 attempts
accuracy is 0.826, and every one of the 45 correct programs was left clean. The old rule-engine default
scored precision 0.400 on the same attempts. It still names a misconception for 9 of the 35 OTHER
failures. Each diagnosis takes about 48 s, so it runs on the background worker.

Files (sha256):

| File | sha256 |
|---|---|
| xgb_execution_v1.json | 0af477c27ce3955dd9343bb5db2f47aa46778c2816c370bdc20af35bb98790e2 |
| xgb_best_v1.json | faba7929e8cc617ec9f67154fb828d31898b4ce17b1cf78cf48c2121d60dc5cc |
| xgb_common_v1.json | 98a71f1c1a0dce9f4edfb024b4799afe05359bdcdad74674666382370982006a |
| xgb_v1.json / xgb_masked_v1.json | eb6566ac5e923cc7513e9948a24ed25c66675cc83012614954fb7cc1d34343bc |
| calibrator.json | ddc9489364f39934d101d445439db7d2ed315bddbca46decdd525b9a5ec1190e |
| label_encoder.json | 5b0628c4f9a183d56f4854efe273e32ce14f45e52fc0afcaeef40b2d5551901a |
| metrics_v1.json | d0fd18fdde6528f46dbb0919fde9672562213423e0b61e55fef1a3ebed5e81a7 |

Data files at tag `audit-2026-11-15` (`c62f8ba`), computed with
`git show audit-2026-11-15:<path> | sha256sum` (added 20 November):

| File | sha256 |
|---|---|
| annotations/labels.jsonl | 460729f9fba6ff161d6993c4ea3761b014fc1b0ecabc498519c4e3f046ce58bf |
| features/features.csv | 7e0b6e1291f648bd77a705ab69f58d203afce1ed2e6e85211711b8ea9b8f59ca |
| splits/splits.csv | 8f340a4b7d06a99ab110e85750205183db4563d79ca10c61f4866222720de40f |

What this cannot prove. The served model was trained on 1,349 rows (`n_train` in `metrics_v1.json`,
with 208 dev-gold rows held out, 1,557 in all). The ids of those rows were never recorded. Selecting
rows the way the plain profile does (train split, human-labelled real rows, the three allowed
synthetic families) from the files at the tag gives 2,184 train rows (1,368 real-source, 816
synthetic), not 1,349. The data files were re-merged after the model was trained, so the hashes above
identify the pool as committed, not the rows the model used. The split of the 1,349 into 800
real-source and 549 synthetic comes from the team's work plan of 16 November and cannot be checked
from the committed files. Models trained from now on write `training_row_ids.txt` and list its hash in
`dataset_manifest.json`, so this limit applies to this model only.
