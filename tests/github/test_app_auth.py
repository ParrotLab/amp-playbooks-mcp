import base64
import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from amp_playbooks_mcp.github.app_auth import GitHubAppAuth, decode_private_key


def _make_pem_b64() -> str:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    return base64.b64encode(pem.encode()).decode()


def test_decode_private_key_roundtrip():
    b64 = _make_pem_b64()
    pem = decode_private_key(b64)
    assert pem.startswith("-----BEGIN PRIVATE KEY-----")


@pytest.mark.asyncio
async def test_get_installation_token_fetches_and_caches():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"].startswith("Bearer ")
        assert request.url.path == "/app/installations/222/access_tokens"
        calls["n"] += 1
        return httpx.Response(201, json={"token": "ghs_abc",
                                         "expires_at": "2999-01-01T00:00:00Z"})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport,
                                 base_url="https://api.github.com") as client:
        auth = GitHubAppAuth("111", "222", _make_pem_b64(), client, now=lambda: 1000.0)
        token = await auth.get_installation_token()
        assert token == "ghs_abc"
        # second call is cached — no new HTTP request
        token2 = await auth.get_installation_token()
        assert token2 == "ghs_abc"
        assert calls["n"] == 1
