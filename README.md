# AMP Playbooks MCP

An authenticated **MCP server that turns private, GitHub-versioned Claude Skills
("playbooks") into a product.** Learners connect it to Claude, you identify who
they are and log their usage, and they run your methodologies as tools inside
their chat — **without ever receiving the source files or repo access.**

Everything company-specific lives in `playbooks.json` + environment variables,
so this repo doubles as a reusable **"productionize skills as MCP" framework**:
fork it, edit the config, bring your own accounts, deploy.

**Stack:** FastMCP (Python 3.11+, tested on 3.13) · WorkOS AuthKit (OAuth) ·
GitHub App (playbook source) · Supabase (identity + usage) · Railway (hosting).

- **Want the "why"?** See [`docs/architecture.md`](docs/architecture.md) for the
  tech-stack and build decisions, and
  [`docs/skills-as-an-mcp-product.md`](docs/skills-as-an-mcp-product.md) for the
  product narrative + gating seam.
- **Want to run it?** Follow the guide below.

---

## What you'll set up

Five accounts/services, each free to start:

| Service | Purpose | Cost |
|---|---|---|
| **GitHub App** | Reads your playbook files from private repos | Free |
| **WorkOS AuthKit** | OAuth login → captures each user's email | Free tier |
| **Supabase** | Stores users + usage events | Free tier |
| **Railway** (or any host) | Runs the server on a public HTTPS URL | ~$5/mo |
| **Python 3.11+** | Local dev + tests | Free |

Total setup time: ~30–45 minutes.

---

## Table of contents

