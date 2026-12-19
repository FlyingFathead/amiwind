#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Resolve authored DOOR sound IDs and SOUN files for every converted door, and the table of ordinary hinged doors.

door-sounds.txt (AWSFX2) lists every load door of the game data (a placed DOOR reference with a destination) and the
opening scene's placed-reference links (the Census hall door), each with its DOOR record's opening and closing sound
(SNAM/ANAM -> SOUN). It covers every form a converted door takes: room maps, CHIM rooms, CHIM frames and town
interiors all name their doors by the game's reference number, and that is the catalogue's key.

AW-20260928-10: the catalogue was made from the opening scene's links only (id1/scene-doors*.txt), so it held the
28 Seyda Neen and prison ship doors and none of the door banks the room and town stages write (doors-<room>.txt,
the CHIM towns' door banks, which are written after this stage); every Balmora door was silent. AWSFX1 (one row per
reference, at most 256 rows) could not hold every door: AWSFX2 stores each sound pair once and one short row per
door reference (engine/aga/src/aw_door_audio.c reads both).

hinged-doors.txt (AWHD1, AW-20260928-12): every placed DOOR reference of Morrowind.esm without a destination
(DODT), the doors the engine turns on the use key (engine/aga/src/aw_hinged_door.c):
  W <doors/d<16 hex>.wav> <volume> <seconds>    converted samples (the same names as door-sounds.txt)
  B <open W or -1> <close W or -1> <name>       DOOR records: Open Sound (SNAM), Close Sound (ANAM), FNAM
  D <reference> <B> <lock level> <flags>        placed doors, references ascending
  L <W>                                         the locked sound (SOUN "LockedDoor", OpenMW Door::activate)
  K <reference> <lock level> <flags> [<key ID>]  locks, references ascending: every locked load door (with a
                                                destination) and every hinged door that names a key
                                                (DEBUG-GOD-LOCKED-DOORS-51)
  U <text>                                      GMST sKeyUsed (the message after the key's name)
  M <reference>                                 scripted movers, references ascending (WORLD-BUTTONS-62): placed
                                                activators, statics, doors and containers a script moves along the
                                                world (MoveWorld, SetAtStart...), the Ghostgate portcullises first
  T <reference> <spell ID>                      trapped references, ascending (TRAPS-WHEN-OPENED-63): every placed
                                                door (load door or hinged) and container whose reference names a
                                                trap spell (TNAM); the engine casts it on the one who opens it. A
                                                door by its number in the game data (as the door's map carries it),
                                                a container by its stable id (tools/ref_identity.py stable_ref), the
                                                key its use-table row has (aw_inventory.c container_open)
  O <reference> <faction 0|1> <owner ID>        door owners, ascending (LOCKPICK-OPEN-67): every door with an
                                                owner (0, ANAM, not the player) or else an owning faction (1, CNAM),
                                                locked, trapped or neither (a script or the Lock effect locks it in
                                                play: DOOR-OWNER-OPEN-IN-DATA-NOT-CARRIED-75), the one a pick, a probe
                                                or Open trespasses against
  R <reference> <rank> <global or ->            after the O rows, ascending: an owner's faction rank asked of a
                                                member (INDX above 0) and the global variable whose non-zero value
                                                frees the door (BNAM: a rented room), for an owner with either
                                                (OWNED-FACTION-RANK-GLOBAL-IGNORED-67, OpenMW 0.53 isOwned)
flags: 1 locked (a lock level above 0 or a key: OpenMW components/esm3/cellref.cpp for content files), 2 key
(KNAM), 4 trap (TNAM), 8 the DOOR record has a script. The census hall door keeps its story rule in the engine.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from mwad.audit import records, subrecords, string, cell_data
from mwad.archives import layered_bsa
from mwad.paths import resolve_data_files,child_ci,ensure_external
from mwad.masters import master_path
from npc_geometry import Assets
from prepare_intro import voice_convert

HINGED_FORMAT='AWHD1'
# The engine's bounds (aw_hinged_door.c HD_ROWS, HD_BASES, HD_SOUNDS, HD_NAME - 1).
HINGED_ROWS,HINGED_BASES,HINGED_SOUNDS,HINGED_NAME=2048,256,64,31
# HD_LOCKS, HD_KEY_POOL: the K rows (locked load doors, keyed doors) and their key IDs' bytes.
HINGED_LOCKS,HINGED_KEY_POOL=512,6144
LOCKED,KEY,TRAP,SCRIPT=1,2,4,8
LOCKED_SOUND='lockeddoor'


MAX_PAIRS = 64      # engine/aga/src/aw_door_audio.c AW_DOOR_PAIRS
MAX_REFERENCES = 8192   # AW_DOOR_REFS


def catalogue(raw, wanted, load_doors=True):
    """[{reference, base, sounds}] by reference: the WANTED references that are doors, and with LOAD_DOORS every
    placed door with a destination (a load door) as well."""
    doors={};sounds={};cells=[]
    for tag,_,payload in records(raw):
        if tag not in ('DOOR','SOUN','CELL'):continue
        parts=list(subrecords(payload));s=dict(parts)
        # a CELL's own DELE comes before its first reference; a deleted reference's DELE does not delete the cell
        head=parts[:next((i for i,(t,_) in enumerate(parts) if t=='FRMR'),len(parts))] if tag=='CELL' else parts
        if any(t=='DELE' for t,_ in head):continue
        if tag=='DOOR':doors[string(s['NAME']).casefold()]=[string(s.get(k,b'')).casefold() for k in ('SNAM','ANAM')]
        elif tag=='SOUN':sounds[string(s['NAME']).casefold()]={'source':string(s['FNAM']),'volume':s['DATA'][0]/255}
        else:cells.append(cell_data(parts))
    out={}
    for cell in cells:
        for ref in cell['refs']:
            if ref.get('deleted') or not (ref['number'] in wanted or (load_doors and 'destination' in ref)):continue
            ids=doors.get(ref['id'].casefold())
            if ids is None or ref['number'] in out:continue
            row={'reference':ref['number'],'base':ref['id'],'sounds':[]}
            for identifier in ids:
                if identifier and identifier not in sounds:raise ValueError('Missing authored door sound '+identifier)
                row['sounds'].append(dict(id=identifier,**sounds[identifier]) if identifier else None)
            out[ref['number']]=row
    return [out[number] for number in sorted(out)]


def scene_links(scene):
    """References of the opening scene's placed-reference links (id1/scene-doors*.txt, AWD3)."""
    wanted=set()
    for p in sorted((scene/'id1').glob('scene-doors*.txt')):
        lines=p.read_text(encoding='cp1252').splitlines()
        if not lines or lines[0]!='AWD3':raise ValueError('Door audio needs placed-reference AWD3 links')
        wanted.update(int(line.split()[2]) for line in lines[1:] if line.strip())
    return wanted


def table(rows, converted):
    """The AWSFX2 lines of ROWS: each distinct sound pair once ('p' rows, in first-use order), then one
    '<reference> <pair>' row per door, ascending. CONVERTED: {source: {'path', 'seconds'}}."""
    pairs={};lines=['AWSFX2'];body=[]
    for row in rows:
        names=[];volumes=[];durations=[]
        for sound in row['sounds']:
            if sound is None:names.append('-');volumes.append(0);durations.append(0);continue
            entry=converted[sound['source'].replace('\\','/').casefold()]
            names.append(entry['path']);volumes.append(sound['volume']);durations.append(entry['seconds'])
        text=' '.join(names)+' '+' '.join(f'{v:.6f}' for v in (*volumes,*durations))
        if text not in pairs:
            pairs[text]=len(pairs);lines.append('p '+text)
        body.append(f"{row['reference']} {pairs[text]}")
    if len(pairs)>MAX_PAIRS:raise ValueError(f'Door sound pairs exceed the runtime bound ({len(pairs)} > {MAX_PAIRS})')
    return lines+body


def hinged_catalogue(raw):
    """(bases, rows, sounds): the DOOR records placed without a destination and their placed references.

    bases: {door id (casefolded): {'id','name','open','close','script'}}; rows: [{'reference','base','lock','key',
    'trap','cell'}] ascending; sounds: {sound id (casefolded): {'id','source','volume'}}. The lock data are the
    reference's own FLTV (lock level), KNAM (key) and TNAM (trap) subrecords."""
    doors={};sounds={};refs=[]
    for tag,_,payload in records(raw):
        if tag not in ('DOOR','SOUN','CELL'):continue
        parts=list(subrecords(payload));s=dict(parts)
        if tag!='CELL' and 'DELE' in s:continue
        if tag=='DOOR':
            doors[string(s['NAME']).casefold()]={'id':string(s['NAME']),'name':string(s.get('FNAM',b'')),
                'open':string(s.get('SNAM',b'')).casefold(),'close':string(s.get('ANAM',b'')).casefold(),
                'script':bool(string(s.get('SCRI',b'')))}
        elif tag=='SOUN':
            sounds[string(s['NAME']).casefold()]={'id':string(s['NAME']),'source':string(s['FNAM']),'volume':s['DATA'][0]/255}
        else:
            cell=None;ref=None
            for t,data in parts:
                if t=='NAME' and ref is None and cell is None:cell=string(data)
                elif t=='FRMR':
                    ref={'number':struct.unpack('<I',data)[0],'cell':cell or ''};refs.append(ref)
                elif ref is None:continue
                elif t=='NAME':ref['id']=string(data)
                elif t=='DODT':ref['destination']=True
                elif t=='DELE':ref['deleted']=True
                elif t=='FLTV':ref['lock']=struct.unpack('<i',data[:4])[0]
                elif t=='KNAM':ref['key']=string(data)
                elif t=='TNAM':ref['trap']=string(data)
    rows=[];used={}
    for ref in refs:
        base=doors.get(ref.get('id','').casefold())
        if base is None or ref.get('deleted') or ref.get('destination'):continue
        lock=max(0,ref.get('lock',0))
        if lock>255:raise ValueError('Lock level above 255: reference %d' % ref['number'])
        rows.append({'reference':ref['number'],'base':base['id'],'lock':lock,'key':ref.get('key',''),
                     'trap':ref.get('trap',''),'cell':ref['cell']})
        used[base['id'].casefold()]=base
    rows.sort(key=lambda r:r['reference'])
    if any(a['reference']==b['reference'] for a,b in zip(rows,rows[1:])):raise ValueError('Duplicate hinged door reference')
    for base in used.values():
        for identifier in (base['open'],base['close']):
            if identifier and identifier not in sounds:raise ValueError('Missing authored door sound '+identifier)
    return used,rows,sounds


def door_locks(raw,hinged_rows=()):
    """(locks, key_used): the lock rows of the K table, references ascending, and the GMST sKeyUsed text.

    locks: every load door (a placed DOOR with a destination) that is locked (a lock level above 0 or a key: OpenMW
    components/esm3/cellref.cpp), and every hinged door of HINGED_ROWS that names a key, as
    {'reference','lock','flags','key'}. DEBUG-GOD-LOCKED-DOORS-51: before v0.0.54 no load door was ever locked."""
    doors=set();key_used='';refs=[]
    for tag,_,payload in records(raw):
        if tag=='DOOR':
            s=dict(subrecords(payload))
            if 'DELE' not in s:doors.add(string(s['NAME']).casefold())
        elif tag=='GMST':
            s=dict(subrecords(payload))
            if string(s.get('NAME',b''))=='sKeyUsed' and 'STRV' in s:key_used=safe_name(string(s['STRV']))
    for tag,_,payload in records(raw):
        if tag!='CELL':continue
        ref=None
        for t,data in subrecords(payload):
            if t=='FRMR':
                ref={'number':struct.unpack('<I',data)[0],'lock':0,'key':''};refs.append(ref)
            elif ref is None:continue
            elif t=='NAME':ref['id']=string(data)
            elif t=='DODT':ref['destination']=True
            elif t=='DELE':ref['deleted']=True
            elif t=='FLTV':ref['lock']=struct.unpack('<i',data[:4])[0]
            elif t=='KNAM':ref['key']=string(data)
    locks={}
    for ref in refs:
        if ref.get('deleted') or not ref.get('destination') or ref.get('id','').casefold() not in doors:continue
        lock=max(0,ref['lock'])
        if lock<=0 and not ref['key']:continue
        if lock>255:raise ValueError('Lock level above 255: reference %d' % ref['number'])
        locks[ref['number']]={'reference':ref['number'],'lock':lock,'flags':LOCKED|(KEY if ref['key'] else 0),
                              'key':key_id(ref['key'])}
    for row in hinged_rows:
        if row['key'] and row['reference'] not in locks:
            locks[row['reference']]={'reference':row['reference'],'lock':row['lock'],'flags':LOCKED|KEY,'key':key_id(row['key'])}
    return [locks[n] for n in sorted(locks)],key_used


MOVER_FUNCTIONS=('moveworld','move','setatstart','setpos','rotateworld','rotate','setangle')
MOVER_TYPES=('ACTI','STAT','DOOR','CONT')
HINGED_MOVERS=128   # aw_hinged_door.c HD_MOVERS
_MOVER_CALL=re.compile(r'^\s*(?:(?:"([^"]+)"|([A-Za-z0-9_\-]+))\s*->\s*)?(%s)\b' % '|'.join(MOVER_FUNCTIONS),re.I)


def mover_catalogue(raw,exclude=()):
    """WORLD-BUTTONS-62: the placed references a script moves or turns (Move, MoveWorld, SetPos, SetAtStart, Rotate,
    RotateWorld, SetAngle), named ("ex_gg_portcullis_01"->MoveWorld z 70) or the script's own object when the script
    reads OnActivate (a crank's Rotate X 20) or GetWaterLevel (a crate that floats on the water a script raises),
    whose record is an activator, static, door or container: the CHIM world
    draws them as placements without
    an entity, which the engine moves through the M rows (aw_hinged_door.c). References ascending, EXCLUDE (the hinged
    doors, D rows) left out. -> (references, {id: [script names]})."""
    scripts={};carriers={};kinds={}
    for tag,_,payload in records(raw):
        if tag=='SCPT':
            s=dict(subrecords(payload))
            if 'SCHD' in s:scripts[s['SCHD'][:32].split(b'\0')[0].decode('latin-1').casefold()]=s.get('SCTX',b'').decode('latin-1')
        elif tag in MOVER_TYPES:
            s=dict(subrecords(payload))
            if 'DELE' in s or 'NAME' not in s:continue
            ident=string(s['NAME']).casefold();kinds[ident]=tag
            if string(s.get('SCRI',b'')):carriers.setdefault(string(s['SCRI']).casefold(),[]).append(ident)
    moved={}
    for name,text in scripts.items():
        for line in text.splitlines():
            line=line.split(';',1)[0]
            m=_MOVER_CALL.match(line)
            if not m:continue
            target=(m.group(1) or m.group(2) or '').casefold()
            # the script's own object only when its use drives it (OnActivate: cranks, bar doors, the Shishi skull) or
            # the water level does (GetWaterLevel: the 9 floating crates of the Forgotten Sewer, which ride the water
            # a crank raises, MWSCRIPT-WATER-LEVEL-STATIC-67); any other script that moves its object every frame on
            # its own (the swinging signs; with the crates they were 950 placements) waits for a cheaper per-frame
            # path (its cost per frame, WORLD-BUTTONS-62)
            low=text.casefold()
            if not target and 'onactivate' not in low and 'getwaterlevel' not in low:continue
            for ident in ([target] if target else carriers.get(name,[])):
                if ident in kinds:moved.setdefault(ident,set()).add(name)
    refs=set()
    for tag,_,payload in records(raw):
        if tag!='CELL':continue
        ref=None
        for t,data in subrecords(payload):
            if t=='FRMR':
                if ref and not ref.get('deleted') and ref.get('id','').casefold() in moved:refs.add(ref['number'])
                ref={'number':struct.unpack('<I',data)[0]}
            elif ref is None:continue
            elif t=='NAME':ref['id']=string(data)
            elif t=='DELE':ref['deleted']=True
        if ref and not ref.get('deleted') and ref.get('id','').casefold() in moved:refs.add(ref['number'])
    out=sorted(refs-set(exclude))
    if len(out)>HINGED_MOVERS:raise ValueError('Scripted mover table exceeds the runtime bound (%d > %d)' % (len(out),HINGED_MOVERS))
    return out,{k:sorted(v) for k,v in sorted(moved.items())}


HINGED_TRAPS,HINGED_TRAP_SPELLS,HINGED_TRAP_POOL=768,128,3072   # aw_hinged_door.c HD_TRAPS, HD_TRAP_SPELLS, HD_TRAP_POOL


def trap_catalogue(raw):
    """TRAPS-WHEN-OPENED-63: [(reference, trap spell ID)] ascending of every placed DOOR and CONT reference that names
    a trap spell (TNAM; OpenMW 0.53 CellRef getTrap), deleted references and records left out. The masters' own
    count (Morrowind.esm): 457 references, 85 distinct spells.

    The key is the one the engine looks the trap up by: a door its number as the game data (the merged master with the
    expansions) gives it, which its door rows and maps carry; a container its stable id (tools/ref_identity.py
    stable_ref), the reference of its use-table row (aw_inventory.c container_open -> aw_trap_spring). The two are the
    same number for the base game; an expansion's container was written under the merged number and its trap never
    sprang (REF-IDENTITY-MERGED-MASTER-66: Tribunal 2, Bloodmoon 6)."""
    from ref_identity import stable_ref
    bases={};refs=[]
    for tag,flags,payload in records(raw):
        if tag in ('DOOR','CONT'):
            s=dict(subrecords(payload))
            if 'DELE' not in s and 'NAME' in s:bases[string(s['NAME']).casefold()]=tag
        elif tag=='CELL':
            ref=None
            for t,data in subrecords(payload):
                if t=='FRMR':
                    ref={'number':struct.unpack('<I',data)[0]};refs.append(ref)
                elif ref is None:continue
                elif t=='NAME':ref['id']=string(data)
                elif t=='TNAM':ref['trap']=string(data)
                elif t=='DELE':ref['deleted']=True
    out={}
    for ref in refs:
        tag=bases.get(ref.get('id','').casefold())
        if ref.get('deleted') or not ref.get('trap') or tag is None:continue
        number=stable_ref('Morrowind.esm',ref['number']) if tag=='CONT' else ref['number']
        out[number]=key_id(ref['trap'])
    rows=sorted(out.items())
    spells={s.casefold() for _,s in rows}
    if len(rows)>HINGED_TRAPS or len(spells)>HINGED_TRAP_SPELLS or sum(len(s)+1 for s in spells)>HINGED_TRAP_POOL:
        raise ValueError('Trap table exceeds the runtime bounds (%d rows, %d spells)' % (len(rows),len(spells)))
    return rows


HINGED_OWNERS,HINGED_OWNER_POOL,HINGED_OWNER_GLOBALS=256,2560,32   # aw_hinged_door.c HD_OWNERS, HD_OWNER_POOL, HD_GLOBALS
HINGED_OWNER_ID,HINGED_GLOBAL_ID=32,31      # aw_hinged_door.c load(): an owner id up to 32, a global's name up to 31


def door_owners(raw):
    """LOCKPICK-OPEN-67, DOOR-OWNER-OPEN-IN-DATA-NOT-CARRIED-75, OWNED-FACTION-RANK-GLOBAL-IGNORED-67: [(reference,
    faction, owner ID, rank, global)] ascending of every placed DOOR reference (a load door or a hinged one) that has an
    owner (ANAM, not the player; FACTION 0) or else an owning faction (CNAM; FACTION 1), locked, trapped or neither:
    whom picking its lock, probing its trap or casting Open on it trespasses against (OpenMW 0.53
    mwmechanics/mechanicsmanagerimp.cpp unlockAttempted and isOwned: the reference's owner, else its faction). A door the
    data leave open counts too: a script's Lock and the Lock effect (the spells lock and fenrick's doorjam, the scroll of
    Galm's Seal) lock it in play, and picking it then is the same trespass. RANK the faction rank the reference asks of a
    member (INDX above 0; 0 asks membership alone: isOwned's found->second < getFactionRank()), GLOBAL the global
    variable (BNAM, folded; '' none) whose non-zero value frees it (a rented room's door). By the door's number in the
    game data, as its D, K and T rows. The masters' own count (Morrowind.esm with the expansions merged): 226 references
    (105 locked or trapped, 121 neither), 1,825 bytes of owner IDs, 7 with a rank above 0, 14 with a global (2,076 bytes
    with their names)."""
    doors=set();refs=[]
    for tag,_,payload in records(raw):
        if tag=='DOOR':
            s=dict(subrecords(payload))
            if 'DELE' not in s and 'NAME' in s:doors.add(string(s['NAME']).casefold())
        elif tag=='CELL':
            ref=None
            for t,data in subrecords(payload):
                if t=='FRMR':
                    ref={'number':struct.unpack('<I',data)[0],'lock':0};refs.append(ref)
                elif ref is None:continue
                elif t=='NAME':ref['id']=string(data)
                elif t=='FLTV':ref['lock']=struct.unpack('<i',data[:4])[0]
                elif t=='INDX' and 'INDX' not in ref and len(data)>=4:ref['INDX']=struct.unpack('<i',data[:4])[0]
                elif t in ('KNAM','TNAM','ANAM','CNAM','BNAM') and t not in ref:ref[t]=string(data)
                elif t=='DELE':ref['deleted']=True
    out={}
    for ref in refs:
        if ref.get('deleted') or ref.get('id','').casefold() not in doors:continue
        npc,faction=ref.get('ANAM','').strip().casefold(),ref.get('CNAM','').strip().casefold()
        if npc and npc!='player':owner=(0,owner_id(npc),0)
        elif faction:owner=(1,owner_id(faction),max(0,min(255,ref.get('INDX') or 0)))
        else:continue
        out[ref['number']]=owner+(global_id(ref.get('BNAM','').strip().casefold()),)
    rows=[(n,)+out[n] for n in sorted(out)]
    pool={o for _,_,o,_,_ in rows}|{g for *_,g in rows if g}
    globals_=sum(1 for *_,g in rows if g)
    if len(rows)>HINGED_OWNERS or sum(len(o)+1 for o in pool)>HINGED_OWNER_POOL or globals_>HINGED_OWNER_GLOBALS:
        raise ValueError('Door owner table exceeds the runtime bounds (%d rows, %d bytes of ids, %d globals)'
                         % (len(rows),sum(len(o)+1 for o in pool),globals_))
    return rows


def owner_id(text):
    """An owner's ID as the door table keeps it (at most HINGED_OWNER_ID characters, printable ASCII)."""
    if not text or len(text)>HINGED_OWNER_ID or any(not 32<=ord(c)<127 for c in text):
        raise ValueError('Unusable owner ID: %r' % text)
    return text


def global_id(text):
    """A global variable's name as the R rows carry it ('' none): one word, printable, at most HINGED_GLOBAL_ID."""
    if text and (len(text)>HINGED_GLOBAL_ID or any(not 33<=ord(c)<127 for c in text) or text=='-'):
        raise ValueError('Unusable global variable name: %r' % text)
    return text


def key_id(text):
    """A key's record ID as the engine compares it (aw_state item IDs, at most 63 characters, printable ASCII)."""
    if len(text)>63 or any(not 32<=ord(c)<127 for c in text):raise ValueError('Unusable key ID: %r' % text)
    return text


def flags(row,base):
    return (LOCKED if row['lock']>0 or row['key'] else 0)|(KEY if row['key'] else 0)|(TRAP if row['trap'] else 0)|\
        (SCRIPT if base['script'] else 0)


def safe_name(text):
    out=''.join(c if 32<=ord(c)<127 else '?' for c in text).strip()
    return out[:HINGED_NAME]


def hinged_text(bases,rows,sounds,sample,locks=(),key_used='',movers=(),traps=(),owners=()):
    """The AWHD1 table. sample(source) -> (path, seconds) converts (or reuses) one SOUN file; LOCKS and KEY_USED from
    door_locks() (K and U rows); MOVERS from mover_catalogue() (M rows); TRAPS from trap_catalogue() (T rows); OWNERS
    from door_owners() (O rows, then an R row for each owner that asks a rank or names a global: OWNED-FACTION-RANK-
    GLOBAL-IGNORED-67; a row of (reference, faction, owner) alone has neither)."""
    samples=[];index={}
    def w(identifier):
        if not identifier:return -1
        sound=sounds[identifier]
        if identifier not in index:
            path,seconds=sample(sound['source'])
            index[identifier]=len(samples);samples.append((path,sound['volume'],seconds))
        return index[identifier]
    order=sorted(bases)
    base_rows=[(w(bases[k]['open']),w(bases[k]['close']),safe_name(bases[k]['name'])) for k in order]
    locked=w(LOCKED_SOUND) if LOCKED_SOUND in sounds else -1
    if len(rows)>HINGED_ROWS or len(order)>HINGED_BASES or len(samples)>HINGED_SOUNDS:
        raise ValueError('Hinged door table exceeds the runtime bounds (%d rows, %d bases, %d samples)'
                         % (len(rows),len(order),len(samples)))
    number={k:i for i,k in enumerate(order)}
    lines=[HINGED_FORMAT]
    lines+=['W %s %.6f %.6f' % s for s in samples]
    lines+=[('B %d %d %s' % b).rstrip() for b in base_rows]
    lines+=['D %d %d %d %d' % (r['reference'],number[r['base'].casefold()],r['lock'],flags(r,bases[r['base'].casefold()]))
            for r in rows]
    if locked>=0:lines.append('L %d' % locked)
    if len(locks)>HINGED_LOCKS or sum(len(k['key'])+1 for k in locks if k['key'])>HINGED_KEY_POOL:
        raise ValueError('Door lock table exceeds the runtime bounds (%d rows)' % len(locks))
    lines+=[('K %d %d %d %s' % (k['reference'],k['lock'],k['flags'],k['key'])).rstrip() for k in locks]
    if key_used:lines.append('U '+key_used)
    lines+=['M %d' % r for r in sorted(movers)]
    lines+=['T %d %s' % (r,s) for r,s in sorted(traps)]
    owners=[tuple(o)+(0,'')[len(o)-3:] for o in sorted(owners)]
    lines+=['O %d %d %s' % (r,f,o) for r,f,o,_,_ in owners]
    lines+=['R %d %d %s' % (r,k,g or '-') for r,_,_,k,g in owners if k or g]
    return '\n'.join(lines)+'\n'


def sample_name(source):
    """The converted sample's name: doors/d + 16 hex of the source path (shared by both tables)."""
    return 'doors/d'+hashlib.sha256(source.replace('\\','/').casefold().encode()).hexdigest()[:16]+'.wav'


def prepare(data,scene,ffmpeg='ffmpeg'):
    data=resolve_data_files(data);scene=ensure_external(scene,'door audio')
    from mwad.paths import unshare_tree
    unshare_tree(scene)  # in place: BUILD-POOL-READONLY-SCENE-WRITE-35
    wanted={172860}|scene_links(scene)   # the Census hall door (a story door, no destination) and the scene's links
    raw=master_path(data).read_bytes()
    rows=catalogue(raw,wanted)
    if len(rows)>MAX_REFERENCES:raise ValueError(f'Door sound catalogue exceeds the runtime bound ({len(rows)} > {MAX_REFERENCES})')
    assets=Assets(data,layered_bsa(data));converted={}
    def sample(original):
        """Convert one SOUN file once (both tables share the converted samples); -> (path, seconds)."""
        source=original.replace('\\','/').casefold();name=sample_name(original)
        if source not in converted:
            receipt=voice_convert(assets,original,scene/'id1/sound'/name,ffmpeg,speech=False)
            converted[source]=dict(receipt,path=name)
        return name,converted[source]['seconds']
    for row in rows:
        for sound in row['sounds']:
            if sound is not None:sample(sound['source'])
    lines=table(rows,converted)
    (scene/'id1/door-sounds.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8',newline='\n')
    bases,hinged,sounds=hinged_catalogue(raw)
    locks,key_used=door_locks(raw,hinged)
    movers,moved=mover_catalogue(raw,{r['reference'] for r in hinged})
    traps=trap_catalogue(raw)
    owners=door_owners(raw)
    (scene/'id1/hinged-doors.txt').write_text(hinged_text(bases,hinged,sounds,sample,locks,key_used,movers,traps,owners),
                                               encoding='ascii',newline='\n')
    pairs=sum(1 for line in lines if line.startswith('p '))
    report={'doors':rows,'files':list(converted.values()),'format':'AWSFX2','pairs':pairs,
            'load_doors':sum(1 for row in rows if row['reference'] not in wanted),'scene_links':sorted(wanted),
            'runtime':'11025 Hz mono unsigned PCM; source SOUN volume',
            'hinged':{'format':HINGED_FORMAT,'doors':len(hinged),'records':len(bases),
                      'locked':sum(1 for r in hinged if flags(r,bases[r['base'].casefold()])&LOCKED),
                      'key':sum(1 for r in hinged if r['key']),'trap':sum(1 for r in hinged if r['trap']),
                      'unlocked_trapped':sum(1 for r in hinged if r['trap'] and not flags(r,bases[r['base'].casefold()])&LOCKED),
                      'scripted':sum(1 for r in hinged if bases[r['base'].casefold()]['script'])},
              'locks':{'rows':len(locks),'load_doors_locked':sum(1 for k in locks if k['reference'] not in
                                                                   {r['reference'] for r in hinged}),
                       'with_key':sum(1 for k in locks if k['key'])},
            'movers':{'references':len(movers),'records':moved},
            'traps':{'references':len(traps),'spells':len({s.casefold() for _,s in traps})},
            'owners':{'references':len(owners),'faction':sum(1 for _,f,*_ in owners if f),
                      'owners':len({o for _,_,o,*_ in owners}),'ranks':sum(1 for _,_,_,k,_ in owners if k),
                      'globals':sum(1 for *_,g in owners if g)}}
    (scene/'door-audio.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--data-files',type=Path,required=True);p.add_argument('--scene',type=Path,required=True);p.add_argument('--ffmpeg',default='ffmpeg')
    a=p.parse_args();r=prepare(a.data_files,a.scene,a.ffmpeg)
    print('Door audio:',len(r['doors']),'doors,',r['pairs'],'sound pairs,',len(r['files']),'unique samples;',r['hinged']['doors'],'hinged doors')
