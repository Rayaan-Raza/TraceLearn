# TraceLearn parallel work plan: model competence, evaluation and student history

Written 2026-12-06. It replaces the open items of `docs/MODEL_IMPROVEMENT_PLAN.md` (22 Nov). Owners: **Rayaan** (model and runtime), **Eman** (measurement and evaluation), **Umaima** (data and learner model).

The plan has two phases.
- **Phase 1** has three tracks. They run fully in parallel and merge into the `test` branch in any order. Nothing merges into `main` until the release check in section 8 passes. Each person owns their files, works against the contracts in section 4, and checks their work with tests they can run alone.
- **Phase 2** is one short integration week that needs all three.

---

## 1. Where we are

- **The served model** is XGBoost `execution`, `8860b506`, with 187 features. It runs model-first, with rules as the fallback. On real held-out code: precision 0.89, recall 0.42, problem-weighted macro-F1 0.68.
- **Real-row out-of-fold macro-F1 is about 0.50.** OFF_BY_ONE and RANGE_CHECK are caught about 1 time in 10 on real code.
- **Every lever since 22 Nov has failed.** About 30 candidates were tried: synthetic weights and caps, class weights, real-row augmentation, 3,124 fix pairs, the OUTPUT_FORMAT split, mined CodeNet bugs. Each moved real macro-F1 by ±0.02, inside the noise. None was served.
- **Student history cannot change a C++ diagnosis today,** and the claim that history-aware beats current-only has no valid evaluation (section 3).

## 2. Why the model is stuck

1. **Only 24 real problem clusters.** The unit of generalisation is the problem. 4 clusters hold 590 of the 1,367 real rows. Reweighting rows cannot add problems, and with so few problems even a +0.05 gain sits inside the bootstrap interval.
2. **Training rows teach what the repair rule already decides.** The mean `repair.n_fix_all` is 0.56–0.88 on synthetic and mined rows, against 0.04–0.17 on real rows. Most real OFF_BY_ONE and RANGE_CHECK rows are in the slice where **no single repair passes**, and there the model has almost nothing to go on.
   - The mined rows of commit f738030 are labelled by `n_fix_all==1`, which is circular.
   - The 3,124 fix pairs were also labelled through repairs.
3. **The test-outcome signal is barely used.** Only the first failing test is described (`tracelearn_features/execution.py:161-211`). Nothing records which inputs fail (the extremes or the middle), how the output is wrong (±1 element, ±1 value), or where a partial repair lands.
4. **The biggest data source is untouched.** `G:\TraceLearn\Datasets_RAW\codenet_full\Project_CodeNet.tar.gz` (8.3 GB) holds **4,054 problems**, and **3,867** of them have tests in `derived/input_output`. About 430 are extracted. The metadata CSVs (`submission_id, problem_id, user_id, date, language, status, …`) allow same-user Wrong Answer → Accepted pairs across hundreds of new problems.

## 3. Flaws found (audited on `origin/main` a61b9d3; ✔ = checked by hand)

### 3.1 Model and evaluation

| # | Sev. | Flaw | Track |
|---|---|---|---|
| F1 | High ✔ | **ARRAY_BOUNDS and recursion gates behave differently in eval and in serving.** `backend/app/diagnosis/applicability.py:110-127` reads `tests.runtime_error_count`, `runtime.crashed` and `tests.timeout_count`. `features.csv` has them; `model_runner.code_features` (`:51-77`) never fills them. Eval rules ARRAY_BOUNDS out where serving cannot (about 90 held-out and 446 train rows), so ARRAY_BOUNDS precision, false alarm and its 0.50 bar are optimistic. | R1 |
| F2 | Med | **Bars are tuned under `override` order without run records.** `scripts/tune_class_thresholds.py:67-74`. It also skips the missing-feature abstention, averages probabilities over repeats (`:133`), and fixes the synthetic multiplier at 1.0 (`:124`). Eval defaults are `override`; `fallback` is served. `candidates/served.json` has `run_records:false`. | R1 (runtime default), E1 (scripts) |
| F3 | Med | **The threshold is refit on the rows it is scored on.** Only the bars are cross-fitted. | E1 |
| F4 | Med | **"Real" is defined two ways.** The trainer and the tuner count 3,123 `repair_verified` rows as real; the harness does not. | E1 |
| F5 | Med | **A 12-class model fails silently.** The KeyError is swallowed at `model_runner.py:157`, and the diagnosis silently goes rules-only. | R1 |
| F6 | Med | **Rule confidence rests on synthetic rows.** `RULE_STAGE_PRECISION["class_rule"]` is 397/408, almost all synthetic; on real rows it is 0 of 1. | R1 |
| F7 | Med | **Lane fingerprints** (`evidence.n` by source: CodeNet 18.6, PROGPedia 11.2, stu-cp 7.7). Every lane is in every fold, so a lane shortcut cannot show up. | E1 |
| F8 | Med | **The merge rule is decided by noise.** "False alarm not higher" on 460 rows: 5 against 8 rejects. `split_fmt_p08` failed by 3 rows at +0.028 macro-F1. | E3 |
| F9 | Low | **f738030 miner** (`scripts/mine_codenet_verified.py:162-165`): circular label, incomplete ablation, no OTHER rows, 156 of 225 rows INT_OVERFLOW. Superseded by U2; do not use it as a training source. | U2 |
| F10 | Low | **Folds are stratified on all labels,** not real ones. The rule guards were chosen on train plus dev_gold. | E1 |

