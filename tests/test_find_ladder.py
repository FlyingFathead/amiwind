# SPDX-License-Identifier: GPL-3.0-only
"""dbg interact's find ladder, LOOK and the send check (DBG-INTERACT-FIND-LADDER-75). The rules natively
(tests/aga_goto_test.c ladder_checks: the height line above, below and level, in reach or not, in view or not; the
ladder's words for every way the run has, the jump's tries or why there was none, the player's own magic named as not
tried; the half round's stands, walked, and its verdict; the jump's verdict and its line; the send check's verdicts;
LOOK's words; the proof of a use by kind; a person's other heights, tests/aga_aimpoint_test.c) and the batch
condition's parse (tests/aga_exec_test.c); here the engine's wiring: the height line once a run at the face, the
UNREACHABLE line before each of the face's three failures with their outcome words as the quest ladder reads them, a
person's other heights before the half round of a person or a door, that round after the orbit's place and the jump
after it, before that line, by the player's own keys alone, the use key's send check armed only for the face's own use
and read first by the use key, a dropped key ending the run refused before any change is watched, dbg focus and the
condition read through one function in the use key's own order, the catalogue rows, the console page, the docs and
the cost rows. Fails on an engine without them."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head):
    start = text.index(head)
    return text[start:text.index('\n}\n', start) + 3]


class FaceLines(unittest.TestCase):
    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))
        self.face = function(self.glue, 'static void face_frame(edict_t *p){')

    def test_the_height_line_once_a_run_when_the_face_first_reads_the_focus(self):
        self.assertIn('if(!ix.height_said)height_line(p,eye,distance);', self.face)
        # after the keys are the game's (no line for a run that never got them), before the focus is read
        self.assertLess(self.face.index('if(!game_has_keys()){'), self.face.index('height_line('))
        self.assertLess(self.face.index('height_line('), self.face.index('focus=focus_on_target(p,&name,&opening);'))
        line = function(self.glue, 'static void height_line(edict_t *p,const float *eye,float distance){')
        self.assertIn('ix.height_said=1;', line)
        self.assertIn('AW_InteractHeightWords(ix.aim[2]-eye[2],distance,use_reach(),', line)
        self.assertIn('place_words(p,place,sizeof(place));', line)

    def test_unreachable_before_each_of_the_three_failures(self):
        fails = [m.start() for m in re.finditer(r'fail\("(out of reach|blocked|refused)"', self.face)]
        self.assertEqual(len(fails), 3)
        self.assertEqual(self.face.count('unreachable(p,eye,distance);'), 1)
        self.assertLess(self.face.index('unreachable(p,eye,distance);'), min(fails))
        # nothing returns between the line and the failures (the if / else if / else of the three)
        between = self.face[self.face.index('unreachable(p,eye,distance);'):min(fails)]
        self.assertNotIn('return', between)
        line = function(self.glue, 'static void unreachable(edict_t *p,const float *eye,float distance){')
        self.assertIn('"%s: UNREACHABLE: %s (%s, reference %lu): %s; tried: %s; at %s; never a pass"', line)
        self.assertIn('AW_InteractLadderWords(&l,tried,sizeof(tried));', line)
        self.assertIn('place_words(p,place,sizeof(place));', line)
        # each way the run has is read from the run itself
        for field in ('l.backed=ix.backed;', 'l.stall=ix.stall_asked;', 'l.hinges=ix.hinge_try;',
                      'l.positions=ix.orb_tries;', 'l.crouched=ix.orb_crouched;'):
            self.assertIn(field, line)
        self.assertIn('ix.backing=1;ix.backed=1;', self.glue)
        self.assertIn('ix.stall_asked=1;', function(self.glue, 'static int stall_use('))

    def test_the_line_is_no_done_line_and_the_outcome_words_stay_as_the_ladder_reads_them(self):
        # tools/quest_ladder.py's IX_DONE reads "interact: done: failed: out of reach|blocked|refused"; the new line is
        # never read as a done line (it does not start "interact: done")
        ladder = (ROOT / 'tools' / 'quest_ladder.py').read_text(encoding='utf-8')
        done = ladder[ladder.index('IX_DONE = re.compile('):]
        done = done[:done.index('\n\n')]
        for words in ('out of reach', 'blocked', 'refused'):
            self.assertIn(words, done)
        self.assertNotRegex('interact: UNREACHABLE: x (thing, reference 1): y; tried: z; at w; never a pass',
                            r'^(goto|interact): done: ')


class Jump(unittest.TestCase):
    """The maintainer's list names the jump and the stamina; the outside review asks for it opt-in, with support,
    headroom and no-boost checks. Before, dbg interact had no jump: a target above was "refused" after the orbit."""

    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))
        self.face = function(self.glue, 'static void face_frame(edict_t *p){')

    def test_after_the_orbit_and_before_the_unreachable_line(self):
        self.assertIn('if(jump_on(p,eye))return;', self.face)
        self.assertLess(self.face.index('if(orbit && orbit_on(p,focus,name))return;'), self.face.index('jump_on(p,eye)'))
        self.assertLess(self.face.index('if(!ix.use){'), self.face.index('jump_on(p,eye)'))   # a use's only
        self.assertLess(self.face.index('jump_on(p,eye)'), self.face.index('unreachable(p,eye,distance);'))
        self.assertIn('case IX_JUMP:jump_frame(p,cmd);break;', self.glue)

    def test_only_when_the_word_asks_and_the_verdict_allows(self):
        on = function(self.glue, 'static int jump_on(edict_t *p,const float *eye){')
        # jump_base: 0 until a Jump effect of his own is on him, then AW_IX_JUMP_TRIES more (class OwnMagic)
        self.assertIn('ix.jump_why=AW_InteractJumpVerdict(ix.jump,ix.jumps-ix.jump_base,ix.aim[2]-eye[2],boosted(&b),', on)
        self.assertEqual(self.glue.count('ix.jump_base='), 1)
        self.assertIn('if(ix.jump_why!=AW_IX_JUMP_OK)return 0;', on)
        self.assertIn('AW_MoveSneaking(),jump_now(),ix.jump_room);', on)
        self.assertIn('ix.noorbit=a.noorbit;ix.jump=a.jump;', self.glue)
        self.assertIn('if(a.jump && !use){', self.glue)             # a goto uses nothing: refused, never ignored
        # superspeed, or a body the walk does not move (AW_BODY_UNKNOWN: noclip, a debug flight, a hold)
        self.assertIn('return b->state==AW_BODY_UNKNOWN || Cvar_VariableValue("aw_superspeed")!=0;', self.glue)

    def test_the_players_own_key_and_no_velocity_of_ours(self):
        self.assertEqual(self.glue.count('Cbuf_AddText("+jump\\n");'), 1)
        start = self.glue.index('static void jump_key(int down){')
        part = self.glue[start:self.glue.index('static void quiet_words(')]
        self.assertNotIn('velocity', part.replace('AW_MoveJumpVelocity', ''))
        self.assertIn('cmd->forwardmove=cmd->sidemove=cmd->upmove=0;', function(self.glue, 'static void jump_frame('))
        # no key outlives a run or a New Game
        self.assertEqual(self.glue.count('-jump\\n'), 3)            # the tap's release, finish, interact_reset

    def test_the_focus_read_in_the_air_and_the_fatigue_told(self):
        frame = function(self.glue, 'static void jump_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('if(target_focus(p,words,sizeof(words))){', frame)
        self.assertIn('ix.jump_found=1;', frame)
        self.assertIn('stage(IX_FACE);ix.frames=IX_FACE_FRAMES;ix.stage_at=realtime-IX_FACE_SECONDS;\n'
                      '        face_frame(p);return;', frame)       # used while still in the air, the send check after
        self.assertIn('focus_on_target(p,&name,&opening);', function(self.glue, 'static int target_focus('))
        line = function(self.glue, 'static void jump_line(const char *focus){')
        self.assertIn('AW_CombatPlayerFatigue(&max)', line)
        self.assertIn('AW_InteractJumpTryWords(ix.jumps-ix.jump_base,AW_IX_JUMP_TRIES,rise,ix.jump_before,after,', line)
        unreachable = function(self.glue, 'static void unreachable(edict_t *p,const float *eye,float distance){')
        self.assertIn('l.jumps=ix.jumps;l.jump_why=ix.jump_why;', unreachable)


class NpcAim(unittest.TestCase):
    """dbg npcaim (the outside review's heights, 2026-12-21): a counter or another person before a person's chest leaves
    the head in sight; the one aim point stays the first look and the automated fights' only one."""
    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))
        self.face = function(self.glue, 'static void face_frame(edict_t *p){')

    def test_followed_every_frame_as_the_person_stands(self):
        aim = function(self.glue, 'static int aim_now(void){')
        one, other = 'AW_AimPointOf(e,&ix.aimed);VectorCopy(ix.aimed.point,ix.aim);', \
            'if(ix.npc_at)AW_AimPointHeight(&ix.aimed,ix.npc_at,ix.aim);'
        self.assertLess(aim.index(one), aim.index(other))
        # the face and the half round work the aim out at each frame's start, before the view is turned to it
        for head in ('static void face_frame(edict_t *p){', 'static void side_frame(edict_t *p,usercmd_t *cmd){'):
            body = function(self.glue, head)
            self.assertLess(body.index('aim_now()'), body.index('set_view(p,0);'))

    def test_only_when_the_focus_is_anothers_each_height_once_before_the_half_round(self):
        look = 'if(ix.being && ix.npc_heights && ix.npc_tried+1<AW_AIMPOINT_HEIGHTS &&'
        self.assertEqual(self.glue.count(look), 1)
        self.assertLess(self.face.index('if(focus>=0){'), self.face.index(look))
        self.assertIn('ix.npc_at=++ix.npc_tried;stage(IX_FACE);return;', self.face)
        # none of them: the one aim point again for the ways after it
        back = 'if(ix.npc_at && !ix.side_found){ix.npc_at=0;VectorCopy(ix.aimed.point,ix.aim);distance=reach_of(eye);}'
        self.assertLess(self.face.index(look), self.face.index(back))
        for later in ('if(side_on(p,eye,distance))return;', 'if(jump_on(p,eye))return;', 'unreachable(p,eye,distance);'):
            self.assertLess(self.face.index(back), self.face.index(later))
        self.assertIn('ix.npc_at=ix.npc_tried=0;', function(self.glue, 'static void to_face(edict_t *p,const char *how){'))
        # at each stand of the half round too, a person's alone
        self.assertIn('if(ix.being)return ix.npc_heights && ix.aimed.kind==AW_AIMPOINT_PERSON?AW_AIMPOINT_HEIGHTS:1;',
                      function(self.glue, 'static int side_positions(void){'))
        self.assertIn('ix.npc_at=ix.being?pos:0;', function(self.glue, 'static void side_aim(edict_t *p,int pos){'))

    def test_the_setting_on_by_default_kept_by_the_run_never_saved(self):
        self.assertIn('static int npc_aim=1;', self.glue)
        self.assertIn('ix.npc_heights=npc_aim;', function(self.glue, 'static void command(int use){'))
        self.assertIn('Cmd_AddCommand("aw_npcaim",npcaim_command);', self.glue)
        self.assertNotIn('"aw_npcaim"', self.glue.replace('Cmd_AddCommand("aw_npcaim",npcaim_command);', ''))
        cmd = function(self.glue, 'static void npcaim_command(void){')
        self.assertLess(cmd.index('if(on<0){'), cmd.index('if(on<2)npc_aim=on;'))      # a wrong word changes nothing
        self.assertEqual(self.glue.count('npc_aim='), 2)

    def test_told_in_the_lines_the_row_the_page_the_docs_and_the_cost(self):
        self.assertIn('ix.npc_at?", looked at "', self.face)
        end = function(self.glue, 'static void unreachable(edict_t *p,const float *eye,float distance){')
        self.assertIn('l.being=ix.being?ix.aimed.kind:0;l.heights=ix.npc_tried+1;l.heights_off=!ix.npc_heights;', end)
        self.assertIn('%d heights of its body tried', function(self.glue, 'static const char *tried_words(void){'))
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        row = [l for l in catalogue.splitlines() if l.startswith('PLAYTESTING|npcaim|aw_npcaim|')]
        self.assertEqual(len(row), 1)
        for part in ('[on / off / true / false / 1 / 0 / status]', 'on (default)', '0.83, 0.90, 0.70', 'not saved'):
            self.assertIn(part, row[0])
        self.assertIn('| `dbg npcaim` |', (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        for words in ("A person's other heights (`dbg npcaim on|off|status`, since v0.0.75)",
                      ', looked at 0.83 of its height; the use key'):
            self.assertIn(words, dev)
        self.assertIn('`dbg npcaim`', (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8'))


class HalfRound(unittest.TestCase):
    """The maintainer's list names strafe and pivot; the outside review's cases are a person behind another and a door's
    handle behind a guard. Before, the orbit went round objects only: a person or a door hidden from the one spot the
    face stood at was "refused" there."""

    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))
        self.face = function(self.glue, 'static void face_frame(edict_t *p){')
        self.frame = function(self.glue, 'static void side_frame(edict_t *p,usercmd_t *cmd){')

    def test_after_the_orbit_before_the_jump_and_the_unreachable_line(self):
        self.assertIn('if(side_on(p,eye,distance))return;', self.face)
        at = [self.face.index(w) for w in ('if(orbit && orbit_on(p,focus,name))return;', 'if(!ix.use){',   # a use's only
                                           'side_on(p,eye,distance)', 'jump_on(p,eye)', 'unreachable(p,eye,distance);')]
        self.assertEqual(at, sorted(at))
        self.assertIn('case IX_SIDE:side_frame(p,cmd);break;', self.glue)

    def test_for_what_the_orbit_does_not_serve_and_never_with_noorbit(self):
        on = function(self.glue, 'static int side_on(edict_t *p,const float *eye,float distance){')
        self.assertIn('ix.side_why=AW_InteractSideVerdict(ix.being || ix.kind==AW_TPI_DOOR,ix.noorbit,distance,use_reach(),'
                      'flat);', on)
        self.assertIn('if(ix.side_why!=AW_IX_SIDE_RUN)return 0;', on)
        self.assertIn('if(ix.sides==SIDES_DONE)return 0;', on)      # once a run
        self.assertIn('if(ix.being || ix.kind==AW_TPI_DOOR || ix.noorbit ||', self.glue)   # the orbit's own rule, kept

    def test_the_players_own_keys_and_the_same_focus_as_the_face(self):
        self.assertIn('cmd->forwardmove=fwd*speed;cmd->sidemove=side*speed;', self.frame)
        self.assertIn('AW_InteractOrbitKeys(middle,ix.side_ring,pos,facing,', self.frame)
        self.assertEqual(self.frame.count('target_focus(p,words,sizeof(words))'), 2)   # at a stand and on the way
        # found: the face settles and reads the focus again before it uses it, and the round goes on when it is not it
        find = function(self.glue, 'static void side_find(void){')
        self.assertIn('stage(IX_FACE);', find)
        self.assertNotIn('press_use', find + self.frame)

    def test_a_blocked_strafe_is_never_a_stand_and_the_round_ends(self):
        reached = self.frame.index('if(stand>0)ix.side_right++;else ix.side_left++;')
        self.assertLess(self.frame.index('if(verdict==AW_IX_ARRIVED){'), reached)
        blocked = self.frame[self.frame.index('if(verdict!=AW_IX_GOING){'):]
        self.assertNotIn('side_right++', blocked)
        self.assertIn('side_go(p,AW_InteractSideNext(ix.side_k,1));', blocked)
        self.assertIn('walk_blocker(p,to)', blocked)
        self.assertIn('if(realtime>ix.side_began+AW_IX_SIDE_SECONDS){side_done(p,"its time ran out");return;}', self.frame)
        done = function(self.glue, 'static void side_done(edict_t *p,const char *why){')
        self.assertIn('ix.sides=SIDES_DONE;ix.side_found=0;', done)

    def test_held_while_the_player_is_down_or_a_box_is_up(self):
        for head in ('static int down_hold(usercmd_t *cmd){', 'static int box_hold(usercmd_t *cmd){'):
            self.assertIn('IX_SIDE', function(self.glue, head))
        self.assertIn('&ix.side_began,&ix.side_at,&ix.side_quiet', function(self.glue, 'void AW_InteractHold(double seconds){'))

    def test_told_in_the_ladder_the_route_and_the_docs(self):
        line = function(self.glue, 'static void unreachable(edict_t *p,const float *eye,float distance){')
        self.assertIn('l.side_why=ix.side_why;l.side_right=ix.side_right;l.side_left=ix.side_left;', line)
        self.assertIn('", half round: the focus %s after', function(self.glue, 'static void route_words('))
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        section = ' '.join(dev[dev.index('### Go to and use'):dev.index('## Which interface does what?')].split())
        for words in ('The half round', 'a person or a door', 'interact: half round:'):
            self.assertIn(words, section)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('half round', cost)


class OwnMagic(unittest.TestCase):
    """The maintainer's list of 2026-12-21 ends with the spells. Before, the ladder's line ended "not tried: the player's
    own magic", and a target up on a ledge ended at its first look ("no place on this level") with no way tried. What is
    used, how and by which policy: tests/test_ownmagic.py; which effect serves: tests/aga_goto_test.c."""

    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))
        self.on = function(self.glue, 'static int magic_on(edict_t *p,int from){')
        self.attempt = function(self.glue, 'static int magic_try(edict_t *p,const float *eye,int k,int from){')
        self.frame = function(self.glue, 'static void magic_frame(edict_t *p,usercmd_t *cmd){')

    def test_last_of_the_ladder_and_before_the_teleport(self):
        face = function(self.glue, 'static void face_frame(edict_t *p){')
        self.assertLess(face.index('if(jump_on(p,eye))return;'), face.index('if(magic_on(p,MG_FACE))return;'))
        self.assertLess(face.index('if(magic_on(p,MG_FACE))return;'), face.index('unreachable(p,eye,distance);'))
        stand = function(self.glue, 'static void no_stand(edict_t *p){')
        self.assertLess(stand.index('if(magic_on(p,MG_STAND))return;'), stand.index('if(falls_back()){'))
        # a target no place on his level reaches has its UNREACHABLE line now, before the done line
        self.assertLess(stand.index('if(ix.use)unreachable_from(p,eye,"no place on this level within the use reach");'),
                        stand.index('fail("out of reach",'))
        self.assertIn('; tried: %s%s; at %s; never a pass",verb(),',
                      function(self.glue, 'static void unreachable_from(edict_t *p,const float *eye,const char *tried){'))

    def test_where_the_walk_stalls_out_of_the_use_reach(self):
        # a target in sight across a gap never comes to the face: the straight walk to it stalls and ended "blocked"
        walk = function(self.glue, 'static void walk_frame(edict_t *p,usercmd_t *cmd){')
        magic = walk.index('if(verdict==AW_IX_STALLED && magic_on(p,MG_STALL))return;')
        self.assertLess(walk.index('stall_use(p,eye,distance,'), magic)       # the use key's focus first
        self.assertLess(walk.index('if(verdict==AW_IX_STALLED && stall_next('), magic)   # a path run's way round
        self.assertLess(magic, walk.index('if(falls_back()){'))
        self.assertLess(walk.index('unreachable_from(p,eye,tried);'), walk.index('fail("blocked","the straight walk'))
        self.assertIn('m.blocked=from==MG_STALL;', self.on)
        self.assertIn('else if(ix.mg_from==MG_STALL)start_walk(p);', self.frame)

    def test_the_default_uses_nothing(self):
        # active: before anything is asked of aw_ownmagic.c; what runs on him already serves, a Levitate by its flight
        self.assertLess(self.attempt.index('if(k==AW_IX_MAGIC_LEVITATE && AW_MoveLevitating(NULL,NULL))return magic_fly(p);'),
                        self.attempt.index('if(ix.magic.policy==AW_OM_ACTIVE){'))
        self.assertLess(self.attempt.index('if(ix.magic.policy==AW_OM_ACTIVE){'), self.attempt.index('AW_OwnMagicStart('))
        self.assertEqual(self.glue.count('AW_OwnMagicStart('), 1)
        self.assertIn('ix.magic.policy==AW_OM_ACTIVE', function(self.glue, 'static int magic_walk('))
        self.assertIn('ix.magic=a.magic;', self.glue)
        self.assertIn('if(a.magic_said && !use){', self.glue)          # a goto uses nothing: refused, never ignored
        self.assertIn('if(!ix.use || ix.spot || (ix.how==AW_IX_FLY)!=(from==MG_FLY))return 0;', self.on)

    def test_each_effect_once_and_the_focus_decides_after_it(self):
        self.assertIn('while((k=AW_InteractMagicNext(&m))!=AW_IX_MAGIC_NONE){\n        ix.mg_tried|=1u<<k;', self.on)
        # nothing here is a use: the run goes back to the face, a walk or a flight, never to the use's watch
        for text in (self.on, self.attempt, self.frame, function(self.glue, 'static int magic_fly(')):
            self.assertNotIn('press_use', text)
            self.assertNotIn('IX_USED', text)
            self.assertNotIn('finish(', text)
        self.assertIn('cmd->forwardmove=cmd->sidemove=cmd->upmove=0;', self.frame)
        self.assertIn('if(state==AW_OM_RUNS)return;', self.frame)
        self.assertIn('case IX_MAGIC:magic_frame(p,cmd);break;', self.glue)

    def test_nothing_of_it_outlives_the_run(self):
        self.assertIn('if(ix.stage==IX_MAGIC)AW_OwnMagicEnd();', function(self.glue, 'static void finish('))
        self.assertIn('AW_OwnMagicReset();', function(self.glue, 'static void interact_reset(int new_game){'))

    def test_a_stopped_flight_of_the_ladder_goes_back_to_the_face(self):
        back = function(self.glue, 'static int fly_falls_back(const char *why){')
        self.assertIn('if(ix.mg_flight && !falls_back()){', back)
        self.assertIn('ix.mg_state[AW_IX_MAGIC_LEVITATE]=AW_IX_MG_STOPPED;\n        stage(IX_FACE);\n        return 1;', back)
        # a flight on dbg levitate's own effect is still marked
        self.assertIn('if(AW_MoveDebugLevitate())ix.fly_debug=1;', function(self.glue, 'static int magic_fly('))

    def test_told_in_the_ladder_the_route_and_the_docs(self):
        self.assertIn('l.magic=AW_OwnMagicPolicyWord(ix.magic.policy);l.magics=ix.mg_state;',
                      function(self.glue, 'static void unreachable('))
        words = function(self.glue, 'static void route_words(char *out,int size){')
        self.assertIn('", own magic: %s",ix.mg_said', words)
        self.assertIn('", %ld units flown by his own Levitate"', words)
        docs = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('`magic active`', docs)
        self.assertIn('`magic any`', docs)
        row = [l for l in (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
               if '|interact|' in l]
        self.assertEqual(len(row), 1)
        self.assertIn('[magic any/NAME]', row[0])
        self.assertNotIn("not in this build's ladder", code('aw_interact_rules.c') + docs)


class SendCheck(unittest.TestCase):
    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))

    def test_the_use_key_reads_the_check_first(self):
        down = function(uncommented(code('cl_input.c')), 'void IN_AWUseDown(void) {')
        body = down[down.index('{') + 1:].lstrip()
        self.assertTrue(body.startswith('if (aw_use_gate && !aw_use_gate()) return;'), body[:80])
        self.assertIn('int (*aw_use_gate)(void);', uncommented(code('cl_input.c')))

    def test_armed_only_for_the_faces_own_use_and_cleared_at_every_end(self):
        face = function(self.glue, 'static void face_frame(edict_t *p){')
        self.assertIn('ix.send_armed=1;ix.send_refused=0;ix.send_focus[0]=0;aw_use_gate=use_gate;\n    press_use();',
                      face)
        self.assertEqual(self.glue.count('aw_use_gate=use_gate;'), 1)   # a door in the way is used without it
        self.assertEqual(self.glue.count('if(aw_use_gate==use_gate)aw_use_gate=NULL;'), 2)   # finish, New Game
        gate = function(self.glue, 'static int use_gate(void){')
        self.assertLess(gate.index('aw_use_gate=NULL;'), gate.index('return'))   # once: the key's own press
        self.assertIn('verdict=AW_InteractSendVerdict(same,game_has_keys(),same && focus<0);', gate)
        self.assertIn('focus=focus_on_target(p,&name,&opening);', gate)   # the face's own reading

    def test_a_dropped_key_ends_refused_before_any_change_is_watched(self):
        used = function(self.glue, 'static void used_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('if(ix.send_refused){', used)
        self.assertLess(used.index('if(ix.send_refused){'), used.index('if(host_framecount<ix.used_frame+2)return;'))
        self.assertLess(used.index('if(ix.send_refused){'), used.index('look(&now);'))
        self.assertIn('fail("refused","the use key was not sent: %s; the use key\'s focus then: %s"', used)


class Proof(unittest.TestCase):
    """The outside review's list (2026-12-21): READY, USED and VERIFIED are three things, never told as one another, and
    VERIFIED is the target's own result, never a change that could be another's."""
    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))
        self.used = function(self.glue, 'static void used_frame(edict_t *p,usercmd_t *cmd){')

    def test_one_line_a_use_before_its_done_line(self):
        finish = function(self.glue, 'static void finish(const char *outcome,const char *detail){')
        line = 'if(ix.use)say("%s: proof: %s: %s (%s, reference %lu): %s"'
        self.assertEqual(self.glue.count(': proof: '), 1)       # one place: no path has a proof of its own
        self.assertIn(line, finish)
        self.assertLess(finish.index(line), finish.index('"%s: done: %s: %s %s; at %s; %s; route %s"'))
        self.assertNotRegex('interact: proof: VERIFIED: x (person, reference 1): the dialogue window is its own',
                            r'^(goto|interact): done: ')

    def test_ready_at_the_press_used_once_the_key_went_out_verified_by_the_rule_alone(self):
        face = function(self.glue, 'static void face_frame(edict_t *p){')
        self.assertLess(face.index('ix.proof=AW_IX_PROOF_READY;'), face.index('press_use();'))
        # after the focus was the target: never ready before
        self.assertLess(face.index('if(focus>=0){'), face.index('ix.proof=AW_IX_PROOF_READY;'))
        self.assertEqual(self.glue.count('ix.proof=AW_IX_PROOF_READY;'), 1)
        self.assertIn('if(ix.proof==AW_IX_PROOF_READY && !ix.send_armed){', self.used)
        self.assertLess(self.used.index('if(ix.send_refused){'), self.used.index('ix.proof=AW_IX_PROOF_USED;'))
        self.assertNotIn('ix.proof=AW_IX_PROOF_VERIFIED', self.glue)     # the run never says it by itself
        self.assertEqual(self.glue.count('ix.proof=AW_InteractProof('), 1)
        self.assertIn('if(!ix.send_armed)ix.proof=AW_InteractProof(ix.kind,&ix.before,&now,ix.proof_why,', self.used)

    def test_whose_window_it_is_comes_from_the_window_itself(self):
        whose = function(self.glue, 'static int whose_window(int screen){')
        for read in ('AW_DialWindowSpeaker()', 'AW_CStripReference()', 'AW_ReaderReference()', 'edict_ref(mine)'):
            self.assertIn(read, whose)
        look = function(self.glue, 'static void look(aw_ix_seen_t *s){')
        self.assertIn('s->whose=whose_window(s->screen);', look)
        self.assertIn('AW_InteractViaDoor(AW_SceneLoadVia(),&by) && same_ref(by,ix.reference)', look)
        self.assertIn('return active?speaker:NULL;', uncommented(code('aw_dialwin.c')))
        self.assertIn('return active?book_reference:0;', uncommented(code('aw_reader.c')))
        self.assertIn('return strip?strip->reference:0;', uncommented(code('aw_cstrip.c')))
        self.assertIn('const char *AW_SceneLoadVia(void){return load_via;}', uncommented(code('aw_scene.c')))

    def test_anothers_window_ends_the_run_interrupted_never_as_its_outcome(self):
        wrong = self.used.index('if(ix.proof!=AW_IX_PROOF_VERIFIED && AW_InteractWrongWindow(ix.kind,&ix.before,&now)){')
        self.assertLess(self.used.index('ix.proof=AW_InteractProof('), wrong)
        self.assertLess(wrong, self.used.index('if(main==AW_IX_DIALOGUE && ix.being'))
        self.assertRegex(self.used[wrong:], r'^[^}]*fail\("interrupted",')
        # a word tools/quest_ladder.py knows as a failure of the step, and not one it takes for a use that may have worked
        ladder = (ROOT / 'tools' / 'quest_ladder.py').read_text(encoding='utf-8')
        done = ladder[ladder.index('IX_DONE = re.compile('):]
        self.assertIn('interrupted', done[:done.index('\n\n')])
        self.assertNotIn('interrupted', re.search(r'^USED = \(.*\)$', ladder, re.M).group(0))

    def test_told_in_the_docs(self):
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('; proof: WORD; ', [l for l in catalogue.splitlines() if '|interact|aw_goto_use|' in l][0])
        for words in ('interact: proof: VERIFIED: ', 'interact: proof: USED, not verified: ', 'interact: proof: READY, not used: ',
                      'interact: proof: never READY: ', '| `VERIFIED` |', "had another's window come up"):
            self.assertIn(words, dev)


