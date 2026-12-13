# SPDX-License-Identifier: GPL-3.0-only
"""The state of a player who has walked out of the Census and Excise Office, read from the game's own scripts
(DBG-HORS-AFTER-CENSUS-67): the script AW_AfterCensus that 'dbg aw hors' and, since DBG-HORS0-SCRIPTED-STATE-73,
'dbg aw hors 0' start once.

config/after-census.json names the scripts of the one required path out of the office and the speaker whose dialogue
results run on it (Sellus Gravius). Everything the generated script does is read from those, by these rules:
- each placed object that carries a path script gets that script's locals at the last value the script sets them to
  (`set "<object>".<local> to <value>`), unless the config names the statement that gives the after value; the locals
  the engine itself sets (OnActivate, OnPCAdd, OnPCEquip) and those that end at 0 are left alone;
- every lasting switch (EnablePlayerControls, -Fighting, -Magic, -Jumping, -ViewSwitch, EnableVanityMode, the menus
  EnableStatsMenu, -InventoryMenu, -MagicMenu, -MapMenu, EnableRest) at its last Enable or Disable along the path; the
  registration's own windows (EnableClassMenu and the like) are left out, they open a window and keep nothing;
- every global at its last Set along the path (CharGenState -1 from the exit door's script), every StartScript,
  every Unlock, Disable and Enable of a named object, in path order;
- an item a path script belongs to and that lies placed in the world (the papers, the dagger) is taken: it goes into
  the player's inventory and its placement out (Disable); an item held in a container (Fargoth's ring in the courtyard
  barrel) is taken by the engine's own route for that container (aw_state.c AW_CourtyardTakeRing), never twice;
- the speaker's dialogue results run as he runs them, every effect line of each result except the functions the config
  skips (his ShowMap answer about Balmora); a Set of one of his own locals becomes a Set on him.

The script ends with StopScript, so it runs once. A script, a local, a statement or a speaker the config names that the
game data does not have stops the build (ValueError), naming it. compiler.compile_program compiles it like any script.

THE MESSAGE BOX CHECK (DBG-HORS-TUTORIAL-BOX-LEFT-72, DBG-HORS0-SCRIPTED-STATE-73; message_boxes): the result is then
checked against the game's own scripts. Every script with a MessageBox that a record placed where the path's own placed
scripts stand carries (the office's cell and the courtyard's exterior cell; an item held in a container placed there
counts) is run, on paper, from the state the generated script leaves: its locals at the values that script sets (every
other local at 0), the globals it sets at those values, frame after frame until its locals take no new value; a
condition it cannot decide (a distance, a function, another global) can go either way, and one it has already passed on
a path keeps its answer there. A box the script can still show on its own (the player only walking by) stops the build,
naming the script, its object and the box: the path does not end it. A box it shows only when the player himself acts on
something (OnActivate, OnPCAdd, OnPCEquip: the bed's hint, the papers taken again) is listed in the report, as the game
shows it to a player who never did that during the registration.
"""
import json
import re
from pathlib import Path

SCRIPT_ID = 'AW_AfterCensus'
CONFIG = Path(__file__).resolve().parents[2] / 'config' / 'after-census.json'
ENGINE_LOCALS = {'onactivate', 'onpcadd', 'onpcequip', 'onpcdrop', 'onpcsoulgemuse', 'onpcrepair', 'onknockout',
                 'onmurder', 'ondeath', 'pcskipequip'}
SWITCHES = {'playercontrols', 'playerfighting', 'playermagic', 'playerjumping', 'playerviewswitch', 'playerlooking',
            'vanitymode', 'statsmenu', 'inventorymenu', 'magicmenu', 'mapmenu', 'rest'}
