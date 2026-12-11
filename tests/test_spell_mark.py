# SPDX-License-Identifier: GPL-3.0-only
"""The game's own Mark and Recall (MARK-RECALL-73, docs/MAGIC_EFFECTS.md "Mark and Recall").

Rules from OpenMW 0.53 apps/openmw/mwmechanics/spelleffects.cpp 503-536 (read, not copied): on the player alone; one
mark, the newest replacing the older; Recall with no mark does nothing; while a script disables teleporting neither
acts and the player who cast it is told sTeleportDisabled; Recall takes no followers. The hit look plays first, as
every effect's does when it lands (1351-1358). The mark's facts and the choice run natively
(tests/aga_spellmark_test.c); here the wiring: the one landing carries them out, the mark lives in the saved game's
named facts, the sounds asked are the effect's own (the Mysticism school's, the records naming none), and the debug
marks stay apart."""
import json
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def body(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_the_facts_and_the_choice(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_spellmark_test.c', [SRC / 'aw_spellmark_rules.c'], cflags=UBSAN)


class Landing(unittest.TestCase):
    def setUp(self):
        host = code('aw_mwhost.c')
        self.land = body(host, 'int AW_MwscriptLandFrom(', '#ifdef AW_COMBAT_EFFECT_MAGNITUDE')
        self.branch = body(self.land, 'if(e[i].effect==AW_EFFECT_MARK || e[i].effect==AW_EFFECT_RECALL){', 'continue;')

    def test_the_one_landing_carries_them_out_on_its_own_branch(self):
        self.assertIn('#include "aw_spellmark.h"', code('aw_mwhost.c'))
        self.assertIn('#define AW_EFFECT_MARK 60', code('aw_spellmark.h'))
        self.assertIn('#define AW_EFFECT_RECALL 61', code('aw_spellmark.h'))
        # before the magnitude and the resistance (they have neither), after a Touch or Target absorption
        self.assertLess(self.land.index('AW_CastAbsorbs('), self.land.index(self.branch))
        self.assertLess(self.land.index(self.branch), self.land.index('mag=m[i].flags&AW_MGEF_NO_MAGNITUDE'))
        self.assertIn('AW_SpellMarkLand(e[i].effect,on_player,caster==sv_player || (!caster && on_player))', self.branch)

    def test_the_hit_look_and_its_sound_asked_with_the_effect_first(self):
        # OpenMW plays the effect's hit (model and sound) as it lands, before it acts, on whoever it landed on
        self.assertLess(self.branch.index('AW_MagicHitLook(on_player?NULL:target,e[i].effect,0);'),
                        self.branch.index('AW_SpellMarkLand('))


class Sounds(unittest.TestCase):
    """The sounds Mark and Recall ask for: the hit look and the cast look are asked with the effect's own number; the
    engine's look table holds one Mysticism row (Dispel, 57), whose record names no sound of its own either, so the
    lookup by school plays the same school sounds the original plays for Mark and Recall (their MGEF records name no
    CSND, BSND, HSND or ASND: read from the three masters 2026-12-10)."""

    def test_the_sound_ids_the_records_give(self):
        import prepare_magic as pm
        self.assertEqual(pm.phase_sound({'CSND': ''}, 'cast', 'mysticism'), ('mysticism cast', False))
        self.assertEqual(pm.phase_sound({'HSND': ''}, 'hit', 'mysticism'), ('mysticism hit', False))
        self.assertEqual(pm.phase_sound({}, pm.FAIL, 'mysticism'), ('Spell Failure Mysticism', False))
        self.assertEqual(pm.phase_sound({'HSND': 'own hit'}, 'hit', 'mysticism'), ('own hit', True))   # the control

    def test_the_look_table_falls_back_to_the_school(self):
        import prepare_magic as pm
        rows = dict(pm.EFFECTS)
        self.assertEqual(rows['dispel'], 57)
        self.assertNotIn(60, rows.values())
        self.assertNotIn(61, rows.values())
        data = json.loads((ROOT / 'docs' / 'magic-parity.json').read_text(encoding='utf-8'))['rows']
        schools = {r['effect']: r['masters']['school'] for r in data if r['effect'] in (57, 60, 61)}
        self.assertEqual(schools, {57: 'Mysticism', 60: 'Mysticism', 61: 'Mysticism'})
        magic = code('aw_magic.c')
        fallback = ('if(fx<0 && AW_ActorMagicEffect(mgef,&m))for(i=0;i<table->effects;i++)'
                    'if(table->fx[i].school==m.school){fx=i;break;}')
        self.assertIn(fallback, body(magic, 'static int look_begin(', 'int AW_MagicCastLook('))
        self.assertIn(fallback, body(magic, 'int AW_MagicHitLook(', 'void AW_MagicCastLookRelease('))

    def test_recall_leaves_once_its_sounds_have_played(self):
        # the loading plaque stops every sound, so the spell's Recall waits as a door's load waits for its sound
        plaque = body(code('screen.c'), 'void SCR_BeginLoadingPlaque (void)', 'scr_disabled_for_loading = false;')
        self.assertIn('S_StopAllSounds (true);', plaque)
        scene = code('aw_scene.c')
        spell = body(scene, 'int AW_SceneSpellRecall(', 'int AW_SceneTpHold(')
        self.assertIn('#define RECALL_SOUND_HOLD 1.0', scene)
        self.assertIn('if(!Cvar_VariableValue("aw_magic_fx"))return recall_to(global,map,point,yaw,pitch,"spell Recall",0);',
                      spell)   # no looks, no sound: no wait
        self.assertIn('recall_ready=realtime+RECALL_SOUND_HOLD;', spell)
        self.assertIn('if(recall_ready && recall_held_tick())return;', scene)   # the scene tick, beside the door's
        tick = body(scene, 'static int recall_held_tick(void) {', 'int AW_SceneTpHold(')
        self.assertIn('if(!recall_to(recall_held.outdoors?recall_held.global:NULL,recall_held.map,recall_held.point,'
                      'recall_held.yaw,', ' '.join(tick.split()).replace(', ', ','))
        self.assertIn('if(realtime<recall_ready)return 1;', tick)
        self.assertIn('strcmp(door_scene(),recall_held.scene)', tick)   # a change of place first drops it
        self.assertIn('if(pending || door_ready || recall_ready)return 1;', scene)   # no door used meanwhile
        self.assertIn('door_ready=0;door_close=0;recall_ready=0;', scene)            # a restarted scene holds none

    def test_the_cast_and_the_failure_ask_with_the_spell_s_first_effect(self):
        cast = code('aw_cast.c')
        self.assertIn('looks[r]=ranges&(1<<r)?AW_MagicCastLookStart(0,first_mgef(r),r,0):0;', cast)
        release = body(code('aw_magic.c'), 'void AW_MagicCastLookRelease(', 'void AW_MagicInit(')
        self.assertIn('c->mode=MODE_FAIL;', release)   # a failed roll: the school's failure sound


class SavedGame(unittest.TestCase):
    def test_kept_in_the_named_facts_never_a_slot_never_held(self):
        glue = code('aw_spellmark.c')
        self.assertIn('aw_state_fact_get(', glue)
        self.assertIn('aw_state_fact_set(', glue)
        self.assertNotIn('AW_StateSet', glue)            # the 32 global slots are not taken
        self.assertNotIn('static aw_spellmark_t', glue)  # nothing of the mark held in memory
        for line in glue.splitlines():
            if line.startswith('static ') and '(' not in line.split('=')[0]:
                self.assertTrue(line.startswith('static unsigned long '), line)   # the report's counts only
        names = re.findall(r'"(amiwind:mark\w*)"', code('aw_spellmark_rules.c'))
        self.assertEqual(len(names), 9)
        self.assertEqual(len(set(names)), 9)
        # the kind goes to 0 first and is set last: no half mark when the facts are full
        store = body(glue, 'static int mark_store(', 'static int place_now(')
        self.assertLess(store.index('fact_put(0,0)'), store.index('fact_put(i,v[i])'))
        self.assertLess(store.index('fact_put(i,v[i])'), store.index('return fact_put(0,v[0]);'))


class Travel(unittest.TestCase):
    def test_recall_takes_nobody_and_counts_as_a_script_s_load(self):
        scene = code('aw_scene.c')
        self.assertIn('return recall_to(global,map,point,yaw,pitch,"spell Recall",0);', scene)
        route = body(scene, 'static int recall_to(', 'int AW_SceneDebugRecall(')
        self.assertIn('no_followers=1;load_scene(&r,1);no_followers=0;', route)
        self.assertIn('no_followers=1;load_scene(&r,1);no_followers=0;', body(scene, 'static int map_teleport(',
                                                                              'static void point_refused('))
        self.assertIn('load_from_capture(p,tp_cmd?AW_LOAD_TELEPORT:no_followers?AW_LOAD_SCRIPT:AW_LOAD_DOOR);', scene)

    def test_the_mark_is_the_place_dbg_mark_takes(self):
        glue = code('aw_spellmark.c')
        self.assertIn('AW_DbgMarkPlace(p,&d)', glue)
        self.assertIn('if(d.global){m->kind=AW_SPELLMARK_OUTDOORS;VectorCopy(d.ground,m->point);}', glue)

    def test_refused_while_teleporting_is_disabled_with_the_game_s_line(self):
        glue = code('aw_spellmark.c')
        self.assertIn('AW_ControlAllowed(AW_CONTROL_TELEPORTING)', glue)
        self.assertIn('AW_LevelupGameText("sTeleportDisabled",line,sizeof(line))', glue)
        self.assertIn('if(by_player)teleport_disabled_notice();', glue)
        self.assertIn('AW_MsgBoxShow(line,NULL,0);', glue)   # a timed notice, as OpenMW's messageBox
        self.assertIn("'sTeleportDisabled'", (ROOT / 'tools' / 'prepare_levelup.py').read_text(encoding='utf-8'))


class SkillUse(unittest.TestCase):
    """Only the game's own cast trains Mysticism (OpenMW CastSpell::cast: Spellcast_Success on a successful spell, none
    on a failed roll); the debug recall travels without a cast (tests/test_debug_marks.py forbids the skill there)."""

    def test_a_successful_spell_is_one_use_of_its_school_a_failed_one_none(self):
        cast = code('aw_cast.c')
        release = body(cast, 'static void cast_release(void){', 'ranges=AW_CastRanges(spell.e,spell.n);')
        use = 'if(spell.type==AW_SPELL_TYPE_SPELL)AW_LevelupUse(AW_CastSchoolSkill(spell.school),0,1);'
        self.assertIn(use, release)
        self.assertEqual(cast.count('AW_LevelupUse(AW_CastSchoolSkill('), 1)
        # after the failed roll has returned, before the effects land
        self.assertLess(release.index('if(roll>=(int)chance && chance<100){'), release.index(use))
        self.assertLess(release.index('fails++;'), release.index('casts++;'))
        self.assertLess(release.index('casts++;'), release.index(use))


class CastAfterLoad(unittest.TestCase):
    """CAST-DROPPED-AFTER-LOAD-73: a Recall cast just after an arrival is never dropped by the last map's cast lock (a
    map load starts the server clock again; the lock alone held when the new clock stood within one cast's length after
    the old map's cast)."""

    def setUp(self):
        self.cast = code('aw_cast.c')
        self.new_map = body(self.cast, 'static void lock_new_map(void){', 'static void cast_now(void){')

    def test_a_clock_that_went_back_is_a_new_map(self):
        self.assertIn('if((float)sv.time<lock_clock_seen){lock_until=0;if(pending){pending=0;looks_release(-1);}}',
                      self.new_map)
        self.assertIn('lock_clock_seen=(float)sv.time;', self.new_map)
        self.assertIn('if(lock_until>(float)sv.time+CAST_SECONDS)lock_until=0;', self.new_map)   # the old clamp kept

    def test_every_cast_and_every_frame_asks_first(self):
        now = body(self.cast, 'static void cast_now(void){', 'static void looks_release(int ok){')
        self.assertLess(now.index('lock_new_map();'), now.index('if(sv.time<lock_until || pending)return;'))
        scroll = body(self.cast, 'static int inventory_cast(', 'static void window_item(')
        self.assertLess(scroll.index('lock_new_map();'), scroll.index('if(sv.time<lock_until || pending)return 0;'))
        frame = body(self.cast, 'void AW_CastFrame(void){', 'int AW_CastCommand(void){')
        self.assertLess(frame.index('lock_new_map();'), frame.index('if(pending && sv.time>=release_at)cast_release();'))
        self.assertEqual(self.cast.count('if(lock_until>(float)sv.time+CAST_SECONDS)lock_until=0;'), 1)


class Console(unittest.TestCase):
    def test_dbg_mark_spell_reads_the_game_s_mark(self):
        marks = code('aw_dbgmark.c')
        self.assertIn('if(!Q_strcasecmp((char *)sub,"spell") && n==2){AW_SpellMarkReport();return;}', marks)
        self.assertNotIn('AW_SpellMarkLand', marks)   # the debug marks never change the game's mark
        self.assertNotIn('aw_state_fact_set', marks)

    def test_dbg_cast_spell_selects_a_known_spell_by_its_id(self):
        spell = body(code('aw_cast.c'), 'static void spell_command(int A){', '#undef ARG')
        self.assertIn('for(i=0;i<n;i++)if(AW_ActorSpellId(known[i],id,sizeof(id)) && !Q_strcasecmp(id,w))break;', spell)
        self.assertIn("else if(w[0]=='m' && w[1]>='0' && w[1]<='9')AW_CastSelect(1,Q_atoi(w+1));", spell)

    def test_built_and_shipped(self):
        self.assertIn('aw_spellmark_rules.c aw_spellmark.c', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        shipped = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        files = shipped if isinstance(shipped, list) else shipped.get('files', [])
        for name in ('engine/aga/src/aw_spellmark.c', 'engine/aga/src/aw_spellmark.h',
                     'engine/aga/src/aw_spellmark_rules.c', 'tests/aga_spellmark_test.c', 'tests/test_spell_mark.py'):
            self.assertIn(name, files)


if __name__ == '__main__':
    unittest.main()
