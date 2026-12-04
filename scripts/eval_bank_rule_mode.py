"""Score the bank benchmark with the rule stages in a given mode (`xgb_classifier.RULE_MODES`).

    python scripts/eval_bank_rule_mode.py --rule-mode fallback --hold-out-styles

`scripts/eval_bank_benchmark.py score` decides each program with its own copy of the override
order (`rule_override`, then the classifier). This wrapper replaces only that decision with
`runtime_decision(..., rule_mode=...)`, the function the backend serves, fed the benchmark's own
probabilities; everything else (rows, hold-out-style refits, tables) is `eval_bank_benchmark.score`.
`--rule-mode override` reproduces `eval_bank_benchmark.py score` (checked 2026-12-04).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import eval_bank_benchmark as B  # noqa: E402
from eval_candidate_oof import PresetClassifier  # noqa: E402

from backend.app.diagnosis.xgb_classifier import RULE_MODES, runtime_decision  # noqa: E402


def system_for(rule_mode: str):
    """A drop-in for `eval_bank_benchmark._system` that decides through `runtime_decision`."""
    preset: dict[int, PresetClassifier] = {}

    def _system(model, probs, row) -> str | None:
        clf = preset.get(id(model))
        if clf is None:
            # `probs` are already temperature-scaled: temperature 1 passes them through unchanged.
            clf = preset[id(model)] = PresetClassifier(
                model, features=list(model.features), temperature=1.0, threshold=model.threshold,
                class_thresholds=dict(model.class_thresholds))
        clf.next_raw = probs
        pred = runtime_decision(clf, row["features"], row["record"], rule_mode=rule_mode)
        return None if pred.abstained else pred.top_label

    return _system


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--rule-mode", choices=RULE_MODES, required=True)
    ap.add_argument("--models-dir", type=Path, default=B.DS / "models")
    ap.add_argument("--hold-out-styles", action="store_true")
    ap.add_argument("--report", type=Path, default=None)
    ap.add_argument("--data-from", type=Path, default=None)
    a = ap.parse_args(argv)
    B._system = system_for(a.rule_mode)
    return B.score(a.models_dir, a.hold_out_styles, a.report, a.data_from)


if __name__ == "__main__":
    raise SystemExit(main())
