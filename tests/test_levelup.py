# SPDX-License-Identifier: GPL-3.0-only
"""Levelling (LEVEL-UP-58, docs/CHARACTER_CREATION.md "Levelling"): the rules in host C, the builder's data file
from synthetic records, and the source contracts that wire the skill uses, the save, the box and the dbg route in."""
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class LevelupNativeTests(unittest.TestCase):
    def test_rules_requirement_use_raises_multipliers_box_level_up_and_picture(self):
        native.NativeSourceTests().compile_run('aga_levelup_rules_test.c', [SRC / 'aw_levelup_rules.c'], cflags=UBSAN)

    def test_rest_rules_restoration_until_healed_interruption_refusals_and_beds(self):
        # REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: the enemies near with the real Fight rating (aw_combat_rules.c)
        native.NativeSourceTests().compile_run('aga_rest_rules_test.c', [SRC / 'aw_rest_rules.c',
                                                                         SRC / 'aw_combat_rules.c'], cflags=UBSAN)


class RestEnemiesNearbySourceTests(unittest.TestCase):
    """REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: the rest window, the wait and a bed refuse with an aggressive actor near as
    the original does (OpenMW 0.53 worldimp.cpp canRest, mechanicsmanagerimp.cpp sleepInBed, actors.cpp
    getEnemiesNearby, combat.cpp isAggressive), not only while someone fights the player, and a fight only within the
    actors processing range (WAIT-DURING-COMBAT-36): one check, aw_wait.c AW_RestEnemiesNear (its callers pinned in
    tests/test_rest_range.py). The rule itself: aga_rest_rules_test.c above."""

    def test_the_refusal_asks_the_slots_beside_the_fight(self):
        wait = code('aw_wait.c')
        self.assertIn('AW_RestEnemiesNear(p,enemy,sizeof(enemy))>0,bed_reference!=0);', wait)
        self.assertNotIn('AW_CombatHostiles', wait)
        self.assertIn('rest_text("sNotifyMessage2","You can\'t rest here enemies are nearby."', wait)
        # the console names who on its own line; dbg rest's REFUSED reason stays the window's line
        self.assertIn('if(refusal&AW_REST_ENEMIES)Con_Printf("Rest refused: enemies near: %s\\n",enemy);\n'
                      '        return rest_refuse(line);', wait)
        # the one check: the player's fighters read as fighting him, then the slots' actors who would attack him
        check = wait[wait.index('int AW_RestEnemiesNear(edict_t *p,char *first,int size)\n{'):]
        check = check[:check.index('\n}\n')]
        self.assertIn('a.distance=distance;a.fighting=1;a.pure_water=(unsigned char)(water!=0);', check)
        self.assertIn('if(!AW_RestEnemyNear(&a))continue;', check)
        self.assertIn('return n+AW_AmbientEnemiesNearby(p,n?NULL:first,size);', check)
        # the old wait-only window (an image without the rest rules) refuses the same way
        opened = wait[wait.index('static void wait_open(void)'):]
        opened = opened[:opened.index('\n}\n')]
        self.assertIn('if(AW_RestEnemiesNear(svs.clients?svs.clients[0].edict:NULL,NULL,0)>0){enemies_notice();return;}',
                      opened)

    def test_each_actor_is_read_as_the_original_reads_it(self):
        amb = code('aw_ambient.c')
        start = amb.index('static int rest_actor(slot_t *s,edict_t *p,aw_rest_actor_t *a)')
        body = amb[start:amb.index('\n}\n', amb.index('int AW_AmbientEnemiesNearby(edict_t *p,char *first,int size)'))]
        for needle in ('dist=(float)Length(d)/AW_MOVE_UNIT_SCALE;',            # game units, as GetDistance
                       'if(dist>AW_REST_ENEMY_RANGE)return 0;',
                       'a->dead=(unsigned char)AW_ActorIsDead(e);',          # the one death reading
                       'a->follower=(unsigned char)follows_player(s,NUM_FOR_EDICT(p));',
                       'fight=AW_CombatAiSetting(fight,mod[0],1);',           # Frenzy and Calm in the Fight
                       '(fx&AW_AI_FX_CALM) || AW_ActorStationary(e)',         # isAggressionCapable
                       '(b.flags&AWR_SWIMS) && !(b.flags&(AWR_WALKS|AWR_FLIES|AWR_BIPEDAL))',   # isPureWaterCreature
                       'AW_DialNpcDisposition(e,&s->disp)+AW_CrimeDispositionOf((unsigned long)s->ref)',
                       'a->rating=AW_CombatFightRating(&aw_combat_ai,fight,disposition,aggro_d)+were;',
                       'if(!AW_RestEnemyNear(&a))continue;'):
            self.assertIn(needle, body, needle)
        # an escort is no follower here (getActorsFollowing: AiFollow only)
        follows = amb[amb.index('static int follows_player('):start]
        self.assertIn('if(s->travel!=3 && s->travel!=4)return 0;', follows)
        self.assertNotIn('travel==5', follows)
        # the range is OpenMW's actors processing range
        self.assertIn('#define AW_REST_ENEMY_RANGE 7168.0f', (SRC / 'aw_rest.h').read_text(encoding='utf-8'))

    def test_skill_books_raise_once_from_every_reading_route(self):
        # SKILL-BOOKS-MISSING-62: the real reader and levelling on the image's files: a placed book read where it lies
        # and a carried one read from the inventory each raise their skill once; a second read by either route nothing;
        # and dbg reader (DBGSCRIPT-READER-CLOSE-TAKE-75): the reader's own Take and Close for a script
        native.NativeSourceTests().compile_run('aga_skillbooks_test.c', [SRC / 'aw_reader.c', SRC / 'aw_levelup.c',
                                                                          SRC / 'aw_levelup_rules.c'], cflags=UBSAN)


