#!/usr/bin/env python3
"""Technical smoke test for the existing symptom-only ML prediction service.

Can be run either as:
  python ml/test_sparse_symptom_model_smoke.py
or:
  python -m ml.test_sparse_symptom_model_smoke
from the src/backend directory.

This checks that the current artifact loads and returns three ranked candidates.
It is not a clinical accuracy test and does not need doctor feedback.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# When invoked by file path, Python sets sys.path[0] to src/backend/ml,
# not src/backend. Add the backend root so `import services...` works.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import joblib

from services.sparse_symptom_prediction_service import (
    get_sparse_model_metadata,
    predict_from_symptoms,
)


def main() -> int:
    model_path = BACKEND_ROOT / "ml" / "models" / "intellitriage_sparse_symptom_model.joblib"
    if not model_path.is_file():
        raise FileNotFoundError(f"Trained sparse symptom model not found: {model_path}")

    artifact = joblib.load(model_path)
    feature_names = artifact.get("symptom_features") or []
    if not feature_names:
        raise RuntimeError("The trained sparse model has no symptom feature vocabulary.")

    sample_features = [str(value) for value in feature_names[:3] if str(value).strip()]
    if not sample_features:
        raise RuntimeError("No valid symptom feature names were found in the trained artifact.")

    metadata = get_sparse_model_metadata()
    result = predict_from_symptoms(None, sample_features)
    candidates = result.get("prediction_output") or []
    if len(candidates) != 3:
        raise RuntimeError(
            f"Expected exactly three ranked candidates, received {len(candidates)}."
        )

    print(json.dumps({
        "test": "TECHNICAL_SMOKE_TEST_ONLY_NOT_CLINICAL_VALIDATION",
        "model_metadata": metadata,
        "smoke_test_input_feature_names": sample_features,
        "top_three_ranked_candidates": [
            {
                "condition": item.get("condition"),
                "model_score": item.get("model_score"),
            }
            for item in candidates
        ],
        "feedback_required_for_prediction": False,
        "live_model_modified": False,
        "result": "PASS",
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
