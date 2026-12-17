"""Verify one explicitly selected Hokio Public URL using the installed agent."""
import argparse
import http.client
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import urlsplit

DOMAIN = re.compile(r"https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.urls\.hokio\.top/?")
LIMIT = 4 * 1024 * 1024


class ShareError(Exception):
    pass


class AgentOffline(ShareError):
    pass


def windows_idle():
    if os.name != "nt":
        return False
    listing = subprocess.run(
        [str(Path(os.environ["SystemRoot"]) / "System32" / "tasklist.exe"),
         "/FI", "IMAGENAME eq hokio.exe", "/FO", "CSV", "/NH"],
        capture_output=True, timeout=10)
    return (listing.returncode == 0 and bool(listing.stdout.strip())
            and b"hokio.exe" not in listing.stdout.lower())


def agent():
    # Do not let the current project shadow an installed executable on Windows.
    for base in os.get_exec_path():
        if not os.path.isabs(base) or Path(base).resolve() == Path.cwd().resolve():
            continue
        exe = Path(base) / ("hokio.exe" if os.name == "nt" else "hokio")
        if exe.is_file() and os.access(exe, os.X_OK):
            return str(exe)
    raise ShareError("Install Hokio from https://hokio.dev/downloads and reopen the terminal.")


def read_status(exe):
    result = subprocess.run([exe, "status"], capture_output=True, timeout=10,
                            encoding="utf-8", errors="replace")
    if result.returncode:
        raise ShareError("Cannot read Hokio status. Check 'hokio status' privately.")
    return result.stdout


def profile(status, port):
    def field(label):
        values = re.findall(r"^" + re.escape(label) + r":[ \t]*(.*)$", status, re.M)
        if len(values) != 1:
            raise ShareError("Expected exactly one configured Public URL. Check 'hokio status'.")
        return values[0].strip()

    url = field("Public URL")
    if not DOMAIN.fullmatch(url):
        raise ShareError("Expected a standard HTTPS Public URL on urls.hokio.top.")
    if field("URL target").rstrip("/") not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
        raise ShareError("The configured URL targets a different app. No port was changed.")
    return url.rstrip("/"), field("Runtime").split(" ")[0].lower()


def probe(origin, path):
    parsed = urlsplit(origin)
    public = parsed.scheme == "https"
    label = "Public URL" if public else "Local app"
    conn_type = http.client.HTTPSConnection if public else http.client.HTTPConnection
    conn = conn_type(parsed.hostname, parsed.port, timeout=6)
    try:
        conn.request("GET", path, headers={"Accept-Encoding": "identity",
                                           "Cache-Control": "no-cache"})
        response = conn.getresponse()
        if public and response.status == 503:
            page = response.read(32768).lower()
            if b"agent offline" in page or b"agent_offline" in page:
                raise AgentOffline("Hokio reports Agent offline. Check the running agent or use --start.")
            raise ShareError("Public URL returned HTTP 503. Check the agent and link status.")
        if response.status != 200:
            raise ShareError(f"{label} returned HTTP {response.status}. Use a stable HTTP 200 path.")
        data = response.read(LIMIT + 1)
        if not data or len(data) > LIMIT:
            raise ShareError("Choose a non-empty response up to 4 MiB.")
        return data
    except (OSError, http.client.HTTPException) as exc:
        raise ShareError(f"{label} did not respond successfully ({type(exc).__name__}).") from None
    finally:
        conn.close()


def matches(local, remote):
    # Only tolerate the known Cloudflare analytics tag appended after intact HTML.
    if remote == local:
        return True
    if not local.rstrip().lower().endswith(b"</html>") or not remote.startswith(local):
        return False
    tail = remote[len(local):].strip()
    return bool(re.fullmatch(
        rb'<script type="module" src="https://static\.cloudflareinsights\.com/beacon\.min\.js/[a-zA-Z0-9]+"'
        rb' integrity="[a-zA-Z0-9+/=-]+" data-cf-beacon=\x27[^<>\x27]{1,1024}\x27'
        rb' crossorigin="anonymous"></script>', tail))


def verify(exe, port, path, status, start=False, expected=None):
    url, state = profile(status, port)
    if expected and url != expected.rstrip("/"):
        raise ShareError("The selected MCP link differs from the local URL. Check the workspace.")
    local = probe(f"http://127.0.0.1:{port}", path)
    result = None
    if state == "online":
        try:
            result = probe(url, path)
        except AgentOffline:
            if not start or not windows_idle():
                raise
            state = "stopped"
    if state == "stopped" and start:
        if (not re.search(r"(?im)^mode: standalone service[ \t]*$", status)
                or re.search(r"(?im)^(webhook|websocket)\b", status)):
            raise ShareError("Start this multi-service or embedded agent yourself.")
        if os.name == "nt" and not windows_idle():
            raise ShareError("Another Hokio process may already be active. Check it first.")
        launch = subprocess.run([exe, "service", "start"], capture_output=True, timeout=15)
        if launch.returncode:
            raise ShareError("Could not start the service. Run 'hokio run' in a separate terminal.")
        print("Requested Hokio service start. It can keep running after this check.", file=sys.stderr)
        state = "connecting"
    if state == "connecting":
        for delay in (1, 2, 3, 4, 5):
            time.sleep(delay)
            current, state = profile(read_status(exe), port)
            if current != url:
                raise ShareError("Public URL changed during startup.")
            if state == "online":
                try:
                    result = probe(url, path)
                    break
                except AgentOffline:
                    continue
    if result is None:
        raise ShareError("Agent offline. Start Hokio or use --start for an installed URL-only service.")
    if not matches(local, result):
        raise ShareError("Response mismatch. Try --path /health with a stable, public response.")
    print(url + (path if path != "/" else ""), flush=True)
    print("Verified HTTP 200 and matching local/public content.", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", type=int, help="HTTP loopback port to share")
    parser.add_argument("--path", default="/", help="Safe GET path to verify (no query)")
    parser.add_argument("--expect-url", help="Optional exact URL from your Hokio MCP workspace")
    parser.add_argument("--start", action="store_true", help="Start the installed URL-only service if idle")
    parser.add_argument("--setup", action="store_true", help="Pair in your private terminal on first use")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Port must be 1–65535.")
    if not re.fullmatch(r"/[a-zA-Z0-9._/-]{0,255}", args.path) or "//" in args.path or ".." in args.path:
        parser.error("Use a plain local path such as / or /health.")
    exe = agent()
    status = read_status(exe)
    if "Status: not configured" in status:
        if not args.setup or not sys.stdin.isatty():
            raise ShareError("Pair privately using 'hokio setup'. Choose Public URL and the app port.")
        probe(f"http://127.0.0.1:{args.port}", args.path)
        print(f"Choose Public URL only and enter port {args.port}. Enter your code here, never in chat.")
        if subprocess.call([exe, "setup"]):
            raise ShareError("Pairing did not complete.")
        status = read_status(exe)
    verify(exe, args.port, args.path, status, args.start, args.expect_url)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (ShareError, OSError, subprocess.TimeoutExpired) as err:
        print(f"Hokio Share: {err}", file=sys.stderr)
        sys.exit(1)
