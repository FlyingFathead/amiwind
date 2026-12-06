# SPDX-License-Identifier: GPL-3.0-only
"""What the script compiler reads from the game data: scripts, globals, sounds, start scripts, the records that
carry a script and the placed references of those records.

Masters load in order (Morrowind, Tribunal, Bloodmoon); a later master's record with the same id replaces the
earlier one, as in the game. Placed references are read from Morrowind.esm (Vvardenfell, the world the image has);
the add-ons' own placements are keyed by their load-order index (addon_key, since v0.0.63) and kept apart
(addon_references): an image binds them only for the add-on worlds it carries (compiler.bindings ADDONS).
"""
import hashlib
import math
import re
import struct
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
from mwad.esm import records, subrecords, string  # noqa: E402
from mwad.dialogue import conditions as dialogue_conditions  # noqa: E402

MASTERS = ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm')
# MWSCRIPT-ADDON-ATTACH-62 (v0.0.63): an add-on placement's reference key = its file's place in MASTERS x this + its
# number: 2^22 keeps three masters' keys below 2^24, exact in the engine's float aw_ref (the masters' numbers are far
# below 2^22); Morrowind.esm's keys are its numbers, unchanged. The world builder stamps the same key when it converts
# Mournhold or Solstheim.
ADDON_KEY_STRIDE = 1 << 22
# The global script the game always runs (OpenMW 0.51 apps/openmw/mwscript/globalscripts.cpp GlobalScripts::addStartup
# adds "main" before the masters' start scripts). A new game sets CharGenState to 1 (OpenMW mwworld/worldimp.cpp
# startNewGame); Main's block under that test starts the new game's run-once scripts (Startup, whose ->Disable lines
# take the Dreamers, the falling mage and the quest characters out of the world, and VampireCheck).
MAIN_SCRIPT = 'main'
_TARGET = r'(?:"([^"]+)"|([^\s"]+))'
_START = re.compile(r'^startscript[\s,]+' + _TARGET + r'$', re.I)
_DISABLE = re.compile(r'^' + _TARGET + r'\s*->\s*disable$', re.I)
_NEW_GAME_TEST = re.compile(r'^if\s*\(?\s*chargenstate\s*==\s*1\s*\)?$', re.I)


def _statements(text):
    """The script's statements: comments cut, blanks dropped, spaces folded."""
    out = []
    for line in (text or '').splitlines():
        line = re.sub(r'\s+', ' ', line.split(';', 1)[0]).strip()
        if line:
            out.append(line)
    return out


def _target(match):
    return (match.group(1) or match.group(2)).strip()


def new_game_scripts(text):
    """The folded names Main starts inside its `if ( CharGenState == 1 )` block (any depth inside it), in order:
    the scripts a new game starts once. [] when Main has no such block."""
    names, depth, inside = [], 0, None
    for line in _statements(text):
        low = line.casefold()
        if re.match(r'^if\b', low):
            depth += 1
            if inside is None and _NEW_GAME_TEST.match(line):
                inside = depth
            continue
        if re.match(r'^endif\b', low):
            if inside is not None and depth == inside:
                inside = None
            depth = max(0, depth - 1)
            continue
        match = _START.match(line)
        if inside is not None and match and _target(match).casefold() not in names:
            names.append(_target(match).casefold())
    return names


_WEATHER = re.compile(r'^changeweather[\s,]+' + _TARGET + r'[\s,]+(\d+)$', re.I)


def selected_regions(region_records, masters=None):
    """The folded region ids that live in the build's masters (MASTERS, else mwad.masters.selected_masters: the
    environment variable AMIWIND_MASTERS, which tools/build.py sets from --dlc / --no-dlc; the base game alone by
    default): REGION_RECORDS [(master, folded id, deleted)] in load order, a later deleted record removing the id, as
    the merged master the world UI stage reads (mwad.masters.master_path) has them (v0.0.68, REGION-INDEX-BASE-ONLY-68)."""
    from mwad.masters import selected_masters
    chosen = {m.casefold() for m in selected_masters(masters)}
    live = set()
    for master, ident, deleted in region_records:
        if master.casefold() not in chosen:
            continue
        if deleted:
            live.discard(ident)
        else:
            live.add(ident)
    return live


