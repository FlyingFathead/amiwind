/* SPDX-License-Identifier: GPL-2.0-or-later
 *
 * The surface extent limit (ENGINE-SURFACE-EXTENT-67): the largest texture extent, in texels, of a lit surface.
 *
 * Quake's is 256. The renderer builds each visible lit surface into a surface-cache block of
 * (extent >> mip) x (extent >> mip) texels and lights it from a lightmap of (extent >> 4) + 1 samples per axis, so
 * the limit bounds three things together, all sized here at compile time: the load check (model.c
 * CalcSurfaceExtents), the cache block's width and bytes (d_surf.c D_SCAlloc) and the lightmap scratch every lit
 * surface is built in (r_surf.c blocklights). A forced coarser mip would shrink the block but not the lightmap grid,
 * which follows the full extent; blocklights is therefore sized from the limit, never from a mip.
 *
 * Why a larger limit: the map converter cuts every surface whose span passes the limit into pieces (a guarded span
 * over limit - 16 is cut limit - 32 texels from its low grid line, tools/surface_extent.py), and a large face with a
 * dense or much repeated texture becomes many faces: the Dagoth scaffold of Akulakhan's Chamber is 360 triangles in
 * the game's files and 1,599 faces in the v0.0.67-dev1 room store after the cut at 256 (its ropes repeat their
 * texture 999 times along their length). What a larger limit costs is bigger cache blocks (up to
 * 240 KB at 512 against 56 KB, in a 2 MiB cache, vid_amiga.c AW_SURFCACHE_DEFAULT) and a larger lightmap scratch.
 *
 * A build setting, never a run-time one: tools/build.py --surface-extent N (tools/surface_extent.py SUPPORTED, the
 * tested values only: 256, 384, 512, 768, 1024) compiles the engine with -DAW_SURF_EXTENT=N (tools/build_aga.py), and
 * the converter cuts the models it routes at the same value. Not given, the engine source's value below: 256, the
 * engine Quake had. An engine accepts every map made at its limit or lower.
 */
#ifndef AW_SURFEXT_H
#define AW_SURFEXT_H

#ifndef AW_SURF_EXTENT
#define AW_SURF_EXTENT 256
#endif

#if AW_SURF_EXTENT != 256 && AW_SURF_EXTENT != 384 && AW_SURF_EXTENT != 512 && AW_SURF_EXTENT != 768 && \
    AW_SURF_EXTENT != 1024
#error "AW_SURF_EXTENT: a tested value only (256, 384, 512, 768, 1024; tools/surface_extent.py SUPPORTED)"
#endif

/* lightmap samples per axis of the largest surface, (extent >> 4) + 1, and the scratch's side: one sample more,
 * as Quake's 18 x 18 for 17 x 17 at 256 */
#define AW_SURF_LIGHT_SAMPLES ((AW_SURF_EXTENT >> 4) + 1)
#define AW_SURF_LIGHT_SIDE (AW_SURF_LIGHT_SAMPLES + 1)
/* the largest cache block's texels, at mip 0: 0x10000 at 256, as Quake's D_SCAlloc bound */
#define AW_SURF_BLOCK_BYTES (AW_SURF_EXTENT * AW_SURF_EXTENT)

#endif
