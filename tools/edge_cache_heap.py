# SPDX-License-Identifier: GPL-3.0-only
"""Exact world-edge cache prefix and conservative generic BSP cost."""
import hashlib
from pathlib import Path
import struct

# Re-pinned 2026-10-07 for the warning cleanup: model.c (line split, name buffer
# 10->16, Mod_PointInLeaf signature matches model.h) and r_draw.c (tedge static).
# Edge-cache allocation is unchanged.
# Re-pinned 2026-10-08 for unsigned texinfo/marksurface/leaf-mark reads and the
# double-precision CalcSurfaceExtents rule (model.c); edge-cache allocation is
# unchanged.
# Re-pinned 2026-10-08 for Q_sscanf in model.c (engine text parsing,
# ENGINE-FPSP-MISSING-31) and the renderer edge counters in r_draw.c
# (dbg rcount); edge-cache allocation is unchanged.
# Re-pinned 2026-10-08 for BSP sections decoded from bounded slices
# (LOADER-STAGING-PEAK-32): AW_InitEdgeCache and every resident allocation are
# unchanged; the decoded Hunk of all shipped maps is byte-identical to the
# staged loader's. Only the temporary input changed (check_world_map_heap).
# Re-pinned 2026-10-08 for CHIM brush loading (model.c, model.h): the decoders
# allocate through AW_BrushAlloc, which is Hunk_AllocName unless a CHIM arena
# is set, and Mod_LoadBrushModel runs the same sections in the same order. Legacy
# loads, AW_InitEdgeCache and every Hunk allocation are unchanged (decoded Hunk
# byte-identical on the slice-load fixtures); CHIM models get no edge cache.
# Re-pinned 2026-10-08 for the merge of v0.0.32-dev (Q_sscanf, renderer edge
# counters) into the CHIM engine branch; edge-cache allocation is unchanged.
# Re-pinned 2026-10-08 for CHIM placed models (model.c, model.h): an arena flag
# decodes a model's chained point hull into hull 0 clipnodes only (no render
# nodes, no Mod_SetParent). Legacy loads and edge-cache allocation unchanged.
# Re-pinned 2026-10-09 for the in-memory diagnostic logs (BOOT-VOLUME-NOT-VALIDATED-33):
# model.c writes bsp-load-profile.txt through aw_log.c; edge-cache allocation is unchanged.
# Re-pinned 2026-10-09 for CHIM streamed statics (model.c): the sprite loader allocates through
# AW_SpriteAlloc, which is Hunk_AllocName unless Mod_LoadSpriteInto sets a zone allocator; edge-cache
# allocation is unchanged.
# Re-pinned 2026-10-10 for ENGINE-FILEBASE-UNBOUNDED-35 (model.c): loadname is sized by
# COM_FILEBASE_SIZE (32, as before); edge-cache allocation is unchanged.
# Re-pinned 2026-10-10 for CHIM bad brush data (model.c, model.h; CHIM-BRUSH-BAD-DATA-35): arena decodes
# catch decoder errors and return a failed load; legacy loads and edge-cache allocation unchanged.
# Re-pinned 2026-10-09 for near/far NPC models (model.c, model.h): Mod_ReleaseAlias frees an optional
# alias model's Cache data and marks its slot unreferenced (aw_npc_lod.c); edge-cache allocation is unchanged.
# Re-pinned 2026-10-10 for crash paths (model.c; ENGINE-MODEL-NAME-SYSERROR-35, ENGINE-LEAF-LIMIT-UNCHECKED-35,
# ENGINE-ENTITY-TEXT-UNBOUNDED-35): name length checks, a leaf-count check, a bounded frame name; edge-cache
# allocation is unchanged.
# Re-pinned 2026-10-15 for CHIM-MODEL-ARENA-RESERVE-41: only placed-model
# arena bounds change; all edge-cache code and legacy loaders are byte-identical.
# Re-pinned 2026-10-20 for shared actor skins (IMAGE-ACTOR-SKIN-REPEATS-46): the alias file loader rebuilds a
# shared-skin model in its own malloc block before decoding; edge-cache code and brush loaders are byte-identical.
# Re-pinned 2026-10-20 for CHIM-PLANE-TYPE-ALL-SLANTED-46: Mod_LoadPlanes sets the type of exact +X/+Y/+Z planes;
# no allocation changes.
# Re-pinned 2026-10-20 for ENGINE-STRICT-WARNINGS-36 (model.c): only Sys_Error format conversions (%ld -> %d for
# int values) and a format attribute on AW_BrushError's declaration; no allocation or loader code changed.
# Re-pinned 2026-10-21 for GHOSTFENCE-NO-ANIMATION-46 (r_draw.c): one static table of CYCLE ints (stillturbtable,
# dbg ghostfence off); no edge-cache allocation changes.
# Re-pinned 2026-10-23 for ALIAS-BUDGET-32MB-48 (model.c): one #define, AW_ALIAS_STREAM_LIMIT, for the alias stream
# (model_alias_stream.inc); edge-cache code and brush loaders are byte-identical.
# Re-pinned 2026-10-25 for the skeletal models (docs/MODULAR_NPCS.md method C): model.h's aliashdr_t gains aw_skel and
# aw_skel_table, model.c includes aw_skel.h for the alias stream; edge-cache code and brush loaders are byte-identical.
# Re-pinned 2026-10-26 for SDK-MALLOC-TRAPS-52 (model.c): its five malloc/calloc calls go through aw_tryalloc.h
# (AW_TryMalloc, AW_TryCalloc: NULL instead of the toolchain malloc's TRAP #7); edge-cache code is byte-identical.
# Re-pinned 2026-10-27 for SKEL-VERTEX-LIMIT-52 (model.c): AW_AliasExceptionAllows split into AW_AliasCrcAdd and
# AW_AliasExceptionMatches (the alias stream reader checks an extended model's model-budgets.txt line with a CRC-32 it
# computes while reading); edge-cache code and brush loaders are byte-identical.
# Re-pinned 2026-10-30 for ANIMKIT-COVERAGE-35 (model.c): the generic alias loader sizes and keeps a skeletal model's
# block after its rest frame and links it through the aw_alias_skel_link hook; edge-cache code and brush loaders are
# byte-identical.
# Re-pinned 2026-11-01 for ENGINE-MODEL-TABLE-58 (model.c, model.h): MAX_MODELS 512; mod_known keeps 256 static slots
# (model_slot_capacity below) and pages the rest only when a map needs them; edge-cache code and brush loaders are
# byte-identical.
# Narrowed 2026-11-09 (BUILD-CHIM-HEAP-KEY-LOADER-63): model.c is pinned by its brush and edge-cache loaders only
# (tools/engine_loader_policy.py brush_edge_digest; its limits, tables and static buffers count too), so an alias or
# sprite reader edit no longer refuses this policy. The whole-file pin of 2026-11-01 was
# dc882f24752a953f769370a23957cb300eb5bd7ac7c699ef048e0eb77084a1be; MODEL_C_PIN='whole' (environment
# AMIWIND_EDGE_PIN=whole) keeps that method selectable with the whole-file hash below.
# Re-pinned 2026-11-09 for the shared actor shapes (IMAGE-BIGGER-THAN-ORIGINAL-62, BUILD-EDGE-PIN-SHARED-SHAPES-63):
# the digest gains only the two defines AW_SHAPE_SHARED and AW_SHAPE_SHARED_REF (the alias file loader's shape
# reference); the packed-edge allocation is unchanged. Whole-file hash of the same model.c below.
# Re-pinned 2026-11-09 for the actor skin tiles (IMAGE-BIGGER-THAN-ORIGINAL-63, method B, off by default): the digest
# gains only the five defines AW_SKIN_TILED, AW_TILE, AW_TILE_BYTES, AW_TILE_RUN and AW_TILE_GAP of the alias file
# loader's tiled skin (checked: the dev2 model.c gives the earlier digest 90cd1fbc...; no other define or brush or
# edge-cache line differs); the packed-edge allocation is unchanged. Whole-file hash of the same model.c below.
# Re-pinned 2026-11-09 for BUILD-CHIM-HEAP-KEY-LOADER-63 (engine_loader_policy VERSION 2): a #define or declaration
# counts only when the brush and edge-cache loaders reach it, directly or through other counted items, so the tiled
# skin and shared shape defines of the alias file loader drop out (checked: the dev2 model.c gives the same digest
# b86d25b6...); model.c itself is unchanged and so is the packed-edge allocation. Whole-file hash unchanged below.
# Re-pinned 2026-12-21 for PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73 (r_draw.c): R_EmitEdge may start its search of a
# row's new edges at the row's last insertion (aw_edge_hint); no edge-cache line, table or allocation changes.
# Re-pinned 2026-12-23 for ENGINE-SURFACE-EXTENT-67 (model.c, v0.0.76): CalcSurfaceExtents refuses a surface over the
# build's surface extent limit (aw_surfext.h AW_SURF_EXTENT, 256 by default, the value it compared with before) and
# model.c includes aw_surfext.h; no edge, surface or edge-cache allocation changes, so the packed-edge allocation is
# unchanged. Before: brush_edge_digest b86d25b6...; the whole-file pin read ce7143b3..., while the line's model.c
# hashed d0b621e3... Whole-file hash of the same model.c below.
# Re-pinned 2026-12-31 for STORAGE-AUDIT-SINGLE-PARTITION-77 (model.c, v0.0.79): AW_LumpBytes and AW_BrushStreamBegin
# take a packed file's true bytes through aw_brush_stream_read when it is set, before their own seek and read. Checked
# item by item against the base (brush_edge_items): the same 29 allocation calls, no edge, surface or edge-cache line,
# table or size changes, so the packed-edge allocation is unchanged. Before: brush_edge_digest da54b0fe...
# Re-pinned 2027-01-01 for PRISON-SHIP-RENDER-COST-56 (r_draw.c): a face that leaves the clipper with no edge is counted
# while dbg rcount 5 is on (aw_faceuse.h AW_FACE_OFF); no edge-cache line, table or allocation changes.
# Re-pinned 2027-01-01 for PRISON-SHIP-RENDER-COST-56 (r_draw.c): a face with no edge record is no longer put on the
# surface list (r_edgemade). The cache's own lines (the offsets kept, the fully clipped mark, the test of whose edge it
# is) and every table and allocation are unchanged.
MODEL_C_WHOLE_SHA256='ea4aab42f3086311b07b65e12690c43f9291c81da4a251ce73d6ee3f449bf38f'
SOURCE_HASHES={
    'model.c':'75622a72eaa447818888d3663b7a1612f217866aaffbf1d679e39abac383c43e',   # brush_edge_digest
    'model.h':'34d8a139baba066b2d775a591b35fc4cd1e8a7326d34ca7759d036a1654244f8',
    'r_draw.c':'f10437698d1e504b19147bdcd9c85bb4ce4d3f76ced705d165964fdd54adc8c7',
    'asm_draw.h':'15dafafe33898852972379fc48524346c287a342ba95f17c01becdc75926eba1',
}

