# AMP Playbooks MCP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a FastMCP (Python) server that exposes AMP's private GitHub-versioned "playbooks" (Claude Skills) as authenticated MCP tools, capturing each learner's identity and usage in Supabase, without ever handing over the source files.

**Architecture:** A single FastMCP app deployed as an always-on Railway container. WorkOS AuthKit handles OAuth identity (name+email) via FastMCP's `RemoteAuthProvider`. A config file (`playbooks.json`) drives dynamic generation of one MCP tool per playbook; tool calls fetch `SKILL.md` + a directory listing from GitHub (via a GitHub App), and a generic `get_playbook_file` tool drills into files strictly confined to each playbook's folder. Every call upserts the user and logs a usage event to Supabase behind a pluggable `StorageBackend` interface. All AMP-specific values live in config + env vars so the code is open-sourceable.

**Tech Stack:** Python 3.11+ (dev/prod on 3.13), FastMCP 2.x, PyJWT + cryptography (GitHub App JWT), httpx (GitHub Contents API), supabase-py (Postgres), WorkOS AuthKit, pytest + pytest-asyncio, Railway (deploy). Dependencies via `requirements.txt` / `requirements-dev.txt`; no packaging/build step — the app runs directly as `python -m amp_playbooks_mcp.server` with `PYTHONPATH=src`.

## Global Constraints

- **Python 3.11+** — version floor for all code and the Docker image.
- **Transport:** FastMCP over **Streamable HTTP** (never legacy SSE).
- **No gating in v1:** a valid WorkOS login is never rejected; auth is for *identification only*. Leave an explicit gating seam in the user-upsert path.
- **IP protection is a hard requirement:** `get_playbook_file` must never read outside a playbook's own root folder (no `../`, no absolute paths, no sibling folders, no other repos). This is a tested security invariant.
- **Usage logging is best-effort and non-blocking:** a storage failure must NOT deny playbook content; log the failure to stderr and continue.
- **All AMP-specific values in config/env only** — no hardcoded repos, tokens, or table names in code.
- **Storage is accessed only through the `StorageBackend` interface** — v1 ships `SupabaseBackend`; Airtable is a future drop-in.
- **Every DB table has `created_at` (insert) and `updated_at` (every write).**
- **Secrets are env vars** (documented in `.env.example`): `WORKOS_*`, `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, `GITHUB_APP_PRIVATE_KEY` (base64/PEM), `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, optional `STORAGE_BACKEND`, `CACHE_TTL_SECONDS`.

---

## File Structure

```
amp-playbooks-mcp/
├── src/amp_playbooks_mcp/
│   ├── __init__.py
│   ├── config.py          # env + playbooks.json loading/validation; Playbook + Settings models
│   ├── github/
│   │   ├── __init__.py
│   │   ├── app_auth.py     # base64 PEM → App JWT → cached installation token
│   │   ├── paths.py        # resolve_playbook_path() — the security invariant
│   │   └── contents.py     # Contents-API client + short-TTL cache (get_file, list_dir)
│   ├── storage/
│   │   ├── __init__.py
│   │   ├── base.py         # StorageBackend interface + User/UsageEvent dataclasses
│   │   └── supabase.py     # SupabaseBackend
│   ├── auth.py             # WorkOS RemoteAuthProvider + current-principal extraction
│   ├── catalog.py          # playbooks.json → dynamically registered MCP tools
│   └── server.py           # FastMCP app wiring + get_playbook_file + logging
├── tests/
│   ├── test_config.py
│   ├── github/test_app_auth.py
│   ├── github/test_paths.py
│   ├── github/test_contents.py
│   ├── storage/test_supabase.py
│   ├── test_auth.py
│   ├── test_catalog.py
│   └── test_server.py
├── supabase/schema.sql
├── playbooks.json
├── .env.example
├── Dockerfile
├── railway.toml
├── pyproject.toml
└── docs/skills-as-an-mcp-product.md
```

Task order follows the dependency graph: config → github (auth → paths → contents) → storage → auth → catalog → server → deploy artifacts → docs.

> **FastMCP API note for the implementer:** FastMCP 2.x moves fast. The plan uses these APIs — verify exact import paths against the installed version (`pip show fastmcp`) and adjust if they differ, keeping behavior identical:
> - `from fastmcp import FastMCP`
> - `from fastmcp.tools import Tool` and `Tool.from_function(fn, name=..., description=...)` + `mcp.add_tool(tool)`
> - `from fastmcp.server.auth.providers.workos import AuthKitProvider`
> - `from fastmcp.server.dependencies import get_access_token` (returns the validated token with `.claims`)

---

### Task 1: Project scaffolding + config loading

**Files:**
- Create: `requirements.txt`, `requirements-dev.txt`, `pytest.ini`
- Create: `src/amp_playbooks_mcp/__init__.py` (empty)
- Create: `src/amp_playbooks_mcp/config.py`
- Create: `playbooks.json` (example with one entry)
- Test: `tests/test_config.py`

**Interfaces:**
- Consumes: nothing (first task).
- Produces:
  - `Playbook` dataclass: `name: str`, `description: str`, `repo: str`, `path: str`, `ref: str = "main"`.
  - `Settings` dataclass with env fields: `workos_authkit_domain: str`, `workos_client_id: str`, `github_app_id: str`, `github_app_installation_id: str`, `github_app_private_key_b64: str`, `supabase_url: str`, `supabase_service_key: str`, `storage_backend: str = "supabase"`, `cache_ttl_seconds: int = 60`.
  - `load_playbooks(path: str) -> list[Playbook]` — parses/validates `playbooks.json`, raises `ConfigError` on malformed input.
  - `load_settings(env: Mapping[str, str]) -> Settings` — reads env, raises `ConfigError` on missing required vars.
  - `class ConfigError(Exception)`.

