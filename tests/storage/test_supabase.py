import pytest
from amp_playbooks_mcp.storage.base import User, UsageEvent
from amp_playbooks_mcp.storage.supabase import SupabaseBackend


class _FakeTable:
    def __init__(self, log):
        self._log = log
        self._op = None
        self._payload = None

    def upsert(self, payload, on_conflict=None):
        self._op = ("upsert", on_conflict); self._payload = payload; return self

    def insert(self, payload):
        self._op = ("insert", None); self._payload = payload; return self

    def execute(self):
        self._log.append((self._op, self._payload)); return {"data": []}


class _FakeClient:
    def __init__(self):
        self.log = []
    def table(self, name):
        self.log.append(("table", name))
        return _FakeTable(self.log)


@pytest.mark.asyncio
async def test_upsert_user_uses_workos_id_conflict():
    client = _FakeClient()
    backend = SupabaseBackend(client)
    await backend.upsert_user(User(workos_id="u1", email="a@b.com", name="A"))
    ops = [e for e in client.log if e[0] != "table"]
    assert ops[0][0] == ("upsert", "workos_id")
    assert ops[0][1]["email"] == "a@b.com"


@pytest.mark.asyncio
async def test_log_event_inserts():
    client = _FakeClient()
    backend = SupabaseBackend(client)
    await backend.log_event(UsageEvent(workos_id="u1", email="a@b.com",
        event_type="playbook_opened", playbook="sales", path=None, ref="main"))
    ops = [e for e in client.log if e[0] != "table"]
    assert ops[0][0] == ("insert", None)
    assert ops[0][1]["event_type"] == "playbook_opened"
