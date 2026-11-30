# Architecture & Decisions

How this framework is built, the tech-stack choices behind it, and the design
decisions that shaped the code — written so you can understand it, extend it, or
adapt it to your own stack.

For the product framing ("why turn skills into an MCP product") and the gating
seam, see [`skills-as-an-mcp-product.md`](skills-as-an-mcp-product.md). For the
step-by-step setup, see the [README](../README.md).

---

## 1. What this framework is

A single FastMCP (Python) server that exposes Claude Skills ("playbooks") as
authenticated MCP tools, capturing identity and usage — without handing over the
source files.

The guiding principle is **config over code**: everything organization-specific
lives in `playbooks.json` and environment variables; the code is generic. A new
adopter copies the repo, edits config, brings their own accounts, and deploys —
no code changes for the common case.

**Two playbook sources, same tool contract.** A playbook with no `repo` in
`playbooks.json` is **bundled** — read from this repo's own files on disk
(`LocalContents`), needing no GitHub access. A playbook with a `repo` is fetched
from GitHub via a GitHub App (`GitHubContents`). A per-playbook resolver
(`server.reader_for`) picks the reader; the two share one interface, so the
catalog is source-agnostic and a server can mix both. The GitHub App is only
constructed when some playbook actually uses a repo — a fully-bundled server
needs none.

```
Learner's Claude ──MCP/OAuth──▶  FastMCP server (Railway)
                                   │
    ┌──────────────────────────────┼───────────────────────────┐
    ▼                              ▼                            ▼
WorkOS AuthKit     playbook source (per playbook):      Supabase (Postgres)
(identity: email)  • bundled → LocalContents (disk)     users, usage_events
                   • repo    → GitHub App (Contents)     (StorageBackend iface)
                   → SKILL.md + file tree
```

---

## 2. Tech-stack decisions

| Choice | What | Why this over alternatives |
|---|---|---|
| **FastMCP (Python)** | MCP server framework | Most-adopted MCP framework; first-class OAuth/auth providers; turns ~300 lines of OAuth plumbing into a one-liner. Python was the team's native language. |
| **WorkOS AuthKit** | OAuth identity provider | Supports **Dynamic Client Registration**, which MCP clients need to self-register — the cleanest fit for a *shareable* server. Gives verified email, hosted login (Magic Auth / Google / Microsoft), and a clear path to gating later. The integration is framework-level in FastMCP (`AuthKitProvider`), so it runs identically on any host. |
| **Supabase (Postgres)** | Identity + usage store | A real database with no per-write rate limits (unlike a spreadsheet API), easy SQL for reporting, generous free tier. Accessed through a `StorageBackend` interface so it can be swapped. |
| **GitHub App** | Playbook source auth | Short-lived, revocable, org-scoped, auditable, multi-repo — far better than a personal access token. Adopters install their *own* app, which keeps the framework clean. |
| **Railway** | Hosting | Always-on container (no cold starts during OAuth), no constraints on bringing your own auth, predictable cost, GitHub auto-deploy, no lock-in. The server is a plain FastMCP HTTP app, so it runs anywhere. |
| **Per-playbook `ref`** | Versioning | Each playbook can track `main` (latest) or pin to a tag/SHA (stable rollout) independently. |

### A misconception this design kills

*"If I need a database, I shouldn't use FastMCP (it's stateless)."* — False.
FastMCP's statelessness refers to the **MCP session** (no in-memory conversation
state between tool calls). Tools freely make outbound calls to Supabase; the
persistence lives in Supabase, not server memory. You keep FastMCP's simplicity
**and** capture identity/usage.

---

## 3. Build / design decisions

### One tool per playbook, with an optional `path` (not two tools)

Each playbook is a **single MCP tool**. Called with no arguments it returns the
`SKILL.md` overview plus a recursive file list; called with a `path` it returns
that file (confined to the playbook's folder). There is **no** separate
`get_playbook_file` tool.

Why:
- **Faithful to Skills** — "invoke the playbook, optionally point at a file" is
  how Skills progressively disclose their own content.
- **Fewer tools** — N playbooks = N tools, not N+1.
- **Tighter security surface** — the playbook is bound to the tool via a closure,
  so there's no user-supplied playbook name to validate, and the repo/ref are
  always the configured playbook's. A tool can only ever read its own folder.
- **Cleaner client UX** — one tool name in the transcript, called repeatedly.

Trade-off: it's a mildly "modal" tool (behavior depends on whether `path` is
set). Mitigated by a clear `path` parameter description and the overview response
telling the model how to drill in.

### Progressive disclosure via a recursive listing

The overview response lists the **entire nested file tree** of the playbook
(`references/guide.md`, `templates/x.md`, deeper subfolders), not just the top
level — so the model knows every file it can request. Implemented with
`GitHubContents.list_tree` (recursive, scoped to the playbook folder, capped).

### Path safety is a hard, tested invariant

`resolve_playbook_path(playbook_root, requested)` rejects absolute paths, any
`..`, and verifies the resolved path stays under the playbook root. Combined with
the single-tool design (repo/ref never come from user input), this guarantees a
tool can read **only** files inside its own playbook folder — no siblings, no
repo internals, no other repos. This is locked by adversarial unit tests
covering the escape vectors.

### Best-effort, non-blocking usage logging

Logging is wrapped so a storage outage **never** blocks playbook content — the
failure is printed to stderr and the tool still returns. Identity capture is a
goal, but a logging blip shouldn't deny access (matching the no-gating
principle). Flipping to "no log = no content" is a one-line change if you ever
want it.