class GymBox(unittest.TestCase):
    """The stats gym's box as a target: found through the gym's own rows, in a live and idle visit only; its opening proven
    by its own three counts; locked or trapped it is not pressed. Before, "dbg interact aw_gym_box" was "not found"."""
    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))
        self.gym = uncommented(code('aw_gym.c'))

    def test_found_in_the_gyms_own_rows_only_in_a_live_visit(self):
        thing = function(self.gym, 'int AW_GymThing(unsigned long reference,const char *id,aw_gym_thing_t *out){')
        self.assertIn('AW_GymRowOf(rows,own_rows(rows,OWN_ROWS),reference,id)', thing)
        self.assertLess(thing.index('if(!AW_GymActive())'), thing.index('AW_GymRowOf('))
        self.assertIn('return busy()?AW_GYM_THING_HELD:AW_GYM_THING_HERE;', thing)
        self.assertIn('memcpy(r+64,AW_GYM_BOX_ID,strlen(AW_GYM_BOX_ID));', self.gym)
        # the rows buffer as large as the reader's of the same rows
        self.assertIn('#define FOCUS_OWN_ROWS 4', code('aw_inventory.c'))
        self.assertRegex(self.gym, r'#define OWN_ROWS 4\s')
        self.assertRegex(self.gym, r'#define ROW_BYTES 96\s')
        self.assertIn('#define AW_GYM_ROW_BYTES 96', code('aw_gym_rules.h'))
        # nothing is looked for in the table of placements once the words name the gym's
        find = function(self.glue, 'static int find_row(int use,aw_ix_args_t *a,edict_t *p,aw_tp_place_t *row,long *count){')
        self.assertLess(find.index('if((k=gym_row(use,a,row,count))!=0){a->copy=1;return k>0;}'), find.index('COM_FOpenFile('))
        row = function(self.glue, 'static int gym_row(int use,const aw_ix_args_t *a,aw_tp_place_t *row,long *count){')
        self.assertIn('done: failed: refused: %s: a station of the stats gym runs', row)
        self.assertLess(row.index('AW_GYM_THING_HELD'), row.index('row->reference=g.reference;'))

    def test_locked_trapped_or_over_it_is_not_pressed(self):
        face = function(self.glue, 'static void face_frame(edict_t *p){')
        shut = face.index('if(ix.gym && gym_shut())return;')
        self.assertLess(face.index('ix.proof=AW_IX_PROOF_READY;'), shut)
        self.assertLess(shut, face.index('press_use();'))
        self.assertLess(shut, face.index('look(&ix.before);'))
        gate = function(self.glue, 'static int gym_shut(void){')
        self.assertIn('if(!AW_GymBoxNow(&g)){fail("interrupted","had its gym visit end before the use");return 1;}', gate)
        # the one way on is a box with no lock and no trap
        self.assertIn('if(g.lock<=0 && !g.armed)return 0;', gate)
        self.assertEqual(gate.count('return 0;'), 1)
        self.assertRegex(gate, r'fail\("refused",[^;]*;\s*return 1;')

    def test_its_own_counts_are_read_and_a_second_opening_is_waited_for(self):
        look = function(self.glue, 'static void look(aw_ix_seen_t *s){')
        self.assertIn('s->gym=ix.gym && AW_GymBoxNow(&g);', look)
        now = function(self.gym, 'int AW_GymBoxNow(aw_gym_box_now_t *out){')
        self.assertIn('out->opens=box.opens;out->tokens=box.tokens;out->carried=(long)AW_StateGet(&aw_state,AW_ITEM,id);', now)
        used = function(self.glue, 'static void used_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('!(ix.bits&AW_IX_DOOR_USED) && !now.gym) ||', used)
        over = used.index('if(ix.before.gym && !now.gym){fail("interrupted",')
        self.assertLess(over, used.index('ix.bits|=AW_InteractChanges('))
        self.assertLess(used.index('if(now.loading){'), over)

    def test_no_teleport_and_the_focus_condition_knows_it(self):
        teleport = function(self.glue, 'static void to_teleport(void){')
        self.assertLess(teleport.index('if(ix.gym){fail("not reached",'), teleport.index('aw_tp_id'))
        # auto is a walk for it and the assisted lane is left: after both were taken from the command and the session
        walk = self.glue.index('if(ix.gym){ix.lane=AW_IX_LANE_HONEST;if(a.how==AW_IX_AUTO)ix.how=AW_IX_WALK;}')
        for before in ('ix.use=use;ix.how=a.how;', 'ix.lane=lane;', 'ix.gym=!a.point && row.layer==IX_LAYER_GYM;'):
            self.assertLess(self.glue.index(before), walk)
        refs = function(self.glue, 'static int focus_refs(const char *id){')
        self.assertLess(refs.index('AW_GymThing(0,id,&thing)'), refs.index('COM_FOpenFile('))
        # its answer is given there, and outside a visit it is not kept: the next frame asks the gym again
        branch = refs[refs.index('if(own!=AW_GYM_THING_NONE){'):refs.index('COM_FOpenFile(')]
        for words in ('fc.read=own>=AW_GYM_THING_HELD;', 'fc.count=fc.read;fc.refs[0]=thing.reference;', 'return fc.count;'):
            self.assertIn(words, branch)
        placed = function(self.glue, 'static const char *placed_id(unsigned long reference,char *out){')
        self.assertLess(placed.index('if(AW_GymThing(reference,NULL,&g)>=AW_GYM_THING_HELD){'), placed.index('COM_FOpenFile('))

    def test_the_macro_holds_the_openings_and_the_refusals(self):
        macro = (ROOT / 'tests/macros/mechanics/tooling/find_gym_box.awdbg').read_text(encoding='utf-8')
        steps = [l for l in macro.splitlines() if l and not l.startswith('#')]
        self.assertEqual(sum('proof: VERIFIED: aw_gym_box' in l for l in steps), 3)
        self.assertEqual(sum('its opens (3)' in l for l in steps), 1)
        self.assertEqual(sum('interact: done: failed: ' in l for l in steps), 5)
        # after each refusal the tokens carried are counted again
        for k, l in enumerate(steps):
            if 'done: failed: refused: aw_gym_box is ' in l:
                self.assertEqual(steps[k + 1], 'assert item aw_gym_misc_dwrv_coin00 = 2')


