# SPDX-License-Identifier: GPL-3.0-only
"""dbg gold and dbg transactionlog [on / off / status] (DBG-GOLD-TRANSACTION-LOG-75): the player's gold read, and every
change of what the player carries printed with the item, the count before and after, the change and its cause, and
each deal summed up with what the player gave and received (engine/aga/src/aw_goldlog.h).

Natively (tests/aga_goldlog_test.c, the real aw_goldlog.c and aw_state.c): the hooks are NULL by default, bound by
"on", told every real change of an item in the player's state once and nothing else; the item's game name; the path's
words held until it ends them, an inner path's words after the outer's; a change no path named prints its caller's
address; a barter both ways, a sale, a gift a dialogue result hands over, a pick-up, a script's RemoveItem, a service,
an enchanting inside its service and the census captain's reward, each deal summed up once; the sums, status and off.
Here: the hook is called at the one place where a count changes (aw_state.c item_set) and nowhere else; EVERY call in
the engine that changes the player's things (AW_ItemAdd, AW_StateSet of an item, the player's gold, and the few
wrappers whose callers are walked in their place) is found by a walk of the sources and must be in the table below
with the words its cause starts with, given before the change and ended after it on every way out, so a new path
without a cause fails here (the "cause unknown" line stays as the net in play); every deal opened is closed on every
way out; the switch binds the hooks only while on and the printing only reads; the commands are registered with their
debug help rows, the generated page, the build and release lists, the developer page's section and the cost row."""
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'src', ROOT / 'tools', ROOT / 'tests'):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))

import test_aga_native_source as native  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
CHECKED = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    """Comments blanked to spaces, the newlines kept (offsets and line numbers stay those of the file)."""
    return re.sub(r'/\*.*?\*/', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), text, flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Native(unittest.TestCase):
    def test_the_log_on_the_real_state(self):
        native.NativeSourceTests().compile_run(
            'aga_goldlog_test.c', [SRC / n for n in ('aw_goldlog.c', 'aw_state.c', 'aw_pcstanding.c', 'aw_jhist.c',
                                                     'aw_ledger.c', 'aw_questbook.c', 'aw_save_codec.c', 'mathlib.c')],
            cflags=CHECKED)


