# SPDX-License-Identifier: GPL-3.0-only
"""A default build makes everything the last release ships (BUILD-FLORA-OPTIN-32).

Trees and grass shipped in every release since v0.0.28 but stayed behind the
opt-in --tree-sprites, and the measured Balmora layout repair rode on the same
option, so a from-scratch build without it stopped at the image step. These
tests fail when a shipped feature becomes opt-in again or leaves the default
command list, and when a builder option is added without being classified
against what a release ships.
"""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]

import build  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ (env_guard) when run as a file
import env_guard  # noqa: E402

TOOLS = {name: '/tools/' + name for name in ('qbsp', 'vis', 'light', 'qcc', 'ffmpeg', 'xdftool', 'rdbtool')}
RUN = Path('/private/run')

# Every stage of a default AGA build and what of the v0.0.31 payload it makes.
SHIPPED_STAGES = {
    'setup': 'terrain workspace', 'terrain': 'terrain packets',
    'cell-progress': 'CHIM Progress Tracker data (toolkit/cell-progress.json; BUILD-CHIM-KEY-UNDERDECLARED-35)',
    'scenery': 'Seyda Neen scenery', 'scene': 'alias scene', 'bsp': 'Seyda Neen mesh maps',
    'npcs': 'NPC models and voices', 'hands': 'Nord first-person hands (v_nord, hands.aws)',
    'hand-catalog': 'per-race hands (progs/hands, hand-models.awh, hand-torch.awt)',
    'harvest': 'harvestable mushrooms (harvest-*.txt, progs/harvest/*.mdl)',
    'interior': 'interiors', 'dialogue-lookup': 'voice lookup', 'intro': 'opening, chargen captions',
    # the skeletal characters' mouths: the original heads' Talk morph (talk.awt; NPC-TALK-MOUTH-STILL-69)
    'talk': 'talk pack (talk.awt)',
    # NPC Gallery v2.0 (NPC-GALLERY-V2, v0.0.54): no npc-gallery stage; the image step lists the actors the build made
    # (gallery/actors.txt). The baked gallery's stage (gallery/*.mdl, 7,102 files) runs with --npc-gallery-method baked.
    'census': 'census map',
    'area': 'area interiors', 'balmora-interiors': 'Balmora interiors',
    # CHIM rooms (docs/chim/INTERIOR_STORE.md; maintainer, 22 October 2026): every converted room on one interior store
    'chim-interiors': 'CHIM rooms: the interior store (chimi/) and the room records',
    # every base-game interior by batch (config/room-batches.json, --room-batches all by default: the maintainer's
    # decision of 23 October 2026)
    'chim-room-batches': 'the rooms of every batch the other room stages do not convert, residents and door banks',
    # CHIM-native areas by default (BUILD-LEGACY-CHAIN-DEFAULT-36): Balmora prepared CHIM-native, no legacy region maps (bm*).
    'chim-town-balmora': 'Balmora residents, frame entities, region table and door bank from the game data',
    # all of Vivec in one CHIM frame, CHIM-native (project decision 2026-10-11 09:55; replaces the Arena-only frame)
    'chim-town-vivec_city': 'Vivec residents, frame entities, region table and door bank from the game data',
    # v0.0.36-dev5: Seyda Neen CHIM-native (no legacy region maps; BUILD-LEGACY-TOWN-MAPS-SHIPPED-36)
    'chim-town-seyda': 'Seyda Neen frame and opening-scene entities, activated objects and region table from the town',
    # The Arena's listed rooms (the Pit, vai000; shipped in v0.0.35 through the legacy chain): their own CHIM-native stage
    # (tools/chim_rooms.py, BUILD-MINIWIND-ARENA-PIT-REFUSED-36).
    'chim-rooms-vivec_city': 'the 130 Vivec rooms (the Arena Pit vai000 among them), their residents and linked door banks',
    # v0.0.47 (--chim-actor-table on by default, CHIM-EXTERIOR-ACTORS-MISSING-46): exterior creature and NPC models
    # for the actor table
    'actor-library': 'exterior creature and NPC models named by maps/chim-actors.cca',
    # v0.0.63 (BUILD-RISKY-STAGES-FIRST-63): the player bodies baked early into the unit cache, the image takes them
    'player-view': 'player bodies (progs/body/*) through the unit cache',
    'door-audio': 'door-sounds.txt', 'character': 'character/*.awh', 'reading': 'reading/*',
    'opening-references': 'opening references', 'world-survey': 'world/regions.awr, map.awm',
    'world-ui': 'world/journal.awj, quests.awq', 'actor-contact': 'actor ground gate',
    'world-terrain': 'world maps (vf*)', 'world-scenery-assets': 'rocks and giant mushrooms',
    'seam-audit': 'seam-tear gate over reduced meshes (seam-audit.json)',
    'world-scenery': 'rock and mushroom overlay',
    'world-flora-assets': 'progs/aw_flora/*.spr (76 files)', 'world-flora': 'trees and grass overlay',
    'media': 'sound/*, intro videos (the catalogue stays beside the image)', 'music': 'music/*.mws', 'engine': 'AmiWind, AmiWindCheck',
    # v0.0.48 (MWSCRIPT-AUDIO-FIRST-48): every script compiled (docs/MWSCRIPT_BYTECODE.md); the engine runs it with
    # aw_mwscript on (on by default since v0.0.57)
    'mwscript': 'mwscript.awm (the compiled game scripts)',
    # v0.0.58 (FOCUS-BOX-58): the framed box of placed items, actors and doors
    'focus': 'focus.awf (the focus table)',
    # v0.0.58 (BOOK-READER-58): the readable books' texts for the book reader
    'books': 'books.awb (the book texts)',
    # v0.0.59 (ITEMS-INDEX-57): every placed item the player can pick up; a build output, not an image input
    'items-index': 'items-index.json (the items index, docs/ITEMS_INDEX.md)',
    # v0.0.77: the Toolkit Map of the player's own game files (docs/TOOLKIT_MAP.md); a build output, never shipped
    'game-map': 'game-map/index.json and its tiles (the Toolkit Map, docs/TOOLKIT_MAP.md)',
    # v0.0.58 (CHARGEN-CENSUS-57): the class questions from the install's Morrowind.ini
    'chargen': 'character/questions.awq (the class questions)',
    # v0.0.58 (ITEM-WORLD-MODELS-58): every item's world model, one per mesh, keyed by the mesh path
    'item-models': 'progs/items/*.mdl and models.awt (the item model table)',
    'image': 'the HDF images',
    # v0.0.33, the first CHIM release: Balmora and Seyda Neen as a CHIM world (config/build-defaults.json).
    'chim': 'CHIM world (chim/world.cwi, frame maps of Balmora and Seyda Neen)',
    # Towns after Seyda Neen and Balmora that the release ships (BUILD-EXTRA-TOWN-OPTIN-32).
    # The Vivec Arena preview (town-vivec_arena, v0.0.32) is withdrawn from v0.0.33 (WithdrawnTowns below).
}

# Image options a default build must pass, with the value v0.0.31 shipped.
SHIPPED_IMAGE_OPTIONS = {
    '--world-flora': str(RUN / 'world-flora'),
    '--town-flora-source-index': str(RUN / 'scenery/scenery-index.json'),
    '--town-flora-scene-report': str(RUN / 'alias-scene/scene-report.json'),
    '--hands': '3d',
    '--hand-catalog': str(RUN / 'hand-catalog'),
    '--mwscript': str(RUN / 'mwscript'),
    '--focus': str(RUN / 'focus'),
    '--books': str(RUN / 'books'),
    '--chargen': str(RUN / 'chargen'),
    '--item-models': str(RUN / 'item-models'),
    '--talk': str(RUN / 'talk'),
    '--harvest': str(RUN / 'harvest'),
    '--hidden-surface-cull': 'true',
    '--local-skybox': 'false',
    '--canonical-land-source': str(RUN / 'world-survey/terrain-source.npz'),
    '--town-scenery': str(RUN / 'scenery'),
    '--chim-room-batches': str(RUN / 'chim-room-batches'),
}

