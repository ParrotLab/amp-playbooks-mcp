# Set up your Playbooks MCP

Turn your playbooks (Claude Skills) into authenticated tools people run inside
Claude — without ever handing over the source files. This takes about 20 minutes
and your coding agent does the heavy lifting.

**1. Make your own copy.** Click **[Use this template](https://github.com/ParrotLab/amp-playbooks-mcp/generate)**
→ *Create a new repository*. Pick any name and owner (your personal account is
fine), leave **“Include all branches” off**, and click *Create repository*.

**2. Open your copy in Claude** and let it do the heavy lifting. The easiest way —
no terminal, nothing to install:

1. Go to **[claude.ai/code](https://claude.ai/code)** and sign in.
2. Connect GitHub when prompted, then **select the repo you just created**.
3. Type this in the message box:

   > **Set up my Playbooks MCP.**

The agent reads the included [`CLAUDE.md`](CLAUDE.md) and walks you through the
guided setup one step at a time: creating your first playbook, connecting
Supabase + WorkOS, deploying to Railway, and confirming it's live.

> Prefer the terminal (Claude Code CLI), or want to use Codex? Full instructions
> for every path: **[docs/open-in-your-agent.md](docs/open-in-your-agent.md)**.
> Rather click through it all yourself? Follow **[QUICKSTART.md](QUICKSTART.md)**.
