"""Which misconception classes are even possible for this program?

A learned classifier trained mostly on mutants of loop-heavy programs will name
a loop misconception for a program that has no loop. Real beginner failures
are often exactly that kind of program (wrong output format, wrong formula), and
dev-gold clusters of CodeStream have a median of 0 loops against 5 in the real
training rows (`reports/shift_dev_gold.md`).

This module encodes NECESSARY conditions only: a construct a misconception cannot
exist without. If the construct is absent the class is ruled out before the
abstain decision, and its probability moves to OTHER_ERROR (`move_ruled_out_mass`). A rule is
silent (the class stays possible) when the feature it needs is missing, and when
a class can occur without any simple construct (INT_OVERFLOW, UNINITIALIZED_VAR,
and OFF_BY_ONE: 7 of 16 rule-labelled CodeStream OFF_BY_ONE rows have no loop,
array or recursion, because the off-by-one sits in a formula).

A second table, EVIDENCE, holds the observable evidence a class normally leaves: an
out-of-bounds access crashes or is flagged by the compiler or sits in an index
expression; endless recursion crashes or times out; an assignment used as a condition
shows in the code or in a compiler warning. A class is ruled out when its evidence is
KNOWN to be absent (every feature the gate reads is present and none shows it). A
missing feature means "cannot tell", so the class stays possible. The served gate is
ASSIGN_VS_COMPARE. The ARRAY_BOUNDS and MISSING_BASE_CASE gates are candidates, not served
(`EXECUTION_EVIDENCE`): their old versions read fields that serving never fills. Gates for
STALE_EXIT (no timeout in 15 of 41 mutants), WRONG_LOOP_DIR (no `--` in 16 of 31) and
UNINITIALIZED_VAR (no compiler report in 8 of 39) were tried and removed: the symptom
is not reliable enough to demand.

Why. Measured on 140 blind-labelled failures of problems held out from training
(`reports/blind_test_eval.md`, first run), the served model named ARRAY_BOUNDS for 25
of 112 programs that were wrong for another reason and got none of the 28 real
misconceptions right: a class dominated by one source (PROGPedia rows) became "the
answer for any program with an array". A wrong name costs a student more than an
abstention, so a name needs evidence.

These are definitions, not learned values, so they do not drift with the data.
`tests/test_applicability.py` pins that no certain training row (execution-
verified mutant or repair-verified real row) is ruled out by its own label, and
`scripts/eval_applicability.py` reports the rate for weak rows.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, Mapping, Sequence

import numpy as np


@dataclass(frozen=True)
class Rule:
    label: str
    needs: str                      # construct (no article) the class cannot exist without
    possible: Callable[[Mapping[str, float | None]], bool | None]   # None = cannot tell


def _val(features: Mapping[str, float | None], name: str) -> float | None:
    value = features.get(name)
    return None if value is None else float(value)


def _any_positive(features: Mapping[str, float | None], names: tuple[str, ...]) -> bool | None:
    values = [_val(features, n) for n in names]
    if all(v is None for v in values):
        return None
    return any(v is not None and v >= 1 for v in values)


def _has_loop(f):
    return _any_positive(f, ("static.loop_count",))


def _has_array_like_or_loop(f):
    # The array detector is a regex and misses macro-sized, multi-dimensional and
    # pointer arrays (about 40% of the rule-labelled PROGPedia array rows), so a
    # loop, where indexing normally happens, keeps the class possible too.
    return _any_positive(f, ("static.array_decl_count", "static.uses_vector", "static.uses_malloc_free",
                             "semantics.idx_minus1", "semantics.idx_plus1", "static.loop_count"))


def _has_recursion(f):
    return _any_positive(f, ("semantics.recursion",))


def _has_condition(f):
    return _any_positive(f, ("static.if_count", "static.loop_count", "static.switch_count"))



RULES: tuple[Rule, ...] = (
    Rule("CPP_LOOP_BOUNDARY", "loop", _has_loop),
    Rule("CPP_WRONG_LOOP_DIR", "loop", _has_loop),
    Rule("CPP_STALE_EXIT", "loop", _has_loop),
    Rule("CPP_ARRAY_BOUNDS", "array, vector, buffer, index expression or loop", _has_array_like_or_loop),
    Rule("CPP_MISSING_BASE_CASE", "recursive call", _has_recursion),
    Rule("CPP_RANGE_CHECK", "condition (if, loop or switch)", _has_condition),
    Rule("CPP_ASSIGN_VS_COMPARE", "condition (if, loop or switch)", _has_condition),
)
RULES_BY_LABEL = {r.label: r for r in RULES}


def _evidence(names: tuple[str, ...]):
    """True when any named feature is >= 1, False when all are known and none is, None if none is known."""
    def possible(features: Mapping[str, float | None]) -> bool | None:
        return _any_positive(features, names)
    return possible


def _has_all(features: Mapping[str, float | None], names: tuple[str, ...]) -> bool:
    return all(_val(features, n) is not None for n in names)


def _any_above_zero(features: Mapping[str, float | None], names: tuple[str, ...]) -> bool:
    """True when any named feature is known and greater than 0 (for shares such as `fr_crash`)."""
    return any((v := _val(features, n)) is not None and v > 0 for n in names)


# Execution gates for ARRAY_BOUNDS and MISSING_BASE_CASE: NOT SERVED (docs/PARALLEL_WORK_PLAN.md, F1).
#
# These two gates used to read the dataset's `tests.*` and `runtime.*` blocks. The served path
# (`model_runner.code_features`) never fills those blocks, so in serving the gates could never rule
# a class out, while the evaluation (which reads `features.csv`) ruled ARRAY_BOUNDS out on 596 of
# 7,280 rows and MISSING_BASE_CASE on 77. Evaluated precision was therefore not what students got.
# They are now off by default, which is exactly what has always been served, so evaluation and
# serving agree (`backend/tests/test_gate_parity.py`).
#
# The versions below read only fields both paths fill (the run record's `evidence` block,
# compiler warnings, `semantics`). They are a candidate, switched on with
# `ruled_out(..., execution_gates=True)`: on 2026-12-06 they would rule ARRAY_BOUNDS out on 4,591
# rows (not 1,683) and rule 7 labelled rows out by their own label (6 verified-lane ARRAY_BOUNDS
# rows and stu-s2-f-08-01). Serving them changes the model's answers, so they must win a candidate
# comparison first (EVAL_PROTOCOL section 5); they are not a parity fix.
_CRASH_SIGNS = ("evidence.ff_crash", "evidence.fr_crash")          # a test ended in a runtime error
_MEMORY_SIGNS = ("evidence.sa_oob", "evidence.sa_stack", "evidence.sa_heap", "evidence.sa_global",
                 "evidence.sa_null", "evidence.sa_vla")            # a sanitizer saw a bad access
_STOP_SIGNS = ("evidence.ff_timeout", "evidence.fr_timeout", "evidence.sa_so", "evidence.rt_so")


def _array_bounds_evidence(f: Mapping[str, float | None]) -> bool | None:
    shown = (_any_above_zero(f, _CRASH_SIGNS + _MEMORY_SIGNS)
             or bool(_any_positive(f, ("warnings.array_bounds", "semantics.index_is_bound",
                                       "semantics.idx_plus1", "semantics.idx_minus1"))))
    if shown:
        return True
    # Known-absent only when the tests ran, the sanitizer ran, and the index code was read.
    observed = (_has_all(f, ("evidence.fr_crash", "semantics.index_is_bound"))
                and _val(f, "evidence.sa_avail") == 1)
    return False if observed else None


def _recursion_evidence(f: Mapping[str, float | None]) -> bool | None:
    shown = (_any_above_zero(f, _CRASH_SIGNS + _STOP_SIGNS + ("evidence.sa_null",))
             or bool(_any_positive(f, ("warnings.infinite_recursion",))))
    no_base = _val(f, "semantics.recursion") == 1 and _val(f, "semantics.base_case") == 0
    if shown or no_base:
        return True
    return False if _has_all(f, ("evidence.fr_crash", "evidence.fr_timeout", "semantics.base_case")) else None


EVIDENCE: tuple[Rule, ...] = (
    Rule("CPP_ASSIGN_VS_COMPARE", "assignment in a condition or a parentheses warning",
         _evidence(("semantics.assign_in_cond", "warnings.parentheses"))),
)

# Candidate gates, not served: see the note above `_CRASH_SIGNS`.
EXECUTION_EVIDENCE: tuple[Rule, ...] = (
    Rule("CPP_ARRAY_BOUNDS", "crash, array warning or index equal to the length", _array_bounds_evidence),
    Rule("CPP_MISSING_BASE_CASE", "crash, timeout or recursion without a base case", _recursion_evidence),
)


def ruled_out(features: Mapping[str, float | None], execution_gates: bool = False) -> dict[str, str]:
    """Classes this program cannot exhibit (missing construct) or shows no evidence of.

    `execution_gates` adds the candidate ARRAY_BOUNDS and MISSING_BASE_CASE gates, which are not
    served (see the note above `_CRASH_SIGNS`).
    """
    out: dict[str, str] = {}
    for rule in RULES:
        if rule.possible(features) is False:
            out[rule.label] = f"the program has no {rule.needs}"
    for rule in EVIDENCE + (EXECUTION_EVIDENCE if execution_gates else ()):
        if rule.label not in out and rule.possible(features) is False:
            out[rule.label] = f"no {rule.needs} was observed"
    return out


OPEN_SET_LABEL = "CPP_OTHER_ERROR"


def move_ruled_out_mass(probs: np.ndarray, classes: Sequence[str], masked: Iterable[str]) -> np.ndarray:
    """Give the probability of impossible classes to OTHER_ERROR.

    Renormalizing over the remaining classes would make the model MORE sure of a
    different, equally unsupported class (measured on unseen CodeStream clusters:
    OFF_BY_ONE answers went from 7 to 51). When the evidence points at a
    misconception the program cannot contain, the honest reading is "something
    else is wrong", so that mass goes to the open-set label.
    """
    out = np.array(probs, dtype=float, copy=True)
    names = list(classes)
    if OPEN_SET_LABEL not in names:
        return out
    sink = names.index(OPEN_SET_LABEL)
    for label in masked:
        if label in names and label != OPEN_SET_LABEL:
            i = names.index(label)
            out[sink] += out[i]
            out[i] = 0.0
    return out
