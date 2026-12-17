# SPDX-License-Identifier: GPL-3.0-only
"""The quest run's verdict (tools/quest_ladder.py; DBG-PLAYTHROUGH-73).

The logs here are made: the quest macro's own steps (tests/macros/quests/main/opening_seyda_to_caius.awdbg, read as
the game reads it: if, until with its tries, the handlers of on) are played against a small model of the game that
prints the lines the game prints (the step lines of the script executor, dbg goto and dbg interact, dbg autodialogue
and the Event lines of dbg events), in the forms of engine/aga/src/aw_exec.c, aw_interact.c, aw_autodial_rules.c and
aw_events.c. One run passes; the broken ones fail at each rung of the ladder, and the first rung without its evidence
is the one named. The same opening as a chain of segments (quests/main/opening_chain_to_hasphat, its calls expanded as
the executor expands them) is played the same way, with its next rung, Hasphat Antabolis's favor.
"""
import io
import math
import re
import shlex
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import quest_ladder as ql  # noqa: E402

QUEST = 'quests/main/opening_seyda_to_caius'
MACRO = ROOT / 'tests' / 'macros' / (QUEST + '.awdbg')
HANDLER = ROOT / 'tests' / 'macros' / 'quests' / 'main' / 'stop_on_event.awdbg'
ORIGIN = QUEST + '.awdbg'
CHAIN = 'quests/main/opening_chain_to_hasphat'
CHAIN_STEPS = 181    # tools/macro_library.py expands it to that many steps
BOX = 'quests/main/chain_to_puzzle_box'
BOX_STEPS = 238      # tools/macro_library.py expands it to that many steps
INTERACT_WAITS = 3   # the box's use is the third 'waitfor line "interact: done" timeout 300' of the chain
NOTES = 'quests/main/from_puzzle_box_to_hasphat_notes'
NOTES_STEPS = 63     # tools/macro_library.py expands it to that many steps
# what the waypoint save puzzle_box holds (the state at the end of the box chain's run, as its kept rung checks it)
PUZZLE_BOX = {'map': 'ri273ed45816', 'journal': {'A1_1_FindSpymaster': 18, 'A1_2_AntabolisInformant': 7},
              'items': {'misc_dwrv_ark_cube00': 1, 'gold_001': 287, 'bk_a1_1_caiuspackage': 0}}
SHARN = 'quests/main/from_hasphat_notes_to_sharn_orders'
SHARN_STEPS = 65     # tools/macro_library.py expands it to that many steps
# what the waypoint save hasphat_notes holds (as the notes rung's kept stage checks it)
HASPHAT_NOTES = {'map': 'bmfighters', 'journal': {'A1_1_FindSpymaster': 18, 'A1_2_AntabolisInformant': 15},
                 'items': {'misc_dwrv_ark_cube00': 0, 'bk_a1_2_antabolistocosades': 1, 'gold_001': 287}}
ERRAND = 'quests/main/from_sharn_orders_to_sharn_errand'
ERRAND_STEPS = 62    # tools/macro_library.py expands it to that many steps
# what the waypoint save sharn_orders holds (as the orders rung's kept stage checks it)
SHARN_ORDERS = {'map': 'bmcaius', 'journal': {'A1_1_FindSpymaster': 18, 'A1_2_AntabolisInformant': 20,
                                              'A1_4_MuzgobInformant': 1},
                'items': {'misc_dwrv_ark_cube00': 0, 'bk_a1_2_antabolistocosades': 0, 'gold_001': 287}}
SKULL = 'quests/main/from_sharn_errand_to_llevule_skull'
SKULL_STEPS = 55     # tools/macro_library.py expands it to that many steps
# what the waypoint save sharn_errand holds (as the errand rung's kept stage checks it)
SHARN_ERRAND = {'map': 'bmmages', 'journal': {'A1_1_FindSpymaster': 18, 'A1_2_AntabolisInformant': 20,
                                              'A1_4_MuzgobInformant': 12},
                'items': {'fireblade': 1, 'sc_taldamsscorcher': 2, 'sc_vitality': 2, 'gold_001': 287}}
CULT = 'quests/main/from_llevule_skull_to_sharn_notes'
CULT_STEPS = 63      # tools/macro_library.py expands it to that many steps
# what the waypoint save llevule_skull holds (as the tomb rung's kept stage checks it)
LLEVULE_SKULL = {'map': 'ri8c361151ce', 'journal': dict(SHARN_ERRAND['journal']),
                 'items': dict(SHARN_ERRAND['items'], misc_skull_llevule=1)}
# the waypoint run from llevule_skull: the skull given under errand, her notes under Nerevarine cult, goodbye
CULT_TALKS = (
    ('Errand', 4402, [
        'Event: Item removed (id: misc_skull_llevule, count 1, now 0)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 15)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 15, text: I delivered the skull.)']),
    ('Nerevarine cult', 4420, [
        'Event: Item added (id: bk_a1_4_sharnsnotes, count 1, now 1)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 20)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 20, text: Sharn gave me notes for Caius.)']),
    (None, -1, []),
)

# the road's targets: map, cell, region, local and global position (the macro's place rows), and how a run gets there
# in this model: a target in the map the player is in is walked to along the grid, one in another map teleported to
PLACES = {
    363698: ('activator', 'active_sign_balmora_01', 'seyda', '-2,-9', 'Bitter Coast Region', '-40 1132 70', '-11425 -67150 283'),
    363600: ('activator', 'active_sign_balmora_02', 'seyda', '-1,-9', 'Bitter Coast Region', '2330 441 264', '-1944 -69915 1057'),
    341492: ('activator', 'active_sign_balmora_02', 'seyda', '0,-9', 'Ascadian Isles Region', '3282 1084 184', '1867 -67343 737'),
    6130: ('activator', 'active_sign_balmora_01', 'rcm1_m7', '-1,-7', 'Ascadian Isles Region', '588 -990 324', '-1740 -57208 1297'),
    363568: ('activator', 'active_sign_balmora_02', 'rcm1_m7', '-1,-7', 'Ascadian Isles Region', '-139 232 242', '-4652 -52319 970'),
    341563: ('activator', 'active_sign_balmora_02', 'rcm1_m4', '-1,-4', 'Ascadian Isles Region', '-431 649 159', '-5822 -26072 636'),
    363253: ('activator', 'active_sign_balmora_01', 'rcm1_m3', '-1,-3', 'West Gash Region', '-760 376 242', '-7137 -18972 971'),
    323901: ('activator', 'active_sign_balmora_01', 'balmora', '-2,-3', 'West Gash Region', '2571 -1635 210', '-10194 -18828 843'),
    32637: ('door', 'hlaalu_loaddoor_ 02', 'balmora', '-2,-2', 'West Gash Region', '1305 -90 141', '-15259 -12649 564'),
    67647: ('person', 'caius cosades', 'bmcaius', None, None, '-8 -48 18', None),
    67614: ('person', 'hasphat antabolis', 'bmfighters', None, None, '210 -380 -250', None),
    67617: ('person', 'sharn gra-muzgob', 'bmmages', None, None, '488 -1675 -727', None),
    376620: ('item', 'misc_skull_llevule', 'ri8c361151ce', None, None, '2559 4401 13262', None),
    369136: ('item', 'misc_dwrv_ark_cube00', 'ri273ed45816', None, None, '120 -64 30', None),
    57329: ('activator', 'active_de_p_bed_04', 'bmcaius', None, None, '-38 -7 25', None),
    # the tomb's doors: the master's placements (no run has reached them yet; an exterior local is the map's own)
    148757: ('door', 'ex_velothi_loaddoor_01', 'seyda', '-1,-9', 'Bitter Coast Region', 'unknown', '-898 -66312 705'),
    332331: ('door', 'in_velothismall_ndoor_01', 'ri8c361151ce', None, None, '1088 5636 13760', None),
    332329: ('door', 'in_velothismall_ndoor_01', 'ri8c361151ce', None, None, '2624 4868 13248', None),
    # Mehra Milo: the master's placement in the Library of Vivec (no run has reached her yet: the map's local unknown)
    294923: ('person', 'mehra milo', 'vpi011', None, None, 'unknown', None),
}
ROOMS = {'bmcaius': 'Balmora, Caius Cosades\' House', 'bmfighters': 'Balmora, Guild of Fighters',
         'ri273ed45816': 'Arkngthand, Cells of Hollow Hand', 'bmmages': 'Balmora, Guild of Mages',
         'ri8c361151ce': 'Andrano Ancestral Tomb', 'vpi011': 'Vivec, Library of Vivec'}
# what using an item prints (its script's lines first, then the interact done line), and dbg quest's status line
USES = {369136: [
    'Event: Journal notice (text: Your journal has been updated., shown)',
    'Event: Journal updated (id: A1_2_AntabolisInformant, index 7)',
    'Event: Journal entry (id: A1_2_AntabolisInformant, index 7, text: I found the Dwemer puzzle box.)',
    'Event: Quest status (id: A1_2_AntabolisInformant, name: Antabolis Informant, active)',
    'Event: Item added (id: misc_dwrv_ark_cube00, count 1, now 1)'],
    376620: ['Event: Item added (id: misc_skull_llevule, count 1, now 1)']}   # no script: the take alone
TITLES = {'A1_1_FindSpymaster': 'Report to Caius Cosades', 'A1_2_AntabolisInformant': 'Antabolis Informant',
          'A1_4_MuzgobInformant': 'Gra-Muzgob Informant'}
# the stages the image's journal marks finished (Tribunal.esm and Bloodmoon.esm, after Morrowind.esm, which marks none
# of these quests: tools/prepare_world_ui.py journal_assets)
FINISHED = {('A1_1_FindSpymaster', 18), ('A1_2_AntabolisInformant', 20), ('A1_4_MuzgobInformant', 55),
            ('A1_10_MehraMilo', 50), ('A1_7HuleeyaInformant', 50), ('A1_6_AddhiranirrInformant', 45),
            ('A1_V_VivecInformants', 50), ('A1_11_ZainsubaniInformant', 50)}
# the conversation, run by run (dbg autodialogue guided ...): the topic the window reports, an INFO entry of the
# dialogue table, and the Event lines its answer's script prints
TALKS = (
    ('Report to Caius Cosades', 4101, []),
    ('Report to Caius Cosades', 4102, ['Event: Item removed (id: bk_a1_1_caiuspackage, count 1, now 0)']),
    ('Report to Caius Cosades', 4104, [
        'Event: Journal updated (id: A1_1_FindSpymaster, index 14)',
        'Event: Journal entry (id: A1_1_FindSpymaster, index 14, text: I have joined the Blades.)',
        'Event: Quest status (id: A1_1_FindSpymaster, name: Report to Caius Cosades, active)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Faction rank changed (id: Blades, rank 0, was -1)']),
    ('orders', 4210, [
        'Event: Journal updated (id: A1_1_FindSpymaster, index 18)',
        'Event: Journal entry (id: A1_1_FindSpymaster, index 18, text: Caius gave me 200 drakes.)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Item added (id: gold_001, count 200, now 287)']),
    ('orders', 4212, []),
    ('orders', 4213, [
        'Event: Journal updated (id: A1_2_AntabolisInformant, index 1)',
        'Event: Journal entry (id: A1_2_AntabolisInformant, index 1, text: Caius told me to see Hasphat Antabolis.)',
        'Event: Quest status (id: A1_2_AntabolisInformant, name: Antabolis Informant, active)',
        'Event: Journal notice (text: Your journal has been updated., shown)']),
    (None, -1, []),
    # the chain's next rung (the opening's run ends before it)
    ('Favor', 4301, [
        'Event: Journal updated (id: A1_2_AntabolisInformant, index 5)',
        'Event: Journal entry (id: A1_2_AntabolisInformant, index 5, text: Hasphat wants a Dwemer puzzle box.)',
        'Event: Journal notice (text: Your journal has been updated., shown)']),
    (None, -1, []),
)
# the waypoint run from puzzle_box: the box given under favor, the notes under Sixth House, goodbye (the engine prints
# the notice first, then the journal line: engine/aga/src/aw_events.c)
NOTES_TALKS = (
    ('Favor', 4302, [
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_2_AntabolisInformant, index 10)',
        'Event: Journal entry (id: A1_2_AntabolisInformant, index 10, text: I gave Hasphat the puzzle box.)',
        'Event: Item removed (id: misc_dwrv_ark_cube00, count 1, now 0)']),
    ('Sixth House', 4310, [
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_2_AntabolisInformant, index 15)',
        'Event: Journal entry (id: A1_2_AntabolisInformant, index 15, text: Hasphat gave me notes for Caius.)',
        'Event: Item added (id: bk_a1_2_antabolistocosades, count 1, now 1)']),
    (None, -1, []),
)
# the waypoint run from hasphat_notes: the notes given under orders, the orders again, goodbye
SHARN_TALKS = (
    ('orders', 4216, [
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_2_AntabolisInformant, index 20)',
        'Event: Journal entry (id: A1_2_AntabolisInformant, index 20, text: I gave Caius the notes.)',
        'Event: Quest status (id: A1_2_AntabolisInformant, name: Antabolis Informant, finished)',
        'Event: Item removed (id: bk_a1_2_antabolistocosades, count 1, now 0)']),
    ('orders', 4214, [
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 1)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 1, text: Caius sent me to Sharn gra-Muzgob.)',
        'Event: Quest status (id: A1_4_MuzgobInformant, name: Gra-Muzgob Informant, active)']),
    (None, -1, []),
)
# the waypoint run from sharn_orders: Sharn's errand, her directions to the tomb with Fireblade, goodbye
ERRAND_TALKS = (
    ('Errand', 4401, [
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 10)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 10, text: Sharn wants the skull of Llevule Andrano.)',
        'Event: Topic added (id: necromancers)']),
    ('Andrano Ancestral Tomb', 4410, [
        'Event: Item added (id: fireblade, count 1, now 1)',
        'Event: Item added (id: sc_taldamsscorcher, count 2, now 2)',
        'Event: Item added (id: sc_vitality, count 2, now 2)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 12)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 12, text: The tomb is south of Pelagiad.)']),
    (None, -1, []),
)
APPRENTICE = 'quests/main/from_sharn_notes_to_blades_apprentice'
APPRENTICE_STEPS = 63  # tools/macro_library.py expands it to that many steps
# the waypoint run from sharn_notes: the notes given under orders (the promotion), the scrolls, goodbye
APPRENTICE_TALKS = (
    ('orders', 4230, [
        'Event: Item removed (id: bk_a1_4_sharnsnotes, count 1, now 0)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 25)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 25, text: Caius was happy with the notes.)',
        'Event: Faction rank changed (id: Blades, rank 1, was 0)']),
    ('Blades Apprentice', 4240, [
        'Event: Item added (id: sc_divineintervention, count 1, now 1)',
        'Event: Item added (id: sc_almsiviintervention, count 1, now 1)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_4_MuzgobInformant, index 55)',
        'Event: Journal entry (id: A1_4_MuzgobInformant, index 55, text: I am a Blades Apprentice.)']),
    (None, -1, []),
)


def chain_lines(path, args=(), at=None):
    """The steps of a macro with every call expanded as the executor expands it: the called macro's steps, its
    arguments put in for $1, $2 ..., each carrying the line of the call in the top-level file."""
    out = []
    for no, t in script_lines(path):
        for k in range(len(args), 0, -1):
            t = t.replace('$%d' % k, args[k - 1])
        if t.startswith('call '):
            words = shlex.split(t[5:])
            out += chain_lines(ROOT / 'tests' / 'macros' / (words[0] + '.awdbg'), words[1:], at or no)
        else:
            out.append((at or no, t))
    return out


def script_lines(path):
    """The steps of a script file as the game reads them: (file line, text), comments and blank lines left out."""
    out = []
    for no, raw in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        t = raw.strip()
        if t and not t.startswith('#') and not t.startswith('//'):
            out.append((no, t))
    return out


def blocks(steps, i=0, closing=False):
    """The steps as a tree: ('step', no, text), ('if', no, text, body, end), ('until', no, text, body, end)."""
    out = []
    while i < len(steps):
        no, t = steps[i]
        if t in ('end', 'endif'):
            if closing:
                return out, i
            raise ValueError('end without its block at line %d' % no)
        if t.startswith('if ') or t.startswith('until '):
            body, j = blocks(steps, i + 1, True)
            out.append((t.split(' ', 1)[0], no, t, body, steps[j][0]))
            i = j + 1
            continue
        out.append(('step', no, t))
        i += 1
    return out, i


class Stop(Exception):
    pass


class MadeRun:
    """The macro played against the model. CHANGE maps (step text, its occurrence from 1) to what differs there:
    out (the lines it prints instead), game (the model's state set after it), event (an event while it waits, whose
    handler stops the run). HOSTILE: the road legs (by reference) where someone fights the player on the first try.
    CUT: the log ends after that many step lines, with no done line. QUEST and TOTAL: the macro played (its calls
    expanded) and its step count. SAVED: the state a waypoint save holds, loaded before the script (map, journal,
    items); TALKS: the conversations of this run, in order."""

    def __init__(self, change=None, hostile=(), cut=None, quest=QUEST, total=155, saved=None, talks=None):
        self.change, self.hostile, self.cut = change or {}, set(hostile), cut
        self.origin, self.total = quest + '.awdbg', total
        self.steps = chain_lines(ROOT / 'tests' / 'macros' / self.origin)
        self.lines = ['dbgscript %s started: %d steps from awdbg/%s' % (self.origin, total, self.origin)]
        self.game = {'map': 'seyda', 'journal': {}, 'items': {}, 'alive': True, 'screen': 'game', 'faction': {},
                     'speaker': 'Caius Cosades'}
        if saved:
            self.game.update(map=saved['map'], journal=dict(saved['journal']), items=dict(saved['items']))
        self.talks = talks or TALKS
        self.seen = {}
        self.k = 0
        self.ended = 0
        self.talk = 0
        self.prev = []
        self.handlers = {}
        self.failed = None
        self.bid, self.of, self.answers = 'q1', 64, 0   # the batch whose steps run (a handler's: ID.on-EVENT-R)

    # -- the log --
    def step_line(self, no, text, state, detail='', secs=0.1, tries=None):
        self.k += 1
        if self.cut is not None and self.k > self.cut and self.bid == 'q1':
            raise Stop()
        shown = 'try %d/%d: %s' % (tries[0], tries[1], text) if tries and tries[0] > 1 else text
        self.lines.append('batch %s step %d/%d %s in %.1f s: %s%s at %s:%d' % (
            self.bid, (self.k - 1) % self.of + 1, self.of, state, secs, shown, ' (%s)' % detail if detail else '',
            self.origin, no))

    def say(self, lines):
        self.lines += lines
        return lines

    # -- the model --
    def events(self, out):
        """The model's state after the Event lines printed."""
        for x in out:
            m = re.match(r'^Event: Journal updated \(id: (\S+), index (\d+)\)', x)
            if m:
                self.game['journal'][m.group(1)] = int(m.group(2))
            m = re.match(r'^Event: Item (?:added|removed) \(id: ([^,]+), count \d+, now (\d+)\)', x)
            if m:
                self.game['items'][m.group(1)] = int(m.group(2))

    def place(self, ref):
        kind, oid, m, cell, region, local, glob = PLACES[ref]
        if cell:
            return 'map %s, Exterior, cell %s (%s), local %s, global %s, facing N' % (m, cell, region, local, glob)
        return 'map %s, Interior, cell "%s", local %s, facing E' % (m, ROOMS[m], local)

    def command(self, text, n):
        g = self.game
        if text.startswith('echo '):
            return [text[5:]]
        if text == 'dbg aw hors':
            g.update(map='seyda', screen='game', alive=True)
            g['journal']['A1_1_FindSpymaster'] = 1
            g['items'].update({'bk_a1_1_caiuspackage': 1, 'gold_001': 87})
            return ['Event: Journal updated (id: A1_1_FindSpymaster, index 1)',
                    'Event: Item added (id: bk_a1_1_caiuspackage, count 1, now 1)',
                    'Created Hors: Nord, Barbarian, The Steed; walked out of the census office.']
        m = re.match(r'^dbg (goto|interact) ref (\d+) (\w+) path$', text)
        if m:
            verb, ref = m.group(1), int(m.group(2))
            kind, oid, mp, cell, region, local, glob = PLACES[ref]
            how = 'waypoint-assisted' if mp == g['map'] else 'teleport-assisted'
            route = 'grid, 14 of 14 points walked, 0 seams, 0 side steps, 0 times round' if how != 'teleport-assisted' \
                else 'teleport fallback (the target is in map %s)' % mp
            start = '%s: start: %s %s, reference %d, base, %s; by auto, over the path grid' % (
                verb, kind, oid, ref, 'map %s (Interior) at %s' % (mp, local) if not cell else
                'Exterior cell %s at global %s' % (cell, glob))
            g['map'] = mp
            if verb == 'goto':
                done = 'goto: done: reached: %s faced, 40 from the eye (use reach 48); at %s; %s; route %s' % (
                    oid, self.place(ref), how, route)
            elif kind == 'door':
                g['map'] = 'bmcaius'
                done = 'interact: done: door used: %s (reference %d); at %s; %s; route %s' % (
                    oid, ref, self.place(67647), how, route)
            elif kind == 'item':
                return [start] + USES[ref] + [
                    'interact: done: item taken: %s (%s carried 1, was 0); at %s; full gameplay; route straight' % (
                        oid, oid, self.place(ref))]
            else:
                g['screen'], g['speaker'] = 'dialogue', oid.title()
                done = 'interact: done: dialogue opened: %s (%s, disposition 50); at %s; full gameplay; ' \
                       'route straight' % (oid, g['speaker'], self.place(ref))
            return [start, done]
        if text.startswith('dbg autodialogue guided '):
            word = text.split(' ', 3)[3]
            topic, entry, events = self.talks[self.talk]
            self.talk += 1
            sid = ql.step_id(word) if word != 'goodbye' else 'button:goodbye'
            out = ['Autodialogue: guided, 1 step: %s' % ql.step_id(word),
                   'Autodialogue: conversation open (%s), generation 1' % g['speaker']]
            if topic is None:
                g['screen'] = 'game'
                out.append('Autodialogue step 1/1 %s: OK: the conversation closed' % sid)
            else:
                out.append('Autodialogue step 1/1 %s: OK: topic "%s", INFO entry %d, generation 2' % (sid, topic, entry))
            out.append('Autodialogue: done: OK (1 step, %s)' % g['speaker'])
            return out + events
        if text == 'aw_quicksave':
            self.saved = {'journal': dict(g['journal']), 'items': dict(g['items'])}
            return ['Saved Quicksave (204800 bytes, generation 9).']
        if text == 'aw_quickload':
            g['journal'], g['items'] = dict(self.saved['journal']), dict(self.saved['items'])
            return ['Game restored: Hors.']
        if text.startswith('dbg fightallhostiles'):
            g['hostile'] = False
            return ['dbg fightallhostiles: enemy 1: cliff racer (reference 9001, creature), 300 units away',
                    'dbg fightallhostiles: OK: all enemies down after 12.0 s: 1 enemy, 1 killed, 0 failed: 9 swings, '
                    '6 hits, 3 misses, 40 health dealt, 8 taken, 1 blocked, 0 heals; once']
        m = re.match(r'^dbg quest (\S+)$', text)
        if m:   # aw_questdbg.c show(): its head line
            q, v = m.group(1), g['journal'].get(m.group(1), 0)
            return ['%s (%s): stage %d now, %s; 6 stages' % (TITLES.get(q, q), q, v,
                                                             'finished' if (q, v) in FINISHED else 'active')]
        m = re.match(r'^player->additem "?([^"]+?)"? (\d+)$', text)
        if m:   # aw_events.c item_line, the id in lower case
            oid = m.group(1).lower()
            now = g['items'].get(oid, 0) + int(m.group(2))
            return ['Event: Item added (id: %s, count %s, now %d)' % (oid, m.group(2), now)]
        if text == 'dbg ready weapon':   # aw_fight.c stance_end
            return ['dbg ready: weapon: OK in 0.6 s (1 step): iron battle axe']
        m = re.match(r'^"?([a-z0-9_]+)"?->activate$', text, re.I)
        if m:   # aw_mwhost.c console_special: the use passed to the object's own script, then its lines
            ref = next(r for r, p in PLACES.items() if p[1] == m.group(1).lower())
            return ['activate: used; its script\'s OnActivate takes it (reference %d).' % ref] + USES[ref]
        if text.startswith('dbg events'):
            return ['Events: %s' % text[11:]]
        if text.startswith('dbg autoheal'):
            return ['dbg autoheal: %s' % text[13:]]
        if text == 'dbg screen':
            return ['aw-screen 1 {"r":"report","seq":7,"top":"%s"}' % self.game['screen']]
        return []

    def condition(self, cond, out):
        """True or False and what was seen, for a waitfor, assert, if or until condition."""
        g = self.game
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        c = re.sub(r' tries \d+$', '', c)
        w = c.split(' ', 1)
        kind, arg = w[0], (w[1] if len(w) > 1 else '')
        if kind == 'line':
            want = arg.strip('"')
            return any(want in x for x in out), 'the lines since the step before'
        # aw_exec.c: loaded and map need the game in play (seen 2026-12-17: a dialogue window open on arrival kept
        # 'waitfor loaded' and 'waitfor map' false for 300 s, "screen dialogue, not in play")
        play = g['screen'] != 'dialogue'
        if kind == 'loaded':
            return play, 'map %s, %s' % (g['map'], 'in play' if play else 'screen dialogue, not in play')
        if kind == 'map':
            return play and arg in g['map'], 'map %s%s' % (g['map'], '' if play else ', screen dialogue, not in play')
        if kind == 'screen':
            return g['screen'] == arg, 'screen %s' % g['screen']
        if kind == 'alive':
            return g['alive'], '%s: %s' % (arg.strip('"'), 'alive (dead count 0)' if g['alive'] else 'dead')
        if kind == 'hostile':
            return bool(g.get('hostile')), 'hostile' if g.get('hostile') else 'no one fights the player'
        if kind == 'health':
            return True, 'health 80 of 80'
        if kind in ('journal', 'item'):
            ident, op, num = arg.rsplit(' ', 2)
            ident = ident.strip('"')
            have = (g['journal'] if kind == 'journal' else g['items']).get(ident, 0)
            ok = {'=': have == float(num), '>=': have >= float(num), '>': have > float(num), '<': have < float(num),
                  '<=': have <= float(num), '!=': have != float(num)}[op]
            return ok, ('journal %s: stage %d' % (ident, have) if kind == 'journal' else '%s: %d carried' % (ident, have))
        raise AssertionError('no model for the condition: ' + cond)

    def handler(self, event, no, text, n):
        """EVENT while TEXT waits: its handler (the on line's macro) runs and stops the run."""
        name, words = self.handlers[event]
        self.lines.append('batch q1 event %s: handler %s' % (event, name))
        self.lines.append('batch q1.on-%s-1 accepted: 4 steps, the handler of %s for step %d/64 of q1, within 3000 s'
                          % (event, event, (self.k % 64) + 1))
        hsteps = script_lines(HANDLER)
        for i, (hno, ht) in enumerate(hsteps, 1):
            ht = ht.replace('$1', words)
            state, detail = 'completed', ''
            if ht.startswith('echo '):
                self.lines.append(ht[5:])
            elif ht == 'dbg screen':
                self.lines.append('aw-screen 1 {"r":"report","seq":8,"top":"%s"}' % event)
            elif ht.startswith('assert '):
                state, detail = 'failed', 'assert failed: map %s, screen %s' % (self.game['map'], event)
            self.lines.append('batch q1.on-%s-1 step %d/%d %s in 0.1 s: %s%s at %s:%d' % (
                event, i, len(hsteps), state, ht, ' (%s)' % detail if detail else '', HANDLER.name, hno))
        self.lines.append('batch q1.on-%s-1 done: failed (3 completed, 1 failed) in 1.3 s' % event)
        self.step_line(no, text, 'failed', 'handler %s step %d/%d failed: assert screen stopped-by-%s' % (
            name, len(hsteps), len(hsteps), words), secs=20.0)
        self.failed = (no, text)
        raise Stop()

    def answer(self, no, text):
        """A message box over the game while TEXT waits, with a handler that answers it (an on line whose macro is not
        stop_on_event): the macro played as a batch of its own, then the waiting step resumes with the lines it had
        seen before (engine/aga/src/aw_exec.c handler_start, handler_end); a handler step that does not complete fails
        the waiting step, naming it."""
        if self.game.get('screen') != 'messagebox' or 'messagebox' not in self.handlers or self.bid != 'q1':
            return    # (one handler at a time: an event while one runs is ignored, never queued)
        name, words = self.handlers['messagebox']
        if name.endswith('stop_on_event'):
            return
        hsteps = script_lines(ROOT / 'tests' / 'macros' / (name + '.awdbg'))
        self.answers += 1
        held = (self.bid, self.of, self.k, self.origin, self.prev, self.failed)
        self.lines.append('batch q1 event messagebox: handler %s.awdbg' % name)
        self.bid, self.of, self.k, self.origin = 'q1.on-messagebox-%d' % self.answers, len(hsteps), 0, name + '.awdbg'
        self.lines.append('batch %s accepted: %d steps, the handler of messagebox for step %d/64 of q1, within 3000 s'
                          % (self.bid, len(hsteps), held[2] % 64 + 1))
        try:
            self.play(blocks(hsteps)[0])
            why = None
        except Stop:   # the engine's words (aw_exec.c handler_end): the handler's step that did not complete
            why = 'handler %s.awdbg step %d/%d failed: %s' % (name, (self.k - 1) % self.of + 1, self.of, self.failed[1])
        self.lines.append('batch %s done: %s in 1.0 s' % (self.bid, 'failed' if why else 'completed'))
        self.bid, self.of, self.k, self.origin, self.prev, self.failed = held
        if why:
            self.step_line(no, text, 'failed', why, secs=1.0)
            self.failed = (no, text)
            raise Stop()
        self.lines.append('batch q1 resume step %d/64: %s (handler %s.awdbg completed in 1.0 s)' % (
            self.k % 64 + 1, text, name))

    def run_step(self, no, text, tries=None):
        self.seen[text] = n = self.seen.get(text, 0) + 1    # its occurrence, the tries of an until counted
        ch = self.change.get((text, n), {})
        if text.startswith('on '):     # read before the run (aw_script.c check_handlers): no step of its own
            w = text.split()
            self.handlers[w[1]] = (w[3], ' '.join(w[4:]))
            return
        if text.startswith('sleep '):
            self.answer(no, text)
            self.step_line(no, text, 'completed', secs=float(text.split()[1]), tries=tries)
            self.prev = []
            return
        if text.startswith(('waitfor ', 'assert ')):
            if 'event' in ch:
                self.handler(ch['event'], no, text, n)
            if text.startswith('waitfor '):
                self.answer(no, text)
            ok, seen = self.condition(text.split(' ', 1)[1], self.prev)
            if ok:
                self.step_line(no, text, 'completed', seen, secs=0.5, tries=tries)
            else:
                timeout = re.search(r' timeout ([0-9.]+)$', text)
                detail = ('not true after %s s (timeout %s s): %s' % (timeout.group(1), timeout.group(1), seen)
                          if text.startswith('waitfor') else 'assert failed: %s' % seen)
                self.step_line(no, text, 'failed', detail, secs=float(timeout.group(1)) if timeout else 0.1,
                               tries=tries)
                self.failed = (no, text)
                raise Stop()
            if text.startswith('assert '):   # a waitfor's lines came while it waited: the next step sees them too
                self.prev = []
            return
        out = self.command(text, n)        # the model goes on as the game would, whatever this run prints
        out = ch.get('out', out)
        self.events(out)
        if 'game' in ch:
            for k, v in ch['game'].items():
                if isinstance(v, dict):
                    self.game[k].update(v)
                else:
                    self.game[k] = v
        self.say(out)
        self.step_line(no, text, 'completed', secs=0.1, tries=tries)
        self.prev = list(out)

    def play(self, tree):
        for node in tree:
            if node[0] == 'step':
                self.run_step(node[1], node[2])
            elif node[0] == 'if':
                _, no, text, body, end = node
                ok, seen = self.condition(text.split(' ', 1)[1], self.prev)
                self.step_line(no, text, 'completed', '%s, %s: %s' % ('true' if ok else 'false',
                                                                       'then' if ok else 'else', seen))
                if ok:
                    self.play(body)
                else:
                    for b in body:
                        self.step_line(b[1], b[2], 'skipped')
                self.step_line(end, 'end', 'completed')
            else:
                _, no, text, body, end = node
                tries = int(re.search(r' tries (\d+)$', text).group(1))
                self.step_line(no, text, 'completed')
                for t in range(1, tries + 1):
                    ref = re.search(r' ref (\d+) ', ' '.join(b[2] for b in body if b[0] == 'step'))
                    if ref:   # a loop of uses or walks of a reference: someone fights the player on its first try
                        self.game['hostile'] = bool(t == 1 and int(ref.group(1)) in self.hostile)
                    first = len(self.lines)
                    for b in body:
                        if b[0] == 'step':
                            self.run_step(b[1], b[2], (t, tries))
                        else:
                            self.play([b])
                    said = [x for x in self.lines[first:] if not x.startswith('batch ')]
                    ok, seen = self.condition(text.split(' ', 1)[1], said)
                    if ok:
                        self.step_line(end, 'end', 'completed', 'true after %d of %d tries: %s' % (t, tries, seen))
                        break
                    if t == tries:
                        self.step_line(end, 'end', 'failed', '%s: not true after %d tries: %s' % (text, tries, seen))
                        self.failed = (end, text)
                        raise Stop()
                    self.step_line(end, 'end', 'completed', 'false after try %d of %d, again: %s' % (t, tries, seen))
                self.prev = []

    def log(self):
        tree, _ = blocks(self.steps)
        try:
            self.play(tree)
            self.lines.append('dbgscript %s done: completed (%d of %d steps ended, 0 not completed) in 2104.6 s'
                              % (self.origin, self.total, self.total))
        except Stop:
            if self.failed:
                self.lines.append('batch q1 step %d/64 not-run: dbg events off' % 64)
                self.lines.append('dbgscript %s done: failed (%d of %d steps ended, 1 not completed); step %d: %s '
                                  'in 812.4 s' % (self.origin, self.k, self.total, self.k, self.failed[1]))
        return self.lines


