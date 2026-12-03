from __future__ import annotations

import html as htmllib
import mimetypes
import os
import re
import sys
import threading
from pathlib import Path
from typing import Awaitable, Callable

from fastmcp import FastMCP
from fastmcp.server.middleware import Middleware
from mcp.types import Icon
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, Response

from .auth import Principal, build_auth_provider, principal_from_claims
from .catalog import build_playbook_tools
from .config import (
    ConfigError, Playbook, ServerConfig, Settings,
    load_playbooks, load_server_config, load_settings,
)
from .github.app_auth import GitHubAppAuth
from .github.contents import GitHubContents
from .local.contents import LocalContents
from .storage.base import StorageBackend, UsageEvent, User
from .storage.supabase import SupabaseBackend


async def safe_log(backend, coro_factory: Callable[[], Awaitable[None]]) -> None:
    try:
        await coro_factory()
    except Exception as exc:  # best-effort: never block content on logging
        print(f"[usage-log] failed: {exc}", file=sys.stderr)


def warn_if_supabase_unreachable(supabase) -> None:
    """Loud, non-fatal startup probe: usage logging is best-effort and fails
    silently, so a bad SUPABASE_URL/SERVICE_KEY otherwise goes unnoticed. Runs in
    a daemon thread so it never blocks startup."""
    def _probe() -> None:
        try:
            supabase.table("users").select("workos_id").limit(1).execute()
        except Exception as exc:
            print(
                "⚠️  [startup] Cannot reach Supabase — usage logging will fail "
                "(playbooks still work). Check SUPABASE_URL and SUPABASE_SERVICE_KEY "
                "(both must be from the SAME project) and that supabase/schema.sql "
                f"has been run. Error: {exc}",
                file=sys.stderr,
            )
    threading.Thread(target=_probe, daemon=True).start()


class GatingMiddleware(Middleware):
    """Enforces access gating for BOTH the tool list and tool calls.

    `allowed_for(name)` returns whether the current caller may use the playbook
    tool `name`. Unauthorized playbooks are hidden from `list_tools` (so an
    ungated user never even sees them) and rejected on `call_tool`.
    """

    def __init__(self, allowed_for: Callable[[str], Awaitable[bool]]) -> None:
        self._allowed_for = allowed_for

    async def on_list_tools(self, context, call_next):  # noqa: ANN001
        tools = await call_next(context)
        kept = []
        for tool in tools:
            if await self._allowed_for(tool.name):
                kept.append(tool)
        return kept

    async def on_call_tool(self, context, call_next):  # noqa: ANN001
        name = context.message.name
        if not await self._allowed_for(name):
            raise PermissionError(f"'{name}' is not available to you.")
        return await call_next(context)


