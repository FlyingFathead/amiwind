"""The main page's status must not name a date or version older than the release line in VERSION.

A status heading with a date (or a version) goes stale the day the next snapshot is cut; the date of the page lives in the
italic "Last updated with AmiWind ..." line, which must name the current VERSION.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october',
          'november', 'december']
HEADING = re.compile(r'^#{1,3}\s+Where AmiWind stands(.*)$', re.M)
LAST_UPDATED = re.compile(r'_Last updated with AmiWind v([0-9][^\s(]*) \((\d{1,2}) ([A-Za-z]+) (\d{4})\)\._')
VERSION_IN_TEXT = re.compile(r'v?(\d+)\.(\d+)\.(\d+)')
DATE_IN_TEXT = re.compile(r'(\d{1,2}) ([A-Za-z]+) (\d{4})')


SNAPSHOT = re.compile(r'(\d+\.\d+\.\d+)-dev\d+')
NEXT_HEADING = re.compile(r'^#{1,2}\s', re.M)


DEV_HEADING = re.compile(r'^#{1,3}\s+Current development version\s*$', re.M)
# The maintainer's order of the front page (2026-12-13): the current development version before the earlier releases.
EARLIER_HEADING = re.compile(r'^#{1,3}\s+Earlier releases\s*$', re.M)


def section_after(readme, heading):
    """The text under a heading, up to the next heading."""
    found = heading.search(readme)
    if not found:
        return ''
    rest = readme[found.end():]
    after = NEXT_HEADING.search(rest)
    return rest[:after.start()] if after else rest


def release_line(text):
    m = VERSION_IN_TEXT.search(text)
    return tuple(int(x) for x in m.groups()) if m else None


def date_key(day, month, year):
    return (int(year), MONTHS.index(month.lower()) + 1, int(day))


def problems(readme, version):
    """The reasons a README text's status heading is stale against the VERSION text, empty when it is not."""
    out = []
    found = HEADING.search(readme)
    if not found:
        return ['no "Where AmiWind stands" heading']
    tail = found.group(1)
    current = release_line(version)
    named = release_line(tail)
    if named and current and named < current:
        out.append('the status heading names version %s, older than the release line %s' % (
            '.'.join(map(str, named)), '.'.join(map(str, current))))
    stamp = LAST_UPDATED.search(readme)
    if not stamp:
        out.append('no "Last updated with AmiWind" line')
        return out
    if current and release_line(stamp.group(1)) != current:
        out.append('the "Last updated" line names v%s, VERSION is %s' % (stamp.group(1), version.strip()))
    snapshot = SNAPSHOT.fullmatch(stamp.group(1))
    if snapshot:
        line = snapshot.group(1)
        if not DEV_HEADING.search(readme):
            out.append('the "Last updated" line names the development snapshot v%s, but the page has no '
                       '"Current development version" heading' % stamp.group(1))
        else:
            section = section_after(readme, DEV_HEADING)
            if 'v' + stamp.group(1) not in section and 'v%s development line' % line not in section:
                out.append('the "Current development version" section does not name v%s (or the v%s '
                           'development line)' % (stamp.group(1), line))
    dev, earlier = DEV_HEADING.search(readme), EARLIER_HEADING.search(readme)
    if dev and earlier and earlier.start() < dev.start():
        out.append('the "Earlier releases" section comes before the "Current development version" section '
                   '(the front page shows the current development version first)')
    day = DATE_IN_TEXT.search(tail)
    if day and day.group(2).lower() in MONTHS:
        if date_key(*day.groups()) < date_key(*stamp.group(2, 3, 4)):
            out.append('the status heading names the date %s, older than the page date %s %s %s' % (
                day.group(0), *stamp.group(2, 3, 4)))
    return out


