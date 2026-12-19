import unittest

from services.database_error_service import describe_database_error


class DatabaseError:
    def __init__(self, message="", code=""):
        self.message = message
        self.code = code

    def __str__(self):
        return self.message


class TestDatabaseErrorService(unittest.TestCase):
    def test_permission_errors_point_to_grants_and_rls_without_sql_details(self):
        error = DatabaseError("permission denied for table clinical_observations", "42501")

        message, status, code = describe_database_error(
            error,
            resource="clinical observations",
            migration="20261209_add_assessment_scoped_observations.sql",
        )

        self.assertEqual(status, 403)
        self.assertEqual(code, "DATABASE_PERMISSION_DENIED")
        self.assertIn("table grant", message)
        self.assertNotIn("permission denied", message)

    def test_missing_schema_includes_the_applicable_migration(self):
        error = DatabaseError("Could not find the table in the schema cache", "PGRST205")

        message, status, code = describe_database_error(
            error,
            resource="medical history",
            migration="20261212_create_medical_history.sql",
        )

        self.assertEqual(status, 503)
        self.assertEqual(code, "DATABASE_SCHEMA_MISSING")
        self.assertIn("20261212_create_medical_history.sql", message)

    def test_unknown_errors_do_not_return_raw_database_text(self):
        error = DatabaseError("sensitive row detail", "XX000")

        message, status, code = describe_database_error(
            error,
            resource="medical history",
        )

        self.assertEqual(status, 500)
        self.assertEqual(code, "DATABASE_ERROR")
        self.assertNotIn("sensitive row detail", message)


if __name__ == "__main__":
    unittest.main()
