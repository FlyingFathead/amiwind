# SPDX-License-Identifier: GPL-3.0-only
"""Saving and loading from the debug console for a playthrough a script carries on (DBG-SAVE-LOAD-CONSOLE-75):
dbg quicksave, dbg quickload [SLOT], dbg savegame [SLOT or file NAME], dbg loadgame [SLOT or file NAME] and dbg
savecheck, the game's state part by part against the mark of a console save (engine/aga/src/aw_savecmd.c, the rules
aw_savecmd_rules.c, the one slot mapping aw_saveslot.h). Natively (tests/aga_savecmd_test.c): the slot files are the
ones the save writer named before, a slot from its number or label, the manual slot dbg savegame takes, the fixed lines,
and the four commands against a stand-in of the save layer (the refusals and their causes, never over a manual save
unasked, the list and its box). Here: the engine's wiring (the commands registered and initialised, the units built,
the save writer and reader on the same mapping, the probe line a script asks for), the catalogue rows, the console
page and the macro docs."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import test_aga_native_source as native  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-Wall', '-Wshadow', '-Wno-unused-function', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all']
COMMANDS = {'quicksave': 'aw_dbg_quicksave', 'quickload': 'aw_dbg_quickload', 'savegame': 'aw_savegame',
            'loadgame': 'aw_loadgame', 'savecheck': 'aw_savecheck'}
CHECK_PARTS = ('place', 'bars', 'character', 'inventory', 'journal', 'globals', 'objects', 'actors', 'levelled', 'packages', 'spells',
               'effects', 'standing', 'clock')


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


def body(text, head):
    start = text.index(head)
    depth, i = 0, text.index('{', start)
    while True:
        depth += {'{': 1, '}': -1}.get(text[i], 0)
        if depth == 0:
            return text[start:i + 1]
        i += 1


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_slots_lines_refusals_and_the_list(self):
        native.NativeSourceTests().compile_run('aga_savecmd_test.c', [SRC / 'aw_savecmd.c', SRC / 'aw_savecmd_rules.c'],
                                               cflags=UBSAN)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class NamedFile(unittest.TestCase):
    """dbg savegame file NAME / dbg loadgame file NAME through aw_save.c's own writer and reader (tests/
    aga_save_file_test.c, the legacy disk of tests/aga_chim_save_test.c): the name check, the file in saves/files, the
    round trip (the place, a global and the gold back), and the refusals with the current game kept. With them the save
    on a drive the player names (SAVEGAME-ANY-DRIVE-77): write and fclose are wrapped to fill the disk and to change it
    during the write and after the readback, link, linkat, unlink and unlinkat to change it at the rename, between the
    rename's two steps and at the clean-up, for another disk and for a byte-identical copy of the same one; the drive
    files are made in the work folder and removed by the test."""

    def test_the_name_check_and_the_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / 'saves/p00000002').mkdir(parents=True)
            binary = work / 'save-file'
            build = subprocess.run(
                ['cc', '-std=gnu99', '-O1', '-g', '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                 '-Wl,--wrap=write', '-Wl,--wrap=fclose', '-Wl,--wrap=link', '-Wl,--wrap=linkat',
                 '-Wl,--wrap=unlink', '-Wl,--wrap=unlinkat',
                 '-Wall', '-Werror', '-Wno-unused-function', '-Wno-unused-variable', '-Wno-pointer-sign',
                 '-Wno-format-truncation', '-Wno-stringop-truncation',
                 '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I' + str(SRC),
                 str(ROOT / 'tests/aga_save_file_test.c'), str(SRC / 'aw_savemenu.c'), str(SRC / 'aw_savelist_rules.c'),
                 *(str(SRC / n) for n in ('aw_character.c', 'aw_state.c', 'aw_save_codec.c',
                                          'aw_debuguse.c', 'aw_ledger.c', 'aw_jhist.c',
                                          'aw_region.c', 'aw_format.c', 'aw_world.c', 'aw_mappath.c')),
                 '-lm', '-o', str(binary)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(binary), str(work)], cwd=work, capture_output=True, text=True,
                                 env={'ASAN_OPTIONS': 'detect_leaks=0'})
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn('save file ok', run.stdout)
            self.assertTrue((work / 'saves/files/round-trip.aws').is_file())
            # nothing written outside the game folder's saves/files, whatever name was tried
            self.assertEqual(sorted(p.name for p in (work / 'saves/files').iterdir()), ['damaged.aws', 'round-trip.aws'])
            self.assertEqual(sorted(p.name for p in work.iterdir()), ['save-file', 'saves'])


class Wiring(unittest.TestCase):
    def test_the_commands_are_registered_and_built(self):
        savecmd = code('aw_savecmd.c')
        for handler in COMMANDS.values():
            self.assertEqual(savecmd.count(f'Cmd_AddCommand("{handler}",'), 1, handler)
        self.assertIn('{extern void AW_SaveCmdInit(void);AW_SaveCmdInit();}', code('aw_debug.c'))
        make = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        self.assertRegex(make, r'\baw_save\.c aw_savemenu\.c aw_savecmd_rules\.c aw_savecmd\.c\b')
        listed = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        self.assertLessEqual({'engine/aga/src/aw_savecmd.c', 'engine/aga/src/aw_savecmd.h',
                              'engine/aga/src/aw_savecmd_rules.c', 'engine/aga/src/aw_saveslot.h',
                              'tests/aga_savecmd_test.c', 'tests/aga_save_file_test.c',
                              'tests/test_dbg_save_load.py'}, listed)

    def test_the_file_forms_are_the_games_save_and_load(self):
        savecmd, save = code('aw_savecmd.c'), code('aw_save.c')
        # the word file first, before the slot forms, in both commands
        for name in ('dbg_savegame', 'dbg_loadgame'):
            fn = body(savecmd, f'static void {name}(void)')
            self.assertLess(fn.index('file_argument('), fn.index('slot_argument('), name)
        self.assertIn('if(!AW_SaveWriteFile(name))', body(savecmd, 'static void save_file(const char *command,const char *name)'))
        self.assertIn('AW_SaveReadFile(name)!=1', body(savecmd, 'static void load_file(const char *command,const char *name)'))
        # the writer is the slot save's (encode_world and its rule), the reader the slot load's (load_decoded); one name
        # check (aw_saveslot.h AW_SaveFileName), never a second
        write = body(save, 'int AW_SaveWriteFile(const char *name)')
        for part in ('save_not_allowed()', 'encode_world(label,1,&n)', 'read_named(name,&check,NULL)'):
            self.assertIn(part, write)
        self.assertNotIn('queued_slot', write)
        self.assertIn('return load_decoded(&candidate);', body(save, 'int AW_SaveReadFile(const char *name)'))
        self.assertIn('AW_SaveFileName(file,sizeof(file),name)', body(save, 'static int file_path(char *out,int capacity,const char *name)'))
        slot = (SRC / 'aw_saveslot.h').read_text(encoding='latin-1')
        self.assertIn('#define AW_SAVE_FILE_FOLDER "saves/files"', slot)
        self.assertIn('#define AW_SAVE_FILE_NAME_MAX 24', slot)

    def test_one_slot_mapping_for_the_writer_the_reader_and_the_lines(self):
        save = code('aw_save.c')
        path = body(save, 'static int path(char *out,int capacity,uint32_t profile,int slot,int generation)')
        self.assertIn('AW_SaveSlotFile(file,sizeof(file),profile,slot,generation)', path)
        # the slot's file pattern and label are written once (aw_saveslot.h), never again in the save writer
        self.assertNotIn('saves/p%08lx/%c%02ld%c.aws', save)
        self.assertNotIn('"Autosave %ld":slot?"Manual %ld":"Quicksave"', save)
        write = body(save, 'int AW_SaveWrite(int slot)')
        self.assertIn('AW_SaveSlotLabel(slot,label,sizeof(label));', write)
        # the file the line names is the generation this save wrote
        self.assertIn('last_written_slot=slot;last_written_generation=side;', write)
        # (the file the save writes: write_side, never one that could not be read; SAVE-SLOT-TITLES-SHOWN-77; and the
        # save numbered above the slot's other file before it is encoded, round 4, apart from the game's number until
        # the file is written, round 5)
        self.assertLess(write.index('if((side=write_side(world.profile,slot,&check,&top))==-1){'),
                        write.index('if(top>next)next=top;'))
        self.assertLess(write.index('if(top>next)next=top;'),
                        write.index('if(!(raw=encode_world(label,1,&n))){world.sequence=kept;return 0;}'))
        self.assertLess(write.index('if(world.sequence<=top){'), write.index('f=fopen(filename,"wb");'))
        self.assertLess(write.index('f=fopen(filename,"wb");'), write.index('last_written_slot=slot;'))
        slot = (SRC / 'aw_saveslot.h').read_text(encoding='latin-1')
        self.assertIn('"saves/p%08lx/%c%02ld%c.aws"', slot)

    def test_the_save_keeps_the_game_rule_and_the_load_its_path(self):
        savecmd = code('aw_savecmd.c')
        # the save is the game's own (AW_SaveWrite: its refusal rule and lines), the load the load menu's (AW_SaveRead)
        self.assertIn('r=AW_SaveWrite(slot);', body(savecmd, 'static void save_slot(const char *command,int slot)'))
        self.assertIn('AW_SaveRead(profile,slot)!=1', body(savecmd, 'static void load_slot(const char *command,int slot)'))
        self.assertNotIn('AW_SaveRead(', body(savecmd, 'static void save_slot(const char *command,int slot)'))
        # the quick save key's own rule: no save before the character's folder exists
        self.assertIn('if(!AW_SaveProfile())', body(savecmd, 'static void dbg_quicksave(void)'))
        # a saved game's time is its own table's, never the current game's facts (AW_StateGet falls back to those)
        self.assertNotIn('AW_StateGet(&s->state', savecmd)
        self.assertIn('saved_global(s,"amiwind:clock:ms",&ms)', savecmd)

    def test_savecheck_marks_each_console_save_and_compares_its_load(self):
        """dbg savecheck (the maintainer's addition): the mark is taken right after each console save is written, before
        its line; a console load compares with the mark of what it loads; the parts are the same twelve in the header,
        the rules, the catalogue and the docs; the two library macros wait for all twelve equal."""
        savecmd = code('aw_savecmd.c')
        save = body(savecmd, 'static void save_slot(const char *command,int slot)')
        self.assertLess(save.index('AW_SaveLastWritten(&generation)'), save.index('check_mark_save(slot,generation,NULL);'))
        self.assertLess(save.index('check_mark_save(slot,generation,NULL);'), save.index('say(command,"saved"'))
        self.assertLess(save.index('if(r==2)'), save.index('check_mark_save('))   # a queued save marks nothing
        sfile = body(savecmd, 'static void save_file(const char *command,const char *name)')
        self.assertLess(sfile.index('AW_SaveWriteFile(name)'), sfile.index('check_mark_save(-1,-1,name);'))
        load = body(savecmd, 'static void load_slot(const char *command,int slot)')
        self.assertLess(load.index('AW_SaveRead(profile,slot)!=1'), load.index('check_mark_load(slot,generation,NULL);'))
        lfile = body(savecmd, 'static void load_file(const char *command,const char *name)')
        self.assertLess(lfile.index('AW_SaveReadFile(name)!=1'), lfile.index('check_mark_load(-1,-1,name);'))
        # a slot written again by another save (its other generation) has no mark
        self.assertIn('check_generation[slot]==generation', body(savecmd, 'static void check_mark_load('))
        # the fourteen parts, in one order, in the header's enum and the rules' names
        header = (SRC / 'aw_savecmd.h').read_text(encoding='latin-1')
        enum = re.search(r'enum \{(AW_SAVECHECK_PLACE.*?AW_SAVECHECK_PARTS)\};', header, re.S).group(1)
        self.assertEqual([w.strip()[len('AW_SAVECHECK_'):].lower() for w in enum.split(',')][:-1], list(CHECK_PARTS))
        names = re.search(r'names\[AW_SAVECHECK_PARTS\]=\{(.*?)\};', code('aw_savecmd_rules.c'), re.S).group(1)
        self.assertEqual(re.findall(r'"(\w+)"', names), list(CHECK_PARTS))
        # the clock is never hashed: only the verdict's time rule reads it
        take = body(savecmd, 'static void check_take(')
        self.assertNotIn('hash[AW_SAVECHECK_CLOCK]', take)
        for part in CHECK_PARTS[:-1]:
            self.assertIn('c->hash[AW_SAVECHECK_%s]=h;' % part.upper(), take, part)
        # the clock's own globals and the scripts' time globals are left out, an effect's time left is never read
        self.assertIn('"amiwind:clock:",14', take)
        self.assertIn('values_sum(l->value[AW_LEDGER_GLOBALS],l->value_count[AW_LEDGER_GLOBALS],1)', take)
        self.assertNotIn('.left', take)
        # the macros
        lib = ROOT / 'tests/macros/mechanics/saves'
        listed = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for name, waits in (('save_load_all_parts', 2), ('save_load_all_parts_map_change', 1)):
            text = (lib / (name + '.awdbg')).read_text(encoding='utf-8')
            self.assertEqual(text.count('waitfor line "all 14 parts equal to the save of slot 1 (Manual 1)"'), waits, name)
            self.assertIn('tests/macros/mechanics/saves/%s.awdbg' % name, listed)
        self.assertIn('waitfor line "differ from the save of slot 1 (Manual 1): place"',
                      (lib / 'save_load_all_parts_map_change.awdbg').read_text(encoding='utf-8'))

    def test_the_probe_line_a_script_asks_for(self):
        status = body(code('aw_save.c'), 'static void save_status(void)')
        self.assertIn('"Console saves: dbg quicksave, dbg quickload, dbg savegame, dbg loadgame; manual slots used %d of %d\\n"',
                      status)

    def test_catalogue_page_and_docs(self):
        rows = [line.split('|') for line in
                (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines() if line.count('|') == 3]
        by_words = {r[1]: r for r in rows}
        page = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        for words, handler in COMMANDS.items():
            self.assertEqual(by_words[words][2], handler, words)
            self.assertIn(f'dbg {words}:', by_words[words][3], words)   # its fixed line, as a script waits for it
            self.assertIn('cost', by_words[words][3], words)
            self.assertIn(f'| `dbg {words}` |', page, words)
        self.assertIn('Console saves', by_words['save status'][3])
        for words in ('savegame', 'loadgame'):   # the named file: where it goes, said where the command is
            self.assertIn('file NAME', by_words[words][3], words)
            self.assertIn('saves/files/NAME.aws', by_words[words][3], words)
        for part in CHECK_PARTS:   # every part dbg savecheck prints, named in its row and in the docs
            self.assertIn(part, by_words['savecheck'][3], part)
            self.assertIn('`%s`' % part, (ROOT / 'docs/FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8'), part)
        self.assertIn('all 14 parts equal to', by_words['savecheck'][3])
        for doc in ('docs/FS-UAE-DEVELOPMENT.md', 'tests/macros/README.md'):
            text = (ROOT / doc).read_text(encoding='utf-8')
            for words in COMMANDS:
                self.assertIn(f'dbg {words}', text, doc)
            self.assertIn('Console saves:', text, doc)
            for form in ('dbg savegame file NAME', 'dbg loadgame file NAME', 'saves/files/NAME.aws'):
                self.assertIn(form, text, doc)


class SaveCheckList(unittest.TestCase):
    """dbg savecheck list LABEL [PART ...] (SAVE-LOAD-EQUIVALENCE-REGRESSION-76): the parts entry by entry, for
    tools/save_equivalence.py. It reads the live values (the scripts' globals, quest indices, known topics and locals
    from the interpreter, never the world change list's copies, which only a save's export and a load's import fill),
    changes nothing (no capture, no record made, no export, no mark) and keeps nothing (no buffer of its own). The lines
    themselves are tested natively (tests/aga_savecmd_test.c savecheck_list)."""

    def test_the_list_reads_live_and_changes_nothing(self):
        savecmd = code('aw_savecmd.c')
        lst = body(savecmd, 'static LIST_APART void check_list(')
        # kept apart from dbg_savecheck: its buffers are never in the frame of every plain dbg savecheck
        self.assertIn('#define LIST_APART __attribute__((noinline))', savecmd)
        self.assertIn('static LIST_APART int list_words(', savecmd)
        for part in CHECK_PARTS:
            self.assertIn('ON(AW_SAVECHECK_%s)' % part.upper(), lst, part)
        self.assertIn('ON(AW_SAVECHECK_LIST_LOCALS)', lst)
        for live in ('AW_MwhostCheckList(1,', 'AW_MwhostCheckList(2,', 'AW_MwhostCheckList(3,', 'AW_MwhostCheckList(4,',
                     'AW_ActorsHereEach(', 'AW_ActorRecordAt(', 'AW_EffectsNext('):
            self.assertIn(live, lst, live)
        for cached in ('AW_LEDGER_GLOBALS', 'AW_LEDGER_QUESTS', 'AW_LEDGER_TOPICS', 'l->local', 'l->item_local',
                       'l->script'):
            self.assertNotIn(cached, lst, cached)   # the save's copies: the last save, not the game now
        for writes in ('check_take(', 'check_mark', 'Capture', 'Set(', 'AW_ActorGet(', 'Export(&', 'Import('):
            self.assertNotIn(writes, lst, writes)
        mwhost = code('aw_mwhost.c')
        host = body(mwhost, 'int AW_MwhostCheckList(int what,void (*out)(void *user,const char *key,const char *fields),'
                            'void *user){')
        each = body(mwhost, 'static void check_list_locals(')
        for text in (host, each):
            for writes in ('AW_LedgerValueSet', 'AW_LedgerLocal', 'AW_LedgerScriptSet', 'AW_LedgerLayoutSet',
                           'AW_MwvmGlobalSetBits', 'AW_MwvmLocalSet', 'AW_MwvmGlobalScriptSet', 'topic_mark'):
                self.assertNotIn(writes, text, writes)
        self.assertIn('AW_MwvmLocalsEach(check_list_locals,&c);', host)
        self.assertIn('script_names_done();', host)   # the LOCN table is let go after it, as after a save
        self.assertIn('running!=AW_MwvmStartsAtLoad(script)', each)   # as a save keeps it (locals_put)
        self.assertIn('if(!cells[i].i)continue;', each)
        here = body(code('aw_actors.c'), 'int AW_ActorsHereEach (void (*fn)')
        for writes in ('Capture', 'AW_ActorVitals', 'AW_ActorHealthRecord', 'AW_ActorSheetSync', 'Change ('):
            self.assertNotIn(writes, here, writes)
        # declared where they are used, never in a header the CHIM world stage keys
        for header in ('aw_actors.h', 'aw_mwhost.h', 'aw_save.h'):
            path = SRC / header
            if path.exists():
                text = path.read_text(encoding='latin-1')
                self.assertNotIn('AW_ActorsHereEach', text, header)
                self.assertNotIn('AW_MwhostCheckList', text, header)
        # no buffer of its own: the only new static is the entry count
        new_statics = [s for s in re.findall(r'^static [^(=;]*?(\w+)(?:\[[^\]]*\])?;', savecmd, re.M)
                       if s.startswith('list_')]
        self.assertEqual(new_statics, ['list_entries'])

    def test_the_command_row_and_the_docs(self):
        rows = [line.split('|') for line in
                (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines() if line.count('|') == 3]
        row = {r[1]: r for r in rows}['savecheck']
        self.assertIn('list LABEL [PART ...]', row[3])
        dev = (ROOT / 'docs/FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('dbg savecheck list LABEL', dev)
        self.assertIn('tools/save_equivalence.py', dev)
        self.assertIn('dbg savecheck list LABEL', (ROOT / 'tests/macros/README.md').read_text(encoding='utf-8'))
        header = (SRC / 'aw_savecmd.h').read_text(encoding='latin-1')
        self.assertIn('sc|PART|KEY|FIELD=VALUE', header)
        self.assertIn('dbg savecheck list LABEL: end, N entries', header)


if __name__ == '__main__':
    unittest.main()
