import pytest
from amp_playbooks_mcp.config import Playbook
from amp_playbooks_mcp.catalog import open_playbook, build_playbook_tools


class _FakeGH:
    async def get_file(self, repo, path, ref):
        assert path == "sales/SKILL.md"
        return "# Sales body"
    async def list_tree(self, repo, path, ref):
        return ["SKILL.md", "references/guide.md", "templates/cold-email.md"]


@pytest.mark.asyncio
async def test_open_playbook_includes_body_and_full_nested_listing():
    pb = Playbook("sales", "desc", "amp/pb", "sales", "main")
    out = await open_playbook(_FakeGH(), pb)
    assert "# Sales body" in out
    # nested files (not just the top level) are listed
    assert "references/guide.md" in out
    assert "templates/cold-email.md" in out
    # SKILL.md is the body, not repeated in the file list
    assert "- SKILL.md" not in out


def test_build_tools_one_per_playbook():
    pbs = [Playbook("sales", "Sell.", "amp/pb", "sales", "main"),
           Playbook("support", "Help.", "amp/pb", "support", "main")]
    async def _noop(pb): ...
    tools = build_playbook_tools(pbs, _FakeGH(), _noop)
    names = sorted(t.name for t in tools)
    assert names == ["sales", "support"]
    sales = next(t for t in tools if t.name == "sales")
    assert sales.description == "Sell."
