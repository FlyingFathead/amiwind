# SPDX-License-Identifier: GPL-3.0-only
"""One authority for an actor's health and death (ACTOR-HEALTH-STATES-74): a scan of the engine's source.

An actor's health, magicka, fatigue and death are its live record's (engine/aga/src/aw_actorstate.h), worked on in a
fight through its fight sheet; aw_actorhealth.c is the one place that reads them (aw_actorhealth.h names what each kind
of entity reads). An entity's own health field (v.health) and its deadflag are the player's and Quake's: world.qc
aw_npc sets neither for a person or creature, so a read of them for an actor answers 0 for every living resident
(EVERY-RESIDENT-SAVED-AS-HURT-74, NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74). A death asked of the fight slot alone
(AW_CombatSlotState(...) == 2) misses a body whose slot was let go and a death a script gave. A health taken from the
fight slot (AW_CombatSlotState(e, &health), AW_CombatHealthPercent) answers only while the actor fights: whole, or
nothing, for a hurt resident out of a fight.

This test refuses, outside aw_actorhealth.c, any of these four in the engine's C and QuakeC source that is not on the
allowlist below, and an allowlist row whose count no longer matches (a stale row): every row names the file, the
function, the kind (health: v.health or QuakeC .health; deadflag; slotdead: a fight slot's state compared with 2;
slothealth: a fight slot's health), the count of them there, and why it is not an actor's health or death. The fight
module (aw_combat.c) keeps its own slots' sheets and is not scanned for slothealth. AMIWIND_RUNTIME_SOURCE selects
another engine tree: against the engine before the change (v0.0.74-dev7, 3d5e8615b) it fails on the readers it moved
(aw_detect.c AW_DetectMarks, aw_interact.c and aw_tpplaces.c live_actor, aw_pathfind.c AW_PathfindAvoid, aw_actors.c
Capture and AW_ActorsCapture, aw_mwhost.c actor_dead and eleven more), and against the module's first form (before the
fight sheet's rules) on the six slot health readers (aw_anim.c health_percent, aw_glut.c state_of, aw_fall.c landed,
aw_mwhost.c AW_MwscriptLandFrom, AW_MwscriptResistReport and regen_tick)."""
import os
import re
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
MODULE = 'src/aw_actorhealth.c'

C_KINDS = (
    ('health', re.compile(r'\bv\.health\b')),
    ('deadflag', re.compile(r'\bv\.deadflag\b')),
    ('slotdead', re.compile(r'\bAW_Combat(?:Slot|Actor)State\s*\((?:[^()]|\([^()]*\))*\)\s*[!=]=\s*2\b')),
    ('slothealth', re.compile(r'\bAW_CombatSlotState\s*\([^(),]*,\s*&|(?<!int )\bAW_CombatHealthPercent\s*\(')),
)
OWN_SLOTS = ('src/aw_combat.c', 'slothealth')    # the fight module's own sheets
QC_KINDS = (
    ('health', re.compile(r'\.health\b')),
    ('deadflag', re.compile(r'\bdeadflag\b')),
)
NOT_A_FUNCTION = {'if', 'for', 'while', 'switch', 'return', 'sizeof', 'else'}


def blank_comments(text, qc=False):
    """TEXT with its comments and string literals blanked (newlines kept, so the line numbers stay)."""
    def keep_lines(m):
        return re.sub(r'[^\n]', ' ', m.group(0))
    text = re.sub(r'/\*.*?\*/', keep_lines, text, flags=re.S)
    text = re.sub(r'//[^\n]*', keep_lines, text)
    return re.sub(r'"(?:\\.|[^"\\\n])*"', lambda m: '""' + ' ' * (len(m.group(0)) - 2), text)


def scan_text(raw, rel, qc=False):
    """(file, line, function, kind, text) for every match in RAW, the text of REL."""
    lines = blank_comments(raw, qc).split('\n')
    out, func = [], '(file)'
    for no, line in enumerate(lines, 1):
        stripped = line.strip()
        if qc:
            m = re.match(r'^[\w.]+\s*\([^)]*\)\s*([A-Za-z_]\w*)\s*=', line)   # void() aw_npc = {
            if m:
                func = m.group(1)
        elif line and not line[0].isspace() and line[0] not in '}#' and '(' in line and not stripped.endswith(';'):
            m = re.match(r'^[A-Za-z_][\w\s\*\.]*?\b([A-Za-z_]\w*)\s*\(', line)
            if m and m.group(1) not in NOT_A_FUNCTION:
                func = m.group(1)
        for kind, pattern in (QC_KINDS if qc else C_KINDS):
            for _ in pattern.finditer(line):
                out.append((rel, no, func, kind, stripped[:160]))
    return out


