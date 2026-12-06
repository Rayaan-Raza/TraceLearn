# R2: test-outcome features (`outcome.*`, schema 1.5), 2026-12-06

Track R2 of `docs/PARALLEL_WORK_PLAN.md`, contract C4. **Verdict: not better than the served
features. Nothing is served; the model files are unchanged.** The features, the code that builds
them in training and in serving, and the parity tests are kept, so Phase 2 can retest them with the
mined CodeNet rows (U2) and the fixed harness (E1).

## What was built

- `tracelearn_features/execution.outcome_features`: 19 values over **every** failing test, not just
  the first one. They describe:
  - which inputs fail (smallest, largest, middle);
  - how the output is wrong (one token more or fewer, ±1 values, only the last or first token,
    sign of the numeric difference, whether it grows with the input size, where the first wrong
    token sits);
  - where the best partial repair edits (loop header, condition, index, initial value, printed
    value) and how many failing tests it fixes.
- The input size and expected line count of each test (`scripts/outcome_profile.py`) are written by
  the live worker into each new run record (`counterfactual_evidence.evidence_for` →
  `test_profile`).
- Cached training records predate that field. `scripts/build_outcome_features.py` rebuilds it from
  each problem's tests, with the same function, without running any program.
- The partial-repair site is read from the repair op names (`execution.op_site`), which every record
  already holds, so no counterfactual rerun was needed.
- Parity tests:
  - `tests/test_outcome_parity.py`: one program gives the same block through the training path and
    through `model_runner.code_features`;
  - 20 cached bank records and 20 cached CodeNet records reproduce the committed candidate file
    through the served path.

### Coverage

| Lane | Rows | Run record | Test profile lined up |
|---|---:|---:|---:|
| CodeNet (real + verified) | 4,359 | 4,359 | 4,359 |
| ProgPedia | 1,200 | 1,183 | 1,183 |
| CodeStream | 622 | 368 | 368 |
| bank | 698 | 698 | 679 |
| synthetic S2 | 313 | 313 | 313 (sizes only) |
| ITSP / IntroClass | 88 | 88 | 88 |

### Not model inputs: `lines_delta`, `truncated`

Run records keep the first 200 characters of each output. Wrong outputs are cut on:

| Rows | Cut |
|---|---:|
| real | 12% (21% of rows have at least one cut output) |
| verified | 0.1% |
| synthetic | 0.7% |

The plan's 10% trigger is therefore met. Every other `outcome.*` value comes from the per-test diff,
which is computed on the full output, so the cut does not affect it. Only the line count reads the
stored text, and there its missingness would mark the lane. Both are computed and stored, but left
out of the candidates (`execution.OUTCOME_NOT_MODEL_INPUTS`). The 2,000-character rerun is needed
only if `lines_delta` is wanted, and is left to Phase 2.

### Overlap with existing signals

- `evidence.fr_pm1`, `all_deltas_pm1`, `tok_delta`, `sign_delta`, `prefix_frac` and `nd_frac` are
  already served. They describe the first failing test (`fr_pm1` covers all of them).
  - `outcome.num_delta_pm1_all` is close to `fr_pm1 == 1`.
  - The other `outcome.*` values are new: they cover every failing test, or input sizes, or the
    repair site.
- `tests.boundary_fail_count` exists only in `features.csv` and is not served (R1, F1).

## Scores

Harness: `eval_candidate_oof.py`, 3 grouped folds × 3 repeats, real training-side rows (1,367),
model-first runtime (`rule_mode: fallback`, as served), narrow-repair records, calibration and bars
refitted per fold. All three candidates were scored with the same code on the same rows.

| Candidate | Real macro-F1 (mean ± sd) | Estimable macro-F1 | Difference vs base (95%, by problem) | False alarm | Difference |
|---|---|---:|---|---:|---|
| `r2_base` (served features) | 0.489 ± 0.006 | 0.610 | | 85/998 | |
| `r2_outcome` (+17 outcome inputs) | 0.494 ± 0.009 | 0.613 | +0.003 (−0.030 to +0.105) | 97/998 | +0.012 (−0.014 to +0.034) |
| `r2_outcome_nopartial` (+11, no `partial_*`) | 0.504 ± 0.011 | 0.608 | −0.003 (−0.031 to +0.093) | 67/998 | −0.018 (−0.068 to +0.017) |

