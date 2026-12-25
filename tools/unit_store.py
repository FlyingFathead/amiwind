# SPDX-License-Identifier: GPL-3.0-only
"""Every finished unit into the unit cache the moment it comes back (UNIT-STORED-AT-MAP-END-62).

A stage that bakes many independent units (the player view's bodies, say) keeps each unit in the checksummed unit
cache (tools/pass_cache.py UnitCache) so that a build that stops later starts again from the units still missing.
The player view stored its units only when its whole pool map had ended (one worker pool for the step since
BUILD-PLAYER-VIEW-UNDERUSED-48): a stage that stopped mid-map, or a container that was stopped, kept nothing of that
run, and every resume of the v0.0.62 release build baked every player body again (incident INC-20261108-V062BUILD).

run_each() hands each unit to the caller's KEEP the moment its worker returns it (build_parallel.completed_map), in
the parent, so KEEP stores it at once; a unit that fails is collected and named, never ends the map; the times of
every unit that came back go into the item cost history (build_costs) also when the map stops early.

LEGACY_SOURCES keeps a unit cache backwards compatible when its key changes form: a cache keyed on what its workers
run (pass_cache.source_digest of (module, function) entries) looks a missing unit up, once, under the whole-file key
its units were stored with before, but only while the code that makes the unit is exactly what it was then (the
bake-reach digest in the table), so a stored unit is never taken for code that changed. A hit is stored under the
current key (pass_cache.PassCache.load does that for every previous key).
"""
import re
import time

