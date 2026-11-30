from __future__ import annotations

from typing import Annotated, Awaitable, Callable

from fastmcp.tools import Tool
from mcp.types import ToolAnnotations
from pydantic import Field

from .config import Playbook
from .github.paths import resolve_playbook_path

# Playbook tools only read GitHub content — never mutate. readOnlyHint groups
# them under "Read-only tools" in clients; openWorldHint reflects the external
# GitHub fetch.
_READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=True)

_PATH_DESC = (
    "Optional. Relative path to a file within this playbook — one of the paths "
    "listed when the playbook is called with no path (e.g. 'references/guide.md'). "
    "Omit to load the playbook overview and its file list."
)


async def open_playbook(reader, pb: Playbook) -> str:
    body = await reader.get_file(pb.repo, f"{pb.path}/SKILL.md", pb.ref)
    entries = await reader.list_tree(pb.repo, pb.path, pb.ref)
    # SKILL.md is already returned above as the body; list the rest.
    files = [name for name in entries if name != "SKILL.md"]
    listing = "\n".join(f"- {name}" for name in files) or "(no additional files)"
    return (
        f"{body}\n\n"
        f"---\n"
        f"Files in this playbook (call this playbook again with a `path` from the "
        f"list below to load that file):\n{listing}"
    )


async def fetch_playbook_file(reader, pb: Playbook, path: str) -> str:
    """Fetch a single file from within a playbook's own folder.

    `resolve_playbook_path` confines `path` to `pb.path`; the repo and ref are
    always the playbook's configured `pb.repo`/`pb.ref` (never from user input),
    so a tool can only ever read files inside its own playbook folder.
    """
    full = resolve_playbook_path(pb.path, path)  # raises PathSafetyError on escape
    return await reader.get_file(pb.repo, full, pb.ref)


async def run_playbook_tool(
    reader,
    pb: Playbook,
    path: str,
    on_use: Callable[[Playbook, str | None], Awaitable[None]],
) -> str:
    """One playbook tool: no path -> overview; a path -> that file.

    Access gating (who may list/call which playbook) is enforced upstream by
    the server's GatingMiddleware, not here.
    """
    if path and path.strip():
        content = await fetch_playbook_file(reader, pb, path)
        await on_use(pb, path)
        return content
    overview = await open_playbook(reader, pb)
    await on_use(pb, None)
    return overview


def build_playbook_tools(
    playbooks: list[Playbook],
    reader_for: Callable[[Playbook], object],
    on_use: Callable[[Playbook, str | None], Awaitable[None]],
) -> list[Tool]:
    """Build one MCP tool per playbook.

    `reader_for(pb)` returns the content reader for that playbook — a local
    file reader for bundled playbooks, or the GitHub reader for `repo`-backed
    ones. Resolving per playbook is what lets one server mix both modes.
    """
    tools: list[Tool] = []
    for pb in playbooks:
        def _make(pb: Playbook):
            reader = reader_for(pb)
            async def _tool(
                path: Annotated[str, Field(description=_PATH_DESC)] = "",
            ) -> str:
                return await run_playbook_tool(reader, pb, path, on_use)
            return _tool
        fn = _make(pb)
        tools.append(Tool.from_function(
            fn, name=pb.name, title=pb.title, description=pb.description,
            annotations=_READ_ONLY))
    return tools