### Pluggable storage behind an interface

All persistence goes through `StorageBackend` (`upsert_user`, `log_event`).
v1 ships `SupabaseBackend`; adding another (Airtable, Postgres direct, etc.) is a
new class + a config switch, with no changes to the rest of the server.

### Config-driven branding served by the app

The logo, wordmark, favicon, and a landing page are all served by the server
itself (public, no auth) and configured in the `server` block of
`playbooks.json`. This sidesteps the "host it somewhere public" problem: because
the app is already public, `/logo` is a public URL regardless of repo visibility.
The MCP icon is advertised three ways for maximum client compatibility:
`serverInfo.icons` (SEP-973, with `mimeType`/`sizes`), `/favicon.ico`, and
`/logo`.

### Read-only tool annotations

Playbook tools declare `readOnlyHint: true` (and `openWorldHint: true` for the
external GitHub fetch) via MCP `ToolAnnotations` — truthful (they never mutate)
and it makes clients group them under "Read-only tools."

### `SERVER_BASE_URL` for OAuth metadata

The server advertises its own public URL in the OAuth protected-resource
metadata that clients read. This is a distinct value from the AuthKit domain and
must be the server's URL (`http://localhost:8000` locally, the Railway URL in
prod) — set via `SERVER_BASE_URL`. Getting this wrong misdirects OAuth discovery.

---

## 4. Module map

Each module has one responsibility and a clean interface.

| Module | Responsibility |
|---|---|
| `config.py` | Load + validate `playbooks.json` (`Playbook`, `ServerConfig`) and env (`Settings`); fail loudly on bad config |
| `auth.py` | Build the WorkOS `AuthKitProvider`; extract a `Principal` (email, name, id) from the validated token |
| `github/app_auth.py` | GitHub App auth: base64 PEM → App JWT → cached installation token |
| `github/paths.py` | `resolve_playbook_path` — the folder-confinement security invariant |
| `github/contents.py` | Contents-API client + short-TTL cache: `get_file`, `list_dir`, `list_tree` |
| `catalog.py` | Turn `playbooks.json` into MCP tools; the overview-vs-drill-in logic + path safety live here |
| `storage/base.py` | `StorageBackend` interface + `User` / `UsageEvent` |
| `storage/supabase.py` | `SupabaseBackend` implementation |
| `server.py` | Composition root: wire auth, tools, usage logging, and the branding/landing routes; run over Streamable HTTP |

---

## 5. Request flows

**Connecting (once per client):**
1. Client fetches the server's OAuth protected-resource metadata (served by
   FastMCP; points at WorkOS).
2. Client self-registers with WorkOS via DCR (as a public client) and sends the
   user through AuthKit hosted login.
3. Client presents the resulting JWT on every call; FastMCP validates it against
   WorkOS's JWKS, with the audience bound to `SERVER_BASE_URL + /mcp`.

**Opening a playbook (`tool()` with no path):**
1. `auth.py` yields the `Principal` (email/name/id) from the token.
2. `catalog.open_playbook` fetches `SKILL.md` + a recursive file list from GitHub
   (via the GitHub App token, cached).
3. `server.py` upserts the user and logs a `playbook_opened` event (best-effort).

**Drilling into a file (`tool(path="references/x.md")`):**
1. `catalog.fetch_playbook_file` runs `resolve_playbook_path` (rejects escapes),
   then fetches from the configured repo/ref.
2. `server.py` logs a `file_fetched` event with the path.

---

## 6. Security model (summary)

- **Identity, not authorization (v1):** every valid login is accepted; auth
  exists to *identify*, not gate. The gating seam is documented and left open.
- **Repo/ref never from user input:** a playbook tool always reads its configured
  `repo`/`ref`; only the sub-path within the folder is user-controlled.
- **Folder confinement:** `resolve_playbook_path` guarantees the sub-path can't
  escape the playbook folder (no `..`, absolute paths, siblings, or repo
  internals) — tested against escape vectors.
- **Secrets in env only:** WorkOS keys, the GitHub App private key (base64), and
  the Supabase service key are env vars, never committed. Storage uses the
  service-role key server-side only.
- **IP protection:** learners receive content through tool responses only — never
  repo access, git history, or the ability to browse outside a playbook folder.

---

## 7. Extension points

- **Add a playbook:** append an entry to `playbooks.json`. No code change.
- **Add a storage backend:** implement `StorageBackend` in
  `storage/<name>.py` and wire it by the `STORAGE_BACKEND` switch.
- **Change branding:** edit the `server` block in `playbooks.json` and replace
  files in `assets/`.
- **Add gating/billing:** insert an entitlement check in
  `server.build_server._on_use` (or `catalog.run_playbook_tool`) — you already
  have the authenticated `Principal` there; deny if the user's plan lacks access.
- **Dynamic descriptions (future):** load each playbook's frontmatter from GitHub
  at startup instead of hardcoding `description` in config.

---

## 8. Testing approach

- **TDD, fast, no network:** the suite runs with zero configuration. External
  calls (GitHub, Supabase, tokens) are mocked; the MCP layer is exercised with
  FastMCP's in-memory client.
- **Security is tested, not assumed:** `resolve_playbook_path` and the tool
  routing are covered by adversarial escape-vector tests.
- **Behavior over implementation:** tests assert observable outcomes (correct
  file returned, correct event logged, escape rejected, logging swallowed on
  failure).

Run them with `.venv/bin/python -m pytest`.
