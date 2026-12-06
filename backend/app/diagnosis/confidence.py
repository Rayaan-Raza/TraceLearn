from __future__ import annotations
import yaml
from pathlib import Path
from backend.app.analysis.evidence_models import EvidenceRecord
from backend.app.config import settings
from backend.app.diagnosis.cpp_mapping import TAG_TO_CODE
from backend.app.diagnosis.evidence_contract import OBSERVED_SOURCE_VALUES
from backend.app.diagnosis.rules import aggregate_scores
from backend.app.diagnosis.taxonomy import ALL_MISCONCEPTIONS, NO_MISCONCEPTION, UNCERTAIN

_weights_cache: dict | None = None

def load_weights() -> dict:
    global _weights_cache
    if _weights_cache is None:
        path = Path(settings.evidence_weights_path)
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        _weights_cache = raw
    return _weights_cache

def apply_evidence_weights(records: list[EvidenceRecord]) -> list[EvidenceRecord]:
    cfg = load_weights()
    w = cfg.get("weights", {})
    mapping = {
        "STATIC_RANGE_N_PLUS_ONE": w.get("static_strong", 0.30),
        "STATIC_ITER_VALUE_USED_AS_INDEX": w.get("static_strong", 0.30),
        "STATIC_NO_RETURN": w.get("static_strong", 0.30),
        "STATIC_PRINT_INSTEAD_OF_RETURN": w.get("static_strong", 0.30),
        "DIAGNOSTIC_UPPER_BOUNDARY_FAIL": w.get("diagnostic_match", 0.35),
        "DIAGNOSTIC_EMPTY_LIST_FAIL": w.get("diagnostic_match", 0.35),
        "DIAGNOSTIC_RETURN_VALUE_FAIL": w.get("diagnostic_match", 0.35),
        "DIAGNOSTIC_INDEX_VS_VALUE_FAIL": w.get("diagnostic_match", 0.35),
        "RUNTIME_INDEX_ERROR": w.get("runtime_support", 0.15),
        "TEST_HIDDEN_FAIL": w.get("general_test_pattern", 0.10),
        "TEST_VISIBLE_FAIL": w.get("general_test_pattern", 0.10),
        "SEQUENCE_CODE_CHANGED": w.get("previous_same_problem", 0.10),
        "CROSS_PROBLEM_RECURRENCE": w.get("cross_problem_recurrence", 0.20),
        "RELATED_SUCCESS_AFTER_MISCONCEPTION": w.get("related_success", -0.20),
        "EXECUTION_SYNTAX_ERROR": w.get("conflicting_diagnostic", -0.20),
        "DIAGNOSTIC_CONFLICTING_OUTCOMES": w.get("conflicting_diagnostic", -0.20),
    }
    # The C++ static codes carry the same meaning as the Python strong
    # patterns, so they take the same named weight. They are listed here
    # rather than in the frozen YAML: the freeze protects the *values*, and
    # an unmapped code silently fell back to 0.05, which is why no C++ attempt
    # ever cleared the review threshold.
    for code in (
        "CPP_ASSIGN_IN_CONDITION", "CPP_LOOP_LE_BOUND", "CPP_ARRAY_AT_SIZE",
        "CPP_UNINIT_VAR", "CPP_INT_OVERFLOW_RISK", "CPP_MISSING_BASE_CASE",
        "CPP_GCC_UNINIT", "CPP_GCC_ASSIGN", "CPP_GCC_BOUNDS", "CPP_GCC_OVERFLOW",
    ):
        mapping[code] = w.get("static_strong", 0.30)
    # One entry per diagnostic tag of both banks. The tag tables live in
    # `cpp_mapping`, so a new bank tag picks up a weight without a change
    # here.
    for tags in TAG_TO_CODE.values():
        for tag in tags:
            mapping[f"DIAGNOSTIC_{tag.upper()}_FAIL"] = w.get("diagnostic_match", 0.35)
    decay = cfg.get("history", {}).get("decay_factor", 0.80)
    out: list[EvidenceRecord] = []
    for rec in records:
        if rec.source_type == "model":
            # The classifier already scaled its weight by its calibrated
            # probability (`model_evidence`); a fixed table entry would
            # throw that away.
            base = rec.weight if rec.direction == "support" else 0.0
        else:
            base = mapping.get(rec.evidence_code, 0.05 if rec.direction == "support" else 0.0)
        if rec.source_type == "history" and base:
            # `age` is the attempt distance set by `HistoryAnalyzer`. The
            # engines restore `details` from storage, so the decay applies on
            # the diagnosis path as well as on the stored weight.
            age = max(0, int(rec.details.get("age", 0) or 0))
            base *= decay ** age
        nr = EvidenceRecord(
            source_type=rec.source_type, evidence_code=rec.evidence_code,
            direction=rec.direction, weight=base if rec.direction != "neutral" else 0.0,
            description=rec.description, misconception_id=rec.misconception_id, details=rec.details,
        )
        out.append(nr)
    return out

