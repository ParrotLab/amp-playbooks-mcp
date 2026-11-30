from __future__ import annotations

import asyncio
from typing import Any

from .base import StorageBackend, UsageEvent, User


class SupabaseBackend(StorageBackend):
    """StorageBackend backed by Supabase (Postgres).

    The supabase-py client is synchronous; calls are run in a thread so they
    don't block the event loop.
    """

    def __init__(self, client: Any, allowed_emails_table: str = "allowed_emails") -> None:
        self._client = client
        self._allowed_table = allowed_emails_table

    async def upsert_user(self, user: User) -> None:
        def _op() -> None:
            self._client.table("users").upsert(
                {"workos_id": user.workos_id, "email": user.email,
                 "name": user.name, "last_seen": "now()"},
                on_conflict="workos_id",
            ).execute()
        await asyncio.to_thread(_op)

    async def log_event(self, event: UsageEvent) -> None:
        def _op() -> None:
            self._client.table("usage_events").insert({
                "workos_id": event.workos_id, "email": event.email,
                "event_type": event.event_type, "playbook": event.playbook,
                "path": event.path, "ref": event.ref,
            }).execute()
        await asyncio.to_thread(_op)

    async def is_allowed(self, email: str) -> bool:
        def _op() -> bool:
            res = (self._client.table(self._allowed_table)
                   .select("email").eq("email", email.lower()).limit(1).execute())
            data = getattr(res, "data", None)
            if data is None and isinstance(res, dict):
                data = res.get("data")
            return bool(data)
        return await asyncio.to_thread(_op)