def gmst(name, value):
    if name[0] == 'f':
        return {'NAME': name.encode() + b'\0', 'FLTV': struct.pack('<f', value)}
    if name[0] == 'i':
        return {'NAME': name.encode() + b'\0', 'INTV': struct.pack('<i', value)}
    return {'NAME': name.encode() + b'\0', 'STRV': value.encode('cp1252')}


def fixture_kinds():
    import prepare_levelup as p
    values = dict(zip(p.SETTINGS, (.75, 1.0, 1.25, .8, .1, 10, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 4, 4, 5)))
    kinds = {'GMST': {n.casefold(): gmst(n, v) for n, v in values.items()}, 'SKIL': {}, 'SOUN': {}}
    kinds['GMST']['snotifymessage39'] = gmst('sNotifyMessage39', 'Your %s skill increased to %d.')
    kinds['GMST']['slevelupmsg'] = gmst('sLevelUpMsg', 'Rest now.\n')
    for i in range(27):
        kinds['SKIL'][i] = {'INDX': struct.pack('<i', i), 'SKDT': struct.pack('<ii4f', i % 8, i % 3, 1 + i, .5, 0, 0)}
    return kinds


class LevelupBuilderTests(unittest.TestCase):
    def test_settings_text_has_every_setting_skill_row_text_and_level(self):
        import prepare_levelup as p
        text = p.settings_text(fixture_kinds(), {2: 'Two.', 3: 'Three.'}, 'levelup/skillraise.wav')
        lines = text.splitlines()
        self.assertEqual(lines[0], 'AWLU1')
        self.assertIn('set fMajorSkillBonus 0.75', lines)
        self.assertIn('set iLevelupMiscMultAttriubte 1', lines)
        self.assertIn('set iLevelUp10Mult 5', lines)
        self.assertEqual(len([l for l in lines if l.startswith('set ')]), 22)
        self.assertIn('skill 5 5 2 6 0.5 0 0', lines)
        self.assertEqual(len([l for l in lines if l.startswith('skill ')]), 27)
        self.assertIn('sound skillraise levelup/skillraise.wav', lines)
        self.assertIn('text sNotifyMessage39 Your %s skill increased to %d.', lines)
        self.assertIn('text sLevelUpMsg Rest now.', lines)          # control characters folded away
        self.assertNotIn('sLevelUpMenu2', text)                     # a missing line is left out, never invented
        self.assertIn('level 2 Two.', lines)
        self.assertTrue(text.endswith('\n'))

    def test_engine_and_builder_agree_on_the_settings(self):
        import prepare_levelup as p
        names = re.findall(r'"(\w+)"', code('aw_levelup_rules.c').split('setting_names[AW_LEVELUP_SETTING_COUNT]={')[1]
                           .split('};')[0])
        self.assertEqual(tuple(names), p.SETTINGS)
        pictures = set(re.findall(r'"(\w+)"', code('aw_levelup_rules.c').split('AW_LevelupClassImage')[1]
                                  .split('void AW_LevelupBoxOpen')[0]))
        self.assertEqual(pictures, set(p.PICTURES))

    def test_missing_setting_or_skill_refuses(self):
        import prepare_levelup as p
        kinds = fixture_kinds()
        del kinds['GMST']['ilevelup07mult']
        with self.assertRaises(ValueError):
            p.settings_text(kinds, {}, None)
        kinds = fixture_kinds()
        del kinds['SKIL'][26]
        with self.assertRaises(ValueError):
            p.settings_text(kinds, {}, None)

    def test_skill_books_list(self):
        """SKILL-BOOKS-MISSING-62: every live book with a skill, in folded ID order, its index its read-list bit."""
        import prepare_levelup as p

        def record(tag, subs, flags=0):
            body = b''.join(k.encode() + struct.pack('<I', len(v)) + v for k, v in subs)
            return tag.encode() + struct.pack('<III', len(body), 0, flags) + body

        def book(ident, skill, flags=0, extra=()):
            return record('BOOK', [('NAME', ident.encode() + b'\0'),
                                   ('BKDT', struct.pack('<fiiii', 1.0, 10, 0, skill, 0))] + list(extra), flags)
        raw = (book('BookSkill_Axe2', 6) + book('bookskill_alchemy1', 16) + book('BK_plain', -1) +
               book('bk_gone', 3, flags=0x20) + book('bk_dele', 3, extra=[('DELE', b'\0\0\0\0')]) +
               book('bk two words', 25) + record('MISC', [('NAME', b'thing\0')]))
        text, count = p.books_text(raw)
        self.assertEqual(count, 3)
        self.assertEqual(text.splitlines(), ['AWLB1', 'book 0 25 bk two words', 'book 1 16 bookskill_alchemy1',
                                             'book 2 6 bookskill_axe2'])
        self.assertIn('sBookSkillMessage', p.TEXTS)
        self.assertEqual(p.BOOKS_MAX, int(re.search(r'#define AW_BOOKS_READ_MAX (\d+)',
                                                    (SRC / 'aw_character.h').read_text(encoding='utf-8')).group(1)))

    def test_settings_text_carries_the_fight_and_magic_lines(self):
        """BOOK-READ-IN-COMBAT-70 and ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: the game's lines for a carried book in a fight
        (sInventoryMessage4) and for a worsened Corprus (sMagicCorprusWorsens), and the share of the sun that still
        burns under clouds (fMagicSunBlockedMult) as a "gmst" line, when the master has them; a missing one is left out,
        and the levelling's own 22 "set" lines stay as they were."""
        import prepare_levelup as p
        self.assertIn('sInventoryMessage4', p.TEXTS)
        self.assertIn('sMagicCorprusWorsens', p.TEXTS)
        self.assertEqual(p.GAME_VALUES, ('fMagicSunBlockedMult', 'fBarterGoldResetDelay', 'iBarterSuccessDisposition',
                                         'iBarterFailDisposition'))
        # TRANSACTIONS-AS-ORIGINAL-75: the merchants' gold, its refusals and the offer, the game's own words
        for key in ('sBarterDialog1', 'sBarterDialog2', 'sSellerGold', 'sOffer', 'sNotifyMessage9'):
            self.assertIn(key, p.TEXTS)
        kinds = fixture_kinds()
        lines = p.settings_text(kinds, {}, None).splitlines()
        self.assertFalse([l for l in lines if l.startswith('gmst ') or 'sInventoryMessage4' in l])
        kinds['GMST']['sinventorymessage4'] = gmst('sInventoryMessage4', 'You cannot read during battle.')
        kinds['GMST']['smagiccorprusworsens'] = gmst('sMagicCorprusWorsens', 'Your case of Corprus has worsened.')
        kinds['GMST']['fmagicsunblockedmult'] = gmst('fMagicSunBlockedMult', .5)
        kinds['GMST']['fbartergoldresetdelay'] = gmst('fBarterGoldResetDelay', 24.0)
        lines = p.settings_text(kinds, {}, None).splitlines()
        self.assertIn('gmst fBarterGoldResetDelay 24', lines)
        kinds['GMST']['ibartersuccessdisposition'] = gmst('iBarterSuccessDisposition', 1)
        lines = p.settings_text(kinds, {}, None).splitlines()
        self.assertIn('gmst iBarterSuccessDisposition 1', lines)
        kinds['GMST']['ibarterfaildisposition'] = gmst('iBarterFailDisposition', -1)
        lines = p.settings_text(kinds, {}, None).splitlines()
        self.assertIn('gmst iBarterFailDisposition -1', lines)
        self.assertIn('text sInventoryMessage4 You cannot read during battle.', lines)
        self.assertIn('text sMagicCorprusWorsens Your case of Corprus has worsened.', lines)
        self.assertIn('gmst fMagicSunBlockedMult 0.5', lines)
        self.assertEqual(len([l for l in lines if l.startswith('set ')]), 22)
        # the engine reads the "gmst" lines by name, apart from the levelling's "set" lines
        self.assertIn('Q_sscanf(line,"gmst %63s %f",key,&v)==2', code('aw_levelup.c'))

    def test_settings_text_carries_the_companion_share_words(self):
        """DIALOGUE-COMPANION-SHARE-MISSING-68 (v0.0.70): the talk window's Companion Share entry and its share window's
        "Profit Value" and closing question are the game's own words (OpenMW 0.53 mwgui/dialogue.cpp 619-620,
        companionwindow.cpp 179-206). Tribunal and Bloodmoon carry them, Morrowind.esm does not: the base game alone
        writes none of them (the engine's English then), the expansions write each one, the warning's double space
        folded, short enough for the engine's line (aw_levelup.c game_text reads 400 bytes a line). Before v0.0.70
        none was written."""
        import prepare_levelup as p
        words = {'sCompanionShare': 'Companion Share', 'sProfitValue': 'Profit Value',
                 'sCompanionWarningMessage': 'Your mercenary is poorer now than when he contracted with you.  Your '
                                             'mercenary will quit if you do not give him gold or goods to bring his '
                                             'Profit Value to a positive value.',
                 'sCompanionWarningButtonOne': 'Let the mercenary quit.',
                 'sCompanionWarningButtonTwo': 'Return to Companion Share display.'}
        for key in words:
            self.assertIn(key, p.TEXTS)
        kinds = fixture_kinds()
        lines = p.settings_text(kinds, {}, None).splitlines()
        self.assertFalse([l for l in lines if 'sCompanion' in l or 'sProfitValue' in l])
        for key, value in words.items():
            kinds['GMST'][key.casefold()] = gmst(key, value)
        lines = p.settings_text(kinds, {}, None).splitlines()
        self.assertIn('text sCompanionShare Companion Share', lines)
        self.assertIn('text sProfitValue Profit Value', lines)
        self.assertIn('text sCompanionWarningButtonOne Let the mercenary quit.', lines)
        self.assertIn('text sCompanionWarningButtonTwo Return to Companion Share display.', lines)
        warning = next(l for l in lines if l.startswith('text sCompanionWarningMessage '))
        self.assertIn('with you. Your mercenary', warning)
        self.assertLess(len(warning.encode('cp1252')), 400)
        self.assertIn('char line[400];', code('aw_levelup.c'))
        # the readers: the entry's word in the talk window, the profit's word and the question in the share
        self.assertIn('AW_LevelupGameText("sCompanionShare",companion_word,sizeof(companion_word))', code('aw_dialwin.c'))
        strip = code('aw_cstrip.c')
        self.assertIn('AW_LevelupGameText("sProfitValue",strip->profit_word,sizeof(strip->profit_word))', strip)
        for key in ('sCompanionWarningMessage', 'sCompanionWarningButtonOne', 'sCompanionWarningButtonTwo'):
            self.assertIn('"%s"' % key, strip)

    def test_level_texts_from_the_install_ini(self):
        import prepare_levelup as p
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder) / 'Data Files'
            data.mkdir()
            self.assertEqual(p.ini_levels(data), {})
            (Path(folder) / 'Morrowind.ini').write_bytes(b'[Level Up]\r\nLevel2=First  words.\r\nLevel3=Second.\r\n'
                                                         b'Default=Other.\r\n[Weather]\r\nLevel4=no\r\n')
            self.assertEqual(p.ini_levels(data), {2: 'First words.', 3: 'Second.'})