def scan(engine):
    found = []
    for path in sorted((engine / 'src').glob('*.c')):
        rel = 'src/' + path.name
        if rel != MODULE:
            found += [hit for hit in scan_text(path.read_text(encoding='latin-1'), rel) if (hit[0], hit[3]) != OWN_SLOTS]
    for path in sorted((engine / 'qc').glob('*.qc')):
        found += scan_text(path.read_text(encoding='latin-1'), 'qc/' + path.name, qc=True)
    return found


# file function kind count | why it is not an actor's health or death (ACTOR-HEALTH-STATES-74). "the player": the
# entity is the client's (sv_player, svs.clients[0].edict, or a local p / player / you taken from them), whose health
# field is his own store.
ALLOWLIST = '''
qc/defs.qc (file) deadflag 1 | the field's definition (Quake's entity fields)
qc/world.qc aw_npc_idle health 1 | aw_player.health: the player's, an actor greets no dead player
qc/world.qc PutClientInServer health 1 | self is the player as he enters the game: his health set
src/aw_actorhealth_dbg.c entity_lines deadflag 1 | dbg actorstate: the entity's own field shown as it stands beside the record and the sheet (never taken as an actor's death)
src/aw_actorhealth_dbg.c entity_lines health 1 | dbg actorstate: the entity's own field shown as it stands beside the record and the sheet (never taken as an actor's health)
src/aw_actors.c Command slotdead 1 | chim actors kill: an entity already lying as a fight's body is not laid down again; one whose record is dead with no body yet is laid down (AW_CombatTestEngage dead)
src/aw_actors.c Command slothealth 1 | chim actors list: only its FIGHTING mark from the slot's state (the health handed back is not shown; DEAD is AW_ActorIsDead)
src/aw_actors.c Hash slothealth 1 | chim actors hash, a debug fingerprint for save and load comparisons: the fights as they stand, slot state and slot health; the records' deaths come from the change list
src/aw_alchemy.c stats_line health 1 | the player
src/aw_anim.c AW_VoiceSay health 1 | the player's health share for the voice pick (the speaker's is health_percent)
src/aw_arena.c AW_ArenaSpawn health 2 | the player, set as the arena enters
src/aw_breath.c breath_player health 2 | the player
src/aw_cast.c AW_CastFrame health 2 | the player
src/aw_cast.c cast_now health 1 | the player
src/aw_cast.c cast_release health 1 | the player
src/aw_cast.c inventory_cast health 1 | the player
src/aw_combat.c AW_CombatAggro health 1 | the player
src/aw_combat.c AW_CombatHurtPlayer health 3 | the player
src/aw_combat.c AW_CombatPhysics health 1 | the player (the fight's copy of him, you)
src/aw_combat.c AW_CombatPlayerParalyzed health 1 | the player
src/aw_combat.c AW_CombatPlayerSheet health 2 | the player's fight sheet from his entity
src/aw_combat.c begin_encounter health 2 | the player, kept for the retry
src/aw_combat.c command health 1 | the player
src/aw_combat.c hurt_say health 1 | the player (you): his health left, printed by the fight readout of what hurt him
src/aw_combat.c npc_strike health 1 | the player (you), struck
src/aw_combat.c player_strike health 1 | the player (you), striking
src/aw_combat.c shot_hit health 1 | the player (you), shot
src/aw_combat.c you_store health 1 | the player: the fight's copy written back to his entity
src/aw_corpse.c AW_CorpseActivate slotdead 1 | a body to search is the fight's body the slot draws (its pose, its items); a record's death with no body lying has nothing here to search
src/aw_corpse.c AW_CorpseCommand slotdead 1 | the bodies lying here to list: a fight's bodies, as the slot draws them
src/aw_corpse.c corpse_target slotdead 1 | the body under the crosshair: a fight's body, as the slot draws it
src/aw_debug.c hands health 1 | the player
src/aw_facetrack.c start health 1 | the player
src/aw_fall.c landed slotdead 1 | a fight's body takes no fall damage; the record's death is read two lines on (AWL_DEAD)
src/aw_fall.c scan slotdead 1 | a fight's body is tracked as it lies (LANDED), the slot's pose
src/aw_fight.c ar_ask health 1 | the player (dbg autorest: his health when the rest is asked, to judge no progress)
src/aw_fight.c ar_body health 1 | the player (dbg autorest's before and after line)
src/aw_fight.c ar_injured health 1 | the player (dbg autorest: healed is his live health against its maximum)
src/aw_fight.c autorest_frame health 1 | the player (dbg autorest: his live health for the step)
src/aw_fight.c cast_end health 1 | the player
src/aw_fight.c drink health 1 | the player
src/aw_fight.c heal_command health 1 | the player
src/aw_fight.c heal_frame health 1 | the player
src/aw_fight.c heal_status health 1 | the player
src/aw_gallery.c AW_GalleryArenaEnter health 1 | the player
src/aw_gallery.c AW_GallerySpawn health 1 | the player, put back
src/aw_gallery.c capture_game health 1 | the player, kept
src/aw_glut.c player_footsteps health 1 | the player
src/aw_glut.c state_of health 2 | the player (the speaker's share is AW_CombatHealthPercent)
src/aw_gym.c enter health 1 | the player
src/aw_gym.c fall_drop health 4 | the player
src/aw_gym.c fall_frame health 2 | the player
src/aw_gym.c gym_spawn health 2 | the player, put back
src/aw_gym.c leave health 1 | the player
src/aw_gym.c on_fall health 1 | the player
src/aw_gym.c reset health 1 | the player
src/aw_gym.c ring_frame health 1 | the player
src/aw_gym.c spar_you health 1 | the player (the spar's line and its log rows; the partner's is AW_ActorHealth or its sheet)
src/aw_gym.c state_row health 1 | the player
src/aw_hands.c AW_HandsTick health 1 | the player
src/aw_inspect.c pin_target health 1 | an entity with no actor values (no record id: not a person or creature of the game data): its own fields printed as they are; an actor's line is actor_health (sheet, record, table)
src/aw_inventory.c AW_InventoryDropHere health 1 | the player
src/aw_lava.c AW_LavaPhysics health 3 | the player
src/aw_levelup.c box_ok health 2 | the player
src/aw_levelup.c set_level health 1 | the player
src/aw_levelup.c sheet_follow health 1 | the player
src/aw_levelup.c stats_before health 1 | the player
src/aw_move.c AW_MovePlayerInputs health 1 | the player
src/aw_move.c AW_MoveSneaking health 1 | the player
src/aw_move.c paralyzed health 1 | the player
src/aw_move.c player_fall health 3 | the player
src/aw_move.c rules_on health 1 | the player
src/aw_mwhost.c AW_MwscriptStartCombat health 1 | the player as the fight's target (StartCombat from code: the gym's spar)
src/aw_mwhost.c absorb_caster health 1 | the player as an Absorb's caster
src/aw_mwhost.c crime_attack health 1 | the player
src/aw_mwhost.c fight_orders health 1 | the player as an order's target
src/aw_mwhost.c gap_call health 2 | the player
src/aw_mwhost.c host_combat health 1 | the player
src/aw_mwhost.c hurt_touching health 1 | the player's branch (an actor's is actor_world_hurt, on its record)
src/aw_mwhost.c join_fights health 1 | the player
src/aw_mwhost.c player_record health 1 | the player: his record's health from his entity
src/aw_mwhost.c player_store health 3 | the player: his entity's health from his record
src/aw_npc_parts.c body_assemble slotdead 1 | the body's drawn pose: a fight's body lies in its death frame, which the slot holds
src/aw_npc_parts.c np_frame slotdead 1 | the body's drawn pose: a fight's body lies in its death frame, which the slot holds
src/aw_opening.c AW_OpeningTick health 2 | the player
src/aw_quickchar.c finish health 1 | the player
src/aw_quickchar.c race_command health 1 | the player
src/aw_quickchar.c set_command health 1 | the player
src/aw_quickchar.c swap_command health 1 | the player
src/aw_recorder.c capture health 1 | the player
src/aw_save.c AW_SaveSpawn health 2 | a role the builder made (no reference, no record: its row keeps its health, row_of) and the player
src/aw_save.c encode_world health 1 | the player
src/aw_save.c hors_gear health 2 | the player (svs.clients[0].edict): dbg aw hors supergear refuses a dead character and gives the living one the preset's health
src/aw_save.c row_of health 1 | a role the builder made (no reference, no record): its own row holds its health
src/aw_save.c save_not_allowed health 1 | the player
src/aw_savecmd.c check_list health 1 | the player (dbg savecheck list: the bars part)
src/aw_savecmd.c check_take health 1 | the player (dbg savecheck: the bars part)
src/aw_scene.c AW_SceneLoadRoom health 1 | the player
src/aw_scene.c AW_SceneShot health 1 | the player
src/aw_scene.c AW_SceneSpawn health 2 | the player
src/aw_scene.c AW_SceneSpellRecall health 1 | the player
src/aw_scene.c AW_SceneTick health 1 | the player
src/aw_scene.c actor_use_box slotdead 1 | the use box of a body lying in its death frame, which the slot holds
src/aw_scene.c arrival_clear_tick health 1 | the player
src/aw_scene.c hors_census health 1 | the player
src/aw_scene.c load_from_capture health 1 | the player
src/aw_scene.c load_scene health 1 | the player
src/aw_scene.c map_teleport health 1 | the player
src/aw_scene.c nerevarine_start health 1 | the player
src/aw_scene.c play_spot_take health 1 | the player
src/aw_scene.c recall_to health 1 | the player
src/aw_scene.c scene_command health 1 | the player
src/aw_statswin.c AW_StatsSheet health 1 | the player
src/aw_torch.c torch_player health 1 | the player
src/aw_ui.c AW_UIHud health 1 | the player
src/aw_view.c AW_ViewFightStart health 1 | the player
src/aw_view.c AW_ViewFixedStart health 1 | the player
src/aw_view.c AW_ViewFrame health 2 | the player
src/aw_view.c AW_ViewOrbitStart health 1 | the player
src/aw_view.c body_fists_ready health 1 | the player
src/aw_view.c body_hand_layer health 1 | the player
src/aw_view.c body_ready health 1 | the player
src/aw_view.c body_stance_frame health 1 | the player
src/aw_view.c body_storm_step health 1 | the player
src/aw_view.c fight_frame health 1 | the player
src/aw_view.c parts_draws health 1 | the player
src/aw_view.c shot_start health 1 | the player
src/aw_view.c view_held health 1 | the player
src/aw_wait.c AW_RestOpen health 1 | the player
src/aw_wait.c allowed health 1 | the player
src/aw_wait.c rest_body health 1 | the player
src/aw_wait.c rest_store health 1 | the player
src/aw_worldui.c AW_InventoryOpen health 1 | the player
src/host_cmd.c Host_Give_f health 1 | Quake's give command: the player
src/host_cmd.c Host_Kill_f health 1 | Quake's kill command: the player
src/host_cmd.c Host_Savegame_f health 1 | Quake's save: the clients
src/pr_cmds.c PF_WaterMove deadflag 1 | Quake's builtin for the QuakeC's own entities: no QuakeC of ours calls it
src/pr_cmds.c PF_WaterMove health 1 | Quake's builtin for the QuakeC's own entities: no QuakeC of ours calls it
src/pr_cmds.c PF_checkclient health 1 | Quake's builtin: the clients
src/pr_cmds.c PF_newcheckclient health 1 | Quake's builtin: the clients
src/sv_main.c SV_WriteClientdataToMessage health 1 | Quake's client data: the client's own entity
src/sv_phys.c SV_Physics_Step health 1 | Quake's step physics (MOVETYPE_STEP): no entity of ours moves by it
src/sv_user.c SV_ClientThink health 1 | the player
'''


