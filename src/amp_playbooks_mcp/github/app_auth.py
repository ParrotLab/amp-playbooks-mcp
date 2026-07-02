from __future__ import annotations

import base64
import time
from datetime import datetime, timezone
from typing import Callable

import httpx
import jwt


def decode_private_key(private_key_b64: str) -> str:
    return base64.b64decode(private_key_b64).decode("utf-8")


class GitHubAppAuth:
    def __init__(
        self,
        app_id: str,
        installation_id: str,
        private_key_b64: str,
        http: httpx.AsyncClient,
        now: Callable[[], float] = time.time,
    ) -> None:
        self._app_id = app_id
        self._installation_id = installation_id
        self._pem = decode_private_key(private_key_b64)
        self._http = http
        self._now = now
        self._token: str | None = None
        self._expires_at: float = 0.0

    def _make_app_jwt(self) -> str:
        issued = int(self._now())
        payload = {"iat": issued - 60, "exp": issued + 540, "iss": self._app_id}
        return jwt.encode(payload, self._pem, algorithm="RS256")

    async def get_installation_token(self) -> str:
        # refresh if missing or within 60s of expiry
        if self._token and self._now() < self._expires_at - 60:
            return self._token

        app_jwt = self._make_app_jwt()
        resp = await self._http.post(
            f"/app/installations/{self._installation_id}/access_tokens",
            headers={"Authorization": f"Bearer {app_jwt}",
                     "Accept": "application/vnd.github+json"},
        )
        resp.raise_for_status()
        data = resp.json()
        self._token = data["token"]
        expires = datetime.fromisoformat(data["expires_at"].replace("Z", "+00:00"))
        self._expires_at = expires.replace(tzinfo=timezone.utc).timestamp()
        return self._token
