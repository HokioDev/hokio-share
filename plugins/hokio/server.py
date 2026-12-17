"""Local stdio adapter for the hosted, read-only Hokio MCP. Python 3.9+."""
import base64
import hashlib
import json
import secrets
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

SITE = "https://hokio.dev"
RESOURCE = "https://mcp.hokio.top/mcp"
CLIENT = "hokio-desktop-plugin"
CALLBACK = "http://127.0.0.1:19876/callback"
SCOPES = "devices:read urls:read webhooks:read websockets:read"
PROTOCOL = "2025-06-18"
LIMIT = 2 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def post(url, data, headers):
    req = Request(url, data=data, headers=headers)
    with build_opener(NoRedirect).open(req, timeout=12) as response:
        raw = response.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("Response too large")
        return json.loads(raw) if raw else {}


def authorize():
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    query = dict(client_id=CLIENT, redirect_uri=CALLBACK, response_type="code",
                 resource=RESOURCE, scope=SCOPES, state=state,
                 code_challenge_method="S256", code_challenge=challenge)
    codes = []

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def handle(self):
            self.connection.settimeout(3)
            super().handle()

        def do_GET(self):
            target = urlsplit(self.path)
            args = parse_qs(target.query)
            valid = (self.headers.get("Host") == urlsplit(CALLBACK).netloc
                     and target.path == "/callback" and args.get("state") == [state]
                     and args.get("iss", [SITE]) == [SITE]
                     and len(args.get("code", [])) == 1 and "error" not in args)
            if valid:
                codes.append(args["code"][0])
            self.send_response(200 if valid else 400)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Type", "text/plain")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(b"Return to your coding assistant." if valid else b"Authorization not completed.")

    class Loopback(HTTPServer):
        allow_reuse_address = False

        def handle_error(self, request, client_address):
            pass

    with Loopback(("127.0.0.1", 19876), Callback) as server:
        server.timeout = 1
        if not webbrowser.open(SITE + "/oauth/authorize?" + urlencode(query)):
            raise RuntimeError("No browser")
        deadline = time.monotonic() + 80
        while not codes and time.monotonic() < deadline:
            server.handle_request()
    if not codes:
        raise RuntimeError("Sign-in cancelled")
    form = dict(grant_type="authorization_code", client_id=CLIENT, code=codes[0],
                redirect_uri=CALLBACK, code_verifier=verifier, resource=RESOURCE)
    result = post(SITE + "/oauth/token", urlencode(form).encode(),
                  {"Content-Type": "application/x-www-form-urlencoded"})
    return result["access_token"], time.monotonic() + int(result["expires_in"]) - 10


def remote(token, method, params, ident=1):
    message = {"jsonrpc": "2.0", "method": method, "params": params}
    if ident is not None:
        message["id"] = ident
    reply = post(RESOURCE, json.dumps(message).encode(), {
        "Accept": "application/json, text/event-stream", "Content-Type": "application/json",
        "MCP-Protocol-Version": PROTOCOL, "Authorization": "Bearer " + token})
    if ident is None:
        return {}
    if reply.get("id") != ident or "result" not in reply:
        raise ValueError("Unexpected MCP response")
    return reply["result"]


def tool(name, description, field=None):
    schema = {"type": "object", "additionalProperties": False, "properties": {}}
    if field:
        schema.update(properties={field: {"type": "string", "format": "uuid"}}, required=[field])
    return dict(name=name, description=description, inputSchema=schema,
                annotations={"readOnlyHint": name != "connect_workspace", "openWorldHint": True})


TOOLS = [
    tool("connect_workspace", "Only on an explicit sign-in request, open Hokio OAuth for a Scale workspace. Local sharing needs no OAuth."),
    tool("disconnect_workspace", "Forget this process's workspace authorization. Does not disconnect devices."),
    tool("list_devices", "List the first 25 devices in the connected workspace."),
    tool("get_device_status", "Read one Hokio device's connection status.", "device_id"),
    tool("list_public_url_links", "List the first 25 Public URL links."),
    tool("get_public_url", "Find one Public URL by link ID.", "link_id"),
    tool("list_webhook_links", "List the first 25 Webhook links."),
    tool("get_webhook_url", "Find one Webhook URL by endpoint ID.", "endpoint_id"),
    tool("list_websocket_links", "List the first 25 WebSocket links."),
    tool("get_websocket_url", "Find one WebSocket URL by link ID.", "link_id"),
]
SCHEMAS = {t["name"]: t["inputSchema"] for t in TOOLS}


def result(text, failed=False):
    return {"content": [{"type": "text", "text": text}], "isError": failed}


class Session:
    token = None
    expiry = 0

    def call(self, name, args):
        import uuid
        if name not in SCHEMAS or not isinstance(args, dict) or set(args) != set(SCHEMAS[name]["properties"]):
            return result("Unknown tool or invalid arguments.", True)
        if any(not isinstance(v, str) or str(uuid.UUID(v)) != v.lower() for v in args.values()):
            return result("A valid Hokio ID is required.", True)
        if name == "disconnect_workspace":
            self.token = None
            return result("Local session cleared. Your devices are unchanged.")
        if name == "connect_workspace":
            self.token = None
            token, expiry = authorize()
            remote(token, "initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                   "clientInfo": {"name": "hokio", "version": "1.0.0"}})
            remote(token, "notifications/initialized", {}, None)
            available = remote(token, "tools/list", {}, 2)
            if not {"list_devices", "list_public_url_links"} <= {t["name"] for t in available["tools"]}:
                return result("Hokio workspace tools unavailable.", True)
            self.token, self.expiry = token, expiry
            return result("Connected to Hokio with read-only access for this session.")
        if not self.token or self.expiry <= time.monotonic():
            self.token = None
            return result("Sign in with connect_workspace for Scale access. Local sharing works separately.", True)
        return remote(self.token, "tools/call", {"name": name, "arguments": args}, 3)

    def dispatch(self, message):
        method = message.get("method")
        params = message.get("params", {})
        if method == "initialize":
            version = params.get("protocolVersion")
            return {"protocolVersion": version if version in ("2024-11-05", "2025-03-26", "2025-11-25") else PROTOCOL,
                    "capabilities": {"tools": {}}, "serverInfo": {"name": "hokio", "version": "1.0.0"}}
        if method == "ping":
            return {}
        if method == "tools/list":
            return {"tools": TOOLS}
        if method == "tools/call":
            try:
                return self.call(params.get("name"), params.get("arguments", {}))
            except Exception:
                return result("Hokio could not complete the request. Check the item ID, Scale access and browser sign-in.", True)
        raise KeyError()


if __name__ == "__main__":
    session = Session()
    for line in sys.stdin.buffer:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if "id" not in request:
                continue
            reply["id"] = request["id"]
            reply["result"] = session.dispatch(request)
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        except Exception:
            reply["error"] = {"code": -32600, "message": "Invalid request"}
        print(json.dumps(reply), flush=True)
