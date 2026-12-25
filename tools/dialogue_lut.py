#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The dialogue table (AWDL1, id1/dialogue.lut): every NPC record's conversation topics, their answers in the
original's order with the run-time conditions as the voice table's 8-byte condition records, the answers' result
scripts and hyperlinks, and every quest's journal entries (DIALOGUE-57; docs/DIALOGUE_DESIGN.md). The creatures that
have lines get rows too, in the voice table's order, by a creature's rule (TopicCreatureContext;
DIALOGUE-CREATURE-SPEAKERS-66).

The method is the voice table's (tools/greeting_lut.py): for every NPC record and every Topic and Persuasion INFO of
Morrowind.esm, the tests that read only the speaker's record are decided here (mwad.dialogue.Context.compile, the rule
of OpenMW's mwdialogue/filter.cpp, with Choice left for run time); what can change while the game runs becomes
condition records with the voice table's opcodes, so greetings, voice lines and topics share one evaluator
(engine/aga/src/aw_glut.c AW_GlutCond). An entry is one INFO with the run-time conditions some NPCs see; its audience
is the set of those NPCs. The entries of a topic with the same audience form one list, in the original's order, cut
after its first entry without a run-time condition (first match, OpenMW Filter::search); an NPC's candidates for a
topic are the merge of the few lists whose audience holds it (a list set). An NPC row lists its topics with their
list sets; equal rows, list sets, texts and scripts are stored once.

Only a small index stays in memory on the Amiga (the resident part: topic rows, NPC row offsets, the fixture,
globals and names); the rows, lists, entries, conditions, links, journal, topic names, scripts and texts are read
from the file per conversation (docs/DIALOGUE_DESIGN.md "Plan").

  python3 tools/dialogue_lut.py --data-files DIR --out dialogue.lut [--report report.json] [--jobs N]