# (unit cache name, bake-reach sources digest) -> whole-file sources digests its units were stored under.
LEGACY_SOURCES = {
    # tools/prepare_player_view.py at 70115402 (the v0.0.62 release build): the player view keyed every unit on the
    # whole files prepare_player_view.py and player_inventory_pose.py; its bake code (bake_unit, bake_body and what
    # they run) has the bake-reach digest below.
    ('player-view', '1eeb4b9a9b78f2df602772279ca9a9d280b94bc7f116ca6c518dbbea6a2a78ae'):
        ('9d09ca9cba358b6505d72a56ef908b7913d7002a2703693fe106326711a70d75',),
    # tools/prepare_area.py and tools/chim_room_batches.py at fe90f8ed (the v0.0.62 release build, whose residents and
    # rooms the v0.0.62 release runs reused): the resident and room unit caches keyed every unit on the whole file, so
    # the v0.0.63 edits elsewhere in prepare_area.py re-keyed all of them (UNIT-KEY-WHOLE-FILE-63). Bake reaches:
    # resident-bake = build_resident + publish_resident, interior-room = build_room (prepare_area.py),
    # interior-room-chim = build_shell (chim_room_batches.py).
    ('resident-bake', '4318d4be491911a8a2867bb8873f23a052a1616df08f4151d7344705a13ec576'):
        ('9e0e915fef811882a5c341a96549762b7fb07ea768a876fa0f0c9411ce8d1786',),
    ('interior-room', '4a4ff8d268a2b8030c1bd8b294aa61c888f734bf66edbbb91e040b370a2c45a2'):
        ('9e0e915fef811882a5c341a96549762b7fb07ea768a876fa0f0c9411ce8d1786',),
    ('interior-room-chim', '02b87fd3252e52456b3e2688fcc2ce3172853ef735ae43d159ef43f1a9983d49'):
        ('115d5e69098e1c5ffd0cf15e11c4431f326b8767ea01d5f650b0885fa1604b0a',),
    # The voice and dialogue tables (tools/greeting_lut.py, tools/dialogue_lut.py image_step) keyed their one unit on
    # whole files, which counted the script compiler's game data and function table, so every v0.0.63 dev build
    # baked them again (BUILD-TABLE-UNITS-REBAKE-63). Their bake reaches (voice: build_master + sound_resolver;
    # dialogue: build_master) were the same at 1d5eda8 (v0.0.62), d2c6408 (v0.0.63-dev2), 6e68096 (dev3) and
    # e7c5fa5a (dev4) as now, apart from the hearing rule and the declaration reader moved unchanged into
    # mwscript/hearing.py and mwscript/lexer.py; the whole-file digests of those four trees follow, in that order.
    ('npc-voice-table', '60f51a53b786fbf51e951a08225b0b4076b0316eb1874a8c048ac0010c20fb20'):
        ('1a15a9d2fe67c7a26d1a4964d0aef607b353a5c54853f2d5dbee49d6cc23cacb',
         'ca0e34d0e6789ffbc9022a46df1c32d937f80b9d41a16e36363855d8cb24cfae',
         'c45e26df3692c2f1c2b91b070023481e754121a788bce552c6d4177655bea662'),
    ('dialogue-table', 'e189af83bf90d3879a820f1837ca40cef7a911c2f79830ec5b0402f63f095b27'):
        ('70a96892b66c2aad94773dbf2c16cc0b04a0e63016fd6de7845c3df4b3821007',
         '004a9ca21f8a211f5e514ed00c236ab97f722d3c35d49d32a8a9addc3fdf07cc',
         '2caa0d24bbe95f1c55921cabef06dd6a8f834c1e3a189790994138acc7a4cfc4',
         '5a291620b94d3f6ffeb02d87d2e689f3600a64ee7c1afd2d38900d221ac061cc'),
    # The world region caches (tools/prepare_world_flora.py, tools/prepare_world_scenery.py) keyed every region on the
    # whole file up to bf2743fa (v0.0.64-dev3); 3c6f31aa keyed them on convert_region without adding their old keys
    # here, so the v0.0.64-dev4 preflight counted all 1931 flora and 2064 scenery regions as baking again
    # (BUILD-REGION-KEY-NO-LEGACY-64). Between bf2743fa and the new key the only edits in their reach were the cache
    # opening lines themselves (prepare / unit_cache), never region code; the old keys are the bf2743fa whole-file
    # digests (key form 2).
    ('world-flora-region', '98a996e7dabfcf7a0fd7bb13c95a86ce3be84e255b4ecd47c835df560da4c1ac'):
        ('c136479e96095474c88c3d543f865973c03e44360bef129d0fe9318916381726',),
    ('world-scenery-region', '625ada31d5038e7277ae2c59babaabbb212bbe850924c5a2b8f0cd3111e4cb5b'):
        ('7aab23025ab2f7644101d1eeecec459efbf5f1a60c39a2049fdb6d8d4b46f302',),
    # resident-bake: its reach names the Toolkit's seam check page as a data file (the seam check's
    # text names it), so the Toolkit edit 62c4ae6b re-keyed all 2147 residents although no resident reads the page
    # (BUILD-RESIDENT-KEY-TOOLKIT-PAGE-64). Apart from that page the reach is the same as at bf2743fa (v0.0.64-dev3),
    # whose residents are stored under the key below.
    ('resident-bake', '965a70be8255f95d2ebb3b44676934cce9faa6163c6592ac17a697a07d4f6c8b'):
        ('4318d4be491911a8a2867bb8873f23a052a1616df08f4151d7344705a13ec576',),
    # BUILD-UNIT-KEYS-REACH-64, the v0.0.66 line at a7f0598c (v0.0.66-dev2) against the v0.0.66-dev1 build's units
    # (7130bd0, keyed with the readers as code: b9ab12d8 / be5ec199), compared unit by unit: the residents and the
    # NPC appearances differ only in code that cannot change them. skeletal_actor.skeletal_from_shapes takes
    # fit_skin in bake_args (default off; only creature_tables passes it, for Dagoth Ur's creature models, outside
    # these reaches) and fit_skin_rows that only that branch runs (209a12cf); npc_library's module text (its
    # docstring, for library_items, which runs beside the bake and outside the unit). The 2,147 residents and 423 NPC
    # appearances of the dev1 run are taken while the bake code is exactly this (the current digests below).
    ('resident-bake', '3e4dcd521a1106a53c95a5c8619cab4e94c60114dfd5212f0e48aeeb22fa8817'):
        ('b9ab12d8ca64b9696a4e3f0cb3dd2195d904dd4534b6a1036d4a58e8051d78a2',),
    ('npc-appearance', '19a1c39459d33af79040cf468b30b58f12c981d7daf1fba7d15738ad488474d7'):
        ('be5ec1996a1ce564bc728f7f6b0280d3494b15b69a0beda164cea535758928ca',),
    # interior-room-chim (build_shell) on the v0.0.66 line after the rooms the v0.0.66-dev2 room batches refused
    # (LAVA-POOL-NOT-LAVA-NAMED-66, ROOM-EFFECT-MODEL-NO-TRIANGLES-66): the new code differs from 796d8043's only where
    # that code refused the room, so no unit stored under the old key can differ. The pools come from
    # lava.room_pools_of, equal to pools_of wherever pools_of gives its pools (compared in all 59 interior cells of the
    # three masters that hold a molten object; it refused only the two hot-oil rooms); a molten pool's activator
    # leaves the statics, and select_geometry keeps no molten activator but the 20 hot-oil ones of those two rooms; an
    # effect model is left out only after the export refused the room. The 1,117 rooms of the dev2 run (stored under
    # the old key) are taken while the room code is exactly this.
    ('interior-room-chim', 'ba92267dd851229b02fac55fb0c394999fd48dc511f9920c463e07ba62750576'):
        ('b839f4c67012130a27a869342bfee3c5da56323876bbdd3d370618ca0341335e',),
    # creature-model (creature_library._unit) on the v0.0.66 line after 7585dc23, which reworded the reason text of
    # one row of the interior creature list (the Heart of Lorkhan's: who asked for it, no value a bake uses). The list
    # counts whole in the key; the bakes read a row only for its method and for whether it gives a reason and a source
    # (creature_residents.listed, method_of), never the text. Compared file by file, the key differs from 3988c6e4's
    # (v0.0.66-dev2) in that one file alone (BUILD-CREATURE-KEY-REASON-TEXT-66), so the 97 creature models of the dev2
    # run (stored under the old key) are taken while the bake code is exactly this.
    ('creature-model', '07fe655ad9b18d4bcf86b7c3d602e2b03fb6fad91c112f8b654796c317d2d6f3'):
        ('5826271f9a056d57c890c835c8281408b3933f05249c6f0892c3eae20cfe03fd',),
    # room-actor (room_actor_bake._fit_head, _fit_search, actor_grounding.finish) after the room record readers moved
    # unchanged from tools/chim/interior.py into tools/chim/room_records.py (BUILD-ROOM-ACTOR-REKEY-67). Compared unit by
    # unit in the container against 0d6f7ab7 (v0.0.67-dev2, key 45e60497) and 43c98a1f (the v0.0.67-dev3 line, key
    # d66c53fa, whose key moved for one new module line of interior.py and for config/chim-rooms.json, which a default
    # value there names and no fit reads): every unit both reaches has the same text but the two import lines that now
    # name chim.room_records; the moved readers have the same text; the units left out are interior.py's import-time
    # code and the writers it reached (the store writer, chim.format and chim.placed writers), which no fit runs. The
    # fits of 40 rooms of the dev2 image (247 placements) are byte-identical with the three trees. The 2,342 fits of
    # the dev2 run are taken while the fit code is exactly this.
    ('room-actor', 'b2af5feaea268a6f5d130b6bee116ab83c6f59ba41e6bbbc36d03034b7018b80'):
        ('45e60497f2e8bc21ba39c84d15239ba879cfe12a5f373fceff724ed612c9c803',
         'd66c53fad4295a46ab4c286da92c55ad93903123b28dfa467f5b6139e966c738'),
    # chim-area-source (import_town.collect) after BUILD-VISUAL-RECIPES-LAYER-ROWS-KEY-67: the key counted the visual
    # recipe table whole, so one changed cell row re-keyed every area. collect reads the table's rows only through
    # fixed_visibility_cells (the source-radius cells' fixed visibility state, written into the unit's receipt) and the
    # area's own row (in its settings), so the table now counts row by row in the unit's inputs (build_cache
    # ROW_CARRIED_TABLES). Compared file by file in the container, the reach is the same as at d47fca2 (v0.0.72-dev1,
    # key b2bd96cd) in every file but that table: the 2,496 areas of the dev1 run are taken while their receipt and
    # settings are unchanged, and an area whose rows changed is looked up under its new inputs and baked again.
    ('chim-area-source', '81fad0dc1fe5b0aa32002bf76e93b76820a2c7ae9ec03cd827aba07319a0c352'):
        ('b2bd96cdd639184920fdc345c508d50f128954490ca17864532e42a6abca5ac4',),
    # npc-appearance (npc_library.bake_standing), creature-model (creature_library._unit) and resident-bake
    # (prepare_area.build_resident + publish_resident) after the numbered actor reduction methods were merged
    # (10d0d5cbf, MESH-SEAM-METHOD-62) and their code left the method-1 unit keys (build_cache INPUT_CARRIED_CODE,
    # BUILD-ROOM-ACTOR-REKEY-67). Compared file by file in the container, the reach is the same as at 15f8132db
    # (v0.0.72-dev2) but in tools/skeletal_actor.py (skeletal_resident and creature_tables.model ask the model's method,
    # 'today' by default; skeletal_from_shapes takes the method and the hull bones from its bake arguments and runs
    # their code only for another method; its model writing moved unchanged into _skeletal_finish) and, for the
    # creatures, tools/creature_tables.py (the same question, and the method's facts copied into a unit's row only
    # when a method wrote them). With the same inputs and settings, the default bake wrote every file and record byte
    # for byte the same with both codes: the NPC appearances of fargoth, nedhelas and hlaalu guard_outside, the guar,
    # the cliff racer and the first two-legged creature mesh (both creature routes), and the residents jobasha (the
    # Vivec rooms) and caius cosades (the Balmora interiors). The 530 appearances, 96 creature models and 2,324
    # residents of the dev2 run are taken while the method-1 bake code is exactly this.
    ('npc-appearance', '32e5e542f191baef03fa068d8448983e554ed85f409925d3ac8fdb067f1c407a'):
        ('80ebb0dbdacfbb1cc0bfca2da47eb8040e633fe54396db347f5ea5918d20fff3',),
    ('creature-model', '22e857c53e9f41bdb54fc60c9a3486415f6568474c6ab87ec5e1f72c49e3a829'):
        ('ee3d2f8cbfaf4a2dc0a7db6c92a72bab0755574067a78ecf60781dd8c6c6a68d',),
    ('resident-bake', '941df4658e1efeeb2b8808616c598478dbf9f69c06ee161f25576dac615b02f7'):
        ('b5063ea5ee3d7616bb968c4c5273b4c6204f3bd6fec007dd84352d85c4520728',),
    # The v0.0.72-dev5 line (898668c10) against the v0.0.72-dev4 build's source (1d7ed40e4), every reach traced with
    # pass_cache.covered_lines in both trees and its files compared byte for byte (UNIT-REKEY-IMPORT-TIME-DEFS-72).
    # chim-area-source (import_town.collect): only the import-time code of tools/prepare_area.py (a new function,
    # room_creatures, that collect never calls) and of tools/build_parallel.py (a new pool map, growing_map, and the
    # stage planner's actor-methods waits, neither reached) moved. room-actor (room_actor_bake._fit_head, _fit_search,
    # actor_grounding.finish) and actor-ground (actor_grounding._fit_head, _fit_search, finish): the same import-time
    # code of tools/build_parallel.py (room-actor) and of tools/check_actor_ground.py (the image check's audit and its
    # new helpers _scan_owned, _owned and _measure_cost; none of the reached functions RestFrame, contact_samples,
    # entities, idle_poses, layout_of, model_frames, model_header_facts, named_model_frames or owner changed), and the
    # whole-file Vivec town settings config/vivec_city.json and config/vivec_telvanni.json, whose only change drops
    # their resident_exclusions rows (two residents now placed: new placements are new units; a fitted placement keeps
    # its own inputs, the room map and model by SHA-256). No function a unit runs changed, so the 2,496 areas, 2,594
    # room placements and 6 ground fits of the dev4 run are taken under their dev4 keys.
    ('chim-area-source', '3e3fc1bf0eefa9c5be31cd8fcd9c50725d6ae80c2e49fbaeac96ec1b57064241'):
        ('81fad0dc1fe5b0aa32002bf76e93b76820a2c7ae9ec03cd827aba07319a0c352',),
    ('room-actor', '91be524017fd60e878c820da6dd13f1a867105b9c77eed2deb9f2a58e8cc1eac'):
        ('31de66ba2da6ce2d47da8dba72b68eeeac694b26dfed16dcc474b95ccb69fddf',),
    ('actor-ground', '71f87c85c84d7aa8ac5b9f54b212401538f3c89d0a87b9359579e1d65ae8a99f'):
        ('3f8326a4f7e7b9f96b87b79ff7c0e737d3c2a193119b65590999eda6990638f9',),
    # The v0.0.73-dev6 line (4a7d77784, the head-inside-hair fix of npc_geometry._bake) against the v0.0.73-dev5 line
    # (5729e50d1, whose build source 492b540 differs from it only in docs and tools/release-files.json, in no reach
    # below). chim-area-source (import_town.collect), interior-room-chim (chim_room_batches.build_shell), interior-room
    # (prepare_area.build_room) and creature-model (creature_whole.unit) reach tools/npc_geometry.py but none of the
    # changed functions (_bake, _ray_hits, keep_head_inside_cover, surface_of). Compared in the container unit by unit
    # (build_cache.SourceIndex.unit_hashes of every reached unit, key form 2, in both trees): every reached unit of every
    # file has the same text but npc_geometry.py's import-time code, which holds the three new HEAD_COVER_TOL,
    # HEAD_COVER_FAR and HEAD_RAY_EPS constants, the new surface_of def line and the new default arguments of _ray_hits
    # (eps=0.0) and keep_head_inside_cover (head=None) (UNIT-REKEY-IMPORT-TIME-DEFS-72); the same reached units and data
    # files in both trees. No function a unit runs changed, so the 2,496 areas, 1,120 room shells, 197 rooms and the
    # creature_whole models of the dev5 run are taken under their dev5 keys.
    ('chim-area-source', 'a747e8dcba02f55351dca94629f0234c0b0707588a236f9c4e8fcc2064cccd05'):
        ('80a12bc81af273ad2cf7cf6c62ace10f09e0a8519f0b3d6923da68b0be2c88a8',),
    ('interior-room-chim', '50c78e66587ee77f5263082281562c3f2511395760cb74f06fff5d737b4a017c'):
        ('9c0a214e8a7774b16459ae5c39fa97efcc2e215e8127e8300d9dac9229cc598a',),
    ('interior-room', '41990501b888863c162a7c539952df72e0b8ceb4bf9f7001f07cfeb33fcc8721'):
        ('f24152746e0a101aa8821cc1b336c3aefe4f56b6dba9309feb5c4ca78d6ba01b',),
    ('creature-model', '9eb82f7a721ff22f41b0a9fb92938fe57b0978f295383ba2bd462b39b864bff6'):
        ('6c180be74ecc84f0fe550afcdd877e2c2dae864fc910169f8bee02af82d111b8',),
    # The v0.0.76-dev3 line (RESIDENT-BAKE-VIVEC-COST-59): npc_seams.simplify_body keeps each body reduction for the
    # rest of the process, as the NPC bake's rounds made the same reductions again and again, and that is the only
    # change in the reaches below. Of tools/npc_seams.py (build_cache.SourceIndex.unit_hashes, stage top format):
    # simplify_body 71f1c4ae -> fa0b9e71, the import-time code 3b5ed126 -> 0bac2131 (the hashlib and os imports and the
    # constants REDUCTIONS_KEPT, _REDUCED and _SETTING_PREFIX), and three new units, _REDUCED 334a11fa, _own_reducer
    # a3578065 and reduction_key 78c84a13 (tests/test_npc_seams.py pins this text); every other unit each reach covers
    # is the same on 39af4b348 (v0.0.76-dev3) and here (pass_cache.covered_lines of each reach in both trees differ by
    # those three units only). A kept reduction is mold_shell.quadric_simplify's own output for the same points, faces,
    # quota, locked vertices, module constants and AMIWIND_* settings, handed out as a copy and only while mold_shell's
    # own reducer runs. Compared unit by unit with the same inputs and the v0.0.76-dev2 build's settings, 39af4b348
    # against this line, every file and record was byte for byte the same (the counts beside each row; the table, unit
    # by unit with a SHA-256 over its outputs, is the message of the commit that added these rows: git log -S <a key
    # below> tools/unit_store.py). Each row's older keys are 39af4b348's own key and the older key forms it looks its
    # units up under (pass_cache.previous_digests there, the v0.0.76-dev2 build's keys among them), so this line finds
    # every unit 39af4b348 finds.
    # creature-model: 9 units compared (three guars, the whole cliff racer, two bipedal creatures, a corpse and two
    #   more), 9 byte for byte the same, 0 different; no unit calls simplify_body
    ('creature-model', '94989108828f0a22b7561947c36408806f627f6177146c69704245506a36c439'):
        ('3cee1882f0cfb684d048297cd64a2c0adef51921ef138a98bbb516459b9c14fe',
         '5ee18c2e0cb7f489688f6b729bca2312bd5074084b5670a7af9173aaa44c1509',
         'e015e720e46b6dfe2d344c71c684bd9495627f6e60a5a6ddabf5e17a4b8ee88d',
         'bbd6d809abeabacd530672f454be84cec0869069675815b5a2e2ac6ebaa23a03',
         '6fd2732ca29b2c494cb4d5530f87217c5f804e1e71b2fd817b857a2431a3d60d'),
    # npc-appearance: 12 units compared (one takes the dev1 body rules), 12 byte for byte the same, 0 different
    #   (reached: dev1 rules 1, seam fallback 6, previous head reducer 2)
    ('npc-appearance', 'd50e7d948957f8f61da404e6c0ef5dc7df7ac7ccf0c10f18e9665df5e08cf2c8'):
        ('0373c0f6c19a679a0b585bc67396f9546e3010d470eb90ff76b481bc2c08d88d',
         '0c7aa8108c4b54fbbc921d220ac6e2f04914f0f1ab90e2c5ef6900b405dc94ea',
         '03291373eb87c1a19f2e8d9e68bf134adffe4c8d6da4c63c1c3cf87562e66624',
         'f16201a9337e8348ac87cae596f2bec404f2b8f4be7e37cc0cd9f81473ff63e9',
         '78d37de85fbe5f25a2fbab30f31f5fb382c2069d61d9d1ae98580455602aa68e'),
    # npc-scene-actor: 10 units compared (the scene's two actors among them; no unit of the v0.0.76-dev2 build takes the
    #   dev1 body rules in this cache), 10 byte for byte the same, 0 different (reached: seam fallback 9, previous head
    #   reducer 1)
    ('npc-scene-actor', '6d6782a69429e659ab33ec2630d751559197394a8ea3481759f65baba627988e'):
        ('f270af47400cf1f200890f8991435b1c5a7ace25b108ebbceadaa8ff1cbf5856',
         '66596129a3635b1e233277cbd689ba4bee460bd7f10480b73cd19acb7648a445',
         'aca7236471bc545900abb1aa180a1af1a569c45e446b2f78aa76e75def6a6c16',
         '535e59fc24375c920849d338b2495f9f6262a60e56c1bdf809281b855da52190',
         'd62acd31efc7b37c2ba54f3b9a33fbce73fcd0e1590689f1240961bb6c842407'),
    # resident-bake: 54 units compared (every resident of the Vivec and Balmora towns; the fallbacks counted in their
    #   bake logs), 54 byte for byte the same, 0 different (reached: dev1 rules 9, seam fallback 31, plain shares 5,
    #   previous head reducer 10)
    ('resident-bake', 'b9dfc21985b72ba40303e77e463a6c1036b3c97c3911bdf479dfce2d55e3b558'):
        ('20e0249463c764ba258c33a0e209f09cc31dd0763e98da5ab73acae72ecb1927',
         'd88277a2127ea4658bae2dc05f2e0a8a7f33f8925573d73c22788f7c3ca80881',
         '699c4bd697405b013d4b0cf6f47fc9471a0f45bf85d64fe9bdc21c8fc1d8c1d5',
         'bd0d3e0d8869fc65e111dda284578e91cde37a8c0aa355a754413d0dff90e4f3',
         'f03dbaa9f39c08d1937ac73afde15c9f457c834baed0ef34b6c32dd1416e1e43',
         'b31fe106d276657ac8a6e5ba924b4861c832d43246bbf5168bda068fc67050d3',
         '89f543042a35820b59748206e0c2c71bfe4c32faa3ae6a76e3014757b1652538'),
    # arena-fighter: 10 units compared (the four Arena fighters among them; no unit of the v0.0.76-dev2 build takes the
    #   dev1 body rules in this cache), 10 byte for byte the same, 0 different (reached: seam fallback 7)
    ('arena-fighter', 'c8ca8abc04e939243ed3e4762ec32ef3f69fc8bfa1abb9444599ce74de32cf79'):
        ('22818b6ca8fdf64a23226118d31d33bdd24f82c6c61813a38dcdcfe41aa106f3',
         '3ebbdf99cd0476b04dd33d93e24b80b5f4a58ee0eb01de6447dd9c630ace031a',
         '4d9ef7b269cd3ad26de7cd415e79eb8dfb97bf218ccee8eb81aef0b586386606',
         '74f8a540598ef7f2d98fa5005347375edbce83fc812e311f7010011e6bb35e95',
         '7e5c386090ccb674ca667a90ba1dc7ee59d2791bc7982e8070dfd208c93797de'),
    # guard-torch-skip: 66 units compared (the 60 tries of the six guards and the six guards' results), 66 byte for byte
    #   the same, 0 different (reached: dev1 rules 38, seam fallback 18, plain shares 38, previous head reducer 1)
    ('guard-torch-skip', 'd6e28388b1e8103d5ccfb834f8fffa28a444d75c2d7bd3c3e1a6e54b40013bf2'):
        ('3a805d00e3d96563e0aa3f4e628862b11b8a9403f60bbff1b77929d2fc5f5ff2',
         '8149b172e335fe85b2d313bf371964fedc587bd5611fb27d79d1b3b1cb54460d',
         '7c908a018f61e8b414355aa5694cd853d83a39cf885cc5422a380d6a1cda57e9',
         '14bbdbcf1fc49779e3b5ffd14a31b2489786bf5a9c3e5eb7ac48facd5281f446',
         'b1ec2f71518c41d4a22f5b35c7059450b2eb152f959b9d9fb422cddb98127ac6'),
}