1. [Get the code running (no accounts needed)](#1-get-the-code-running)
2. [Configure your playbooks](#2-configure-your-playbooks)
3. [Create a GitHub App](#3-create-a-github-app)
4. [Set up WorkOS AuthKit](#4-set-up-workos-authkit)
5. [Set up Supabase](#5-set-up-supabase)
6. [Fill in `.env`](#6-fill-in-env)
7. [Run and test locally](#7-run-and-test-locally)
8. [Deploy to Railway](#8-deploy-to-railway)
9. [Connect from Claude Desktop](#9-connect-from-claude-desktop)
10. [Brand it (optional)](#10-brand-it-optional)
11. [Troubleshooting](#troubleshooting)

---

## 1. Get the code running

Confirm the code works *before* touching any external service — the full test
suite runs with zero configuration.

```bash
git clone https://github.com/<your-org>/amp-playbooks-mcp.git
cd amp-playbooks-mcp

# Use a real Python 3.11+ (3.13 recommended). On macOS with Homebrew:
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt

# Run the tests — should be all green
.venv/bin/python -m pytest
```

You should see `40 passed` (or more). If so, the code is healthy and the rest is
configuration.

> **Not using Homebrew Python?** Any Python ≥ 3.11 works — just make sure it's
> not a conda base env if that causes issues; `python3.13 -m venv .venv` pins a
> clean interpreter.

---

## 2. Configure your playbooks

`playbooks.json` is the one file you'll edit most. It has an optional `server`
block (branding) and a `playbooks` array (one entry per skill you want to
expose):

```json
{
  "server": {
    "name": "AMP Playbooks",
    "instructions": "Short description shown to the AI about what these tools are.",
    "website_url": "https://runonamp.com",
    "icon_url": "/logo"
  },
  "playbooks": [
    {
      "name": "drafting-pb-playbook",
      "title": "Drafting Playbook",
      "description": "Use when the user wants to create a new skill/playbook...",
      "repo": "your-org/your-playbooks-repo",
      "path": ".claude/skills/drafting-pb-playbook",
      "ref": "main"
    }
  ]
}
```

Per-playbook fields:

| Field | Required | Meaning |
|---|---|---|
| `name` | ✅ | Tool name (must be unique; kebab-case recommended) |
| `title` | — | Human-friendly display name in clients (e.g. "Drafting Playbook") |
| `description` | ✅ | What the AI reads to decide when to use it — write this well |
| `repo` | ✅ | `owner/repo` where the playbook folder lives |
| `path` | ✅ | Path to the playbook **folder** in that repo (must contain `SKILL.md`) |
| `ref` | — | Branch, tag, or commit SHA (defaults to `main`) |

Each playbook folder in GitHub should contain a `SKILL.md` (the playbook body)
and any supporting files (`references/`, `templates/`, etc.). The tool returns
`SKILL.md` plus a recursive file listing; the AI can then load any listed file.

---

## 3. Create a GitHub App

A GitHub App lets the server read your private playbook repos with a short-lived,
revocable token — no personal access token tied to a human.

1. Go to **GitHub → your org → Settings → Developer settings → GitHub Apps → New GitHub App**.
2. **Name** it (e.g. "My Playbooks MCP"). Homepage URL can be anything.
3. **Uncheck** "Active" under **Webhook** (you don't need webhooks).
4. **Permissions → Repository permissions → Contents → Read-only.** That's the
   only permission needed.
5. **Where can this GitHub App be installed?** → *Only on this account.*
6. **Create GitHub App.**
7. On the app's page, note the **App ID** (near the top).
8. Scroll to **Private keys → Generate a private key.** A `.pem` file downloads.
9. **Install the app:** left sidebar → **Install App** → install on your org →
   choose the repos that hold your playbooks (or "All repositories").
10. After installing, open the installation (Org → Settings → GitHub Apps → your
    app → Configure). The URL ends in `/installations/<NUMBER>` — that number is
    your **Installation ID**.
11. **Base64-encode the private key** (the server reads it from an env var, not a
    file):
    ```bash
    base64 -i /path/to/your-app.private-key.pem | tr -d '\n'
    ```
    Copy the output — it's your `GITHUB_APP_PRIVATE_KEY`.

You now have: `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`,
`GITHUB_APP_PRIVATE_KEY`.

---

## 4. Set up WorkOS AuthKit

WorkOS handles login and gives you each user's verified email. It also supports
the OAuth features MCP clients need (Dynamic Client Registration).

1. Create a free account at [workos.com](https://workos.com), and make sure
   you're in the **Production** environment (top-left switcher) for a public
   deployment.
2. **Enable a sign-in method** — the simplest is **Magic Auth** (a 6-digit email
   code, no external OAuth app to configure):
   Dashboard → **Authentication → Methods → Magic Auth → Enable.**
   *(Google/Microsoft also work but require you to create an OAuth app with that
   provider.)*
3. Copy your **AuthKit domain** and **Client ID**:
   Dashboard → **Authentication** (or the AuthKit/Overview page). The domain
   looks like `https://your-tenant.authkit.app`.
   → `WORKOS_AUTHKIT_DOMAIN`, `WORKOS_CLIENT_ID`.
4. **Enable Dynamic Client Registration (DCR)** so MCP clients can self-register:
   Dashboard → **Connect → Configuration → MCP Auth → Enable.**
5. **Add a resource indicator** — this must match your server's MCP URL exactly,
   or tokens will be rejected:
   **Connect → Configuration → MCP resource indicators → Edit MCP resources** →
   add `http://localhost:8000/mcp` (for local testing). You'll add your Railway
   URL here too after deploying.
6. **Add `email` (and `name`) to the access token** via a JWT template — by
   default WorkOS tokens don't include email:
   Dashboard → **Authentication → Sessions → Configure JWT Template** → set the
   template to:
   ```json
   {
     "email": "{{ user.email }}",
     "name": "{{ user.name }}"
   }
   ```
   Save it. *(With Magic Auth, `name` may be empty; the server handles that and
   stores `null`. Email is always present.)*

You now have: `WORKOS_AUTHKIT_DOMAIN`, `WORKOS_CLIENT_ID`, DCR enabled, a
resource indicator, and email in the token.

---

## 5. Set up Supabase

Supabase stores who connected and what they used.

1. Create a project at [supabase.com](https://supabase.com).
2. Open **SQL Editor**, paste the contents of
   [`supabase/schema.sql`](supabase/schema.sql), and **Run.** This creates the
   `users` and `usage_events` tables with `updated_at` triggers.
3. Go to **Project Settings → API** and copy:
   - **Project URL** → `SUPABASE_URL`
   - **`service_role` key** (secret) → `SUPABASE_SERVICE_KEY`

> The server uses the service-role key, which bypasses Row Level Security — so
> the tables work without any RLS policies. Keep this key secret (server-side
> only).

---

## 6. Fill in `.env`

```bash
cp .env.example .env
```

Open `.env` and set every value from the steps above:

```bash
WORKOS_AUTHKIT_DOMAIN=https://your-tenant.authkit.app
WORKOS_CLIENT_ID=client_xxx

GITHUB_APP_ID=123456
GITHUB_APP_INSTALLATION_ID=654321
GITHUB_APP_PRIVATE_KEY=<the long base64 string>

SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=<service_role key>

# Local: http://localhost:8000 — this is YOUR server's public URL, advertised
# in the OAuth metadata clients read. Set to your Railway URL in production.
SERVER_BASE_URL=http://localhost:8000
```

`.env` is gitignored — your secrets won't be committed.

---

## 7. Run and test locally

Start the server (it reads `.env`):

```bash
set -a && source .env && set +a
PYTHONPATH=src .venv/bin/python -m amp_playbooks_mcp.server
```

You'll see the FastMCP banner and `Uvicorn running on http://0.0.0.0:8000`.

**Test the whole chain with the included client** (in a second terminal). It
does the real OAuth login, lists your tools, and opens a playbook:

```bash
PYTHONPATH=src .venv/bin/python scripts/test_client.py
```

- A browser opens → sign in via WorkOS (enter the emailed code).
- The terminal prints `✅ Connected + authenticated`, lists your tools, and
  prints the playbook's `SKILL.md` + file listing (proving the GitHub fetch
  works).

Then confirm capture in Supabase → **Table Editor** → `users` should have your
row, and `usage_events` a `playbook_opened` event.

> **Why the included client and not MCP Inspector?** Some clients (including MCP
> Inspector) register with AuthKit as a *confidential* client, which breaks the
> browser token exchange. `scripts/test_client.py` registers as a **public
> client** (`token_endpoint_auth_method: none`), which is what works. Claude
> Desktop also handles this correctly.

---

## 8. Deploy to Railway

Any container host works; Railway is the quickest.

1. Push your fork to GitHub.
2. [railway.com](https://railway.com) → **New Project → Deploy from GitHub repo**
   → pick your repo. It auto-detects the `Dockerfile` (via `railway.toml`).
3. **Generate a public domain:** service → **Settings → Networking → Generate
   Domain.** You'll get e.g. `https://your-app.up.railway.app`. Copy it.
4. **Set variables:** service → **Variables** → add everything from `.env`, with
   two changes:
   - **`SERVER_BASE_URL`** = your Railway domain (e.g.
     `https://your-app.up.railway.app`), **no trailing slash.**
   - **Do NOT set `PORT`** — Railway injects it, and the server reads it. (If the
     public domain's target port doesn't match, you'll get a 502 — see
     Troubleshooting.)
5. Railway builds and deploys. Verify: open
   `https://your-app.up.railway.app/` — you should see the branded landing page,
   and `.../mcp` should return `401` (auth enforced, which is correct).
6. **Add the production resource indicator in WorkOS:**
   Connect → Configuration → MCP resource indicators → **add**
   `https://your-app.up.railway.app/mcp`.

---

## 9. Connect from Claude Desktop

1. Claude Desktop → **Settings → Connectors → Add custom connector.**
2. **Name:** anything (e.g. "AMP Playbooks").
3. **Remote MCP server URL:** `https://your-app.up.railway.app/mcp`
   *(Claude requires HTTPS — this is why you deploy rather than use localhost.)*
4. **Advanced settings → OAuth Client ID / Secret:** leave **both blank** (Claude
   registers automatically).
5. **Add** → sign in through WorkOS when prompted.
6. In a chat, ask Claude to use one of your playbooks. It'll call the tool, fetch
   from GitHub, and log the usage — check Supabase to see the rows land.

---

## 10. Brand it (optional)

Everything visual is served by the app and configured in `playbooks.json` +
`assets/`:

- **Logo / connector icon:** replace `assets/logo.png` (square PNG recommended).
  Served at `/logo` and `/favicon.ico`, and advertised in the MCP
  `serverInfo.icons`. Referenced via `server.icon_url: "/logo"`.
- **Landing-page wordmark:** replace `assets/logo-light-full-name.svg` (or set
  `WORDMARK_FILE`). Served at `/wordmark`.
- **Landing page copy + link:** edit `server.name`, `server.instructions`, and
  `server.website_url` in `playbooks.json`. The playbook list on the page is
  generated automatically.

After changing branding, redeploy, then in Claude Desktop **remove and re-add**
the connector so it re-fetches the icon and tool list.

---

## Troubleshooting

Real issues you may hit, and the fix (these are the ones we hit building it):

| Symptom | Cause | Fix |
|---|---|---|
| Client shows **`invalid_token`** after login | Token audience doesn't match the server | Add your server's exact `/mcp` URL as a **WorkOS resource indicator** (step 4.5 / 8.6). The audience must equal `SERVER_BASE_URL + /mcp`. |
| Browser OAuth: **"TypeError: Failed to fetch"** | MCP client registered as a *confidential* DCR client | Use a client that registers as **public** (`token_endpoint_auth_method: none`) — `scripts/test_client.py` and Claude Desktop do this. MCP Inspector may not. |
| Tool error: **"token has no email claim"** | WorkOS token lacks `email` | Add the **JWT template** with `{"email": "{{ user.email }}"}` (step 4.6), then reconnect for a fresh token. |
| Railway shows **502 "Application failed to respond"** | Public domain target port ≠ the port the app listens on | Check the deploy logs for `Uvicorn running on ...:<PORT>` and set the domain's target port to match. Don't set a `PORT` variable — let Railway inject it. |
| Claude connector shows the **wrong icon** | Cached favicon from a previous state | **Remove + re-add** the connector (a plain reconnect keeps the cache). The server serves the logo at `/logo`, `/favicon.ico`, and in `serverInfo.icons`. |
| Tools appear under **"Other tools"** not "Read-only" | Missing tool annotations | Already handled — playbook tools declare `readOnlyHint: true`. Re-add the connector to refresh. |
| `ConfigError: missing required environment variable` on start | A required env var is unset | Ensure all `WORKOS_*`, `GITHUB_APP_*`, `SUPABASE_*` are set (and `SERVER_BASE_URL` in production). |
| Playbook fetch returns 404 | The GitHub App can't see the repo/path | Confirm the app is **installed on that repo** with Contents:Read, and `repo`/`path` in `playbooks.json` point to a folder containing `SKILL.md`. |

---

## Development

```bash
.venv/bin/python -m pytest            # run tests
PYTHONPATH=src .venv/bin/python -m amp_playbooks_mcp.server   # run server (needs .env)
docker build -t amp-playbooks-mcp .   # build the deploy image
```

Architecture and decisions are in
[`docs/architecture.md`](docs/architecture.md); the product narrative and gating
seam are in
[`docs/skills-as-an-mcp-product.md`](docs/skills-as-an-mcp-product.md).

## License

See [LICENSE](LICENSE).
