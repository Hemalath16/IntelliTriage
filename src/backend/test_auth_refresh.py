import unittest
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask

from routes import auth as auth_routes


class FakeProfileQuery:
    def __init__(self, profile):
        self.profile = profile

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, *_args, **_kwargs):
        return self

    def maybe_single(self):
        return self

    def execute(self):
        return SimpleNamespace(data=self.profile)


class FakeAdminClient:
    def __init__(self, profile):
        self.profile = profile

    def table(self, _table_name):
        return FakeProfileQuery(self.profile)


class FakeAuthClient:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.auth = self

    def refresh_session(self, _refresh_token):
        if self.error:
            raise self.error
        return self.response


class TestStaffSessionRefresh(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(auth_routes.auth_bp)
        self.client = app.test_client()

    @patch.object(auth_routes, "get_admin_client")
    @patch.object(auth_routes, "create_client")
    def test_refresh_rotates_tokens_for_approved_staff(self, create_client, get_admin_client):
        profile = {
            "user_id": "doctor-user-1",
            "staff_code": "DOC-1",
            "full_name": "Test Doctor",
            "email": "doctor@example.test",
            "role": "doctor",
            "approval_status": "approved",
            "specialization": "Cardiology",
        }
        session = SimpleNamespace(access_token="new-access", refresh_token="new-refresh")
        user = SimpleNamespace(id="doctor-user-1")
        create_client.return_value = FakeAuthClient(
            response=SimpleNamespace(session=session, user=user)
        )
        get_admin_client.return_value = FakeAdminClient(profile)

        response = self.client.post(
            "/api/auth/refresh",
            json={"refresh_token": "old-refresh"},
        )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["access_token"], "new-access")
        self.assertEqual(body["refresh_token"], "new-refresh")
        self.assertEqual(body["staff"]["role"], "doctor")

    @patch.object(auth_routes, "create_client")
    def test_refresh_requires_refresh_token(self, create_client):
        response = self.client.post("/api/auth/refresh", json={})

        self.assertEqual(response.status_code, 400)
        create_client.assert_not_called()

    @patch.object(auth_routes, "get_admin_client")
    @patch.object(auth_routes, "create_client")
    def test_unapproved_profile_cannot_refresh(self, create_client, get_admin_client):
        session = SimpleNamespace(access_token="new-access", refresh_token="new-refresh")
        user = SimpleNamespace(id="pending-user")
        create_client.return_value = FakeAuthClient(
            response=SimpleNamespace(session=session, user=user)
        )
        get_admin_client.return_value = FakeAdminClient({
            "user_id": "pending-user",
            "approval_status": "pending",
        })

        response = self.client.post(
            "/api/auth/refresh",
            json={"refresh_token": "old-refresh"},
        )

        self.assertEqual(response.status_code, 403)

    @patch.object(auth_routes, "create_client")
    def test_refresh_failure_does_not_return_provider_exception(self, create_client):
        create_client.return_value = FakeAuthClient(
            error=RuntimeError("private refresh token details")
        )

        response = self.client.post(
            "/api/auth/refresh",
            json={"refresh_token": "old-refresh"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertNotIn("private refresh token details", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