def pins():
    """The pins compared: SOURCE_HASHES, or with AMIWIND_EDGE_PIN=whole model.c by its whole-file hash."""
    import os
    if os.environ.get('AMIWIND_EDGE_PIN')=='whole':
        return dict(SOURCE_HASHES,**{'model.c':MODEL_C_WHOLE_SHA256})
    return SOURCE_HASHES

def source_digest(source,name):
    """SHA-256 of an engine file as the pin reads it: model.c by its brush and edge-cache loaders (unless whole)."""
    import os
    if name=='model.c' and os.environ.get('AMIWIND_EDGE_PIN')!='whole':
        from engine_loader_policy import brush_edge_digest
        return brush_edge_digest((source/name).read_text(encoding='utf-8'))
    return hashlib.sha256((source/name).read_bytes()).hexdigest()

def runtime_policy(source):
    source=Path(source)
    text=(source/'model.h').read_text()
    if '#define AW_EDGE_CACHE_SPLIT 1' not in text:
        return dict(mode='embedded',edge_cache_split=0,model_slot_static_delta=0)
    if not SOURCE_HASHES or any(source_digest(source,name)!=sha for name,sha in pins().items()):
        raise ValueError('Unrecognized packed-edge allocation policy')
    return dict(mode='world_prefix',edge_cache_split=1,source_sha256=SOURCE_HASHES,
        model_slot_capacity=256,immutable_edge_bytes=4,
        note='Allocation/source policy. Renderer output, target ABI and native acceptance are separate gates.')

