import pytest
from amp_playbooks_mcp.config import Playbook
from amp_playbooks_mcp.github.paths import PathSafetyError
from amp_playbooks_mcp.server import fetch_playbook_file, safe_log


class _FakeGH:
    async def get_file(self, repo, path, ref):
        return f"contents of {path}"


PBS = [Playbook("sales", "d", "amp/pb", "sales", "main")]


@pytest.mark.asyncio
async def test_fetch_playbook_file_confined_to_folder():
    out = await fetch_playbook_file(_FakeGH(), PBS, "sales", "templates/a.md")
    assert out == "contents of sales/templates/a.md"


@pytest.mark.asyncio
async def test_fetch_playbook_file_rejects_escape():
    with pytest.raises(PathSafetyError):
        await fetch_playbook_file(_FakeGH(), PBS, "sales", "../secrets.md")


@pytest.mark.asyncio
async def test_fetch_unknown_playbook_raises():
    # only playbooks configured in the catalog are reachable
    with pytest.raises(ValueError):
        await fetch_playbook_file(_FakeGH(), PBS, "ghost", "SKILL.md")


@pytest.mark.asyncio
async def test_fetch_cannot_reach_sibling_playbook_folder():
    with pytest.raises(PathSafetyError):
        await fetch_playbook_file(_FakeGH(), PBS, "sales", "../support/SKILL.md")


@pytest.mark.asyncio
async def test_fetch_cannot_reach_repo_internals():
    with pytest.raises(PathSafetyError):
        await fetch_playbook_file(
            _FakeGH(), PBS, "sales", "../../.github/workflows/deploy.yml")


@pytest.mark.asyncio
async def test_fetch_valid_nested_file_uses_configured_repo_and_folder():
    # repo is never taken from user input; path stays under the playbook folder
    captured = {}

    class _GH:
        async def get_file(self, repo, path, ref):
            captured.update(repo=repo, path=path, ref=ref)
            return "ok"

    await fetch_playbook_file(_GH(), PBS, "sales", "references/deep/notes.md")
    assert captured == {
        "repo": "amp/pb", "path": "sales/references/deep/notes.md", "ref": "main"
    }


@pytest.mark.asyncio
async def test_safe_log_swallows_errors(capsys):
    async def boom():
        raise RuntimeError("db down")
    await safe_log(None, boom)   # must not raise
    assert "db down" in capsys.readouterr().err
