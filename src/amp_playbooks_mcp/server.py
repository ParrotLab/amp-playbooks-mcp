from __future__ import annotations

import mimetypes
import os
import sys
from pathlib import Path
from typing import Awaitable, Callable

from fastmcp import FastMCP
from fastmcp.tools import Tool
from mcp.types import Icon
from starlette.responses import FileResponse, Response

from .auth import Principal, build_auth_provider, principal_from_claims
from .catalog import build_playbook_tools
from .config import (
    Playbook, ServerConfig, Settings,
    load_playbooks, load_server_config, load_settings,
)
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
    server_config: ServerConfig,
    playbooks: list[Playbook],
    gh,
    backend: StorageBackend,
    get_principal: Callable[[], Principal],
) -> FastMCP:
    # Resolve a relative icon_url (e.g. "/logo") against this server's public URL,
    # so the icon is served by the app itself and works in any environment.
    icon_src = server_config.icon_url
    if icon_src and icon_src.startswith("/"):
        icon_src = settings.server_base_url.rstrip("/") + icon_src
    icons = [Icon(src=icon_src)] if icon_src else None

    mcp = FastMCP(
        server_config.name,
        instructions=server_config.instructions,
        website_url=server_config.website_url,
        icons=icons,
        auth=build_auth_provider(settings),
    )

    # Serve the logo from the repo (public, no auth) so clients can fetch it.
    # Prefer an explicit LOGO_FILE, else a PNG, else the SVG placeholder.
    def _resolve_logo_file() -> Path:
        explicit = os.environ.get("LOGO_FILE")
        if explicit:
            return Path(explicit)
        for candidate in ("assets/logo.png", "assets/logo.svg"):
            if Path(candidate).is_file():
                return Path(candidate)
        return Path("assets/logo.svg")

    logo_file = _resolve_logo_file()

    @mcp.custom_route("/logo", methods=["GET"])
    async def _logo(request):  # noqa: ANN001
        if not logo_file.is_file():
            return Response(status_code=404)
        media = mimetypes.guess_type(str(logo_file))[0]
        if media is None and logo_file.suffix == ".svg":
            media = "image/svg+xml"
        return FileResponse(str(logo_file), media_type=media or "application/octet-stream")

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

    mcp.add_tool(Tool.from_function(
        get_playbook_file, name="get_playbook_file", title="Get Playbook File"))
    return mcp


def create_app() -> FastMCP:
    """Composition root used by the Railway entrypoint."""
    settings = load_settings(os.environ)
    playbooks_file = os.environ.get("PLAYBOOKS_FILE", "playbooks.json")
    playbooks = load_playbooks(playbooks_file)
    server_config = load_server_config(playbooks_file)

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
        if token is None:
            raise RuntimeError("no authenticated access token in request context")
        return principal_from_claims(token.claims)

    return build_server(settings, server_config, playbooks, gh, backend, get_principal)


if __name__ == "__main__":
    create_app().run(transport="http", host="0.0.0.0",
                     port=int(os.environ.get("PORT", "8000")))