def judge(lines):
    v = ql.verdict(lines)
    return v, v.result_line() if v else None


def goto(ref, outcome, how='waypoint-assisted'):
    """A goto run's lines that end with OUTCOME (a reason after failed:)."""
    kind, oid, mp, cell, region, local, glob = PLACES[ref]
    return ['goto: start: %s %s, reference %d, base, Exterior cell %s at global %s; by auto, over the path grid'
            % (kind, oid, ref, cell, glob),
            'goto: done: %s: %s after 31 s; at map seyda, Exterior, cell 0,-9 (Ascadian Isles Region), local 3200 '
            '1000 180, global 1500 -67600 720, facing W; %s; route grid, 3 of 14 points walked, 0 seams, 2 side '
            'steps, 1 time round' % (outcome, oid, how)]


class LadderTests(unittest.TestCase):
    def assertFails(self, lines, rung, stage, *words):
        v, line = judge(lines)
        self.assertIsNotNone(v, 'no run read')
        prefix = 'QUEST RESULT FAIL rung %d %s (stage %s): ' % (rung, ql.RUNGS[rung], stage)
        self.assertTrue(line.startswith(prefix), '%s\nexpected: %s' % ('\n'.join(v.lines()), prefix))
        for w in words:
            self.assertIn(w, line)
        return v

    def test_the_macros_stages_are_the_verdicts(self):
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in script_lines(MACRO)
                 if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[QUEST]['stages']])
        legs = [t for _, t in script_lines(MACRO) if t.startswith('echo ladder road: leg ')]
        self.assertEqual(len(legs), ql.QUESTS[QUEST]['stages'][1]['legs'])

    def test_a_good_run_passes(self):
        lines = MadeRun().log()
        v, line = judge(lines)
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 9 legs, 5 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([lg['outcome'] for lg in v.legs], ['reached'] * 8 + ['door used'])
        self.assertEqual([lg['kind'] for lg in v.legs].count('teleport-assisted'), 4)
        self.assertEqual(len(v.infos), 6)
        self.assertIn('topic:report to caius cosades: topic "Report to Caius Cosades", INFO entry 4101',
                      v.infos[0]['picked'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('start', 0), ('road', 2), ('report', 1), ('report', 8), ('orders', 6), ('hasphat', 7),
                            ('kept', 9)):
            self.assertIn((stage, rung), rungs)
        self.assertEqual(v.as_json()['result'], 'PASS')

    def test_the_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            good, bad, none = Path(d) / 'good.log', Path(d) / 'bad.log', Path(d) / 'none.log'
            good.write_text('\n'.join(MadeRun().log()) + '\n', encoding='utf-8')
            bad.write_text('\n'.join(MadeRun(change={('aw_quickload', 1): {
                'game': {'journal': {'A1_2_AntabolisInformant': 0}}}}).log()) + '\n', encoding='utf-8')
            none.write_text('Created Hors: Nord, Barbarian, The Steed; walked out of the census office.\n',
                            encoding='utf-8')
            for path, code, word in ((good, 0, 'QUEST RESULT PASS'), (bad, 1, 'QUEST RESULT FAIL rung 9'),
                                     (none, 2, 'QUEST RESULT NONE')):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(ql.main([str(path)]), code)
                self.assertIn(word, out.getvalue())
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(ql.main([str(bad), '--json']), 1)
            self.assertIn('"rung": 9', out.getvalue())

    def test_a_retried_leg_and_a_fight_still_pass(self):
        lines = MadeRun(hostile=[363600], change={
            ('dbg goto ref 341492 auto path', 1): {'out': goto(341492, 'failed: blocked')}}).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        self.assertEqual([(lg['fights'], lg['tries']) for lg in v.legs[:4]], [(0, 1), (1, 1), (0, 2), (0, 1)])
        self.assertIn('leg 3: reached, waypoint-assisted', '\n'.join(v.lines()))

    def test_rung_0_the_start_state(self):
        self.assertFails(MadeRun(change={('dbg aw hors', 1): {'game': {'journal': {'A1_1_FindSpymaster': 0}}}}).log(),
                         0, 'start', 'assert journal A1_1_FindSpymaster = 1', 'stage 0')
        self.assertFails(MadeRun(change={('dbg aw hors', 1): {'out': ['dbg aw hors: not in a game']}}).log(),
                         0, 'start', 'waitfor line "Created Hors"')
        # the line alone is not the start state: a log that ends after it, before the state checks after the load,
        # fails rung 0 naming what was not checked (DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74)
        self.assertFails(MadeRun(cut=4).log(), 0, 'start', 'no completed check after the load of the journal '
                         'A1_1_FindSpymaster at 1, the package bk_a1_1_caiuspackage carried')
        self.assertFails(MadeRun(cut=8).log(), 0, 'start', 'no completed check after the load of the package '
                         'bk_a1_1_caiuspackage carried')
        self.assertTrue(any(t.startswith('Created Hors: ') for t in MadeRun(cut=4).log()))   # the line was there

    def test_rung_1_the_npc_present_in_its_cell(self):
        self.assertFails(MadeRun(change={('dbg interact ref 32637 auto path', 1): {'game': {'alive': False}}}).log(),
                         1, 'report', 'waitfor alive "caius cosades"', 'dead')
        self.assertFails(MadeRun(change={('dbg interact ref 67647 auto path', 1): {'out': [
            'interact: done: failed: missing reference: caius cosades is not alive in its scene now (dead, disabled or '
            'not placed); at map bmcaius, Interior, cell "Balmora, Caius Cosades\' House", local 40 -57 64, facing E; '
            'full gameplay; route none']}}).log(), 1, 'report', 'failed: missing reference')

    def test_rung_2_the_approach(self):
        v = self.assertFails(MadeRun(change={('dbg goto ref 6130 auto path', i): {'out': goto(6130, 'failed: no route')}
                                             for i in range(1, 5)}).log(),
                             2, 'road', 'leg 4 of 9', 'not true after 4 tries', 'goto: done: failed: no route')
        self.assertEqual(v.legs[3]['tries'], 4)
        self.assertFails(MadeRun(change={('waitfor line "goto: done" timeout 600', 6): {'event': 'death'}}).log(),
                         2, 'road', 'leg 6 of 9', 'interrupted by death')
        self.assertFails(MadeRun(change={('dbg interact ref 67647 auto path', 1): {'out': [
            'interact: done: failed: not reached: caius cosades 120 units away after 30 s; at map bmcaius, Interior, '
            'cell "Balmora, Caius Cosades\' House", local 40 -57 64, facing E; waypoint-assisted; route grid, 2 of 5 '
            'points walked, 0 seams, 0 side steps, 2 times round']}}).log(), 2, 'report', 'failed: not reached')
        self.assertFails(MadeRun(cut=60).log(), 2, 'road', 'of 9 legs')

    def test_rung_3_the_dialogue_window(self):
        self.assertFails(MadeRun(change={('dbg interact ref 67647 auto path', 1): {'out': [
            'interact: done: nothing happened: caius cosades (reference 67647); at map bmcaius, Interior, cell '
            '"Balmora, Caius Cosades\' House", local 40 -57 64, facing E; full gameplay; route straight']}}).log(),
            3, 'report', 'interact: done: nothing happened')
        # the form the engine prints (aw_interact.c fail()): the use reached the speaker and opened no window, so
        # the approach held and the window is the rung that failed
        self.assertFails(MadeRun(change={('dbg interact ref 67647 auto path', 1): {'out': [
            'interact: done: failed: nothing happened: caius cosades no window, other scene, item, mover or door '
            'changed in 4 s after the use; at map bmcaius, Interior, cell "Balmora, Caius Cosades\' House", local '
            '40 -57 64, facing E; full gameplay; route straight']}}).log(),
            3, 'report', 'interact: done: failed: nothing happened')
        # a use that never got there is still the approach
        self.assertFails(MadeRun(change={('dbg interact ref 67647 auto path', 1): {'out': [
            'interact: done: failed: not reached: caius cosades (reference 67647); at map bmcaius, Interior, cell '
            '"Balmora, Caius Cosades\' House", local 40 -57 64, facing E; full gameplay; route straight']}}).log(),
            2, 'report', 'interact: done: failed: not reached')
        self.assertFails(MadeRun(change={('dbg autodialogue guided topic:orders', 1): {'out': [
            'Autodialogue: REFUSED: no conversation open (talk to someone first, or give id and the speaker)']}}).log(),
            3, 'orders', 'no conversation open')

    def test_rung_4_the_topic_offered(self):
        self.assertFails(MadeRun(change={('dbg autodialogue guided topic:report_to_caius_cosades', 1): {'out': [
            'Autodialogue: guided, 1 step: topic:report to caius cosades',
            'Autodialogue: conversation open (Caius Cosades), generation 1',
            'Autodialogue: done: FAILED step 1/1 topic:report to caius cosades: TARGET NOT FOUND: expected topic:report '
            'to caius cosades, not in the conversation\'s targets (lit: nothing) (generation 1, pointer 160 100)']}}
        ).log(), 4, 'report', 'TARGET NOT FOUND')

    def test_rung_5_the_info_picked(self):
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 1): {'out': [
            'Autodialogue: guided, 1 step: choice:1',
            'Autodialogue: conversation open (Caius Cosades), generation 2',
            'Autodialogue: done: FAILED step 1/1 choice:1: HOVER FAILED: choice:1 not lit under the pointer at 210 '
            '120 (generation 2, pointer 210 120)']}}).log(), 5, 'report', 'HOVER FAILED')
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 3): {'out': [
            'Autodialogue: guided, 1 step: choice:1',
            'Autodialogue: conversation open (Caius Cosades), generation 1',
            'Autodialogue: done: FAILED step 1/1 choice:1: TARGET NOT FOUND: expected choice:1, not in the '
            'conversation\'s targets (lit: nothing) (generation 1, pointer 160 100)']}}).log(), 5, 'hasphat',
            'TARGET NOT FOUND')

    def test_rung_6_its_script_run(self):
        talk = ['Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Caius Cosades), generation 2',
                'Autodialogue step 1/1 choice:1: OK: topic "Report to Caius Cosades", INFO entry 4102, generation 3',
                'Autodialogue: done: OK (1 step, Caius Cosades)']
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 1): {'out': talk}}).log(),
                         6, 'report', 'waitfor item bk_a1_1_caiuspackage = 0')
        # the answer that sets the journal also joins the Blades: neither happened, so its script did not run
        talk2 = ['Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Caius Cosades), generation 3',
                 'Autodialogue step 1/1 choice:1: OK: topic "Report to Caius Cosades", INFO entry 4104, generation 4',
                 'Autodialogue: done: OK (1 step, Caius Cosades)']
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 2): {'out': talk2}}).log(),
                         6, 'report', 'the Blades joined')

    def test_rung_7_the_journal_index(self):
        talk = [
            'Autodialogue: guided, 1 step: topic:orders', 'Autodialogue: conversation open (Caius Cosades), generation 1',
            'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
            'Autodialogue: done: OK (1 step, Caius Cosades)',
            'Event: Item added (id: gold_001, count 200, now 287)']
        self.assertFails(MadeRun(change={('dbg autodialogue guided topic:orders', 1): {'out': talk}}).log(),
                         7, 'orders', 'waitfor journal A1_1_FindSpymaster = 18', 'stage 14')

    def test_rung_8_the_notice(self):
        talk = [x for x in ['Autodialogue: guided, 1 step: topic:orders',
                            'Autodialogue: conversation open (Caius Cosades), generation 1',
                            'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
                            'Autodialogue: done: OK (1 step, Caius Cosades)'] + TALKS[3][2]
                if not x.startswith('Event: Journal notice')]
        lines = MadeRun(change={('dbg autodialogue guided topic:orders', 1): {
            'out': talk, 'game': {'journal': {'A1_1_FindSpymaster': 18}, 'items': {'gold_001': 287}}}}).log()
        self.assertIn('dbgscript %s done: completed' % ORIGIN, lines[-1])
        self.assertFails(lines, 8, 'orders', 'no Journal notice line with')

    def test_rung_8_the_notice_before_its_journal_line(self):
        """The engine's own order (aw_events.c): the notice, then the journal line and its entry; seen on the first run
        of the chain on the v0.0.74-dev4 image, where the notice before the journal line was judged missing."""
        events = [x for x in TALKS[3][2] if not x.startswith('Event: Journal notice')]
        events.insert(0, 'Event: Journal notice (text: Your journal has been updated., shown)')
        talk = ['Autodialogue: guided, 1 step: topic:orders',
                'Autodialogue: conversation open (Caius Cosades), generation 1',
                'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
                'Autodialogue: done: OK (1 step, Caius Cosades)'] + events
        lines = MadeRun(change={('dbg autodialogue guided topic:orders', 1): {
            'out': talk, 'game': {'journal': {'A1_1_FindSpymaster': 18}, 'items': {'gold_001': 287}}}}).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        rung8 = [why for s, r, ok, why in v.report if s == 'orders' and r == 8 and ok]
        self.assertEqual(rung8, ['Event: Journal notice (text: Your journal has been updated., shown)'])

    def test_rung_8_a_notice_of_an_earlier_update_does_not_count(self):
        """A notice before an EARLIER journal line belongs to that line, not to this one."""
        events = [x for x in TALKS[3][2] if not x.startswith('Event: Journal notice')]
        events = ['Event: Journal notice (text: Your journal has been updated., shown)',
                  'Event: Journal updated (id: A1_1_FindSpymaster, index 15)'] + events
        talk = ['Autodialogue: guided, 1 step: topic:orders',
                'Autodialogue: conversation open (Caius Cosades), generation 1',
                'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
                'Autodialogue: done: OK (1 step, Caius Cosades)'] + events
        lines = MadeRun(change={('dbg autodialogue guided topic:orders', 1): {
            'out': talk, 'game': {'journal': {'A1_1_FindSpymaster': 18}, 'items': {'gold_001': 287}}}}).log()
        self.assertFails(lines, 8, 'orders', 'no Journal notice line with')

    def test_rung_9_kept_over_a_save(self):
        self.assertFails(MadeRun(change={('aw_quickload', 1): {
            'game': {'journal': {'A1_2_AntabolisInformant': 0}}}}).log(),
            9, 'kept', 'assert journal A1_2_AntabolisInformant = 1')
        self.assertFails(MadeRun(change={('aw_quickload', 1): {'out': ['Load refused: no quicksave']}}).log(),
                         9, 'kept', 'Game restored')

    def test_no_run_and_another_run_after_it(self):
        self.assertIsNone(ql.verdict(['batch x step 1/1 completed in 0.1 s: echo ladder start: x']))
        lines = MadeRun(change={('dbg aw hors', 1): {'game': {'journal': {'A1_1_FindSpymaster': 0}}}}).log()
        v, line = judge(lines + MadeRun().log())
        self.assertTrue(line.startswith('QUEST RESULT PASS'), line)   # the last run in the log is judged

    def test_the_chain_is_the_opening_cut_at_its_rungs(self):
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CHAIN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CHAIN]['stages']])
        # the segments hold the opening's own lines in its order; the next rung goes in before the end
        texts, opening = [t for _, t in steps], [t for _, t in script_lines(MACRO)]
        a = next(i for i, t in enumerate(texts) if t.startswith('echo ladder guild:'))
        b = next(i for i, t in enumerate(texts) if t.startswith('echo ladder end:'))
        self.assertEqual(texts[:a], opening[:a])
        self.assertTrue(opening[a].startswith('echo ladder end:'))
        self.assertEqual(texts[b + 1:], opening[a + 1:])

    def test_the_chain_and_its_next_rung(self):
        v, line = judge(MadeRun(quest=CHAIN, total=CHAIN_STEPS).log())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 10 legs, 5 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual(v.run['name'], CHAIN)
        self.assertEqual(len(v.infos), 7)
        self.assertIn('topic:favor: topic "Favor", INFO entry 4301', v.infos[-1]['picked'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('kept', 9), ('guild', 2), ('favor', 1), ('favor', 3), ('favor', 7), ('favor', 8)):
            self.assertIn((stage, rung), rungs)
        talk = ['Autodialogue: guided, 1 step: topic:favor',
                'Autodialogue: conversation open (Hasphat Antabolis), generation 1',
                'Autodialogue step 1/1 topic:favor: OK: topic "Favor", INFO entry 4301, generation 2',
                'Autodialogue: done: OK (1 step, Hasphat Antabolis)']
        self.assertFails(MadeRun(quest=CHAIN, total=CHAIN_STEPS, change={
            ('dbg autodialogue guided topic:favor', 1): {'out': talk}}).log(),
            7, 'favor', 'waitfor journal A1_2_AntabolisInformant = 5', 'stage 1')
        self.assertFails(MadeRun(quest=CHAIN, total=CHAIN_STEPS, change={
            ('dbg goto ref 67614 auto path', i): {'out': goto(67614, 'failed: no route')} for i in range(1, 5)}).log(),
            2, 'guild', 'leg 1 of 1', 'goto: done: failed: no route')
        self.assertFails(MadeRun(quest=CHAIN, total=CHAIN_STEPS, change={
            ('dbg goto ref 67614 auto path', 1): {'game': {'alive': False}}}).log(),
            1, 'favor', 'waitfor alive "hasphat antabolis"', 'dead')


class PuzzleBoxTests(unittest.TestCase):
    """The chain one rung further (quests/main/chain_to_puzzle_box): the road into Arkngthand, Cells of Hollow Hand, the
    puzzle box taken there (a take stage) and the journal kept over a quicksave, the waypoint save puzzle_box."""

    def run_box(self, **kw):
        return MadeRun(quest=BOX, total=BOX_STEPS, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_chain_is_the_hasphat_chain_and_the_box(self):
        steps = chain_lines(ROOT / 'tests' / 'macros' / (BOX + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[BOX]['stages']])
        texts = [t for _, t in steps]
        before = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (CHAIN + '.awdbg'))]
        a = next(i for i, t in enumerate(texts) if t.startswith('echo ladder arm:'))
        self.assertEqual(texts[:a], before[:a])          # the Hasphat chain's own lines, up to its end
        self.assertTrue(before[a].startswith('echo ladder end:'))
        self.assertEqual(texts[-3:], before[-3:])         # its end
        self.assertIn('aw_quicksave', texts[a:])          # the waypoint save, after the box
        # the debug intervention before the box: declared in the chain's shortcuts row, named by the verdict
        arm = texts[a:next(i for i, t in enumerate(texts) if t.startswith('echo ladder ark:'))]
        self.assertIn('player->equip "iron battle axe"', arm)
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        self.assertTrue({'give-items', 'console-equip'} <= set(ml.Library(ROOT).get(BOX)['header']['shortcuts']))

    def test_the_box_rung_passes(self):
        v, line = judge(self.run_box(hostile=[369136]))
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 11 legs, 5 without a teleport; debug '
                               'interventions: arm', '\n'.join(v.lines()))
        self.assertIn(('arm', None, True), [(s, r, ok) for s, r, ok, _ in v.report])
        self.assertEqual(v.legs[-1]['fights'], 1)
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('favor', 8), ('ark', 2), ('box', 1), ('box', 2), ('box', 6), ('box', 7), ('box', 8),
                            ('boxkept', 9)):
            self.assertIn((stage, rung), rungs)
        self.assertNotIn(('box', 3), rungs)               # no conversation in a take stage
        kept = [why for s, r, ok, why in v.report if s == 'boxkept' and ok][0]
        self.assertIn('assert journal A1_2_AntabolisInformant = 7', kept)

    def test_the_intervention_failing_fails_the_run_outside_the_ladder(self):
        v, line = judge(self.run_box(change={('dbg ready weapon', 1): {'out': [
            'dbg ready: weapon: FAILED: the game never had the keys (the console or a window stayed open)']}}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage arm, outside the ladder): step failed: waitfor line '
                                        '"weapon: OK"'), '\n'.join(v.lines()))

    def test_box_rung_1_the_item_in_its_room(self):
        self.assertFails(self.run_box(change={('dbg goto ref 369136 auto path', 1): {'game': {'map': 'bmfighters'}}}),
                         1, 'box', 'assert map ri273ed45816')
        self.assertFails(self.run_box(change={('dbg interact ref 369136 auto path', 1): {'out': [
            'interact: done: failed: missing reference: misc_dwrv_ark_cube00 is not in its scene now (taken, disabled '
            'or not placed); at map ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, '
            'facing E; full gameplay; route none']}}), 1, 'box', 'failed: missing reference')

    def test_box_rung_2_the_approach_and_its_fight(self):
        self.assertFails(self.run_box(change={('dbg interact ref 369136 auto path', 1): {'out': [
            'interact: done: failed: not reached: misc_dwrv_ark_cube00 90 units away after 30 s; at map ri273ed45816, '
            'Interior, cell "Arkngthand, Cells of Hollow Hand", local 40 -64 30, facing E; waypoint-assisted; route '
            'grid, 2 of 5 points walked, 0 seams, 0 side steps, 2 times round']}}), 2, 'box', 'failed: not reached')
        # a death on the way in (the tenth goto wait: eight road legs, the guild, then this one) and at the box, while
        # the use waits (the bandits beside it), before any done line
        self.assertFails(self.run_box(change={('waitfor line "goto: done" timeout 600', 10): {'event': 'death'}}),
                         2, 'ark', 'leg 1 of 1', 'interrupted by death')
        self.assertFails(self.run_box(change={
            ('dbg interact ref 369136 auto path', 1): {'out': [
                'interact: start: item misc_dwrv_ark_cube00, reference 369136, base, map ri273ed45816 (Interior) at '
                '120 -64 30; by auto, over the path grid']},
            ('waitfor line "interact: done" timeout 300', INTERACT_WAITS): {'event': 'death'}}),
            2, 'box', 'no interact done line', 'interrupted by death')

    def test_box_rung_6_the_box_not_taken(self):
        self.assertFails(self.run_box(change={('dbg interact ref 369136 auto path', 1): {'out': [
            'interact: done: failed: nothing happened: misc_dwrv_ark_cube00 no window, other scene, item, mover or door '
            'changed in 10 s after the use; at map ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", '
            'local 120 -64 30, facing E; full gameplay; route straight']}}), 6, 'box', 'failed: nothing happened')
        # taken, but the Event line of the item never came
        out = [x for x in USES[369136] if not x.startswith('Event: Item added')] + [
            'interact: done: item taken: misc_dwrv_ark_cube00 (misc_dwrv_ark_cube00 carried 1, was 0); at map '
            'ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, facing E; full '
            'gameplay; route straight']
        self.assertFails(self.run_box(change={('dbg interact ref 369136 auto path', 1): {
            'out': out, 'game': {'items': {'misc_dwrv_ark_cube00': 1}}}}), 6, 'box', 'no Event line for the box carried')

    def test_box_rung_7_and_8_the_journal_and_its_notice(self):
        taken = ('interact: done: item taken: misc_dwrv_ark_cube00 (misc_dwrv_ark_cube00 carried 1, was 0); at map '
                 'ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, facing E; full '
                 'gameplay; route straight')
        self.assertFails(self.run_box(change={('dbg interact ref 369136 auto path', 1): {'out': [
            'Event: Item added (id: misc_dwrv_ark_cube00, count 1, now 1)', taken]}}),
            7, 'box', 'waitfor journal A1_2_AntabolisInformant = 7', 'stage 5')
        quiet = [x for x in USES[369136] if not x.startswith('Event: Journal notice')] + [taken]
        self.assertFails(self.run_box(change={('dbg interact ref 369136 auto path', 1): {'out': quiet}}),
                         8, 'box', 'no Journal notice line with')

    BLOCKED = ['interact: start: item misc_dwrv_ark_cube00, reference 369136, base, map ri273ed45816 (Interior) at '
               '120 -64 30; by auto, over the path grid',
               'interact: done: failed: blocked: misc_dwrv_ark_cube00 the line from the eye meets the map (a wall, a '
               'floor or a fixed shape) 11 short of it; the focus is nothing; 5 aim points over its box tried; at map '
               'ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 850 682 3688, facing NE 067 '
               'P:36; teleport-assisted; route teleport fallback (the target is in map ri273ed45816)']

    def test_the_box_blocked_is_intervened_never_passed(self):
        """ARK-PUZZLE-BOX-NO-FOCUS-74: the use ends "failed: blocked", so seg_ark_box's declared fallback uses the box
        by a console activate; its script still runs (journal 7, the box carried), but rungs 2 and 6 of the box are
        INTERVENED and the run is INTERVENED, never PASS (exit 3)."""
        lines = self.run_box(change={('dbg interact ref 369136 auto path', 1): {'out': self.BLOCKED}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT INTERVENED (not a played pass): stage box rungs 2 and 6 by '
                                        'force-target (ARK-PUZZLE-BOX-NO-FOCUS-74) held only by a declared '
                                        'intervention; the other rungs 0 to 9 held; the road 11 legs'),
                        '\n'.join(v.lines()))
        self.assertTrue(line.endswith('debug interventions: arm'), line)
        self.assertIsNone(v.fail)
        rows = {(s, r): ok for s, r, ok, _ in v.report}
        self.assertIsNone(rows[('box', 2)])
        self.assertIsNone(rows[('box', 6)])
        for rung in (1, 7, 8):
            self.assertIs(rows[('box', rung)], True)
        self.assertIs(rows[('boxkept', 9)], True)
        why = [d for s, r, ok, d in v.report if (s, r) == ('box', 6)][0]
        self.assertIn('activate: used; its script\'s OnActivate takes it (reference 369136)', why)
        self.assertIn('INTERVENTION force-target (ARK-PUZZLE-BOX-NO-FOCUS-74)', why)
        self.assertIn('box rung 2 approach possible: INTERVENED: interact: done: failed: blocked', '\n'.join(v.lines()))
        js = v.as_json()
        self.assertEqual(js['result'], 'INTERVENED')
        self.assertEqual([(i['stage'], i['rung']) for i in js['interventions']], [('box', 2), ('box', 6)])
        self.assertIn({'stage': 'box', 'rung': 2, 'ok': False, 'state': 'intervened'},
                      [{k: x[k] for k in ('stage', 'rung', 'ok', 'state')} for x in js['ladder']])
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / 'console.log'
            log.write_text('\n'.join(lines) + '\n', encoding='utf-8')
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(ql.main([str(log)]), 3)
            self.assertIn('QUEST RESULT INTERVENED', out.getvalue())

    def test_the_fallback_only_after_blocked(self):
        """Any other end of the use has no fallback: the console activate is skipped and the run fails at the rung."""
        lines = self.run_box(change={('dbg interact ref 369136 auto path', 1): {'out': [
            'interact: done: failed: out of reach: misc_dwrv_ark_cube00 is 70 from the eye, the use reach 48; the focus '
            'is nothing; at map ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, '
            'facing E; full gameplay; route straight']}})
        v = self.assertFails(lines, 2, 'box', 'failed: out of reach')
        self.assertFalse(v.intervened)
        used = [x for x in lines if ': misc_dwrv_ark_cube00->activate at %s.awdbg:' % BOX in x]
        self.assertEqual(len(used), 1, used)
        self.assertIn(' skipped in ', used[0])

    def test_the_fallback_still_judges_the_script(self):
        """The intervention stands in for the reach and the use, never for the script: an activate whose script does
        not run (the box taken by its default use, no journal line) fails rung 7; one that finds no box, rung 6."""
        blocked = {('dbg interact ref 369136 auto path', 1): {'out': self.BLOCKED}}
        v = self.assertFails(self.run_box(change={**blocked, ('misc_dwrv_ark_cube00->activate', 1): {'out': [
            'Event: Item added (id: misc_dwrv_ark_cube00, count 1, now 1)']}}),
            7, 'box', 'waitfor journal A1_2_AntabolisInformant = 7', 'stage 5')
        self.assertIn(('box', 2, None), [(s, r, ok) for s, r, ok, _ in v.report])
        self.assertFails(self.run_box(change={**blocked, ('misc_dwrv_ark_cube00->activate', 1): {'out': [
            'activate: no such reference here.']}}), 6, 'box', 'no Event line for the box carried')

    def test_box_rung_9_kept_over_the_waypoint_save(self):
        self.assertFails(self.run_box(change={('aw_quickload', 2): {
            'game': {'journal': {'A1_2_AntabolisInformant': 5}}}}),
            9, 'boxkept', 'assert journal A1_2_AntabolisInformant = 7')
        self.assertFails(self.run_box(change={('dbg quest A1_1_FindSpymaster', 1): {'out': [
            'Report to Caius Cosades (A1_1_FindSpymaster): stage 18 now, active; 6 stages']}}),
            9, 'boxkept', 'waitfor line "stage 18 now, finished"')
        self.assertFails(self.run_box(change={('aw_quickload', 2): {'game': {'items': {'misc_dwrv_ark_cube00': 0}}}}),
                         9, 'boxkept', 'assert item misc_dwrv_ark_cube00 = 1')


