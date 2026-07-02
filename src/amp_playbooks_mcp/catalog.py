from __future__ import annotations

from typing import Awaitable, Callable

from fastmcp.tools import Tool

from .config import Playbook


async def open_playbook(gh, pb: Playbook) -> str:
    body = await gh.get_file(pb.repo, f"{pb.path}/SKILL.md", pb.ref)
    entries = await gh.list_tree(pb.repo, pb.path, pb.ref)
    # SKILL.md is already returned above as the body; list the rest.
    files = [name for name in entries if name != "SKILL.md"]
    listing = "\n".join(f"- {name}" for name in files) or "(no additional files)"
    return (
        f"{body}\n\n"
        f"---\n"
        f"Files in this playbook (call get_playbook_file with "
        f"playbook='{pb.name}' and the exact path listed below):\n{listing}"
    )


def build_playbook_tools(
    playbooks: list[Playbook],
    gh,
    on_open: Callable[[Playbook], Awaitable[None]],
) -> list[Tool]:
    tools: list[Tool] = []
    for pb in playbooks:
        def _make(pb: Playbook):
            async def _tool() -> str:
                result = await open_playbook(gh, pb)
                await on_open(pb)
                return result
            return _tool
        fn = _make(pb)
        tools.append(Tool.from_function(
            fn, name=pb.name, title=pb.title, description=pb.description))
    return tools
