# SPDX-License-Identifier: GPL-3.0-only
"""Ratchet on the engine's resident registries (ENGINE-RESIDENT-REGISTRY-GROWTH-36).

Every console command, console variable and large static name table stays in memory for the whole session.
tools/resident_registry.py counts them in the compiled engine sources with their bytes; this test fails when
any number rises above tests/resident_registry_budget.json, naming the new entries, and asks for the budget to
be lowered when the engine needs less (a ratchet: down freely, up only with a dated, maintainer-approved reason).
"""
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import resident_registry as registry  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'


def engine(base, files):
    """A synthetic engine tree: a Makefile listing FILES ({name: C text}) and the files."""
    (base / 'src').mkdir(parents=True)
    (base / 'Makefile').write_text('SRCS = \\\n\t' + ' \\\n\t'.join(files) + '\n', encoding='utf-8')
    for name, text in files.items():
        (base / 'src' / name).write_text(text, encoding='utf-8')
    return base


class Sizes(unittest.TestCase):
    def test_sizes_follow_the_engine_structures(self):
        # If one of these structures changes, the byte constants in tools/resident_registry.py must follow.
        cmd = (SRC / 'cmd.c').read_text(encoding='latin-1')
        self.assertRegex(cmd, r'typedef struct cmd_function_s\s*\{\s*struct cmd_function_s\s*\*next;\s*char\s*'
                              r'\*name;\s*xcommand_t\s*function;\s*\}\s*cmd_function_t;')
        self.assertIn('Hunk_Alloc (sizeof(cmd_function_t))', cmd)
        cvar = (SRC / 'cvar.h').read_text(encoding='latin-1')
        fields = re.search(r'typedef struct cvar_s\s*\{(.*?)\}\s*cvar_t;', cvar, re.S).group(1)
        self.assertEqual(len([f for f in fields.split(';') if f.strip()]), 6)
        self.assertIn('Z_Malloc (Q_strlen(variable->string)+1)', (SRC / 'cvar.c').read_text(encoding='latin-1'))
        zone = (SRC / 'zone.c').read_text(encoding='latin-1')
        self.assertRegex(zone, r'int\s+sentinal;\s*int\s+size;[^\n]*\n\s*char\s+name\[8\];\s*\}\s*hunk_t;')
        self.assertIn('size = sizeof(hunk_t) + ((size+15)&~15);', zone)
        self.assertRegex(zone, r'int\s+size;[^\n]*\n\s*int\s+tag;[^\n]*\n\s*int\s+id;[^\n]*\n\s*struct memblock_s\s*'
                               r'\*next, \*prev;\s*int\s+pad;[^\n]*\n\}\s*memblock_t;')
        self.assertIn('size += 4;', zone)
        self.assertIn('size = (size + 7) & ~7;', zone)
        self.assertEqual(registry.command_bytes(), 32)
        self.assertEqual((registry.zone_bytes(''), registry.zone_bytes('1'), registry.zone_bytes('128 4 4')),
                         (32, 32, 40))