class WaypointTests(unittest.TestCase):
    """The next rung as a waypoint entry (quests/main/from_puzzle_box_to_hasphat_notes): it starts from the save
    puzzle_box that the box chain leaves (loaded before the script runs), gives the box to Hasphat Antabolis, takes his
    notes on the Sixth House and keeps the journal over the next waypoint save, hasphat_notes."""

    def run_notes(self, **kw):
        return MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=NOTES_TALKS, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_box_chain_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e, box = lib.get(NOTES), lib.get(BOX)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'puzzle_box', 'from': BOX})
        self.assertEqual(box['header']['saves'], ['puzzle_box'])
        self.assertEqual(e['header']['saves'], ['hasphat_notes'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (NOTES + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[NOTES]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), NOTES_STEPS)
        # the state the waypoint's start checks is the state the box chain's kept rung checks after its load
        box_kept = {t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (BOX + '.awdbg'))[-30:]
                    if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_puzzle_box.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(set(start) <= box_kept, set(start) - box_kept)

    def test_the_waypoint_rung_passes(self):
        v, line = judge(self.run_notes())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 1 legs, 0 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual(v.run['name'], NOTES)
        self.assertEqual([i['picked'] for i in v.infos],
                         ['topic:favor: topic "Favor", INFO entry 4302',
                          'topic:sixth house: topic "Sixth House", INFO entry 4310'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('start', 0), ('back', 2), ('boxgiven', 1), ('boxgiven', 3), ('boxgiven', 6),
                            ('boxgiven', 7), ('boxgiven', 8), ('notes', 4), ('notes', 6), ('notes', 7), ('notes', 8),
                            ('noteskept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rung_0_a_save_that_does_not_hold_the_box(self):
        saved = dict(PUZZLE_BOX, items={'misc_dwrv_ark_cube00': 0})
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=saved, talks=NOTES_TALKS).log()
        self.assertFails(lines, 0, 'start', 'assert item misc_dwrv_ark_cube00 = 1')
        saved = dict(PUZZLE_BOX, map='bmfighters')
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=saved, talks=NOTES_TALKS).log()
        self.assertFails(lines, 0, 'start', 'assert map ri273ed45816')

    def test_rungs_of_the_box_given(self):
        self.assertFails(self.run_notes(change={('dbg goto ref 67614 auto path', i): {
            'out': goto(67614, 'failed: no route')} for i in range(1, 5)}), 2, 'back', 'leg 1 of 1')
        self.assertFails(self.run_notes(change={('dbg goto ref 67614 auto path', 1): {'game': {'alive': False}}}),
                         1, 'boxgiven', 'waitfor alive "hasphat antabolis"')
        # the favor answer without the box (the entry before it): its script never ran, no RemoveItem, no index 10
        talks = (('Favor', 4303, []),) + NOTES_TALKS[1:]
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=talks).log()
        self.assertFails(lines, 6, 'boxgiven', 'no Event line for the box taken')
        # the box taken, the index not set
        talks = (('Favor', 4302, NOTES_TALKS[0][2][3:]),) + NOTES_TALKS[1:]
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=talks).log()
        self.assertFails(lines, 7, 'boxgiven', 'waitfor journal A1_2_AntabolisInformant = 10', 'stage 7')
        # the index set, the box kept (its RemoveItem line missing, the box still carried)
        talks = (('Favor', 4302, NOTES_TALKS[0][2][:3]),) + NOTES_TALKS[1:]
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=talks).log()
        self.assertFails(lines, 6, 'boxgiven', 'waitfor item misc_dwrv_ark_cube00 = 0', '1 carried')

    def test_rungs_of_the_notes(self):
        miss = ['Autodialogue: guided, 1 step: topic:sixth house',
                'Autodialogue: conversation open (Hasphat Antabolis), generation 1',
                'Autodialogue: done: FAILED step 1/1 topic:sixth house: TARGET NOT FOUND: no row "sixth house" in the '
                'topic list']
        self.assertFails(self.run_notes(change={('dbg autodialogue guided topic:sixth_house', 1): {'out': miss}}),
                         4, 'notes', 'TARGET NOT FOUND')
        talks = NOTES_TALKS[:1] + (('Sixth House', 4310, [x for x in NOTES_TALKS[1][2]
                                                          if not x.startswith('Event: Journal notice')]),) + NOTES_TALKS[2:]
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=talks).log()
        self.assertFails(lines, 8, 'notes', 'no Journal notice line with')

    def test_rung_9_the_notes_kept_over_the_waypoint_save(self):
        self.assertFails(self.run_notes(change={('aw_quickload', 1): {
            'game': {'items': {'bk_a1_2_antabolistocosades': 0}}}}),
            9, 'noteskept', 'assert item bk_a1_2_antabolistocosades = 1')
        self.assertFails(self.run_notes(change={('dbg quest A1_2_AntabolisInformant', 1): {'out': [
            'Antabolis Informant (A1_2_AntabolisInformant): stage 15 now, finished; 6 stages']}}),
            9, 'noteskept', 'waitfor line "stage 15 now, active"')


