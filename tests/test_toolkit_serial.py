# SPDX-License-Identifier: GPL-3.0-only
"""Toolkit Serial with temporary logs, a loopback HTTP listener and a framed guest fixture."""
from http.client import HTTPConnection
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
import aw_serial
from test_aw_terminal import Game
import toolkit_serial


class SerialTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.logs = Path(folder.name)
        self.hub = toolkit_serial.SerialHub(self.logs, port=1234)
        self.addCleanup(self.hub.close)

    def test_saved_files_and_live_tail_are_read_only(self):
        api = self.hub.api
        name = 'demo.log.session'
        path = self.logs / name
        path.write_bytes(b'one\r\n')
        (self.logs / 'demo.log.timeline').write_bytes(b'{}\n')
        (self.logs / 'private').write_bytes(b'private')
        (self.logs / '.hidden.session').write_bytes(b'hidden')
        (self.logs / 'dir.session').mkdir()
        bad = ['.hidden.session', 'private', 'dir.session', '../demo.log.session', 'a\\b.session']
        if sys.platform.startswith('linux'):
            (self.logs / 'link.session').symlink_to(path)
            bad.append('link.session')
        with patch.object(aw_serial.socket, 'create_connection') as start:
            self.assertEqual(api('status', {})['state'], 'idle')
            self.assertEqual({f['name'] for f in api('logs', {})['logs']}, {name, 'demo.log.timeline'})
            for item in bad:
                with self.subTest(name=item), self.assertRaises(ValueError):
                    api('read', {'name': item, 'offset': 0})
            first = api('read', {'name': name, 'offset': 0})
            self.assertEqual((first['offset'], first['size']), (5, 5))
            with path.open('ab') as output:
                output.write(b'two\n')
            new = api('read', {'name': name, 'offset': first['offset']})
            self.assertEqual((new['text'], new['offset'], new['size']), ('two\n', 9, 9))
            self.assertEqual(api('read', {'name': name, 'offset': 9})['text'], '')
            start.assert_not_called()

    def test_bad_code_cannot_open_port(self):
        with patch.object(aw_serial.socket, 'create_connection') as start:
            with self.assertRaises(ValueError):
                self.hub.api('connect', {'code': 'incorrect'})
            start.assert_not_called()
        self.assertEqual(list(self.logs.iterdir()), [])

    def test_logs_only(self):
        with patch.object(aw_serial.socket, 'create_connection') as start:
            hub = toolkit_serial.SerialHub(self.logs)
            self.addCleanup(hub.close)
            with self.assertRaises(ValueError):
                hub.api('connect', {'code': hub.code})
            start.assert_not_called()

    def until(self, condition):
        end = time.monotonic() + 3
        while not condition():
            if time.monotonic() > end:
                self.fail('Timed out with bridge state ' + self.hub.api('status', {})['state'])
            time.sleep(.01)

    def test_one_controller_and_real_bridge(self):
        guest, api, code = Game(), self.hub.api, self.hub.code
        with patch.object(aw_serial.socket, 'create_connection', return_value=guest) as start:
            token = api('connect', {'code': code})['token']
            self.until(lambda: api('status', {})['state'] == 'live')
            status = api('status', {})
            for private in (code, token):
                self.assertNotIn(private, json.dumps(status))
            with self.assertRaises(ValueError):
                api('connect', {'code': code})
            with self.assertRaises(ValueError):
                api('disconnect', {'token': 'other'})
            for text in ('', 'dbg status\ndbg ver', 'echo a;b', 'a' * 256, 'é', '/script walk.awdbg', '/quit'):
                with self.subTest(text=text), self.assertRaises(ValueError):
                    api('command', {'token': token, 'text': text})
            with self.assertRaises(ValueError):
                api('command', {'token': 'other', 'text': 'dbg status'})
            self.assertEqual(guest.commands, [])
            self.assertTrue(api('command', {'token': token, 'text': 'dbg status'})['queued'])
            session = self.logs / status['session']
            self.until(lambda: b'accepted ser_' in session.read_bytes())
            self.until(lambda: not api('status', {'token': token})['busy'])
            self.assertTrue(api('command', {'token': token, 'text': '/state'})['queued'])
            self.until(lambda: b'state OK' in session.read_bytes())
            self.assertTrue(api('disconnect', {'token': token})['closing'])
            self.until(lambda: api('status', {})['state'] == 'closed')
            with self.assertRaises(ValueError):
                api('command', {'token': token, 'text': 'dbg ver'})
            with self.assertRaises(ValueError):
                api('connect', {'code': code})
            self.assertEqual(start.call_count, 1)
            self.assertEqual(start.call_args.args[0], ('127.0.0.1', 1234))
        self.assertEqual(guest.commands, [b'dbg status'])
        timeline = session.with_suffix('.timeline').read_bytes()
        events = {json.loads(row)['event'] for row in timeline.splitlines()}
        self.assertTrue({'OPEN', 'READY', 'INPUT', 'ACCEPTED', 'RX', 'CLOSE'} <= events)
        for private in (code, token):
            self.assertNotIn(private.encode('ascii'), timeline + session.read_bytes())

    def test_loopback_http(self):
        origin = 'http://localhost:8090'
        server = toolkit_serial.make_server(self.hub, origin=origin, port=0)
        self.addCleanup(server.server_close)
        worker = threading.Thread(target=server.serve_forever, args=(.02,), daemon=True)
        worker.start()
        self.addCleanup(worker.join, 2)
        self.addCleanup(server.shutdown)
        host, port = server.server_address
        self.assertEqual(host, '127.0.0.1')

        def request(headers, body='{}', method='POST'):
            client = HTTPConnection(host, port, timeout=2)
            try:
                client.request(method, '/status', body, headers)
                response = client.getresponse()
                return response.status, response.getheader('Access-Control-Allow-Origin'), response.read()
            finally:
                client.close()

        good = {'Origin': origin, 'Content-Type': 'application/json'}
        # The Toolkit and the local companion use different ports. A real browser preflights JSON.
        preflight = {'Origin': origin, 'Access-Control-Request-Method': 'POST',
                     'Access-Control-Request-Headers': 'content-type'}
        status, allowed, _ = request(preflight, '', 'OPTIONS')
        self.assertIn(status, (200, 204))
        self.assertEqual(allowed, origin)
        status, allowed, body = request(good)
        self.assertEqual((status, allowed, json.loads(body)['state']), (200, origin, 'idle'))
        for change in ({'Origin': 'http://localhost:8091'}, {'Host': 'other.invalid'}, {'Content-Type': 'text/plain'}):
            with self.subTest(change=change):
                self.assertGreaterEqual(request(dict(good, **change))[0], 400)
        self.assertGreaterEqual(request({'Content-Type': 'application/json'})[0], 400)
        self.assertGreaterEqual(request(good, '{')[0], 400)

    @unittest.skipUnless(shutil.which('node'), 'Node.js unavailable')
    def test_serial_page(self):
        result = subprocess.run([shutil.which('node'), str(ROOT / 'tests/test_toolkit_serial.js')],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
