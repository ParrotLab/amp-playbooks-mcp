from __future__ import annotations

from pathlib import PurePosixPath


class PathSafetyError(Exception):
    """Raised when a requested path would escape the playbook's own folder."""


def resolve_playbook_path(playbook_root: str, requested: str) -> str:
    if not requested or not requested.strip():
        raise PathSafetyError("empty path")
    if requested.startswith("/"):
        raise PathSafetyError("absolute paths are not allowed")

    root = PurePosixPath(playbook_root)
    # Normalize by walking segments; reject any parent traversal.
    resolved = root
    for part in PurePosixPath(requested).parts:
        if part in ("..", "/"):
            raise PathSafetyError("path traversal is not allowed")
        if part == ".":
            continue
        resolved = resolved / part

    # Final belt-and-suspenders: resolved must be under root.
    if root != resolved and root not in resolved.parents:
        raise PathSafetyError("path escapes the playbook folder")
    return str(resolved)