def prefix(lumps,method=None):
    """The world edge-cache prefix: edges of every face the world model, a node or a leaf mark can draw.
    method: 'vector' (default; numpy spans) or 'python' (the earlier per-face loop, kept selectable;
    env AMIWIND_HEAP_AUDIT_METHOD). Both give the same result (tests/test_edge_cache_heap.py and every
    map of the dev5 full build); the loop was a fifth of the world map heap audit's remaining time
    (BUILD-IMAGE-HEAP-AUDIT-UNDERUSED-36). For a broken map both raise; when it has several faults the
    one named first may differ."""
    from sprite_heap import efrag_method
    if efrag_method(method)=='python':
        return prefix_python(lumps)
    return prefix_vector(lumps)

def prefix_vector(lumps):
    import numpy as np
    # struct.iter_unpack checks each lump's length up front (the same struct.error as the loop)
    struct.iter_unpack('<HhihH4Bi',lumps['faces']);struct.iter_unpack('<i2h6h2H',lumps['nodes'])
    struct.iter_unpack('<i',lumps['surfedges']);struct.iter_unpack('<H',lumps['marksurfaces'])
    models=list(struct.iter_unpack('<9f7i',lumps['models']))
    face_rows=np.frombuffer(lumps['faces'],dtype=np.dtype([('plane','<u2'),('side','<i2'),('first','<i4'),
                                                           ('count','<i2'),('tex','<u2'),('styles','u1',(4,)),
                                                           ('light','<i4')]))
    node_rows=np.frombuffer(lumps['nodes'],dtype=np.dtype([('plane','<i4'),('children','<i2',(2,)),
                                                           ('box','<i2',(6,)),('first','<u2'),('count','<u2')]))
    sequence=np.frombuffer(lumps['surfedges'],dtype='<i4').astype(np.int64)
    marks=np.frombuffer(lumps['marksurfaces'],dtype='<u2').astype(np.int64)
    edges=len(lumps['edges'])//4
    if not models:raise ValueError('Missing edge-cache world model')
    face_count=len(face_rows)
    first=np.concatenate(([models[0][14]],node_rows['first'].astype(np.int64),marks))
    count=np.concatenate(([models[0][15]],node_rows['count'].astype(np.int64),np.ones(len(marks),dtype=np.int64)))
    if ((first<0)|(count<0)|(first+count>face_count)).any():raise ValueError('Invalid edge-cache face span')
    protected=_spans(np,first,count,face_count)
    limit=1 if edges else 0
    faces=np.flatnonzero(protected)
    span_first=face_rows['first'][faces].astype(np.int64);span_count=face_rows['count'][faces].astype(np.int64)
    if ((span_first<0)|(span_count<0)|(span_first+span_count>len(sequence))).any():
        raise ValueError('Invalid edge-cache edge span')
    used=np.abs(sequence[_spans(np,span_first,span_count,len(sequence))])
    if used.size:
        if (used>=edges).any():raise ValueError('Invalid edge-cache edge index')
        limit=max(limit,int(used.max())+1)
    return dict(prefix_edges=limit,protected_faces=int(faces.size),all_edges=edges)

