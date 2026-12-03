# Set up your Playbooks MCP

Turn your playbooks (Claude Skills) into authenticated tools people run inside
Claude — without ever handing over the source files. This takes about 20 minutes
and your coding agent does the heavy lifting.

**1. Make your own copy.** Click **[Use this template](https://github.com/ParrotLab/amp-playbooks-mcp/generate)**
→ *Create a new repository*. Pick any name and owner (your personal account is
fine), leave **“Include all branches” off**, and click *Create repository*.

**2. Open your copy in Claude** and let it do the heavy lifting. Easiest way, no
terminal — use the **Claude desktop app** so the project lives on your computer:

1. Download and open the **[Claude desktop app](https://claude.ai/claude-code/desktop-download?platform=mac)**
   (Windows: [here](https://claude.ai/claude-code/desktop-download?platform=win-x64)), sign in, and start a **New session**.
2. At the bottom, set the environment to **“This computer”** and pick a folder to
   work in (create a `Projects` folder if you need one).
3. Paste this — with **your** repo URL — into the message box:

   > Clone https://github.com/YOUR-USERNAME/YOUR-REPO into a new folder here,
   > then set up my Playbooks MCP.

Approve the clone when asked. Claude downloads your repo, reads its
[`CLAUDE.md`](CLAUDE.md), and walks you through setup one step at a time —
creating your first playbook, connecting Supabase + WorkOS, deploying to Railway,
and confirming it's live.

> Prefer the terminal (Claude Code CLI), the web app, or Codex? Full instructions
> for every path: **[docs/open-in-your-agent.md](docs/open-in-your-agent.md)**.
> Rather click through it all yourself? Follow **[QUICKSTART.md](QUICKSTART.md)**.