# Every builder option, classified against what a release ships. A new option
# fails test_every_option_is_classified until it is added here.
OPTIONS = {
    # Shipped content: on by default; the only way out is a DEBUGGING ONLY opt-out.
    'no_npc_gallery': 'debug opt-out', 'no_tree_sprites': 'debug opt-out', 'no_harvest': 'debug opt-out',
    # NPC Gallery v2.0 by default (NPC-GALLERY-V2); baked = the previous gallery
    'npc_gallery_method': 'shipped default',
    'no_extra_town': 'debug opt-out', 'no_cell_progress': 'debug opt-out', 'only_core_towns': 'debug opt-out',
    # Quick test builds: --exclude GROUP and its --exclude-* aliases (tools/build_exclusions.py, -devN only).
    'exclude': 'debug opt-out', 'exclude_unreferenced': 'debug opt-out', 'with_video': 'mode',
    # Quick test builds that start straight in the game (tools/direct_start.py) and MiniWind test spots.
    'direct_to_game_map': 'mode', 'quick_character': 'mode', 'miniwind_preset': 'mode', 'skip_census': 'mode',
    'tree_sprites': 'no-op alias',
    # Defaults that match what v0.0.31 shipped.
    'hands': 'shipped default', 'vis_mode': 'shipped default', 'npc_anim': 'shipped default', 'hidden_surface_cull': 'shipped default',
    'local_skybox': 'shipped default', 'map_budget_policy': 'shipped default',
    'texinfo_snap': 'shipped default', 'scenery_reduce': 'shipped default',
    'scenery_reduce_texels': 'shipped default', 'bitmap_paper_ink': 'shipped default',
    'build_config': 'shipped default', 'builder': 'shipped default', 'npc_root_rule': 'shipped default',
    # v0.0.33: --builder chim with CHIM areas Balmora and Seyda Neen (config/build-defaults.json).
    'chim_areas': 'shipped default',
    # CHIM texture effects (.chimfx, e.g. autumn_glitter_leaves): an opt-in look, none by default.
    'chim_texture_effects': 'opt-in, not shipped',
    # CHIM lighting type (config/build-defaults.json: hybrid, project decision 2026-10-09; lamps = the v0.0.33 lighting,
    # none, and reserved types refused; tests/test_chim_light_types.py).
    'chim_lighting_type': 'shipped default',
    # Morrowind's stair/slope collision rules (config/build-defaults.json, true); --no-... is the debug way out.
    'follow_original_stair_rules': 'shipped default',
    # standing hulls as chains in v0.0.33 (config/build-defaults.json, chain: BUILD-ROUTED-FLORA-RESERVE-33);
    # --model-hull auto routes large models (selectable, tested)
    'model_hull': 'shipped default',
    # CHIM frame maps tag statics to stream with their chunks (the engine reads the tags); --no-... is the debug way out
    'chim_stream_statics': 'shipped default',
    # CHIM frame maps as maps/<name>.chim (tools/map_files.py, default chim); --chim-frame-ext bsp keeps the earlier names
    'chim_frame_ext': 'shipped default',
    'chim_region_rows': 'shipped default',
    # Lava pools as Quake liquid (config/build-defaults.json, quake; docs/LAVA.md); --lava static keeps the earlier rule
    'lava': 'shipped default',
    # In-game world map v2 with the lava pools (config/build-defaults.json, v2); --world-map v1 keeps the earlier map
    'world_map': 'shipped default',
    # Disk layout (config/build-defaults.json: compact, 100 MiB headroom; tools/layout_plan.py); --disk-layout legacy
    # keeps the earlier layout
    'disk_layout': 'shipped default', 'partition_headroom_mib': 'shipped default',
    'boot_partition_headroom_mib': 'shipped default',
    # World bounds (tools/world_bounds.py, docs/WORLD_BOUNDS.md): on by default, the image step gets --world-bounds;
    # --world-bounds off writes nothing (the game as before; tests/test_world_bounds.py)
    'world_bounds': 'shipped default',
    # Cell crossings (tools/chim_crossing.py, docs/chim/CELL_CROSSINGS.md): type 1 by default since v0.0.47 (the image
    # step's --chim-crossing 1); --chim-crossing 0 adds nothing, the image as before (tests/test_chim_crossing.py)
    'chim_crossing': 'shipped default',
    # The player's view (tools/prepare_player_view.py, docs/THIRD_PERSON.md): the bodies and the quick retry are on
    # by default (nothing added to the image step); off adds --no-player-body / --no-death-retry
    'player_body': 'shipped default',
    'death_retry': 'shipped default',
    # NPC heads (config/build-defaults.json auto = budget, the previous bake: NPC-HEAD-DECIMATION-33);
    # --npc-head-detail original is EXPERIMENTAL (docs/EXPERIMENTAL_FLAGS.md)
    'npc_head_detail': 'shipped default',
    'npc_head_reducer': 'shipped default',
    # The game heap: the engine's 11 MiB unless --heap-mb / heap_mb asks otherwise (used as asked, warned above
    # the measured safe size; tests/test_heap_size.py).
    'heap_mb': 'shipped default',
    # Engine profile (docs/ENGINE_PROFILES.md, tests/test_engine_profile.py): c is what ships and adds nothing to the
    # engine command; upstream and the --engine-asm / --engine-opt overrides are EXPERIMENTAL.
    'engine_profile': 'shipped default', 'engine_asm': 'opt-in, not shipped', 'engine_opt': 'opt-in, not shipped',
    # --engine-cpu 68060: the 68060-targeted engine (docs/68060.md), EXPERIMENTAL; 68040 is what ships.
    'engine_cpu': 'shipped default',
    # NPC model levels of detail (docs/NPC_MODEL_CACHE.md; tests/test_npc_lod.py): on, 3 levels, the face
    # LOD policy and the level-file disk budget; --npc-lod off is the earlier single model (kept).
    'npc_lod': 'shipped default', 'npc_lod_levels': 'shipped default', 'npc_face_lod': 'shipped default',
    'npc_face_lod_list': 'input', 'npc_lod_disk_mib': 'shipped default',
    # Opt-in content no release ships (project decisions, private inputs or experiments).
    # --extra-town adds towns not shipped yet; shipped towns are built by default.
    'extra_town': 'opt-in, not shipped', 'intro_captions': 'opt-in, not shipped',
    'amiga_libs': 'opt-in, not shipped', 'shared_sky_source': 'opt-in, not shipped',
    # Workbench icon on the boot volume (docs/WORKBENCH_ICON.md): not given = the image step's default, launch.
    'workbench_icon': 'shipped default',
    # Benchmark/diagnostic images: live diagnostic logs (BOOT-VOLUME-NOT-VALIDATED-33).
    'live_logs': 'opt-in, not shipped', 'live_tracker': 'opt-in, not shipped', 'tracker_declined': 'opt-in, not shipped',
    'keep_tracker': 'opt-in, not shipped',
    'allow_known_actor_ground_findings': 'private test waiver', 'accept_known_stair_findings': 'private test waiver',
    'allow_placeholder': 'private test waiver', 'allow_toolchain_difference': 'private test waiver',
    # the BLAS shape census of the stages (tools/blas_crash_check.py): a diagnostic, refused for rc and final
    'blas_shape_census': 'private test waiver',
    # The AmiWind "MiniWind" Playtester Build: a private -devN partial-area build type (tools/miniwind.py).
    'miniwind': 'opt-in, not shipped', 'miniwind_description': 'opt-in, not shipped',
    'miniwind_scope': 'opt-in, not shipped',
    'miniwind_town': 'opt-in, not shipped', 'miniwind_debug': 'opt-in, not shipped',
    'miniwind_map_inspection': 'opt-in, not shipped',
    'chim_detail_budget': 'opt-in, not shipped', 'chim_cut_models_over': 'opt-in, not shipped',
    # STORAGE-AUDIT-SINGLE-PARTITION-77: the world's files packed on the disk (docs/chim/WORLD_FORMAT.md, "Packed files on
    # the disk"), the interior and expansion stores too, and everything on one partition: compact CHIM images
    'chim_file_blocks': 'shipped default', 'chim_store_blocks': 'shipped default',
    'chim_single_volume': 'shipped default', 'model_blocks': 'shipped default',
    'sound_blocks': 'shipped default', 'area_blocks': 'shipped default',
    # EXPERIMENTAL engine compile switches (docs/EXPERIMENTAL_FLAGS.md; widecoord: CHIM-FRAME-COORD-RANGE-33)
    'engine_experiment': 'opt-in, not shipped',
    # how the engine sends positions: wide by default since v0.0.36 (tools/coord_range.py)
    'coord_range': 'shipped default',
    # the serial debug link compiled in (closed until a local step sets its level) by default since v0.0.77; out is the
    # minimal engine without it (docs/EXPERIMENTAL-SERIAL.md, SERIAL-LINK-IN-DEFAULT-BUILD-77)
    'serial_link': 'shipped default',
    # the surface route (tools/surface_extent.py, ENGINE-SURFACE-EXTENT-67): EXPERIMENTAL, off by default since it came
    # into the game in v0.0.76 (--surface-route own takes the rows of config/surface-extent-models.json); a surface
    # extent limit over 256 and the per-switch overrides are EXPERIMENTAL too
    'surface_route': 'opt-in, not shipped', 'surface_extent': 'opt-in, not shipped',
    'surface_density': 'opt-in, not shipped', 'repeat_bake': 'opt-in, not shipped',
    'chim_draw_distance': 'opt-in, not shipped', 'chim_terrain_shoreline': 'shipped default',
    # the compiled terrain hull and terrain references: defaults from v0.0.36 (project decision 2026-10-11)
    'chim_terrain_hull': 'shipped default', 'chim_terrain_refs': 'shipped default',
    # original LAND samples under ground residents (CHIM-VIVEC-FRAME-WIDE-41)
    'chim_terrain_resident_detail': 'shipped default',
    # the actor support search's wide ring (CHIM-VIVEC-FRAME-WIDE-41)
    'actor_search': 'shipped default',
    # the seam checks' modes (SEAM-STOP-MODE-FLAG-62): unset = the outer-hull build check's ratchet and the bake's own
    # seam check on its shipped warn, as the release is built
    'actor_hull_stop': 'shipped default', 'mesh_seam_stop': 'shipped default',
    # the reduction-method gallery of a test build (tools/actor_methods.py, MESH-SEAM-METHOD-62): no stage unless
    # --actor-methods names methods; --actor-methods-models only picks the models of that stage
    'actor_methods': 'opt-in, not shipped', 'actor_methods_models': 'input',
    # creatures in converted interiors: the listed ones (Vivec) by default; all = experimental, off = before v0.0.42
    'interior_creatures': 'shipped default',
    # the rooms' levelled creatures (TOMB-NO-CREATURES-60): table = an aw_levelled entity per levelled reference of a
    # converted room by default since v0.0.61; off = the room maps before
    'room_levelled_creatures': 'shipped default',
    # the creatures placed in rooms (TOMB-NO-CREATURES-61): table = a list of one in the actor table, a library model
    # and an aw_levelled entity per placed creature reference of a converted room by default since v0.0.62; off = before
    'room_placed_creatures': 'shipped default',
    # actors the original's start script disables at a new game: original = off by default until the runtime
    # enable exists (NPC-STORY-DISABLED-AT-START-42); placed = as before
    'start_disabled': 'opt-in, not shipped',
    # where the scene stages read Seyda Neen's entities: the entity list; bsp = the legacy read path, the same
    # bytes (BUILD-SEYDA-ENTITY-BUS-48)
    'seyda_entities': 'shipped default',
    'chim_model_hull_patch': 'shipped default',
    # edge bevels on every CHIM model's standing hull (CHIM-COMPILED-HULL-OVERFILL-46): EXPERIMENTAL, profile by default
    'chim_model_bevels': 'opt-in, not shipped',
    # the converter route for two-sided see-through planes (ROOM-DECAL-ALPHA-62): off until the A/B decides
    'chim_fence_twosided_faces': 'opt-in, not shipped',
    # COLLISION-WORLDWIDE-REDUCTION-64: unset = config/chim-rooms.json hollow_bevels (2), what the release ships;
    # 0 and 1 are the earlier methods for an A/B
    'chim_hollow_bevels': 'opt-in, not shipped',
    # WORLD-OBJECT-PARITY-SWEEP-72: unset = the rooms' fine dressing by each room's budget (the CHIM rooms stage's
    # shipped method); carried and deferred (the method up to v0.0.72-dev1) for an A/B
    'room_fine_dressing': 'opt-in, not shipped',
    # PRISON-SHIP-POLY-COLLISION-65: unset = the hold's shell in draw tiles of 512 faces and the hammocks' small
    # parts as boxes, what the release ships; 0 / off are the earlier methods for an A/B
    'room_draw_tiles': 'opt-in, not shipped',
    # the Seyda Neen ship and the silt strider as draw tiles: off by default (re-keys their tile units; for a
    # planned world rebuild)
    'chim_draw_tiles': 'opt-in, not shipped',
    'room_small_parts': 'opt-in, not shipped',
    # PRISON-SHIP-FLOOR-STUCK-67: unset = the hold's listed shell shapes drawn as the original draws them (the masts
    # and the other shapes with collision whole, the table bands as boxes), what the release ships; off = before
    'room_shapes': 'opt-in, not shipped',
    # world format 0.8: one model per mesh + scale, the full rotation in the record (CHIM-TILT-VARIANTS-SPLIT-33):
    # EXPERIMENTAL, 0.7 by default
    'chim_placement_format': 'opt-in, not shipped',
    # CHIM rooms (docs/chim/INTERIOR_STORE.md): on by default by the maintainer's decision of 22 October 2026
    'interior_format': 'shipped default',
    # interior rooms by batch (config/room-batches.json): all by default (the maintainer's decision of 23 October
    # 2026); none for a MiniWind or --interior-format bsp unless given
    'room_batches': 'shipped default',
    # world format 0.9: a reach copy becomes a reference to the owner record (CHIM-PLACEMENT-MARGIN-COPIES-46):
    # EXPERIMENTAL, copies by default
    'chim_reach_index': 'opt-in, not shipped',
    # the actor table: every exterior NPC and creature reference for the type 1 window (CHIM-EXTERIOR-ACTORS-MISSING-46):
    # on by default since v0.0.47; off = only the frame maps place actors
    'chim_actor_table': 'shipped default',
    # the region frames' NPCs and creatures in their frame maps (CHIM-EXTERIOR-ACTORS-MISSING-46): EXPERIMENTAL, off
    'chim_region_actors': 'shipped default',
    # generated terrain records (world format 0.11) by default since v0.0.47; compact (0.10) and bsp29 selectable
    'chim_terrain_pack': 'shipped default',
    # how a CHIM model variant shares its vertices (base by default; placed = the earlier per-placement weld)
    'chim_model_weld': 'shipped default',
    # how CHIM meshes become faces (table by default: config/mesh-methods.json)
    'chim_mesh_method': 'shipped default',
    # shapes whose texture scrolls in the original drawn as Quake turbulent textures (GHOSTFENCE-NO-ANIMATION-46):
    # turbulent by default since v0.0.47; off = the still texture of before
    'chim_uv_scroll': 'shipped default',
    # a light level per placed model from every exterior light source, the lights without a mesh among them
    # (CHIM-MESHLESS-LIGHTS-33): EXPERIMENTAL, off until its in-game frame cost is measured
    'chim_placement_light': 'opt-in, not shipped',
    # the fires' light on the placed models around them, from the frame maps' flame rows (CHIM-EXTERIOR-FLAMES-
    # MISSING-48): on by default, the maintainer 2026-10-23 ("set it on by default but add some dbg command like dbg
    # campfires on|off"); off = flames without light
    'chim_fire_light': 'shipped default',
    'stair_walk_cache': 'check', 'stair_walk_sample': 'check', 'stair_walk_area': 'check',
    'stair_walk_key': 'check', 'stair_walk_places': 'check', 'stair_watch': 'check',
    # the general underside collision rules of CHIM models: EXPERIMENTAL (names, the list, by default)
    'collision_underside': 'opt-in, not shipped',
    # stair collision method 1 (CHIM-STAIR-COLLISION-MESH-47) and the one collision-source rule
    # (COLLISION-RCN-SCOPE-32): the defaults since v0.0.48-dev2 (decided for the project 22 October 2026); 0 and
    # profile keep the methods before for A/B
    'stair_collision_method': 'shipped default', 'collision_source': 'shipped default',
    # collision-free scaled copies merged to the nearest 0.1 of scale (on by default: CHIM-HULL-SURFACE-HEAP-46)
    'scale_snap': 'shipped default',
    # Entity tracker against the release baseline (BUILD-DRESSING-EXCLUDED-32).
    'no_entity_baseline': 'debug opt-out', 'accept_entity_loss': 'check', 'readiness_id': 'check',
    'skip_dressing': 'debug opt-out',
    # Optional recorded input (BUILD-SEYDA-REGEN-30, not needed from v0.0.34): the maintainer's own recorded
    # v0.0.31 Seyda Neen maps, kept byte for byte (tests/test_recorded_stage.py).
    'seyda_recorded': 'recorded-stage exception input',
    'seyda_scene_source': 'Seyda Neen scene source (auto: carrier for CHIM-native; compiled = retired A/B)',
    # Inputs, tools, modes and checks: no shipped content of their own.
    'help': 'tooling', 'data_files': 'input', 'workspace': 'tooling', 'stage': 'mode', 'check': 'mode',
    'plan': 'mode', 'install_dependencies': 'mode', 'autoinstall': 'mode', 'yes': 'mode',
    'install_sdk': 'mode', 'tools_dir': 'tooling', 'versions': 'mode', 'host_plan': 'mode',
    'fallback_font': 'input', 'palette': 'input',
    # the scene palette's two choices (docs/PALETTE_PER_AREA.md): originals ships; clean-room is the formula's
    'scene_palette': 'shipped default', 'check_inputs': 'mode', 'layout_selftest': 'mode', 'dry_run': 'mode',
    'recover_image_from': 'mode',
    'autorun_fs_uae': 'mode', 'kickstart_file': 'input', 'amiga_libs_policy': 'check',
    'game_data_policy': 'check', 'check_hashes': 'check', 'allow_data_differences': 'check',
    # which expansion layers a build uses (DLC-BUILD-LATER); the default is every expansion found
    'dlc': 'mode', 'dlc_off': 'mode',
    # the Bloodmoon layer's CHIM test frames (TEST BUILDS ONLY; the image does not take them)
    'chim_sol_test': 'opt-in, not shipped', 'chim_sol_tree_copies': 'opt-in, not shipped',
    'chim_mesh_method_set': 'opt-in, not shipped', 'chim_sol_test_look_only': 'opt-in, not shipped',
    # the build module tribunal-mournhold (Mournhold's districts as a world of their own): part of what selecting
    # Tribunal builds; off leaves the module out
    'presented_exteriors': 'mode',
    'name': 'tooling', 'sdk': 'tooling', 'vasm': 'tooling', 'upstream_archive': 'check',
    'quake_tools': 'tooling', 'qcc': 'tooling', 'ffmpeg': 'tooling', 'xdftool': 'tooling',
    'rdbtool': 'tooling', 'gallery_cache': 'tooling', 'gallery_seed_run': 'tooling',
    'estimate_world': 'mode', 'estimate_sample': 'mode', 'jobs': 'tooling', 'serial_stages': 'tooling',
    # Resource plan (docs/BUILD_PROFILE.md "Resource plan"): a read-only plan and the preflight check; outputs unchanged.
    'resource_plan': 'mode', 'resource_plan_json': 'tooling', 'resource_memory_gb': 'tooling',
    'resource_threads': 'tooling', 'resource_from': 'tooling', 'resource_check': 'tooling',
    # Build profile and development stage reuse (docs/BUILD_PROFILE.md): outputs unchanged.
    'no_profile': 'tooling', 'perf_guard': 'tooling', 'perf_guard_baselines': 'tooling', 'size_guard': 'tooling', 'size_baseline': 'tooling',
    'size_growth_margin': 'tooling', 'size_growth_reason': 'tooling', 'log_level': 'tooling', 'quiet': 'tooling', 'reuse_from': 'tooling', 'reuse_mode': 'tooling', 'rebuild_stage': 'tooling',
    'accept_rebuild': 'tooling', 'any_run_name': 'tooling',
    # Reuse every earlier run (tools/reuse_all.py, BUILD-UNIT-PREFLIGHT-63): which run a stage is taken from, never what it holds.
    'reuse_all_available': 'tooling', 'allow_rebuild': 'tooling',
    # The default of a plain build turned off for one build (BUILD-OFFER-EARLIER-RUNS-67): which run, never what it holds.
    'reuse_declined': 'tooling',
    # A first-time user's build and the release's from-scratch check (tools/clean_build.py): outputs unchanged.
    'clean': 'check', 'public_defaults': 'check', 'source_commit': 'tooling',
    'developer_mode': 'tooling', 'working_version': 'tooling', 'accept_version_mismatch': 'tooling',
    # Build recipes (tools/build_recipe.py, docs/BUILD_RECIPES.md): where the options come from and where they go.
    'recipe': 'tooling', 'save_recipe': 'tooling', 'recipe_inputs': 'tooling',
    # The one-file build report (tools/build_report.py, BUILD-FAILURE-REPORT-66): what the run writes, never what it builds.
    'report': 'tooling',
    'rebuild_unit': 'tooling',
    'allow_release_reuse': 'check',
    'fingerprint_scope': 'tooling', 'no_unit_cache': 'debug opt-out', 'no_media_cache': 'debug opt-out',
    'prerendered': 'tooling', 'prerendered_stages': 'tooling', 'storage_pool': 'tooling', 'anim_kit': 'shipped default', 'miniwind_boot': 'mode',
    # v0.0.52: skeletal actors by default (--npc-anim-type 2); 1 = the baked kit, compiled in on purpose.
    'npc_anim_type': 'shipped default',
    # v0.0.72: how a person's body is drawn (NPC-PARTS-RUNTIME-59): 1 the fused model (default) until the A/B says
    # otherwise; 2 its line in default-game.cfg; 3 and 4 refused (tools/npc_body_recipes.py)
    'npc_body_method': 'shipped default',
    # v0.0.53: the Halloween scene's cast and the user's own soundtrack, MiniWind only (docs/HALLOWEEN.md)
    'halloween': 'mode', 'custom_ost': 'mode',
    # v0.0.54: the cast in every full-world image by default (aw bench halloween in release images); this leaves it out
    'halloween_cast': 'shipped default',
    # CHIM-native towns (CHIM-LEGACY-CHAIN-33): on by default since v0.0.36 (CHIM-native areas); 'off' and --legacy-area
    # are RETIRED since CHIM v0.1.0 (tools/retired_flags.py, BUILD-LEGACY-CHAIN-DEFAULT-36); --override lets one through.
    'chim_native_towns': 'shipped default', 'chim_regions': 'shipped default', 'chim_regions_status': 'shipped default',
    'legacy_areas': 'retired', 'override': 'tooling',
    # Interior mushrooms on the world's pick state (HARVEST-INTERIOR-PICK-47): on by default since v0.0.47
    'harvest_interiors': 'shipped default',
    # Night-lamp lightmaps (bm019 prototype, tools/lamp_lightmaps.py): EXPERIMENTAL, off by default
    'night_lamp_lightmaps': 'mode',
    # The media catalogue on the boot disk (IMAGE-MEDIA-CATALOGUE-ON-DISK-46): DEBUGGING ONLY, off by default
    'media_catalogue': 'mode',
    # Repeated content stored once (tools/payload_share.py): on by default since v0.0.47; off stores every copy
    'file_aliases': 'shipped default', 'shared_skins': 'shipped default', 'shared_shapes': 'shipped default',
    # Skin tiles (IMAGE-BIGGER-THAN-ORIGINAL-62, method B): EXPERIMENTAL, off by default until measured on the Pi 4B
    'skin_tiles': 'mode',
    # Modular NPCs (docs/MODULAR_NPCS.md): EXPERIMENTAL, whole by default
    'npc_models': 'mode', 'npc_parts_face_cap': 'tooling', 'npc_parts_policy': 'tooling', 'parts_cache': 'tooling', 'storage_pool_dir': 'tooling', 'stair_walk': 'check',
    # The free space a build needs (tools/disk_need.py, BUILD-DISK-NEED-UNKNOWN-52): machine settings
    'min_free_gib': 'tooling', 'disk_margin_percent': 'tooling',
}