"""
import argparse
import hashlib
import json
import re
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))

import greeting_lut as G  # noqa: E402  (the voice table: NPC order, condition opcodes, strings)
import text_defines  # noqa: E402  (the engine's define codes, aw_textdef.c)

MAGIC = b'AWDL'
VERSION = 3                      # 3: the factions' rank requirements, the last section (aw_dial.h AW_DIAL_VERSION)
NAME = 'dialogue.lut'
HEADER = 96
# after the magic: version, functions; then the counts of topics, npcs, row bytes, list sets, list set items, lists,
# list items, entries, conditions, globals, names, links, quests, journal entries, string bytes, topic string
# bytes, script bytes, text bytes; then the SHA-256 prefix of the NPC order (the voice table's rows), the topic
# "Info Refusal" (NONE16 none) and three zeros
HEADER_FORMAT = '>HH18I8sHHHH'
INFO_REFUSAL = 'info refusal'
LOCAL_FLOAT = 0x4000             # a Local / NotLocal operand: the slot in the speaker's script, this bit for a float
# The game settings the engine's disposition reads (engine/aga/src/aw_dial.h AW_DIAL_SET_*, in this order; the rule
# of OpenMW's MechanicsManager::getDerivedDisposition, our own code), from the master's GMST records (0 when absent,
# listed in the report)
SETTINGS = ('fDispRaceMod', 'fDispPersonalityMult', 'fDispPersonalityBase', 'fDispFactionRankMult',
            'fDispFactionRankBase', 'fDispFactionMod', 'fDispCrimeMod', 'fDispDiseaseMod', 'fDispWeaponDrawn',
            # persuasion (OpenMW MechanicsManager::getPersuasionDispositionChange and getPersuasionRatings)
            'fPersonalityMod', 'fLuckMod', 'fReputationMod', 'fLevelMod', 'fBribe10Mod', 'fBribe100Mod',
            'fBribe1000Mod', 'iPerMinChance', 'iPerMinChange', 'fPerDieRollMult', 'fPerTempMult', 'fFatigueBase',
            'fFatigueMult', 'iTrainingMod', 'fSpellValueMult', 'fRepairMult', 'fEffectCostMult', 'fSpellMakingValueMult',
            'fEnchantmentValueMult', 'fEnchantmentChanceMult', 'fEnchantmentConstantChanceMult',
            'fEnchantmentConstantDurationMult', 'fEnchantmentMult', 'iSoulAmountForConstantEffect',
            # the haggle (OpenMW 0.53 mwgui/tradewindow.cpp haggle; TRANSACTIONS-AS-ORIGINAL-75)
            'fDispositionMod', 'fBargainOfferBase', 'fBargainOfferMulti')
FACTION_ID = 32                  # a faction row: its folded id, NUL padded


def settings_of(kinds):
    """([float] in SETTINGS order, [missing names]) from the GMST records."""
    from mwad.esm import first
    values, missing = [], []
    for name in SETTINGS:
        record = kinds.get('GMST', {}).get(name.casefold(), [])
        raw, whole = first(record, 'FLTV'), first(record, 'INTV')
        if len(raw) == 4:
            values.append(struct.unpack('<f', raw)[0])
        elif len(whole) == 4:                                   # an i-setting: its whole number, kept as a float
            values.append(float(struct.unpack('<i', whole)[0]))
        else:
            values.append(0.0)
            missing.append(name)
    return values, missing


def factions_of(kinds):
    """([folded faction id] sorted by bytes, [(faction, other, reaction)]) of the FACT records (their ANAM/INTV
    reaction pairs; a faction absent from another's list reacts 0)."""
    from mwad.esm import string
    ids = sorted(kinds.get('FACT', {}), key=lambda k: k.encode('cp1252', 'replace'))
    ids = [i for i in ids if len(i.encode('cp1252', 'replace')) < FACTION_ID]
    index = {k: n for n, k in enumerate(ids)}
    reactions = []
    for n, k in enumerate(ids):
        other = None
        for tag, data in kinds['FACT'][k]:
            if tag == 'ANAM':
                other = string(data, 'ANAM', errors='replace').casefold()
            elif tag == 'INTV' and other is not None and len(data) == 4:
                if other in index:
                    reactions.append((n, index[other], max(-32768, min(32767, struct.unpack('<i', data)[0]))))
                other = None
    return ids, sorted(reactions)


RANKS = 10                       # a faction's rank names (the original has at most ten)


def rank_names(kinds, ids):
    """[[RANKS names]] of the factions IDS (FACT RNAM in order, '' past the last)."""
    from mwad.esm import string
    out = []
    for k in ids:
        names = [string(d, 'RNAM', errors='replace') for tag, d in kinds['FACT'][k] if tag == 'RNAM'][:RANKS]
        out.append(names + [''] * (RANKS - len(names)))
    return out


RANK_REQ = 112                   # a faction's rank requirements (aw_dial.h AW_DIAL_RANK_REQ)


def rank_requirements(kinds, ids):
    """[RANK_REQ bytes] of the factions IDS from FACT FADT (two favoured attributes, the rank data of ten ranks:
    attribute 1, attribute 2, first skill, second skill, faction reputation; seven favoured skills): u8 attribute x2,
    u8 skill x7 (255 none), 3 zeros, then per rank five s16. What RankRequirement reads (the rule of OpenMW's
    hasFactionRank*Requirements, our own code). A faction without FADT gets zeros (every requirement met)."""
    from mwad.esm import first
    out = []
    for k in ids:
        data = first(kinds['FACT'][k], 'FADT')
        if len(data) < 240:
            out.append(bytes(2) + bytes([255] * 7) + bytes(3 + 100))
            continue
        attrs = struct.unpack_from('<2i', data, 0)
        ranks = struct.unpack_from('<50i', data, 8)
        skills = struct.unpack_from('<7i', data, 208)
        head = bytes(a if 0 <= a < 8 else 255 for a in attrs) + bytes(s if 0 <= s < SKILLS else 255 for s in skills)
        out.append(head + bytes(3) + struct.pack('>50h', *(max(-32768, min(32767, v)) for v in ranks)))
    return out
# The topics a new character knows: the ones the census captain's answers add (their result scripts' AddTopic; the
# original's character generation, which every new game passes; Morrowind.esm: Caius Cosades, South Wall, latest
# rumors, little advice, little secret, my trade, services, someone in particular, specific place). Read from the
# data, never listed by hand.
START_SPEAKER = 'chargen captain'
ADD_TOPIC = re.compile(r'(?im)^[ \t]*addtopic[ \t,]*"([^"\r\n]+)"')


def start_topics(topics, names):
    """[table topic index] the start speaker's result scripts add, in table order."""
    from mwad.esm import text
    found = set()
    for infos in topics.values():
        for fields in infos:
            if text(fields, 'ONAM').casefold() == START_SPEAKER:
                found.update(m.group(1).strip().casefold() for m in ADD_TOPIC.finditer(text(fields, 'BNAM')))
    return sorted(names.index(n) for n in found if n in names)
TOPIC_ROW = '>IBBH'              # topic name offset (topic strings), name length, kind, 0
ENTRY_ROW = '>IIIIHBB'           # text, first condition, script, first link (NONE32 none), links, conditions, flags
LINK_ROW = '>HHH'                # a link span in the shown text: offset, length, topic (span_finder)
LINK_BYTES = 6
LIST_ROW = '>IHH'                # first item, items, 0 (list sets and lists)
QUEST_ROW = '>IIHH'              # quest id (topic strings), first journal entry, entries, 0
JOURNAL_ROW = '>HBBI'            # index, flags, 0, text offset
KIND_TOPIC, KIND_GREETING, KIND_PERSUASION = 0, 2, 3
# Greeting 0..9 are table topics too: the engine picks the greeting when the conversation opens, with the run-time
# conditions and the derived disposition (OpenMW DialogueManager::startDialogue), and never lists them
DIAL_TYPES = (KIND_TOPIC, KIND_GREETING, KIND_PERSUASION)
DIAL_JOURNAL = 4
QUEST_NAME, QUEST_FINISHED, QUEST_RESTART = 1, 2, 4
ENTRY_LAST = G.ENTRY_LAST
ENTRY_ACTOR = 2                  # entry flags: the INFO names an actor (OpenMW's "specific" topic colour)
NONE16, NONE32 = G.NONE16, G.NONE32
NO_CELL = G.NO_CELL


# ---- the game data

def dial_names(path):
    """{folded topic: (display name, DIAL type)} of a master, in file order (the topics' own spelling)."""
    from mwad.esm import first, records, subrecords, text
    out = {}
    for tag, _flags, raw in records(Path(path).read_bytes()):
        if tag == 'DIAL':
            fields = list(subrecords(raw))
            name = text(fields, 'NAME')
            kind = first(fields, 'DATA')
            out.setdefault(name.casefold(), (name, kind[0] if kind else None))
    return out


def table_topics(dials):
    """The table's topics: Topic and Persuasion DIALs, sorted by the folded name's bytes (OpenMW lists topics by name
    without case; the engine's topic list is this order)."""
    return sorted((k for k, (_n, kind) in dials.items() if kind in DIAL_TYPES),
                  key=lambda k: k.encode('cp1252', 'replace'))


from mwad.dialogue import Context as _Context, RUNTIME as _RUNTIME  # noqa: E402


class TopicContext(_Context):
    """mwad.dialogue.Context for a conversation topic or greeting: Choice is decided while the game runs (no choice
    is open when a greeting is picked); an INFO that asks for a faction rank without naming a faction is never said
    by a speaker without a faction (greeting_lut.rank_without_faction, OpenMW filter.cpp testActor;
    DIALOGUE-RANK-WITHOUT-FACTION-67)."""

    def __init__(self, kinds, ident, cell):
        _Context.__init__(self, kinds, ident, cell=cell)

    def static(self, function, variable, op, value):
        if function == 'Choice':
            return _RUNTIME
        return _Context.static(self, function, variable, op, value)

    def compile(self, fields):
        if G.rank_without_faction(self.npc, fields):
            return None
        return _Context.compile(self, fields)


class TopicCreatureContext(G.CreatureContext):
    """greeting_lut.CreatureContext for a conversation topic or greeting of a creature speaker
    (DIALOGUE-CREATURE-SPEAKERS-66): Choice is decided while the game runs, as for an NPC (TopicContext)."""

    def static(self, function, variable, op, value):
        if function == 'Choice':
            return _RUNTIME
        return G.CreatureContext.static(self, function, variable, op, value)


def topic_context(kinds, ident, cell):
    """The topic filter of a speaker: TopicCreatureContext for a creature record, TopicContext for an NPC."""
    return (TopicCreatureContext if G.is_creature(kinds, ident) else TopicContext)(kinds, ident, cell)


def info_index(topics, names):
    """[(generic [(i, fields)], {actor: [(i, fields)]})] per table topic: the INFOs that name one actor kept apart,
    so an NPC compiles only its own and the generic ones (11,594 of 13,082 Topic INFOs name one actor)."""
    from mwad.esm import text
    out = []
    for name in names:
        generic, by_actor = [], {}
        for i, fields in enumerate(topics.get(name, ())):
            actor = text(fields, 'ONAM').casefold()
            (by_actor.setdefault(actor, []) if actor else generic).append((i, fields))
        out.append((generic, by_actor))
    return out


def script_slots(kinds, ident):
    """{folded local name: (type letter, slot)} of the speaker's script, by the script compiler's own declaration
    reader (tools/mwscript: the interpreter's slots); {} without a script. A creature speaker's script is its CREA
    record's (greeting_lut.speaker_of)."""
    from mwad.esm import text
    from mwscript.lexer import tokenize, declarations
    script = G.speaker_of(kinds, ident)['script']
    source = text(kinds.get('SCPT', {}).get(script, []), 'SCTX') if script else ''
    return declarations(tokenize(source, [])) if source else {}


def with_slots(runtime, slots):
    """The run-time conditions with each Local / NotLocal variable named by its slot in the speaker's script
    ('name#slot', '#f' for a float local), so the engine reads the speaker's script locals without names."""
    out = []
    for c in runtime:
        if c[0] in ('Local', 'NotLocal') and c[1] in slots:
            letter, slot = slots[c[1]]
            c = (c[0], '%s#%d%s' % (c[1], slot, 'f' if letter == 'f' else ''), c[2], c[3])
        out.append(tuple(c))
    return tuple(out)


def speaker_entries(kinds, index, ident, home):
    """[(topic index, INFO index, run-time conditions)] of one NPC: every table INFO it can ever say. A creature
    speaker says only the INFOs that name it (OpenMW filter.cpp testActor; topic_context)."""
    context = topic_context(kinds, ident, home or NO_CELL)
    creature = G.is_creature(kinds, ident)
    slots = script_slots(kinds, ident) if context.locals else {}
    out = []
    for t, (generic, by_actor) in enumerate(index):
        own = by_actor.get(ident)
        if creature:
            candidates = own or []
        else:
            candidates = sorted(generic + own, key=lambda x: x[0]) if own else generic
        for i, fields in candidates:
            runtime = context.compile(fields)
            if runtime is not None:
                out.append((t, i, with_slots(runtime, slots)))
    return out


_INDEX = {}


def _chunk(task):
    """Worker: (master path, home cells, topic names, NPC bit index, ids) -> ({entry key: mask}, {id: reason})."""
    path, homes, names, bits, ids = task
    kinds, topics = G.load(path)
    key = (str(path), tuple(names))
    if key not in _INDEX:
        _INDEX.clear()
        _INDEX[key] = info_index(topics, names)
    index = _INDEX[key]
    out, left = {}, {}
    for ident in ids:
        try:
            entries = speaker_entries(kinds, index, ident, homes.get(ident))
        except (ValueError, KeyError, struct.error) as error:
            left[ident] = str(error)
            continue
        bit = 1 << bits[ident]
        for k in entries:
            out[k] = out.get(k, 0) | bit
    return out, left


# ---- hyperlinks and the journal

def link_finder(display):
    """A function text -> [topic index] of the topic names a text names (case-insensitive, longest first, not inside a
    word, each topic once, in the order they appear); DISPLAY: the Topic kind's names by table index (None for the
    others). The rule of OpenMW's keyword search over the known topics (mwdialogue/keywordsearch.hpp), our own code."""
    names = sorted(((n.casefold(), t) for t, n in enumerate(display) if n), key=lambda x: -len(x[0]))
    if not names:
        return lambda line: []
    by = dict(names)
    pattern = re.compile(r'(?<![0-9a-z])(?:%s)(?![0-9a-z])' % '|'.join(re.escape(n) for n, _ in names))

    def find(line):
        seen, out = set(), []
        for m in pattern.finditer(line.casefold()):
            t = by[m.group(0)]
            if t not in seen:
                seen.add(t)
                out.append(t)
        return out
    return find


EXPLICIT_LINK = re.compile(r'@([^@#]*)#')     # brute-force tests: the markers stripped
WORD_SEPARATORS = '\n\r \t\'"(['                # a link starts at a segment's start or after one of these
PSEUDO_ASTERISK = '\x7f'


def _lower(text):
    """ASCII lower case, one character for one (the offsets stay the text's)."""
    return ''.join(chr(ord(c) + 32) if 'A' <= c <= 'Z' else c for c in text)


WORD_END_SUFFIXES = ('s',)   # measured over the three masters (docs/DIALOGUE_DESIGN.md): the plural keeps its link


def ends_inside(text, end):
    """True when position END of TEXT is inside a word (a letter or digit there), unless the rest of the word is one
    of WORD_END_SUFFIXES (a plural: "guards" still links "guard"); a possessive ("'s") ends the word anyway."""
    if end >= len(text) or not text[end].isalnum():
        return False
    for suffix in WORD_END_SUFFIXES:
        after = end + len(suffix)
        if text[end:after].lower() == suffix and (after >= len(text) or not text[after].isalnum()):
            return False
    return True


def span_finder(display):
    """A function text -> (shown text, [(offset, length, topic index)]): the rule of OpenMW's hypertext parsing and
    keyword search (apps/openmw/mwdialogue/keywordsearch.cpp; the reference and the test oracle, our own code):
    - an explicit link '@name#' (the next '#' after an '@') is shown as its name, trailing pseudo-asterisks dropped, and
      links that topic when the name is one;
    - the text between explicit links is searched for every topic name (case-insensitive) that starts at the
      segment's start or after a word separator (newline, space, tab, quotes, '(' or '['); OpenMW checks nothing at
      the name's end, ours also needs the name to end the word (no letter or digit right after it: DIALOGUE-LINKS-62,
      a short topic never lights inside a longer word; docs/DIALOGUE_DESIGN.md);
    - overlapping names: repeatedly the longest of the first run of overlapping matches is kept and those overlapping
      it are dropped.
    Offsets and lengths count the shown text's characters."""
    names = {}
    for t, n in enumerate(display):
        if n:
            names.setdefault(_lower(n), t)
    lengths = sorted({len(n) for n in names})

    def highlight(segment, base, out):
        low = _lower(segment)
        matches = []
        for i in range(len(segment)):
            if i and segment[i - 1] not in WORD_SEPARATORS:
                continue
            for n in lengths:
                if i + n <= len(segment) and low[i:i + n] in names and not ends_inside(segment, i + n):
                    matches.append((i, i + n, names[low[i:i + n]]))
        found = []
        while matches:
            longest = 0
            for k in range(len(matches)):
                if matches[k][1] - matches[k][0] > matches[longest][1] - matches[longest][0]:
                    longest = k
                if k + 1 == len(matches) or matches[k][1] <= matches[k + 1][0]:
                    break
            keep = matches.pop(longest)
            found.append(keep)
            matches = [m for m in matches if not (m[0] < keep[1] and m[1] > keep[0])]
        out += [(base + b, e - b, t) for b, e, t in sorted(found)]

    def find(line):
        shown, spans, at = '', [], 0
        while True:
            begin = line.find('@', at)
            end = line.find('#', begin) if begin >= 0 else -1
            if begin < 0 or end < 0:
                highlight(line[at:], len(shown), spans)
                shown += line[at:]
                return shown, spans
            highlight(line[at:begin], len(shown), spans)
            shown += line[at:begin]
            word = line[begin + 1:end].rstrip(PSEUDO_ASTERISK)
            if _lower(word) in names:
                spans.append((len(shown), len(word), names[_lower(word)]))
            shown += word
            at = end + 1
    return find


def journal(topics, dials):
    """[(quest id, [(index, flags, text)])] of the Journal DIALs, quests sorted by the folded id's bytes, entries
    sorted by index (flags: QUEST_NAME, QUEST_FINISHED, QUEST_RESTART)."""
    from mwad.esm import first, text
    out = []
    for key in sorted((k for k, (_n, kind) in dials.items() if kind == DIAL_JOURNAL),
                      key=lambda k: k.encode('cp1252', 'replace')):
        rows = []
        for fields in topics.get(key, ()):
            raw = first(fields, 'DATA')
            index = struct.unpack_from('<i', raw, 4)[0] if len(raw) >= 8 else 0
            flags = (QUEST_NAME if first(fields, 'QSTN') else 0) | (QUEST_FINISHED if first(fields, 'QSTF') else 0) \
                | (QUEST_RESTART if first(fields, 'QSTR') else 0)
            rows.append((max(0, min(NONE16, index)), flags, text(fields, 'NAME')))
        rows.sort(key=lambda r: (r[0], not r[1] & QUEST_NAME))
        out.append((dials[key][0], rows))
    return out


# ---- the table

# The services an NPC offers (OpenMW ESM::NPC service bits and MWClass::Npc::getServices): an autocalculated NPC (FLAG
# 0x10) offers its class's (CLDT bytes 56..59), any other its own (AIDT bytes 8..11). Read by the window once, when a
# conversation opens (the last section, one word per NPC).
SERVICE_BARTER = 0x00001 | 0x00002 | 0x00004 | 0x00008 | 0x00010 | 0x00020 | 0x00040 | 0x00080 | 0x00100 | \
    0x00200 | 0x00400 | 0x01000 | 0x02000          # AllItems
SERVICE_SPELLS, SERVICE_TRAINING, SERVICE_SPELLMAKING, SERVICE_ENCHANTING, SERVICE_REPAIR = \
    0x00800, 0x04000, 0x08000, 0x10000, 0x20000
NPC_AUTOCALC = 0x10


SKILLS = 27

# The words the dialogue window shows that are the game's own (GMST STRV), copied into the table (the last section, a
# fixed UI_TEXT bytes each, read when a conversation opens); the fallback only when the master has none. Order: the
# engine's AW_DIAL_TEXT_* (aw_dial.h).
UI_TEXT = 48
UI_TEXTS = (('sPersuasion', 'Persuasion'), ('sAdmire', 'Admire'), ('sIntimidate', 'Intimidate'), ('sTaunt', 'Taunt'),
            ('sBribe 10 Gold', 'Bribe 10 Gold'), ('sBribe 100 Gold', 'Bribe 100 Gold'),
            ('sBribe 1000 Gold', 'Bribe 1000 Gold'), ('sBack', 'Back'), ('sBarter', 'Barter'), ('sSpells', 'Spells'),
            ('sTravel', 'Travel'), ('sSpellmakingMenuTitle', 'Spellmaking'), ('sEnchanting', 'Enchanting'),
            ('sServiceTrainingTitle', 'Training'), ('sRepair', 'Repair'), ('sGoodbye', 'Goodbye'), ('sgp', 'gp'),
            ('sServiceTrainingWords', 'I cannot teach you any more of that.'),
            ('sNotifyMessage17', 'You cannot train a skill above its governing attribute.'), ('sBuy', 'Buy'),
            ('sSell', 'Sell'), ('sMagnitude', 'Magnitude'), ('sDuration', 'Duration'), ('sArea', 'Area'),
            ('sRange', 'Range'), ('sRangeSelf', 'Self'), ('sRangeTouch', 'Touch'), ('sRangeTarget', 'Target'),
            ('sNotifyMessage30', 'You have to add at least one effect to a spell.'),
            ('sNotifyMessage10', 'You have to name the spell before buying it.'),
            ('sEnchantmentMenu8', 'You cannot buy a spell that has a zero point cost.'),
            ('sNotifyMessage18', 'You do not have enough gold to buy this spell.'), ('sName', 'Name'),
            ('sEffects', 'Effects'), ('sCreate', 'Create'), ('sfeet', 'ft'), ('sseconds', 'secs'), ('spoints', 'pts'),
            ('sEnchantmentMenu4', 'Point Cost'),
            ('sEnchantmentMenu11', 'You must add at least one effect to an enchantment'),
            ('sNotifyMessage52', 'You must have a soul gem with a soul to make an Enchanted Item'),
            ('sNotifyMessage11', 'You have to have an item to enchant.'),
            ('sNotifyMessage29', 'You cannot add more enchantment to an object than it can hold.'),
            ('sItemCastOnce', 'Cast Once'), ('sItemCastWhenStrikes', 'Cast When Strikes'),
            ('sItemCastWhenUsed', 'Cast When Used'), ('sItemCastConstant', 'Constant Effect'), ('sCastCost', 'Cast Cost'),
            ('sEnchantmentMenu12', 'You have successfully created an enchanted item'), ('sItem', 'Item'),
            ('sSoulGem', 'Soul'), ('sEnchantmentMenu6', 'Chance'),
            ('sJournalEntry', 'Your journal has been updated.')) + tuple(
    ('sSkill' + n, s) for n, s in (
        ('Block', 'Block'), ('Armorer', 'Armorer'), ('Mediumarmor', 'Medium Armor'), ('Heavyarmor', 'Heavy Armor'),
        ('Bluntweapon', 'Blunt Weapon'), ('Longblade', 'Long Blade'), ('Axe', 'Axe'), ('Spear', 'Spear'),
        ('Athletics', 'Athletics'), ('Enchant', 'Enchant'), ('Destruction', 'Destruction'),
        ('Alteration', 'Alteration'), ('Illusion', 'Illusion'), ('Conjuration', 'Conjuration'),
        ('Mysticism', 'Mysticism'), ('Restoration', 'Restoration'), ('Alchemy', 'Alchemy'),
        ('Unarmored', 'Unarmored'), ('Security', 'Security'), ('Sneak', 'Sneak'), ('Acrobatics', 'Acrobatics'),
        ('Lightarmor', 'Light Armor'), ('Shortblade', 'Short Blade'), ('Marksman', 'Marksman'),
        ('Mercantile', 'Mercantile'), ('Speechcraft', 'Speechcraft'), ('Handtohand', 'Hand-to-hand')))


def ui_texts_of(kinds):
    """([text per UI_TEXTS], [GMST names the master lacks]): each the master's STRV, else the fallback; cp1252, cut to
    fit UI_TEXT bytes with its NUL."""
    from mwad.esm import first
    out, missing = [], []
    for name, fallback in UI_TEXTS:
        raw = first(kinds.get('GMST', {}).get(name.casefold(), []), 'STRV').rstrip(b'\0')
        if not raw:
            missing.append(name)
            raw = fallback.encode('cp1252')
        out.append(raw[:UI_TEXT - 1].decode('cp1252', 'replace'))
    return out, missing


def skill_records(path):
    """{skill index: fields} of the master's SKIL records (keyed by INDX: they have no NAME)."""
    from mwad.esm import first, records, subrecords
    out = {}
    for tag, _flags, raw in records(Path(path).read_bytes()):
        if tag == 'SKIL':
            fields = list(subrecords(raw))
            index = first(fields, 'INDX')
            if len(index) == 4:
                out[struct.unpack('<i', index)[0]] = fields
    return out


def skill_attributes(kinds):
    """[governing attribute index per skill 0..26] (SKIL SKDT bytes 0..3; 255 when the master has none): the
    attribute a skill cannot be trained past (OpenMW TrainingWindow::onTrainingSelected)."""
    from mwad.esm import first
    out = []
    for i in range(SKILLS):
        data = first(kinds.get('SKIL', {}).get(i, []), 'SKDT')
        value = struct.unpack_from('<i', data, 0)[0] if len(data) >= 4 else -1
        out.append(value if 0 <= value < 8 else 255)
    return out


def services_of(kinds, ident):
    """The speaker's service flags: an NPC's AIDT, or its class's when the NPC is auto-calculated; a creature's
    AIDT (a creature has no class: OpenMW mwclass/creature.cpp getServices), e.g. the Creeper's and the Mudcrab's
    barter (DIALOGUE-CREATURE-SPEAKERS-66)."""
    from mwad.esm import first
    if G.is_creature(kinds, ident):
        aidt = first(kinds['CREA'][ident], 'AIDT')
        return struct.unpack_from('<I', aidt, 8)[0] if len(aidt) >= 12 else 0
    npc = kinds.get('NPC_', {}).get(ident, [])
    flag = first(npc, 'FLAG')
    if len(flag) == 4 and struct.unpack('<I', flag)[0] & NPC_AUTOCALC:
        cls = kinds.get('CLAS', {}).get(first(npc, 'CNAM').rstrip(b'\0').decode('cp1252', 'replace').casefold(), [])
        data = first(cls, 'CLDT')
        return struct.unpack_from('<I', data, 56)[0] if len(data) >= 60 else 0
    aidt = first(npc, 'AIDT')
    return struct.unpack_from('<I', aidt, 8)[0] if len(aidt) >= 12 else 0


def tables(kinds, topics, dials, names, masks, order):
    """The deduplicated tables of masks {(topic, info, runtime): audience mask over ORDER}."""
    from mwad.dialogue import FUNCTIONS, globals_of
    from mwad.esm import text
    strings, tstrings, scripts, texts = G.Strings(), G.Strings(), G.Strings(), G.Strings()
    name_ids, globals_, conds = {}, {}, []
    glob_values = kinds.get('_globals') or globals_of(kinds)
    display = [dials[n][0] if dials[n][1] == KIND_TOPIC else None for n in names]
    spans_of = span_finder(display)

    def name_index(value):
        if value not in name_ids:
            name_ids[value] = len(name_ids)
            strings.add(value)
        return name_ids[value]

    def condition(function, variable, op, value):
        if function == 'Global' and variable == 'random100':
            code, operand = G.OP_RANDOM100, 0
        elif function == 'Global':
            if variable not in globals_:
                globals_[variable] = len(globals_)
                strings.add(variable)
            code, operand = G.OP_GLOBAL, globals_[variable]
        elif function in ('Local', 'NotLocal') and '#' in variable:
            # the speaker's script local by its slot (with_slots); LOCAL_FLOAT marks a float local
            code = G.OPCODES[function]
            slot = variable.split('#', 1)[1]
            operand = int(slot.rstrip('f')) | (LOCAL_FLOAT if slot.endswith('f') else 0)
        elif function in G.OPCODES:
            code = G.OPCODES[function]
            operand = name_index(variable) if code in G.NAMED and variable else NONE16 if code in G.NAMED else 0
            if function == 'Cell':
                value, op = 1, '0'
            elif function == 'NotCell':
                value, op = 0, '0'
        elif function in FUNCTIONS:
            code, operand = G.OP_FUNC, FUNCTIONS.index(function)
        else:
            raise ValueError('No run-time opcode for condition ' + function)
        is_float = isinstance(value, float)
        raw = struct.pack('>f', value) if is_float else struct.pack('>i', int(value))
        return struct.pack('>BBH', code, int(op) | (G.FLOAT if is_float else 0), operand) + raw

    topic_rows = []
    for n in names:
        shown, kind = dials[n]
        raw = shown.encode('cp1252', 'replace')
        if len(raw) > 255:
            raise ValueError('Topic name past 255 bytes: ' + shown)
        topic_rows.append(struct.pack(TOPIC_ROW, tstrings.add(shown), len(raw), kind, 0))

    def sort_key(key):
        return (key[0], key[1], repr(key[2]))
    grouped = {}
    for key in sorted(masks, key=sort_key):
        grouped.setdefault((key[0], masks[key]), []).append(key)
    kept = {}
    for group, keys in grouped.items():
        cut = next((n for n, k in enumerate(keys) if not k[2]), len(keys) - 1)
        kept[group] = keys[:cut + 1]
    entry_keys = sorted({k for keys in kept.values() for k in keys}, key=sort_key)
    entry_index = {k: n for n, k in enumerate(entry_keys)}
    entries, links = [], []
    for t, i, runtime in entry_keys:
        fields = topics[names[t]][i]
        line, script = text(fields, 'NAME'), text(fields, 'BNAM')
        if len(runtime) > 255:
            raise ValueError('More than 255 run-time conditions in one INFO')
        first = len(conds)
        conds += [condition(*c) for c in runtime]
        line, found = spans_of(line) if line else ('', [])
        # the defines as the engine's codes, the links moved with them (TEXT-MACROS-DIALOGUE-CODES-59): filled in one
        # pass with no name search (aw_textdef.c)
        line, found, _ = text_defines.encode_spans(line, found)
        if any(s + n > 0xFFFF for s, n, _ in found):
            raise ValueError('A link past 64 KB of text')
        entries.append(struct.pack(ENTRY_ROW, texts.add(line) if line else NONE32, first,
                                   scripts.add(script) if script.strip() else NONE32,
                                   len(links) if found else NONE32, len(found), len(runtime),
                                   (0 if runtime else ENTRY_LAST)
                                   | (ENTRY_ACTOR if text(fields, 'ONAM').strip() else 0)))
        links += found
    list_rows, list_items, list_of = [], [], {}
    for group in sorted(kept, key=lambda g: (g[0], entry_index[kept[g][0]], g[1])):
        list_of[group] = len(list_rows)
        list_rows.append(struct.pack(LIST_ROW, len(list_items), len(kept[group]), 0))
        list_items += [entry_index[k] for k in kept[group]]
    per_npc = [{} for _ in order]
    for (t, mask), number in list_of.items():
        bit = 0
        while mask:
            if mask & 1:
                per_npc[bit].setdefault(t, []).append(number)
            mask >>= 1
            bit += 1
    listsets_of, listset_rows, listset_items = {}, [], []
    rows_of, rows, offsets = {}, bytearray(), []
    for n in range(len(order)):
        pairs = []
        for t in sorted(per_npc[n]):
            numbers = tuple(sorted(per_npc[n][t]))
            if numbers not in listsets_of:
                if len(numbers) > NONE16:
                    raise ValueError('List set past 16 bits')
                listsets_of[numbers] = len(listset_rows)
                listset_rows.append(struct.pack(LIST_ROW, len(listset_items), len(numbers), 0))
                listset_items += numbers
            pairs.append((t, listsets_of[numbers]))
        if not pairs:
            offsets.append(NONE32)
            continue
        if len(listset_rows) >= NONE16:
            raise ValueError('Dialogue table list sets past 16 bits')
        row = struct.pack('>HH', len(pairs), 0) + b''.join(struct.pack('>HH', t, s) for t, s in pairs)
        if row not in rows_of:
            rows_of[row] = len(rows)
            rows += row
        offsets.append(rows_of[row])
    quests, journal_rows = [], []
    for quest, items in journal(topics, dials):
        quests.append(struct.pack(QUEST_ROW, tstrings.add(quest), len(journal_rows), len(items), 0))
        journal_rows += [struct.pack(JOURNAL_ROW, index, flags, 0, texts.add(line) if line else NONE32)
                         for index, flags, line in items]
    return {'topics': topic_rows, 'offsets': offsets, 'rows': bytes(rows), 'listsets': listset_rows,
            'services': [services_of(kinds, i) for i in order], 'skill_attributes': skill_attributes(kinds),
            'ui_texts': ui_texts_of(kinds)[0],
            'listset_items': listset_items, 'lists': list_rows, 'list_items': list_items, 'entries': entries,
            'conds': conds, 'links': links, 'quests': quests, 'journal': journal_rows,
            'globals': [struct.pack('>If', strings.add(g), float(glob_values.get(g, 0.)))
                        for g in sorted(globals_, key=globals_.get)],
            'names': [struct.pack('>I', strings.add(v)) for v in sorted(name_ids, key=name_ids.get)],
            'strings': bytes(strings.data), 'tstrings': bytes(tstrings.data), 'scripts': bytes(scripts.data),
            'texts': bytes(texts.data), 'functions': len(FUNCTIONS), 'fixture': G.fixture_values(kinds),
            'order_sha': hashlib.sha256('\n'.join(order).encode('cp1252', 'replace')).digest()[:8],
            'info_refusal': names.index(INFO_REFUSAL) if INFO_REFUSAL in names else NONE16,
            'start': start_topics(topics, names),
            'settings': settings_of(kinds)[0], 'settings_missing': settings_of(kinds)[1],
            'faction_ids': factions_of(kinds)[0], 'reactions': factions_of(kinds)[1],
            'rank_names': rank_names(kinds, factions_of(kinds)[0]),
            'rank_reqs': rank_requirements(kinds, factions_of(kinds)[0])}


def _pad(raw):
    return raw + bytes(-len(raw) % 4)


RESIDENT, CONVERSATION, ON_DISK = 'resident', 'conversation', 'disk'
# The session-long memory the table may take on the 32 MB Fast machine (docs/DIALOGUE_DESIGN.md: about 30 KB); the
# image step refuses a table past it (measured on Morrowind.esm, 30 October 2026: 24.8 KB resident, 25.0 KB per
# conversation)
RESIDENT_BUDGET = 32768
CONVERSATION_BUDGET = 40960
# the whole buffer of one open conversation (engine/aga/src/aw_dial.h AW_DIAL_BUFFER; measured: 53.6 KB at most,
# Eno Hlaalu's 747 candidate answers, 34.5 KB the median), allocated when it opens and freed when it ends
BUFFER_BUDGET = 81920


def sections(t):
    """[(name, bytes, where)] in file order: RESIDENT (kept in memory for the session), CONVERSATION (read once when a
    conversation opens, freed when it ends: what the condition records name), ON_DISK (read as needed)."""
    count = t['functions']
    bits = bytearray((count + 7) // 8)
    for i in t['fixture']:
        bits[i >> 3] |= 1 << (i & 7)
    return [
        ('topics', b''.join(t['topics']), RESIDENT),
        ('npc_offsets', b''.join(struct.pack('>I', o) for o in t['offsets']), RESIDENT),
        ('fixture', b''.join(struct.pack('>i', t['fixture'].get(i, 0)) for i in range(count)) + _pad(bytes(bits)),
         RESIDENT),
        ('start_topics', _pad(b''.join(struct.pack('>H', x) for x in t['start'])), RESIDENT),
        ('settings', b''.join(struct.pack('>f', v) for v in t['settings']), RESIDENT),
        ('factions', b''.join(f.encode('cp1252', 'replace').ljust(FACTION_ID, b'\0') for f in t['faction_ids']) +
         b''.join(struct.pack('>BBh', a, b, r) for a, b, r in t['reactions']), RESIDENT),
        ('globals', b''.join(t['globals']), CONVERSATION),
        ('names', b''.join(t['names']), CONVERSATION),
        ('strings', _pad(t['strings']), CONVERSATION),
        ('rows', t['rows'], ON_DISK),
        ('listsets', b''.join(t['listsets']) + b''.join(struct.pack('>I', x) for x in t['listset_items']), ON_DISK),
        ('lists', b''.join(t['lists']) + b''.join(struct.pack('>I', x) for x in t['list_items']), ON_DISK),
        ('entries', b''.join(t['entries']), ON_DISK),
        ('conds', b''.join(t['conds']), ON_DISK),
        ('links', _pad(b''.join(struct.pack(LINK_ROW, *x) for x in t['links'])), ON_DISK),
        ('quests', b''.join(t['quests']), ON_DISK),
        ('journal', b''.join(t['journal']), ON_DISK),
        ('rank_names', b''.join(n.encode('cp1252', 'replace')[:FACTION_ID - 1].ljust(FACTION_ID, b'\0')
                                for names in t['rank_names'] for n in names), ON_DISK),
        ('topic_strings', _pad(t['tstrings']), ON_DISK),
        ('scripts', _pad(t['scripts']), ON_DISK),
        ('texts', t['texts'], ON_DISK),
        ('services', b''.join(struct.pack('>I', s) for s in t['services']), ON_DISK),
        ('skill_attributes', _pad(bytes(t['skill_attributes'])), ON_DISK),
        ('ui_texts', b''.join(s.encode('cp1252', 'replace')[:UI_TEXT - 1].ljust(UI_TEXT, b'\0')
                              for s in t['ui_texts']), ON_DISK),
        ('rank_reqs', b''.join(t['rank_reqs']), ON_DISK)]


def pack(t):
    """The AWDL1 file of tables(): big-endian, every section 4-byte aligned."""
    head = MAGIC + struct.pack(HEADER_FORMAT, VERSION, t['functions'], len(t['topics']), len(t['offsets']),
                               len(t['rows']), len(t['listsets']), len(t['listset_items']), len(t['lists']),
                               len(t['list_items']), len(t['entries']), len(t['conds']), len(t['globals']),
                               len(t['names']), len(t['links']), len(t['quests']), len(t['journal']),
                               len(_pad(t['strings'])), len(_pad(t['tstrings'])), len(_pad(t['scripts'])),
                               len(t['texts']), t['order_sha'], t['info_refusal'], len(t['start']), len(t['faction_ids']),
                               len(t['reactions']))
    return head + bytes(HEADER - len(head)) + b''.join(raw for _n, raw, _r in sections(t))


def read(raw):
    """The tables of an AWDL1 file as Python values (tests, the measurement)."""
    if raw[:4] != MAGIC:
        raise ValueError('Not an AWDL file')
    (version, functions, topics, npcs, row_bytes, listsets, listset_items, lists, list_items, entries, conds,
     globals_, names, links, quests, journal_n, string_bytes, tstring_bytes, script_bytes, text_bytes,
     order_sha, info_refusal, starts, nfactions, nreactions) = struct.unpack_from(HEADER_FORMAT, raw, 4)
    if version != VERSION:
        raise ValueError('AWDL version %d' % version)
    at = HEADER

    def take(size):
        nonlocal at
        value = raw[at:at + size]
        at += size
        return value
    topic_raw, offset_raw = take(8 * topics), take(4 * npcs)
    fixture_raw = take(4 * functions)
    bits = take(len(_pad(bytes((functions + 7) // 8))))
    start = list(struct.unpack('>%dH' % starts, take(len(_pad(bytes(2 * starts))))[:2 * starts]))
    settings = dict(zip(SETTINGS, struct.unpack('>%df' % len(SETTINGS), take(4 * len(SETTINGS)))))
    faction_ids = [take(FACTION_ID).rstrip(b'\0').decode('cp1252') for _ in range(nfactions)]
    reactions = [struct.unpack('>BBh', take(4)) for _ in range(nreactions)]
    resident = at
    global_raw, name_raw, strings = take(8 * globals_), take(4 * names), take(string_bytes)
    conversation = at - resident
    rows = take(row_bytes)
    listset_raw, listset_item_raw = take(8 * listsets), take(4 * listset_items)
    list_raw, list_item_raw = take(8 * lists), take(4 * list_items)
    entry_raw, cond_raw = take(20 * entries), take(8 * conds)
    link_raw = take(len(_pad(bytes(LINK_BYTES * links))))
    quest_raw, journal_raw = take(12 * quests), take(8 * journal_n)
    rank_raw = take(FACTION_ID * RANKS * nfactions)
    tstrings, scripts, texts = take(tstring_bytes), take(script_bytes), take(text_bytes)
    services = list(struct.unpack('>%dI' % npcs, take(4 * npcs)))
    skill_attributes = list(take(len(_pad(bytes(SKILLS))))[:SKILLS])
    ui_texts = [take(UI_TEXT).rstrip(b'\0').decode('cp1252') for _ in UI_TEXTS]
    rank_reqs = [take(RANK_REQ) for _ in range(nfactions)]
    if at != len(raw):
        raise ValueError('AWDL size mismatch')

    def s(offset, block):
        return None if offset == NONE32 else block[offset:block.index(b'\0', offset)].decode('cp1252')
    out = {'resident_bytes': resident, 'conversation_bytes': conversation, 'bytes': len(raw), 'order_sha': order_sha,
           'services': services, 'skill_attributes': skill_attributes, 'ui_texts': ui_texts,
           'info_refusal': None if info_refusal == NONE16 else info_refusal, 'start': start,
           'settings': settings, 'factions': faction_ids, 'reactions': reactions, 'rank_reqs': rank_reqs,
           'rank_names': [[rank_raw[(f * RANKS + r) * FACTION_ID:(f * RANKS + r + 1) * FACTION_ID].rstrip(b'\0')
                           .decode('cp1252') for r in range(RANKS)] for f in range(nfactions)],
           'fixture': {i: v for i, v in enumerate(struct.unpack('>%di' % functions, fixture_raw))
                       if bits[i >> 3] >> (i & 7) & 1},
           'globals': [(s(o, strings), v) for o, v in struct.iter_unpack('>If', global_raw)],
           'names': [s(o, strings) for (o,) in struct.iter_unpack('>I', name_raw)],
           'listsets': [struct.unpack_from('>IH', listset_raw, i) for i in range(0, len(listset_raw), 8)],
           'listset_items': list(struct.unpack('>%dI' % listset_items, listset_item_raw)),
           'lists': [struct.unpack_from('>IH', list_raw, i) for i in range(0, len(list_raw), 8)],
           'list_items': list(struct.unpack('>%dI' % list_items, list_item_raw)),
           'entries': list(struct.iter_unpack(ENTRY_ROW, entry_raw)),
           'conds': [struct.unpack_from('>BBHi', cond_raw, i) for i in range(0, len(cond_raw), 8)],
           'links': [struct.unpack_from(LINK_ROW, link_raw, LINK_BYTES * i) for i in range(links)],
           'text': lambda o: s(o, texts), 'script': lambda o: s(o, scripts)}
    out['topics'] = [(s(o, tstrings), kind) for o, _n, kind, _z in struct.iter_unpack(TOPIC_ROW, topic_raw)]
    out['quests'] = []
    for o, first, n, _z in struct.iter_unpack(QUEST_ROW, quest_raw):
        items = [struct.unpack_from(JOURNAL_ROW, journal_raw, 8 * k) for k in range(first, first + n)]
        out['quests'].append((s(o, tstrings), [(i, f, s(x, texts)) for i, f, _z, x in items]))
    out['rows'] = []
    for (o,) in struct.iter_unpack('>I', offset_raw):
        if o == NONE32:
            out['rows'].append({})
            continue
        count = struct.unpack_from('>H', rows, o)[0]
        out['rows'].append(dict(struct.unpack_from('>HH', rows, o + 4 + 4 * k) for k in range(count)))
    return out


def rank_requirement(table, faction, rank, attributes, skills, reputation):
    """RankRequirement for the player at RANK (-1 not a member) of FACTION (the reference of aw_dial.c
    AW_DialRankRequirement; the rule of OpenMW's hasFactionRank*Requirements, our own code): +1 attributes and the
    best two favoured skills, +2 the faction reputation; 0 at the last rank or for an unknown faction."""
    ids = table['factions']
    nxt = 0 if rank < 0 else rank + 1
    if faction is None or faction.casefold() not in ids or nxt >= RANKS:
        return 0
    raw = table['rank_reqs'][ids.index(faction.casefold())]
    attr1, attr2, first, second, rep = struct.unpack_from('>5h', raw, 12 + 10 * nxt)
    ok = all(raw[k] >= 8 or attributes[raw[k]] >= want for k, want in ((0, attr1), (1, attr2)))
    values = sorted((skills[s] for s in raw[2:9] if s < SKILLS), reverse=True)
    if ok and values:
        ok = values[0] >= first and (len(values) < 2 or values[1] >= second)
    return (1 if ok else 0) + (2 if reputation >= rep else 0)


def derived_disposition(table, base, same_race, personality, bounty, faction, ranks, diseased=False,
                        weapon_drawn=False, clamp=True, charm=0.0):
    """The NPC's disposition toward the player as the engine works it out (aw_dial.c AW_DialDisposition; the rule of
    OpenMW's MechanicsManager::getDerivedDisposition, our own code): RANKS {folded faction: (rank, expelled)} of the
    player; FACTION the speaker's folded faction id or None; CHARM the magnitude of Charm on the NPC."""
    s = table['settings']
    ids = table['factions']

    def f32(v):                      # the engine's single-precision arithmetic, step by step
        return struct.unpack('<f', struct.pack('<f', v))[0]
    react = {(a, b): r for a, b, r in table['reactions']}
    x = float(base)
    if same_race:
        x = f32(x + s['fDispRaceMod'])
    x = f32(x + f32(s['fDispPersonalityMult'] * f32(personality - s['fDispPersonalityBase'])))
    reaction, rank = 0.0, 0
    own = ids.index(faction) if faction in ids else None
    if faction and faction in ranks:
        if not ranks[faction][1] and own is not None:
            reaction, rank = float(react.get((own, own), 0)), ranks[faction][0]
    elif faction:
        first = True
        for name, (r, expelled) in sorted(ranks.items()):
            if expelled or r < 0 or name not in ids:      # the engine knows the factions of the table only
                continue
            value = react.get((own, ids.index(name)), 0) if own is not None else 0
            if first or value < reaction:
                reaction, rank, first = float(value), r, False
    x = f32(x + f32(f32(f32(f32(s['fDispFactionRankMult'] * rank) + s['fDispFactionRankBase']) * s['fDispFactionMod']) * reaction))
    x = f32(x - f32(s['fDispCrimeMod'] * bounty))
    if diseased:
        x = f32(x + s['fDispDiseaseMod'])
    if weapon_drawn:
        x = f32(x + s['fDispWeaponDrawn'])
    x = f32(x + charm)
    x = int(x)                      # toward zero, as a C cast
    return max(0, min(100, x)) if clamp else x


PERSUASION = ('Admire', 'Intimidate', 'Taunt', 'Bribe10', 'Bribe100', 'Bribe1000')   # aw_dial.h AW_PERSUADE_*


def _f32(v):
    return struct.unpack('<f', struct.pack('<f', v))[0]


def _fatigue_term(s, who):
    return _f32(s['fFatigueBase'] - _f32(s['fFatigueMult'] * _f32(1 - max(0.0, who['fatigue']))))


def barter_offer(table, base, buying, player, npc, disposition):
    """The price an NPC asks (BUYING: the player buys) or gives for BASE (aw_dial.c AW_DialBarterOffer; the rule of
    OpenMW's MechanicsManager::getBarterOffer, our own code), single precision; DISPOSITION the derived one. A creature
    (npc['creature'] true) asks and gives BASE itself, as does a BASE of 0."""
    if base == 0 or npc.get('creature'):
        return base
    s = table['settings']
    a = min(player['mercantile'], 100.0)
    b = min(_f32(_f32(0.1) * player['luck']), 10.0)
    c = min(_f32(_f32(0.2) * player['personality']), 10.0)
    e = min(npc['mercantile'], 100.0)
    f = min(_f32(_f32(0.1) * npc['luck']), 10.0)
    g = min(_f32(_f32(0.2) * npc['personality']), 10.0)
    pc = _f32(_f32(_f32(_f32(float(disposition - 50) + a) + b) + c) * _fatigue_term(s, player))
    np_ = _f32(_f32(_f32(e + f) + g) * _fatigue_term(s, npc))
    if buying:
        term = _f32(_f32(0.01) * _f32(100 - _f32(0.5 * _f32(pc - np_))))
    else:
        term = _f32(_f32(0.01) * _f32(50 - _f32(0.5 * _f32(np_ - pc))))
    return max(1, int(_f32(float(base) * term)))


def trade_price(table, base, buying, player, npc, disposition):
    """A ware's price on the barter pages (aw_dial.c AW_DialTradePrice; OpenMW 0.53 mwgui/tradewindow.cpp updateOffer
    609-641, our own code): the offer held at 75 % of BASE, at least 1: a buyer pays at least that, an NPC gives at
    most that, a creature gives its offer (TRANSACTIONS-AS-ORIGINAL-75)."""
    cap = int(max(1.0, _f32(_f32(0.75) * float(base))))
    offer = barter_offer(table, base, buying, player, npc, disposition)
    if buying:
        return max(offer, cap)
    return offer if npc.get('creature') else min(offer, cap)


HAGGLE_TAKEN, HAGGLE_ACCEPTED, HAGGLE_REFUSED, HAGGLE_CREATURE = 2, 1, 0, -1


def haggle(table, buying, asked, offered, player, npc, disposition, roll):
    """(answer, x) of the merchant to the player's offer (aw_dial.c AW_DialHaggle; OpenMW 0.53 mwgui/tradewindow.cpp
    haggle 47-117, our own code), single precision; x None when no roll is made (TRANSACTIONS-AS-ORIGINAL-75)."""
    s = table['settings']
    offered = max(0, offered)
    if (offered >= asked) if buying else (offered <= asked):
        return HAGGLE_TAKEN, None
    if npc.get('creature'):
        return HAGGLE_CREATURE, None
    share = (100 * (asked - offered)) // asked if buying else (100 * (offered - asked)) // offered
    pc = _f32(_f32(s['fDispositionMod']) * float(disposition - 50))
    pc = _f32(pc + _f32(player['mercantile']))
    pc = _f32(pc + _f32(_f32(0.1) * _f32(player['luck'])))
    pc = _f32(pc + _f32(_f32(0.2) * _f32(player['personality'])))
    pc = _f32(pc * _fatigue_term(s, player))
    np = _f32(_f32(npc['mercantile']) + _f32(_f32(0.1) * _f32(npc['luck'])))
    np = _f32(np + _f32(_f32(0.2) * _f32(npc['personality'])))
    np = _f32(np * _fatigue_term(s, npc))
    x = _f32(_f32(_f32(s['fBargainOfferMulti']) * float(share)) + _f32(s['fBargainOfferBase']))
    x = _f32(x + float(int(_f32(pc - np))))
    return (HAGGLE_REFUSED if roll > x else HAGGLE_ACCEPTED), x


def spell_price(table, cost, player, npc, disposition):
    """A spell's price at a merchant (OpenMW SpellBuyingWindow::addSpell): max(1, cost x fSpellValueMult), then the
    offer."""
    price = int(_f32(float(cost) * table['settings']['fSpellValueMult']))
    return barter_offer(table, max(1, price), True, player, npc, disposition)


def repair_price(table, value, maximum, durability, player, npc, disposition):
    """The price of mending a thing (OpenMW MerchantRepair::setPtr): r = max(1, int(max / max(1, value))), x = int(
    (max - durability) / r) x fRepairMult (truncated, at least 1), then the offer."""
    p = float(max(1, value))
    r = float(max(1, int(_f32(maximum / p))))
    x = int(_f32((maximum - durability) / r))
    x = int(_f32(table['settings']['fRepairMult'] * x))
    return barter_offer(table, max(1, x), True, player, npc, disposition)


MGEF_NO_DURATION, MGEF_NO_MAGNITUDE, MGEF_APPLIED_ONCE, RANGE_TARGET = 0x4, 0x8, 0x1000, 2


def effect_cost_player(table, e):
    """One effect's cost in a spell the player makes (OpenMW spellutil calcEffectCost, the player-spell method: a
    duration offset of 1 and an area of at least 1). E: {base_cost, flags, min, max, duration, area, range}."""
    s = table['settings']
    lo = 1 if e['flags'] & MGEF_NO_MAGNITUDE else e['min']
    hi = 1 if e['flags'] & MGEF_NO_MAGNITUDE else e['max']
    lo, hi = max(1, lo), max(1, hi)
    duration = 1 if e['flags'] & MGEF_NO_DURATION else e['duration']
    if not e['flags'] & MGEF_APPLIED_ONCE:
        duration = max(1, duration)
    x = _f32(_f32(0.5) * float(lo + hi))
    x = _f32(x * _f32(_f32(0.1) * e['base_cost']))
    x = _f32(x * float(1 + duration))
    x = _f32(x + _f32(_f32(_f32(0.05) * float(max(1, e['area']))) * e['base_cost']))
    return _f32(x * s['fEffectCostMult'])


def _spellmaking_total(table, effects):
    y = 0.0
    for e in effects:
        y = _f32(y + max(1.0, effect_cost_player(table, e)))
        if e['range'] == RANGE_TARGET:
            y = _f32(y * _f32(1.5))                 # the running total, as OpenMW and the original do
    return y


def spellmaking_cost(table, effects):
    """The magicka cost of a made spell (OpenMW SpellCreationDialog::notifyEffectsChanged)."""
    return int(_spellmaking_total(table, effects))


def spellmaking_price(table, effects, player, npc, disposition):
    """Its price: max(1, total x fSpellMakingValueMult), then the offer; 0 with no effect."""
    if not effects:
        return 0
    price = int(_f32(_spellmaking_total(table, effects) * table['settings']['fSpellMakingValueMult']))
    return barter_offer(table, max(1, price), True, player, npc, disposition)


def enchant_costs(table, effects, constant):
    """The accumulated cost after each effect of an enchantment (OpenMW Enchanting::getEffectCosts): + ((min + max) x
    duration + area) x base cost x fEffectCostMult x 0.05, at least 1, x 1.5 on target; CONSTANT: the duration is
    fEnchantmentConstantDurationMult."""
    s, cost, out = table['settings'], 0.0, []
    for e in effects:
        lo, hi, area = max(1, e['min']), max(1, e['max']), max(1, e['area'])
        duration = s['fEnchantmentConstantDurationMult'] if constant else float(e['duration'])
        term = _f32(_f32(_f32(_f32(float(lo + hi) * duration) + float(area)) * e['base_cost']) * s['fEffectCostMult'])
        cost = max(1.0, _f32(cost + _f32(term * _f32(0.05))))
        if e['range'] == RANGE_TARGET:
            cost = _f32(cost * _f32(1.5))
        out.append(cost)
    return out


def enchant_points(table, effects, constant, precise=True):
    import math
    total = 0.0
    for c in enchant_costs(table, effects, constant):
        total = _f32(total + (c if precise else float(math.floor(c))))
    return total


def enchant_cast_cost(table, effects, constant, enchant_skill):
    """The charge a use takes (getEffectiveCastCost: the floored points, then each Enchant point over 10 a percent
    less, at least 1); 0 for a constant effect."""
    if constant:
        return 0
    c = float(int(enchant_points(table, effects, constant, False)))
    r = _f32(c - _f32(_f32(c / 100) * _f32(enchant_skill - 10)))
    return int(1 if r < 1 else r)


def enchant_price(table, effects, constant, player, npc, disposition):
    """At an enchanter (getEnchantPrice, one item): the offer for int(last accumulated cost x fEnchantmentValueMult),
    at least 1."""
    if not effects:
        return 1
    last = enchant_costs(table, effects, constant)[-1]
    price = barter_offer(table, int(_f32(last * table['settings']['fEnchantmentValueMult'])), True, player, npc,
                         disposition)
    return max(1, price)


def enchant_chance(table, effects, constant, enchant_skill, intelligence, luck, fatigue):
    """The enchanter's chance (getEnchantChance): (Enchant - points x fEnchantmentChanceMult + 0.2 Intelligence + 0.1
    Luck) x the fatigue term, x fEnchantmentConstantChanceMult for a constant effect; truncated."""
    s = table['settings']
    x = _f32(_f32(_f32(enchant_skill - _f32(enchant_points(table, effects, constant) * s['fEnchantmentChanceMult']))
                  + _f32(_f32(0.2) * intelligence)) + _f32(_f32(0.1) * luck))
    x = _f32(x * _fatigue_term(s, {'fatigue': fatigue}))
    if constant:
        x = _f32(x * s['fEnchantmentConstantChanceMult'])
    return int(x)


ENCHANT_WORN, ENCHANT_WEAPON, ENCHANT_BOOK, ENCHANT_RANGED, ENCHANT_PROJECTILE = 0, 1, 2, 3, 4


def next_cast_style(table, item, style, soul):
    """OpenMW Enchanting::nextCastStyle (mwmechanics/enchanting.cpp) by the item's kind: armour and clothing when used
    then constant; a melee weapon when strikes, when used, constant; a bow or crossbow (weapon class Ranged) when used,
    constant, never when strikes; a thrown weapon, an arrow or a bolt (Thrown, Ammo) when strikes only; a book cast
    once; constant only with a soul of at least iSoulAmountForConstantEffect."""
    powerful = soul >= table['settings']['iSoulAmountForConstantEffect']
    if item in (ENCHANT_WORN, ENCHANT_RANGED):
        return 3 if style == 2 and powerful else 2
    if item == ENCHANT_WEAPON:
        return 2 if style == 1 else (3 if powerful else 1) if style == 2 else 1
    if item == ENCHANT_PROJECTILE:
        return 1
    return 0


def training_picks(skills):
    """The indices of the NPC's three best skills (OpenMW TrainingWindow: by value, ties to the earlier skill)."""
    return sorted(range(len(skills)), key=lambda i: -skills[i])[:3]


def training_price(table, skill, player, npc, disposition):
    """The price of training a skill of base value SKILL: iTrainingMod x the base (at least 1), then the offer."""
    price = int(_f32(float(skill) * table['settings']['iTrainingMod']))
    return barter_offer(table, max(1, price), True, player, npc, disposition)


def persuasion_ratings(s, who, player):
    """(rating1, rating2, rating3) of a person {'personality', 'luck', 'reputation', 'speechcraft', 'mercantile',
    'level', 'fatigue' (current over maximum)}: the rule of OpenMW's getPersuasionRatings, in single precision."""
    pers = _f32(who['personality'] / s['fPersonalityMod']) if s['fPersonalityMod'] else 0.0
    luck = _f32(who['luck'] / s['fLuckMod']) if s['fLuckMod'] else 0.0
    rep = _f32(who['reputation'] * s['fReputationMod'])
    fatigue = _f32(s['fFatigueBase'] - _f32(s['fFatigueMult'] * _f32(1 - max(0.0, who['fatigue']))))
    level = _f32(who['level'] * s['fLevelMod'])
    r1 = _f32(_f32(_f32(_f32(rep + luck) + pers) + who['speechcraft']) * fatigue)
    if player:
        r2 = _f32(r1 + level)
        r3 = _f32(_f32(_f32(who['mercantile'] + luck) + pers) * fatigue)
    else:
        r2 = _f32(_f32(_f32(_f32(_f32(level + rep) + luck) + pers) + who['speechcraft']) * fatigue)
        r3 = _f32(_f32(_f32(_f32(who['mercantile'] + rep) + luck) + pers) * fatigue)
    return r1, r2, r3


def persuade(table, kind, player, npc, disposition, roll, fight=50, flee=50):
    """{'success', 'temp', 'perm', 'fight', 'flee'} of a persuasion (KIND an index of PERSUASION) as the engine works it
    out (aw_dial.c AW_DialPersuade; the rule of OpenMW's MechanicsManager::getPersuasionDispositionChange, our own code):
    DISPOSITION the derived one, ROLL 0..99, FIGHT and FLEE the NPC's settings before (after: the new values)."""
    import math
    s = table['settings']
    p1, p2, p3 = persuasion_ratings(s, player, True)
    n1, n2, n3 = persuasion_ratings(s, npc, False)
    d = _f32(1 - _f32(_f32(0.02) * abs(disposition - 50)))
    t1 = _f32(d * _f32(_f32(p1 - n1) + 50))
    t2 = _f32(d * _f32(_f32(p2 - n2) + 50))
    bribe = {3: s['fBribe10Mod'], 4: s['fBribe100Mod']}.get(kind, s['fBribe1000Mod'])
    t3 = _f32(_f32(d * _f32(_f32(p3 - n3) + 50)) + bribe)
    min_chance, min_change = s['iPerMinChance'], s['iPerMinChange']
    roll_mult, temp_mult = s['fPerDieRollMult'], s['fPerTempMult']
    x = y = 0.0
    if kind == 0:                                   # admire
        t1 = max(min_chance, t1)
        success = roll <= t1
        c = float(math.floor(_f32(roll_mult * _f32(t1 - roll))))
        x = max(min_change, c) if success else c
    elif kind == 1:                                 # intimidate
        t2 = max(min_chance, t2)
        success = roll <= t2
        r = float(math.floor(_f32(t2 - roll))) if roll != t2 else 1.0
        if success:
            sv = float(math.floor(_f32(_f32(r * roll_mult) * temp_mult)))
            flee = max(0, min(100, flee + int(max(min_change, sv))))
            fight = max(0, min(100, fight + int(min(-min_change, -sv))))
        c = -abs(float(math.floor(_f32(r * roll_mult))))
        if success:
            if abs(c) < min_change:
                x = y = min_change
            else:
                x = -float(math.floor(_f32(c * temp_mult)))
                y = c
        else:
            x = float(math.floor(_f32(c * temp_mult)))
            y = c
    elif kind == 2:                                 # taunt
        t1 = max(min_chance, t1)
        success = roll <= t1
        c = abs(float(math.floor(_f32(t1 - roll))))
        if success:
            sv = _f32(_f32(c * roll_mult) * temp_mult)
            flee = max(0, min(100, flee + min(-int(min_change), int(-sv))))
            fight = max(0, min(100, fight + max(int(min_change), int(sv))))
        x = float(math.floor(_f32(-c * roll_mult)))
        if success and abs(x) < min_change:
            x = -min_change
    else:                                           # bribe
        t3 = max(min_chance, t3)
        success = roll <= t3
        c = float(math.floor(_f32(_f32(t3 - roll) * roll_mult)))
        x = max(min_change, c) if success else c
    if kind == 1:
        temp = int(x)
    else:
        temp = int(_f32(x * temp_mult))
    if disposition + temp > 100:
        temp = 100 - disposition
    elif disposition + temp < 0:
        temp = -disposition
    if not temp_mult:
        perm = 0
    elif kind == 1:
        perm = -int(_f32(temp / temp_mult)) if success else int(y)
    else:
        perm = int(_f32(temp / temp_mult))
    return {'success': bool(success), 'temp': temp, 'perm': perm, 'fight': fight, 'flee': flee}


def candidates(table, npc, topic):
    """The entry indices an NPC row walks for a table topic, in the original's order, up to and including the first
    entry without a run-time condition."""
    listset = table['rows'][npc].get(topic)
    if listset is None:
        return []
    first, count = table['listsets'][listset]
    merged = sorted(e for number in table['listset_items'][first:first + count]
                    for e in table['list_items'][table['lists'][number][0]:
                                                 table['lists'][number][0] + table['lists'][number][1]])
    out = []
    for e in merged:
        out.append(e)
        if table['entries'][e][6] & ENTRY_LAST:
            break
    return out


def answers(table, npc, topic):
    """[(text, script, [link topic], [(op, cmp, operand, value)])] an NPC row walks for a topic."""
    out = []
    for e in candidates(table, npc, topic):
        text, first, script, link, nlinks, n, _flags = table['entries'][e]
        out.append((table['text'](text), table['script'](script),
                    table['links'][link:link + nlinks] if link != NONE32 else [], table['conds'][first:first + n]))
    return out


def report_of(t, raw, order, left, names, dials):
    secs = sections(t)
    resident = HEADER + sum(len(r) for _n, r, where in secs if where == RESIDENT)
    conversation = sum(len(r) for _n, r, where in secs if where == CONVERSATION)
    sizes = {n: len(r) for n, r, _k in secs}
    rows_per_npc = [0 if o == NONE32 else struct.unpack_from('>H', t['rows'], o)[0] for o in t['offsets']]
    return {'format': 'AWDL%d' % VERSION, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'resident_bytes': resident, 'resident_budget': RESIDENT_BUDGET, 'conversation_bytes': conversation,
            'disk_bytes': len(raw) - resident - conversation, 'section_bytes': sizes,
            'topics': len(names), 'topic_kinds': {str(k): sum(1 for n in names if dials[n][1] == k)
                                                  for k in DIAL_TYPES},
            'npcs': len(order), 'npcs_with_topics': sum(1 for o in t['offsets'] if o != NONE32),
            'distinct_rows': len({o for o in t['offsets'] if o != NONE32}),
            'topics_per_npc_max': max(rows_per_npc or [0]),
            'topics_per_npc_mean': round(sum(rows_per_npc) / max(1, len(rows_per_npc)), 1),
            'list_sets': len(t['listsets']), 'lists': len(t['lists']), 'entries': len(t['entries']),
            'conditions': len(t['conds']), 'links': len(t['links']), 'globals': len(t['globals']),
            'names': len(t['names']), 'quests': len(t['quests']), 'journal_entries': len(t['journal']),
            'settings_missing': t['settings_missing'], 'factions': len(t['faction_ids']),
            'faction_reactions': len(t['reactions']),
            'left_out': left}


def build(kinds, topics, dials, homes=None, masks=None, left=None):
    """(AWDL1 bytes, report) from loaded records (kinds with the dialogue records, topics, dial_names())."""
    homes = homes or {}
    names = table_topics(dials)
    order, facts, early = G.plan_npcs(kinds, homes, G.creature_speakers(kinds, topics))
    left = dict(early, **(left or {}))
    bits = {i: n for n, i in enumerate(order)}
    if masks is None:
        masks, gone = _chunk_local(kinds, topics, names, homes, bits, order)
        left.update(gone)
    keep = [i for i in order if i not in left]
    if len(keep) != len(order):
        remap = {bits[i]: n for n, i in enumerate(keep)}
        masks = {k: sum(1 << remap[b] for b in range(len(order)) if m >> b & 1 and b in remap)
                 for k, m in masks.items()}
        masks = {k: m for k, m in masks.items() if m}
    t = tables(kinds, topics, dials, names, masks, keep)
    raw = pack(t)
    report = report_of(t, raw, keep, left, names, dials)
    # DIALOGUE-CREATURE-SPEAKERS-66: the rows that are creatures (greeting_lut.creature_speakers), in the same order
    report['creature_rows'] = sum(1 for i in keep if G.is_creature(kinds, i))
    table = read(raw)
    report.update(conversation_buffer(table, keep))
    report['coverage'] = coverage(table)
    report['ui_texts_missing'] = ui_texts_of(kinds)[1]     # the window's words the master lacks: the fallback shown
    report['defines'] = define_check(table, keep, facts, kinds.get('GLOB', {}))
    return raw, report


AMIGA_ANSWER = 24                # sizeof(aw_dial_answer_t) on the 68k (engine/aga/src/aw_dial.h), 8-byte pieces

# What the engine reads live (engine/aga/src/aw_glut.c AW_GlutCond with aw_mwhost.c's live hooks): the SCVR functions
# by name (mwad.dialogue FUNCTIONS); every other function reads its start-of-game value when the fixture knows one,
# else it never passes. Kept in step with the engine by tests/test_dialogue_features.py.
LIVE_FUNCTIONS = ('Health_Percent', 'PcHealthPercent', 'PcHealth', 'TalkedToPc', 'FactionRankDifference', 'Choice',
                  'RankRequirement', 'PcReputation', 'PcCrimeLevel', 'PcExpelled', 'SameFaction', 'PcLevel', 'PcGender', 'PcStrength',
                  'PcIntelligence', 'PcWillpower', 'PcAgility', 'PcSpeed', 'PcEndurance', 'PcPersonality', 'PcLuck',
                  'PcBlock', 'PcArmorer', 'PcMediumArmor', 'PcHeavyArmor', 'PcBluntWeapon', 'PcLongBlade', 'PcAxe',
                  'PcSpear', 'PcAthletics', 'PcEnchant', 'PcDestruction', 'PcAlteration', 'PcIllusion',
                  'PcConjuration', 'PcMysticism', 'PcRestoration', 'PcAlchemy', 'PcUnarmored', 'PcSecurity', 'PcSneak',
                  'PcAcrobatics', 'PcLightArmor', 'PcShortBlade', 'PcMarksman', 'PcMercantile', 'PcSpeechcraft',
                  'PcHandToHand', 'SameSex', 'SameRace', 'ShouldAttack',
                  'Alarmed',   # v0.0.62 (CRIME-59): the speaker's mark from the crime rules (an alarmed guard)
                  # v0.0.67-dev3 (DIALOGUE-CONDITIONS-PARTIAL-67): the player's diseases, the value worn, Corprus and
                  # vampirism (aw_mwhost.c player_disease, player_worn_value, player_has_effect), the speaker attacked
                  'PcCommonDisease', 'PcBlightDisease', 'PcClothingModifier', 'PcCorprus', 'PcVampire', 'Attacked',
                  # v0.0.76 (DIALOGUE-CONDITIONS-PARTIAL-67): whether the speaker notices the player, the awareness
                  # check alone without a sight test (aw_mwhost.c live_function, combat_noticed; OpenMW filter.cpp)
                  'Detected')


def coverage(table):
    """The table's run-time conditions as the engine reads them: {'conditions': {'live', 'start_value', 'never'},
    'by_kind': {kind: {state: n}}, 'functions_start_value', 'functions_never': {name: n}, 'answers': {'total',
    'unconditional', 'reachable', 'unreachable'}}. An answer is unreachable when one of its conditions never passes."""
    from mwad.dialogue import FUNCTIONS
    live = {FUNCTIONS.index(n) for n in LIVE_FUNCTIONS}
    kinds = {G.OP_FUNC: 'function', G.OP_GLOBAL: 'global', G.OP_LOCAL: 'local', G.OP_NOTLOCAL: 'not-local',
             G.OP_JOURNAL: 'journal', G.OP_ITEM: 'item', G.OP_DEAD: 'dead', G.OP_CELL: 'cell',
             G.OP_DISP: 'disposition', G.OP_PCFACTION: 'pc-faction', G.OP_RANDOM100: 'random100'}
    states, by_kind, start_fn, never_fn = {'live': 0, 'start_value': 0, 'never': 0}, {}, {}, {}
    answers = {'total': len(table['entries']), 'unconditional': 0, 'reachable': 0, 'unreachable': 0}
    for _text, first, _s, _l, _n, n, _f in table['entries']:
        unreachable = False
        for op, _cmp, operand, _v in table['conds'][first:first + n]:
            if op != G.OP_FUNC or operand in live:
                state = 'live'
            elif operand in table['fixture']:
                state = 'start_value'
                start_fn[FUNCTIONS[operand]] = start_fn.get(FUNCTIONS[operand], 0) + 1
            else:
                state = 'never'
                never_fn[FUNCTIONS[operand]] = never_fn.get(FUNCTIONS[operand], 0) + 1
                unreachable = True
            states[state] += 1
            kind = by_kind.setdefault(kinds.get(op, str(op)), {})
            kind[state] = kind.get(state, 0) + 1
        answers['unconditional'] += not n
        answers['unreachable' if unreachable else 'reachable'] += 1
    return {'conditions': states, 'by_kind': by_kind, 'answers': answers,
            'functions_start_value': dict(sorted(start_fn.items(), key=lambda x: -x[1])),
            'functions_never': dict(sorted(never_fn.items(), key=lambda x: -x[1]))}


def conversation_buffer(table, order):
    """The buffer one conversation takes on the Amiga (aw_dial.c AW_DialConverse: the globals and names, the row's
    pairs, every candidate answer and its conditions, each piece 8-byte aligned): the largest and the median."""
    def p8(n):
        return (n + 7) & ~7
    sizes = []
    for npc, row in enumerate(table['rows']):
        size = p8(table['conversation_bytes']) + p8(4 * len(row))
        for topic in row:
            for e in candidates(table, npc, topic):
                size += AMIGA_ANSWER + p8(8 * table['entries'][e][5]) * (table['entries'][e][5] > 0)
        sizes.append((size, order[npc] if npc < len(order) else ''))
    sizes.sort()
    if not sizes:
        return {'conversation_buffer_max': 0, 'conversation_buffer_median': 0, 'conversation_buffer_npc': ''}
    return {'conversation_buffer_max': sizes[-1][0], 'conversation_buffer_npc': sizes[-1][1],
            'conversation_buffer_median': sizes[len(sizes) // 2][0]}


# DIALOGUE-TEXT-VARIABLES-67: the defines the engine fills from the speaker's NPC row (greeting_lut.npc_facts, aw_glut.c
# AW_GlutSpeakerValues); the player's (%PCName ...) and the conversation's (%PCRank, %Cell) come from the game
ROW_DEFINES = ('class', 'race', 'faction', 'rank')
PC_RANK_DEFINES = ('pcrank', 'nextpcrank', 'pcnextrank')
_UNKNOWN_DEFINE = re.compile(r'[%^][A-Za-z_][A-Za-z0-9_]*')


def define_check(table, order, facts, global_names):
    """Every text define of the answers each NPC row can give, against what the engine fills for that speaker
    (aw_textdef.c AW_TextDefineValue with the row's values): {'empty': [[npc, topic, define]] (the first 20),
    'empty_count', 'data_empty', 'data_empty_count', 'unknown': [[topic, word]] (the first 20), 'unknown_count',
    'pc_rank_without_faction', 'uses': {define: answers}}.
    EMPTY (refuses the image step, define_refusal): %Faction or %Rank in an answer for anyone (no actor named) that a
    speaker without a faction can be given: the original says such answers only to faction members (OpenMW
    filter.cpp testActor), so the filter let one through (DIALOGUE-RANK-WITHOUT-FACTION-67).
    DATA_EMPTY (reported, drawn empty as OpenMW draws it): a speaker define the game's own records leave empty: a
    faction without a name for the speaker's rank (Morrowind.esm: the Sixth House and the Talos Cult have none), a
    class or race without a name (the Buoyant Armiger class), an answer naming one actor without a faction.
    UNKNOWN (refuses): '%' or '^' and a name that is neither a define nor one of GLOBAL_NAMES (OpenMW leaves it as
    written; a word after a percent sign, "100% sure", is plain text). pc_rank_without_faction counts the answers with
    %PCRank or %NextPCRank a speaker without a faction can give: '%' there, as in OpenMW (getPCRank)."""
    globals_by_length = sorted((g.casefold() for g in global_names), key=len, reverse=True)
    topic_name = [name for name, _kind in table['topics']]
    parsed, unknown, uses = {}, [], {}

    def parse(e, topic):
        if e in parsed:
            return parsed[e]
        offset = table['entries'][e][0]
        line = table['text'](offset) if offset != NONE32 else ''
        used, at = set(), 0
        while at < len(line):
            c = line[at]
            if c == text_defines.CODE and at + 1 < len(line):
                used.add(text_defines.NAMES[ord(line[at + 1]) - 1])
                at += 2
                continue
            if c in '%^':
                k, n = text_defines.match(line, at + 1)      # a define left as written (a link span cuts it)
                if k >= 0:
                    used.add(text_defines.NAMES[k])
                    at += 1 + n
                    continue
                low = line[at + 1:at + 64].casefold()
                g = next((g for g in globals_by_length if low.startswith(g)), None)
                if g:
                    used.add('global')
                    at += 1 + len(g)
                    continue
                word = _UNKNOWN_DEFINE.match(line, at)
                if word:
                    unknown.append([topic_name[topic], word.group(0)])
            at += 1
        for d in used:
            uses[d] = uses.get(d, 0) + 1
        parsed[e] = used
        return used
    empty, data, counts, pc_rank = [], [], {'empty': 0, 'data': 0}, 0
    for n, row in enumerate(table['rows']):
        ident = order[n] if n < len(order) else ''
        values = facts.get(ident, (0, 0, -1, {}))[3]
        for topic in sorted(row):
            for e in candidates(table, n, topic):
                used = parse(e, topic)
                for d in ROW_DEFINES:
                    if d in used and not values.get(d):
                        ours = d in ('faction', 'rank') and not values.get('faction') and \
                            not table['entries'][e][6] & ENTRY_ACTOR
                        found = empty if ours else data
                        counts['empty' if ours else 'data'] += 1
                        if len(found) < 20:
                            found.append([ident, topic_name[topic], '%' + d])
                if not values.get('faction') and used.intersection(PC_RANK_DEFINES):
                    pc_rank += 1
    return {'empty': empty, 'empty_count': counts['empty'], 'data_empty': data, 'data_empty_count': counts['data'],
            'unknown': unknown[:20], 'unknown_count': len(unknown), 'pc_rank_without_faction': pc_rank,
            'uses': dict(sorted(uses.items()))}


def define_refusal(report):
    """The image step's refusal of a table with an empty or unknown text define ('' none; define_check)."""
    d = report.get('defines') or {}
    if d.get('empty_count') or d.get('unknown_count'):
        return ('Dialogue table: %d answers for faction members would be given to a speaker without a faction, their '
                'rank or faction word empty (%s), and %d hold an unknown define (%s): DIALOGUE-TEXT-VARIABLES-67' % (
                    d.get('empty_count', 0), '; '.join('%s %s %s' % tuple(x) for x in d.get('empty', [])[:5]),
                    d.get('unknown_count', 0), '; '.join('%s %s' % tuple(x) for x in d.get('unknown', [])[:5])))
    return ''


def _chunk_local(kinds, topics, names, homes, bits, ids):
    index = info_index(topics, names)
    out, left = {}, {}
    for ident in ids:
        try:
            entries = speaker_entries(kinds, index, ident, homes.get(ident))
        except (ValueError, KeyError, struct.error) as error:
            left[ident] = str(error)
            continue
        for k in entries:
            out[k] = out.get(k, 0) | 1 << bits[ident]
    return out, left


def build_master(path, jobs=1):
    """(AWDL1 bytes, report) of a master file, the NPC records compiled in chunks on JOBS processes."""
    from build_parallel import ordered_map
    t0 = time.time()
    print('=== PHASE 1/3: Dialogue table: reading the master ===', flush=True)
    kinds, topics = G.load(path)
    kinds = dict(kinds, SKIL=skill_records(path))
    dials = dial_names(path)
    creatures = G.creature_speakers(kinds, topics)
    homes = G.home_cells(path, kinds, creatures)
    names = table_topics(dials)
    order, _facts, _left = G.plan_npcs(kinds, homes, creatures)
    bits = {i: n for n, i in enumerate(order)}
    size = max(16, len(order) // max(1, jobs * 4))
    chunks = [order[i:i + size] for i in range(0, len(order), size)]
    print('=== PHASE 2/3: Dialogue table: %d NPC records and %d creature speakers x %d topics, %d units on %d jobs '
          '===' % (len(order) - len(creatures), len(creatures), len(names), len(chunks), jobs), flush=True)
    masks, left, done, t1 = {}, {}, 0, time.time()
    for out, gone in ordered_map(_chunk, [(str(path), homes, names, bits, c) for c in chunks], jobs=max(1, jobs),
                                 cost=lambda task: len(task[4])):
        for key, mask in out.items():
            masks[key] = masks.get(key, 0) | mask
        left.update(gone)
        done += 1
        rate = done / max(0.1, time.time() - t1)
        print('Dialogue table: %d/%d units (%.1f/s, ETA %.0f s)' % (done, len(chunks), rate,
                                                                   (len(chunks) - done) / max(rate, 1e-6)),
              flush=True)
    print('=== PHASE 3/3: Dialogue table: tables and packing ===', flush=True)
    raw, report = build(kinds, topics, dials, homes, masks, left)
    report['home_cells'] = len(homes)
    report['seconds'] = round(time.time() - t0, 1)
    print('Dialogue table: %d topics, %d NPCs (%d rows), %d entries, %d conditions, %d quests; %d bytes, %d resident '
          '(%.1f s)' % (report['topics'], report['npcs'], report['distinct_rows'], report['entries'],
                        report['conditions'], report['quests'], report['bytes'], report['resident_bytes'],
                        report['seconds']), flush=True)
    return raw, report


def image_step(data, id1, out=None, jobs=1):
    """The image step: id1/dialogue.lut from DATA's Morrowind.esm, through the unit cache (keyed by the master's
    SHA-256 and this module's sources); the report beside it in OUT (dialogue-table.json). Returns the report."""
    from build_scratch import scratch_dir
    from mwad.esm import sha256_file
    from mwad.paths import child_ci
    from mwad.masters import master_path
    import pass_cache
    import unit_store
    master = master_path(Path(data))
    inputs = {'master_sha256': sha256_file(master)}
    import mwad.dialogue
    # keyed on what the bake runs (build_master and its reach: the voice table's code it calls, mwad.dialogue, the
    # declaration reader), not the whole files. The whole-file key named mwad.dialogue.__file__, which the build's
    # minute-one check cannot read (a dotted module), and counted the script parser's function table, so the unit
    # was baked again in every build (BUILD-TABLE-UNITS-REBAKE-63); units stored under the whole-file keys of the
    # v0.0.63 dev builds are found while the bake code is unchanged (unit_store.LEGACY_SOURCES)
    cache = unit_store.bake_keyed_cache(
        'dialogue-table', {'format': 'AWDL%d' % VERSION},
        pass_cache.source_digest((__file__, 'build_master')),
        pass_cache.previous_digests((__file__, 'build_master')),
        (__file__, G.__file__, mwad.dialogue.__file__, text_defines.__file__),
        pass_cache.covered_lines((__file__, 'build_master')))
    target = Path(id1) / NAME
    t0 = time.time()
    print('Dialogue table: start (1 unit cache lookup, then %d jobs if built)' % jobs, flush=True)
    with scratch_dir(prefix='dialogue-table-', near=out if out is not None else Path(id1).parent,
                     keep_on_failure=False) as tmp:
        folder = Path(tmp) / 'unit'
        row = cache.restore_unit(inputs, folder) if cache else None
        if row is not None:
            report = json.loads((folder / 'report.json').read_text(encoding='utf-8'))
            raw = (folder / NAME).read_bytes()
            report['reused'] = True
        else:
            raw, report = build_master(master, jobs)
            folder.mkdir(parents=True)
            (folder / NAME).write_bytes(raw)
            (folder / 'report.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n',
                                                encoding='utf-8', newline='\n')
            if cache:
                cache.store_unit(inputs, {'bytes': len(raw)}, folder)
            report['reused'] = False
    if hashlib.sha256(raw).hexdigest() != report['sha256']:
        raise ValueError('Dialogue table: SHA-256 differs from its report')
    if report['resident_bytes'] > RESIDENT_BUDGET or report['conversation_bytes'] > CONVERSATION_BUDGET or \
            report['conversation_buffer_max'] > BUFFER_BUDGET:
        raise ValueError('Dialogue table: %d resident / %d names / %d conversation buffer bytes, past the budget '
                         '%d / %d / %d' % (report['resident_bytes'], report['conversation_bytes'],
                                           report['conversation_buffer_max'], RESIDENT_BUDGET, CONVERSATION_BUDGET,
                                           BUFFER_BUDGET))
    why = define_refusal(report)
    if why:
        raise ValueError(why)
    voices = Path(id1) / G.NAME
    if voices.is_file():
        # the NPC rows are the voice table's: the engine finds the row by the voice table's lookup
        order = list(G.read(voices.read_bytes())['npcs'])
        if hashlib.sha256('\n'.join(order).encode('cp1252', 'replace')).digest()[:8] != read(raw)['order_sha']:
            raise ValueError('Dialogue table: NPC rows differ from the voice table (%s)' % voices)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    if out is not None:
        Path(out).mkdir(parents=True, exist_ok=True)
        (Path(out) / 'dialogue-table.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n',
                                                       encoding='utf-8', newline='\n')
    print('Dialogue table: %s %s, %d bytes, %d resident (took %.1f s, %s)' % (
        'reused' if report['reused'] else 'built', NAME, len(raw), report['resident_bytes'], time.time() - t0,
        '1 core' if report['reused'] else '%d jobs' % jobs), flush=True)
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--data-files', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True, help='the AWDL1 file to write')
    p.add_argument('--report', type=Path)
    p.add_argument('--jobs', type=int, default=1)
    a = p.parse_args(argv)
    from mwad.paths import child_ci
    from mwad.masters import master_path
    raw, report = build_master(master_path(a.data_files), a.jobs)
    a.out.write_bytes(raw)
    if a.report:
        a.report.write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