class OnePlace(unittest.TestCase):
    """The line comes from the one place every change of an item count passes; the paths only give words."""

    def test_the_hook_at_item_set_only(self):
        state = code('aw_state.c')
        item_set = function(state, 'static int item_set(aw_state_t *s,const char *name,int32_t value)')
        self.assertIn('if(before!=value && s==&aw_state && aw_tx_item)', item_set)
        self.assertIn('aw_tx_item(name,before,value,tx_cause[0]?tx_cause:NULL,tx_from);', item_set)
        self.assertNotIn('AW_GOLD_ID', item_set[item_set.index('aw_item_count_changed(name'):])   # every item now
        calls = [n for n in sorted(os.listdir(SRC)) if n.endswith('.c') and
                 re.search(r'\baw_tx_item\(', uncommented((SRC / n).read_text(encoding='latin-1')))]
        self.assertEqual(calls, ['aw_state.c'])
        self.assertEqual(uncommented(state).count('aw_tx_item('), 1)
        deal_calls = [n for n in sorted(os.listdir(SRC)) if n.endswith('.c') and
                      re.search(r'\baw_tx_deal\(', uncommented((SRC / n).read_text(encoding='latin-1')))]
        self.assertEqual(deal_calls, ['aw_state.c'])
        for hook in ('aw_tx_item', 'aw_tx_deal'):
            defined = [n for n in sorted(os.listdir(SRC)) if n.endswith('.c') and
                       re.search(r'^void \(\*%s\)\([^;]*\);' % hook, (SRC / n).read_text(encoding='latin-1'), re.M)]
            self.assertEqual(defined, ['aw_state.c'], hook)
        # dbg events' own hook stays as it was, beside it
        self.assertIn('if(before!=value && s==&aw_state && aw_item_count_changed)aw_item_count_changed(name,before,value);',
                      item_set)

    def test_the_caller_is_who_asked(self):
        state = code('aw_state.c')
        add = function(state, 'int AW_ItemAdd(aw_state_t *state,const char *id,int32_t count)')
        # after the refusals, right before the set: a refused change leaves no caller behind
        self.assertLess(add.index('if(count<0 && count < -old)return 0;'),
                        add.index('if(aw_tx_item)AW_TxFrom((unsigned long)__builtin_return_address(0));'))
        self.assertLess(add.index('AW_TxFrom('), add.index('if(!AW_StateSet(state,AW_ITEM,id,old+count))return 0;'))
        sset = function(state, 'int AW_StateSet(aw_state_t *state,int kind,const char *id,int32_t value)')
        self.assertIn('if(aw_tx_item)AW_TxFrom((unsigned long)__builtin_return_address(0));\n'
                      '        done=item_set(state,name,value);tx_from=0;', sset)
        self.assertIn('void AW_TxFrom(unsigned long caller){if(!tx_from)tx_from=caller;}', state)
        gold = function(code('aw_mwhost.c'), 'int AW_MwscriptPlayerGold(int delta){')
        self.assertLess(gold.index('if(aw_tx_item)AW_TxFrom((unsigned long)__builtin_return_address(0));'),
                        gold.index('AW_StateSet(&aw_state,AW_ITEM,"gold_001",(int32_t)gold);'))

    def test_words_and_deals_only_while_on(self):
        header = code('aw_state.h')
        for line in ('#define AW_TX_CAUSE(words) do{if(aw_tx_item)AW_TxCause words;}while(0)',
                     '#define AW_TX_CAUSE_END() do{if(aw_tx_item)AW_TxCauseEnd();}while(0)',
                     '#define AW_TX_DEAL_OPEN() do{if(aw_tx_item)AW_TxDealOpen();}while(0)',
                     '#define AW_TX_DEAL_CLOSE(words) do{if(aw_tx_item)AW_TxDealClose words;}while(0)',
                     '#define AW_TX_SERVICE_END() do{if(aw_tx_item){AW_TxDealCloseAsCause();AW_TxCauseEnd();}}while(0)'):
            self.assertIn(line, header)
        self.assertIn('#define AW_TX_CAUSE_TEXT 256', header)
        state = uncommented(code('aw_state.c'))
        # an inner cause adds its words after the outer's and its end gives the outer words back; an inner deal is
        # part of the outer one
        cause = function(state, 'void AW_TxCause(const char *fmt,...)')
        self.assertIn("tx_cause[at++]=';';tx_cause[at++]=' ';", cause)
        self.assertIn('tx_cause[tx_mark[tx_depth]]=0;', function(state, 'void AW_TxCauseEnd(void)'))
        self.assertIn('void AW_TxDealOpen(void){if(!tx_deals++ && aw_tx_deal)aw_tx_deal(1,NULL);}', state)
        close = function(state, 'void AW_TxDealClose(const char *fmt,...)')
        self.assertLess(close.index('if(tx_deals<1)return;'), close.index('if(--tx_deals)return;'))
        self.assertIn('void AW_TxReset(void){tx_cause[0]=0;tx_depth=0;tx_deals=0;tx_from=0;}', state)


# The calls that change what the player carries: AW_ItemAdd, AW_StateSet of an item, the player's gold by an amount
# (AW_MwscriptPlayerGold(0) only reads it), and the wrappers below.
CHANGE = re.compile(r'\bAW_ItemAdd\(|\bAW_StateSet\((?=[^;]*?\bAW_ITEM\b)|\bAW_MwscriptPlayerGold\((?!0\))|'
                    r'\bAW_InventoryRemoveCopy\(|\bAW_HarvestTake\(|\bAW_WereChange\(')
# a function's head at the start of a line (its body follows)
HEAD = re.compile(r'^(?:static\s+|extern\s+)?(?:const\s+)?(?:unsigned\s+)?[A-Za-z_]\w*[\s*]+\**(\w+)\('
                  r'(?:[^;{}]|\n)*?\)\s*\{', re.M)
DECLARATION = re.compile(r'^\s*(?:extern\s+|static\s+)?(?:int|void|uint32_t|int32_t|long)\s*\**\s*$')
CAUSE = re.compile(r'\bAW_TX_CAUSE\(\(|\bAW_TxCause\(|\bSERVICE_CAUSE\(|\btravel_cause\(')
END = re.compile(r'\bAW_TX_CAUSE_END\(\)|\bAW_TxCauseEnd\(\)|\bAW_TX_SERVICE_END\(\)')