def allowlist():
    rows = {}
    for line in ALLOWLIST.strip().splitlines():
        head, _, why = line.partition('|')
        f, fn, kind, n = head.split()
        assert why.strip(), 'an allowlist row without its reason: %s' % line
        assert (f, fn, kind) not in rows, 'an allowlist row twice: %s' % line
        rows[(f, fn, kind)] = int(n)
    return rows


class ActorHealthGuardTests(unittest.TestCase):
    def test_no_actor_health_or_death_read_outside_the_module(self):
        found = scan(ENGINE)
        have = Counter((f, fn, k) for f, no, fn, k, text in found)
        allowed = allowlist()
        new = []
        for key, n in sorted(have.items()):
            if n > allowed.get(key, 0):
                where = ['%s:%d %s' % (f, no, text) for f, no, fn, k, text in found if (f, fn, k) == key]
                new.append('%s %s %s: %d, allowed %d\n    %s' % (*key, n, allowed.get(key, 0), '\n    '.join(where)))
        self.assertEqual(new, [], 'reads of an entity\'s health or death outside aw_actorhealth.c (use '
                         'AW_ActorIsDead, AW_ActorIsAlive, AW_ActorVitals, AW_ActorHealth or AW_ActorHurt; a player-only '
                         'read gets an allowlist row with its reason):\n' + '\n'.join(new))

    def test_no_stale_allowlist_row(self):
        if 'AMIWIND_RUNTIME_SOURCE' in os.environ:
            self.skipTest('another engine tree: only the new reads are judged')
        have = Counter((f, fn, k) for f, no, fn, k, text in scan(ENGINE))
        stale = ['%s %s %s: allowed %d, found %d' % (*key, n, have.get(key, 0))
                 for key, n in sorted(allowlist().items()) if have.get(key, 0) != n]
        self.assertEqual(stale, [])

    def test_the_scan_finds_what_it_must(self):
        # the patterns themselves, on known text: a read, a write, a QuakeC field, a dead slot both ways, a slot's
        # health both ways (a definition is not a read), a comment and a string skipped
        text = ('static int f(edict_t *e){\n'
                '    if(e->v.health<0)return 1;   /* e->v.health in a comment */\n'
                '    e->v.health=3;printf("v.health");\n'
                '    return AW_CombatSlotState(e,NULL)==2 || AW_CombatSlotState (e, &h) != 2 || e->v.deadflag;\n'
                '}\n'
                'int AW_CombatHealthPercent(edict_t *e) {\n'
                '    return AW_CombatSlotState(e,&h)==1 ? AW_CombatHealthPercent (e) : -1;\n'
                '}\n')
        got = [(fn, k, no) for f, no, fn, k, t in scan_text(text, 'src/x.c')]
        self.assertEqual(got, [('f', 'health', 2), ('f', 'health', 3), ('f', 'deadflag', 4), ('f', 'slotdead', 4),
                               ('f', 'slotdead', 4), ('f', 'slothealth', 4),
                               ('AW_CombatHealthPercent', 'slothealth', 7), ('AW_CombatHealthPercent', 'slothealth', 7)])

    def test_the_module_is_the_one_reader(self):
        module = (ENGINE / MODULE).read_text(encoding='latin-1') if (ENGINE / MODULE).exists() else ''
        self.assertIn('int AW_ActorIsDead(edict_t *e){', module)
        self.assertIn('if(is_player(e))return e->v.health<=0;', module)

    def test_the_step_physics_row_holds(self):
        # the reason of the sv_phys.c SV_Physics_Step row, checked (from the v0.0.74-deadquery branch's death query
        # test, NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74): no QuakeC entity and no engine code is given MOVETYPE_STEP
        # (Quake's 4), so Quake's step physics and its health test never move a person or a creature
        qc = '\n'.join(blank_comments(p.read_text(encoding='latin-1'), qc=True)
                       for p in sorted((ENGINE / 'qc').glob('*.qc')))
        self.assertTrue(re.findall(r'\.movetype\s*=\s*\d+', qc), 'the QuakeC sets no movetype: the scan read nothing')
        self.assertNotIn('4', re.findall(r'\.movetype\s*=\s*(\d+)', qc))
        self.assertNotRegex(qc, r'\.movetype\s*=\s*MOVETYPE_STEP\b')
        for path in sorted((ENGINE / 'src').glob('*.c')):
            self.assertNotRegex(blank_comments(path.read_text(encoding='latin-1')), r'movetype\s*=\s*MOVETYPE_STEP\b',
                                path.name)


if __name__ == '__main__':
    unittest.main()
