#!/usr/bin/env python3
"""Convert a bounded owned Seyda Neen scene to Quake-format intermediates."""
import argparse, hashlib, io, json, math, struct, sys
from pathlib import Path, PurePosixPath
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from mwad.paths import ensure_external, read_workspace, resolve_data_files, child_ci
from mwad.scene import read_asset, unpack_geometry
from mwad.audit import BSA, normpath
from prepare_scenery import bsa_read
from preview_scenery import render
from debug_font import readable_atlas
from build_jobs import add_jobs, resolve_jobs
from area_config import AREA, BOUNDS
from build_parallel import ordered_map

CENTRE=(-11264,-71680)
SCALE=.25
# Keep real LAND beyond the unchanged town handoff. The surrounding water/sky
# enclosure contains that apron; it is not a substitute for missing terrain.
TERRAIN_APRON=768
GROUND_BOUNDS=tuple(tuple(v + (-TERRAIN_APRON if i == 0 else TERRAIN_APRON) for v in row) for i,row in enumerate(BOUNDS))
SEA_EXTENT=max(abs(v) for row in GROUND_BOUNDS for v in row)+64


def wad(lumps):
    body=bytearray(); directory=bytearray()
    for name,kind,data in lumps:
        if len(name.encode('ascii'))>15:raise ValueError('Long WAD name')
        directory.extend(struct.pack('<iiiBBH16s',12+len(body),len(data),len(data),kind,0,0,name.encode()))
        body.extend(data)
    return struct.pack('<4sii',b'WAD2',len(lumps),12+len(body))+body+directory


def miptex(name,pixels):
    from PIL import Image
    w,h=pixels.size
    if w%16 or h%16:raise ValueError('Texture dimensions must be multiples of 16')
    levels=[pixels.resize((w>>i,h>>i),Image.Resampling.NEAREST).tobytes() for i in range(4)]
    offsets=[40]
    for raw in levels[:-1]:offsets.append(offsets[-1]+len(raw))
    return struct.pack('<16s6I',name.encode(),w,h,*offsets)+b''.join(levels)


def mdl(points,faces,uv,skin):
    import numpy as np
    if not len(faces) or len(points)>1999:raise ValueError('Alias model vertex budget')
    points=np.asarray(points,float);lo=points.min(axis=0);hi=points.max(axis=0)
    scale=np.maximum((hi-lo)/255,.0001);xyz=np.clip(np.rint((points-lo)/scale),0,255).astype(np.uint8)
    w,h=skin.size
    header=struct.pack('<4si3f3ff3f8if',b'IDPO',6,*scale,*lo,float(np.linalg.norm(points,axis=1).max()),0,0,0,1,w,h,len(points),len(faces),1,0,0,1.)
    data=bytearray(header);data.extend(struct.pack('<i',0));data.extend(skin.tobytes())
    for u,v in uv:data.extend(struct.pack('<iii',0,u,v))
    for a,b,c in faces:data.extend(struct.pack('<4i',1,a,b,c))
    data.extend(struct.pack('<i4B4B16s',0,0,0,0,0,255,255,255,0,b'world'))
    for p in xyz:data.extend(bytes([*p,0]))
    return bytes(data)


def brush(points,faces,texture):
    """Convex face planes, Quake MAP winding; interior on the negative side."""
    import numpy as np
    points=np.array(points,float);centre=points.mean(axis=0);lines=['{']
    for ids in faces:
        a,b,c=points[list(ids)][:3]
        # MAP uses cross(a-b,c-b), opposite the usual triangle convention.
        if np.dot(np.cross(a-b,c-b),centre-a)>0:b,c=c,b
        line=' '.join('( '+' '.join(f'{v:.3f}' for v in p)+' )' for p in (a,b,c))
        lines.append(line+' '+texture+' 0 0 0 1 1')
    return '\n'.join(lines+['}'])


def box(lo,hi,tex,rotation=0):
    import numpy as np
    x0,y0,z0=lo;x1,y1,z1=hi
    p=np.array([[x0,y0,z0],[x1,y0,z0],[x1,y1,z0],[x0,y1,z0],[x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1]],float)
    if rotation:
        centre=(p[:,:2].min(axis=0)+p[:,:2].max(axis=0))/2;c=math.cos(rotation);s=math.sin(rotation)
        p[:,:2]=(p[:,:2]-centre)@np.array([[c,s],[-s,c]])+centre
    return brush(p,[(0,1,2),(4,5,6),(0,1,5),(1,2,6),(2,3,7),(3,0,4)],tex)


