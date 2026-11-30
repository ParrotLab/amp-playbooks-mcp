import json
from amp_playbooks_mcp.doctor import run_checks

_ENV = {
    "WORKOS_AUTHKIT_DOMAIN": "https://x.authkit.app",
    "WORKOS_CLIENT_ID": "client_123",
    "SUPABASE_URL": "https://x.supabase.co",
    "SUPABASE_SERVICE_KEY": "svc",
    "SERVER_BASE_URL": "https://amp.up.railway.app",
}


def _write_pb(tmp_path, entries):
    (tmp_path / "playbooks.json").write_text(json.dumps({"playbooks": entries}))


def _by_name(checks, name):
    return next(c for c in checks if c.name == name)


def test_bundled_only_passes_without_github(tmp_path):
    _write_pb(tmp_path, [{"name": "spotter", "description": "Spot.",
                          "path": "playbooks/spotter"}])
    (tmp_path / "playbooks" / "spotter").mkdir(parents=True)
    (tmp_path / "playbooks" / "spotter" / "SKILL.md").write_text("# Spotter")
    env = {**_ENV, "PLAYBOOKS_FILE": str(tmp_path / "playbooks.json")}

    checks = run_checks(env, base_dir=str(tmp_path))
    assert all(c.status != "fail" for c in checks)
    assert "not needed" in _by_name(checks, "GitHub App").detail
    # the exact resource indicator is surfaced
    assert "https://amp.up.railway.app/mcp" in _by_name(checks, "resource indicator").detail


def test_missing_bundled_skill_fails(tmp_path):
    _write_pb(tmp_path, [{"name": "spotter", "description": "Spot.",
                          "path": "playbooks/spotter"}])
    env = {**_ENV, "PLAYBOOKS_FILE": str(tmp_path / "playbooks.json")}
    checks = run_checks(env, base_dir=str(tmp_path))
    assert _by_name(checks, "playbook:spotter").status == "fail"


def test_separate_playbook_without_github_app_fails(tmp_path):
    _write_pb(tmp_path, [{"name": "sales", "description": "Sell.",
                          "path": "sales", "repo": "amp/pb"}])
    env = {**_ENV, "PLAYBOOKS_FILE": str(tmp_path / "playbooks.json")}
    checks = run_checks(env, base_dir=str(tmp_path))
    assert _by_name(checks, "GitHub App").status == "fail"


def test_localhost_base_url_warns_on_resource_indicator(tmp_path):
    _write_pb(tmp_path, [{"name": "spotter", "description": "Spot.",
                          "path": "playbooks/spotter"}])
    (tmp_path / "playbooks" / "spotter").mkdir(parents=True)
    (tmp_path / "playbooks" / "spotter" / "SKILL.md").write_text("# Spotter")
    env = {k: v for k, v in _ENV.items() if k != "SERVER_BASE_URL"}
    env["PLAYBOOKS_FILE"] = str(tmp_path / "playbooks.json")
    checks = run_checks(env, base_dir=str(tmp_path))
    ri = _by_name(checks, "resource indicator")
    assert ri.status == "warn"
    assert "http://localhost:8000/mcp" in ri.detail