def region_catalogue(data):
    """The folded region ids in the image's region catalogue order, the one list the region index comes from: the index a
    compiled ChangeWeather or ModRegion hands the engine (codegen.hostcall), the new game's weather rows (awms NGWE) and
    the console's region table (awms RGNS, v0.0.68, MW-CONSOLE-COMMANDS-62: ChangeWeather and ModRegion typed on the
    console). The catalogue is world/region-names.awn and world/region-weather.aww (tools/prepare_world_ui.py
    region_names, region_weather: the sorted region ids of the build's merged masters, mwad.masters.master_path); a region
    it lacks has no index. DATA.base_regions holds the ids of those masters (selected_regions)."""
    return sorted(getattr(data, 'base_regions', ()) or ())


def new_game_weather(text):
    """[(folded region, weather)] of a script's ChangeWeather lines with a constant weather, in order (v0.0.63,
    OPENING-WEATHER-NOT-CLOUDY-63: CharGen's "ChangeWeather Bitter Coast Region 1", which AmiWind's own opening carries)."""
    out = []
    for line in _statements(text):
        m = _WEATHER.match(line)
        if m:
            out.append((_target(m).casefold(), int(m.group(3))))
    return out


# The player's control switches the scripts set (OpenMW 0.51 mwscript/controlextensions.cpp OpSetControl,
# miscextensions.cpp OpEnableTeleporting and OpEnableLevitation): each switch's bit, the engine's own
# (engine/aga/src/aw_story.h enum aw_control; tests/test_mwscript_new_game.py keeps the two equal).
CONTROL_BITS = {'playercontrols': 1, 'playerfighting': 2, 'playerjumping': 4, 'playerlooking': 8, 'playermagic': 16,
                'playerviewswitch': 32, 'vanitymode': 64, 'teleporting': 128, 'levitation': 256}
_CONTROL = re.compile(r'^(?:' + _TARGET + r'\s*->\s*)?(enable|disable)(' + '|'.join(CONTROL_BITS) + r')$', re.I)


def control_switch_calls(text):
    """[(bit, on, depth)] of a script's control switch calls in order (Enable/DisablePlayerControls, -Fighting,
    -Jumping, -Looking, -Magic, -ViewSwitch, Enable/DisableVanityMode, -Teleporting, -Levitation), with the depth of
    if blocks each stands in (0: outside every if). A reference before the call (player->DisablePlayerControls)
    changes nothing: the switches are the player's."""
    out, depth = [], 0
    for line in _statements(text):
        low = line.casefold()
        if re.match(r'^if\b', low):
            depth += 1
            continue
        if re.match(r'^endif\b', low):
            depth = max(0, depth - 1)
            continue
        m = _CONTROL.match(line)
        if m:
            out.append((CONTROL_BITS[m.group(4).casefold()], m.group(3).casefold() == 'enable', depth))
    return out


def new_game_controls(text):
    """(off, on): the bit masks of the control switches a run-once script's lines outside every if block leave off
    and on, the last call of each switch counting (v0.0.66, OPENING-FIGHTING-ON-BEFORE-PAPERS-66: CharGen's
    DisablePlayerControls, -Jumping, -ViewSwitch, VanityMode, -Fighting, -Magic, which AmiWind's own opening carries)."""
    off = on = 0
    for bit, enable, depth in control_switch_calls(text):
        if depth:
            continue
        if enable:
            on, off = on | bit, off & ~bit
        else:
            off, on = off | bit, on & ~bit
    return off, on


def unconditional_disables(text):
    """The folded ids of a script's `ID->Disable` lines outside every if block, in order (what a run-once script such
    as Startup always disables)."""
    out, depth = [], 0
    for line in _statements(text):
        low = line.casefold()
        if re.match(r'^if\b', low):
            depth += 1
        elif re.match(r'^endif\b', low):
            depth = max(0, depth - 1)
        elif depth == 0:
            match = _DISABLE.match(line)
            if match and _target(match).casefold() not in out:
                out.append(_target(match).casefold())
    return out
# Record types that may name a script (SCRI) and be placed in a cell.
SCRIPTED = ('ACTI', 'ALCH', 'APPA', 'ARMO', 'BOOK', 'CLOT', 'CONT', 'CREA', 'DOOR', 'INGR', 'LIGH', 'LOCK', 'MISC',
            'NPC_', 'PROB', 'REPA', 'WEAP', 'STAT')
