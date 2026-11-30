# Separate mode — connect playbooks from other GitHub repos

By default, playbooks live **inside this repo** (bundled — see
[`QUICKSTART.md`](../QUICKSTART.md)). That needs no GitHub access at all.

**Separate mode** lets a playbook be fetched from *another* GitHub repo at
runtime instead. Use it when you want to:

- keep playbooks in their own private repo(s), separate from the server,
- update a playbook by pushing to that repo **without redeploying** the server,
- serve playbooks from **several** repos at once.

The trade-off: it requires a **GitHub App** so the server can read those repos.
That's the extra setup this page covers. You can **mix** modes freely — some
playbooks bundled, some from repos — in the same `playbooks.json`.

---

## 1. How a playbook points at a repo

Add `repo` (and optionally `ref`) to a `playbooks.json` entry. With `repo`
present, it's fetched from GitHub; without it, it's read from this repo's files.

```json
{
  "name": "sales-outreach",
  "title": "Sales Outreach",
  "description": "What it does and when to use it.",
  "repo": "your-org/your-playbooks-repo",
  "path": ".claude/skills/sales-outreach",
  "ref": "main"
}
```

| Field | Required | Meaning |
|---|---|---|
| `repo` | — | `owner/repo` the playbook lives in. **Omit for a bundled playbook.** |
| `path` | ✅ | Path to the playbook **folder** (must contain `SKILL.md`). |
| `ref` | — | Branch, tag, or commit SHA (defaults to `main`). |
| `public` | — | `true` keeps this playbook open even when gating is on (see [`gating.md`](gating.md)). |

The folder must contain a `SKILL.md`; supporting files (`references/`, etc.) are
listed and fetched on demand, confined to that folder.

## 2. Create a GitHub App

A GitHub App reads your repos with a short-lived, revocable token — no personal
access token tied to a human.

1. **GitHub → your org → Settings → Developer settings → GitHub Apps → New GitHub App.**
2. **Name** it; Homepage URL can be anything.
3. **Uncheck “Active”** under **Webhook** (not needed).
4. **Permissions → Repository permissions → Contents → Read-only.** That's the only one.
5. **Where can this be installed?** → *Only on this account.*
6. **Create GitHub App**, then note the **App ID** near the top → `GITHUB_APP_ID`.
7. **Private keys → Generate a private key** — a `.pem` downloads.
8. **Install App** (left sidebar) → install on your org → pick the repos that hold your playbooks.
9. Open the installation (Org → Settings → GitHub Apps → your app → Configure). The URL ends in `/installations/<NUMBER>` — that number is `GITHUB_APP_INSTALLATION_ID`.
10. **Base64-encode the private key** (the server reads it from an env var):
    ```bash
    base64 -i /path/to/your-app.private-key.pem | tr -d '\n'
    ```
    The output is `GITHUB_APP_PRIVATE_KEY`.

## 3. Add the three variables

In Railway (or your `.env` locally), add:

```
GITHUB_APP_ID=123456
GITHUB_APP_INSTALLATION_ID=654321
GITHUB_APP_PRIVATE_KEY=<the long base64 string>
```

Redeploy. If a playbook has a `repo` but these aren't all set, the server fails
fast on startup with a clear message. Confirm with the preflight check:

```bash
PYTHONPATH=src python -m amp_playbooks_mcp.doctor --live
```

It reports each playbook's mode and, with `--live`, confirms the GitHub App can
actually obtain a token.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Playbook fetch returns **404** | The App isn't installed on that repo, or `repo`/`path` is wrong. Confirm the install includes the repo and the folder has a `SKILL.md`. |
| Startup error: **GitHub App env vars not all set** | A playbook has a `repo`; set all three `GITHUB_APP_*` vars, or remove `repo` to bundle it instead. |