# AMIWIND_* settings that say where a stage does its work, never what a unit is made of: left out of a unit key
# (as pass_cache.environment leaves out the run's scratch folder). AMIWIND_RESIDENT_WORK (prepare_area
# resident_work_folder) picks the folder the residents are baked in.
WORK_PLACE_SETTINGS = ('AMIWIND_RESIDENT_WORK',)
# (The list of unit caches still keyed on whole files lives in tests/test_unit_store.py, not here: file names written
# in this module would count as files its users' code reads, and so as part of their keys.)


# Settings a unit's code can only hold, never read (BUILD-UNIT-KEYS-REACH-64). The AMIWIND_* names in a unit key were
# every name its reach holds as text, and a module's top-level constants (MODEL_HULL_VARIABLE, the model hull
# setting's name) are import-time code of every function of that module: every NPC, creature and player-body bake that
# imports mesh_geometry_env keyed the model hull setting, which only the collision code reads, so the v0.0.64-dev5 change of
# its default (chain -> auto) would have baked them all again. A name now counts only when the reached code names it:
# the setting text itself outside such a constant, or the constant's name. Units stored under the older form are
# looked up under it (the full set, with an unread setting at each value in SETTING_VALUES or unset).
# (The names are put together when this module runs: a setting name written in this module, even as two joined
# literals, would count as a setting every user of the unit caches reads, and a bare prefix as every setting.)
SETTING_PREFIX = ''.join(('AMIWIND', chr(95)))
SETTING_VALUES = {SETTING_PREFIX + 'MODEL' + chr(95) + 'HULL': ('auto', 'chain', 'routed', 'balanced', 'compiled')}
SETTING_TEXT = re.compile(re.escape(SETTING_PREFIX) + r'[A-Z0-9_]+')