# Wrappers: they change the player's things for a caller that names the cause; the walk checks their callers in their
# place (each one's name is a CHANGE call above).
WRAPPERS = {
    ('aw_state.c', 'AW_ItemAdd'): 'the add itself (its set is the one place)',
    ('aw_mwhost.c', 'AW_MwscriptPlayerGold'): 'the gold by an amount, for a barter, a bribe, a service or a trade',
    ('aw_inventory.c', 'AW_InventoryRemoveCopy'): 'one copy out, for a trade (AW_MwscriptTrade "sold to")',
    ('aw_harvest.c', 'AW_HarvestTake'): 'a plant picked, for AW_HarvestUse ("harvested from")',
    ('aw_were_rules.c', 'AW_WereChange'): "the beast form's robe, for were_player_change (\"the werewolf form\")",
}

# Every function that changes the player's things, with the words its cause starts with (the line's "cause: ...";
# OpenMW's own place for it named where the game has one).
CAUSES = {
    ('aw_alchemy.c', 'drink'): 'AW_TX_CAUSE(("a potion drunk (OpenMW Actor::consume)"))',
    ('aw_alchemy.c', 'eat'): 'AW_TX_CAUSE(("an ingredient eaten (OpenMW Actor::consume)"))',
    ('aw_alchemy.c', 'use_up'): 'AW_TX_CAUSE(("alchemy: an ingredient used up (OpenMW removeIngredients)"))',
    ('aw_alchemy.c', 'brew'): 'AW_TX_CAUSE(("alchemy: the potion %s made (OpenMW Alchemy::addPotion)"',
    ('aw_bound.c', 'give'): 'AW_TX_CAUSE(("a bound item given by its spell (magic effect %d)"',
    ('aw_bound.c', 'take'): 'AW_TX_CAUSE(("a bound item taken: its spell ended (magic effect %d)"',
    ('aw_cast.c', 'item_cast'): 'AW_TX_CAUSE(("a scroll read (cast once',
    ('aw_crime.c', 'confiscate'): 'AW_TX_CAUSE(("stolen goods confiscated (a fine paid or jail)',
    ('aw_cycleitems.c', 'hold'): 'AW_TX_CAUSE(("dbg cycleitems: the test grant"))',
    ('aw_cycleitems.c', 'let_go'): 'AW_TX_CAUSE(("dbg cycleitems: the test grant taken back"))',
    ('aw_debug_torch.c', 'debug_equip'): 'AW_TX_CAUSE(("the debug torch (test only), given by V with no light"))',
    ('aw_debug_torch.c', 'AW_DebugTorchGive'): 'AW_TX_CAUSE(("dbg torch: the debug torch (test only)"))',
    ('aw_dialwin.c', 'persuade'): 'AW_TxCause("bribe of %d gold to %s (reference %lu)',
    ('aw_dialwin.c', 'bw_offer'): 'AW_TxCause("barter with %s (reference %lu): the offer\'s balance (%s first)',
    ('aw_dialwin.c', 'mend'): 'SERVICE_CAUSE("repair of",',
    ('aw_dialwin.c', 'sm_buy'): 'SERVICE_CAUSE("spell made,",',
    ('aw_dialwin.c', 'en_buy'): 'SERVICE_CAUSE("enchantment,",',
    ('aw_dialwin.c', 'buy_spell'): 'SERVICE_CAUSE("spell bought,",',
    ('aw_dialwin.c', 'train'): 'SERVICE_CAUSE("training,",',
    ('aw_gearbox.c', 'chosen'): 'AW_TX_CAUSE(("dbg weapon / dbg gear: the list box\'s choice"))',
    ('aw_gym.c', 'items_out'): 'AW_TX_CAUSE(("dbg gym: its copies taken out"))',
    ('aw_gym.c', 'give'): 'AW_TX_CAUSE(("dbg gym: a kit\'s copies"))',
    ('aw_harvest_runtime.c', 'AW_HarvestUse'): 'AW_TX_CAUSE(("harvested from %s, plant %d%s%s"',
    ('aw_inventory.c', 'AW_DebugTorchGrant'): 'AW_TX_CAUSE(("the debug torch (test only), given at the census exit"))',
    ('aw_inventory.c', 'AW_InventoryLightOut'):
        'AW_TX_CAUSE(("the held light gone (OpenMW actors.cpp updateEquippedLight)"))',
    ('aw_inventory.c', 'AW_InventoryDrop'): 'AW_TX_CAUSE(("drop: %ld %s in %s"',
    ('aw_inventory.c', 'AW_InventoryPickup'): 'AW_TX_CAUSE(("pick-up of a drop: %ld %s, drop %lu"',
    ('aw_inventory.c', 'AW_WeaponKitGrant'): 'AW_TX_CAUSE(("dbg give weapons: the weapon kit"))',
    ('aw_inventory.c', 'AW_InventoryBootstrap'): 'AW_TX_CAUSE(("the starting outfit"))',
    ('aw_inventory.c', 'inv_spend_round'): 'AW_TX_CAUSE(("%s (OpenMW weaponanimation.cpp releaseArrow)"',
    ('aw_inventory.c', 'AW_InventoryGive'): 'AW_TX_CAUSE(("dbg give %s %ld"',
    ('aw_inventory.c', 'AW_InventoryGrantCommand'): 'AW_TX_CAUSE(("the diagnostic inventory wear of %s (test only)"',
    ('aw_inventory.c', 'AW_ContainerTake'): 'AW_TX_CAUSE(("container take: %d %s from reference %u%s"',
    ('aw_inventory.c', 'AW_ContainerPut'): 'AW_TX_CAUSE(("container put: %d %s into reference %u"',
    ('aw_inventory.c', 'take_row'): 'AW_TX_CAUSE(("pick-up: %s, reference %u%s"',
    ('aw_ledger_drops.c', 'AW_LedgerDrop'): 'AW_TX_CAUSE(("drop: %ld %s, drop %lu"',
    ('aw_ledger_drops.c', 'AW_LedgerPickup'): 'AW_TX_CAUSE(("pick-up of a drop: %ld %s, drop %lu"',
    ('aw_mwhost.c', 'host_item'): 'AW_TxCause("%s %ld by %s",verb==1?"AddItem":"RemoveItem"',
    ('aw_mwhost.c', 'were_player_change'): 'AW_TX_CAUSE(("the werewolf form %s (its robe, %s)"',
    ('aw_mwhost.c', 'soul_gems'): 'AW_TX_CAUSE(("a script\'s RemoveSoulGem %s"',
    ('aw_mwhost.c', 'uncalled_call'): 'AW_TX_CAUSE(("a script\'s AddSoulGem %s"',
    ('aw_mwhost.c', 'share_move'): 'AW_TX_CAUSE(("%s %s %d %s, reference %u",share_dead(reference)?"a body\'s search:"',
    ('aw_mwhost.c', 'AW_MwscriptTrade'): 'AW_TX_CAUSE(("bought from %s (reference %lu)"',
    ('aw_mwhost.c', 'AW_MwscriptConfiscate'): 'AW_TX_CAUSE(("taken back by %s (reference %lu): stolen from it',
    ('aw_mwhost.c', 'AW_MwscriptEnchant'): 'AW_TX_CAUSE(("enchanting: %s made of %s with %s"',
    ('aw_mwhost.c', 'console_command'): 'AW_TX_CAUSE(("the console\'s AddItem %d %s"',
    ('aw_opening.c', 'AW_OpeningTick'): 'AW_TX_CAUSE(("the opening: the release papers given"))',
    ('aw_scene.c', 'travel_ride'): 'if(aw_tx_item){AW_TxDealOpen();travel_cause(row->label,travel_price[i]);}',
    ('aw_security.c', 'use_spent'): 'AW_TX_CAUSE(("a lockpick or probe worn out (OpenMW security.cpp)"))',
    ('aw_security.c', 'repair_chosen'): 'AW_TX_CAUSE(("a repair tool worn out on %s (OpenMW repair.cpp)"',
    ('aw_soulgem.c', 'spend_gem'): 'AW_TX_CAUSE(("a soul gem spent with its soul (OpenMW recharge.cpp, enchanting.cpp)"',
    ('aw_soulgem.c', 'gem_give'): 'AW_TX_CAUSE(("dbg soulgem: the gem taken back, the filled-gem list full"))',
    ('aw_state.c', 'AW_CaptainDuties'): 'AW_TX_CAUSE(("the census captain\'s duties (A1_1_FindSpymaster 1), %d gold"',
    ('aw_state.c', 'AW_CourtyardTakeRing'): 'AW_TX_CAUSE(("pick-up: %s from the census courtyard (reference 172851)"',
}