class SharnOrdersTests(unittest.TestCase):
    """The rung after the notes as a waypoint entry (quests/main/from_hasphat_notes_to_sharn_orders): from the save
    hasphat_notes, the notes given to Caius Cosades under orders, his orders to see Sharn gra-Muzgob, and the journal
    kept over the next waypoint save, sharn_orders."""

    def run_sharn(self, talks=SHARN_TALKS, saved=HASPHAT_NOTES, **kw):
        return MadeRun(quest=SHARN, total=SHARN_STEPS, saved=saved, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_notes_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(SHARN)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'hasphat_notes', 'from': NOTES})
        self.assertEqual(lib.get(NOTES)['header']['saves'], ['hasphat_notes'])
        self.assertEqual(e['header']['saves'], ['sharn_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SHARN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SHARN]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SHARN_STEPS)
        notes_kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_notes.awdbg')
                      if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_hasphat_notes.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= notes_kept, set(start) - notes_kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_sharn())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 1 legs, 0 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([i['picked'] for i in v.infos],
                         ['topic:orders: topic "orders", INFO entry 4216',
                          'topic:orders: topic "orders", INFO entry 4214'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('start', 0), ('caius', 2), ('notesgiven', 1), ('notesgiven', 6), ('notesgiven', 7),
                            ('sharn', 5), ('sharn', 7), ('sharn', 8), ('sharnkept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rung_0_and_the_notes_given(self):
        self.assertFails(self.run_sharn(saved=dict(HASPHAT_NOTES, items={'bk_a1_2_antabolistocosades': 0})),
                         0, 'start', 'assert item bk_a1_2_antabolistocosades = 1')
        # the answer for notes not carried (no RemoveItem, no index 20)
        self.assertFails(self.run_sharn(talks=(('orders', 4217, []),) + SHARN_TALKS[1:]),
                         6, 'notesgiven', 'no Event line for the notes taken')

    def test_rungs_of_the_orders_and_the_kept_save(self):
        talks = SHARN_TALKS[:1] + (('orders', 4215, []),) + SHARN_TALKS[2:]
        self.assertFails(self.run_sharn(talks=talks), 7, 'sharn', 'waitfor journal A1_4_MuzgobInformant = 1')
        self.assertFails(self.run_sharn(change={('aw_quickload', 1): {
            'game': {'journal': {'A1_4_MuzgobInformant': 0}}}}),
            9, 'sharnkept', 'assert journal A1_4_MuzgobInformant = 1')
        self.assertFails(self.run_sharn(change={('dbg quest A1_2_AntabolisInformant', 1): {'out': [
            'Antabolis Informant (A1_2_AntabolisInformant): stage 20 now, active; 6 stages']}}),
            9, 'sharnkept', 'waitfor line "stage 20 now, finished"')


class SharnErrandTests(unittest.TestCase):
    """The rung after Caius's orders as a waypoint entry (quests/main/from_sharn_orders_to_sharn_errand): from the save
    sharn_orders, Sharn gra-Muzgob's errand and her directions to Andrano Ancestral Tomb with Fireblade, and the journal
    kept over the next waypoint save, sharn_errand."""

    def run_errand(self, talks=ERRAND_TALKS, saved=SHARN_ORDERS, **kw):
        return MadeRun(quest=ERRAND, total=ERRAND_STEPS, saved=saved, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_orders_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(ERRAND)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sharn_orders', 'from': SHARN})
        self.assertEqual(lib.get(SHARN)['header']['saves'], ['sharn_orders'])
        self.assertEqual(e['header']['saves'], ['sharn_errand'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ERRAND + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ERRAND]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ERRAND_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sharn.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sharn_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_errand())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 1 legs, 0 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([i['picked'] for i in v.infos],
                         ['topic:errand: topic "Errand", INFO entry 4401',
                          'topic:andrano ancestral tomb: topic "Andrano Ancestral Tomb", INFO entry 4410'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('start', 0), ('mages', 2), ('errand', 1), ('errand', 7), ('errand', 8), ('tomb', 4),
                            ('tomb', 6), ('tomb', 7), ('errandkept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rungs_of_the_errand_and_the_tomb(self):
        self.assertFails(self.run_errand(change={('dbg goto ref 67617 auto path', 1): {'game': {'alive': False}}}),
                         1, 'errand', 'waitfor alive "sharn gra-muzgob"')
        miss = ['Autodialogue: guided, 1 step: topic:andrano ancestral tomb',
                'Autodialogue: conversation open (Sharn Gra-Muzgob), generation 1',
                'Autodialogue: done: FAILED step 1/1 topic:andrano ancestral tomb: TARGET NOT FOUND: no row '
                '"andrano ancestral tomb" in the topic list']
        self.assertFails(self.run_errand(change={('dbg autodialogue guided topic:andrano_ancestral_tomb', 1): {
            'out': miss}}), 4, 'tomb', 'TARGET NOT FOUND')
        # her gifts never given (the entry for index 12 or more): no Fireblade, no index 12
        self.assertFails(self.run_errand(talks=ERRAND_TALKS[:1] + (('Andrano Ancestral Tomb', 4409, []),)
                                         + ERRAND_TALKS[2:]), 6, 'tomb', 'no Event line for Fireblade carried')

    def test_rung_9_the_errand_kept_over_the_waypoint_save(self):
        self.assertFails(self.run_errand(change={('aw_quickload', 1): {'game': {'items': {'fireblade': 0}}}}),
                         9, 'errandkept', 'assert item fireblade = 1')


class SkullTests(unittest.TestCase):
    """The tomb rung as a waypoint entry (quests/main/from_sharn_errand_to_llevule_skull): from the save sharn_errand,
    the road into Andrano Ancestral Tomb, the undead fought, the skull of Llevule Andrano taken (an item without a
    script: no journal index of its own), the state kept over the next waypoint save, llevule_skull."""

    def run_skull(self, saved=SHARN_ERRAND, **kw):
        return MadeRun(quest=SKULL, total=SKULL_STEPS, saved=saved, talks=((None, -1, []),), **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_errand_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(SKULL)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sharn_errand', 'from': ERRAND})
        self.assertEqual(lib.get(ERRAND)['header']['saves'], ['sharn_errand'])
        self.assertEqual(e['header']['saves'], ['llevule_skull'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SKULL + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SKULL]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SKULL_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_errand.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sharn_errand.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes_with_the_undead_fought(self):
        v, line = judge(self.run_skull(hostile=[376620]))
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 1 legs, 0 without a teleport',
                         '\n'.join(v.lines()))
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('start', 0), ('tombroad', 2), ('skull', 1), ('skull', 2), ('skull', 6),
                            ('skullkept', 9)):
            self.assertIn((stage, rung), rungs)
        # no journal rungs in the stage of an item without a script
        self.assertFalse([r for s, r, _, _ in v.report if s == 'skull' and r in (7, 8)])

    def test_rungs_of_the_skull(self):
        self.assertFails(self.run_skull(change={('dbg interact ref 376620 auto path', 1): {'out': [
            'interact: done: failed: not found: no reference 376620 in map ri8c361151ce']}}),
            1, 'skull', 'not found')
        self.assertFails(self.run_skull(change={('dbg interact ref 376620 auto path', 1): {'out': [
            'interact: done: item taken: misc_skull_llevule (misc_skull_llevule carried 0, was 0)']}}),
            6, 'skull', 'waitfor item misc_skull_llevule = 1')

    def test_rung_9_the_skull_kept_over_the_waypoint_save(self):
        self.assertFails(self.run_skull(change={('aw_quickload', 1): {'game': {'items': {'misc_skull_llevule': 0}}}}),
                         9, 'skullkept', 'assert item misc_skull_llevule = 1')


class SharnNotesTests(unittest.TestCase):
    """The rung after the tomb as a waypoint entry (quests/main/from_llevule_skull_to_sharn_notes): from the save
    llevule_skull, the skull given to Sharn gra-Muzgob under errand, her notes on the Nerevarine cult, and the journal
    kept over the next waypoint save, sharn_notes."""

    def run_cult(self, talks=CULT_TALKS, saved=LLEVULE_SKULL, **kw):
        return MadeRun(quest=CULT, total=CULT_STEPS, saved=saved, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_tomb_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(CULT)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'llevule_skull', 'from': SKULL})
        self.assertEqual(e['header']['saves'], ['sharn_notes'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CULT + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CULT]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CULT_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_skull.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_llevule_skull.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_cult())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 1 legs, 0 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([i['picked'] for i in v.infos],
                         ['topic:errand: topic "Errand", INFO entry 4402',
                          'topic:nerevarine cult: topic "Nerevarine cult", INFO entry 4420'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('start', 0), ('sharnback', 2), ('skullgiven', 6), ('skullgiven', 7), ('cult', 6),
                            ('cult', 7), ('cult', 8), ('cultkept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rungs_of_the_skull_given_and_the_notes(self):
        # the answer for no skull carried (no RemoveItem, no index 15)
        self.assertFails(self.run_cult(talks=(('Errand', 4403, []),) + CULT_TALKS[1:]),
                         6, 'skullgiven', 'no Event line for the skull taken')
        talks = CULT_TALKS[:1] + (('Nerevarine cult', 4421, []),) + CULT_TALKS[2:]
        self.assertFails(self.run_cult(talks=talks), 6, 'cult', 'no Event line for her notes carried')
        self.assertFails(self.run_cult(change={('aw_quickload', 1): {'game': {'items': {'bk_a1_4_sharnsnotes': 0}}}}),
                         9, 'cultkept', 'assert item bk_a1_4_sharnsnotes = 1')


class ApprenticeTests(unittest.TestCase):
    """The rung after Sharn's notes as a waypoint entry (quests/main/from_sharn_notes_to_blades_apprentice): from the
    save sharn_notes, the notes given to Caius Cosades under orders (index 25 and the rank of Blades Apprentice), his
    scrolls under Blades Apprentice (55) and the journal kept over the next waypoint save, blades_apprentice."""

    SAVED = {'map': 'bmmages', 'journal': dict(LLEVULE_SKULL['journal'], A1_4_MuzgobInformant=20),
             'items': dict(LLEVULE_SKULL['items'], misc_skull_llevule=0, bk_a1_4_sharnsnotes=1)}

    def run_apprentice(self, talks=APPRENTICE_TALKS, **kw):
        return MadeRun(quest=APPRENTICE, total=APPRENTICE_STEPS, saved=self.SAVED, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_notes_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(APPRENTICE)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sharn_notes', 'from': CULT})
        self.assertEqual(e['header']['saves'], ['blades_apprentice'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (APPRENTICE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[APPRENTICE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), APPRENTICE_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_cult.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sharn_notes.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_apprentice())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 1 legs, 0 without a teleport',
                         '\n'.join(v.lines()))
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('start', 0), ('caiusagain', 2), ('promoted', 6), ('promoted', 7), ('apprentice', 6),
                            ('apprentice', 7), ('apprenticekept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rungs_of_the_promotion(self):
        # the notes taken without the rank (PCRaiseRank's Event line missing)
        talks = (('orders', 4230, APPRENTICE_TALKS[0][2][:4]),) + APPRENTICE_TALKS[1:]
        self.assertFails(self.run_apprentice(talks=talks), 6, 'promoted', 'no Event line for the rank of Blades')
        # at level 3 the master's other entry sets 30: the stage waits for 25 in vain
        talks = (('orders', 4231, [x.replace('index 25', 'index 30') for x in APPRENTICE_TALKS[0][2]]),) \
            + APPRENTICE_TALKS[1:]
        self.assertFails(self.run_apprentice(talks=talks), 7, 'promoted', 'waitfor journal A1_4_MuzgobInformant = 25')
        self.assertFails(self.run_apprentice(change={('dbg quest A1_4_MuzgobInformant', 1): {'out': [
            'Gra-Muzgob Informant (A1_4_MuzgobInformant): stage 55 now, active; 8 stages']}}),
            9, 'apprenticekept', 'waitfor line "stage 55 now, finished"')


INFORMANTS = 'quests/main/from_blades_apprentice_to_vivec_informants'
INFORMANTS_STEPS = 192  # tools/macro_library.py expands it to that many steps (each until's body once)
# the waypoint run from blades_apprentice, at level 3: Caius's orders for the Vivec informants, goodbye
INFORMANTS_TALKS = (
    ('orders', 4250, [
        'Event: Item added (id: gold_001, count 200, now 487)',
        'Event: Item added (id: bk_a1_v_vivecinformants, count 1, now 1)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_V_VivecInformants, index 1)',
        'Event: Journal entry (id: A1_V_VivecInformants, index 1, text: Caius sent me to three informants in Vivec.)',
        'Event: Quest status (id: A1_V_VivecInformants, name: Vivec Informants, active)']),
    (None, -1, []),
)
BED = 57329
# the place the engine names at the bed (engine/aga/src/aw_interact.c place_words, as a v0.0.74 run printed it there)
BED_PLACE = 'map bmcaius, Interior, cell "Balmora, Caius Cosades\' House", local 0 -19 34, facing NW 337 P:0'


def box_geometry():
    """The level-up box's hit tests as engine/aga/src/aw_levelup.c box_key writes them: its numbers read from the
    source, the two tests checked to be written as this model plays them."""
    src = (ROOT / 'engine' / 'aga' / 'src' / 'aw_levelup.c').read_text(encoding='latin-1')
    g = {k: int(re.search(r'#define %s (\d+)' % k, src).group(1)) for k in ('ROW_Y', 'ROW_H', 'OK_X', 'OK_Y')}
    m = re.search(r'#define COL_X\(c\) \(\(c\)\?(\d+):(\d+)\)', src)
    g['COL'] = (int(m.group(2)), int(m.group(1)))
    g['tests'] = ('mouse_x>=OK_X-4 && mouse_x<OK_X+24 && mouse_y>=OK_Y-2 && mouse_y<OK_Y+8' in src and
                  'mouse_x>=x-12 && mouse_x<x+106 && mouse_y>=y-2 && mouse_y<y+ROW_H-2' in src and
                  'int x=COL_X(i/4),y=ROW_Y+(i%4)*ROW_H;' in src)
    return g


def box_hit(g, x, y):
    """What a press at X Y takes in the box: 'ok', an attribute's number (0 Strength ... 7 Luck), or None."""
    if g['OK_X'] - 4 <= x < g['OK_X'] + 24 and g['OK_Y'] - 2 <= y < g['OK_Y'] + 8:
        return 'ok'
    for i in range(8):
        cx, cy = g['COL'][i // 4], g['ROW_Y'] + (i % 4) * g['ROW_H']
        if cx - 12 <= x < cx + 106 and cy - 2 <= y < cy + g['ROW_H'] - 2:
            return i
    return None


class LevelRun(MadeRun):
    """MadeRun with the stats gym, dbg levelup, dbg rest and the level-up box (engine/aga/src/aw_gym.c, aw_levelup.c,
    aw_wait.c, aw_dialwin.c pointer_command, aw_msgbox.c): GAIN level progress a try at the ring, WOKEN the rests a
    script wakes first, in order: 'assassin' (Tribunal's dbattackScript: its notice has no buttons, so no box, and an
    assassin who attacks), 'dream' (the main quest's Sleepers: a box with one button, Ok, and no one), or a number of
    rests woken with both."""

    BUTTON = (136, 119, 48, 22)   # the dream's box (seven lines) as its screen report gave it on v0.0.74-dev5

    def __init__(self, gain=2, woken=(), **kw):
        super().__init__(**kw)
        woken = ['both'] * woken if isinstance(woken, int) else list(woken)
        self.gain, self.woken, self.box_g = gain, woken, box_geometry()
        self.game.update(level=1, progress=0, box=None, pointer=(160, 100), back=None)

    def status(self):
        g = self.game
        return ['Level %d, level progress %d/10%s' % (g['level'], g['progress'],
                                                      ' (level-up due: rest)' if g['progress'] >= 10 else ''),
                'Attribute raises (multiplier): Str 0 (x1) Int 0 (x1)']

    def command(self, text, n):
        g = self.game
        # the words as the console takes them (Cmd_TokenizeString): a quoted run is one word, its quotes left out
        # (gym/ring_partner passes its id quoted: dbg gym spawn "mudcrab")
        w = [a or b for a, b in re.findall(r'"([^"]*)"|(\S+)', text)]
        if text == 'dbg levelup':
            return self.status()
        if text == 'dbg gym':
            g['back'], g['map'] = g['map'], 'gym'
            return ['Gym: in the stats gym. dbg gym or F2: the menu; dbg gym leave: back with every gain.']
        if w[:2] == ['dbg', 'gym'] and len(w) > 2:
            if w[2] == 'log':
                return ['Gym: logging to gym/%s.log' % w[4]] if w[3] == 'on' else ['Gym: log closed: gym/x.log (40 rows)']
            if w[2] == 'seed':
                return ['Gym: random seed %s (as aw_seed); fight seed %s (as dbg combat seed).' % (w[3], w[3])]
            if w[2] == 'give':
                return ['Gym: the %s kit given (2 gym copies, 1 worn, condition %s %%). dbg gym ditch %s takes it out.'
                        % (w[3], w[5], w[3])]
            if w[2] == 'spawn':
                return ['Gym: at the ring: Mud Crab (%s, ref 9100), health 15 of 15.' % w[3]]
            if w[2] == 'ring':
                g['progress'] += self.gain
                return ['Gym: the ring, %s %s, partner mudcrab at health 15 of 15, fatigue 40; dbg gym stop ends it.'
                        % (w[3], w[4]),
                        'Gym: %s, %s of %s blows, 9 hits, 0 blocked, 11 missed, 9 skill uses, 9 partner resets (done).'
                        % (w[3], w[4], w[4])]
            if w[2] == 'ditch':
                return ['Gym: 2 gym copies taken out, 1 of your own back on.']
            if w[2] == 'report':
                return ['Gym report: since the gym state at entry', '  3 values differ; checksum 1a2b -> 3c4d']
            if w[2] == 'state':
                return ['Gym state %s: level %d, checksum 3c4d, Security 5 (progress 0.0000)' % (w[3], g['level'])]
            if w[2] == 'leave':
                g['map'] = g['back']
                return ['Gym: back in %s; Security 5, level %d (dbg gym state compares).' % (g['map'], g['level'])]
        if text == 'dbg despawn all':
            return ['dbg despawn all: 1 spawned one gone (spawned 3, refused 0, removed 2 this session).']
        if text == 'dbg rest 8 bed %d' % BED:
            out = ['dbg rest 8: resting 8 hours in the bed from 9 Last Seed 427, 10:00; before: health 80/80']
            if self.woken:
                kind = self.woken.pop(0)
                g.update(screen='game' if kind == 'assassin' else 'messagebox', hostile=kind != 'dream')
                # the rest's one end line comes first, the frame after the end (aw_wait.c rest_after_frame); the
                # waker and the placer as the host names them (aw_mwhost.c script_who). ex_dream and ex_assassin are
                # the model's ids; dbattackScript is the script the sleep scripts' line names
                return out + ['rest: ended: woken by a WakeUpPC from global script %s after 2 of 8 hours%s; at %s' % (
                                  'dbattackScript' if kind == 'assassin' else 'ex_dream',
                                  '; placed during the rest: ex_assassin (reference 9300) by PlaceAtPC from global '
                                  'script dbattackScript' if kind != 'dream' else '', BED_PLACE),
                              'dbg rest: after: health 80/80; woken after 2 of 8 hours (a script\'s WakeUpPC); now 9 '
                              'Last Seed 427, 12:00; 1 frame, 1 of them asleep (GetPCSleep 1)',
                              'sleep scripts: WakeUpPC 1, placements %d during the hours' % (kind != 'dream'),
                              'sleep scripts: dbAttackScript rolled %s of 0..99 (1 draw), chance 20 (20 for level band '
                              '1, less 0 for earlier attacks): %s' % (
                                  ('10', 'at or under it: the assassin comes') if kind != 'dream' else
                                  ('53', 'over it: no assassin this sleep')),
                              'dbg rest: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
            due = g['progress'] >= 10
            if due:
                g.update(screen='window', box=[])
            return out + ['rest: ended: %s; at %s' % ('the level-up box after a full rest of 8 hours' if due else
                                                      'a full rest of 8 hours, no level-up box', BED_PLACE),
                          'dbg rest: after: health 80/80; 8 of 8 hours passed; now 9 Last Seed 427, 18:00; 240 frames, '
                          '240 of them asleep (GetPCSleep 1)%s' % ('; the level-up box opened' if due else ''),
                          'dbg rest: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
        if w[:2] == ['dbg', 'pointer']:
            if w[2] in ('to', 'move'):
                if g['screen'] not in ('window', 'messagebox') and w[2] == 'to':
                    return ['Pointer: no window open']
                x, y = (int(w[3]), int(w[4])) if w[2] == 'to' else (g['pointer'][0] + int(w[3]),
                                                                      min(199, g['pointer'][1] + int(w[4])))
                dx, dy = x - g['pointer'][0], y - g['pointer'][1]
                g['pointer'] = (x, y)
                return ['Pointer injected move %d %d' % (dx, dy), 'Pointer at %d %d (window %s, key_dest %d)' % (
                    x, y, 'messagebox' if g['screen'] == 'messagebox' else 'open', 0 if g['screen'] == 'messagebox'
                    else 2)]
            if w[2] == 'up':
                return ['Pointer injected release']
            x, y = g['pointer']
            out = ['Pointer injected press']
            if g['screen'] == 'messagebox':
                bx, by, bw, bh = self.BUTTON
                if bx <= x < bx + bw and by <= y < by + bh:
                    g['screen'] = 'game'
                return out
            if g['box'] is None:
                return out
            hit = box_hit(self.box_g, x, y)
            if hit == 'ok' and len(g['box']) == 3:
                g.update(level=g['level'] + 1, progress=g['progress'] - 10, box=None, screen='game')
                out.append('Level up: level %d, health 92/92.' % g['level'])
            elif isinstance(hit, int):
                if hit in g['box']:
                    g['box'].remove(hit)
                elif len(g['box']) < 3:
                    g['box'].append(hit)
                else:
                    g['box'][2] = hit
            return out
        if text == 'dbg screen' and g['box'] is not None:
            return ['aw-screen 1 {"r":"report","seq":7,"top":"levelup"}']
        if text == 'dbg screen' and g['screen'] == 'messagebox':   # aw_screen.c: the box's one target, its hover
            bx, by, bw, bh = self.BUTTON
            x, y = g['pointer']
            return ['aw-screen 1 {"r":"window","z":0,"name":"messagebox","gen":1,"modal":true,"rect":[10,49,300,102],'
                    '"title":null}',
                    'aw-screen 1 {"r":"target","win":"messagebox","kind":"button","id":"button:1","rect":[%d,%d,%d,%d],'
                    '"label":"Ok","rec":null,"on":true,"hover":%s,"sel":true,"key":"1"}' % (
                        bx, by, bw, bh, 'true' if bx <= x < bx + bw and by <= y < by + bh else 'false')]
        return super().command(text, n)


class InformantsTests(unittest.TestCase):
    """Rung 8 as a waypoint entry (quests/main/from_blades_apprentice_to_vivec_informants): from the save
    blades_apprentice at level 1, two declared gym visits (Axe trained at the ring until a level-up is due), each
    level-up played (a full rest in Caius's bed, the level-up box's coins and OK placed with the pointer), then Caius's
    orders at level 3 (A1_V_VivecInformants 1, 200 gold, his note) and the journal kept over vivec_informants."""

    SAVED = {'map': 'bmcaius', 'journal': dict(ApprenticeTests.SAVED['journal'], A1_4_MuzgobInformant=55),
             'items': dict(ApprenticeTests.SAVED['items'], bk_a1_4_sharnsnotes=0, sc_divineintervention=1,
                           sc_almsiviintervention=1)}

    def run_informants(self, talks=INFORMANTS_TALKS, **kw):
        return LevelRun(quest=INFORMANTS, total=INFORMANTS_STEPS, saved=self.SAVED, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_box_clicks_hit_three_coins_and_ok(self):
        g = box_geometry()
        self.assertTrue(g['tests'], 'box_key\'s hit tests are no longer written as this model plays them')
        points = [tuple(int(v) for v in t.split()[3:5]) for _, t in
                  script_lines(ROOT / 'tests/macros/quests/main/seg_levelup_coins.awdbg')
                  if t.startswith('dbg pointer to ')]
        box = [box_hit(g, x, y) for x, y in points]
        self.assertEqual(box, [0, 5, 3, 'ok'])     # Strength, Endurance, Agility, then OK

    def test_the_message_box_scan_reaches_its_button_wherever_the_text_puts_it(self):
        # seg_box_ok, the chain's message box handler: the pointer down the middle column from its start, a step at a
        # time, the screen report read after each; every one-button box's button (48 x 22, under its text, the box
        # round the screen's middle) is met by a step: the one-line box of docs/DEBUG_SCREEN_REPORT.md and the dream's
        # seven lines on v0.0.74-dev5
        steps = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_box_ok.awdbg')]
        x, y = (int(v) for v in next(t for t in steps if t.startswith('dbg pointer to ')).split()[3:5])
        dy = int(next(t for t in steps if t.startswith('dbg pointer move ')).split()[4])
        tries = int(re.search(r'^until line "label":"Ok","rec":null,"on":true,"hover":true tries (\d+)$', next(
            t for t in steps if t.startswith('until line'))).group(1))
        met = [y + dy * k for k in range(1, tries + 1)]
        self.assertLess(dy, 22)
        for by in (96, 119, 160):   # one line, seven lines, the tallest box the screen holds
            self.assertTrue(any(by <= p < by + 22 for p in met), (by, met))
        self.assertEqual(x, 160)
        # played against the model: the dream box answered by the step that hovers its button, then rested again
        lines = self.run_informants(woken=['dream'])
        v, line = judge(lines)
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertIn('batch q1 event messagebox: handler quests/main/seg_box_ok.awdbg', lines)
        # the box's Ok once, then three coins and OK in each level-up box
        self.assertEqual(sum(1 for x in lines if x.startswith('Pointer injected press')), 1 + 4 * 2)

    def test_the_waypoint_starts_where_the_apprentice_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(INFORMANTS)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'blades_apprentice', 'from': APPRENTICE})
        self.assertEqual(e['header']['saves'], ['vivec_informants'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (INFORMANTS + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[INFORMANTS]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), INFORMANTS_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_apprentice.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_blades_apprentice.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # no handler for the level-up box (the expected screen here); a message box (a dream that woke a rest) is
        # answered by its Ok button, and the rest loop that needs it is in the chain
        self.assertEqual([t.split()[1:] for _, t in steps if t.startswith('on ')],
                         [['death', 'call', 'quests/main/stop_on_event', 'death'],
                          ['arrest', 'call', 'quests/main/stop_on_event', 'arrest'],
                          ['messagebox', 'call', 'quests/main/seg_box_ok']])
        self.assertEqual(sum(1 for _, t in steps if t.startswith('until line "8 of 8 hours passed" tries ')), 2)

    def test_the_rung_passes(self):
        v, line = judge(self.run_informants())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 0 legs, 0 without a teleport; debug '
                               'interventions: gymtwo, gymthree; level-ups played: boxtwo (level 2), boxthree (level 3)',
                         '\n'.join(v.lines()))
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('start', 0), ('informants', 1), ('informants', 2), ('informants', 6),
                            ('informants', 7), ('informantskept', 9)):
            self.assertIn((stage, rung), rungs)
        self.assertEqual(v.as_json()['levelups'], [{'stage': 'boxtwo', 'level': 2, 'woken': 0},
                                                   {'stage': 'boxthree', 'level': 3, 'woken': 0}])

    def test_a_woken_rest_is_answered_and_rested_again(self):
        v, line = judge(self.run_informants(woken=1))
        self.assertTrue(line.endswith('level-ups played: boxtwo (level 2, 1 woken first), boxthree (level 3)'),
                        '\n'.join(v.lines()))
        self.assertEqual(v.result(), 'PASS')

    def test_three_interruptions_in_a_row_are_answered_and_rested_again(self):
        # v0.0.74-dev5, boxtwo: an assassin, the first dream, an assassin, each waking the rest; up to then the segment
        # wrote out three rests, and the box never came. The loop fights, presses and rests until a full night passes.
        lines = self.run_informants(woken=['assassin', 'dream', 'assassin'])
        v, line = judge(lines)
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 0 legs, 0 without a teleport; debug '
                               'interventions: gymtwo, gymthree; level-ups played: boxtwo (level 2, 3 woken first), '
                               'boxthree (level 3)', '\n'.join(v.lines()))
        rests = [x for x in lines if x.startswith('dbg rest: after: ')]
        self.assertEqual(len(rests), 5)   # four in boxtwo (the last a full night), one in boxthree
        # PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: what ended each rest, in the verdict's lines and its JSON, stage by stage
        ended = [(h['stage'], h['kind'], h['line'].split('; at ')[0]) for h in v.as_json()['happened']]
        self.assertEqual(ended, [
            ('boxtwo', 'rest', 'rest: ended: woken by a WakeUpPC from global script dbattackScript after 2 of 8 hours; '
                               'placed during the rest: ex_assassin (reference 9300) by PlaceAtPC from global script '
                               'dbattackScript'),
            ('boxtwo', 'rest', 'rest: ended: woken by a WakeUpPC from global script ex_dream after 2 of 8 hours'),
            ('boxtwo', 'rest', 'rest: ended: woken by a WakeUpPC from global script dbattackScript after 2 of 8 hours; '
                               'placed during the rest: ex_assassin (reference 9300) by PlaceAtPC from global script '
                               'dbattackScript'),
            ('boxtwo', 'rest', 'rest: ended: the level-up box after a full rest of 8 hours'),
            ('boxthree', 'rest', 'rest: ended: the level-up box after a full rest of 8 hours')])
        self.assertTrue(all(h['place'] == BED_PLACE for h in v.as_json()['happened']))
        self.assertIn('happened in stage boxtwo: rest: ended: the level-up box after a full rest of 8 hours; at %s'
                      % BED_PLACE, v.lines())
        self.assertEqual(sum(1 for x in lines if x.startswith('dbg fightallhostiles: OK: ')), 2)
        self.assertEqual(sum(1 for x in lines if x.startswith('batch q1 event messagebox: handler ')), 1)
        self.assertEqual(sum(1 for x in lines if x.startswith('batch q1 resume step ')), 1)
        # each fight comes before the next rest, and the box is pressed before the rest after it
        order = [x.split(':')[0] for x in lines if x.startswith(('dbg rest 8:', 'dbg fightallhostiles: OK',
                                                                 'Pointer injected press'))][:7]
        self.assertEqual(order, ['dbg rest 8', 'dbg fightallhostiles', 'dbg rest 8', 'Pointer injected press',
                                 'dbg rest 8', 'dbg fightallhostiles', 'dbg rest 8'])

    def test_the_rest_loop_stops_at_its_cap_and_says_why(self):
        # every rest woken (six dreams cannot come in the game: four, each once; the cap is the macro's): the until of
        # seg_rest_bed runs out, in the level-up stage, and the verdict names the cap and what woke each rest
        v, line = judge(self.run_informants(woken=['dream', 'assassin'] * 3))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): step failed: end (until '
                                        'line "8 of 8 hours passed" tries 6: not true after 6 tries: '), line)
        self.assertTrue(line.endswith('; the rest loop\'s cap of 6 rests reached, none a full night; 6 rests in the '
                                      'bed, 6 woken by a script (3 by an assassin, 3 with a message box); ended by: 3 a '
                                      'WakeUpPC from global script ex_dream, 3 a WakeUpPC from global script '
                                      'dbattackScript'), line)
        # a box the handler cannot answer (no Ok under the pointer): the rest's wait fails, naming the handler
        v, line = judge(self.run_informants(woken=['dream'],
                                            change={('dbg pointer down', 1): {'game': {'screen': 'messagebox'}}}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): step failed: waitfor '
                                        'line "dbg rest: " timeout 300 (handler quests/main/seg_box_ok.awdbg step '), line)
        self.assertIn('interrupted by messagebox, whose handler quests/main/seg_box_ok.awdbg did not complete', line)

    def test_a_missed_coin_fails_outside_the_ladder(self):
        # the pointer lands below the box's rows: two coins, so OK does nothing and the level-up line never comes
        lines = self.run_informants(change={('dbg pointer to 100 179', 1): {'game': {'pointer': (100, 190)}}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): step failed: '
                                        'waitfor line "Level up: level 2, health "'), '\n'.join(v.lines()))

    def test_a_level_up_never_due_or_never_boxed_fails_outside_the_ladder(self):
        # the gym's blows never make a level-up due: its loop ends after its tries, in the gym stage
        v, line = judge(self.run_informants(gain=0))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage gymtwo, outside the ladder): step failed: '), line)
        # each of the four rests ends without the box (a cell where the box does not open, say)
        shut = {'game': {'screen': 'game', 'box': None}}
        v, line = judge(self.run_informants(change={('dbg rest 8 bed %d' % BED, k): shut for k in range(1, 5)}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): step failed: '), line)
        # the box's line missing from a stage that otherwise passed
        lines = self.run_informants()
        cut = [x for x in lines if not x.startswith('dbg rest: after: ') or 'level-up box' not in x]
        v, line = judge(cut)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): no line for a full '
                                        'rest that opened the level-up box'), line)

    def test_rungs_of_the_orders(self):
        # below level 3 the master's other entry answers: no gold, no note, no journal
        talks = (('orders', 4251, []),) + INFORMANTS_TALKS[1:]
        self.assertFails(self.run_informants(talks=talks), 6, 'informants', 'no Event line for 200 gold')
        self.assertFails(self.run_informants(change={('dbg quest A1_V_VivecInformants', 1): {'out': [
            'Vivec Informants (A1_V_VivecInformants): stage 0 now, active; 6 stages']}}),
            9, 'informantskept', 'waitfor line "stage 1 now, active"')
        # the level read back after the load is not 3 (the last dbg levelup of the run)
        last = sum(1 for x in self.run_informants()
                   if re.search(r' completed in [0-9.]+ s: (?:try \d+/\d+: )?dbg levelup at ', x))
        self.assertFails(self.run_informants(change={('dbg levelup', last): {'out': [
            'Level 2, level progress 0/10']}}), 9, 'informantskept', 'waitfor line "Level 3, level progress "')


TOMB = 'quests/main/tomb_walk_to_llevule_skull'
TOMB_STEPS = 155     # tools/macro_library.py expands it to that many steps (each until's body once)
# DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74: each hinged door's leaf closed, in map local units (the door model's box,
# tools/mesh_convert.py, placed by the master's position and yaw, divided by four): X from, X to, the Y of its face on
# the side the route comes from (the leaf is 2 units thick behind it)
TOMB_LEAVES = {332331: (240, 272, 1409), 332329: (624, 656, 1217)}
# The hinges, in route order (map local X Y): each leaf runs 32 units west of its hinge and opens a quarter turn
# clockwise seen from above (engine/aga/src/aw_hinged_door.c pose: the yaw falls by the amount open), into the side
# the route comes from; it stops while its next step would meet the player (AW_HingedDoorTick)
TOMB_HINGES = {332331: (272, 1409), 332329: (656, 1217)}
TOMB_LEAF = 32
TOMB_PLAYER = (7.32, 7.12)     # half the player's box in X and Y (engine/aga/qc/world.qc PutClientInServer)
TOMB_PAST = {332329: 332331, 376620: 332329}   # a walk's target, and the door its route goes through
# v0.0.74-dev5 r6, console.log:784 and 813: leg 4's walk on the grid from map local 247 1430, where leg 3's use left the
# player in the swing of 332331's leaf, so the leaf stopped across the doorway
TOMB_BLOCKED = ['goto: start: door in_velothismall_ndoor_01 (342 of 954), reference 332329, base game, map '
                'ri8c361151ce (Interior) at 656 1217 3312; by walk over the path grid',
                'goto: done: failed: blocked: in_velothismall_ndoor_01 (342 of 954) the link from the room\'s point 50 '
                'to the room\'s point 23 is blocked, 41 short of it, in the way: the map (a wall or a fixed shape); at '
                'map ri8c361151ce, Interior, cell "Andrano Ancestral Tomb", local 262 1424 3456, facing S 187 P:0; '
                'waypoint-assisted; route grid, 1 of 6 points walked, 0 seams, 10 side steps, 1 time round']


class HappeningsTests(unittest.TestCase):
    """PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the rest's end lines (engine/aga/src/aw_rest.h) and the box, dialogue and
    attack lines of dbg events (engine/aga/src/aw_events.h), read in the forms the engine prints them
    (tests/aga_wait_test.c, tests/aga_events_lines_test.c)."""

    LINES = [
        'rest: ended: woken by a WakeUpPC from global script dbattackScript after 4 of 8 hours; placed during the rest: '
        'db_assassin1b (reference 9301) by PlaceAtPC from global script dbattackScript; at ' + BED_PLACE,
        'rest: ended: the wilderness roll after 9 of 12 hours: sleep list ex_bittercoast_sleep, roll 1 of 0..11, a cut '
        'below 3; creature: ex_mudcrab (reference 77); at map seyda, Exterior, cell -2,-9 (Bitter Coast Region), local '
        '266 36 74, global -10198 -71534 232, facing NE 45 P:0',
        'rest: ended: the window closed by other code after 3 of 8 hours, not a WakeUpPC; at ' + BED_PLACE,
        'rest: ended: the level-up box after a full rest of 8 hours; at ' + BED_PLACE,
        'rest: ended: a full rest of 8 hours, no level-up box; at ' + BED_PLACE,
        'rest: ended: a full wait of 1 hour; at ' + BED_PLACE,
        'rest: ended: no clock after 2 of 8 hours; at ' + BED_PLACE,
        'rest: ended: the game ended or was left after 2 of 8 hours; at no game',
        'Event: Message box (by global script ex_dream; buttons 1: [Ok]; at %s; text: You had a disturbing dream. (and '
        'more); at the end)' % BED_PLACE,
        'Event: Message box notice (by the engine\'s rest interruption; no buttons, a timed notice; at %s; text: Your '
        'rest has been interrupted.)' % BED_PLACE,
        'Event: Message box button (by global script ex_dream; pressed 1 of 1: [Ok]; at %s)' % BED_PLACE,
        'Event: Dialogue opened (by a script\'s ForceGreeting from script ex_follower on reference 4410; speaker: '
        'caius cosades, reference 4410; greeting: INFO entry 12, topic greeting 1; at %s)' % BED_PLACE,
        'Event: Dialogue topic (speaker: caius cosades, reference 4410; topic: orders; answer: INFO entry 40; at %s)'
        % BED_PLACE,
        'Event: Dialogue choice (speaker: caius cosades, reference 4410; choice 1: Yes.; answer: none; at %s)' % BED_PLACE,
        'Event: Attack (attacker: db_assassin1b, reference 9301, at local 10 -20 34; cause: script dbattackScript\'s '
        'StartCombat (run on ref 0, the actor ref 9301); placed by PlaceAtPC from global script dbattackScript; at %s)'
        % BED_PLACE,
        'Event: Journal updated (id: A1_Dreams, index 1)',
        'dbg rest: after: health 55/55; woken after 4 of 8 hours (a script\'s WakeUpPC); now 7 p.m.',
    ]

    def test_each_line_its_kind_and_place(self):
        got = ql.happenings(list(enumerate(self.LINES)))
        self.assertEqual([k for _, k, _, _ in got], ['rest'] * 8 + ['box', 'notice', 'button', 'dialogue', 'topic',
                                                                  'choice', 'attack'])
        self.assertEqual([no for no, _, _, _ in got], list(range(15)))      # neither the journal nor dbg rest's line
        places = [p for _, _, _, p in got]
        self.assertEqual(places[1], 'map seyda, Exterior, cell -2,-9 (Bitter Coast Region), local 266 36 74, global '
                                    '-10198 -71534 232, facing NE 45 P:0')
        self.assertEqual(places[7], 'no game')
        self.assertTrue(all(p == BED_PLACE for i, p in enumerate(places) if i not in (1, 7)), places)

    def test_each_rest_its_one_cause(self):
        self.assertEqual([ql.rest_cause(t) for t in self.LINES[:8]], [
            'a WakeUpPC from global script dbattackScript', 'the wilderness roll', 'the window closed by other code',
            'the level-up box', 'a full rest', 'a full wait', 'no clock', 'the game left'])
        self.assertEqual(ql.rest_cause(self.LINES[-1]), '')
        self.assertEqual(ql.rest_cause('rest: ended: woken by a WakeUpPC from an unnamed caller after 2 of 8 hours; at '
                                       'no game'), 'a WakeUpPC from an unnamed caller')


def in_swing(ref, at):
    """True when the player's box at AT (map local X Y) meets the quarter circle REF's leaf sweeps as it opens."""
    hx, hy = TOMB_HINGES[ref]
    x0, x1 = at[0] - TOMB_PLAYER[0], min(at[0] + TOMB_PLAYER[0], hx)
    y0, y1 = max(at[1] - TOMB_PLAYER[1], hy), at[1] + TOMB_PLAYER[1]
    if x0 > x1 or y0 > y1:
        return False
    nx, ny = min(max(hx, x0), x1), min(max(hy, y0), y1)
    return (nx - hx) ** 2 + (ny - hy) ** 2 < TOMB_LEAF ** 2


def tomb_side(at):
    """The side of the doors a walk's point AT is on, the route's side of the nearest door: 0 before 332331, 1 between
    the doors (the macro walks only to points beside a door, before it)."""
    near = [(hx - at[0]) ** 2 + (hy - at[1]) ** 2 for hx, hy in TOMB_HINGES.values()]
    return near.index(min(near))
# v0.0.74-dev5 r5, console.log:909: the use from beside the doorway of 332329, inside its hinge square, its five aim
# points over that square
TOMB_REFUSED = ('interact: done: failed: refused: in_velothismall_ndoor_01 (342 of 954) the use key\'s focus is '
                'nothing, not it (35 from the eye; 5 aim points over its box tried); at map ri8c361151ce, Interior, '
                'cell "Andrano Ancestral Tomb", local 678 1243 3328, facing SW 221 P:-24; full gameplay; route '
                'straight (the target nearer than the path grid)')


class TombRun(MadeRun):
    """MadeRun inside Andrano Ancestral Tomb: its load door from outside, its hinged doors opened (aw_interact_rules.c
    "door opened", or "door closed" for one already open), and the undead dbg fightallhostiles takes on (aw_fight.c's
    enemy lines), one of FOES a fight. A hinged door's use meets its leaf only from in front of it, facing it (the
    walk to X Y, dbg view walk, and the facing, dbg aim 270): otherwise the r5 refusal (TOMB_REFUSED). A door opened
    from inside its leaf's swing stays held across its doorway until a walk takes the player out of the swing; the walk
    on the grid through a door shut or held fails there (r6, TOMB_BLOCKED), and a walk to a point past it does not
    arrive. WALK_ENDS (a walk's target X Y: X Y) puts the player elsewhere when that walk ends."""

    FOES = [(441380, 'Skeleton Archer'), (331123, 'Bonewalker'), (452515, 'Skeleton')]

    def __init__(self, open_doors=(), foes=None, attacked=(), walk_ends=None, **kw):
        super().__init__(**kw)
        self.open_doors, self.foes = set(open_doors), list(self.FOES if foes is None else foes)
        self.attacked = set(attacked)   # the walks (by reference) attacked on the way: they run until stopped
        self.walking = None
        self.walk_ends = dict(walk_ends or {})
        self.stand, self.yaw = None, None
        self.room = 0          # the side of the doors the player is on: 0 before 332331, 1 between, 2 past 332329
        self.held = set()      # the doors whose leaf the player holds, standing in its swing

    def facing_the_leaf(self, ref):
        """1 when the player stands in front of REF's leaf, on the route's side within the use's reach, facing -Y."""
        if ref not in TOMB_LEAVES or self.stand is None or self.yaw != 270:
            return False
        lo, hi, face = TOMB_LEAVES[ref]
        x, y = self.stand
        return lo < x < hi and 0 < y - face <= 40

    def blocked(self, ref, how):
        """The lines of a walk to REF whose route meets a door shut or held across its doorway, or None."""
        past = TOMB_PAST.get(ref)
        if past is None or (past in self.open_doors and past not in self.held):
            if past is not None:
                self.room = max(self.room, list(TOMB_HINGES).index(past) + 1)
            return None
        if ref == 332329 and how == 'walk':
            return list(TOMB_BLOCKED)
        kind, oid, mp, cell, region, local, glob = PLACES[ref]
        start = 'goto: start: %s %s, reference %d, base, map %s (Interior) at %s; by %s, over the path grid' % (
            kind, oid, ref, mp, local, how)
        if how == 'walk':
            return [start, 'goto: done: failed: blocked: %s the link from the room\'s point 33 to the room\'s point 36 '
                    'is blocked, 30 short of it, in the way: the map (a wall or a fixed shape); at map ri8c361151ce, '
                    'Interior, cell "Andrano Ancestral Tomb", local 646 1244 3328, facing S 180 P:0; '
                    'waypoint-assisted; route grid, 1 of 3 points walked, 0 seams, 0 side steps, 1 time round' % oid]
        return [start, 'goto: done: reached: %s faced, 40 from the eye (use reach 48); at %s; teleport-assisted; route '
                'teleport fallback (the walk stopped 30 from it, in the way: the map (a wall or a fixed shape))' % (
                    oid, self.place(ref))]

    def command(self, text, n):
        g = self.game
        m = re.match(r'^player->equip "?([a-z ]+?)"?$', text)
        if m and m.group(1) in ('fireblade', 'silver war axe'):   # aw_mwhost.c AW_MWCON_EQUIP: no line when equipped
            g['right'] = m.group(1)
            return []
        if text == 'dbg ready weapon':   # aw_fight.c stance_end: readied_words, the right hand's kind, name and id
            return ['dbg ready: weapon: OK in 0.9 s (2 steps): %s' % {
                'fireblade': 'short blade Fireblade (fireblade)',
                'silver war axe': 'axe Silver War Axe (silver war axe)'}.get(g.get('right'),
                                                                            'axe Iron Battle Axe (iron battle axe)')]
        m = re.match(r'^dbg view walk (-?\d+) (-?\d+)$', text)
        if m:   # aw_debug.c walkto_command, then walkto_move within 12 units of it; a point past a door never reached
            goal = (int(m.group(1)), int(m.group(2)))
            if tomb_side(goal) != self.room:
                return ['Walk to: %s %s.' % m.groups()]
            self.stand = self.walk_ends.get(goal, goal)
            self.held = {r for r in self.held if in_swing(r, self.stand)}   # out of its swing, the leaf turns on
            return ['Walk to: %s %s.' % m.groups(), 'Walk to: reached.']
        m = re.match(r'^dbg aim (\d+) (-?\d+)$', text)
        if m:   # aw_debug.c aim: the view set, no line
            self.yaw = int(m.group(1))
            return []
        m = re.match(r'^dbg goto ref (\d+) (walk|auto) path$', text)
        if m:
            out = self.blocked(int(m.group(1)), m.group(2))
            if out:
                return out
        m = re.match(r'^dbg goto ref (\d+) walk path$', text)
        if m:   # a walk on the grid leaves wherever it ends: the stand and the facing are taken again after it
            self.stand, self.yaw = None, None
        if m and int(m.group(1)) in self.attacked:   # aw_interact.c: the start line, the walk going on
            ref = int(m.group(1))
            self.attacked.discard(ref)
            self.walking, g['hostile'] = ref, True
            kind, oid, mp, cell, region, local, glob = PLACES[ref]
            return ['goto: start: %s %s, reference %d, base, map %s (Interior) at %s; by walk, over the path grid' % (
                kind, oid, ref, mp, local)]
        if text == 'dbg goto status':
            if self.walking:
                return ['goto: walking, %s (door, reference %d), 4 s since it started (walk, path)' % (
                    PLACES[self.walking][1], self.walking), 'goto: route point 6 of 21, 0 side steps, 0 times round']
            return ['goto: nothing runs']
        if text == 'dbg goto stop':
            if not self.walking:
                return ['goto: nothing runs']
            ref, self.walking = self.walking, None
            return ['goto: done: failed: interrupted: stopped by dbg goto stop; at map ri8c361151ce, Interior, cell '
                    '"Andrano Ancestral Tomb", local 1500 6900 14400, facing S; waypoint-assisted; route grid, 6 of 21 '
                    'points walked, 0 seams, 0 side steps, 0 times round']
        m = re.match(r'^dbg interact ref (\d+) auto(?: path)?$', text)
        if m and int(m.group(1)) in (148757, 332331, 332329):
            ref = int(m.group(1))
            kind, oid, mp, cell, region, local, glob = PLACES[ref]
            start = 'interact: start: door %s, reference %d, base; by auto, over the path grid' % (oid, ref)
            if ref == 148757:
                g['map'] = 'ri8c361151ce'
                return [start, 'interact: done: door used: %s (reference %d); at map ri8c361151ce, Interior, cell '
                        '"Andrano Ancestral Tomb", local 1376 7552 14624, facing S; full gameplay; route straight (in '
                        'reach where the player stands: no walk)' % (oid, ref)]
            if not self.facing_the_leaf(ref):
                return [start, TOMB_REFUSED]
            was = ref in self.open_doors
            self.open_doors ^= {ref}
            self.held.discard(ref)
            if not was and in_swing(ref, self.stand):   # opened with the player in its swing: it stops against him
                self.held.add(ref)
            return [start, 'interact: done: door %s: %s (reference %d); at map ri8c361151ce, Interior, cell "Andrano '
                    'Ancestral Tomb", local %s, facing S; waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, '
                    '0 side steps, 0 times round' % ('closed' if was else 'opened', oid, ref, local)]
        if text.startswith('dbg fightallhostiles') and self.foes:
            g['hostile'] = False
            ref, name = self.foes.pop(0)
            return ['dbg fightallhostiles: enemy 1: %s (reference %d, creature), 410 units away' % (name, ref),
                    'dbg fightallhostiles: OK: all enemies down after 21.0 s: 1 enemy, 1 killed, 0 failed: 14 swings, '
                    '8 hits, 6 misses, 60 health dealt, 22 taken, 2 blocked, 1 heals; once']
        return super().command(text, n)


class TombWalkTests(unittest.TestCase):
    """Rung 5 with the tomb walked (quests/main/tomb_walk_to_llevule_skull): from the save sharn_errand, the tomb's
    door outside (a teleport), then on foot: through it, two hinged doors opened, the skull reached, the undead fought;
    the skull taken and kept over llevule_skull."""

    SAVED = {'map': 'bmmages', 'journal': SHARN_ERRAND['journal'], 'items': SHARN_ERRAND['items']}
    FIGHTS = (332331, 332329, 376620)   # a fight on the first try of these legs

    def run_tomb(self, hostile=FIGHTS, **kw):
        return TombRun(quest=TOMB, total=TOMB_STEPS, saved=self.SAVED, talks=((None, -1, []),), hostile=hostile,
                       **kw).log()

    assertFails = LadderTests.assertFails

    def test_a_kit_that_leaves_the_normal_weapon_readied_fails_before_the_tomb(self):
        # the r3 run: the iron battle axe readied, which the ancestor ghost resists; the r4 run: Fireblade, a short blade
        # Hors has at 5, missed 398 swings at a chance of -10; the kit must ready the silver war axe (Axe, a major skill)
        kit = script_lines(ROOT / 'tests/macros/quests/main/seg_tomb_kit.awdbg')
        texts = [t for _, t in kit]
        self.assertLess(texts.index('player->additem "silver war axe" 1'), texts.index('player->equip "silver war axe"'))
        self.assertLess(texts.index('player->equip "silver war axe"'), texts.index('dbg ready weapon'))
        self.assertEqual(texts[texts.index('dbg ready weapon') + 1], 'waitfor line "(silver war axe)" timeout 30')
        self.assertNotIn('player->equip fireblade', texts)
        self.assertIn('assert item fireblade = 1', texts)   # Sharn's gift stays carried
        for kept, game in (('iron battle axe', {'right': 'iron battle axe'}), ('fireblade', {'right': 'fireblade'})):
            lines = self.run_tomb(change={('player->equip "silver war axe"', 1): {
                'out': ['player->equip: silver war axe not equipped (no such item, or not carried).'], 'game': game}})
            v, line = judge(lines)
            self.assertTrue(line.startswith('QUEST RESULT FAIL (stage tombkit, outside the ladder): step failed: waitfor '
                                            'line "(silver war axe)"'), (kept, line))

    def test_the_walk_starts_from_the_errand_save_and_marks_its_stages(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(TOMB)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sharn_errand', 'from': ERRAND})
        self.assertEqual(e['header']['saves'], ['llevule_skull'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (TOMB + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[TOMB]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), TOMB_STEPS)
        legs = [int(re.search(r'leg (\d+) of 5', t).group(1)) for _, t in steps if t.startswith('echo ladder tombroad:')]
        self.assertEqual(legs, [1, 2, 3, 4, 5])
        # the same skull, take and kept stages as the rung's other entry
        self.assertEqual(ql.QUESTS[TOMB]['stages'][3:],
                         ql.QUESTS['quests/main/from_sharn_errand_to_llevule_skull']['stages'][2:])
        # leg 2 walks straight: the cell outside has no path grid, where a path walk gives way to the teleport
        self.assertIn('dbg interact ref 148757 auto', [t for _, t in steps])
        # the walks inside fight back while they go: stopped, the attackers fought, walked on
        for ref in (332331, 332329, 376620):
            at = [i for i, (_, t) in enumerate(steps) if t == 'dbg goto ref %d walk path' % ref]
            self.assertEqual(len(at), 2, ref)
            self.assertEqual([t for _, t in steps[at[0] + 1:at[1] + 1]],
                             ['until line ": nothing runs" tries 90', 'sleep 2', 'if hostile', 'dbg goto stop',
                              'dbg fightallhostiles once', 'waitfor line "killed, " timeout 300',
                              'dbg goto ref %d walk path' % ref])

    def test_the_walk_passes_with_the_undead_fought(self):
        v, line = judge(self.run_tomb())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 5 legs, 4 without a teleport; debug '
                               'interventions: tombkit', '\n'.join(v.lines()))
        road = [d for s, r, ok, d in v.report if s == 'tombroad' and ok]
        self.assertTrue(road and road[0].endswith('fought on the walk: Skeleton Archer (reference 441380), Bonewalker '
                                                  '(reference 331123), Skeleton (reference 452515)'), road)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['reached', 'door used', 'door opened', 'door opened',
                                                            'reached'])

    def test_a_door_found_open_is_opened_again(self):
        # the first use closes a door that stood open; the loop uses it again and the leg ends opened
        v, line = judge(self.run_tomb(open_doors=(332329,)))
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertEqual(v.legs[3]['tries'], 3)     # the walk, then two uses (dbg goto status and stop not counted)

    def test_a_walk_attacked_on_the_way_is_stopped_fought_and_walked_on(self):
        v, line = judge(self.run_tomb(hostile=(), attacked=(332331, 332329, 376620)))
        self.assertTrue(line.startswith('QUEST RESULT PASS: rungs 0 to 9 held; the road 5 legs, 4 without a '
                                        'teleport'), '\n'.join(v.lines()))
        self.assertEqual([lg['fights'] for lg in v.legs][2:], [1, 1, 1])
        self.assertEqual([lg['outcome'] for lg in v.legs], ['reached', 'door used', 'door opened', 'door opened',
                                                            'reached'])
        lines = self.run_tomb(hostile=(), attacked=(332331, 332329, 376620))
        stops = [x for x in lines if x.startswith('goto: done: failed: interrupted: stopped by dbg goto stop')]
        self.assertEqual(len(stops), 3)
        # a walk that never ends (dbg goto status never says nothing runs): its loop's 90 tries run out in the leg
        busy = {'out': ['goto: walking, in_velothismall_ndoor_01 (door, reference 332331), 4 s since it started']}
        self.assertFails(self.run_tomb(change={('dbg goto status', k): busy for k in range(1, 91)}), 2, 'tombroad',
                         'leg 3 of 5', 'until line ": nothing runs" tries 90')

    def test_the_walk_fails_without_a_fight_or_with_a_teleport_inside(self):
        v = self.assertFails(self.run_tomb(hostile=()), 2, 'tombroad', 'none of the place\'s 8 foes fought')
        # an undead that is not the tomb's own (a creature of another place) does not count
        self.assertFails(self.run_tomb(foes=[(9001, 'Cliff Racer')] * 3), 2, 'tombroad', 'none of the place')
        # leg 4's door reached by a teleport: the walk is not played there
        made = TombRun(quest=TOMB, total=TOMB_STEPS, saved=self.SAVED, talks=((None, -1, []),), hostile=self.FIGHTS)
        made.room = 1   # past the first door
        made.command('dbg view walk 634 1236', 1)
        made.command('dbg aim 270 0', 1)
        out = made.command('dbg interact ref 332329 auto path', 1)
        out = [x.replace('waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round',
                         'teleport-assisted; route teleport fallback (not in the scene in play)') for x in out]
        self.assertFails(self.run_tomb(change={('dbg interact ref 332329 auto path', 1): {'out': out}}), 2,
                         'tombroad', 'leg 4 teleported where the walk is played (legs 2 to 5)')
        self.assertIsNotNone(v)

    def test_a_door_that_never_opens_fails_its_leg(self):
        # the door's use changes nothing (not a hinged door in this build): six tries, then the road's rung fails
        nothing = {'out': ['interact: done: failed: nothing happened: in_velothismall_ndoor_01 (reference 332331); '
                           'at map ri8c361151ce, Interior, cell "Andrano Ancestral Tomb", local 1088 5636 13760, '
                           'facing S; waypoint-assisted; route grid']}
        self.assertFails(self.run_tomb(change={('dbg interact ref 332331 auto path', k): nothing for k in range(1, 7)}),
                         2, 'tombroad', 'leg 3 of 5')

    def test_each_door_is_used_from_in_front_of_its_leaf_facing_it(self):
        # DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74: before each use the player walks to a point in front of the leaf and
        # faces it level; the walk stops within 12 units of that point, so from the r5 spot beside leg 4's doorway
        # (map local 678 1243) it still ends in front of the leaf
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (TOMB + '.awdbg'))]
        for ref, came_from in ((332331, (253, 1417)), (332329, (678, 1243))):
            use = steps.index('dbg interact ref %d auto path' % ref)
            walk, reached, aim = steps[use - 3:use]
            m = re.match(r'^dbg view walk (-?\d+) (-?\d+)$', walk)
            self.assertTrue(m, (ref, walk))
            self.assertEqual((reached, aim), ('waitfor line "Walk to: reached." timeout 30', 'dbg aim 270 0'))
            lo, hi, face = TOMB_LEAVES[ref]
            x, y = int(m.group(1)), int(m.group(2))
            self.assertTrue(lo < x < hi and 0 < y - face <= 40, (ref, x, y))
            dx, dy = came_from[0] - x, came_from[1] - y
            far = (dx * dx + dy * dy) ** 0.5
            stop = (x + 12 * dx / far, y + 12 * dy / far) if far > 12 else came_from
            self.assertTrue(lo < stop[0] < hi and 0 < stop[1] - face <= 40, (ref, stop))

    def test_a_use_from_beside_the_doorway_is_refused_and_fails_the_leg(self):
        # r5: the walk ended inside 332329's hinge square but beside its doorway; the use's aim points missed the leaf
        # six times, so leg 4 fails with the refusal, never a pass
        lines = self.run_tomb(walk_ends={(634, 1236): (678, 1243)})
        self.assertEqual(sum(1 for x in lines if x == TOMB_REFUSED), 6)
        self.assertFails(lines, 2, 'tombroad', 'leg 4 of 5', 'until line "interact: done: door opened" tries 6')

    def test_each_door_is_left_out_of_its_swing_before_the_route_goes_on(self):
        # r6: leg 3's use left the player in the swing of 332331's leaf (map local 247 1430); the leaf stopped across
        # the doorway and leg 4's walk on the grid stopped at it. After each use the player walks out of the swing, to
        # a point on the route's grid on the side it comes from, and waits while the leaf turns on (a second at most)
        route = {332331: ((201.2, 1440.2), (258.0, 1438.2)),   # the grid's link from point 49 to point 50
                 332329: ((482.2, 1252.2), (640.2, 1253.2))}   # and from point 34 to point 33 (Morrowind.esm / 4)
        used_from = {332331: ((256, 1426), (247, 1430), (253, 1417)),   # the stand, r6's and r5's place of the use
                     332329: ((634, 1236), (636, 1242), (678, 1243))}   # the stand, its stop from point 33, r5's
        self.assertTrue(in_swing(332331, (247, 1430)) and in_swing(332331, (253, 1417)))
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (TOMB + '.awdbg'))]
        for ref in TOMB_HINGES:
            use = steps.index('dbg interact ref %d auto path' % ref)
            end = steps.index('end', use)
            walk, reached, wait = steps[end + 1:end + 4]
            m = re.match(r'^dbg view walk (-?\d+) (-?\d+)$', walk)
            self.assertTrue(m, (ref, walk))
            self.assertEqual((reached, wait), ('waitfor line "Walk to: reached." timeout 30', 'sleep 2'))
            goal = (int(m.group(1)), int(m.group(2)))
            self.assertEqual(tomb_side(goal), list(TOMB_HINGES).index(ref))
            (ax, ay), (bx, by) = route[ref]
            t = max(0.0, min(1.0, ((goal[0] - ax) * (bx - ax) + (goal[1] - ay) * (by - ay)) /
                             ((bx - ax) ** 2 + (by - ay) ** 2)))
            self.assertLess(math.hypot(goal[0] - ax - t * (bx - ax), goal[1] - ay - t * (by - ay)), 2, (ref, goal))
            for start in used_from[ref]:   # the walk stops 12 short of its point, on the line from where it starts
                far = math.hypot(start[0] - goal[0], start[1] - goal[1])
                stop = (goal[0] + 12 * (start[0] - goal[0]) / far, goal[1] + 12 * (start[1] - goal[1]) / far)
                self.assertFalse(in_swing(ref, stop), (ref, start, stop))
                self.assertGreater(stop[1] - TOMB_PLAYER[1], TOMB_HINGES[ref][1], (ref, start, stop))

    def test_a_player_left_in_the_swing_holds_the_door_and_fails_the_next_leg(self):
        # r6: the walk out of the swing ending where leg 3's use stood (map local 247 1430): the leaf stays across the
        # doorway, leg 4's walk on the grid stops at it, and the walk to the next door's leaf never arrives
        lines = self.run_tomb(walk_ends={(201, 1440): (247, 1430)})
        self.assertIn(TOMB_BLOCKED[1], lines)
        self.assertFails(lines, 2, 'tombroad', 'leg 4 of 5', 'waitfor line "Walk to: reached." timeout 30')
        # the same at the second door: leg 5's walk on the grid is blocked and its last steps teleport, never a pass
        lines = self.run_tomb(walk_ends={(560, 1253): (636, 1242)})
        self.assertFails(lines, 2, 'tombroad', 'leg 5 teleported where the walk is played')


MILO = 'quests/main/from_vivec_informants_to_mehra_milo'
MILO_STEPS = 101     # tools/macro_library.py expands it to that many steps (each until's body once)
MILO_REF = 294923


class MiloRun(MadeRun):
    """MadeRun in the Library of Vivec with Mehra Milo (Morrowind.esm, MehraMiloScript): her first greeting (Journal 10,
    AiTravel, Goodbye), her walk to the back of the library done after WALK more uses (her greeting meanwhile changes
    nothing), her greeting then (Journal 20, addtopic "Progress of Truth"), and her two topics. A greeting's lines come
    between the use's start line and its done line, as the game prints them (the greeting runs as the window opens)."""

    TOPICS = {'topic:progress_of_truth': ('Progress of Truth', 4601, 30, 'Mehra Milo told me of Progress of Truth.'),
              'topic:nerevarine_cult': ('Nerevarine cult', 4602, 50, 'Mehra Milo told me of the Nerevarine cult.')}
    START = ('interact: start: person mehra milo, reference %d, base game, map vpi011 (Interior) at -3 489 -94; '
             'by auto, over the path grid' % MILO_REF)
    DONE = ('interact: done: dialogue opened: mehra milo (with Mehra Milo, reference %d, disposition 50, was 50); at map '
            'vpi011, Interior, cell "Vivec, Library of Vivec", local unknown, facing E; full gameplay; route '
            'straight' % MILO_REF)

    def __init__(self, walk=1, **kw):
        super().__init__(**kw)
        self.walk = walk

    @staticmethod
    def journal(index, text):
        return ['Event: Journal notice (text: Your journal has been updated., shown)',
                'Event: Journal updated (id: A1_10_MehraMilo, index %d)' % index,
                'Event: Journal entry (id: A1_10_MehraMilo, index %d, text: %s)' % (index, text)]

    def command(self, text, n):
        g = self.game
        if text == 'dbg levelup':
            return ['Level 3, level progress 2/10']
        if text == 'dbg interact ref %d auto path' % MILO_REF:
            stage = g['journal'].get('A1_10_MehraMilo', 0)
            if stage == 0:
                said = self.journal(10, 'Mehra Milo asked me to follow her.')
            elif self.walk > 0:
                self.walk -= 1
                said = []
            else:
                said = self.journal(20, 'I found Mehra Milo in the back of the library.') + [
                    'Event: Topic added (id: Progress of Truth)']
            g['screen'], g['speaker'] = 'dialogue', 'Mehra Milo'
            return [self.START] + said + [self.DONE]
        if text.startswith('dbg autodialogue guided '):
            word = text.split(' ', 3)[3]
            if g['screen'] != 'dialogue':
                return ['Autodialogue: REFUSED: no conversation open (talk to someone first, or give id and the '
                        'speaker)']
            out = ['Autodialogue: guided, 1 step: %s' % ql.step_id(word),
                   'Autodialogue: conversation open (Mehra Milo), generation 1']
            if word == 'goodbye':
                g['screen'] = 'game'
                return out + ['Autodialogue step 1/1 button:goodbye: OK: the conversation closed',
                              'Autodialogue: done: OK (1 step, Mehra Milo)']
            topic, entry, index, note = self.TOPICS[word]
            return out + ['Autodialogue step 1/1 %s: OK: topic "%s", INFO entry %d, generation 2' % (
                ql.step_id(word), topic, entry), 'Autodialogue: done: OK (1 step, Mehra Milo)'] + self.journal(index, note)
        return super().command(text, n)


class MiloTests(unittest.TestCase):
    """Rung 9 as a waypoint entry (quests/main/from_vivec_informants_to_mehra_milo): from the save vivec_informants,
    Mehra Milo in the Library of Vivec, her two greetings (greeting stages: no topic, the journal index set as the
    window opens), Progress of Truth and the Nerevarine cult, kept over mehra_milo."""

    SAVED = {'map': 'bmcaius', 'journal': dict(InformantsTests.SAVED['journal'], A1_V_VivecInformants=1),
             'items': dict(InformantsTests.SAVED['items'], bk_a1_v_vivecinformants=1, gold_001=487)}

    def run_milo(self, **kw):
        return MiloRun(quest=MILO, total=MILO_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_informants_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(MILO)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'vivec_informants', 'from': INFORMANTS})
        self.assertEqual(e['header']['saves'], ['mehra_milo'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (MILO + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[MILO]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), MILO_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_informants.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_vivec_informants.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        self.assertEqual([t.split()[1] for _, t in steps if t.startswith('on ')],
                         ['death', 'arrest', 'messagebox', 'levelup'])

    def test_the_rung_passes_with_both_greetings_read(self):
        v, line = judge(self.run_milo())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 1 legs, 0 without a teleport',
                         '\n'.join(v.lines()))
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage in ('milo', 'backroom'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        greet = [d for s, r, ok, d in v.report if (s, r) == ('backroom', 5)]
        self.assertTrue(greet[0].startswith('Event: Journal updated (id: A1_10_MehraMilo, index 20), set as the window '
                                            'opened'), greet)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:progress of truth: topic "Progress of Truth", INFO entry 4601',
            'topic:nerevarine cult: topic "Nerevarine cult", INFO entry 4602'])
        self.assertEqual(v.legs[0]['kind'], 'teleport-assisted')

    def test_her_walk_may_take_several_uses(self):
        lines = self.run_milo(walk=4)
        v, line = judge(lines)
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertEqual(sum(1 for x in lines if x == MiloRun.START), 6)   # the first greeting, then 5 in the back room

    def test_a_walk_that_never_ends_fails_the_second_greeting(self):
        # her AiTravel never done (travelDone stays 0): the follow-me greeting every time, the loop ends after its tries
        v = self.assertFails(self.run_milo(walk=99), 5, 'backroom', 'no A1_10_MehraMilo index 20 set by the greeting')
        self.assertIn('until journal A1_10_MehraMilo >= 20 tries 12: not true after 12 tries', v.result_line())

    def test_a_journal_index_not_set_by_the_greeting_fails_rung_5(self):
        # the first use's window opens without the greeting's journal (another greeting picked)
        self.assertFails(self.run_milo(change={('dbg interact ref %d auto path' % MILO_REF, 1): {
            'out': [MiloRun.START, MiloRun.DONE]}}), 5, 'milo', 'no A1_10_MehraMilo index 10 set by the greeting')
        # index 20 printed after the window opened (not the greeting's): the run goes on, rung 5 has no evidence
        late = [MiloRun.START, MiloRun.DONE] + MiloRun.journal(20, 'late')
        self.assertFails(self.run_milo(walk=0, change={('dbg interact ref %d auto path' % MILO_REF, 2): {'out': late}}),
                         5, 'backroom', 'no A1_10_MehraMilo index 20 set by the greeting')

    def test_rungs_of_the_topics_and_the_save(self):
        lines = self.run_milo(change={('dbg autodialogue guided topic:nerevarine_cult', 1): {'out': [
            'Autodialogue: guided, 1 step: topic:nerevarine cult',
            'Autodialogue: conversation open (Mehra Milo), generation 1',
            'Autodialogue step 1/1 topic:nerevarine cult: OK: topic "Nerevarine cult", INFO entry 4603, generation 2',
            'Autodialogue: done: OK (1 step, Mehra Milo)']}})
        self.assertFails(lines, 7, 'milocult', 'waitfor journal A1_10_MehraMilo = 50')
        self.assertFails(self.run_milo(change={('dbg quest A1_10_MehraMilo', 1): {'out': [
            'Mehra Milo (A1_10_MehraMilo): stage 30 now, active; 5 stages']}}),
            9, 'milokept', 'waitfor line "stage 50 now, finished"')
        # the stage kept but not read finished (the expansions' mark missing from the image's journal): rung 9 too
        self.assertFails(self.run_milo(change={('dbg quest A1_10_MehraMilo', 1): {'out': [
            'Mehra Milo (A1_10_MehraMilo): stage 50 now, active; 5 stages']}}),
            9, 'milokept', 'waitfor line "stage 50 now, finished"')


HULEEYA = 'quests/main/from_mehra_milo_to_huleeya'
HULEEYA_STEPS = 199 # tools/macro_library.py expands it to that many steps (each until's body once); 188 walked
                    # door by door, and four seg_door_leg calls with the scene's sleep and load in each try; 199 since
                    # Jobasha's door waits on her journal (FOLLOWER-ARRIVES-IN-PLAYER-WAY-74, the 2026-12-17 fix5 run
                    # ended 199 of 199 steps)
HULEEYA_REF = 217856
CLUB_DOOR = 217865     # the Black Shalk Cornerclub's door to the Foreign Quarter Lower Waistworks
SHOP_DOOR = 216250     # the Lower Waistworks' door to Jobasha's Rare Books
THUGS = {217852: 'urven davor', 217853: 'ethys savil', 217854: 'favel gobor'}
# the walked roads' doors (DBG-PATHFIND-73): reference -> (the map it is used in, the map behind it, that place's words)
ROAD_DOORS = {216689: ('vpi011', 'vpi008', 'Interior, cell "Vivec, Hall of Wisdom"'),
              482647: ('vpi008', 'vivec_city', 'Exterior, cell 4,-12 (Ascadian Isles Region)'),
              186512: ('vivec_city', 'vqi007', 'Interior, cell "Vivec, Foreign Quarter Lower Waistworks"'),
              216242: ('vqi007', 'vqi005', 'Interior, cell "Vivec, Black Shalk Cornerclub"'),
              218155: ('vqi016', 'vqi007', 'Interior, cell "Vivec, Foreign Quarter Lower Waistworks"'),
              216218: ('vqi007', 'vivec_city', 'Exterior, cell 3,-10 (Ascadian Isles Region)'),
              137082: ('vivec_city', 'voi024', 'Interior, cell "Vivec, St. Olms Waistworks"'),
              216482: ('voi024', 'voi008', 'Interior, cell "Vivec, St. Olms Canalworks"'),
              424452: ('voi008', 'voi016', 'Interior, cell "Vivec, St. Olms Underworks"'),
              424780: ('voi016', 'voi008', 'Interior, cell "Vivec, St. Olms Canalworks"'),
              203509: ('voi008', 'voi024', 'Interior, cell "Vivec, St. Olms Waistworks"')}


def road_door(game, text, flown=()):
    """The lines of `dbg interact ref R auto path` for a door R of ROAD_DOORS, else None: walked when the player is in
    the door's map and R is not in FLOWN, else the teleport fallback; the player is then in the map behind it."""
    m = re.match(r'^dbg interact ref (\d+) auto path$', text)
    if not m or int(m.group(1)) not in ROAD_DOORS:
        return None
    ref = int(m.group(1))
    here, there, words = ROAD_DOORS[ref]
    was = game['map']
    walked = was == here and ref not in flown
    how, route = ('waypoint-assisted', 'grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round') \
        if walked else ('teleport-assisted', 'teleport fallback (the walk could not go on)')
    game['map'] = there
    return ['interact: start: door door, reference %d, base game, map %s (%s) at 0 0 0; by auto, over the path grid'
            % (ref, here, 'Exterior' if here == 'vivec_city' else 'Interior'),
            'interact: done: door used: door (reference %d); at map %s, %s, local unknown, facing E; %s; route %s'
            % (ref, there, words, how, route)]


class HuleeyaRun(MadeRun):
    """MadeRun from the Library of Vivec to Huleeya (Morrowind.esm, HuleeyaFollow): her three topics, the travel
    answer (Journal 18, the thugs' StartCombat), the thugs fought (FOUGHT: the references dbg fightallhostiles engages;
    DEAD: the ones read dead after it), the two doors, and at Jobasha's her script (FOLLOWS: she came through the door,
    so her script sets 20 there; GREETS: its ForceGreeting opens the window). WALK: the kind of the walks' goto runs.
    FLOWN: the road's doors (references) whose walk the engine could not go on, so auto took the teleport there."""

    TOPICS = {"link:friend's_bookstore": ("friend's bookstore", 7101, 1, 'Huleeya asked me to travel with him.'),
              'link:troublesome_fools': ('troublesome fools', 7102, 2, 'Racist thugs are bothering Huleeya.'),
              'link:travel_together': ('travel together', 7103, None, None),
              'choice:1': ('travel together', 7104, 18, 'Huleeya will follow me to Jobasha\'s Rare Books.'),
              'link:nerevarine_cult': ('Nerevarine cult', 7105, 50, 'Huleeya told me of the Nerevarine cult.')}
    MAPS = {'library': 'vpi011', 'club': 'vqi005', 'works': 'vqi007', 'shop': 'vqi016'}
    CELLS = {'vqi005': 'Vivec, Black Shalk Cornerclub', 'vqi007': 'Vivec, Foreign Quarter Lower Waistworks',
             'vqi016': 'Vivec, Jobasha\'s Rare Books'}

    def __init__(self, follows=True, greets=True, fought=tuple(THUGS), dead=tuple(THUGS), walk='waypoint-assisted',
                 flown=(), **kw):
        super().__init__(**kw)
        self.follows, self.greets, self.fought, self.dead, self.walk = follows, greets, fought, set(), walk
        self.flown = set(flown)
        self.will_die = set(dead)

    @staticmethod
    def journal(index, text):
        return ['Event: Journal notice (text: Your journal has been updated., shown)',
                'Event: Journal updated (id: A1_7HuleeyaInformant, index %d)' % index,
                'Event: Journal entry (id: A1_7HuleeyaInformant, index %d, text: %s)' % (index, text)]

    def at(self, m):
        return 'at map %s, Interior, cell "%s", local unknown, facing E' % (m, self.CELLS[m])

    def command(self, text, n):
        g = self.game
        if text == 'dbg levelup':
            return ['Level 3, level progress 5/10']
        door = road_door(g, text, self.flown)
        if door:
            return door
        if text == 'dbg goto ref %d auto path' % HULEEYA_REF:
            walked = g['map'] == self.MAPS['club']
            g['map'] = self.MAPS['club']
            return ['goto: start: person huleeya, reference %d, base game, map vqi005 (Interior) at 172 -86 -12; '
                    'by auto, over the path grid' % HULEEYA_REF,
                    'goto: done: reached: huleeya faced, 40 from the eye (use reach 48); %s; %s' % (
                        self.at(g['map']), 'waypoint-assisted; route grid, 5 of 5 points walked, 0 seams, 0 side '
                        'steps, 0 times round' if walked else 'teleport-assisted; route teleport fallback (the '
                        'target is in map vqi005)')]
        if text == 'dbg interact ref %d auto path' % HULEEYA_REF:
            g['screen'], g['speaker'] = 'dialogue', 'Huleeya'
            return ['interact: start: person huleeya, reference %d, base game, map vqi005 (Interior) at 172 -86 '
                    '-12; by auto, over the path grid' % HULEEYA_REF,
                    'interact: done: dialogue opened: huleeya (with Huleeya, reference %d, disposition 40, was 40); %s; '
                    'full gameplay; route straight' % (HULEEYA_REF, self.at(g['map']))]
        m = re.match(r'^dbg (goto|interact) ref (\d+) walk path$', text)
        if m and int(m.group(2)) in (CLUB_DOOR, SHOP_DOOR):
            verb, ref = m.group(1), int(m.group(2))
            route = 'grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round'
            start = '%s: start: door door, reference %d, base game, map %s (Interior) at 0 0 0; by walk, over the ' \
                    'path grid' % (verb, ref, g['map'])
            if verb == 'goto':
                return [start, 'goto: done: reached: door faced, 40 from the eye (use reach 48); %s; %s; route %s' % (
                    self.at(g['map']), self.walk, route)]
            g['map'] = self.MAPS['works'] if ref == CLUB_DOOR else self.MAPS['shop']
            out = [start, 'interact: done: door used: door (reference %d); %s; %s; route %s' % (
                ref, self.at(g['map']), self.walk, route)]
            if ref == SHOP_DOOR and self.follows:     # HuleeyaFollow, run in the shop: Journal 20, ForceGreeting
                out += self.journal(20, 'Huleeya has followed me to Jobasha\'s Rare Books.')
                if self.greets:
                    g['screen'], g['speaker'] = 'dialogue', 'Huleeya'
            return out
        if text.startswith('dbg autodialogue guided '):
            word = text.split(' ', 3)[3]
            if g['screen'] != 'dialogue':
                return ['Autodialogue: REFUSED: no conversation open (talk to someone first, or give id and the '
                        'speaker)']
            out = ['Autodialogue: guided, 1 step: %s' % ql.step_id(word),
                   'Autodialogue: conversation open (Huleeya), generation 1']
            if word == 'goodbye':
                g['screen'] = 'game'
                return out + ['Autodialogue step 1/1 button:goodbye: OK: the conversation closed',
                              'Autodialogue: done: OK (1 step, Huleeya)']
            topic, entry, index, note = self.TOPICS[word]
            out += ['Autodialogue step 1/1 %s: OK: topic "%s", INFO entry %d, generation 2' % (
                ql.step_id(word), topic, entry), 'Autodialogue: done: OK (1 step, Huleeya)']
            if index is not None:
                out += self.journal(index, note)
            if word == 'choice:1':     # the thugs' ModFight 40 and StartCombat Player
                g['hostile'] = True
            if word == 'link:nerevarine_cult':
                out.append('Event: Item added (id: bk_a1_7_huleeyainformant, count 1, now 1)')
            return out
        if text == 'dbg fightallhostiles once':
            g['hostile'] = False
            self.dead |= self.will_die
            out = ['dbg fightallhostiles: enemy %d: %s (reference %d, npc), 120 units away' % (i, THUGS[r], r)
                   for i, r in enumerate(self.fought, 1)]
            return out + ['dbg fightallhostiles: OK: all enemies down after 31.0 s: %d enemies, %d killed, 0 failed: 21 '
                          'swings, 14 hits, 7 misses, 160 health dealt, 22 taken, 3 blocked, 0 heals; once'
                          % (len(self.fought), len(self.fought))]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        if c.startswith('dead '):
            who = c[5:].strip('"')
            ok = any(THUGS[r] == who for r in self.dead)
            return ok, '%s: %s' % (who, 'dead (dead count 1)' if ok else 'alive (dead count 0)')
        return super().condition(cond, out)


class HuleeyaTests(unittest.TestCase):
    """Rung 10 as a waypoint entry (quests/main/from_mehra_milo_to_huleeya): from the save mehra_milo, Huleeya in the
    Black Shalk Cornerclub, her three topics, the thugs fought (a fight stage, outside the ladder, played), the walk to
    Jobasha's Rare Books with her following, her script's index 20 there (an arrive stage), the Nerevarine cult, kept
    over huleeya."""

    SAVED = {'map': 'vpi011', 'journal': dict(MiloTests.SAVED['journal'], A1_10_MehraMilo=50),
             'items': dict(MiloTests.SAVED['items'])}

    def run_huleeya(self, **kw):
        return HuleeyaRun(quest=HULEEYA, total=HULEEYA_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_milo_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(HULEEYA)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'mehra_milo', 'from': MILO})
        self.assertEqual(e['header']['saves'], ['huleeya'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (HULEEYA + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[HULEEYA]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), HULEEYA_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_mehra.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_mehra_milo.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        self.assertEqual([t.split()[1] for _, t in steps if t.startswith('on ')],
                         ['death', 'arrest', 'messagebox', 'levelup'])
        # the walk with the follower never takes the teleport: it would leave her behind
        walks = [t for _, t in steps if re.match(r'^dbg (goto|interact) ref (%d|%d) ' % (CLUB_DOOR, SHOP_DOOR), t)]
        self.assertTrue(walks and all(t.endswith(' walk path') for t in walks), walks)
        # the thugs of the fight stage are the master's references, each read dead by the macro
        self.assertEqual(ql.QUESTS[HULEEYA]['stages'][5]['foes'], THUGS)
        for name in THUGS.values():
            self.assertIn('waitfor dead "%s" timeout 30' % name, [t for _, t in steps])

    def test_the_rung_passes_with_the_thugs_fought_and_huleeya_followed(self):
        v, line = judge(self.run_huleeya())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 7 legs, 7 without a teleport; fights '
                               'played: thugs (3 of 3 foes fought)', '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 3, 6, 7, 8):
            self.assertIn(('arrival', rung), rungs)
        for stage in ('huleeya', 'fools', 'travel', 'cult'):
            for rung in range(3, 9):
                self.assertIn((stage, rung), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            "link:friend's bookstore: topic \"friend's bookstore\", INFO entry 7101",
            'link:troublesome fools: topic "troublesome fools", INFO entry 7102',
            'link:travel together: topic "travel together", INFO entry 7103',
            'choice:1: topic "travel together", INFO entry 7104',
            'link:nerevarine cult: topic "Nerevarine cult", INFO entry 7105'])
        self.assertEqual([lg['kind'] for lg in v.legs], ['waypoint-assisted'] * 7)
        script = [d for s, r, ok, d in v.report if (s, r) == ('arrival', 6)][0]
        self.assertIn('Event: Journal updated (id: A1_7HuleeyaInformant, index 20), set after the door by huleeya\'s '
                      'script', script)
        self.assertEqual(v.as_json()['fights'], [{'stage': 'thugs', 'fought': 3, 'foes': 3}])

    def test_huleeya_left_behind_fails_her_script_rung(self):
        # she did not come through Jobasha's door: her script never runs in the shop, no index 20
        self.assertFails(self.run_huleeya(follows=False), 6, 'arrival', 'waitfor journal A1_7HuleeyaInformant = 20',
                         'did huleeya come through the door?')

    def test_no_window_from_her_greeting_fails_rung_3_after_the_journal(self):
        v = self.assertFails(self.run_huleeya(greets=False), 3, 'arrival', 'waitfor screen dialogue',
                             'no window from the follower\'s ForceGreeting')
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertTrue({('arrival', 6), ('arrival', 7), ('arrival', 8)} <= rungs, rungs)

    def test_a_fight_that_never_met_the_thugs_fails_the_fight_stage(self):
        v, line = judge(self.run_huleeya(fought=()))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage thugs, outside the ladder): none of the 3 foes '
                                        'fought (urven davor 217852, ethys savil 217853, favel gobor 217854)'),
                        '\n'.join(v.lines()))

    def test_a_thug_left_alive_fails_the_fight_stage(self):
        v, line = judge(self.run_huleeya(dead=(217852, 217854)))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage thugs, outside the ladder): step failed: waitfor '
                                        'dead "ethys savil" timeout 30'), '\n'.join(v.lines()))

    def test_the_cornerclub_road_is_walked_door_by_door(self):
        # the macro's legs from the Library: each door used from the map before it, the map behind it waited for
        steps = chain_lines(ROOT / 'tests' / 'macros' / (HULEEYA + '.awdbg'))
        texts = [x for _, x in steps]
        texts = texts[:[i for i, x in enumerate(texts) if x.startswith('echo ladder huleeya:')][0]]
        uses = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        self.assertEqual(uses, [
            'dbg interact ref 216689 auto path', 'waitfor map vpi008 timeout 300',
            'dbg interact ref 482647 auto path', 'waitfor map vivec_city timeout 300',
            'dbg interact ref 186512 auto path', 'waitfor map vqi007 timeout 300',
            'dbg interact ref 216242 auto path', 'waitfor map vqi005 timeout 300',
            'dbg goto ref %d auto path' % HULEEYA_REF])
        self.assertEqual([ql.room_map(c) for c in ('Vivec, Foreign Quarter Lower Waistworks',
                                                   'Vivec, Black Shalk Cornerclub')], ['vqi007', 'vqi005'])

    def test_a_teleported_cornerclub_leg_fails_the_road(self):
        # the walk could not go on at the Lower Waistworks' door: auto took the teleport, the road fails at rung 2
        self.assertFails(self.run_huleeya(flown=(186512,)), 2, 'cornerclub',
                         'leg 3 teleported where the walk is played (legs 1 to 5)')

    def test_an_escort_walk_that_teleported_fails_the_road(self):
        self.assertFails(self.run_huleeya(walk='teleport-assisted'), 2, 'escort',
                         'legs 1, 2 teleported where the walk is played (legs 1 to 2)')

    @staticmethod
    def late_door(tries=1, through=True):
        """The club door's use whose watch ended before its load started (INTERACT-DOOR-WINDOW-LONG-FRAME-74: one
        frame of 4.3 s in the frame of the use, on a 64 MB replay): its done line says nothing happened, at the club;
        THROUGH: the door's load came after it all the same."""
        line = ('interact: done: failed: nothing happened: door no window, other scene, item, mover or door changed in '
                '4 s after the use (the game\'s time: 2 frames, each at most 0.1 s of it; 4.4 s by the clock); at map '
                'vqi005, Interior, cell "Vivec, Black Shalk Cornerclub", local unknown, facing E; waypoint-assisted; '
                'route grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round')
        start = ('interact: start: door door, reference %d, base game, map vqi005 (Interior) at 0 0 0; by walk, over '
                 'the path grid' % CLUB_DOOR)
        return {('dbg interact ref %d walk path' % CLUB_DOOR, n): {
            'out': [start, line], 'game': {'map': 'vqi007' if through else 'vqi005'}} for n in range(1, tries + 1)}

    def test_a_door_whose_load_came_after_its_use_ends_the_leg_by_the_scene(self):
        # the leg ends at the Lower Waistworks: the door is used once, never again from the other side, and the road
        # counts it as used, seen by the scene; on the done line alone the macro tried the door four times more
        lines = self.run_huleeya(change=self.late_door())
        v, line = judge(lines)
        # the road walked door by door (five legs to the club, two of the escort; v0.0.74-questchart 945467db8)
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 7 legs, 7 without a teleport; fights '
                               'played: thugs (3 of 3 foes fought)', '\n'.join(v.lines()))
        self.assertEqual(sum(1 for x in lines if x.startswith('interact: start: door door, reference %d' % CLUB_DOOR)),
                         1)
        club = [lg for lg in v.legs if 'reference %d' % CLUB_DOOR in lg['what']]
        self.assertEqual([(lg['outcome'], lg['tries']) for lg in club], [('door used', 2)])   # its walk and its use
        self.assertTrue(club[0]['scene'].startswith('waitfor map vqi007 timeout 300'), club[0]['scene'])
        road = [d for s, r, ok, d in v.report if (s, r) == ('escort', 2) and ok][0]
        self.assertIn('leg 1: the door used, seen by the scene after its use said nothing happened (waitfor map '
                      'vqi007 timeout 300', road)
        # a door used on its done line is not marked
        v, line = judge(self.run_huleeya())
        self.assertEqual([lg['scene'] for lg in v.legs], [''] * 7)

    def test_a_door_that_truly_did_nothing_still_fails_the_road(self):
        # the scene never changed: four tries, then the until's end fails naming the map, and no leg is called used
        lines = self.run_huleeya(change=self.late_door(tries=4, through=False))
        v = self.assertFails(lines, 2, 'escort', 'until map vqi007 tries 4: not true after 4 tries: map vqi005')
        club = [lg for lg in v.legs if 'reference %d' % CLUB_DOOR in lg['what']]
        self.assertEqual([(lg['outcome'], lg['scene']) for lg in club], [('failed: nothing happened', '')])

    def test_jobashas_door_whose_load_came_after_its_use_is_judged_by_the_scene(self):
        # the arrival's single use: its done line says nothing happened in the Lower Waistworks, the shop loaded after
        # it and her script ran there; the arrival's rung 2 counts the door used, seen by the shop's map
        start = ('interact: start: door door, reference %d, base game, map vqi007 (Interior) at 0 0 0; by walk, over '
                 'the path grid' % SHOP_DOOR)
        late = ('interact: done: failed: nothing happened: door no window, other scene, item, mover or door changed in '
                '4 s after the use (the game\'s time: 2 frames, each at most 0.1 s of it; 4.4 s by the clock); at map '
                'vqi007, Interior, cell "Vivec, Foreign Quarter Lower Waistworks", local unknown, facing E; '
                'waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round')
        key = ('dbg interact ref %d walk path' % SHOP_DOOR, 1)
        lines = self.run_huleeya(change={key: {
            'out': [start, late] + HuleeyaRun.journal(20, 'Huleeya has followed me to Jobasha\'s Rare Books.'),
            'game': {'map': 'vqi016', 'screen': 'dialogue', 'speaker': 'Huleeya'}}})
        v, line = judge(lines)
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 7 legs, 7 without a teleport; fights '
                               'played: thugs (3 of 3 foes fought)', '\n'.join(v.lines()))
        door = [d for s, r, ok, d in v.report if (s, r) == ('arrival', 2) and ok][0]
        # her greeting is open as the shop loads, so no map step completes there (the engine's map and loaded need the
        # game in play): the index her script sets only in the shop, after the use, is the room seen
        self.assertTrue(door.startswith(late + '; the door used, seen by the scene after its use said nothing happened '
                                        '(waitfor journal A1_7HuleeyaInformant = 20 timeout 300')
                        and door.endswith('(journal A1_7HuleeyaInformant: stage 20), set by huleeya\'s script only in '
                                          'that room)'), door)
        # the door truly did nothing: the shop never came and her script never ran, rung 2 names the use
        lines = self.run_huleeya(change={key: {'out': [start, late], 'game': {'map': 'vqi007'}}})
        self.assertFails(lines, 2, 'arrival', 'nothing happened', 'Lower Waistworks')
        # the engine's order (seen in play 2026-12-17, fix5): her script sets 20 and opens her greeting while the use is
        # watched, so the journal lines come before the door's done line, which names the dialogue opened
        seen = ('interact: done: door used: in_velothismall_ndoor_01 (807 of 954) (reference %d); also dialogue opened, '
                'notice: Your journal has been updated.; at map vqi016, Interior, cell "Vivec, Jobasha\'s Rare Books", '
                'local 16 -8 -23, facing W 270 P:0; full gameplay; route straight (the target nearer than the path '
                'grid)' % SHOP_DOOR)
        lines = self.run_huleeya(change={key: {
            'out': [start] + HuleeyaRun.journal(20, 'Huleeya has followed me to Jobasha\'s Rare Books.') + [seen],
            'game': {'map': 'vqi016', 'screen': 'dialogue', 'speaker': 'Huleeya'}}})
        v, line = judge(lines)
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 7 legs, 7 without a teleport; fights '
                               'played: thugs (3 of 3 foes fought)', '\n'.join(v.lines()))
        # the door used but she did not come through it: her script never ran in the shop, rung 6 says so
        used = ('interact: done: door used: door (reference %d); at map vqi016, Interior, cell "Vivec, Jobasha\'s Rare '
                'Books", local unknown, facing E; waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, 0 side '
                'steps, 0 times round' % SHOP_DOOR)
        lines = self.run_huleeya(change={key: {'out': [start, used], 'game': {'map': 'vqi016'}}})
        self.assertFails(lines, 6, 'arrival', 'stage 18', 'did huleeya come through the door?')

    def test_the_thugs_fight_reads_the_players_place_after_each_fight(self):
        # the blow rule's first check on the next build: the place after each fight, the no-swing lines read
        steps = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_huleeya_thugs.awdbg')]
        fights = [i for i, t in enumerate(steps) if t == 'dbg fightallhostiles once']
        self.assertEqual(len(fights), 2)
        for i in fights:
            self.assertEqual(steps[i + 1:i + 3], ['waitfor line "killed, " timeout 600', 'dbg pos'])
        notes = (ROOT / 'tests/macros/quests/main/seg_huleeya_thugs.awdbg').read_text(encoding='utf-8')
        for words in ('THE FIRST CHECK ON THE NEXT BUILD', 'FIGHTALL-SWINGS-THROUGH-ALLY-74',
                      '"the blow\n# would find NAME (entity N) first"', 'a step aside'):
            self.assertIn(words, notes)

    def test_every_door_leg_of_the_quest_macros_ends_by_its_scene(self):
        # INTERACT-DOOR-WINDOW-LONG-FRAME-74: a door leg's until looks at the map, never at the use's done line alone;
        # each try waits a second of the game's clock and the load after the use's done line
        legs = 0
        for path in sorted((ROOT / 'tests' / 'macros' / 'quests').rglob('*.awdbg')):
            steps = [x for _, x in script_lines(path)]
            self.assertNotIn('until line "interact: done: door used" tries 4', steps, path.name)
            self.assertNotIn('waitfor line "interact: done: door used" timeout 1', steps, path.name)
            for i, x in enumerate(steps):   # a single use of a load door: the same waits, then the room seen
                if x == 'dbg interact ref %d walk path' % SHOP_DOOR:
                    # FOLLOWER-ARRIVES-IN-PLAYER-WAY-74: Huleeya's ForceGreeting opens the window as the shop loads,
                    # so no loaded or map wait can hold there; the index her script sets only in the shop is the
                    # room seen (quest_ladder.arrived_by_script), the map waited for after the Goodbye
                    legs += 1
                    self.assertEqual(steps[i + 1:i + 5], ['waitfor line "interact: done" timeout 300', 'sleep 1',
                                                          'waitfor journal A1_7HuleeyaInformant = 20 timeout 300',
                                                          'waitfor screen dialogue timeout 30'])
                    self.assertIn('waitfor map vqi016 timeout 30', steps[i + 5:], path.name)
            for i, x in enumerate(steps):
                if not x.startswith('until map '):
                    continue
                depth, end = 0, i
                for end in range(i, len(steps)):     # the until's own end: an if inside it opens and ends its own
                    depth += steps[end].startswith(('if ', 'until ')) - (steps[end] == 'end')
                    if not depth:
                        break
                body = steps[i + 1:end]
                use = [k for k, y in enumerate(body) if y.startswith('dbg interact ref ')]
                if not use:
                    continue
                legs += 1
                self.assertEqual(body[use[-1] + 1:], ['waitfor line "interact: done" timeout 600', 'sleep 1',
                                                      'waitfor loaded timeout 300'], path.name)
                self.assertEqual(steps[end + 1:end + 3], ['waitfor loaded timeout 300',
                                                          'waitfor map %s timeout 300' % x.split()[2]], path.name)
        self.assertEqual(legs, 6)   # five until legs (seg_door_leg's among them) and the shop door

    def test_the_travel_answer_without_its_journal_fails_rung_7(self):
        # the answer picked, but not the one that sets 18 (the thugs talked round would give INFO 11390266152058014181)
        lines = self.run_huleeya(change={('dbg autodialogue guided choice:1', 1): {'out': [
            'Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Huleeya), generation 1',
            'Autodialogue step 1/1 choice:1: OK: topic "travel together", INFO entry 7106, generation 2',
            'Autodialogue: done: OK (1 step, Huleeya)']}})
        self.assertFails(lines, 7, 'travel', 'waitfor journal A1_7HuleeyaInformant = 18')