def clamp(v: float) -> float:
    return max(0.0, min(1.0, v))

# Misconceptions the classifier has no class for; under `model_first` the rules keep them.
RULE_ONLY_MISCONCEPTIONS = frozenset({"M02_INDEX_VALUE", "M03_MISSING_RETURN"})
# Classes the classifier has a column for but never names: their probability is folded into
# OTHER_ERROR (`xgb_classifier.RULE_ONLY_CLASSES`, `mask_rule_only`). The classifier's "OTHER_ERROR"
# therefore includes them, so it does not overrule the rules naming one, provided a failing
# diagnostic test of that class STOPPED (crashed or timed out): recursion that never reaches its
# base case does not return a wrong value. Before 2026-12-06 the OTHER always won: the base-case
# tests named 6 of 7 MISSING_BASE_CASE programs of the fresh classroom cohort with rules alone, 1
# of 7 survived the classifier's OTHER (docs/CLASSROOM_SIM.md). Without the "stopped" condition the
# same change named 2 wrong-answer programs on bank v2 (CP34). WRONG_LOOP_DIR has no diagnostic test,
# so in practice this is MISSING_BASE_CASE; its class rule in the model path decides first anyway.
MODEL_MASKED_CLASSES = frozenset({"CPP_MISSING_BASE_CASE", "CPP_WRONG_LOOP_DIR"})


def _rules_keep_masked_class(records: list[EvidenceRecord], primary: str | None) -> bool:
    return primary in MODEL_MASKED_CLASSES and any(
        r.source_type == "test" and r.direction == "support" and r.misconception_id == primary
        and (r.details or {}).get("stopped") for r in records)
LONGITUDINAL = frozenset({"history", "sequence", "context"})


def gate_longitudinal(records: list[EvidenceRecord]) -> list[EvidenceRecord]:
    """Drop history/sequence support for misconceptions this attempt shows no sign of.

    Earlier problems say how likely a misconception is, not whether this attempt has it.
    Without the gate a student's earlier loop bug named a misconception on a later failure
    that had nothing to do with it (docs/6-nov.md section 18).
    """
    observed = {r.misconception_id for r in records
                if r.direction == "support" and r.source_type in OBSERVED_SOURCE_VALUES and r.misconception_id
                and not (r.source_type == "model" and r.evidence_code != "MODEL_PREDICTION")}
    return [r for r in records
            if not (r.source_type in LONGITUDINAL and r.direction == "support" and r.misconception_id
                    and r.misconception_id not in observed)]


def _model_first(records: list[EvidenceRecord], result: dict) -> dict:
    """The model's named class decides; its "none of my classes" leaves only the misconceptions it
    cannot name: the rule-only ones, and a class masked into its OTHER_ERROR whose diagnostic test
    stopped (`_rules_keep_masked_class`)."""
    if result["primary"] == NO_MISCONCEPTION and result["uncertainty"] == "low":
        return result                               # every test passed
    model = next((r for r in records if r.source_type == "model"
                  and r.evidence_code in ("MODEL_PREDICTION", "MODEL_OTHER_ERROR")), None)
    if model is None:
        return result                               # no prediction, or it abstained: points decide
    if model.evidence_code == "MODEL_PREDICTION":
        p = float((model.details or {}).get("top_probability") or 0.5)
        alt = result["primary"] if result["primary"] not in (model.misconception_id, NO_MISCONCEPTION, UNCERTAIN) else result.get("alternative")
        return {**result, "primary": model.misconception_id, "primary_confidence": p,
                "alternative": alt if alt != model.misconception_id else None,
                "uncertainty": "low" if p >= 0.55 else "medium", "requires_review": False,
                "explanation": {**result["explanation"], "policy": "model_first"}}
    if result["primary"] in RULE_ONLY_MISCONCEPTIONS or _rules_keep_masked_class(records, result["primary"]):
        return result
    return {**result, "primary": UNCERTAIN, "uncertainty": "high", "requires_review": True,
            "explanation": {**result["explanation"], "policy": "model_first"}}


