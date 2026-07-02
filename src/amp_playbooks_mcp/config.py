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
    title: str | None = None


@dataclass(frozen=True)
class ServerConfig:
    name: str = "Playbooks"
    instructions: str | None = None
    website_url: str | None = None
    icon_url: str | None = None


@dataclass(frozen=True)
class Settings:
    workos_authkit_domain: str
    workos_client_id: str
    github_app_id: str
    github_app_installation_id: str
    github_app_private_key_b64: str
    supabase_url: str
    supabase_service_key: str
    server_base_url: str = "http://localhost:8000"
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
            title=entry.get("title"),
        ))
    return playbooks


def load_server_config(path: str) -> ServerConfig:
    """Load the optional top-level `server` branding block from playbooks.json."""
    with open(path, "r", encoding="utf-8") as fh:
        try:
            data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise ConfigError(f"playbooks.json is not valid JSON: {exc}") from exc
    server = data.get("server") or {}
    return ServerConfig(
        name=server.get("name", "Playbooks"),
        instructions=server.get("instructions"),
        website_url=server.get("website_url"),
        icon_url=server.get("icon_url"),
    )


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
        server_base_url=env.get("SERVER_BASE_URL", "http://localhost:8000"),
        storage_backend=env.get("STORAGE_BACKEND", "supabase"),
        cache_ttl_seconds=int(env.get("CACHE_TTL_SECONDS", "60")),
    )
