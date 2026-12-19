import unittest

import httpx
from supabase import create_client

from services.supabase_api_key import client_options_for_api_key


class TestSupabaseApiKeyHeaders(unittest.TestCase):
    def test_new_secret_key_is_sent_as_apikey_without_bearer(self):
        secret_key = "sb_secret_test_key"
        captured = []

        def handle_request(request):
            captured.append(request)
            return httpx.Response(200, json=[{"id": "ok"}], request=request)

        http_client = httpx.Client(transport=httpx.MockTransport(handle_request))
        options = client_options_for_api_key(secret_key, http_client)
        client = create_client(
            "https://example.supabase.co",
            secret_key,
            options=options,
        )

        try:
            result = client.table("header_probe").select("id").execute()
        finally:
            http_client.close()

        self.assertEqual(result.data, [{"id": "ok"}])
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0].headers.get("apikey"), secret_key)
        self.assertIsNone(captured[0].headers.get("Authorization"))

    def test_user_jwt_remains_authorization_header_with_new_publishable_key(self):
        publishable_key = "sb_publishable_test_key"
        user_token = "user-session-jwt"
        captured = []

        def handle_request(request):
            captured.append(request)
            return httpx.Response(200, json=[{"id": "ok"}], request=request)

        http_client = httpx.Client(transport=httpx.MockTransport(handle_request))
        options = client_options_for_api_key(publishable_key, http_client)
        client = create_client(
            "https://example.supabase.co",
            publishable_key,
            options=options,
        )
        client.postgrest.auth(user_token)

        try:
            client.table("header_probe").select("id").execute()
        finally:
            http_client.close()

        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0].headers.get("apikey"), publishable_key)
        self.assertEqual(
            captured[0].headers.get("Authorization"), f"Bearer {user_token}"
        )

    def test_legacy_jwt_key_keeps_existing_client_defaults(self):
        legacy_service_role_key = "eyJlegacy-test-key"
        self.assertIsNone(client_options_for_api_key(legacy_service_role_key))


if __name__ == "__main__":
    unittest.main()
