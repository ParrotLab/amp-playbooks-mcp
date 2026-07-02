# AMP Playbooks MCP — Design

**Date:** 2026-07-01
**Status:** Approved design, pre-implementation
**Author:** Kristin Downs (with Claude)

## Problem

AMP (AI Momentum Protocols) teaches learners to use "playbooks" — our term for
Claude Skills. Today, sharing a playbook means sharing the entire skill file,
which hands over our IP. We want to expose playbooks as a **product**: learners
connect to a hosted MCP server, we identify who they are, we log their usage,
and they get playbook content through tool calls **without ever receiving the
source files or repo access**.

We are **not gating access** in v1 — the goal is to prove this delivery model is
viable and to document it so others can reuse the pattern (including adding
gating/billing later). Everything AMP-specific must live in config + secrets so
the codebase can be open-sourced as a "productionize skills as MCP" framework.

## Key decisions

| Decision | Choice | Why |
|---|---|---|
| Language / framework | **FastMCP (Python)** | Native language; most-adopted MCP framework; first-class auth patterns |
| Auth / identity | **WorkOS AuthKit** via FastMCP `RemoteAuthProvider` | DCR-capable (cleanest shareable-MCP fit); reliable name+email; easiest path to future gating |
| Data backend | **Supabase (Postgres)** in v1, behind a `StorageBackend` interface | Proper DB, no rate limits for usage logging; Airtable becomes a drop-in v2 adapter |
| Tool mapping | **One MCP tool per playbook** + generic `get_playbook_file` drill-in | Mirrors real Claude Skills progressive disclosure; model selects by reading descriptions |
| Playbook descriptions | **Hardcoded in `playbooks.json`** (v1) | Simpler startup, full editorial control; dynamic frontmatter loading is a future enhancement |
| GitHub access | **GitHub App** (org-wide, read Contents, installation tokens) | Revocable, auditable, multi-repo; clean open-source reuse (adopters install their own App) |
| GitHub key delivery | **Base64/PEM-encoded private key in env var** | User already holds the PEM; keeps secrets in env |
| Versioning | **Per-playbook `ref`** in config, default `main` | Pin to a tag for stable rollout, or track `main` for latest; per-playbook granularity |
| Deployment | **Railway** (always-on container) | No auth/dep constraints (WorkOS wired in freely), always-on (no cold starts), no lock-in, no rebrand risk. Horizon offers no WorkOS-specific advantage — the WorkOS integration is framework-level in FastMCP |

### Misconception cleared during design

"Stateful → don't use FastMCP" is false. FastMCP's stateless-friendliness refers
to the **MCP session** (no in-memory conversation state), not to whether the
server can persist data. Tools make outbound calls to Supabase to log identity
and usage; persistence lives in Supabase, not server memory. We keep FastMCP's
simplicity **and** capture identity/usage.

## Architecture