def steps(*extra):
    args = build.parser().parse_args(list(extra))
    args.data_files = Path('/owned/Data Files')
    args.sdk = Path('/sdk')
    # Automatic --jobs follows live free memory, so two plans could differ by
    # one worker; pin it so the comparisons see only the options under test.
    with patch('build_jobs.auto_jobs', return_value=4):
        return build.commands(args, TOOLS, RUN)


def legacy_steps(*extra):
    """The legacy builder's plan: extra towns go through import_town (a CHIM-native plan imports only
    towns on CHIM; the others never ship in a CHIM image, chim.frame_map.remove_towns_not_on_chim)."""
    return steps('--builder', 'legacy', *extra)


def option(command, flag):
    return command[command.index(flag) + 1] if flag in command else None


class DefaultBuildShipsTheRelease(unittest.TestCase):
    def test_slim_fit_image_only(self):
        import build_cache
        flags = ('--chim-file-blocks', '--chim-store-blocks', '--model-blocks', '--sound-blocks', '--area-blocks')
        single = '--chim-single-volume'
        default = dict(steps())
        for flag in flags:
            self.assertEqual(option(default['image'], flag), '16384')
        self.assertEqual(default['image'].count(single), 1)
        off = ['--no-chim-single-volume']
        for flag in flags:
            off.extend([flag, '0'])
        plain = dict(steps(*off))
        self.assertIn('chim', default)
        self.assertEqual(set(default), set(plain))
        # Fingerprint the two plans using the same fixed sources and no external game files.
        # Keep the real command normalization, stage dependencies and key generation.
        with tempfile.TemporaryDirectory() as folder, patch.object(build_cache, 'stage_script', return_value=None):
            index = build_cache.SourceIndex(root=Path(folder))
            def keys(plan):
                hashes, _, problems, _ = build_cache.fingerprint_steps(list(plan.items()), RUN, {}, index=index)
                self.assertFalse({name: issue for name, issue in problems.items() if issue})
                return hashes
            first, second = keys(default), keys(plain)
        self.assertEqual({name for name in first if first[name] != second[name]}, {'image'})
        for flag in (*flags, single):
            self.assertNotIn(flag, plain['image'])
            cmd = dict(steps(*(['--no-chim-single-volume'] if flag == single else [flag, '0'])))['image']
            self.assertEqual([f for f in (*flags, single) if f not in cmd], [flag])
        for case in (('--builder', 'legacy'), ('--stage', 'terrain')):
            self.assertEqual(steps(*case), steps(*case, *off))
        self.assertNotIn(single, dict(steps('--disk-layout', 'legacy'))['image'])
        full = dict(steps('--miniwind'))['image']
        for flag in (*flags, single):
            self.assertIn(flag, full)
        town = dict(steps('--miniwind', '--miniwind-scope', 'exterior'))['image']
        self.assertNotIn('--chim-store-blocks', town)
        self.assertIn(single, town)
        self.assertIn('--chim-file-blocks', town)

    def test_one_partition_refuses_a_small_save_reserve_in_the_plan(self):
        single = '--chim-single-volume'
        with tempfile.TemporaryDirectory() as folder:
            def config(**values):
                path = Path(folder) / ('%s.json' % '-'.join(values))
                path.write_text(json.dumps(values), encoding='utf-8')
                return ['--build-config', str(path)]
            small = (config(boot_partition_headroom_mib=50), config(partition_headroom_mib=96),
                     ['--boot-partition-headroom-mib', '99'])
            for case in small:
                with self.subTest(case=case):
                    with self.assertRaisesRegex(ValueError, '--boot-partition-headroom-mib 100, or --no-chim-single-volume'):
                        steps(*case)
                    self.assertNotIn(single, dict(steps(*case, '--no-chim-single-volume'))['image'])
                    self.assertNotIn(single, dict(steps(*case, '--disk-layout', 'legacy'))['image'])
            for case in ([], *small[:2]):
                self.assertIn(single, dict(steps(*case, '--boot-partition-headroom-mib', '100'))['image'])
            self.assertNotIn(single, dict(legacy_steps(*small[0]))['image'])

    def test_default_build_runs_every_shipped_stage(self):
        names = [name for name, _ in steps()]
        self.assertEqual(sorted(names), sorted(SHIPPED_STAGES))
        self.assertEqual(len(names), len(set(names)))
        self.assertLess(names.index('world-flora'), names.index('image'))

    def test_default_image_gets_every_shipped_input(self):
        image = dict(steps())['image']
        for flag, value in SHIPPED_IMAGE_OPTIONS.items():
            with self.subTest(flag=flag):
                self.assertEqual(image.count(flag), 1)
                self.assertEqual(Path(option(image, flag)) if '/' in value else option(image, flag),
                                 Path(value) if '/' in value else value)
        # Defaults that v0.0.31 shipped with: no waiver, fast vis, no mesh reduction.
        self.assertEqual(option(image, '--map-budget-policy'), 'strict')
        for flag in ('--no-npc-gallery', '--gallery', '--vis-mode', '--allow-known-actor-ground-findings', '--intro-captions'):
            self.assertNotIn(flag, image)
        self.assertEqual(image.count('--gallery-v2'), 1)

    def test_baked_gallery_stays_selectable(self):
        """NPC-GALLERY-V2: --npc-gallery-method baked brings the previous npc-gallery stage and its image input back."""
        plan = dict(steps('--npc-gallery-method', 'baked'))
        self.assertIn('npc-gallery', plan)
        self.assertEqual(option(plan['image'], '--gallery'), str(RUN / 'npc-gallery'))
        self.assertNotIn('--gallery-v2', plan['image'])

    def test_media_catalogue_stays_off_the_image_by_default(self):
        # IMAGE-MEDIA-CATALOGUE-ON-DISK-46: nothing in the game reads id1/media/catalogue.json (64 MB in v0.0.46).
        self.assertNotIn('--media-catalogue', dict(steps())['image'])
        self.assertIn('--media-catalogue', dict(steps('--media-catalogue', 'on'))['image'])

    def test_payload_sharing_is_on_by_default(self):
        # IMAGE-DUPLICATE-FILES-46, IMAGE-ACTOR-SKIN-REPEATS-46: on by default since v0.0.47 (v0.0.47-dev2's content);
        # off keeps every copy (the method before).
        image = dict(steps())['image']
        self.assertIn('--file-aliases', image)
        self.assertIn('--shared-skins', image)
        off = dict(steps('--file-aliases', 'off', '--shared-skins', 'off'))['image']
        self.assertNotIn('--file-aliases', off)
        self.assertNotIn('--shared-skins', off)
        # IMAGE-BIGGER-THAN-ORIGINAL-62: shared actor shapes, on by default since v0.0.63; off keeps both blocks
        self.assertIn('--shared-shapes', image)
        self.assertNotIn('--shared-shapes', dict(steps('--shared-shapes', 'off'))['image'])
        self.assertNotEqual(steps('--shared-shapes', 'off'), steps())
        # skin tiles (method B): EXPERIMENTAL, off by default; on passes it to the image step
        self.assertNotIn('--skin-tiles', image)
        self.assertIn('--skin-tiles', dict(steps('--skin-tiles', 'on'))['image'])

    def test_default_build_has_the_v047_dev2_switches(self):
        # Decided for the project, 2026-10-21: v0.0.47 ships v0.0.47-dev2's content. That build was made with
        # --chim-crossing 1 --chim-actor-table on --chim-terrain-pack generate --file-aliases on --shared-skins on
        # (its build_argv); a default build must give the same plan as one with those switches given by hand, and
        # world format 0.8 / 0.9 (left out of dev2) stay off.
        dev2 = ('--chim-crossing', '1', '--chim-actor-table', 'on', '--chim-terrain-pack', 'generate',
                '--file-aliases', 'on', '--shared-skins', 'on')
        self.assertEqual(steps(), steps(*dev2))
        args = build.parser().parse_args([])
        self.assertEqual((args.chim_crossing, args.chim_actor_table, args.chim_terrain_pack, args.file_aliases,
                          args.shared_skins), ('1', 'on', 'generate', 'on', 'on'))
        self.assertIsNone(args.chim_placement_format)
        self.assertIsNone(args.chim_reach_index)
        plan = dict(steps())
        image = [str(part) for part in plan['image']]
        self.assertEqual(option(image, '--chim-crossing'), '1')
        self.assertEqual(option(image, '--chim-actor-table'), 'on')
        self.assertIn('--actor-library', image)
        chim = [str(part) for part in plan['chim']]
        self.assertEqual(option(chim, '--terrain-pack'), 'generate')
        self.assertEqual(option(chim, '--terrain-refs'), 'on')
        for flag in ('--placement-format', '--reach-index'):
            self.assertNotIn(flag, chim)
        # every old value is still selectable and changes the plan
        for old in (('--chim-crossing', '0'), ('--chim-actor-table', 'off'), ('--chim-terrain-pack', 'bsp29'),
                    ('--file-aliases', 'off'), ('--shared-skins', 'off')):
            with self.subTest(old=old):
                self.assertNotEqual(steps(*old), steps())

    def test_collision_defaults_of_v048_dev2(self):
        # Decided for the project, 22 October 2026 (the maintainer: "implement this"): the one collision-source rule
        # (COLLISION-RCN-SCOPE-32) and stair collision method 1 (CHIM-STAIR-COLLISION-MESH-47) are the defaults; the
        # methods before stay selectable (--collision-source profile, --stair-collision-method 0)
        import os
        from collision_source_env import COLLISION_SOURCE_VARIABLE, collision_source_mode
        from stair_collision_env import STAIR_COLLISION_VARIABLE, stair_collision_method
        args = build.parser().parse_args([])
        self.assertIsNone(args.collision_source)
        self.assertIsNone(args.stair_collision_method)
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop(COLLISION_SOURCE_VARIABLE, None)
            os.environ.pop(STAIR_COLLISION_VARIABLE, None)
            self.assertEqual((collision_source_mode(), stair_collision_method()), ('authored', '1'))
        for flags in (('--collision-source', 'profile'), ('--stair-collision-method', '0')):
            with self.subTest(flags=flags):
                parsed = build.parser().parse_args(list(flags))
                self.assertEqual(getattr(parsed, flags[0][2:].replace('-', '_')), flags[1])

    def test_night_lamp_lightmaps_are_off_by_default(self):
        # EXPERIMENTAL bm019 prototype (docs/EXPERIMENTAL_FLAGS.md): the default image is unchanged.
        self.assertNotIn('--night-lamp-lightmaps', dict(steps())['image'])
        self.assertIn('--night-lamp-lightmaps', dict(steps('--night-lamp-lightmaps', 'on'))['image'])

    def test_world_flora_is_the_default_and_tree_sprites_is_a_no_op(self):
        self.assertEqual(steps('--tree-sprites'), steps())
        commands = dict(steps())
        self.assertNotIn('--census', commands['world-flora-assets'])
        self.assertEqual(Path(option(commands['world-flora'], '--out')), RUN / 'world-flora')

    def test_no_tree_sprites_omits_only_flora(self):
        default, debug = dict(steps()), dict(steps('--no-tree-sprites'))
        self.assertEqual(set(default) - set(debug), {'world-flora-assets', 'world-flora'})
        for flag in ('--world-flora', '--town-flora-source-index', '--town-flora-scene-report'):
            self.assertNotIn(flag, debug['image'])
        # The Balmora layout repair no longer depends on flora; a CHIM-native image has no Balmora region maps.
        self.assertNotIn('--balmora-cache', debug['image'])
        self.assertEqual(Path(option(debug['image'], '--chim-town')), RUN / 'chim-town-balmora')

    def test_opt_outs_are_debugging_only(self):
        for action in build.parser()._actions:
            if OPTIONS.get(action.dest) == 'retired':
                continue  # RetiredFlags below: help starts with RETIRED
            if action.dest.startswith('no_') or OPTIONS.get(action.dest) == 'debug opt-out':
                with self.subTest(option=action.option_strings[0]):
                    self.assertFalse(action.default)
                    self.assertTrue(action.help.startswith('DEBUGGING ONLY'))

    def test_every_option_is_classified(self):
        dests = {action.dest for action in build.parser()._actions}
        self.assertEqual(sorted(dests - set(OPTIONS)), [], 'classify new builder options in OPTIONS')
        self.assertEqual(sorted(set(OPTIONS) - dests), [], 'remove stale OPTIONS rows')
        for action in build.parser()._actions:
            kind = OPTIONS[action.dest]
            if kind == 'opt-in, not shipped':
                self.assertIn(action.default, (None, [], False), action.dest)

    def test_engine_defaults_match_the_release(self):
        import argparse
        import build_aga
        captured = {}
        original = argparse.ArgumentParser.parse_args

        class Parsed(Exception):
            pass

        def capture(parser, args=None, namespace=None):
            captured['args'] = original(parser, ['engine', '--out', '/o', '--sdk', '/sdk'], namespace)
            raise Parsed

        with patch.object(argparse.ArgumentParser, 'parse_args', capture), self.assertRaises(Parsed):
            build_aga.main()
        engine_args = captured['args']
        # Shipped engine: 68040, brightness controls (dbg luma), 3D hands.
        self.assertEqual(engine_args.cpu, '68040')
        self.assertTrue(engine_args.debug_luma)
        self.assertEqual(engine_args.hands, '3d')
        # Engine profile c: the C paths at -O1 (docs/ENGINE_PROFILES.md); upstream stays experimental.
        self.assertEqual(engine_args.engine_profile, 'c')
        self.assertIsNone(engine_args.engine_asm)
        self.assertIsNone(engine_args.engine_opt)
        self.assertEqual(engine_args.engine_cpu, '68040')
        engine = dict(steps())['engine']
        for flag in ('--cpu', '--disallow-luma-controls', '--no-luma-controls', '--allow-compiler-warnings',
                     '--engine-profile', '--engine-asm', '--engine-opt', '--engine-cpu', '--check-profiles'):
            self.assertNotIn(flag, engine)


