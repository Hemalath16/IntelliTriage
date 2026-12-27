import unittest
from pathlib import Path


MIGRATION = (
    Path(__file__).parent
    / "migrations"
    / "20261225_grant_patient_clinical_information_update.sql"
)


class PatientClinicalInformationPermissionMigrationTests(unittest.TestCase):
    def test_migration_grants_only_required_columns_and_keeps_rls_enabled(self):
        sql = MIGRATION.read_text(encoding="utf-8").lower()

        self.assertIn("relrowsecurity", sql)
        self.assertIn("refusing to grant", sql)
        self.assertIn(
            "grant update (blood_group, height_cm, weight_kg)",
            " ".join(sql.split()),
        )
        self.assertIn("to authenticated", sql)
        self.assertNotIn("grant update on table public.patients", sql)
        self.assertNotIn("disable row level security", sql)
        self.assertNotIn("to anon", sql)
        self.assertNotIn("to public", sql)


if __name__ == "__main__":
    unittest.main()
