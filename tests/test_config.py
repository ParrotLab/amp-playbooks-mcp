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