- [ ] **Step 1: Write `requirements.txt`, `requirements-dev.txt`, `pytest.ini`**

`requirements.txt`:
```
fastmcp>=2.10.2
httpx>=0.27
pyjwt>=2.9
cryptography>=43.0
supabase>=2.7
```

`requirements-dev.txt`:
```
-r requirements.txt
pytest>=8.0
pytest-asyncio>=0.23
respx>=0.21
```

`pytest.ini`:
```ini
[pytest]
asyncio_mode = auto
pythonpath = src
```

- [ ] **Step 2: Write the failing test**

```python
# tests/test_config.py
import json
import pytest
from amp_playbooks_mcp.config import (
    Playbook, load_playbooks, load_settings, ConfigError,
)


def test_load_playbooks_parses_entries(tmp_path):
    p = tmp_path / "playbooks.json"
    p.write_text(json.dumps({"playbooks": [
        {"name": "sales", "description": "Use for sales.",
         "repo": "amp-org/playbooks", "path": "sales"}
    ]}))
    result = load_playbooks(str(p))
    assert result == [Playbook(name="sales", description="Use for sales.",
                               repo="amp-org/playbooks", path="sales", ref="main")]


def test_load_playbooks_rejects_missing_field(tmp_path):
    p = tmp_path / "playbooks.json"
    p.write_text(json.dumps({"playbooks": [{"name": "sales"}]}))
    with pytest.raises(ConfigError):
        load_playbooks(str(p))


def test_load_settings_reads_env():
    env = {
        "WORKOS_AUTHKIT_DOMAIN": "https://x.authkit.app",
        "WORKOS_CLIENT_ID": "client_123",
        "GITHUB_APP_ID": "111",
        "GITHUB_APP_INSTALLATION_ID": "222",
        "GITHUB_APP_PRIVATE_KEY": "YmFzZTY0",
        "SUPABASE_URL": "https://x.supabase.co",
        "SUPABASE_SERVICE_KEY": "svc",
    }
    s = load_settings(env)
    assert s.github_app_id == "111"
    assert s.storage_backend == "supabase"
    assert s.cache_ttl_seconds == 60


def test_load_settings_missing_required_raises():
    with pytest.raises(ConfigError):
        load_settings({})
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `.venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError` / `ImportError` for `amp_playbooks_mcp.config`.

- [ ] **Step 4: Write `src/amp_playbooks_mcp/config.py`**

```python
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Mapping


class ConfigError(Exception):
    """Raised when configuration or env is missing/malformed."""


@dataclass(frozen=True)
class Playbook:
    name: str
    description: str
    repo: str
    path: str
    ref: str = "main"


@dataclass(frozen=True)
class Settings:
    workos_authkit_domain: str
    workos_client_id: str
    github_app_id: str
    github_app_installation_id: str
    github_app_private_key_b64: str
    supabase_url: str
    supabase_service_key: str
    storage_backend: str = "supabase"
    cache_ttl_seconds: int = 60


_REQUIRED_PLAYBOOK_FIELDS = ("name", "description", "repo", "path")


def load_playbooks(path: str) -> list[Playbook]:
    with open(path, "r", encoding="utf-8") as fh:
        try:
            data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise ConfigError(f"playbooks.json is not valid JSON: {exc}") from exc

    entries = data.get("playbooks")
    if not isinstance(entries, list):
        raise ConfigError("playbooks.json must contain a 'playbooks' array")

    playbooks: list[Playbook] = []
    seen: set[str] = set()
    for i, entry in enumerate(entries):
        for field in _REQUIRED_PLAYBOOK_FIELDS:
            if not entry.get(field):
                raise ConfigError(f"playbook[{i}] missing required field '{field}'")
        name = entry["name"]
        if name in seen:
            raise ConfigError(f"duplicate playbook name '{name}'")
        seen.add(name)
        playbooks.append(Playbook(
            name=name,
            description=entry["description"],
            repo=entry["repo"],
            path=entry["path"],
            ref=entry.get("ref", "main"),
        ))
    return playbooks


def _require(env: Mapping[str, str], key: str) -> str:
    value = env.get(key)
    if not value:
        raise ConfigError(f"missing required environment variable: {key}")
    return value


def load_settings(env: Mapping[str, str]) -> Settings:
    return Settings(
        workos_authkit_domain=_require(env, "WORKOS_AUTHKIT_DOMAIN"),
        workos_client_id=_require(env, "WORKOS_CLIENT_ID"),
        github_app_id=_require(env, "GITHUB_APP_ID"),
        github_app_installation_id=_require(env, "GITHUB_APP_INSTALLATION_ID"),
        github_app_private_key_b64=_require(env, "GITHUB_APP_PRIVATE_KEY"),
        supabase_url=_require(env, "SUPABASE_URL"),
        supabase_service_key=_require(env, "SUPABASE_SERVICE_KEY"),
        storage_backend=env.get("STORAGE_BACKEND", "supabase"),
        cache_ttl_seconds=int(env.get("CACHE_TTL_SECONDS", "60")),
    )