### 3.2 Student history and the learner model

| # | Sev. | Flaw | Track |
|---|---|---|---|
| H1 | Critical ✔ | **History cannot change a C++ diagnosis.** `_model_first` (`confidence.py:122-142`) takes the label and confidence from a `MODEL_PREDICTION`, so the history-aware and current-only results are the same by construction. | R3 |
| H2 | Critical ✔ | **The evaluator cannot measure history.** `evaluator.py` `false_persistent_*` tests `"PERSISTENT" in <misconception label>`, so it is always 0. The classroom scorer only scores `current`. | E4 |
| H3 | Critical | **No valid result.** The only comparison (`data/exports/experiment_summary.json`, 2026-08-23) is 5 synthetic Python students, 15 attempts, stale, with 0 changed predictions. `data/evaluation_sequences` (2 students, 4 attempts) has never been run. The one measured effect of history was harmful: 20 of 35 false accusations before the gate (`docs/6-nov.md:910-925`). | U4 + E4 |
| H4 | High | **The learner state ignores the mode.** States are rules over raw observed support. Sequence evidence and the prior state weigh 0, and hint history is never read. | R3, U3 |
| H5 | High | **Rejected evidence builds toward PERSISTENT.** Static patterns on passing code and UNCERTAIN attempts still count as observed support (`history.py:162-198`). | U3 |
| H6 | High | **Some states can't be reached.** OFF_BY_ONE, UNINITIALIZED_VAR, INT_OVERFLOW and WRONG_LOOP_DIR can never reach IMPROVING or RESOLVED, because no bank problem probes them. NEW never moves to IMPROVING. | U3 |
| H7 | Med ✔ | **Successes are counted again on every pass** (`updater.py:233` subtracts the cumulative count each time). | U3 |
| H8 | Med | **Recurrence is double-counted** (0.20 + 0.05 per event) and ignores how often it happened. | U3 |
| H9 | Med | **Teacher corrections are never read.** REQUIRES_TEACHER_REVIEW cannot be cleared. | U3 |
| H10 | Med | **Async race.** The per-student queue check runs after execution (`submission_service.py:94-98`), so a quick second attempt misses the first's evidence. | U3 |
| H11 | Low | **Python and C++ M02/M03 share keys.** `PREVIOUS_RELATED_CPP` collapses every C++ code into one. C++ weights live outside the frozen YAML. The doc drifts from the code. | U3 |

---

## 4. Contracts (fixed now, so nobody waits for anyone's code)

Change a contract only by editing this section in its own PR, approved by the other two.

**C1. `diff_labelled` training rows** (written by U2, read by everyone in Phase 2)
- **Format:** the same row format as the existing verified lanes read by `scripts/ingest_verified_lanes.py`.
- **Provenance:** `label_origin: "diff_labelled"`, `dataset_source: "CODENET"`, `split: "train"`, and `cluster_id: "cnd-<problem_id>"` (one cluster per problem).
- **Sidecar:** `data/misconception_dataset/lanes/codenet_diff/edits.jsonl`, with `{row_id, fixed_submission_id, edit_script, labeller_version}`.
- **Location:** rows go in `data/misconception_dataset/lanes/codenet_diff/rows.jsonl`. **No re-merge in Phase 1.**

**C2. Longitudinal sequences** (written by U4, read by E4 and R3)
- **Files:** `data/longitudinal/{train,heldout}.jsonl` plus `manifest.json` with sha256.
- **One line per attempt:** `{user_id, seq_index, date, problem_id, language, source_code, tests_ref, status, label | null, label_origin}`.
  - `tests_ref` points to `derived/input_output/data/<pid>`.
  - `label` is a tl-cpp-v2 class or null.
