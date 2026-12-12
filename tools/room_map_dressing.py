# SPDX-License-Identifier: GPL-3.0-only
"""The fine dressing of a classic room map: the prison ship's hold (PRISON-SHIP-DRESSING-LEFT-OUT-69,
WORLD-OBJECT-PARITY-SWEEP-72; docs/SHIP_INTERIOR.md "The hold's fine dressing").

The hold is a classic BSP29 room map, built by tools/prepare_interior.py (the interior stage), not a CHIM room, so the
rooms' fine dressing (tools/chim/room_dressing.py, in the CHIM rooms stage) never reaches it. The interior converter's
rule (mwad.interior.omission_reason, 'fine dressing deferred') left the hold's 79 small decorations out: 25 hooks, 24
hanging baskets, 19 ropes, 7 bones and 4 skulls. The hold carries them back by the rooms' own method
(room_dressing_env.room_fine_dressing: the builder option --room-fine-dressing, else the method's settings file):

  deferred  none: the hold as before, byte for byte
  carried   every one (asked for by name only: the upper deck then overflows the renderer's surface table, below)
  budget    none (the default), the hold as under deferred, until a carried set is measured to fit the renderer's
            per-frame surface table in every view of the hold. From v0.0.72-dev3 to v0.0.73-dev4 budget carried all 79
            on the map heap audit (tools/check_world_map_heap.py) and the engine's per-map tables alone: neither counts
            the surfaces one frame draws. With the 79 pieces (drawn faces 24,909 to 42,602, the 24 hanging baskets most
            of it) the view from the upper deck after the stairs needs about 17,000 surfaces of the 12,288 the image's
            default.cfg gives (r_maxsurfs), so every frame there dropped about 5,000, and the ones dropped were the
            ship's own floors and walls, drawn after the clutter: the maintainer's report of 11 December 2026,
            PRISON-SHIP-UPPER-DECK-WORLD-GONE-73, measured at his camera on the v0.0.71, v0.0.72 and v0.0.73-dev3 images
            ("Short 4784 surfaces" on the two later ones, none on v0.0.71). The structure is never the price of a
            decoration: a reduction of the basket models, or a set that a measured view check accepts, brings them back.

The pieces go through the hold's own mesh converter as every other placement of the hold (prepare_mesh_bsp.append_meshes
with the interior dressing kept: lantern hooks and ropes are dressing the interiors keep, BUILD-DRESSING-EXCLUDED-32;
--skip-dressing leaves the ropes out again, receipted).
"""

# mwad.interior.omission_reason's reason for the fine dressing (as tools/chim/room_dressing.py RULE)
RULE = 'fine dressing deferred'


def carry(cell, refs, omitted, method=None):
    """(refs, omitted, carried): mwad.interior.select_geometry's REFS and OMITTED of CELL with its fine dressing taken
    back by METHOD (None: room_dressing_env.room_fine_dressing()). The references stay in the cell's order; CARRIED is
    the sorted numbers taken back (none under deferred and budget: REFS and OMITTED as given; the module's note says
    why budget carries none in the hold, PRISON-SHIP-UPPER-DECK-WORLD-GONE-73)."""
    if method is None:
        from room_dressing_env import room_fine_dressing
        method = room_fine_dressing()
    if method in ('deferred', 'budget'):
        return refs, omitted, []
    back = {row['reference'] for row in omitted if row['reason'] == RULE}
    if not back:
        return refs, omitted, []
    keep = {ref['number'] for ref in refs} | back
    return ([ref for ref in cell['refs'] if ref['number'] in keep],
            [row for row in omitted if row['reference'] not in back], sorted(back))
