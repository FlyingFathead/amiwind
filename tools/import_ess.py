# SPDX-License-Identifier: GPL-3.0-only
"""Extract original TES3 saves for native AWS4 codec. Explicit partial import only."""
from pathlib import Path
import argparse, collections, json, hashlib, math, struct, subprocess, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from mwscript import awms
from prepare_inventory import CLOTHING_SLOTS, ARMOUR_SLOTS, KINDS
from ref_identity import stable_ref_of_frmr
from player_hull import MINS
import build_scratch
from mwad.esm import records, subrecords, string, require, GAME_MASTERS
def one(fmt,v):return struct.unpack('<'+fmt,v)[0]
def inventory(a):
    out={}
    for key,v in a:
        if key!='NPCO':continue
        require(len(v)==36,'item size')
        name=string(v[4:]).lower()
        require(name and name not in out,'ambiguous item '+name)
        out[name]=one('i',v[:4])
    return out

def original(data):
    counts=collections.Counter()
    globals_,stages,topics,classes,extras,odd={},{},{},{},{},{}
    base=live=pc=actor=None
    journal=""
    for t,f,r in records(data):
        if not counts:require(t=='TES3','not TES3')
        counts[t]+=1
        if t not in ('TES3','GLOB','NPC_','NPCC','REFR','CLAS','DIAL','PCDT','JOUR','ALCH','SPEL'):continue
        a=list(subrecords(r));v=dict(a)
        if t=='TES3':
            require(counts[t]==1 and len(v.get('GMDT',b''))==124,'not a Morrowind ESS')
            gm=v['GMDT'];cell=string(gm[24:88]);name=string(gm[92:]);masters=[string(b) for k,b in a if k=='MAST']
            require(masters and name and cell,'missing header fields')
        if t=='NPC_' and string(v['NAME']).lower()=='player':
            require(base is None,'two players');base=inventory(a);npc=v
        if t=='NPCC' and string(v['NAME']).lower()=='playersavegame':
            require(live is None,'two player inventories');live=inventory(a)
            worn,marks=[],{}
            stack=None
            for k,w in a:
                if k=='WIDX':
                    idx=one('i',w[:4])
                    require(0<=idx<len(live),'bad equipment index')
                    worn.append(list(live)[idx])
                if k=='NPCO':
                    stack=string(w[4:]).lower()
                if k in ('XCHG','XHLT') and stack and live[stack]==1:
                    marks.setdefault(stack,{})[k]=one('f' if k=='XCHG' else 'i',w)
        if t=='REFR' and string(v['NAME']).lower()=='playersavegame':
            require(actor is None,'two player references');actor=v
        if t=='CLAS':classes[string(v['NAME']).lower()]=v
        if t=='PCDT':
            pc=v
            # PCDT layout reference https://openmw.github.io/importplayer_8hpp_source.html
            p=v['PNAM']
            require(len(p)==212,'unexpected PNAM')
            level_progress=struct.unpack_from('<I',p,4)[0]
            require(level_progress<=32767,'level progress overflow')
            raises=list(p[116:124])+list(p[208:211])
            factions={}
            for k,b in a:
                if k=='FNAM':
                    rank,rep,flags,faction=struct.unpack('<B3xiB3x32s',b)
                    require(rank<10 and len(string(faction))<32,'invalid faction')
                    factions[string(faction)]=[rank,int(bool(flags & 2)),rep]
            topics={string(b).lower():1 for k,b in a if k=='DNAM' and string(b)}
        if t=='DIAL' and 'XIDX' in v:
            stage=one('i',v['XIDX'])
            if stage>0:stages[string(v['NAME']).lower()]=stage
        if t=='GLOB':
            g=string(v['NAME']).lower();value=one('f',v['FLTV'])
            if not math.isfinite(value):odd[g]='nonfinite';continue
            if v['FNAM']==b'f':globals_[g]=one('i',v['FLTV'])
            elif v['FNAM'] in [b's',b'l'] and -2147483648<=value<2147483648:
                if value!=int(value) or (v['FNAM']==b's' and not -32768<=value<=32767):odd[g]=value
                else:globals_[g]=int(value)
            else:odd[g]=value
        if t=='JOUR':journal=string(v['NAME'],errors='replace')
        if t in ('ALCH','SPEL'):extras[string(v['NAME']).lower()]=string(v.get('FNAM',b''),errors='replace')
    require(base is not None and live is not None and pc and actor,'incomplete player')
    require(name==string(npc['FNAM']),'inconsistent character name')
    require(globals_.get('chargenstate') in (-1, -1082130432),'unconfirmed character creation')
    require(all(n>0 for n in live.values()),'unsupported stack count')
    pos=struct.unpack('<6f',actor['DATA'])
    stats=struct.unpack('<66f',actor['ACDT'])
    skills=struct.unpack('<54i',actor['CHRD'])
    require(all(math.isfinite(x) for x in pos+stats[10:36]),'nonfinite player fields')
    race=string(npc['RNAM']);clas=string(npc['CNAM']);birth=string(pc['BNAM'])
    clsname=clas
    if clas.lower()=='newclassid_chargen':
        entry=classes[clas.lower()]
        aa=struct.unpack_from('<13i',entry['CLDT'])
        clas='~%d%d%d'%(aa[2],aa[0],aa[1])+''.join('%02d'%x for x in aa[3:])
        clsname=string(entry['FNAM'])
    return dict(source='Morrowind ESS',name=name,level=one('h',npc['NPDT'][:2]),cell=cell,position=pos,
                race=race,clas=clas,custom_label=clsname,birth=birth,head=string(npc['BNAM']),hair=string(npc['KNAM']),
                female=one('I',npc['FLAG'])&1,attributes=list(stats[21:36:2]),skills=list(skills[1::2]),
                dynamic=list(stats[10:12]+stats[14:16]+stats[12:14]),masters=masters,inventory=live,
                inventory_diff={k:[base.get(k),live.get(k)] for k in sorted(base.keys()|live.keys()) if base.get(k)!=live.get(k)},
                factions=factions,level_progress=level_progress,raises=raises,item_marks=marks,
                worn=worn,spells=[string(b) for k,b in list(subrecords_from_npc(data)) if k=='NPCS'],
                stages=stages,globals=globals_,integer_truncations=odd,topics=topics,records=counts,
                journal=journal,custom_objects=extras)

