# Working in this repo (for Claude Code)

This is a **template**: a reusable MCP server that turns Claude Skills
("playbooks") into an authenticated product. People connect it to Claude and run
your methodologies as tools, without ever receiving the source files. It ships
with one demo playbook ("Playbook Spotter") so it deploys and runs as-is.

**Stack:** FastMCP (Python 3.11+) · WorkOS AuthKit (sign-in) · Supabase (identity
+ usage) · Railway (hosting). Playbooks live **inside this repo** (bundled, the
default) or are pulled from other GitHub repos (the "separate" mode).

## If the user is setting this up for the first time

`ONBOARDING.md` tells people to open the repo and say **"Set up my Playbooks
MCP."** Treat that (or any "help me set this up" / "get this running") as the
cue to start the guided walkthrough.

Most people want the no-code deploy path. Offer to walk them through
[`QUICKSTART.md`](QUICKSTART.md) step by step — it's three web dashboards
(Supabase → WorkOS → Railway), ~20 min. Don't dump the whole file at them; take
it one numbered step at a time and wait for them to finish each.

As you go, run the preflight to catch mistakes early (it prints the exact WorkOS
resource-indicator string, the #1 cause of a broken login):

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt   # once
set -a && source .env && set +a                                           # load their filled .env
PYTHONPATH=src .venv/bin/python -m amp_playbooks_mcp.doctor --live
```

The two failure modes to watch for — surface them proactively:
- **`invalid_token`** → the WorkOS MCP resource indicator must *exactly* equal
  the server's `mcp_url` (copy it from `/health` or from `doctor`).
- **`token has no email claim`** → the WorkOS JWT template (QUICKSTART step 3)
  isn't emitting `email`; they must reconnect for a fresh token after fixing it.

### What you can automate vs. guide

- **Supabase:** if the user has the **Supabase MCP** connected, you can do the
  schema step for them — apply the contents of `supabase/schema.sql` as a
  migration, then verify the `users`, `usage_events`, and `allowed_emails`
  tables exist. Creating the project and copying the **`service_role`** key are
  dashboard-only (the MCP does not expose the secret service key) — guide those.
  If the MCP isn't connected, offer to help them connect it, or fall back to
  pasting `schema.sql` into the Supabase SQL editor.
- **WorkOS & Railway:** no API/MCP is wired here, so these are dashboard steps.
  Guide them one click at a time, read the values back, and generate the
  JWT-template JSON and the exact resource-indicator string for them to paste.
- **Offer, don't assume:** you *can* drive these dashboards with browser
  automation if the user wants a more hands-off setup — but confirm first; it
  touches their live accounts.
- Always finish with `doctor --live` to validate the whole config before they
  connect from Claude.

## If the user is customizing / developing

- **The config file:** `config.json` holds the `server` branding block + the
  `playbooks` array, and is the default loaded. To run a *different* config
  without editing `config.json`, commit another file and set `CONFIG_FILE` to it
  (e.g. `amp-example-config.json`, which is AMP's own config kept as a worked
  example). This is how one `main` serves the bundled demo to cloners while a
  production deploy points at its own config.
- **Add a playbook:** create `playbooks/<name>/SKILL.md`, then add an entry to
  [`config.json`](config.json) (no `repo` key = bundled). See QUICKSTART §7.
- **Brand/landing page, gating, separate-repo mode:** `docs/branding.md`,
  `docs/gating.md`, `docs/connect-repos.md`.
- **How it's wired:** `docs/architecture.md`. Entry point is
  `src/amp_playbooks_mcp/server.py` (`create_app`).

## Commands

```bash
.venv/bin/python -m pytest                                   # tests (all should pass)
PYTHONPATH=src .venv/bin/python -m amp_playbooks_mcp.doctor  # structural preflight
# run locally (needs a filled .env):
set -a && source .env && set +a
PYTHONPATH=src .venv/bin/python -m amp_playbooks_mcp.server  # serves /, /health, /mcp
```

## Conventions

- All company-specific values live in `config.json` + env vars; keep the
  Python generic so this stays a clean template.
- Never commit secrets. `.env` is gitignored — only `.env.example` is tracked.
- Dependencies in `requirements.txt` are pinned with the next major capped; bump
  deliberately and re-run the tests.
