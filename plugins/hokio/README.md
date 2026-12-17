# Hokio

Share a local demo from your coding session. Hokio Share checks that your assigned HTTPS link returns the same preview as the app on your computer. If the responses differ, it reports the problem instead of handing you an unverified link.

## Share your first preview

1. Install Git, Python 3.9 or later (available as `python`) and the [Hokio agent](https://hokio.dev/downloads). Use a local session on the computer running the app.
2. Run `hokio setup` in your own terminal. Pair your device with a Public URL on your app's port. Keep the connection code out of chat. If you already paired the agent, check the port with `hokio status`.
3. Start a demo app, for example on port 3000. Run `hokio run` in a separate terminal if the agent is offline.
4. With the plugin installed, open a new Claude Code session and run `/hokio:hokio-share 3000`. Substitute your port. Keep the agent and app running while someone uses the link.

The Free plan supports sharing with one assigned Public URL. Use sample data and a port you intend to make public. The whole app on the configured port can be reachable, even when you check just one path.

## What runs on your computer

The Share skill runs a bundled Python helper. It reads the agent's status and makes HTTP GET requests to the local app and its assigned HTTPS address under `urls.hokio.top`. The helper compares responses locally and reports the URL and verification status to the assistant. On an explicit share request it can check for a running Windows agent and start an idle, installed Public URL service. That service can keep running after the check. Pairing is a separate interactive terminal operation.

## Optional workspace access

The included Python MCP server runs locally over standard input and output. Sharing a preview does not require workspace access. On Scale, ask to connect your Hokio workspace. The server opens a browser for OAuth authorization at `hokio.dev`, listens for a callback on `127.0.0.1:19876` and exchanges the code using PKCE. It holds the access token in memory.

Authorized lookups send MCP requests and their arguments to `https://mcp.hokio.top/mcp`. Device status and Public URL, Webhook and WebSocket details are visible to your assistant. These tools are read-only. Use `disconnect_workspace` to clear the local session. This leaves shared links running.

[Setup instructions](https://hokio.dev/#hokio-share) · [Privacy](https://hokio.dev/privacy) · [Source and support](https://github.com/m-nader90/hokio-share)
