# SPDX-License-Identifier: GPL-3.0-only
"""The plants that grow on another object and the builder's answers for them (config/flora-support.json,
docs/EXTERNAL_HARVEST_MODELS.md "Plants on trees"):

- mesh_hosts: a tree, log or other plant a bracket fungus sits on in the original is drawn as a mesh, never as a flat
  sprite (a sprite has no trunk surface for the fungus to sit on);
- the seat rule: a fungus that touches its support in the original touches the support the build draws. The image
  step measures every fungus on its own CHIM world (tools/chim/flora_support_audit.py, run by tools/build_aga.py
  flora_support_check) and seats each one that the reduced support no longer touches, along the original support's
  surface normal; the harvest catalogues place each plant with that seat (plant_shift, measured_seats);
- seats: shifts (original units) measured on earlier builds; the image keeps a seat that still holds, and a step
  without a CHIM world (the harvest step's own catalogues) places the plants with them.

The table is measured by tools/chim/flora_support_audit.py on a build (--write-config) and checked by it on every
build (FLORA-FLOATING-DEV1-66, HARVEST-HYPHA-FACIA-FLOATING-65, FUNGI-FLOATING-62)."""
import json
from functools import lru_cache
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / 'config' / 'flora-support.json'
MAX_SHIFT = 256.0            # original units per axis
REPORT_FORMAT = 'AmiWind flora support audit 2'


def _shift(values, number):
    shift = tuple(float(v) for v in values)
    if len(shift) != 3 or max(abs(v) for v in shift) > MAX_SHIFT:
        raise ValueError('Flora seat out of range for reference %s' % number)
    return shift


@lru_cache(maxsize=None)
def _load(path=str(CONFIG)):
    p = Path(path)
    if not p.is_file():
        return {}, frozenset(), {}
    data = json.loads(p.read_text(encoding='utf-8'))
    if data.get('format') != 'AmiWind flora support 1':
        raise ValueError('Unrecognised flora support table: ' + str(p))
    seats = {}
    for row in data.get('seats', ()):
        seats[int(row['reference'])] = _shift(row['shift'], row.get('reference'))
    hosts = frozenset(int(row['reference']) for row in data.get('mesh_hosts', ()))
    known = {}
    for row in data.get('known_floating', ()):
        if not str(row.get('reason', '')).strip():
            raise ValueError('A known floating plant needs its reason: %s' % row.get('reference'))
        known[int(row['reference'])] = row['reason']
    return seats, hosts, known


def seats():
    """{original reference number: (dx, dy, dz) in original units} of the seated plants."""
    return dict(_load()[0])


def seat(number):
    return _load()[0].get(int(number))


def plant_shift(number, measured=None):
    """The shift (original units) a plant is placed with: its seat in measured (an image's seats, measured_seats) when
    it has one there, else its seat in the table, else None (its original pose)."""
    if measured:
        found = measured.get(int(number))
        if found is not None:
            return found
    return seat(number)


def measured_seats(path):
    """{reference number: (dx, dy, dz)} of the seats an image's flora support check measured on its CHIM world (its
    report, OUT/flora-support.json "seats"), or None when there is no report (no CHIM world: the table's seats)."""
    p = Path(path)
    if not p.is_file():
        return None
    data = json.loads(p.read_text(encoding='utf-8'))
    if data.get('format') != REPORT_FORMAT:
        raise ValueError('Unrecognised flora support report (expected %s): %s' % (REPORT_FORMAT, p))
    return {int(number): _shift(values, number) for number, values in data.get('seats', {}).items()}


def mesh_hosts():
    """Original reference numbers of the supports (trees, logs, other plants) drawn as a mesh because a plant grows on
    them."""
    return _load()[1]


def known_floating():
    """{original reference number: reason} of plants the check reports but does not fail on (each with its reason)."""
    return dict(_load()[2])