class LevelupSourceContractTests(unittest.TestCase):
    def test_skill_uses_are_reported_where_they_happen(self):
        combat = code('aw_combat.c')
        self.assertIn('AW_LevelupUse(AW_SK_BLOCK,0,1);', combat)
        self.assertIn('AW_LevelupUse(you.weapon?you.weapon_skill:AW_SK_H2H,0,1);', combat)
        self.assertIn('AW_LevelupUse(c==1?AW_SK_LIGHT:c==2?AW_SK_MEDIUM:c==3?AW_SK_HEAVY:AW_SK_UNARMORED,0,1);', combat)
        # MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74: the player's blow past the hit chance trains its weapon's skill whatever
        # follows it, a block or a full resistance (OpenMW 0.53 npc.cpp hit 636-641, before blockMeleeAttack at 667);
        # before, only the branch of a blow that landed with an effect made the use
        strike = combat[combat.index('static void player_strike(edict_t *p) {'):]
        strike = strike[:strike.index('\n}\n')]
        use = 'if(out.outcome!=AW_HIT_MISS)AW_LevelupUse(you.weapon?you.weapon_skill:AW_SK_H2H,0,1);'
        self.assertEqual(strike.count('AW_LevelupUse('), 1)
        self.assertIn(use, strike)
        self.assertLess(strike.index('AW_CombatSwingClaws('), strike.index(use))      # after the blow's own rolls
        self.assertLess(strike.index(use), strike.index('if(out.outcome==AW_HIT_BLOCKED){'))
        self.assertLess(strike.index(use), strike.index('else if(out.no_effect){'))
        # the shot likewise: every shot past the hit chance trains Marksman (or the thrown weapon's skill), one of no
        # effect too (combat.cpp projectileHit 244-276); a shot is never blocked
        shot = combat[combat.index('static void player_shot_hit('):]
        shot = shot[:shot.index('\n}\n')]
        marks = 'AW_LevelupUse(you.weapon?you.weapon_skill:AW_SK_MARKSMAN,0,1);'
        self.assertEqual(shot.count('AW_LevelupUse('), 1)
        self.assertLess(shot.index('if(out.outcome==AW_HIT_MISS || out.outcome==AW_HIT_BLOCKED)'), shot.index(marks))
        self.assertLess(shot.index(marks), shot.index('if(!out.no_effect){'))
        self.assertIn('victim->block_off=1;', combat[combat.index('static void shot_swing('):])
        move = code('aw_move.c')
        self.assertIn('if(jumped)AW_LevelupUse(AW_LU_ACROBATICS,AW_USE_JUMP,1);', move)
        self.assertIn('(p->v.button2 || prev_jump)', move)     # a tapped jump counts (SKILL-RAISE-NOT-SEEN-62)
        self.assertIn('AW_LevelupMoveSeconds(', move)
        self.assertIn('AW_LevelupRaise(which,AW_RAISE_TRAINER)', code('aw_dialwin.c'))
        self.assertIn('AW_LevelupUse(25,r.success?0:1,1);', code('aw_dialwin.c'))
        # Mercantile_Success once per haggle won by the roll, after the trade, scaled by the share haggled (the
        # player's offer against the merchant's price; TRANSACTIONS-AS-ORIGINAL-75: an offer taken as the merchant's
        # own draws no skill use, OpenMW 0.53 tradewindow.cpp haggle returns before it)
        # (BARTER-UI-ICONS-62: the Barter window's Offer over the whole offer, the merchant's offer MO against the
        # player's BALANCE, both below 0 while the player pays)
        trade = code('aw_dialwin.c').split('static void bw_offer(void){')[1].split('\n}')[0]
        self.assertEqual(trade.count('AW_LevelupUse('), 1)
        use = trade.index('AW_LevelupUse(AW_LU_MERCANTILE,AW_USE_MERCANTILE_SUCCESS,')
        self.assertIn('AW_LevelupMercantileScale(mo<0,balance<0?-balance:balance,mo<0?-mo:mo));', trade)
        self.assertLess(trade.index('AW_MwscriptTrade('), use)
        self.assertLess(trade.index('if(answer==AW_HAGGLE_ACCEPTED)'), use)

    def test_the_box_has_no_cancel(self):
        ui = code('aw_worldui.c')
        self.assertLess(ui.index('if(key==K_ESCAPE && modal==4 && aw_worldui_panel_holds_escape)'),
                        ui.index('if(key==K_ESCAPE || (modal==1'))
        self.assertIn('aw_worldui_panel_holds_escape=0;', ui.split('static void close_panel(void){')[1][:80])
        box = code('aw_levelup.c')
        self.assertIn('aw_worldui_panel_holds_escape=1;', box)
        self.assertIn('if(key==K_ESCAPE)return 1;', box)

    def test_save_carries_the_levelling(self):
        codec = code('aw_save_codec.c')
        self.assertIn('(levelling_used(&copy.character)?64U:0U)', codec)
        self.assertIn("if(!error && data[3]=='4' && (features&64))levelling_fields(&candidate.character);", codec)
        # bit 128: the dated journal history (JOURNAL-ORIGINAL-VIEW-59), 256: up to 128 kinds of item, 512: any number
        # of kinds (INVENTORY-ORIGINAL-LIMITS-61)
        # bit 1024: the skill books read (SKILL-BOOKS-MISSING-62), 2048: the map markers (MAP-MULTI-MARKERS-66),
        # 4096: the explored map (MAP-EXPLORED-SAVE-BLOCK-66), 8192: the packed actor rows (SAVE-ACTOR-ROWS-256-66)
        # bits up to 16384 (the item instances); a refusal names its field (SAVE-REFUSED-VALUE-RANGE-NIBANI-75)
        # 32768: the player's skills' parts (PLAYER-FORTIFY-END-AS-DAMAGE-61), 65536: the debug-use mark's kinds
        # (SAVE-ANCESTRY-75)
        self.assertIn('if(!error && features>0x1ffff)refuse_int("the save\'s feature bits",-1,NULL,(long)features,0,0x1ffff);',
                      codec)
        self.assertIn('(books_words(&copy.character)?1024U:0U)', codec)
        self.assertIn("if(!error && data[3]=='4' && (features&1024))books_fields(&candidate.character);", codec)

    def test_skill_book_read_and_held_raise_line(self):
        # SKILL-BOOKS-MISSING-62: every route the reader opens a book by reports the read (OpenMW 0.53
        # mwworld/actionread.cpp makes no difference): a placed book (E on it) and a carried one (the inventory's
        # Read, which a bought, given or looted book is read by); the rule marks it read once (aw_levelup_rules.c,
        # host tested by tests/aga_levelup_rules_test.c and, on the real reader, tests/aga_skillbooks_test.c)
        reader = code('aw_reader.c')
        for route in ('static int book_open(unsigned reference)', 'static int carried_open(const char *id)'):
            body = reader.split(route)[1].split('\n}')[0]
            self.assertEqual(body.count('AW_LevelupBookRead(id);'), 1, route)
            self.assertLess(body.index('active=1;'), body.index('AW_LevelupBookRead(id);'), route)   # once it is open
        lu = code('aw_levelup.c')
        read = lu.split('int AW_LevelupBookRead(const char *id)')[1].split('\n}')[0]
        self.assertIn('if(AW_LevelupBookFirstRead(&aw_levelup_rules,player_class(),&aw_character,index,book_skill)<1)'
                      'return 0;', read)
        self.assertIn('return raised(book_skill,was_due,1);', read)
        rules = code('aw_levelup_rules.c')
        self.assertIn('if(c->books_read[index>>5]&bit)return -1;', rules)
        self.assertIn('return r->loaded && AW_LevelupSkillRaise(r,k,c,skill,AW_RAISE_BOOK)?1:0;', rules)
        # SKILL-RAISE-NOT-SEEN-62: the raise line is held against the same blow's voice and hit lines
        self.assertIn('AW_UIHeldNotice(line,due?6:4,3);', lu)
        self.assertNotIn('AW_UISubtitle("",line,due?6:4)', lu)
        # LEVEL-UP-INGAME-62: Acrobatics from a landing that hurt without a knockdown
        self.assertIn('if(!knockdown)AW_LevelupUse(AW_LU_ACROBATICS,AW_USE_FALL,1);', code('aw_move.c'))

    def test_no_carried_book_read_in_a_fight(self):
        # BOOK-READ-IN-COMBAT-70 (OpenMW 0.53 mwworld/actionread.cpp 30-38): the inventory's Read of a carried book or
        # scroll in a fight says the game's sInventoryMessage4 and opens nothing; it asks after the item's script (as
        # mwgui/inventorywindow.cpp useItem 610-679: PCSkipEquip and OnPCEquip first) and before the window closes, so
        # the window stays with its line (in the notice box every action's result uses since
        # INVENTORY-USE-NO-RESULT-NOTICE-72); the double-click reaches the same branch (the use key's call). A book lying
        # in the world is read in a fight (the reader's book_open does not ask): so it can be picked up.
        ui = code('aw_worldui.c')
        read = ui.split('}else if(action==4 && inventory_readable(item)){')[1].split('}else if(action==2')[0]
        fight = read.index('if(aw_worldui_in_combat && aw_worldui_in_combat()){')
        self.assertLess(read.index('aw_worldui_equip_script(item,AW_EQUIP_SCRIPT_BOOK)'), fight)
        self.assertLess(fight, read.index('close_panel();'))
        refusal = read[fight:read.index('close_panel();')]
        self.assertIn('aw_worldui_game_text("sInventoryMessage4",line,sizeof(line))', refusal)
        self.assertIn('inventory_result(line);return;', refusal)
        self.assertNotIn('aw_worldui_read(', refusal)
        double = ui.split('static void inventory_double(int row){')[1].split('\n}\n')[0]
        self.assertIn('inventory_use_selected();', double)
        self.assertIn('int a=inventory_primary(inventory_selected());', ui)
        reader = code('aw_reader.c')
        self.assertIn('if(!aw_worldui_in_combat)aw_worldui_in_combat=AW_PlayerInCombat;', reader)
        self.assertNotIn('AW_PlayerInCombat()', reader.split('static int book_open(unsigned reference)')[1].split('\n}')[0])

    def test_engine_wiring_build_route_and_budget(self):
        make = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        self.assertIn(' aw_levelup_rules.c aw_levelup.c ', make)
        self.assertIn('AW_LevelupInit();', code('aw_debug.c'))
        self.assertIn('Cmd_AddCommand("aw_levelup",levelup_command);', code('aw_levelup.c'))
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('PLAYTESTING|levelup|aw_levelup|', catalogue)
        self.assertIn('PLAYTESTING|skill progress|aw_levelup|', catalogue)
        budget = json.loads((ROOT / 'tests/resident_registry_budget.json').read_text(encoding='utf-8'))
        self.assertIn('aw_levelup', budget['entries']['commands'])
        combat = (ROOT / 'tools/prepare_combat.py').read_text(encoding='utf-8')
        self.assertIn("report['levelup'] = prepare_levelup(data_files, id1)", combat)
        self.assertIn('triumph_id=manual_lookup("mw_triumph",&group);', code('aw_music.c'))
        shipped = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for path in ('engine/aga/src/aw_levelup.c', 'engine/aga/src/aw_levelup.h', 'engine/aga/src/aw_levelup_rules.c',
                     'tools/prepare_levelup.py', 'tests/aga_levelup_rules_test.c', 'tests/aga_skillbooks_test.c',
                     'tests/test_levelup.py'):
            self.assertIn(path, shipped)

    def test_dbg_setattr_is_the_consoles_set_and_refuses_whole(self):
        # DBG-SET-ATTRIBUTES-73: each base by the original console's own line on the player (player->SetStrength V:
        # aw_mwconsole.c, the MWScript host's SetStrength), then what follows by OpenMW's setAttribute rule, worked out
        # on the Set's own way back to the sheet (aw_mwhost.c player_store, AW_LevelupSheetStore; MWSCRIPT-DERIVED-
        # MAXIMA-NOT-FOLLOWED-68, tests/test_derived_maxima_native.py) and not a second time here; every pair checked
        # before any is set; refused in a fight; the last line OK or REFUSED. Fails on a command that writes the sheet
        # itself or sets half a line
        lv = code('aw_levelup.c')
        self.assertIn('Cmd_AddCommand("aw_setattr",setattr_command);', lv)
        setter = lv[lv.index('static int attribute_set('):lv.index('static void setattr_command(void)')]
        self.assertIn('Q_snprintf(text,sizeof(text),"player->set%s %d",name,value);', setter)
        self.assertIn('if(!AW_MwConsoleLine(text) || aw_character.attributes[i]!=value){', setter)
        self.assertNotIn('AW_LevelupMaximaFollow(', setter)
        self.assertIn('AW_LevelupSheetStore(&aw_character,a->attr_base,a->attr_mod,a->dyn_base,a->dyn_cur,'
                      'AW_LevelupMagickaMult(),extra,', code('aw_mwhost.c'))
        self.assertNotIn('aw_character.attributes[i]=', setter)
        cmd = lv[lv.index('static void setattr_command(void)'):lv.index('static void levelup_command(void)')]
        ready = lv[lv.index('static int setattr_ready(void)'):lv.index('static void menu_set(int i,int value)')]
        self.assertIn('if(AW_PlayerInCombat()){Con_Printf("dbg setattr: REFUSED: in a fight', ready)
        self.assertLess(cmd.index('if(!setattr_ready())return;'), cmd.index('attribute_set('))
        self.assertLess(cmd.index('seen|=1<<i;which[k]=i;value[k]=x;'), cmd.index('attribute_set('))
        self.assertIn('if(n>1 && !Q_strcasecmp(Cmd_Argv(n-1),"uncapped")){top=255;n--;}', cmd)
        self.assertIn('dbg setattr: OK, %d set (kind: debug intervention', cmd)
        self.assertIn('static const char *const attribute_short[8]={"str","int","wil","agi","spd","end","per","lck"};', lv)
        # the dispatcher takes the eight pairs in one line (dbg, setattr, 16 words, uncapped)
        self.assertIn('#define DEBUG_ARGS 20', code('aw_console.c'))
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        for word in ('setattr', 'setattribute', 'settattr'):
            self.assertIn('PLAYTESTING|%s|aw_setattr|' % word, catalogue)

    def test_dbg_setattr_menu(self):
        # DBG-SET-ATTRIBUTES-73, the menu form: dbg setattr alone opens the console-font list box titled as asked, the
        # eight attributes between two triangles; Left/Right and the triangles step a value through the same
        # attribute_set as the typed form (0..100, refused in a fight); Enter opens the value box (dbg setlvl's kind)
        # and the menu comes back after it. Fails on a menu that writes the sheet itself or steps past 0..100
        lv = code('aw_levelup.c')
        cmd = lv[lv.index('static void setattr_command(void)'):lv.index('static void levelup_command(void)')]
        self.assertIn('if(n==1){setattr_menu();return;}', cmd)
        self.assertLess(cmd.index('if(n==1){setattr_menu();return;}'), cmd.index('"uncapped"'))
        menu = lv[lv.index('static void setattr_menu(void)'):lv.index('static void setattr_command(void)')]
        self.assertIn('s.title="DEBUG MODE ATTRIBUTE SETTING MENU";s.count=8;s.label=menu_label;s.detail=menu_detail;'
                      's.step=menu_step;', menu)
        self.assertIn('s.title=value_title;s.count=101;s.label=value_label;s.chosen=value_chosen;', menu)
        sets = lv[lv.index('static void menu_set(int i,int value)'):lv.index('static const char *menu_label(')]
        self.assertLess(sets.index('!setattr_ready()'), sets.index('attribute_set('))
        self.assertLess(sets.index('if(value<0 || value>100){'), sets.index('attribute_set('))
        self.assertIn('dbg setattr: OK, 1 set (kind: debug intervention', sets)
        self.assertIn('menu_set(row,aw_character.attributes[row]+delta);', lv)
        self.assertIn('menu_attribute=row;Cbuf_AddText("aw_setattr_value\\n");', lv)
        self.assertIn('menu_set(menu_attribute,row);Cbuf_AddText("aw_setattr\\n");', lv)
        self.assertIn('Cmd_AddCommand("aw_setattr_value",setattr_value_command);', lv)
        self.assertNotIn('aw_character.attributes[row]=', lv)
        # the list box's step (aw_listbox.c): Left/Right before the category keys, a click on either end's triangle
        box = code('aw_listbox.c')
        key = box[box.index('static int key(int k,int mouse_x,int mouse_y){'):box.index('int AW_ListBoxOpen(')]
        self.assertLess(key.index('if(spec.step && (k==K_LEFTARROW || k==K_RIGHTARROW))return step_row('),
                        key.index('case K_LEFTARROW:r=AW_ListBoxKey(&box,AW_LBKEY_LEFT);break;'))
        self.assertIn('return step_row(mouse_x<step_left_end()?-1:1);', key)
        self.assertIn('for(j=0;j<n;j++)AW_UIFill(right_way?x+n-1-j:x+j,y+n-1-j,1,j*2+1,colour);', box)
        self.assertIn('void (*step)(void *ctx,int row,int delta);', code('aw_listbox.h'))

    def test_docs_describe_levelling(self):
        docs = (ROOT / 'docs/CHARACTER_CREATION.md').read_text(encoding='utf-8')
        self.assertIn('## Levelling', docs)
        self.assertIn('dbg levelup', docs)
        self.assertIn('Levelling', (ROOT / 'docs/COMBAT.md').read_text(encoding='utf-8'))


