# SPDX-License-Identifier: GPL-3.0-only
"""The rooms' fine dressing method (--room-fine-dressing, AMIWIND_ROOM_FINE_DRESSING; WORLD-OBJECT-PARITY-SWEEP-72,
PRISON-SHIP-DRESSING-LEFT-OUT-69).

The interior converter leaves the small decorations of a room out of its scenery (mwad.interior.omission_reason, 'fine
dressing deferred': the bones, skulls, ropes, hooks and hanging baskets). Which of them the CHIM rooms carry back is
this method, read by the CHIM rooms stage (tools/chim/room_dressing.py) and by the interior stage for the prison
ship's hold (tools/room_map_dressing.py), so no other stage keys it:

  deferred  none (the method up to v0.0.72-dev1)
  carried   every one, whatever it costs (a room may need the 32 MB minimum where it fitted the 16 MB baseline)
  budget    per room, the cheapest first, within the room's own headroom at its Fast RAM class without them (the
            default since v0.0.72-dev1: no room changes its class)

A module of its own, as tools/hollow_bevels_env.py: only the code that calls room_fine_dressing reaches it, and so
only that code keys its settings file, config/room-fine-dressing.json (a file of its own: config/chim-rooms.json is
read by stages outside the rooms, whose keys a value there would move).
"""
import os

FINE_DRESSING_VARIABLE = 'AMIWIND_ROOM_FINE_DRESSING'
FINE_DRESSING_METHODS = ('deferred', 'carried', 'budget')


def room_fine_dressing():
    """The method: the builder option --room-fine-dressing (exported as AMIWIND_ROOM_FINE_DRESSING), else
    config/room-fine-dressing.json "method", else budget."""
    value = os.environ.get(FINE_DRESSING_VARIABLE, '').strip()
    if not value:
        import json
        from pathlib import Path
        path = Path(__file__).resolve().parents[1] / 'config/room-fine-dressing.json'
        value = json.loads(path.read_text(encoding='utf-8')).get('method', 'budget') if path.is_file() else 'budget'
    if value not in FINE_DRESSING_METHODS:
        raise ValueError('the rooms\' fine dressing must be deferred, carried or budget (%s or '
                         'config/room-fine-dressing.json method), not %r' % (FINE_DRESSING_VARIABLE, value))
    return value


def export_room_fine_dressing(value):
    """Export the builder option --room-fine-dressing for the CHIM rooms stage (None: the config's method)."""
    if value is None:
        os.environ.pop(FINE_DRESSING_VARIABLE, None)
    elif value not in FINE_DRESSING_METHODS:
        raise ValueError('--room-fine-dressing must be deferred, carried or budget')
    else:
        os.environ[FINE_DRESSING_VARIABLE] = value
    return room_fine_dressing()
