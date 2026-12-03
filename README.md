# AMP Playbooks MCP

An authenticated **MCP server that turns your Claude Skills ("playbooks") into a
product.** People connect it to Claude, you know who they are and see how they
use it, and they run your methodologies as tools inside their own chat —
**without ever receiving the source files or repo access.**

This repo is a reusable **"productionize your playbooks as MCP" framework**:
copy it, drop your playbooks in, deploy. The included demo playbook ("Playbook
Spotter") means you can deploy and try it before changing anything.

**Stack:** FastMCP (Python 3.11+) · WorkOS AuthKit (sign-in) · Supabase
(identity + usage) · Railway (hosting). Playbooks can live **inside this repo**
(the simple default) or be pulled from other GitHub repos.

---

## ▶️ Start here

**Fastest:** [Use this template](https://github.com/ParrotLab/amp-playbooks-mcp/generate),
open your copy in Claude Code (or Codex/Cursor), and say **"Set up my Playbooks
MCP."** The agent walks you through it — see **[ONBOARDING.md](ONBOARDING.md)**.

**Prefer to click through it yourself?** **[QUICKSTART.md](QUICKSTART.md)** —
deploy your own in ~20 minutes. No code, no GitHub App, no Python required.

The short version:
1. **Use this template** → your own private copy.
2. Create two free accounts (**Supabase**, **WorkOS**) and copy a few values.
3. **Deploy to Railway**, set those values, open `/health` to confirm it's live.
4. **Connect it in Claude** and run your playbook.

---

## Advanced setup

Reach for these only once the bundled deploy above is working:

- **[Gate access / charge for it](docs/gating.md)** — turn on an email
  allow-list (`ALLOWED_EMAILS`); the list doubles as your paywall.
- **[Connect playbooks from other repos](docs/connect-repos.md)** — the
  "separate" mode (a GitHub App, multiple repos, update without redeploying).
- **[Brand it](docs/branding.md)** — logo, connector icon, landing page.
- **[Architecture & decisions](docs/architecture.md)** · **[The product
  narrative](docs/skills-as-an-mcp-product.md)**.

---

## Development

Prefer to customize or run locally instead of deploying straight from GitHub?
First make your own copy with **"Use this template"** (above), then clone it:

```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>
```

> Opening the clone in **Claude Code**? A `CLAUDE.md` is included — just ask it
> to "help me set this up" and it'll walk you through QUICKSTART and run the
> preflight checks with you.

```bash
python3 -m venv .venv                                       # requires Python 3.11+
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest                                   # run tests

# preflight: validate config + env, print the exact WorkOS resource indicator
PYTHONPATH=src .venv/bin/python -m amp_playbooks_mcp.doctor --live

# run the server locally (needs a filled .env — see QUICKSTART)
set -a && source .env && set +a
PYTHONPATH=src .venv/bin/python -m amp_playbooks_mcp.server

docker build -t amp-playbooks-mcp .                          # build the deploy image
```

## License

See [LICENSE](LICENSE).