```

- [ ] **Step 5: Write the example `playbooks.json`**

```json
{
  "playbooks": [
    {
      "name": "outbound-sales-playbook",
      "description": "Use when writing cold outbound email or LinkedIn sequences for B2B prospects.",
      "repo": "amp-org/sales-playbooks",
      "path": "outbound-sales",
      "ref": "main"
    }
  ]
}
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_config.py -v`
Expected: PASS (4 passed).

- [ ] **Step 7: Commit**

```bash
git add requirements.txt requirements-dev.txt pytest.ini src/amp_playbooks_mcp/__init__.py src/amp_playbooks_mcp/config.py playbooks.json tests/test_config.py
git commit -m "feat: project scaffolding + config loading"
```

---

### Task 2: GitHub App authentication (installation token)

**Files:**
- Create: `src/amp_playbooks_mcp/github/__init__.py` (empty)
- Create: `src/amp_playbooks_mcp/github/app_auth.py`
- Test: `tests/github/__init__.py` (empty), `tests/github/test_app_auth.py`

**Interfaces:**
- Consumes: `Settings` from Task 1 (`github_app_id`, `github_app_installation_id`, `github_app_private_key_b64`).
- Produces:
  - `class GitHubAppAuth`: constructed with `(app_id: str, installation_id: str, private_key_b64: str, http: httpx.AsyncClient, now: Callable[[], float] = time.time)`.
  - `async def get_installation_token(self) -> str` — returns a cached installation token, refreshing when within 60s of expiry.
  - `decode_private_key(private_key_b64: str) -> str` — base64 → PEM string (module-level helper).

- [ ] **Step 1: Write the failing test**

```python
# tests/github/test_app_auth.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/github/test_app_auth.py -v`
Expected: FAIL with `ImportError` for `amp_playbooks_mcp.github.app_auth`.

- [ ] **Step 3: Write `src/amp_playbooks_mcp/github/app_auth.py`**

```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/github/test_app_auth.py -v`
Expected: PASS (2 passed).

- [ ] **Step 5: Commit**

```bash
git add src/amp_playbooks_mcp/github/__init__.py src/amp_playbooks_mcp/github/app_auth.py tests/github/__init__.py tests/github/test_app_auth.py
git commit -m "feat: GitHub App installation-token auth"
```

---

### Task 3: Playbook path safety (the security invariant)

**Files:**
- Create: `src/amp_playbooks_mcp/github/paths.py`
- Test: `tests/github/test_paths.py`

**Interfaces:**
- Consumes: nothing (pure function).
- Produces:
  - `class PathSafetyError(Exception)`.
  - `resolve_playbook_path(playbook_root: str, requested: str) -> str` — returns the repo-absolute POSIX path (e.g. `outbound-sales/templates/a.md`) if and only if `requested` stays inside `playbook_root`; otherwise raises `PathSafetyError`.

- [ ] **Step 1: Write the failing test**

```python
# tests/github/test_paths.py
import pytest
from amp_playbooks_mcp.github.paths import resolve_playbook_path, PathSafetyError


def test_valid_nested_path():
    assert resolve_playbook_path("outbound-sales", "templates/cold.md") \
        == "outbound-sales/templates/cold.md"


def test_root_file():
    assert resolve_playbook_path("outbound-sales", "SKILL.md") \
        == "outbound-sales/SKILL.md"


@pytest.mark.parametrize("bad", [
    "../other-playbook/SKILL.md",
    "../../secrets.md",
    "/etc/passwd",
    "templates/../../escape.md",
    "./../sibling.md",
])
def test_escapes_are_rejected(bad):
    with pytest.raises(PathSafetyError):
        resolve_playbook_path("outbound-sales", bad)


def test_empty_request_rejected():
    with pytest.raises(PathSafetyError):
        resolve_playbook_path("outbound-sales", "")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/github/test_paths.py -v`
Expected: FAIL with `ImportError` for `amp_playbooks_mcp.github.paths`.

- [ ] **Step 3: Write `src/amp_playbooks_mcp/github/paths.py`**

```python
from __future__ import annotations

from pathlib import PurePosixPath


class PathSafetyError(Exception):
    """Raised when a requested path would escape the playbook's own folder."""


def resolve_playbook_path(playbook_root: str, requested: str) -> str:
    if not requested or not requested.strip():
        raise PathSafetyError("empty path")
    if requested.startswith("/"):
        raise PathSafetyError("absolute paths are not allowed")

    root = PurePosixPath(playbook_root)
    # Normalize by walking segments; reject any parent traversal.
    resolved = root
    for part in PurePosixPath(requested).parts:
        if part in ("..", "/"):
            raise PathSafetyError("path traversal is not allowed")
        if part == ".":
            continue
        resolved = resolved / part

    # Final belt-and-suspenders: resolved must be under root.
    if root != resolved and root not in resolved.parents:
        raise PathSafetyError("path escapes the playbook folder")
    return str(resolved)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/github/test_paths.py -v`
Expected: PASS (all parametrized cases pass).

- [ ] **Step 5: Commit**

```bash
git add src/amp_playbooks_mcp/github/paths.py tests/github/test_paths.py
git commit -m "feat: playbook path-safety invariant"
```

---

### Task 4: GitHub Contents client + short-TTL cache

**Files:**
- Create: `src/amp_playbooks_mcp/github/contents.py`
- Test: `tests/github/test_contents.py`