DREAM = 'quests/main/dream_three_from_mehra_milo'
DREAM_STEPS = 128        # tools/macro_library.py expands it to that many steps (each until's body once); five
                         # seg_door_leg calls with the scene's sleep and load in each try
UNDERWORKS_REF = 294918  # Addhiranirr, the St. Olms Underworks (map voi016)


class DreamRun(LevelRun):
    """LevelRun from the save mehra_milo with the main quest's global script Sleepers as
    tests/macros/quests/main/seg_dream_rest.awdbg tells it (Morrowind.esm): dbg rest 8 is refused in the Library of
    Vivec (the window offers only Wait there); elsewhere, in a room of Vivec with A1_10_MehraMilo at 50 or more and
    A1_Dreams below 10, the rest is woken with the third dream (Journal A1_Dreams 10, WakeUpPC, a box with one button,
    Ok), else every hour passes asleep. SLEEPERS False: the script never wakes the sleeper; AGAIN: a box and a WakeUpPC
    on the second rest too (a dream that comes twice); ASSASSIN: the rests, by number, in which Tribunal's dbAttackScript
    places an assassin who attacks (its notice has no buttons); EXTRA: one more WakeUpPC in every rest, from a
    script with no box. FLOWN: the doors (references) whose walk the engine could not go on, so auto took the
    teleport there."""

    VIVEC = ('vpi011', 'voi016')
    NO_SLEEP = ('vpi011',)

    def __init__(self, sleepers=True, again=False, assassin=(), extra=0, flown=(), **kw):
        super().__init__(**kw)
        self.sleepers, self.again, self.assassin, self.extra, self.rests = sleepers, again, set(assassin), extra, 0
        self.flown = set(flown)
        self.game.update(level=3, progress=4)

    def command(self, text, n):
        g = self.game
        door = road_door(g, text, self.flown)
        if door:
            return door
        if text == 'dbg goto ref %d auto path' % UNDERWORKS_REF:
            walked = g['map'] == 'voi016'
            g['map'] = 'voi016'
            return ['goto: start: person addhiranirr, reference %d, base game, map voi016 (Interior) at 0 0 0; by auto, '
                    'over the path grid' % UNDERWORKS_REF,
                    'goto: done: reached: addhiranirr faced, 40 from the eye (use reach 48); at map voi016, Interior, '
                    'cell "Vivec, St. Olms Underworks", local unknown, facing E; %s' % (
                        'waypoint-assisted; route grid, 7 of 7 points walked, 0 seams, 0 side steps, 0 times round'
                        if walked else 'teleport-assisted; route teleport fallback (the target is in map voi016)')]
        if text == 'dbg rest 8':
            if g['map'] in self.NO_SLEEP:
                return ['dbg rest: REFUSED: you may not rest here (the window offers only Wait here: dbg wait waits)']
            self.rests += 1
            j = g['journal']
            dream = self.sleepers and g['map'] in self.VIVEC and j.get('A1_10_MehraMilo', 0) >= 50 and \
                j.get('A1_Dreams', 0) < 10
            box = dream or (self.again and self.rests == 2)
            killer = self.rests in self.assassin
            out = ['dbg rest 8: resting 8 hours from 12 Last Seed 427, 22:00; before: health 80/80, magicka 40/40, '
                   'fatigue 120/200']
            if dream:
                out += ['Event: Journal notice (text: Your journal has been updated., shown)',
                        'Event: Journal updated (id: A1_Dreams, index 10)',
                        'Event: Journal entry (id: A1_Dreams, index 10, text: A dream woke me in the night.)']
            if box:
                g['screen'] = 'messagebox'
            if killer:
                g['hostile'] = True
            woke = box or killer or self.extra
            frames = 1 if woke else 240
            return out + ['dbg rest: after: health 80/80, magicka 40/40, fatigue 160/200; %s; now 12 Last Seed 427, '
                          '%s; %d frame%s, %d of them asleep (GetPCSleep 1)' % (
                              "woken after 1 of 8 hours (a script's WakeUpPC, or the window closed)" if woke else
                              '8 of 8 hours passed', '23:00' if woke else '6:00', frames, '' if woke else 's', frames),
                          'sleep scripts: WakeUpPC %d, placements %d during the hours' % (
                              box + killer + self.extra, killer),
                          'sleep scripts: dbAttackScript rolled %s of 0..99 (1 draw), chance 20 (20 for level band 1, '
                          'less 0 for earlier attacks): %s' % (('10', 'at or under it: the assassin comes') if killer
                                                               else ('53', 'over it: no assassin this sleep')),
                          "dbg rest: OK (kind: full gameplay: the rest window's own code, its clicks skipped)"]
        return super().command(text, n)


