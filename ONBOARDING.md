# Set up your Playbooks MCP

Turn your playbooks (Claude Skills) into authenticated tools people run inside
Claude — without ever handing over the source files. This takes about 20 minutes
and your coding agent does the heavy lifting.

**1. Make your own copy.** Click **[Use this template](https://github.com/ParrotLab/amp-playbooks-mcp/generate)**
→ *Create a new repository*. Pick any name and owner (your personal account is
fine), leave **“Include all branches” off**, and click *Create repository*.

**2. Open your copy in Claude** and let it do the heavy lifting. **Fastest way,
nothing to install — the web app:**

1. Go to **[claude.ai/code](https://claude.ai/code)** and sign in.
2. **Connect GitHub:** open **Plugins** and install the GitHub connector on the
   account (or org) that **owns your repo**. If your repo doesn't show up, click
   **“Install on another account,”** pick the right one, and make sure it's selected.
3. Click the **repository selector** and choose the repo you just created.
4. Type this in the message box:

   > **Set up my Playbooks MCP.**

Claude reads your repo's [`CLAUDE.md`](CLAUDE.md) and walks you through setup one
step at a time — connecting Supabase + WorkOS, deploying to Railway, and
confirming it's live.

> Want the project on your **own computer** instead (desktop app — no terminal —
> or the Claude Code CLI, or Codex)? Full instructions for every path:
> **[docs/open-in-your-agent.md](docs/open-in-your-agent.md)**. Rather click
> through it all yourself? Follow **[QUICKSTART.md](QUICKSTART.md)**.
