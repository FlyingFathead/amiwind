#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Read the screen report (dbg screen, schema aw-screen 1; docs/DEBUG_SCREEN_REPORT.md).

The engine prints a report as console lines, each `aw-screen 1 ` and one JSON object. This is the reference reader a
scripted play test uses: it checks every line against the schema, gathers the complete reports (a report counts only
when its end line, with the same seq and the counts it names, has arrived) and answers the questions a test asks.

  parse(lines)                 the complete reports, oldest first (a malformed line raises SchemaError)
  window(report, name)         a window's record, or None
  target(report, win, id)      a target by window and logical id, or None
  centre(rect)                 the point a click takes for a rectangle [x, y, w, h]
  texts_in(report, win, rect)  the window's texts whose centre lies in RECT (what a target shows)
  shown(report, words, win)    whether WORDS are drawn (in the window WIN, or anywhere), blanks ignored
  logged(line)                 the run log's one line of a report (the engine's AW_ScreenSummary: "screen seq=S why=...
                               gen=G f=F top=T input=I stack=N:G,... title="..." texts="..." / "..." targets=ID,...")
                               as a dict; a line the engine cut at 900 bytes (ending "...") gives what it holds, cut True

Usage:
  screen_report.py FILE        the reports in a console log: windows, texts and targets of each
  screen_report.py FILE --last the last complete report only