def subrecords_from_npc(data):
    for t,f,r in records(data):
        if t=='NPC_' and string(dict(subrecords(r))['NAME']).lower()=='player':return subrecords(r)

def emit(a,receipt,source):
    room=next((r for r in receipt['rooms'] if r['cell'].casefold()==a['cell'].casefold()),None)
    require(room is not None,'unmapped room '+a['cell'])
    xyz=[p*.25-c for p,c in zip(a['position'],room['harvest_origin'])]
    require(all(lo<=x<=hi for lo,x,hi in zip(room['bounds'][0],xyz,room['bounds'][1])),'point outside room')
    xyz[2]-=MINS[2]
    pitch,yaw=map(math.degrees,(a['position'][3],a['position'][5]))
    a['target_room']=room['room'];a['target_origin']=xyz
    require([s.lower() for s in a['masters']]==[s.lower() for s in GAME_MASTERS],'review master list')
    require(all(-32768<=v<=32767 and int(v)==v for v in a['skills']+a['attributes']),'unrepresentable stats')
    out=[int(hashlib.sha256(source).hexdigest()[:7],16) or 1,room['room'],a['name'],
         xyz[0],pitch,xyz[1],(90-yaw)%360,xyz[2],0,a['race'],a['clas'],a['birth'],a['head'],a['hair'],
         a['female'],a['level'],*map(int,a['attributes']),*map(int,a['skills']),*a['dynamic']]
    for d in (a['carried'],a['globals'],a['stages'],a['topics']):
        out.append(len(d))
        for name,v in sorted(d.items()):out.extend([name,v])
    out.append(len(a['slots']))
    for slot,name in sorted(a['slots'].items()):
        out.extend([slot,name])
    out.append(len(a['removed']))
    for key,(name,dead) in sorted(a['removed'].items()):
        out.extend([key,name,int(dead)])
    g=a['globals']
    days_in_month=[31,28,31,30,31,30,31,31,30,31,30,31]
    require(0<=g['month']<12 and 1<=g['day']<=days_in_month[g['month']], 'bad date')
    days=(g['year']-427)*365+sum(days_in_month[:g['month']])+g['day']-1-227
    ms=int(struct.unpack('<f',struct.pack('<i',g['gamehour']))[0]*3600000)
    require(0<=days<=365000 and 0<=ms<86400000,'bad game clock')
    out.extend([days,ms,a['level_progress'],*a['raises']])
    for marks in [a['conditions'],a['charges']]:
        out.append(len(marks))
        for key,v in sorted(marks.items()):
            out.extend([key,v])
    out.append('END')
    require(all(str(s) and all(ord(c)>=32 for c in str(s)) for s in out),'unsafe intermediate field')
    return ('\n'.join(map(str,out))+'\n').encode('cp1252')


def references(body):
    group = []
    for tag, value in subrecords(body):
        if tag == 'FRMR':
            if group:
                yield dict(group)
            group = [(tag, value)]
        elif group:
            group.append((tag, value))
    if group:
        yield dict(group)