def arena_shipped():
    """The town table with the Vivec Arena shipped again (its "withdrawn" field dropped):
    the shipped-town mechanism stays tested while v0.0.33 leaves the Arena out."""
    import town_config
    real = town_config.load_registry

    def load(root=None):
        registry = real(root)
        for row in registry['towns']:
            if row['id'] == 'vivec_arena':
                row.pop('withdrawn', None)
        return registry
    return patch.object(town_config, 'load_registry', load)


class WithdrawnTowns(unittest.TestCase):
    """v0.0.33 leaves the Vivec Arena out by project decision (CHIM-ARENA-MEMORY-33): as data
    ("withdrawn" on its town row), not a deletion; --extra-town still builds it."""

    def test_the_arena_is_withdrawn_from_legacy_and_ships_on_chim(self):
        # withdrawn from legacy images in v0.0.33 (CHIM-ARENA-MEMORY-33); from v0.0.36 a default CHIM area,
        # CHIM-native (project decision 2026-10-11, Vivec stage A): the CHIM plan converts it, the legacy plan does not
        from town_config import extra_towns, registry_row, shipped_extra_towns, withdrawn_towns
        self.assertEqual(shipped_extra_towns(), [])
        self.assertEqual(withdrawn_towns(), ['vivec_arena'])
        self.assertIn('CHIM-ARENA-MEMORY-33', registry_row('vivec_arena')['withdrawn'])
        self.assertEqual(registry_row('vivec_arena')['shipped_since'], 'v0.0.32')
        self.assertIn('vivec_arena', extra_towns())
        self.assertNotIn('town-vivec_arena', dict(legacy_steps()))
        self.assertIn('town-vivec_arena', dict(legacy_steps('--extra-town', 'vivec_arena')))
        # CHIM-native areas: Vivec (one frame, vivec_city) is a default CHIM area; no legacy town import in a CHIM image;
        # the Arena-only frame is a retired legacy area (tools/retired_flags.py vivec-districts)
        self.assertIn('chim-town-vivec_city', dict(steps()))
        self.assertNotIn('chim-town-vivec_arena', dict(steps()))
        self.assertNotIn('town-vivec_arena', dict(steps()))
        self.assertNotIn('town-vivec_arena', dict(steps('--extra-town', 'vivec_arena')))
        self.assertEqual({name for name in SHIPPED_STAGES if name.startswith('town-')}, set())

    def test_withdrawn_needs_a_reason(self):
        import json
        import shutil
        from town_config import runtime_towns, shipped_extra_towns
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / 'config'
            shutil.copytree(ROOT / 'config', config)
            original = json.loads((config / 'towns.json').read_text(encoding='utf-8'))
            ids = [row['id'] for row in original['towns']]
            for town, value in (('vivec_arena', ''), ('vivec_arena', '  '), ('vivec_arena', 1),
                                ('balmora', 'a reason')):
                data = json.loads(json.dumps(original))
                data['towns'][ids.index(town)]['withdrawn'] = value
                (config / 'towns.json').write_text(json.dumps(data), encoding='utf-8')
                with self.subTest(town=town, value=value):
                    with self.assertRaises(ValueError):
                        runtime_towns(tmp)
                    if town != 'balmora':
                        with self.assertRaises(ValueError):
                            shipped_extra_towns(tmp)


