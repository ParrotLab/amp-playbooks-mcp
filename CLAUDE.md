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

**Set expectations before diving in.** Ask whether they already have their own
playbook(s) in mind. Either way, lay out the plan: you'll get the server fully
set up and **deployed with the included demo playbook first** — fewer moving
parts, so the first success is fast and any problem is easy to isolate — confirm
it's live and they can run it in Claude, and **then** walk them through swapping
in their own playbooks. Deploy-then-customize, not the other way around.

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
- **`invalid_token`, or "Authorization … failed" the moment they click Connect**
  → the WorkOS MCP resource indicator must *exactly* equal the server's `mcp_url`
  (copy it from `/health` or `doctor`) — **including the `/mcp` at the end.**
  ⚠️ WorkOS pre-fills a **"Default"** resource indicator that's just the **base
  domain** (no `/mcp`); it looks right but fails. Have them **Edit MCP resources**
  and set the full `…/mcp` value, Save, then remove + re-add the connector.
- **`token has no email claim`** → the WorkOS JWT template (QUICKSTART step 3)
  isn't emitting `email`; they must reconnect for a fresh token after fixing it.

### Step 0 — make sure they have the right accounts (right tiers)

**Don't assume they have these.** For each service, **ask whether they already
have an account; if not, walk them through signing up** — give the link, tell
them what to click and which plan to pick, and wait until that account is in hand
before moving on. Do them one at a time:
- **Supabase** ([supabase.com](https://supabase.com)) — sign up, then create a
  project (have them name it clearly, e.g. after their MCP). The **Free** plan is
  enough; just know free projects **pause after ~a week of no activity** and
  resume on the next request. (The "$10 compute credit" is a *paid-plan* feature,
  not a free-account bonus — don't promise it.) Stores who connected + usage.
- **WorkOS** ([workos.com](https://workos.com)) — sign up with email, then
  create/name a project. **Ask which environment they want, up front:** **Staging**
  (free, no card) if they're just testing or using it themselves; **Production**
  (asks for a card to unlock, but free under 1M monthly users) if they're setting
  it up for real clients now. Both run the whole flow; Staging and Production are
  separate, so every WorkOS value must come from the *same* one. Handles sign-in.
- **Railway** ([railway.com](https://railway.com)) — sign up. Hosting is **the
  one real cost**: a persistent deploy needs the **Hobby** plan (~$5/mo; the
  trial credit can get them started).

Frame the money honestly: **trying it out is free; the only thing you pay to keep
it hosted is Railway (~$5/mo).** WorkOS Production (for real users later) asks for
a card to unlock but is still $0 under 1M users.

### Supabase tables — ask how they want to create them

The database needs three tables. **Ask first — don't just pick:** "Want to
connect the **Supabase connector** so I can create the tables for you, or would
you rather paste a short SQL snippet yourself?" Then follow their answer:

- **If yes (connector):** help them set it up — in their Claude app, same place
  they added GitHub (**Plugins / Connectors → Supabase → authenticate** to the
  Supabase org that owns their project, then select the project). Once it's
  connected, **you** create the tables by applying `supabase/schema.sql` as a
  migration, then verify `users`, `usage_events`, and `allowed_emails` exist.
- **If no (SQL):** give them the manual paste steps:
  1. In Supabase, open **SQL Editor → New query**.
  2. Paste the full contents of [`supabase/schema.sql`](supabase/schema.sql)
     (open the file and copy it, or paste it in for them).
  3. Click **Run** — it should report success.
  4. Confirm under **Table Editor** that `users`, `usage_events`, and
     `allowed_emails` now exist.

**Then copy the key + URL** (always manual — the connector won't expose the
secret key). In the Supabase dashboard:
- **Project Settings → API Keys → Secret keys:** copy a secret key (`sb_secret_…`)
  → this is `SUPABASE_SERVICE_KEY`. The **default** secret key works; creating a
  new named one (e.g. `railway`) is tidier for rotation. Keep it private
  (server-side only). *(If they only see a legacy `service_role` JWT, that still
  works too.)*
- **Project URL** (Project Settings → API / Data API) → `SUPABASE_URL`.

### Walk each dashboard, one step at a time

- **WorkOS** — first make sure they have a **project** (WorkOS may create one at
  signup; if not, create one and name it after their MCP). Do everything in the
  environment they chose in Step 0 (**Staging** for testing, **Production** for
  real clients) and keep *every* value from that same environment. Set each piece:
  enable **Magic Auth**; copy the **AuthKit domain** from **Domains → the AuthKit
  section** (e.g. `name-24.authkit.app` — prefix it with `https://` for
  `WORKOS_AUTHKIT_DOMAIN`; ignore the "$99/mo custom domains" note, the free
  default is what they want); copy the **Client ID** (starts with `client_`) from
  **API Keys** — it's shown there, **nothing to create** (the `sk_…` secret key
  on that page is NOT used — tell them not to copy it); enable **MCP Auth** — in
  its dialog **check both** registration mechanisms (**Dynamic Client
  Registration**, which is how Claude registers itself, *and* **Client ID Metadata
  Document**) and **Save changes**; add the **JWT template** at **Authentication →
  Features → JWT template → Manage** (paste
  `{ "email": "{{ user.email }}", "name": "{{ user.name }}" }` and **Save** — this
  injects the signed-in user's email into the session token so the server can
  identify who connected; without it every call fails with `token has no email
  claim`. A single `name` is all the server stores, so no need to split
  first/last; Magic Auth often leaves `name` blank, which is fine); and — once
  they have their Railway URL — set the **MCP resource indicator** (Configuration →
  MCP resource indicators → **Edit MCP resources**) to the exact `mcp_url`,
  **including `/mcp`** — do NOT accept WorkOS's base-domain "Default", which omits
  `/mcp` and silently breaks the connection. Generate the JWT JSON and the
  resource-indicator string for them; don't make them hand-type these. *(If they started in Staging and later want
  real clients, they redo these in **Production** and swap the env vars to the
  Production values.)*
- **Railway** — deploy from their GitHub repo, generate a domain, and set the env
  vars (`SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `WORKOS_AUTHKIT_DOMAIN`,
  `WORKOS_CLIENT_ID`, `SERVER_BASE_URL`). Remind them **not** to set `PORT`.
- **See it live (a confidence beat):** after Railway deploys, have them open
  **`/health`** first — if it shows `"status":"ok"`, have them open the **base
  URL** (no `/health`) to see their **landing page up and running**. Call it out:
  "that's your MCP live on the internet." Reassure them this is the **default
  demo** for now and the branding + playbooks are **all editable** once we've
  confirmed everything works end to end.
- **Offer, don't assume:** you *can* drive these dashboards with browser
  automation if they want it hands-off — but confirm first; it touches their live
  accounts.
- Finish with `doctor --live` to validate the whole config before they connect
  from Claude.

### Verify end to end — test the plugin, then check Supabase

Once they've added the connector in their Claude app and signed in, **test it
directly** rather than just eyeballing the database: if their connector is
connected in the same Claude app you're in, **call their playbook tool through it
yourself** (run Playbook Spotter) and confirm it returns the playbook. That
proves the connector + auth work end to end. *Then* check Supabase:
- Open the `users` and `usage_events` tables — a row should have landed from your
  test call. If so, 🎉 everything works.
- **Playbook returns but Supabase stays empty?** That's the logging path, and it
  fails *silently* (logging is best-effort so it never blocks playbooks). The
  cause is almost always a wrong `SUPABASE_URL` or a `SUPABASE_SERVICE_KEY` from a
  *different* Supabase project. Confirm both are from the same project, check the
  **Railway logs** for `[usage-log] failed: …` or the `⚠️ [startup] Cannot reach
  Supabase` warning, fix the var, let it redeploy, and test again.

### After it's live — offer to add their own playbooks

Once they've connected from Claude and run the demo successfully, **proactively
offer** to help them add their own playbook(s) — this is the payoff they came
for. For each: create `playbooks/<name>/SKILL.md` (and any supporting files),
add an entry to the `playbooks` array in `config.json` (no `repo` = bundled),
commit, and Railway redeploys automatically. Walk them through their **first**
one end to end, confirm it shows up in Claude, then they can repeat for more.
(See QUICKSTART §7.) If they'd rather pull playbooks from a separate repo, that's
`docs/connect-repos.md`.

Also offer to help them **make it theirs** before they share it — both branded
surfaces (see `docs/branding.md`): their **landing page** (the `server` block in
`config.json` + the logo/wordmark in `assets/`) and the **WorkOS sign-in screen**
clients see on Connect (WorkOS dashboard → **Branding**: logo, colors, font —
set it in the same WorkOS environment they deployed with).

- **The config file:** `config.json` holds the `server` branding block + the
  `playbooks` array, and is the default loaded. To run a *different* config
  without editing `config.json`, commit another file and set `CONFIG_FILE` to it
  (e.g. `amp-example-config.json`, which is AMP's own config kept as a worked
  example). This is how one `main` serves the bundled demo to cloners while a
  production deploy points at its own config.
- **Add a playbook:** create `playbooks/<name>/SKILL.md`, then add an entry to
  [`config.json`](config.json) (no `repo` key = bundled). See QUICKSTART §7.
- **Branding** (landing page via `config.json`/`assets/` **and** the WorkOS
  sign-in screen via the WorkOS dashboard), **gating**, **separate-repo mode:**
  `docs/branding.md`, `docs/gating.md`, `docs/connect-repos.md`.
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
