import pytest
from amp_playbooks_mcp.config import Playbook, ServerConfig
from amp_playbooks_mcp.server import (
    safe_log, _render_landing, _render_headline, _safe_color,
    _DEFAULT_BG, _DEFAULT_ACCENT,
)


@pytest.mark.asyncio
async def test_safe_log_swallows_errors(capsys):
    async def boom():
        raise RuntimeError("db down")
    await safe_log(None, boom)   # must not raise
    assert "db down" in capsys.readouterr().err


# --- landing page rendering -------------------------------------------------

def test_render_headline_turns_asterisks_into_accent_em():
    assert _render_headline("give them the *system*.") == "give them the <em>system</em>."
    # no asterisks → plain escaped text
    assert _render_headline("plain headline") == "plain headline"


def test_safe_color_allows_hex_rejects_junk():
    assert _safe_color("#2b0833", _DEFAULT_BG) == "#2b0833"
    assert _safe_color("rgb(10, 20, 30)", _DEFAULT_BG) == "rgb(10, 20, 30)"
    # anything that could break out of the CSS declaration falls back
    assert _safe_color("red; } body{display:none}", _DEFAULT_BG) == _DEFAULT_BG
    assert _safe_color(None, _DEFAULT_BG) == _DEFAULT_BG


def test_render_landing_uses_configured_copy_and_theme():
    cfg = ServerConfig(
        name="Acme Playbooks", website_url="https://acme.com",
        eyebrow="Acme · MCP", headline="Ship your *process*.",
        tagline="Acme's methods as tools.", cta_label="Visit Acme",
        footer="© Acme", background="#101828", accent="#88aaff")
    pbs = [Playbook(name="p1", description="Does a thing.", path="playbooks/p1", title="One")]
    html = _render_landing(cfg, pbs, "https://acme.up.railway.app/mcp")

    assert "Acme · MCP" in html
    assert "Ship your <em>process</em>." in html        # accent word
    assert "methods as tools." in html                  # tagline (apostrophe HTML-escaped)
    assert "Visit Acme &rarr;" in html
    assert "© Acme" in html
    assert "--bg:#101828;" in html and "--accent:#88aaff;" in html
    assert "One" in html and "Does a thing." in html     # playbook card


def test_render_landing_neutral_defaults_leak_no_other_brand():
    """An un-customized server shows ITS name, never AMP's copy."""
    html = _render_landing(ServerConfig(name="Widgets Co"), [], "https://x/mcp")
    assert "Widgets Co" in html
    assert "AMP" not in html and "AI Momentum" not in html
    assert f"--bg:{_DEFAULT_BG};" in html                # falls back to default theme
    # no website_url → no CTA rendered
    assert 'class="cta"' not in html
