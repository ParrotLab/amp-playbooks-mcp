"""Preflight "doctor": check your config + env before (or after) you deploy.

    PYTHONPATH=src python -m amp_playbooks_mcp.doctor          # structural checks
    PYTHONPATH=src python -m amp_playbooks_mcp.doctor --live   # + ping services

It validates that every required setting is present, that each bundled
playbook actually exists on disk, and — most usefully — prints the EXACT
WorkOS resource-indicator string you must paste (the #1 cause of a broken
`invalid_token` login). Exits 0 when all required checks pass, 1 otherwise.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Mapping

from .config import load_playbooks, load_server_config, load_settings, ConfigError

Status = Literal["ok", "warn", "fail"]


@dataclass(frozen=True)
class Check:
    status: Status
    name: str
    detail: str


def _config_file(env: Mapping[str, str]) -> str:
    return env.get("CONFIG_FILE", "config.json")


def run_checks(env: Mapping[str, str], *, base_dir: str = ".") -> list[Check]:
    """Structural checks only (no network). Returns an ordered list of results."""
    checks: list[Check] = []

    # --- config loads -------------------------------------------------------
    pb_file = _config_file(env)
    try:
        playbooks = load_playbooks(pb_file)
        load_server_config(pb_file)
        checks.append(Check("ok", "config", f"{pb_file} — {len(playbooks)} playbook(s) configured"))
    except ConfigError as exc:
        checks.append(Check("fail", "config", f"{pb_file}: {exc}"))
        return checks  # nothing else is meaningful without config

    # --- each playbook resolves --------------------------------------------
    needs_github = False
    base = Path(base_dir)
    for pb in playbooks:
        if pb.is_local:
            skill = base / pb.path / "SKILL.md"
            if skill.is_file():
                checks.append(Check("ok", f"playbook:{pb.name}", f"bundled — {pb.path}/SKILL.md found"))
            else:
                checks.append(Check("fail", f"playbook:{pb.name}",
                                    f"bundled but {pb.path}/SKILL.md is missing"))
        else:
            needs_github = True
            checks.append(Check("ok", f"playbook:{pb.name}",
                                f"separate — fetched from {pb.repo} (needs GitHub App)"))

    # --- settings / env -----------------------------------------------------
    try:
        settings = load_settings(env)
    except ConfigError as exc:
        checks.append(Check("fail", "env", str(exc)))
        return checks
    checks.append(Check("ok", "WorkOS", "WORKOS_AUTHKIT_DOMAIN + WORKOS_CLIENT_ID set"))
    checks.append(Check("ok", "Supabase", "SUPABASE_URL + SUPABASE_SERVICE_KEY set"))

    # --- GitHub App only when a playbook needs it ---------------------------
    if needs_github:
        if settings.has_github_app:
            checks.append(Check("ok", "GitHub App", "all GITHUB_APP_* set (needed for separate playbooks)"))
        else:
            checks.append(Check("fail", "GitHub App",
                                "a playbook has a `repo` but GITHUB_APP_ID / "
                                "GITHUB_APP_INSTALLATION_ID / GITHUB_APP_PRIVATE_KEY "
                                "are not all set"))
    else:
        checks.append(Check("ok", "GitHub App", "not needed — all playbooks are bundled"))

    # --- gating status ------------------------------------------------------
    if not settings.gating_enabled:
        checks.append(Check("ok", "gating", "OFF — open to anyone who signs in"))
    else:
        sources = []
        if settings.allowed_emails:
            sources.append(f"ALLOWED_EMAILS ({len(settings.allowed_emails)} email(s))")
        if settings.gate_via_supabase:
            sources.append("Supabase allowed_emails table")
        checks.append(Check("ok", "gating", "ON via " + " + ".join(sources)))

    # --- the resource-indicator string (the #1 footgun) ---------------------
    mcp_url = settings.server_base_url.rstrip("/") + "/mcp"
    # WorkOS pre-fills a "Default" resource indicator at the base domain (no /mcp),
    # which looks right but fails — so spell out that /mcp is required.
    indicator_hint = (f"set WorkOS → MCP resource indicators to this EXACT string "
                      f"(include the /mcp — do NOT use the base-domain Default): {mcp_url}")
    if settings.server_base_url.startswith("http://localhost"):
        checks.append(Check("warn", "resource indicator",
                            f"{indicator_hint}  (still localhost — set "
                            f"SERVER_BASE_URL to your Railway URL for production)"))
    else:
        checks.append(Check("ok", "resource indicator", indicator_hint))

    return checks


async def run_live_checks(env: Mapping[str, str]) -> list[Check]:
    """Best-effort network checks. Never raises — failures become warn/fail."""
    import httpx

    checks: list[Check] = []
    try:
        settings = load_settings(env)
    except ConfigError as exc:
        return [Check("fail", "env", str(exc))]

    async with httpx.AsyncClient(timeout=8.0) as client:
        # WorkOS AuthKit discovery doc reachable
        try:
            url = settings.workos_authkit_domain.rstrip("/") + "/.well-known/oauth-authorization-server"
            r = await client.get(url)
            ok = r.status_code == 200
            checks.append(Check("ok" if ok else "warn", "WorkOS (live)",
                                f"{url} → {r.status_code}"))
        except Exception as exc:
            checks.append(Check("warn", "WorkOS (live)", f"unreachable: {exc}"))

        # Supabase REST reachable (expects the service key as apikey)
        try:
            url = settings.supabase_url.rstrip("/") + "/rest/v1/"
            r = await client.get(url, headers={"apikey": settings.supabase_service_key})
            ok = r.status_code < 500
            checks.append(Check("ok" if ok else "warn", "Supabase (live)",
                                f"{url} → {r.status_code}"))
        except Exception as exc:
            checks.append(Check("warn", "Supabase (live)", f"unreachable: {exc}"))

        # GitHub App token (only if a playbook needs it)
        try:
            playbooks = load_playbooks(_config_file(env))
        except ConfigError:
            playbooks = []
        if any(not pb.is_local for pb in playbooks):
            if not settings.has_github_app:
                checks.append(Check("fail", "GitHub App (live)", "needed but not configured"))
            else:
                try:
                    from .github.app_auth import GitHubAppAuth
                    api = httpx.AsyncClient(base_url="https://api.github.com", timeout=8.0)
                    auth = GitHubAppAuth(settings.github_app_id,
                                         settings.github_app_installation_id,
                                         settings.github_app_private_key_b64, api)
                    await auth.get_installation_token()
                    await api.aclose()
                    checks.append(Check("ok", "GitHub App (live)", "installation token obtained"))
                except Exception as exc:
                    checks.append(Check("fail", "GitHub App (live)", f"token failed: {exc}"))

    return checks


_GLYPH = {"ok": "✓", "warn": "⚠", "fail": "✗"}


def _print(checks: list[Check]) -> bool:
    all_ok = True
    for c in checks:
        if c.status == "fail":
            all_ok = False
        print(f"  {_GLYPH[c.status]} {c.name}: {c.detail}")
    return all_ok


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    live = "--live" in argv

    print("Playbooks MCP — preflight check\n")
    checks = run_checks(os.environ)
    ok = _print(checks)

    if live:
        print("\nLive service checks:")
        import asyncio
        live_checks = asyncio.run(run_live_checks(os.environ))
        if not _print(live_checks):
            ok = False

    print("\n" + ("All required checks passed." if ok
                  else "Some required checks FAILED — fix the ✗ items above."))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