def _preview_model(task):
    import numpy as np
    from PIL import Image
    import fast_simplification
    mi, m, packet, textures, palette, grouped_models = task
    pal=Image.new('P',(1,1));pal.putpalette(palette)
    def quantize(im):return im.convert('RGB').quantize(palette=pal,dither=Image.Dither.NONE)
    name=m['source']
    if any(t in name for t in ['marker_','scum_','lantern_hook','furn_de_rope']):return mi,None,None,None
    # Assemblies go directly through the shared BSP mesh pass. The
    # discarded legacy alias preview cannot represent a whole ship;
    # forcing it through that vertex budget can stop a valid BSP build.
    if mi in grouped_models and 'flora_' not in name:
        return mi,None,None,{'model':name,'kind':'deferred BSP assembly'}
    vv,ff,_=unpack_geometry(packet);v=np.array(vv);f=np.array(ff,int)
    if 'flora_' in name:
        centre=(v[:,:2].min(axis=0)+v[:,:2].max(axis=0))/2;v[:,:2]-=centre
        radius=float(np.linalg.norm(v[:,:2],axis=1).max());bottom=v[:,2].min();top=v[:,2].max()
        w=max(1,math.ceil(radius*2*SCALE));h=max(1,math.ceil((top-bottom)*SCALE))
        rgba=render(v,f,m['materials'],textures,0,(w,h),(-radius,radius,bottom,top))
        pix=np.array(quantize(rgba));pix[np.array(rgba)[:,:,3]<128]=255
        raw=struct.pack('<4siifiiifi',b'IDSP',1,2,radius*SCALE,w,h,1,0.,0)
        raw+=struct.pack('<5i',0,-w//2,round(top*SCALE),w,h)+pix.tobytes()
        path=f'progs/m{mi:03}.spr'
        return mi,raw,(path,centre.tolist(),0),{'model':name,'kind':'sprite','bytes':len(raw)}
    # Weld positions, decimate, then bake a separate small texture triangle per face.
    points,inverse=np.unique(np.round(v[:,:3],5),axis=0,return_inverse=True)
    faces=inverse[f[:,:3]];target=280 if any(t in name for t in ['house','shack','tower','lighthouse']) else 100
    if len(faces)>target:
        points,faces=fast_simplification.simplify(points,faces.astype(np.int32),target_count=target)
    if len(faces)>600:raise ValueError('Simplification exceeded alias budget')
    skin=Image.new('RGB',(256,256));uv=[];outpoints=[];outfaces=[]
    orig_centres=v[f[:,:3],:3].mean(axis=1)
    for fi,face in enumerate(faces):
        triangle=points[face];mid=triangle.mean(axis=0)
        oi=int(np.argmin(((orig_centres-mid)**2).sum(axis=1)));old=v[f[oi,:3]];mat=m['materials'][f[oi,3]]
        # Project onto the nearest original triangle for a bounded UV bake.
        basis=np.column_stack((old[1,:3]-old[0,:3],old[2,:3]-old[0,:3]));inv=np.linalg.pinv(basis)
        coords=(triangle-old[0,:3])@inv.T
        texuv=old[0,3:5]+coords[:,0,None]*(old[1,3:5]-old[0,3:5])+coords[:,1,None]*(old[2,3:5]-old[0,3:5])
        tile=np.zeros((8,8,3),np.uint8)
        for y in range(8):
            for x in range(8):
                weights=np.array([max(0.,1-(x+y)/7),x/7,y/7]);weights/=weights.sum()
                if mat['texture_index'] is None:colour=np.array([180.,180.,180.])
                else:
                    t=textures[mat['texture_index']];u,w=weights@texuv
                    colour=t[int(math.floor(w*t.shape[0]))%t.shape[0],int(math.floor(u*t.shape[1]))%t.shape[1],:3].astype(float)
                colour*=np.array(mat['diffuse'])*np.mean(old[:,5:8],axis=0)/255
                tile[y,x]=np.clip(colour*1.25,0,255)
        tx=(fi%32)*8;ty=(fi//32)*8;skin.paste(Image.fromarray(tile,'RGB'),(tx,ty))
        uv.extend([(tx,ty),(tx+7,ty),(tx,ty+7)])
        start=len(outpoints);outpoints.extend((triangle*SCALE).tolist());outfaces.append([start,start+2,start+1])
    path=f'progs/m{mi:03}.mdl';raw=mdl(outpoints,outfaces,uv,quantize(skin))
    return mi,raw,(path,[0,0],len(faces)),{'model':name,'kind':'mesh','source_triangles':len(f),'triangles':len(faces),'bytes':len(raw)}


def terrain_detail_tiles(settings=None):
    """Explicit LAND preservation; port extent/density stay, full-detail diagonals share the sampler."""
    rows=(AREA if settings is None else settings).get('terrain_detail_tiles',[])
    if not isinstance(rows,list):raise ValueError('Terrain detail tiles must be a list')
    tiles=set()
    for row in rows:
        if not isinstance(row,list) or len(row)!=2 or any(type(v) is not int or v%128 for v in row):
            raise ValueError('Terrain detail tiles require two integer 128-unit anchors')
        tile=tuple(row)
        if tile in tiles:raise ValueError('Duplicate terrain detail tile')
        if any(not GROUND_BOUNDS[0][k]<=row[k]<GROUND_BOUNDS[1][k] for k in range(2)):
            raise ValueError('Terrain detail tile is outside the town ground')
        tiles.add(tile)
    return frozenset(tiles)


def town_ground_triangles(grids):
    """Use the world sampler/grid at the handoff, retaining fine port ground."""
    from prepare_world_regions import Terrain, terrain_triangles
    import numpy as np
    terrain = Terrain.__new__(Terrain)
    terrain.cells = {tuple(g['cell']): i for i, g in enumerate(grids)}
    terrain.heights = np.asarray([g['heights'] for g in grids], dtype=float)
    terrain.materials = np.asarray([g['materials'] for g in grids], dtype=int)
    ox, oy = (v*SCALE for v in CENTRE)
    detailed=terrain_detail_tiles()
    def fine_port_patch(x, y):
        return 0 <= x < 896 and 256 <= y < 1024

    for y in range(GROUND_BOUNDS[0][1], GROUND_BOUNDS[1][1], 128):
        for x in range(GROUND_BOUNDS[0][0], GROUND_BOUNDS[1][0], 128):
            neighbours = ((x, y-128), (x+128, y), (x, y+128), (x-128, y))
            required_edges = {edge for edge, neighbour in enumerate(neighbours)
                              if fine_port_patch(*neighbour) or neighbour in detailed}
            triangles = terrain_triangles(terrain, x+ox, y+oy,
                                          required_edge_samples=required_edges,
                                          full_detail=fine_port_patch(x,y) or (x,y) in detailed)
            for tri in triangles:
                material = terrain.sample(*(sum(p[k] for p in tri)/3 for k in (0,1)))[1]
                yield [[p[0]-ox,p[1]-oy,p[2]] for p in tri], material


def town_ground_base(grids):
    """Place the hidden seal below every source LAND height, including ocean."""
    heights = [float(z)*SCALE for g in grids for row in g['heights'] for z in row]
    if not heights or not all(math.isfinite(z) for z in heights):
        raise ValueError('Town LAND heights must be nonempty and finite')
    # MAP coordinates have three decimals. Keep the historical floor where it
    # leaves solid thickness; deep seabeds need a lower, grid-aligned seal.
    lowest = min(round(z, 3) for z in heights)
    return -512 if lowest > -512 else math.floor(lowest/32)*32-32


def town_ground_brushes(grids):
    bottom = town_ground_base(grids)
    return [brush(tri+[[p[0],p[1],bottom] for p in tri],
                  [(0,1,2),(3,4,5),(0,1,4),(1,2,5),(2,0,3)], 'g'+str(material))
            for tri,material in town_ground_triangles(grids)]


def read_palette_input(path):
    """Optional conversion palette, checked before creating any output."""
    if path is None:
        return None
    raw = Path(path).read_bytes()
    if len(raw) != 768:
        raise ValueError('Conversion palette must contain exactly 768 RGB bytes')
    return raw


# The cool ice and snow ramp written over 16 least used warm entries of the sampled
# palette (SOL-GLACIER-ICE-BROWN-SHEER-68): data, measured once, in the source tree.
PALETTE_RAMP=Path(__file__).resolve().parents[1]/'config'/'scene-palette-ramp.json'
# The dark red ramp written after it over 16 more (HEART-CHAMBER-COLOURS-TURN-BROWN-72): the
# red rooms' light and fog (Akulakhan's Chamber) drew brown without it.
PALETTE_RED_RAMP=Path(__file__).resolve().parents[1]/'config'/'scene-palette-red-ramp.json'


def palette_ramp(path=PALETTE_RAMP):
    """The ramp rows, checked: 16 distinct entries of 1..223 with an RGB triple each."""
    ramp=json.loads(Path(path).read_text(encoding='utf-8'))
    if ramp.get('schema')!=1 or ramp.get('sampled_palette_bytes')!=672:
        raise ValueError('Unsupported scene palette ramp')
    entries=ramp.get('entries')
    if not isinstance(entries,list) or not entries:raise ValueError('Scene palette ramp has no entries')
    seen=set()
    for row in entries:
        index=row.get('index');rgb=row.get('rgb')
        if type(index) is not int or not 1<=index<=223 or index in seen:
            raise ValueError('Scene palette ramp entries must be distinct indices 1..223')
        if not isinstance(rgb,list) or len(rgb)!=3 or any(type(v) is not int or not 0<=v<=255 for v in rgb):
            raise ValueError('Scene palette ramp entry needs an RGB triple')
        seen.add(index)
    return ramp


def palette_ramps(paths=(PALETTE_RAMP,PALETTE_RED_RAMP)):
    """Every ramp, in the order they are written: each checked, no entry in two ramps, all
    measured on the same sampled palette (each was picked from that palette's entries)."""
    ramps=[palette_ramp(path) for path in paths]
    taken=set()
    for ramp in ramps:
        indices={row['index'] for row in ramp['entries']}
        if indices&taken:
            raise ValueError('Scene palette ramps share entries '+str(sorted(indices&taken)))
        if ramp['sampled_palette_sha256']!=ramps[0]['sampled_palette_sha256']:
            raise ValueError('Scene palette ramps were measured on different sampled palettes')
        taken|=indices
    return ramps


def apply_palette_ramp(palette, ramp, sampled=None):
    """Write the ramp over its entries when the 224 sampled colours are the measured ones.

    Returns (palette, applied). Any other sampled palette is returned unchanged: the
    entries were chosen as near duplicates of that one palette only. SAMPLED, when given,
    is the sampled palette as quantized (a later ramp is checked against it, not against
    the colours an earlier ramp wrote).
    """
    sampled=bytes(palette[:ramp['sampled_palette_bytes']]) if sampled is None else bytes(sampled)
    if hashlib.sha256(sampled).hexdigest()!=ramp['sampled_palette_sha256']:
        return list(palette),False
    out=list(palette)
    for row in ramp['entries']:
        out[row['index']*3:row['index']*3+3]=row['rgb']
    return out,True


def scene_palette(samples, supplied=None, ramp=None):
    """The sampled default (the builder's own median cut to 224 colours, Pillow 12.3.0's quantize results with any
    Pillow: tools/median_cut.py) with the ice ramp and then the dark red ramp; an explicit palette owns all indices.
    RAMP: one ramp or a list of them in place of the configured two."""
    if supplied is not None:
        if len(supplied) != 768:
            raise ValueError('Conversion palette must contain exactly 768 RGB bytes')
        return list(supplied)
    import numpy as np
    from median_cut import median_cut
    palette=median_cut(samples.astype(np.uint8).reshape(-1,3),224)[:672]+[102,119,136]*30+[238,221,170,0,0,0]
    ramps=palette_ramps() if ramp is None else (list(ramp) if isinstance(ramp,(list,tuple)) else [ramp])
    sampled=bytes(palette[:672])
    for one in ramps:
        name=one.get('name','ice')
        palette,applied=apply_palette_ramp(palette,one,sampled)
        if applied:
            print('Scene palette:',name,'ramp written over',len(one['entries']),'entries',flush=True)
        else:
            print('Scene palette:',name,'ramp NOT written (the sampled colours are not the measured ones; '
                  'see config/scene-palette-ramp.json and config/scene-palette-red-ramp.json)',flush=True)
    return palette


def colormap_bytes(palette):
    """The 64 light rows, each the nearest palette entry of the scaled colour (outdoor models draw near row 32)."""
    import numpy as np
    from PIL import Image
    pal=Image.new('P',(1,1));pal.putpalette(list(palette))
    cmap=bytearray()
    for level in range(64):
        rgb=np.array(palette,np.uint8).reshape(1,256,3).astype(float)*max(.15,1-level/63)
        cmap.extend(Image.fromarray(rgb.astype(np.uint8),'RGB').convert('RGB').quantize(palette=pal,dither=Image.Dither.NONE).tobytes())
    return bytes(cmap)


def ground_copy(raw):
    """A ground texture's 32 x 32 copy (an RGB image): the builder's own decoder and BOX resampling, the same bytes
    with any Pillow, since the scene palette is sampled from it (tools/texture_decode.py, tools/resample.py;
    BUILD-PALETTE-RAMP-PILLOW-VERSION-75)."""
    import numpy as np
    from PIL import Image
    from resample import resize_box
    from texture_decode import decode_rgb
    rgb=decode_rgb(raw)
    return Image.fromarray(np.ascontiguousarray(resize_box(rgb,(32,32))),'RGB')


def prepare(workspace,scene,out,jobs=None,fallback_font_path=None,palette_path=None):
    supplied_palette=read_palette_input(palette_path)
    import numpy as np
    from PIL import Image,ImageDraw,ImageFont
    import fast_simplification
    workspace,state=read_workspace(workspace);scene=ensure_external(scene,'scenery');out=ensure_external(out,'Quake scene')
    if out.exists():raise ValueError('Output already exists')
    out.mkdir(parents=True);game=out/'id1';(game/'gfx').mkdir(parents=True);(game/'progs').mkdir();(game/'maps').mkdir()
    index=json.loads((scene/'scenery-index.json').read_text());textures={}
    with (scene/'scenery.mwpak').open('rb') as f:
        for i,t in enumerate(index['textures']):
            raw=read_asset(f,t);magic,w,h=struct.unpack_from('>4sHH',raw)
            if magic!=b'MWT1':raise ValueError('Texture magic')
            textures[i]=np.frombuffer(raw[8:],np.uint8).reshape(h,w,4)
    bsa=BSA(child_ci(resolve_data_files(state['data_files']),'Morrowind.bsa'))
    ground={};materials=json.loads((workspace/'generated/seyda-neen/materials.json').read_text())
    for key,m in materials.items():
        if not m.get('texture'):continue
        path=normpath('textures/'+m['texture']); candidates=[str(PurePosixPath(path).with_suffix('.dds')),path]
        source=next(p for p in candidates if p in bsa.entries)
        ground[int(key)]=ground_copy(bsa_read(bsa,source))
    ground[0]=ground_copy(bsa_read(bsa,'textures/_land_default.dds'))
    samples=np.concatenate([t[:,:,:3].reshape(-1,3)[::4] for t in textures.values()]+[np.array(i).reshape(-1,3) for i in ground.values()])
    palette=scene_palette(samples,supplied_palette)
    pal=Image.new('P',(1,1));pal.putpalette(palette)
    def quantize(im):return im.convert('RGB').quantize(palette=pal,dither=Image.Dither.NONE)
    (game/'gfx/palette.lmp').write_bytes(bytes(palette))
    colours=np.array(palette,float).reshape(256,3);fog=bytearray()
    for level in range(16):
        rgb=colours*(1-level/15)+np.array([102,119,136])*level/15
        fog.extend(np.argmin(((rgb[:,None,:]-colours[None,:,:])**2).sum(axis=2),axis=1).astype(np.uint8).tobytes())
    (game/'gfx/fog.lmp').write_bytes(fog)
    (game/'gfx/colormap.lmp').write_bytes(colormap_bytes(palette))
    # Original project graphics, generated from host fonts; no Quake artwork.
    font=ImageFont.truetype(str(fallback_font_path) if fallback_font_path else 'DejaVuSansMono.ttf',8);chars=Image.new('P',(128,128),0);chars.putpalette(palette);d=ImageDraw.Draw(chars)
    for c in range(256):
        if 32<=c%128<127:d.text(((c%16)*8,(c//16)*8-1),chr(c%128),font=font,fill=254)
    # Preserve the prior atlas byte-for-byte on disk; only one font is active.
    (game/'gfx/font-retro.lmp').write_bytes(chars.tobytes())
    readable=readable_atlas()
    (game/'gfx/font-readable.lmp').write_bytes(readable)
    lumps=[('conchars',64,readable)]
    for name in ['disc','backtile','ram','net','turtle']:
        im=Image.new('P',(24,24),224);lumps.append((name,66,struct.pack('<ii',24,24)+im.tobytes()))
    (game/'gfx.wad').write_bytes(wad(lumps))
    for name,size,label in [('conback',(320,200),'AmiWind development console'),('loading',(160,24),'Loading AmiWind...'),('pause',(80,24),'Paused')]:
        im=Image.new('P',size,224);im.putpalette(palette);d=ImageDraw.Draw(im);d.text((8,8),label,font=font,fill=254)
        (game/'gfx'/f'{name}.lmp').write_bytes(struct.pack('<ii',*size)+im.tobytes())
    generated={};reports=[]
    grouped_models={r['model_index'] for r in index['references'] if r.get('scene_groups')}
    def tasks():
        with (scene/'scenery.mwpak').open('rb') as archive:
            for mi,m in enumerate(index['models']):
                used={mat['texture_index'] for mat in m['materials'] if mat['texture_index'] is not None}
                yield mi,m,read_asset(archive,m),{ti:textures[ti] for ti in used},palette,grouped_models
    workers=min(resolve_jobs(jobs),max(1,len(index['models'])))
    print(f'Scene preview workers: {workers}',flush=True)
    for mi,raw,generated_model,report in ordered_map(_preview_model,tasks(),workers):
        if report is not None:reports.append(report)
        if generated_model is not None:
            generated[mi]=generated_model
            (game/generated_model[0]).write_bytes(raw)
        print('preview',mi+1,'/',len(index['models']),flush=True)
    # A tiny original player placeholder; first-person view does not draw itself.
    skin=Image.new('P',(16,16),224)
    (game/'progs/player.mdl').write_bytes(mdl([[0,0,0],[1,0,0],[0,1,0]],[[0,1,2]],[(0,0),(1,0),(0,1)],skin))
    # Ground and liquids keep actual LAND heights and material assignment.
    grids=json.loads((workspace/'generated/seyda-neen/terrain-source.json').read_text());cells={tuple(g['cell']):g for g in grids}
    def terrain(wx,wy):
        cx=math.floor(wx/8192);cy=math.floor(wy/8192);g=cells[cx,cy]
        ix=round((wx-cx*8192)/128);iy=round((wy-cy*8192)/128)
        return g['heights'][iy][ix],g['materials'][min(15,iy//4)][min(15,ix//4)]
    terrain_lumps=[(f'g{k}',68,miptex(f'g{k}',quantize(im))) for k,im in ground.items()]
    for n,c in [('stone',(80,79,70)),('*water',(65,87,91)),('sky',(102,119,136)),('clip',(0,0,0))]:
        im=Image.new('RGB',(64 if n!='sky' else 256,64 if n!='sky' else 128),c)
        if n=='*water':im=Image.open(io.BytesIO(bsa_read(bsa,'textures/water/water00.dds'))).convert('RGB').resize((64,64),Image.Resampling.BOX)
        terrain_lumps.append((n,68,miptex(n,quantize(im))))
    (out/'town.wad').write_bytes(wad(terrain_lumps))
    brushes=town_ground_brushes(grids)
    extent=max(abs(v) for b in BOUNDS for v in b)
    # The ground apron overlaps the world map beyond the unchanged town core.
    # Keep the sky enclosure outside that real LAND, never in the view radius.
    sea=SEA_EXTENT
    bottom=town_ground_base(grids)
    sky_top=max(512,max(p[2] for tri,_ in town_ground_triangles(grids) for p in tri)+256)
    brushes.append(box([-sea,-sea,bottom+12],[sea,sea,0],'*water'))
    brushes+= [box([-sea-32,-sea-32,bottom-32],[sea+32,sea+32,bottom],'stone'),
               box([-sea-32,-sea-32,sky_top],[sea+32,sea+32,sky_top+32],'sky'),
               box([-sea-32,-sea-32,bottom],[-sea,sea+32,sky_top],'sky'),
               box([sea,-sea-32,bottom],[sea+32,sea+32,sky_top],'sky'),
               box([-sea,-sea-32,bottom],[sea,-sea,sky_top],'sky'),
               box([-sea,sea,bottom],[sea,sea+32,sky_top],'sky')]
    entities=[];refs=0
    for r in index['references']:
        mi=r['model_index']
        if mi not in generated:continue
        path,centre,tris=generated[mi];pos=list(r['position']);rx,ry,rz=r['rotation_radians'];scale=r['scale']
        # Alias format has no per-instance scale. Bake variants if needed in later pass.
        if abs(scale-1)>0.02:continue
        pos[0]+=centre[0]*math.cos(rz)+centre[1]*math.sin(rz);pos[1]+=-centre[0]*math.sin(rz)+centre[1]*math.cos(rz)
        local=[(pos[0]-CENTRE[0])*SCALE,(pos[1]-CENTRE[1])*SCALE,pos[2]*SCALE]
        if not all(BOUNDS[0][a]<=local[a]<=BOUNDS[1][a] for a in range(2)):continue
        name=index['models'][mi]['source'];refs+=1
        entities.append('{\n"classname" "aw_static"\n"model" "'+path+'"\n"origin" "'+' '.join(f'{n:.3f}' for n in local)+'"\n"angles" "0 '+str(-rz*180/math.pi)+' 0"\n}')
        if any(t in name for t in ['house_','shack_02','shack_03','lighthouse','tower_thatch']):
            lo,hi=index['models'][mi]['bounds'];cx=(lo[0]+hi[0])/2;cy=(lo[1]+hi[1])/2
            bx=(pos[0]-CENTRE[0]+cx*math.cos(rz)+cy*math.sin(rz))*SCALE;by=(pos[1]-CENTRE[1]-cx*math.sin(rz)+cy*math.cos(rz))*SCALE
            hx=(hi[0]-lo[0])*.38*SCALE;hy=(hi[1]-lo[1])*.38*SCALE
            brushes.append(box([bx-hx,by-hy,max(-500,(pos[2]+lo[2])*SCALE)],[bx+hx,by+hy,(pos[2]+hi[2])*SCALE],'clip',-rz))
    spawn=[(-11200-CENTRE[0])*SCALE,(-71504-CENTRE[1])*SCALE,terrain(-11200,-71504)[0]*SCALE+32]
    entities.append('{\n"classname" "info_player_start"\n"origin" "'+' '.join(map(str,spawn))+'"\n"angle" "90"\n}')
    text='{\n"classname" "worldspawn"\n"wad" "town.wad"\n"message" "AmiWind / Seyda Neen"\n'+ '\n'.join(brushes)+'\n}\n'+'\n'.join(entities)+'\n'
    (out/'seyda.map').write_text(text)
    config='''unbindall
bind w +forward
bind s +back
bind a +moveleft
bind d +moveright
bind UPARROW +forward
bind DOWNARROW +back
bind LEFTARROW +moveleft
bind RIGHTARROW +moveright
bind SPACE +jump
bind SHIFT +speed
bind ESCAPE quit
bind ` toggleconsole
bind F10 toggleconsole
bind e +moveup
bind q +movedown
+mlook
sensitivity 3
cl_forwardspeed 120
cl_backspeed 120
cl_sidespeed 120
cl_movespeedkey 1.8
viewsize 120
crosshair 1
r_ambient 128
r_fullbright 0
r_drawviewmodel 0
bind F6 aw_music_next
bind F8 aw_music_mode
bgmvolume 0.6
_snd_mixahead 0.3
r_maxsurfs 12288
r_maxedges 24576
map seyda
'''
    (game/'quake.rc').write_text('exec default.cfg\nexec autoexec.cfg\n');(game/'default.cfg').write_text(config);(game/'autoexec.cfg').write_text('')
    report={'format':'AmiWind Quake scene experiment','scale':SCALE,'centre':CENTRE,'extent':extent,'bounds':BOUNDS,'ground_bounds':GROUND_BOUNDS,'sea_extent':SEA_EXTENT,'ground_base':bottom,'references':refs,'models':reports,'spawn':spawn,
            'scope':'bounded LAND + reduced alias meshes + alpha tree sprites + approximate building clip brushes; no actors/interiors/quests; non-unit scale references currently omitted'}
    if supplied_palette is not None:
        report['palette_source']={'kind':'explicit RGB palette','bytes':768,'sha256':hashlib.sha256(supplied_palette).hexdigest()}
    (out/'scene-report.json').write_text(json.dumps(report,indent=2)+'\n');print('references',refs,'brushes',len(brushes));return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);p.add_argument('--scene',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--fallback-font',type=Path,help='Explicit DejaVuSansMono.ttf path for generated console graphics')
    p.add_argument('--palette',type=Path,help='Optional exact 768-byte conversion RGB palette; default derives colours from scene samples')
    add_jobs(p);a=p.parse_args();prepare(a.workspace,a.scene,a.out,a.jobs,a.fallback_font,a.palette)
