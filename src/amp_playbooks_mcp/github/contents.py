from __future__ import annotations

import base64
import time
from typing import Any, Callable

import httpx


class GitHubContents:
    def __init__(
        self,
        auth: Any,
        http: httpx.AsyncClient,
        cache_ttl_seconds: int = 60,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self._auth = auth
        self._http = http
        self._ttl = cache_ttl_seconds
        self._now = now
        self._cache: dict[tuple[str, str, str], tuple[float, Any]] = {}

    async def _get(self, repo: str, path: str, ref: str) -> Any:
        key = (repo, path, ref)
        cached = self._cache.get(key)
        if cached and self._now() < cached[0]:
            return cached[1]

        token = await self._auth.get_installation_token()
        resp = await self._http.get(
            f"/repos/{repo}/contents/{path}",
            params={"ref": ref},
            headers={"Authorization": f"Bearer {token}",
                     "Accept": "application/vnd.github+json"},
        )
        resp.raise_for_status()
        data = resp.json()
        self._cache[key] = (self._now() + self._ttl, data)
        return data

    async def get_file(self, repo: str, path: str, ref: str) -> str:
        data = await self._get(repo, path, ref)
        if isinstance(data, list) or data.get("type") != "file":
            raise ValueError(f"{path} is not a file")
        return base64.b64decode(data["content"]).decode("utf-8")

    async def list_dir(self, repo: str, path: str, ref: str) -> list[str]:
        data = await self._get(repo, path, ref)
        if not isinstance(data, list):
            raise ValueError(f"{path} is not a directory")
        return [entry["name"] for entry in data]
