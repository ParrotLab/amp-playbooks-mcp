import pytest
from amp_playbooks_mcp.local.contents import LocalContents


def _make_playbook(tmp_path):
    pb = tmp_path / "playbooks" / "spotter"
    (pb / "references").mkdir(parents=True)
    (pb / "SKILL.md").write_text("# Spotter\nbody", encoding="utf-8")
    (pb / "references" / "guide.md").write_text("guide", encoding="utf-8")
    (pb / "templates").mkdir()
    (pb / "templates" / "email.md").write_text("tmpl", encoding="utf-8")
    return tmp_path


@pytest.mark.asyncio
async def test_get_file_reads_bundled_file(tmp_path):
    base = _make_playbook(tmp_path)
    lc = LocalContents(base_dir=str(base))
    out = await lc.get_file(None, "playbooks/spotter/SKILL.md", None)
    assert "# Spotter" in out


@pytest.mark.asyncio
async def test_get_file_rejects_non_file(tmp_path):
    base = _make_playbook(tmp_path)
    lc = LocalContents(base_dir=str(base))
    with pytest.raises(ValueError):
        await lc.get_file(None, "playbooks/spotter", None)  # a directory


@pytest.mark.asyncio
async def test_list_tree_returns_nested_files_relative_and_sorted(tmp_path):
    base = _make_playbook(tmp_path)
    lc = LocalContents(base_dir=str(base))
    entries = await lc.list_tree(None, "playbooks/spotter", None)
    assert entries == ["SKILL.md", "references/guide.md", "templates/email.md"]


@pytest.mark.asyncio
async def test_list_tree_rejects_non_dir(tmp_path):
    base = _make_playbook(tmp_path)
    lc = LocalContents(base_dir=str(base))
    with pytest.raises(ValueError):
        await lc.list_tree(None, "playbooks/spotter/SKILL.md", None)


@pytest.mark.parametrize("bad", [
    "../outside.md",
    "../../etc/passwd",
    "playbooks/../../escape.md",
])
@pytest.mark.asyncio
async def test_rejects_paths_escaping_base_dir(tmp_path, bad):
    base = tmp_path / "repo"
    base.mkdir()
    (tmp_path / "outside.md").write_text("secret", encoding="utf-8")
    lc = LocalContents(base_dir=str(base))
    with pytest.raises(ValueError):
        await lc.get_file(None, bad, None)
