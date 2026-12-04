"""The release pins of this tree agree with VERSION and with each other, read from the files alone (no git history:
a gate's staged copy, a source archive and a one-commit checkout have none), VERSION-BUMP-TOOLKIT-HEADER-67 and
TOOLKIT-VERSION-CHECK-NO-GIT-64.

A version opening after a published release moves four pins together: tools/previous-release.json names that
release, tools/size-baseline.json is its release build's record, the size test's pinned payload line names it, and
the Toolkit's "Last updated with AmiWind" line names the version being made. The last one can be judged without git:
every VERSION change stamps amiwind-toolkit/aw-version.js with VERSION (tools/toolkit_version.py stamp), so the Toolkit
always differs from the pinned release, and tools/toolkit_version.py check then asks for VERSION's release in the line.
Until this test the line was checked only where git history exists, so a tree with a stale line passed the gate's
suite and stopped the delivery after its build. Whether the pin names the NEWEST published release is not in the tree:
the release checks read that from the published tags.
"""
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import toolkit_version  # noqa: E402

PINNED_LINE = re.compile(r"self\.assertEqual\(size_ledger\.gib\(record\['payload_bytes'\]\), '[0-9.]+'\)  # "
                         r"v(\d+\.\d+\.\d+) release record")


def release_tuple(version):
    found = re.match(r'v?(\d+)\.(\d+)\.(\d+)', str(version or ''))
    return tuple(int(n) for n in found.groups()) if found else None


def pin_problems(root):
    """The disagreements of ROOT's release pins, one line each with its fix; [] when they agree."""
    root = Path(root)
    version = (root / 'VERSION').read_text(encoding='utf-8').strip()
    pin = json.loads((root / 'tools' / 'previous-release.json').read_text(encoding='utf-8'))
    base = json.loads((root / 'tools' / 'size-baseline.json').read_text(encoding='utf-8'))
    pinned = str(pin.get('version') or '').lstrip('v')
    out = []
    if not release_tuple(pinned) or release_tuple(pinned) >= release_tuple(version):
        out.append('tools/previous-release.json names v%s, which is not a release before v%s: pin the previous '
                   'published release' % (pinned, version))
    if pin.get('published') and pin['published'] not in (pin.get('commits') or []):
        out.append('tools/previous-release.json: the published commit is not among its commits')
    if str(base.get('version') or '').lstrip('v') != pinned:
        out.append('tools/size-baseline.json is the record of v%s, the pinned release is v%s: write the baseline from '
                   'the v%s release build (tools/size_ledger.py baseline RUN tools/size-baseline.json)'
                   % (base.get('version'), pinned, pinned))
    test = root / 'tests' / 'test_size_ledger.py'
    found = PINNED_LINE.search(test.read_text(encoding='utf-8')) if test.is_file() else None
    if test.is_file() and (not found or found.group(1) != pinned):
        out.append('tests/test_size_ledger.py pins the payload of the %s release record, the pinned release is v%s: '
                   'set its pinned payload GiB and comment from tools/size-baseline.json'
                   % ('v' + found.group(1) if found else 'unnamed', pinned))
    if (root / toolkit_version.STAMP_FILE).is_file():
        stamped = toolkit_version.stamped_version(root)
        if stamped != version:
            out.append('%s carries %s, VERSION is %s: python3 tools/toolkit_version.py stamp'
                       % (toolkit_version.STAMP_FILE, stamped, version))
        want = toolkit_version.expected_version(root)
        for name, named in zip((toolkit_version.HEADER, toolkit_version.INDEX), toolkit_version.named_versions(root)):
            if named != want:
                out.append('%s says "Last updated with AmiWind v%s"; the Toolkit differs from the pinned v%s (its '
                           'version stamp at least), so it names v%s: python3 tools/toolkit_version.py bump'
                           % (name, named, pinned, want))
    return out


def write_pins(root, version, pin, base, size_test, header, stamp):
    """A tree holding only the pinned files, for the cases below."""
    root = Path(root)
    for folder in ('tools', 'tests', 'amiwind-toolkit'):
        (root / folder).mkdir(parents=True, exist_ok=True)
    (root / 'VERSION').write_text(version + '\n', encoding='utf-8')
    (root / 'tools' / 'previous-release.json').write_text(json.dumps(
        {'version': pin, 'published': 'a' * 40, 'commits': ['a' * 40]}), encoding='utf-8')
    (root / 'tools' / 'size-baseline.json').write_text(json.dumps({'version': base}), encoding='utf-8')
    (root / 'tests' / 'test_size_ledger.py').write_text(
        "        self.assertEqual(size_ledger.gib(record['payload_bytes']), '3.11')  # v%s release record\n" % size_test,
        encoding='utf-8')
    (root / toolkit_version.HEADER).write_text("  const VERSION_TEXT = 'Last updated with AmiWind v%s';\n" % header,
                                               encoding='utf-8')
    (root / toolkit_version.INDEX).write_text('<small id="toolkit-version">Last updated with AmiWind v%s</small>\n'
                                              % header, encoding='utf-8')
    (root / toolkit_version.STAMP_FILE).write_text("  root.AMIWIND_VERSION = '%s';\n" % stamp, encoding='utf-8')
    return root


class ReleasePinsTests(unittest.TestCase):
    def test_this_tree_agrees(self):
        self.assertEqual(pin_problems(ROOT), [])

    def test_a_version_opening_that_left_the_pins_is_named(self):
        # the v0.0.72 opening as it was committed: VERSION and the stamp moved, the Toolkit line and the pins did not
        with tempfile.TemporaryDirectory() as folder:
            tree = write_pins(folder, '0.0.72-dev1', '0.0.70', '0.0.70', '0.0.70', '0.0.71', '0.0.72-dev1')
            out = pin_problems(tree)
        self.assertEqual(len(out), 2, out)
        self.assertTrue(all('toolkit_version.py bump' in line for line in out), out)

    def test_half_moved_pins_are_named(self):
        with tempfile.TemporaryDirectory() as folder:
            # the pin moved, the size baseline and its test line did not (v0.0.47)
            out = pin_problems(write_pins(folder, '0.0.72-dev1', '0.0.71', '0.0.70', '0.0.70', '0.0.72', '0.0.72-dev1'))
        self.assertEqual(len(out), 2, out)
        self.assertIn('tools/size-baseline.json', out[0])
        self.assertIn('tests/test_size_ledger.py', out[1])

    def test_a_pin_at_or_above_this_version_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            out = pin_problems(write_pins(folder, '0.0.72-dev1', '0.0.72', '0.0.72', '0.0.72', '0.0.72', '0.0.72-dev1'))
        self.assertEqual(len(out), 1, out)
        self.assertIn('not a release before v0.0.72-dev1', out[0])

    def test_connected_pins_agree(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(pin_problems(write_pins(folder, '0.0.72-dev1', '0.0.71', '0.0.71', '0.0.71', '0.0.72',
                                                     '0.0.72-dev1')), [])
            self.assertEqual(pin_problems(write_pins(folder, '0.0.71', '0.0.70', '0.0.70', '0.0.70', '0.0.71',
                                                     '0.0.71')), [])


if __name__ == '__main__':
    unittest.main()