class Look(unittest.TestCase):
    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))

    def test_one_reading_for_the_command_and_the_condition_in_the_use_keys_order(self):
        self.assertIn('Cmd_AddCommand("aw_focus",focus_command);', self.glue)
        read = function(self.glue, 'static int focus_read(ix_focus_t *l){')
        held = function(self.glue, 'static const char *held_back(void){')
        order = ['game_has_keys()', 'AW_IntroUse()', 'AW_IntroImpulse(201)!=201',
                 'AW_ControlAllowed(AW_CONTROL_PLAYER)']
        at = [held.index(w) for w in order]
        self.assertEqual(at, sorted(at))
        self.assertLess(read.index('AW_OpeningFocusReference(NULL)'), read.index('AW_SceneFocusKind()'))
        self.assertIn('aw_census_take_refused()', read)
        self.assertIn('focus_read(&l)', function(self.glue, 'int AW_InteractFocusIs('))
        self.assertIn('focus_read(&l)', function(self.glue, 'static void focus_command(void){'))
        # held back is never it
        self.assertIn('*value=it && !l.held;', function(self.glue, 'int AW_InteractFocusIs('))

    def test_a_record_id_is_matched_among_its_placements_here_never_a_part_of_them(self):
        refs = function(self.glue, 'static int focus_refs(const char *id){')
        self.assertIn('if(first>=0 && count>IX_PICK_MAX){fc.over=1;count=0;}', refs)
        self.assertIn('else fc.over=1;', refs)
        self.assertIn('return fc.over?-2:fc.count;', refs)
        # read once an id and a scene
        self.assertIn('if(fc.read && same_id(fc.id,id) && !strcmp(fc.scene,sv.name))', refs)
        names = function(self.glue, 'static int focus_names(const ix_focus_t *l,unsigned long want,const char *id){')
        self.assertIn('if((n=focus_refs(id))<0)return n;', names)
        self.assertIn('if(l->actor)return same_id(l->id,id);', names)

    def test_the_condition_reads_it(self):
        values = uncommented(code('aw_exec_values.c'))
        self.assertRegex(values, r'case AW_EXEC_W_FOCUS:\s*return AW_InteractFocusIs\(arg,value,seen,size\);')
        self.assertIn('else if(!strcmp(word[1],"focus"))s->cond=AW_EXEC_W_FOCUS;',
                      uncommented(code('aw_exec_rules.c')))