ITEM_TYPES = {'BOOK', 'WEAP', 'CLOT', 'ARMO', 'MISC', 'INGR', 'ALCH', 'APPA', 'LOCK', 'PROB', 'REPA', 'LIGH'}
RESULT_FUNCTIONS = {'journal', 'additem', 'removeitem', 'addtopic', 'set', 'enable', 'disable', 'unlock', 'startscript'}
DECLARATION = re.compile(r'^(short|long|float)\s+(\w+)', re.I)
SET = re.compile(r'^set\s+(\w+)\s+to\s+(-?\d+(?:\.\d+)?)\s*$', re.I)
OBJECT_CALL = re.compile(r'^"?([^"]+?)"?\s*->\s*(\w+)\s*$')
# the message box check (message_boxes): a Set of any value, its own or another object's local; a number; another
# object's local ("CharGen Captain".state); a Set of one in the generated script; a comparison (an arrow, ->, is no
# greater-than); the tests the engine sets to 1 when the player himself acts on the object
SET_ANY = re.compile(r'^set\s+("[^"]+"\s*\.|\w+\s*\.)?\s*(\w+)\s+to\s+(.+)$', re.I)
NUMBER = re.compile(r'^-?\d+(?:\.\d+)?$')
REMOTE = re.compile(r'^(?:"([^"]+)"|(\w+))\s*\.\s*(\w+)$')
REMOTE_SET = re.compile(r'^set\s+"([^"]+)"\s*\.\s*(\w+)\s+to\s+(-?\d+(?:\.\d+)?)$', re.I)
CONDITION = re.compile(r'^(.+?)\s*(==|!=|>=|<=|(?<!-)>|<)\s*(.+)$')
ACTION_TESTS = {'onactivate', 'onpcequip', 'onpcadd', 'onpcdrop', 'onpcsoulgemuse', 'onpcrepair'}


def code_lines(text):
    """The statements of a script's text: comments and blank lines out, whitespace folded."""
    for raw in text.replace('\r\n', '\n').split('\n'):
        line = raw.split(';', 1)[0].strip()
        if line:
            yield ' '.join(line.split())


def first_word(line):
    return re.split(r'[\s,(]', line, 1)[0].casefold()


def load_config(path=None):
    return json.loads(Path(path or CONFIG).read_text(encoding='utf-8'))


def _placed_objects(data, script):
    """The record ids (as spelt in the game data) of the placed objects that carry SCRIPT (folded), with their types."""
    out = {}
    for r in data.references:
        if r['script'] == script:
            out.setdefault(r['id'], data.bases.get(r['id'].casefold(), ('', ''))[0])
    return sorted(out.items(), key=lambda kv: kv[0].casefold())


def _holder_of(data, item):
    """1 when a placed container of the game holds ITEM (folded) in its record."""
    for h in data.holder_refs:
        if h.get('type') == 'CONT' and item in data.holdings.get(h['id'], []):
            return True
    return False


def _parse(lines):
    """The statements of a script as a tree: ('if', [(condition, body), ...], else body or None), ('return',),
    ('set', local, value text), ('box', text); every other statement is left out (it shows no box and keeps no local)."""
    root = []
    stack = [root]
    chains = []
    for line in lines:
        word = first_word(line)
        if word in ('begin', 'end'):
            continue
        if word == 'if':
            node = ('if', [(line[2:].strip(), [])], [None])
            stack[-1].append(node)
            chains.append(node)
            stack.append(node[1][0][1])
        elif word == 'elseif' and chains:
            stack.pop()
            chains[-1][1].append((line[6:].strip(), []))
            stack.append(chains[-1][1][-1][1])
        elif word == 'else' and chains:
            stack.pop()
            chains[-1][2][0] = []
            stack.append(chains[-1][2][0])
        elif word == 'endif' and chains:
            stack.pop()
            chains.pop()
        elif word == 'return':
            stack[-1].append(('return',))
        elif word == 'messagebox':
            stack[-1].append(('box', line))
        else:
            m = SET_ANY.match(line)
            if m and not m.group(1):
                stack[-1].append(('set', m.group(2).casefold(), m.group(3).strip()))
    return root


def _operand(text, script_locals, domains, remote, known_globals):
    """The values an operand of a condition can have: a set of numbers, or None (any value)."""
    text = text.strip()
    if NUMBER.match(text):
        return {float(text)}
    word = text.casefold()
    if word in script_locals and word not in ACTION_TESTS:
        return domains.get(word)
    m = REMOTE.match(text)
    if m:
        value = remote.get(((m.group(1) or m.group(2)).casefold(), m.group(3).casefold()))
        return None if value is None else {value}
    if word in known_globals:
        return {known_globals[word]}
    return None                                         # a function, an engine value, another global: any value


def _compare(a, op, b):
    return {'==': a == b, '!=': a != b, '>=': a >= b, '<=': a <= b, '>': a > b, '<': a < b}[op]


