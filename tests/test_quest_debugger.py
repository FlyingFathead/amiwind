# SPDX-License-Identifier: GPL-3.0-only
"""DBG-QUEST-STAGES-69: dbg quest, the quest debugger. Every stage of a quest from the game data (index, the entry's text
on one line, the finished and restart marks), the stage now and the earned ones marked, and where each stage is set
(the image's table of the Journal and SetJournalIndex calls of every dialogue result and script, tools/quest_sources.py,
id1/world/quest-sources.awq); a stage set as Journal does or, quiet, as SetJournalIndex does; the started quests
listed; and dbg quest alone: the list box dbg tp uses, every quest by its shown name, the started first with their
stage, then a quest's stages, choosing one sets it.

The command, its boxes' rows and the readers run natively over a small catalogue (tests/aga_questdbg_test.c); the
table's builder runs on a small master here; the contracts below keep the parts joined (the console route, the
compiled scripts' command, the image step, the format check, the release lists)."""
import os
import re
import shutil
import struct
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
# src before tools: tools/mwad.py would shadow the src/mwad package (TEST-WORKER-SYSPATH-32)
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import quest_sources as Q  # noqa: E402


def sub(tag, data):
    return tag.encode() + struct.pack('<I', len(data)) + data


def rec(tag, subs, flags=0):
    body = b''.join(subs)
    return tag.encode() + struct.pack('<III', len(body), 0, flags) + body


def z(text):
    return text.encode('cp1252') + b'\0'


def dial(name, kind):
    return rec('DIAL', [sub('NAME', z(name)), sub('DATA', bytes([kind]))])


def entry(stage, text):
    """A journal INFO: its stage in DATA (12 bytes, the index at 4)."""
    return rec('INFO', [sub('INAM', z('i%d' % stage)), sub('DATA', struct.pack('<iiI', 0, stage, 0)), sub('NAME', z(text))])


def answer(result, speaker=None, faction=None):
    subs = [sub('INAM', z('a')), sub('DATA', struct.pack('<iiI', 0, 0, 0))]
    if speaker:
        subs.append(sub('ONAM', z(speaker)))
    if faction:
        subs.append(sub('FNAM', z(faction)))
    subs += [sub('NAME', z('Hm.')), sub('BNAM', z(result))]
    return rec('INFO', subs)


def script(name, text):
    return rec('SCPT', [sub('SCHD', name.encode().ljust(32, b'\0') + b'\0' * 20), sub('SCTX', z(text))])


def master():
    """MS_Lookout's entries (10, 100); its topic's answers: Hrisskar's Journal "MS_Lookout" 10 (twice, one row), a
    faction's Journal, MS_Lookout, 20, an unknown speaker's SetJournalIndex -5 with a Journal in its comment, a greeting's
    journal 30; a script's Journal 40, its GetJournalIndex (not a set), a variable named journal, a quest no journal
    record has, and a computed stage."""
    out = rec('TES3', [sub('HEDR', b'\0' * 300)])
    out += rec('NPC_', [sub('NAME', z('hrisskar flat-foot')), sub('FNAM', z('Hrisskar Flat-Foot'))])
    out += dial('MS_Lookout', 4) + entry(10, 'Watch Fargoth.') + entry(100, 'Paid.')
    out += dial("Fargoth's hiding place", 0)
    out += answer('Journal "MS_Lookout" 10\r\nAddTopic "lighthouse"', speaker='hrisskar flat-foot')
    out += answer('Journal "MS_Lookout" 10', speaker='hrisskar flat-foot')
    out += answer('Journal, MS_Lookout, 20', faction='Fighters Guild')
    out += answer('SetJournalIndex MS_Lookout -5 ; then Journal MS_Lookout 99', speaker='unknown actor')
    out += dial('Greeting 1', 2) + answer('journal ms_lookout 30')
    out += script('treestumpScript', 'begin treestumpScript\nshort journal\nif ( GetJournalIndex MS_Lookout < 40 )\n'
                  '  Journal MS_Lookout 40\nendif\nset journal to 1\nJournal NoSuchQuest 10\n'
                  'Journal MS_Lookout someVar\nend\n')
    return out


class QuestSourcesTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.report = Q.table(master())
        cls.rows = Q.decode(cls.data)

    def test_rows_name_who_sets_each_stage(self):
        h = Q.name_hash('MS_Lookout')
        self.assertEqual(self.rows, sorted(self.rows))
        self.assertEqual([r[1:] for r in self.rows if r[0] == h], [
            (-5, Q.KIND_SET, "unknown actor, topic Fargoth's hiding place"),
            (10, 0, "Hrisskar Flat-Foot, topic Fargoth's hiding place"),
            (20, 0, "the Fighters Guild, topic Fargoth's hiding place"),
            (30, 0, 'anyone, greeting'),
            (40, Q.KIND_SCRIPT, 'treestumpScript'),
        ])

    def test_report_counts_what_was_left_out(self):
        r = self.report
        self.assertEqual((r['calls'], r['rows'], r['quests'], r['quests_set'], r['computed_index']), (9, 5, 1, 1, 1))
        self.assertEqual(r['unknown_quests'], {'nosuchquest': 1, 'to': 1})
        self.assertEqual(r['most_stages'], ['ms_lookout', 6])           # 10, 100 and the indexes -5, 20, 30, 40
        self.assertEqual(r['resident_bytes'], 0)
        self.assertEqual(r['file'], 'world/quest-sources.awq')
        self.assertEqual(r['bytes'], len(self.data))

    def test_file_layout_and_reader(self):
        self.assertEqual(self.data[:8], b'AWQX\x01\x00\x10\x00')
        count, text = struct.unpack_from('<II', self.data, 8)
        self.assertEqual(len(self.data), Q.HEADER + count * Q.ROW + text)
        # each text once in the pool
        self.assertEqual(text, len(b''.join({r[3].encode('cp1252') for r in self.rows})))
        with self.assertRaises(ValueError):
            Q.decode(self.data[:-1])
        self.assertEqual(Q.table(master())[0], self.data)              # the same input, the same bytes

    def test_hash_is_the_engines(self):
        # AW_LedgerNameHash (engine/aga/src/aw_ledger.c); tests/aga_questdbg_test.c checks AW_QdHash gives the same
        self.assertEqual(Q.name_hash('MS_Lookout'), 0xe91aa8e3)
        self.assertEqual(Q.name_hash('ms_lookout'), 0xe91aa8e3)
        self.assertEqual(Q.name_hash(''), 2166136261)

    def test_bounds_are_refused(self):
        many = rec('TES3', [sub('HEDR', b'\0' * 300)]) + dial('Long', 4)
        many += b''.join(entry(i, 'x') for i in range(Q.STAGES_MAX + 1))
        with self.assertRaises(ValueError):
            Q.table(many)
        two = rec('TES3', [sub('HEDR', b'\0' * 300)]) + dial('A', 4) + dial('B', 4)
        with mock.patch.object(Q, 'name_hash', lambda ident: 7):
            with self.assertRaises(ValueError):
                Q.table(two)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class QuestDebuggerNative(unittest.TestCase):
    def test_stages_marks_sources_set_quiet_list_and_boxes(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_questdbg_test.c', [SRC / 'aw_questdbg.c'],
                                               defines=['AW_QUESTDBG_RULES_ONLY'],
                                               cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'])


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def body(text, start):
    i = text.index(start)
    return text[i:text.index('\n}\n', i) + 2]


class QuestDebuggerContracts(unittest.TestCase):
    def test_the_commands_are_in_the_catalogue_and_reach_the_scripts_command(self):
        lines = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        rows = {l.split('|')[1]: l.split('|') for l in lines if l.count('|') == 3}
        self.assertEqual(rows['quest'][2], 'aw_mwscript_status')
        self.assertEqual(rows['quests'][3], 'same as quest')
        for word in ('list box like dbg tp', 'as Journal does', 'SetJournalIndex', 'quiet', 'list'):
            self.assertIn(word, rows['quest'][3])
        # the console reads a catalogue line of at most 383 characters (aw_console.c DEBUG_LINE)
        self.assertLess(max(len(l) for l in lines), 384)
        console = code('aw_console.c')
        self.assertIn('(!strcmp(r->words,"quest") || !strcmp(r->words,"quests"))', console)
        self.assertIn('strcpy(out+used," quest");used+=6;', console)
        status = body(code('aw_mwhost.c'), 'static void status(void){')
        self.assertIn('if(!Q_strcasecmp(a,"quest")){AW_QuestDbgCommand();return;}', status)

    def test_a_stage_is_set_the_way_the_scripts_set_it(self):
        host = code('aw_mwhost.c')
        self.assertIn('void AW_MwscriptQuestSet(int i,int32_t index,int advance){host_journal_set(i,index,advance);'
                      'AW_MwvmStateChanged();}', host)
        self.assertIn('int32_t AW_MwscriptQuestIndex(int i){return host_journal_get(i);}', host)
        dbg = code('aw_questdbg.c')
        self.assertIn('h->set(h->ctx,topic,index,!quiet);', body(dbg, 'int AW_QdSet('))

    def test_the_boxes_are_dbg_tps_box_and_hold_rows_only_while_open(self):
        dbg = code('aw_questdbg.c')
        self.assertEqual(dbg.count('AW_ListBoxOpen(&s)'), 2)
        self.assertIn('static const char *const category_names[AW_QD_CATS]={"All","Active","Finished","To start"};', dbg)
        self.assertIn('static void quest_closed(void *ctx){(void)ctx;AW_QdListFree(&box_quests);', dbg)
        self.assertIn('static void stage_closed(void *ctx){(void)ctx;free(box_stages);box_stages=NULL;', dbg)
        self.assertIn('s.check="quiet: the index alone";s.checked=&quiet_switch;', dbg)
        self.assertIn('static int quiet_switch;', dbg)                     # off: a stage is set as Journal does
        self.assertIn('"aw_mwscript_status quest \\"%s\\" menu\\n"', dbg)   # the stage box after the quest box
        # nothing resident: no command or setting of its own (the catalogue route), files read when asked
        self.assertNotIn('Cmd_AddCommand', dbg)
        self.assertNotIn('Cvar_RegisterVariable', dbg)

    def test_the_engine_and_the_table_agree(self):
        header = code('aw_questdbg.h')
        self.assertIn('#define AW_QD_SOURCES "%s"' % Q.NAME, header)
        self.assertEqual(int(re.search(r'#define AW_QD_STAGES (\d+)', header).group(1)), Q.STAGES_MAX)
        self.assertIn('AW_QX_SET 1', header)
        self.assertIn('AW_QX_SCRIPT 2', header)
        self.assertEqual((Q.KIND_SET, Q.KIND_SCRIPT), (1, 2))

    def test_the_image_step_writes_the_table_and_the_format_check_knows_it(self):
        build = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        start = build.index("quest_job=start_quest_sources(args,boot/'id1',jobs)")
        self.assertLess(build.index("world_ui=Background(prepare_world_ui_image,args.data_files,boot,jobs=jobs)"), start)
        self.assertLess(start, build.index("validate_world_ui(boot/'id1')"))
        self.assertLess(build.index("validate_world_ui(boot/'id1')"), build.index('write_quest_sources(quest_job,out)'))
        start_def = build[build.index('def start_quest_sources('):build.index('\ndef write_quest_sources(')]
        self.assertIn('Background(quest_sources.write, args.data_files, id1, jobs=jobs)', start_def)
        import sky_palette_overlay
        self.assertEqual(sky_palette_overlay.unknown_formats(['world/quest-sources.awq']), [])
        self.assertTrue(Q.NAME.startswith('world/'))
        features = (ROOT / 'config' / 'release-features.json').read_text(encoding='utf-8')
        self.assertIn('"id1/%s"' % Q.NAME, features)

    def test_built_into_the_engine_and_the_release(self):
        make = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn(' aw_questdbg.c', make)
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_questdbg.c', 'engine/aga/src/aw_questdbg.h', 'tests/aga_questdbg_test.c',
                     'tests/test_quest_debugger.py', 'tools/quest_sources.py'):
            self.assertIn('"%s"' % name, files)


if __name__ == '__main__':
    unittest.main()
