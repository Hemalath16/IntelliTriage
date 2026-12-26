import unittest
from types import SimpleNamespace
from unittest.mock import patch

from services import sparse_symptom_prediction_service as service


class FakeVector:
    nnz = 1

    @property
    def indices(self):
        return []

    @property
    def data(self):
        return []

    def tocsr(self):
        return self


class FakeVectorizer:
    def __init__(self):
        self.documents = []

    def transform(self, documents):
        self.documents.extend(documents)
        return FakeVector()

    def get_feature_names_out(self):
        return []


class FakeModel:
    classes_ = ["Candidate A", "Candidate B"]
    coef_ = [[], []]

    def predict_proba(self, _vector):
        return [[0.7, 0.3]]


class TestSparseSymptomPredictionService(unittest.TestCase):
    def setUp(self):
        self.vectorizer = FakeVectorizer()
        self.artifact = {
            "model": FakeModel(),
            "vectorizer": self.vectorizer,
            "model_version": service.MODEL_VERSION,
            "feature_schema_version": service.FEATURE_SCHEMA_VERSION,
            "symptom_features": ["SkinRash", "ContinuousSneezing"],
            "class_labels": ["Candidate A", "Candidate B"],
            "research_only": True,
        }

    def test_supported_terms_allow_case_and_separator_normalization(self):
        with patch.object(service, "_load_artifact", return_value=self.artifact):
            prediction = service.predict_from_symptoms(
                "", ["skin rash", "CONTINUOUS_SNEEZING"]
            )

        self.assertEqual(
            prediction["recognized_symptoms"],
            ["skin rash", "continuous sneezing"],
        )
        self.assertEqual(
            self.vectorizer.documents,
            ["skin rash continuous sneezing"],
        )
        self.assertEqual(prediction["prediction_output"][0]["model_score"], 0.7)

    def test_comma_separated_record_matches_only_exact_supported_parts(self):
        artifact = {
            **self.artifact,
            "symptom_features": ["Cough", "Headache"],
        }
        with patch.object(service, "_load_artifact", return_value=artifact):
            prediction = service.predict_from_symptoms(
                "", ["Fever, Cough; Sore throat, Headache"]
            )

        self.assertEqual(prediction["recognized_symptoms"], ["cough", "headache"])
        self.assertEqual(prediction["unmapped_symptoms"], ["fever", "sore throat"])
        self.assertEqual(self.vectorizer.documents, ["cough headache"])

    def test_unsupported_term_is_not_inferred_as_a_supported_symptom(self):
        with patch.object(service, "_load_artifact", return_value=self.artifact):
            with self.assertRaisesRegex(ValueError, "No recorded symptom exactly matches"):
                service.predict_from_symptoms("", ["unrelated complaint"])

    def test_matching_chief_complaint_does_not_replace_missing_supported_symptoms(self):
        with patch.object(service, "_load_artifact", return_value=self.artifact):
            with self.assertRaisesRegex(ValueError, "No recorded symptom exactly matches"):
                service.predict_from_symptoms("SkinRash", ["unrelated complaint"])

    def test_supported_vocabulary_is_returned_from_active_model(self):
        with patch.object(service, "_load_artifact", return_value=self.artifact):
            self.assertEqual(
                service.get_supported_symptom_names(),
                ["ContinuousSneezing", "SkinRash"],
            )


if __name__ == "__main__":
    unittest.main()