class ReadmeStatusTest(unittest.TestCase):
    def test_readme_status_is_current(self):
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        version = (ROOT / 'VERSION').read_text(encoding='utf-8')
        self.assertEqual(problems(readme, version), [])

    def test_current_development_version_comes_before_the_earlier_releases(self):
        head = '_Last updated with AmiWind v0.0.73-dev7 (13 December 2026)._\n\n## Where AmiWind stands\n\n'
        dev = '## Current development version\n\nThe development snapshot is **v0.0.73-dev7**.\n\n'
        earlier = '## Earlier releases\n\nThe detail of v0.0.72.\n\n'
        self.assertEqual(problems(head + dev + earlier, '0.0.73-dev7\n'), [])
        self.assertTrue(any('comes before' in p for p in problems(head + earlier + dev, '0.0.73-dev7\n')))

    def test_refuses_todays_old_heading(self):
        old = ('_Last updated with AmiWind v0.0.68-dev11 (23 November 2026)._\n\n'
               '## Where AmiWind stands (19 November 2026)\n')
        self.assertTrue(problems(old, '0.0.68-dev11\n'))

    def test_refuses_an_older_version_in_the_heading(self):
        old = ('_Last updated with AmiWind v0.0.68-dev11 (23 November 2026)._\n\n'
               '## Where AmiWind stands (v0.0.67)\n')
        self.assertTrue(problems(old, '0.0.68-dev11\n'))

    def test_refuses_a_stale_last_updated_line(self):
        old = ('_Last updated with AmiWind v0.0.67 (19 November 2026)._\n\n## Where AmiWind stands\n')
        self.assertTrue(problems(old, '0.0.68-dev11\n'))

    def test_accepts_a_heading_without_a_date(self):
        # a development snapshot's stamp needs its "Current development version" section (the rule of the test below),
        # so the fixture carries it; what this test holds is the undated "Where AmiWind stands" heading
        ok = ('_Last updated with AmiWind v0.0.68-dev11 (23 November 2026)._\n\n## Where AmiWind stands\n\n'
              '## Current development version\n\nThe development line is **v0.0.68-dev11**.\n')
        self.assertEqual(problems(ok, '0.0.68-dev11\n'), [])

    def test_refuses_a_snapshot_stamp_without_the_development_heading(self):
        # the shape of GitHub main at 35ac2c23d: the snapshot is named inside "Where AmiWind stands" only
        old = ('_Last updated with AmiWind v0.0.72-dev4 (4 December 2026)._\n\n## Where AmiWind stands\n\n'
               'The newest release is v0.0.71: The Wolf Is Loose.\n\n'
               'The development line is **v0.0.72-dev4**, the fourth snapshot.\n\n## What already works\n')
        self.assertTrue(any('no "Current development version" heading' in p
                            for p in problems(old, '0.0.72-dev4\n')))

    def test_accepts_a_snapshot_stamp_with_its_section(self):
        ok = ('_Last updated with AmiWind v0.0.72-dev5 (5 December 2026)._\n\n## Where AmiWind stands\n\n'
              'The newest release is v0.0.71.\n\n## Current development version\n\n'
              'The development line is **v0.0.72-dev5**.\n\n## What already works\n')
        self.assertEqual(problems(ok, '0.0.72-dev5\n'), [])

    def test_accepts_the_development_line_named_without_the_snapshot(self):
        ok = ('_Last updated with AmiWind v0.0.72-dev5 (5 December 2026)._\n\n## Where AmiWind stands\n\n'
              '## Current development version\n\nThe v0.0.72 development line has brought the fixes.\n')
        self.assertEqual(problems(ok, '0.0.72-dev5\n'), [])

    def test_refuses_a_section_that_names_another_snapshot(self):
        old = ('_Last updated with AmiWind v0.0.72-dev5 (5 December 2026)._\n\n## Where AmiWind stands\n\n'
               '## Current development version\n\nThe development line is **v0.0.72-dev4**.\n')
        self.assertTrue(problems(old, '0.0.72-dev5\n'))

    def test_refuses_a_snapshot_named_only_outside_its_section(self):
        old = ('_Last updated with AmiWind v0.0.72-dev5 (5 December 2026)._\n\n## Where AmiWind stands\n\n'
               '## Current development version\n\nNothing here.\n\n## What already works\n\nv0.0.72-dev5\n')
        self.assertTrue(problems(old, '0.0.72-dev5\n'))


if __name__ == '__main__':
    unittest.main()
