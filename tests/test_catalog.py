import pytest
from amp_playbooks_mcp.config import Playbook
from amp_playbooks_mcp.catalog import (
    open_playbook, build_playbook_tools, fetch_playbook_file, run_playbook_tool,
)
from amp_playbooks_mcp.github.paths import PathSafetyError

PB = Playbook(name="sales", description="Sell.", path="sales", repo="amp/pb", ref="main")


class _FakeGH:
    """Serves an overview: SKILL.md body + a nested file tree."""
    async def get_file(self, repo, path, ref):
        return f"contents of {path}"
    async def list_tree(self, repo, path, ref):
        return ["SKILL.md", "references/guide.md", "templates/cold-email.md"]


class _CaptureGH:
    def __init__(self):
        self.calls = None
    async def get_file(self, repo, path, ref):
        self.calls = {"repo": repo, "path": path, "ref": ref}
        return f"contents of {path}"


# --- overview ---------------------------------------------------------------

@pytest.mark.asyncio
async def test_open_playbook_includes_body_and_full_nested_listing():
    out = await open_playbook(_FakeGH(), PB)
    assert "contents of sales/SKILL.md" in out          # body
    assert "references/guide.md" in out                 # nested files listed
    assert "templates/cold-email.md" in out
    assert "- SKILL.md" not in out                      # body not repeated in list


def test_build_tools_one_per_playbook_with_title():
    pbs = [Playbook(name="sales", description="Sell.", path="sales",
                    repo="amp/pb", ref="main", title="Sales"),
           Playbook(name="support", description="Help.", path="support",
                    repo="amp/pb", ref="main")]
    async def _noop(pb, path): ...
    tools = build_playbook_tools(pbs, lambda pb: _FakeGH(), _noop)
    assert sorted(t.name for t in tools) == ["sales", "support"]
    assert next(t for t in tools if t.name == "sales").title == "Sales"


def test_build_tools_routes_local_vs_github_per_playbook():
    """reader_for picks the right reader per playbook; bundled + repo-backed
    playbooks coexist in one server."""
    local_pb = Playbook(name="spotter", description="Spot.", path="playbooks/spotter")
    remote_pb = Playbook(name="sales", description="Sell.", path="sales", repo="amp/pb")
    seen = {}
    def reader_for(pb):
        seen[pb.name] = "local" if pb.is_local else "github"
        return _FakeGH()
    async def _noop(pb, path): ...
    tools = build_playbook_tools([local_pb, remote_pb], reader_for, _noop)
    assert sorted(t.name for t in tools) == ["sales", "spotter"]
    assert seen == {"spotter": "local", "sales": "github"}


# --- drill-down + path safety ----------------------------------------------

@pytest.mark.asyncio
async def test_fetch_confined_to_folder_uses_configured_repo():
    gh = _CaptureGH()
    out = await fetch_playbook_file(gh, PB, "references/guide.md")
    assert out == "contents of sales/references/guide.md"
    # repo/ref always the configured playbook's; path stays under the folder
    assert gh.calls == {"repo": "amp/pb", "path": "sales/references/guide.md", "ref": "main"}


@pytest.mark.parametrize("bad", [
    "../support/SKILL.md",                 # sibling playbook
    "../../.github/workflows/deploy.yml",  # repo internals
    "/etc/passwd",                         # absolute
    "a/b/../../../../root.md",             # deep traversal
    "..",                                  # bare parent
])
@pytest.mark.asyncio
async def test_fetch_rejects_escapes(bad):
    with pytest.raises(PathSafetyError):
        await fetch_playbook_file(_CaptureGH(), PB, bad)


# --- tool routing + usage logging ------------------------------------------

@pytest.mark.asyncio
async def test_run_tool_no_path_returns_overview_and_logs_opened():
    events = []
    async def on_use(pb, path):
        events.append((pb.name, path))
    out = await run_playbook_tool(_FakeGH(), PB, "", on_use)
    assert "contents of sales/SKILL.md" in out
    assert events == [("sales", None)]


@pytest.mark.asyncio
async def test_run_tool_with_path_returns_file_and_logs_fetched():
    events = []
    async def on_use(pb, path):
        events.append((pb.name, path))
    out = await run_playbook_tool(_CaptureGH(), PB, "references/guide.md", on_use)
    assert out == "contents of sales/references/guide.md"
    assert events == [("sales", "references/guide.md")]


@pytest.mark.asyncio
async def test_run_tool_rejecting_path_does_not_log():
    events = []
    async def on_use(pb, path):
        events.append(path)
    with pytest.raises(PathSafetyError):
        await run_playbook_tool(_CaptureGH(), PB, "../escape.md", on_use)
    assert events == []


# --- gating seam ------------------------------------------------------------

@pytest.mark.asyncio
async def test_authorize_denies_before_fetch_or_log():
    events = []
    async def on_use(pb, path):
        events.append(path)
    async def deny():
        raise PermissionError("not allowed")
    with pytest.raises(PermissionError):
        await run_playbook_tool(_FakeGH(), PB, "", on_use, authorize=deny)
    assert events == []  # denied before any content fetch or usage log


@pytest.mark.asyncio
async def test_authorize_allows_then_returns_overview():
    events = []
    async def on_use(pb, path):
        events.append((pb.name, path))
    async def allow(): ...
    out = await run_playbook_tool(_FakeGH(), PB, "", on_use, authorize=allow)
    assert "contents of sales/SKILL.md" in out
    assert events == [("sales", None)]
