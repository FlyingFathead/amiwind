# SPDX-License-Identifier: GPL-3.0-only
"""Every actor's footsteps (PLAYER-FOOTSTEPS-OPTION-SILENT-70, STEP-CUTS-BODY-CHANNEL-SOUNDS-70; docs/ANIMATION.md
"Footstep sounds").

tests/aga_footsteps_test.c runs the real engine parts (aw_glut.c: the player's own steps; aw_anim.c: the NPCs' and the
creatures'; aw_door_audio.c: a load door's sounds; snd_dma.c: the entity channels) over the walk of the v0.0.70-dev4
session in Arrille's Tradehouse, on a voice table the builder makes from synthetic masters with the step sounds
converted, and, when AMIWIND_FOOTSTEPS_ID1 names a build's image id1 folder (its npc-voices.lut and door-sounds.txt),
on that build's own tables. The source rules beside it: the player's steps stay off by default, every actor's steps
play on the one feet channel, and no other sound of the engine uses that channel."""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
for _p in (ROOT / 'tools', ROOT / 'src'):          # src ends first (TEST-WORKER-SYSPATH-32)
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import test_aga_native_source as native  # noqa: E402

UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
SOURCES = ('aw_glut.c', 'aw_anim.c', 'aw_door_audio.c', 'snd_dma.c', 'mathlib.c', 'aw_textdef.c')
# the step sounds the engine plays by name (tools/greeting_lut.py SOUND_SLOTS) and the generic creature foot
STEP_SOUNDS = {'FootBareLeft': 'Fx\\foot\\bareleft.wav', 'FootBareRight': 'Fx\\foot\\bareright.wav',
               'FootWaterLeft': 'Fx\\foot\\waterleft.wav', 'FootWaterRight': 'Fx\\foot\\waterright.wav',
               'Swim Left': 'Fx\\foot\\swimleft.wav', 'Swim Right': 'Fx\\foot\\swimright.wav',
               'Default Foot': 'Fx\\foot\\default.wav'}
DOORS = ('AWSFX2\n'
         'p doors/d0123456789abcdef.wav doors/dfedcba9876543210.wav 1.000000 1.000000 1.183764 1.387029\n'
         '100 0\n')


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def fixture_table(folder):
    """The builder's voice table (tools/greeting_lut.py) of synthetic masters: test_greeting_lut's NPCs and topics, the
    step sounds as SOUN records, a rat walking on the generic foot, every step file converted by the media stage."""
    import greeting_lut as G
    import test_greeting_lut as GL
    from npc_anim import voice_pool_name
    data = folder / 'Data Files'
    data.mkdir(parents=True)
    (data / 'Morrowind.esm').write_bytes(GL.esm(
        [GL.soun(name, file) for name, file in STEP_SOUNDS.items()] +
        [GL.crea('rat', 'r\\rat.nif'), GL.sndg('default left', '', 0, 'Default Foot'),
         GL.sndg('default right', '', 1, 'Default Foot')]))
    media = folder / 'media'
    media.mkdir()
    entries = [{'category': 'effects', 'status': 'included', 'frames': 4961,
                'source': 'sound/' + file.replace('\\', '/').casefold(), 'path': 'sound/' + voice_pool_name(file)}
               for file in STEP_SOUNDS.values()]
    (media / 'media-coverage.json').write_text(json.dumps({'entries': entries}), encoding='utf-8', newline='\n')
    sound = G.sound_table(data, voice_pool_name, media)
    raw, _ = G.build(GL.kinds(), GL.TOPICS, sound=sound, lengths=G.media_lengths(media))
    path = folder / G.NAME
    path.write_bytes(raw)
    return path