# Decorators that only wrap a function (they run nothing of its body on import and register it nowhere): such a
# function is import-time code in a unit reach (build_cache '<top>'), but its body runs only when something calls it.
WRAPPING_DECORATORS = frozenset({'contextmanager', 'contextlib.contextmanager', 'staticmethod', 'property',
                                 'lru_cache', 'functools.lru_cache', 'cache', 'functools.cache'})


def _code_only(source, tree):
    """SOURCE with its comments and docstrings blanked (same positions; a docstring becomes 0): text that names a
    setting or a constant there reads nothing."""
    import ast
    import io
    import tokenize
    lines = source.splitlines(keepends=True)

    def blank(start, end, keep=''):
        (row, col), (end_row, end_col) = start, end
        for number in range(row, end_row + 1):
            line = lines[number - 1]
            first = col if number == row else 0
            last = end_col if number == end_row else len(line.rstrip('\r\n'))
            filler = (keep + ' ' * (last - first))[:last - first] if number == row else ' ' * (last - first)
            lines[number - 1] = line[:first] + filler + line[last:]
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)):
                blank((first.lineno, first.col_offset), (first.end_lineno, first.end_col_offset), '0')
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.COMMENT:
                blank(token.start, token.end)
    except (tokenize.TokenError, SyntaxError):
        pass
    return lines