- **Split by user.** No user appears in both files.
- **Fixture:** `tests/fixtures/longitudinal_small.jsonl`, 3 users and 12 attempts, written by Eman in E4 so the harness can be built before U4's data exists.

**C3. Row provenance** (`tracelearn_features/provenance.py`, created by Eman in E1)
- `is_real_row(row)` is true only for human or agent-consensus labels on real student code.
- It is false for `SYNTHETIC`, `repair_verified` and `diff_labelled`.
- Every script imports it. Nobody re-implements it.

**C4. `outcome.*` feature names** (R2)
- **Inputs which fail:** `outcome.fail_at_min`, `fail_at_max`, `fail_extreme_share`, `pass_interior_fail_boundary`.
- **Output shape:** `len_delta_pm1_share`, `lines_delta`, `last_token_only`, `first_token_only`, `num_delta_pm1_all`, `num_delta_sign`, `delta_grows_with_size`, `first_diff_pos_norm`.
- **Partial repair:** `partial_site_{loop_header,condition,index,init,output}`, `partial_fix_share`.
- `truncated`.
- Schema version 1.5.

**C5. History prior interface** (R3)
- `history_prior.adjust(probs: dict[str, float], history: list[ConfirmedDiagnosis], train_prior: dict[str, float], alpha: float = 5.0, lam: float = 0.0) -> dict[str, float]`.
- `ConfirmedDiagnosis = {misconception_id, age_attempts, source: "model"|"rule"|"teacher"}`.
- **`lam = 0` returns `probs` unchanged.** That is the shipped default until Phase 2 tunes it.

---

## 5. File ownership in Phase 1 (no two tracks edit the same file)

| Owner | Files |
|---|---|
| **Rayaan** | `backend/app/diagnosis/applicability.py`, `xgb_classifier.py`, `confidence.py`, new `history_prior.py`; `backend/app/analysis/model_runner.py`; `tracelearn_features/execution.py`, `schema.py`; `scripts/counterfactual_evidence.py`; teacher-page "synthetic evidence" badge in `frontend/` |
| **Eman** | `scripts/tune_class_thresholds.py`, `eval_candidate_oof.py`, `eval_heldout_rows.py`, `train_xgb_misconception.py` (F4 lines only), `calibration.py`; new `tracelearn_features/provenance.py`, `scripts/audit_leakage.py`, `scripts/cleanlab_audit.py`, `scripts/eval_longitudinal.py`; `backend/app/evaluation/`; `scripts/classroom_sim/score.py`; `docs/EVAL_PROTOCOL.md` |
| **Umaima** | `backend/app/learner_model/`, `backend/app/analysis/history_analyzer.py`, `diff_analyzer.py`, `backend/app/services/submission_service.py`, `async_diagnosis.py`, `backend/app/api/teachers.py`, `backend/app/db/models.py` (state key), `config/evidence_weights.yaml`, `docs/LEARNER_STATE_RULES.md`; new `scripts/extract_codenet.py`, `mine_codenet_fixpairs.py`, `label_fix_diff.py`, `build_longitudinal.py`; `data/misconception_dataset/lanes/codenet_diff/`, `data/longitudinal/`, `confirmatory/` |

**Shared files, conflicts expected to be trivial:**
- `requirements.txt` (Eman adds `cleanlab`, Umaima adds `tree-sitter` and `tree-sitter-cpp`).
- `docs/MODEL_LOG.md` (append entries only, newest at the top).

**Nobody regenerates `data/misconception_dataset/features/features.csv` or re-merges the dataset in Phase 1.** R2 writes its features to a separate file (R2.3), and U2 writes a lane file. Phase 2 merges them once.

**Branches.** `main` works and is what we demo, so all of this work goes through `test` first.

```
main ──(created from)──► test ◄── PR ── rayaan/r1-gate-parity
                          ▲   ◄── PR ── eman/e1-harness
                          │   ◄── PR ── umaima/u3-learner-fixes ...
                          └── one PR test → main, only after the release check (section 8)
```

1. **Start every task from `test`:** `git fetch origin && git switch -c <owner>/<task-id>-<slug> origin/test`, e.g. `rayaan/r1-gate-parity`. One branch per task.
2. **Open the PR against `test`, never `main`.** It needs one approving review from someone else on the team, and green CI.
3. **Keep the branch current:** `git fetch origin && git merge origin/test` before asking for review. Fix conflicts on your branch, not on `test`.
4. **Nobody pushes to `main` or `test` directly.** If a fix lands on `main` (for example for a demo), merge `main` into `test` the same day.
5. **`main` changes only by one PR from `test`,** after the release check passes.
6. **Don't build on `feat/mine-real-bugs` or any branch older than `test`.** `feat/mine-real-bugs` is 116 commits behind.

