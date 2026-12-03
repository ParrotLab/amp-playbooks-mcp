# Branding

Your server serves a public landing page at its root URL (what someone sees if
they open the server URL in a browser). It — and the connector icon — are fully
yours to customize from **`config.json` + `assets/`**, no code changes.

> **Make it yours before sharing with clients.** Out of the box the committed
> config shows AMP's copy as an example. Change the `server` block below to your
> own so your clients see *your* brand, not ours.

## Logo & wordmark (`assets/`)
- **Logo / connector icon:** replace `assets/logo.png` (square PNG recommended).
  Served at `/logo` and `/favicon.ico`, and advertised in the MCP
  `serverInfo.icons`. Referenced via `server.icon_url: "/logo"`.
- **Landing-page wordmark:** replace `assets/logo-light-full-name.svg` (or set
  the `WORDMARK_FILE` env var). Served at `/wordmark`.

## Landing page copy & colors (`config.json` → `server`)
Every piece of landing text and the color scheme is config. All fields are
optional — leave one out and it falls back to a generic default built from your
`name` (so an un-customized deploy never shows anyone else's words).

```json
"server": {
  "name": "Your Playbooks",
  "website_url": "https://your-site.com",
  "icon_url": "/logo",

  "eyebrow": "Your Co · MCP Server",
  "headline": "Your team has the tools. Now give them the *system*.",
  "tagline": "One or two sentences on what this server is and who it's for.",
  "cta_label": "Learn more",
  "footer": "© Your Company",

  "theme": {
    "background": "#2b0833",
    "accent": "#c99bf7"
  }
}
```

| Field | What it controls | Default if omitted |
|---|---|---|
| `eyebrow` | Small label above the headline | `"MCP Server"` |
| `headline` | The big hero line. Wrap a word in `*asterisks*` to render it in the **italic accent** style. | `"{name}, as *tools* in your chat."` |
| `tagline` | The paragraph under the headline | A generic line using your `name` |
| `cta_label` | The button text (button only shows if `website_url` is set) | `"Learn more"` |
| `footer` | The footer line | `"© {name}"` |
| `theme.background` | Base (dark) color — the page builds the gradient from it | `#2b0833` |
| `theme.accent` | Highlight color (eyebrow, the accent word, section labels) | `#c99bf7` |

**Colors:** just the two. The gradient, muted text, and card tints are all
derived from `background`, so you only pick two values. Use hex (`#1a2b3c`) or
`rgb(...)`/`hsl(...)`. The design assumes a **dark** background with light text;
pick a dark base color. (Anything that isn't a valid color is ignored and the
default is used.)

After changing branding, redeploy, then in Claude Desktop **remove and re-add**
the connector so it re-fetches the icon and tool list (a plain reconnect keeps
the old cache).

## The sign-in screen (WorkOS AuthKit)

There are **two** branded surfaces. The landing page above is yours (via
`config.json`). The **sign-in screen** people see when they click *Connect* is
hosted by WorkOS, so you brand it in the **WorkOS dashboard → Branding** — not in
this repo.

Set it in the **same WorkOS environment** you deployed with (Staging or
Production). Branding is per-environment, so if you later move Staging →
Production, redo it there.

What you can customize in the **Branding** section:
- **Assets:** logo (160×160+), logo icon (square), favicon (32×32+).
- **Colors:** page background, button background, button text, and link color —
  with separate **light / dark** values.
- **Display name**, **corner radius**, and **font** (from Google Fonts).
- **Appearance:** force light or dark, or follow the user's OS.
- **Copy:** the page title and sign-in/sign-up link text (auto-translated).
- **Layout:** centered single column, or a split two-column with your own
  HTML/CSS content panel.
- **Legal links** (privacy + terms URLs), optional sign-up name fields, a
  "last used" sign-in badge, and global **custom CSS**.
- A **custom domain** for the sign-in page (so it's on your domain instead of
  `*.authkit.app`) is WorkOS's paid add-on (~$99/mo) — optional.

This is the first screen your clients see, so a logo + your colors here go a long
way before you share.
