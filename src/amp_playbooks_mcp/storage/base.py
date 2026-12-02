from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class User:
    workos_id: str
    email: str
    name: str | None


@dataclass(frozen=True)
class UsageEvent:
    workos_id: str
    email: str
    event_type: str          # "playbook_opened" | "file_fetched"
    playbook: str
    path: str | None
    ref: str


class StorageBackend(Protocol):
    async def upsert_user(self, user: User) -> None: ...
    async def log_event(self, event: UsageEvent) -> None: ...
    async def is_allowed(self, email: str) -> bool:
        """True if `email` is on the database-managed access list.

        Only consulted when GATE_VIA_SUPABASE is enabled.
        """
        ...
