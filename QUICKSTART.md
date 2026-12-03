# Quickstart — deploy your playbooks MCP

This is the simplest path: your playbooks live **inside this repo** (already set
up — the repo ships with one ready to go), and you deploy one server. **No
GitHub App, no code, no Python required.** About 20 minutes; free to try, ~$5/mo to host.

You'll touch three services:

| Service | Why | Cost |
|---|---|---|
| **Supabase** | Remembers who connected | Free (free projects pause when idle) |
| **WorkOS** | Sign-in + each user's email | Free (Staging; free under 1M users) |
| **Railway** | Hosts your server on a public URL | ~$5/mo (Hobby) |

> **Bottom line on cost:** trying it out is free. The one thing you pay to keep it
> hosted is **Railway (~$5/mo)**. WorkOS stays free under 1M monthly users (its
> Production environment asks for a card to unlock, but doesn't charge under that
> limit).

> Want playbooks to live in a *separate* repo, or to connect several? That's the
> advanced "separate" mode — do the bundled path first, then see
> [`docs/connect-repos.md`](docs/connect-repos.md).

---

## 1. Make your own copy

At the top of this repo's GitHub page, click **“Use this template” → Create a new
repository**, then on the *Create a new repository* page:

- **Owner** — pick yourself (a personal account is fine) or an org you belong to.
- **Repository name** — anything you like (e.g. `my-playbooks-mcp`).
- **Include all branches** — leave this **Off**. You only want `main`.
- **Visibility** — Public or Private both work; your call.
- Ignore the optional *“Jumpstart with Copilot”* section.
- Click **Create repository**.

You now own a copy you can deploy and edit.

