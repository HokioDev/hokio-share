# Hokio for Codex, Claude Code and OpenCode

Ask your coding assistant to **share the demo running on port 3000 and verify the link**. Hokio checks the response from your computer against the HTTPS response before returning the URL.

The plugin combines two features.

- **Hokio Share** uses an existing Public URL on your computer. It works on Free without signing into MCP. Start your local app, pair the [Hokio agent](https://hokio.dev/downloads) once with `hokio setup` and keep the app and agent running.
- **Hokio workspace** uses a local MCP adapter to read device status and Public URL, Webhook and WebSocket links. This optional feature requires [Scale](https://hokio.dev/pricing) and browser consent. It cannot change your links or start a device.

## Install the plugin

Use a local session on the computer running your app. Install Python 3.9 or newer, with `python` on your PATH. On systems that only provide `python3`, use a Python environment with the `python` command. Git is needed to fetch the plugin. You only need one installation method per client.

### Codex

```sh
codex plugin marketplace add m-nader90/hokio-share
codex plugin add hokio@hokio-tools
```

Start a fresh session. Ask “Use Hokio to share the local preview on port 3000” or select `hokio:hokio-share` from the skills list.

### Claude Code

```sh
claude plugin marketplace add m-nader90/hokio-share
claude plugin install hokio@hokio-tools
```

Start a new session and run `/hokio:hokio-share 3000`.

### OpenCode

Clone once outside the app directory. Supply the project directory as the last argument.

```sh
git clone https://github.com/m-nader90/hokio-share.git
python hokio-share/opencode.py /path/to/your/app
```

Reopen the project in OpenCode and run `/hokio-share 3000`. Check the connection with `opencode mcp list`. Keep the clone in place. The installer adds a skills path, one command and one local MCP server to the project's `opencode.json`. It preserves unrelated JSON values and refuses conflicting Hokio entries or JSONC. Keep the generated machine-specific paths out of source control.

## Optional workspace sign-in

Ask “Connect my Hokio workspace with connect_workspace” and review the permissions in your browser. A local callback on `127.0.0.1:19876` completes OAuth with PKCE. The process keeps its short-lived access token in memory. It does not store credentials or use refresh tokens. Ask “Which devices are online?” or “Find the Public URL for my demo device.” Lists return the first 25 items. To clear the in-memory connection, use `disconnect_workspace`. Restarting your assistant also ends the local session. This does not revoke existing links.

Workspace requests go to `mcp.hokio.top` and results are visible to your assistant. Sharing checks your local HTTP endpoint and your public HTTPS endpoint. It does not send the app body through the workspace adapter. Review [Hokio privacy](https://hokio.dev/privacy) and your coding tool's data settings before use.

## Skill-only alternative

If you installed the plugin above, skip this section. The standalone skill has no bundled MCP server.

| In a local session | Type |
| --- | --- |
| Claude Code | `/hokio-share 3000` |
| Codex | `$hokio-share 3000` |

The skill uses your existing Hokio Public URL. It checks the configured port and compares a local GET with a real HTTPS GET before returning a link. An “online” status alone is insufficient.

**Public access:** the whole app on that port may be reachable. Use test data and a preview intended for others. Avoid admin consoles, secrets and debug servers. The skill returns a link to you and never messages a recipient.

### Install just the skill

With Node.js installed, run this [Skills.sh](https://skills.sh/m-nader90/hokio-share/hokio-share) command in the project folder and choose your coding tool when prompted.

```sh
npx skills add https://hokio.dev --skill hokio-share
```

The command installs the Share skill from Hokio’s domain and checks the archive against its SHA-256 digest. It does not install the full plugin. You still need a paired Hokio agent and a running local app. For optional read-only workspace access, see [Hokio in the official MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/dev.hokio%2Fhokio/versions/latest) and the [Scale setup guide](https://hokio.dev/guides/read-only-mcp).

### Alternative installation without Node.js

You need Python 3.9+ and [Hokio](https://hokio.dev/downloads) on the computer running the app. The helper uses only the Python standard library. The skill is free under MIT. Hokio accounts have [plan limits](https://hokio.dev/pricing). A Free account with one assigned Public URL works without MCP.

```sh
git clone https://github.com/m-nader90/hokio-share.git
cd hokio-share
python install.py both
```

Use `py -3` on Windows or `python3` on Linux if needed. Choose `claude` or `codex` instead of `both` to install just one. The installer copies three files into each selected personal skills folder. It leaves modified installations untouched. Start a new session to pick up the skill.

## Try it with a safe local app

1. In the checkout, run `python examples/preview.py 3000`. Use an available port that matches your Hokio profile. The sample serves only a color picker on loopback and stops after 30 minutes.
2. **First time only:** [create a free account](https://hokio.dev/signup), verify your email and run `hokio setup` in your own terminal. Enter the pairing code privately, choose Public URL if asked and enter the same port. Run `hokio run` in a separate terminal, or use an already installed Hokio service. Skip pairing if `hokio status` already shows the right target.
3. Ask your local assistant with the command above. Open the resulting link on another network and compare the build code shown in the page with the one in your terminal. Try the three colors.
4. Keep your app and Hokio running while sharing. Ctrl+C stops the sample. The link stays assigned. If the agent remains online, a different app started on the same port could become public too. Only stop a dedicated service you own with `hokio service stop` if it is safe to stop everything it serves.

[Public URL guide](https://hokio.dev/guides/local-url) · [Claude Code skills](https://code.claude.com/docs/en/skills) · [Codex skills](https://developers.openai.com/codex/skills/)

## Terminal and troubleshooting

From the repository root:

```sh
python plugins/hokio/skills/hokio-share/scripts/share.py 3000 --start
```

The command writes the verified link to stdout and diagnostics to stderr. Without `--start` it only checks. With `--start`, an installed, stopped standalone URL-only service may start and stay running, even if verification fails. On Windows, an explicit offline response plus no running Hokio process can recover a stale online status. It never installs a service or changes a saved port. If no service is installed, start `hokio run` yourself.

- **Pairing:** `--setup` is an optional interactive shortcut in your own terminal for an unconfigured profile. Authentication still requires you. Never paste connection codes into a chat.
- **Port mismatch:** run your preview on the configured port or deliberately configure a separate environment. The helper refuses silent changes.
- **Verification:** a safe HTTP GET path must return 200 and a stable non-empty body up to 4 MiB. Redirects are never followed. If your app generates different HTML per request, use `--path /health` for a deterministic public endpoint. Only that path is verified. The check accepts an intact HTML document with a recognized Cloudflare analytics suffix. The skill adds no scripts to your app.
- **Optional Hokio MCP:** if connected and authorized, the assistant can use `list_public_url_links`, `get_public_url` and `get_device_status` to match a named workspace link and pass its address as `--expect-url`. The helper checks it against the local agent before any network request. MCP access is read-only. Local sharing works independently.
- **Uninstall:** remove only the installed `hokio-share` folder under `~/.claude/skills` or `~/.agents/skills`. This leaves your Hokio profile and public link alone.

## MCP Registry

The primary record is [dev.hokio/hokio](https://registry.modelcontextprotocol.io/v0.1/servers/dev.hokio%2Fhokio/versions/latest). The root server.json describes the hosted read-only service, which has a separate version from the coding plugin. Publishing it requires domain verification. The manual GitHub workflow targets only the previous GitHub namespace in registry/github.

## Development

Run `python -m unittest discover -s tests -v`. Tests use an ephemeral loopback server and simulated agent and edge responses. They do not need Hokio credentials or a public tunnel.
