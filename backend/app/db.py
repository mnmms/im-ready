import os
from functools import lru_cache

import httpx
from supabase import Client, ClientOptions, create_client


@lru_cache
def get_db() -> Client:
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in .env")
    # Same as supabase's default client (http2, 120s) but fails fast on connect.
    # retries=1 only repeats TCP/TLS setup, before the request is sent, so writes cannot be duplicated.
    http = httpx.Client(
        transport=httpx.HTTPTransport(http2=True, retries=1),
        timeout=httpx.Timeout(120, connect=10),
        follow_redirects=True,
    )
    return create_client(url, key, ClientOptions(httpx_client=http))