**Interfaces:**
- Consumes: `GitHubAppAuth` (Task 2), `resolve_playbook_path` (Task 3).
- Produces:
  - `class GitHubContents`: constructed with `(auth: GitHubAppAuth, http: httpx.AsyncClient, cache_ttl_seconds: int = 60, now: Callable[[], float] = time.monotonic)`.
  - `async def get_file(self, repo: str, path: str, ref: str) -> str` — returns decoded file text; caches by `(repo, path, ref)` for the TTL.
  - `async def list_dir(self, repo: str, path: str, ref: str) -> list[str]` — returns names of entries in a directory (relative names), same caching.

- [ ] **Step 1: Write the failing test**

```python
# tests/github/test_contents.py
import base64
import httpx
import pytest
from amp_playbooks_mcp.github.contents import GitHubContents


class _FakeAuth:
    async def get_installation_token(self) -> str:
        return "ghs_test"


@pytest.mark.asyncio
async def test_get_file_decodes_and_caches():
    calls = {"n": 0}
    content_b64 = base64.b64encode(b"# Playbook body").decode()

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        assert request.headers["Authorization"] == "Bearer ghs_test"
        assert request.url.params["ref"] == "main"
        return httpx.Response(200, json={"type": "file", "content": content_b64,
                                         "encoding": "base64"})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport,
                                 base_url="https://api.github.com") as client:
        gh = GitHubContents(_FakeAuth(), client, cache_ttl_seconds=60,
                            now=lambda: 100.0)
        text = await gh.get_file("amp-org/pb", "sales/SKILL.md", "main")
        assert text == "# Playbook body"
        await gh.get_file("amp-org/pb", "sales/SKILL.md", "main")  # cached
        assert calls["n"] == 1


@pytest.mark.asyncio
async def test_list_dir_returns_names():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[
            {"name": "SKILL.md", "type": "file"},
            {"name": "templates", "type": "dir"},
        ])

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport,
                                 base_url="https://api.github.com") as client:
        gh = GitHubContents(_FakeAuth(), client, now=lambda: 1.0)
        names = await gh.list_dir("amp-org/pb", "sales", "main")
        assert names == ["SKILL.md", "templates"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/github/test_contents.py -v`
Expected: FAIL with `ImportError` for `amp_playbooks_mcp.github.contents`.

- [ ] **Step 3: Write `src/amp_playbooks_mcp/github/contents.py`**

```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/github/test_contents.py -v`
Expected: PASS (2 passed).

- [ ] **Step 5: Commit**

```bash
git add src/amp_playbooks_mcp/github/contents.py tests/github/test_contents.py
git commit -m "feat: GitHub Contents client with short-TTL cache"
```

---

### Task 5: Storage interface + Supabase backend

**Files:**
- Create: `src/amp_playbooks_mcp/storage/__init__.py` (empty)
- Create: `src/amp_playbooks_mcp/storage/base.py`
- Create: `src/amp_playbooks_mcp/storage/supabase.py`
- Test: `tests/storage/__init__.py` (empty), `tests/storage/test_supabase.py`

**Interfaces:**
- Consumes: nothing (defines the contract).
- Produces:
  - `@dataclass User`: `workos_id: str`, `email: str`, `name: str | None`.
  - `@dataclass UsageEvent`: `workos_id: str`, `email: str`, `event_type: str`, `playbook: str`, `path: str | None`, `ref: str`.
  - `class StorageBackend(Protocol)`: `async def upsert_user(self, user: User) -> None`, `async def log_event(self, event: UsageEvent) -> None`.
  - `class SupabaseBackend(StorageBackend)`: constructed with `(client)` where `client` is a supabase client; implements both methods; upsert on `workos_id`.

- [ ] **Step 1: Write the failing test**

```python
# tests/storage/test_supabase.py
import pytest
from amp_playbooks_mcp.storage.base import User, UsageEvent
from amp_playbooks_mcp.storage.supabase import SupabaseBackend


class _FakeTable:
    def __init__(self, log):
        self._log = log
        self._op = None
        self._payload = None

    def upsert(self, payload, on_conflict=None):
        self._op = ("upsert", on_conflict); self._payload = payload; return self

    def insert(self, payload):
        self._op = ("insert", None); self._payload = payload; return self

    def execute(self):
        self._log.append((self._op, self._payload)); return {"data": []}


class _FakeClient:
    def __init__(self):
        self.log = []
    def table(self, name):
        self.log.append(("table", name))
        return _FakeTable(self.log)


@pytest.mark.asyncio
async def test_upsert_user_uses_workos_id_conflict():
    client = _FakeClient()
    backend = SupabaseBackend(client)
    await backend.upsert_user(User(workos_id="u1", email="a@b.com", name="A"))
    ops = [e for e in client.log if e[0] != "table"]
    assert ops[0][0] == ("upsert", "workos_id")
    assert ops[0][1]["email"] == "a@b.com"


@pytest.mark.asyncio
async def test_log_event_inserts():
    client = _FakeClient()
    backend = SupabaseBackend(client)
    await backend.log_event(UsageEvent(workos_id="u1", email="a@b.com",
        event_type="playbook_opened", playbook="sales", path=None, ref="main"))
    ops = [e for e in client.log if e[0] != "table"]
    assert ops[0][0] == ("insert", None)
    assert ops[0][1]["event_type"] == "playbook_opened"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/storage/test_supabase.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write `src/amp_playbooks_mcp/storage/base.py`**

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class User:
    workos_id: str
    email: str
    name: str | None


@dataclass(frozen=True)
class UsageEvent:
    workos_id: str
    email: str
    event_type: str          # "playbook_opened" | "file_fetched"
    playbook: str
    path: str | None
    ref: str


class StorageBackend(Protocol):
    async def upsert_user(self, user: User) -> None: ...
    async def log_event(self, event: UsageEvent) -> None: ...
```

