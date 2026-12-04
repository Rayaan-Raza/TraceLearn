"""`runtime_decision(rule_mode=...)`: rules override the classifier, or only back it up.

override (the served default): the first rule stage that fires replaces the classifier's answer.
fallback: the classifier's named answer stands; the rule stages run only when it abstains (below
its threshold or bars, or too many features missing) or says OTHER_ERROR.
"""
from __future__ import annotations

import numpy as np
import pytest

from backend.app.diagnosis.xgb_classifier import (
    DEFAULT_RULE_MODE,
    RULE_MODES,
    ModelClassifier,
    runtime_decision,
)

CLASSES = ["CPP_LOOP_BOUNDARY", "CPP_MISSING_BASE_CASE", "CPP_OFF_BY_ONE", "CPP_OTHER_ERROR", "CPP_WRONG_LOOP_DIR"]
FEATURES = ["f1", "f2", "f3", "f4"]
ALL = {"f1": 1.0, "f2": 0.0, "f3": 0.0, "f4": 0.0}
NAMES_OFF_BY_ONE = [0.02, 0.0, 0.9, 0.06, 0.02]
SAYS_OTHER = [0.02, 0.0, 0.08, 0.88, 0.02]
UNSURE = [0.25, 0.0, 0.4, 0.3, 0.05]          # top class below the 0.5 threshold: abstains

REPAIR = {"repair.loop_boundary_fix_all": 1.0}
CLASS_RULE = {"warnings.infinite_recursion": 1.0}
NARROW = {"cf_narrow": {"classes": {"CPP_OFF_BY_ONE": {"fix_all": 1, "ops": ["output_+1_added"]}}}}


def _clf(probs, bars=None):
    class Fixed(ModelClassifier):
        def _raw(self, matrix):
            return np.array([probs], dtype=float)

    return Fixed(variant="execution", booster=None, features=FEATURES, classes=CLASSES, temperature=1.0,
                 threshold=0.5, model_sha256="x", class_thresholds=bars)


def _decide(probs, extra=None, record=None, mode="fallback", features=None):
    feats = {**(ALL if features is None else features), **(extra or {})}
    p = runtime_decision(_clf(probs), feats, record, rule_mode=mode)
    return p.top_label, p.decision_source, p.abstained


def test_default_mode_is_override_and_modes_are_known():
    assert DEFAULT_RULE_MODE == "override" and set(RULE_MODES) == {"override", "fallback"}
    with pytest.raises(ValueError, match="rule_mode"):
        runtime_decision(_clf(NAMES_OFF_BY_ONE), ALL, rule_mode="rules_first")


@pytest.mark.parametrize("extra, record", [(REPAIR, None), (CLASS_RULE, None), ({}, NARROW),
                                           ({**REPAIR, **CLASS_RULE}, NARROW)])
def test_fallback_never_replaces_a_named_model_answer(extra, record):
    assert _decide(NAMES_OFF_BY_ONE, extra, record) == ("CPP_OFF_BY_ONE", "model", False)


def test_override_still_replaces_a_named_model_answer():
    assert _decide(NAMES_OFF_BY_ONE, REPAIR, mode="override") == ("CPP_LOOP_BOUNDARY", "repair", False)
    assert _decide(NAMES_OFF_BY_ONE, CLASS_RULE, mode="override") == ("CPP_MISSING_BASE_CASE", "class_rule", False)
    assert _decide(NAMES_OFF_BY_ONE, None, NARROW, mode="override")[:2] == ("CPP_OFF_BY_ONE", "narrow_repair")


def test_fallback_runs_the_rules_when_the_model_says_other_error():
    assert _decide(SAYS_OTHER, REPAIR) == ("CPP_LOOP_BOUNDARY", "repair", False)
    assert _decide(SAYS_OTHER, CLASS_RULE) == ("CPP_MISSING_BASE_CASE", "class_rule", False)
    assert _decide(SAYS_OTHER, None, NARROW) == ("CPP_OFF_BY_ONE", "narrow_repair", False)
    assert _decide(SAYS_OTHER) == ("CPP_OTHER_ERROR", "model", False)


def test_fallback_runs_the_rules_when_the_model_abstains():
    assert _decide(UNSURE) == ("CPP_OFF_BY_ONE", "model", True)
    assert _decide(UNSURE, REPAIR) == ("CPP_LOOP_BOUNDARY", "repair", False)


def test_fallback_keeps_the_stage_order():
    both = {**REPAIR, **CLASS_RULE}
    assert _decide(SAYS_OTHER, both, NARROW) == ("CPP_MISSING_BASE_CASE", "class_rule", False)
    assert _decide(SAYS_OTHER, REPAIR, NARROW) == ("CPP_LOOP_BOUNDARY", "repair", False)


def test_fallback_counts_too_many_missing_as_an_abstention():
    # 3 of 4 features missing: the classifier's confident answer is forced to abstain
    sparse = {"f1": 1.0}
    assert _decide(NAMES_OFF_BY_ONE, features=sparse) == ("CPP_OFF_BY_ONE", "model", True)
    assert _decide(NAMES_OFF_BY_ONE, REPAIR, features=sparse) == ("CPP_LOOP_BOUNDARY", "repair", False)
    # override gives the same answers here: the rule first, the missing-feature abstention after
    assert _decide(NAMES_OFF_BY_ONE, features=sparse, mode="override") == ("CPP_OFF_BY_ONE", "model", True)


def test_a_per_class_bar_decides_what_named_means():
    # OFF_BY_ONE at 0.4 is below the threshold but clears its own 0.3 bar: a named answer that stands
    pred = runtime_decision(_clf(UNSURE, bars={"CPP_OFF_BY_ONE": 0.3}), {**ALL, **REPAIR}, rule_mode="fallback")
    assert (pred.top_label, pred.decision_source, pred.abstained) == ("CPP_OFF_BY_ONE", "model", False)


def test_a_fallback_rule_decision_keeps_the_classifiers_own_answer():
    pred = runtime_decision(_clf(SAYS_OTHER), {**ALL, **REPAIR}, rule_mode="fallback")
    assert pred.decision_source == "repair" and pred.top_label == "CPP_LOOP_BOUNDARY"
    assert (pred.classifier_label, pred.classifier_abstained) == ("CPP_OTHER_ERROR", False)
    assert pred.top_k[0][0] == "CPP_OTHER_ERROR"


@pytest.mark.parametrize("mode", RULE_MODES)
def test_model_runner_passes_the_configured_mode(monkeypatch, mode):
    from backend.app.analysis import model_runner
    from backend.app.config import settings

    seen = {}

    def spy(clf, features, run_record=None, rule_mode="override"):
        seen["mode"] = rule_mode
        return "decision"

    monkeypatch.setattr(settings, "model_rule_mode", mode)
    monkeypatch.setattr(model_runner, "code_features", lambda *a, **k: {})
    monkeypatch.setattr(model_runner, "_classifier", lambda *a: object())
    monkeypatch.setattr(model_runner, "runtime_decision", spy)
    assert model_runner.predict_source("int main() {}") == "decision"
    assert seen["mode"] == mode
