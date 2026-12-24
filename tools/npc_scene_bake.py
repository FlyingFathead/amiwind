# SPDX-License-Identifier: GPL-3.0-only
"""The idle actor models of the npcs stage (tools/prepare_npcs.py): one work unit per actor.

The stage baked its two actors one after the other in one process, about 160 s each on one core, on the build's
critical path (setup, terrain, scenery, scene, bsp, npcs, hands, interior, intro, census). It also baked them again
whenever the scene it copies changed, although a model depends only on the actor's appearance, the palette, the game
data, the root rule and the bake code: in the v0.0.76-dev2 build the stage ran 325 s because the BSP stage's outputs
had changed, and made both models byte for byte as the build before it had (BUILD-UNIT-KEYS-BY-INPUT-BYTES-76).

Now each actor is a unit on the stage's worker pool (unit_store.run_each), and each unit is kept in the unit cache
(tools/pass_cache.py UnitCache, WORKSPACE/cache/image-passes/npc-scene-actor) by the SHA-256 of what its bake reads:
the appearance as the stage resolved it, the palette's bytes, the root rule and the number of idle frames (its inputs),
the game data (the build's input lock and the selected layers), the code bake_actor runs and the settings that code
reads (the cache's options and sources). The scene's other bytes key nothing here, so a changed scene with the same
palette takes both models from the cache, and a changed palette byte bakes both again. Scheduling and storing code
(bake_all, unit_cache) is outside the key: an edit there keeps every stored model.
"""
import hashlib
from pathlib import Path

UNIT_CACHE = 'npc-scene-actor'
UNIT_COSTS = 'npc-scene-actor'
UNIT_FALLBACK_SECONDS = 160.0      # one actor bake on one core (the v0.0.76-dev2 build: 325 s for both)
FORMAT = 'npc-scene-actor-1'       # what a unit's row and files are; a new form keys every unit again
IDLE_FRAMES = 8                    # the idle cycle (tools/actor_frames.py: 8 frames for the residents and this stage)
MODEL_FILE = 'model.mdl'


def bake_actor(task):
    """Pool worker: TASK (data folder, appearance, palette bytes) -> the actor's idle model and its numbers, made as
    the stage's serial loop made them: {'model': the .mdl bytes, 'frames', 'vertices', 'triangles', 'bounds'}."""
    from mwad.audit import BSA
    from npc_geometry import Assets, Skeleton, animated_mdl, assemble, bake
    data, appearance, palette = task
    data = Path(data)
    assets = Assets(data, BSA(data / 'Morrowind.bsa'))
    skeleton = Skeleton(assets)
    times, _ = skeleton.idle_times(IDLE_FRAMES)
    shapes, materials, textures = assemble(assets, appearance, skeleton, times)
    frames, faces, uv, skin = bake(shapes, materials, textures, palette)
    return {'model': animated_mdl(frames, faces, uv, skin), 'frames': len(frames), 'vertices': frames.shape[1],
            'triangles': len(faces), 'bounds': [frames.min((0, 1)).tolist(), frames.max((0, 1)).tolist()]}


def unit_inputs(identifier, appearance, palette):
    """What one actor's model depends on besides the game data, the code and its settings (the cache's options and
    sources)."""
    from npc_geometry import get_root_rule
    return {'format': FORMAT, 'entry': {'name': identifier}, 'appearance': appearance,
            'palette_sha256': hashlib.sha256(palette).hexdigest(), 'root_rule': get_root_rule(),
            'idle_frames': IDLE_FRAMES}


def pack(result):
    """(row, {name: bytes}) of a bake's result for the unit cache, or None when the row does not survive a JSON round
    trip unchanged (then the unit is not stored)."""
    from pass_cache import json_exact
    row = {key: value for key, value in result.items() if key != 'model'}
    return (row, {MODEL_FILE: result['model']}) if json_exact(row) else None


def unpack(row, files):
    """The result pack() stored."""
    return dict(row, model=files[MODEL_FILE])


def unit_cache():
    """The stage's unit cache, or None: the cache is off, or no input lock names the game data by SHA-256 (the inputs
    are then not known exactly)."""
    import pass_cache
    game = pass_cache.game_data_digest()
    if game is None:
        return None
    import unit_store
    entry = ((__file__, 'bake_actor'),)
    # the key code written out, as ENTRY lists it, so the build's reuse check reads it (reuse_all.unit_cache_openers:
    # a cache whose key code it cannot read stops its stage whenever the stage rebuilds)
    return unit_store.bake_keyed_cache(UNIT_CACHE, {'game_data': game},
                                       pass_cache.source_digest((__file__, 'bake_actor')),
                                       pass_cache.previous_digests(*entry), (__file__,),
                                       pass_cache.covered_lines(*entry), entries=entry)


def bake_all(data, actors, palette, jobs=None, cache=None, bake=bake_actor, log=print):
    """The models of ACTORS [(identifier, appearance)] in input order: a unit stored for the same inputs comes from
    CACHE (default: unit_cache()) byte for byte, unless --rebuild-unit npc-scene-actor:IDENTIFIER names it; the rest
    run BAKE on the worker pool (at most JOBS workers, the stage's live share under the scheduler), each stored the
    moment it is back. Every failed unit is named after the others are kept."""
    from pass_cache import forced
    import unit_store
    from build_jobs import resolve_jobs
    if cache is None:
        cache = unit_cache()
    results = [None] * len(actors)
    todo = []
    for index, (identifier, appearance) in enumerate(actors):
        if cache is not None and not forced(UNIT_CACHE, identifier):
            found = cache.load_unit(unit_inputs(identifier, appearance, palette))
            if found is not None:
                try:
                    results[index] = unpack(*found)
                    continue
                except (KeyError, TypeError):
                    pass
        todo.append(index)
    if todo:
        workers = max(1, min(resolve_jobs(jobs), len(todo)))

        def keep(index, result):
            results[index] = result
            packed = pack(result) if cache is not None else None
            if packed is None:
                return None
            identifier, appearance = actors[index]
            return unit_store.stored(cache, unit_inputs(identifier, appearance, palette), *packed)
        failed = unit_store.run_each(UNIT_COSTS, bake, [(index, (str(data), actors[index][1], palette))
                                                        for index in todo],
                                     [actors[index][0] for index in todo], workers, keep,
                                     fallback=lambda name: UNIT_FALLBACK_SECONDS, label='NPC scene actors',
                                     already=len(actors) - len(todo), log=log)
        if failed:
            raise ValueError('; '.join(failed) + ' (%d of %d actors failed; the %d finished ones are kept in the unit '
                             'cache)' % (len(failed), len(todo), len(todo) - len(failed)))
    log('NPC scene actors: %d of %d from the unit cache, %d baked' % (len(actors) - len(todo), len(actors), len(todo)),
        flush=True)
    return results
