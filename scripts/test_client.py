"""Local end-to-end test client for the AMP Playbooks MCP server.

Connects to the running server, performs the WorkOS Magic Auth OAuth flow
(opens a browser), lists the generated tools, and opens each playbook tool
(which exercises the GitHub App fetch). Registers as a PUBLIC OAuth client
(token_endpoint_auth_method = none), which is what AuthKit DCR needs for a
browser-based token exchange — this is the piece MCP Inspector can't set.

Run (server must already be running on :8000):
    PYTHONPATH=src .venv/bin/python scripts/test_client.py
"""

import asyncio

from fastmcp import Client
from fastmcp.client.auth import OAuth

URL = "http://localhost:8000/mcp"


async def main() -> None:
    oauth = OAuth(
        mcp_url=URL,
        client_name="AMP Playbooks Test Client",
        additional_client_metadata={"token_endpoint_auth_method": "none"},
    )
    client = Client(URL, auth=oauth)

    async with client:
        print("✅ Connected + authenticated.\n")
        tools = await client.list_tools()
        print(f"Tools ({len(tools)}):")
        for t in tools:
            desc = (t.description or "").replace("\n", " ")
            print(f"  - {t.name}: {desc[:80]}")

        for t in tools:
            if t.name == "get_playbook_file":
                continue
            print(f"\n=== Opening playbook: {t.name} ===")
            try:
                res = await client.call_tool(t.name, {})
                text = getattr(res, "data", None)
                if text is None and getattr(res, "content", None):
                    text = res.content[0].text
                print(str(text)[:800])
            except Exception as exc:
                print(f"  ⚠️  tool call failed: {exc}")


if __name__ == "__main__":
    asyncio.run(main())