def unread_settings(names, entries, root=None):
    """The settings of NAMES the code of ENTRIES [(path, function or None for the whole script)] never reads: not
    among the names its reach holds at all, or held only as a top-level `CONSTANT = <setting name>` whose CONSTANT no
    reached code names (a reached function or table, a wrapped function once named, every other top-level statement;
    comments and docstrings left out), with the setting written nowhere else in that code. A module the reach reads
    whole (all its units) counts every line. Empty when the reach is uncertain (every name counts)."""
    import ast
    from pathlib import Path
    from build_cache import ENV_ANY, SourceIndex, STAGE_TOP_FORMAT
    root = Path(root) if root else Path(__file__).resolve().parents[1]
    index = SourceIndex(root, top_format=STAGE_TOP_FORMAT)
    try:
        keyed = [(Path(path).resolve().relative_to(root.resolve()).as_posix(), function) for path, function in entries]
    except ValueError:
        return set()
    python, _, uncertain, held_names, units = index.keyed_coverage(keyed)
    if uncertain or ENV_ANY in held_names:
        return set()
    pieces, holders, lazy = [], {}, []
    for path in sorted(python):
        try:
            source = (root / path).read_text(encoding='utf-8')
            tree = ast.parse(source)
        except (OSError, UnicodeDecodeError, SyntaxError):
            return set()
        lines = _code_only(source, tree)
        reached = set(units.get(path) or ())
        whole = not reached or set(index._module_symbols(path)['units']) <= reached
        for statement in tree.body:
            first = min([statement.lineno] + [d.lineno for d in getattr(statement, 'decorator_list', ())])
            text = ''.join(lines[first - 1:statement.end_lineno])
            if (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                    and isinstance(statement.targets[0], ast.Name) and isinstance(statement.value, ast.Constant)
                    and isinstance(statement.value.value, str) and SETTING_TEXT.fullmatch(statement.value.value)):
                holders.setdefault(statement.value.value, []).append(statement.targets[0].id)
                continue
            if whole:
                pieces.append(text)
            elif isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                decorators = [ast.unparse(d.func if isinstance(d, ast.Call) else d) for d in statement.decorator_list]
                if not decorators:
                    if statement.name in reached:
                        pieces.append(text)
                elif all(name in WRAPPING_DECORATORS for name in decorators):
                    lazy.append((statement.name, text))
                else:
                    pieces.append(text)          # a decorator that runs code on import: counts
            elif (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                  and isinstance(statement.targets[0], ast.Name)
                  and isinstance(statement.value, (ast.Dict, ast.List, ast.Tuple, ast.Set))):
                if statement.targets[0].id in reached or not _literal(statement.value):
                    pieces.append(text)          # a literal table counts when reached (build_cache lazy_tables)
            else:
                pieces.append(text)              # imports, classes, statements: import-time code
    everything = '\n'.join(pieces)
    # a function whose decorator only wraps it runs when called: its body counts once reached code names it
    waiting = list(lazy)
    while waiting:
        named = [row for row in waiting if re.search(r'\b%s\b' % re.escape(row[0]), everything)]
        if not named:
            break
        everything += '\n' + '\n'.join(text for _, text in named)
        waiting = [row for row in waiting if row not in named]
    unread = {setting for setting in names if setting not in held_names}
    for setting in set(names) & set(held_names):
        constants = holders.get(setting)
        if not constants or setting in everything:
            continue
        if any(re.search(r'\b%s\b' % re.escape(constant), everything) for constant in constants):
            continue
        unread.add(setting)
    return unread


