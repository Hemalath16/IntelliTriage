from types import SimpleNamespace

from routes import triage

P = "11111111-1111-4111-8111-111111111111"
V = "22222222-2222-4222-8222-222222222222"
A1 = "33333333-3333-4333-8333-333333333333"
A2 = "44444444-4444-4444-8444-444444444444"


class Query:
    def __init__(self, rows):
        self.rows = list(rows)
        self.filters = []
        self.max_rows = None
        self.single_row = False

    def select(self, *_): return self
    def eq(self, key, value): self.filters.append((key, value)); return self
    def order(self, *_args, **_kwargs): return self
    def limit(self, count): self.max_rows = count; return self
    def single(self): self.single_row = True; return self

    def execute(self):
        rows = self.rows
        for key, value in self.filters:
            rows = [row for row in rows if str(row.get(key)) == str(value)]
        if self.max_rows is not None:
            rows = rows[:self.max_rows]
        return SimpleNamespace(data=rows[0] if self.single_row and rows else (None if self.single_row else rows))


class SessionDB:
    def __init__(self):
        self.rows = {
            "patients": [{"id": P, "date_of_birth": "1990-01-01", "gender": "Other"}],
            "visits": [{"id": V, "patient_id": P}],
            "assessment_sessions": [
                {"id": A1, "patient_id": P, "visit_id": V},
                {"id": A2, "patient_id": P, "visit_id": V},
            ],
            "patient_symptoms": [
                {"visit_id": V, "assessment_session_id": A1, "symptom_name": "headache"},
                {"visit_id": V, "assessment_session_id": A2, "symptom_name": "cough"},
                {"visit_id": V, "assessment_session_id": None, "symptom_name": "legacy"},
            ],
            "vital_signs": [
                {"visit_id": V, "assessment_session_id": A1, "heart_rate": 90},
                {"visit_id": V, "assessment_session_id": A2, "heart_rate": 140},
                {"visit_id": V, "assessment_session_id": None, "heart_rate": 70},
            ],
            "clinical_observations": [],
        }

    def table(self, name): return Query(self.rows.get(name, []))


def test_saved_triage_records_are_strictly_assessment_session_scoped():
    db = SessionDB()
    _, symptoms_a, vitals_a, *_ = triage.load_visit_assessment_records(db, P, V, A1)
    _, symptoms_b, vitals_b, *_ = triage.load_visit_assessment_records(db, P, V, A2)

    assert [item["symptom_name"] for item in symptoms_a] == ["headache"]
    assert vitals_a["heart_rate"] == 90
    assert [item["symptom_name"] for item in symptoms_b] == ["cough"]
    assert vitals_b["heart_rate"] == 140


def test_saved_triage_rejects_session_from_another_patient_or_visit():
    db = SessionDB()
    try:
        triage.load_visit_assessment_records(db, P, V, "55555555-5555-4555-8555-555555555555")
    except ValueError as error:
        assert "Assessment session does not belong" in str(error)
    else:
        raise AssertionError("unowned session must be rejected")