@env_guard.isolated  # build.main exports AMIWIND_* switches (TEST-ENV-LEAK-HULL-33)
class ShippedTowns(unittest.TestCase):
    """Towns the release ships are built by default (BUILD-EXTRA-TOWN-OPTIN-32).

    The Vivec Arena preview ships in v0.0.32 but was built only with the opt-in
    --extra-town vivec_arena, so a default build lacked 19 files of the payload.
    v0.0.33 withdraws the Arena; these tests run with it shipped again (arena_shipped).
    """

    def setUp(self):
        shipped = arena_shipped()
        shipped.start()
        self.addCleanup(shipped.stop)

    def test_the_town_table_ships_the_arena(self):
        from town_config import shipped_extra_towns
        self.assertEqual(shipped_extra_towns(), ['vivec_arena'])

    def test_default_build_imports_every_shipped_town(self):
        from build_parallel import stage_dependencies
        default = legacy_steps()
        names = [name for name, _ in default]
        self.assertEqual(names.index('town-vivec_arena'), names.index('balmora-interiors') + 1)
        command = dict(default)['town-vivec_arena']
        self.assertEqual(Path(command[1]).name, 'import_town.py')
        self.assertEqual(option(command, '--town'), 'vivec_arena')
        self.assertEqual(Path(option(command, '--out')), RUN / 'vivec_arena-work')
        self.assertEqual(stage_dependencies(default)['door-audio'], ('town-vivec_arena',))
        self.assertEqual(build.town_selection(build.parser().parse_args([]))['status'],
                         'vivec_arena (shipped by default)')

    def test_extra_town_of_a_shipped_town_is_a_no_op(self):
        self.assertEqual(legacy_steps('--extra-town', 'vivec_arena'), legacy_steps())

    def test_debug_opt_outs_remove_only_the_town(self):
        default = dict(legacy_steps())
        for extra in (('--no-extra-town', 'vivec_arena'), ('--only-core-towns',)):
            with self.subTest(option=extra[0]):
                debug = dict(legacy_steps(*extra))
                self.assertEqual(set(default) - set(debug), {'town-vivec_arena'})
                self.assertEqual(set(debug) - set(default), set())
                self.assertEqual(debug['image'], default['image'])
        selection = build.town_selection(build.parser().parse_args(['--only-core-towns']))
        self.assertEqual((selection['towns'], selection['left_out']), ([], ['vivec_arena']))
        self.assertIn('left out for debugging: vivec_arena (--only-core-towns)', selection['status'])

    def test_towns_not_shipped_stay_opt_in(self):
        names = [name for name, _ in legacy_steps('--extra-town', 'vivec_foreign')]
        start = names.index('balmora-interiors') + 1
        self.assertEqual(names[start:start + 2], ['town-vivec_arena', 'town-vivec_foreign'])
        self.assertNotIn('town-vivec_foreign', dict(legacy_steps()))
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            build.parser().parse_args(['--no-extra-town', 'vivec_foreign'])  # only shipped towns can be left out

    def test_contradictory_town_options_stop_the_build(self):
        for extra in (['--extra-town', 'vivec_arena', '--no-extra-town', 'vivec_arena'],
                      ['--only-core-towns', '--extra-town', 'vivec_foreign'],
                      ['--only-core-towns', '--no-extra-town', 'vivec_arena']):
            with self.subTest(extra=extra):
                with self.assertRaises(ValueError):
                    build.town_selection(build.parser().parse_args(extra))
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as stop:
                        build.main([*extra, '--host-plan'])
                self.assertEqual(stop.exception.code, 1)

    def test_asset_free_and_terrain_builds_import_no_town(self):
        for extra, status in ((['--dry-run'], 'asset-free'),
                              (['--stage', 'terrain'], 'not applicable (terrain stage)'),
                              (['--recover-image-from', '/old'], 'not part of the rc3 image recovery')):
            with self.subTest(extra=extra):
                selection = build.town_selection(build.parser().parse_args(extra))
                self.assertEqual((selection['towns'], selection['status']), ([], status))

    def test_receipt_and_summary_record_the_towns(self):
        args = build.parser().parse_args(['--dry-run'])
        args.font_options = {'synthetic': True}
        record = build.provenance(args, {})
        self.assertEqual(record['extra_towns'], [])
        self.assertEqual(record['extra_town_selection']['status'], 'asset-free')
        from build_summary import BuildSummary
        with tempfile.TemporaryDirectory() as tmp:
            summary = BuildSummary(Path(tmp), '0', 'test')
            summary.record_environment({'extra_town_selection': build.town_selection(build.parser().parse_args([]))})
            self.assertEqual(summary.environment['extra_towns'], 'vivec_arena (shipped by default)')

    def test_town_table_validates_shipped_since(self):
        import json
        import shutil
        from town_config import load_registry, runtime_towns, shipped_extra_towns
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / 'config'
            shutil.copytree(ROOT / 'config', config)
            original = json.loads((config / 'towns.json').read_text(encoding='utf-8'))
            ids = [row['id'] for row in original['towns']]
            blocked = next(i for i, row in enumerate(original['towns']) if row.get('blocked'))
            for index, value in ((ids.index('vivec_arena'), '0.0.32'), (ids.index('vivec_arena'), 32),
                                 (ids.index('balmora'), 'v0.0.32'), (blocked, 'v0.0.32')):
                data = json.loads(json.dumps(original))
                data['towns'][index]['shipped_since'] = value
                (config / 'towns.json').write_text(json.dumps(data), encoding='utf-8')
                with self.subTest(town=ids[index], value=value):
                    with self.assertRaises(ValueError):
                        runtime_towns(tmp)
                    with self.assertRaises(ValueError):
                        shipped_extra_towns(tmp) if index != ids.index('balmora') else shipped_since_of(data, index)
            data = json.loads(json.dumps(original))
            data['towns'][ids.index('vivec_foreign')]['shipped_since'] = 'v0.0.33'
            (config / 'towns.json').write_text(json.dumps(data), encoding='utf-8')
            self.assertEqual(shipped_extra_towns(tmp), ['vivec_arena', 'vivec_foreign'])
            self.assertEqual(len(load_registry(tmp)['towns']), len(ids))


