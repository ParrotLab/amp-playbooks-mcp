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

### Step 0 — make sure they have the right accounts (right tiers)

**Don't assume they have these.** For each service, **ask whether they already
have an account; if not, walk them through signing up** — give the link, tell
them what to click and which plan to pick, and wait until that account is in hand
before moving on. Do them one at a time:
- **Supabase** ([supabase.com](https://supabase.com)) — sign up, then create a
  project on the **Free** plan (one free project is plenty). Stores who connected
  + usage.
- **WorkOS** ([workos.com](https://workos.com)) — sign up; free, and AuthKit
  needs no credit card. Handles sign-in.
- **Railway** ([railway.com](https://railway.com)) — sign up. Hosting is **not
  free**: a persistent deploy needs the **Hobby** plan (~$5/mo; the trial credit
  can get them started). Say this up front so the "all free" framing doesn't
  surprise them later.

### Supabase tables — connect the connector and build them for the user

The database needs three tables. Smoothest path: have them connect the
**Supabase connector** in their Claude app — same place they added GitHub
(**Plugins / Connectors → Supabase → authenticate** to the Supabase org that
owns their project). Once connected, **you** create the tables by applying
`supabase/schema.sql` as a migration, then verify `users`, `usage_events`, and
`allowed_emails` exist.
- **No connector, or they'd rather not?** Give them the manual paste steps:
  1. In Supabase, open **SQL Editor → New query**.
  2. Paste the full contents of [`supabase/schema.sql`](supabase/schema.sql)
     (open the file and copy it, or paste it in for them).
  3. Click **Run** — it should report success.
  4. Confirm under **Table Editor** that `users`, `usage_events`, and
     `allowed_emails` now exist.
- Either way, the **`service_role` key** and **project URL** are copied from the
  Supabase dashboard (**Project Settings → API**) — the connector does not expose
  the secret key, so that part is always manual.

### Walk each dashboard, one step at a time

- **WorkOS** — create the AuthKit application and set *every* required piece:
  switch to the **Production** environment, enable **Magic Auth**, copy the
  **AuthKit domain** + **Client ID**, enable **MCP Auth**, add the **JWT
  template** (`{ "email": "{{ user.email }}", "name": "{{ user.name }}" }`), and —
  once they have their Railway URL — set the **MCP resource indicator** to the
  exact `mcp_url`. Generate the JWT JSON and the resource-indicator string for
  them to paste; don't make them hand-type these.
- **Railway** — deploy from their GitHub repo, generate a domain, and set the env
  vars (`SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `WORKOS_AUTHKIT_DOMAIN`,
  `WORKOS_CLIENT_ID`, `SERVER_BASE_URL`). Remind them **not** to set `PORT`.
- **Offer, don't assume:** you *can* drive these dashboards with browser
  automation if they want it hands-off — but confirm first; it touches their live
  accounts.
- Finish with `doctor --live` to validate the whole config before they connect
  from Claude.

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
