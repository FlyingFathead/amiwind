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
from test_aw_terminal import Game, Ring
import toolkit_serial


class Gate:
    """Hold the bridge at one point. Each side waits for the other, 3 s at most. Nothing here measures time."""

    def __init__(self):
        self.reached, self.release = threading.Event(), threading.Event()

    def hold(self):
        self.reached.set()
        if not self.release.wait(3):
            raise AssertionError('the test never released the bridge')


class HeldGame(Game):
    """The framed guest, stopped after it has taken one request. With lost set the link drops there and stays down."""

    def __init__(self, op):
        super().__init__()
        self.op, self.gate, self.lost, self.armed = op, Gate(), False, threading.Event()

    def sendall(self, data):
        if self.lost:
            raise ConnectionResetError('link lost')
        super().sendall(data)
        if self.armed.is_set() and not self.gate.reached.is_set() and aw_serial.decode(data)[1] == self.op:
            self.gate.hold()
            if self.lost:
                raise ConnectionResetError('link lost')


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

    def pair(self):
        """Connect the tab with the code on the host and wait until the bridge asks for its first command."""
        token = self.hub.api('connect', {'code': self.hub.code})['token']
        self.until(lambda: self.hub.api('status', {})['state'] == 'live')
        return token, self.hub.session

    def ended(self, state='closed'):
        self.hub.worker.join(3)
        self.assertFalse(self.hub.worker.is_alive())
        status = self.hub.api('status', {})
        self.assertEqual((status['state'], status['busy']), (state, False))
        return status

    def reopened(self, session):
        """The transcript and the timeline as they are on disk, opened again."""
        path = self.logs / session
        rows = [json.loads(row) for row in path.with_suffix('.timeline').read_bytes().splitlines()]
        elapsed = [row['elapsed_ms'] for row in rows]
        self.assertEqual(sorted(elapsed), elapsed)
        return path.read_bytes(), rows

    def hold_receive(self):
        """Stop the live bridge just before it looks at the session and at the inbox (case A)."""
        gate, receive = Gate(), self.hub.receive

        def held(timeout):
            if self.hub.state == 'live' and not gate.reached.is_set():
                gate.hold()
            return receive(timeout)
        self.hub.receive = held
        return gate

    def hold_get(self):
        """Stop the bridge with the command's bytes already out of the inbox (case B)."""
        gate, run = Gate(), self.hub.run

        def started(args):
            get = self.hub.inbox.get

            def held(*args, **kwargs):
                data = get(*args, **kwargs)
                gate.hold()
                return data
            self.hub.inbox.get = held
            run(args)
        self.hub.run = started
        return gate

    def check_cancelled(self, guest, session, why, status):
        """Never sent, and said: to the tab, once in the transcript and once in the timeline before its end."""
        self.assertEqual(guest.commands, [])
        self.assertFalse({b'B', b'P', b'G', b'R'} & set(guest.ops))
        transcript, rows = self.reopened(session)
        with self.subTest('status'):
            self.assertEqual(status.get('cancelled'), 'dbg status')
        with self.subTest('transcript'):
            self.assertEqual([line for line in transcript.splitlines() if b'dbg status' in line],
                             [f'Cancelled before send ({why}): dbg status'.encode('ascii')])
        with self.subTest('timeline'):
            self.assertEqual([(row['event'], row.get('reason')) for row in rows if 'dbg status' in str(row)],
                             [('CANCELLED', why)])
        self.assertFalse([row for row in rows if row['event'] == 'ACCEPTED'])
        self.assertEqual(rows[-1]['event'], 'CLOSE')
        return transcript, rows

    def check_no_replay(self, old, guest, before):
        """A new session on the same hub: the old control is refused, the old command is not sent or named again."""
        token, session = self.pair()
        self.assertNotEqual(token, old)
        for action in ('command', 'disconnect'):
            with self.subTest(action), self.assertRaises(ValueError):
                self.hub.api(action, {'token': old, 'text': 'dbg status'})
        self.assertFalse(self.hub.api('status', {}).get('cancelled'))
        answer = self.hub.api('disconnect', {'token': token})
        self.assertTrue(answer['closing'])
        self.assertFalse(answer.get('cancelled'))
        self.assertFalse(self.ended().get('cancelled'))
        self.assertEqual(guest.commands, [])
        self.assertNotIn('dbg status', str(self.reopened(session)))
        self.assertEqual(self.reopened(before[0]), before[1:])

    def cancel_by_disconnect(self, gate, taken):
        """The finding's two cases. TAKEN: the bridge holds the bytes when the disconnect arrives."""
        guest, again, api = Game(), Game(), self.hub.api
        with patch.object(aw_serial.socket, 'create_connection', side_effect=[guest, again]):
            try:
                token, session = self.pair()
                if not taken:
                    self.assertTrue(gate.reached.wait(3))
                self.assertTrue(api('command', {'token': token, 'text': 'dbg status'})['queued'])
                self.assertTrue(gate.reached.wait(3))
                answer = api('disconnect', {'token': token})
                self.assertTrue(answer['closing'])
            finally:
                gate.release.set()
            status = self.ended()
            self.assertEqual(self.hub.inbox.qsize(), 0 if taken else 1)  # the point meant was the point held
            with self.subTest('disconnect answer'):
                self.assertEqual(answer.get('cancelled'), 'dbg status')
            transcript, rows = self.check_cancelled(guest, session, 'disconnect', status)
            self.check_no_replay(token, again, (session, transcript, rows))

    def test_disconnect_cancels_a_command_still_in_the_inbox(self):
        self.cancel_by_disconnect(self.hold_receive(), taken=False)

    def test_disconnect_cancels_a_command_just_out_of_the_inbox(self):
        self.cancel_by_disconnect(self.hold_get(), taken=True)

    def test_an_accepted_command_is_sent_once_and_never_called_cancelled(self):
        guest, again, api = Game(), Game(), self.hub.api
        with patch.object(aw_serial.socket, 'create_connection', side_effect=[guest, again]):
            token, session = self.pair()
            self.assertTrue(api('command', {'token': token, 'text': 'dbg status'})['queued'])
            self.until(lambda: b'accepted ser_' in (self.logs / session).read_bytes())
            self.assertFalse(api('disconnect', {'token': token}).get('cancelled'))
            self.assertFalse(self.ended().get('cancelled'))
            transcript, rows = self.reopened(session)
            self.assertEqual(guest.commands, [b'dbg status'])
            self.assertEqual((transcript.count(b'> dbg status'), transcript.count(b'accepted ser_')), (1, 1))
            self.assertNotIn(b'Cancelled', transcript)
            events = [row['event'] for row in rows]
            self.assertEqual((events.count('ACCEPTED'), events.count('CANCELLED'), events[-1]), (1, 0, 'CLOSE'))
            self.assertEqual([row['event'] for row in rows if row.get('text') == 'dbg status'], ['INPUT'])
            self.check_no_replay(token, again, (session, transcript, rows))

    def test_disconnect_after_the_run_and_before_its_acknowledgement(self):
        guest, again, api = HeldGame(b'R'), Game(), self.hub.api
        guest.armed.set()
        with patch.object(aw_serial.socket, 'create_connection', side_effect=[guest, again]):
            try:
                token, session = self.pair()
                self.assertTrue(api('command', {'token': token, 'text': 'dbg status'})['queued'])
                self.assertTrue(guest.gate.reached.wait(3))
                self.assertEqual(guest.commands, [b'dbg status'])
                answer = api('disconnect', {'token': token})
                self.assertTrue(answer['closing'])
                self.assertFalse(answer.get('cancelled'))
            finally:
                guest.gate.release.set()
            self.assertFalse(self.ended().get('cancelled'))
            transcript, rows = self.reopened(session)
            self.assertEqual(guest.commands, [b'dbg status'])
            self.assertEqual((transcript.count(b'> dbg status'), transcript.count(b'accepted ser_')), (1, 1))
            self.assertNotIn(b'Cancelled', transcript)
            events = [row['event'] for row in rows]
            self.assertEqual((events.count('ACCEPTED'), events.count('CANCELLED'), events[-1]), (1, 0, 'CLOSE'))
            self.assertIn('RX', events[events.index('ACCEPTED') + 1:])
            self.check_no_replay(token, again, (session, transcript, rows))

    def test_link_error_after_acceptance_does_not_hide_acceptance(self):
        class Interrupted(Game):
            def sendall(self, data):
                seq, op, arg = aw_serial.decode(data)
                super().sendall(data)
                if self.commands and op == b'D' and bool(arg) == at_range:
                    if mode == 'eof':
                        self.pending = b''
                    elif mode == 'timeout':
                        raise TimeoutError('no console response')
                    else:
                        self.pending = aw_serial.frame(seq, b'A', b'?')

        for mode in ('eof', 'timeout', 'invalid'):
            for at_range in (False, True):
                with self.subTest(mode=mode, at_range=at_range):
                    guest = Interrupted()
                    with patch.object(aw_serial.socket, 'create_connection', return_value=guest):
                        token, session = self.pair()
                        self.hub.api('command', {'token': token, 'text': 'dbg status'})
                        status = self.ended('error')
                    transcript, rows = self.reopened(session)
                    events = [row['event'] for row in rows]
                    self.assertEqual(guest.commands, [b'dbg status'])
                    self.assertEqual(events.count('ACCEPTED'), 1)
                    self.assertNotIn('CANCELLED', events)
                    self.assertFalse(status['cancelled'])
                    self.assertEqual(events[-2:], ['ERROR', 'CLOSE'])
                    self.assertIn('Command accepted', status['error'])
                    self.assertIn('Do not resend', status['error'])
                    self.assertIn(b'Capture incomplete', transcript)
                    self.assertIn(b'Do not resend', transcript)
                    cause = {'eof': b'EOFError', 'timeout': b'TimeoutError', 'invalid': b'ValueError'}[mode]
                    self.assertIn(cause, transcript)
                    self.assertEqual((self.logs / session).with_suffix('.lines').read_bytes(),
                                     b'first 1 discarded 0 partial 0\nincomplete CaptureIncomplete\n')

    def test_disconnect_during_run_and_expired_output_after_acceptance(self):
        """The first console read after the acceptance comes too late: a gap, said once, never a failed command."""
        class FullRing(HeldGame, Ring):
            log_size, spent = Ring.SIZE, False

            def sendall(self, data):
                seq, op, arg = aw_serial.decode(data)
                super().sendall(data)
                if op == b'R':
                    self.log = b'x' * (self.log_size - 6) + b'\nlast\n'
                elif op == b'D' and arg and self.commands and not self.spent:
                    self.spent = True
                    # One new byte since the header evicts byte zero, as in aw_serial_wire.h.
                    self.log += b'y'
                    assert int(arg[:8], 16) < len(self.log) - self.log_size
                    self.pending = aw_serial.frame(seq, b'E', b'log range expired')

        guest, again = FullRing(b'R'), Game()
        guest.log = b''
        guest.armed.set()
        with patch.object(aw_serial.socket, 'create_connection', side_effect=[guest, again]):
            try:
                token, session = self.pair()
                self.hub.api('command', {'token': token, 'text': 'dbg status'})
                self.assertTrue(guest.gate.reached.wait(3))
                self.assertFalse(self.hub.api('disconnect', {'token': token})['cancelled'])
            finally:
                guest.gate.release.set()
            status = self.ended()
            self.assertFalse(status['error'] or status['cancelled'])
            transcript, rows = self.reopened(session)
            self.assertEqual(guest.commands, [b'dbg status'])
            for never in (b'Refused by game', b'Capture incomplete', b'Cancelled'):
                self.assertNotIn(never, transcript)
            self.assertEqual(transcript.count(b'GAP. '), 1)
            self.assertEqual((self.logs / session).with_suffix('.lines').read_bytes(),
                             b'gap 0\nresumed 2 partial 0\n2 5\nstopped\n')
            self.assertEqual([r['op'] for r in rows if r['event'] == 'REFUSED'], ['D'])
            self.assertEqual([(r['start'], r['reason']) for r in rows if r['event'] == 'GAP'], [(0, 'log range expired')])
            self.assertEqual([r['text'] for r in rows if r['event'] == 'RX'], ['last\n', 'y'])
            events = [r['event'] for r in rows]
            self.assertEqual(events.count('ACCEPTED'), 1)
            self.assertFalse({'CANCELLED', 'ERROR'}.intersection(events))
            self.assertEqual(events[-1], 'CLOSE')
            self.check_no_replay(token, again, (session, transcript, rows))

    def test_the_other_ends_cancel_a_pending_command_too(self):
        def stop():
            closing = threading.Thread(target=self.hub.close)
            closing.start()
            self.addCleanup(closing.join, 3)
            self.until(lambda: self.hub.state == 'closing')

        def silence():
            with self.hub.lock:
                self.hub.last_seen -= 121

        for why, end in (('serial helper stopped', stop), ('no contact from the paired tab', silence)):
            with self.subTest(why):
                self.hub = toolkit_serial.SerialHub(self.logs, port=1234)
                self.addCleanup(self.hub.close)
                gate, guest = self.hold_receive(), Game()
                with patch.object(aw_serial.socket, 'create_connection', return_value=guest):
                    try:
                        token, session = self.pair()
                        self.assertTrue(gate.reached.wait(3))
                        self.hub.api('command', {'token': token, 'text': 'dbg status'})
                        end()
                    finally:
                        gate.release.set()
                    self.check_cancelled(guest, session, why, self.ended())

    def test_late_contact_during_capture_does_not_revive_a_pending_command(self):
        guest, again, api = HeldGame(b'D'), Game(), self.hub.api
        with patch.object(aw_serial.socket, 'create_connection', side_effect=[guest, again]):
            try:
                token, session = self.pair()
                guest.armed.set()
                self.assertTrue(guest.gate.reached.wait(3))
                self.assertTrue(api('command', {'token': token, 'text': 'dbg status'})['queued'])
                with self.hub.lock:
                    self.hub.last_seen -= 121
                self.assertEqual(api('status', {'token': token})['state'], 'closing')
            finally:
                guest.gate.release.set()
            before = self.check_cancelled(guest, session, 'no contact from the paired tab', self.ended())
            self.check_no_replay(token, again, (session, *before))

    def test_expired_tab_cannot_queue_while_the_bridge_reads_console_output(self):
        guest = HeldGame(b'D')
        with patch.object(aw_serial.socket, 'create_connection', return_value=guest):
            try:
                token, session = self.pair()
                guest.armed.set()
                self.assertTrue(guest.gate.reached.wait(3))
                with self.hub.lock:
                    self.hub.last_seen -= 121
                with self.assertRaises(ValueError):
                    self.hub.api('command', {'token': token, 'text': 'dbg status'})
            finally:
                guest.gate.release.set()
            self.assertFalse(self.ended()['cancelled'])
            self.assertEqual(guest.commands, [])
            self.assertNotIn('dbg status', str(self.reopened(session)))

    def test_expiry_after_dequeue_before_dispatch_still_cancels(self):
        gate, guest = self.hold_get(), Game()
        with patch.object(aw_serial.socket, 'create_connection', return_value=guest):
            try:
                token, session = self.pair()
                self.hub.api('command', {'token': token, 'text': 'dbg status'})
                self.assertTrue(gate.reached.wait(3))
                with self.hub.lock:
                    self.hub.last_seen -= 121
            finally:
                gate.release.set()
            self.check_cancelled(guest, session, 'no contact from the paired tab', self.ended())

    def test_expiry_during_acceptance_keeps_the_reply_and_capture(self):
        guest = HeldGame(b'R')
        guest.armed.set()
        with patch.object(aw_serial.socket, 'create_connection', return_value=guest):
            try:
                token, session = self.pair()
                self.hub.api('command', {'token': token, 'text': 'dbg status'})
                self.assertTrue(guest.gate.reached.wait(3))
                with self.hub.lock:
                    self.hub.last_seen -= 121
                self.assertEqual(self.hub.api('status', {'token': token})['state'], 'closing')
            finally:
                guest.gate.release.set()
            self.assertFalse(self.ended()['cancelled'])
            self.assertEqual(guest.commands, [b'dbg status'])
            transcript, rows = self.reopened(session)
            self.assertIn(b'accepted ser_', transcript)
            events = [r['event'] for r in rows]
            self.assertEqual(events.count('ACCEPTED'), 1)
            self.assertIn('RX', events[events.index('ACCEPTED')+1:])
            self.assertNotIn('CANCELLED', events)

    def test_a_lost_link_cancels_a_command_still_in_the_inbox(self):
        guest, again = HeldGame(b'D'), Game()
        with patch.object(aw_serial.socket, 'create_connection', side_effect=[guest, again]):
            try:
                token, session = self.pair()
                guest.armed.set()
                self.assertTrue(guest.gate.reached.wait(3))  # in a poll, not in receive
                self.assertTrue(self.hub.api('command', {'token': token, 'text': 'dbg status'})['queued'])
                guest.lost = True
            finally:
                guest.gate.release.set()
            status = self.ended('error')
            self.assertIn('ConnectionResetError', status['error'])
            transcript, rows = self.check_cancelled(guest, session, 'bridge error', status)
            self.assertEqual([row['event'] for row in rows[-2:]], ['ERROR', 'CLOSE'])
            self.check_no_replay(token, again, (session, transcript, rows))

    def test_a_lost_link_never_calls_a_command_in_flight_unsent(self):
        for name in ('before its first byte', 'after its run'):
            with self.subTest(name):
                self.hub = toolkit_serial.SerialHub(self.logs, port=1234)
                self.addCleanup(self.hub.close)
                guest = HeldGame(b'R')
                gate = self.hold_get() if name.startswith('before') else guest.gate
                guest.armed.set()
                with patch.object(aw_serial.socket, 'create_connection', return_value=guest):
                    try:
                        token, session = self.pair()
                        self.hub.api('command', {'token': token, 'text': 'dbg status'})
                        self.assertTrue(gate.reached.wait(3))
                        time.sleep(.15)  # The next poll of the console is due by now. A longer wait changes nothing.
                        guest.lost = True
                    finally:
                        gate.release.set()
                    status = self.ended('error')
                    self.assertFalse(status['cancelled'])
                    self.assertNotIn('Command accepted', status['error'])
                transcript, rows = self.reopened(session)
                self.assertEqual(guest.commands, [] if name.startswith('before') else [b'dbg status'])
                self.assertEqual(transcript.count(b'> dbg status'), 1)
                self.assertNotIn(b'Cancelled', transcript)
                self.assertEqual([row['event'] for row in rows if row.get('text') == 'dbg status'], ['INPUT'])
                self.assertEqual([row['event'] for row in rows[-2:]], ['ERROR', 'CLOSE'])

    def test_a_new_code_takes_over_the_running_session_of_a_silent_tab(self):
        guest, api = Game(), self.hub.api
        with patch.object(aw_serial.socket, 'create_connection', return_value=guest) as start:
            old, session = self.pair()
            # While the paired tab is in touch there is no code, and none is accepted.
            self.assertEqual((api('status', {})['pair'], self.hub.code), (False, ''))
            with self.assertRaises(ValueError):
                api('connect', {'code': self.hub.code})
            with self.hub.lock:
                self.hub.last_seen -= toolkit_serial.QUIET + 1
            status = api('status', {})
            self.assertEqual((status['pair'], status['state'], status['owner']), (True, 'live', False))
            code = self.hub.code
            self.assertTrue(code)
            self.assertNotIn(code, json.dumps(status))
            # A wrong code changes nothing but the code, and the old tab may still come back in time.
            with self.assertRaises(ValueError):
                api('connect', {'code': 'incorrect'})
            self.assertNotEqual(self.hub.code, code)
            code = self.hub.code
            self.assertTrue(api('status', {'token': old})['owner'])
            self.assertFalse(api('status', {})['pair'])
            with self.assertRaises(ValueError):
                api('connect', {'code': code})
            with self.hub.lock:
                self.hub.last_seen -= toolkit_serial.QUIET + 1
            taken = api('connect', {'code': self.hub.code})
            self.assertEqual((taken['session'], start.call_count, self.hub.code), (session, 1, ''))
            self.assertNotEqual(taken['token'], old)
            for action in ('command', 'disconnect'):
                with self.subTest(action), self.assertRaises(ValueError):
                    api(action, {'token': old, 'text': 'dbg ver'})
            self.assertFalse(api('status', {'token': old})['owner'])
            self.assertTrue(api('status', {'token': taken['token']})['owner'])
            self.assertTrue(api('command', {'token': taken['token'], 'text': 'dbg status'})['queued'])
            self.until(lambda: not api('status', {'token': taken['token']})['busy'])
            self.assertTrue(api('disconnect', {'token': taken['token']})['closing'])
            self.assertFalse(self.ended()['error'])
            self.assertEqual(guest.commands, [b'dbg status'])
            self.assertEqual(guest.ops.count(b'?'), 1)      # one handshake: the link itself was never opened again
            transcript, rows = self.reopened(session)
            self.assertEqual([r['event'] for r in rows].count('OPEN'), 1)
            for private in (old, taken['token'], code):
                self.assertNotIn(private, str((transcript, rows)))

    def silent_for(self, seconds):
        with self.hub.lock:
            self.hub.last_seen = time.monotonic() - seconds

    def test_a_takeover_counts_the_whole_silence_of_the_old_tab(self):
        """The bridge is held in a slow read and a command waits. The old tab never asks again: only another tab does. Two
        minutes after the old tab's last word the session is over, whether that other tab polls first or not."""
        for age, polls in ((119, False), (119, True), (121, False), (121, True)):
            with self.subTest(age=age, polls=polls):
                self.hub = toolkit_serial.SerialHub(self.logs, port=1234)
                self.addCleanup(self.hub.close)
                guest, api, taken = HeldGame(b'D'), self.hub.api, None
                with patch.object(aw_serial.socket, 'create_connection', return_value=guest) as start:
                    try:
                        old, session = self.pair()
                        guest.armed.set()
                        self.assertTrue(guest.gate.reached.wait(3))
                        self.assertTrue(api('command', {'token': old, 'text': 'dbg status'})['queued'])
                        self.silent_for(65)
                        self.assertTrue(api('status', {})['pair'])
                        code = self.hub.code
                        self.silent_for(age)
                        if polls:
                            status = api('status', {})
                            self.assertEqual((status['pair'], status['state']),
                                             (True, 'live') if age < 120 else (False, 'closing'))
                            self.silent_for(age)
                        if age < 120:
                            taken = api('connect', {'code': code})
                            self.assertEqual(taken['session'], session)
                        else:
                            with self.assertRaises(ValueError):
                                api('connect', {'code': code})
                            self.assertFalse(api('status', {'token': old})['pair'])
                    finally:
                        guest.gate.release.set()
                    if taken:
                        self.until(lambda: not api('status', {'token': taken['token']})['busy'])
                        self.assertTrue(api('disconnect', {'token': taken['token']})['closing'])
                        self.assertFalse(self.ended()['error'])
                        self.assertEqual(guest.commands, [b'dbg status'])
                        self.assertEqual([r['event'] for r in self.reopened(session)[1]].count('ACCEPTED'), 1)
                    else:
                        self.check_cancelled(guest, session, 'no contact from the paired tab', self.ended())
                    self.assertEqual(start.call_count, 1)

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
