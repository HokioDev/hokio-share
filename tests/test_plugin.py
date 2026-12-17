import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / 'plugins/hokio'
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(PLUGIN))
import opencode
import server


class TestPlugin(unittest.TestCase):
    def test_marketplace_sources(self):
        for name in ['.agents/plugins', '.claude-plugin']:
            m = json.loads((ROOT / name / 'marketplace.json').read_text())
            source = m['plugins'][0]['source']
            if isinstance(source, dict):
                source = source['path']
            self.assertEqual((ROOT / source).resolve(), PLUGIN)
        for platform in ('.codex-plugin', '.claude-plugin'):
            manifest = json.loads((PLUGIN / platform / 'plugin.json').read_text())
            self.assertEqual(manifest['name'], 'hokio')
            self.assertTrue((PLUGIN / manifest.get('mcpServers', '.mcp.json')).is_file())

    def test_stdio_discovery_and_signed_out(self):
        inputs = [('initialize', {'protocolVersion': '2025-06-18'}), ('tools/list', {}),
                  ('tools/call', {'name': 'list_public_url_links', 'arguments': {}})]
        data = ''.join(json.dumps(dict(jsonrpc='2.0', method=m, id=i, params=p)) + '\n'
                       for i, (m, p) in enumerate(inputs))
        run = subprocess.run([sys.executable, '-I', str(PLUGIN / 'server.py')], input=data,
                             capture_output=True, text=True, check=True, timeout=8)
        init, tools, signed_out = [json.loads(line)['result'] for line in run.stdout.splitlines()]
        self.assertEqual(init['serverInfo']['name'], 'hokio')
        self.assertEqual(len(tools['tools']), 10)
        self.assertTrue(signed_out['isError'])
        self.assertEqual(run.stderr, '')

    def test_auth_boundary(self):
        session = server.Session()
        with patch.object(server, 'authorize', return_value=('test-only', time.monotonic()+60)) as auth, \
                patch.object(server, 'remote', side_effect=[{}, {}, {'tools': server.TOOLS},
                                                           server.result('example')]) as remote:
            self.assertTrue(session.call('list_devices', {})['isError'])
            auth.assert_not_called()
            self.assertFalse(session.call('connect_workspace', {})['isError'])
            self.assertTrue(session.call('list_devices', {'url': 'invalid'})['isError'])
            self.assertTrue(session.call('delete_device', {})['isError'])
            self.assertEqual(session.call('list_devices', {}), server.result('example'))
            self.assertEqual(remote.call_count, 4)
            session.call('disconnect_workspace', {})
            self.assertIsNone(session.token)
            self.assertTrue(session.call('list_devices', {})['isError'])

    def test_reject_expired_and_bad_id(self):
        session = server.Session()
        session.token = 'expired'
        with patch.object(server, 'remote') as remote:
            self.assertTrue(session.call('list_devices', {})['isError'])
            self.assertTrue(session.dispatch({'method': 'tools/call', 'params': {
                'name': 'get_device_status', 'arguments': {'device_id': '../'}}})['isError'])
            remote.assert_not_called()

    def test_project_preserves_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            f = d/'opencode.json'
            f.write_text('{"mcp":{"existing":{"enabled":false}}}')
            opencode.configure(d, PLUGIN)
            first = f.read_bytes()
            opencode.configure(d, PLUGIN)
            self.assertEqual(f.read_bytes(), first)
            self.assertIn('existing', json.loads(first)['mcp'])
            f.write_text('{"mcp":{"hokio":{"enabled":false}}}')
            with self.assertRaises(SystemExit):
                opencode.configure(d, PLUGIN)
            self.assertFalse(json.loads(f.read_bytes())['mcp']['hokio']['enabled'])