class Pages(unittest.TestCase):
    def test_the_catalogue_row_the_page_the_docs_and_the_cost(self):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        row = [r for r in rows if r.startswith('PLAYTESTING|focus|aw_focus|')]
        self.assertEqual(len(row), 1)
        self.assertLessEqual(len(row[0].encode('utf-8')), 382)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('dbg focus', page)
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### What the use key would take', dev)
        self.assertIn('interact: UNREACHABLE: ID', dev)
        self.assertIn('the use key was not sent', dev)
        self.assertIn('`focus ID` or `focus ref N`', dev)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('DBG-INTERACT-FIND-LADDER-75', cost)

    def test_the_jumps_word_on_the_row_the_page_and_in_the_docs(self):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        row = [r for r in rows if r.startswith('PLAYTESTING|interact|aw_goto_use|')]
        self.assertEqual(len(row), 1)
        self.assertIn('[jump]', row[0])
        self.assertLessEqual(len(row[0].encode('utf-8')), 382)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('[noorbit] [jump]', page)
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        section = ' '.join(dev[dev.index('### Go to and use'):dev.index('## Which interface does what?')].split())
        for words in ('- `jump`, after the target', 'fatigue', 'Acrobatics', 'dbg interact ... jump'):
            self.assertIn(words, section)


if __name__ == '__main__':
    unittest.main()
