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

    async def list_tree(
        self, repo: str, path: str, ref: str, *, max_entries: int = 500
    ) -> list[str]:
        """Recursively list file paths under `path`, relative to `path`.

        Only descends into directories within `path` (scoped to the playbook
        folder); returns file paths only (dirs/symlinks/submodules skipped).
        """
        results: list[str] = []

        async def _walk(current: str, prefix: str) -> None:
            data = await self._get(repo, current, ref)
            if not isinstance(data, list):
                raise ValueError(f"{current} is not a directory")
            for entry in sorted(data, key=lambda e: e["name"]):
                if len(results) >= max_entries:
                    return
                name = entry["name"]
                etype = entry.get("type")
                if etype == "dir":
                    await _walk(f"{current}/{name}", f"{prefix}{name}/")
                elif etype == "file":
                    results.append(f"{prefix}{name}")

        await _walk(path, "")
        return results
