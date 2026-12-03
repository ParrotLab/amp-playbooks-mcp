# Open your repo in a coding agent

You've made your own copy of the template (step 1 of
[ONBOARDING](../ONBOARDING.md)). Now you open it in an AI coding agent and let it
walk you through the rest. Pick the path that fits you — they all end with the
same one sentence.

**What you'll need first:**
- A **GitHub account** (you already have one — you just made the repo).
- A **Claude account** (Claude Code is included with Claude Pro/Max; Codex needs
  a ChatGPT/OpenAI account).

---

## Easiest — no terminal, nothing to install (Claude on the web)

Best if you've never touched a terminal.

1. Go to **[claude.ai/code](https://claude.ai/code)** and sign in.
2. Connect GitHub when prompted (approve the **Claude GitHub App** — a free,
   one-time step; required so it can open your repo).
3. Click the **repository selector** under the message box and **choose the repo
   you just created**.
4. In the message box, type:

   > **Set up my Playbooks MCP.**

5. Press Enter. Claude reads the repo's `CLAUDE.md` and guides you through setup
   one step at a time.

> Exact button labels on GitHub/Claude can shift over time; if something's named
> slightly differently, follow the on-screen "connect GitHub → pick your repo"
> prompts. Official walkthrough: https://code.claude.com/docs/en/web-quickstart.md

---

## Terminal — Claude Code on your computer

More capable (it can run checks and the server locally), but you'll use a few
commands.

**1. Install Claude Code** (one time):

- **macOS:**
  ```bash
  curl -fsSL https://claude.ai/install.sh | bash
  ```
- **Windows (PowerShell):**
  ```powershell
  irm https://claude.ai/install.ps1 | iex
  ```

Open a **new** terminal window and confirm it worked:
```bash
claude --version
```
(If `claude` isn't found, see https://code.claude.com/docs/en/troubleshoot-install.md)

**2. Get your repo and start Claude.** Two ways:

- **Let Claude do the cloning** (simplest — you never touch `git`): run `claude`
  in any folder, then type:
  > Clone https://github.com/YOUR-USERNAME/YOUR-REPO and then set up my Playbooks MCP.

- **Or clone it yourself first:**
  ```bash
  git clone https://github.com/YOUR-USERNAME/YOUR-REPO.git
  cd YOUR-REPO
  claude
  ```
  then type **"Set up my Playbooks MCP."**

On first run Claude opens a browser to sign in.

---

## Alternative — Codex (OpenAI)

Codex is OpenAI's equivalent agent (CLI, cloud, and IDE extensions). You can
authorize GitHub, open your repo, and chat with it the same way — describe the
task and it reads your repo and helps. The flow differs from Claude's; see
OpenAI's Codex docs. For non-technical users, **[claude.ai/code](https://claude.ai/code)**
above is the simplest.

---

## The first message (any path)

Once your repo is open in the agent, type:

> **Set up my Playbooks MCP.**

Variants that also work:
- *"Read my CLAUDE.md and walk me through setup step by step."*
- *"Help me get this repo running — use the instructions in CLAUDE.md."*

The agent takes it from there: creating your first playbook, connecting Supabase
+ WorkOS, deploying to Railway, and confirming it's live.
