# SPDX-License-Identifier: GPL-3.0-only
"""The walk's recovery over the validated stretches (GOTO-VALIDATED-ROUTE-RECOVERY-77; docs/WAYPOINT_PATHS.md "The
validated stretches" and "What a walk does with it", engine/aga/src/aw_routenet.h, the controller in aw_interact.c).

The table: tests/route_stretches_fixture.py writes it from the header's words (an independent writer), the good table
and every damaged, older, newer, short and missing one; natively (tests/aga_routenet_test.c, aw_routenet_rules.c,
and aw_route_rules.c for the waypoint files a route row's points hash counts) the reader reads the good one back cell by cell, piece by piece and sample by sample, refuses the whole table
or the one cell as the header says, and reads a table that starts inside a bigger file. Here also: the layout's
numbers are the same in the header, the fixture writer and the page; the engine builds the reader and the release
carries it."""
import os
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

import route_stretches_fixture as fx
import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def defines(text):
    return {m.group(1): m.group(2) for m in re.finditer(r'^#define (AW_VS_\w+) (\S+)', text, flags=re.M)}


class Layout(unittest.TestCase):
    def test_the_header_the_writer_and_the_page_agree(self):
        d = defines(code('aw_routenet.h'))
        self.assertEqual(d['AW_VS_MAGIC'], '"AWVS"')
        for name, value in (('VERSION', fx.VERSION), ('HEADER', fx.HEADER), ('CELL', fx.CELL), ('ROUTE', fx.ROUTE),
                            ('PIECE', fx.PIECE), ('SAMPLE', fx.SAMPLE), ('CELL_SIDE', fx.SIDE)):
            self.assertEqual(int(d['AW_VS_' + name]), value, name)
        self.assertEqual(int(d['AW_VS_REVERSE'], 16), fx.REVERSE)
        self.assertEqual(int(d['AW_VS_SWIM'], 16), fx.SWIM)
        # a route's stem is a waypoint name: the engine's and the library's limit, not a shorter one of the table's
        waypoint = re.search(r'^#define AW_WAYPOINT_NAME (\d+)', code('aw_route_rules.h'), flags=re.M)
        self.assertEqual(int(d['AW_VS_NAME']), int(waypoint.group(1)))
        self.assertEqual(int(d['AW_VS_NAME']), fx.NAME)
        awpoint = (ROOT / 'tools' / 'awpoint.py').read_text(encoding='utf-8')
        self.assertIn('NAME_MAX = %d ' % (fx.NAME - 1), awpoint)
        self.assertEqual(fx.ROUTE, fx.NAME + 12)
        page = (ROOT / 'docs' / 'WAYPOINT_PATHS.md').read_text(encoding='utf-8')
        section = page[page.index('## The validated stretches'):page.index('## Trying a route in a playtest')]
        self.assertIn('`id1/route-stretches.lut`', section)
        for part, size in (('Header', fx.HEADER), ('Cell rows', fx.CELL), ('Route rows', fx.ROUTE),
                           ('Pieces', fx.PIECE), ('Samples', fx.SAMPLE)):
            self.assertRegex(section, r'\| %s \| %d\b' % (part, size), part)
        self.assertIn('big-endian', section)
        self.assertIn('32 + 16 x cells + 52 x routes + 16 x pieces + 6 x samples', section)
        # the trail's z is the player's origin, never a floor
        self.assertIn("A sample's z is the player's origin", section)
        self.assertIn("player's origin as the trail holds it", code('aw_routenet.h'))
        self.assertIn('- [The validated stretches](#the-validated-stretches)', page)

    def test_the_fixture_is_the_layout(self):
        data = fx.good()
        magic, version, spacing, cells, routes, stretches, pieces, samples, rows = struct.unpack_from(
            '>4sHHIIIIII', data)
        self.assertEqual((magic, version, spacing, cells, routes, stretches, pieces, samples),
                         (b'AWVS', 1, 64, 3, 2, 2, 3, 7))
        self.assertEqual(len(data), fx.HEADER + cells * fx.CELL + routes * fx.ROUTE + pieces * fx.PIECE +
                         samples * fx.SAMPLE)
        self.assertEqual(rows, fx.fnv1a(data[fx.HEADER:fx.HEADER + cells * fx.CELL + routes * fx.ROUTE]))
        self.assertEqual(fx.fnv1a(b'a'), 0xe40c292c)
        # cells sorted by x then y; blocks one after another to the end
        rows_ = [struct.unpack_from('>hhIII', data, fx.HEADER + fx.CELL * k) for k in range(cells)]
        self.assertEqual([r[:2] for r in rows_], [(-1, -8), (-1, -7), (0, -7)])
        at = fx.HEADER + cells * fx.CELL + routes * fx.ROUTE
        for cx, cy, start, size, h in rows_:
            self.assertEqual(start, at)
            self.assertEqual(h, fx.fnv1a(data[start:start + size]))
            at += size
        self.assertEqual(at, len(data))

    def test_a_route_row_hashes_its_points_only(self):
        """the route row's hash is its points' (aw_routenet.h): a proofread title or note keeps a route's walks"""
        _stem, h, size, n = fx.route_row('x', [(-3000, -500, 0), (-3000, -1500, 0)])
        self.assertEqual((h, size, n), (fx.fnv1a(b'-3000 -500 0\n-3000 -1500 0\n'), 27, 2))
        for stem, points in fx.ROUTE_POINTS:
            text = fx.point_lines(points)
            self.assertIn((stem, fx.fnv1a(text), len(text), len(points)), fx.ROUTES)
        self.assertIn("the route's points hash", code('aw_routenet.h'))
        page = (ROOT / 'docs' / 'WAYPOINT_PATHS.md').read_text(encoding='utf-8')
        self.assertIn('the FNV-1a hash of its points', page)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Reader(unittest.TestCase):
    def test_the_reader_on_good_damaged_old_newer_and_missing_tables(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, (data, _verdict, _cells) in fx.variants().items():
                if data is not None:
                    (Path(tmp) / (name + '.lut')).write_bytes(data)
            # the table builder's own test writer's tables too, with the verdicts its reader gives them
            crossed = Path(tmp) / 'crossed'
            crossed.mkdir()
            names = fx.crossed(crossed)
            self.assertGreaterEqual(len(names), 24)
            # and the waypoint files its routes were made from: each row the points hash of its file, read by the
            # engine's own reader (aw_route_rules.c)
            self.assertEqual(sorted(n for n in names if n.endswith('.awpoint')),
                             ['road_one.awpoint', 'seyda_neen_to_pelagi_2.awpoint'])
            native.NativeSourceTests().compile_run('aga_routenet_test.c', [SRC / 'aw_routenet_rules.c',
                                                                           SRC / 'aw_route_rules.c'],
                                                   cflags=UBSAN, arguments=(tmp, str(crossed)))

    def test_the_reader_compiles_with_the_own_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            native.tree_project_version().generate_native(ROOT / 'VERSION', Path(tmp))
            r = subprocess.run(['cc', '-fsyntax-only', '-std=gnu89', '-Wall', '-Wextra', '-Wno-unused-parameter',
                                '-Wno-missing-field-initializers', '-Wsign-compare', '-Wshadow',
                                '-Wmissing-prototypes', '-include', str(ROOT / 'tests/aga_test_files.h'),
                                '-I' + tmp, '-I' + str(SRC), str(SRC / 'aw_routenet_rules.c')],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            own = [l for l in r.stderr.splitlines() if 'warning:' in l and 'aga_test_files' not in l]
            self.assertEqual(own, [])


def body(text, head):
    """the function whose definition starts with HEAD (a literal), to its closing brace at the line's start"""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def recovery_block(text):
    """the recovery's own functions in aw_interact.c (between its heading and the next unit's comment)"""
    start = text.index('/* ---- THE RECOVERY OVER THE VALIDATED STRETCHES')
    return text[start:text.index('/* ---- THE ROADS THAT PASSED IN PLAY', start)]


STUCK = '/* ---- THE STUCK WALK'


def roads_block(text):
    """the roads' own functions (WALK-STUCK-NEAREST-ROAD-77), which follow the recovery's"""
    start = text.index('/* ---- THE ROADS THAT PASSED IN PLAY')
    return text[start:text.index(STUCK, start)]


def stuck_block(text):
    """the walk that is stuck and goes to a road, which follows them"""
    start = text.index(STUCK)
    return text[start:text.index('/* OPENING-HATCH-OUT-OF-REACH-DEV1-76:', start)]


def uncommented(text):
    return re.sub(r'/\*.*?\*/', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), text, flags=re.S)


class Controller(unittest.TestCase):
    """the walk's side (aw_interact.c): where a stalled waypoint walk offers its end to the recovery, and what the
    recovery may and may not do. On 06d4d03207 (v0.0.77-dev3) none of it is there: every blocked end below ends the
    walk at once"""

    def setUp(self):
        self.text = code('aw_interact.c')
        self.rv = uncommented(recovery_block(self.text))
        self.rd = uncommented(roads_block(self.text))
        self.rs = uncommented(stuck_block(self.text))

    def test_the_three_blocked_ends_offer_the_recovery_first_with_their_own_words(self):
        """no way on the local route's widest lattice, its stalls spent, the walk to the point stalled: each formats
        its own blocked words as before, offers them to the recovery, and ends with exactly them when it does not
        take over"""
        no_way = body(self.text, 'static void lr_no_way(edict_t *p){')
        self.assertRegex(no_way, r'if\(rv_blocked\(p,end,sizeof\(end\)\)\)return;[^\n]*\n\s*lr_blocked\(p,"%s",end\);')
        self.assertIn('"no way to %s within the local route\'s lattices (the widest %d by %d points %ld apart, "', no_way)
        stalls = body(self.text, 'static void local_frame(edict_t *p,usercmd_t *cmd){')
        self.assertRegex(stalls, r'if\(rv_blocked\(p,end,sizeof\(end\)\)\)return;[^\n]*\n\s*lr_blocked\(p,"%s",end\);')
        self.assertIn('"the local route stopped %ld from its goal after %d plan%s and %d stall%s, in the "', stalls)
        spot = body(self.text, 'static void spot_frame(edict_t *p,usercmd_t *cmd){')
        self.assertRegex(spot, r'if\(rv_blocked\(p,end,sizeof\(end\)\)\)return;[^\n]*\n\s*fail\("blocked","%s",end\);')
        self.assertIn('"the walk to the point stopped %ld from it, in the way: %s"', spot)
        # three callers, no other
        self.assertEqual(len(re.findall(r'\brv_blocked\(p,', uncommented(self.text))), 3)
        # the recovery's own way to an entry is its own: its no way and its stall are a Retry, never the walk's end
        self.assertRegex(no_way, r'if\(ix\.lr_end==LR_END_RV\)\{\s*rv_retry\(')
        self.assertRegex(stalls, r'if\(ix\.lr_end==LR_END_RV\)\{rv_retry\(')
        reached = body(self.text, 'static void lr_end_reached(edict_t *p){')
        self.assertRegex(reached, r'if\(ix\.lr_end==LR_END_RV\)\{\s*if\(rv && rvs\.state==RV_APPROACH\)rv_arrived\(p\);')

    def test_only_the_honest_lane_of_an_outdoor_waypoint_walk(self):
        wanted = body(self.text, 'static int rv_wanted(void){')
        for need in ('wp.on', 'rt.r.points', 'ix.spot', 'ix.path', '!ix.map[0]', '!ix.far', '!wp.interior',
                     '!wp.finding', '!wp.use_run', '!falls_back()', 'outdoors()'):
            self.assertIn(need, wanted, need)
        blocked = body(self.text, 'static int rv_blocked(edict_t *p,char *end,int size){')
        self.assertIn('!rv_wanted()', blocked)
        self.assertIn('rvs.table<0', blocked)   # no table this session: the walk's own end at once

    def test_it_never_counts_a_point_moves_the_route_or_the_player(self):
        """his limits: no teleport, no forced position, no skipped waypoint, no relaxed arrival; only the walk's own
        check counts a point"""
        for banned in ('finish(', 'point_credit(', 'rt.point', 'route_next(', 'points_walked', 'to_teleport(',
                       'SV_LinkEdict', 'v.origin[0]=', 'v.origin[1]=', 'v.origin[2]=', 'VectorCopy(rv',
                       'AW_LR_FRAME_TRACES', 'AW_LR_PLAN_TRACES', 'AW_LR_GAIN', 'lr_reach=', 'AW_PathfindLocalBegin(',
                       'wp.leg_first', 'ix.leg=', 'ix.legs='):
            self.assertNotIn(banned, self.rv, banned)
            # the roads' ground check has a search of its own, one, while the player stands; the rest holds for it too
            self.assertEqual(self.rd.count(banned), 1 if banned == 'AW_PathfindLocalBegin(' else 0, banned)
            self.assertNotIn(banned, self.rs, banned)      # nor the walk that is stuck: it follows by the recovery's frame
        # the forced-position forms: nothing is copied or written into the player's origin
        for block in (self.rv, self.rd, self.rs):
            self.assertNotRegex(block, r'VectorCopy\([^;]*,\s*p->v\.origin\)')
        # the entry is approached and the point owed walked by the walk's own local route (its search, its budgets)
        approach = body(self.text, 'static void rv_approach(edict_t *p){')
        self.assertIn('lr_start(p,rv->w.u.follow[0],1,reach,LR_END_RV,', approach)
        rejoin = body(self.text, 'static void rv_rejoin(edict_t *p){')
        self.assertIn('lr_target(p,"from a validated stretch\'s exit");', rejoin)
        self.assertIn('rv_free();', rejoin)
        # the only ends it makes itself: its tries spent (blocked, the walk's own words first) and the interruptions
        self.assertNotIn('fail(', self.rd)    # the roads end no walk
        # one that is stuck ends as it would have before the roads were asked, blocked or not reached, never as reached
        self.assertEqual(re.findall(r'\bfail\(.*', self.rs), ['fail(rvs.how,"%s; roads: %s",rvs.end,why);'])
        fails = re.findall(r'\bfail\("([^"]*)"', self.rv)
        self.assertEqual(sorted(set(fails)), ['interrupted', 'missing reference'])      # and the one it stands for, below
        self.assertIn('fail(how,"%s; recovery: %s",rvs.end,', self.rv)
        self.assertIn('const char *how=rd.stuck?rvs.how:"blocked";', self.rv)
        self.assertEqual(len(re.findall(r'\brvs\.how=', self.text)), 1)    # set for a stuck walk alone
        # the join is the walk's own reach on the level, never wider
        joined = body(self.text, 'static void rv_arrived(edict_t *p){')
        self.assertIn('reach=AW_RoutePointReach(p->v.maxs[0],walk_speed(),(float)host_frametime);', joined)
        self.assertIn('why=AW_VSJoin(flat,dz,reach,most,', joined)

    def test_a_recovery_that_stalls_is_a_retry_never_recovered_again(self):
        """off the stretch's line, no way made along it, not joined, no way to its entry: each a Retry (a person in the
        way waited for first, as the walk waits); the follow's end is the hand-back, never a point counted"""
        frame = body(self.text, 'static void rv_frame(edict_t *p,usercmd_t *cmd){')
        self.assertRegex(frame, r'if\(off>AW_LR_OFF_TRACK\)\{[^}]*rv_retry\(p,"off the stretch\'s line",how\);')
        self.assertRegex(frame, r'if\(being>0 && ix\.waits<AW_PF_WAITS\)\{wait_for\(p,what,being\);return;\}[^\n]*\n'
                                r'\s*rv_retry\(p,"no way made along the stretch')
        self.assertIn('if(st==AW_LR_FOLLOW_END){rv_rejoin(p);return;}', frame)
        self.assertNotIn('stall_next(', frame)   # the walk's stall would plan the walk's own way: the stretch dropped
        joined = body(self.text, 'static void rv_arrived(edict_t *p){')
        self.assertRegex(joined, r'if\(why!=AW_VS_JOIN_OK\)\{[^}]*rv_retry\(p,"not joined at its entry",how\);')
        blocked = body(self.text, 'static int rv_blocked(edict_t *p,char *end,int size){')
        self.assertIn('if(rvs.state==RV_DONE || rvs.table<0 || !rv_wanted())return 0;', blocked)

    def test_the_budgets_and_the_search_are_untouched(self):
        lr = code('aw_localroute.h')
        self.assertIn('#define AW_LR_FRAME_TRACES 16 ', lr)
        self.assertIn('#define AW_LR_PLAN_TRACES 3000 ', lr)
        self.assertIn('#define AW_LR_GAIN 32.0f ', lr)
        self.assertIn('#define AW_LR_REPLANS 8 ', lr)
        # three tries a point owed, the ladder's rungs
        d = defines(code('aw_routenet.h'))
        self.assertEqual(int(d['AW_VS_TRIES']), 3)
        retry = body(self.text, 'static void rv_retry(edict_t *p,const char *what,const char *why){')
        self.assertIn('if(rvs.tries>=AW_VS_TRIES)', retry)
        consult = body(self.text, 'static int rv_consult(edict_t *p){')
        self.assertIn('for(rung=0;rung<AW_VS_RUNGS && rv->w.ncells;rung++){', consult)
        self.assertRegex(consult, r'if\(rv->w\.nout>0\)break;')
        self.assertIn('rvs.tried[rvs.ntried++]=rv->e.stretch;rvs.tries++;', consult)

    def test_its_block_is_allocated_at_a_consult_and_freed_with_every_end(self):
        text = uncommented(self.text)
        # the recovery's, and the one of a walk that is stuck, which takes it when there is none and frees it as it does
        allocated = r'\bAW_TryMalloc\(sizeof\(\*rv\)\)'
        self.assertEqual([len(re.findall(allocated, t)) for t in (self.rv, self.rd, self.rs, text)], [1, 0, 1, 2])
        self.assertIn('!rv && !(rv=(rv_t *)AW_TryMalloc(sizeof(*rv)))', self.rs)
        for end in ('static void rs_end(const char *why){', 'static void rs_followed(edict_t *p){',
                    'static void rs_retry(edict_t *p,const char *what,const char *why){'):
            self.assertIn('rv_free();', body(self.text, end), end)
        self.assertIn('typedef char rv_block_within_its_bound[(long)sizeof(rv_t)+AW_VS_FILE_BUFFER<=AW_VS_WORK_MOST?'
                      '1:-1];', text)
        ended = text[text.index('ended:\n'):]
        ended = ended[:ended.index('\n}\n')]
        self.assertIn('rv_reset();', ended)
        self.assertRegex(text, r'memset\(&ix,0,sizeof\(ix\)\);\s*AW_PathfindLeaveOutClear\(\);\s*rv_reset\(\);')
        self.assertRegex(body(text, 'static void interact_reset(int new_game){'),
                         r'AW_PathfindTrailClear\(\);\s*rv_reset\(\);')
        self.assertIn('static void rv_free(void){if(rv){free(rv);rv=NULL;}}', text)
        # the table's stdio buffer is the small one, and only for the open; the file closed on every way out once open
        consult = body(text, 'static int rv_consult(edict_t *p){')
        self.assertIn('com_fopen_buffer=AW_VS_FILE_BUFFER;size=COM_FOpenFile("route-stretches.lut",&f);'
                      'com_fopen_buffer=0;', consult)
        opened = consult[consult.index('base=ftell(f);'):consult.index('    fclose(f);\n')]
        for line in opened.splitlines():
            if 'return' in line:
                self.assertIn('fclose(f)', line, line)

    def test_a_fight_holds_it_with_the_keys_let_go_and_its_clocks_stopped(self):
        hold = body(self.text, 'static void rv_hold(edict_t *p,int after){')
        self.assertIn('stop_run_key();', hold)
        frame = body(self.text, 'static void rv_frame(edict_t *p,usercmd_t *cmd){')
        self.assertTrue(frame.split('\n')[2].strip().startswith('cmd->forwardmove=0;cmd->sidemove=0;cmd->upmove=0;'))
        held = body(self.text, 'static void rv_hold_frame(edict_t *p){')
        self.assertIn('AW_VSFightHold(AW_PlayerInCombat(),player_down(),held,nearest)', held)
        self.assertIn('AW_InteractHold(held);', held)
        clocks = body(self.text, 'void AW_InteractHold(double seconds){')
        self.assertIn('if(rv && rv->best_at!=0)rv->best_at+=seconds;', clocks)
        self.assertIn('if(rvs.fight_from!=0)rvs.fight_from+=seconds;', clocks)

    def test_its_stage_is_a_walking_stage_and_a_map_border_keeps_it(self):
        self.assertRegex(self.text, r'IX_SIDE,IX_JUMP,IX_MAGIC,IX_MOVERS,IX_DOOR,IX_LOCAL,IX_RECOVER\};')
        self.assertIn('"recovering along a validated stretch"};', self.text)
        self.assertIn('case IX_RECOVER:rv_frame(p,cmd);break;', self.text)
        self.assertIn('ix.stage!=IX_SIDE && ix.stage!=IX_RECOVER)return 0;', self.text)
        self.assertIn('ix.stage==IX_LOCAL || ix.stage==IX_SIDE || ix.stage==IX_RECOVER;', self.text)
        frame = body(self.text, 'static void rv_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('if(cross_now())return;', frame)
        cross = body(self.text, 'static void cross_frame(edict_t *p,usercmd_t *cmd){')
        self.assertRegex(cross, r'if\(rv_crossed\(p\)\)return;\s*stage\(IX_KEYS\);')
        crossed = body(self.text, 'static int rv_crossed(edict_t *p){')
        self.assertIn('AW_SourceToWorld(sv.name,rv->w.s.global[i],rv->w.u.follow[i])', crossed)
        # a stuck walk's road is walked for its own sake: the map its target is in does not matter to it
        self.assertIn('if(!rd.stuck && !here(local)){', crossed)

    def test_a_walks_file_names_its_route_by_its_points(self):
        read = body(self.text, 'static int wp_read(')
        self.assertIn('wp_points_hash=AW_VS_HASH0;wp_points_bytes=0;', read)
        self.assertRegex(read, r'if\(said==1\)\{\s*wp_points_hash=AW_VSPointLine\(wp_points_hash,at,&wp_points_bytes\);')

    def test_the_page_says_what_a_walk_does_with_it(self):
        page = (ROOT / 'docs' / 'WAYPOINT_PATHS.md').read_text(encoding='utf-8')
        section = page[page.index('## The validated stretches'):page.index('## Trying a route in a playtest')]
        self.assertIn('### What a walk does with it', section)
        for words in ('three tries', 'never counts a point', 'A fight', '20 KB', '`recovery:`', '`goto: recovery:`'):
            self.assertIn(words, section, words)


class Builds(unittest.TestCase):
    def test_the_engine_builds_the_reader_and_the_release_carries_it(self):
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='latin-1')
        self.assertIn('aw_localroute.c aw_body.c aw_routenet_rules.c', makefile)
        release = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for path in ('engine/aga/src/aw_routenet.h', 'engine/aga/src/aw_routenet_rules.c',
                     'tests/aga_routenet_test.c', 'tests/route_stretches_fixture.py', 'tests/test_route_recovery.py',
                     'tests/route_stretches_crossed.txt'):
            self.assertIn('"%s"' % path, release, path)


if __name__ == '__main__':
    unittest.main()