def _condition(text, script_locals, domains, remote, known_globals, assumed):
    """(can be true, can be false, its key for the path's assumptions, the side that needs the player's own act:
    True, False or None)."""
    body = text.strip()
    if body.startswith('(') and body.endswith(')'):
        body = body[1:-1].strip()
    key = ' '.join(body.casefold().split())
    if key in assumed:
        return assumed[key], not assumed[key], key, None
    m = CONDITION.match(body)
    if not m:
        return True, True, key, None
    left, op, right = m.group(1).strip(), m.group(2), m.group(3).strip()
    acted = None
    for test, other in ((left, right), (right, left)):
        if test.casefold() in ACTION_TESTS and NUMBER.match(other):
            # the engine sets it to 1 when the player acts (activates, takes, equips), else it is 0
            c = float(other)
            yes = _compare(1.0, op, c) if test is left else _compare(c, op, 1.0)
            no = _compare(0.0, op, c) if test is left else _compare(c, op, 0.0)
            if yes != no:
                acted = yes
    a = _operand(left, script_locals, domains, remote, known_globals)
    b = _operand(right, script_locals, domains, remote, known_globals)
    if a is None or b is None:
        return True, True, key, acted
    results = {_compare(x, op, y) for x in a for y in b}
    return True in results, False in results, key, acted


def _walk(block, state, ctx, out):
    """Run BLOCK from each path STATE (acted, assumptions); the states that fall through its end. OUT gathers the
    boxes reached and the values the locals are set to; ctx['free'] leaves out every branch that needs the player's
    own act."""
    states = [state]
    for node in block:
        after = []
        for acted, assumed in states:
            if node[0] == 'return':
                continue
            if node[0] == 'box':
                out['boxes'].append((node[1], acted))
            elif node[0] == 'set':
                if node[1] in ctx['locals']:
                    out['sets'].append((node[1], float(node[2]) if NUMBER.match(node[2]) else None))
            elif node[0] == 'if':
                prior = dict(assumed)
                taken = False
                for condition, body in node[1]:
                    can, cannot, key, needs = _condition(condition, ctx['locals'], ctx['domains'], ctx['remote'],
                                                         ctx['globals'], prior)
                    if can and not (ctx['free'] and needs is True):
                        after += _walk(body, (acted or needs is True, {**prior, key: True}), ctx, out)
                    if not cannot:
                        taken = True
                        break
                    if ctx['free'] and needs is False:
                        taken = True                       # the rest needs the player's act: not on a free path
                        break
                    acted = acted or needs is False
                    prior[key] = False
                if not taken:
                    if node[2][0] is not None:
                        after += _walk(node[2][0], (acted, prior), ctx, out)
                    else:
                        after.append((acted, prior))
                continue
            after.append((acted, assumed))
        # one state per distinct path (who acted, what was assumed): the scripts are short, the paths few
        states = [(a, dict(s)) for a, s in sorted({(a, tuple(sorted(s.items()))) for a, s in after})]
    return states


def _reachable_boxes(script, start, remote, known_globals, free):
    """The message boxes SCRIPT can still show, frame after frame, from its locals' START values (every local not
    given starts at 0); with FREE, only those it shows without the player's own act."""
    lines = list(code_lines(script.text))
    names = {m.group(2).casefold() for m in (DECLARATION.match(l) for l in lines) if m}
    tree = _parse(lines)
    domains = {n: {float(start.get(n, 0))} for n in names}
    found = []
    for _ in range(64):                                  # frame after frame, until the locals take no new value
        out = {'boxes': [], 'sets': []}
        ctx = {'locals': names, 'domains': domains, 'remote': remote, 'globals': known_globals, 'free': free}
        _walk(tree, (False, {}), ctx, out)
        found = out['boxes']
        grown = False
        for name, value in out['sets']:
            if domains[name] is None:
                continue
            if value is None:
                domains[name] = None
                grown = True
            elif value not in domains[name]:
                domains[name].add(value)
                grown = True
        if not grown:
            break
    seen, boxes = set(), []
    for text, acted in found:
        if (text, acted) not in seen:
            seen.add((text, acted))
            boxes.append((text, acted))
    return boxes


def _on_the_path(data, cfg):
    """The places the path's own placed scripts stand in: interior cells by name, the outdoors by grid cell."""
    path = {n.casefold() for n in cfg['scripts']}
    return {_place(r) for r in data.references if r['script'] in path}


def _place(r):
    return r['cell'].casefold() if r.get('interior') else tuple(r.get('cell') or ())


