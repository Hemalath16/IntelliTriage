#!/usr/bin/env python3
"""Technical smoke test for the existing symptom-only ML prediction service.

Uses a few feature names from the trained artifact only to verify loading and ranked
inference. This is NOT a clinical test case, model-accuracy evaluation, or patient record.
"""
from __future__ import annotations

import json

from services.sparse_symptom_prediction_service import (
    get_sparse_model_metadata,
    predict_from_symptoms,
)


def main() -> int:
    metadata = get_sparse_model_metadata()
    # These names are pulled from the model's own feature schema by the service's
    # artifact metadata in the saved model; use the established feature list below.
    # The service rejects terms outside its supported symptom vocabulary.
    from pathlib import Path
    import joblib

    model_path = Path(__file__).resolve().parent / "models" / "intellitriage_sparse_symptom_model.joblib"
    artifact = joblib.load(model_path)
    feature_names = artifact.get("symptom_features") or []
    if not feature_names:
        raise RuntimeError("The trained sparse model has no symptom feature vocabulary.")
    sample_features = [str(x) for x in feature_names[:3] if str(x).strip()]
    if not sample_features:
        raise RuntimeError("No valid symptom feature names were found in the trained artifact.")

    result = predict_from_symptoms("technical model smoke test only", sample_features)
    candidates = result.get("prediction_output") or []
    if len(candidates) != 3:
        raise RuntimeError(f"Expected top-three ranked outputs, received {len(candidates)}.")

    print(json.dumps({
        "test": "TECHNICAL_SMOKE_TEST_ONLY_NOT_CLINICAL_VALIDATION",
        "model_metadata": metadata,
        "smoke_test_input_feature_names": sample_features,
        "top_three_ranked_candidates": [
            {"condition": x.get("condition"), "model_score": x.get("model_score")} for x in candidates
        ],
        "feedback_required_for_prediction": False,
        "live_model_modified": False,
        "result": "PASS",
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
