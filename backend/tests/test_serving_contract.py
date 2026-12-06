"""The served model must speak the backend's taxonomy, and a model failure must not change the
diagnosis the rules make (docs/PARALLEL_WORK_PLAN.md, F5)."""
from __future__ import annotations

import json
import shutil

import pytest

from backend.app.analysis.evidence_models import EvidenceRecord
from backend.app.analysis.model_runner import model_error_record
from backend.app.diagnosis.confidence import fuse_diagnosis
from backend.app.diagnosis.xgb_classifier import DEFAULT_MODELS_DIR, ModelClassifier, ModelContractError

FILES = ("label_encoder.json", "calibrator.json", "metrics_v1.json", "xgb_execution_v1.json")


def _models_copy(tmp_path, extra_class: str | None = None):
    for name in FILES:
        shutil.copyfile(DEFAULT_MODELS_DIR / name, tmp_path / name)
    if extra_class:
        enc = json.loads((tmp_path / "label_encoder.json").read_text(encoding="utf-8"))
        enc["idx_to_class"].append(extra_class)
        enc["class_to_idx"][extra_class] = len(enc["idx_to_class"]) - 1
        (tmp_path / "label_encoder.json").write_text(json.dumps(enc), encoding="utf-8")
    return tmp_path


def test_the_served_model_loads_under_the_backend_taxonomy_check(tmp_path):
    clf = ModelClassifier.load("execution", _models_copy(tmp_path), require_backend_labels=True)
    assert "CPP_OTHER_ERROR" in clf.classes


def test_a_model_with_a_class_the_backend_cannot_name_is_refused_at_load(tmp_path):
    with pytest.raises(ModelContractError, match="CPP_OUTPUT_FORMAT.*cannot be served"):
        ModelClassifier.load("execution", _models_copy(tmp_path, "CPP_OUTPUT_FORMAT"), require_backend_labels=True)


def test_a_model_error_record_does_not_change_the_rules_diagnosis():
    rules = [EvidenceRecord(source_type="test", evidence_code="DIAGNOSTIC_TEST_FAILED", direction="support",
                            weight=0.4, description="t", misconception_id="CPP_RANGE_CHECK"),
             EvidenceRecord(source_type="static", evidence_code="PATTERN", direction="support",
                            weight=0.2, description="s", misconception_id="CPP_RANGE_CHECK")]
    error = model_error_record(RuntimeError("boom"), "on")
    assert fuse_diagnosis(rules + [error]) == fuse_diagnosis(rules)