def _spans(np,first,count,length):
    """Boolean mask of [first, first+count) over 0..length-1 (spans already checked to fit)."""
    keep=count>0
    change=np.zeros(length+1,dtype=np.int64)
    np.add.at(change,first[keep],1);np.add.at(change,first[keep]+count[keep],-1)
    return np.cumsum(change[:length])>0

def prefix_python(lumps):
    faces=list(struct.iter_unpack('<HhihH4Bi',lumps['faces']))
    nodes=list(struct.iter_unpack('<i2h6h2H',lumps['nodes']))
    models=list(struct.iter_unpack('<9f7i',lumps['models']))
    sequence=[v[0] for v in struct.iter_unpack('<i',lumps['surfedges'])]
    edges=len(lumps['edges'])//4
    if not models:raise ValueError('Missing edge-cache world model')
    protected=set()
    def add(first,count):
        if first<0 or count<0 or first+count>len(faces):raise ValueError('Invalid edge-cache face span')
        protected.update(range(first,first+count))
    add(*models[0][14:16])
    for node in nodes:add(*node[9:11])
    for mark, in struct.iter_unpack('<H',lumps['marksurfaces']):add(mark,1)
    limit=1 if edges else 0
    for index in protected:
        first,count=faces[index][2:4]
        if first<0 or count<0 or first+count>len(sequence):raise ValueError('Invalid edge-cache edge span')
        for value in sequence[first:first+count]:
            edge=abs(value)
            if edge>=edges:raise ValueError('Invalid edge-cache edge index')
            limit=max(limit,edge+1)
    return dict(prefix_edges=limit,protected_faces=len(protected),all_edges=edges)