def shipped_since_of(data, index):
    from town_config import shipped_since
    return shipped_since(data['towns'][index])


@env_guard.isolated  # build.main exports AMIWIND_* switches (TEST-ENV-LEAK-HULL-33)
class FloraModes(unittest.TestCase):
    def status(self, *extra):
        args = build.parser().parse_args(list(extra))
        return build.world_flora_status(args)

    def test_status_per_mode(self):
        self.assertEqual(self.status(), (True, 'enabled'))
        self.assertEqual(self.status('--tree-sprites'), (True, 'enabled'))
        self.assertEqual(self.status('--no-tree-sprites'), (False, 'disabled by --no-tree-sprites'))
        self.assertEqual(self.status('--dry-run'), (False, 'asset-free'))
        self.assertEqual(self.status('--stage', 'terrain'), (False, 'not applicable (terrain stage)'))
        self.assertFalse(self.status('--recover-image-from', '/old')[0])

    def test_terrain_and_dry_run_recipes_stay_flora_free(self):
        terrain = build.parser().parse_args(['--stage', 'terrain'])
        terrain.data_files = Path('/owned')
        self.assertEqual([name for name, _ in build.commands(terrain, {}, RUN)], ['setup', 'terrain'])
        dry = build.parser().parse_args(['--dry-run'])
        dry.sdk = Path('/sdk')
        self.assertEqual([name for name, _ in build.dry_run_commands(dry, RUN)], ['engine', 'dry-run-image'])

    def test_contradictory_flags_and_warnings(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as stop:
                build.main(['--tree-sprites', '--no-tree-sprites', '--host-plan'])
        self.assertEqual(stop.exception.code, 1)
        self.assertIn('WARNING: --no-tree-sprites is for debugging builds only', out.getvalue())

    def test_receipt_records_flora(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = build.parser().parse_args(['--dry-run'])
            args.font_options = {'synthetic': True}
            with patch.object(build, 'ROOT', Path(tmp)):
                self.assertEqual(build.provenance(args, {})['world_flora'],
                                 {'requested': False, 'status': 'asset-free', 'policy_sha256': None})
            args.dry_run = False
            args.data_files = Path(tmp)
            (Path(tmp) / 'config').mkdir()
            (Path(tmp) / 'config/world-flora.json').write_bytes((ROOT / 'config/world-flora.json').read_bytes())
            with patch.object(build, 'ROOT', Path(tmp)), patch.object(build, 'input_hashes', return_value={}):
                record = build.provenance(args, {})['world_flora']
            self.assertEqual((record['requested'], record['status']), (True, 'enabled'))
            self.assertEqual(record['policy_sha256'], build.sha256(ROOT / 'config/world-flora.json'))
        from build_summary import BuildSummary
        with tempfile.TemporaryDirectory() as tmp:
            summary = BuildSummary(Path(tmp), '0', 'test')
            summary.record_environment({'world_flora': record})
            self.assertEqual(summary.environment['world_flora'], 'enabled')


class FloraErrorNamesTheCause(unittest.TestCase):
    def test_missing_flora_sprites_name_world_flora(self):
        from sprite_heap import inspect_sprites
        entity = b'{"classname" "aw_flora" "aw_scale" "1" "model" "progs/aw_flora/f_0123456789abcdef.spr"}\n'
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, r'World flora was not built.*--no-tree-sprites') as caught:
                inspect_sprites(entity, Path(tmp), {})
        self.assertIn('progs/aw_flora/f_0123456789abcdef.spr', str(caught.exception))
        # Other missing sprites keep the general message.
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, 'Missing/unsafe sprite asset'):
                inspect_sprites(b'{"classname" "aw_static" "model" "progs/m001.spr"}\n', Path(tmp), {})


if __name__ == '__main__':
    unittest.main()
