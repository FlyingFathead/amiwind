# SPDX-License-Identifier: GPL-3.0-only
"""The roads table (id1/route-roads.lut, engine/aga/src/aw_roadplan.h) written for the tests by an independent writer
of its layout, so the engine's reader and the build's own tool are checked against the header's words and not against
each other (WALK-STUCK-NEAREST-ROAD-77).

SMALL is a made set of walked legs (a stretches table by tests/route_stretches_fixture.py), one case of each kind, and
the places, junctions and joins it must become, worked out by hand:

  road_a  three legs of 1000 units to the east; the road the others meet
  road_b  begins 200 beside road_a's third point (a join at a counted point); its second leg falls 200 in 100: one way
  road_d  crosses road_a in the middle of a leg of each (a join at the crossing)
  road_e  crosses road_a 300 above it, a bridge: no join; 1600 units in one leg, so a place is put in at 1000
  road_f  begins 200 beside the middle of road_a's third leg (a join at a sample), and was walked back, 2 to 1
  road_g  far from all of them (no way there); its second leg swims and begins 30 past where the first ended
  road_h  its two legs' shared point was counted 100 apart by two walks: two chains, joined there
  road_i  one leg walked both ways, down a fall one way and round it the other: two chains, joined at both points
  road_j  three legs of 800 units; road_k runs 100 beside it all the way: it could join at all four points, 800 apart; only
          the run's two ends are kept"""
import struct

import route_stretches_fixture as fx

MAGIC = b'AWVR'
VERSION = 1
HEADER, JUNCTION, JOIN, PLACE, UNIT = 40, 8, 4, 12, 16
ALONG, AGAINST = 1, 2
BACK, ONE_WAY, SWIM, END = 0x0800, 0x1000, 0x2000, 0x4000