---

## 6. Phase 1: three independent tracks (about 2.5 weeks)

Each task gives its goal, steps, deliverable and a **done-when** check its owner can run alone.

### Track R: Rayaan, model and runtime

**R1. Make serving and evaluation agree** (F1, F2 runtime part, F5, F6). About 3 days.
1. **F1.** Rewrite `_array_bounds_evidence` and `_recursion_evidence` to use only fields filled both in training and in serving: `evidence.ff_crash`, `evidence.fr_crash`, `evidence.sa_oob`, `evidence.ff_timeout` and `semantics.*`.
2. **F2, runtime part.** `xgb_classifier.DEFAULT_RULE_MODE` reads `settings.model_rule_mode`, so it defaults to `fallback`.
3. **F5.** `ModelClassifier.load` raises when a label in `label_encoder.json` is missing from `MODEL_LABEL_TO_BACKEND`. OUTPUT_FORMAT mass folds into OTHER_ERROR beside `mask_rule_only`. `model_runner.py:157` logs and stores `model_error` instead of swallowing the error.
4. **F6.** `RULE_STAGE_PRECISION` becomes `{stage: {"real": (k, n), "synthetic": (k, n)}}`. The stored record gets `evidence_basis`. The teacher submission page shows "rule evidence mostly synthetic" when real n < 10.
5. **Done when:**
   - new `backend/tests/test_gate_parity.py` passes: 20 cached-run-record rows give the same gate result through `features.csv` and through `code_features`;
   - a fake 12-class encoder fails to load with a clear message;
   - `python -m pytest backend/tests -q` is green.

**R2. `outcome.*` test-outcome features** (C4). About 8 days.
1. **Inputs.** Run records keep `stdout_head` per test, cut at 200 characters (`scripts/counterfactual_evidence.py:358`). Compute from those. Set `outcome.truncated` when any output used was cut. If more than 10% of real rows are truncated, raise the limit to 2,000 characters and re-run the training run records in the background (WSL, several hours).
2. **Compute each feature in C4 in `tracelearn_features/execution.py`,** over *all* failing tests, with no absolute counts.
   - `size_key(test)` is the first integer of the input, or its token count if there is none. A test's rank within the problem's own tests gives min, max or interior.
   - `delta_grows_with_size` is Spearman ρ ≥ 0.8 between size_key and |numeric delta| over the failing tests.
   - For the partial repairs, add `site` (the AST node kind of the edit) to every repair result in `counterfactuals()`. Then `partial_site_*` describes the best `*_noreg` repair, and `partial_fix_share` is the share of failing tests it fixes.
3. **Write features to `features/features_v15_candidate.csv`,** not `features.csv`. Bump `schema.py` to 1.5.
4. **Score** with the current harness, served vs `served+outcome` (paired, same code, so a harness bias hits both sides equally). Report:
   - total estimable macro-F1;
   - the "no repair passes" slice (`repair.n_fix_all == 0`);
   - OFF_BY_ONE and RANGE_CHECK recall at precision ≥ 0.70;
   - false alarm.

   Before choosing features, run a quick check of whether the existing signals (`evidence.all_deltas_pm1`, `fr_pm1`, `tok_delta`, `sign_delta`, `tests.boundary_fail_count`) are in the served list and present on real rows. Don't duplicate them.
5. **Done when:**
   - new `tests/test_outcome_parity.py` passes: one program gives equal values through the training path and through `code_features`;
   - the candidate report is committed in `reports/candidates/r2_outcome.md`;
   - a MODEL_LOG entry exists, win or lose.

**R3. History prior in history_aware mode** (H1, C5). About 4 days.
1. **Model record.** Store the full probability vector in the model record's details (`model_runner.py:132-159`).
2. **New `backend/app/diagnosis/history_prior.py`,** implementing C5:
   - π_hist(c) = (α·π_train(c) + Σ_j 0.8^age_j·1[diag_j=c]) / (α + Σ_j 0.8^age_j);
   - j runs over earlier failing attempts on *other* problems with a confirmed diagnosis (model, rule or teacher; never UNCERTAIN);
   - posterior ∝ p·(π_hist/π_train)^λ;
   - then the same `decide()` threshold and bars.
