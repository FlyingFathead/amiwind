#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Every plant, tree and creature the game's masters place, per land and region, against what a build carries
(FLORA-FAUNA-PARITY-SWEEP-76).

The rule (decided for the project, 19 November 2026, RELEASE-GATE-COMPLETENESS-LOST-67): what is in the game is built.
tools/release_completeness.py holds the spaces to it; this census holds the plants and creatures in them, and the
build refuses an image with a plant or creature gap that no entry of config/flora-fauna-census.json explains.

What counts (the rule this census states, read from the builder's own classifiers):

  flora  a placed reference whose record
         - has a model whose file name holds 'flora_' or 'scum_', of any record type (tools/flora_draw_census.py
           SUBJECT_TERMS: the original names its plant meshes flora_* in every master: trees, stumps, logs, grass,
           ferns, bushes, kelp, holly, the pickable plants; terrain_bc_scum_* are the green muck ponds they stand in), or
         - is a static or container the entity tracker files as a tree, plant, giant mushroom or harvest plant
           (tools/entity_tracker.py category, tools/world_flora.py flora_kind; tools/world_parity.py kind_of gives the
           kinds 'flora' and 'harvest plant'), or
         - is an organic container (CONT FLAG bit 0, the original's Organic flag: OpenMW components/esm3/loadcont.hpp
           Organic; the plants, fungi, egg sacks, shells and ore the player harvests), whatever its model;
         an editor marker is never counted (the original draws nothing of it).
  fauna  a placed reference of a creature record (CREA), dead bodies included, or of a levelled creature list (LEVC).

Every reference is judged by tools/world_parity.py (the same run, the same routes: a CHIM piece, a room placement, a
room bake, a map entity, the actor table, a harvest catalogue), then given one state here:

  placed     a route of the build carries it: drawn (a plant), or spawned when its place loads (a creature: a map row
             aw_npc or aw_corpse, or an actor table row whose base the engine can spawn);
  run time   a levelled creature point the build carries (a room's aw_levelled row, or an actor table row in a land the
             island's actor table serves) and the engine rolls when its cell loads, as the original does: a pass;
  deferred   the image's own record (image/chim-layer-stores.json, a land with a store of its own) lists it as
             deferred, or only the actor table carries it in such a land: no frame map row holds it
             (SOL-ACTORS-860-DEFERRED-76: the Solstheim levelled creatures). A deferred levelled point the actor table
             carries is stated per list: the player level from which the build's roll of its list gives a creature, or
             that its list gives nothing in this build (only actors the table has no base for);
  left out   no route, for a reason the build states: its master is not read, its room or cell is not in the build, the
             interior converter's rule or the rooms' fine dressing, an actor table row without a model, or the image's
             own record leaves it out;
  partly missing  a levelled point the build carries whose list loses a share of its roll: an entry naming an NPC or a
             creature record the build's actor table has no spawnable base for (ListLoss);
  missing    no route and no stated reason (world_parity names where it is lost: no table carries it, its model is not
             converted, its room has no actor row of it), or a levelled point whose list gives nothing in the build at
             every level where the original gives an actor.

Only placed and run time pass. config/flora-fauna-census.json "gaps" names each other one: a group (class, state, land,
an optional reason pattern and ids) with its register entry, its reason and the most references it may hold (a ratchet:
lowered as fixes land, never raised without its entry). verdict() names every reference no group covers and every group
past its count; the build fails its result on them, and on a census it could not make (tools/build.py
flora_fauna_count_step, FLORA_FAUNA_GUARD_EXIT; the stages passed and stay reusable, as with the size guard).
NOT CHECKED here: what the engine draws or spawns in play (a run-time cull, a level of detail, a model that draws
empty, a roll that the engine makes differently); the run request of the census names spots for that.

    python3 tools/flora_fauna_census.py --data-files DIR --run RUN [--parity-refs FILE] [--out FILE] [--md FILE]
                                        [--full FILE] [--config FILE]

--parity-refs: world_parity's judged references of RUN (a JSON list, as write_parity_refs writes them), else
tools/world_parity.py judges RUN here (every reference and the CHIM stores, frame by frame: on the v0.0.76-dev1 full
image about 1.2 GB resident with one worker, 85 s).
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

SCHEMA = 'amiwind-flora-fauna-census-1'
FILE_NAME = 'flora-fauna-census.json'
FULL_NAME = 'flora-fauna-census-full.json'
MD_NAME = 'flora-fauna-census.md'
CONFIG = ROOT / 'config' / 'flora-fauna-census.json'
LAYER_RECORD = 'image/chim-layer-stores.json'
PLANT_COUNT = 'flora-draw-census-full.json'      # tools/flora_draw_census.py FULL_NAME: the outdoor plants' routes

FLORA, FAUNA = 'flora', 'fauna'
CLASSES = (FLORA, FAUNA)
PLACED, RUN_TIME, DEFERRED, LEFT_OUT, PARTLY, MISSING = ('placed', 'run time', 'deferred', 'left out',
                                                         'partly missing', 'missing')
STATES = (PLACED, RUN_TIME, DEFERRED, LEFT_OUT, PARTLY, MISSING)
PASSING = frozenset((PLACED, RUN_TIME))
ACTOR_TABLE = 'image/boot/id1/maps/chim-actors.cca'            # tools/chim/actors.py FILE_NAME in the image's maps
LEVELS = (1, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100)      # the player levels a list is rolled at, with its own
MAX_DEPTH = 8                                                  # tools/chim/actors.py MAX_DEPTH (the engine's)
ALL_LEVELS = 1                                                 # LEVC DATA flag: from all levels at or below
FLORA_KINDS = frozenset(('flora', 'harvest plant'))           # tools/world_parity.py kind_of
FAUNA_KINDS = frozenset(('creature', 'levelled creature'))
SUBJECT_TERMS = ('flora_', 'scum_')                            # tools/flora_draw_census.py SUBJECT_TERMS
MARKER_STEMS = ('marker_', 'editormarker')                     # tools/flora_draw_census.py MARKER_STEMS
CONT_ORGANIC = 0x1
ENTITY, TABLE = 'map entity', 'actor table'                    # tools/world_parity.py route names
# the lands: a store of its own (tools/chim/layer_stores.py) by its name, else the island
# (the sea store, chimsea, spans every land's sea: no land of its own)
STORE_LAND = {'chimsol': 'Solstheim', 'chimmh': 'Mournhold', 'chimsea': None}
MASTER_LAND = {'morrowind.esm': 'Vvardenfell', 'tribunal.esm': 'Mournhold', 'bloodmoon.esm': 'Solstheim'}
LAND_ORDER = ('Solstheim', 'Mournhold', 'Vvardenfell')
# world_parity.missing_reason's classes that name a decision of the build (a stated reason): left out. Every other
# class only says where the reference is lost (no table carries it, its model is not converted, its room has no row of
# it): missing.
STATED = (re.compile(r'^its master is not read'), re.compile(r'^its room is not in'),
          re.compile(r'^its exterior cell lies outside the key grid'),
          re.compile(r'^nothing of its exterior cell is in the build'), re.compile(r'interior converter rule'),
          re.compile(r'fine dressing'), re.compile(r'cannot spawn \(no model\)'))
EXAMPLES = 6
REGISTER_ID = re.compile(r'^[A-Z0-9]+(?:-[A-Z0-9]+)*-\d+$')    # a register entry's id (docs/bugs), e.g. SOL-ACTORS-860-DEFERRED-76


# ---------------------------------------------------------------------------------------------------- the masters

def source_facts(raws):
    """What the census takes from the masters RAWS ([(master name, its own bytes)] in load order) besides
    world_parity's references: {'regions': {folded region id: (its name, the master that first defines it)},
    'cells': {(x, y): folded region id} of the exterior cells (a later master's region wins), 'rooms': {folded
    interior cell name: the master that first defines it}, 'organic': {folded id} of the organic containers,
    'actors': {folded id: 'NPC_' | 'CREA'}, 'lists': {folded levelled creature list id: (flags, chance none,
    [(entry id, level)])} (tools/chim/actors.py levelled_lists, a later master's list replacing the earlier)}."""
    from chim.actors import levelled_lists
    from mwad.esm import first, records, string, subrecords
    regions, cells, rooms, organic, actors, lists = {}, {}, {}, set(), {}, {}
    for master, raw in raws:
        master = master.casefold()
        lists.update(levelled_lists(raw))
        for tag, flags, payload in records(raw):
            if tag in ('NPC_', 'CREA'):
                fields = list(subrecords(payload))
                name = first(fields, 'NAME')
                if name and not flags & 0x20 and not any(k == 'DELE' for k, _ in fields):
                    actors[string(name, 'NAME', errors='replace').casefold()] = tag
                continue
            if tag not in ('REGN', 'CONT', 'CELL'):
                continue
            if tag == 'CELL':
                bits, grid, region, name = 0, None, '', ''
                for key, value in subrecords(payload):
                    if key == 'NAME':
                        name = string(value, 'NAME', errors='replace').casefold()
                    elif key == 'DATA' and len(value) == 12:
                        bits = struct.unpack_from('<I', value)[0]
                        grid = struct.unpack_from('<ii', value, 4)
                    elif key == 'RGNN':
                        region = string(value, 'RGNN', errors='replace').casefold()
                    elif key == 'FRMR':
                        break
                if bits & 0x01:
                    rooms.setdefault(name, master)
                elif grid is not None and (region or tuple(grid) not in cells):
                    cells[tuple(int(g) for g in grid)] = region
                continue
            fields = list(subrecords(payload))
            name = first(fields, 'NAME')
            if flags & 0x20 or not name or any(k == 'DELE' for k, _ in fields):
                continue
            ident = string(name, 'NAME', errors='replace').casefold()
            if tag == 'REGN':
                fnam = first(fields, 'FNAM')
                label = string(fnam, 'FNAM', errors='replace').strip() if fnam else ident
                regions[ident] = (label, regions[ident][1] if ident in regions else master)
            else:
                flag = first(fields, 'FLAG') or b''
                if len(flag) >= 4 and struct.unpack_from('<I', flag)[0] & CONT_ORGANIC:
                    organic.add(ident)
                else:
                    organic.discard(ident)
    return {'regions': regions, 'cells': cells, 'rooms': rooms, 'organic': organic, 'actors': actors, 'lists': lists}


def read_source_facts(data_files, masters=None):
    """(masters, source_facts) of the game masters in DATA_FILES (each read on its own, in load order)."""
    from container_census import present_masters
    from mwad.masters import _paths
    from mwad.paths import resolve_data_files
    data = resolve_data_files(Path(data_files))
    masters = tuple(masters) if masters else present_masters(data)
    return masters, source_facts([(name, path.read_bytes()) for name, path in _paths(data, masters)])


def stem(model):
    return (model or '').replace('\\', '/').rsplit('/', 1)[-1].casefold()


def class_of(p, organic):
    """FLORA, FAUNA or None for a world_parity reference P (the module text)."""
    if p.get('kind') in FAUNA_KINDS:
        return FAUNA
    s = stem(p.get('model'))
    if s.startswith(MARKER_STEMS):
        return None
    if p.get('kind') in FLORA_KINDS or any(t in s for t in SUBJECT_TERMS):
        return FLORA
    if p.get('tag') == 'CONT' and (p.get('id') or '').casefold() in organic:
        return FLORA
    return None


# ---------------------------------------------------------------------------------------------------- the run

def stable(number):
    """The stable reference id (tools/ref_identity.py) of a number as an image record writes it (the merged master's
    form or a stable id): tools/flora_draw_census.py stable."""
    from flora_draw_census import stable as fdc_stable
    return fdc_stable(number)


def layer_facts(run):
    """The image's own record of its lands with a store of their own (image/chim-layer-stores.json, tools/build_aga.py
    from tools/chim/layer_stores.py install): {'cells': {(x, y): store}, 'deferred': {stable id: (store, reason)},
    'left_out': {stable id: (store, reason)}, 'placed': {store: count}}; empty for an image without such a land."""
    out = {'cells': {}, 'deferred': {}, 'left_out': {}, 'placed': Counter(), 'read': False}
    path = Path(run) / LAYER_RECORD
    if not path.is_file():
        return out
    out['read'] = True
    for record in json.loads(path.read_text(encoding='utf-8')):
        store = record.get('store') or ''
        for m in record.get('maps') or ():
            cell = m.get('cell') or m.get('frame')
            if store in STORE_LAND and STORE_LAND[store] and isinstance(cell, list) and len(cell) == 2:
                out['cells'][(int(cell[0]), int(cell[1]))] = store
            actors = m.get('actors') or {}
            out['placed'][store] += int(actors.get('placed') or 0)
            for key in ('deferred', 'left_out'):
                for entry in actors.get(key) or ():
                    if isinstance(entry, dict) and entry.get('reference') is not None:
                        try:
                            ref = stable(entry['reference'])
                        except ValueError:
                            continue
                        out[key][ref] = (store, entry.get('reason') or entry.get('status') or key)
    return out


def spawnable_hashes(run):
    """{id hash} of the NPC and creature bases of RUN's actor table that the engine can spawn (a base with a model
    text: tools/chim/actors.py read_table; the hash is chim.actors.fnv of the record id), or None without a table. A
    levelled list's entry gives an actor in the build only when its id has such a base (build_table names an entry
    that is no creature and no list as nothing, 0xFFFF)."""
    path = Path(run) / ACTOR_TABLE
    if not path.is_file():
        return None
    from chim.actors import KINDS, read_table
    bases = read_table(path.read_bytes())[3]
    return {b['hash'] for b in bases if b['text'] and b['kind'] in (KINDS['NPC_'], KINDS['CREA'])}


class ListLoss:
    """The share of one roll of an original levelled creature list that gives an actor in the original and nothing in
    the build: an entry naming an NPC or a creature record (the original spawns it: OpenMW 0.51
    apps/openmw/mwclass/creaturelevlist.cpp, a list's pick is any actor record) whose id has no spawnable base in the
    build's actor table. The roll's rule is the engine's (tools/chim/actors.py levelled_distribution: chance none
    first; every entry at or below the level, or only the highest level's, by the list's flag; one picked uniformly;
    a list picked is rolled again, at most MAX_DEPTH deep)."""

    def __init__(self, lists, actors, spawnable):
        from chim.actors import fnv
        self.lists, self.actors, self.fnv = lists, actors, fnv
        self.spawnable = spawnable
        self.cache = {}

    def gives(self, entry):
        return self.spawnable is None or self.fnv(entry) in self.spawnable

    def share(self, lid, level, depth=0):
        flags, chance, entries = self.lists[lid]
        if flags & ALL_LEVELS:
            cands = [e for e, lv in entries if lv <= level]
        else:
            top = max((lv for _, lv in entries if lv <= level), default=None)
            cands = [e for e, lv in entries if lv == top]
        if not cands:
            return 0.0
        lost = 0.0
        for e in cands:
            if e in self.lists:
                if depth + 1 < MAX_DEPTH:
                    lost += self.share(e, level, depth + 1)
            elif e in self.actors and not self.gives(e):
                lost += 1.0
        return (100 - chance) / 100.0 * lost / len(cands)

    def gives_some(self, lid, level, depth=0):
        """The share of one roll of LID at LEVEL that gives an actor in the original."""
        flags, chance, entries = self.lists[lid]
        if flags & ALL_LEVELS:
            cands = [e for e, lv in entries if lv <= level]
        else:
            top = max((lv for _, lv in entries if lv <= level), default=None)
            cands = [e for e, lv in entries if lv == top]
        if not cands:
            return 0.0
        some = 0.0
        for e in cands:
            if e in self.lists:
                if depth + 1 < MAX_DEPTH:
                    some += self.gives_some(e, level, depth + 1)
            elif e in self.actors:
                some += 1.0
        return (100 - chance) / 100.0 * some / len(cands)

    def lost_entries(self, lid, depth=0, seen=None):
        """{entry id: its record tag} of every actor entry under LID the build's table gives nothing for."""
        seen = set() if seen is None else seen
        out = {}
        if lid in seen or depth >= MAX_DEPTH:
            return out
        seen.add(lid)
        for e, _ in self.lists[lid][2]:
            if e in self.lists:
                out.update(self.lost_entries(e, depth + 1, seen))
            elif e in self.actors and not self.gives(e):
                out[e] = self.actors[e]
        return out

    def levels(self, lid, depth=0, seen=None):
        """{player level} at which LID's roll can change: 1 and every entry level under it."""
        seen = set() if seen is None else seen
        out = {1}
        if lid in seen or depth >= MAX_DEPTH or lid not in self.lists:
            return out
        seen.add(lid)
        for e, lv in self.lists[lid][2]:
            out.add(lv)
            if e in self.lists:
                out |= self.levels(e, depth + 1, seen)
        return out

    def first_level(self, lid, build=True):
        """The lowest player level at which one roll of LID gives an actor (BUILD: in the build, an entry the build's
        actor table has a spawnable base for; else in the original), or None when it never does."""
        lid = (lid or '').casefold()
        if lid not in self.lists:
            return None
        for level in sorted(self.levels(lid)):
            if self.gives_some(lid, level) - (self.share(lid, level) if build else 0.0) > 1e-9:
                return level
        return None

    def __call__(self, lid):
        """None for a list the build gives in full, else {'worst': share, 'level', 'whole': True when that level's
        roll gives nothing the original gives, 'entries': {id: tag}}."""
        lid = (lid or '').casefold()
        if lid not in self.lists:
            return None
        if lid not in self.cache:
            worst, at, whole = 0.0, None, True
            for level in sorted(set(LEVELS) | self.levels(lid)):
                s, some = self.share(lid, level), self.gives_some(lid, level)
                whole = whole and (some <= 0 or s >= some - 1e-9)
                if s > worst + 1e-9:
                    worst, at = s, level
            self.cache[lid] = None if worst <= 0 else {
                'worst': round(worst, 4), 'level': at, 'whole': whole, 'entries': self.lost_entries(lid)}
        return self.cache[lid]


def plant_count(run):
    """{stable id: [routes]} of the run's plant count (tools/flora_draw_census.py, RUN/flora-draw-census-full.json: the
    outdoor plants, a CHIM piece counted only with a model that draws), or None without one."""
    path = Path(run) / PLANT_COUNT
    if not path.is_file():
        return None
    return {r['reference']: r.get('routes') or [] for r in json.loads(path.read_text(encoding='utf-8'))['placements']
            if not r.get('marker')}


# ---------------------------------------------------------------------------------------------------- the judgement

def stated(reason):
    return bool(reason) and any(p.search(reason) for p in STATED)


def place_of(p, facts, layers):
    """(land, region, store or None) of the reference P: an interior by the master that first defines its cell; a
    district the build presents as exterior cells is Mournhold's; an exterior cell by its region's master (a region
    first defined by Bloodmoon is Solstheim's), a cell without a region by its own land store's cell, else by the
    reference's master. The store is the land store (image/chim-layer-stores.json, frames kind, not the sea) that holds
    its cell."""
    master = (p.get('master') or '').casefold()
    if p.get('interior') and not p.get('presented'):
        owner = facts['rooms'].get((p.get('cell') or '').casefold(), master)
        return MASTER_LAND.get(owner, owner) + ' interiors', 'interiors', None
    grid = tuple(p.get('grid') or ()) or None
    store = layers['cells'].get(grid) if grid else None
    if p.get('presented'):
        return 'Mournhold', 'Mournhold districts', store
    region = facts['cells'].get(grid, '') if grid else ''
    label, owner = facts['regions'].get(region, (region, None))
    if owner:
        land = MASTER_LAND.get(owner, owner)
    elif store:
        land = STORE_LAND.get(store, store)
    else:
        land = MASTER_LAND.get(master, master)
    return land, label or 'no region', store


def lost_text(loss):
    tags = Counter(loss['entries'].values())
    return ('its levelled list gives %s the build\'s actor table has no base for (%s): %s of a roll at level %d' % (
        ' and '.join('%d %s%s' % (n, 'NPC' if t == 'NPC_' else 'creature', '' if n == 1 else 's')
                     for t, n in sorted(tags.items())),
        ', '.join(sorted(loss['entries'])[:4]) + (', ...' if len(loss['entries']) > 4 else ''),
        'all it gives' if loss['whole'] else '%.0f %%' % (100 * loss['worst']), loss['level']))


def deferred_text(lid, store, loss):
    """The reason of a levelled point the image's record defers (no frame map row of STORE holds it) and the actor
    table carries, per list LID: from which player level the build's roll of its list gives a creature, or that it gives
    nothing in this build (its list gives only actors the build's actor table has no base for)."""
    lid = (lid or '').casefold()
    first, original = loss.first_level(lid), loss.first_level(lid, build=False)
    lost = loss(lid)
    if first is None and original is not None:
        entries = sorted(loss.lost_entries(lid))
        return ('the frame maps of %s defer it; the actor table carries it, but its list %s gives nothing in this '
                'build: it gives only actors the actor table has no base for (%s)' % (
                    store, lid, ', '.join(entries[:4]) + (', ...' if len(entries) > 4 else '')))
    if first is None:
        return 'the frame maps of %s defer it; the actor table carries it; its list %s gives no actor in the original ' \
               'either' % (store, lid)
    return 'the frame maps of %s defer it; the actor table rolls its list %s at run time from player level %d%s%s' % (
        store, lid, first, '' if first == original else ' (the original from %d)' % original,
        '' if not lost else '; %.0f %% of its roll gives nothing (actors the actor table has no base for)'
        % (100 * lost['worst']))


def judge_one(p, cls, store, layers, loss=None):
    """(state, reason) of one reference P of class CLS (the module text). LOSS: ListLoss of the build, for a levelled
    point."""
    routes, ref = p.get('routes') or [], p['reference']
    reason = p.get('reason') or ''
    if cls == FAUNA:
        levelled = p.get('kind') == 'levelled creature'
        if ref in layers['left_out']:
            return LEFT_OUT, "the image's record leaves it out (%s): %s" % layers['left_out'][ref]
        if ref in layers['deferred']:
            if levelled and TABLE in routes and loss is not None:
                return DEFERRED, deferred_text(p.get('id'), layers['deferred'][ref][0], loss)
            return DEFERRED, "the image's record defers it (%s): %s" % layers['deferred'][ref]
        carried = ENTITY in routes or (routes and TABLE not in routes)
        if TABLE in routes and not carried and store:
            return DEFERRED, ('carried by the actor table only, in a land with a store of its own (%s): no frame '
                              "map row holds it and the image's record does not list it" % store)
        if carried or TABLE in routes:
            lost = loss(p.get('id')) if levelled and loss else None
            if lost:
                return (MISSING if lost['whole'] else PARTLY), lost_text(lost)
            return (RUN_TIME if levelled else PLACED), ''
    elif routes:
        return PLACED, ''
    if not reason:
        reason = 'no route of the build carries it'
    return (LEFT_OUT if stated(reason) else MISSING), reason


def judge(refs, facts, layers, plants=None, spawnable=None):
    """The census rows of world_parity's judged references REFS: every flora and fauna reference with its class, land,
    region, state and reason. PLANTS: plant_count(); an outdoor plant world_parity carries that the plant count draws by
    no route gets 'disagrees' (the plant count reads a CHIM piece only with a model that draws). SPAWNABLE:
    spawnable_hashes() of the build (None: every list entry counted as given); a levelled point whose list loses a
    share of its roll gets 'lost' (ListLoss), whatever its state."""
    rows = []
    loss = ListLoss(facts.get('lists') or {}, facts.get('actors') or {}, spawnable) if spawnable is not None else None
    for p in refs:
        cls = class_of(p, facts['organic'])
        if cls is None or p.get('state') == 'nothing to draw':
            continue
        land, region, store = place_of(p, facts, layers)
        state, reason = judge_one(p, cls, store, layers, loss)
        row = {'reference': p['reference'], 'master': p.get('master'), 'id': p.get('id'), 'tag': p.get('tag'),
               'kind': p.get('kind'), 'model': p.get('model'), 'class': cls, 'land': land, 'region': region,
               'cell': p.get('cell') or '', 'grid': p.get('grid'), 'interior': bool(p.get('interior')),
               'presented': bool(p.get('presented')), 'position': p.get('position'),
               'routes': list(p.get('routes') or ()), 'state': state}
        if reason:
            row['reason'] = reason
        if p.get('usable'):
            row['usable'] = list(p['usable'])
        if loss is not None and p.get('kind') == 'levelled creature':
            row['from_level'] = [loss.first_level(p.get('id')), loss.first_level(p.get('id'), build=False)]
            lost = loss(p.get('id'))
            if lost:
                row['lost'] = {'worst': lost['worst'], 'level': lost['level'], 'whole': lost['whole'],
                               'entries': sorted(lost['entries'])}
        if plants is not None and cls == FLORA and state == PLACED and p['reference'] in plants \
                and not plants[p['reference']]:
            # the plant count reads a CHIM piece only with a model that draws (tools/flora_draw_census.py _frame_refs)
            row['state'] = MISSING
            row['reason'] = row['disagrees'] = ('outdoor plant: no route of the plant count draws it (%s carries it, '
                                                'not with a model that draws)' % ', '.join(row['routes']))
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------------------------------- the config

def load_config(path=None):
    """config/flora-fauna-census.json: {'gaps': [{name, register, reason, class, state, lands, match, ids, most}]}.
    Every group names its register entry, its reason and its most; a pattern compiles."""
    config = json.loads(Path(path or CONFIG).read_text(encoding='utf-8'))
    names = set()
    for g in config.get('gaps', ()):
        for key in ('name', 'register', 'reason', 'class', 'state', 'most'):
            if g.get(key) in (None, ''):
                raise ValueError('A flora and fauna gap group names its %s: %s' % (key, g.get('name')))
        if not REGISTER_ID.match(g['register']):
            raise ValueError('A gap group names its register entry by its id (%s): %s' % (g['register'], g['name']))
        if not isinstance(g['most'], int) or g['most'] < 0:
            raise ValueError('A gap group holds a whole number of references at most: %s' % g['name'])
        if g['class'] not in CLASSES or g['state'] not in STATES or g['state'] in PASSING:
            raise ValueError('A gap group holds one class and one state that does not pass: %s' % g['name'])
        if g['name'] in names:
            raise ValueError('Two gap groups of one name: %s' % g['name'])
        names.add(g['name'])
        if g.get('match'):
            re.compile(g['match'])
    return config


def group_of(row, config):
    """The first gap group of CONFIG that covers the census row ROW, or None."""
    for g in config.get('gaps', ()):
        if g['class'] != row['class'] or g['state'] != row['state']:
            continue
        if g.get('lands') and row['land'] not in g['lands']:
            continue
        if g.get('match') and not re.search(g['match'], row.get('reason') or ''):
            continue
        if g.get('ids') and (row.get('id') or '') not in {i.casefold() for i in g['ids']}:
            continue
        return g
    return None


# ---------------------------------------------------------------------------------------------------- the counts

def _land_key(land):
    base = land.replace(' interiors', '')
    return (LAND_ORDER.index(base) if base in LAND_ORDER else len(LAND_ORDER), land.endswith(' interiors'), land)


def tally(rows, config=None, run=None, facts=None):
    """The record: per land and region the states of each class, the totals, the gaps (every reference that does not
    pass, ranked: its group or 'unexplained', class, state, reason) with their regions, cells, ids and examples."""
    config = config if config is not None else {'gaps': []}
    places, totals = {}, {c: Counter() for c in CLASSES}
    gaps, groups = {}, Counter()
    for r in rows:
        region = places.setdefault(r['land'], {}).setdefault(r['region'], {c: Counter() for c in CLASSES})
        region[r['class']][r['state']] += 1
        region[r['class']]['all'] += 1
        totals[r['class']][r['state']] += 1
        totals[r['class']]['all'] += 1
        if r['state'] in PASSING:
            continue
        g = group_of(r, config)
        name = g['name'] if g else None
        if g:
            groups[name] += 1
        key = (name or 'unexplained', r['class'], r['state'], r.get('reason') or '')
        e = gaps.setdefault(key, {'group': name, 'register': g['register'] if g else None, 'class': r['class'],
                                  'state': r['state'], 'reason': r.get('reason') or '', 'count': 0,
                                  'lands': Counter(), 'regions': Counter(), 'cells': Counter(), 'ids': Counter(),
                                  'kinds': Counter(), 'examples': []})
        e['count'] += 1
        e['lands'][r['land']] += 1
        e['regions']['%s / %s' % (r['land'], r['region'])] += 1
        e['cells'][cell_name(r)] += 1
        e['ids'][r['id']] += 1
        e['kinds'][r['kind']] += 1
        if len(e['examples']) < EXAMPLES:
            e['examples'].append({k: r.get(k) for k in ('reference', 'id', 'cell', 'grid', 'position')})
    ranked = sorted(gaps.values(), key=lambda e: (e['group'] is not None, -e['count'], e['class'], e['reason']))
    lists_lost = {}
    for r in rows:
        if r.get('lost'):
            e = lists_lost.setdefault((r['id'] or '').casefold(), dict(r['lost'], refs=0, states=Counter(),
                                                                      lands=Counter()))
            e['refs'] += 1
            e['states'][r['state']] += 1
            e['lands']['%s / %s' % (r['land'], r['region'])] += 1
    deferred = {}
    for r in rows:
        if r['state'] == DEFERRED and r.get('kind') == 'levelled creature':
            e = deferred.setdefault((r['id'] or '').casefold(), {
                'points': 0, 'from_level': (r.get('from_level') or [None, None])[0],
                'original_from_level': (r.get('from_level') or [None, None])[1],
                'lost': (r.get('lost') or {}).get('worst', 0.0), 'regions': Counter()})
            e['points'] += 1
            e['regions'][r['region']] += 1
    out = {'schema': SCHEMA,
           'lists_lost': {k: dict(v, states=dict(v['states']), lands=dict(v['lands'].most_common()))
                          for k, v in sorted(lists_lost.items(), key=lambda kv: (-kv[1]['refs'], kv[0]))},
           'deferred_lists': {k: dict(v, regions=dict(v['regions'].most_common()))
                              for k, v in sorted(deferred.items(), key=lambda kv: (-kv[1]['points'], kv[0]))},
           'lands': {land: {region: {c: dict(v[c]) for c in CLASSES} for region, v in sorted(regions.items())}
                     for land, regions in sorted(places.items(), key=lambda kv: _land_key(kv[0]))},
           'totals': {c: dict(v) for c, v in totals.items()},
           'gaps': [dict(e, lands=dict(e['lands'].most_common()), regions=dict(e['regions'].most_common()),
                         cells=dict(e['cells'].most_common(30)), ids=dict(e['ids'].most_common(30)),
                         kinds=dict(e['kinds'].most_common())) for e in ranked],
           'groups': {g['name']: {'count': groups.get(g['name'], 0), 'most': g['most'], 'register': g['register']}
                      for g in config.get('gaps', ())},
           'disagree': sum(1 for r in rows if r.get('disagrees')),
           'not_usable': sum(1 for r in rows if r.get('usable'))}
    if run is not None:
        out['run'] = dict(facts or {}, name=Path(run).name)
    return out


def cell_name(r):
    if r['interior'] and not r['presented']:
        return r['cell']
    grid = r.get('grid') or ()
    if len(grid) != 2:
        return r['cell'] or '?'
    return '%s (%d,%d)' % (r['cell'], grid[0], grid[1]) if r['cell'] else '%d,%d' % tuple(grid)


def verdict(t):
    """The problems of the record T: every reference no gap group covers (by class, state and reason), every group past
    its most. [] when the census holds."""
    out = []
    for e in t['gaps']:
        if e['group'] is None:
            out.append('%d %s references %s with no gap group of config/flora-fauna-census.json: %s (%s; first %s)' % (
                e['count'], e['class'], e['state'], e['reason'] or '-',
                ', '.join('%s %d' % kv for kv in list(e['regions'].items())[:4]),
                ', '.join(sorted(e['ids'])[:3])))
    for name, g in t['groups'].items():
        if g['count'] > g['most']:
            out.append('gap group %s holds %d references, past its most %d (%s): fix them or register the change'
                       % (name, g['count'], g['most'], g['register']))
    return out


def lines(t):
    """The terminal lines: one per land and region, the totals, then the gaps."""
    out = []
    for land, regions in t['lands'].items():
        for region, v in regions.items():
            out.append('%-22s %-26s %s' % (land, region, ' | '.join(
                '%s %s' % (c, ', '.join('%s %d' % (s, v[c][s]) for s in STATES if v[c].get(s)) or '-')
                for c in CLASSES)))
    for c in CLASSES:
        v = t['totals'][c]
        out.append('total %s: %d placed references: %s' % (c, v.get('all', 0), ', '.join(
            '%s %d' % (s, v[s]) for s in STATES if v.get(s))))
    for e in t['gaps']:
        out.append('  %6d %s %s [%s]: %s' % (e['count'], e['class'], e['state'],
                                            e['group'] and '%s, %s' % (e['group'], e['register']) or 'UNEXPLAINED',
                                            e['reason'] or '-'))
    if t.get('disagree'):
        out.append('  %d plants carried by world parity that the plant count draws by no route' % t['disagree'])
    return out


def markdown(t):
    out = ['# Flora and fauna census', '']
    run = t.get('run') or {}
    out.append('Build `%s`, counted with tools/flora_fauna_census.py (masters: %s).' % (
        run.get('name', '?'), ', '.join(run.get('masters') or ()) or '?'))
    out += ['', 'placed = drawn (a plant) or spawned when its place loads (a creature); run time = a levelled creature '
            'point the engine rolls when its cell loads, its list giving what the original gives; deferred = the image '
            'carries no run-time route for it in its land; left out = no route, for a reason the build states; partly '
            'missing = a levelled point whose list gives nothing for some of what the original gives; missing = no '
            'route and no stated reason, or a levelled point whose list gives nothing of what the original gives.', '']
    out += ['| land | region | flora | placed | left out | missing | fauna | placed | run time | deferred | left out '
            '| partly missing | missing |', '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for land, regions in t['lands'].items():
        for region, v in regions.items():
            f, a = v[FLORA], v[FAUNA]
            out.append('| %s | %s | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d |' % (
                land, region, f.get('all', 0), f.get(PLACED, 0), f.get(LEFT_OUT, 0), f.get(MISSING, 0),
                a.get('all', 0), a.get(PLACED, 0), a.get(RUN_TIME, 0), a.get(DEFERRED, 0), a.get(LEFT_OUT, 0),
                a.get(PARTLY, 0), a.get(MISSING, 0)))
    f, a = t['totals'][FLORA], t['totals'][FAUNA]
    out.append('| **all** | | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d |' % (
        f.get('all', 0), f.get(PLACED, 0), f.get(LEFT_OUT, 0), f.get(MISSING, 0), a.get('all', 0), a.get(PLACED, 0),
        a.get(RUN_TIME, 0), a.get(DEFERRED, 0), a.get(LEFT_OUT, 0), a.get(PARTLY, 0), a.get(MISSING, 0)))
    if t.get('deferred_lists'):
        out += ['', '## Deferred levelled points, by list', '',
                'The frame maps hold no row of these points; the actor table rolls their list at run time.', '',
                '| list | points | the build gives a creature from player level | the original from level | share '
                'of the roll that gives nothing |', '|---|---|---|---|---|']
        for lid, e in t['deferred_lists'].items():
            out.append('| %s | %d | %s | %s | %.0f %% |' % (
                lid, e['points'], e['from_level'] if e['from_level'] is not None else 'never (gives nothing)',
                e['original_from_level'] if e['original_from_level'] is not None else 'never', 100 * e['lost']))
    if t.get('lists_lost'):
        out += ['', '## Levelled lists that lose a share of their roll', '',
                '| list | placed points | states | worst share lost | at level | all it gives | entries the build '
                'gives nothing for |', '|---|---|---|---|---|---|---|']
        for lid, e in t['lists_lost'].items():
            out.append('| %s | %d | %s | %.0f %% | %d | %s | %s |' % (
                lid, e['refs'], ', '.join('%s %d' % kv for kv in sorted(e['states'].items())), 100 * e['worst'],
                e['level'], 'yes' if e['whole'] else 'no', ', '.join(e['entries'][:6]) +
                (', ...' if len(e['entries']) > 6 else '')))
    out += ['', '## The gaps', '']
    if not t['gaps']:
        out.append('None: every plant and creature of the masters is placed or rolled at run time.')
    for e in t['gaps']:
        out.append('### %d %s %s: %s' % (e['count'], e['class'], e['state'], e['reason'] or '-'))
        out.append('')
        out.append('%s. Regions: %s. Kinds: %s.' % (
            '%s (%s)' % (e['group'], e['register']) if e['group'] else 'No gap group explains it',
            ', '.join('%s %d' % kv for kv in list(e['regions'].items())[:8]),
            ', '.join('%s %d' % kv for kv in e['kinds'].items())))
        out.append('')
        for x in e['examples']:
            out.append('- %s: `%s` (reference %s)' % (x['cell'] or ('%s,%s' % tuple(x['grid'] or ('?', '?'))),
                                                     x['id'], x['reference']))
        out.append('')
    return '\n'.join(out) + '\n'


# ---------------------------------------------------------------------------------------------------- the steps

def census(refs, run, facts, masters=(), config=None, plants=None):
    """(record, rows) of world_parity's judged references REFS of RUN."""
    layers = layer_facts(run)
    spawnable = spawnable_hashes(run)
    rows = judge(refs, facts, layers, plants, spawnable)
    run_facts = {'masters': list(masters), 'layer_record': layers['read'], 'layer_cells': len(layers['cells']),
                 'layer_deferred': len(layers['deferred']), 'layer_left_out': len(layers['left_out']),
                 'layer_placed': dict(layers['placed']), 'plant_count': plants is not None,
                 'actor_table': spawnable is not None, 'spawnable_bases': len(spawnable or ())}
    return tally(rows, config if config is not None else load_config(), run, run_facts), rows


def write(record, rows, out, full=None, md=None):
    Path(out).write_text(json.dumps(record, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    if full:
        Path(full).write_text(json.dumps(dict(record, rows=rows)) + '\n', encoding='utf-8', newline='\n')
    if md:
        Path(md).write_text(markdown(record), encoding='utf-8', newline='\n')


def build_step(run, data_files, refs, log=print, config=None, source=None):
    """The builder's flora and fauna count after a passed full image (tools/build.py flora_fauna_count_step), from
    world_parity's judged references REFS of the same run (no second read of the run): RUN/flora-fauna-census.json,
    RUN/flora-fauna-census-full.json (every reference, private), RUN/flora-fauna-census.md, a line per land and region,
    and the verdict against config/flora-fauna-census.json. Returns the problems ([] holds), None when it could not
    count (said why; the builder fails the build result on it too: unmeasured is never a pass). SOURCE: (masters,
    source_facts) when read already (tests), else read from DATA_FILES."""
    started = time.monotonic()
    try:
        if not refs:
            log('Flora and fauna count: NOT MADE (the world parity count judged no references of this run)')
            return None
        masters, facts = source or read_source_facts(data_files)
        record, rows = census(refs, run, facts, masters, config=load_config(config), plants=plant_count(run))
        record['seconds'] = round(time.monotonic() - started, 1)
        run = Path(run)
        write(record, rows, run / FILE_NAME, run / FULL_NAME, run / MD_NAME)
        for line in lines(record):
            log('Flora and fauna count: ' + line)
        problems = verdict(record)
        for problem in problems:
            log('Flora and fauna count: GAP %s' % problem)
        log('Flora and fauna count: %s (%.0f s, %s)' % ('holds' if not problems else '%d unexplained gap(s)'
                                                         % len(problems), time.monotonic() - started, FILE_NAME))
        return problems
    except Exception as exc:     # noqa: BLE001 - a count that cannot be made is said; the builder fails its result
        log('Flora and fauna count: NOT MADE (%s: %s)' % (type(exc).__name__, exc))
        return None


def parity_refs(data_files, run, jobs=None, log=print):
    """world_parity's judged references of RUN (its world_refs, run_routes and judge, without the effect and light
    tables, which judge only reads for lights and emitters)."""
    import prepare_focus as pf
    import room_item_census as ric
    import world_parity as wp
    args = ric.image_step_args(run)
    places = pf.presented_places((args.get('--presented-receipt') or [None])[0],
                                 (args.get('--presented-cells') or [''])[0])
    _masters, refs, _water, _unresolved = wp.world_refs(data_files, places=places)
    log('  %d placed references read' % len(refs))
    data = wp.run_routes(run, jobs=jobs, log=lambda m: log('  ' + m))
    data['model_emitters'], data['model_textures'] = {}, set()
    wp.judge(refs, data)
    return refs


KEEP_FIELDS = ('reference', 'master', 'id', 'tag', 'kind', 'model', 'cell', 'grid', 'interior', 'presented', 'key',
               'position', 'routes', 'state', 'reason', 'usable')


def write_parity_refs(refs, path, organic=frozenset()):
    """Keep world_parity's judged references a census reads (the flora and fauna ones) in PATH (private: reference
    numbers and positions)."""
    kept = [{k: p.get(k) for k in KEEP_FIELDS} for p in refs if class_of(p, organic)]
    Path(path).write_text(json.dumps(kept) + '\n', encoding='utf-8', newline='\n')
    return len(kept)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('--data-files', required=True)
    p.add_argument('--run', required=True, type=Path)
    p.add_argument('--parity-refs', type=Path, help="world_parity's judged references of RUN (JSON), else judged here")
    p.add_argument('--keep-parity-refs', type=Path, help='write the judged flora and fauna references here')
    p.add_argument('--config', type=Path)
    p.add_argument('--jobs', type=int, default=None)
    p.add_argument('--out', type=Path, help='the record (default RUN/%s)' % FILE_NAME)
    p.add_argument('--full', type=Path, help='every reference with its state (private)')
    p.add_argument('--md', type=Path)
    a = p.parse_args(argv)
    started = time.monotonic()
    print('=== PHASE 1/3: the masters', flush=True)
    masters, facts = read_source_facts(a.data_files)
    print('%d regions, %d exterior cells, %d organic containers in %s (%.0f s)' % (
        len(facts['regions']), len(facts['cells']), len(facts['organic']), ', '.join(masters),
        time.monotonic() - started), flush=True)
    print('=== PHASE 2/3: the judged references', flush=True)
    if a.parity_refs:
        refs = json.loads(a.parity_refs.read_text(encoding='utf-8'))
    else:
        refs = parity_refs(a.data_files, a.run, a.jobs, log=lambda m: print(m, flush=True))
        if a.keep_parity_refs:
            print('%d kept in %s' % (write_parity_refs(refs, a.keep_parity_refs, facts['organic']),
                                      a.keep_parity_refs), flush=True)
    print('=== PHASE 3/3: the counts', flush=True)
    record, rows = census(refs, a.run, facts, masters, config=load_config(a.config), plants=plant_count(a.run))
    record['seconds'] = round(time.monotonic() - started, 1)
    write(record, rows, a.out or a.run / FILE_NAME, a.full, a.md)
    for line in lines(record):
        print(line, flush=True)
    problems = verdict(record)
    for problem in problems:
        print('[flora-fauna] ' + problem, flush=True)
    return 1 if problems else 0


if __name__ == '__main__':
    raise SystemExit(main())
