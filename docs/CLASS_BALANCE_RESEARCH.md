# Getting OTHER_ERROR down to 5x the named classes: research and plan

Written 2026-11-30 on `feat/split-other-error`. Starting point (real training rows, after the
OUTPUT_FORMAT split): OTHER_ERROR 812; the largest named class, ARRAY_BOUNDS, has 92, so the
ratio is about 9x. Reaching 5x needs OTHER_ERROR at or below 460, or every class that counts at
163 or more, or a mix of both.

## 1. What has already been ruled out (this repository's own measurements)

| Idea | Result | Where |
|---|---|---|
| Rebalancing, reweighting, 2x capping with prior correction | fine on the training side, failed held-out | `docs/CLASS_BALANCE_PLAN.md`, `MODEL_LOG.md` |
| Real-row augmentation (crossover) | +0.017 out of fold, failed held-out | `MODEL_LOG.md` 2026-11-23 |
| Relabelling OTHER_ERROR rows into named classes | 1 of 105 proposals agreed by raters | PR #43 |
| Further OTHER_ERROR splits (input reading, different problem, timeout, special case) | 0.12–0.27 precision at half recall: not learnable | `OTHER_ERROR_SPLIT.md` |
| Rows mined with our own single-edit repairs (225, 156 of them INT_OVERFLOW) | no gain; as measured, worse | `OTHER_ERROR_SPLIT.md` 7.2 |

The common lesson: changing how often classes appear, without new real information, does not
move held-out results. The 225 mined rows also show that bugs our own repair operators can
already prove add little. The served runtime names those by rule, so the classifier never decides
them.

## 2. What the literature and public data offer

### 2.1 Real bugs labelled by the student's own fix (the strongest lead)

Several benchmarks pair a failing submission with the same user's next accepted one. The fix is
then something the student did, not something our operators guessed:

- **Codeflaws**: 3,902 defects from 7,436 C programs on Codeforces (548 contests, 1,284
  problems), classified into 39–40 defect classes from the syntactic difference between the buggy
  and patched program. Each defect is a rejected and an accepted submission by the same user, with
  test inputs and outputs and a held-out test set (5–350 tests, average 40). It is MIT licensed.
  The benchmark's own example of a class is a wrong relational operator (`if(sum>=n)` →
  `if(sum>n)`), which is our RANGE_CHECK.
  [Codeflaws on GitHub](https://github.com/codeflaws/codeflaws),
  [poster](https://codeflaws.github.io/icseposter.pdf).
- **FixEval**: CodeNet submissions grouped by user and sorted by time. The fix is the accepted
  submission that ends a streak of rejected ones, and it is evaluated by execution, not by text
  match. It is Java and Python, but the construction applies directly to CodeNet C++, which we
  already have. [FixEval paper](https://arxiv.org/abs/2206.07796),
  [code](https://github.com/mahimanzum/FixEval).
- **ITSP** (IIT Kanpur CS-101): 661 buggy and repaired C pairs from 74 assignments, from the same
  students. The licence is not stated, so check before use.
  [ITSP](https://github.com/jyi/ITSP), [Prutor](https://cse.iitk.ac.in/users/karkare/prutor/).
- **IntroClass**: 998 defects in six C assignments from an introductory course, with tests; BSD
  licensed. It is small and narrow (six problems).
  [ManyBugs and IntroClass](https://repairbenchmarks.cs.umass.edu/).
- **Defects4DS-L** filters such pairs to edit distance 10 or less, treating larger edits as
  rewrites rather than repairs; the Stepik study clusters the edit scripts into error types.
  [FastFixer](https://arxiv.org/pdf/2410.21285),
  [error types on Stepik](https://arxiv.org/pdf/2107.06009).

### 2.2 Measured on our own CodeNet copy (the 100 problems already unpacked)

Probe (`scripts` not committed; same-user C++ submissions sorted by time; a Wrong Answer or Runtime Error directly
followed by Accepted; comments and whitespace ignored):

| | Count |
|---|---:|
| WA/RE → AC pairs | 199,390 |
| … whose fix changes at most 2 lines | 96,218 |
| … that crude diff rules already put in a named class | ≈ 21,300 |

| Crude diff rule | Pairs | Examples seen |
|---|---:|---|
| OFF_BY_ONE (±1 on a constant or index) | 7,360 | `i < N` → `i < N - 1`; `(n-1)/(k-1)` → `(n-1)/(k-1)+1` |
| INT_OVERFLOW (`int` → `long long`) | 5,361 | `int ans1` → `long long ans1` |
| RANGE_CHECK (comparison changed in an `if`) | 2,998 | `if(count > n)` → `if(count >= n)` |
| OUTPUT_FORMAT (only a printed literal changed) | 2,595 | `"1"` → `"1 "`; also false hits such as `"0 %d"` → `"1 %d"` |
| LOOP_BOUNDARY (comparison changed in `for`/`while`) | 1,975 | `while (c <= a)` → `while (c < a)` |
| ARRAY_BOUNDS (array size raised) | 873 | `int num[10000]` → `int num[100005]`; one false hit on `min(8LL…)` |
| UNINITIALIZED_VAR (`= 0` added) | 151 | `int ans;` → `int ans = 0;` |

The rules are crude. They have false hits: a printed number changed is logic, not format, and
`==` → `!=` is a logic flip rather than a range check. The pairs also cluster on a few problems,
and the 100 problems are a fraction of CodeNet. Even at 30% precision after review, every class from
OFF_BY_ONE to ARRAY_BOUNDS could pass 163 rows from **real student fixes on many problems**. That
is enough for 5x without touching OTHER_ERROR. UNINITIALIZED_VAR is borderline. ASSIGN_VS_COMPARE,
STALE_EXIT, WRONG_LOOP_DIR and MISSING_BASE_CASE stay rare, because they are rare in real code.

Why this differs from the 225 mined rows: a fix-pair label comes from the student's own correction,
so it covers bugs our repair operators do not prove. Those are the cases the classifier has to
decide.

### 2.3 Modelling methods for a long tail (no new data)

- **Logit adjustment** (Menon et al., ICLR 2021): shift each class's score by its log prior, after
  training or inside the loss; consistent for balanced error.
  [paper](https://arxiv.org/abs/2007.07314). Our 2x branch's prior correction (`combine_bags`)
  was a version of this and failed held-out. It helps the decision rule, not the data, and does not
  change the ratio.
- **A hierarchy, so OTHER_ERROR does not compete in one softmax**: first decide named versus
  OTHER_ERROR, then which named class. MiRAGE frames misconception detection as staged
  classification. [MiRAGE](https://arxiv.org/pdf/2511.01182). In stage 2 the imbalance is only
  between named classes: estimable classes run from 92 to 26 rows, about 3.5x, already below 5x.
  Stage 1 is binary, about 812 against 555 (1.5x).
- **OTHER_ERROR as a background or reject class** (open-set recognition): Dhamija et al. show that
  plain background classes are a weak reject mechanism and propose an entropic loss instead.
  [paper](https://arxiv.org/abs/1811.04110). One-versus-all formulations treat rejection as
  K+1-way. [paper](https://arxiv.org/html/2311.13355v2). Our per-class bars already behave like
  one-versus-rest thresholds.
- **Undersampling OTHER_ERROR per problem**: reaches any ratio by deleting real rows. Our 2x branch
  did a version of this and failed held-out. Useful only together with new named rows.

## 3. Plan, ranked

1. **Mine fix pairs from CodeNet C++** (FixEval-style), with Codeflaws as a second source.
   This is the only option that adds real information for the rare classes.
   - **Pairs:** a same-user WA/RE → AC pair whose fix changes at most 2 lines. The problem must not
     be reserved or already used (`confirmatory/candidates_v1.csv`, `codenet_index.csv`).
   - **Draft labels:** tightened diff rules, plus the class of our own repair operator when one
     applies.
   - **Verification:** under our runner, the buggy program must fail the derived tests and the
     accepted one must pass. The pair is the first-failing-test fix by construction, since the
     accepted program is the buggy one plus that hunk.
   - **Review:** two agents and a blind adjudicator per protocol, on a stratified sample, to
     measure each rule's precision. Then accept by rule class wherever precision is 0.8 or
     higher.
   - **Caps for diversity:** at most about 15 rows per class per problem, across a few hundred
     problems.
   - **Target:** about 170 real rows for every class from OFF_BY_ONE to ARRAY_BOUNDS, which is
     under 5x with OTHER_ERROR left at 812.
   - **Codeflaws:** MIT licensed and already paired, with Codeforces problems and tests. It
     broadens the problems beyond AtCoder; the same verification applies.
2. **Score the new rows as real training rows**, never on held-out problems, with the out-of-fold
   harness: pairing with the current reference, plus the split and the 0.8 bar floor. One held-out
   read only if the training side shows a gain with false alarms not higher.
3. **If the classifier still struggles, train the hierarchy**: named versus OTHER, then named
   class. It is cheap to add to the harness, and it makes the ratio irrelevant to stage 2.
4. **Only then consider capping OTHER_ERROR per problem**, to land exactly on the ratio, if the
   team wants the ratio itself as a target.

**Risks.**
- Most new rows are AtCoder/Codeforces, while the held-out set is ProgPedia and CodeStream, so the
  gain may not transfer. Problem diversity matters more than raw counts.
- Agent review is reproducibility, not independent human review, as before.
- CodeNet code stays in the git-ignored cache. Codeflaws is MIT, but keep its code in the cache
  too, for consistency.

## 4. Pilot: CodeNet fix pairs (2026-11-30)

`scripts/mine_codenet_fix_pairs.py` runs on the 43 problems that have derived tests. It reuses
the token labeller of `scripts/mine_fix_pairs.py` and adds an INT_OVERFLOW rule (widened integer
type) and an OUTPUT_FORMAT rule (printed text only).

The pilot found a bug in that labeller. `enclosing()` stopped at the first `;`, so every
`for (init; cond; step)` header read as an `if`, and its operator fixes were labelled RANGE_CHECK.
It is fixed and covered by `tests/test_codenet_fix_pairs.py`. The old miner's output was never
ingested, so no dataset label was affected.

**Pairs.** 101,903 same-user WA/RE → AC pairs; at most 15 per class per problem gives 2,001 pairs.

**Rule precision.** Blind review of 15 pairs per draft class by two agents, with A = B on 132 of
135 (`review/agent_labels_fp/`, `scripts/build_fix_pair_review.py`):

| Sub-rule | Agreed label = draft | Kept |
|---|---:|---|
| loop operator → LOOP_BOUNDARY | 15/15 | yes |
| integer type widened → INT_OVERFLOW | 15/15 | yes |
| initialiser added → UNINITIALIZED_VAR | 15/15 | yes |
| `=` → `==` in a condition → ASSIGN_VS_COMPARE | 15/15 | yes |
| array size raised → ARRAY_BOUNDS | 14/15 | yes |
| printed text only → OUTPUT_FORMAT | 12/13 | yes |
| `+1` / `-1` added or removed → OFF_BY_ONE | 7/7 | yes |
| condition operator → RANGE_CHECK | 8/10 | yes (at the 0.8 bar) |
| constant moved by one outside an `if` → OFF_BY_ONE | 4/7 | no |
| `if` constant moved by one → RANGE_CHECK | 0/5 (reviewers: OFF_BY_ONE) | no |
| loop direction → WRONG_LOOP_DIR | 5/15 | no |

**Execution check.** The buggy program fails a derived test and the accepted one passes them all:
1,792 of 2,001. With the kept sub-rules, **1,432 real rows remain across 43 problems**:

| Class | Rows |
|---|---:|
| OUTPUT_FORMAT | 295 |
| RANGE_CHECK | 234 |
| INT_OVERFLOW | 233 |
| OFF_BY_ONE | 229 |
| LOOP_BOUNDARY | 212 |
| ARRAY_BOUNDS | 131 |
| ASSIGN_VS_COMPARE | 65 |
| UNINITIALIZED_VAR | 33 |

The repair rule already names the class for 653 of them.

**Class balance.** Counting these as real training rows, each named class rises:

| Class | Before | After |
|---|---:|---:|
| OFF_BY_ONE | 92 | 321 |
| RANGE_CHECK | 27 | 261 |
| INT_OVERFLOW | 66 | 299 |
| LOOP_BOUNDARY | 26 | 238 |
| ARRAY_BOUNDS | 92 | 223 |

OTHER_ERROR (812) is then 2.5x the largest named class, not 9x, and 3.6x ARRAY_BOUNDS. UNINITIALIZED_VAR (55 + 33 = 88) stays about 9x. **The 5x target is met for every estimable class except UNINITIALIZED_VAR.**

**Model.** The rows are added to every fold's training set and never scored, on top of the best
split candidate (`s6_split_feat_p08`):

| Candidate | False alarm | Precision | Recall | Estimable macro-F1 | vs s6 (95%) | OUTPUT_FORMAT F1 |
|---|---:|---:|---:|---:|---|---:|
| s6_split_feat_p08 | 27/998 | 0.782 | 0.545 | 0.639 | — | 0.73 |
| s7_fixpairs_w1 (weight 1) | 24/998 | 0.784 | 0.531 | 0.633 | −0.016 (−0.038, 0.000) | 0.79 |
| s7_fixpairs_w05 (weight 0.5) | 33/998 | 0.761 | 0.534 | 0.636 | −0.012 (−0.029, +0.003) | 0.79 |

**Result: balance, but no better model.** The named classes do not improve on the existing real
training problems; only OUTPUT_FORMAT gains (F1 0.73 → 0.79). No held-out read was taken.

This matches every earlier attempt: more rows of a class from **other problems** (here AtCoder
beginner contests) do not teach the classifier the ProgPedia, CodeStream and CodeNet problems it
is scored on.

**Remaining routes, in order:**
1. **In-domain fix pairs.** ProgPedia and CodeStream have attempt histories too (the original
   `mine_fix_pairs.py` was written for them). Mine those pairs with the fixed labeller on the
   training problems only, with the same review and execution checks.
2. **The two-stage model** (section 2.3).
3. **Report the ratio on the enlarged set.** The 5x target is met there, but this is a data
   statistic, not a model improvement.

## Sources

- [Codeflaws on GitHub](https://github.com/codeflaws/codeflaws) and
  [poster](https://codeflaws.github.io/icseposter.pdf)
- [FixEval](https://arxiv.org/abs/2206.07796), [code](https://github.com/mahimanzum/FixEval)
- [ITSP](https://github.com/jyi/ITSP), [Prutor](https://cse.iitk.ac.in/users/karkare/prutor/)
- [ManyBugs and IntroClass](https://repairbenchmarks.cs.umass.edu/),
  [paper](https://clairelegoues.com/assets/papers/legoues15tse.pdf)
- [FastFixer / Defects4DS-L](https://arxiv.org/pdf/2410.21285),
  [Stepik error types](https://arxiv.org/pdf/2107.06009),
  [AOJ wrong-then-correct pairs](https://arxiv.org/pdf/2309.14760)
- [Long-tail learning via logit adjustment](https://arxiv.org/abs/2007.07314)
- [MiRAGE](https://arxiv.org/pdf/2511.01182)
- [Reducing Network Agnostophobia](https://arxiv.org/abs/1811.04110),
  [one-versus-all rejection](https://arxiv.org/html/2311.13355v2)