3. **Wiring.** `fuse_diagnosis` calls it for history_aware only, before `_model_first`. current_only is untouched. The explanation records π_hist and whether the prior changed the label.
4. **Default:** `lam = 0.0` in `config/evidence_weights.yaml` (a key named `history_prior`; Umaima owns that file, so send her the one-line addition in your PR description, or read it from `config.py` with a default). Behaviour does not change until Phase 2 tunes it.
5. **Done when** unit tests pass for:
   - λ=0 gives exactly the model's probabilities;
   - no history gives the model's probabilities;
   - UNCERTAIN history is ignored;
   - a future attempt never enters;
   - a strong history can push a class over its bar with λ=1.

### Track E: Eman, measurement and evaluation

**E1. Fix the harness** (F2 scripts part, F3, F4, F7, F10). About 4 days.
1. **C3.** Create `tracelearn_features/provenance.py` with `is_real_row`. Use it in `train_xgb_misconception.py` (lines 614 and 778 only), `tune_class_thresholds.py:104`, `eval_candidate_oof.py` and `eval_heldout_rows.py`. Add a test that all four select the same ids.
2. **Rule mode.** The `eval_candidate_oof` DEFAULTS and `eval_heldout_rows --rule-mode` default to `settings.model_rule_mode`. Set `candidates/served.json` to `run_records: true`.
3. **Tuner.** `tune_class_thresholds.py` calls the backend's `runtime_decision(..., rule_mode, run_record)` instead of its own `system_label`. It fits on single-model probabilities, not averages. It imports the trainer's row selection, so `set_balance`, `drop_rule_only`, the cap and the lane weights match.
4. **Nested CV** in `eval_candidate_oof.py`: the inner grouped folds fit calibration, the threshold and the bars; the outer folds score. Stratify by real label.
5. **New report sections:**
   - leave-one-lane-out (train without lane L, score L's real rows);
   - the "no repair passes" slice.
6. **Done when:**
   - harness unit tests pass;
   - `served` rescored under the fixed harness is committed as `reports/candidates/baseline_v2.md`;
   - the harness rerun reproduces it within ±0.005.

   The baseline is final only after R1's gate fix merges. Rescoring then is a one-command rerun in Phase 2.

**E2. Leakage and label-noise audit.** About 4 days.
1. **`scripts/audit_leakage.py`** looks for:
   - exact code-hash duplicates across `train`, `test`, `dev_gold` and `test_iid`;
   - near-duplicates (token Jaccard ≥ 0.9 after renaming identifiers);
   - the same user across splits;
   - identical code with different labels.

   Output: `reports/leakage_audit.md`.
2. **`scripts/cleanlab_audit.py`.** Run `cleanlab.filter.find_label_issues` on out-of-fold probabilities of real rows (from E1's harness).
   - Output: the estimated noise and overlap matrix, plus a review sheet of the top 50 suspects (OFF_BY_ONE, LOOP_BOUNDARY and RANGE_CHECK first, plus `bl-t2-tr-223`).
   - **Report only.** No relabelling in Phase 1.
3. **Done when** both reports are committed and their scripts have fixture tests.

**E3. Protocol and reports** (F8). About 2 days.
1. Draft the non-inferiority rule in `docs/EVAL_PROTOCOL.md` §6, in its own commit, before any new development read:
   - the macro-F1 gain's problem-bootstrap interval is above 0;
   - false alarm rises by at most +0.01;
   - precision falls by at most 0.03;
   - all of this with and without `tl-progpedia-00000039`.

   Send it to the supervisor.
2. Every per-class table shows Wilson intervals, and "not estimable" when support is under 10.
3. **Done when** the protocol PR is open with the supervisor tagged, and the report changes are merged.

**E4. History evaluation harness** (H2, H3; built on the C2 fixture). About 6 days.
1. **Fix `backend/app/evaluation/evaluator.py`.**
   - `false_persistent_*` compares *states* (`_stored_state_after`) with the ground-truth state.
   - Rename `persistent_cases_detected_*` to what it actually counts, and add a real persistent-detection metric.
   - Add `history_changed_wrongly`.
   - A unit test for each.
2. **New `scripts/eval_longitudinal.py`.** It reads C2 files and replays each user in date order through the real pipeline, with an in-memory DB and both modes.
   - **Diagnosis:** macro-F1, precision when named, false alarm, `history_changed_correctly` / `history_changed_wrongly`. Report the paired difference, history_aware minus current_only, with a bootstrap by user.
   - **State validity, with no hand-made state labels.** For each (user, M) at each attempt, look ahead to the user's next problem where M applies. Report P(M recurs | state) for PERSISTENT, NEW and RESOLVED, with Wilson intervals, plus a reliability table and the Brier score of the state confidence.
   - `--history-prior-lam` and `--alpha` flags, passed through to C5, for Phase 2 tuning.
3. Write the fixture `tests/fixtures/longitudinal_small.jsonl` (C2) and test against it.
4. Run once on `data/evaluation_sequences` and report it, flagged as too small to show an effect.
5. `scripts/classroom_sim/score.py` also scores the `history` field.
6. **Done when** the evaluator tests and the `eval_longitudinal` fixture test pass and the evaluation_sequences report is committed.

### Track U: Umaima, data and the learner model

**U1. Reserve the confirmatory set (Gate 5).** About 3 days, plus a shared labelling session.
1. **Extract the metadata only** (`metadata/*.csv`, `problem_list.csv`). This is the first pass of U2.1.
2. **Choose 50 CodeNet problems** that have `derived/input_output` and are not in `splits.csv`, the refused list or f738030's 34 problems. Prefer easy AtCoder problems (p02xxx–p03xxx) with a high Accepted rate and a short median accepted program, spread over task types: loops over ranges, input validation, counting, recursion, reverse output.
3. **Sample about 400 failing C++ programs** (WA/RE/TLE): at most 1 per user per problem, at most 10 per problem.
4. **Commit** `confirmatory/problems_v2.csv` and `confirmatory/rows_v2.jsonl`, with sha256 in `confirmatory/MANIFEST.md`, in a commit that touches nothing else.
5. **Done when** the commit is on `test`. U2 reads `problems_v2.csv` as its exclusion list.

**U2. Mine and label CodeNet fix pairs** (C1). About 9 days.
1. **Extract** with `scripts/extract_codenet.py`: one streaming pass over the tarball with `tarfile`, taking C++ submissions for problems with `input_output`, excluding U1's. Output goes to `G:\TraceLearn\Datasets_RAW\codenet_full\extract`, with counts logged.
2. **Pair** with `scripts/mine_codenet_fixpairs.py`.
   - For each (user, problem) sorted by `date`, take the last WA/RE/TLE before the first Accepted.
   - Keep pairs with a token edit distance ≤ 40 and ≤ 3 hunks.
   - Dedup by normalised hash and by user; at most 20 per problem.
3. **Label** with `scripts/label_fix_diff.py`, a tree-sitter C++ AST diff. Each edit maps to a class:
   - `<`↔`<=` / `>`↔`>=` in a loop condition → LOOP_BOUNDARY;
   - ±1 on an index, a bound or a printed value → OFF_BY_ONE;
   - a range guard added or changed on an input → RANGE_CHECK;
   - `int`→`long long` on an accumulator → INT_OVERFLOW;
   - an initialiser added → UNINITIALIZED_VAR;
   - `=`→`==` in a condition → ASSIGN_VS_COMPARE;
   - an array grown, or an index bound tightened → ARRAY_BOUNDS;
   - an update or `break` added to a loop that did not progress → STALE_EXIT;
   - a base case added → MISSING_BASE_CASE;
   - a loop reversed → WRONG_LOOP_DIR;
   - anything else, including rewrites and format-only edits → OTHER_ERROR, **kept**;
   - several classes in one fix → `multi`, held aside.
4. **Run each buggy program** through `scripts/counterfactual_evidence.py`, with at most 30 of the problem's `input_output` tests. Write C1 rows. This runs in the background in WSL.
5. **Report** `reports/codenet_diff_lane.md`: rows per class, how many are in the "no repair passes" slice, new clusters (target ≥ 150), and the adversarial AUC of the new rows against existing real rows.
6. **Done when** the labeller unit tests pass on hand-written pairs for each rule, the C1 files are written, and the report is committed. Validation is shared session S2. Training use is Phase 2.

**U3. Learner-model fixes** (H5–H11). About 8 days. All of this is backend logic inside Umaima's files.
1. **H5.** Observed support counts only from attempts whose stored history_aware diagnosis named M, or that failed a diagnostic test probing M.
2. **H6.** A related success for M is a pass on a problem where M *applies*: the problem probes M, or the passing program has M's site (a loop for LOOP_BOUNDARY, OFF_BY_ONE or WRONG_LOOP_DIR; an accumulator for INT_OVERFLOW; a local read before a write for UNINITIALIZED_VAR), from `semantics.*`. Allow NEW → IMPROVING.
3. **H7.** Subtract only successes newer than the row's last trigger (`updater.py:233`).
4. **H8.** One `CROSS_PROBLEM_RECURRENCE` per M, weighted `base·min(1, n_problems/3)·0.8^age_latest`. `PREVIOUS_RELATED_*` becomes neutral.
5. **H9.** A corrected `TeacherReview` replaces that submission's observed support in later history. A review action clears REQUIRES_TEACHER_REVIEW, with a recorded reason.
6. **H10.** Check for a pending job per student before execution, or hold a per-student lock across execute → diagnose.
7. **H11.** Key states by (language, code), with a DB migration through the existing auto-column path. Move the C++ weights into `config/evidence_weights.yaml` as `poc-v2`. Add R3's `history_prior: {alpha: 5, lam: 0}` block. Sync `docs/LEARNER_STATE_RULES.md`.
8. **Done when** there is one new test per item in `backend/tests/test_state_transitions.py`, `test_history_model.py` and `test_async_diagnosis.py` (two quick submissions are diagnosed in id order, and the second sees the first), and every existing no-future-leakage test is green.

**U4. Real attempt sequences** (C2). About 4 days; needs U2.1's extract.
1. **CodeNet users** with C++ attempts on 3 or more extracted problems (none from U1), as date-ordered timelines.
2. **CodeStream** (`Submission Data.csv`: `user_id`, `attempt_number`, `programming_language`, `verdict_sequence_trace`; multi-language). Filter to C++ and report how many users and sequences remain. Include them if usable.
3. **Labels:** the diff label from U2.3 where the attempt was later fixed, otherwise null.
4. **Split** by user, 70% train and 30% held out. Write the C2 files and the manifest.
5. **Done when** the C2 files validate against Eman's fixture schema test and a summary table (users, attempts, labelled share, attempts per user) is committed.

### Shared sessions (time-boxed; they block no code)

| Session | When | Who | What |
|---|---|---|---|
| S1: confirmatory blind labelling | after U1 (end of week 1) | all three, about 2 hours each | Label U1's rows independently on the existing blind forms, then adjudicate. Report Fleiss κ (target ≥ 0.6). Then the set is frozen and scored once at Gate 6. |
| S2: diff-labeller validation | after U2.3 (week 2) | Rayaan and Eman, about 1.5 hours each | Label about 100 pairs, stratified by class, blind to the labeller. Umaima writes `reports/diff_labeller_validation.md`: per-class precision and κ. A class's rows are used only at precision ≥ 0.85; a failing rule is fixed and re-validated on a fresh 100. |
| S3: label review | after E2 (week 2–3) | Umaima and Rayaan, about 2 hours | Review the cleanlab top 50 and `bl-t2-tr-223`. Changes go through the annotation pipeline, with reasons. |

---

## 7. Phase 2: integration on `test` (about 1 week, after every Phase 1 task merges into `test`)

Do these in this order. Each is owned by one person and reviewed or reproduced by another.

1. **Rebaseline** (Eman). Rerun E1's harness on `test`, with R1's gates and S3's label fixes, giving `baseline_v3`. Rayaan reproduces it.
2. **Data merge** (Umaima). Re-merge the dataset with the C1 rows of the classes that passed S2, and regenerate `features.csv` at schema 1.5 with R2's features. This is the only re-merge.
3. **Candidates** (Rayaan). `+outcome`, `+diff rows`, `+both`, `+p1_cap_1`, scored with the harness against `baseline_v3`. Per-class thresholds target precision 0.85, fit in the inner folds (Learn-then-Test style). Optionally a boundary-family fallback (LOOP_BOUNDARY + OFF_BY_ONE + RANGE_CHECK), only if the supervisor agrees and the cleanlab overlap matrix supports it.
4. **Bank guard** (Eman). `scripts/eval_bank_benchmark.py score --v2`, style held out, on every candidate. A drop of more than 0.02 blocks it.
5. **One development read** (Rayaan), for the best candidate, under the signed §6 rule. Log it, write the MODEL_LOG entry, merge or close. Umaima reproduces.
6. **History** (Eman runs, Rayaan tunes).
   - Tune R3's α and λ on `data/longitudinal/train.jsonl` with `eval_longitudinal.py`.
   - Rayaan trains the R4 pair: two models identical except for `context.*`. The features are `prev_same_problem_class`, `prev_attempt_edit_{loop_bound,guard,init,type}` (using U2's labeller), `attempt_no`, `student_class_rate_{c}` and `n_prior_problems`, computed from earlier attempts only.
   - Score current_only, R3 and R4 once on `heldout.jsonl`, with the paired interval by user and the state-forecast table.
   - Claim "history helps" only if the interval is above 0. Otherwise report the null honestly (README rule 1).
7. **Gate 6** (all three). Score the frozen system once on the confirmatory set.

---

## 8. Release check: `test` → `main`

`test` merges into `main` in one PR, and only when every line holds. Whoever opens the PR ticks the list in its description; the other two approve.

- [ ] `python -m pytest backend/tests tests -q` passes on `test` on Linux CI, with no new skips.
- [ ] `cd frontend && npm run build` passes.
- [ ] The served model is either unchanged, or the change won the §6 rule in Phase 2 step 5 with a MODEL_LOG entry. Otherwise the model files on `test` are reverted to `main`'s before release.
- [ ] Bank benchmark v2 is no more than 0.02 below `main`'s.
- [ ] The 5-minute demo (README section 28) runs end to end on a fresh database from `test`, checked by someone who did not write the changes.
- [ ] The simulated classroom (`docs/CLASSROOM_SIM.md`) is rerun on `test`. No correct program is accused, and named-class precision is not lower than `main`'s.
- [ ] Every new setting has a default that keeps today's behaviour (for example `history_prior.lam = 0`), unless the release PR switches it on with its evidence.
- [ ] `docs/MODEL_LOG.md` and README are up to date.

If the check fails, `main` stays as it is. Fix on new task branches into `test`, then try again.

**Undo.** Before merging, tag `main`: `git tag pre-test-merge-<date> origin/main && git push origin pre-test-merge-<date>`. If something breaks after the merge, revert the merge commit on `main` with a PR; never force-push.

## 9. Calendar

| Week | Rayaan | Eman | Umaima | Shared |
|---|---|---|---|---|
| 1 | R1, then R2 starts | E1, E3 | U1, then U2 extract and pair; U3 starts | S1 (end of week) |
| 2 | R2 | E2, E4 starts | U2 label and run records; U3 | S2 |
| 3 (first half) | R3 | E4 | U4; U3 done | S3 |
| 3 (second half) to 4 | Phase 2 steps 3, 5 and 6 (R4) | Phase 2 steps 1, 4 and 6 | Phase 2 step 2 | Gate 6, then the release check (section 8) |

---

## 10. Targets and how they are judged

- **Model:**
  - estimable real macro-F1 at least +0.05 over `baseline_v3`, with a paired interval above 0;
  - OFF_BY_ONE / RANGE_CHECK real recall at precision ≥ 0.70 reach 0.35 / 0.30;
  - false alarm ≤ 0.03;
  - bank v2 drops by no more than 0.02.
- **History:** a paired diagnosis gain by user with the interval above 0, and PERSISTENT predicting recurrence clearly more often than NEW. Otherwise the report says history did not help.
- **Process:**
  - every candidate gets a MODEL_LOG entry, rejected ones included;
  - one development read per finished candidate;
  - Gate 6 is scored once;
  - a second person reproduces every headline number.

## 11. What we will not do

- Class weights or oversampling.
- More synthetic mutants from reference solutions.
- Bigger or deeper models.
- Any LLM or code-encoder prediction at serving time (owner rule).
- Mined rows labelled by `n_fix_all`.
- Relabelling by script.
- Taking mining rows from confirmatory problems.

## 12. Decisions for the supervisor

- [ ] The §6 non-inferiority merge rule (E3).
- [ ] The boundary-family fallback (Phase 2 step 3).
- [ ] The history prior changing a model-named diagnosis in history_aware mode (R3). It is in line with "history as evidence" and is switched off by default (λ = 0).
- [ ] Rewording the research claim if Phase 2 step 6 shows no gain.

## 13. Sources for this plan

- Docs: `docs/MODEL_LOG.md` (main, through 2026-12-06), `docs/MODEL_IMPROVEMENT_PLAN.md`, `docs/EVAL_PROTOCOL.md`, `docs/REPORT_MODEL_PERFORMANCE.md`.
- Code audits of `origin/main` a61b9d3 (model, runtime and history paths).
- The G: drive inventory of 2026-12-06.
- Literature behind the methods:
  - Haldeman et al., SIGCSE'18 (test-signature feedback);
  - multi-correct-program SBFL, IEICE 2024;
  - Shirafuji et al., arXiv 2311.00513 (rule-based labelling of AOJ fix pairs);
  - GumTree / PPD, arXiv 1807.11286;
  - Snorkel, arXiv 1711.10160;
  - Confident Learning, arXiv 1911.00068;
  - Learn-then-Test, arXiv 2110.01052;
  - Cawley & Talbot, JMLR 2010 (nested CV);
  - Code-DKT, arXiv 2206.03545.