def fuse_diagnosis(records: list[EvidenceRecord]) -> dict:
    if settings.history_needs_observed_support:
        records = gate_longitudinal(records)
    result = _fuse_points(records)
    if settings.model_fusion == "model_first":
        result = _model_first(records, result)
    return result


def _fuse_points(records: list[EvidenceRecord]) -> dict:
    cfg = load_weights()
    thresholds = cfg.get("thresholds", {})
    review_conf = thresholds.get("review_confidence", 0.35)
    margin = thresholds.get("hypothesis_margin", 0.10)
    weighted = apply_evidence_weights(records)
    scores = aggregate_scores(weighted)
    if any(r.evidence_code == "EXECUTION_SYNTAX_ERROR" for r in weighted):
        return {
            "primary": NO_MISCONCEPTION, "primary_confidence": 0.1,
            "alternative": None, "alternative_confidence": None,
            "uncertainty": "high", "requires_review": True,
            "explanation": {"scores": scores, "supporting": [], "conflicting": [r.__dict__ for r in weighted if r.direction=="conflict"]},
        }
    conflict_diag = any(r.evidence_code == "DIAGNOSTIC_CONFLICTING_OUTCOMES" for r in weighted)
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    primary, pscore = ranked[0]
    alt, ascore = ranked[1] if len(ranked) > 1 else (None, 0.0)
    pconf = clamp(pscore)
    aconf = clamp(ascore) if alt else None
    if any(r.evidence_code == "TEST_ALL_PASSED" for r in weighted):
        # Every test passed, including the diagnostic tests that target each
        # misconception. A code pattern or an earlier attempt alone cannot
        # outweigh that, so this is a confident "no misconception", not an
        # uncertain case for review. History still matters on failing attempts.
        return {
            "primary": NO_MISCONCEPTION,
            "primary_confidence": thresholds.get("no_misconception_confidence", 0.80),
            "alternative": None, "alternative_confidence": None,
            "uncertainty": "low", "requires_review": False,
            "explanation": {"scores": scores, "supporting": [], "conflicting": []},
        }
    if pconf < 0.05:
        primary, pconf = NO_MISCONCEPTION, 0.2
    # Only a conflict inside this attempt's own evidence (for example two
    # diagnostic tests for one tag that disagree) makes the case uncertain.
    # A related success on an earlier attempt is history: it lowers the
    # misconception's score in `aggregate_scores`, and a failure after it is
    # a regression, not a reason to withhold the diagnosis.
    conflict = any(
        r.direction == "conflict" and r.weight and r.source_type in OBSERVED_SOURCE_VALUES
        for r in weighted
    )
    if pconf < review_conf or (alt and abs(pconf - (aconf or 0)) < margin) or conflict:
        uncertainty = "high"
        requires = True
        if pconf < review_conf:
            primary = UNCERTAIN
    elif pconf < 0.55:
        uncertainty = "medium"
        requires = False
    else:
        uncertainty = "low"
        requires = False
    if conflict_diag:
        uncertainty = "high"
        requires = True
    supporting = [r for r in weighted if r.direction == "support" and r.weight]
    conflicting = [r for r in weighted if r.direction == "conflict" and r.weight]
    return {
        "primary": primary, "primary_confidence": pconf,
        "alternative": alt if alt and ascore > 0.05 else None,
        "alternative_confidence": aconf,
        "uncertainty": uncertainty, "requires_review": requires,
        "explanation": {"scores": scores, "supporting": [r.__dict__ for r in supporting], "conflicting": [r.__dict__ for r in conflicting]},
    }