class SpawnHealthTests(unittest.TestCase):
    """PLAYER-HEALTH-OVER-MAX-63: a map loaded fresh (a console map, a restart) gave the player Quake's 100 of a
    sheet maximum of 40; the spawn takes the sheet's health, never above its maximum."""

    def test_fresh_spawn_takes_the_sheet_health_capped_at_the_maximum(self):
        scene = code('aw_scene.c')
        spawn = scene[scene.index('void AW_SceneSpawn(edict_t *p)'):scene.index('void AW_SceneTick(void)')]
        fresh = spawn[spawn.index('aw_scene_followers(p,-1)'):spawn.index('AW_IntroSpawn();')]
        self.assertIn('if(aw_character.valid && aw_character.maximum[0]>0)', fresh)
        self.assertIn('p->v.health=aw_character.current[0]>0&&aw_character.current[0]<=aw_character.maximum[0]?'
                      'aw_character.current[0]:aw_character.maximum[0];', re.sub(r'\s+', '', fresh))
        # a load sets its own health after this
        self.assertLess(spawn.index('aw_character.maximum[0]>0'), spawn.index('AW_SaveSpawn();'))

    def test_the_fight_sheet_reads_the_characters_maxima_and_caps_the_current(self):
        # v0.0.63-dev5 release check: in the arena after dbg maxstats the status read 920/93: the set fighter's
        # maximum (93) beside the entity's health (920, the sheet's new maximum). The fight sheet takes the
        # character's maxima (the arena copies the set fighter's into the character at the start) and never a
        # current value above them, with a set fighter and without
        combat = code('aw_combat.c')
        sheet = combat[combat.index('void AW_CombatPlayerSheet(aw_fighter_t *o) {'):]
        sheet = sheet[:sheet.index('\n}\n')]
        preset = sheet[sheet.index('if(aw_combat_player_preset){'):sheet.index('return;')]
        self.assertIn('if(aw_character.valid && aw_character.maximum[0]>o->health_max)o->health_max=aw_character.maximum[0];',
                      preset)
        self.assertIn('if(aw_character.valid && aw_character.maximum[2]>o->fatigue_max)o->fatigue_max=aw_character.maximum[2];',
                      preset)
        self.assertIn('if(o->health>o->health_max)o->health=o->health_max;', preset)
        self.assertIn('if(o->fatigue>o->fatigue_max)o->fatigue=o->fatigue_max;', preset)
        own = sheet[sheet.index('return;'):]
        self.assertIn('if(o->health>o->health_max)o->health=o->health_max;', own)
        arena = code('aw_arena.c')
        self.assertIn('aw_character.maximum[0]=player_preset.health_max;', arena)


if __name__ == '__main__':
    unittest.main()
