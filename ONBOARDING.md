# Set up your Playbooks MCP

Turn your playbooks (Claude Skills) into authenticated tools people run inside
Claude — without ever handing over the source files. This takes about 20 minutes
and your coding agent does the heavy lifting.

**1. Make your own copy.** Click **[Use this template](https://github.com/ParrotLab/amp-playbooks-mcp/generate)**
→ *Create a new repository*. Pick any name and owner (your personal account is
fine), leave **“Include all branches” off**, and click *Create repository*.

**2. Open your copy in your coding agent** — Claude Code, Codex, or Cursor — and say:

> **"Set up my Playbooks MCP."**

The agent reads the included [`CLAUDE.md`](CLAUDE.md) and walks you through the
guided setup one step at a time: creating your first playbook, connecting
Supabase + WorkOS, deploying to Railway, and confirming it's live. It runs the
preflight checks with you and catches the common footguns before you hit them.

Prefer to click through it yourself? Follow **[QUICKSTART.md](QUICKSTART.md)** —
same path, no agent required.
