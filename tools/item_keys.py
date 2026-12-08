#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""NIGHT-EYE-DETECT-NO-EFFECT-71 (v0.0.72): which misc items are keys, as Detect Key finds them.

The original's rule as OpenMW 0.53 has it (read, not copied): mwclass/misc.cpp isKey reads the record's key flag
(MCDT flags & 1, components/esm3/loadmisc.hpp Miscellaneous::Key), and the game's loader sets that flag on every misc
record a placed lock names as its key (mwworld/esmstore.cpp readRefs 41-78 collects the key id, KNAM, of every
reference that is not deleted; 599-605 sets the flag). The inventory catalogue carries the result as FLAG_KEY
(tools/prepare_inventory.py prepare; the engine's AW_INV_KEY, engine/aga/src/aw_inventory.h), which the engine's
Detect Key reads for every placed, held, contained and dropped item (engine/aga/src/aw_detect.c, aw_inventory.c
AW_InventoryDetect).

A module of its own, imported where the catalogue rows are made: the stages that read the item records without
writing the catalogue (the item models, the actor table) do not reach it. Nothing of the game is in the repo:
everything is read at build time.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from mwad.esm import records, subrecords, is_deleted  # noqa: E402

FLAG_KEY = 1024          # the catalogue flag (engine/aga/src/aw_inventory.h AW_INV_KEY)
MISC_KEY = 1             # MCDT flags: the record's key flag


def lock_keys(raw):
    """The folded ids that the placed references of a master (its bytes RAW) name as their lock's key (KNAM), every
    reference that is not deleted (a deleted cell left out whole)."""
    keys = set()
    for kind, flags, payload in records(raw):
        if kind != 'CELL' or b'KNAM' not in payload:
            continue
        fields = list(subrecords(payload))
        if is_deleted(flags, fields, header_only=True):
            continue
        key, deleted, in_reference = '', False, False
        for tag, data in fields:
            if tag == 'FRMR':
                if in_reference and key and not deleted:
                    keys.add(key)
                key, deleted, in_reference = '', False, True
            elif in_reference and tag == 'DELE':
                deleted = True
            elif in_reference and tag == 'KNAM':
                key = data.split(b'\0', 1)[0].decode('cp1252', 'replace').strip().casefold()
        if in_reference and key and not deleted:
            keys.add(key)
    return keys


def is_key(kind, data, identifier, locks):
    """True for a catalogue item that is a key: a misc record (KIND 'MISC', its MCDT DATA: f32 weight, i32 value, i32
    flags) with the key flag, or one whose id (IDENTIFIER) is in LOCKS (lock_keys)."""
    if kind != 'MISC':
        return False
    flags = struct.unpack_from('<i', data, 8)[0] if len(data) >= 12 else 0
    return bool(flags & MISC_KEY) or identifier.casefold() in locks