def changes(data):
    removed, counts, made = {}, {}, {}
    for t, _, body in records(data):
        if t == 'CELL':
            for v in references(body):
                dead = 'ACDT' in v and struct.unpack_from('<f',v['ACDT'],40)[0] <= 0
                if ('DELE' in v or dead) and 'NAME' in v:
                    ref = one('I', v['FRMR'])
                    if 1 <= ref >> 24 <= len(GAME_MASTERS):
                        key = stable_ref_of_frmr(ref, GAME_MASTERS[0], GAME_MASTERS)
                        removed[key] = (string(v['NAME']).lower(), 'DELE' in v)
        elif t == 'KLST':
            last = None
            for k, val in subrecords(body):
                if k == 'KNAM':
                    last = string(val).lower()
                elif k == 'CNAM' and last:
                    counts[last] = one('I', val)
                    last = None
        elif t == 'SPEL':
            fields = list(subrecords(body))
            v = dict(fields)
            name = string(v['FNAM']).encode('cp1252')
            fx = [struct.unpack('<hbbiiiii', b) for k, b in fields if k == 'ENAM']
            require(0 < len(name) < 32 and 0 < len(fx) <= 8, 'made spell outside AWS4 limits')
            made[string(v['NAME']).lower()] = struct.pack('>32sB', name, len(fx)) + b''.join(
                struct.pack('>hbbBx4H', *effect) for effect in fx)
    return removed, counts, made


def match_world(a, folder, removed, deaths):
    items, quests, slots, actor_ids, places = set(), set(), {}, set(), {}
    durability = {}
    for file in GAME_MASTERS:
        for t, flags, body in records((folder/file).read_bytes()):
            if t == 'CELL':
                for v in references(body):
                    ref = one('I', v['FRMR'])
                    if not ref & 0xffffff:
                        continue
                    key = stable_ref_of_frmr(ref, file, masters)
                    if key in removed and 'NAME' in v:
                        places[key] = string(v['NAME']).lower()
                continue
            if t not in KINDS and t not in ('DIAL','TES3','NPC_','CREA'):
                continue
            fields = list(subrecords(body))
            if t == 'TES3':
                masters = [string(b) for k,b in fields if k == 'MAST']
                continue
            v = dict(fields)
            name = string(v['NAME']).lower()
            if t == 'DIAL':
                if v.get('DATA') == b'\x04':
                    quests.add(name)
            elif t in ('NPC_', 'CREA'):
                actor_ids.add(name)
            elif flags & 32:
                items.discard(name)
            else:
                items.add(name)
                if t == 'ARMO':
                    durability[name] = struct.unpack_from('<i', v['AODT'],12)[0]
                if t == 'WEAP':
                    durability[name] = struct.unpack_from('<H', v['WPDT'],10)[0]
                if name not in a['worn']:
                    continue
                if t == 'ARMO':
                    slot = ARMOUR_SLOTS[one('i', v['AODT'][:4])]
                elif t == 'CLOT':
                    slot = CLOTHING_SLOTS[one('i', v['CTDT'][:4])]
                elif t == 'WEAP':
                    slot = 18 if struct.unpack_from('<H',v['WPDT'],8)[0] in (12,13) else 16
                elif t == 'LIGH':
                    slot = 17
                else:
                    raise ValueError('unsupported worn item '+name)
                slots[name] = slot
    a['conditions'] = {}
    a['charges'] = {}
    for name,marks in a['item_marks'].items():
        if name not in items:
            continue
        if name in durability and 'XHLT' in marks and 0<=marks['XHLT']<durability[name]:
            a['conditions'][name]=marks['XHLT']/durability[name]
        if 'XCHG' in marks and 0<=marks['XCHG']<=1e6:
            a['charges'][name]=marks['XCHG']
    a['slots'] = {}
    for name in a['worn']:
        slot = slots[name]
        if slot == 12 and slot in a['slots']:
            slot = 13
        require(slot not in a['slots'], 'ambiguous worn slot')
        a['slots'][slot] = name
    a['removed'] = {}
    for key, (source, deleted) in removed.items():
        name = places.get(key)
        if name and (name == source or (source.startswith(name) and len(source)==len(name)+8
                                        and all(c in '0123456789abcdef' for c in source[len(name):]))):
            if (deleted and name in items) or (name in actor_ids and deaths.get(name,0)):
                a['removed'][key] = [name, (1 if deleted else 2) if name in actor_ids else 0]
    a['unresolved_references'] = {k:v for k,v in removed.items() if k not in a['removed']}
    a['carried'] = {k:n for k,n in a['inventory'].items() if k in items}
    a['unmapped_items'] = {k:n for k,n in a['inventory'].items() if k not in items}
    a['stages'] = {k:n for k,n in a['stages'].items() if k in quests}