def changes():
    """Every CHANGE call in the engine's C files: (file, the function it is in, its body from the head, the call's
    offset in that body)."""
    found = []
    for path in sorted(SRC.glob('*.c')):
        text = uncommented(path.read_text(encoding='latin-1'))
        heads = [(m.start(), m.group(1)) for m in HEAD.finditer(text)]
        for m in CHANGE.finditer(text):
            line = text[text.rfind('\n', 0, m.start()) + 1:m.start()]
            if DECLARATION.match(line):
                continue   # its own definition or a declaration
            inside = [(s, n) for s, n in heads if s < m.start()]
            if not inside:
                found.append((path.name, None, '', 0))
                continue
            start, name = inside[-1]
            end = text.find('\n}\n', start)
            found.append((path.name, name, text[start:end + 3], m.start() - start))
    return found


class EveryChangeHasItsCause(unittest.TestCase):
    """The walk: every call that changes the player's things is in a function the tables name; each one's words come
    before its first change and are ended after its last one; a stale table row fails too.

    Why (DBG-GOLD-TRANSACTION-LOG-75): the gold-only form (v0.0.75-dev12, 5b550223b) named causes for the gold paths it
    knew; this walk over that commit's sources finds 59 functions that change the player's things, 37 of them with no
    cause (a potion drunk, an arrow shot, a lockpick worn out, a bound item, a trade's sale, an enchanting, ...), so
    each of those changes would have read "cause unknown". A path added later without its cause fails here, before any
    play run; the "cause unknown" line stays as the net in play."""

    @classmethod
    def setUpClass(cls):
        cls.found = changes()

    def test_the_walk_finds_the_paths(self):
        self.assertGreater(len(self.found), 60)
        places = {(f, n) for f, n, _b, _a in self.found}
        for wrapper in WRAPPERS:
            self.assertIn(wrapper, places, wrapper)
            self.assertTrue(CHANGE.search(wrapper[1] + '(1)'), wrapper)   # its callers are walked in its place
        self.assertTrue(set(WRAPPERS).isdisjoint(CAUSES))

    def test_no_change_without_a_cause(self):
        named = set(CAUSES) | set(WRAPPERS)
        missing = sorted({(f, n) for f, n, _b, _a in self.found} - named, key=str)
        self.assertEqual(missing, [], 'a path that changes the player\'s things with no cause: give it '
                                      'AW_TX_CAUSE(("...")) before the change and AW_TX_CAUSE_END() after it, and a '
                                      'row in CAUSES')
        stale = sorted(set(CAUSES) - {(f, n) for f, n, _b, _a in self.found})
        self.assertEqual(stale, [], 'a CAUSES row whose function no longer changes anything')

    def test_words_before_every_change_and_ended_after(self):
        for f, name, body, at in self.found:
            if (f, name) in WRAPPERS:
                continue
            words = CAUSES[(f, name)]
            with self.subTest(path=(f, name)):
                self.assertIn(words, body)
                first = CAUSE.search(body)
                self.assertTrue(first and first.start() < at, (f, name, 'a change before any cause'))
                self.assertTrue(END.search(body[at:]), (f, name, 'no end after the change'))
                # every cause in the function has its end (one each, a service's end included)
                self.assertGreaterEqual(len(END.findall(body)), 1)

    def test_every_way_out_ends_the_words(self):
        done = set()
        for f, name, body, _at in self.found:
            if (f, name) in WRAPPERS or (f, name) in done:
                continue
            done.add((f, name))
            with self.subTest(path=(f, name)):
                self.assertEqual(unclosed_ways_out(body, CAUSE, END), [])

    def test_the_way_out_check_finds_a_missing_end(self):
        """The check itself, on small bodies: an early return without its end, a break out of a loop without it, and
        an end in an early way out that leaves a later one open, all found; the right forms pass."""
        bad = ('{\n AW_TX_CAUSE(("x"));\n if(a)return 0;\n AW_ItemAdd(s,i,1);\n AW_TX_CAUSE_END();\n return 1;\n}\n',
               '{\n for(;;){\n  AW_TX_CAUSE(("x"));\n  if(a)break;\n  AW_ItemAdd(s,i,1);\n  AW_TX_CAUSE_END();\n }\n}\n',
               '{\n AW_TX_CAUSE(("x"));\n if(a){AW_TX_CAUSE_END();return 0;}\n if(b)return 0;\n AW_ItemAdd(s,i,1);\n'
               ' AW_TX_CAUSE_END();\n return 1;\n}\n',
               '{\n AW_TX_CAUSE(("x"));\n if(a){\n  AW_ItemAdd(s,i,1);\n  AW_TX_CAUSE_END();\n }\n return 1;\n}\n')
        good = ('{\n AW_TX_CAUSE(("x"));\n if(a){AW_TX_CAUSE_END();return 0;}\n AW_ItemAdd(s,i,1);\n AW_TX_CAUSE_END();\n'
                ' if(b){f();return 0;}\n return 1;\n}\n',
                '{\n if(b){\n  AW_TX_CAUSE(("x"));AW_ItemAdd(s,i,1);AW_TX_CAUSE_END();\n }else{\n  if(c)return 0;\n }\n'
                ' return 1;\n}\n',
                '{\n AW_TX_CAUSE(("x"));\n for(;;){if(a)break;AW_ItemAdd(s,i,1);}\n AW_TX_CAUSE_END();\n}\n',
                '{\n if(aw_tx_item){AW_TxCause("{");}\n AW_ItemAdd(s,i,1);\n AW_TX_CAUSE_END();\n return;\n}\n',
                '{\n AW_TX_CAUSE(("x"));\n {\n  int k=1;\n  if(!AW_ItemAdd(s,i,k)){AW_TX_CAUSE_END();return 0;}\n'
                '  AW_TX_CAUSE_END();\n  f();\n }\n return 1;\n}\n')
        for body in bad:
            self.assertTrue(unclosed_ways_out(body, CAUSE, END), body)
        for body in good:
            self.assertEqual(unclosed_ways_out(body, CAUSE, END), [], body)


