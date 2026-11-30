import pytest
from amp_playbooks_mcp.server import GatingMiddleware


class _Tool:
    def __init__(self, name): self.name = name


class _Msg:
    def __init__(self, name): self.name = name


class _Ctx:
    def __init__(self, message=None): self.message = message


@pytest.mark.asyncio
async def test_list_tools_hides_unauthorized_playbooks():
    allowed = {"public-pb", "paid-pb"}
    async def allowed_for(name): return name in allowed
    mw = GatingMiddleware(allowed_for)

    tools = [_Tool("public-pb"), _Tool("secret-pb"), _Tool("paid-pb")]
    async def call_next(ctx): return tools

    out = await mw.on_list_tools(_Ctx(), call_next)
    assert [t.name for t in out] == ["public-pb", "paid-pb"]  # secret-pb hidden


@pytest.mark.asyncio
async def test_call_tool_allows_authorized_and_denies_others():
    async def allowed_for(name): return name == "ok-pb"
    mw = GatingMiddleware(allowed_for)
    async def call_next(ctx): return "RESULT"

    assert await mw.on_call_tool(_Ctx(_Msg("ok-pb")), call_next) == "RESULT"
    with pytest.raises(PermissionError):
        await mw.on_call_tool(_Ctx(_Msg("secret-pb")), call_next)
