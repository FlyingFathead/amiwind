# SPDX-License-Identifier: GPL-3.0-only
"""The fine dressing of a classic room map: the prison ship's hold (PRISON-SHIP-DRESSING-LEFT-OUT-69,
WORLD-OBJECT-PARITY-SWEEP-72; docs/SHIP_INTERIOR.md "The hold's fine dressing").

The hold is a classic BSP29 room map, built by tools/prepare_interior.py (the interior stage), not a CHIM room, so the
rooms' fine dressing (tools/chim/room_dressing.py, in the CHIM rooms stage) never reaches it. The interior converter's
rule (mwad.interior.omission_reason, 'fine dressing deferred') left the hold's 79 small decorations out: 25 hooks, 24
hanging baskets, 19 ropes, 7 bones and 4 skulls. The hold carries them back by the rooms' own method
(room_dressing_env.room_fine_dressing: the builder option --room-fine-dressing, else the method's settings file):

  deferred  none: the hold as before, byte for byte
  carried   every one
  budget    every one (the default). The hold is one classic map: one heap budget, no Fast RAM class to keep. Its
            budget is the image's map heap audit (tools/check_world_map_heap.py, world-map-heap.json, the check of
            record: this stage has no target SDK) and the engine's per-map tables (the image's payload preflight,
            tools/map_engine_limits.py). Measured on the v0.0.72-dev1 inputs, the map optimised as the image does
            (docs/SHIP_INTERIOR.md "The hold's fine dressing"): the 79 pieces take the hold's estimated heap from
            9,075,304 to about 10,943,000 bytes of the 11 MB budget (clearance 2,459,032 to about 591,000), its
            entities, edicts and models stay far under the engine's tables.

The pieces go through the hold's own mesh converter as every other placement of the hold (prepare_mesh_bsp.append_meshes
with the interior dressing kept: lantern hooks and ropes are dressing the interiors keep, BUILD-DRESSING-EXCLUDED-32;
--skip-dressing leaves the ropes out again, receipted).
"""

# mwad.interior.omission_reason's reason for the fine dressing (as tools/chim/room_dressing.py RULE)
RULE = 'fine dressing deferred'


def carry(cell, refs, omitted, method=None):
    """(refs, omitted, carried): mwad.interior.select_geometry's REFS and OMITTED of CELL with its fine dressing taken
    back by METHOD (None: room_dressing_env.room_fine_dressing()). The references stay in the cell's order; CARRIED is
    the sorted numbers taken back (none under deferred: REFS and OMITTED as given)."""
    if method is None:
        from room_dressing_env import room_fine_dressing
        method = room_fine_dressing()
    if method == 'deferred':
        return refs, omitted, []
    back = {row['reference'] for row in omitted if row['reason'] == RULE}
    if not back:
        return refs, omitted, []
    keep = {ref['number'] for ref in refs} | back
    return ([ref for ref in cell['refs'] if ref['number'] in keep],
            [row for row in omitted if row['reference'] not in back], sorted(back))
