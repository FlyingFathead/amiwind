# SPDX-License-Identifier: GPL-3.0-only
"""dbg cam fight (DBG-COMBAT-CAMERA-73): an observer camera that keeps the player and his current enemy in frame.

Its framing and ease natively in tests/aga_cam_test.c (the real aw_cam_rules.c, run by tests/test_camera_marks.py:
both whole in the picture from the camera the goal gives, behind the player on the side asked, the least distance,
the player alone at his heading, values not a number refused, the ease the shorter way round). Here the engine's
wiring: a view only (the camera writes the drawn view and nothing of the player or the game), one camera owner with
the orbit, pan and track, the enemy from the combat state (never from the debug fight commands), the ends (off, death,
a new map, the story's first person), the one test a frame while off in first person, the subcommand, the debug help
row and its page, the docs."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import console_commands_doc as doc  # noqa: E402


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


class Camera(unittest.TestCase):
    def setUp(self):
        self.view = uncommented(code('aw_view.c'))
        start = self.view.index('int AW_ViewFightActive(void)')
        self.section = self.view[start:self.view.index('int AW_ViewCamera(void) {')]

    def test_a_view_only(self):
        # nothing of the player or the game is written: no detachment, no flags, place, angles, keys or cvars
        for word in ('camera_detach(', 'v.flags=', 'v.flags =', 'v.movetype', 'v.origin[', 'VectorCopy(fight.now.focal,p',
                     'cl.viewangles[YAW]=', 'cl.viewangles[PITCH]=', 'VectorCopy(angles,cl.viewangles', 'key_dest=',
                     'Cvar_Set', 'Cbuf_', 'noclip_anglehack', 'SV_LinkEdict', 'v.angles', 'v.health=', 'S_StartSound',
                     'S_LocalSound'):
            self.assertNotIn(word, self.section, word)
        camera = function(self.section, 'static int fight_camera(void) {')
        self.assertIn('VectorMA(focal,-d,forward,r_refdef.vieworg);', camera)
        self.assertIn('VectorCopy(angles,r_refdef.viewangles);', camera)
        self.assertIn('d=AW_ViewObstacle(fight.now.distance,fraction,rules.obstacle);', camera)   # walls pull it in
        # the crosshair hidden (it would point from the camera), the HUD only with photo
        self.assertIn('owned && (orbit.active || fight.active ||', self.view)
        self.assertIn('if(owned && fight.active)return fight.photo;', self.view)

    def test_one_camera_owner(self):
        camera = function(self.view, 'int AW_ViewCamera(void) {')
        self.assertLess(camera.index('if(orbit.active)return orbit_camera();'),
                        camera.index('if(fight.active && fight_camera())return 1;'))
        orbit = function(self.view, 'int AW_ViewOrbitStart(')
        self.assertLess(orbit.index('AW_ViewFightEnd(1);'), orbit.index('camera_detach(p);'))
        self.assertEqual(self.view.count('AW_ViewFightEnd(1);    '), 2)   # the orbit's start and the shots' start
        self.assertIn('if(orbit.active)AW_ViewOrbitEnd(1);', function(self.section, 'int AW_ViewFightStart('))

    def test_the_enemy_from_the_combat_state(self):
        enemy = function(self.section, 'static edict_t *fight_enemy(edict_t *p) {')
        self.assertIn('AW_CombatEnemyNow()', enemy)
        self.assertIn('AW_CombatFighterEdicts(all,32)', enemy)
        self.assertIn('AW_CombatActorState(all[i])!=1', enemy)
        self.assertIn('AW_CombatTargetOf(all[i],&fights)', enemy)
        for word in ('npcattack', 'fightallhostiles', 'AW_CombatStart', 'AW_CombatProvoke'):
            self.assertNotIn(word.lower(), enemy.lower(), word)
        combat = uncommented(code('aw_combat.c'))
        now = function(combat, 'edict_t *AW_CombatEnemyNow(void) {')
        for part in ('!enemy', 'enemy->free', 's->f.dead', 's->state==S_DEAD', 'AW_PlayerDead()', 'enemy_until<(float)sv.time'):
            self.assertIn(part, now)
        # declared where it is used, never in aw_combat.h (the CHIM world stage keys that header)
        self.assertNotIn('AW_CombatEnemyNow', code('aw_combat.h'))
        self.assertNotIn('AW_EffectsHasFrom', code('aw_effects.h'))

    def test_the_ends_and_the_cost_while_off(self):
        frame = function(self.view, 'void AW_ViewFrame(void) {')
        # off: one test a frame, at the end of the frame, in place of the view's own chase choice
        self.assertIn('if(fight.active && fight_frame(p,dt))set_chase(1);\n    else set_chase(AW_ViewBehind(&view));', frame)
        body = frame.replace('orbit.active=fight.active=0', '')
        story = body[body.index('if(!AW_StoryViewAllowed()){'):body.index('if(distance_cvar.value')]
        self.assertEqual(body.count('fight.active') - story.count('fight.active'), 1)
        self.assertIn('Camera fight: off (the story holds the first-person view).', story)
        self.assertIn('if(p->v.health<=0 || death.stage!=AW_DEATH_NONE){AW_ViewFightEnd(1);return 0;}',
                      function(self.section, 'static int fight_frame(edict_t *p,float dt) {'))
        self.assertIn('Camera fight: off (a new map).', function(self.view, 'void AW_ViewSceneSpawn(void) {'))

    def test_the_subcommand_help_row_page_and_docs(self):
        cam = uncommented(code('aw_cam.c'))
        self.assertIn('if(!Q_strcasecmp(sub,"fight")){fight_command(n);return;}', cam)
        command = function(cam, 'static void fight_command(int argc) {')
        self.assertIn('number_arg(Cmd_Argv(i+1),8,AW_CAM_FIGHT_DISTANCE_MAX,&distance)', command)
        self.assertIn('(void)AW_ViewFightStart(distance,photo);', command)
        rows = doc.entries(doc.CATALOGUE.read_text(encoding='utf-8'))
        row = [r for r in rows if r[1] == 'cam fight']
        self.assertEqual(len(row), 1)
        group, _, handler, help_text = row[0]
        self.assertEqual((group, handler), ('VIDEO', 'aw_cam'))
        for words in ('[distance N] [photo] / status / off', 'combat state', 'no crosshair',
                      'off: one test a frame in first person'):
            self.assertIn(words, help_text)
        self.assertIn('`dbg cam fight`', (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        marks = (ROOT / 'docs' / 'CAMERA_MARKS.md').read_text(encoding='utf-8')
        self.assertIn('## Fight', marks)
        self.assertIn('- [Fight](#fight)', marks)
        self.assertIn('`dbg cam fight`', (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8'))
        self.assertIn('`dbg cam fight`', (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
