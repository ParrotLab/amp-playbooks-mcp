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

## Recommended — Claude on the web (fastest, nothing to install)

The quickest way to start: no download, no terminal. It runs **in the cloud**, so
it guides you and makes any file edits as a pull request rather than putting the
project on your computer — which is all you need for setup. (Want the files local
so you can run things yourself? Use the desktop app or CLI below.)

1. Go to **[claude.ai/code](https://claude.ai/code)** and sign in.
2. **Connect GitHub so it can see your repo.** Open **Plugins** and install the
   **GitHub** connector onto the account or organization that **owns your repo**
   (a personal account or an org). If your repo doesn't show up as an option,
   click **“Install on another account,”** pick the right account/org, and make
   sure it ends up **selected**.
3. Back in the chat, click the **repository selector** and **choose your repo** —
   it appears once GitHub is connected to the account that owns it.
4. Type **"Set up my Playbooks MCP."**

Official walkthrough: https://code.claude.com/docs/en/web-quickstart.md

---

## On your computer — Claude desktop app (no terminal)

Choose this if you'd rather the project live in a real folder on **your own
machine**. No terminal needed — the app does the cloning for you.

1. **Download and install the Claude desktop app**, then sign in:
   - macOS: https://claude.ai/claude-code/desktop-download?platform=mac
   - Windows: https://claude.ai/claude-code/desktop-download?platform=win-x64
   - (If those move, find it under "Get Claude" at https://claude.com.)
2. Start a **New session**.
3. At the bottom of the window, make sure the environment is set to **“This
   computer.”** Next to it, pick a folder to keep your projects in — e.g. a
   `Projects` or `github` folder (create one if you don't have it).
4. Paste this into the message box, with **your** repo URL swapped in:

   > Clone https://github.com/YOUR-USERNAME/YOUR-REPO into a new folder here,
   > then set up my Playbooks MCP.

5. When Claude asks permission to run the clone command, **approve it.** It
   downloads your repo into that folder and then reads the repo's `CLAUDE.md` and
   walks you through setup, one step at a time.

> Exact button labels can shift over time; if something's named a little
> differently, look for the environment picker ("This computer") and the folder
> selector at the bottom of the session. Official walkthrough:
> https://code.claude.com/docs/en/desktop-quickstart.md

---

## Terminal — Claude Code CLI

Also local, and the most capable (it can run checks and the server for you), but
you'll type a few commands.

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
authorize GitHub, open your repo, and chat with it the same way. The flow differs
from Claude's; see OpenAI's Codex docs. For the quickest start, the **web app**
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
