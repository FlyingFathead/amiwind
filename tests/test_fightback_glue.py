# SPDX-License-Identifier: GPL-3.0-only
"""A walk's fight back never outlives the walk (PLAYTHROUGH-HEALTH-CHECK-REST-77).

Seen in review of v0.0.77-dev5's candidate: with dbg autorest off and no fight running, a dbg goto walk attacked by a
reachable hostile starts dbg fightallhostiles once on its own (aw_interact.c fb_fight, aw_fight.c AW_FightBackStart).
A dbg goto stop (or dbg interact stop) during that fight ended the walk and its hold only: the fight run and the
fight frame went on, and once the console closed it went on pressing the player's movement and attack keys. v0.0.77-dev4
had no fighter started by a walk to leave behind.

Now the walk keeps the number of the run its fight back started (0 when a run was going already: that one is the
player's own). Every end of the walk (aw_interact.c fb_off: the stop commands, a failed or finished walk, a new run,
New Game) ends that run only, its held keys let go (aw_fight.c AW_FightBackEnd); and such a run ends by itself at its
next frame once no walk holds for it (AW_InteractFightBack). A run typed since, which replaced it, is kept.

The behaviour runs on the real glue: tests/aga_fightback_glue_test.c links engine/aga/src/aw_fight.c whole with its
rules, around a fixture world (a player, a hostile cliff racer, the captured command buffer); every other engine
function aw_fight.c calls is a weak stand-in that returns 0, generated here from the compiler's own prototypes
(gcc -aux-info). AMIWIND_RUNTIME_SOURCE selects another engine tree: against v0.0.77-restfight 39d1b79b52 the same
fixture fails (input pressed after the stop, the fighter left running).

Round 3 (the review of 3a3bbe3544): tests/aga_walkhurt_glue_test.c links aw_interact.c too, the walk itself, and types
only its commands (dbg autorest, dbg lane, dbg goto, dbg interact), reading the command buffer, the console and the move.
(1) With dbg autorest's rest refused at 60 of 100 (only Wait offered), every way out is asked before it is sent: the
assisted lane's teleport of a record in another scene, a run in the room, a run over the map borders send no teleport
command and no run key, and end with one failed done line; a use in reach where he stands goes on. Up to 3a3bbe3544 the
keys stage sent the teleport command and the run key first, and stopped the use at the bed. (2) A recovery a walk gave
up on (its rest never ending) stops the same walk started again at once, until a potion heals him or dbg autorest is
turned off; up to 3a3bbe3544 it set out and held again for a fresh wait. (3) Nine fighters a fight back leaves alive:
the ninth ends the walk, named; up to 3a3bbe3544 it was fought again and again.

Round 4 (the review of 0bb5cda68e), the same fixture, its move now applied (the walk speed set, so a "no move" check
counts and a walk is seen moving): (4) a target overhead out of reach with only a Levitate potion of his own after the
refused rest: nothing of his is used, one failed done line; up to 0bb5cda68e the potion was drunk before the flight was
refused. (5) A run typed while dbg autorest's recovery is still pending (the assisted lane's teleport of a record in
another scene): nothing sent while it is pending; refused then, one failed done line; healed then, the teleport sent
once; up to 0bb5cda68e the teleport command went at once. A walk typed while the rest is under way holds before its run
key. (6) The uses where he stands after the refused rest: a bed's use key pressed and let go, its rest window as the
done line's outcome (up to 0bb5cda68e the watch read that window as nothing happened), 60 of 100 then, the walk after
it at 100; a shrine's effect heals him there; a load door in reach is refused before its use (up to 0bb5cda68e it was
used). (7) A fight on while the rest hold holds with a window up, one it cannot fight back then: the hold goes on and
the fighter is fought back once the keys are back; up to 0bb5cda68e it released him hurt.

Round 5 (the review of d0b19ef832): (8) the assisted lane's teleport typed at 60 of 100 while a fighter not kept (a
fresh run keeps none) fights him: after the first frame no teleport command and no run key, the fight back first; the
fighter gone before it ends, then the rest refused: one failed done line; healed: the teleport once. Up to d0b19ef832
the teleport command went out in the run's first frame. The positive control: the fighter still at him through the
fight back is kept, and the way goes once, hurt (the one exception). The bed's window alone heals nothing: the fixture
sets his health for the rest in it."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
COMPILER = os.environ.get('CC') or shutil.which('cc') or shutil.which('gcc')
NM = shutil.which('nm')
# the real code linked: the glue and the rules it decides by
SOURCES = ('aw_fight.c', 'aw_fight_rules.c', 'aw_listbox_rules.c', 'aw_interact_rules.c', 'aw_localroute.c', 'mathlib.c',
           'aw_format.c')
# round 3: the walk itself too (dbg goto, dbg interact, dbg lane)
WALK_SOURCES = SOURCES + ('aw_interact.c',)
FLAGS = ['-std=gnu89', '-O1', '-g', '-w', '-fno-common', '-include', str(ROOT / 'tests/aga_test_files.h')]
SCALARS = {'int', 'unsigned', 'unsigned int', 'long', 'unsigned long', 'short', 'unsigned short', 'char',
           'unsigned char', 'signed char', 'size_t', 'qboolean', 'long int', 'long unsigned int', 'short int',
           'unsigned char', 'short unsigned int', 'string_t', 'func_t', 'byte', 'int8_t', 'uint8_t', 'int16_t',
           'uint16_t', 'int32_t', 'uint32_t', 'int64_t', 'uint64_t'}


def stub_return(rtype):
    """The stand-in's return type: 0 in the integer register for every scalar, pointer and enum, 0.0 in the float one
    for float and double (both read the zero bits as 0); None for a struct returned by value (not stood in)."""
    t = ' '.join(rtype.replace('extern', '').replace('const', '').replace('volatile', '').split())
    if t == 'void':
        return 'void'
    if t in ('float', 'double'):
        return 'double'
    if '*' in t or t in SCALARS or t.startswith('enum ') or t.endswith('_e'):
        return 'long'
    return None


def build(test, tmp, fixture='aga_fightback_glue_test.c', sources=SOURCES):
    objs = []
    protos = {}
    functions = set()
    for n, src in enumerate([ROOT / 'tests' / fixture] + [SRC / s for s in sources]):
        obj = tmp / ('u%d.o' % n)
        aux = tmp / ('u%d.aux' % n)
        cmd = [COMPILER, *FLAGS, '-I' + str(SRC), '-I' + str(ROOT / 'tests'), '-aux-info', str(aux), '-c', str(src),
               '-o', str(obj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        test.assertEqual(r.returncode, 0, '%s does not compile:\n%s' % (src.name, r.stdout + r.stderr))
        objs.append(obj)
        for line in aux.read_text(encoding='utf-8', errors='replace').splitlines():
            m = re.match(r'/\* (\S+):\d+:\w+ \*/ (?:extern |static )?(.*?)\b(\w+) \((.*)\);$', line)
            if not m:
                continue
            functions.add(m.group(3))
            if 'engine/aga/src' in m.group(1) or str(SRC) in m.group(1):
                protos.setdefault(m.group(3), m.group(2))
    undefined, defined = set(), set()
    for obj in objs:
        u = subprocess.run([NM, '-u', str(obj)], capture_output=True, text=True).stdout.split()
        undefined |= {w for w in u if w != 'U'}
        d = subprocess.run([NM, '--defined-only', str(obj)], capture_output=True, text=True).stdout.splitlines()
        defined |= {line.split()[-1] for line in d if line.strip()}
    lines = ['/* generated by tests/test_fightback_glue.py: weak stand-ins, each returns 0; the engine data the fixture does '
             'not define, zeroed (off, empty, none) */']
    missing = []
    # the engine's own data: an extern of its headers, or of a linked file itself (aw_interact.c declares some of its own)
    headers = '\n'.join(h.read_text(encoding='utf-8', errors='replace') for h in
                        sorted(SRC.glob('*.h')) + [SRC / s for s in sources])
    for name in sorted(undefined - defined):
        if name not in protos and re.search(r'\(\s*\*\s*%s\s*\(' % re.escape(name), headers):
            # a function returning a pointer to an array (aw_pathfind.h AW_PathfindLocalRoute), which -aux-info's
            # one-line form does not give: NULL
            lines.append('__attribute__((weak)) long %s(){return 0;}' % name)
            continue
        if name not in protos:
            # the engine's own data (an extern of its headers), zeroed; anything else is the C library's
            if name not in functions and re.search(r'\bextern\b[^;(]*\b%s\b' % re.escape(name), headers) or \
                    re.search(r'\bextern\b[^;]*\(\s*\*\s*%s\s*\)' % re.escape(name), headers):
                lines.append('__attribute__((weak,aligned(64))) char %s[1<<22];' % name)
            continue
        kind = stub_return(protos[name])
        if kind is None:
            missing.append('%s returns %s by value' % (name, protos[name]))
            continue
        body = '{}' if kind == 'void' else '{return 0;}'
        lines.append('__attribute__((weak)) %s %s()%s' % (kind, name, body))
    test.assertEqual(missing, [], 'no stand-in for these')
    stubs = tmp / 'stubs.c'
    stubs.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    exe = tmp / 'check'
    r = subprocess.run([COMPILER, '-std=gnu89', '-w', '-c', str(stubs), '-o', str(tmp / 'stubs.o')], capture_output=True,
                       text=True)
    test.assertEqual(r.returncode, 0, r.stdout + r.stderr)
    r = subprocess.run([COMPILER, *[str(o) for o in objs], str(tmp / 'stubs.o'), '-lm', '-o', str(exe)],
                       capture_output=True, text=True)
    test.assertEqual(r.returncode, 0, 'the link:\n' + r.stdout + r.stderr)
    return exe


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER and NM, 'a host C compiler and nm are required')
class FightBackGlueTests(unittest.TestCase):
    def test_a_walk_s_fighter_ends_with_the_walk_and_a_player_s_run_is_kept(self):
        with tempfile.TemporaryDirectory(prefix='amiwind-fightback-') as tmp:
            exe = build(self, Path(tmp))
            run = subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True, timeout=120)
        out = run.stdout + run.stderr
        self.assertEqual(run.returncode, 0, out)
        for way in ('the walk\'s own end', 'no walk holding any more'):
            for during, key in (('the pursuit', '-forward'), ('a held swing', '-attack')):
                name = 'stop during %s, %s' % (during, way)
                self.assertIn('PASS  %s: its held keys let go (%s)' % (name, key), out)
                self.assertIn('PASS  %s: no fighter the walk started is left' % name, out)
                self.assertIn('PASS  %s: no movement or attack input after the stop, over 60 frames with the keys' % name,
                              out)
        self.assertIn('PASS  after the walk\'s end the run going still fights (the player\'s own run)', out)
        self.assertIn('PASS  the typed run that replaced it is kept after the walk\'s end', out)
        self.assertRegex(out, r'VERDICT: \d+ passed, 0 failed')

    def test_no_way_out_is_sent_hurt_and_a_given_up_recovery_stays_given_up(self):
        # PLAYTHROUGH-HEALTH-CHECK-REST-77 round 3, the walk and dbg autorest linked together
        with tempfile.TemporaryDirectory(prefix='amiwind-walkhurt-') as tmp:
            exe = build(self, Path(tmp), 'aga_walkhurt_glue_test.c', WALK_SOURCES)
            run = subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True, timeout=300)
        out = run.stdout + run.stderr
        self.assertEqual(run.returncode, 0, out[-20000:])
        for name, key in (('the teleport fallback of a record in another scene', 'aw_tp_id'),
                          ('a run to a point in the room', '+speed'),
                          ('a run to a point of the open world on another map', '+speed')):
            self.assertIn('PASS  %s: nothing of the way sent (no %s, no run key, no teleport)' % (name, key), out)
            self.assertIn('PASS  %s: one failed done line' % name, out)
        self.assertIn('PASS  a use in reach: not stopped for the recovery (the use where he stands is no travel)', out)
        for i in (1, 2):
            self.assertIn('PASS  2. given up (expired), started again (%d): no run key, no new hold, one failed done line'
                          % i, out)
        self.assertIn('PASS  2. healed by a potion: the walk sets out (its run key), not held, not failed', out)
        self.assertIn('PASS  2. dbg autorest turned off: the walk sets out (its run key), not held, not failed', out)
        self.assertIn('PASS  3. the done line names the ninth (reference 9009) the kept list has no room for', out)
        self.assertIn('PASS  3. one fight back only: the ninth is never fought again', out)
        self.assertIn('PASS  3. after the end: no move, no key, no run', out)
        # round 4 (the review of 0bb5cda68e)
        for line in ('4. Levitate: nothing of his used (no start of his own magic, no potion, no cast)',
                     '4. Levitate: one failed done line, asked before it was used',
                     '4. Levitate: no move, no key, the run over',
                     '5. pending, then refused: while it is pending nothing is sent (no teleport, no key), the run waits',
                     '5. pending, then refused: the rest refused (only Wait): one failed done line, nothing sent',
                     '5. pending, then healed: while it is pending nothing is sent (no teleport, no key), the run waits',
                     '5. pending, then healed: healed: the teleport\'s command sent once, at 100 of 100, not failed',
                     '5. pending, then healed: ... and only once',
                     '2. the walk typed while the rest is under way holds for it before it sets out (no run key, '
                     'no move)',
                     '2. healed by a potion: ... and moves him (the fixture\'s move is seen: the "no move" checks count)',
                     '6. the bed: the use key pressed once and let go, and the bed\'s rest window is up',
                     '6. the bed: its done line\'s outcome is the rest window it opened, not a failure',
                     '6. the bed: 60 of 100 when its window opens (the run healed nothing)',
                     '6. the bed: the walk after it sets out once he is at 100 of 100 (the fixture\'s rest in it; '
                     'the window alone heals nothing)',
                     '6. the shrine: its done line\'s outcome is its effect on him, not a failure',
                     '6. the shrine: 100 of 100 at its end, nothing of a way out sent, no move',
                     '6. the door: the use key not sent, nothing of a way out',
                     '6. the door: one failed done line, its use refused for the recovery that cannot heal him',
                     '7. fought back, then the walk holds for the rest under way',
                     '7. a fighter not kept at him, a window up: the hold goes on, not released hurt',
                     '7. the keys back: the new fighter is fought back',
                     # round 5 (the review of d0b19ef832)
                     '8. attacked as it sets out, then refused: the first frame: no teleport command, no run key (the '
                     'fight back before the way)',
                     '8. attacked as it sets out, then refused: the teleport waits for the fight back of the fighter '
                     'it does not keep',
                     '8. attacked as it sets out, then refused: the fight back over, the fighter not kept: nothing of '
                     'the way sent, no move',
                     '8. attacked as it sets out, then refused: the rest refused (only Wait): one failed done line, '
                     'nothing of the way sent',
                     '8. attacked as it sets out, then refused: no move, the run over',
                     '8. attacked as it sets out, then healed: the first frame: no teleport command, no run key (the '
                     'fight back before the way)',
                     '8. attacked as it sets out, then healed: the rest under way: still nothing sent',
                     '8. attacked as it sets out, then healed: healed: the teleport\'s command sent once, at 100 of '
                     '100, not failed',
                     '8. attacked as it sets out, then healed: ... and only once',
                     '8. the fighter kept: fought back once first, then kept (still at him)',
                     '8. the fighter kept: every fighter at him kept, the way chosen again goes once, hurt (the '
                     'exception)'):
            self.assertIn('PASS  %s' % line, out)
        self.assertRegex(out, r'VERDICT: \d+ passed, 0 failed')

    def test_a_hinged_door_is_told_open_only_when_its_leaf_rests_open(self):
        # DBG-GOTO-HINGED-DOOR-NAMED-MAP-74: seen on v0.0.79-dev1 in Andrano Ancestral Tomb, map ri8c361151ce, Interior,
        # at the door with reference 332331, local 256 1426: "proof: VERIFIED ... it stands open now, was closed" while
        # the leaf stood held against the player at 17 of 90 degrees. The look read the open flag, which the use sets at
        # the press, never where the leaf was.
        with tempfile.TemporaryDirectory(prefix='amiwind-leaf-') as tmp:
            exe = build(self, Path(tmp), 'aga_walkhurt_glue_test.c', WALK_SOURCES)
            run = subprocess.run([str(exe), 'leaf'], cwd=tmp, capture_output=True, text=True, timeout=300)
        out = run.stdout + run.stderr
        self.assertEqual(run.returncode, 0, out[-20000:])
        for line in ('out of its swing: told open once its leaf rests at 90 degrees',
                     'out of its swing: proved by the leaf at rest',
                     'out of its swing: one use, no step',
                     'held: told open only once its leaf rests at 90 degrees',
                     'held: he stepped back out of its swing, and no farther than it needed',
                     'held: one use of the key (a second would turn the leaf back)',
                     'no room: its own named result, never told open',
                     'no room: how far the leaf came, and that he should step aside',
                     'no room: the use is not verified',
                     'somebody else: obstructed, never told open',
                     'closing: told closed only once its leaf rests shut, after his step back',
                     'taken back: shut again as before, so nothing happened, never told open'):
            self.assertIn('PASS  leaf. %s' % line, out)
        self.assertRegex(out, r'VERDICT: \d+ passed, 0 failed')

    def test_every_end_of_the_walk_ends_its_own_fighter(self):
        # the walk's side, engine-only (aw_interact.c is not linked here): the run its fight back started is kept as
        # its own, and every end of the hold (fb_off: the stop commands and every end of a run go through finish and
        # its ended: label, a new run's reset, New Game) ends it
        text = (SRC / 'aw_interact.c').read_text(encoding='utf-8', errors='replace')
        self.assertIn('if(!AW_FightBackStart(why,sizeof(why),&fb.fighter)){', text)
        off = text[text.index('static void fb_off(void){'):]
        off = off[:off.index('\n}\n')]
        self.assertIn('unsigned mine=fb.fighter;', off)
        self.assertIn('if(mine)AW_FightBackEnd(mine);', off)
        finish = text[text.index('static void finish(const char *outcome,const char *detail){'):]
        finish = finish[:finish.index('\n}\n')]
        self.assertIn('ended:\n    ix.stage=IX_OFF;aw_interact_frame=NULL;\n    fb_off();', finish)
        reset = text[text.index('static void interact_reset(int new_game){'):]
        reset = reset[:reset.index('\n}\n')]
        self.assertLess(reset.index('fb_off();'), reset.index('memset(&fb,0,sizeof(fb));'))
        self.assertIn('int AW_InteractFightBack(void){return aw_interact_frame && ix.stage!=IX_OFF && fb.state!=FB_OFF;}',
                      text)


if __name__ == '__main__':
    unittest.main()