def _literal(node):
    import ast
    try:
        ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return False
    return True



def keyed_environment(environment, entries, root=None):
    """(the settings of ENVIRONMENT a unit key counts, [older environments to look stored units up under]) for the code
    of ENTRIES (unread_settings). No unread setting: (ENVIRONMENT, [])."""
    unread = unread_settings(set(environment), entries, root) if entries else set()
    if not unread:
        return environment, []
    keyed = {name: value for name, value in environment.items() if name not in unread}
    # the full set as the older form keyed it; then each unread setting at another value, or not yet named (a setting
    # new in the code: absent from the older keys); then every unread setting that is unset left out at once
    # (each also with every unread unset setting left out: one setting changed while others are new)
    unset = {key: value for key, value in environment.items() if not (key in unread and value is None)}
    older = []
    for base in (dict(environment), unset):
        variants = [base]
        for name in sorted(unread):
            variants += [dict(base, **{name: value}) for value in SETTING_VALUES.get(name, ()) + (None,)]
            variants.append({key: value for key, value in base.items() if key != name})
        older += [variant for variant in variants if variant not in older]
    return keyed, older


def legacy_sources(name, sources):
    """The older whole-file keys under which units of cache NAME with the bake-reach digest SOURCES were stored."""
    return tuple(LEGACY_SOURCES.get((name, sources), ()))


