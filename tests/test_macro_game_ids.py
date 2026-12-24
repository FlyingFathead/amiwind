# SPDX-License-Identifier: GPL-3.0-only
"""The record ids the macro library's entries hand the console are ones the build can find (tests/macros/, run in play
by the playtest waves). Read against the player's own masters (skipped without them):

- a person spawned (dbg gym spawn, dbg spawn, call gym/ring_partner) lives outdoors: dbg spawn finds a person by the
  island actor table's bases, the exterior NPC references of the game data (tools/chim/actors.py exterior_actors) and
  the people a script places (script_placed_actors); a person who lives only in a room is not found there
  (DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74). The v0.0.74-dev9 wave: gym/tour_bound spawned Estirdalin of the Balmora
  Guild of Mages and stopped at "has no model in this build". Creatures are not judged here (levelled lists and rooms
  give them bases too);
- an item given to a person or a creature by the console's AddItem is one of the actor table's item rows (the items
  some actor carries and the items a script names: tools/mwscript/actors.py ActorTables; aw_mwhost.c console_command,
  CONSOLE-ADDITEM-ACTOR-UNLISTED-ITEM-74); the player's AddItem takes any item (dbg give's route) and is not judged.
  The v0.0.74-dev9 wave: mechanics/casting/fighter_casts_ring gave Vodunius Nuccius a Cruel Flamebolt Ring, which no
  actor carries, and the console answered "no such item id"."""
import os
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))

MACROS = ROOT / 'tests/macros'
# the macros that spawn a room resident on purpose, to check dbg spawn's refusal names the room
# (DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74); each waits for the refusal's words after the spawn
REFUSAL_CHECKS = {'tests/macros/mechanics/tooling/spawn_room_resident_refusal.awdbg'}
MASTERS = ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm')
WORD = r'(?:"([^"]+)"|(\S+))'
SPAWN = re.compile(r'^(?:dbg gym spawn|dbg spawn|call gym/ring_partner)\s+' + WORD, re.I)
ADDITEM = re.compile(r'^' + WORD + r'->additem\s+' + WORD, re.I)


def data_folder():
    """The folder with the player's three masters (AMIWIND_DATA_FILES, else /owned where the build containers mount
    them), None when there is none."""
    from mwad.paths import child_ci
    for value in (os.environ.get('AMIWIND_DATA_FILES'), '/owned'):
        if value and Path(value).is_dir() and all(child_ci(Path(value), n, required=False) for n in MASTERS):
            return Path(value)
    return None


def word(match, first):
    return (match.group(first) or match.group(first + 1) or '').casefold()


def macro_lines():
    """[(file, line number, line)] of every .awdbg entry and macro of the library, comments left out."""
    out = []
    for path in sorted(MACROS.rglob('*.awdbg')):
        for n, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            line = line.strip()
            if line and not line.startswith('#'):
                out.append((path.relative_to(ROOT).as_posix(), n, line))
    return out


class MacroIdsParse(unittest.TestCase):
    def test_the_lines_are_read_as_the_console_reads_them(self):
        m = SPAWN.match('call gym/ring_partner "iveri llothri"')
        self.assertEqual(word(m, 1), 'iveri llothri')
        self.assertEqual(word(SPAWN.match('dbg gym spawn mudcrab'), 1), 'mudcrab')
        m = ADDITEM.match('"vodunius nuccius"->additem "dire flamebolt ring" 1')
        self.assertEqual((word(m, 1), word(m, 3)), ('vodunius nuccius', 'dire flamebolt ring'))
        m = ADDITEM.match('player->AddItem gold_001 10')
        self.assertEqual((word(m, 1), word(m, 3)), ('player', 'gold_001'))
        lines = macro_lines()
        self.assertTrue(any(SPAWN.match(t) for _f, _n, t in lines))
        self.assertTrue(any(ADDITEM.match(t) for _f, _n, t in lines))


@unittest.skipUnless(data_folder(), "requires the player's own three masters (AMIWIND_DATA_FILES, or /owned)")
class MacroIdsInTheGame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from chim.actors import exterior_actors, script_placed_actors
        from mwscript.gamedata import GameData
        from mwscript.compiler import compile_program
        data = data_folder()
        cls.data = GameData().load(data)
        # the item rows as the build writes them: the actors' own items, then the items the scripts and the dialogue's
        # result scripts name, added while they are compiled (codegen.py)
        program, _compiled = compile_program(cls.data)
        cls.items = {program.strings.rows[it['id']].casefold() for it in program.actors.items}
        cls.outdoors = set()
        for name in MASTERS:
            raw = (data / name).read_bytes()
            cls.outdoors |= {ident.casefold() for _n, ident, tag, *_rest in exterior_actors(raw) if tag == 'NPC_'}
            cls.outdoors |= set(script_placed_actors(raw)['NPC_'])
        cls.people = set(cls.data.records['NPC_'])

    def test_every_person_spawned_lives_outdoors(self):
        bad = []
        for f, n, line in macro_lines():
            m = SPAWN.match(line)
            ident = word(m, 1) if m else ''
            if not ident or '$' in ident or ident not in self.people or f in REFUSAL_CHECKS:
                continue
            if ident not in self.outdoors:
                bad.append('%s:%d %s: a person who lives only in a room, which dbg spawn cannot find '
                           '(DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74)' % (f, n, ident))
        self.assertEqual(bad, [])
        self.assertIn('iveri llothri', self.outdoors)            # gym/tour_bound's partner
        self.assertNotIn('estirdalin', self.outdoors)            # its partner up to v0.0.74-dev9

    def test_every_item_given_to_an_actor_has_an_item_row(self):
        bad = []
        for f, n, line in macro_lines():
            m = ADDITEM.match(line)
            if not m:
                continue
            target, item = word(m, 1), word(m, 3)
            if target == 'player' or '$' in target or '$' in item:
                continue
            if item not in self.items:
                bad.append('%s:%d %s->additem %s: no actor carries it and no script names it, so the console finds no '
                           'item row (CONSOLE-ADDITEM-ACTOR-UNLISTED-ITEM-74)' % (f, n, target, item))
        self.assertEqual(bad, [])
        self.assertIn('dire flamebolt ring', self.items)         # mechanics/casting/fighter_casts_ring's ring
        self.assertNotIn('cruel flamebolt ring', self.items)     # its ring up to v0.0.74-dev9


if __name__ == '__main__':
    unittest.main()
