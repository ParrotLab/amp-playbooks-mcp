import pytest
from amp_playbooks_mcp.server import safe_log


@pytest.mark.asyncio
async def test_safe_log_swallows_errors(capsys):
    async def boom():
        raise RuntimeError("db down")
    await safe_log(None, boom)   # must not raise
    assert "db down" in capsys.readouterr().err
