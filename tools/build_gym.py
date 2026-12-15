#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Build the stats gym (STATS-GYM-73; docs/STATS_GYM.md): a plain, lit test grid in every image (id1/maps/gym.bsp)
that dbg gym takes the player into as the same character, to train and measure the game's progression through its own
rules. Built like the light test corridor (tools/build_lighttest.py): brushes of the game palette's grid, no source-game
texture, no light entity (the light compiler's even minimum light), plus one solid brush entity, the Security room's
box, which carries the gym's own reference (aw_ref, the engine's AW_GYM_BOX_REF) so the game's aim and use find it as
they find a room's container. The player starts at the station before the box, facing it (+x); the engine's
AW_GYM_STATION_* and AW_GYM_BOX_* (engine/aga/src/aw_gym.h) hold the same numbers (tests/test_stats_gym.py).
The fall shaft (GYM-FALL-STATION-74): a 64 x 64 opening in the ceiling over the fall spot, walled up to FALL_TOP, so
dbg gym fall can put the player at any drop up to the highest the fall rule needs (a knockdown at Acrobatics 100 is
about 7,700 original units, 1,925 map units) and let him fall to the floor by the game's own fall."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from player_hull import lumps, pack_lumps, rebuild_world_hull, PROFILE
from vis_options import light_args

HALF_X = 160            # the room: 320 x 256 x 128 map units, the box in its middle
HALF_Y = 128
HEIGHT = 128
BOX = ((-14, -10, 0), (14, 10, 18))   # the Security room's box (engine AW_GYM_BOX_*: its centre 0 0 9)
BOX_REF = 16776960      # above every reference of the masters (index x 2^22 + number: below 12,582,912); exact as a float
STATION = (-36, 0, 17)  # the player's station before the box, facing +x (engine AW_GYM_STATION_*)
RING = (-60, 80, 17)    # the ring's station on the open floor, facing +x: a spawned one stands 30 units ahead (AW_GYM_RING_*)
SPAWN_AHEAD = 30        # the game's spawn distance in map units (engine aw_mwhost.c SPAWN_DISTANCE, 120 x 0.25)
RUN_LANE = ((-130, -80), (120, -80))   # the run lane: its start and its end line's x, at y -80 (AW_GYM_RUN_*)
JUMP_SPOT = (100, 80)   # where the player jumps in place (AW_GYM_JUMP_*)
CAST_SPOT = (100, -20)  # where the player casts, facing the east wall (AW_GYM_CAST_*)
FALL_SPOT = (40, 96)    # the fall spot under the shaft's middle (AW_GYM_FALL_X, AW_GYM_FALL_Y)
FALL_SHAFT = ((8, 64), (72, 128))   # the shaft's opening in the ceiling: x and y from, to (64 x 64 map units)
FALL_TOP = 2048         # the shaft's cap, its underside (AW_GYM_FALL_TOP; the map's coordinates stay under 4096)
MINLIGHT = 96           # an even, plain light everywhere (the grid readable on every face)
ENTITIES = (b'worldspawn', b'func_wall', b'info_player_start')


