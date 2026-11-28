#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Where every quest stage is set: the quest debugger's source table (DBG-QUEST-STAGES-69, docs/WORLD_MAP_AND_JOURNAL.md
"Quests").

For every journal quest of the selected game masters (the merged master, mwad.masters), each stage that a dialogue
result or a script sets, and where: the Journal and SetJournalIndex calls of every INFO record's result text (BNAM)
and every script's source text (SCTX), read with the script compiler's own tokens (tools/mwscript/lexer.py, the
original editor's tolerances), kept when they name a journal quest of the masters and give the stage as a number. A
dialogue row names who says it (the speaker's name, else the faction, cell, race or class the answer is for, else
anyone) and the topic; a script row names the script. The image step writes it (tools/build_aga.py
write_quest_sources) as id1/world/quest-sources.awq (an extension the image's format check knows as opaque, no pixels:
tools/sky_palette_overlay.py OPAQUE); the engine reads one quest's rows when a dbg quest command asks
(engine/aga/src/aw_questdbg.c), nothing is resident.

AWQX1, little-endian: a 16-byte header "AWQX", u16 version 1, u16 row bytes 16, u32 rows, u32 text bytes; the rows,
each u32 quest (the 32-bit FNV-1a of the quest id with A-Z lowered, 0 read as 1: the engine's AW_LedgerNameHash), i32
stage, u32 text offset, u16 text length, u8 kind (KIND_SET: SetJournalIndex, else Journal; KIND_SCRIPT: a script,
else a dialogue result), u8 0, sorted by quest, stage, kind and text; then the texts (cp1252, no NUL, each once).

  python3 tools/quest_sources.py --data-files DIR [--quest ID]
"""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# src before tools: tools/mwad.py (the command line) would shadow the src/mwad package (TEST-WORKER-SYSPATH-32); the
# readers are imported here, while src is first, so a later change of the path order cannot shadow them
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
from mwad.esm import records, string, subrecords  # noqa: E402
from mwscript.lexer import tokenize  # noqa: E402

NAME = 'world/quest-sources.awq'
MAGIC = b'AWQX'
VERSION = 1
HEADER = 16
ROW = 16
KIND_SET = 1          # SetJournalIndex (the index alone); else Journal (the dated entry)
KIND_SCRIPT = 2       # a script's source; else a dialogue answer's result
STAGES_MAX = 64       # a quest's stages the engine lists at most (engine/aga/src/aw_questdbg.h AW_QD_STAGES; the
                      # three masters' most: 30, BM_WildHunt)
TEXT_MAX = 255        # a row's text at most (its u16 length; the console line)
DIAL_KINDS = {0: 'topic', 1: 'voice', 2: 'greeting', 3: 'persuasion', 4: 'journal'}
CALLS = ('journal', 'setjournalindex')


def name_hash(ident):
    """The engine's AW_LedgerNameHash (aw_ledger.c): FNV-1a over the id's bytes with A-Z lowered; 0 is read as 1."""
    h = 2166136261
    for c in ident.encode('cp1252'):
        if 65 <= c <= 90:
            c += 32
        h = ((h ^ c) * 16777619) & 0xFFFFFFFF
    return h or 1


def calls(text, tokenize):
    """[(call, quest, stage or None)]: every Journal / SetJournalIndex of TEXT (a script or result source) with the
    quest it names and the stage when it is a number (None: computed, a variable)."""
    try:
        tokens = tokenize(text)
    except ValueError:
        return []
    out = []
    for i, t in enumerate(tokens):
        if t.kind != 'name' or t.quoted or t.value.casefold() not in CALLS:
            continue
        quest = tokens[i + 1] if i + 1 < len(tokens) else None
        if quest is None or quest.kind != 'name' or not quest.value:
            continue
        stage, j = None, i + 2
        sign = 1
        if j < len(tokens) and tokens[j].kind == 'op' and tokens[j].value == '-':
            sign, j = -1, j + 1
        if j < len(tokens) and tokens[j].kind in ('int', 'float'):
            stage = sign * int(tokens[j].value)
        out.append((t.value.casefold(), quest.value, stage))
    return out


def _speaker(f, names):
    """Who says an answer: the speaker's name (its record's, else its id), else what the answer is limited to."""
    if 'ONAM' in f:
        ident = string(f['ONAM'], errors='replace')
        return names.get(ident.casefold()) or ident
    for tag, what in (('FNAM', 'the %s'), ('ANAM', 'anyone in %s'), ('RNAM', 'any %s'), ('CNAM', 'any %s')):
        if tag in f:
            value = string(f[tag], errors='replace')
            if value and value.upper() != 'FFFF':
                return what % value
    return 'anyone'


def scan(raw):
    """(rows, report) of a master's bytes: rows {(hash, stage, kind, text)} and the counts."""
    names, quests, stages, found = {}, {}, {}, []
    kind = topic = None
    unknown, computed, total = {}, 0, 0
    for tag, flags, payload in records(raw):
        if tag in ('NPC_', 'CREA'):
            f = dict(subrecords(payload))
            if 'NAME' in f and 'FNAM' in f:
                names[string(f['NAME'], errors='replace').casefold()] = string(f['FNAM'], errors='replace')
            continue
        if tag == 'DIAL':
            f = dict(subrecords(payload))
            topic = string(f.get('NAME', b''), errors='replace')
            kind = f.get('DATA', b'\xff')[0]
            if kind == 4 and topic:
                quests.setdefault(topic.casefold(), topic)
            continue
        if tag == 'INFO':
            f = dict(subrecords(payload))
            if kind == 4 and len(f.get('DATA', b'')) == 12:
                stages.setdefault(topic.casefold(), set()).add(struct.unpack_from('<i', f['DATA'], 4)[0])
            if 'BNAM' not in f:
                continue
            text = string(f['BNAM'], errors='replace')
            where = ('dialogue', kind, topic, f)
        elif tag == 'SCPT':
            f = dict(subrecords(payload))
            if 'SCTX' not in f:
                continue
            text = string(f['SCTX'], errors='replace')
            where = ('script', None, string(f.get('SCHD', b'')[:32], errors='replace'), f)
        else:
            continue
        if 'journal' not in text.lower():
            continue
        for call, quest, stage in calls(text, tokenize):
            total += 1
            found.append((call, quest, stage, where))
    rows = set()
    for call, quest, stage, (what, dial, topic_name, f) in found:
        folded = quest.casefold()
        if folded not in quests:
            unknown[folded] = unknown.get(folded, 0) + 1
            continue
        if stage is None:
            computed += 1
            continue
        if what == 'script':
            text, k = topic_name, KIND_SCRIPT
        else:
            spoken = DIAL_KINDS.get(dial, 'topic')
            text = '%s, %s' % (_speaker(f, names), spoken if dial == 2 else '%s %s' % (spoken, topic_name))
            k = 0
        text = text.encode('cp1252', 'replace')[:TEXT_MAX].decode('cp1252')
        rows.add((name_hash(folded), stage, k | (KIND_SET if call == 'setjournalindex' else 0), text))
        stages.setdefault(folded, set()).add(stage)
    owners = {}
    for folded in quests:
        h = name_hash(folded)
        if owners.setdefault(h, folded) != folded:
            raise ValueError('Two journal quests share the name hash %08x: %s, %s' % (h, owners[h], folded))
    widest = max(stages.items(), key=lambda item: len(item[1]), default=('', set()))
    if len(widest[1]) > STAGES_MAX:
        raise ValueError('Quest %s has %d stages, above the engine bound %d' % (widest[0], len(widest[1]), STAGES_MAX))
    report = {'calls': total, 'rows': len(rows), 'quests': len(quests),
              'quests_set': len({r[0] for r in rows}), 'computed_index': computed,
              'unknown_quests': dict(sorted(unknown.items())), 'most_stages': [widest[0], len(widest[1])]}
    return rows, report


def encode(rows):
    """The AWQX1 bytes of ROWS {(hash, stage, kind, text)}."""
    texts, pool, body = {}, bytearray(), bytearray()
    for h, stage, kind, text in sorted(rows):
        raw = text.encode('cp1252')
        if len(raw) > TEXT_MAX:
            raise ValueError('Quest source text above %d bytes' % TEXT_MAX)
        if raw not in texts:
            texts[raw] = len(pool)
            pool += raw
        body += struct.pack('<IiIHBB', h, stage, texts[raw], len(raw), kind, 0)
    return MAGIC + struct.pack('<HHII', VERSION, ROW, len(rows), len(pool)) + bytes(body) + bytes(pool)


def decode(data):
    """[(hash, stage, kind, text)] of AWQX1 bytes (the engine's reader, aw_questdbg.c, reads the same)."""
    if len(data) < HEADER or data[:4] != MAGIC:
        raise ValueError('Not an AWQX quest source table')
    version, row, count, text_bytes = struct.unpack_from('<HHII', data, 4)
    if version != VERSION or row != ROW or len(data) != HEADER + count * ROW + text_bytes:
        raise ValueError('Bad AWQX quest source table size')
    out, pool = [], HEADER + count * ROW
    for i in range(count):
        h, stage, at, n, kind, _ = struct.unpack_from('<IiIHBB', data, HEADER + i * ROW)
        if at + n > text_bytes:
            raise ValueError('AWQX text out of bounds')
        out.append((h, stage, kind, data[pool + at:pool + at + n].decode('cp1252')))
    return out


def table(raw):
    """(bytes, report) of a master's bytes."""
    rows, report = scan(raw)
    data = encode(rows)
    report.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), file=NAME, resident_bytes=0)
    return data, report


def write(data_files, id1):
    """The image step: ID1/world/quest-sources.awq from the selected masters in DATA_FILES; returns the report."""
    from mwad.masters import master_path
    data, report = table(master_path(data_files).read_bytes())
    target = Path(id1) / NAME
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('--data-files', type=Path, required=True)
    p.add_argument('--quest', help='print the rows of this quest id')
    a = p.parse_args()
    from mwad.masters import master_path
    data, report = table(master_path(a.data_files).read_bytes())
    print(json.dumps(report, indent=1))
    if a.quest:
        h = name_hash(a.quest)
        for row in decode(data):
            if row[0] == h:
                print(row[1], ('SetJournalIndex' if row[2] & KIND_SET else 'Journal'),
                      ('script' if row[2] & KIND_SCRIPT else 'dialogue'), row[3])