- [ ] **Step 4: Write `src/amp_playbooks_mcp/storage/supabase.py`**

```python
from __future__ import annotations

import asyncio
from typing import Any

from .base import StorageBackend, UsageEvent, User


class SupabaseBackend(StorageBackend):
    """StorageBackend backed by Supabase (Postgres).

    The supabase-py client is synchronous; calls are run in a thread so they
    don't block the event loop.
    """

    def __init__(self, client: Any) -> None:
        self._client = client

    async def upsert_user(self, user: User) -> None:
        def _op() -> None:
            self._client.table("users").upsert(
                {"workos_id": user.workos_id, "email": user.email,
                 "name": user.name, "last_seen": "now()"},
                on_conflict="workos_id",
            ).execute()
        await asyncio.to_thread(_op)

    async def log_event(self, event: UsageEvent) -> None:
        def _op() -> None:
            self._client.table("usage_events").insert({
                "workos_id": event.workos_id, "email": event.email,
                "event_type": event.event_type, "playbook": event.playbook,
                "path": event.path, "ref": event.ref,
            }).execute()
        await asyncio.to_thread(_op)
```

> Note: `_FakeTable.execute` in the test is synchronous and `asyncio.to_thread` runs it fine. `"now()"` string is acceptable here because the DB column default/trigger (Task 9 schema) owns real timestamps; `last_seen` is set via the DB trigger on update, so this value is illustrative — the schema's trigger is the source of truth. If your Supabase setup rejects the literal, drop `last_seen` from the payload and rely entirely on the trigger.

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/storage/test_supabase.py -v`
Expected: PASS (2 passed).

- [ ] **Step 6: Commit**

```bash
git add src/amp_playbooks_mcp/storage/ tests/storage/
git commit -m "feat: StorageBackend interface + Supabase backend"
```

---

### Task 6: WorkOS auth provider + principal extraction

**Files:**
- Create: `src/amp_playbooks_mcp/auth.py`
- Test: `tests/test_auth.py`

**Interfaces:**
- Consumes: `Settings` (Task 1).
- Produces:
  - `@dataclass Principal`: `workos_id: str`, `email: str`, `name: str | None`.
  - `build_auth_provider(settings: Settings)` — returns a configured `AuthKitProvider` for FastMCP.
  - `principal_from_claims(claims: Mapping[str, Any]) -> Principal` — maps token claims → `Principal`; email required (raises `ValueError` if absent), name falls back to `None` when missing.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_auth.py
import pytest
from amp_playbooks_mcp.auth import Principal, principal_from_claims


def test_principal_from_full_claims():
    p = principal_from_claims({"sub": "user_1", "email": "a@b.com", "name": "Ada"})
    assert p == Principal(workos_id="user_1", email="a@b.com", name="Ada")


def test_principal_name_optional():
    p = principal_from_claims({"sub": "user_1", "email": "a@b.com"})
    assert p.name is None


def test_principal_requires_email():
    with pytest.raises(ValueError):
        principal_from_claims({"sub": "user_1"})
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_auth.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write `src/amp_playbooks_mcp/auth.py`**

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from fastmcp.server.auth.providers.workos import AuthKitProvider

from .config import Settings


@dataclass(frozen=True)
class Principal:
    workos_id: str
    email: str
    name: str | None


def build_auth_provider(settings: Settings) -> AuthKitProvider:
    # Verify constructor kwargs against the installed FastMCP version.
    return AuthKitProvider(
        authkit_domain=settings.workos_authkit_domain,
        base_url=settings.workos_authkit_domain,
    )


def principal_from_claims(claims: Mapping[str, Any]) -> Principal:
    email = claims.get("email")
    if not email:
        raise ValueError("token has no email claim")
    return Principal(
        workos_id=claims.get("sub", ""),
        email=email,
        name=claims.get("name") or None,
    )
```

> The `build_auth_provider` kwargs (`authkit_domain`, `base_url`) match FastMCP's documented `AuthKitProvider`; confirm names against `pip show fastmcp` and adjust if the installed version differs. `build_auth_provider` is exercised in the Task 8 integration smoke test, not unit-tested here (it reaches WorkOS).

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_auth.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add src/amp_playbooks_mcp/auth.py tests/test_auth.py
git commit -m "feat: WorkOS auth provider + principal extraction"
```

---

### Task 7: Catalog — playbooks.json → dynamic MCP tools

**Files:**
- Create: `src/amp_playbooks_mcp/catalog.py`
- Test: `tests/test_catalog.py`

**Interfaces:**
- Consumes: `Playbook` (Task 1), `GitHubContents` (Task 4).
- Produces:
  - `async def open_playbook(gh: GitHubContents, pb: Playbook) -> str` — fetches `{pb.path}/SKILL.md` and a directory listing, returns a formatted response string (body + "Files in this playbook" list).
  - `def build_playbook_tools(playbooks, gh, on_open)` — returns a list of `fastmcp.tools.Tool`, one per playbook, each named `pb.name`, described by `pb.description`; the tool coroutine calls `open_playbook` then awaits `on_open(pb)` (the usage-logging hook). `on_open` signature: `async def on_open(pb: Playbook) -> None`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_catalog.py
import pytest
from amp_playbooks_mcp.config import Playbook
from amp_playbooks_mcp.catalog import open_playbook, build_playbook_tools


class _FakeGH:
    async def get_file(self, repo, path, ref):
        assert path == "sales/SKILL.md"
        return "# Sales body"
    async def list_dir(self, repo, path, ref):
        return ["SKILL.md", "templates"]


@pytest.mark.asyncio
async def test_open_playbook_includes_body_and_listing():
    pb = Playbook("sales", "desc", "amp/pb", "sales", "main")
    out = await open_playbook(_FakeGH(), pb)
    assert "# Sales body" in out
    assert "templates" in out


def test_build_tools_one_per_playbook():
    pbs = [Playbook("sales", "Sell.", "amp/pb", "sales", "main"),
           Playbook("support", "Help.", "amp/pb", "support", "main")]
    async def _noop(pb): ...
    tools = build_playbook_tools(pbs, _FakeGH(), _noop)
    names = sorted(t.name for t in tools)
    assert names == ["sales", "support"]
    sales = next(t for t in tools if t.name == "sales")
    assert sales.description == "Sell."
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_catalog.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write `src/amp_playbooks_mcp/catalog.py`**

```python
from __future__ import annotations

