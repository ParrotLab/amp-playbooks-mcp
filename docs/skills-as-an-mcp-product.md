# Skills as an MCP Product

How AMP turns private Claude Skills ("playbooks") into an authenticated,
usage-tracked MCP server — without ever handing over the source files — and how
you can do the same.

---

## 1. The problem

In our methodology, a **playbook** is a Claude Skill: a `SKILL.md` plus supporting
files (templates, references, examples) in a folder. Skills are powerful IP.

The catch: **the only built-in way to share a skill is to share the whole skill
folder.** The moment you do, the recipient has your source — your prompts, your
structure, your hard-won process. There is no "use it without seeing it."

We wanted skills to behave like a **product**: learners *use* our playbooks
inside their own Claude sessions, we *know who they are*, we *see how the
playbooks get used* — and none of that requires giving them the files or repo
access. This server is that product, and this document is the reference for
rebuilding it.

We deliberately **do not gate access** in v1. Anyone who signs in gets the
playbooks. The point of v1 is to prove the delivery model works and to leave a
clean seam where a paywall would go (see §5).

---

## 2. Architecture

A single [FastMCP](https://gofastmcp.com) (Python) app, deployed as an always-on
Railway container, mediating between the learner's Claude client and three
external systems.

```
Learner's Claude ──MCP/OAuth──▶  FastMCP server (Railway)
                                   │
    ┌──────────────────────────────┼───────────────────────────┐
    ▼                              ▼                            ▼
WorkOS AuthKit            GitHub App (Contents)         Supabase (Postgres)
(name, email,            org repos, per-playbook ref    users, usage_events
 verified identity)      → SKILL.md + file tree         (StorageBackend iface)
```

**Modules** (each one job, clean interface — see `src/amp_playbooks_mcp/`):

| Module | Responsibility |
|---|---|
| `config.py` | Load + validate `playbooks.json` and env settings |
| `auth.py` | WorkOS `AuthKitProvider`; extract `Principal` (email, name, id) from the token |
| `github/app_auth.py` | base64 PEM → App JWT → cached installation token |
| `github/paths.py` | `resolve_playbook_path` — the folder-confinement security invariant |
| `github/contents.py` | Contents-API client + short-TTL cache (`get_file`, `list_dir`, `list_tree`) |
| `storage/base.py` | `StorageBackend` interface + `User`/`UsageEvent` |
| `storage/supabase.py` | `SupabaseBackend` (v1 implementation) |
| `catalog.py` | `playbooks.json` → one dynamically-generated MCP tool per playbook (overview + drill-in) |
| `server.py` | Wire it together; best-effort usage logging |

### Progressive disclosure (mirrors how real Skills work)

Each playbook is a **single tool** with an optional `path` argument — the same
tool loads the overview or drills into a file, exactly like invoking a Skill.

1. **Discovery (always visible, cheap):** one MCP tool per playbook, its
   description taken from `playbooks.json`. The model picks by reading
   descriptions — no content fetched yet.
2. **Overview (on demand):** calling a playbook tool **with no arguments**
   returns the full `SKILL.md` **plus a recursive listing of every file in the
   playbook folder**, so the model knows exactly what it can pull.
3. **Drill-in (deeper on demand):** calling the **same tool** with a
   `path` (e.g. `path="references/guide.md"`) returns that file — strictly
   confined to the playbook's own folder.

### Why the IP stays protected

Learners receive playbook **content through tool responses only**. They never get
repo access, git history, or the ability to browse outside a playbook's folder.
`resolve_playbook_path` rejects `../`, absolute paths, sibling folders, and other
repos — this is a tested invariant (`tests/github/test_paths.py`).

---

## 3. Every decision, with reasoning

| Decision | Choice | Why |
|---|---|---|
| Language / framework | **FastMCP (Python)** | Native language; most-adopted MCP framework; first-class auth patterns |
| Auth / identity | **WorkOS AuthKit** via `AuthKitProvider` | Dynamic-Client-Registration-capable (cleanest shareable-MCP fit); reliable name+email; easiest path to future gating |
| Data backend | **Supabase (Postgres)** behind a `StorageBackend` interface | Proper DB, no rate limits for usage logging; Airtable becomes a drop-in v2 adapter |
| Tool mapping | **One MCP tool per playbook**, with an optional `path` for drill-in | Mirrors real Skills (invoke the playbook; pass a path to go deeper); fewer tools; the playbook is bound to the tool, so there's no cross-playbook argument to validate |
| Playbook descriptions | **Hardcoded in `playbooks.json`** (v1) | Simpler startup, full editorial control; dynamic frontmatter loading is future work |
| GitHub access | **GitHub App** (org-wide, read Contents, installation tokens) | Revocable, auditable, multi-repo; clean reuse (adopters install their own App) |
| GitHub key delivery | **Base64/PEM-encoded private key in env var** | Keeps the secret in env; no key file to ship |
| Versioning | **Per-playbook `ref`** in config, default `main` | Pin to a tag for stable rollout, or track `main` for latest; per-playbook granularity |
| Deployment | **Railway** (always-on container) | No auth/dep constraints (WorkOS wired in freely), always-on (no cold starts), no lock-in. Horizon offered no WorkOS-specific advantage — the WorkOS integration is framework-level in FastMCP, so it runs identically anywhere |

### A misconception worth killing

"Stateful → don't use FastMCP" is false. FastMCP's stateless-friendliness refers
to the **MCP session** (no in-memory conversation state), not to whether the
server can persist data. Our tools make outbound calls to Supabase; persistence
lives in Supabase, not server memory. We keep FastMCP's simplicity **and**
capture identity/usage.

---

## 4. Do it yourself

Everything company-specific lives in `playbooks.json` + env vars. To stand up
your own instance:

1. **WorkOS AuthKit** — create a WorkOS account, enable AuthKit, pick the login
   methods you want (Google / Microsoft / email). Copy your **AuthKit domain**
   and **client id** → `WORKOS_AUTHKIT_DOMAIN`, `WORKOS_CLIENT_ID`. Enable
   **Dynamic Client Registration** so MCP clients can self-register (required for
   a shareable server). No client secret is needed by this server — it only
   validates tokens against WorkOS's JWKS.
2. **GitHub App** — create a GitHub App in your org with **read-only Contents**
   permission, install it on the repos holding your playbooks. Note the **App
   ID** and **Installation ID**. Generate a private key (`.pem`), then
   base64-encode it: `base64 -i app.pem | tr -d '\n'` →
   `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, `GITHUB_APP_PRIVATE_KEY`.
3. **Supabase** — create a project, run `supabase/schema.sql` in the SQL editor
   (creates `users` + `usage_events` with `updated_at` triggers). Copy the
   **project URL** and **service-role key** → `SUPABASE_URL`,
   `SUPABASE_SERVICE_KEY`.
4. **Edit `playbooks.json`** — one entry per playbook: `name` (tool name),
   `description` (what the model reads to decide), `repo`, `path` (folder in the
   repo), optional `ref` (defaults to `main`).
5. **Fill `.env`** — copy `.env.example` and set every value above. Set
   `SERVER_BASE_URL` to `http://localhost:8000` for local runs, or your Railway
   URL in production.
6. **Deploy to Railway** — connect the GitHub repo; Railway builds the
   `Dockerfile` and runs the server. Set all env vars in the Railway dashboard.
   You get a public HTTPS domain — that is your MCP endpoint.
7. **Connect** — add the endpoint URL to an MCP client, sign in through the
   WorkOS flow, and call a playbook tool.

**Local development:**
```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
# run the server locally (real WorkOS login, Supabase, GitHub):
PYTHONPATH=src .venv/bin/python -m amp_playbooks_mcp.server
```

### Running the real stack locally (login required, no tunnel)

You can run the full server locally — real WorkOS sign-in, real Supabase, real
GitHub — without deploying. This works because the AuthKit login page is hosted
by WorkOS (publicly reachable) and the OAuth callback goes to your **local MCP
client**, not to this server. Only the server's OAuth *metadata* has to be
reachable by the client, and `http://localhost:8000` is.

1. Fill `.env` with every value (see §4), and set `SERVER_BASE_URL=http://localhost:8000`.
2. Run the server:
   ```bash
   set -a && source .env && set +a
   PYTHONPATH=src .venv/bin/python -m amp_playbooks_mcp.server
   ```
3. Point an MCP client at `http://localhost:8000/mcp`:
   - **MCP Inspector:** `npx @modelcontextprotocol/inspector` (or `fastmcp dev`),
     then connect to the URL — it will walk you through the WorkOS OAuth flow.
   - **Claude Desktop / Code:** add the URL as an HTTP MCP server; sign in when
     prompted.
4. Sign in through WorkOS, then call a playbook tool. Confirm a `users` row and
   `usage_events` rows land in Supabase.

> WorkOS setup for local clients: enable **Dynamic Client Registration** in the
> WorkOS dashboard and allow your MCP client's redirect URI (MCP Inspector and
> Claude register a localhost / app callback). Without DCR the client can't
> self-register.