def line(x0, y0, x1, y1, z=76, step=100):
    """samples every STEP units from X0,Y0 to X1,Y1 (along one axis), at height Z"""
    n = max(abs(x1 - x0), abs(y1 - y0)) // step
    return [(x0 + (x1 - x0) * k // n, y0 + (y1 - y0) * k // n, z) for k in range(n + 1)]


def moved(samples, by):
    return [(x + by[0], y + by[1], z) for x, y, z in samples]


HERE, FAR = (20000, 20000), (-60000, 90000)
ROUTES = ['road_a', 'road_b', 'road_d', 'road_e', 'road_f', 'road_g', 'road_h', 'road_i', 'road_j', 'road_k']
POINTS = [4, 3, 2, 2, 2, 3, 3, 2, 4, 4]
STRETCHES = [
    (0, 1, 2, 0, moved(line(0, 0, 1000, 0), HERE)),                                       # 0
    (0, 2, 3, 0, moved(line(1000, 0, 2000, 0), HERE)),                                    # 1
    (0, 3, 4, 0, moved(line(2000, 0, 3000, 0), HERE)),                                    # 2
    (1, 1, 2, 0, moved(line(2000, 200, 2000, 1000), HERE)),                               # 3
    (1, 2, 3, 0, moved([(2000, 1000, 76), (2000, 1100, 76), (2000, 1200, -124), (2000, 1300, -124),
                        (2000, 1400, -124)], HERE)),                                      # 4: the fall
    (2, 1, 2, 0, moved(line(1500, -900, 1500, 900), HERE)),                               # 5
    (3, 1, 2, 0, moved(line(500, -800, 500, 800, 376), HERE)),                            # 6: the bridge
    (4, 2, 1, fx.REVERSE, moved(line(2500, 1200, 2500, 200), HERE)),                      # 7: walked back
    (5, 1, 2, 0, moved(line(0, 0, 300, 0), FAR)),                                         # 8
    (5, 2, 3, fx.SWIM, moved(line(330, 0, 630, 0), FAR)),                                 # 9: swum
    (6, 1, 2, 0, moved(line(0, 5000, 300, 5000), FAR)),                                   # 10
    (6, 2, 3, 0, moved(line(400, 5000, 700, 5000), FAR)),                                 # 11
    (7, 1, 2, 0, moved([(0, 9000, 500), (100, 9000, 500), (200, 9000, 100), (300, 9000, 100)], FAR)),   # 12: down
    (7, 2, 1, fx.REVERSE, moved([(300, 9000, 100), (300, 9100, 200), (200, 9100, 300), (100, 9100, 400),
                                 (0, 9100, 480), (0, 9000, 500)], FAR)),                  # 13: up, round it
    (5, 2, 1, fx.REVERSE, moved(line(300, 0, 0, 0), FAR)),                                # 14: adds no way
    (8, 1, 2, 0, moved(line(0, 20000, 800, 20000), FAR)),                                 # 15
    (8, 2, 3, 0, moved(line(800, 20000, 1600, 20000), FAR)),                              # 16
    (8, 3, 4, 0, moved(line(1600, 20000, 2400, 20000), FAR)),                             # 17
    (9, 1, 2, 0, moved(line(0, 20100, 800, 20100), FAR)),                                 # 18
    (9, 2, 3, 0, moved(line(800, 20100, 1600, 20100), FAR)),                              # 19
    (9, 3, 4, 0, moved(line(1600, 20100, 2400, 20100), FAR)),                             # 20
]
# (stretch, sample, units to the next, flags): the places, in the table's order
PLACES = [
    (0, 0, 1000, 0), (1, 0, 500, 0), (1, 5, 500, 0), (2, 0, 500, 0), (2, 5, 500, 0), (2, 10, 0, END),         # 0 road_a
    (3, 0, 800, 0), (4, 0, 400, ONE_WAY), (4, 4, 0, END),                                                    # 6 road_b
    (5, 0, 900, 0), (5, 9, 900, 0), (5, 18, 0, END),                                                         # 9 road_d
    (6, 0, 1000, 0), (6, 10, 600, 0), (6, 16, 0, END),                                                       # 12 road_e
    (7, 10, 1000, BACK), (7, 0, 0, BACK | END),                                                              # 15 road_f
    (8, 0, 330, 0), (9, 0, 300, SWIM), (9, 3, 0, SWIM | END),                                                # 17 road_g
    (10, 0, 300, 0), (10, 3, 0, END), (11, 0, 300, 0), (11, 3, 0, END),                                      # 20 road_h
    (12, 0, 300, ONE_WAY), (12, 3, 0, END), (13, 5, 500, BACK), (13, 0, 0, BACK | END),                      # 24 road_i
    (15, 0, 800, 0), (16, 0, 800, 0), (17, 0, 800, 0), (17, 8, 0, END),                                      # 28 road_j
    (18, 0, 800, 0), (19, 0, 800, 0), (20, 0, 800, 0), (20, 8, 0, END),                                      # 32 road_k
]
# (place, units to the next, marks)
JUNCTIONS = [
    (0, 1500, 0), (2, 500, 0), (3, 500, 0), (4, 500, 0), (5, 0, 0),                                          # 0 road_a
    (6, 800, 0), (7, 400, ALONG), (8, 0, 0),                                                                 # 5 road_b
    (9, 900, 0), (10, 900, 0), (11, 0, 0),                                                                   # 8 road_d
    (12, 1600, 0), (14, 0, 0),                                                                               # 11 road_e
    (15, 1000, 0), (16, 0, 0),                                                                               # 13 road_f
    (17, 630, 0), (19, 0, 0),                                                                                # 15 road_g
    (20, 300, 0), (21, 0, 0), (22, 300, 0), (23, 0, 0),                                                      # 17 road_h
    (24, 300, ALONG), (25, 0, 0), (26, 500, 0), (27, 0, 0),                                                  # 21 road_i
    (28, 2400, 0), (31, 0, 0),                                                                               # 25 road_j
    (32, 2400, 0), (35, 0, 0),                                                                               # 27 road_k
]
# (junction, junction, how far): the crossing, the point beside it, the sample beside it, the shared points, the run's ends
JOINS = [(1, 9, 0), (2, 5, 200), (3, 13, 200), (18, 19, 100), (21, 23, 0), (22, 24, 0), (25, 27, 100), (26, 28, 100)]
CHAINS = 12


def stretches(routes=None, rows=None, points=None):
    """a stretches table's bytes"""
    names = routes or ROUTES
    counts = points or POINTS
    return fx.table([(n, 1000 + k, 20 + k, counts[k]) for k, n in enumerate(names)], rows or STRETCHES)


def spot(place, rows=None):
    return (rows or STRETCHES)[place[0]][4][place[1]]


def table(places, junctions, joins, chains, stretches_table, spots=None, join=256, version=VERSION, magic=MAGIC):
    """PLACES, JUNCTIONS and JOINS (as above, a join once) as a table beside STRETCHES_TABLE. SPOTS: each place's x, y,
    z, else its stretch's sample."""
    both = sorted([(a, b, far) for a, b, far in joins] + [(b, a, far) for a, b, far in joins])
    held = b''
    for k, (place, units, marks) in enumerate(junctions):
        held += struct.pack('>HHHH', place, units, sum(a < k for a, _, _ in both), marks)
    for _, b, far in both:
        held += struct.pack('>HH', b, far + join)
    rows = b''
    for k, p in enumerate(places):
        x, y, z = spots[k] if spots else spot(p)
        rows += struct.pack('>hhhHHH', (x + UNIT // 2) // UNIT, (y + UNIT // 2) // UNIT, z, p[2], p[0], p[1] | p[3])
    count, = struct.unpack_from('>I', stretches_table, 16)
    own, = struct.unpack_from('>I', stretches_table, 28)
    return struct.pack('>4sHHIIIIIIII', magic, version, join, len(places), len(junctions), len(both), chains, count, own,
                       fx.fnv1a(held), fx.fnv1a(rows)) + held + rows


def separate(chains):
    """a table of so many roads of two places each, none joined"""
    spots = [(200 * (k // 2 % 100) + 100 * (k % 2), 1000 * (k // 200), 76) for k in range(2 * chains)]
    return table([(0, 0, 100, 0), (0, 1, 0, END)] * chains, [(k, 100 * (1 - k % 2), 0) for k in range(2 * chains)], [],
                 chains, stretches(), spots)


def small():
    return table(PLACES, JUNCTIONS, JOINS, CHAINS, stretches())


def plan_bytes(junctions, joins):
    """one plan's block: 4344 of its own, 18 bytes a junction, 4 a join row (two a join), 4092 to read the places in"""
    return 4344 + 18 * junctions + 8 * joins + 4092


def rehash(data):
    """DATA with both its hashes written again, as its counts lay it out"""
    data = bytearray(data)
    junctions, joins = struct.unpack_from('>II', data, 12)
    at = HEADER + JUNCTION * junctions + JOIN * joins
    struct.pack_into('>II', data, 32, fx.fnv1a(data[HEADER:at]), fx.fnv1a(data[at:]))
    return bytes(data)


def variants():
    """name -> (bytes or None for no file, the reader's code): one thing of the good table changed each, its hashes
    written again where a hash is not the thing, so the refusal is the one named"""
    g = small()
    nj, nr = len(JUNCTIONS), 2 * len(JOINS)
    at_joins = HEADER + JUNCTION * nj
    at_places = at_joins + JOIN * nr
    out = {'good': (g, 'OK'), 'missing': (None, 'MISSING')}

    def put(at, fmt, *value, data=g):
        d = bytearray(data)
        struct.pack_into(fmt, d, at, *value)
        return bytes(d)

    def junction(k, at, value, data=g):
        return rehash(put(HEADER + JUNCTION * k + at, '>H', value, data=data))

    def join(r, *value):
        return rehash(put(at_joins + JOIN * r, '>HH', *value))

    def place(k, at, value, data=g):
        return rehash(put(at_places + PLACE * k + at, '>H', value, data=data))
    out['short'] = (g[:39], 'SHORT')
    out['not_a_table'] = (b'AWVS' + g[4:], 'NOT_A_TABLE')
    out['old'] = (put(4, '>H', 0), 'OLD')
    out['newer'] = (put(4, '>H', 2), 'NEWER')
    out['counts_join_0'] = (put(6, '>H', 0), 'COUNTS')
    out['counts_one_place'] = (put(8, '>I', 1), 'COUNTS')
    out['counts_places_over'] = (put(8, '>I', 0xFFFF), 'COUNTS')
    out['counts_one_junction'] = (put(12, '>I', 1), 'COUNTS')
    out['counts_junctions_over'] = (put(12, '>I', len(PLACES) + 1), 'COUNTS')
    out['counts_odd_joins'] = (put(16, '>I', nr - 1), 'COUNTS')
    out['counts_joins_over'] = (put(16, '>I', 0x10000), 'COUNTS')
    out['counts_no_chain'] = (put(20, '>I', 0), 'COUNTS')
    out['counts_chains_over'] = (put(20, '>I', nj // 2 + 1), 'COUNTS')
    out['counts_no_stretch'] = (put(24, '>I', 0), 'COUNTS')
    out['size_more'] = (g + b'\0', 'SIZE')
    out['size_less'] = (g[:-1], 'SIZE')
    big = (131072 - 4344 - 4092) // 18 + 1        # one junction more than a plan's most
    out['big'] = (struct.pack('>4sHHIIIIIIII', MAGIC, 1, 256, big, big, 0, 1, len(STRETCHES), 0, 0, 0) +
                  bytes((JUNCTION + PLACE) * big), 'BIG')
    # whole and good but for that: 3500 roads of two places, whose rows, search and buffer alone would fit
    out['big_with_its_own'] = (separate(3500), 'BIG')
    out['pair_hash'] = (put(28, '>I', 12345), 'PAIR')
    out['pair_stretches'] = (put(24, '>I', len(STRETCHES) + 1), 'PAIR')
    out['hash_held'] = (put(HEADER + 3, 'B', g[HEADER + 3] ^ 1), 'HASH')
    out['hash_places'] = (put(at_places + 5, 'B', g[at_places + 5] ^ 1), 'HASH')
    out['junction_first_place'] = (junction(0, 0, 1), 'JUNCTION_BAD')
    out['junction_place_not_on'] = (junction(2, 0, 2), 'JUNCTION_BAD')
    out['junction_place_over'] = (junction(nj - 1, 0, len(PLACES)), 'JUNCTION_BAD')
    out['junction_gap'] = (junction(5, 0, 7), 'JUNCTION_BAD')                  # places after a chain's end
    out['junction_joins_back'] = (junction(4, 4, 0), 'JUNCTION_BAD')
    out['junction_joins_over'] = (junction(nj - 1, 4, nr + 1), 'JUNCTION_BAD')
    out['junction_marks'] = (junction(0, 6, 4), 'JUNCTION_BAD')
    out['junction_no_way'] = (junction(6, 6, ALONG | AGAINST), 'JUNCTION_BAD')
    out['junction_end_marked'] = (junction(4, 6, ALONG), 'JUNCTION_BAD')
    out['junction_alone'] = (junction(5, 2, 0), 'JUNCTION_BAD')                # a chain of one junction
    out['junction_last_goes_on'] = (junction(nj - 1, 2, 9), 'JUNCTION_BAD')
    out['junction_chains'] = (put(20, '>I', CHAINS - 1), 'JUNCTION_BAD')
    out['join_over'] = (join(0, nj, 256), 'JOIN_BAD')
    out['join_itself'] = (join(0, 1, 256), 'JOIN_BAD')
    out['join_costs_less'] = (join(0, 9, 255), 'JOIN_BAD')
    out['join_far'] = (join(0, 9, 513), 'JOIN_BAD')
    out['join_one_side'] = (join(0, 10, 256), 'JOIN_BAD')
    out['join_other_cost'] = (join(0, 9, 257), 'JOIN_BAD')
    # junction 1's one row given to junction 0: the joins of 0 and 1 and their other ends no longer agree
    out['join_not_its_own'] = (junction(1, 4, 1), 'JOIN_BAD')
    # one join more on junction 1, to 5 and to 9 the wrong way round
    turned = bytearray(table(PLACES, JUNCTIONS, sorted(JOINS + [(1, 5, 200)]), CHAINS, stretches()))
    a, b = turned[at_joins:at_joins + 4], turned[at_joins + 4:at_joins + 8]
    turned[at_joins:at_joins + 8] = b + a
    out['join_order'] = (rehash(turned), 'JOIN_BAD')
    turned[at_joins:at_joins + 8] = b + b
    out['join_twice'] = (rehash(turned), 'JOIN_BAD')
    out['place_bit_15'] = (place(0, 10, 0x8000), 'PLACE_BAD')
    out['place_stretch_over'] = (place(5, 8, len(STRETCHES)), 'PLACE_BAD')
    out['place_no_units'] = (place(1, 6, 0), 'PLACE_BAD')
    out['place_units_not_the_junctions'] = (place(1, 6, 501), 'PLACE_BAD')
    out['place_end_units'] = (place(5, 6, 7), 'PLACE_BAD')
    out['place_ends_early'] = (place(1, 10, END), 'PLACE_BAD')
    out['place_one_way_not_the_junctions'] = (place(1, 10, ONE_WAY), 'PLACE_BAD')
    out['place_other_way'] = (place(7, 10, ONE_WAY | BACK), 'PLACE_BAD')
    out['place_sample_not_on'] = (place(2, 10, 0), 'PLACE_BAD')
    out['place_back_sample_up'] = (place(16, 10, 10 | BACK | END), 'PLACE_BAD')
    out['place_turns'] = (place(2, 10, 5 | BACK), 'PLACE_BAD')
    return out


def large(pairs=38, rows=13, columns=6, legs=35, leg=930, step=93):
    """A stretches table of about three times the routes the repository began with: PAIRS of roads to the north that run
    200 apart, and ROWS x COLUMNS roads to the east across them (every other row half a road on), LEGS legs of LEG units each. Returns (bytes, routes)."""
    names, points, out = [], [], []
    apart = 5000

    def road(name, x, y, dx, dy):
        for k in range(legs):
            at = (x + dx * leg * k, y + dy * leg * k)
            out.append((len(names), k + 1, k + 2, 0, line(at[0], at[1], at[0] + dx * leg, at[1] + dy * leg, 76, step)))
        names.append(name)
        points.append(legs + 1)
    for i in range(pairs):
        road('north_%d' % i, apart * i - 90000, -60000, 0, 1)
        road('north_%d_beside' % i, apart * i - 90000 + 200, -60000 + leg // 2, 0, 1)
    for j in range(rows):
        for c in range(columns):
            road('east_%d_%d' % (j, c), (legs * leg + 400) * c - 90300 + j % 2 * legs * leg // 2, 2500 * j - 59800, 1, 0)
    return stretches(names, out, points), len(names)