def validate(raw):
    data = lumps(raw)
    if not data[8] or not any(data[8]):
        raise ValueError('Stats gym must be lit (nonempty, nonzero lighting)')
    if len(data[7]) < 7*20 or len(data[7]) % 20:
        raise ValueError('Stats gym face table is invalid')
    for at in range(0, len(data[7]), 20):
        offset = struct.unpack_from('<i', data[7], at+16)[0]
        if data[7][at+12] == 255 or not 0 <= offset < len(data[8]):
            raise ValueError('Stats gym face lacks valid light samples')
    entities = bytes(data[0])
    if b'"_aw_sky_mode" "interior"' not in entities or b'"aw_hull" "'+PROFILE.encode()+b'"' not in entities:
        raise ValueError('Stats gym classification or standing hull missing')
    if b'sky' in bytes(data[2]).lower():
        raise ValueError('Stats gym must have no sky texture')
    classes = tuple(part.split(b'"', 1)[0] for part in entities.split(b'"classname" "')[1:])
    if classes != ENTITIES:
        raise ValueError('Stats gym must hold the player start and the box only: %r' % (classes,))
    if b'"aw_ref" "%d"' % BOX_REF not in entities:
        raise ValueError('Stats gym box lacks its reference')
    return {'faces': len(data[7])//20, 'lighting_bytes': len(data[8]), 'standing_hull': PROFILE, 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}


def map_text():
    x, y, h = HALF_X, HALF_Y, HEIGHT
    (sx0, sy0), (sx1, sy1) = FALL_SHAFT
    top = FALL_TOP
    walls = [((-x-16, -y-16, -16), (x+16, y+16, 0)),
             # the ceiling, open over the fall spot: west of the shaft, east of it, and south of it between
             ((-x-16, -y-16, h), (sx0, y+16, h+16)), ((sx1, -y-16, h), (x+16, y+16, h+16)),
             ((sx0, -y-16, h), (sx1, sy0, h+16)),
             ((-x-16, -y-16, 0), (-x, y+16, h)), ((x, -y-16, 0), (x+16, y+16, h)),
             ((-x, -y-16, 0), (x, -y, h)), ((-x, y, 0), (x, y+16, h)),
             # the shaft's walls from the ceiling up to its cap, and the cap
             ((sx0-16, sy0-16, h), (sx0, sy1+16, top)), ((sx1, sy0-16, h), (sx1+16, sy1+16, top)),
             ((sx0, sy0-16, h+16), (sx1, sy0, top)), ((sx0, sy1, h), (sx1, sy1+16, top)),
             ((sx0-16, sy0-16, top), (sx1+16, sy1+16, top+16))]
    from prepare_quake import box
    text = ['{', '"classname" "worldspawn"', '"wad" "gym.wad"', '"message" "Stats gym"', '"_aw_sky_mode" "interior"']
    text += [box(lo, hi, 'gymwall') for lo, hi in walls]
    text += ['}', '{', '"classname" "func_wall"', '"aw_ref" "%d"' % BOX_REF, box(*BOX, 'gymbox'), '}']
    text += ['{', '"classname" "info_player_start"', '"origin" "%d %d %d"' % STATION, '"angle" "0"', '}']
    return '\n'.join(text)+'\n'


def build(palette, output, work, qbsp, vis, light):
    from PIL import Image
    from prepare_quake import miptex, wad
    output, work = Path(output), Path(work)
    work.mkdir(parents=True, exist_ok=False)
    palette = Path(palette).read_bytes()
    if len(palette) != 768:
        raise ValueError('Game palette must contain 256 RGB colours')

    def nearest(rgb):
        return min(range(224), key=lambda i: sum((palette[i*3+j]-rgb[j])**2 for j in range(3)))

    def grid(line, fill):
        texture = Image.new('P', (32, 32))
        texture.putdata([line if x % 16 == 0 or y % 16 == 0 else fill for y in range(32) for x in range(32)])
        return texture
    wall = grid(nearest((90, 90, 90)), nearest((170, 170, 170)))
    box_texture = grid(nearest((70, 45, 20)), nearest((160, 110, 60)))   # the box: a wooden brown, apart from the grid
    (work/'gym.wad').write_bytes(wad([('gymwall', 68, miptex('gymwall', wall)), ('gymbox', 68, miptex('gymbox', box_texture))]))
    map_path = work/'gym.map'
    map_path.write_text(map_text(), encoding='ascii', newline='\n')
    commands = [[str(Path(qbsp).resolve()), '-nopercent', map_path.name],
                [str(Path(vis).resolve()), '-threads', '1', 'gym.bsp'],
                [str(Path(light).resolve()), *light_args('-minlight', str(MINLIGHT), 'gym.bsp')]]
    with (work/'compile.log').open('w', encoding='utf-8', newline='\n') as log:
        for command in commands:
            subprocess.run(command, cwd=work, stdout=log, stderr=subprocess.STDOUT, check=True)
    bsp = work/'gym.bsp'
    rebuild_world_hull(bsp, map_path, qbsp)
    raw = bsp.read_bytes()
    report = validate(raw)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    if output.read_bytes() != raw:
        raise ValueError('Stats gym readback differs')
    report.update(format='AmiWind procedural stats gym 1', commands=commands,
                  room_bounds=[[-HALF_X, -HALF_Y, 0], [HALF_X, HALF_Y, HEIGHT]], station=list(STATION), ring=list(RING),
                  run_lane=[list(p) for p in RUN_LANE], jump_spot=list(JUMP_SPOT), cast_spot=list(CAST_SPOT),
                  fall_spot=list(FALL_SPOT), fall_shaft=[list(p) for p in FALL_SHAFT], fall_top=FALL_TOP,
                  box=[list(BOX[0]), list(BOX[1])], box_reference=BOX_REF, minlight=MINLIGHT,
                  palette_sha256=hashlib.sha256(palette).hexdigest(),
                  source='Procedural grid room and box, grid artwork; no source-game textures')
    (work/'receipt.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8', newline='\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('palette', 'output', 'work', 'qbsp', 'vis', 'light'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.palette, args.output, args.work, args.qbsp, args.vis, args.light), indent=2))


if __name__ == '__main__':
    main()
