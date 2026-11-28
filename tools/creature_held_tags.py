# SPDX-License-Identifier: GPL-3.0-only
"""The item tags of the armed creatures: the bones their weapon and shield hang on (CREATURE-COMBAT-WEAPON-54).

A creature whose record has the "weapon and shield" flag fights with the weapon and wears the shield its inventory
gives, as a person does, and the original draws them in its hands (rule from OpenMW
apps/openmw/mwrender/creatureanimation.cpp, CreatureWeaponAnimation: the items of the creature's inventory on its
weapon and shield bones; read, not copied). The engine draws an actor's held items on the two bones its model's tag
names (engine/aga/src/aw_items.c); which items is the actor's own record's (the actor table, tools/mwscript/actors.py:
ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69). People have a tag; no creature model had one, so no creature held anything.

One creature model serves every record of its mesh, and those records carry different weapons (the skeleton's mesh:
23 records, 12 weapons), so the tag written here names NO item: only the frames, the two bones and the model's scale.

Written beside the creature bake, outside its units, as the NPC library writes the people's tags
(tools/npc_library.py library_items): no model and no table is baked again for it. A creature on the shared humanoid
table has that table's bones, the weapon and shield bones among them (tools/creature_tables.py appended_table). A
creature on a table of its own keeps the weapon and shield bones its own skeleton has (creature_tables.own_table, the
rieklings' and Barilzar's, CREATURE-OWN-TABLE-NO-ITEM-BONES-69); its library record names their places in the table
('item_bones'), and its tag names those. A bone the skeleton lacks is named -1 (no item drawn there); a table with
neither gets no tag and is listed.
"""
from pathlib import Path

WEAPON_AND_SHIELD = 4           # CREA FLAG: fights with the weapon and shield of its inventory
MODEL_SCALE = (0.25, 0.25, 0.25)    # a creature model's scale (tools/creature_tables.py: Morrowind to engine units)


def flagged_meshes(planned, meshes):
    """{mesh: [record ids with the weapon and shield flag]} of MESHES ({mesh: [ids]}), by the plan's bases: the ids
    MESHES names (the records the game places, lists or a script places) and every other living record of the bases on
    the same mesh, so a mesh's model gets its tag whichever of its records comes into play. Before, only the planned
    ids counted: the one flagged record of r/goblin03.nif (goblin_officeruni, placed nowhere) is not among them, and
    that model had no tag. A dead record is drawn with its mesh's corpse model, not this one."""
    every = {}
    for ident, base in planned['bases'].items():
        if base.get('mesh') in meshes and not base.get('dead'):
            every.setdefault(base['mesh'], set()).add(ident)
    out = {}
    for mesh, ids in sorted(meshes.items()):
        armed = sorted(i for i in set(ids) | every.get(mesh, set())
                       if planned['bases'][i]['flags'] & WEAPON_AND_SHIELD)
        if armed:
            out[mesh] = armed
    return out


def tag_text(frames, bone_names):
    """The tag of a creature model of FRAMES table frames on a table whose bones are BONE_NAMES: no item, the weapon
    and shield bones, the creature model's scale."""
    import skeletal_actor
    return skeletal_actor.skeletal_tag(frames, {}, bone_names, MODEL_SCALE)


def own_bone_names(item_bones):
    """The bone names tag_text reads, from a table of the creature's own: ITEM_BONES {bone: index among the table's
    bones} (the library record's 'item_bones'); the other places are no item bone."""
    at = {int(i): b for b, i in item_bones.items()}
    return [at.get(i) for i in range(max(at) + 1)] if at else []


def write(data, planned, meshes, models, out_id1, humanoid_bones=None):
    """Write <model>.tag beside the skeletal model of every mesh of MESHES that a flagged record uses: on the shared
    humanoid table with that table's weapon and shield bones, on a table of its own with the item bones its record
    names. MODELS: the creature library's records ({mesh: record}); HUMANOID_BONES: the shared table's bone names (None:
    read from the game data when the first appended tag needs them). Returns ({mesh: {'tag', 'frames', 'bones',
    'records', 'table'}}, {mesh: why it has none})."""
    import actor_frames
    import creature_tables
    out_id1 = Path(out_id1)
    written, left = {}, {}
    for mesh, armed in flagged_meshes(planned, meshes).items():
        record = models.get(mesh)
        if not record:
            left[mesh] = 'no model in the library'
            continue
        if record.get('method') != 'skeletal' or not record.get('table'):
            left[mesh] = 'not a skeletal model (%s)' % record.get('method')
            continue
        model = out_id1 / record['model']
        try:
            creature_tables.from_appended((out_id1 / record['table']).read_bytes())
            appended = True
        except ValueError:
            appended = False
        own = {b: int(i) for b, i in (record.get('item_bones') or {}).items() if b in creature_tables.ITEM_BONES}
        if not appended and not own:
            left[mesh] = 'a table of its own without the weapon and shield bones'
            continue
        frames = actor_frames.skeletal_frames(model.read_bytes())
        if not frames:
            left[mesh] = 'its model names no table frames'
            continue
        if appended:
            if humanoid_bones is None:
                import creature_library
                humanoid_bones = creature_tables.humanoid_table(creature_library.layered_assets(data))[1]['bone_names']
            missing = [b for b in ('weapon bone', 'shield bone') if b not in humanoid_bones]
            if missing:
                raise ValueError('The shared humanoid table has no %s' % ' and no '.join(missing))
            names = humanoid_bones
        else:
            names = own_bone_names(own)
        text = tag_text(frames, names)
        model.with_suffix('.tag').write_text(text, encoding='ascii', newline='\n')
        written[mesh] = {'tag': record['model'][:-4] + '.tag', 'frames': frames,
                         'bones': [names.index(b) if b in names else -1 for b in ('weapon bone', 'shield bone')],
                         'records': armed, 'table': 'appended' if appended else 'own'}
    return written, left
