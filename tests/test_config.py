import json
import pytest
from amp_playbooks_mcp.config import (
    Playbook, load_playbooks, load_settings, load_server_config, ConfigError,
)


def test_load_server_config_parses_copy_and_theme(tmp_path):
    p = tmp_path / "playbooks.json"
    p.write_text(json.dumps({
        "server": {
            "name": "Acme", "website_url": "https://acme.com",
            "eyebrow": "Acme · MCP", "headline": "Ship your *process*.",
            "tagline": "t", "cta_label": "Visit", "footer": "© Acme",
            "theme": {"background": "#101828", "accent": "#88aaff"},
        },
        "playbooks": [],
    }))
    sc = load_server_config(str(p))
    assert sc.name == "Acme"
    assert sc.headline == "Ship your *process*."
    assert sc.footer == "© Acme"
    assert sc.background == "#101828"
    assert sc.accent == "#88aaff"


def test_load_server_config_defaults_are_none_when_absent(tmp_path):
    p = tmp_path / "playbooks.json"
    p.write_text(json.dumps({"server": {"name": "Bare"}, "playbooks": []}))
    sc = load_server_config(str(p))
    assert sc.headline is None and sc.background is None and sc.accent is None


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


def test_load_playbooks_parses_public_flag(tmp_path):
    p = tmp_path / "playbooks.json"
    p.write_text(json.dumps({"playbooks": [
        {"name": "free", "description": "d", "path": "playbooks/free", "public": True},
        {"name": "paid", "description": "d", "path": "playbooks/paid"},
    ]}))
    result = load_playbooks(str(p))
    by_name = {pb.name: pb for pb in result}
    assert by_name["free"].public is True
    assert by_name["paid"].public is False  # defaults to gated


def test_load_settings_allowed_emails_table_default_and_override():
    base = {
        "WORKOS_AUTHKIT_DOMAIN": "https://x.authkit.app",
        "WORKOS_CLIENT_ID": "client_123",
        "SUPABASE_URL": "https://x.supabase.co",
        "SUPABASE_SERVICE_KEY": "svc",
    }
    assert load_settings(base).allowed_emails_table == "allowed_emails"
    s = load_settings({**base, "ALLOWED_EMAILS_TABLE": "vip_members"})
    assert s.allowed_emails_table == "vip_members"


def test_load_playbooks_allows_bundled_playbook_without_repo(tmp_path):
    """A playbook with no `repo` is a bundled/local playbook (repo is None)."""
    p = tmp_path / "playbooks.json"
    p.write_text(json.dumps({"playbooks": [
        {"name": "spotter", "description": "Spot work.",
         "path": "playbooks/spotter"}
    ]}))
    result = load_playbooks(str(p))
    assert result == [Playbook(name="spotter", description="Spot work.",
                               path="playbooks/spotter")]
    assert result[0].repo is None
    assert result[0].is_local is True


def test_load_settings_gating_off_by_default():
    env = {
        "WORKOS_AUTHKIT_DOMAIN": "https://x.authkit.app",
        "WORKOS_CLIENT_ID": "client_123",
        "SUPABASE_URL": "https://x.supabase.co",
        "SUPABASE_SERVICE_KEY": "svc",
    }
    s = load_settings(env)
    assert s.gating_enabled is False
    assert s.allowed_emails == frozenset()


def test_load_settings_parses_allowed_emails():
    env = {
        "WORKOS_AUTHKIT_DOMAIN": "https://x.authkit.app",
        "WORKOS_CLIENT_ID": "client_123",
        "SUPABASE_URL": "https://x.supabase.co",
        "SUPABASE_SERVICE_KEY": "svc",
        "ALLOWED_EMAILS": "A@x.com, b@x.com\nC@x.com",
    }
    s = load_settings(env)
    assert s.gating_enabled is True
    assert s.allowed_emails == frozenset({"a@x.com", "b@x.com", "c@x.com"})


def test_load_settings_gate_via_supabase_toggle():
    base = {
        "WORKOS_AUTHKIT_DOMAIN": "https://x.authkit.app",
        "WORKOS_CLIENT_ID": "client_123",
        "SUPABASE_URL": "https://x.supabase.co",
        "SUPABASE_SERVICE_KEY": "svc",
    }
    assert load_settings(base).gate_via_supabase is False
    s = load_settings({**base, "GATE_VIA_SUPABASE": "true"})
    assert s.gate_via_supabase is True
    # gating is enabled by the DB toggle alone, even with no ALLOWED_EMAILS
    assert s.gating_enabled is True
    assert s.allowed_emails == frozenset()


def test_load_settings_optional_github_app_absent():
    """GitHub App env vars are optional (bundled-only server needs none)."""
    env = {
        "WORKOS_AUTHKIT_DOMAIN": "https://x.authkit.app",
        "WORKOS_CLIENT_ID": "client_123",
        "SUPABASE_URL": "https://x.supabase.co",
        "SUPABASE_SERVICE_KEY": "svc",
    }
    s = load_settings(env)
    assert s.github_app_id is None
    assert s.has_github_app is False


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
    # defaults to localhost for easy local dev
    assert s.server_base_url == "http://localhost:8000"


def test_load_settings_server_base_url_override():
    env = {
        "WORKOS_AUTHKIT_DOMAIN": "https://x.authkit.app",
        "WORKOS_CLIENT_ID": "client_123",
        "GITHUB_APP_ID": "111",
        "GITHUB_APP_INSTALLATION_ID": "222",
        "GITHUB_APP_PRIVATE_KEY": "YmFzZTY0",
        "SUPABASE_URL": "https://x.supabase.co",
        "SUPABASE_SERVICE_KEY": "svc",
        "SERVER_BASE_URL": "https://amp-mcp.up.railway.app",
    }
    s = load_settings(env)
    assert s.server_base_url == "https://amp-mcp.up.railway.app"


def test_load_settings_missing_required_raises():
    with pytest.raises(ConfigError):
        load_settings({})