class DreamTests(unittest.TestCase):
    """The dream rung as a waypoint entry (quests/main/dream_three_from_mehra_milo): from the save mehra_milo, one leg
    to the St. Olms Underworks, a rest there that the main quest's Sleepers script wakes with the third dream
    (A1_Dreams 1 to 10, its box answered by seg_box_ok), then a second rest there with no dream; the chart's dream3 and
    vivecin checks counted by it."""

    SAVED = {'map': 'vpi011', 'journal': dict(HuleeyaTests.SAVED['journal'], A1_Dreams=1),
             'items': dict(HuleeyaTests.SAVED['items'])}

    def run_dream(self, **kw):
        return DreamRun(quest=DREAM, total=DREAM_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    @staticmethod
    def evidence(v, stage, rung):
        return [d for s, r, ok, d in v.report if (s, r) == (stage, rung) and ok][0]

    def test_the_entry_starts_from_mehra_milo_and_rests_in_a_room_of_vivec(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(DREAM)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'mehra_milo', 'from': MILO})
        steps = chain_lines(ROOT / 'tests' / 'macros' / (DREAM + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', x).group(1) for _, x in steps if x.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[DREAM]['stages']])
        self.assertEqual(sum(1 for _, x in steps if not x.startswith('on ')), DREAM_STEPS)
        self.assertEqual([' '.join(x.split()[1:4]) for _, x in steps if x.startswith('on ')], [
            'death call quests/main/stop_on_event', 'arrest call quests/main/stop_on_event',
            'messagebox call quests/main/seg_box_ok', 'levelup call quests/main/stop_on_event'])
        # the rests where the window offers Rest, never in the Library of Vivec (no sleep there), the journal read
        # before and after each
        self.assertEqual(ql.MAPS['underworks'], 'voi016')
        self.assertEqual([x for _, x in steps if x.startswith(('dbg rest', 'assert map', 'assert journal A1_Dreams'))], [
            'assert map vpi011', 'assert journal A1_Dreams = 1', 'assert map voi016', 'dbg rest 8',
            'assert journal A1_Dreams = 10', 'assert journal A1_Dreams = 10', 'assert map voi016', 'dbg rest 8',
            'assert journal A1_Dreams = 10'])

    def test_the_third_dream_then_a_rest_without_one_pass(self):
        v, line = judge(self.run_dream())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 6 legs, 6 without a teleport',
                         '\n'.join(v.lines()))
        self.assertIn('6 legs: 6 waypoint-assisted', self.evidence(v, 'underworks', 2))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertLessEqual({('dream', r) for r in (0, 1, 2, 6, 7, 8)} | {('nodream', r) for r in (0, 1, 2, 6, 7)},
                             rungs)
        woke = self.evidence(v, 'dream', 6)
        for words in ("woken after 1 of 8 hours (a script's WakeUpPC, or the window closed); sleep scripts: WakeUpPC 1, "
                      'placements 0 during the hours', 'the message box answered by quests/main/seg_box_ok'):
            self.assertIn(words, woke)
        self.assertNotIn('assassin', woke)
        self.assertIn('Event: Journal updated (id: A1_Dreams, index 10)', self.evidence(v, 'dream', 7))
        quiet = self.evidence(v, 'nodream', 6)
        self.assertIn('8 of 8 hours passed; sleep scripts: WakeUpPC 0, placements 0 during the hours; 240 frames '
                      'asleep, no message box', quiet)
        self.assertIn('no journal line for A1_Dreams during the rest', self.evidence(v, 'nodream', 7))

    def test_the_road_is_walked_door_by_door(self):
        # the macro's legs: each door used from the map before it, the map behind it waited for, Addhiranirr last
        steps = chain_lines(ROOT / 'tests' / 'macros' / (DREAM + '.awdbg'))
        uses = [x for _, x in steps if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        self.assertEqual(uses, [
            'dbg interact ref 216689 auto path', 'waitfor map vpi008 timeout 300',
            'dbg interact ref 482647 auto path', 'waitfor map vivec_city timeout 300',
            'dbg interact ref 137082 auto path', 'waitfor map voi024 timeout 300',
            'dbg interact ref 216482 auto path', 'waitfor map voi008 timeout 300',
            'dbg interact ref 424452 auto path', 'waitfor map voi016 timeout 300',
            'dbg goto ref %d auto path' % UNDERWORKS_REF])
        self.assertEqual([ql.room_map(c) for c in ('Vivec, Hall of Wisdom', 'Vivec, St. Olms Waistworks',
                                                   'Vivec, St. Olms Canalworks')], ['vpi008', 'voi024', 'voi008'])

    def test_a_teleported_leg_fails_the_road(self):
        # the walk could not go on at the Waistworks' door: auto took the teleport and the run went on to both rests,
        # while the road fails at rung 2 and names the leg
        lines = self.run_dream(flown=(137082,))
        self.assertFails(lines, 2, 'underworks', 'leg 3 teleported where the walk is played (legs 1 to 6)')
        self.assertEqual(sum(1 for x in lines if x.startswith('dbg rest: OK')), 2)
        self.assertTrue(lines[-1].startswith('dbgscript ') and ' done: completed ' in lines[-1], lines[-1])

    def test_a_rest_the_window_refuses_fails_rung_2(self):
        lines = self.run_dream(change={('dbg rest 8', 1): {'out': [
            'dbg rest: REFUSED: you may not rest here (the window offers only Wait here: dbg wait waits)']}})
        self.assertFails(lines, 2, 'dream', 'dbg rest: REFUSED: you may not rest here')

    def test_a_rest_the_script_did_not_wake_fails_rung_6(self):
        # every hour passed asleep, no box, A1_Dreams still 1
        self.assertFails(self.run_dream(sleepers=False), 6, 'dream',
                         'the rest was not woken by a script: 8 of 8 hours passed')

    def test_a_box_on_the_second_rest_fails_it(self):
        self.assertFails(self.run_dream(again=True), 6, 'nodream', 'a message box over the game during the rest')

    def test_tribunals_assassin_is_no_dream(self):
        # the second rest woken by the assassin alone, placed and fought: still no dream
        v, line = judge(self.run_dream(assassin=(2,)))
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        self.assertIn("woken by Tribunal's assassin only: sleep scripts: dbAttackScript rolled 10 of 0..99",
                      self.evidence(v, 'nodream', 6))
        # the dream's rest with an assassin as well
        v, line = judge(self.run_dream(assassin=(1,)))
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        self.assertIn("Tribunal's assassin as well: sleep scripts: dbAttackScript rolled 10 of 0..99",
                      self.evidence(v, 'dream', 6))
        # the assassin's WakeUpPC and another script's in the second rest: that one is no rest without a dream
        self.assertFails(self.run_dream(assassin=(2,), extra=1), 6, 'nodream',
                         "a script woke the rest, besides Tribunal's assassin: woken after 1 of 8 hours",
                         'WakeUpPC 2, placements 1')
        # a script's WakeUpPC with no assassin and no box
        self.assertFails(self.run_dream(extra=1), 6, 'nodream',
                         "a script woke the rest, not Tribunal's assassin")

    def test_the_charts_dream3_and_vivecin_checks_are_counted_by_it(self):
        row = [r for r in ql.CHART if r['id'] == 'sleepers'][0]
        checks = {c['id']: c for c in row['checks']}
        for cid in ('dream3', 'vivecin'):
            self.assertEqual(checks[cid]['rungs'], (DREAM,))
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        item = [it for it in ml.chart_rows(ml.Library(ROOT)) if it['row']['id'] == 'sleepers'][0]
        self.assertIn(DREAM, item['rungs'])     # its rest sets A1_Dreams 10, one of the row's journals
        self.assertIn(10, item['reached']['A1_Dreams'])
        # no longer MISSING: WRITTEN until a try passes it in play, then PASSED
        states = {c['check']['id']: c['state'] for c in item['checks']}
        for cid in ('dream3', 'vivecin'):
            self.assertIn(states[cid], ('WRITTEN', 'PASSED'), cid)


ADDHIRANIRR = 'quests/main/from_huleeya_to_addhiranirr'
ADDHIRANIRR_STEPS = 238 # tools/macro_library.py expands it to that many steps (each until's body once); nine
                        # seg_door_leg calls with the scene's sleep and load in each try
CAT_REF = 294918         # Addhiranirr, the St. Olms Underworks
DUVIANUS_REF = 294922    # Duvianus Platorius of the Census and Excise Office, the St. Olms Waistworks


class AddhiranirrRun(MadeRun):
    """MadeRun from Jobasha's Rare Books to Addhiranirr (Morrowind.esm, A1_6_AddhiranirrInformant): her topic on
    Duvianus (12), his topic and the lie (15), her greeting's thanks once the index is 15 (30: THANKS, as the window
    opens, between the use's start and done lines), and the Sixth House cult (45). The journal texts are the model's
    own short lines, not the game's. FLOWN: the roads' doors (references) whose walk the engine could not go on,
    so auto took the teleport there."""

    TOPICS = {'link:census_and_excise_agent': ('Census and Excise agent', 6101, 12, 'Addhiranirr wants him gone.'),
              'topic:addhiranirr': ('Addhiranirr', 6102, None, None),
              'choice:1': ('Addhiranirr', 6103, 15, 'I said Addhiranirr took a gondola.'),
              'link:sixth_house_cult': ('Sixth House cult', 6104, 45, 'Addhiranirr told me of the smugglers.')}
    WHO = {CAT_REF: ('addhiranirr', 'Addhiranirr', 'voi016', 'Vivec, St. Olms Underworks'),
           DUVIANUS_REF: ('duvianus platorius', 'Duvianus Platorius', 'voi024', 'Vivec, St. Olms Waistworks')}

    def __init__(self, thanks=True, flown=(), **kw):
        super().__init__(**kw)
        self.thanks = thanks
        self.flown = set(flown)

    @staticmethod
    def journal(index, text):
        return ['Event: Journal notice (text: Your journal has been updated., shown)',
                'Event: Journal updated (id: A1_6_AddhiranirrInformant, index %d)' % index,
                'Event: Journal entry (id: A1_6_AddhiranirrInformant, index %d, text: %s)' % (index, text)]

    def command(self, text, n):
        g = self.game
        if text == 'dbg levelup':
            return ['Level 3, level progress 6/10']
        door = road_door(g, text, self.flown)
        if door:
            return door
        m = re.match(r'^dbg (goto|interact) ref (\d+) auto path$', text)
        if m and int(m.group(2)) in self.WHO:
            verb, ref = m.group(1), int(m.group(2))
            oid, name, mp, cell = self.WHO[ref]
            start = '%s: start: person %s, reference %d, base game, map %s (Interior) at 10 20 -30; by auto, over the ' \
                    'path grid' % (verb, oid, ref, mp)
            at = 'at map %s, Interior, cell "%s", local unknown, facing E' % (mp, cell)
            if verb == 'goto':
                teleport = g['map'] != mp
                g['map'] = mp
                return [start, 'goto: done: reached: %s faced, 40 from the eye (use reach 48); %s; %s; route %s' % (
                    oid, at, 'teleport-assisted' if teleport else 'waypoint-assisted',
                    'teleport fallback (the target is in map %s)' % mp if teleport else 'straight')]
            said = []
            stage = g['journal'].get('A1_6_AddhiranirrInformant', 0)
            if ref == CAT_REF and 15 <= stage < 30 and self.thanks:   # INFO 231077081982824335 as the window opens
                said = self.journal(30, 'Addhiranirr was pleased.')
            g['screen'], g['speaker'] = 'dialogue', name
            return [start] + said + ['interact: done: dialogue opened: %s (with %s, reference %d, disposition 50, was '
                                     '50); %s; full gameplay; route straight' % (oid, name, ref, at)]
        if text.startswith('dbg autodialogue guided '):
            word = text.split(' ', 3)[3]
            if g['screen'] != 'dialogue':
                return ['Autodialogue: REFUSED: no conversation open (talk to someone first, or give id and the '
                        'speaker)']
            out = ['Autodialogue: guided, 1 step: %s' % ql.step_id(word),
                   'Autodialogue: conversation open (%s), generation 1' % g['speaker']]
            if word == 'goodbye':
                g['screen'] = 'game'
                return out + ['Autodialogue step 1/1 button:goodbye: OK: the conversation closed',
                              'Autodialogue: done: OK (1 step, %s)' % g['speaker']]
            topic, entry, index, note = self.TOPICS[word]
            out += ['Autodialogue step 1/1 %s: OK: topic "%s", INFO entry %d, generation 2' % (
                ql.step_id(word), topic, entry), 'Autodialogue: done: OK (1 step, %s)' % g['speaker']]
            return out + (self.journal(index, note) if index is not None else [])
        return super().command(text, n)


class AddhiranirrTests(unittest.TestCase):
    """Rung 11 as a waypoint entry (quests/main/from_huleeya_to_addhiranirr): from the save huleeya, Addhiranirr and
    her topic on Duvianus (12), the lie to Duvianus (15), her greeting's thanks (a greeting stage, 30), the Sixth House
    cult (45), kept over addhiranirr."""

    SAVED = {'map': 'vqi016', 'journal': dict(HuleeyaTests.SAVED['journal'], A1_7HuleeyaInformant=50),
             'items': dict(HuleeyaTests.SAVED['items'], bk_a1_7_huleeyainformant=1)}

    def run_cat(self, **kw):
        return AddhiranirrRun(quest=ADDHIRANIRR, total=ADDHIRANIRR_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_huleeya_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(ADDHIRANIRR)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'huleeya', 'from': HULEEYA})
        self.assertEqual(e['header']['saves'], ['addhiranirr'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ADDHIRANIRR + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ADDHIRANIRR]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ADDHIRANIRR_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_huleeya.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_huleeya.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the lie is the first answer of his Choice: the third sends him to her (index 53, the bad path)
        self.assertIn('dbg autodialogue guided choice:1', [t for _, t in steps])
        self.assertNotIn('dbg autodialogue guided choice:3', [t for _, t in steps])

    def test_the_rung_passes_with_the_lie_and_her_thanks(self):
        v, line = judge(self.run_cat())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 12 legs, 12 without a teleport',
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('addhiranirr', 'lie', 'thanks'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        greet = [d for s, r, ok, d in v.report if (s, r) == ('thanks', 5)]
        self.assertTrue(greet[0].startswith('Event: Journal updated (id: A1_6_AddhiranirrInformant, index 30), set as '
                                            'the window opened'), greet)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:census and excise agent: topic "Census and Excise agent", INFO entry 6101',
            'topic:addhiranirr: topic "Addhiranirr", INFO entry 6102',
            'choice:1: topic "Addhiranirr", INFO entry 6103',
            'link:sixth house cult: topic "Sixth House cult", INFO entry 6104'])

    def test_the_roads_are_walked_door_by_door(self):
        # to her from Jobasha's, up to him, back down to her: each door used from the map before it
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ADDHIRANIRR + '.awdbg'))
        texts = [x for _, x in steps]
        texts = texts[:[i for i, x in enumerate(texts) if x.startswith('echo ladder addhiranirrkept:')][0]]
        uses = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]

        def doors(*legs):
            return [x for ref, m in legs
                    for x in ('dbg interact ref %d auto path' % ref, 'waitfor map %s timeout 300' % m)]

        self.assertEqual(uses, doors((218155, 'vqi007'), (216218, 'vivec_city'), (137082, 'voi024'),
                                     (216482, 'voi008'), (424452, 'voi016')) +
                         ['dbg goto ref %d auto path' % CAT_REF, 'dbg interact ref %d auto path' % CAT_REF] +
                         doors((424780, 'voi008'), (203509, 'voi024')) +
                         ['dbg goto ref %d auto path' % DUVIANUS_REF, 'dbg interact ref %d auto path' % DUVIANUS_REF] +
                         doors((216482, 'voi008'), (424452, 'voi016')) +
                         ['dbg goto ref %d auto path' % CAT_REF, 'dbg interact ref %d auto path' % CAT_REF])

    def test_a_teleported_leg_up_fails_the_duvianus_road(self):
        # the walk could not reach the door overhead: auto took the teleport, the road to him fails at rung 2
        v = self.assertFails(self.run_cat(flown=(424780,)), 2, 'duvianus',
                             'leg 1 teleported where the walk is played (legs 1 to 3)')
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('underworks', 2), rungs)

    def test_a_greeting_without_her_thanks_fails_rung_5(self):
        self.assertFails(self.run_cat(thanks=False), 5, 'thanks',
                         'no A1_6_AddhiranirrInformant index 30 set by the greeting')

    def test_the_wrong_answer_to_duvianus_fails_rung_7(self):
        # the third answer (the underworks) sets 53: no 15
        lines = self.run_cat(change={('dbg autodialogue guided choice:1', 1): {'out': [
            'Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Duvianus Platorius), '
            'generation 1', 'Autodialogue step 1/1 choice:1: OK: topic "Addhiranirr", INFO entry 6105, generation 2',
            'Autodialogue: done: OK (1 step, Duvianus Platorius)'] + AddhiranirrRun.journal(53, 'I told him.')}})
        self.assertFails(lines, 7, 'lie', 'waitfor journal A1_6_AddhiranirrInformant = 15')