`r2_outcome_nopartial` was a second look, decided after the first read: the six `partial_*`
features restate the repair block. Full tables are in [`r2_candidates.md`](r2_candidates.md).

### The two target classes, and the slice where no repair passes

Runtime decisions, mean of repeats, real rows. The per-class bars aim at precision 0.5, not 0.70,
so recall at precision ≥ 0.70 is read from these decisions, not from a re-thresholded curve.

| Slice | Candidate | OFF_BY_ONE named / right / of | RANGE_CHECK named / right / of | Estimable macro-F1 | False alarm |
|---|---|---|---|---:|---:|
| all real rows | base | 37 / 33 / 92 | 5 / 5 / 27 | 0.610 | 85/998 |
| | outcome | 41 / 33 / 92 | 11 / 8 / 27 | 0.613 | 97/998 |
| `repair.n_fix_all == 0` (1,201 rows) | base | 15 / 14 / 68 | 0 / 0 / 21 | 0.404 | 78/974 |
| | outcome | 20 / 14 / 68 | 6 / 3 / 21 | 0.463 | 90/974 |

Reading:
- **RANGE_CHECK.** The model names it in the no-repair slice for the first time: 3 right of 6
  named, against none before. In all real rows its recall rises from 0.19 to 0.30 at precision 0.73.
  That is 27 real rows, and the recall intervals overlap.
- **OFF_BY_ONE.** Recall does not move (33 of 92 in both). The extra names are wrong ones, so
  precision drops from 0.89 to 0.80.
- **Other classes.** ARRAY_BOUNDS precision falls (0.84 → 0.72), and so does LOOP_BOUNDARY's
  (0.66 → 0.59).
- **Slice macro-F1.** Its rise from 0.404 to 0.463 comes almost entirely from RANGE_CHECK going
  from 0 to 0.22. Most other classes lose F1 in the slice.

None of the plan's targets is reached:
- OFF_BY_ONE recall 0.35 and RANGE_CHECK recall 0.30, both at precision ≥ 0.70: OFF_BY_ONE stays
  at 0.36 recall but loses precision; RANGE_CHECK only borders its target, at 0.30 recall and
  precision 0.73.
- Macro-F1 gain of at least +0.05 with the interval above 0.

### Why it did not help

On real rows the features separate the classes. A test of the smallest size fails for 86% of
OFF_BY_ONE rows, against 47% for OTHER_ERROR. The best partial repair edits the loop header for 84%
of LOOP_BOUNDARY rows. But the training set is mostly synthetic and verified rows, and on those the
features behave differently:

| Rows | Repair fixing some tests (mean `partial_fix_share`) | Test of the smallest size fails |
|---|---:|---:|
| real | 0.12 | 0.52 |
| verified | 0.64 | 0.56 |
| synthetic | 0.57 | 0.58 |

The classifier learns those rows' relation, which does not carry over to real code. This is the
plan's section 2 point 2 again: the training rows teach what the repairs already decide. The block
should be retested once U2's diff-labelled CodeNet rows add real rows in the no-repair slice
(Phase 2, step 3).

## Reproduce

```bash
wsl python3 scripts/build_outcome_features.py --raw-root /mnt/g/TraceLearn/Datasets_RAW
python scripts/eval_candidate_oof.py run data/misconception_dataset/candidates/r2_base.json
python scripts/eval_candidate_oof.py run data/misconception_dataset/candidates/r2_outcome.json
python scripts/eval_candidate_oof.py run data/misconception_dataset/candidates/r2_outcome_nopartial.json
python scripts/eval_candidate_oof.py compare --reference r2_base --prefix r2_ --name r2_candidates.md
```

The build needs the full evidence cache (7,242 records, `cache/counterfactual/evidence.jsonl`; on
2026-12-06 that was the copy in the `TraceLearn-split-other` worktree, not the main checkout's
3,591-record copy). It also needs the G: drive for CodeStream, ITSP and IntroClass tests.