def actor_block(a, data, deaths, made):
    """Native actor sections including the AWID remap table for subsequent builds."""
    f = awms.read(data)
    names = awms.strings(f)
    def rows(tag):
        n = f[tag+'_rows']
        stride, rem = divmod(len(f[tag]), n)
        require(not rem and stride >= 2, 'bad '+tag)
        return {names[struct.unpack_from('>H',f[tag],i*stride)[0]].lower():i for i in range(n)}
    actors, spells = rows('ACTB'), rows('ASPT')
    a['death_counts'] = {k:n for k,n in deaths.items() if k in actors and n}
    a['unmapped_deaths'] = {k:n for k,n in deaths.items() if k not in actors}
    a['known'] = sorted(set(a['spells']) & spells.keys())
    a['made'] = sorted(set(a['spells']) & made.keys())
    a['unmapped_spells'] = sorted(set(a['spells']) - made.keys() - spells.keys())
    dead = sorted((actors[k],k) for k in a['death_counts'])
    known = sorted((spells[k],k) for k in a['known'])
    require(len(known)<=255 and len(a['made'])<=255,'too many spells')
    prefix = b'AWAS\x01\x00\x00\x00' + struct.pack('>H',len(dead))
    prefix += b''.join(struct.pack('>HH',i,a['death_counts'][k]) for i,k in dead)
    require(len(a['factions'])<=32,'too many factions')
    tail = b'AWPS\x01'+bytes([len(a['factions'])])+bytes(6)
    for name,values in sorted(a['factions'].items()):
        tail += struct.pack('>32sbBi',name.encode('cp1252'),*values)
    topics = f['TOPC_rows']
    tail += b'AWKT'+struct.pack('>H',topics)+bytes((topics+7)//8)
    tail += b'AWMD'+bytes([len(a['made'])])+b''.join(made[k] for k in a['made'])+b'AWEN\x00'
    tail += b'AWPL\x01\x00'+struct.pack('>H',len(known))+b''.join(struct.pack('>HH',i,1) for i,k in known)
    ids = struct.pack('>BBHHHIHHH',1,0,len(dead),0,len(known),len(data),
                      f['ACTB_rows'],f['AITM_rows'],f['ASPT_rows'])
    for i,k in dead+known:
        key = k.encode('cp1252')
        require(0<len(key)<=63,'invalid actor/spell id')
        ids += struct.pack('>HB',i,len(key))+key
    tail += ids + struct.pack('>I',len(ids))+b'AWID'
    return prefix+tail+struct.pack('>I',len(tail))+b'AWTR'


def convert(src, folder, build, output):
    require(output.suffix.lower()=='.aws','output must be an .aws file')
    require(src.stat().st_size <= 128<<20, 'oversize save')
    data = src.read_bytes()
    a = original(data)
    require([x.lower() for x in a['masters']]==[x.lower() for x in GAME_MASTERS],
            'unsupported master order or extra mods: '+repr(a['masters']))
    removed, deaths, made = changes(data)
    match_world(a,folder,removed,deaths)
    id1 = build/'image/boot/id1'
    actors = actor_block(a,(id1/'mwscript.awm').read_bytes(),deaths,made)
    receipt = json.loads((build/'chim-interiors/chim-rooms-receipt.json').read_bytes())
    packet = emit(a,receipt,data)
    a['omissions'] = ['unmapped items, effects, condition and charges of multi-copy stacks',
                      'other cell edits, locals, overall reputation, crime, journal text and dates',
                      'map exploration, fractional skill progress, unsupported globals and dynamic references']
    a['sha256'] = hashlib.sha256(data).hexdigest()
    require(not output.exists() and not output.with_suffix('.json').exists(), 'choose a new output name')
    aga = ROOT/'engine/aga/src'
    # the encoder is compiled and run in the build's scratch folder: the system temp folder of the build
    # container is noexec (tools/build_scratch.py)
    with build_scratch.scratch_dir(prefix='import-ess-') as tmp:
        exe = Path(tmp)/'encode'
        block = Path(tmp)/'actors'
        block.write_bytes(actors)
        subprocess.run(['cc','-std=gnu99','-O2','-ffunction-sections','-fdata-sections',
                        '-Wl,--gc-sections','-I'+str(aga),str(Path(__file__).with_suffix('.c')),
                        *[str(aga/('aw_'+k+'.c')) for k in ('character','state','save_codec','ledger','debuguse')],
                        '-lm','-o',str(exe)],check=True)
        result = Path(tmp)/'result.aws'
        subprocess.run([exe,id1/'character/catalog.awc',id1/'save-content.bin',result,block],
                       input=packet,check=True)
        with output.open('xb') as out:
            out.write(result.read_bytes())
    with output.with_suffix('.json').open('x',encoding='utf-8',newline='\n') as report:
        json.dump(a,report,indent=2,sort_keys=True,allow_nan=False)
    return a


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['save','masters','build','output']:
        p.add_argument(name,type=Path)
    args = p.parse_args()
    convert(args.save,args.masters,args.build,args.output)