REPORT = 'quests/main/from_addhiranirr_to_caius_report'
REPORT_STEPS = 75     # tools/macro_library.py expands it to that many steps (each until's body once)
# the waypoint run from addhiranirr: the report under orders (the promotion), goodbye
REPORT_TALKS = (
    ('orders', 4310, [
        'Event: Item added (id: gold_001, count 200, now 487)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A1_V_VivecInformants, index 50)',
        'Event: Journal entry (id: A1_V_VivecInformants, index 50, text: The Spymaster took my report.)',
        'Event: Faction rank changed (id: Blades, rank 2, was 1)']),
    (None, -1, []),
)


class ReportRun(MadeRun):
    """MadeRun from the St. Olms Underworks to Caius's house: the book given, the road, orders (A1_V 50)."""

    def command(self, text, n):
        if text == 'dbg levelup':
            return ['Level 3, level progress 6/10']
        return super().command(text, n)


class ReportTests(unittest.TestCase):
    """Rung 12 as a waypoint entry (quests/main/from_addhiranirr_to_caius_report): from the save addhiranirr, a copy
    of Progress of Truth given (a declared prep), the road to Caius, the report under orders (50, Blades Journeyman),
    kept over caius_report."""

    SAVED = {'map': 'voi016',
             'journal': dict(AddhiranirrTests.SAVED['journal'], A1_6_AddhiranirrInformant=45),
             'items': dict(AddhiranirrTests.SAVED['items'])}

    def run_report(self, **kw):
        kw.setdefault('talks', REPORT_TALKS)
        return ReportRun(quest=REPORT, total=REPORT_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_addhiranirr_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(REPORT)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'addhiranirr', 'from': ADDHIRANIRR})
        self.assertEqual(e['header']['saves'], ['caius_report'])
        self.assertIn('give-items', e['header']['shortcuts'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (REPORT + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[REPORT]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), REPORT_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_addhiranirr.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_addhiranirr.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the book is given before the report, and the report checks it is carried before orders is asked
        texts = [t for _, t in steps]
        give = texts.index('player->additem bk_progressoftruth 1')
        ask = texts.index('dbg autodialogue guided link:orders')
        self.assertLess(give, texts.index('assert item bk_progressoftruth >= 1'))
        self.assertLess(texts.index('assert item bk_progressoftruth >= 1'), ask)

    def test_the_rung_passes_with_the_book_named_as_an_intervention(self):
        v, line = judge(self.run_report())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 1 legs, 0 without a teleport; debug '
                               'interventions: truthbook', '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('report', rung), rungs)
        self.assertIn(('reportkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], ['link:orders: topic "orders", INFO entry 4310'])

    def test_the_book_not_given_fails_the_prep(self):
        lines = self.run_report(change={('player->additem bk_progressoftruth 1', 1): {'out': []}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage truthbook, outside the ladder): step failed: '
                                        'waitfor item bk_progressoftruth >= 1'), line)

    def test_caius_sending_the_player_for_the_book_fails_rung_7(self):
        # INFO 1629619842882527404's answer: no journal change, no rank, no gold
        lines = self.run_report(talks=(('orders', 4309, []), (None, -1, [])))
        self.assertFails(lines, 6, 'report', 'no Event line for 200 gold')

    def test_no_promotion_fails_rung_6(self):
        talks = ((REPORT_TALKS[0][0], REPORT_TALKS[0][1], REPORT_TALKS[0][2][:-1]),) + REPORT_TALKS[1:]
        self.assertFails(self.run_report(talks=talks), 6, 'report', 'no Event line for the rank of Blades Journeyman')

    def test_the_report_not_read_finished_after_the_load_fails_rung_9(self):
        lines = self.run_report(change={('dbg quest A1_V_VivecInformants', 1): {'out': [
            'Vivec Informants (A1_V_VivecInformants): stage 50 now, active; 3 stages']}})
        self.assertFails(lines, 9, 'reportkept', 'waitfor line "stage 50 now, finished"')


ZAINSUBANI = 'quests/main/from_caius_report_to_zainsubani'
ZAINSUBANI_STEPS = 118 # tools/macro_library.py expands it to that many steps (each until's body once)
HASSOUR_REF = 294909   # Hassour Zainsubani, the Ald Skar Inn
PLACES[HASSOUR_REF] = ('person', 'hassour zainsubani', 'ri62eedf6bdd', None, None, '752 -1505 -226', None)
ROOMS['ri62eedf6bdd'] = 'Ald-ruhn, Ald Skar Inn'
TITLES['A1_11_ZainsubaniInformant'] = 'Zainsubani Informant'


def a1_11(index, text):
    return ['Event: Journal notice (text: Your journal has been updated., shown)',
            'Event: Journal updated (id: A1_11_ZainsubaniInformant, index %d)' % index,
            'Event: Journal entry (id: A1_11_ZainsubaniInformant, index %d, text: %s)' % (index, text)]


# the waypoint run from caius_report: Caius's orders, goodbye; business, the gift customs, thoughtful gift (Goodbye),
# goodbye; business, the gift, his notes, goodbye
ZAINSUBANI_TALKS = (
    ('orders', 4501, ['Event: Item added (id: gold_001, count 100, now 587)'] + a1_11(1, 'Caius sent me to Ald\'ruhn.')),
    (None, -1, []),
    ('business', 4510, []),
    ('business', 4511, []),
    ('thoughtful gift', 4512, a1_11(20, 'He loves poetry.')),
    (None, -1, []),
    ('business', 4520, []),
    ('thoughtful gift', 4513, ['Event: Item removed (id: bk_words_of_the_wind, count 1, now 0)'] +
     a1_11(32, 'I gave him Words of the Wind.')),
    ('Ashlanders', 4514, ['Event: Item added (id: bk_a1_11_zainsubaninotes, count 1, now 1)'] +
     a1_11(50, 'He gave me his notes.')),
    (None, -1, []),
)


class ZainsubaniRun(MadeRun):
    """MadeRun from Caius's house to the Ald Skar Inn: orders (A1_11 1), Hassour's customs (20), the gift (32), his
    notes (50)."""

    def command(self, text, n):
        if text == 'dbg levelup':
            return ['Level 3, level progress 6/10']
        return super().command(text, n)


class ZainsubaniTests(unittest.TestCase):
    """Rung 13 as a waypoint entry (quests/main/from_caius_report_to_zainsubani)."""

    SAVED = {'map': 'bmcaius', 'journal': dict(ReportTests.SAVED['journal'], A1_V_VivecInformants=50),
             'items': dict(ReportTests.SAVED['items'], bk_progressoftruth=1)}

    def run_zain(self, **kw):
        kw.setdefault('talks', ZAINSUBANI_TALKS)
        return ZainsubaniRun(quest=ZAINSUBANI, total=ZAINSUBANI_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_report_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(ZAINSUBANI)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'caius_report', 'from': REPORT})
        self.assertEqual(e['header']['saves'], ['zainsubani'])
        self.assertIn('give-items', e['header']['shortcuts'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ZAINSUBANI + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ZAINSUBANI]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ZAINSUBANI_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_report.awdbg')
                if t.startswith(('assert map', 'assert journal'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_caius_report.awdbg')
                 if t.startswith(('assert map', 'assert journal')) and 'A1_11' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the gift is the one book of the three he does not own (the master places the other two in his room)
        texts = [t for _, t in steps]
        self.assertIn('player->additem bk_words_of_the_wind 1', texts)
        self.assertLess(texts.index('player->additem bk_words_of_the_wind 1'),
                        texts.index('assert item bk_words_of_the_wind >= 1'))

    def test_the_rung_passes_with_the_gift_named_as_an_intervention(self):
        v, line = judge(self.run_zain())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 1 legs, 0 without a teleport; debug '
                               'interventions: giftbook', '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('zainsubani', 'customs', 'gift'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:orders: topic "orders", INFO entry 4501',
            'topic:business: topic "business", INFO entry 4510',
            'choice:1: topic "business", INFO entry 4511',
            'link:thoughtful gift: topic "thoughtful gift", INFO entry 4512',
            'topic:business: topic "business", INFO entry 4520',
            'link:thoughtful gift: topic "thoughtful gift", INFO entry 4513',
            'topic:ashlanders: topic "Ashlanders", INFO entry 4514'])

    def test_caius_not_ready_yet_fails_rung_7(self):
        # INFO 2919124893811226563: localDaysPassed still 0, no journal change, no gold
        talks = (('orders', 4500, []),) + ZAINSUBANI_TALKS[1:]
        self.assertFails(self.run_zain(talks=talks), 6, 'zainsubani', 'no Event line for 100 gold')

    def test_a_gift_not_taken_fails_rung_6(self):
        talks = ZAINSUBANI_TALKS[:7] + (('thoughtful gift', 4515, []),) + ZAINSUBANI_TALKS[8:]
        self.assertFails(self.run_zain(talks=talks), 6, 'gift', 'no Event line for the gift taken')

    def test_the_excused_gift_fails_rung_7_of_customs(self):
        # INFO 2507732579268392392 (disposition 80 or more): Journal 34 instead of 20
        talks = ZAINSUBANI_TALKS[:4] + (('thoughtful gift', 4516, a1_11(34, 'He excused the gift.')),) + \
            ZAINSUBANI_TALKS[5:]
        self.assertFails(self.run_zain(talks=talks), 7, 'customs', 'waitfor journal A1_11_ZainsubaniInformant = 20')


class LinkStepTests(unittest.TestCase):
    """AUTODIAL-TOPIC-BELOW-LIST-NOT-FOUND-74: the topic list draws only its first rows, so a topic that sorts late is
    asked by its link in the text drawn just before it. Each pair: the segment and the link step it must use."""

    LINKS = (('seg_caius_informants', 'link:orders'), ('seg_caius_vivec_report', 'link:orders'),
             ('seg_caius_zainsubani', 'link:orders'), ('seg_caius_urshilaku', 'link:orders'),
             ('seg_huleeya_cornerclub', "link:friend's_bookstore"), ('seg_huleeya_cornerclub', 'link:troublesome_fools'),
             ('seg_huleeya_cornerclub', 'link:travel_together'), ('seg_huleeya_jobasha', 'link:nerevarine_cult'),
             ('seg_addhiranirr_duvianus', 'link:census_and_excise_agent'),
             ('seg_addhiranirr_thanks', 'link:sixth_house_cult'), ('seg_zainsubani_customs', 'link:thoughtful_gift'),
             ('seg_zainsubani_notes', 'link:thoughtful_gift'))

    def test_late_topics_are_asked_by_their_links(self):
        for seg, step in self.LINKS:
            texts = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            self.assertIn('dbg autodialogue guided ' + step, texts, seg)
            self.assertNotIn('dbg autodialogue guided topic:' + step[5:], texts, seg)
            # the ladder's stage asks the same step
            self.assertTrue(any(sid == step for spec in ql.QUESTS.values() for st in spec['stages']
                                for sid, _ in st.get('steps', ())), step)


URSHILAKU = 'quests/main/from_zainsubani_to_urshilaku_orders'
URSHILAKU_STEPS = 72   # tools/macro_library.py expands it to that many steps (each until's body once)
TITLES['A2_1_MeetSulMatuul'] = 'Meet Sul-Matuul'
# the waypoint run from zainsubani: orders and its three Continue choices, goodbye
URSHILAKU_TALKS = (
    ('orders', 4601, []),
    ('orders', 4602, []),
    ('orders', 4603, []),
    ('orders', 4604, [
        'Event: Faction rank changed (id: Blades, rank 3, was 2)',
        'Event: Journal notice (text: Your journal has been updated., shown)',
        'Event: Journal updated (id: A2_1_MeetSulMatuul, index 1)',
        'Event: Journal entry (id: A2_1_MeetSulMatuul, index 1, text: Caius sent me to the Urshilaku camp.)',
        'Event: Item added (id: gold_001, count 200, now 787)',
        'Event: Item added (id: bk_a1_1_packagedecoded, count 1, now 1)']),
    (None, -1, []),
)


class UrshilakuTests(unittest.TestCase):
    """Rung 14 as a waypoint entry (quests/main/from_zainsubani_to_urshilaku_orders)."""

    SAVED = {'map': 'ri62eedf6bdd', 'journal': dict(ZainsubaniTests.SAVED['journal'], A1_11_ZainsubaniInformant=50),
             'items': dict(ZainsubaniTests.SAVED['items'], bk_a1_11_zainsubaninotes=1)}

    def run_ursh(self, **kw):
        kw.setdefault('talks', URSHILAKU_TALKS)
        return ZainsubaniRun(quest=URSHILAKU, total=URSHILAKU_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_zainsubani_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(URSHILAKU)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'zainsubani', 'from': ZAINSUBANI})
        self.assertEqual(e['header']['saves'], ['urshilaku_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (URSHILAKU + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[URSHILAKU]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), URSHILAKU_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_zainsubani.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_zainsubani.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and 'A2_1' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_ursh())
        self.assertEqual(line, 'QUEST RESULT PASS: rungs 0 to 9 held; the road 1 legs, 0 without a teleport',
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('urshilaku', rung), rungs)
        self.assertIn(('urshilakukept', 9), rungs)

    def test_a_choice_left_unanswered_fails_rung_7(self):
        # the third Continue not taken: no promotion, no journal
        talks = URSHILAKU_TALKS[:3] + (('orders', 4603, []),) + URSHILAKU_TALKS[4:]
        self.assertFails(self.run_ursh(talks=talks), 6, 'urshilaku', 'no Event line for 200 gold')


class _ChartLib:
    """A library of the entries named, each with its last-pass row (None: none recorded)."""
    def __init__(self, entries):
        self.entries = {n: {'name': n, 'header': {'last-pass': lp} if lp else {'what': n}, 'errors': []}
                        for n, lp in entries.items()}

    def get(self, name):
        return self.entries.get(name)


class ChartTests(unittest.TestCase):
    """The chart (tools/quest_ladder.py CHART): every quest of the main quest a row, every row a status."""
    KEYS = {'id', 'part', 'title', 'reference', 'order', 'journals', 'rungs', 'checks', 'condition', 'master', 'other'}

    @staticmethod
    def ml():
        import macro_library as ml
        return ml

    def test_every_journal_of_the_main_quest_is_in_one_row(self):
        ids = [j.lower() for r in ql.CHART for j, _ in r['journals']]
        # the master's main quest: 104 journals with 366 indexes (Morrowind.esm, read on v0.0.74-dev7)
        self.assertEqual(len(ids), 104)
        self.assertEqual(len(set(ids)), 104)
        self.assertEqual(sum(len(s) for r in ql.CHART for _, s in r['journals']), 366)
        for r in ql.CHART:
            for j, s in r['journals']:
                self.assertEqual(list(s), sorted(set(s)), j)
            for j, s in r.get('other', ()):
                self.assertNotIn(j.lower(), ids)
                self.assertIn('master', r)

    def test_every_index_a_rung_sets_is_one_the_master_has(self):
        rows = {j.lower(): s for r in ql.CHART for j, s in r['journals']}
        for name, spec in ql.QUESTS.items():
            for st in spec['stages']:
                if st.get('journal'):
                    j, ix = st['journal']
                    self.assertIn(j.lower(), rows, '%s %s' % (name, st['id']))
                    self.assertIn(ix, rows[j.lower()], '%s %s: %s %d' % (name, st['id'], j, ix))

    def test_every_rung_covers_a_row_and_every_named_rung_is_one(self):
        ids = {j.lower() for r in ql.CHART for j, _ in r['journals']}
        named = {n for r in ql.CHART for n in r['rungs']} | {
            n for r in ql.CHART for c in r.get('checks', ()) for n in c['rungs']}
        self.assertLessEqual(named, set(ql.QUESTS))
        for name, spec in ql.QUESTS.items():
            sets = {s['journal'][0].lower() for s in spec['stages'] if s.get('journal')}
            self.assertTrue(sets & ids or name in named, '%s covers no row of the chart' % name)

    def test_what_the_master_does_is_read_not_left_open(self):
        # every condition and check says what the masters' rows and scripts do; none is left to be read
        texts = [r.get('condition', '') for r in ql.CHART] + [
            c['what'] for r in ql.CHART for c in r.get('checks', ())]
        self.assertEqual([x for x in texts if 'to be read' in x], [])
        # the bypass: six greetings, each setting one back-door journal the chart holds, at the master's level 20
        bypass = [r for r in ql.CHART if r['id'] == 'bypass'][0]['condition']
        journals = {j for r in ql.CHART for j, _ in r['journals']}
        doors = ['B8_BackDoor%d' % i for i in range(1, 7)]
        self.assertEqual([d for d in doors if d not in bypass or d not in journals], [])
        self.assertIn('level 20 or more', bypass)
        # Sleepers Awake: 7 set by nothing, 50 by Tribunal's AzuraEnd beside the end of the main quest
        finish = {c['id']: c['what'] for r in ql.CHART for c in r.get('checks', ())}['finish']
        self.assertIn('A1_SleepersAwake 7 set by no script and no dialogue row', finish)
        self.assertIn("A1_SleepersAwake 50 set by Tribunal's AzuraEnd", finish)

    def test_rows_are_data_and_cite_their_reference_by_title_and_revision(self):
        parts = [p for p, _ in ql.CHART_PARTS]
        self.assertEqual(len(parts), len(set(parts)))
        self.assertEqual(len({r['id'] for r in ql.CHART}), len(ql.CHART))
        for ref in [ql.CHART_REFERENCE] + [r['reference'] for r in ql.CHART if r['reference']]:
            self.assertIsInstance(ref, tuple)
            self.assertEqual(len(ref), 2)
            self.assertTrue(ref[0].startswith('Morrowind:'), ref)
            self.assertIsInstance(ref[1], int)
            self.assertGreater(ref[1], 0)
        for r in ql.CHART:
            self.assertLessEqual(set(r), self.KEYS, r['id'])
            self.assertIn(r['part'], parts)
            self.assertTrue(r['title'] and r['order'], r['id'])
            checks = r.get('checks', ())
            self.assertEqual(len({c['id'] for c in checks}), len(checks), r['id'])
            for c in checks:
                self.assertEqual(set(c), {'id', 'rungs', 'what'}, c)
        # the chart's own shape: the Caius quests in order, the four tribes with the Urshilaku first, the bypass a
        # branch of its own, Sleepers Awake and the alternate ending beside the main quest
        self.assertEqual([r['order'] for r in ql.CHART if r['part'] == 'caius'], ['%d of 9' % i for i in range(1, 10)])
        tribes = [r for r in ql.CHART if r['part'] == 'nerevarines']
        self.assertEqual((len(tribes), tribes[0]['id'], tribes[0]['order']), (4, 'urshilaku', 'first of the four tribes'))
        self.assertEqual(len([r for r in ql.CHART if r['part'] == 'hortators']), 3)
        self.assertEqual([r['id'] for r in ql.CHART if r['part'] == 'skip'], ['bypass'])
        self.assertLessEqual({'sleepers', 'assassins', 'wraithguard'}, {r['id'] for r in ql.CHART if r['part'] ==
                                                                        'optional'})

    def test_every_row_and_check_of_the_library_has_a_status(self):
        ml = self.ml()
        items = ml.chart_rows(ml.Library(ROOT))
        self.assertEqual([it['row']['id'] for it in items], [r['id'] for r in ql.CHART])
        for it in items + [c for it in items for c in it['checks']]:
            self.assertIn(it['state'], ml.CHART_STATES)
            self.assertEqual(it['state'] == 'MISSING', not it['rungs'])
            self.assertEqual(len(it['rung_states']), len(it['rungs']))
        report = next(it for it in items if it['row']['id'] == 'report')
        self.assertIn('quests/main/opening_seyda_to_caius', report['rungs'])
        self.assertIn(14, report['reached']['A1_1_FindSpymaster'])

    def test_the_status_follows_the_rungs(self):
        ml = self.ml()
        lib = _ChartLib({'quests/main/a': None, 'quests/main/b': {'version': 'v0.0.74-dev4', 'commit': '7b698c2c0',
                                                                  'date': '2026-12-14', 'run': 'b_run'},
                         'quests/main/c': None})
        best = {'quests/main/a': ({'version': 'v0.0.74-dev7', 'build': '2026_12_16_v0.0.74-dev7_full-x_3d5e861',
                                   'run': 'a_r1', 'date': '2026-12-16', 'ladder': 'QUEST RESULT PASS'}, 0),
                'quests/main/c': ({'version': 'v0.0.74-dev7', 'build': '', 'run': 'c_r1', 'date': '2026-12-16',
                                   'ladder': 'QUEST RESULT INTERVENED (stage box): box'}, 1)}
        self.assertEqual(ml.chart_state(lib, best, []), ('MISSING', []))
        state, states = ml.chart_state(lib, best, ['quests/main/a', 'quests/main/b'])
        self.assertEqual(state, 'PASSED')
        self.assertIn('build 2026_12_16_v0.0.74-dev7_full-x_3d5e861, run a_r1', states[0][1])
        self.assertIn('recorded before the tries ledger', states[1][1])
        self.assertEqual(ml.chart_state(lib, best, ['quests/main/a', 'quests/main/c'])[0], 'WRITTEN')
        self.assertEqual(ml.chart_state(lib, {}, ['quests/main/a'])[1], [('written', '`quests/main/a` written, no pass '
                                                                                     'yet')])
        self.assertEqual(ml.chart_state(lib, best, ['quests/main/a', 'quests/main/gone'])[0], 'WRITTEN')

    def test_the_main_quest_page_shows_every_row_with_its_status(self):
        ml = self.ml()
        lib = ml.Library(ROOT)
        page = ml.render_pages(lib)['docs/macros/quest-main.md']
        chart = page.split('## The chart', 1)[1].split('## Entries', 1)[0]
        lines = chart.splitlines()
        for it in ml.chart_rows(lib):
            row = [x for x in lines if x.startswith('| %s' % it['row']['title'].replace('|', '\\|'))]
            self.assertEqual(len(row), 1, it['row']['title'])
            self.assertIn('**%s**' % it['state'], row[0])
            for c in it['checks']:
                self.assertTrue(any(x.startswith('| `%s` |' % c['check']['id']) and '**%s**' % c['state'] in x
                                    for x in lines), c['check']['id'])
        self.assertIn('%s, revision %d' % ql.CHART_REFERENCE, chart)


if __name__ == '__main__':
    unittest.main()