def closing_door(doors):
    """A load door reference of a door-sounds.txt (AWSFX2) whose closing sound lasts over a second."""
    pairs, lines = [], Path(doors).read_text(encoding='utf-8').splitlines()
    assert lines and lines[0] == 'AWSFX2', lines[:1]
    for line in lines[1:]:
        words = line.split()
        if words and words[0] == 'p':
            pairs.append(words[1:])
        elif len(words) == 2:
            pair = pairs[int(words[1])]
            if pair[1] != '-' and float(pair[5]) > 1:
                return words[0]
    raise AssertionError('no door with a closing sound over a second in ' + str(doors))


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class FootstepsNative(unittest.TestCase):
    def run_on(self, table, doors, door, creature):
        native.NativeSourceTests().compile_run('aga_footsteps_test.c', [SRC / n for n in SOURCES],
                                               defines=['AW_TEXTDEF_HOST_TEST'], cflags=UBSAN,
                                               arguments=[str(table), str(doors), door, creature])

    def test_every_actors_steps_on_the_builders_table(self):
        # the player's steps play every stride walked, left and right in turn (bare feet, wading, swimming), never in
        # the air or standing still; the water is looked at only when a step is due; a step never cuts a load door's
        # closing sound or a landing of the same actor; NPCs and creatures step on the same channel
        with tempfile.TemporaryDirectory(prefix='amiwind-footsteps-') as tmp:
            table = fixture_table(Path(tmp))
            doors = Path(tmp) / 'door-sounds.txt'
            doors.write_text(DOORS, encoding='utf-8', newline='\n')
            self.run_on(table, doors, closing_door(doors), 'rat')
        # the same walk on a build's own voice table and door table when AMIWIND_FOOTSTEPS_ID1 names its image id1
        # folder (read only; the v0.0.70-dev4 image's passed): no build volume in the gate, so nothing more there
        id1 = os.environ.get('AMIWIND_FOOTSTEPS_ID1')
        if id1:
            with self.subTest(build=id1):
                id1 = Path(id1)
                self.run_on(id1 / 'npc-voices.lut', id1 / 'door-sounds.txt', closing_door(id1 / 'door-sounds.txt'),
                            'rat')


class FootstepsSource(unittest.TestCase):
    def test_the_players_steps_stay_off_by_default(self):
        # the maintainer's rule (31 October 2026, again 29 November 2026): an option, off by default, saved
        self.assertIn('static cvar_t player_steps={"aw_player_footsteps","0",true};', code('aw_glut.c'))
        self.assertIn('static cvar_t footsteps={"aw_npc_footsteps","1",true};', code('aw_anim.c'))   # NPCs: on

    def test_every_actors_steps_on_the_feet_channel_and_nothing_else_there(self):
        # STEP-CUTS-BODY-CHANNEL-SOUNDS-70: the player's, the NPCs' and the creatures' steps on one channel of their
        # own; every other sound start of the engine names another channel
        feet = int(re.search(r'#define AW_ANIM_FEET_CHANNEL (\d+)', code('aw_anim.h')).group(1))
        self.assertTrue(0 <= feet <= 7 and feet not in (0, 2, 4, 5))      # the protocol's bits; auto, voice, body, scripts
        users = {}
        for path in sorted(SRC.glob('*.c')):
            text = code(path.name)
            if 'AW_ANIM_FEET_CHANNEL' in text:
                users[path.name] = text.count('AW_ANIM_FEET_CHANNEL')
            for m in re.finditer(r'\b(?:S_StartSound|SV_StartSound)\s*\(([^,]+),\s*(\w+)\s*,', text):
                self.assertNotEqual(m.group(2), str(feet), '%s: %s' % (path.name, m.group(0)))
            for m in re.finditer(r'#define\s+(\w*CHAN\w*)\s+(\d+)\b', text):
                self.assertNotEqual(int(m.group(2)), feet, '%s: %s' % (path.name, m.group(0)))
        self.assertEqual(sorted(users), ['aw_anim.c', 'aw_glut.c'])
        steps = code('aw_glut.c').split('static void player_footsteps(void) {', 1)[1].split('\n}', 1)[0]
        self.assertIn('S_StartSound(1,AW_ANIM_FEET_CHANNEL,sfx,', steps)
        emit = code('aw_anim.c').split('static void emit(void *context,int kind) {', 1)[1].split('\n}', 1)[0]
        self.assertIn('SV_StartSound(emitting.e,AW_ANIM_FEET_CHANNEL,', emit)
        self.assertIn('kind<AW_ANIM_EVENT_KINDS?AW_ANIM_FEET_CHANNEL:4', emit)   # a creature's land key: the body


if __name__ == '__main__':
    unittest.main()