def message_boxes(data, cfg, body, known_globals):
    """DBG-HORS-TUTORIAL-BOX-LEFT-72: every script of the game placed (or held in a placed container) where the path's
    own placed scripts stand that holds a MessageBox, run from the state BODY leaves: the boxes it can still show on
    its own (a failure of the state) and those it shows only on the player's own act (activating, taking, equipping).
    Read from the game's scripts, never from a list of texts."""
    remote = {}
    for stmt, _ in body:
        m = REMOTE_SET.match(stmt)
        if m:
            remote[(m.group(1).casefold(), m.group(2).casefold())] = float(m.group(3))
    places = _on_the_path(data, cfg)
    holders = []                                         # (folded script id, the object as named, its place)
    for r in data.references:
        if _place(r) in places:
            holders.append((r['script'], r['id'], _place(r)))
    for h in data.holder_refs:
        if _place(h) in places:
            for item in data.holdings.get(h['id'], []):
                base = data.bases.get(item)
                if base and base[1]:
                    holders.append((base[1], item, _place(h)))
    report = {'checked': [], 'automatic': [], 'on_the_players_act': []}
    done = set()
    for script_id, obj, place in sorted(holders, key=lambda h: (h[0], h[1].casefold())):
        script = data.scripts.get(script_id)
        if script is None or (script_id, obj.casefold()) in done or not re.search(r'\bmessagebox\b', script.text, re.I):
            continue
        done.add((script_id, obj.casefold()))
        start = {local: value for (who, local), value in remote.items() if who == obj.casefold()}
        free = _reachable_boxes(script, start, remote, known_globals, True)
        every = _reachable_boxes(script, start, remote, known_globals, False)
        where = place if isinstance(place, str) else 'exterior %d,%d' % place
        report['checked'].append({'script': script.id, 'object': obj, 'place': where})
        on_its_own = list(dict.fromkeys(text for text, _ in free))
        for text in on_its_own:
            report['automatic'].append({'script': script.id, 'object': obj, 'place': where, 'box': text})
        for text in dict.fromkeys(text for text, _ in every):
            if text not in on_its_own:
                report['on_the_players_act'].append({'script': script.id, 'object': obj, 'place': where, 'box': text})
    return report