class Scan(unittest.TestCase):
    def test_scan_counts_registrations_and_skips_comments_and_disabled_code(self):
        with tempfile.TemporaryDirectory() as temp:
            base = engine(Path(temp), {
                'a.c': '#include "a.inc"\n#define TINT "128 4 4"\n'
                       'static cvar_t one={"aw_one","1"},tint={"aw_tint",TINT};\n'
                       'void A(void){Cmd_AddCommand("aw_a",f);Cmd_AddCommand ("aw_a",f);'
                       '/* Cmd_AddCommand("aw_c",f); */\n#if 0\nCmd_AddCommand("aw_d",f);\n#endif\n'
                       'Cvar_RegisterVariable(&one);Cvar_RegisterVariable(&tint);Cvar_RegisterVariable(&two);}\n'
                       'static const char *names[]={"' + 'x' * 1100 + '"};\n',
                'b.c': 'void B(void){extern cvar_t three;Cvar_RegisterVariable (&three);}\n'})
            (base / 'src' / 'a.inc').write_text('cvar_t two = {"aw_two","22",true};\n', encoding='utf-8')
            (base / 'src' / 'c.c').write_text('cvar_t three = {"aw_three","333"};\n', encoding='utf-8')
            makefile = base / 'Makefile'
            makefile.write_text(makefile.read_text() + 'MORE_SRCS = c.c\nSRCS += $(MORE_SRCS)\n')
            found = registry.scan(base)
            self.assertEqual(found['problems'], [])
            self.assertEqual([r['name'] for r in found['commands']], ['aw_a'])
            self.assertEqual({r['name']: r['default'] for r in found['cvars']},
                             {'aw_one': '1', 'aw_tint': '128 4 4', 'aw_two': '22', 'aw_three': '333'})
            self.assertEqual([(t['name'], t['bytes']) for t in found['tables']], [('names', 1101)])
            self.assertEqual(registry.totals(found)['cvars'], {'count': 4, 'static_bytes': 96,
                                                               'zone_bytes': 32 + 40 + 32 + 32})

    def test_off_by_default_experiments_are_not_in_the_default_engine(self):
        # A compile switch no default build sets: its blocks register nothing in the default engine, its #else branch
        # does (OFF_SWITCHES; the mechanism kept for the next such switch)
        text = ('#include "link.h"\nvoid A(void){\n#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG\n'
                'Cvar_RegisterVariable(&serial_level);Cmd_AddCommand("aw_s",f);\n#if 1\nCmd_AddCommand("aw_t",f);\n'
                '#endif\n#else\nCmd_AddCommand("aw_e",f);\n#endif\n'
                '#ifdef AW_SERIAL_DEBUG\nCmd_AddCommand("aw_u",f);\n#endif\n'
                '#if defined(AW_OTHER) && AW_OTHER\nCmd_AddCommand("aw_o",f);\n#endif\n}\n')
        with tempfile.TemporaryDirectory() as temp:
            base = engine(Path(temp), {'a.c': text})
            # the level is a static defined in a header the registering file includes (aw_serial_amiga.h)
            (base / 'src' / 'link.h').write_text('#include "inner.h"\n', encoding='utf-8')
            (base / 'src' / 'inner.h').write_text('#include "link.h"\nstatic cvar_t serial_level={"aw_level","0"};\n',
                                                  encoding='utf-8')
            with patch.object(registry, 'OFF_SWITCHES', ('AW_SERIAL_DEBUG',)):
                found = registry.scan(base)
            self.assertEqual(found['problems'], [])
            self.assertEqual([r['name'] for r in found['commands']], ['aw_e', 'aw_o'])
            self.assertEqual(found['cvars'], [])
            # SERIAL-LINK-IN-DEFAULT-BUILD-77: the serial debug link is compiled in by default, so what it registers
            # (its level, under AW_SERIAL_DEBUG) is in the default engine and counts; a switch that is not an off
            # switch is read as text, both its branches counted (an upper bound)
            self.assertEqual(registry.OFF_SWITCHES, ())
            found = registry.scan(base)
            self.assertEqual(found['problems'], [])
            self.assertEqual(sorted(r['name'] for r in found['commands']), ['aw_e', 'aw_o', 'aw_s', 'aw_t', 'aw_u'])
            self.assertEqual([(r['name'], r['default'], r['file']) for r in found['cvars']], [('aw_level', '0', 'a.c')])
            # a header's static that the file never includes is not the file's
            (base / 'src' / 'a.c').write_text(text.replace('#include "link.h"\n', ''), encoding='utf-8')
            self.assertEqual(len(registry.scan(base)['problems']), 1)

    def test_the_serial_debug_level_counts_in_the_default_engine(self):
        # SERIAL-LINK-IN-DEFAULT-BUILD-77: the real engine's link level (aw_serial_amiga.h, registered in aw_remote.c)
        found = registry.scan()
        self.assertEqual(found['problems'], [])
        level = [r for r in found['cvars'] if r['name'] == 'aw_serial_debug']
        self.assertEqual([(r['file'], r['default']) for r in level], [('aw_remote.c', '0')])

    def test_a_registration_that_cannot_be_read_is_a_problem(self):
        with tempfile.TemporaryDirectory() as temp:
            base = engine(Path(temp), {'a.c': 'void A(void){Cmd_AddCommand(name,f);Cvar_RegisterVariable(&x);}\n'})
            self.assertEqual(len(registry.scan(base)['problems']), 2)

    def test_growth_is_refused_with_the_new_names_and_lowering_needs_no_reason(self):
        with tempfile.TemporaryDirectory() as temp:
            base = engine(Path(temp), {'a.c': 'void A(void){Cmd_AddCommand("aw_a",f);}\n'})
            budget = registry.budget_document(registry.scan(base), ['2026-10-10: first'])
            (base / 'src' / 'a.c').write_text('void A(void){Cmd_AddCommand("aw_a",f);Cmd_AddCommand("aw_b",f);}\n')
            grown = registry.scan(base)
            messages = registry.over_budget(grown, budget)
            self.assertEqual(messages, ['commands count: 2 > budget 1; new: aw_b',
                                        'commands hunk_bytes: 64 > budget 32; new: aw_b'])
            with self.assertRaises(ValueError):
                registry.update_budget(grown, budget)
            raised = registry.update_budget(grown, budget, '2026-10-11: maintainer OK for aw_b')
            self.assertEqual((raised['totals']['commands']['count'], raised['reasons'][-1]),
                             (2, '2026-10-11: maintainer OK for aw_b'))
            (base / 'src' / 'a.c').write_text('void A(void){}\n')
            lowered = registry.update_budget(registry.scan(base), raised)
            self.assertEqual(lowered['totals']['commands'], {'count': 0, 'hunk_bytes': 0})

    def test_a_raise_keeps_the_caps_block_and_the_note(self):
        # BUILD-RESIDENT-BUDGET-CAPS-DROPPED-64: --raise-budget rewrote the file without the maintainer's "caps"
        # block and its note, twice on 2026-11-10
        with tempfile.TemporaryDirectory() as temp:
            base = engine(Path(temp), {'a.c': 'void A(void){Cvar_RegisterVariable(&x);}\ncvar_t x={"aw_x","0"};\n'})
            budget = registry.budget_document(registry.scan(base), ['2026-10-10: first'])
            budget = {'format': budget['format'], 'note': 'the note, with the caps rule', 'caps': {
                'commands': {'count': 1000, 'hunk_bytes': 32000}}, **{k: budget[k] for k in ('totals', 'reasons', 'entries')}}
            (base / 'src' / 'a.c').write_text('void A(void){Cvar_RegisterVariable(&x);Cvar_RegisterVariable(&y);}\n'
                                              'cvar_t x={"aw_x","0"};\ncvar_t y={"aw_y","0"};\n')
            raised = registry.update_budget(registry.scan(base), budget, '2026-11-10: maintainer OK for aw_y')
            self.assertEqual(raised['caps'], {'commands': {'count': 1000, 'hunk_bytes': 32000}})
            self.assertEqual(raised['note'], 'the note, with the caps rule')
            self.assertEqual(list(raised), ['format', 'note', 'caps', 'totals', 'reasons', 'entries'])
            self.assertEqual(raised['reasons'][-1], '2026-11-10: maintainer OK for aw_y')