from typing import Awaitable, Callable

from fastmcp.tools import Tool

from .config import Playbook


async def open_playbook(gh, pb: Playbook) -> str:
    body = await gh.get_file(pb.repo, f"{pb.path}/SKILL.md", pb.ref)
    entries = await gh.list_dir(pb.repo, pb.path, pb.ref)
    listing = "\n".join(f"- {name}" for name in entries)
    return (
        f"{body}\n\n"
        f"---\n"
        f"Files in this playbook (use get_playbook_file "
        f"with playbook='{pb.name}'):\n{listing}"
    )


def build_playbook_tools(
    playbooks: list[Playbook],
    gh,
    on_open: Callable[[Playbook], Awaitable[None]],
) -> list[Tool]:
    tools: list[Tool] = []
    for pb in playbooks:
        def _make(pb: Playbook):
            async def _tool() -> str:
                result = await open_playbook(gh, pb)
                await on_open(pb)
                return result
            return _tool
        fn = _make(pb)
        tools.append(Tool.from_function(fn, name=pb.name, description=pb.description))
    return tools
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_catalog.py -v`
Expected: PASS (2 passed).

- [ ] **Step 5: Commit**

```bash
git add src/amp_playbooks_mcp/catalog.py tests/test_catalog.py
git commit -m "feat: dynamic per-playbook tool generation"
```

---

### Task 8: Server wiring — get_playbook_file, usage logging, app assembly

**Files:**
- Create: `src/amp_playbooks_mcp/server.py`
- Test: `tests/test_server.py`

**Interfaces:**
- Consumes: everything above.
- Produces:
  - `async def fetch_playbook_file(gh, playbooks, playbook: str, path: str) -> str` — looks up the playbook by name, applies `resolve_playbook_path(pb.path, path)`, fetches via `gh.get_file`. Raises `ValueError` for unknown playbook.
  - `async def safe_log(backend, coro_factory) -> None` — best-effort logging wrapper: awaits the coro; on any exception, prints to stderr and swallows.
  - `def build_server(settings, playbooks, gh, backend, get_principal) -> FastMCP` — assembles the FastMCP app with auth, per-playbook tools, and the `get_playbook_file` tool. `get_principal` is a callable returning the current `Principal` (injected so tests can stub it).

- [ ] **Step 1: Write the failing test**

```python
# tests/test_server.py
import pytest
from amp_playbooks_mcp.config import Playbook
from amp_playbooks_mcp.github.paths import PathSafetyError
from amp_playbooks_mcp.server import fetch_playbook_file, safe_log


class _FakeGH:
    async def get_file(self, repo, path, ref):
        return f"contents of {path}"


PBS = [Playbook("sales", "d", "amp/pb", "sales", "main")]


@pytest.mark.asyncio
async def test_fetch_playbook_file_confined_to_folder():
    out = await fetch_playbook_file(_FakeGH(), PBS, "sales", "templates/a.md")
    assert out == "contents of sales/templates/a.md"


@pytest.mark.asyncio
async def test_fetch_playbook_file_rejects_escape():
    with pytest.raises(PathSafetyError):
        await fetch_playbook_file(_FakeGH(), PBS, "sales", "../secrets.md")


@pytest.mark.asyncio
async def test_fetch_unknown_playbook_raises():
    with pytest.raises(ValueError):
        await fetch_playbook_file(_FakeGH(), PBS, "ghost", "SKILL.md")


@pytest.mark.asyncio
async def test_safe_log_swallows_errors(capsys):
    async def boom():
        raise RuntimeError("db down")
    await safe_log(None, boom)   # must not raise
    assert "db down" in capsys.readouterr().err
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_server.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write `src/amp_playbooks_mcp/server.py`**

