from __future__ import annotations

from pathlib import Path


class LocalContents:
    """Reads playbooks bundled inside this repo — the "bundled" mode.

    Mirrors the ``GitHubContents`` interface (``get_file`` / ``list_tree``) so
    the catalog can treat local and GitHub-backed playbooks identically. The
    ``repo`` and ``ref`` arguments are accepted for a uniform signature but are
    ignored: everything is read relative to a fixed ``base_dir`` (the repo root
    inside the container). A resolved path that escapes ``base_dir`` is rejected
    — the same folder-confinement invariant ``github/paths.py`` enforces.
    """

    def __init__(self, base_dir: str = ".") -> None:
        self._base = Path(base_dir).resolve()

    def _safe(self, path: str) -> Path:
        resolved = (self._base / path).resolve()
        if resolved != self._base and self._base not in resolved.parents:
            raise ValueError(f"path escapes the base directory: {path!r}")
        return resolved

    async def get_file(self, repo: str | None, path: str, ref: str | None) -> str:
        target = self._safe(path)
        if not target.is_file():
            raise ValueError(f"{path} is not a file")
        return target.read_text(encoding="utf-8")

    async def list_tree(
        self,
        repo: str | None,
        path: str,
        ref: str | None,
        *,
        max_entries: int = 500,
    ) -> list[str]:
        """Recursively list file paths under ``path``, relative to ``path``.

        Matches ``GitHubContents.list_tree`` semantics: sorted by name at each
        level, descends directories, returns files only (dirs skipped).
        """
        root = self._safe(path)
        if not root.is_dir():
            raise ValueError(f"{path} is not a directory")

        results: list[str] = []

        def _walk(current: Path, prefix: str) -> None:
            for entry in sorted(current.iterdir(), key=lambda p: p.name):
                if len(results) >= max_entries:
                    return
                if entry.is_dir():
                    _walk(entry, f"{prefix}{entry.name}/")
                elif entry.is_file():
                    results.append(f"{prefix}{entry.name}")

        _walk(root, "")
        return results