def bake_keyed_cache(name, options, sources, previous, files, covered=(), neutral=(), entries=None):
    """The unit cache NAME keyed on SOURCES (the digest of what its workers run), or None when the cache is off.
    OPTIONS as UnitCache.open makes them: the caller's options with the AMIWIND_* settings that FILES read, less the
    NEUTRAL ones (WORK_PLACE_SETTINGS) and, given ENTRIES (the (path, function) SOURCES digests), less the settings
    that code never reads (keyed_environment; stored units are looked up under the full set too); PREVIOUS: older key
    forms (pass_cache.previous_digests) with the LEGACY_SOURCES keys added."""
    import pass_cache
    root = pass_cache.folder()
    if root is None:
        return None
    environment = pass_cache.environment(*files)
    for setting in neutral:
        environment.pop(setting, None)
    keyed, older = keyed_environment(environment, entries) if entries else (environment, [])
    return pass_cache.UnitCache(name, dict(options, environment=keyed), sources, root,
                                previous=tuple(previous) + legacy_sources(name, sources), covered=covered,
                                previous_options=[dict(options, environment=value) for value in older])


class Failed:
    """A unit's error, returned by timed() instead of raised (picklable: the message only)."""

    def __init__(self, message):
        self.message = message


def timed(work):
    """Pool worker: WORK (index, function, task) -> (index, seconds, function(task) or Failed)."""
    index, function, task = work
    began = time.monotonic()
    try:
        result = function(task)
    except Exception as error:   # collected: run_each names every failed unit after keeping the rest
        result = Failed('%s: %s' % (type(error).__name__, error))
    return index, round(time.monotonic() - began, 3), result


def timed_raising(call, work):
    """Pool worker: WORK (index, task) -> (index, seconds, call(task)); an error is raised as call raised it (the CHIM
    units: chim.units.run_units stores every unit that came back before it, then the map ends with that error)."""
    index, task = work
    began = time.monotonic()
    value = call(task)
    return index, round(time.monotonic() - began, 3), value


def completed_units(call, items, jobs):
    """(index, seconds, call(task)) for ITEMS [(index, task)] as each comes back from the worker pool
    (build_parallel.completed_map); the first error ends the map, after every unit handed back before it."""
    from functools import partial
    from build_parallel import completed_map
    return completed_map(partial(timed_raising, call), items, jobs)


