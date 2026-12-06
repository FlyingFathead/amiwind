# SPDX-License-Identifier: GPL-3.0-only
"""The state of a player who has done the main quest up to its last step, read from the game's own records
(DBG-AW-ENDGAME-START-72): the script AW_EndgameStart that 'dbg aw nerevarine' starts once, after AW_AfterCensus.

config/endgame-start.json selects; everything the generated script does is a statement of the game's own, checked here:
- a script block's statements are statements of the named script (the Moon-and-Star's speech block);
- a dialogue result is named by its INFO id with its speaker and topic; each of its statements is kept or listed as
  dropped, never neither, and a kept one is one of the player-facing kinds (Journal, the player's AddItem and
  ModReputation, PCJoinFaction, ModFactionReaction, AddTopic, StartScript, ShowMap, a named object's Enable/Disable);
- every journal stage it writes is a stage of that journal; every item, faction, topic and script it names exists; a
  named object's Enable or Disable names an object placed exactly once;
- the items given are items of the given type; an item with "placed" lies placed exactly there, and that placement is
  switched off (the player carries it now);
- the names left unchanged exist with that start value and are read by the scripts named.

The script ends with StopScript, so it runs once. Anything named that the game data does not have stops the build
(ValueError), naming it. compiler.compile_program compiles it like any script.
"""
import json
import re
from pathlib import Path

from .aftercensus import ITEM_TYPES, code_lines

SCRIPT_ID = 'AW_EndgameStart'
CONFIG = Path(__file__).resolve().parents[2] / 'config' / 'endgame-start.json'
KINDS = {'journal', 'additem', 'modreputation', 'pcjoinfaction', 'modfactionreaction', 'addtopic', 'startscript',
         'showmap', 'enable', 'disable'}
TOKEN = re.compile(r'"[^"]*"|[^\s,]+')
OBJECT_CALL = re.compile(r'^"?([^"]+?)"?\s*->\s*(\w+)\s*(.*)$')


def load_config(path=None):
    return json.loads(Path(path or CONFIG).read_text(encoding='utf-8'))


def _fold(line):
    return ' '.join(line.split()).casefold()


def _args(text):
    return [t.strip('"') for t in TOKEN.findall(text)]


def _one_place(data, ident, why):
    refs = data.object_refs.get(ident.casefold(), [])
    if len(refs) != 1:
        raise ValueError('endgame start: %s names %s, placed %d times in the game data (one wanted)' %
                         (why, ident, len(refs)))
    return refs[0]


def _cell_named(data, name):
    want = name.casefold()
    return any(want in c for c in data.cells) or any(want in (n or '').casefold() for n, _ in data.exteriors.values())


def check_statement(data, line, why):
    """The kind of LINE (a statement of the game's own) after checking every name it uses; ValueError otherwise."""
    target, rest = '', ' '.join(line.split())
    m = OBJECT_CALL.match(rest)
    if m:
        target, word, tail = m.group(1), m.group(2).casefold(), m.group(3)
    else:
        parts = _args(rest)
        word, tail = parts[0].casefold(), rest[len(rest.split(None, 1)[0]):]
    args = _args(tail)
    if word not in KINDS:
        raise ValueError('endgame start: %s: %r is not a kind kept (%s)' % (why, line, ', '.join(sorted(KINDS))))
    if word in ('enable', 'disable'):
        if not target or target.casefold() == 'player':
            raise ValueError('endgame start: %s: %r switches no named object' % (why, line))
        return word, {'object': target, 'reference': _one_place(data, target, why)}
    if target and target.casefold() != 'player':
        raise ValueError('endgame start: %s: %r acts on %s, not the player' % (why, line, target))
    if word == 'journal':
        if len(args) != 2 or not re.match(r'^-?\d+$', args[1]):
            raise ValueError('endgame start: %s: %r is not Journal ID INDEX' % (why, line))
        journal = data.journals.get(args[0].casefold())
        if journal is None or int(args[1]) not in journal[1]:
            raise ValueError('endgame start: %s: journal %s has no stage %s' % (why, args[0], args[1]))
        return word, {'journal': journal[0], 'index': int(args[1])}
    if word == 'additem':
        base = data.bases.get(args[0].casefold()) if args else None
        if base is None or base[0] not in ITEM_TYPES:
            raise ValueError('endgame start: %s: %r gives no item of the game data' % (why, line))
        return word, {'item': args[0], 'type': base[0]}
    if word in ('pcjoinfaction', 'modfactionreaction'):
        names = args[:1] if word == 'pcjoinfaction' else args[:2]
        for name in names:
            if name.casefold() not in data.records.get('FACT', {}):
                raise ValueError('endgame start: %s: %r names no faction %s' % (why, line, name))
        return word, {'factions': names}
    if word == 'addtopic':
        if not args or args[0].casefold() not in data.topics:
            raise ValueError('endgame start: %s: %r names no topic' % (why, line))
        return word, {'topic': data.topics[args[0].casefold()]}
    if word == 'startscript':
        if not args or args[0].casefold() not in data.scripts:
            raise ValueError('endgame start: %s: %r names no script' % (why, line))
        return word, {'script': data.scripts[args[0].casefold()].id}
    if word == 'showmap':
        if not args or not _cell_named(data, args[0]):
            raise ValueError('endgame start: %s: %r names no cell' % (why, line))
        return word, {'cell': args[0]}
    return word, {}                                             # modreputation: a number