def code_only(body):
    """String and character literals blanked (their braces are no blocks), and the braces of an
    `if(aw_tx_item){...}` taken out: words given there stay open after that block (the barter's, a fare's)."""
    text = re.sub(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'',
                  lambda m: m.group(0)[0] + ' ' * (len(m.group(0)) - 2) + m.group(0)[-1], body)
    chars = list(text)
    for m in re.finditer(r'if\(aw_tx_item\)\{', text):
        depth, i = 0, m.end() - 1
        while i < len(chars):
            if chars[i] == '{':
                depth += 1
            elif chars[i] == '}':
                depth -= 1
                if not depth:
                    chars[m.end() - 1] = chars[i] = ' '
                    break
            i += 1
    return ''.join(chars)


def unclosed_ways_out(body, opens, closes):
    """The ways out of BODY (a return; a break or continue out of the loop it is in) taken while words (or a deal)
    given by OPENS are still open: opened in a block not left before that way out, with no CLOSES after them in a
    block not left before it either. An end inside an early way out's own block does not cover a later way out."""
    text = code_only(body)
    depth, d = [], 0
    for c in text:
        depth.append(d)
        d += 1 if c == '{' else -1 if c == '}' else 0
    depth.append(d)

    def live(a, b):   # the block holding A is not left before B
        return min(depth[a:b + 1]) >= depth[a]

    def covers(opened, e, p):
        """The end at E is on every path from OPENED to P: its block is not left before P, or it ends a plain
        `{ ... }` block (no if, else or loop before it) opened after OPENED whose own place covers P."""
        x = e
        while not live(x, p):
            s = x
            while s >= 0 and not (text[s] == '{' and depth[s] == depth[x] - 1):
                s -= 1
            head = text[:s].rstrip()
            if s <= opened or not head or head[-1] not in ';{}':
                return False
            x = s
        return True
    loops = []   # the opening brace of each loop's body
    for m in re.finditer(r'\b(?:for|while)\s*\(', text):
        i, n = m.end(), 1
        while n and i < len(text):
            n += 1 if text[i] == '(' else -1 if text[i] == ')' else 0
            i += 1
        rest = text[i:]
        if rest.lstrip().startswith('{'):
            loops.append(i + len(rest) - len(rest.lstrip()))
    loops += [m.end() - 1 for m in re.finditer(r'\bdo\s*\{', text)]
    o = [m.start() for m in opens.finditer(body)]
    c = [m.start() for m in closes.finditer(body)]
    found = []
    for m in re.finditer(r'\breturn\b[^;]*;|\bbreak\s*;|\bcontinue\s*;', text):
        p = m.start()
        floor = -1
        if not m.group(0).startswith('return'):
            inside = [q for q in loops if q < p and live(q + 1, p)]
            if not inside:
                continue   # a switch's break (its case ends there) or a loop without braces
            floor = max(inside)   # only what was opened inside that loop is left open by leaving it
        live_opens = [a for a in o if floor < a < p and live(a, p)]
        if live_opens and not any(live_opens[-1] < e < p and covers(live_opens[-1], e, p) for e in c):
            found.append(body[max(0, p - 160):m.end()])
    return found