def progress_line(label, done, total, name, seconds, failed=False):
    """'LABEL [done/total] NAME 41m12s' ('... FAILED 41m12s'): one short line per unit as it comes back, so the log
    always says how far a stage is (the maintainer asked for an X of Y next to every step, concise)."""
    minutes, rest = divmod(int(round(seconds)), 60)
    took = '%dm%02ds' % (minutes, rest) if minutes else '%ds' % rest
    return '%s [%d/%d] %s %s%s' % (label, done, total, name, 'FAILED ' if failed else '', took)


def stored(cache, inputs, row, contents):
    """Store a unit (UnitCache.store_files) and read its entry back: True when the record and every file are there
    with their SHA-256 (UNIT-CACHE-STORE-ERRORS-SILENT-63: a store never raises, so a folder the build cannot write,
    made by another user, lost every unit without a word). The read-back looks at the files only: it is no lookup, so
    it counts no hit and records no reuse."""
    import hashlib
    import json
    from pass_cache import input_digest
    cache.store_files(inputs, row, contents)
    meta, _ = cache._paths(input_digest(inputs))
    try:
        record = json.loads(meta.read_text(encoding='utf-8'))
        files = record['row']['files']
        if record.get('input_sha256') != input_digest(inputs) or set(files) != set(contents):
            return False
        return all(hashlib.sha256(cache._blob(digest).read_bytes()).hexdigest() == digest ==
                   hashlib.sha256(contents[name]).hexdigest() for name, digest in files.items())
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


def unwritable_folders(root, user=None):
    """The folders of the unit and pass cache ROOT (each cache's folder and its two-letter and files folders) this
    process cannot write: a build run as the build user stops on them in its first minute instead of losing every
    unit it makes (UNIT-CACHE-STORE-ERRORS-SILENT-63: a seed run as root left a cache folder the builds could not
    write). Missing folders are fine (made when first needed)."""
    import os
    from pathlib import Path
    root = Path(root)
    if not root.is_dir():
        return []
    out = [] if os.access(root, os.W_OK | os.X_OK) else [str(root)]
    for cache in sorted(p for p in root.iterdir() if p.is_dir()):
        folders = [cache] + [p for p in cache.iterdir() if p.is_dir()]
        folders += [p for p in (cache / 'files').iterdir() if p.is_dir()] if (cache / 'files').is_dir() else []
        out += [str(p) for p in folders if not os.access(p, os.W_OK | os.X_OK)]
    return out


def run_each(costs, function, items, names, jobs, keep, fallback=None, label=None, already=0, log=print):
    """Run FUNCTION(task) for ITEMS [(index, task)] on the worker pool, longest first by the cost history COSTS (or
    FALLBACK(name) seconds), and call KEEP(index, result) for each unit the moment it is back. NAMES: one stable name
    per item. LABEL: print '[done/total]' for every unit as it comes back, ALREADY units counted done before (taken
    from the unit cache). Returns ['name: error'] of the units that failed (empty when all passed).
    A KEEP that returns False (its store was not found again, stored()) gets a loud line at once; when the map has
    ended, the count ('K stores FAILED') is printed and the stage fails (UNIT-CACHE-STORE-ERRORS-SILENT-63)."""
    from build_costs import estimator, load, record
    from build_parallel import completed_map
    names = [str(n) for n in names]
    if len(names) != len(items):
        raise ValueError('run_each needs one name per item')
    total = already + len(items)
    if label:
        log('%s [%d/%d] cached, %d to make' % (label, already, total, len(items)), flush=True)
    by_index = {index: name for (index, _), name in zip(items, names)}
    estimate = estimator(costs, names, fallback)
    # NEW WORK FIRST (NEW-WORK-FIRST-66): ITEMS are the units with no cache hit; those with no recorded time (new
    # content) go out before the ones with one, each group longest first, so a failure in new work shows in minutes
    # and the stage still collects every unit's failure. Order only: every unit runs FUNCTION(task) once.
    timed_before = set(load(costs))
    new_first = 0.0 if estimate is None else 1e12
    cost = None if estimate is None else (
        lambda work: estimate(by_index[work[0]]) + (0.0 if by_index[work[0]] in timed_before else new_first))
    if label and estimate is not None:
        log('%s: %d new units without a recorded time go first' % (
            label, sum(1 for name in names if name not in timed_before)), flush=True)
    seconds, failed, lost = {}, [], []
    try:
        for index, took, result in completed_map(timed, [(index, function, task) for index, task in items], jobs,
                                                 cost=cost):
            seconds[index] = took
            if label:
                log(progress_line(label, already + len(seconds), total, by_index[index], took,
                                  isinstance(result, Failed)), flush=True)
            if isinstance(result, Failed):
                failed.append('%s: %s' % (by_index[index], result.message))
                continue
            if keep(index, result) is False:
                lost.append(by_index[index])
                log('!! %s: STORE FAILED: %s is not in the unit cache after it was stored (is the cache folder '
                    'writable by this user?)' % (label or costs, by_index[index]), flush=True)
    finally:
        record(costs, [by_index[index] for index in seconds], [seconds[index] for index in seconds])
    if lost:
        log('!! %s: %d stores FAILED (%s)' % (label or costs, len(lost), ', '.join(lost[:8])), flush=True)
        raise RuntimeError('%s: %d stores FAILED: the unit cache did not keep %s; every unit made here would be made '
                           'again by the next build (UNIT-CACHE-STORE-ERRORS-SILENT-63)'
                           % (label or costs, len(lost), ', '.join(lost[:8])))
    return failed
