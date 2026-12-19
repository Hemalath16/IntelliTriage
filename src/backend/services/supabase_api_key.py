"""Compatibility helpers for Supabase's non-JWT API key format."""
from __future__ import annotations

import httpx
from supabase import ClientOptions


_NON_JWT_API_KEY_PREFIXES = ("sb_publishable_", "sb_secret_")


def client_options_for_api_key(
    api_key: str,
    http_client: httpx.Client | None = None,
) -> ClientOptions | None:
    """Configure supabase-py to send new API keys only in the ``apikey`` header.

    supabase-py currently also puts its key in ``Authorization: Bearer`` by
    default. New publishable/secret keys are not JWTs, so that header must be
    omitted. Any real user access token set later remains untouched.

    ``http_client`` is injectable so the behavior can be tested with an
    in-memory HTTP transport.
    """
    if not api_key.startswith(_NON_JWT_API_KEY_PREFIXES):
        return None

    if http_client is None:
        http_client = httpx.Client()

    def remove_api_key_bearer(request: httpx.Request) -> None:
        if request.headers.get("Authorization") == f"Bearer {api_key}":
            del request.headers["Authorization"]

    http_client.event_hooks["request"].append(remove_api_key_bearer)
    options = ClientOptions(httpx_client=http_client)
    # Supplying Authorization here prevents supabase-py from making a
    # startup session lookup. The request hook removes this non-JWT value
    # immediately before any HTTP request is sent.
    options.headers["Authorization"] = f"Bearer {api_key}"
    return options
