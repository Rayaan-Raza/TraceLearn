"""What each rule stage's confidence rests on: real, execution-verified or synthetic rows
(docs/PARALLEL_WORK_PLAN.md, F6)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from backend.app.diagnosis.xgb_classifier import (
    RULE_STAGE_EVIDENCE,
    RULE_STAGE_PRECISION,
    ModelPrediction,
    decided_by_rule,
    evidence_basis,
)

ROOT = Path(__file__).resolve().parents[2]


def _counter():
    spec = importlib.util.spec_from_file_location("count_rule_stage_precision",
                                                  ROOT / "scripts" / "count_rule_stage_precision.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _pred() -> ModelPrediction:
    return ModelPrediction(variant="execution", model_sha256="x", top_label="CPP_OTHER_ERROR", top_probability=0.7,
                           abstained=False, threshold=0.63, temperature=1.0, probabilities={}, top_k=(),
                           n_features=10, n_missing=0)


def test_every_rule_stage_has_a_provenance_breakdown():
    assert set(RULE_STAGE_EVIDENCE) == set(RULE_STAGE_PRECISION)
    for stage, groups in RULE_STAGE_EVIDENCE.items():
        assert set(groups) == {"real", "verified", "synthetic"}, stage
        assert all(0 <= k <= n for k, n in groups.values()), stage


def test_the_class_rule_rests_on_synthetic_evidence_and_the_repairs_on_real():
    assert evidence_basis("class_rule") == "synthetic"
    assert evidence_basis("repair") == "real" and evidence_basis("narrow_repair") == "real"


def test_a_rule_decision_stores_its_evidence_basis_and_a_classifier_decision_does_not():
    ruled = decided_by_rule(_pred(), "CPP_WRONG_LOOP_DIR", "class_rule")
    assert ruled.evidence_basis == "synthetic"
    assert ruled.as_dict()["evidence_basis"] == "synthetic"
    assert ModelPrediction.from_dict(ruled.as_dict()).evidence_basis == "synthetic"
    assert _pred().evidence_basis is None and _pred().as_dict()["evidence_basis"] is None


def test_recount_matches_the_table_for_the_stages_the_committed_data_can_check():
    counts = _counter().count({})          # no narrow-repair records: class_rule and repair only
    for stage in ("class_rule", "repair"):
        assert {g: tuple(v) for g, v in counts[stage].items()} == RULE_STAGE_EVIDENCE[stage], stage


def test_recount_matches_the_table_for_narrow_repairs_when_the_cache_is_present():
    counter = _counter()
    path = counter.DS / "cache" / "counterfactual" / "evidence_extra.jsonl"
    if not path.exists():
        pytest.skip("narrow-repair cache is untracked and not present")
    counts = counter.count(counter.load_run_records(path))
    assert {g: tuple(v) for g, v in counts["narrow_repair"].items()} == RULE_STAGE_EVIDENCE["narrow_repair"]