*The copy already includes a demo playbook (“Playbook Spotter”), so you can
deploy and try it as-is before adding your own. To swap in your own later, see
[Add your own playbooks](#7-add-your-own-playbooks-optional).*

## 2. Supabase (2 min)

1. Create a project at [supabase.com](https://supabase.com) — name it clearly. The **Free** plan is enough. (Free projects pause after ~a week of no activity and resume on the next request.)
2. Open **SQL Editor → New query**, paste the contents of [`supabase/schema.sql`](supabase/schema.sql), and **Run**.
3. Copy two values for later:
   - **Project URL** (Project Settings → API) → your `SUPABASE_URL`
   - A **Secret key** (`sb_secret_…`, under Project Settings → **API Keys → Secret keys**) → your `SUPABASE_SERVICE_KEY`. The default secret key works; keep it private. *(A legacy `service_role` key also works if that's what you see.)*

## 3. WorkOS (5 min)

1. Create a free account at [workos.com](https://workos.com) (sign up with email). If you don't already have a **project**, create one and name it after your MCP. **Pick your environment** (top-left switcher):
   - **Just testing / using it yourself?** → **Staging** — free, no card.
   - **Setting it up for real clients now?** → **Production** — asks for a card to unlock, but free under 1M monthly users.

   Both run the whole flow. Staging and Production are **separate**, so copy *every* WorkOS value below (domain, Client ID, resource indicator) from the **same** environment. *(You can start in Staging and move to Production later — you'd redo these WorkOS steps there and swap the env vars.)*
2. **Authentication → Methods → Magic Auth → Enable.** (A 6-digit email code — nothing else to configure.)
3. Copy two values:
   - **AuthKit domain:** left sidebar → **Domains** (under *Developer*) → scroll to the **AuthKit** section → copy the domain shown (e.g. `your-name-24.authkit.app`). Put `https://` in front → that's `WORKOS_AUTHKIT_DOMAIN`. *(Ignore the "$99/mo custom domains" banner — you're using the free default domain.)*
   - **Client ID:** left sidebar → **API Keys** → copy the value starting with `client_` → `WORKOS_CLIENT_ID`. It's shown right there — **you don't create a key**. (The `sk_…` secret key on that page is NOT used — don't copy it.)
4. **Connect → Configuration → MCP Auth → Enable.** In the dialog, **check both** registration mechanisms — **Dynamic Client Registration** (how Claude registers itself) and **Client ID Metadata Document** — then **Save changes**.
5. **Authentication → Features → scroll to JWT template → Manage.** Paste this and **Save**:
   ```json
   { "email": "{{ user.email }}", "name": "{{ user.name }}" }
   ```
   *What this does:* it adds the signed-in person's **email** (and name) to their session token — that's how your server knows **who** connected, so it can log usage and check your allow-list. Skip it and every call fails with `token has no email claim`. A single `name` is all the server stores, so **don't split first/last name** (Magic Auth often leaves `name` blank — that's fine).

   *(One more WorkOS step — the “resource indicator” — comes in step 5, after you have your URL.)*

## 4. Deploy to Railway (5 min)

1. [railway.com](https://railway.com) → **New Project → Deploy from GitHub repo** → pick your copy. It auto-detects the `Dockerfile`.
2. **Settings → Networking → Generate Domain.** Copy the URL (e.g. `https://your-app.up.railway.app`).
3. **Variables** → add:
   ```
   SUPABASE_URL=...            (from step 2)
   SUPABASE_SERVICE_KEY=...    (from step 2)
   WORKOS_AUTHKIT_DOMAIN=...   (from step 3)
   WORKOS_CLIENT_ID=...        (from step 3)
   SERVER_BASE_URL=https://your-app.up.railway.app      ← your Railway URL, no trailing slash
   ```
   **Do not add a `PORT` variable** — Railway sets it for you.
4. Railway redeploys. **Check it's alive:** open `https://your-app.up.railway.app/health` — you should see
   ```json
   { "status": "ok", "playbooks": 1, "mode": "bundled", "mcp_url": "https://your-app.up.railway.app/mcp" }
   ```
   Copy that **`mcp_url`** value — you need it in the next step.

> 🎉 **See it live:** open your **base URL** (just `https://your-app.up.railway.app`, no `/health`) — that's your MCP's landing page, up on the internet. It's the default demo for now; the branding and playbooks are all editable later, once everything's confirmed working.

## 5. Tell WorkOS your URL (1 min)

WorkOS → **Connect → Configuration → MCP resource indicators → Edit MCP resources** → set the
resource indicator to the **exact `mcp_url`** from the `/health` page above —
**including the `/mcp` at the end**, e.g. `https://your-app.up.railway.app/mcp`. Then **Save**.

> ⚠️ **The #1 gotcha:** WorkOS pre-fills a **"Default"** resource indicator that's
> just your **base domain** (`https://your-app.up.railway.app`, with **no `/mcp`**).
> That looks right but will **fail** — the string must match your server's resource
> *exactly*, and that ends in `/mcp`. Edit it to add `/mcp` (or add a new one).
> Get the exact value from `/health`'s `mcp_url`; don't type it by hand.
>
> A mismatch here is the top reason a connection fails — either with
> `invalid_token`, or an **"Authorization … failed"** error the moment you click
> Connect.

## 6. Connect from Claude

1. Claude Desktop → **Settings → Connectors → Add custom connector.**
2. **Remote MCP server URL:** your `mcp_url` (the `.../mcp` one).
3. Leave OAuth Client ID / Secret **blank** (Claude registers automatically).
4. **Add** → sign in with your email when prompted.
5. In a chat, **ask Claude to run your playbook** (e.g. "use Playbook Spotter") — the best test is seeing the playbook come back through your connector. Then check Supabase's `users` and `usage_events` tables: a row should land from that call. If the playbook works but the tables stay **empty**, your Supabase credentials are off — see Troubleshooting.

🎉 **That's it.** Everything below is optional.

---

## 7. Add your own playbooks (optional)

Each playbook is a folder under `playbooks/` containing a `SKILL.md`:

```
playbooks/
  my-playbook/
    SKILL.md
    references/…        (optional supporting files)
```

Then add an entry to the `playbooks` array in [`config.json`](config.json) (no
`repo` = bundled):

```json
{ "name": "my-playbook", "title": "My Playbook",
  "description": "What it does and when to use it — the AI reads this to pick it.",
  "path": "playbooks/my-playbook" }
```

Commit, push, and Railway redeploys automatically.

> **Making it your own.** `config.json` ships with the demo playbook and generic
> branding — edit it in place, or build your own config file (copy `config.json`,
> swap in your `server` branding + `playbooks`) and point Railway at it with a
> **`CONFIG_FILE=your-config.json`** variable. The default is `config.json` when
> `CONFIG_FILE` is unset. [`amp-example-config.json`](amp-example-config.json) is
> a real worked example (AMP's own, in "separate" mode).

## 8. More

- **Gate access / charge for it** → [`docs/gating.md`](docs/gating.md)
- **Pull playbooks from other repos** (the “separate” mode, multiple repos) → [`docs/connect-repos.md`](docs/connect-repos.md)
- **Brand it** (logo + landing page, *and* the WorkOS sign-in screen) → [`docs/branding.md`](docs/branding.md)
- **How it all works** → [`docs/architecture.md`](docs/architecture.md)

## Troubleshooting

| Symptom | Fix |
|---|---|
| **"Authorization … failed"** when you click Connect, or login fails with **`invalid_token`** | The WorkOS resource indicator must exactly equal your `mcp_url` (step 5) — **including `/mcp`**. WorkOS's "Default" is the base domain with no `/mcp`; edit it to the full `/health` value, Save, then remove + re-add the connector. |
| **`token has no email claim`** | Add the WorkOS JWT template (step 3, Authentication → Features → JWT template), then reconnect for a fresh token. |
| Railway **502 “failed to respond”** | You set a `PORT` variable — remove it; Railway injects the port. |
| Claude shows the **wrong icon** | **Remove and re-add** the connector (a plain reconnect keeps the old cache). |
| `/health` shows **`"playbooks": 0`** or a missing one | Check `config.json` and that each bundled `path` folder has a `SKILL.md`. |
| Playbook works but **`users`/`usage_events` stay empty** | Your `SUPABASE_URL` or `SUPABASE_SERVICE_KEY` is wrong or from a *different* project (logging fails silently so playbooks still work). Confirm both are from the same project; check Railway logs for `[usage-log] failed` or `⚠️ [startup] Cannot reach Supabase`; fix and redeploy. |

> Running locally and want a one-shot check? `PYTHONPATH=src python -m amp_playbooks_mcp.doctor --live` validates everything and prints the exact resource-indicator string. (Needs Python 3.11+; not required for the deploy path above.)