```python
from __future__ import annotations

import os
import sys
from typing import Awaitable, Callable

from fastmcp import FastMCP
from fastmcp.tools import Tool

from .auth import Principal, build_auth_provider, principal_from_claims
from .catalog import build_playbook_tools
from .config import Playbook, Settings, load_playbooks, load_settings
from .github.app_auth import GitHubAppAuth
from .github.contents import GitHubContents
from .github.paths import resolve_playbook_path
from .storage.base import StorageBackend, UsageEvent, User
from .storage.supabase import SupabaseBackend


async def fetch_playbook_file(gh, playbooks: list[Playbook],
                              playbook: str, path: str) -> str:
    pb = next((p for p in playbooks if p.name == playbook), None)
    if pb is None:
        raise ValueError(f"unknown playbook: {playbook}")
    full = resolve_playbook_path(pb.path, path)   # raises PathSafetyError on escape
    return await gh.get_file(pb.repo, full, pb.ref)


async def safe_log(backend, coro_factory: Callable[[], Awaitable[None]]) -> None:
    try:
        await coro_factory()
    except Exception as exc:  # best-effort: never block content on logging
        print(f"[usage-log] failed: {exc}", file=sys.stderr)


def build_server(
    settings: Settings,
    playbooks: list[Playbook],
    gh,
    backend: StorageBackend,
    get_principal: Callable[[], Principal],
) -> FastMCP:
    mcp = FastMCP("AMP Playbooks", auth=build_auth_provider(settings))

    async def _record(event_type: str, pb: Playbook, path: str | None) -> None:
        p = get_principal()
        await safe_log(backend, lambda: backend.upsert_user(
            User(workos_id=p.workos_id, email=p.email, name=p.name)))
        await safe_log(backend, lambda: backend.log_event(UsageEvent(
            workos_id=p.workos_id, email=p.email, event_type=event_type,
            playbook=pb.name, path=path, ref=pb.ref)))

    async def _on_open(pb: Playbook) -> None:
        await _record("playbook_opened", pb, None)

    for tool in build_playbook_tools(playbooks, gh, _on_open):
        mcp.add_tool(tool)

    async def get_playbook_file(playbook: str, path: str) -> str:
        """Fetch a specific file from within a playbook's folder."""
        content = await fetch_playbook_file(gh, playbooks, playbook, path)
        pb = next(p for p in playbooks if p.name == playbook)
        await _record("file_fetched", pb, path)
        return content

    mcp.add_tool(Tool.from_function(get_playbook_file, name="get_playbook_file"))
    return mcp


def create_app() -> FastMCP:
    """Composition root used by the Railway entrypoint."""
    settings = load_settings(os.environ)
    playbooks = load_playbooks(os.environ.get("PLAYBOOKS_FILE", "playbooks.json"))

    import httpx
    from supabase import create_client
    from fastmcp.server.dependencies import get_access_token

    api = httpx.AsyncClient(base_url="https://api.github.com")
    app_auth = GitHubAppAuth(settings.github_app_id,
                             settings.github_app_installation_id,
                             settings.github_app_private_key_b64, api)
    gh = GitHubContents(app_auth, api, cache_ttl_seconds=settings.cache_ttl_seconds)
    supabase = create_client(settings.supabase_url, settings.supabase_service_key)
    backend = SupabaseBackend(supabase)

    def get_principal() -> Principal:
        token = get_access_token()
        return principal_from_claims(token.claims)

    return build_server(settings, playbooks, gh, backend, get_principal)


if __name__ == "__main__":
    create_app().run(transport="http", host="0.0.0.0",
                     port=int(os.environ.get("PORT", "8000")))
```

