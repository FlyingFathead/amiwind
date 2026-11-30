#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The player's body assembled from parts by equipment slot (docs/THIRD_PERSON.md "The assembled body";
PLAYER-GEAR-VISUAL-59).

The original builds a character's body from BODY part records per slot: the race's skin parts, the chosen head and
hair, and over them the parts of the clothing and armour worn, by priority (mwad.npc.outfit is the builder's rule,
read from OpenMW npcanimation.cpp's part priorities; nothing copied). The baked player body (prepare_player_view.py)
is one whole model per race and sex in the starting clothes; it stays selectable (aw_player_body_parts 0).

Here every part mesh becomes ONE model in the shared model table (engine rule ONE SHARED MODEL DATABASE: one model
per mesh, never per instance): a skeletal model (skeletal_actor's type 2: one rest frame plus the AWSB block) at the
unit actor scale on the shared humanoid table (progs/humanoid.awsk, beast races progs/humanoid_kna.awsk), so every
part, skinned (cuirass, shirt, gauntlet) or rigid (helmet, boot), is posed by the same bones at the same table frame;
the engine scales the whole body by the race's weight and height. The engine assembles the body from the recipe
table when the equipment changes and draws each part as an entity of the player's pose.

  id1/progs/parts/<2>/<10>.mdl   one skeletal model per (part mesh, slot, skeleton), unit scale, cropped skin (12
                                 hex of its key; 256 folders, FFS-DIRECTORY-HASH-32)
  id1/view/parts_<s><f>.txt      the player's groups on the table frames (npc_anim.table_groups; s = h human, k
                                 beast; f = m male, f female): the same group names as the baked body's layout
  id1/view/parts.txt             AWPP1, the recipe table (format in recipe_text below)
  id1/progs/humanoid*.awsk       the tables the parts name (the same bytes the resident stage writes)

Each part is a unit of the image unit cache ('player-parts'), keyed by the SHA-256 of its inputs; a build with the
same inputs takes it byte for byte. A part's triangles are capped by its slot (SLOT_CAP), so the whole body in the
starting clothes stays near the baked body's cost.
"""
import hashlib
import json
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

RECIPE_FORMAT = 'AWPP1'
RECIPE_PATH = 'view/parts.txt'
PARTS_DIR = 'progs/parts/'
UNIT_CACHE = 'player-parts'
SKELETONS = {'meshes/base_anim.nif': 'h', 'meshes/base_animkna.nif': 'k'}
TABLES = {'h': 'progs/humanoid.awsk', 'k': 'progs/humanoid_kna.awsk'}
# Triangles per part by slot (mwad.npc.PART_NAMES): head 0, hair 1, neck 2, chest 3, groin 4/5, hands 6/7, wrists
# 8/9, shield 10, forearms 11/12, upper arms 13/14, feet 15/16, ankles 17/18, knees 19/20, upper legs 21/22,
# clavicles 23/24, tail 26. The starting clothes on a man come to about 520 (the baked body: 357 on 1,071 vertices).
SLOT_CAP = {0: 96, 1: 48, 2: 16, 3: 72, 4: 32, 5: 32, 6: 32, 7: 32, 8: 12, 9: 12, 10: 64, 11: 20, 12: 20, 13: 24,
            14: 24, 15: 24, 16: 24, 17: 12, 18: 12, 19: 16, 20: 16, 21: 32, 22: 32, 23: 20, 24: 20, 26: 32}
# Item ranks (mwad.npc.outfit): clothing robe 24, skirt 8, other clothing 2; armour 3. A higher rank wins a slot.
ROBE, SKIRT, SHOES = 4, 7, 3          # CLOT types
SHIELD, BOOTS = 8, 5                  # ARMO types
ROBE_COVERS = (3, 4, 5, 11, 12, 13, 14, 19, 20, 21, 22)
SKIRT_COVERS = (4, 21, 22)
HELMET = 0
# The player's groups (prepare_player_view's body: the 'move' profile, block, jump, land and the hand-to-hand ready
# sections), so the assembled body plays what the baked one plays.
PROFILE = 'move'
SWIM_GROUPS = ('swimidle', 'swim')


def part_dict(slot, body_id, mesh):
    """One part as mwad.npc.outfit writes it."""
    from mwad.npc import PART_NAMES
    return {'slot': slot, 'attach': 'Head' if slot == 1 else PART_NAMES[slot], 'filter': PART_NAMES[slot],
            'id': body_id, 'mesh': mesh}


def part_path(skeleton, part):
    """The part model's game path from 12 hex of (skeleton, slot, mesh): progs/parts/<2 hex>/<10 hex>.mdl, 31
    characters, file names of 14 (FFS 30); the first two hex name one of 256 folders, so no folder holds more than a
    few dozen parts (FFS-DIRECTORY-HASH-32: 72 hash chains a directory block)."""
    key = '%s|%d|%s' % (skeleton, part['slot'], part['mesh'].casefold().replace('\\', '/'))
    h = hashlib.sha256(key.encode('utf-8')).hexdigest()[:12]
    return PARTS_DIR + h[:2] + '/' + h[2:] + '.mdl'


def part_hex(path):
    """The 12 hex a recipe names a part by (part_path's)."""
    rest = path[len(PARTS_DIR):-4]
    return rest[:2] + rest[3:]


def race_rows(kinds):
    """Per playable race and sex: skeleton, weight, height and the skin part per slot (mwad.npc.outfit's rule: the
    sex's own part, else the male one), the heads and hairs (record order, the first the default)."""
    from mwad.npc import BODY_SLOTS, first, text, unpack
    from prepare_player_view import playable_races
    rows = []
    for race in playable_races(kinds):
        raw = first(kinds['RACE'][race], 'RADT')
        height, fheight, weight, fweight, flags = unpack('<4fI', raw, 'RACE RADT', max(len(raw) - 20, 0))
        skeleton = 'meshes/base_animkna.nif' if flags & 2 else 'meshes/base_anim.nif'
        for female in (False, True):
            skin, rank, heads, hairs = {}, {}, [], []
            for identifier, body in sorted(kinds['BODY'].items()):
                bydt = first(body, 'BYDT')
                if len(bydt) != 4:
                    continue
                part, vampire, bflags, kind = bydt
                if kind or vampire or identifier.endswith('.1st') or text(body, 'FNAM').casefold() != race:
                    continue
                # a part flagged not playable (BYDT flags 2) is no race's own: Bloodmoon's WerewolfHead and
                # WerewolfHair name the Argonian race and were listed as an Argonian man's head and hair (OpenMW 0.51
                # mwrender/npcanimation.cpp getBodyParts leaves BPF_NotPlayable out; prepare_hands.appearance_parts too)
                if bflags & 2:
                    continue
                own = bool(bflags & 1) == female
                if part == 0 and own:
                    heads.append(identifier)
                elif part == 1 and own:
                    hairs.append(identifier)
                if bflags & 1 and not female:
                    continue
                r = 1 if own else .5
                for slot in BODY_SLOTS.get(part, ()):
                    if r >= rank.get(slot, 0):
                        skin[slot], rank[slot] = identifier, r
            rows.append({'race': race, 'female': female, 'skeleton': skeleton,
                         'weight': fweight if female else weight, 'height': fheight if female else height,
                         'skin': skin, 'heads': heads, 'hairs': hairs})
    return rows


def item_rows(kinds):
    """Every clothing and armour piece with body parts (shields are held items, drawn on the shield bone): its rank,
    and per slot its male and female BODY id (None: the slot is covered and shows nothing, e.g. a helmet's hair),
    with the original's implied cover of robes and skirts (mwad.npc.outfit)."""
    from mwad.npc import PART_NAMES, first, string, unpack
    out = []
    for kind in ('CLOT', 'ARMO'):
        for identifier, fields in sorted(kinds[kind].items()):
            typ = unpack('<i', first(fields, 'CTDT' if kind == 'CLOT' else 'AODT'), kind + ' type data')[0]
            if kind == 'ARMO' and typ == SHIELD:
                continue
            rank = (24 if typ == ROBE else 8 if typ == SKIRT else 2) if kind == 'CLOT' else 3
            slot, groups = None, {}
            for tag, data in fields:
                if tag == 'INDX':
                    if len(data) != 1 or data[0] >= len(PART_NAMES):
                        slot = None
                        continue
                    slot = data[0]
                    groups[slot] = [None, None]
                elif tag == 'BNAM' and slot is not None:
                    groups[slot][0] = string(data).casefold() or None
                elif tag == 'CNAM' and slot is not None and string(data):
                    groups[slot][1] = string(data).casefold()
            if kind == 'ARMO' and typ == HELMET:
                groups.setdefault(1, [None, None])
            if kind == 'CLOT' and typ == ROBE:
                for s in ROBE_COVERS:
                    groups.setdefault(s, [None, None])
            if kind == 'CLOT' and typ == SKIRT:
                for s in SKIRT_COVERS:
                    groups.setdefault(s, [None, None])
            groups = {s: v for s, v in groups.items() if s != 10}
            if groups:
                # beast races wear no boots or shoes (the original refuses them: their feet have no such parts)
                footwear = (kind == 'ARMO' and typ == BOOTS) or (kind == 'CLOT' and typ == SHOES)
                out.append({'id': identifier, 'kind': kind, 'rank': rank, 'slots': groups, 'beast': not footwear})
    return out


def needed_parts(kinds, races, items):
    """{(skeleton, slot, body id)}: every part a playable character can show."""
    need = set()
    skeletons = sorted({r['skeleton'] for r in races})
    for r in races:
        for slot, body in r['skin'].items():
            need.add((r['skeleton'], slot, body))
        for body in r['heads']:
            need.add((r['skeleton'], 0, body))
        for body in r['hairs']:
            need.add((r['skeleton'], 1, body))
    for item in items:
        if item.get('worn_on'):
            continue        # worn on its own skeleton only (the werewolf robe: werewolf_parts.robe_row), baked there
        for slot, (male, female) in item['slots'].items():
            for body in (male, female):
                if body and body in kinds['BODY']:
                    for s in skeletons:
                        if item.get('beast', True) or s != 'meshes/base_animkna.nif':
                            need.add((s, slot, body))
    return need


def recipe_text(races, items, models, anms, tables, bones):
    """The recipe table, ASCII lines (the engine's aw_player_parts.c):
      AWPP1
      T <s> <table path> <weapon bone> <shield bone>     per skeleton (s: h or k, or the letter of a race on a
                                                          skeleton of its own: w the werewolf, werewolf_parts), the
                                                          item bones' table indices
      A <s> <0|1> <anm path>                              the player's groups per skeleton and sex
      R <race id> <0|1> <s> <weight> <height>             a race and sex
      S <race id> <0|1> <slot> <model>                    its skin part per slot
      H <race id> <0|1> <body id> <model>                 a head it may choose (the first is the default)
      K <race id> <0|1> <body id> <model>                 a hair it may choose (the first is the default)
      I <item id> <rank> <slot>=<male>,<female> ...       an item's parts per slot; '-' none (covered), a model is
                                                          its 12 hex (progs/parts/<hex 1-2>/<hex 3-12>.mdl); human
                                                          and beast models as <h hex>/<k hex>, '-' for none
    Ids are written with a space as '|' (ids hold both 'ember hand' and 'ember_hand'); an id holding '|', '=', ','
    or a tab is refused, and so are two items, or two heads or hairs of one race and sex, that would read the same."""
    def word(s):
        if any(c in s for c in '\t\n=,|') or not s.isascii():
            raise ValueError('Recipe id not plain ASCII: ' + s)
        return s.replace(' ', '|')

    hexof = part_hex
    lines = [RECIPE_FORMAT]
    words = {}
    for item in items:
        if words.setdefault(word(item['id']), item['id']) != item['id']:
            raise ValueError('Two items share the recipe word %s' % word(item['id']))
    for s in sorted(tables):
        lines.append('T %s %s %d %d' % (s, tables[s], bones[s][0], bones[s][1]))
    for (s, female), path in sorted(anms.items()):
        lines.append('A %s %d %s' % (s, female, path))
    for r in races:
        # a race on a skeleton of its own names its letter (the werewolf's 'w', werewolf_parts.race_rows)
        s, f, race = r.get('letter') or SKELETONS[r['skeleton']], int(r['female']), word(r['race'])
        lines.append('R %s %d %s %.4f %.4f' % (race, f, s, r['weight'], r['height']))
        for slot, body in sorted(r['skin'].items()):
            if (r['skeleton'], slot, body) in models:
                lines.append('S %s %d %d %s' % (race, f, slot, hexof(models[(r['skeleton'], slot, body)])))
        for tag, slot, ids in (('H', 0, r['heads']), ('K', 1, r['hairs'])):
            if len({word(b) for b in ids}) != len(ids):
                raise ValueError('Two %s parts of %s read the same as recipe words' % (tag, r['race']))
            for body in ids:
                if (r['skeleton'], slot, body) in models:
                    lines.append('%s %s %d %s %s' % (tag, race, f, word(body), hexof(models[(r['skeleton'], slot, body)])))
    for item in items:
        words = []
        for slot, pair in sorted(item['slots'].items()):
            sides = []
            # a woman wears the male part where the item names no female one (mwad.npc.outfit)
            for body in (pair[0], pair[1] or pair[0]):
                if not body:
                    sides.append('-')
                    continue
                h = models.get(('meshes/base_anim.nif', slot, body))
                k = models.get(('meshes/base_animkna.nif', slot, body))
                sides.append('%s/%s' % (hexof(h) if h else '-', hexof(k) if k else '-'))
            words.append('%d=%s' % (slot, ','.join(sides)))
        lines.append('I %s %d %s' % (word(item['id']), item['rank'], ' '.join(words)))
    return '\n'.join(lines) + '\n'


# ---------------------------------------------------------------- coverage of the worn parts (ROBE-PART-NOT-BAKED-62)

KNOWN_MISSING = 'config/player-parts-known-missing.json'
BEAST_NO_FEET = (15, 16, 17, 18)   # mwad.npc PART_NAMES: right foot, left foot, right ankle, left ankle


def part_coverage(items, models, skeletons):
    """Every clothing and armour record's drawn parts (every ID variant; robes, skirts and every piece that covers
    several slots included), per skeleton: how many the records name, how many have a model, and each one without.
    A part '-' (covered) draws nothing and is not counted."""
    out = {'items': len(items), 'multi_part_items': 0, 'robes': 0, 'skeletons': {}, 'missing': []}
    for item in items:
        named = [(slot, body) for slot, pair in item['slots'].items() for body in {b for b in pair if b}]
        out['multi_part_items'] += len(item['slots']) > 1
        out['robes'] += item.get('rank') == 24
        # an item worn on a skeleton of its own only (the werewolf robe, werewolf_parts.robe_row) counts there
        worn_on = item.get('worn_on')
        for skeleton in [worn_on[0]] if worn_on else sorted(skeletons):
            row = out['skeletons'].setdefault(worn_on[1] if worn_on else SKELETONS[skeleton],
                                              {'parts': 0, 'built': 0, 'missing': 0})
            for slot, body in named:
                # beast races wear no shoes or boots (OpenMW 0.51 mwclass/clothing.cpp and armor.cpp canBeEquipped):
                # their feet and ankles are never drawn from an item
                if skeleton == 'meshes/base_animkna.nif' and slot in BEAST_NO_FEET:
                    continue
                row['parts'] += 1
                if (skeleton, slot, body) in models:
                    row['built'] += 1
                else:
                    row['missing'] += 1
                    out['missing'].append({'item': item['id'], 'skeleton': skeleton, 'slot': slot, 'body': body})
    return out


def known_missing():
    """(skeleton, body) pairs a register entry names as not yet buildable (config/player-parts-known-missing.json)."""
    path = Path(__file__).resolve().parents[1] / KNOWN_MISSING
    if not path.is_file():
        return set()
    rows = json.loads(path.read_text(encoding='utf-8'))['parts']
    for row in rows:
        if not row.get('register') or not row.get('reason'):
            raise ValueError('%s: every row needs register and reason' % KNOWN_MISSING)
    return {(row['skeleton'], row['body']) for row in rows}


# ---------------------------------------------------------------- one part (a pool unit)

_rigs = {}


def _skeleton_of(assets):
    from npc_geometry import Skeleton

    def of(name):
        if name not in _rigs:
            _rigs[name] = Skeleton(assets, name)
        return _rigs[name]
    return of


def open_edges(faces):
    """Edges used by one triangle only (an open edge), of one shape's faces (vertex indices)."""
    from collections import Counter
    count = Counter()
    for a, b, c in faces:
        for e in ((a, b), (b, c), (c, a)):
            count[(e[0], e[1]) if e[0] < e[1] else (e[1], e[0])] += 1
    return sum(1 for v in count.values() if v == 1)


def open_edges_grew(shapes, cap, quotas=None):
    """1 when reducing SHAPES at CAP's quotas (QUOTAS when given, else quotas_for's) without whole panels gives any
    shape more open edges than its source."""
    import numpy as np
    from npc_geometry import simplify_shape
    for shape, quota in zip(shapes, quotas_for(shapes, cap) if quotas is None else quotas):
        p = np.asarray(shape['positions'][0])
        points, ix = np.unique(np.round(p, 5), axis=0, return_inverse=True)
        ff = ix[np.asarray(shape['faces'])]
        if len(ff) <= quota:
            continue
        _, reduced = simplify_shape(points, ff.astype(np.int32), int(quota), False)
        if open_edges(np.asarray(reduced).tolist()) > open_edges(ff.tolist()):
            return True
    return False


def quotas_for(shapes, cap):
    """Per-shape triangle quotas of one part: its shapes share CAP by their source triangles, at least 1 each and
    never more than a shape has."""
    import numpy as np
    n = np.array([len(s['faces']) for s in shapes], int)
    if int(n.sum()) <= cap:
        return n
    q = np.maximum(1, np.floor(n * cap / n.sum()).astype(int))
    return np.minimum(q, n)


# ---------------------------------------------------------------- the hands' wrist end (PLAYER-3P-HAND-SEAMS-DETACHED-70)

# Every playable race's hand is three shapes of its skin mesh: the fingers, the thumb and the palm (180, 38 and 72
# source triangles; the beast races' 212, 46 and 72). Shared by source triangles (quotas_for), the palm, the one shape
# that meets the wrist part, kept 7 of the hand's 32 and its wrist end folded to a point: in third person a gap of
# light between the wrist and the hand, on every race and sex, from the first assembled body (v0.0.59-dev5) on.
# HAND_QUOTAS 'wrist' (the default): in a race's own hand (skin_hand) the shape nearest the hand bone's joint takes
# HAND_WRIST_SHARE of the cap and the other shapes share the rest by their source triangles, so the palm keeps its
# wrist end at the same cap (32: the palm 20, the fingers 9, the thumb 2); 'faces': every shape by its source
# triangles, the method up to v0.0.70.
HAND_QUOTAS = 'wrist'
HAND_QUOTA_METHODS = ('wrist', 'faces')
HAND_WRIST_SHARE = 0.625
HAND_BONES = {6: 'bip01 r hand', 7: 'bip01 l hand'}


def skin_hand(kinds, part):
    """True for a race's own hand (a hand slot's part whose record is a race's skin part, player_own_skin.rule_covers):
    the parts the wrist split is for. Gloves and gauntlets keep the split by source triangles: measured against a bare
    wrist (the Nord man's, the Khajiit man's) the wrist split brought 56 of their 70 bakes closer and took 14 further,
    a method of their own is a step of its own (PLAYER-3P-HAND-SEAMS-DETACHED-70)."""
    if part['slot'] not in HAND_BONES or not kinds:
        return False
    from mwad.npc import first
    from player_own_skin import rule_covers
    record = kinds['BODY'].get(part['id'])
    return record is not None and rule_covers(first(record, 'BYDT'))


def hand_joint(rig, times, slot):
    """The hand bone's joint, the wrist, of a hand slot's part in the part's model units at the bake's rest pose (the
    first of TIMES: npc_geometry.assemble's frame 0 is the pose's world place times the unit actor scale, .25); None
    for another slot or a skeleton without the bone."""
    import numpy as np
    if slot not in HAND_BONES:
        return None
    try:
        return np.asarray(rig.pose(float(times[0]))(HAND_BONES[slot]), float)[3, :3] * .25
    except KeyError:
        return None


def hand_quotas(shapes, cap, joint, share=None):
    """Per-shape quotas of a hand part: the shape with the vertex nearest JOINT (the hand bone's joint: the palm of
    every race's hand) takes SHARE of CAP (HAND_WRIST_SHARE; never fewer than its share by source triangles, never more
    than it has), the other shapes share the rest by their source triangles (quotas_for). A part of one shape, one
    within its cap or without a joint keeps quotas_for's."""
    import numpy as np
    q = quotas_for(shapes, cap)
    n = np.array([len(s['faces']) for s in shapes], int)
    if joint is None or len(shapes) < 2 or int(n.sum()) <= cap:
        return q
    joint = np.asarray(joint, float)
    near = [float(np.linalg.norm(np.asarray(s['positions'][0], float) - joint, axis=1).min()) for s in shapes]
    k = int(np.argmin(near))
    others = [i for i in range(len(shapes)) if i != k]
    take = min(int(n[k]), max(int(q[k]), int(cap * (HAND_WRIST_SHARE if share is None else share))), cap - len(others))
    if take <= int(q[k]):
        return q
    out = np.array(q)
    out[k] = take
    out[others] = quotas_for([shapes[i] for i in others], cap - take)
    return out


def mdl_triangles(raw):
    """The triangles (vertex indices) of a part model (the alias layout skeletal_actor.read_skeletal reads)."""
    import numpy as np
    import skeletal_actor as sa
    _, w, h, nv, nt, _ = struct.unpack_from('<6i', raw, 48)
    return np.frombuffer(raw, '<i4', nt * 4, sa.MDL_HEAD + 4 + w * h + nv * 12).reshape(nt, 4)[:, 1:].astype(int)


def posed_part(raw, table, frame=0):
    """A part model's vertices posed at a table frame as the engine draws them (skeletal_actor.engine_pose: posed,
    rounded to the model's pose steps, in its units), and its triangles."""
    import skeletal_actor as sa
    m = sa.read_skeletal(raw)
    return m['pose_origin'] + sa.engine_pose(m, table, frame) * m['pose_step'], mdl_triangles(raw)


def surface_points(points, faces, steps=8):
    """Points spread over every triangle (a barycentric grid of STEPS), for nearest-surface distances."""
    import numpy as np
    p = np.asarray(points, float)
    f = np.asarray(faces, int)
    out = []
    for i in range(steps + 1):
        for j in range(steps + 1 - i):
            a, b = i / steps, j / steps
            out.append(p[f[:, 0]] * a + p[f[:, 1]] * b + p[f[:, 2]] * (1 - a - b))
    return np.concatenate(out) if out else np.zeros((0, 3))


def winding(points, triangles):
    """The generalised winding number of each of POINTS about TRIANGLES (n x 3 x 3), as a magnitude: about 1 inside a
    closed surface, 0 outside, between for a surface with holes (each triangle's solid angle, Van Oosterom and
    Strackee, summed over 4 pi)."""
    import numpy as np
    p = np.asarray(points, float)[:, None, None, :]
    t = np.asarray(triangles, float)[None] - p
    a, b, c = t[:, :, 0], t[:, :, 1], t[:, :, 2]
    la, lb, lc = (np.linalg.norm(x, axis=2) for x in (a, b, c))
    num = np.einsum('ijk,ijk->ij', a, np.cross(b, c))
    den = (la * lb * lc + np.einsum('ijk,ijk->ij', a, b) * lc + np.einsum('ijk,ijk->ij', b, c) * la +
           np.einsum('ijk,ijk->ij', c, a) * lb)
    return np.abs(2 * np.arctan2(num, den).sum(1) / (4 * np.pi))


def wrist_gap(hand, hand_faces, wrist, wrist_faces):
    """How far the arm's end stands off the hand, in model units: the vertices of the WRIST part (or the forearm
    where a race has no wrist part) that reach into the hand's span along the arm (from the wrist part's centre to the
    hand's), each one's distance to the hand's surface (0 inside the hand: winding over a half), the largest; when none
    reaches, the nearest distance between the two surfaces. 0 when the hand's wrist end holds the arm's end; a hand
    whose wrist end folded to a point leaves the arm's end ring off it (PLAYER-3P-HAND-SEAMS-DETACHED-70)."""
    import numpy as np
    from scipy.spatial import cKDTree
    hand = np.asarray(hand, float)
    wrist = np.asarray(wrist, float)
    surface = cKDTree(surface_points(hand, hand_faces))
    axis = hand.mean(0) - wrist.mean(0)
    axis /= max(float(np.linalg.norm(axis)), 1e-9)
    reach = wrist[(wrist - wrist.mean(0)) @ axis >= float(((hand - wrist.mean(0)) @ axis).min())]
    if len(reach):
        d = surface.query(reach)[0]
        d[winding(reach, hand[np.asarray(hand_faces, int)]) > .5] = 0.
        return float(d.max())
    return float(surface.query(surface_points(wrist, wrist_faces))[0].min())


# the stage stops when a race's wrist stands off its hand by more than this (model units; the body is about 124 units
# tall at the unit scale, so 2 is about 1.6 % of it). Measured on the game's data at the table's frame 0 (2026-11-30):
# the unreduced hands 0.25 to 1.15 (the wrist part's own 12-triangle end), HAND_QUOTAS 'faces' (v0.0.70) 0.14 to 3.99
# with 26 of the 40 hands over 2 (the Nord man 3.29 and 3.73; the v0.0.70-dev7 image's own parts the same), 'wrist'
# 0.55 to 1.56
HAND_SEAM_LIMIT = 2.0
ARM_SIDES = (('right', 6, 8, 11), ('left', 7, 9, 12))


def wrist_seams(races, models, results, tables, frame=0):
    """[{'race', 'female', 'side', 'hand', 'arm', 'gap'}] of every race row's two hands: the wrist part (the forearm
    where the race has none) against the hand, both posed at the table frame FRAME (wrist_gap). MODELS: {(skeleton,
    slot, body): model path}; RESULTS: {model path: (bytes, report)}; TABLES: {skeleton: read_table's table}."""
    out = []
    for r in races:
        table = tables.get(r['skeleton'])
        if table is None:
            continue
        for side, hand, wrist, fore in ARM_SIDES:
            paths = {}
            for slot in (hand, wrist, fore):
                body = r['skin'].get(slot)
                path = models.get((r['skeleton'], slot, body)) if body else None
                if path in results:
                    paths[slot] = path
            arm = wrist if wrist in paths else fore
            if hand not in paths or arm not in paths:
                continue
            h, hf = posed_part(results[paths[hand]][0], table, frame)
            a, af = posed_part(results[paths[arm]][0], table, frame)
            out.append({'race': r['race'], 'female': bool(r['female']), 'side': side, 'hand': paths[hand],
                        'arm': paths[arm], 'gap': round(wrist_gap(h, hf, a, af), 3)})
    return out


def part_quotas(slot, shapes, cap, joint=None):
    """A part's per-shape quotas at CAP: a hand slot's by hand_quotas (HAND_QUOTAS 'wrist'), every other by
    quotas_for."""
    if HAND_QUOTAS not in HAND_QUOTA_METHODS:
        raise ValueError('HAND_QUOTAS must be one of %s: %r' % (HAND_QUOTA_METHODS, HAND_QUOTAS))
    if HAND_QUOTAS == 'wrist' and slot in HAND_BONES:
        return hand_quotas(shapes, cap, joint)
    return quotas_for(shapes, cap)


def bake_part(task):
    """Worker: one part model. task = (data, palette, skeleton, part, cap). Returns (path, mdl bytes, report)."""
    data, palette, skeleton, part, cap = task
    import werewolf_parts
    if skeleton == werewolf_parts.SKELETON:
        # the werewolf's body on its own skeleton and table (WEREWOLF-BODY-63): the report carries its table and layout
        return werewolf_parts.bake_body(task)
    import prepare_player_view as ppv
    import skeletal_actor as sa
    from npc_geometry import assemble
    kinds, assets, _ = ppv._sources(data)
    of = _skeleton_of(assets)
    rig = of(skeleton)
    appearance = {'id': 'part ' + part['id'], 'skeleton': skeleton, 'female': False, 'weight': 1.0, 'height': 1.0,
                  'parts': [part]}
    table, report, _, path, _, _ = sa.game_table(str(data), appearance, of)
    times, _ = rig.idle_times(8)
    shapes, materials, textures = assemble(assets, appearance, rig, times)
    if not shapes:
        raise ValueError('Part %s (%s) has no drawn shape' % (part['id'], part['mesh']))
    sources = sa.export_actor(assets, appearance, rig)
    # PLAYER-3P-HAND-SEAMS-DETACHED-70: a race's own hand's triangles go first to the shape that meets the wrist
    # (part_quotas); a glove's or gauntlet's keep the split by triangles (skin_hand)
    joint = hand_joint(rig, times, part['slot']) if skin_hand(kinds, part) else None

    def quotas(use):
        return part_quotas(part['slot'], shapes, use, joint)
    from npc_geometry import AliasOverflow
    # ROBE-PART-NOT-BAKED-62: a part whose mesh splits into more vertices than the alias format holds at its slot's
    # triangle cap (the Tarhiel robe's chest, c_m_robe_extrav_1t) failed outright and the body drew nothing for it;
    # it is baked again at a smaller cap (three quarters, then half, then a third), the first that fits kept and
    # reported, never dropped while some cap fits (down to an eighth)
    tried = []
    for use in sorted({cap, max(1, cap * 3 // 4), max(1, cap // 2), max(1, cap // 3), max(1, cap // 4),
                       max(1, cap // 6), max(1, cap // 8)}, reverse=True):
        try:
            raw, facts = sa.skeletal_from_shapes(shapes, materials, textures, palette, sources,
                                                 rig.pose(float(times[0])), [.25, .25, .25], table,
                                                 report['bone_names'], table_path=path, budgets=(use,),
                                                 quotas=quotas(use), head_detail='budget',
                                                 body_skin_rows=480, parents=getattr(rig, 'parents', None))
            break
        except AliasOverflow:
            tried.append(use)
    else:
        # ROBE-PART-NOT-BAKED-62, measured first: a tall robe panel kept whole as a shell (512 faces of the Tarhiel
        # robe's chest on the beast skeleton) holds the part over the 666-face alias limit at every cap. Last try: the
        # same cap ladder's smallest cap with no panel kept whole; taken only when no shape gets an open edge it did
        # not have (open_edges_grew: the closed-edge rule, counted per shape)
        for use in tried:   # the largest cap that fits without whole panels
            if open_edges_grew(shapes, use, quotas(use)):
                continue
            try:
                raw, facts = sa.skeletal_from_shapes(shapes, materials, textures, palette, sources,
                                                     rig.pose(float(times[0])), [.25, .25, .25], table,
                                                     report['bone_names'], table_path=path, budgets=(use,),
                                                     quotas=quotas(use), head_detail='budget',
                                                     body_skin_rows=480, parents=getattr(rig, 'parents', None),
                                                     preserve=[False] * len(shapes))
                use = -use      # reported as negative: no panel kept whole
                break
            except AliasOverflow:
                continue
        else:
            raise ValueError('Part %s (%s) does not fit the alias vertex budget at caps %s, with or without whole '
                             'panels (without them only where no open edge is added)' % (part['id'], part['mesh'], tried))
    out = part_path(skeleton, part)
    return out, raw, {'id': part['id'], 'slot': part['slot'], 'mesh': part['mesh'], 'skeleton': skeleton,
                      'model': out, 'bytes': len(raw), 'faces': facts['faces'], 'vertices': facts['vertices'],
                      'sha256': hashlib.sha256(raw).hexdigest(), 'cap': cap, 'cap_used': use}


def player_profile():
    """The player body's groups (npc_anim.plan's profile): the 'move' profile, block, jump, land and the hand-to-hand
    ready sections (prepare_player_view's body), and the baked swimmer's swim groups. The werewolf's layout takes the
    same (werewolf_parts.body_layout)."""
    import npc_anim
    import prepare_player_view as ppv
    profile = list(npc_anim.profiles()[PROFILE]) + [list(g) for g in ppv.BODY_EXTRA + ppv.BODY_READY]
    # SWIM-BAKED-CLOTHES-60: the swim groups of the baked swimmer (prepare_player_view BODY_SWIM), so the assembled
    # body swims in what is worn instead of the baked swimmer's starting clothes
    have = {g[0] for g in profile}
    return profile + [list(g) for g in ppv.BODY_SWIM if g[0] in SWIM_GROUPS and g[0] not in have]


def player_layout(data, skeleton, female):
    """The player's groups on the table frames for one skeleton and sex: (layout text, table frames)."""
    import npc_anim
    import prepare_player_view as ppv
    import skeletal_actor as sa
    kinds, assets, _ = ppv._sources(data)
    of = _skeleton_of(assets)
    appearance = {'skeleton': skeleton, 'female': female, 'weight': 1.0, 'height': 1.0, 'parts': []}
    table_bytes, report, table, _, rig, over = sa.game_table(str(data), appearance, of)
    path = sa.table_view(sa.table_choice(appearance)[2], list(table['groups']))
    _, groups = npc_anim.plan(rig, player_profile(), over, 1.0, player_block_hit=True)
    kit = npc_anim.table_groups(table, groups, None, report['times'], prefix=sa.table_prefixes(path))
    return npc_anim.layout(kit), table['frames'], table_bytes, report['bone_names']


# ---------------------------------------------------------------- the stage

def unit_inputs(task):
    data, palette, skeleton, part, cap = task
    import werewolf_parts
    if skeleton == werewolf_parts.SKELETON:
        # the werewolf's body (WEREWOLF-BODY-63): also its method and the code that bakes it, which this cache's own
        # key does not hold (it keys the import code of the modules it names only)
        return {'entry': {'name': 'part %s %d %s' % (werewolf_parts.LETTER, part['slot'], part['id'])},
                'skeleton': skeleton, 'part': part, 'cap': cap, 'palette_sha256': hashlib.sha256(palette).hexdigest(),
                'head_from': werewolf_parts.HEAD_FROM, 'reducer': werewolf_parts.REDUCER,
                'code': werewolf_parts.unit_code('bake_body')}
    return {'entry': {'name': 'part %s %d %s' % (SKELETONS[skeleton], part['slot'], part['id'])},
            'skeleton': skeleton, 'part': part, 'cap': cap, 'palette_sha256': hashlib.sha256(palette).hexdigest()}


def _unit_cache():
    from pass_cache import UnitCache, game_data_digest
    game = game_data_digest()
    if game is None:
        return None
    import skeletal_actor
    import npc_geometry
    return UnitCache.open(UNIT_CACHE, {'game_data': game}, __file__, skeletal_actor.__file__, npc_geometry.__file__)


def write_same(path, raw):
    """Write RAW at PATH; a file already there must hold the same bytes (the tables are written by several stages)."""
    path = Path(path)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError('%s is already in the image with other bytes' % path)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def own_skin_mesh(kinds, body, mesh, assets):
    """FP-HANDS-PER-RACE-67 (decided for the project, 2026-11-18: the player is built from its own race's and sex's
    parts): a skin part of a race (BYDT type 0, not a vampire's) whose MESH names another race or sex than the record's
    own takes the record's race's and sex's own mesh of the same part when the game has it (player_own_skin.own_hand_mesh,
    switch OWN_HAND_MESHES). On the game's data, in third person, the High Elf man's upper legs: b_n_high elf_m_upper
    leg names b\\B_N_High Elf_F_Upper Leg.nif (the woman's) and draws b\\b_n_high elf_m_upper leg.nif; items and hairs
    are not covered and stay as named (player_own_skin.rule_covers)."""
    from mwad.npc import first, text
    from player_own_skin import own_hand_mesh, rule_covers
    record = kinds['BODY'].get(body)
    raw = first(record, 'BYDT') if record is not None else None
    if not rule_covers(raw):
        return mesh
    return own_hand_mesh(mesh, (text(record, 'FNAM') or '').casefold(), bool(raw[2] & 1), assets)


def foreign_skin_parts(kinds, parts):
    """[(body id, mesh)] of the skin parts among PARTS [(body id, mesh)] whose mesh's file name says another race or
    sex than the record's own (player_own_skin.SKIN_MESH_NAME; the race read with or without its space, race_key): the
    stage stops on any (FP-HANDS-PER-RACE-67). Hairs and items are not judged (player_own_skin.rule_covers;
    PLAYER-PARTS-HAIR-FALSE-STOP-67: Tribunal's own Dark Elf hairs, b\\B_N_DarkElf_F_BarenziahH.NIF, stopped the stage)."""
    from mwad.npc import first, text
    from player_own_skin import SKIN_MESH_NAME, names_other, rule_covers
    out = []
    for body, mesh in parts:
        record = kinds['BODY'].get(body)
        raw = first(record, 'BYDT') if record is not None else None
        if not rule_covers(raw):
            continue
        m = SKIN_MESH_NAME.match(str(mesh).replace('\\', '/').rsplit('/', 1)[-1].casefold())
        if m and names_other(m, text(record, 'FNAM') or '', bool(raw[2] & 1)):
            out.append((body, mesh))
    return out


def prepare(data, id1, palette, jobs=None, log=print):
    """Bake the parts library, the layouts and the recipe table into ID1. Returns the report."""
    import prepare_player_view as ppv
    from build_parallel import stage_pool
    from pass_cache import forced
    import werewolf_parts as WW
    started = time.monotonic()
    kinds, assets, _ = ppv._sources(data)
    races = race_rows(kinds)
    items = item_rows(kinds)
    # WEREWOLF-BODY-63: the werewolf's look, when the masters have it (Bloodmoon): its robe worn on its own skeleton
    ww = WW.werewolf_set(kinds)
    WW.robe_row(items, ww)
    need = needed_parts(kinds, races, items)
    tasks = []
    if ww:
        # first: the slowest unit (the shared-vertex search of the least passing count)
        tasks.append((str(data), palette, WW.SKELETON, WW.body_part(ww), SLOT_CAP.get(WW.SLOT, 32)))
    for skeleton, slot, body in sorted(need):
        record = kinds['BODY'].get(body)
        if record is None:
            continue
        from mwad.npc import text
        mesh = text(record, 'MODL')
        if not mesh:
            continue
        own = own_skin_mesh(kinds, body, mesh, assets)      # FP-HANDS-PER-RACE-67: the race's own part
        if own != mesh:
            log('player parts: %s slot %d: the record names %s, the race\'s own %s is drawn (FP-HANDS-PER-RACE-67)'
                % (body, slot, mesh, own))
        tasks.append((str(data), palette, skeleton, part_dict(slot, body, own), SLOT_CAP.get(slot, 32)))
    from player_own_skin import OWN_HAND_MESHES
    foreign = foreign_skin_parts(kinds, sorted({(t[3]['id'], t[3]['mesh']) for t in tasks if t[2] != WW.SKELETON}))
    if OWN_HAND_MESHES and foreign:
        raise ValueError('FP-HANDS-PER-RACE-67: a player body part is another race\'s or sex\'s: %s' % '; '.join(
            '%s %s' % f for f in foreign))
    # one model per (skeleton, slot, mesh): parts that name the same mesh in the same slot share it
    unique = {}
    for t in tasks:
        unique.setdefault(part_path(t[2], t[3]), t)
    log('=== PHASE 1/3: player parts: %d part uses, %d models to bake or reuse ===' % (len(tasks), len(unique)))
    cache = _unit_cache()
    todo, results, failed = [], {}, []
    extra = {}      # a unit's files beside its model (the werewolf's table and layout)
    for path, t in unique.items():
        found = None
        if cache is not None and not forced(UNIT_CACHE, unit_inputs(t)['entry']['name']):
            found = cache.load_unit(unit_inputs(t))
        if found is not None:
            row, files = found
            results[path] = (files['0'], row['report'])
            if len(files) > 1:
                extra[path] = {k: v for k, v in files.items() if k != '0'}
        else:
            todo.append(t)
    reused = len(results)
    if todo:
        import unit_store
        from build_jobs import resolve_jobs
        workers = max(1, min(resolve_jobs(jobs), len(todo)))
        names = [unit_inputs(t)['entry']['name'] for t in todo]

        def keep(index, result):
            # each part into the unit cache the moment it is back (UNIT-STORED-AT-MAP-END-62)
            if isinstance(result, str):
                failed.append(result)
                return
            path, raw, report = result
            more = report.pop('_files', None)
            results[path] = (raw, report)
            if more:
                extra[path] = more
            if cache is not None:
                cache.store_files(unit_inputs(todo[index]), {'report': report}, dict(more or {}, **{'0': raw}))
        with stage_pool(jobs, 'player parts'):
            failed.extend(unit_store.run_each('player-parts', _safe_bake, list(enumerate(todo)), names, workers, keep,
                                              fallback=lambda name: 1.0, label='Player parts', already=reused,
                                              log=log))
    log('=== PHASE 2/3: player parts: layouts and tables ===', flush=True)
    models = {}
    for path, t in unique.items():
        if path in results:
            write_same(Path(id1) / path, results[path][0])
    for t in tasks:
        path = part_path(t[2], t[3])
        if path in results:
            models[(t[2], t[3]['slot'], t[3]['id'])] = path
    anms, tables, bones = {}, {}, {}
    table_of = {}       # skeleton: its table's bytes (the wrist seams below pose the parts on it)
    for skeleton in sorted({r['skeleton'] for r in races}):
        s = SKELETONS[skeleton]
        for female in (0, 1):
            if skeleton == 'meshes/base_animkna.nif' and female:
                anms[(s, 1)] = anms[(s, 0)]
                continue
            layout, frames, table_bytes, bone_names = player_layout(data, skeleton, bool(female))
            table_of[skeleton] = table_bytes
            # beside the recipe and not named .anm: every <model>.anm in the image belongs to a model of its name
            # (tools/actor_frames.py, the payload preflight); these belong to every part
            path = 'view/parts_' + s + ('f' if female else 'm') + '.txt'
            (Path(id1) / 'view').mkdir(parents=True, exist_ok=True)
            (Path(id1) / path).write_text(layout + '\n', encoding='ascii', newline='\n')
            anms[(s, female)] = path
            tables[s] = TABLES[s]
            write_same(Path(id1) / TABLES[s], table_bytes)
            names = [n.casefold() for n in bone_names]
            bones[s] = (names.index('weapon bone') if 'weapon bone' in names else -1,
                        names.index('shield bone') if 'shield bone' in names else -1)
    # WEREWOLF-BODY-63: the werewolf's table and layout from its unit, and its race rows (werewolf_parts)
    were_rows, were = [], None
    if ww:
        path = part_path(WW.SKELETON, WW.body_part(ww))
        if path in results:
            if not {'table', 'layout'} <= set(extra.get(path, ())):
                raise ValueError('WEREWOLF-BODY-63: the werewolf body %s came back without its table and layout' % path)
            write_same(Path(id1) / WW.TABLE, extra[path]['table'])
            (Path(id1) / WW.LAYOUT).write_bytes(extra[path]['layout'])
            tables[WW.LETTER] = WW.TABLE
            anms[(WW.LETTER, 0)] = anms[(WW.LETTER, 1)] = WW.LAYOUT
            bones[WW.LETTER] = tuple(results[path][1]['item_bones'])
            were_rows = WW.race_rows(ww)
            were = {k: v for k, v in results[path][1].items() if k in (
                'model', 'bytes', 'faces', 'vertices', 'source_faces', 'source_vertices', 'reducer', 'head_from',
                'table', 'table_bytes', 'table_frames', 'table_bones', 'layout_groups', 'shapes')}
    coverage = part_coverage(items, models, {r['skeleton'] for r in races})
    log('player parts coverage (multi-part items: robes, skirts, cuirasses, greaves, paired pieces): %s' %
        json.dumps({k: v for k, v in coverage.items() if k != 'missing'}), flush=True)
    known = known_missing()
    unexplained = [m for m in coverage['missing'] if (m['skeleton'], m['body']) not in known]
    if unexplained:
        raise ValueError('ROBE-PART-NOT-BAKED-62: %d drawn parts have no model (first: %s); fix the part or list it '
                         'with its register ID in %s' % (len(unexplained), unexplained[:5], KNOWN_MISSING))
    # PLAYER-3P-HAND-SEAMS-DETACHED-70: every race's and sex's wrists against its hands, posed as the engine draws them
    import skeletal_actor as sa
    seams = wrist_seams(races, models, results, {k: sa.read_table(v) for k, v in table_of.items()})
    over = [r for r in seams if r['gap'] > HAND_SEAM_LIMIT]
    worst = max(seams, key=lambda r: r['gap'], default=None)
    log('player parts: the wrist seams of %d hands (HAND_QUOTAS %s): worst %s, %d over %.1f units '
        '(PLAYER-3P-HAND-SEAMS-DETACHED-70)' % (len(seams), HAND_QUOTAS, '%.2f (%s %s %s)' % (
            worst['gap'], worst['race'], 'f' if worst['female'] else 'm', worst['side']) if worst else '-', len(over),
            HAND_SEAM_LIMIT), flush=True)
    if over and HAND_QUOTAS == 'wrist':
        raise ValueError('PLAYER-3P-HAND-SEAMS-DETACHED-70: %d hands stand off their wrists by more than %.1f units '
                         '(first: %s)' % (len(over), HAND_SEAM_LIMIT, over[:3]))
    log('=== PHASE 3/3: player parts: the recipe table ===', flush=True)
    text = recipe_text(races + were_rows, items, models, anms, tables, bones)
    (Path(id1) / RECIPE_PATH).parent.mkdir(parents=True, exist_ok=True)
    (Path(id1) / RECIPE_PATH).write_text(text, encoding='ascii', newline='\n')
    sizes = [r[1]['bytes'] for r in results.values()]
    faces = [r[1]['faces'] for r in results.values()]
    report = {'models': len(results), 'reused': reused, 'made': len(results) - reused, 'failed': failed,
              'bytes': sum(sizes), 'faces_median': sorted(faces)[len(faces) // 2] if faces else 0,
              'recipe_sha256': hashlib.sha256(text.encode('ascii')).hexdigest(), 'items': len(items),
              'races': len(races), 'seconds': round(time.monotonic() - started, 1), 'coverage': coverage,
              'wrist_seams': {'method': HAND_QUOTAS, 'limit': HAND_SEAM_LIMIT, 'over': len(over),
                              'worst': worst['gap'] if worst else None, 'hands': seams}}
    if were:
        report['werewolf'] = were
    log('Player parts: %d models (%d reused, %d made, %d failed), %.1f MB, %d items, %.1f s' % (
        report['models'], reused, report['made'], len(failed), report['bytes'] / 1e6, len(items), report['seconds']),
        flush=True)
    return report


def _safe_bake(task):
    """bake_part; a part that cannot be baked is named and left out (the slot then shows the skin under it, or
    nothing), never stopping the image step: 'FAILED <name>: <error>'."""
    try:
        return bake_part(task)
    except Exception as error:  # noqa: BLE001  (named in the report; the slot falls back)
        return 'FAILED %s: %s: %s' % (unit_inputs(task)['entry']['name'], type(error).__name__, error)