### Running in Docker locally

Validates the exact artifact Railway will run:
```bash
docker build -t amp-playbooks-mcp .
docker run --rm -p 8000:8000 --env-file .env \
  -e SERVER_BASE_URL=http://localhost:8000 amp-playbooks-mcp
```
Then connect a client to `http://localhost:8000/mcp` exactly as above. (Docker
only changes packaging — the login/callback story is identical.)

---

## 5. Gating (turning this into a paid product)

By default the server never rejects a valid login. Gating now ships as a
built-in, **off-by-default** toggle: set `ALLOWED_EMAILS` to an allow-list and
only those emails may run playbooks. The allow-list doubles as a paywall — sell
access, add the buyer's email, redeploy. See [`gating.md`](gating.md).

Under the hood it's a single async `authorize()` seam in
`server.build_server`, run before any content is returned. To tie access to a
live billing system instead of a static list, swap that check for a lookup
against your source of truth (Stripe, Supabase, …) — identity (the verified
email) is already available there, so it's an addition, not a refactor.

---

## 6. Future work

- **Airtable backend** — implement `StorageBackend` in `storage/airtable.py` and
  switch via `STORAGE_BACKEND`. Gives the business team a familiar view of
  learners/usage. (The interface seam already exists.)
- **Dynamic frontmatter loading** — fetch each playbook's `SKILL.md` frontmatter
  at startup and use it as the tool description, instead of hardcoding in
  `playbooks.json`.
- **Admin dashboard** — surface `usage_events` (most-used playbooks, active
  learners) without querying Postgres directly.
- **Billing integration** — tie the gating seam (now shipped as `ALLOWED_EMAILS`, §5) to a live entitlement source (Stripe, etc.) instead of a static list.