def generate(data, config=None):
    """(script text, report) of AW_EndgameStart from DATA (mwscript.gamedata.GameData) and CONFIG."""
    cfg = config if config is not None else load_config()
    body = []
    for block in cfg['script_blocks']:
        script = data.scripts.get(block['script'].casefold())
        if script is None:
            raise ValueError('endgame start: the script %s is not in the game data' % block['script'])
        have = {_fold(line) for line in code_lines(script.text)}
        for line in block['lines']:
            if _fold(line) not in have:
                raise ValueError('endgame start: %s has no statement %r' % (block['script'], line))
            why = 'script %s' % script.id
            kind, names = check_statement(data, line, why)
            body.append((' '.join(line.split()), why, kind, names))
    for res in cfg['results']:
        info = data.result_infos.get(res['info'])
        if info is None:
            raise ValueError('endgame start: no dialogue result INFO %s in the game data' % res['info'])
        topic, speaker, text = info
        if speaker != res['speaker'].casefold() or topic != res['topic'].casefold():
            raise ValueError('endgame start: INFO %s is %s on %r, not %s on %r' %
                             (res['info'], speaker, topic, res['speaker'], res['topic']))
        have = [_fold(line) for line in code_lines(text)]
        kept = [_fold(line) for line in res['lines']]
        dropped = [_fold(line) for line in res.get('dropped', [])]
        for line in kept + dropped:
            if line not in have:
                raise ValueError('endgame start: INFO %s has no statement %r' % (res['info'], line))
        for line in have:
            if line not in kept and line not in dropped:
                raise ValueError('endgame start: INFO %s: its statement %r is neither kept nor dropped' %
                                 (res['info'], line))
        why = 'INFO %s (%s, topic %s)' % (res['info'], res['speaker'], res['topic'])
        for line in res['lines']:
            kind, names = check_statement(data, line, why)
            body.append((' '.join(line.split()), why, kind, names))
    items = []
    for item in cfg['items']:
        base = data.bases.get(item['id'].casefold())
        if base is None or base[0] not in ITEM_TYPES or base[0] != item['type']:
            raise ValueError('endgame start: no %s %s in the game data' % (item['type'], item['id']))
        why = '%s %s' % (base[0], item['id'])
        body.append(('player->AddItem "%s" %d' % (item['id'], int(item['count'])), why, 'additem',
                     {'item': item['id'], 'type': base[0]}))
        if 'placed' in item:
            ref = _one_place(data, item['id'], why)
            if ref != item['placed']:
                raise ValueError('endgame start: %s is placed as %s, not %s' % (item['id'], ref, item['placed']))
            body.append(('"%s"->Disable' % item['id'], 'its placement %d' % ref, 'disable',
                         {'object': item['id'], 'reference': ref}))
        items.append({'id': item['id'], 'type': base[0], 'count': int(item['count']), 'placed': item.get('placed')})
    given = {n['item'].casefold() for _, _, k, n in body if k == 'additem'}
    for ident in cfg['wear']:
        if ident.casefold() not in given:
            raise ValueError('endgame start: %s is to be worn but is not given' % ident)
    unchanged = []
    for row in cfg['unchanged']:
        if 'journal' in row:
            name = row['journal']
            if name.casefold() not in data.journals:
                raise ValueError('endgame start: no journal %s in the game data' % name)
            if any(n.get('journal', '').casefold() == name.casefold() for _, _, _, n in body):
                raise ValueError('endgame start: journal %s is to stay unchanged but a statement writes it' % name)
        else:
            name = row['global']
            g = data.globals.get(name.casefold())
            # a short or long global's start is its stored float as a whole number (DestroyBlight stores the bits of
            # 2.1e-35: it starts at 0)
            start = None if g is None else int(g[1]) if g[0] in 'sl' else float(g[1])
            if g is None or start != row['value']:
                raise ValueError('endgame start: no global %s starting at %s in the game data' % (name, row['value']))
        for reader in row['read_by']:
            s = data.scripts.get(reader.casefold())
            if s is None or name.casefold() not in s.text.casefold():
                raise ValueError('endgame start: %s does not read %s' % (reader, name))
        unchanged.append(dict(row))
    lines = ['begin %s' % SCRIPT_ID,
             '; generated by tools/mwscript/endgamestart.py from the game\'s own records (config/endgame-start.json)']
    lines += [stmt for stmt, _, _, _ in body]
    lines += ['StopScript %s' % SCRIPT_ID, 'end %s' % SCRIPT_ID]
    report = {'script': SCRIPT_ID, 'statements': [dict(line=s, source=w, kind=k, **n) for s, w, k, n in body],
              'items': items, 'wear': list(cfg['wear']), 'unchanged': unchanged, 'level': cfg.get('level'),
              'place': cfg.get('place')}
    return '\n'.join(lines) + '\n', report


def inject(data, config=None):
    """Add AW_EndgameStart to DATA's scripts (compiled with the others); its report. None when the game data has none
    of the named scripts (a test master without the main quest): nothing added."""
    from .gamedata import Script
    cfg = config if config is not None else load_config()
    if not any(b['script'].casefold() in data.scripts for b in cfg['script_blocks']):
        return None
    text, report = generate(data, cfg)
    raw = text.encode('cp1252', 'replace')
    data.scripts[SCRIPT_ID.casefold()] = Script(SCRIPT_ID, 'AmiWind', text, len(raw), 0, {}, [])
    return report