# The placements events.py reads: the actors and the objects an actor can stand on.
PLACEMENT_TYPES = ('NPC_', 'CREA', 'ACTI', 'STAT', 'CONT', 'DOOR')
# The records that hold items (NPCO): their items' scripts run while the holder's area is loaded (bindings, BIND_HELD)
HOLDERS = ('CONT', 'NPC_', 'CREA')
# The placed objects OpenMW animates with their model's own keyframes (mwclass useAnim: activators, containers, doors,
# lights; the actors have their own): an idle group's sound keys play at the object (objectsound.py)
ANIMATED = ('ACTI', 'CONT', 'DOOR', 'LIGH')
# Records kept whole for the actor table (actors.py): the actors, what their stats come from, what they carry, and
# the birthsigns, whose spells the character windows list and the new character gets (CHARGEN-ABILITY-DESCRIPTIONS-STOP-67).
RECORD_TAGS = ('NPC_', 'CREA', 'RACE', 'CLAS', 'SKIL', 'WEAP', 'ARMO', 'CLOT', 'LEVI', 'SPEL', 'FACT', 'GMST',
               'ALCH', 'APPA', 'BOOK', 'INGR', 'LIGH', 'LOCK', 'MISC', 'PROB', 'REPA', 'MGEF', 'ENCH', 'BSGN')


def _text(data):
    return string(data, errors='replace')


def _deleted(flags, parts):
    return bool(flags & 0x20) or any(t == 'DELE' for t, _ in parts)


def _model(data):
    """A record's MODL as the asset paths are keyed (mwad.audit normpath: forward slashes, lower case)."""
    return _text(data).replace('\\', '/').lower()


class Script:
    __slots__ = ('id', 'master', 'text', 'source_bytes', 'original_bytes', 'counts', 'local_names', 'sha256')

    def __init__(self, ident, master, text, source_bytes, original_bytes, counts, local_names):
        self.id, self.master, self.text = ident, master, text
        self.source_bytes, self.original_bytes = source_bytes, original_bytes
        self.counts, self.local_names = counts, local_names
        self.sha256 = hashlib.sha256(text.encode('cp1252', 'replace')).hexdigest()


