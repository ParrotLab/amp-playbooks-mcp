# Gating — limit who can use your playbooks (and charge for it)

By default the server is **open**: anyone who signs in with a valid email can
use the playbooks. That's ideal for a free/demo server.

To **gate** access, set one environment variable to an allow-list of emails.
Only those people can run the playbooks; everyone else is denied.

```
ALLOWED_EMAILS=alice@example.com, bob@example.com
```

- **Unset or empty → open** (default; no change in behavior).
- **Set → gated** — the server checks each caller's signed-in email against the
  list on every playbook call, before any content is returned.

Set it in Railway → **Variables** (or your local `.env`), then redeploy. To add
or remove someone, edit the list and redeploy — it takes effect immediately.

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
