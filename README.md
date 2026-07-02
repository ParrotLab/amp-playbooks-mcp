# amp-playbooks-mcp

An authenticated MCP server that exposes AMP's private, GitHub-versioned
playbooks (Claude Skills) as tools — identifying each learner and logging usage,
without ever handing over the source files. All company-specific values live in
`playbooks.json` + env vars, so the code is reusable as a "productionize skills
as MCP" framework.

**Stack:** FastMCP (Python 3.11+, dev/prod on 3.13) · WorkOS AuthKit (OAuth) ·
GitHub App (playbook source) · Supabase (identity + usage) · Railway (hosting).

## Quickstart

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest

# run the server locally
PYTHONPATH=src .venv/bin/python -m amp_playbooks_mcp.server
```

Copy `.env.example` to `.env` and fill in the WorkOS, GitHub App, and Supabase
values first. Deploy via the included `Dockerfile` / `railway.toml`.

## Docs

See **[docs/skills-as-an-mcp-product.md](docs/skills-as-an-mcp-product.md)** for
the architecture, every design decision with reasoning, a do-it-yourself setup
guide, and the gating seam for turning this into a paid product.

Design spec and implementation plan live under `docs/superpowers/`.