class GameData:
    def __init__(self):
        self.scripts = {}          # folded id -> Script (the winning record)
        self.scripts_by_master = {m: [] for m in MASTERS}   # every SCPT record each master holds
        self.globals = {}          # folded name -> (type letter, initial value, spelling)
        self.sounds = {}           # folded SOUN id -> {'id', 'file', 'volume', 'min', 'max', 'master'}
        self.start_scripts = []    # folded script ids (SSCR), in order
        self.new_game = []         # folded script ids Main starts when a new game begins (new_game_scripts)
        self.bases = {}            # folded record id -> (type, folded script id)
        # SOUND-MARKERS-58 (v0.0.70): folded LIGH id -> (folded SOUN id, LHDT flags) of every light record with a sound
        # (SNAM), the last master's record winning; a placed one not off by default (flag 0x20) loops it (the LSND rows)
        self.light_sounds = {}
        # ACTIVATOR-OWN-SOUND-SILENT-70 (v0.0.70): folded id -> the model (MODL, mwad normpath) of every activator,
        # container, door and light record, the last master's record winning: the kinds OpenMW animates (useAnim), whose
        # model's idle group may carry sound keys (objectsound.py, the OSND rows)
        self.object_models = {}
        # REGION-AMBIENT-SOUNDS-SILENT-70 (v0.0.70): folded REGN id -> [(the sound id as written, chance 0..100)] of its
        # SNAM list in record order, the last master's record winning (regionsound.py, the RSND rows)
        self.region_sounds = {}
        self.references = []       # Morrowind.esm placed refs whose base has a script (its final one; load())
        self._placed_mw = []       # every Morrowind.esm placed ref with a record, bound after the last master
        self._placed_addon = []    # the add-ons' own placed refs with a record (MWSCRIPT-ADDON-ATTACH-62)
        self.addon_references = []  # those whose record has a script, keyed by load order (load(), addon_key)
        self.addon_refs_unkeyed = 0  # add-on placements whose file is not loaded or whose number is too large
        self.master_lists = {}     # master -> its own MAST list (the TES3 header)
        self.reference_counts = {m: 0 for m in MASTERS}     # placed scripted references per master
        self.object_refs = {}      # folded base id -> [reference numbers] (Morrowind.esm, every placed ref)
        # EXPANSION-TABLES-BASE-ONLY-66, seen again 2026-11-20 (the Black Dart gang of Old Mournhold: Temple Sewers
        # West): folded base id -> [merged reference keys] of the add-ons' own placements with a record, so a script
        # naming an object only an expansion places (torch_lever's "Black Dart Gilur"->SetHealth 25) reaches it
        # (codegen.Program.object); object_refs above stays Morrowind.esm's for its other readers
        self.addon_object_refs = {}
        # the cell each placed actor (an NPC_ or CREA reference of Morrowind.esm) stands in: reference number -> the
        # folded interior cell id, or None outdoors (PositionCell's visitors, codegen.Program.visitor)
        self.actor_cells = {}
        self.object_cells = {}     # any other placed object's interior cell: reference number -> folded cell id
        # Morrowind.esm placed actors and the objects they can stand on (events.py, SCRIPTED-EVENT-FALLING-MAGE-61):
        # reference number -> (base type, folded id, cell, x, y, z in game units)
        self.placements = {}
        self.cells = []            # interior cell names (folded) in first-seen order
        self.master_sha256 = {}
        self.gmst = {}             # folded float game settings
        self.interior_ids = []     # [(master, [interior cell ids])] (tools/cell_numbers.py)
        self.interior_numbers = {} # folded interior cell id -> its stable number (_aw_cell_int)
        # GETWATERLEVEL-COLUMN-NOT-ROOM-67 (v0.0.68): every interior cell's water, the last master's record of it
        # winning: folded cell id -> {'water': the flag (CELL flags 0x02), 'level': the original's units}. Rule from
        # OpenMW components/esm3/loadcell.cpp Cell::loadCell (lines 129-159): the level comes from INTV (whole) or WHGT
        # (a float, a non-finite one ignored), the later sub-record winning; a later master's record of the cell
        # keeps the earlier level unless it gives one; never given, the level is 0 (Cell::blank). awms.water_rows.
        self.interior_water = {}
        self.exteriors = {}        # (x, y) -> (cell name, folded region id) of every exterior CELL record
        self.regions = {}          # folded REGN id -> its name
        self.topics = {}           # folded DIAL topic id (type 0) -> its name
        # the dialogue's result scripts (INFO BNAM) with the speaker each names (ONAM, folded; '' any speaker), in
        # first-seen order: compiled as scripts of their own (compiler.py, DIALOGUE-COMPLETE-58)
        self.results = {}
        # DBG-AW-ENDGAME-START-72: every result's INFO id (INAM) -> (folded topic, folded speaker, result text), and the
        # journals (DIAL type 4): folded id -> (its spelling, {the stage indexes its INFO records give, DATA offset 4});
        # the generated endgame start (endgamestart.py) names its every line by them
        self.result_infos = {}
        self.journals = {}
        self.default_cell_name = 'Wilderness'   # GMST sDefaultCellname: an exterior with no name and no region
        # the records the actor table reads (tools/mwscript/actors.py): {tag: {folded id: [(sub, data)]}}, the last
        # master wins; SKIL by its INDX number; a deleted record removes the earlier one
        self.records = {tag: {} for tag in RECORD_TAGS}
        self.levelled_lists = {}   # folded LEVC id -> [folded ids it names] (MWSCRIPT-UNPLACED-ATTACH-62)
        # MWSCRIPT-INVENTORY-HITONME-62: what each container, NPC and creature record holds (NPCO, the last master's
        # record wins): folded holder id -> [folded item ids] in record order; and the Morrowind.esm placed references
        # of those three types: [{'reference', 'id' (folded), 'type', 'interior', 'cell', 'position'}]
        self.holdings = {}
        self.holder_refs = []
        # EXPANSION-HELD-ITEMS-66 (v0.0.67): the add-ons' own placed containers, NPCs and creatures, keyed by their
        # load order as addon_references (addon_key), each with its 'master': their held items are bound only for the
        # add-on worlds an image carries (compiler.held_bindings ADDONS)
        self.addon_holder_refs = []
        # MWSCRIPT-INERT-SEEN-62: the folded local names the dialogue's Local and NotLocal filters read (from the
        # speaker's script, at run time): a script setting one is not inert (compiler.dialogue_read_slots)
        self.dialogue_locals = set()
        # the folded REGN ids of the masters the build selects: sorted, their places are the region catalogue's indexes
        # the engine's weather uses (tools/prepare_world_ui.py region_names / region_weather; ChangeWeather, ModRegion).
        # v0.0.68 (REGION-INDEX-BASE-ONLY-68): worked out at the end of load() from region_records and the build's
        # selection (mwad.masters.selected_masters), the masters the world UI stage merges its master from; until
        # v0.0.68 it held Morrowind.esm's alone, while since v0.0.66-dev4 the world UI writes the tables from the
        # merged masters (all sixteen regions of the three), so a script's region index named another region
        self.base_regions = set()
        # (master, folded id, deleted) of every REGN record, in load order
        self.region_records = []
        # v0.0.68 (MW-CONSOLE-COMMANDS-62): folded REGN id -> the id as its record writes it (Sheogorad, Molag Mar Region:
        # the id, not the display name, is what ChangeWeather and ModRegion name), for the console's region table
        self.region_ids = {}
        # TRAPS-WHEN-OPENED-63: the trap spells placed references name (TNAM), folded id -> id, first-seen order: the
        # actor table gives each an ASPT row, so the engine casts a trap with the spell code (actors.py)
        self.trap_spells = {}

    @property
    def levelled_actors(self):
        """The folded record ids any levelled creature list names (a list inside a list names no actor itself)."""
        return sorted({n for names in self.levelled_lists.values() for n in names})

    def sound_range(self, soun):
        """(min, max) hearing distance of a SOUN record in game units: its bytes times the game settings
        fAudioMinDistanceMult/fAudioMaxDistanceMult, the defaults when both are 0 (rule from OpenMW
        apps/openmw/mwsound/soundbuffer.cpp; the values are the game data's own GMSTs). The rule is hearing.py's."""
        from .hearing import sound_range
        return sound_range(self.gmst, soun)

    def load(self, data_files, masters=MASTERS):
        from mwad.paths import child_ci
        for name in masters:
            path = child_ci(Path(data_files), name, required=False)
            if path is None:
                continue
            raw = path.read_bytes()
            self.master_sha256[name] = hashlib.sha256(raw).hexdigest()
            self._master(name, raw)
            from cell_numbers import interior_cell_ids
            self.interior_ids.append((name, interior_cell_ids(raw)))
        self.base_regions = selected_regions(self.region_records)
        from cell_numbers import number_cells
        # the stable interior numbers the builder stamps into each room map (_aw_cell_int, tools/cell_numbers.py)
        self.interior_numbers = {r['cell'].casefold(): r['number'] for r in number_cells(self.interior_ids)}
        main = self.scripts.get(MAIN_SCRIPT)
        self.new_game = new_game_scripts(main.text) if main else []
        # the Morrowind.esm placements with their records' final scripts (MWSCRIPT-LATER-MASTER-SCRIPT-61)
        self.references = []
        for r in self._placed_mw:
            base = self.bases.get(r['id'].casefold())
            if base and base[1]:
                self.references.append(dict(r, type=base[0], script=base[1]))
        # MWSCRIPT-ADDON-ATTACH-62: the add-ons' own placements, keyed by their load-order index, with their records'
        # final scripts; bound only for the add-on worlds an image carries (compiler.bindings ADDONS)
        self.addon_references = []
        for r in self._placed_addon:
            base = self.bases.get(r['id'].casefold())
            if base and base[1]:
                self.addon_references.append(dict(r, type=base[0], script=base[1]))
        return self

    def addon_key(self, master, number):
        """The reference key of an add-on's placement NUMBER (its FRMR): the owning file is the add-on itself (top byte
        0) or its k-th master (top byte k); the key is that file's place in MASTERS times ADDON_KEY_STRIDE plus the
        low bits, so Morrowind.esm's references keep their numbers and every key stays exact in the engine's float
        aw_ref field (below 2^24). None when that file is not loaded or the number is too large for the stride."""
        top, low = number >> 24, number & 0xFFFFFF
        if top == 0:
            owner = master
        else:
            masts = self.master_lists.get(master, [])
            if top > len(masts):
                return None
            owner = next((m for m in MASTERS if m.casefold() == masts[top - 1].casefold()), None)
        if owner is None or low >= ADDON_KEY_STRIDE:
            return None
        return MASTERS.index(owner) * ADDON_KEY_STRIDE + low

    def _master(self, master, raw):
        pending_refs = []
        dial = None   # the topic the INFO records that follow belong to: (its id, its DATA type byte)
        for tag, flags, payload in records(raw):
            if tag == 'TES3':
                # MWSCRIPT-ADDON-ATTACH-62: the file's own master list (MAST, in order): a reference number's top
                # byte k > 0 names its k-th master (OpenMW components/esm3/loadcell.cpp adjustRefNum)
                self.master_lists[master] = [_text(d) for t, d in subrecords(payload) if t == 'MAST']
                continue
            if tag in RECORD_TAGS:
                parts = list(subrecords(payload))
                if tag in ('SKIL', 'MGEF'):              # keyed by INDX: these have no NAME
                    index = dict(parts).get('INDX', b'')
                    if len(index) == 4:
                        self.records[tag][struct.unpack('<i', index)[0]] = parts
                else:
                    ident = _text(dict(parts).get('NAME', b'')).casefold()
                    if _deleted(flags, parts):
                        self.records[tag].pop(ident, None)
                    elif ident:
                        self.records[tag][ident] = parts
            if tag == 'SCPT':
                parts = list(subrecords(payload))
                fields = dict(parts)
                head = fields.get('SCHD', b'')
                ident = _text(head[:32])
                counts = struct.unpack_from('<5I', head, 32) if len(head) >= 52 else (0, 0, 0, 0, 0)
                names = [n for n in fields.get('SCVR', b'').split(b'\0') if n]
                text = (fields.get('SCTX') or b'').decode('cp1252', 'replace')
                if _deleted(flags, parts):
                    self.scripts.pop(ident.casefold(), None)
                    continue
                s = Script(ident, master, text, len(fields.get('SCTX') or b''), len(fields.get('SCDT') or b''),
                           counts, [n.decode('cp1252', 'replace') for n in names])
                self.scripts[ident.casefold()] = s
                self.scripts_by_master[master].append(s)
            elif tag == 'GLOB':
                parts = list(subrecords(payload)); fields = dict(parts)
                name = _text(fields.get('NAME', b''))
                if _deleted(flags, parts):
                    self.globals.pop(name.casefold(), None); continue
                kind = _text(fields.get('FNAM', b'f'))[:1] or 'f'
                value = struct.unpack('<f', fields['FLTV'])[0] if len(fields.get('FLTV', b'')) == 4 else 0.0
                self.globals[name.casefold()] = (kind if kind in 'slf' else 'f', value, name)
            elif tag == 'SOUN':
                parts = list(subrecords(payload)); fields = dict(parts)
                ident = _text(fields.get('NAME', b''))
                if _deleted(flags, parts):
                    self.sounds.pop(ident.casefold(), None); continue
                data = fields.get('DATA', b'\0\0\0')
                self.sounds[ident.casefold()] = {'id': ident, 'file': _text(fields.get('FNAM', b'')),
                                                 'volume': data[0], 'min': data[1] if len(data) > 1 else 0,
                                                 'max': data[2] if len(data) > 2 else 0, 'master': master}
            elif tag == 'GMST':
                fields = dict(subrecords(payload))
                name = _text(fields.get('NAME', b''))
                if len(fields.get('FLTV', b'')) == 4:
                    self.gmst[name.casefold()] = struct.unpack('<f', fields['FLTV'])[0]
                elif name.casefold() == 'sdefaultcellname' and fields.get('STRV'):
                    self.default_cell_name = _text(fields['STRV'])
            elif tag == 'REGN':
                parts = list(subrecords(payload))
                fields = dict(parts)
                written = _text(fields.get('NAME', b''))
                ident = written.casefold()
                if ident:
                    self.regions[ident] = _text(fields.get('FNAM', b'')) or ident
                    self.region_ids[ident] = written
                    self.region_records.append((master, ident, 'DELE' in fields))
                    # REGION-AMBIENT-SOUNDS-SILENT-70: SNAM is a 32-byte sound id and a 1-byte chance (OpenMW
                    # components/esm3/loadregn.cpp SoundRef), in the record's order (the order the rolls walk)
                    if 'DELE' in fields:
                        self.region_sounds.pop(ident, None)
                    else:
                        self.region_sounds[ident] = [(_text(d[:32]), d[32]) for t, d in parts
                                                     if t == 'SNAM' and len(d) >= 33 and _text(d[:32])]
            elif tag == 'DIAL':
                # the dialogue topics (DATA type 0) AddTopic names and the dialogue window lists (v0.0.57)
                parts = list(subrecords(payload)); fields = dict(parts)
                ident = _text(fields.get('NAME', b''))
                kind = fields.get('DATA', b'\0')[:1]
                dial = (ident, kind)
                if ident and kind == b'\0':
                    if _deleted(flags, parts):
                        self.topics.pop(ident.casefold(), None)
                    else:
                        self.topics[ident.casefold()] = ident
            elif tag == 'INFO':
                parts = list(subrecords(payload)); fields = dict(parts)
                text = _text(fields.get('BNAM') or b'')    # as the dialogue table keeps it (mwad text)
                if text.strip() and not _deleted(flags, parts):
                    self.results.setdefault((_text(fields.get('ONAM', b'')).casefold(), text), None)
                    if dial:
                        self.result_infos[_text(fields.get('INAM', b''))] = (
                            dial[0].casefold(), _text(fields.get('ONAM', b'')).casefold(), text)
                if dial and dial[0] and dial[1] == b'\x04' and len(fields.get('DATA', b'')) >= 8 and \
                        not _deleted(flags, parts):
                    self.journals.setdefault(dial[0].casefold(), (dial[0], set()))[1].add(
                        struct.unpack_from('<i', fields['DATA'], 4)[0])
                if not _deleted(flags, parts):
                    for function, variable, _, _ in dialogue_conditions(parts):
                        if function in ('Local', 'NotLocal') and variable:
                            self.dialogue_locals.add(variable)
            elif tag == 'SSCR':
                fields = dict(subrecords(payload))
                ident = _text(fields.get('NAME', b'')).casefold()
                if ident and ident not in self.start_scripts:
                    self.start_scripts.append(ident)
            elif tag == 'LEVC':
                # MWSCRIPT-UNPLACED-ATTACH-62: the actors each levelled creature list can give (the last master's
                # record of a list wins; awms.levelled_actor_rows)
                parts = list(subrecords(payload)); fields = dict(parts)
                ident = _text(fields.get('NAME', b'')).casefold()
                if _deleted(flags, parts):
                    self.levelled_lists.pop(ident, None); continue
                self.levelled_lists[ident] = sorted({_text(d).casefold() for t, d in parts if t == 'CNAM'})
            elif tag in SCRIPTED:
                parts = list(subrecords(payload)); fields = dict(parts)
                ident = _text(fields.get('NAME', b''))
                if _deleted(flags, parts):
                    self.bases.pop(ident.casefold(), None); self.holdings.pop(ident.casefold(), None)
                    self.light_sounds.pop(ident.casefold(), None); self.object_models.pop(ident.casefold(), None)
                    continue
                self.bases[ident.casefold()] = (tag, _text(fields.get('SCRI', b'')).casefold())
                if tag in ANIMATED:
                    # ACTIVATOR-OWN-SOUND-SILENT-70: the model whose idle group's sound keys play (objectsound.py)
                    self.object_models[ident.casefold()] = _model(fields.get('MODL', b''))
                if tag == 'LIGH':
                    # SOUND-MARKERS-58: the light's own sound and its flags (LHDT: f32 weight, i32 value, time,
                    # radius, u32 colour, i32 flags; OpenMW components/esm3/loadligh.hpp)
                    sound = _text(fields.get('SNAM', b'')).casefold()
                    lhdt = fields.get('LHDT', b'')
                    if sound:
                        self.light_sounds[ident.casefold()] = (
                            sound, struct.unpack_from('<i', lhdt, 20)[0] if len(lhdt) >= 24 else 0)
                    else:
                        self.light_sounds.pop(ident.casefold(), None)
                if tag in HOLDERS:
                    self.holdings[ident.casefold()] = [_text(d[4:36]).casefold() for t, d in parts
                                                       if t == 'NPCO' and len(d) >= 36]
            elif tag == 'CELL':
                pending_refs.append(payload)
        for payload in pending_refs:
            self._cell(master, payload)

    def _interior_water(self, name, flags, parts):
        """GETWATERLEVEL-COLUMN-NOT-ROOM-67: the water of interior NAME from one CELL record's header (PARTS before its
        first reference): the flag from FLAGS, the level from INTV or WHGT (the later one winning, as OpenMW reads
        them), an earlier master's level kept when this record gives none."""
        row = self.interior_water.setdefault(name.casefold(), {'water': False, 'level': 0.0})
        row['water'] = bool(flags & 2)
        for tag, data in parts:
            if tag in ('FRMR', 'MVRF'):
                break
            if tag == 'INTV' and len(data) == 4:
                row['level'] = float(struct.unpack('<i', data)[0])
            elif tag == 'WHGT' and len(data) == 4:
                level = struct.unpack('<f', data)[0]
                if math.isfinite(level):
                    row['level'] = level

    def _cell(self, master, payload):
        parts = list(subrecords(payload))
        head = {}
        refs, ref, moved = [], None, False
        for tag, data in parts:
            if tag == 'MVRF':
                moved = True; ref = None; continue
            if tag == 'FRMR':
                if moved:
                    moved = False
                ref = {'number': struct.unpack('<I', data)[0]}
                refs.append(ref); continue
            if ref is None:
                head.setdefault(tag, data); continue
            if tag == 'NAME':
                ref['id'] = _text(data)
            elif tag == 'DATA' and len(data) == 24:
                ref['position'] = list(struct.unpack('<6f', data)[:3])
            elif tag == 'DELE':
                ref['deleted'] = True
            elif tag == 'TNAM':
                ref['trap'] = _text(data)
        for r in refs:
            if r.get('trap') and not r.get('deleted'):
                self.trap_spells.setdefault(r['trap'].casefold(), r['trap'])
        cell_flags, gx, gy = struct.unpack('<Iii', head['DATA']) if len(head.get('DATA', b'')) == 12 else (0, 0, 0)
        interior = bool(cell_flags & 1)
        cell_name = _text(head.get('NAME', b''))
        if interior and 'DATA' in head:
            self._interior_water(cell_name, cell_flags, parts)
        if not interior:
            # the name GetPCCell compares (the last master's record of the grid cell wins)
            old = self.exteriors.get((gx, gy), ('', ''))
            self.exteriors[(gx, gy)] = (cell_name or old[0], _text(head.get('RGNN', b'')).casefold() or old[1])
        for r in refs:
            if r.get('deleted') or 'id' not in r:
                continue
            base = self.bases.get(r['id'].casefold())
            if master == 'Morrowind.esm':
                self.object_refs.setdefault(r['id'].casefold(), []).append(r['number'])
                if base and base[0] in HOLDERS:
                    self.holder_refs.append({'reference': r['number'], 'id': r['id'].casefold(), 'type': base[0],
                                             'interior': interior, 'cell': cell_name if interior else (gx, gy),
                                             'position': r.get('position', [0.0, 0.0, 0.0])})
                if base and base[0] in ('NPC_', 'CREA'):
                    self.actor_cells[r['number']] = cell_name.casefold() if interior else None
                elif base and interior:
                    # v0.0.62 (MWSCRIPT-GAP-FUNCTIONS-62): any other object's room, for a placing call's template
                    self.object_cells[r['number']] = cell_name.casefold()
                if base and base[0] in PLACEMENT_TYPES:
                    x, y, z = r.get('position', [0.0, 0.0, 0.0])
                    self.placements[r['number']] = (base[0], r['id'].casefold(),
                                                    cell_name.casefold() if interior else (gx, gy), x, y, z)
            if master == 'Morrowind.esm' and base:
                # MWSCRIPT-LATER-MASTER-SCRIPT-61 (v0.0.63): every placed reference with a record is kept here and
                # bound after the last master is read (load), with its record's FINAL script: a later master may give
                # the record one (Tribunal's fab_attack_disable on Vvardenfell's blue candle bulbs)
                self._placed_mw.append({'reference': r['number'], 'id': r['id'], 'interior': interior,
                                        'cell': cell_name if interior else (gx, gy),
                                        'position': r.get('position', [0.0, 0.0, 0.0])})
            if master != 'Morrowind.esm' and base:
                key = self.addon_key(master, r['number'])
                if key is None:
                    self.addon_refs_unkeyed += 1
                elif key >= ADDON_KEY_STRIDE:   # the add-on's own placement (a Morrowind.esm one is bound above)
                    self._placed_addon.append({'reference': key, 'id': r['id'], 'interior': interior,
                                               'cell': cell_name if interior else (gx, gy), 'master': master,
                                               'position': r.get('position', [0.0, 0.0, 0.0])})
                    self.addon_object_refs.setdefault(r['id'].casefold(), []).append(key)
                    if base[0] in HOLDERS:
                        self.addon_holder_refs.append({'reference': key, 'id': r['id'].casefold(), 'type': base[0],
                                                       'interior': interior,
                                                       'cell': cell_name if interior else (gx, gy), 'master': master,
                                                       'position': r.get('position', [0.0, 0.0, 0.0])})
            if not base or not base[1]:
                continue
            self.reference_counts[master] += 1
