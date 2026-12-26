# SPDX-License-Identifier: GPL-3.0-only
"""BUILD-CHIM-REGION-FRAMES-TAIL-43: every caller of the shared worker pools hands its units out largest first, or
says why not.

The CHIM region frames were passed to build_parallel.ordered_map with no cost: the heavy frames late in the list
started last and finished alone on one worker. This sweep reads every call of ordered_map, completed_map,
governed_map, spread_map, growing_map and build_costs.costed_map under tools/ and requires one of:

- a cost (cost=...), a cost history (history=... with key=..., or costed_map), an order key per unit (growing_map:
  every queued unit carries its own), or
- a recorded reason in REASONS below, keyed 'file:enclosing function' (the reason says why the order of its units
  does not matter or what already orders them).

A new caller without either fails here: give it a cost or write its reason down."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
POOLS = {'ordered_map', 'completed_map', 'governed_map', 'costed_map', 'spread_map', 'growing_map'}
# maps whose every unit carries its own order (costed_map: its cost history; growing_map: the key of each queued unit)
ORDERED = {'costed_map', 'growing_map'}

FEW = 'a handful of units (one per race, town, room kind or pass): no tail to speak of'
UNIFORM = 'many units of about the same cost (one file, one map stamp or one copy each)'
STREAM = 'a generator read as it comes: the order follows the input, which is already the work order'
SORTED = 'the caller sorts its units largest first before the call'
SMALL = 'the call runs on the units its parent already split evenly (balanced chunks or batches)'
NESTED = 'runs inside a pool worker or a per-unit step on one worker (serial by design)'
GATE = 'a check over the maps of a stage, each unit seconds or less; it finishes within the stage tail anyway'
LATER = ('no cost yet; the units are measured in the build profile and a cost follows when one shows as a tail '
         '(perf guard [underused] lines)')

REASONS = {
    # the named residents of the A/B gallery's method copies (test builds only): a handful, each on its own worker
    # (jobs = the number of residents when the stage has that many cores)
    'tools/actor_methods.py:bake_residents': FEW,
    'tools/actor_grounding.py:annotate': GATE,
    'tools/actor_grounding.py:bake_ground': LATER,
    'tools/room_actor_bake.py:_bake': LATER,   # the CHIM room actor bake, the same pools as bake_ground
    'tools/actor_grounding_census.py:measure': LATER,
    'tools/asset_census.py:scan_meshes': UNIFORM,
    'tools/creature_tables.py:build': LATER,   # one unit per creature mesh (89, 2-25 s each), not a default stage yet
    'tools/audit_gallery_budgets.py:main': GATE,
    'tools/interior_store.py:main': GATE,
    'tools/build_gallery.py:prefetch_dependencies': UNIFORM,
    'tools/build_gallery.py:collect_models': SMALL,
    'tools/build_gallery.py:parts_models': SMALL,
    'tools/build_gallery.py:seam_gate': SMALL,
    'tools/build_parallel.py:hash_files': UNIFORM,
    'tools/build_parallel.py:hash_existing': UNIFORM,
    'tools/build_parallel.py:copy_files': UNIFORM,
    'tools/build_parallel.py:governed_map': 'the fallback of governed_map itself: it passes its caller\'s cost on',
    'tools/build_costs.py:costed_map': 'the cost history wrapper itself (passes cost=)',
    'tools/cell_numbers.py:stamp_staged_cells': UNIFORM,
    # the CHIM world volume's readback: consecutive slices of equal file count, two per worker (SLICES_PER_WORKER)
    'tools/ffs_readback.py:read_back': SMALL,
    'tools/particle_emitters.py:sweep': GATE,   # a read-only survey tool, one NIF per unit, never a build stage
    # the map reads (with each actor's owner, milliseconds a map); its contact measurements go out largest first
    # (_measure_cost, BUILD-IMAGE-QUEUE-STALL-62)
    'tools/check_actor_ground.py:audit': UNIFORM,
    'tools/check_world_map_heap.py:inspect_maps': LATER,
    'tools/chim/collision.py:stair_gate': SORTED,
    'tools/chim/flames.py:measure': ('the fires\' measure command on a built world (read only, never a build stage): '
                                     'one unit per frame, each a fraction of a second'),
    'tools/chim/heap.py:ring_peak': SORTED,
    'tools/chim/heap.py:_frame_ring': SMALL,
    'tools/chim/heap.py:room_map_heap': GATE,   # the image's room heap gate: 1,321 rooms of about 50 ms each
    'tools/chim/ownership.py:binary_failures': SMALL,
    'tools/chim/seyda.py:retain_authored_collision': FEW,
    # BUILD-TESTER-32GB-OOM-67: the CHIM checks with one frame at a time in the main process go through the frames in
    # pack order, a window at a time: a cost would hand every unit out at once and hold the results until their turn,
    # which is the memory the method takes out (the big frames come first in pack order: the towns)
    'tools/chim/validate_stream.py:load_world': STREAM,
    'tools/chim/validate_stream.py:binary_failures': STREAM,
    'tools/chim/validate_stream.py:validate': STREAM,
    'tools/chim/validate_stream.py:visibility_report': STREAM,
    # v0.0.63: the pool call of tools/chim/units.py run_units moved into the shared unit store (stored as each unit
    # comes back); its callers pass units already cut to about the same size (PVS_BLOCKS in chim/units.py)
    'tools/unit_store.py:completed_units': 'units its callers cut to about the same size (chim/units.py PVS_BLOCKS)',
    'tools/chim/world.py:frame_visibility': ('a generator in largest-first order of the frames\' own size: each '
                                             'layout is made when the pool asks for it (STREAM)'),
    'tools/chim/world.py:frame_rows': ('a generator in largest-first order of the frames\' own size (placements and '
                                       'chunks); each task makes its frame\'s layout and rows on the worker (STREAM)'),
    'tools/chim/zone_sim.py:walk': SORTED,
    'tools/entity_tracker.py:refs_by_map': UNIFORM,
    'tools/exterior_sky_build.py:configure_staged_maps': SORTED,
    'tools/hand_metadata.py:stamp_staged_hands': UNIFORM,
    'tools/harvest_build.py:prepare': LATER,
    'tools/harvest_build.py:geometry_gate': GATE,
    'tools/harvest_build.py:clear_baked': UNIFORM,
    'tools/hull_chain_audit.py:main': GATE,
    'tools/import_town.py:residents': LATER,
    'tools/import_town.py:prepare': LATER,
    'tools/install_world_flora.py:install': UNIFORM,
    'tools/lava_census.py:run': UNIFORM,
    'tools/mesh_methods.py:main': 'a study tool, not a build stage',
    'tools/modular_npc_study.py:census_main': 'a study tool, not a build stage',
    'tools/npc_lod.py:survey': LATER,
    'tools/npc_parts.py:run': LATER,
    'tools/npc_seam_audit.py:audit': GATE,
    'tools/prepare_area.py:populate': LATER,
    'tools/prepare_character.py:prepare': FEW,
    'tools/prepare_gallery.py:main': LATER,
    'tools/prepare_guard_torches.py:prepare': FEW,
    'tools/prepare_hand_catalog.py:prepare': FEW,
    'tools/prepare_intro.py:populate_intro_actors': FEW,
    'tools/prepare_media_assets.py:prepare': SORTED,
    'tools/prepare_media_assets.py:stage_catalogue': UNIFORM,
    'tools/prepare_mesh_bsp.py:_append_meshes': LATER,
    'tools/prepare_music.py:prepare_music': FEW,
    'tools/prepare_quake.py:prepare': STREAM,
    'tools/prepare_scenery.py:export_refs': LATER,
    'tools/prepare_seyda_regions.py:convert': 'the recorded Seyda Neen method (retired flag), kept as it was',
    'tools/prepare_seyda_source.py:seed': FEW,
    'tools/prepare_tree_sprites.py:prepare': STREAM,
    'tools/prepare_world_flora.py:budget_order': UNIFORM,
    'tools/prepare_world_flora.py:convert_budget_first': SORTED,
    'tools/prepare_world_regions.py:prepare': 'the skipped regions only, a few; the compiled ones go through costed_map',
    'tools/prepare_world_scenery.py:prepare': LATER,
    'tools/repair_balmora_maps.py:repair': FEW,
    'tools/seam_audit.py:audit': GATE,
    'tools/sky_palette_overlay.py:convert': 'batches cut to about the same size (_batches by sizes)',
    'tools/rock_shell_audit.py:audit': LATER,
    'tools/stage_gallery.py:greetings': UNIFORM,
    'tools/stair_records.py:_chim_part': SORTED,
    'tools/survey_vvardenfell.py:run': UNIFORM,
    'tools/talk_pack.py:build': UNIFORM,   # one original head NIF each (179 parts, a few hundred vertices; 25 s in all)
    'tools/world_estimate_data.py:scan_meshes': UNIFORM,
    'tools/world_estimate_sample.py:convert_frame': 'a study tool, not a build stage',
    # the world census's read of every placed model (one file each, its particle emitters parsed only when it names a
    # particle controller, which the order cannot know before the read; 38 s on six workers on the v0.0.72-dev7 build)
    'tools/world_parity.py:model_effects': UNIFORM,
    'tools/world_volumes.py:write_partitions': FEW,
    'tools/world_volumes.py:verify_combined': FEW,
}


def calls():
    """[(site, has_cost)] of every pool call under tools/: site = 'file:outermost enclosing function'."""
    found = []
    for path in sorted((ROOT / 'tools').rglob('*.py')):
        try:
            tree = ast.parse(path.read_text(encoding='utf-8'))
        except (SyntaxError, UnicodeDecodeError):
            continue
        relative = path.relative_to(ROOT).as_posix()

        def visit(node, outer):
            for child in ast.iter_child_nodes(node):
                name = outer
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and outer is None:
                    name = child.name
                if isinstance(child, ast.Call):
                    f = child.func
                    called = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
                    if called in POOLS:
                        words = {k.arg for k in child.keywords}
                        costed = called in ORDERED or 'cost' in words or {'history', 'key'} <= words
                        found.append(('%s:%s' % (relative, name or '<module>'), costed))
                visit(child, name)
        visit(tree, None)
    return found


class PoolCostSweep(unittest.TestCase):
    def test_every_pool_caller_has_a_cost_or_a_recorded_reason(self):
        missing = sorted({site for site, costed in calls() if not costed and site not in REASONS})
        self.assertEqual(missing, [], 'pool callers without a cost or a reason (give them cost=, history= with '
                                      'key=, or a line in REASONS): %s' % missing)

    def test_no_stale_reasons(self):
        sites = {site for site, _ in calls()}
        stale = sorted(site for site in REASONS if site not in sites)
        self.assertEqual(stale, [], 'REASONS rows for callers that are gone: %s' % stale)

    def test_the_region_frames_are_costed(self):
        costed = {site for site, has in calls() if has}
        self.assertIn('tools/chim/build.py:prepare_areas_parallel', costed)
        self.assertIn('tools/chim/frame_map.py:build_regions', costed)


if __name__ == '__main__':
    unittest.main()