# Each deal: where it opens, how it closes on every way out after it, in which function
DEALS = (
    ('aw_dialwin.c', 'static void bw_offer(void){', 'AW_TxDealOpen();',
     'AW_TX_DEAL_CLOSE(("barter with %s (reference %lu): %d bought, %d sold; the merchant\'s gold %ld -> %ld"'),
    ('aw_dialwin.c', 'static void run_result(int answer,int topic){', 'AW_TX_DEAL_OPEN();', 'result_deal_close();'),
    ('aw_dialwin.c', 'static void mend(int k){', 'SERVICE_CAUSE(', 'AW_TX_SERVICE_END();'),
    ('aw_dialwin.c', 'static void sm_buy(void){', 'SERVICE_CAUSE(', 'AW_TX_SERVICE_END();'),
    ('aw_dialwin.c', 'static void en_buy(void){', 'SERVICE_CAUSE(', 'AW_TX_SERVICE_END();'),
    ('aw_dialwin.c', 'static void buy_spell(int k){', 'SERVICE_CAUSE(', 'AW_TX_SERVICE_END();'),
    ('aw_dialwin.c', 'static void train(int k){', 'SERVICE_CAUSE(', 'AW_TX_SERVICE_END();'),
    ('aw_scene.c', 'static void travel_ride(int i) {', 'AW_TxDealOpen();', 'AW_TX_SERVICE_END();'),
    ('aw_alchemy.c', 'static int brew(int count){', 'AW_TX_DEAL_OPEN();', 'AW_TX_DEAL_CLOSE(("alchemy: %d of %d %s made'),
    ('aw_mwhost.c', 'int AW_MwscriptEnchant(const aw_made_item_t *made,int gem){', 'AW_TX_DEAL_OPEN();',
     'AW_TX_DEAL_CLOSE(("enchanting: %s (%s)",made->name,id));'),
    ('aw_state.c', 'int AW_CaptainDuties(void)', 'AW_TX_DEAL_OPEN();',
     'AW_TX_DEAL_CLOSE(("the census captain\'s duties (A1_1_FindSpymaster 1)"));'),
)