class Budget(unittest.TestCase):
    def test_the_engine_fits_its_resident_registry_budget(self):
        found = registry.scan()
        self.assertEqual(found['problems'], [], 'tools/resident_registry.py cannot read these registrations')
        budget = registry.load_budget()
        # "caps" (the maintainer, 2026-11-09: the command cap to 512): a capped group may grow up to its cap without
        # a raise; every other group stays an exact ratchet (down freely, up only with a dated reason).
        caps = budget.get('caps', {})
        capped = dict(budget, totals=dict(budget['totals'], **caps))
        messages = registry.over_budget(found, capped)
        self.assertEqual(messages, [], 'resident registries grew above tests/resident_registry_budget.json: '
                         + '; '.join(messages) + '. ' + registry.ADVICE)
        exact = {group: value for group, value in registry.totals(found).items() if group not in caps}
        self.assertEqual(exact, {group: value for group, value in budget['totals'].items() if group not in caps},
                         'the engine needs less than its budget: ratchet it down with '
                         'python tools/resident_registry.py --lower-budget')
        for reason in budget['reasons']:
            self.assertRegex(reason, r'^\d{4}-\d{2}-\d{2}: ', 'every budget reason starts with its date')

    def test_budget_file_is_lf_json(self):
        raw = registry.BUDGET.read_bytes()
        self.assertNotIn(b'\r', raw)
        self.assertEqual(json.loads(raw)['format'], 'AmiWind resident registry budget 1')


if __name__ == '__main__':
    unittest.main()