The server is a single FastMCP (Python) app deployed as an always-on Railway
container. It mediates between the MCP client (learner's Claude) and three
external systems: WorkOS (identity), GitHub (playbook source), and Supabase
(data).

```
Learner's Claude ──MCP/OAuth──▶  FastMCP server (Railway)
                                   │
    ┌──────────────────────────────┼───────────────────────────┐
    ▼                              ▼                            ▼
WorkOS AuthKit            GitHub App (Contents)         Supabase (Postgres)
(name, email,            org repos, per-playbook ref    users, usage_events
 verified identity)      → SKILL.md + file tree         (StorageBackend iface)
```

### Modules (each one job, clean interface)

- **`auth/`** — WorkOS `RemoteAuthProvider` setup; extracts the authenticated
  principal (email, name, workos_id) from the token on every request.
- **`catalog/`** — loads and validates `playbooks.json`; **dynamically generates
  one MCP tool per playbook** (description from config). Framework core.
- **`github/`** — GitHub App auth (base64 PEM → JWT → installation token, cached)
  + a thin Contents-API client with a short-TTL cache and strict path safety.
- **`storage/`** — `StorageBackend` interface (`base.py`) + `SupabaseBackend`
  (`supabase.py`). `airtable.py` is the documented v2 extension point.
- **`server.py`** — wires FastMCP app, auth, generated tools, logging middleware.
- **`config.py`** — loads env secrets + `playbooks.json`, validates at startup.

## Auth & identity flow

Purpose: **authenticate every learner, capture name + email, never gate the
connection.** Auth here is for *identification*, not *authorization*.

1. Learner adds the MCP server URL. Client discovers OAuth metadata via the
   `/.well-known/oauth-protected-resource` endpoint FastMCP serves.
2. `RemoteAuthProvider` points at **WorkOS AuthKit** as the authorization server.
   Learner is redirected to AuthKit hosted login (Google / Microsoft / email),
   signs in, consents.
3. AuthKit issues a token via OAuth 2.1 + Dynamic Client Registration, so any
   compliant MCP client self-registers — no per-learner manual client setup.
4. On every tool call, `RemoteAuthProvider` validates the token; we read
   **email, name, workos_id** from claims / userinfo.

**Identity capture:**
- No valid WorkOS login is ever rejected in v1.
- On first tool call, **upsert the user** into Supabase (idempotent on
  `workos_id`).
- This is the **gating seam**: a future entitlement check goes right here,
  before returning playbook content. Built as a seam in v1, left open.

**De-risking check (early in build):** confirm WorkOS AuthKit exposes `name` in
token/userinfo across login methods. Email is always present + verified; display
name may depend on the upstream provider. Fallback: store email only if name is
absent.

**Secrets:** `WORKOS_API_KEY`, `WORKOS_CLIENT_ID`, AuthKit domain.

## Playbook tools, progressive disclosure & GitHub fetch

Three layers mirroring how Claude Skills work: lightweight index always visible →
full body on demand → drill into supporting files.

**Layer 1 — Discovery (always visible, cheap):** At startup `catalog/` reads
`playbooks.json` and generates **one MCP tool per playbook**, with name and
**description taken from config** (hardcoded in v1). The model chooses which to
call by reading descriptions. No content fetched yet — stays token-light.

**Layer 2 — Playbook body (on demand):** Calling a playbook tool returns:
- the full **`SKILL.md`** body, fetched from GitHub at the configured ref, and
- a **listing of the playbook directory** (subfolders + files) so the model knows
  what else it can pull.

**Layer 3 — Drill-in (deeper on demand):** A single generic tool,
`get_playbook_file(playbook, path)`, fetches a specific file within that
playbook's directory at the same ref.

**GitHub fetch mechanics (`github/`):**
- Auth via GitHub App installation token (base64 PEM env var → JWT → token,
  cached until near expiry).
- Contents API reads files/trees at a specific ref (branch/tag/SHA per playbook).
- **Short-TTL cache** (~60s) keyed by `(repo, path, ref)` to cut latency and stay
  under rate limits.
- **Path safety (critical security requirement):** `get_playbook_file` resolves
  paths **relative to the playbook's own root folder** and rejects anything that
  resolves outside it — no `../`, no absolute paths, no sibling folders, no other
  repos. The playbook folder is the hard boundary. This is central to the
  IP-protection promise and must be tested.

**IP protection:** learners receive playbook *content through tool responses*
only — never repo access, git history, or the ability to browse outside a
playbook's directory.

**Secrets:** `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`,
`GITHUB_APP_PRIVATE_KEY` (base64/PEM).

## Storage & usage logging (Supabase)

Two tables, behind the `StorageBackend` interface.

**`users`** — who connected:

| column | notes |
|---|---|
| `id` | PK |
| `workos_id` | unique — stable identity key |
| `email` | from token (always present) |
| `name` | from token (nullable — see de-risking check) |
| `first_seen` | timestamp |
| `last_seen` | timestamp |
| `created_at` | set on insert |
| `updated_at` | bumped on every write |

Written via idempotent **upsert on `workos_id`** — first call inserts, later
calls update `last_seen` + `updated_at`.

**`usage_events`** — what they did (append-only):

| column | notes |
|---|---|
| `id` | PK |
| `workos_id` | who |
| `email` | denormalized for business reporting |
| `event_type` | `playbook_opened` \| `file_fetched` |
| `playbook` | which playbook |
| `path` | which file (drill-in events; null for top-level open) |
| `ref` | which version served |
| `created_at` | set on insert |
| `updated_at` | uniform with `users`; normally equals `created_at` |

**When we log:**
- Every playbook tool call → one `playbook_opened` event.
- Every `get_playbook_file` call → one `file_fetched` event.
- User upsert alongside, cheaply.

**Failure handling:** logging is **best-effort and non-blocking** — if Supabase
is briefly unavailable, we still return playbook content and log the failure to
stderr. A logging outage must not deny access (matches the no-gating principle).
Flipping to "no log = no content" is a one-line policy change later.

**Interface (`storage/base.py`):** `upsert_user(user)` and `log_event(event)`.
`SupabaseBackend` implements both via the Supabase Python client with the
service-role key.

**Secrets:** `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`.
`updated_at` maintained by a Supabase trigger (see `supabase/schema.sql`).

## Config-driven framework shape

All AMP-specific config in files + secrets; generic code everywhere else.

**`playbooks.json`** (primary adopter-edited file):
```json
{
  "playbooks": [
    {
      "name": "outbound-sales-playbook",
      "description": "Use when writing cold outbound sequences...",
      "repo": "amp-org/sales-playbooks",
      "path": "outbound-sales",
      "ref": "main"
    }
  ]
}
```
Each entry = one generated tool. `name` → tool name, `description` → tool
description, `repo`/`path`/`ref` → fetch target. `ref` optional, defaults `main`.

**Env vars (documented in `.env.example`):**
- WorkOS: `WORKOS_API_KEY`, `WORKOS_CLIENT_ID`, AuthKit domain
- GitHub App: `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`,
  `GITHUB_APP_PRIVATE_KEY` (base64/PEM)
- Supabase: `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`
- Optional: `STORAGE_BACKEND=supabase` (switch enabling v2 Airtable drop-in),
  cache TTL

**Repo layout:**
```
amp-playbooks-mcp/
├── src/amp_playbooks_mcp/
│   ├── server.py          # FastMCP app wiring
│   ├── config.py          # env + playbooks.json loading/validation
│   ├── auth/              # WorkOS RemoteAuthProvider
│   ├── catalog/           # playbooks.json → dynamic tools
│   ├── github/            # App auth + Contents client + cache + path safety
│   └── storage/
│       ├── base.py        # StorageBackend interface
│       └── supabase.py    # v1 impl  (airtable.py = v2)
├── playbooks.json         # ← adopter edits this
├── .env.example           # ← adopter fills this
├── supabase/schema.sql    # tables + updated_at trigger
├── tests/
├── pyproject.toml
├── Dockerfile / railway config
└── docs/                  # "how we built it / how you can too" writeup
```

**Productization thesis:** an adopter forks the repo, edits `playbooks.json`,
fills `.env`, creates their own WorkOS tenant + GitHub App + Supabase project,
runs `supabase/schema.sql`, deploys to Railway — zero code changes for the common
case.

## Deployment (Railway)

- Always-on container exposing FastMCP over **Streamable HTTP** (current
  transport, not legacy SSE).
- GitHub repo → Railway auto-deploy on push to `main`; env vars in the Railway
  dashboard.
- Public HTTPS domain = the MCP endpoint learners add to their client.
- `Dockerfile` (or Railpack) pins Python 3.11+ and installs from `pyproject.toml`.

## Testing strategy (TDD)

- **`catalog/`** — `playbooks.json` → correct generated tools (names/
  descriptions); malformed config fails loudly at startup.
- **`github/`** — path-safety is the **critical security test**: `../`, absolute
  paths, and sibling/other-repo paths rejected; valid in-folder paths resolve.
  Mock the Contents API. Test base64 → PEM → JWT → installation-token chain with
  a test key.
- **`storage/`** — `SupabaseBackend` upsert idempotency and event logging against
  the interface; logging failures are swallowed (non-blocking).
- **`auth/`** — principal extraction (email/name) from a mock WorkOS token;
  missing-name fallback.
- **Integration smoke test** — authed tool call → GitHub fetch → content returned
  → event logged.

## Documentation deliverable (first-class goal)

`docs/` contains a **"Skills as an MCP Product" writeup**: the problem (sharing
skills leaks IP), the architecture, every decision in the table above **with
reasoning**, and a step-by-step **"do this yourself" guide** (create WorkOS
tenant, GitHub App, Supabase project, edit config, deploy). It explicitly names
the **gating seam** so a reader who wants to charge knows where the entitlement
check goes. This turns the pilot into a reusable, publishable reference.

## Scope boundaries (YAGNI)

**In (v1):** WorkOS auth + identity capture, Supabase storage, one-tool-per-
playbook + drill-in, GitHub App fetch, per-playbook ref, Railway deploy, docs.

**Out (documented as future):** Airtable backend, dynamic frontmatter loading,
actual gating/paywall, admin dashboard, caching beyond simple TTL.

## Open items to verify during build

1. WorkOS AuthKit `name` availability across login methods (schema depends on it).
2. Base64/PEM env-var round-trip → valid GitHub App JWT → installation token.
3. Railway + FastMCP Streamable HTTP endpoint reachable by a real MCP client
   through the WorkOS OAuth flow (end-to-end smoke).