class EachDealSumsUp(unittest.TestCase):
    def test_every_deal_closes_on_every_way_out(self):
        for name, head, opens, closes in DEALS:
            with self.subTest(deal=head):
                body = uncommented(function(code(name), head))
                self.assertEqual(body.count(opens), 1)
                self.assertIn(closes, body[body.index(opens):])
                self.assertEqual(unclosed_ways_out(body, re.compile(re.escape(opens)), re.compile(re.escape(closes))),
                                 [])
        # the bribe moves gold one way only: its line, no deal
        self.assertNotIn('AW_TX_DEAL', function(code('aw_dialwin.c'), 'static void persuade(int kind){'))

    def test_the_service_opens_its_deal_and_names_the_speaker(self):
        dialwin = code('aw_dialwin.c')
        self.assertIn('#define SERVICE_CAUSE(what,name,price) do{if(aw_tx_item){AW_TxDealOpen();'
                      'service_cause(what,name,price);}}while(0)', dialwin)
        cause = function(dialwin, 'static void service_cause(const char *what,const char *name,int price){')
        self.assertIn('AW_MwscriptMerchantGold(speaker_record,speaker_reference)', cause)
        self.assertIn('gold,gold+price', cause)
        offer = function(dialwin, 'static void bw_offer(void){')
        self.assertIn('gold,gold-balance', offer)
        self.assertLess(offer.index('AW_TxDealOpen();'), offer.index('AW_MwscriptTrade('))
        self.assertLess(offer.index('AW_MwscriptPlayerGold(balance);'), offer.index('AW_TX_CAUSE_END();'))
        self.assertLess(offer.index('AW_MwscriptMerchantPaid(speaker_record,speaker_reference,-balance)'),
                        offer.index('AW_TX_DEAL_CLOSE(('))
        # a dialogue result is a deal (a reward, a hand-over, a gift, a fine), named by its topic and entry; the
        # debugger's own run of a result too
        close = function(dialwin, 'static void result_deal_close(void){')
        self.assertIn('AW_TxDealClose("dialogue result: %s (reference %lu), topic \\"%s\\", entry %ld"', close)
        self.assertEqual(uncommented(dialwin).count('result_deal_close();'), 2)
        self.assertEqual(uncommented(dialwin).count('AW_TX_DEAL_OPEN();'), 2)

    def test_the_console_remove_item(self):
        host = code('aw_mwhost.c')
        self.assertIn('AW_TX_CAUSE(("the console\'s RemoveItem %d %s",take,it.id));   /* DBG-GOLD-TRANSACTION-LOG-75 */\n'
                      '                if(AW_ItemAdd(&aw_state,it.id,-take))have-=take;\n'
                      '                AW_TX_CAUSE_END();', host)


