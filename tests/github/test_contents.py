import base64
import httpx
import pytest
from amp_playbooks_mcp.github.contents import GitHubContents


class _FakeAuth:
    async def get_installation_token(self) -> str:
        return "ghs_test"


@pytest.mark.asyncio
async def test_get_file_decodes_and_caches():
    calls = {"n": 0}
    content_b64 = base64.b64encode(b"# Playbook body").decode()

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        assert request.headers["Authorization"] == "Bearer ghs_test"
        assert request.url.params["ref"] == "main"
        return httpx.Response(200, json={"type": "file", "content": content_b64,
                                         "encoding": "base64"})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport,
                                 base_url="https://api.github.com") as client:
        gh = GitHubContents(_FakeAuth(), client, cache_ttl_seconds=60,
                            now=lambda: 100.0)
        text = await gh.get_file("amp-org/pb", "sales/SKILL.md", "main")
        assert text == "# Playbook body"
        await gh.get_file("amp-org/pb", "sales/SKILL.md", "main")  # cached
        assert calls["n"] == 1


@pytest.mark.asyncio
async def test_list_dir_returns_names():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[
            {"name": "SKILL.md", "type": "file"},
            {"name": "templates", "type": "dir"},
        ])

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport,
                                 base_url="https://api.github.com") as client:
        gh = GitHubContents(_FakeAuth(), client, now=lambda: 1.0)
        names = await gh.list_dir("amp-org/pb", "sales", "main")
        assert names == ["SKILL.md", "templates"]


@pytest.mark.asyncio
async def test_list_tree_recurses_into_subdirs():
    def handler(request: httpx.Request) -> httpx.Response:
        p = request.url.path
        if p == "/repos/amp-org/pb/contents/sales":
            return httpx.Response(200, json=[
                {"name": "SKILL.md", "type": "file"},
                {"name": "references", "type": "dir"},
            ])
        if p == "/repos/amp-org/pb/contents/sales/references":
            return httpx.Response(200, json=[
                {"name": "guide.md", "type": "file"},
                {"name": "deep", "type": "dir"},
            ])
        if p == "/repos/amp-org/pb/contents/sales/references/deep":
            return httpx.Response(200, json=[
                {"name": "notes.md", "type": "file"},
            ])
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport,
                                 base_url="https://api.github.com") as client:
        gh = GitHubContents(_FakeAuth(), client, now=lambda: 1.0)
        names = await gh.list_tree("amp-org/pb", "sales", "main")
        # entries are sorted per directory; "deep" sorts before "guide.md"
        assert names == [
            "SKILL.md",
            "references/deep/notes.md",
            "references/guide.md",
        ]
