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
    path: str
    # repo is optional: when set, the playbook is fetched from that GitHub repo
    # via the GitHub App ("separate" mode); when omitted, the playbook is read
    # from this repo's own files on disk ("bundled" mode — no GitHub App needed).
    repo: str | None = None
    ref: str = "main"
    title: str | None = None
    # When gating is on, a `public` playbook stays open to anyone who signs in
    # (listed + callable); non-public playbooks are gated to the allow-list.
    public: bool = False

    @property
    def is_local(self) -> bool:
        """True when this playbook is bundled in-repo (no `repo` configured)."""
        return not self.repo


@dataclass(frozen=True)
class ServerConfig:
    name: str = "Playbooks"
    instructions: str | None = None
    website_url: str | None = None
    icon_url: str | None = None
    # Landing-page copy (all optional; sensible generic defaults are applied at
    # render time so an un-customized deploy never shows another brand's text).
    eyebrow: str | None = None
    headline: str | None = None          # wrap a word in *asterisks* for the italic accent
    tagline: str | None = None
    cta_label: str | None = None
    footer: str | None = None
    # Landing-page theme — just two colors; everything else is derived.
    background: str | None = None        # base (dark) color for the gradient
    accent: str | None = None            # highlight color (eyebrow, accent word, labels)


@dataclass(frozen=True)
class Settings:
    workos_authkit_domain: str
    workos_client_id: str
    supabase_url: str
    supabase_service_key: str
    # GitHub App settings are optional — only needed when a playbook has a `repo`
    # (the "separate" mode). A fully-bundled server never needs them.
    github_app_id: str | None = None
    github_app_installation_id: str | None = None
    github_app_private_key_b64: str | None = None
    server_base_url: str = "http://localhost:8000"
    storage_backend: str = "supabase"
    cache_ttl_seconds: int = 60
    # Optional access gate. Two independent, combinable sources:
    #  - allowed_emails: a static list from the ALLOWED_EMAILS env var.
    #  - gate_via_supabase: also consult the `allowed_emails` DB table (editable
    #    without a redeploy).
    # Both empty/off = open (any valid login works). When either is on, a caller
    # is allowed if their email is in EITHER source.
    allowed_emails: frozenset[str] = frozenset()
    gate_via_supabase: bool = False
    allowed_emails_table: str = "allowed_emails"

    @property
    def has_github_app(self) -> bool:
        return bool(self.github_app_id
                    and self.github_app_installation_id
                    and self.github_app_private_key_b64)

    @property
    def gating_enabled(self) -> bool:
        return bool(self.allowed_emails) or self.gate_via_supabase


_REQUIRED_PLAYBOOK_FIELDS = ("name", "description", "path")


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
            path=entry["path"],
            repo=entry.get("repo"),
            ref=entry.get("ref", "main"),
            title=entry.get("title"),
            public=bool(entry.get("public", False)),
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
    theme = server.get("theme") or {}
    return ServerConfig(
        name=server.get("name", "Playbooks"),
        instructions=server.get("instructions"),
        website_url=server.get("website_url"),
        icon_url=server.get("icon_url"),
        eyebrow=server.get("eyebrow"),
        headline=server.get("headline"),
        tagline=server.get("tagline"),
        cta_label=server.get("cta_label"),
        footer=server.get("footer"),
        background=theme.get("background"),
        accent=theme.get("accent"),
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
        supabase_url=_require(env, "SUPABASE_URL"),
        supabase_service_key=_require(env, "SUPABASE_SERVICE_KEY"),
        # Optional — only consumed when a playbook uses a GitHub `repo`.
        github_app_id=env.get("GITHUB_APP_ID") or None,
        github_app_installation_id=env.get("GITHUB_APP_INSTALLATION_ID") or None,
        github_app_private_key_b64=env.get("GITHUB_APP_PRIVATE_KEY") or None,
        # Explicit SERVER_BASE_URL wins (that's what Railway/prod sets). When it
        # is unset, default to localhost on the actual PORT so a local run's
        # advertised URL (and /health's mcp_url) match the port it listens on.
        server_base_url=(env.get("SERVER_BASE_URL")
                         or f"http://localhost:{env.get('PORT', '8000')}"),
        storage_backend=env.get("STORAGE_BACKEND", "supabase"),
        cache_ttl_seconds=int(env.get("CACHE_TTL_SECONDS", "60")),
        allowed_emails=_parse_emails(env.get("ALLOWED_EMAILS", "")),
        gate_via_supabase=_is_truthy(env.get("GATE_VIA_SUPABASE", "")),
        allowed_emails_table=env.get("ALLOWED_EMAILS_TABLE") or "allowed_emails",
    )


def _is_truthy(raw: str) -> bool:
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _parse_emails(raw: str) -> frozenset[str]:
    """Parse ALLOWED_EMAILS — comma/newline-separated, case-insensitive."""
    parts = raw.replace("\n", ",").split(",")
    return frozenset(p.strip().lower() for p in parts if p.strip())
