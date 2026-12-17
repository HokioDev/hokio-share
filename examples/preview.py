"""A local-only demo serving one self-contained page. Never serves your files."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import secrets
import time

PAGE = b"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hokio | Color study</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0b111a;color:white;
font:16px/1.5 system-ui;display:grid;place-items:center;min-height:100svh}
main{width:min(90vw,520px);padding:32px 0}header,footer{display:flex;
align-items:center;justify-content:space-between;gap:12px}b{font-size:24px}
i{background:#82b9ff;padding:2px 9px;border-radius:7px;color:#0b111a;font-style:normal}
small{color:#acc1d8}h1{font-size:clamp(28px,7vw,46px);letter-spacing:-.05em;margin-bottom:12px}
figure{margin:20px 0;aspect-ratio:1.6;position:relative;overflow:hidden;
background:linear-gradient(#253657,var(--tone));border-radius:20px}
figure:before{content:"";position:absolute;inset:19% 0 auto;margin:auto;width:32%;
aspect-ratio:1;border-radius:100%;background:#fff8dc;box-shadow:0 0 70px var(--tone)}
figure:after{content:"";position:absolute;inset:48% 0 0;background:linear-gradient(#13264333,#0a1124),
repeating-linear-gradient(176deg,#11224c44 0 2px,transparent 3px 7px)}
button{cursor:pointer;background:#182539;color:white;border:1px solid #446080;
border-radius:10px;padding:10px 14px;font:inherit}button[aria-pressed=true]{border-color:white}
nav{display:flex;flex-wrap:wrap;gap:8px}footer{margin-top:32px;color:#acc1d8;font-size:13px}
</style>
<main><header><b><i>H</i> hokio.</b><small>Live preview</small></header>
<h1>Pick a sunset.</h1><figure style="--tone:#ff915d" aria-label="Sun over the ocean"></figure>
<nav aria-label="Sky color">
<button aria-pressed="true" data-tone="#ff915d">Apricot</button>
<button aria-pressed="false" data-tone="#b59afa">Lilac</button>
<button aria-pressed="false" data-tone="#49d7bd">Lagoon</button></nav>
<footer>Served by your local app <code>Build {{build}}</code></footer></main>
<script>
const buttons=document.querySelectorAll('button');
buttons.forEach(b=>b.onclick=()=>{
 document.querySelector('figure').style.setProperty('--tone',b.dataset.tone);
 buttons.forEach(x=>x.setAttribute('aria-pressed',String(x===b)));
});
</script></html>"""


class Preview(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(self.server.page)))
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; "
                         "script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(self.server.page)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("port", type=int, nargs="?", default=3000)
    parser.add_argument("--minutes", type=int, default=30)
    args = parser.parse_args()
    build = secrets.token_hex(4)
    with ThreadingHTTPServer(("127.0.0.1", args.port), Preview) as server:
        server.page = PAGE.replace(b"{{build}}", build.encode())
        server.timeout = 1
        end = time.monotonic() + args.minutes * 60
        print(f"Preview http://127.0.0.1:{args.port}/ build {build} for {args.minutes} min", flush=True)
        try:
            while time.monotonic() < end:
                server.handle_request()
        except KeyboardInterrupt:
            pass