"""
import json
import re
import sys

PREFIX = 'aw-screen 1 '
SUMMARY_MAX = 900                  # the run log line's longest (AW_SCREEN_SUMMARY)

_INT, _STR, _BOOL, _RECT, _NSTR, _NRECT = 'int', 'str', 'bool', 'rect', 'str or null', 'rect or null'
FIELDS = {
    'screen': (('seq', _INT), ('frame', _INT), ('gen', _INT), ('why', _STR), ('ms', _INT), ('size', 'size'),
               ('top', _STR), ('input', _STR), ('pointer', 'pointer')),
    'window': (('z', _INT), ('name', _STR), ('gen', _INT), ('modal', _BOOL), ('rect', _NRECT), ('title', _NSTR)),
    'text': (('win', _STR), ('kind', _STR), ('rect', _RECT), ('text', _STR)),
    'target': (('win', _STR), ('kind', _STR), ('id', _STR), ('rect', _RECT), ('label', _STR), ('rec', _NSTR),
               ('on', _BOOL), ('hover', _BOOL), ('sel', _BOOL), ('key', _NSTR)),
    'end': (('seq', _INT), ('frame', _INT), ('gen', _INT), ('windows', _INT), ('texts', _INT), ('targets', _INT),
            ('hidden', _INT), ('cut', _INT), ('cost_us', _INT)),
}


class SchemaError(ValueError):
    """A line that starts with the prefix but is not a record of the schema."""


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _ok(kind, v):
    if kind == _INT:
        return _is_int(v)
    if kind == _STR:
        return isinstance(v, str)
    if kind == _BOOL:
        return isinstance(v, bool)
    if kind == _NSTR:
        return v is None or isinstance(v, str)
    if kind in (_RECT, _NRECT):
        if v is None:
            return kind == _NRECT
        return isinstance(v, list) and len(v) == 4 and all(_is_int(n) for n in v)
    if kind == 'size':
        return isinstance(v, list) and len(v) == 2 and all(_is_int(n) for n in v)
    if kind == 'pointer':
        return v is None or (isinstance(v, dict) and set(v) == {'win', 'x', 'y', 'down'} and isinstance(v['win'], str)
                             and _is_int(v['x']) and _is_int(v['y']) and isinstance(v['down'], bool))
    raise AssertionError(kind)


def record(line):
    """One line as its record (a dict), checked against the schema; None for a line without the prefix."""
    line = line.rstrip('\r\n')
    at = line.find(PREFIX)
    if at < 0:
        return None
    try:
        r = json.loads(line[at + len(PREFIX):])
    except ValueError as e:
        raise SchemaError('not one JSON object: %s (%s)' % (line, e))
    if not isinstance(r, dict) or r.get('r') not in FIELDS:
        raise SchemaError('no known record: %s' % line)
    fields = FIELDS[r['r']]
    want = {'r'} | {name for name, _ in fields}
    if set(r) != want:
        raise SchemaError('%s record: fields %s, the schema has %s' % (r['r'], sorted(set(r) - {'r'}),
                                                                        sorted(want - {'r'})))
    for name, kind in fields:
        if not _ok(kind, r[name]):
            raise SchemaError('%s record: %s is not %s: %s' % (r['r'], name, kind, line))
    if r['r'] == 'screen' and r['why'] not in ('ask', 'push'):
        raise SchemaError('screen record: why is ask or push: %s' % line)
    return r


class Report:
    def __init__(self, screen):
        self.screen, self.windows, self.texts, self.targets, self.end = screen, [], [], [], None

    def __repr__(self):
        return 'Report(seq %d, gen %d, %s)' % (self.screen['seq'], self.screen['gen'],
                                               ', '.join(w['name'] for w in self.windows))


def parse(lines, strict=True):
    """The complete reports in LINES (an iterable of lines or one text), oldest first. A report without its end line, or
    whose end line names other counts, is dropped. STRICT: a malformed line raises SchemaError; else it is skipped."""
    if isinstance(lines, str):
        lines = lines.splitlines()
    done, now = [], None
    for line in lines:
        try:
            r = record(line)
        except SchemaError:
            if strict:
                raise
            continue
        if r is None:
            continue
        kind = r.pop('r')
        if kind == 'screen':
            now = Report(r)
        elif now is None:
            continue                     # the tail of a report whose start is not in the log
        elif kind == 'window':
            now.windows.append(r)
        elif kind == 'text':
            now.texts.append(r)
        elif kind == 'target':
            now.targets.append(r)
        else:
            if (r['seq'] == now.screen['seq'] and r['windows'] == len(now.windows) and
                    r['texts'] == len(now.texts) and r['targets'] == len(now.targets)):
                now.end = r
                done.append(now)
            elif strict:
                raise SchemaError('end of report %d names %d windows, %d texts, %d targets; it holds %d, %d, %d' % (
                    r['seq'], r['windows'], r['texts'], r['targets'], len(now.windows), len(now.texts),
                    len(now.targets)))
            now = None
    return done


def window(report, name):
    return next((w for w in report.windows if w['name'] == name), None)


def target(report, win, ident):
    return next((t for t in report.targets if t['win'] == win and t['id'] == ident), None)


def centre(rect):
    x, y, w, h = rect
    return x + w // 2, y + h // 2


def _inside(rect, point):
    x, y, w, h = rect
    return x <= point[0] < x + w and y <= point[1] < y + h


def texts_in(report, win, rect):
    return [t for t in report.texts if t['win'] == win and _inside(rect, centre(t['rect']))]


def _letters(text):
    return ''.join(text.split()).lower()


def shown(report, words, win=None):
    want = _letters(words)
    return bool(want) and any(want in _letters(t['text']) for t in report.texts if win is None or t['win'] == win)


_LOGGED_HEAD = re.compile(r'screen seq=(\d+) why=(ask|push) gen=(\d+) f=(\d+) top=(\S+) input=(\S+) stack=(\S*) title=')
_ESCAPE = re.compile(r'\\u00([0-9a-f]{2})|\\(["\\])')


def _unescape(text):
    return _ESCAPE.sub(lambda m: chr(int(m.group(1), 16)) if m.group(1) else m.group(2), text)


def _quoted(line, pos):
    """The quoted string at POS (its escapes undone) and the position after it; None when it does not close."""
    if pos >= len(line) or line[pos] != '"':
        return None
    i = pos + 1
    while i < len(line):
        if line[i] == '\\':
            i += 2
            continue
        if line[i] == '"':
            return _unescape(line[pos + 1:i]), i + 1
        i += 1
    return None


def logged(line):
    """The run log's line of one report (see the module's list), as {seq, why, gen, frame, top, input, stack: [(name,
    gen)], title, texts: [...], targets: [...], cut}. A line not of that form raises SchemaError, unless the engine cut
    it (it ends in "..." at its longest): then what it holds, cut True."""
    line = line.rstrip('\r\n')
    cut = line.endswith('...') and len(line) >= SUMMARY_MAX
    if '|' in line:
        raise SchemaError('run log line: a "|" in it: %s' % line)
    m = _LOGGED_HEAD.match(line)
    if not m:
        raise SchemaError('not a run log line of the screen report: %s' % line)
    out = {'seq': int(m.group(1)), 'why': m.group(2), 'gen': int(m.group(3)), 'frame': int(m.group(4)),
           'top': _unescape(m.group(5)), 'input': _unescape(m.group(6)), 'stack': [], 'title': None, 'texts': [],
           'targets': [], 'cut': cut}
    for part in m.group(7).split(',') if m.group(7) else []:
        name, _, gen = part.rpartition(':')
        if not name or not gen.isdigit():
            raise SchemaError('run log line: a stack entry is NAME:GEN: %s' % part)
        out['stack'].append((_unescape(name), int(gen)))
    got = _quoted(line, m.end())
    if got is None:
        if cut:
            return out
        raise SchemaError('run log line: the title is not a closed string: %s' % line)
    out['title'], pos = got
    if not line.startswith(' texts=', pos):
        if cut:
            return out
        raise SchemaError('run log line: no texts after the title: %s' % line)
    pos += len(' texts=')
    while pos < len(line) and line[pos] == '"':
        got = _quoted(line, pos)
        if got is None:
            if cut:
                return out
            raise SchemaError('run log line: a text is not a closed string: %s' % line)
        text, pos = got
        out['texts'].append(text)
        if line.startswith(' / ', pos):
            pos += 3
    if not line.startswith(' targets=', pos):
        if cut:
            return out
        raise SchemaError('run log line: no targets after the texts: %s' % line)
    rest = line[pos + len(' targets='):]
    if cut:
        rest = rest[:-3]
    out['targets'] = [_unescape(t) for t in rest.split(',')] if rest else []
    return out


def summary(report):
    s = report.screen
    out = ['report %d (%s), frame %d, screen generation %d, top %s, input %s, pointer %s' % (
        s['seq'], s['why'], s['frame'], s['gen'], s['top'], s['input'],
        '%s %d,%d' % (s['pointer']['win'], s['pointer']['x'], s['pointer']['y']) if s['pointer'] else 'none')]
    for w in report.windows:
        out.append('  window %d %s gen %d%s%s' % (w['z'], w['name'], w['gen'], ' modal' if w['modal'] else '',
                                                  ' "%s"' % w['title'] if w['title'] else ''))
        for t in report.texts:
            if t['win'] == w['name']:
                out.append('    %-8s %-20s %s' % (t['kind'], t['rect'], t['text']))
        for t in report.targets:
            if t['win'] == w['name']:
                flags = ''.join(f for f, on in ((' hover', t['hover']), (' sel', t['sel']), (' off', not t['on'])) if on)
                out.append('    target %-28s %-20s %s%s' % (t['id'], t['rect'], t['label'], flags))
    e = report.end
    out.append('  %d hidden, %d cut, %d us' % (e['hidden'], e['cut'], e['cost_us']))
    return '\n'.join(out)


def main(argv):
    if len(argv) < 2 or argv[1] in ('-h', '--help'):
        print(__doc__)
        return 0 if len(argv) >= 2 else 2
    with open(argv[1], encoding='latin-1') as f:
        reports = parse(f, strict=False)
    if '--last' in argv[2:]:
        reports = reports[-1:]
    for r in reports:
        print(summary(r))
    if not reports:
        print('no complete report in %s' % argv[1])
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