> `create_app()` is the composition root — not unit-tested (it reaches real services); it is validated by the Task 10 end-to-end smoke. Confirm `get_access_token()` / `token.claims` and `run(transport="http", ...)` against the installed FastMCP version.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_server.py -v && pytest -v`
Expected: PASS (all tests across the suite pass).

- [ ] **Step 5: Commit**

```bash
git add src/amp_playbooks_mcp/server.py tests/test_server.py
git commit -m "feat: server wiring, get_playbook_file, best-effort usage logging"
```

---

### Task 9: Deployment artifacts + Supabase schema

**Files:**
- Create: `supabase/schema.sql`
- Create: `Dockerfile`
- Create: `railway.toml`
- Create: `.env.example`

**Interfaces:**
- Consumes: table/column names from Task 5, env var names from Task 1.
- Produces: deployable artifacts (no code interfaces).

- [ ] **Step 1: Write `supabase/schema.sql`**

```sql
create table if not exists users (
  id           bigint generated always as identity primary key,
  workos_id    text not null unique,
  email        text not null,
  name         text,
  first_seen   timestamptz not null default now(),
  last_seen    timestamptz not null default now(),
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

create table if not exists usage_events (
  id           bigint generated always as identity primary key,
  workos_id    text not null,
  email        text not null,
  event_type   text not null,
  playbook     text not null,
  path         text,
  ref          text not null,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

create index if not exists usage_events_workos_id_idx on usage_events (workos_id);
create index if not exists usage_events_created_at_idx on usage_events (created_at);

create or replace function set_updated_at() returns trigger as $$
begin
  new.updated_at = now();
  return new;
end;
$$ language plpgsql;

drop trigger if exists users_set_updated_at on users;
create trigger users_set_updated_at before update on users
  for each row execute function set_updated_at();

drop trigger if exists usage_events_set_updated_at on usage_events;
create trigger usage_events_set_updated_at before update on usage_events
  for each row execute function set_updated_at();
```

- [ ] **Step 2: Write `Dockerfile`**

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY playbooks.json ./
ENV PYTHONPATH=/app/src
ENV PORT=8000
EXPOSE 8000
CMD ["python", "-m", "amp_playbooks_mcp.server"]
```

- [ ] **Step 3: Write `railway.toml`**

```toml
[build]
builder = "dockerfile"

[deploy]
startCommand = "python -m amp_playbooks_mcp.server"
restartPolicyType = "on_failure"
```

- [ ] **Step 4: Write `.env.example`**

```bash
# WorkOS AuthKit
WORKOS_AUTHKIT_DOMAIN=https://your-tenant.authkit.app
WORKOS_CLIENT_ID=client_xxx

# GitHub App (private key base64-encoded: base64 -i app.pem | tr -d '\n')
GITHUB_APP_ID=123456
GITHUB_APP_INSTALLATION_ID=654321
GITHUB_APP_PRIVATE_KEY=BASE64_ENCODED_PEM_STRING

# Supabase
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=service_role_key

# Optional
STORAGE_BACKEND=supabase
CACHE_TTL_SECONDS=60
PLAYBOOKS_FILE=playbooks.json
PORT=8000
```

- [ ] **Step 5: Verify the image builds**

Run: `docker build -t amp-playbooks-mcp .`
Expected: build succeeds through all layers.

- [ ] **Step 6: Commit**

```bash
git add supabase/schema.sql Dockerfile railway.toml .env.example
git commit -m "chore: deployment artifacts + Supabase schema"
```

---

### Task 10: Documentation writeup + end-to-end smoke

**Files:**
- Create: `docs/skills-as-an-mcp-product.md`
- Modify: `README.md`

**Interfaces:**
- Consumes: the whole system.
- Produces: the "how we built it / how you can too" reference and a validated end-to-end run.

- [ ] **Step 1: Write `docs/skills-as-an-mcp-product.md`**

Content must cover, as prose sections (no placeholders):
1. **The problem** — sharing a skill file leaks the IP; we want skills as a product without handing over source.
2. **Architecture** — the diagram and module map from the design spec.
3. **Every decision with reasoning** — copy the decision table from `docs/superpowers/specs/2026-07-01-amp-playbooks-mcp-design.md` and expand each "why".
4. **Do-it-yourself guide** — numbered steps: (a) create a WorkOS AuthKit tenant, copy domain + client id; (b) create a GitHub App with read-only Contents, install on your org, base64-encode the PEM; (c) create a Supabase project, run `supabase/schema.sql`, copy URL + service key; (d) edit `playbooks.json`; (e) fill `.env`; (f) deploy to Railway; (g) add the server URL to a client and sign in.
5. **The gating seam** — point explicitly at `_record`/user-upsert in `server.py` as where an entitlement check goes to turn this into a paid product.
6. **Future work** — Airtable backend (drop-in `StorageBackend`), dynamic frontmatter loading for descriptions, admin dashboard.

- [ ] **Step 2: Update `README.md`**

Add: one-paragraph project summary, quickstart (`python3.13 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m pytest`; run the server with `PYTHONPATH=src .venv/bin/python -m amp_playbooks_mcp.server`), and a link to `docs/skills-as-an-mcp-product.md`.

- [ ] **Step 3: End-to-end smoke (manual, documented)**

Perform the three "open items to verify" from the spec and record results in the doc:
1. Deploy to Railway with real env vars; confirm the WorkOS OAuth flow completes from a real MCP client.
2. Confirm a playbook tool returns `SKILL.md` + file listing, and `get_playbook_file` returns a nested file but rejects `../` escapes.
3. Confirm a `users` row and `usage_events` rows appear in Supabase.

Expected: all three succeed; note any WorkOS `name`-claim gaps (fallback to email-only is already handled).

- [ ] **Step 4: Run the full test suite one final time**

Run: `pytest -v`
Expected: PASS (entire suite green).

- [ ] **Step 5: Commit**

```bash
git add docs/skills-as-an-mcp-product.md README.md
git commit -m "docs: Skills-as-an-MCP-Product writeup + DIY guide"
```

---

## Self-Review

**1. Spec coverage:**
- WorkOS auth + name/email capture → Tasks 6, 8 (`principal_from_claims`, `_record`). ✅
- No-gating + gating seam → Task 8 `_record`; documented in Task 10. ✅
- Supabase storage behind `StorageBackend` interface → Task 5. ✅
- `created_at` + `updated_at` on both tables → Task 9 schema + triggers. ✅
- One tool per playbook, description from config → Task 7. ✅
- SKILL.md body + directory listing → Task 7 `open_playbook`. ✅
- `get_playbook_file` drill-in → Task 8. ✅
- Path-safety confinement (critical) → Task 3 + enforced in Task 8 + tested both places. ✅
- GitHub App, base64 PEM → JWT → installation token → Task 2. ✅
- Per-playbook `ref` default `main` → Task 1 model, used throughout. ✅
- Short-TTL cache → Task 4. ✅
- Best-effort non-blocking logging → Task 8 `safe_log`. ✅
- Config-driven (`playbooks.json` + `.env`) → Tasks 1, 9. ✅
- Railway + Streamable HTTP → Tasks 8 (`run(transport="http")`), 9. ✅
- Docs deliverable → Task 10. ✅
- Airtable/dynamic-frontmatter deferred → noted in Task 10 future work. ✅

**2. Placeholder scan:** No "TBD/TODO/handle edge cases" left; every code step contains real code. The only manual step (Task 10 Step 3) is an explicit smoke checklist, not a code placeholder. ✅

**3. Type consistency:** `Playbook(name, description, repo, path, ref)`, `Principal(workos_id, email, name)`, `User(workos_id, email, name)`, `UsageEvent(workos_id, email, event_type, playbook, path, ref)`, and `StorageBackend.{upsert_user, log_event}` are used identically across Tasks 1–8. `GitHubContents.{get_file, list_dir}` signatures match between Tasks 4, 7, 8. `resolve_playbook_path(playbook_root, requested)` matches between Tasks 3 and 8. ✅