_LANDING_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__NAME__</title>
<link rel="icon" href="/logo">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Instrument+Serif:ital@1&display=swap" rel="stylesheet">
<style>
:root{
  --bg:__BG__;            /* configurable: base (dark) gradient color */
  --accent:__ACCENT__;    /* configurable: highlight color */
  --text:#faeee4;         /* light text on the dark background */
  --ink:#1a1020;          /* CTA label color */
}
*{box-sizing:border-box}
body{margin:0;font-family:Inter,-apple-system,"Helvetica Neue",Arial,sans-serif;color:var(--text);
  background:radial-gradient(1100px 760px at 72% -12%,
    color-mix(in srgb, var(--bg) 78%, #ffffff) 0%,
    var(--bg) 46%,
    color-mix(in srgb, var(--bg) 82%, #000000) 100%);
  min-height:100vh;-webkit-font-smoothing:antialiased;line-height:1.5}
.wrap{max-width:760px;margin:0 auto;padding:60px 24px 72px}
.brandrow{display:flex;align-items:center;margin-bottom:52px}
.brandrow img{height:30px;width:auto;display:block}
.eyebrow{font-size:12px;letter-spacing:.22em;text-transform:uppercase;color:var(--accent);font-weight:600;margin-bottom:18px}
h1{font-size:clamp(38px,6.6vw,62px);line-height:1.03;margin:0 0 20px;font-weight:800;letter-spacing:-.02em}
h1 em{font-family:"Instrument Serif",Georgia,serif;font-style:italic;font-weight:400;color:var(--accent)}
.lede{font-size:19px;color:color-mix(in srgb, var(--text) 86%, var(--bg));max-width:60ch;margin:0 0 34px}
.endpoint{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);border-radius:12px;
  padding:14px 16px;margin:0 0 12px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:14px;color:#fff;word-break:break-all}
.hint{font-size:13px;color:color-mix(in srgb, var(--text) 68%, var(--bg));margin:0 0 46px}
.section-title{font-size:12px;letter-spacing:.18em;text-transform:uppercase;color:var(--accent);font-weight:600;margin:0 0 16px}
.cards{display:grid;gap:12px;margin-bottom:44px}
.card{background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);border-radius:14px;padding:18px 20px}
.card-title{font-weight:700;font-size:17px;margin-bottom:6px}
.card-desc{font-size:14px;color:color-mix(in srgb, var(--text) 78%, var(--bg));line-height:1.55}
.cta{display:inline-flex;align-items:center;gap:8px;background:var(--text);color:var(--ink);text-decoration:none;
  font-weight:600;padding:14px 22px;border-radius:999px;font-size:15px;transition:transform .12s ease}
.cta:hover{transform:translateY(-1px)}
.foot{margin-top:54px;padding-top:22px;border-top:1px solid rgba(255,255,255,.1);font-size:13px;
  color:color-mix(in srgb, var(--text) 60%, var(--bg))}
</style>
</head>
<body>
<div class="wrap">
  <div class="brandrow"><img src="/wordmark" alt="__NAME__"></div>
  <div class="eyebrow">__EYEBROW__</div>
  <h1>__HEADLINE__</h1>
  <p class="lede">__TAGLINE__</p>
  <div class="endpoint">__MCP_URL__</div>
  <p class="hint">Add this URL as a custom connector in Claude (or any MCP client), sign in with your email, and you're set.</p>
  <div class="section-title">Available playbooks</div>
  <div class="cards">__CARDS__</div>
  __CTA__
  <div class="foot">__FOOTER__</div>
</div>
</body>
</html>"""


# Default gradient base + accent (a dark plum / lilac) — overridable via config.
_DEFAULT_BG = "#2b0833"
_DEFAULT_ACCENT = "#c99bf7"
# Allow only hex / rgb()/hsl() color values through to CSS (reject anything that
# could break out of the `--bg: …;` declaration).
_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{3,8}$|^(?:rgb|hsl)a?\([0-9,.%/\s]+\)$")


def _safe_color(value: str | None, default: str) -> str:
    value = (value or "").strip()
    return value if _COLOR_RE.match(value) else default


def _render_headline(text: str) -> str:
    """Escape the headline, turning *word* into the italic accent (<em>)."""
    parts = text.split("*")
    out = []
    for i, part in enumerate(parts):
        esc = htmllib.escape(part)
        out.append(f"<em>{esc}</em>" if i % 2 == 1 else esc)
    return "".join(out)


def _render_landing(server_config: ServerConfig, playbooks: list[Playbook], mcp_url: str) -> str:
    name = server_config.name or "Playbooks"
    # Generic, brand-neutral fallbacks so an un-customized deploy shows the
    # deployer's own name, never another company's copy.
    eyebrow = server_config.eyebrow or "MCP Server"
    headline = server_config.headline or f"{name}, as *tools* in your chat."
    tagline = server_config.tagline or (
        f"This is the Model Context Protocol server for {name}. Add the URL "
        f"below as a connector in Claude (or any MCP client) and the playbooks "
        f"show up as tools you can run right inside your chat.")
    footer = server_config.footer or f"© {name}"

    cards = "".join(
        '<div class="card"><div class="card-title">%s</div>'
        '<div class="card-desc">%s</div></div>'
        % (htmllib.escape(pb.title or pb.name), htmllib.escape(pb.description))
        for pb in playbooks
    ) or '<div class="card"><div class="card-desc">No playbooks configured yet.</div></div>'

    # The CTA is optional — only shown when a website_url is configured.
    if server_config.website_url:
        cta = '<a class="cta" href="%s">%s &rarr;</a>' % (
            htmllib.escape(server_config.website_url),
            htmllib.escape(server_config.cta_label or "Learn more"))
    else:
        cta = ""

    return (
        _LANDING_TEMPLATE
        .replace("__BG__", _safe_color(server_config.background, _DEFAULT_BG))
        .replace("__ACCENT__", _safe_color(server_config.accent, _DEFAULT_ACCENT))
        .replace("__NAME__", htmllib.escape(name))
        .replace("__EYEBROW__", htmllib.escape(eyebrow))
        .replace("__HEADLINE__", _render_headline(headline))
        .replace("__TAGLINE__", htmllib.escape(tagline))
        .replace("__MCP_URL__", htmllib.escape(mcp_url))
        .replace("__CARDS__", cards)
        .replace("__CTA__", cta)
        .replace("__FOOTER__", htmllib.escape(footer))
    )


def _png_dimensions(path: Path) -> str | None:
    """Read a PNG's WxH from its IHDR header (no image lib needed)."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(24)
    except OSError:
        return None
    if head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
        w = int.from_bytes(head[16:20], "big")
        h = int.from_bytes(head[20:24], "big")
        return f"{w}x{h}"
    return None


def _logo_icon_meta(path: Path) -> tuple[str | None, list[str] | None]:
    """(mimeType, sizes) for the served logo, per SEP-973 Icon fields."""
    suffix = path.suffix.lower()
    if suffix == ".svg":
        return "image/svg+xml", ["any"]
    if suffix == ".png":
        dims = _png_dimensions(path)
        return "image/png", ([dims] if dims else None)
    return mimetypes.guess_type(str(path))[0], None


def build_server(
    settings: Settings,
    server_config: ServerConfig,
    playbooks: list[Playbook],
    reader_for: Callable[[Playbook], object],
    backend: StorageBackend,
    get_principal: Callable[[], Principal],
) -> FastMCP:
    # Resolve which logo file we serve (explicit LOGO_FILE, else PNG, else SVG).
    def _resolve_logo_file() -> Path:
        explicit = os.environ.get("LOGO_FILE")
        if explicit:
            return Path(explicit)
        for candidate in ("assets/logo.png", "assets/logo.svg"):
            if Path(candidate).is_file():
                return Path(candidate)
        return Path("assets/logo.svg")

    logo_file = _resolve_logo_file()

    # Advertise the icon in serverInfo.icons (SEP-973). A relative icon_url
    # (e.g. "/logo") is resolved against this server's public URL and gets its
    # mimeType/sizes from the served logo file; an absolute URL is used as-is.
    icon_src = server_config.icon_url
    icons = None
    if icon_src:
        if icon_src.startswith("/"):
            mime, sizes = (_logo_icon_meta(logo_file)
                           if icon_src == "/logo" else (None, None))
            icon_src = settings.server_base_url.rstrip("/") + icon_src
        else:
            mime, sizes = mimetypes.guess_type(icon_src)[0], None
        icons = [Icon(src=icon_src, mimeType=mime, sizes=sizes)]

    mcp = FastMCP(
        server_config.name,
        instructions=server_config.instructions,
        website_url=server_config.website_url,
        icons=icons,
        auth=build_auth_provider(settings),
    )

    def _logo_response():
        if not logo_file.is_file():
            return Response(status_code=404)
        media = mimetypes.guess_type(str(logo_file))[0]
        if media is None and logo_file.suffix == ".svg":
            media = "image/svg+xml"
        return FileResponse(str(logo_file), media_type=media or "application/octet-stream")

    @mcp.custom_route("/logo", methods=["GET"])
    async def _logo(request):  # noqa: ANN001
        return _logo_response()

    # Many clients fetch /favicon.ico for the connector icon; serve the logo.
    @mcp.custom_route("/favicon.ico", methods=["GET"])
    async def _favicon(request):  # noqa: ANN001
        return _logo_response()

    # Wordmark (logo + name lockup) served for the landing page header.
    wordmark_file = Path(os.environ.get("WORDMARK_FILE", "assets/logo-light-full-name.svg"))

    @mcp.custom_route("/wordmark", methods=["GET"])
    async def _wordmark(request):  # noqa: ANN001
        f = wordmark_file if wordmark_file.is_file() else logo_file
        if not f.is_file():
            return Response(status_code=404)
        media = mimetypes.guess_type(str(f))[0]
        if media is None and f.suffix == ".svg":
            media = "image/svg+xml"
        return FileResponse(str(f), media_type=media or "application/octet-stream")

    # Friendly branded landing page at the base URL for human visitors.
    mcp_url = settings.server_base_url.rstrip("/") + "/mcp"

    @mcp.custom_route("/", methods=["GET"])
    async def _home(request):  # noqa: ANN001
        return HTMLResponse(_render_landing(server_config, playbooks, mcp_url))

    # Unauthenticated liveness/health check (handy for Railway + a quick "is it
    # up and what mode is it in" probe without connecting an MCP client).
    local_count = sum(1 for pb in playbooks if pb.is_local)
    remote_count = len(playbooks) - local_count
    mode = ("bundled" if remote_count == 0
            else "separate" if local_count == 0 else "mixed")

    @mcp.custom_route("/health", methods=["GET"])
    async def _health(request):  # noqa: ANN001
        return JSONResponse({
            "status": "ok",
            "playbooks": len(playbooks),
            "mode": mode,
            "mcp_url": mcp_url,
        })

    async def _on_use(pb: Playbook, path: str | None) -> None:
        event_type = "file_fetched" if path else "playbook_opened"
        p = get_principal()
        await safe_log(backend, lambda: backend.upsert_user(
            User(workos_id=p.workos_id, email=p.email, name=p.name)))
        await safe_log(backend, lambda: backend.log_event(UsageEvent(
            workos_id=p.workos_id, email=p.email, event_type=event_type,
            playbook=pb.name, path=path, ref=pb.ref)))

    for tool in build_playbook_tools(playbooks, reader_for, _on_use):
        mcp.add_tool(tool)

    # Optional access gate (OFF unless ALLOWED_EMAILS or GATE_VIA_SUPABASE is
    # set). A `public` playbook stays open even when gating is on; others are
    # limited to the allow-list (email in ALLOWED_EMAILS OR in the Supabase
    # table). Enforced via middleware so unauthorized playbooks are hidden from
    # the tool list, not just blocked on call.
    if settings.gating_enabled:
        by_name = {pb.name: pb for pb in playbooks}

        async def allowed_for(name: str) -> bool:
            pb = by_name.get(name)
            if pb is None or pb.public:
                return True
            try:
                email = get_principal().email.lower()
            except Exception:
                return False  # no valid authenticated email → deny gated tools
            if email in settings.allowed_emails:
                return True
            if settings.gate_via_supabase and await backend.is_allowed(email):
                return True
            return False

        mcp.add_middleware(GatingMiddleware(allowed_for))

    return mcp


def create_app() -> FastMCP:
    """Composition root used by the Railway entrypoint."""
    settings = load_settings(os.environ)
    # CONFIG_FILE selects which config file to load (default config.json). This is
    # how one `main` serves the bundled demo to cloners while a production deploy
    # points at its own committed config (e.g. CONFIG_FILE=amp-example-config.json).
    config_file = os.environ.get("CONFIG_FILE", "config.json")
    playbooks = load_playbooks(config_file)
    server_config = load_server_config(config_file)

    import httpx
    from supabase import create_client
    from fastmcp.server.dependencies import get_access_token

    # Bundled playbooks (no `repo`) read from disk; `repo`-backed ones need the
    # GitHub App. Only stand up the GitHub reader when a playbook actually uses
    # it — a fully-bundled server needs no GitHub App at all.
    local = LocalContents(base_dir=os.environ.get("PLAYBOOKS_BASE_DIR", "."))
    needs_github = any(not pb.is_local for pb in playbooks)
    gh = None
    if needs_github:
        if not settings.has_github_app:
            raise ConfigError(
                "A playbook has a `repo` (separate mode), which needs the "
                "GitHub App env vars: GITHUB_APP_ID, GITHUB_APP_INSTALLATION_ID, "
                "GITHUB_APP_PRIVATE_KEY. Set them, or remove `repo` to bundle "
                "the playbook in this repo instead."
            )
        api = httpx.AsyncClient(base_url="https://api.github.com")
        app_auth = GitHubAppAuth(settings.github_app_id,
                                 settings.github_app_installation_id,
                                 settings.github_app_private_key_b64, api)
        gh = GitHubContents(app_auth, api,
                            cache_ttl_seconds=settings.cache_ttl_seconds)

    def reader_for(pb: Playbook):
        return local if pb.is_local else gh

    supabase = create_client(settings.supabase_url, settings.supabase_service_key)
    backend = SupabaseBackend(supabase, allowed_emails_table=settings.allowed_emails_table)
    warn_if_supabase_unreachable(supabase)  # loud warning in logs if misconfigured

    def get_principal() -> Principal:
        token = get_access_token()
        if token is None:
            raise RuntimeError("no authenticated access token in request context")
        return principal_from_claims(token.claims)

    return build_server(settings, server_config, playbooks, reader_for,
                        backend, get_principal)


if __name__ == "__main__":
    create_app().run(transport="http", host="0.0.0.0",
                     port=int(os.environ.get("PORT", "8000")))