class Switch(unittest.TestCase):
    def test_bound_only_while_on(self):
        log = uncommented(code('aw_goldlog.c'))
        self.assertEqual(log.count('aw_tx_item=on_item;'), 1)
        command = function(log, 'static void log_command(void){')
        self.assertIn('aw_tx_deal=on_deal;aw_tx_item=on_item;', command)
        self.assertLess(command.index('AW_TxReset();'), command.index('aw_tx_deal=on_deal;'))
        self.assertIn('aw_tx_item=NULL;aw_tx_deal=NULL;', command)
        init = function(log, 'void AW_GoldLogInit(void){')
        self.assertIn('Cmd_AddCommand("aw_gold",gold_command);', init)
        self.assertIn('Cmd_AddCommand("aw_transactionlog",log_command);', init)
        self.assertIn('aw_tx_item=NULL;aw_tx_deal=NULL;', init)
        self.assertIn('AW_GoldLogInit();', code('aw_debug.c'))

    def test_the_lines_only_read_and_are_not_saved(self):
        log = uncommented(code('aw_goldlog.c'))
        for word in ('AW_StateSet(', 'AW_ItemAdd(', 'AW_MwscriptPlayerGold(', 'Cvar_Set(', 'Cbuf_AddText(',
                     'AW_ResetRegister', 'AW_Save', 'malloc(', 'Hunk_'):
            self.assertNotIn(word, log, word)
        say = function(log, 'static void say(void){')
        self.assertLess(say.index('con_asked_reply++;'), say.index('Con_Printf("%s\\n",text);'))
        self.assertLess(say.index('Con_Printf("%s\\n",text);'), say.index('con_asked_reply--;'))

    def test_documented_lines_are_the_printed_ones(self):
        header = code('aw_goldlog.h')
        log = code('aw_goldlog.c')
        for text in ('Gold: ', ' carried (', 'Transaction log: on', 'Transaction log: off', 'Transaction: %s: ',
                     '; cause: ', '; cause unknown, asked "\n', '"from 0x%08lx (tools/map_pc.py names it from the link map)"',
                     'Transaction: deal: %s; the player gave ', '"; received "', 'no item', 'more kinds not listed'):
            self.assertIn(text, log, text)
        for text in ('Gold: N carried (gold_001)', 'Transaction: ID "NAME": B -> A (+D); cause: WORDS',
                     'cause unknown, asked from 0xADDRESS', 'Transaction: deal: WORDS; the player gave'):
            self.assertIn(text, header, text)


class Catalogue(unittest.TestCase):
    def test_debug_help_rows_page_and_lists(self):
        rows = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines()
        gold = [r for r in rows if r.startswith('DIAGNOSTICS|gold|aw_gold|')]
        log = [r for r in rows if r.startswith('DIAGNOSTICS|transactionlog|aw_transactionlog|')]
        self.assertEqual((len(gold), len(log)), (1, 1))
        self.assertIn('gold_001', gold[0])
        for word in ('on', 'off', 'status', 'Transaction:', 'every change of what the player carries', 'cause',
                     'deal', 'gave', 'received', 'caller', 'unsaved'):
            self.assertIn(word, log[0], word)
        page = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg gold` |', page)
        self.assertIn('| `dbg transactionlog` |', page)
        self.assertIn(log[0].split('|', 3)[3], page)
        self.assertIn(' aw_goldlog.c ', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        listed = (ROOT / 'tools/release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_goldlog.c', 'engine/aga/src/aw_goldlog.h', 'tests/aga_goldlog_test.c',
                     'tests/test_goldlog.py'):
            self.assertIn('"%s"' % name, listed, name)

    def test_the_developer_page_and_the_cost_row(self):
        dev = (ROOT / 'docs/FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn("### The player's gold and its transactions", dev)
        section = dev[dev.index("### The player's gold and its transactions"):]
        section = section[:section.index('\n### ', 5)]
        for text in ('`dbg gold`', '`dbg transactionlog on`', 'Transaction: gold_001 "Gold": ', 'Transaction: deal: ',
                     'cause unknown, asked from 0x', 'the player gave', 'tests/test_goldlog.py'):
            self.assertIn(text, section, text)
        cost = (ROOT / 'docs/performance/DEBUG_COST.md').read_text(encoding='utf-8')
        rows = [l for l in cost.splitlines() if '`dbg transactionlog' in l]
        self.assertEqual(len(rows), 1)
        self.assertIn('DBG-GOLD-TRANSACTION-LOG-75', rows[0])
        self.assertIn('deal', rows[0])


if __name__ == '__main__':
    unittest.main()
