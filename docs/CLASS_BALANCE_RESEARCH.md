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

## 5. In-domain fix pairs, and methods for our exact problem (2026-11-30)

### 5.1 In-domain fix pairs are too few

The fixed labeller was run on same-student attempt histories in the two in-domain sources:

| Source | WA/RE → AC pairs | With a labelled single edit |
|---|---:|---:|
| ProgPedia, training problems | 214 | 17 |
| CodeStream (`cache/fix_pairs.jsonl`) | 123 | 11 |

That is about 28 rows; some may already be in the dataset. These sources do not hold enough
single-fix attempt histories to change anything, so the route stops here.

### 5.2 What the problem really is

Every data-side attempt has now moved the class counts without moving the model:
- reweighting and capping;
- augmentation;
- 225 operator-proven bugs;
- 1,432 student-fixed bugs (2.5x ratio reached).

The model's limit is generalising to **new problems** from a few hundred real examples, not the
ratio itself. That points at methods that bring knowledge from outside our rows.

### 5.3 What the literature says about that exact setting

- **PyMETA** (student-code error classification, problem-disjoint split, 48,646 Python submissions,
  14 classes, highly imbalanced) [arXiv 2606.30610](https://arxiv.org/abs/2606.30610). Macro-F1 on
  unseen problems:

  | Model | Macro-F1 | Rare classes |
  |---|---:|---|
  | CodeBERT (fine-tuned) | 45.2 | 0 on Recursion and Other |
  | CodeLlama-7B (LoRA) | 80.6 | |
  | Prompted LLMs, recent generation (given statement, reference solution and submission) | 87.5–93.8 | |
  | Prompted LLMs, earlier generation | 8.8–71.9 | "far weaker on low-support classes" |

  Its classes are interpreter outcomes, which are easier than misconceptions. Even so, the gap
  between a small trained classifier and a model that reads the statement and the code is largest
  exactly on rare classes and unseen problems.
- **Error-type relations in the prompt.** Writing the relationships between confusable error types
  into the prompt raised LLM classification of student logical errors by about 21% (abstract only).
  [arXiv 2404.19336](https://arxiv.org/abs/2404.19336). Our guideline's "not when" column is
  exactly such a relation table.
- **Conceptual mutation testing.** Mutants built from clusters of real student failures detect
  misconceptions better than generic mutants. [arXiv 2401.00021](https://arxiv.org/pdf/2401.00021).
  BugFarm and other LLM mutation work shows that LLM-generated bugs are behaviourally closer to real
  ones than operator mutants. [arXiv 2310.02407](https://arxiv.org/abs/2310.02407).
- **Code embeddings for unseen problems.** CodeBERT-style embeddings help knowledge-tracing models
  across problems. [BePKT](https://arxiv.org/pdf/2112.08273),
  [Code-DKT](https://educationaldatamining.org/edm2022/proceedings/2022.EDM-long-papers.5/index.html).
  PyMETA shows small encoders are far behind larger code models.
- **Abstention under imbalance.** Abstention tends to reject minority-class items
  disproportionately. [arXiv 2401.12708](https://arxiv.org/pdf/2401.12708). Under a balanced-error
  objective, the best reject rule depends on all class probabilities, not one threshold.
  [ICLR 2024](https://proceedings.iclr.cc/paper_files/paper/2024/file/c4f129179494c1ea14b63fc0019f3095-Paper-Conference.pdf),
  [arXiv 1802.07024](https://arxiv.org/pdf/1802.07024).
- **OTHER as unlabeled data with hidden positives.** Multi-positive-unlabeled learning treats the
  "other" pool as containing hidden members of the named classes.
  [Xu et al. 2017](https://www.ijcai.org/proceedings/2017/444),
  [arXiv 2510.25226](https://arxiv.org/html/2510.25226v1).

### 5.4 Plan, ranked by expected effect

**Constraint (owner decision, 2026-11-30): no LLM in the prediction path.** Misconceptions are
predicted by the rules and the trained classifier only. PyMETA's prompted-LLM results are therefore
context, not a plan. Its fine-tuned results still say a stronger learned code representation helps
on unseen problems.

1. **Realistic in-domain synthetic bugs from real student fixes.**
   - **Method:** invert the 1,432 reviewed CodeNet student fixes into edit patterns: a loop
     operator flipped back, `long long` narrowed to `int`, an initialiser removed, an array shrunk,
     a `+1` removed. Apply them to accepted programs of our own training problems (ProgPedia,
     CodeStream, CodeNet-11). Keep a mutant only if it fails that problem's tests, and require that
     restoring the edit makes it pass.
   - **Why it differs from what failed:**
     - The 1,432 rows were real but came from other problems.
     - The old synthetic mutants were on our problems but used generic operators and did not
       transfer (P1).
     - These are on our problems, and their edits copy what real students did, as in conceptual
       mutation testing.
   - **How it is judged:** only by the out-of-fold harness on real rows, as training-only rows.
2. **Two-stage decision**, as in PyMETA's hierarchy: one XGBoost for named versus OTHER_ERROR,
   then one over the named classes only. Stage 2 sees about 3.5x imbalance, not 9x. Stage 1 can
   carry its own precision-first threshold, the lever that held false alarms down in
   `split_fmt_p08`.
3. **A balanced-error reject rule** in place of the global threshold plus bars. Check how many
   minority items each rule rejects. This is cheap and only changes the decision rule.
4. **Learned code representations as extra features** from a small local encoder, not a generative
   model: embeddings beside the execution features, if the team counts that as allowed. Expect
   little, given PyMETA's CodeBERT result.

## 6. Realistic in-domain bugs: learned mutants (2026-11-30)

`scripts/learned_mutants.py` builds them in three steps.

1. **Templates.** From each reviewed CodeNet student fix it takes the single token edit, read in
   reverse (accepted → buggy), with 3 tokens of context on each side; identifiers become ID and
   numbers other than 0–2 become NUM. That gives 566 templates, 102 of them seen on two or more
   problems. OUTPUT_FORMAT edits are left out.
2. **Generation.** It replays the templates wherever their context matches in accepted programs
   of our own training problems (CodeStream, CodeNet-11, ProgPedia; train split only): 907
   candidates over 21 problems.
3. **Execution check.** The original must pass every test, and the mutant must compile and fail
   one. **438 kept:**

   | Class | Kept |
   |---|---:|
   | OFF_BY_ONE | 152 |
   | LOOP_BOUNDARY | 108 |
   | ASSIGN_VS_COMPARE | 80 |
   | UNINITIALIZED_VAR | 60 |
   | RANGE_CHECK | 22 |
   | INT_OVERFLOW | 16 |
   | ARRAY_BOUNDS | 0 (shrunk arrays did not fail these tests) |

   The repair rule already names 252 of them.

**Leakage guard.** The harness adds an in-domain extra row only to folds whose training side holds
that row's problem cluster (`extra_training_rows` returns the cluster; `oof_probabilities`
filters), so no fold trains on mutants of the problem it scores.

**Results**, out of fold, on top of `s6_split_feat_p08`:

| Candidate | False alarm | Precision | Recall | Estimable macro-F1 |
|---|---:|---:|---:|---:|
| s6_split_feat_p08 | 27/998 | 0.782 | 0.545 | 0.639 |
| s8_learned_mutants_w1 | 53/998 | 0.716 | 0.561 | 0.640 |
| s8_learned_mutants_w05 | 42/998 | 0.741 | 0.558 | 0.644 |

| Paired comparison | Macro-F1 (95%) | False alarm (95%) |
|---|---|---|
| s6 → s8 weight 1 | −0.001 (−0.026, +0.028) | **+0.026 (+0.006, +0.050), worse** |
| s6 → s8 weight 0.5 | +0.004 (−0.013, +0.019) | **+0.015 (+0.002, +0.029), worse** |
| s0_ref → s8 weight 0.5 | **+0.031 (+0.006, +0.113)** | −0.022 (−0.039, −0.003) |

**Result: the mutants add nothing and raise false alarms.** They make the classifier name a bug more
often without naming it better. The last row is the first candidate with a macro-F1 interval above
0 against the served configuration, but s6 → s8 shows that gain comes from the split and the 0.8
bar floor, not from the mutants. Not used; no held-out read.

**What the whole series shows.** Every way of adding rows has left the named classes unchanged:
- reweighting;
- capping;
- augmentation;
- operator-proven bugs;
- student-fixed bugs from other problems;
- realistic mutants of our own problems.

What did move the system was decision-side and class-definition work: the OUTPUT_FORMAT split,
its printing features, and the precision floor on the bars. The next step on that side is the
two-stage decision (section 5.4, item 2), and, if the team accepts the trade, the near-miss
`split_fmt_p08` candidate (OTHER_ERROR_SPLIT.md section 7.4).

## 7. Two-stage decision (2026-11-30)

Harness key `two_stage` (`eval_candidate_oof.fit_predict`). Stage 1 is a binary misconception-vs-
OTHER_ERROR XGBoost (`binary:logistic`, same profile). Stage 2 is the multi-class model trained on the
named rows only, so OTHER_ERROR never competes with the named classes. The two combine as
P(OTHER) = 1 − p₁ and P(c) = p₁·p₂(c), and the result goes through the same calibration, cross-fitted
bars (0.8 floor) and runtime. Each two-stage candidate is compared with its single-stage twin.

| Candidate | False alarm | Precision | Recall | Estimable macro-F1 |
|---|---:|---:|---:|---:|
| s0_ref_p08 (single stage, no split) | 24/998 | 0.805 | 0.526 | 0.611 |
| t0_two_stage_p08 | 22/998 | 0.796 | 0.518 | 0.601 |
| s6_split_feat_p08 (single stage, split) | 27/998 | 0.782 | 0.545 | 0.639 |
| t1_two_stage_split_p08 | 29/998 | 0.767 | 0.518 | 0.602 |

| Paired | Macro-F1 (95%) | False alarm (95%) |
|---|---|---|
| s0_ref_p08 → t0 | −0.010 (−0.048, +0.009) | −0.002 (−0.013, +0.013) |
| s6_split_feat_p08 → t1 | **−0.028 (−0.132, −0.010), worse** | +0.002 (−0.005, +0.008) |

**Result: two stages are worse.** With the split, macro-F1 falls significantly: OUTPUT_FORMAT drops
from 0.73 to 0.63 and INT_OVERFLOW from 0.92 to 0.86. Without the split there is no difference.

A likely reason: stage 2 learns from the ~550 named rows alone and loses the contrast with
OTHER_ERROR that the joint model uses. The imbalance itself was already handled at decision time
by the per-class bars. The single-stage `s6_split_feat_p08` remains the best candidate. Not used;
no held-out read.

## 8. Why the weak classes are missed: repair coverage (2026-11-30)

Out-of-fold errors of the best candidate (`s6_split_feat_p08`, real training rows only). When the
model names a weak class it is almost always right; it **misses** them:

| Class | Real rows | Called OTHER_ERROR | Abstained | Caught |
|---|---:|---:|---:|---:|
| RANGE_CHECK | 27 | 21 | 0 | 5 |
| OFF_BY_ONE | 92 | 50 | 4 | 35 |
| UNINITIALIZED_VAR | 55 | 13 | 14 | 16 |
| LOOP_BOUNDARY | 26 | 2 | 7 | 15 |

The abstentions are the decision rule (a named top class below the global threshold with no bar of
its own), not missing evidence: 1 of the 148 abstained rows lacks a run record.

The classifier's knowledge of these classes comes from the repair evidence. Its misses are rows
where our hand-written edit operators do not find the bug:

| Class | Repair signal on caught rows | On missed rows | On OTHER_ERROR rows |
|---|---|---|---|
| RANGE_CHECK | an edit tried on 100%, fix_all 1.0 | **an edit tried on only 32%**, no fix | tried 19% |
| OFF_BY_ONE | fix_first 1.66 (mean count) | **fix_first 0.16** (tried 96%) | 0.29 |
| UNINITIALIZED_VAR | uninit output differs 0.88 | differs 0.41 | 0.05 |
| LOOP_BOUNDARY | fix_first 1.00 | fix_first 0.73, but no bar → abstain | 0.06 |

**So the lever is repair coverage, not class counts.** The next step is `scripts/learned_repairs.py`:
- The 1,432 reviewed CodeNet student fixes, read forward (buggy context → fix), become 556 repair
  templates: LOOP_BOUNDARY 70, RANGE_CHECK 150, ARRAY_BOUNDS 50, ASSIGN_VS_COMPARE 26,
  INT_OVERFLOW 87, OFF_BY_ONE 159, UNINITIALIZED_VAR 14.
- They are applied to every program and measured with the same `_measure` as the existing repairs.
- The results become new `lrep.*` features.

This uses the external data as knowledge of how students fix bugs, which can transfer to new
problems, rather than as training rows, which did not. Running it needs the raw program code on the
G: drive.

### 8.1 Learned repairs: result (2026-12-01)

The run covered 3,384 rows (`cache/learned_repairs/`, `scripts/learned_repairs.py`).

**The signal is real.** Share of real training rows where a learned student-style fix repairs the
first failing test:

| Class | Class rows | OTHER_ERROR rows | fix_all on class rows | fix_all on OTHER_ERROR rows |
|---|---:|---:|---:|---:|
| RANGE_CHECK | 33% | 1% | 26% | 0% |
| LOOP_BOUNDARY | 77% | 4% | 46% | 1% |
| OFF_BY_ONE | 45% | 13% | 4% | 1% |
| INT_OVERFLOW | 12% | 1% | 8% | 1% |
| ARRAY_BOUNDS, UNINITIALIZED_VAR | ≈0 | | | |

**It does not move the model:**

| Paired | Macro-F1 (95%) | False alarm |
|---|---|---|
| s6_split_feat_p08 → l1_lrep_split_p08 (+ `lrep.*` features) | −0.006 (−0.019, +0.006) | unchanged |
| s0_ref_p08 → l0_lrep_p08 | +0.001 (−0.011, +0.032) | unchanged |

RANGE_CHECK F1 stays at 0.31 in every candidate.

**As a rule stage it is not precise enough.** The rule would be "exactly one class's learned fix
passes every test, and repair-first did not fire". It fires on 10 real training rows and is right
on 7 (0.70, under the 0.8 bar). It would add 3 correct and 1 wrong RANGE_CHECK call on rows the
best model misses, and fires on no dev-gold row. Where a learned fix repairs everything, the
hand-written repairs had mostly found it already. Its extra coverage is in first-test fixes, which
are too common on OTHER_ERROR rows (13% for OFF_BY_ONE) to decide on.

**Conclusion.** Repair coverage explains the misses (section 8), but learned edits from other
problems widen it only a little. The remaining levers are the ones outside this branch's reach:
- more **human-labelled in-domain rows** for the weak classes, chosen by the model (active
  learning);
- a **larger held-out set**, so gains of +0.02 can be seen;
- a decision on the near-miss `split_fmt_p08`, either by the team or on the confirmatory set.

## 9. Active-learning review package (2026-12-01)

`scripts/build_active_review.py` works in four steps.

1. **pool:** failing programs on the 21 training problems that are not already in the dataset
   (154 were). That gives 428 programs: 360 CodeNet, 52 CodeStream and 16 ProgPedia. The in-domain
   sources have few unlabelled failures left.
2. **run:** run records through the dataset's runner.
3. **score:** features built the merge's way, scored by `models_split_p08`. 395 programs fail a
   test. The runtime names OTHER_ERROR 257 times, OUTPUT_FORMAT 43, OFF_BY_ONE 37, INT_OVERFLOW 22,
   UNINITIALIZED_VAR 12, LOOP_BOUNDARY 6 and RANGE_CHECK 3.
4. **package:** for each weak class, up to 15 programs the model names as that class (confirming
   them adds real rows fastest) and its highest-probability misses, filling 25, plus 20 random
   controls:

   | Group | RANGE_CHECK | OFF_BY_ONE | UNINITIALIZED_VAR | LOOP_BOUNDARY |
   |---|---:|---:|---:|---:|
   | named | 3 | 15 | 12 | 6 |
   | missed | 22 | 10 | 13 | 19 |

   That is 120 items over 13 problems.

**Handover** (all in the git-ignored cache):
- `cache/active_review/package/rater_package_active_v1.zip`: the blind sheet, programs, statements
  and first failing tests, under neutral ids, with no label and no model output.
- `coordinator/key.csv`: the model's decision and score per item. Private.

**After the reviews:**
- Measure the yield per group (the share labelled as the target class) against the controls.
- Ingest rows both raters agree on as new real training rows, with basis `human` and
  `signed_off_by`.
- Re-score in the harness.

The misses for OFF_BY_ONE and LOOP_BOUNDARY have low model probabilities: only 3 and 0 programs
reach 0.2. Expect a low yield there; it measures how much the model misses.

## 10. Inventory of what is left, and the plan (2026-12-01)

**Current balance** (real training rows, split branch). OTHER_ERROR 812, OUTPUT_FORMAT 186,
ARRAY_BOUNDS 102, OFF_BY_ONE 92, INT_OVERFLOW 66, UNINITIALIZED_VAR 55, RANGE_CHECK 27,
LOOP_BOUNDARY 26, STALE_EXIT 8, and 1–2 for the rule-only and assignment classes. OTHER_ERROR is
8.0x ARRAY_BOUNDS and 31x LOOP_BOUNDARY. Reducing OTHER_ERROR further is done: section 3 and
section 5 show no other learnable split. Balance has to come from more real rows of the named
classes.

**Sources checked:**

| Source | What is there | Usable? |
|---|---|---|
| Dev-gold rows as training (205 real) | `d1_devgold_split_p08`, same 1,367 train rows: macro-F1 0.635 → 0.617, false alarm 27 → 53 | no: worse |
| CodeNet problems not in the dataset (57, 47,396 failing programs) | all 57 are confirmatory candidates, reserved or excluded | no: off limits |
| CodeNet **training** problems (9) | **76,727 failing C/C++ programs, 568 labelled**; derived tests exist | **yes: largest in-domain pool** |
| CodeStream / ProgPedia training problems | about 239 and 231 unlabelled failing programs | small |
| App database (`tracelearn.db`) | 44 development submissions | not yet. Real student data after deployment with consent would be the best source of all |
| `TraceLearn_Dataset_Starter`, `poc_data` | 8 curated synthetic problems | no |
| **ITSP** (IIT Kanpur CS-101) and **IntroClass** (UC Davis intro C) | CS1 C programs with tests and student fixes. ITSP: 661 buggy/repaired pairs over 74 assignments. IntroClass: 998 defects over 6 assignments, BSD | **yes: new problems in CS1 style, untried.** ITSP licence to check |

**Plan, ranked by expected effect on the held-out problems:**
1. **CS1 fix pairs from ITSP and IntroClass.**
   - Same pipeline as the CodeNet pilot: the fix labeller, reviewed sub-rules, execution check.
   - Unlike AtCoder they are introductory-course C programs, like ProgPedia and CodeStream, and
     ITSP adds about 74 new problems. Problem diversity in the right style is what every failed
     attempt lacked.
   - Needs a download, and ITSP's licence checked.
2. **Human review of the active-learning package** (section 9). Every confirmed row is in-domain
   and human-labelled.
3. **Verified bugs on our 9 CodeNet training problems:** repair-first rows (precision 0.89 on real
   rows) and learned-repair rows. At the ~9% yield seen before, 3,000 sampled programs give roughly
   270 named real rows. They are added fold-aware, so they help other problems only through
   transfer; expect a gain mainly on CodeNet-style problems.
4. **Collect the app's own submissions** once deployed with consent: the target distribution itself.

### 10.1 CS1 fix pairs from ITSP and IntroClass: result (2026-12-02)

Both repositories were cloned into `Datasets_RAW/cs1_pairs/`: ITSP is MIT, IntroClass BSD-3-Clause.
`scripts/mine_cs1_fix_pairs.py` uses the reviewed labeller and sub-rules, and the execution check
runs them as C.

- **Pairs:** 661 ITSP and 884 IntroClass consecutive-version pairs. Only 138 carry a reviewed
  single-edit label; most intro-course fixes change several things at once.
- **Verified: 89 rows over 37 new problems.** OUTPUT_FORMAT 67, OFF_BY_ONE 13, RANGE_CHECK 4,
  LOOP_BOUNDARY 3, ASSIGN_VS_COMPARE 2.
- **Out of fold** on top of `s6_split_feat_p08` (`c1_cs1_fixpairs`): macro-F1 −0.005
  (−0.017, +0.007), false alarm unchanged. OUTPUT_FORMAT falls 0.73 → 0.68: their format bugs come
  from courses that require prompts in the output. Not used.

**Where this leaves the data side.** Every external or mined source now available has been tried:
- CodeNet AtCoder bugs (verified and fix-pair);
- learned mutants;
- learned repairs;
- CS1 fix pairs.

None moves the classifier on our problems. The rows that can still change it are human labels on
our own problems: the active-learning package (section 9), and, once the app is live with
consent, the app's own submissions.

## 11. Wider fix-pair mining for the three short classes (2026-12-03)

Goal: OTHER_ERROR (812 real rows) at most 5x the smallest class, so about 163 real rows per class.
After section 4, UNINITIALIZED_VAR needed +72, ASSIGN_VS_COMPARE +93 and STALE_EXIT +155.

**Tests without a generator.** `scripts/codenet_generic_tests.py` builds tests from the statement's
samples plus 40 perturbed copies. Counts that size a later line stay fixed or shrink, with the
line cut to match. Other integers are redrawn within the range the samples show, or set to an edge
value. Strings get some characters redrawn. Expected outputs use the same consensus rule as
`mine_codenet_verified.build_tests`: at least 5 of 9 accepted submissions that reproduce every
sample must agree. The 592 eligible problems are AtCoder, score ≤ 300, English, with samples, and
not refused. They are ranked by same-user fail → accept pairs. The 535 not yet on disk were
extracted from the archive in one streaming pass (`extract`). **Tests were kept for 490 of 591**
(median 39 tests). The rest were dropped: 57 had too few agreed tests, 44 had samples the
references do not reproduce (floating-point output, several valid answers).

**New sub-rules** (`mine_fix_pairs.classify`, `tests/test_codenet_fix_pairs.py`):
- STALE_EXIT, the fix makes a loop's exit variable move, and the buggy loop never writes it:
  - *loop exit update added*: an update of a variable the condition reads is inserted into the
    body or the `for` step (`while_add_update`, `for_add_missing_step`). This also covers
    `l++; r--;`, and a one-statement body braced to hold the update.
  - *loop update moves the tested variable*: `for (j = c; j < 26; ++i)` → `++j`.
  - *loop tests the stepped variable*: `for (j = 0; i < n; j++)` → `j < n`, or `1 <= n` → `i <= n`.
- UNINITIALIZED_VAR: *declaration initialiser added*, for other integer types (`ll`, `bool`, ...)
  or later names in a declaration list; and *array initialiser added* (`= {}`, `= {0}`, `{}`).

Pairs now also include Time Limit Exceeded → Accepted (`--with-tle`), since a stale loop usually
times out. Only the three classes are kept (`--classes`). At most 15 pairs per class per problem,
each problem seeded by its id (`--per-problem-seed`). Output goes to `cache/fix_pairs_codenet/wide/`.

**Review.** 15 pairs per new sub-rule, plus 15 `=` → `==` pairs as a control, from the first 268
problems' pairs. Two blind agents labelled them: A = B on 88 of 90
(`review/agent_labels_fp_wide/`, `scripts/build_fix_pair_review.py --wide`).

| Sub-rule | Agreed label = draft | Kept |
|---|---:|---|
| loop exit update added → STALE_EXIT | 15/15 | yes |
| loop tests the stepped variable → STALE_EXIT | 15/15 | yes |
| loop update moves the tested variable → STALE_EXIT | 13/13 (2 A≠B) | yes |
| array initialiser added → UNINITIALIZED_VAR | 15/15 | yes |
| declaration initialiser added → UNINITIALIZED_VAR | 14/15 | yes |
| `=` → `==` in a condition (control, already kept) | 15/15 | yes |

The sheet held only three classes, so the reviewers could have guessed which classes were likely.
The control shows they label correct items correctly; it cannot show they would catch a wrong
draft. Read these precisions as an upper bound.

**Result.** 490 problems, 344,158 pairs, 1,803 candidate pairs. 1,423 pass the execution check
(buggy fails a derived test, accepted passes all). Removing 4 already in `accepted.jsonl` by
normalised code leaves **1,419 rows over 295 problems** in
`cache/fix_pairs_codenet/accepted_wide.jsonl`. None are on a refused problem.

| Class | Needed | New verified rows | Problems | Buggy verdict |
|---|---:|---:|---:|---|
| UNINITIALIZED_VAR | +72 | 754 | 209 | WA 746, RE 6, TLE 2 |
| ASSIGN_VS_COMPARE | +93 | 444 | 161 | WA 434, RE 5, TLE 5 |
| STALE_EXIT | +155 | 221 | 109 | TLE 163, WA 37, RE 21 |

By sub-rule:
- UNINITIALIZED_VAR: initialiser added 344, declaration initialiser added 294, array initialiser
  added 116.
- ASSIGN_VS_COMPARE: `=` → `==` 444.
- STALE_EXIT: loop exit update added 93, loop update moves the tested variable 82, loop tests the
  stepped variable 46.

The training repairs already name the same class for 445 of the ASSIGN_VS_COMPARE rows and 403 of
the UNINITIALIZED_VAR rows. They name it for none of the STALE_EXIT rows. So the STALE_EXIT rows are
the only ones that add bugs the first-set repairs cannot already prove. Most failed checks are
UNINITIALIZED_VAR pairs whose buggy program passes here (216): the uninitialised value happens to
be 0 in this runner.

These rows are mined, not yet merged. Merging them into the dataset (`build_codenet_verified_rows.py
--src`, then `merge_dataset.py`) and the out-of-fold check are the next step. (Done in section 12,
through `ingest_verified_lanes.py` instead.)

## 12. The balanced dataset, and what it does to the model (2026-12-04)

### 12.1 Balance reached

Target (owner, 2026-12-03): OTHER_ERROR (812 real train rows) at most 5x every class, counting
execution-verified student fixes, agent-consensus labels and human labels as real, and reviewed
generated buggy/fine pairs as "realistic synthetic" in a column of their own.

**How the rows were added:**
- `scripts/ingest_verified_lanes.py`: four train-only lanes with `label_source = repair_verified`:
  - `tier1h` CodeNet fix pairs, 1,420 rows;
  - `tier1k` the wider run of section 11, 1,398 rows;
  - `tier1i` CodeNet single-edit, 218 rows;
  - `tier1j` ITSP/IntroClass, 88 rows.

  Every new problem is its own train cluster, and confirmatory and dev/test problems are refused.
  A rerun no longer counts its own earlier output as existing rows or refused problems.
- `scripts/make_learned_pairs.py`: buggy/fine pairs for the two classes no real data can fill.
  - **WRONG_LOOP_DIR:** 178 pairs on 37 bank problems, from style C/D solutions only (the bank
    benchmark uses A, B and the reference).
  - **MISSING_BASE_CASE:** 171 pairs, from 8 bank pairs plus accepted CodeNet programs that recurse:
    a `--recursive-only` pass scanned up to 3,000 programs on each of 338 train problems with tests
    and removed one `if (...) return ...;` stopping case.
  - Both sides are execution-checked: the fine program passes every test, and the buggy one fails
    the way the class must (`build_bank_synthetic.failure_fits`).
- **The runtime's applicability check** (`backend/app/diagnosis/applicability.py`) now guards both
  builders. A row whose label the served runtime would rule out for that very program is not kept:
  7 generated MISSING_BASE_CASE pairs (no recursion the runtime can see) and 30 verified rows, most
  of them ASSIGN_VS_COMPARE. `backend/tests/test_applicability.py` caught this.

**Blind review of the generated pairs** (`scripts/build_learned_pair_review.py`, labels in
`review/agent_labels_lp/`):
- **Sheet:** 20 pairs per generated class, mixed with 20 real fix pairs of nine other classes as
  decoys, so the sheet does not give the class away.
- **Agreement:** two agents, A = B on 60 of 60.
- **Precision on the agreed label:** MISSING_BASE_CASE 19/20 = 0.95 (one read as OTHER_ERROR),
  WRONG_LOOP_DIR 20/20. Both pass the 0.8 bar.
- **Decoys:** labelled correctly 17 of 20. The three misses were OFF_BY_ONE pairs read as
  LOOP_BOUNDARY or ARRAY_BOUNDS, the known boundary.

**Result** (`reports/class_balance.md`, train split, OTHER_ERROR 812):

| Class | Real, labelled | Real, verified | Realistic synthetic | OTHER / class |
|---|---:|---:|---:|---:|
| LOOP_BOUNDARY | 26 | 243 | 0 | 3.02 |
| OFF_BY_ONE | 92 | 256 | 0 | 2.33 |
| ARRAY_BOUNDS | 102 | 137 | 0 | 3.40 |
| UNINITIALIZED_VAR | 55 | 790 | 0 | 0.96 |
| INT_OVERFLOW | 66 | 387 | 0 | 1.79 |
| MISSING_BASE_CASE | 2 | 0 | 171 | 4.69 |
| ASSIGN_VS_COMPARE | 1 | 483 | 0 | 1.68 |
| WRONG_LOOP_DIR | 1 | 0 | 178 | 4.54 |
| RANGE_CHECK | 27 | 245 | 0 | 2.99 |
| STALE_EXIT | 8 | 221 | 0 | 3.55 |
| OUTPUT_FORMAT | 186 | 361 | 0 | 1.48 |

**The worst ratio is 4.69 (target met).** Before this work it was 812 (WRONG_LOOP_DIR, 1 row).
Nine classes meet the target on real rows alone. MISSING_BASE_CASE and WRONG_LOOP_DIR meet it only
with the generated pairs: real students in our sources almost never make these two bugs. The merge
passes, with 7,169 rows, and G7 is clean.

### 12.2 What the balanced data does to the classifier

Out of fold, paired with `s6_split_feat_p08` on the same 1,367 real in-domain rows (the new lanes
train but are never scored; `reports/candidates_balance/candidates.md`).

**Harness changes:**
- the training-only flag now keys on `label_source` (keying on the status had dropped one human
  row from scoring);
- `lane_weight` takes a weight per lane or per lane and class, and weight 0 leaves the row out;
- `prior_correction` is new: logit adjustment (Menon et al. 2021).

| Candidate | What changes | Estimable macro-F1 vs s6 (95%) | False alarm vs s6 (95%) | Verdict |
|---|---|---|---|---|
| b1 | all new lanes | −0.044 (−0.167 to −0.015) | −0.010 (−0.030 to +0.004) | worse |
| b2 / b3 | verified lanes weighted 0.3 / 0.1 | −0.045 / −0.046 | +0.039 / +0.040 | worse |
| b4 | verified lanes only | −0.047 (−0.172 to −0.015) | −0.009 | worse |
| b5 | b1 + logit adjustment, tau 1 | −0.034 (−0.155 to −0.001) | **−0.015 (−0.032 to −0.003)** | worse |
| b6 | b1 + logit adjustment, tau 0.5 | −0.035 (−0.158 to −0.001) | −0.013 (−0.031 to −0.001) | worse |
| b8 | b5, verified rows only for UNINIT, ASSIGN, STALE | −0.018 (−0.132 to +0.006) | +0.002 | no difference shown |
| **b7** | b5 without the verified rows of LOOP_BOUNDARY, OUTPUT_FORMAT, INT_OVERFLOW | **−0.008 (−0.087 to +0.010)** | −0.008 (−0.022 to +0.006) | no difference shown |

b7 was rerun on the final, applicability-cleaned merge. The others were run on the merge just
before it, which had 37 more rows.

**What we learned:**
- **The verified outside rows change the class mix, and the model follows the mix.** About 3,000
  named-class rows against 1,063 OTHER_ERROR rows push OTHER_ERROR recall from 0.79–0.84 to
  0.62–0.68. Weighting the lanes down does not fix it. Logit adjustment back to the in-domain mix
  does: OTHER_ERROR F1 returns to 0.82–0.84, and false alarm drops.
- **CodeNet fix pairs hurt three in-domain classes.** LOOP_BOUNDARY falls from 0.60 to 0.44,
  OUTPUT_FORMAT from 0.73 to 0.64 and INT_OVERFLOW from 0.92 to 0.87. These AtCoder bugs look
  different from our CodeStream and PROGPedia bugs. Leaving those three classes' verified rows out
  of training (b7) removes the loss.
- **Gains on the rare classes cannot be measured out of fold.** MISSING_BASE_CASE, WRONG_LOOP_DIR
  and ASSIGN_VS_COMPARE have one real row each, and STALE_EXIT has 8. b7's real macro-F1 (0.532
  against 0.465) rises only through those unestimable classes, so it is not evidence.
- **Bank benchmark** (`eval_bank_benchmark.py score --hold-out-styles`, new `--data-from`): the
  committed data scores accuracy 0.953, macro-F1 0.964 and precision 0.988. b7's training data
  scores 0.953, 0.963 and 0.994. LOOP_BOUNDARY rises from 0.93 to 0.97, RANGE_CHECK from 0.90 to
  0.94, and ARRAY_BOUNDS falls from 0.88 to 0.78. The bank's rare classes were already 1.00 through
  the rule stages, so they have no room to rise. The retrain uses the served feature list without
  the logit adjustment.

**Decision under EVAL_PROTOCOL section 6:**
- No candidate beats `s6_split_feat_p08` out of fold, and the bank is level.
- **So there is no held-out read**, and neither the served model nor the branch's best candidate
  changes.
- The balanced dataset stays: it meets the owner's ratio goal. b7's recipe (logit adjustment, plus
  verified rows only where they do not displace in-domain signal) is how to train on it without
  losing in-domain accuracy.
- A measurable gain on the rare classes needs in-domain real rows. The active-review package
  (section 9) is the route.

## 13. Reference-guided evidence: diff against a correct program (2026-12-04/05)

**Idea.** Diagnose a failing program by how it differs from the nearest correct program of the same
problem. This is search, align, repair, as in CLARA, Gulwani et al. (PLDI'13) and Verifix. It
needs no label, so the same evidence exists for a bank problem, a real student problem and a new
custom problem.

**Method** (`scripts/reference_diff.py`, `scripts/build_reference_pool.py`,
`counterfactual_evidence.reference_counterfactuals`):
1. **Reference pool.** Up to 30 correct programs per problem and language, one per user, fixed seed.
   - Sources: the bank's reference solution and its four style bases; accepted PROGpedia,
     CodeStream and CodeNet submissions.
   - Size: 11,296 references for 430 problems.
   - It lives in a git-ignored research-only cache.
   - A row never sees its own student's programs or the program it was made from (`exclusions.jsonl`).
2. **Nearest reference** by canonical token similarity. Chosen names become placeholders. The
   reference's identifiers are then renamed onto the student's: a majority vote, one-to-one.
3. **Hunks.** Each differing token hunk is classed by the blind-reviewed fix-pair rules
   (`mine_fix_pairs.classify`).
4. **Two kinds of transplant, each run on the tests:**
   - **culprit:** one student hunk put alone into the correct program. Does it now fail the
     student's first failing test?
   - **forward:** one reference hunk put alone into the student's program. Does it fix the first
     failing test, or every test?

The culprit search tests one bug at a time, as the bank v2 two-bug labelling rule does.

**Pilot precision.** When exactly one culprit is found, its class is right on:

| Rows | Right |
|---|---:|
| Real | 59/63 |
| Synthetic | 122/238 |
| Verified lanes | 193/421 |
| Bank v1 | 69/113 |

The signal is precise on real rows and noisy on the synthetic lanes, which dominate training.

**As model features (grouped out of fold, 1,367 real rows, paired against s6, rule mode fallback).**

| Candidate | Added | Real macro-F1 | Difference (95%) | False alarm |
|---|---|---:|---|---:|
| s6 | — | 0.524 | — | 0.068 |
| r1 | all 48 `ref.*` | 0.488 | −0.023 (−0.105 to −0.002), worse | 0.070 |
| r2 | + 11 `bank.*` | 0.464 | −0.074, worse | 0.053 |
| r4 | `repair.obo_*`, `nw_*` | 0.527 | −0.002, no difference | 0.087 |
| r6 | `ref` culprit signals only (14) | 0.526 | −0.008, no difference | 0.073 |
| r7 | `bank.idx_val`, `bank.twice` | 0.524 | −0.011, no difference | 0.047 |
| **r8** | r6 + r7 | **0.529** | −0.002 (−0.116 to +0.016), no difference | 0.073 |

Two lessons:
- **The full `ref` block hurts real rows.** Its hunk counts and forward fixes are noisy on the
  synthetic lanes. Only the culprit signals carry over.
- **The `bank.*` tag shares make the model unsure on every real row.** Real OTHER_ERROR
  abstentions rise from 259 to 607. These features exist only on the 587 bank synthetic rows,
  so they act as a lane fingerprint. They also carry little class signal: each bank problem
  probes one misconception, so the failing tag group names the right class for M03 (20/20)
  and M02 (10/23), but almost never for the rest (OFF_BY_ONE 0/67, LOOP_BOUNDARY 6/47).

**On the target, bank v2** (style held out, fallback, `eval_bank_benchmark.py score --v2
--hold-out-styles --retrain-rest --records records_v14.jsonl`):

| | Base | + all blocks | **+ r8 features** |
|---|---:|---:|---:|
| Problem-weighted macro-F1 | 0.742 | 0.749 | **0.777** |
| Two-bug accuracy | 0.587 | — | 0.663 |
| Precision when named | 0.825 | 0.835 | 0.865 |
| False alarm | 0.225 | 0.325 | 0.250 |

In the split taxonomy, r8 passes both steps of the selection rule (EVAL_PROTOCOL section 5). The
backend serves no OUTPUT_FORMAT class, though. Trained in the served taxonomy (r9), the same
features raise real false alarm from 12/998 to 18/998, with a paired interval of +0.000 to
+0.013. That fails the guard, so the model files were not replaced. docs/MODEL_LOG.md
(2026-12-05) has this result, the WRONG_LOOP_DIR rule and the two-bug lane. The served runtime
moved from 0.742 to 0.812 on bank v2 without a new model.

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
- [PyMETA](https://arxiv.org/abs/2606.30610),
  [error-type relations in LLM prompts](https://arxiv.org/abs/2404.19336),
  [conceptual mutation testing](https://arxiv.org/pdf/2401.00021),
  [BugFarm / LLM bug generation](https://arxiv.org/abs/2310.02407)
- [BePKT](https://arxiv.org/pdf/2112.08273),
  [Code-DKT](https://educationaldatamining.org/edm2022/proceedings/2022.EDM-long-papers.5/index.html)
- [Abstention benchmarks under imbalance](https://arxiv.org/pdf/2401.12708),
  [abstention under label shift](https://arxiv.org/pdf/1802.07024),
  [balanced-error rejection (ICLR 2024)](https://proceedings.iclr.cc/paper_files/paper/2024/file/c4f129179494c1ea14b63fc0019f3095-Paper-Conference.pdf)
- [Multi-positive and unlabeled learning](https://www.ijcai.org/proceedings/2017/444),
  [cost-sensitive MPU](https://arxiv.org/html/2510.25226v1)
- [Reducing Network Agnostophobia](https://arxiv.org/abs/1811.04110),
  [one-versus-all rejection](https://arxiv.org/html/2311.13355v2)
