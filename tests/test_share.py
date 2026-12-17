import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "plugins" / "hokio" / "skills" / "hokio-share" / "scripts"))
import share
import install
from examples.preview import Preview

URL = "https://sample.urls.hokio.top"
STATUS = f"""Public URL: {URL}
URL target: http://127.0.0.1:3000
Mode: standalone service
Runtime: online (url)
"""
STOPPED = STATUS.replace("online (url)", "stopped")


class Sharing(unittest.TestCase):
    def setUp(self):
        self.out = io.StringIO()
        self.err = io.StringIO()
        stdout = contextlib.redirect_stdout(self.out)
        stderr = contextlib.redirect_stderr(self.err)
        stdout.__enter__()
        stderr.__enter__()
        self.addCleanup(stdout.__exit__, None, None, None)
        self.addCleanup(stderr.__exit__, None, None, None)

    def test_online_with_mcp(self):
        with patch.object(share, "probe", return_value=b"test") as get, \
                patch.object(subprocess, "run") as launch:
            share.verify("hokio", 3000, "/", STATUS, True, URL)
            launch.assert_not_called()
            self.assertEqual([c.args for c in get.call_args_list],
                             [("http://127.0.0.1:3000", "/"), (URL, "/")])
        self.assertEqual(self.out.getvalue().strip(), URL)

    def test_mismatched_or_unsafe_target(self):
        with patch.object(share, "probe") as get:
            for status in [STATUS * 2, STATUS.replace("3000", "3001"),
                           STATUS.replace("127.0.0.1", "10.0.0.1"),
                           STATUS.replace(URL, URL + ".example.com"),
                           STATUS.replace(URL, URL + "/?secret=1"),
                           STATUS.replace(URL, "https://a@sample.urls.hokio.top"),
                           "Status: not configured"]:
                with self.assertRaises(share.ShareError):
                    share.verify("hokio", 3000, "/", status, True)
            with self.assertRaises(share.ShareError):
                share.verify("hokio", 3000, "/", STATUS, True, "https://other.urls.hokio.top")
            get.assert_not_called()

    def test_offline_and_wrong_app_have_no_success_output(self):
        with patch.object(subprocess, "run") as launch:
            for result in [share.AgentOffline("offline"), b"wrong page", share.ShareError("502")]:
                with patch.object(share, "probe", side_effect=[b"app", result]), \
                        self.assertRaises(share.ShareError):
                    share.verify("hokio", 3000, "/", STATUS)
            launch.assert_not_called()
        self.assertEqual(self.out.getvalue(), "")

    def test_no_automatic_multi_service_start(self):
        with patch.object(share, "probe", return_value=b"app"), \
                patch.object(subprocess, "run") as launch:
            for extra in ["Webhook: example", "WebSocket target: x", "WebSocket: sample"]:
                with self.assertRaises(share.ShareError):
                    share.verify("hokio", 3000, "/", STOPPED + extra, True)
            launch.assert_not_called()

    def test_stale_online_running_process(self):
        with patch.object(share, "probe", side_effect=[b"app", share.AgentOffline()]), \
                patch.object(share, "windows_idle", return_value=False), \
                patch.object(subprocess, "run") as launch, self.assertRaises(share.AgentOffline):
            share.verify("hokio", 3000, "/", STATUS, True)
        launch.assert_not_called()

    def test_stale_online_starts_once_when_idle(self):
        with patch.object(share, "windows_idle", return_value=True), \
                patch.object(share, "probe", side_effect=[b"app", share.AgentOffline(),
                                                        share.AgentOffline(), b"app"]), \
                patch.object(share, "read_status", return_value=STATUS), \
                patch.object(share.time, "sleep"), patch.object(subprocess, "run") as launch:
            launch.return_value.returncode = 0
            share.verify("hokio", 3000, "/check", STATUS, True)
            self.assertEqual(launch.call_count, 1)
            self.assertEqual(launch.call_args.args[0], ["hokio", "service", "start"])
        self.assertEqual(self.out.getvalue().strip(), URL + "/check")

    def test_no_start_when_app_down(self):
        with patch.object(share, "probe", side_effect=share.ShareError("offline")), \
                patch.object(subprocess, "run") as launch, self.assertRaises(share.ShareError):
            share.verify("hokio", 3000, "/", STOPPED, True)
        launch.assert_not_called()

    def test_stops_on_changed_link(self):
        with patch.object(share, "probe", return_value=b"app"), \
                patch.object(share, "read_status", return_value=STATUS.replace("sample", "changed")), \
                patch.object(share.time, "sleep"), self.assertRaises(share.ShareError):
            share.verify("hokio", 3000, "/", STATUS.replace("online", "connecting"))
        self.assertEqual(self.out.getvalue(), "")

    def test_html_suffix(self):
        page = b"<html>local</html>"
        tag = (b'<script type="module" src="https://static.cloudflareinsights.com/beacon.min.js/v123"'
               b' integrity="sha384-abc=" data-cf-beacon=\'{}\' crossorigin="anonymous"></script>')
        self.assertTrue(share.matches(page, page + tag))
        for body in [page + tag + b"more", page + tag.replace(b".com", b".com.fake"),
                     b"<html>other</html>" + tag, page + b"<script>bad()</script>"]:
            self.assertFalse(share.matches(page, body))

    def test_live_loopback_and_404(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Preview) as server:
            server.page = b"sample"
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                origin = "http://127.0.0.1:" + str(server.server_port)
                self.assertEqual(share.probe(origin, "/"), b"sample")
                with self.assertRaisesRegex(share.ShareError, "404"):
                    share.probe(origin, "/private")
            finally:
                server.shutdown()
                t.join()

    def test_private_pairing_required(self):
        with patch.object(share, "agent", return_value="hokio"), \
                patch.object(share, "read_status", return_value="Status: not configured"), \
                patch.object(sys, "argv", ["share.py", "3000", "--setup"]), \
                patch.object(sys.stdin, "isatty", return_value=False), \
                patch.object(subprocess, "call") as setup, self.assertRaises(share.ShareError):
            share.main()
        setup.assert_not_called()

    def test_no_untrusted_path(self):
        for args in [["0"], ["65536"], ["3000", "--path", "//other"],
                     ["3000", "--path", "/?token=example"], ["3000", "--path", "/../private"]]:
            with patch.object(sys, "argv", ["share.py", *args]), self.assertRaises(SystemExit):
                share.main()

    def test_install_both_and_preserve_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            install.install(home, "both")
            install.install(home, "both")
            for base in [".claude", ".agents"]:
                path = home / base / "skills" / "hokio-share"
                for f in install.FILES:
                    self.assertEqual((path / f).read_bytes(), (install.SOURCE / f).read_bytes())
            (path / "SKILL.md").write_text("custom")
            with self.assertRaises(SystemExit):
                install.install(home, "both")
            self.assertEqual((path / "SKILL.md").read_text(), "custom")