def generate(data, config=None):
    """(script text, report) of AW_AfterCensus from DATA (mwscript.gamedata.GameData) and the path CONFIG."""
    cfg = config if config is not None else load_config()
    windows = {w.casefold() for w in cfg.get('window_openers', [])}
    skip = {f.casefold() for f in cfg.get('skip_functions', [])}
    overrides = {k.casefold(): v for k, v in cfg.get('local_values', {}).items()}
    sets, switches, calls, takes, sources = [], {}, [], [], []
    globals_final = {}
    used_overrides = set()
    for name in cfg['scripts']:
        script = data.scripts.get(name.casefold())
        if script is None:
            raise ValueError('after census: the path script %s is not in the game data' % name)
        lines = list(code_lines(script.text))
        locals_ = [m.group(2) for m in (DECLARATION.match(l) for l in lines) if m]
        last = {}
        for line in lines:
            m = SET.match(line)
            if m and m.group(1).casefold() in {v.casefold() for v in locals_}:
                last[m.group(1).casefold()] = m.group(2)
            elif m and m.group(1).casefold() in data.globals:
                globals_final[m.group(1).casefold()] = (data.globals[m.group(1).casefold()][2], m.group(2), name)
            word = first_word(line)
            if word in windows:
                continue
            sw = re.match(r'^(enable|disable)(\w+)$', word)
            if sw and sw.group(2) in SWITCHES:
                switches.pop(sw.group(2), None)          # the last call wins, in path order
                switches[sw.group(2)] = (line.split()[0], name)
            elif word == 'startscript':
                calls.append((line, name))
            o = OBJECT_CALL.match(line)
            if o and o.group(2).casefold() in ('unlock', 'disable', 'enable') and not o.group(1).casefold() == 'player':
                calls.append(('"%s"->%s' % (o.group(1), o.group(2)), name))
        for local in locals_:
            key = '%s.%s' % (name.casefold(), local.casefold())
            if local.casefold() in ENGINE_LOCALS:
                continue
            value = last.get(local.casefold())
            if key in overrides:
                m = SET.match(' '.join(overrides[key].split()))
                if not m or m.group(1).casefold() != local.casefold() or \
                        ' '.join(overrides[key].split()).casefold() not in {l.casefold() for l in lines}:
                    raise ValueError('after census: %s has no statement %r' % (name, overrides[key]))
                value = m.group(2)
                used_overrides.add(key)
            if value is None or float(value) == 0:
                continue
            for obj, kind in _placed_objects(data, name.casefold()):
                if kind in ITEM_TYPES:
                    continue                                   # a taken item's script: its copy goes with it
                sets.append(('set "%s".%s to %s' % (obj, local, value), name))
        record = [(rid, t) for rid, (t, s) in data.bases.items() if s == name.casefold() and t in ITEM_TYPES]
        for rid, kind in record:
            placed = _placed_objects(data, name.casefold())
            if placed:
                for obj, _ in placed:
                    takes.append(('player->AddItem "%s" 1' % obj, name))
                    takes.append(('"%s"->Disable' % obj, name))
            elif _holder_of(data, rid):
                sources.append({'script': name, 'item': rid, 'taken': 'by the engine\'s route for its container'})
    missing = set(overrides) - used_overrides
    if missing:
        raise ValueError('after census: local_values names what the path does not have: %s' % ', '.join(sorted(missing)))
    speaker = cfg['speaker'].casefold()
    results = [text for (who, text) in data.results if who == speaker]
    if not results:
        raise ValueError('after census: no dialogue results of %s' % cfg['speaker'])
    speaker_locals = set()
    for (rid, (t, s)) in data.bases.items():
        if rid == speaker and s in data.scripts:
            speaker_locals = {m.group(2).casefold() for m in (DECLARATION.match(l) for l in
                              code_lines(data.scripts[s].text)) if m}
    said = []
    for text in results:
        for line in code_lines(text):
            word = first_word(line.split('->', 1)[-1].strip()) if '->' in line else first_word(line)
            if word in skip or word not in RESULT_FUNCTIONS:
                continue
            m = SET.match(line)
            if m and m.group(1).casefold() in speaker_locals:
                line = 'set "%s".%s to %s' % (cfg['speaker'], m.group(1), m.group(2))
            said.append((line, 'the dialogue results of %s' % cfg['speaker']))
    # an item the path takes and the speaker takes back (the papers handed in): neither, so its pick-up script never
    # sees it arrive; its placement still goes out
    for line, _ in list(said):
        m = re.match(r'^player\s*->\s*removeitem\s*,?\s*"([^"]+)"\s*,?\s*1$', line, re.I)
        add = m and 'player->AddItem "%s" 1' % m.group(1)
        hit = next((t for t in takes if m and t[0].casefold() == add.casefold()), None)
        if hit:
            takes.remove(hit)
            said = [s for s in said if s[0] != line]
            sources.append({'item': m.group(1), 'taken': 'picked up and handed back on the path: placement out only'})
    body = []
    for _, (spelt, value, name) in sorted(globals_final.items()):
        body.append(('set %s to %s' % (spelt, value), name))
    body += sets
    body += [(word, name) for word, name in switches.values() if word.casefold().startswith('enable')]
    body += calls + takes + said
    lines = ['begin %s' % SCRIPT_ID,
             '; generated by tools/mwscript/aftercensus.py from the game\'s own scripts (config/after-census.json)']
    lines += [stmt for stmt, _ in body]
    lines += ['StopScript %s' % SCRIPT_ID, 'end %s' % SCRIPT_ID]
    known_globals = {key: float(value) for key, (_, value, _) in globals_final.items()}
    boxes = message_boxes(data, cfg, body, known_globals)
    if boxes['automatic']:
        raise ValueError('after census: a message box of the opening still shows on its own after this state: %s '
                         '(config/after-census.json: the path does not end the script that shows it)' % '; '.join(
                             '%s on %s (%s): %s' % (b['script'], b['object'], b['place'], b['box'][:72])
                             for b in boxes['automatic']))
    report = {'script': SCRIPT_ID, 'statements': [{'line': s, 'from': n} for s, n in body],
              'switches_left_off': sorted(w for w, _ in switches.values() if w.casefold().startswith('disable')),
              'taken_elsewhere': sources, 'message_boxes': boxes}
    return '\n'.join(lines) + '\n', report


def inject(data, config=None):
    """Add AW_AfterCensus to DATA's scripts (compiled with the others); its report. None when the game data has none of
    the path (a test master without the opening): nothing added."""
    from .gamedata import Script
    cfg = config if config is not None else load_config()
    if not any(n.casefold() in data.scripts for n in cfg['scripts']):
        return None
    text, report = generate(data, cfg)
    raw = text.encode('cp1252', 'replace')
    data.scripts[SCRIPT_ID.casefold()] = Script(SCRIPT_ID, 'AmiWind', text, len(raw), 0, {}, [])
    return report
