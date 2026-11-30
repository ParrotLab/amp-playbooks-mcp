# Gating — limit who can use your playbooks (and charge for it)

By default the server is **open**: anyone who signs in with a valid email can
use the playbooks. That's ideal for a free/demo server.

There are **two ways** to keep the allow-list, and you can use either or both.
A caller is allowed if their signed-in email is in **either** source; the check
runs on every playbook call, before any content is returned. (Sign-in itself is
handled by WorkOS — gating just decides whether that verified email is allowed.)

### Route 1 — `ALLOWED_EMAILS` (simplest)

A static list set as an environment variable:

```
ALLOWED_EMAILS=alice@example.com, bob@example.com
```

- **Unset/empty → this route is off.**
- Set it in Railway → **Variables** (or local `.env`). To add/remove someone,
  edit the list and **redeploy**.

Best when the list is small and changes rarely.

### Route 2 — `GATE_VIA_SUPABASE` (edit without redeploying)

Turn on the database-managed list:

```
GATE_VIA_SUPABASE=true
```

The server then also checks the **`allowed_emails`** table (created by
[`supabase/schema.sql`](../supabase/schema.sql)). Manage access with plain rows
in the Supabase Table Editor — **no redeploy**:

```sql
-- grant access
insert into allowed_emails (email, note) values ('carol@example.com', 'paid 2026-12');
-- revoke access
delete from allowed_emails where email = 'carol@example.com';
```

Best when the list changes often or you want to add people on the fly (e.g. right
after someone pays).

> **Using both?** Keep a couple of permanent admins in `ALLOWED_EMAILS` and run
> day-to-day access through the Supabase table. Allowed = in either one.

> **Rename the table?** Set `ALLOWED_EMAILS_TABLE=your_table_name` (defaults to
> `allowed_emails`) if you want it called something else.

## Make some playbooks public even when gating is on

Gating applies per playbook. Mark a playbook `"public": true` in `playbooks.json`
and it stays open to **anyone who signs in**, even while your other playbooks are
gated — perfect for a free "taster" that funnels people toward your paid ones.

```json
{ "name": "free-taster", "title": "Free Taster",
  "description": "…", "path": "playbooks/free-taster", "public": true }
```

When gating is on, an unauthorized user **doesn't even see** the gated playbooks
in their tool list — only the public ones show up. (The bundled demo,
`playbook-spotter`, ships `public: true` for exactly this reason.)

## How it's enforced

Gating runs as a single `GatingMiddleware` on the server. It checks access on
**both** the tool list (`list_tools`) and every tool call (`call_tool`), so an
unauthorized caller never receives the gated tools — not just a blocked call.
Public playbooks skip the check.

## How to “charge” for access

You don't need a billing system baked into the server. The simplest model:

1. **Sell access however you like** — a Stripe payment link, an invoice, a
   course checkout, a Gumroad product, whatever you already use.
2. **When someone pays, add their email** to `ALLOWED_EMAILS` and redeploy.
3. **To revoke**, remove their email and redeploy.

That's it — the allow-list *is* your paywall. Keep the selling and the access
list wherever is easiest for you; the server only cares about the final list of
who's allowed.

## Going further (optional)

The allow-list is deliberately simple. If you later want access tied to a live
billing system (e.g. “is this email an active subscriber in Stripe?”), the
enforcement point is a single async `authorize()` seam in
`server.build_server` — swap the in-memory email check for a lookup against your
source of truth. Identity (the verified email) is already available there, so
it's an addition, not a rewrite. See [`architecture.md`](architecture.md).
