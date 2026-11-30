# Branding

Everything visual is served by the app and configured in `playbooks.json` +
`assets/` — no code changes.

- **Logo / connector icon:** replace `assets/logo.png` (square PNG recommended).
  Served at `/logo` and `/favicon.ico`, and advertised in the MCP
  `serverInfo.icons`. Referenced via `server.icon_url: "/logo"` in `playbooks.json`.
- **Landing-page wordmark:** replace `assets/logo-light-full-name.svg` (or set
  the `WORDMARK_FILE` env var). Served at `/wordmark`.
- **Landing page copy + link:** edit `server.name`, `server.instructions`, and
  `server.website_url` in `playbooks.json`. The playbook list on the page is
  generated automatically from your playbooks.

After changing branding, redeploy, then in Claude Desktop **remove and re-add**
the connector so it re-fetches the icon and tool list (a plain reconnect keeps
the old cache).
