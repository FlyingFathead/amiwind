#!/usr/bin/env python3
"""Build the GPLv2 AGA runtime and a maintainer-only boot image.

CAPACITY FIRST: before starting the build, verify enough usable storage for ALL
required content, conversion intermediates, staging copies, temporary images,
readback verification and a margin. Include filesystem/quota limits and shared
RAM limits for memory-backed scratch. If capacity is insufficient, arrange it
before expensive work; never omit NPC models or the gallery to make a build fit.

All NPCs must be included and loadable by the engine for the game to be complete.
NPC gallery creation MUST NOT be skipped except for exceptional, explicitly
requested debugging purposes. Build time and disk usage are not reasons to omit it.

Normal builds and recovery MUST include the gallery; missing input/model/catalogue
content is an error, never an automatic opt-out. Only the maintainer's explicit
--no-npc-gallery permits debugging-only omission of inspection assets. It must
never remove required game NPC content or change the normal default.

Skipping NPC model creation together with the gallery is pointless and
counterproductive for a complete build: all character models are still required
in the final product. Exceptional debugging may temporarily isolate the gallery;
it cannot reduce the final game's required content.

BOTH GALLERIES REQUIRE OUTSIDE APPROVAL FOR EXCEPTIONS: the NPC gallery and
upcoming static-asset gallery, including their model generation, catalogues,
coverage, quality and validation, must not be disabled, reduced or bypassed
without a specific documented case/scenario and explicit approval from the
project owner. The builder or contributor cannot approve its own exception.
Time pressure, storage pressure and convenience are not approval. Existing
--no-npc-gallery support is only a mechanism for a maintainer-approved exceptional
debugging case; its availability does not grant permission to use it.

A complete game requires all of its NPC and other game assets intact, packaged
and loadable by the engine. Skipping model/asset creation with either gallery is
pointless and counterproductive: those assets are required in the final product
anyway. A debugging exception cannot redefine a complete build. Loadable does not
mean all assets must be resident in memory simultaneously. The static-asset
gallery remains planned; this contract does not claim it is implemented.
"""
import argparse
import hashlib
import json
import math
import os
import re
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from mwad.paths import copy_tree, ensure_external
from prepare_music import playlists, unpack_stream
from check_aga_binary import check_binary
import check_fpu_unimplemented
import check_fpcr_store_clobber
import repeated_tables
import static_memory
from amiga_fs import check_image, check_payload_names, check_payload_host_paths
from project_version import check_native_versions, public_version, require_private_test_version
VERSION = public_version()   # the image shows it (BUILD-VERSION-GETATTR-TRACE-49: read here, not by project_version)
from build_jobs import add_jobs, resolve_jobs
from build_host import executable_path, make_python_assignment
from vis_options import add_vis_option
import engine_profile
import fpu_support
import known_inputs
import camera_marks
import credits_text
import gym_kits
from fpu_support import LOADER as FPU_LOADER, SELECTOR as CPU_SELECTOR, ENGINE_060

ROOT=Path(__file__).resolve().parents[1]
UPSTREAM_COMMIT='9c62d905151614af3e788ae3145a0d4ecc8a7bb8'
UPSTREAM_SHA256='43353034beb2a43b1af82c735f93c0a8bee8129c1b93d7ba152dd8e60ad3721c'
RUNTIME_SOURCE=ROOT/'engine/aga'
HEAP_LOADER_SOURCE_PATHS = (
    'Makefile',
    'src/model.c', 'src/model_alias_stream.inc', 'src/model.h', 'src/zone.c', 'src/zone.h',
    'src/r_draw.c', 'src/asm_draw.h',
    'src/common.c', 'src/sys_amiga.c',
    'src/aw_guard_torch.c', 'src/aw_torch.c',
    'src/aw_harvest.c', 'src/aw_harvest.h', 'src/aw_harvest_runtime.c', 'src/aw_harvest_runtime.h',
    'src/aw_harvest_proxy.c', 'src/aw_harvest_proxy.h', 'src/aw_placed.c', 'src/aw_placed.h',
    'src/aw_section.c', 'src/aw_section.h', 'src/aw_maps.h', 'src/aw_region.c',
    'src/aw_mappath.c', 'src/aw_mappath.h',
    'src/aw_town.h', 'src/aw_town_table.h',
    'src/aw_scenery.c', 'src/pr_edict.c', 'src/aw_scene.c', 'src/aw_spawn.c', 'src/aw_console.c',
    'src/render.h', 'src/r_sprite.c', 'src/r_efrag.c', 'src/r_main.c',
    'src/cl_parse.c', 'src/cl_main.c', 'src/client.h', 'src/pr_cmds.c', 'src/protocol.h', 'qc/world.qc',
    'src/quakedef.h', 'src/server.h', 'src/net.h', 'src/host.c', 'src/net_main.c', 'src/net_loop.c',
)
RUNTIME_BUILD_DIR='runtime'
# The engine compiles warning-free; the build fails on any compiler warning
# (see build_engine). Do not add -Wno-* flags to hide new ones.
CC_FLAGS=' -std=gnu89'

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def run(args,cwd=None,env=None,capture=False):
    if not capture:
        subprocess.run(list(map(str,args)),cwd=cwd,env=env,check=True);return None
    # Echo the combined output and return it for inspection (compiler warnings).
    result=subprocess.run(list(map(str,args)),cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                          text=True,errors='replace')
    print(result.stdout,end='',flush=True)
    if result.returncode:raise subprocess.CalledProcessError(result.returncode,str(args[0]))
    return result.stdout
def heap_watcher_summary(report, report_path):
    """Expose estimated use and spare capacity; never invent target measurements."""
    budget = report['heap_budget_bytes']
    baseline = report['baseline_reserve_bytes']
    safety = report['safety_headroom_bytes']
    worst = next(row for row in report['maps'] if row['map'] == report['worst_map'])
    peak = worst['peak_loader_bytes']
    static = worst.get('additional_static_allowance_bytes',0)
    external = worst.get('additional_external_allocation_allowance_bytes',0)
    committed = peak + baseline + safety + static + external
    return {
        'schema_version': 1,
        'status': 'estimate_failed' if report['failing_maps'] else 'estimate_passed',
        'measurement_kind': 'target-ABI static estimate',
        'heap_budget_bytes': budget,
        'worst_map': worst['map'],
        'estimated_map_peak_used_bytes': peak,
        'estimated_free_before_reserves_bytes': budget - peak,
        'non_map_reserve_bytes': baseline,
        'required_safety_headroom_bytes': safety,
        'additional_static_allowance_bytes': static,
        'additional_external_allocation_allowance_bytes': external,
        'estimated_committed_with_reserves_bytes': committed,
        'estimated_growth_margin_after_reserves_bytes': budget - committed,
        'map_count': report['map_count'],
        'over_budget_maps': list(report['failing_maps']),
        'report': Path(report_path).name,
        'report_sha256': digest(report_path),
        'loader_source_sha256': report.get('loader_source_sha256', {}),
        'runtime_validation': 'pending',
        'runtime_measured_used_bytes': None,
        'runtime_measured_free_bytes': None,
        'runtime_log': 'heap-audit.log',
        'acceptance': report['acceptance'],
    }

HEAP_BYPASS = ROOT/'config/heap-bypass.json'
BYPASS_STATUS = 'temporary pre-CHIM bypass'


def load_heap_bypass(path=HEAP_BYPASS):
    """{map file name: entry} of the temporary pre-CHIM heap bypass (repository file only)."""
    path = Path(path)
    if not path.is_file():
        return {}
    record = json.loads(path.read_text(encoding='utf-8'))
    if record.get('format') != 'AmiWind heap bypass 1':
        raise ValueError('Unknown heap bypass file: ' + str(path))
    entries = {}
    for row in record['temporary_pre_chim_heap_bypass']:
        if (not re.fullmatch(r'[a-z0-9_]+\.bsp', row.get('map', '')) or row['map'] in entries or
                not re.fullmatch(r'[0-9a-f]{64}', row.get('sha256', '')) or row.get('builder') != 'legacy' or
                not row.get('until') or not row.get('bug') or not row.get('decision')):
            raise ValueError('Invalid heap bypass entry: ' + str(row.get('map')))
        entries[row['map']] = row
    return entries


def heap_bypass(failures, hard_failures, maps_dir, entries, builder='legacy'):
    """(bypassed rows, refused rows) for allowance-only failures of listed maps.

    A listed map is bypassed only with the legacy builder, its exact recorded
    bytes (SHA-256) and no allocation-ceiling failure. Everything else stays a
    failure; refusals are recorded with their reason."""
    bypassed, refused = [], []
    for name in failures:
        entry = entries.get(name)
        if entry is None:
            continue
        row = {'map': name, 'sha256': entry['sha256'], 'until': entry['until'], 'bug': entry['bug']}
        actual = digest(Path(maps_dir)/name) if maps_dir is not None and (Path(maps_dir)/name).is_file() else None
        if builder != entry['builder']:
            refused.append({**row, 'reason': 'built by builder %s; the bypass ends with %s' % (builder, entry['until'])})
        elif name in hard_failures:
            refused.append({**row, 'reason': 'allocation ceiling failure; never bypassed'})
        elif actual != entry['sha256']:
            refused.append({**row, 'actual_sha256': actual, 'reason': 'map bytes differ from the listed recorded map'})
        else:
            bypassed.append({**row, 'status': BYPASS_STATUS, 'decision': entry['decision']})
    return bypassed, refused


def apply_map_budget_policy(report, policy='strict', receipt_path=None, maps_dir=None, bypass=None, builder='legacy'):
    """Opt in to modeled reserve warnings; never waive loader/allocation errors.

    The temporary pre-CHIM heap bypass (config/heap-bypass.json, maintainer
    decision, HEAP-SEYDA-OVERLAP-32) accepts allowance-only failures of the
    listed recorded maps with their exact bytes (maps_dir), legacy builder only;
    it is recorded and the production gate says so."""
    if policy not in ('strict', 'warning'):
        raise ValueError('Map budget policy must be strict or warning')
    ceiling = report['heap_budget_bytes']
    if ceiling <= 0 or report['baseline_reserve_bytes'] <= 0 or report['safety_headroom_bytes'] <= 0:
        raise ValueError('Invalid heap ceiling or reserve data')
    hard_failures = [row['map'] for row in report['maps'] if row['peak_loader_bytes'] >= ceiling]
    bypassed, refused = heap_bypass(list(report['failing_maps']), hard_failures, maps_dir,
                                    load_heap_bypass() if bypass is None else bypass, builder)
    clearance = {row['map']: row.get('estimated_clearance_bytes') for row in report['maps']}
    for row in bypassed:
        row['estimated_clearance_bytes'] = clearance.get(row['map'])
    failures = [name for name in report['failing_maps'] if name not in {row['map'] for row in bypassed}]
    status = ('estimate_allocation_ceiling_failed' if hard_failures else
              'estimate_warning_needs_adjustment' if failures and policy == 'warning' else
              'estimate_failed' if failures else
              'estimate_passed_with_temporary_pre_chim_bypass' if bypassed else 'estimate_passed')
    passed = not failures and not hard_failures
    decision = {'policy': policy, 'status': status,
                'modeled_allowance_passed': not failures and not bypassed,
                'private_assembly_allowed': not hard_failures and (not failures or policy == 'warning'),
                'production_memory_gate_passed': passed,
                'production_memory_gate': ('failed' if not passed else
                    'passed with %s: %s' % (BYPASS_STATUS, ', '.join(row['map'] for row in bypassed)) if bypassed
                    else 'passed'),
                'temporary_pre_chim_bypass': bypassed, 'bypass_refused': refused, 'builder': builder,
                'heap_budget_bytes': ceiling,
                'baseline_reserve_bytes': report['baseline_reserve_bytes'],
                'safety_headroom_bytes': report['safety_headroom_bytes'],
                'allowance_failures': failures, 'allocation_ceiling_failures': hard_failures,
                'runtime_validation': 'pending; runtime allocation errors remain fatal',
                'scope': 'modeled reserve allowance only; assets, geometry, collision and all other gates unchanged'}
    if receipt_path is not None:
        Path(receipt_path).write_text(json.dumps(decision, indent=2) + '\n', encoding='utf-8', newline='\n')
    if not decision['private_assembly_allowed']:
        raise ValueError('World-map heap clearance estimate failed: ' + status + '; ' + ', '.join(hard_failures or failures))
    return decision


def new_output(path):
    path=ensure_external(path,'AGA build')
    path.mkdir(parents=True,exist_ok=False)
    return path

def combat_summary(report):
    """build.json's short record of the combat data (docs/COMBAT.md)."""
    if not report:
        return {'status': 'not_built'}
    return {'status': 'built', 'actors': report['actors'], 'sounds': sorted(report['sounds']),
            'sound_generators': report.get('sound_generators', {}),
            'fighters': {k: {'model': v['model'], 'bytes': v['bytes'], 'frames': v['frames']}
                         for k, v in report.get('fighters', {}).items()}}


def install_mwscript(stage, id1):
    """Put the compiled game scripts (prepare_mwscript.py) into the payload: id1/mwscript.awm, checked against the
    stage receipt's SHA-256 and read back as an AWMS1 file; hard-linked (stored once), copied where a link cannot be
    made. Nothing else of the stage enters the image (its report stays beside it)."""
    stage = Path(stage)
    receipt = json.loads((stage/'mwscript-receipt.json').read_text(encoding='utf-8'))
    source = stage/'id1'/'mwscript.awm'
    if hashlib.sha256(source.read_bytes()).hexdigest() != receipt.get('sha256'):
        raise ValueError(f'Compiled scripts differ from their stage receipt: {source}')
    from mwscript import awms, ident
    awms.read(source.read_bytes())
    target = Path(id1)/'mwscript.awm'
    if target.exists():
        target.unlink()
    try:
        os.link(source, target);how = 'linked'
    except OSError:
        shutil.copyfile(source, target);how = 'copied'
    return {'file': 'id1/mwscript.awm', 'sha256': receipt['sha256'], 'bytes': target.stat().st_size, 'how': how,
            'unit_key': receipt.get('unit_key'), 'cache': receipt.get('cache'), **ident.check(stage)}


def install_chargen(stage, id1):
    """Put the class questions (prepare_chargen.py, CHARGEN-CENSUS-57) into the payload: id1/character/questions.awq,
    checked against its stage receipt and its AWQ1 or AWQ2 header; copied. CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71: with
    it, each question's voice line the receipt lists (id1/sound/intro/chargenqa<N>.wav and .lip, id1/intro/chargenqa<N>.txt),
    every file checked against the receipt's SHA-256; copied."""
    stage = Path(stage)
    receipt = json.loads((stage/'chargen-receipt.json').read_text(encoding='utf-8'))
    source = stage/'id1'/'character'/'questions.awq'
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != receipt.get('sha256') or raw[:4] not in (b'AWQ1', b'AWQ2'):
        raise ValueError(f'Class questions differ from their stage receipt: {source}')
    target = Path(id1)/'character'/'questions.awq'
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    voices = []
    for stem, voice in sorted((receipt.get('voices') or {}).items()):
        for relative, digest in sorted(voice['files'].items()):
            if not relative.startswith('id1/') or '..' in Path(relative).parts:
                raise ValueError(f'Class question voice outside the payload: {relative}')
            part = stage/relative
            if hashlib.sha256(part.read_bytes()).hexdigest() != digest:
                raise ValueError(f'Class question voice differs from its stage receipt: {part}')
            out = Path(id1)/Path(relative).relative_to('id1')
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(part, out)
        voices.append(stem)
    return {'file': 'id1/character/questions.awq', 'sha256': receipt['sha256'], 'bytes': len(raw),
            'questions': receipt.get('questions'), 'ini': receipt.get('ini'), 'format': raw[:4].decode('ascii'),
            'voices': voices}


def install_item_models(stage, id1):
    """Put the item model table (prepare_item_models.py, ITEM-WORLD-MODELS-58) into the payload: id1/progs/items/
    (one alias model per mesh and models.awt), each file checked against its stage receipt; copied. Returns
    ({mesh key: payload path}, staging record)."""
    from prepare_item_models import read_table
    stage = Path(stage)
    receipt = json.loads((stage/'item-models-receipt.json').read_text(encoding='utf-8'))
    if receipt.get('palette_sha256') != hashlib.sha256((Path(id1)/'gfx/palette.lmp').read_bytes()).hexdigest():
        raise ValueError('Item models were converted with another palette than this image; rebuild the item-models '
                         'stage from the same scene')
    table_raw = (stage/'id1'/receipt['table']).read_bytes()
    if hashlib.sha256(table_raw).hexdigest() != receipt.get('table_sha256'):
        raise ValueError('Item model table differs from its stage receipt')
    table = read_table(table_raw)
    if sorted(table.values()) != sorted(m['path'] for m in receipt['models'].values()):
        raise ValueError('Item model table and receipt name different files')
    for key, row in receipt['models'].items():
        raw = (stage/'id1'/row['path']).read_bytes()
        if hashlib.sha256(raw).hexdigest() != row['sha256'] or raw[:4] != b'IDPO' or table.get(key) != row['path']:
            raise ValueError('Item model differs from its stage receipt: ' + row['path'])
        target = Path(id1)/row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (Path(id1)/receipt['table']).write_bytes(table_raw)
    staged = {'table': 'id1/' + receipt['table'], 'models': len(table), 'bytes': receipt['bytes'],
              'bytes_before_squeeze': receipt['bytes_before_squeeze'], 'held': len(receipt['held']),
              'table_sha256': receipt['table_sha256']}
    from prepare_item_models import install_placed
    staged.update(install_placed(stage, id1, receipt, table))
    return table, staged


def install_focus(stage, id1):
    """Put the focus table (prepare_focus.py, FOCUS-BOX-58) into the payload: id1/focus.awf, checked against its stage
    receipt and its AWF3 header (AWF2 and AWF1 from an earlier stage run still read: no owners, then no record ids);
    hard-linked where it can be, else copied."""
    stage = Path(stage)
    receipt = json.loads((stage/'focus-receipt.json').read_text(encoding='utf-8'))
    source = stage/'id1'/'focus.awf'
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != receipt.get('sha256') or raw[:4] not in (b'AWF1', b'AWF2', b'AWF3'):
        raise ValueError(f'Focus table differs from its stage receipt: {source}')
    target = Path(id1)/'focus.awf'
    if target.exists():
        target.unlink()
    try:
        os.link(source, target);how = 'linked'
    except OSError:
        shutil.copyfile(source, target);how = 'copied'
    return {'file': 'id1/focus.awf', 'sha256': receipt['sha256'], 'bytes': len(raw), 'rooms': receipt.get('rooms'),
            'rows': receipt.get('rows'), 'how': how}


def install_books(stage, id1):
    """Put the book texts (prepare_books.py, BOOK-READER-58) into the payload: id1/books.awb, checked against its
    stage receipt and its AWB1 header; hard-linked where it can be, else copied. The books' pictures
    (BOOK-PICTURE-MARKER-SHOWN-67, tools/book_pictures.py): each stage picture (AWR1, checked against the receipt) on
    this image's final palette (id1/gfx/palette.lmp, after the sky and interface reservations) as its original art,
    id1/bookart/NNN.awi, and a map its table letters as its lettered view, id1/bookart/NNN.awm, from the image's own
    fonts (id1/gfx); a map whose lettering fails a check keeps its original art alone, the problems in the report. A
    picture the texts draw inline (the receipt row's "inline" size) also as id1/bookart/NNN.awd, at that size for the
    page: its clear part transparent, its soft edges laid over the paper it lies on (book_pictures.paper_tone, from the
    image's own reading art when it is here), never on the paper's entries."""
    import book_pictures
    stage = Path(stage)
    receipt = json.loads((stage/'books-receipt.json').read_text(encoding='utf-8'))
    source = stage/'id1'/'books.awb'
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != receipt.get('sha256') or raw[:4] != b'AWB1':
        raise ValueError(f'Book texts differ from their stage receipt: {source}')
    target = Path(id1)/'books.awb'
    if target.exists():
        target.unlink()
    try:
        os.link(source, target);how = 'linked'
    except OSError:
        shutil.copyfile(source, target);how = 'copied'
    rows = receipt.get('picture_files') or []
    palette = (Path(id1)/'gfx/palette.lmp').read_bytes() if rows else b''
    tables = book_pictures.map_tables() if rows else None
    pictures, lettered = [], []
    for row in rows:
        picture = (stage/row['file']).read_bytes()
        if hashlib.sha256(picture).hexdigest() != row['sha256']:
            raise ValueError('Book picture differs from its stage receipt: ' + row['file'])
        (Path(id1)/'bookart').mkdir(exist_ok=True)
        original = book_pictures.original_art(picture, palette)
        (Path(id1)/('bookart/%03d.awi' % row['number'])).write_bytes(original)
        done = {'number': row['number'], 'texture': row['texture'], 'card': row['card'], 'awi_bytes': len(original)}
        if row.get('inline'):
            width, height = row['inline']
            tone = book_pictures.paper_tone(id1, row.get('paper') == 'scroll')
            drawn = book_pictures.inline_art(picture, palette, width, height, tone)
            (Path(id1)/('bookart/%03d.awd' % row['number'])).write_bytes(drawn)
            done.update(inline=[width, height], paper=row.get('paper'), tone=list(tone), awd_bytes=len(drawn))
        entry = book_pictures.map_entry(tables, row['texture_sha256']) if row.get('map') else None
        if entry is not None and entry['key'] == row['map'] and 'labels' in entry:
            view, problems = book_pictures.lettered(picture, tables, entry, id1, palette)
            done['map'] = entry['key']
            if view:
                (Path(id1)/('bookart/%03d.awm' % row['number'])).write_bytes(view)
                done['awm_bytes'] = len(view)
                lettered.append(entry['key'])
            else:
                done['lettering_refused'] = problems
                print('[books] WARNING: the lettered view of %s is refused, its original art only: %s' %
                      (entry['key'], '; '.join(problems)), flush=True)
        elif row.get('map'):
            done['lettering_refused'] = ['the map table %s no longer names this texture' % row['map']]
            print('[books] WARNING: %s: %s' % (row['texture'], done['lettering_refused'][0]), flush=True)
        pictures.append(done)
    return {'file': 'id1/books.awb', 'sha256': receipt['sha256'], 'bytes': len(raw), 'books': receipt.get('books'),
            'books_with_pictures': receipt.get('books_with_pictures'), 'how': how,
            'pictures': pictures,
            'picture_bytes': sum(p['awi_bytes'] + p.get('awm_bytes', 0) + p.get('awd_bytes', 0) for p in pictures),
            'inline_pictures': [p['number'] for p in pictures if 'inline' in p],
            'lettered_maps': lettered,
            'palette_sha256': hashlib.sha256(palette).hexdigest() if rows else None}


def stage_talk_pack(args, id1):
    """The talk pack (the talk stage, tools/talk_pack.py; NPC-TALK-MOUTH-STILL-69) into the image: the engine reads
    id1/talk.awt when a skeletal NPC first speaks (aw_talkpack.c). Checked as the engine reads it (magic, version and
    size) before it is staged; without --talk (a plan without the stage) the image has none and those mouths stay shut,
    as before."""
    folder = getattr(args, 'talk', None)
    if not folder:
        return None
    from talk_pack import NAME, read
    source = Path(folder) / NAME
    raw = source.read_bytes()
    records, heads, bone = read(raw)
    if not records or not heads:
        raise ValueError('The talk pack %s holds no record or no head' % source)
    shutil.copyfile(source, id1 / NAME)
    print('[talk pack] %s: %d records, %d heads, %d bytes (head bone %d)' % (NAME, len(records), len(heads), len(raw),
                                                                             bone), flush=True)
    return {'file': 'id1/' + NAME, 'records': len(records), 'heads': len(heads), 'bytes': len(raw)}


# The Duel page of Extras > Vivec Arena (the engine's aw_arena_page.c; MULTIPLAYER-ARENA-DUEL-76): the approved picture,
# shipped as it is. tools/release.py pins the same file for the source package (tests/test_arena_page.py).
ARENA_PICTURE_SHA256 = 'e9f3397f5577761ae49460b4cb700ddc17fa6618235bbbace9d9aa47eaf6d9bd'


def stage_debug_catalogues(id1, debug_luma=False):
    """Required on-disk metadata: fail the build instead of shipping broken dbg."""
    # camera-marks.txt: the public camera marks of dbg cam recall (docs/CAMERA_MARKS.md), checked as the engine reads them.
    # teleport-names.txt: the named places of dbg tp NAME (engine aw_scene.c named_place), checked as the engine reads them.
    files = [('debug-commands.txt', b'AWDC1'), ('shroompicker.txt', b'AWSP1'), ('camera-marks.txt', b'AWCM1'),
             ('teleport-names.txt', b'AWTN1'), ('mwconsole-help.txt', b'AWMH1'), ('mwconsole-functions.txt', b'AWMF1'),
             ('gym-kits.txt', b'AWGK1'), ('amiwind-credits.txt', b'AWCR1')]
    # mwconsole-help.txt: dbg help mw, paged from the disk; mwconsole-functions.txt: the console's function table, read
    # a line at a time (MW-CONSOLE-COMMANDS-62; both written by tools/mwscript_console.py)
    # gym-kits.txt: the stats gym's kits by training type, read when a kit command runs and freed when it ends (the
    # engine's aw_gym.c kits_read; DBG-GYM-KITS-73), checked as the engine reads it (tools/gym_kits.py)
    # amiwind-credits.txt: the title menu's AmiWind credits pages, read at the credits choice's first opening (the
    # engine's aw_menu.c credits_load; AMIWIND-CREDITS-PAGE-77), checked as the engine reads it (tools/credits_text.py)
    # debug-commands.txt: the engine's AW_DEBUG_CATALOGUE_BYTES (engine/aga/src/aw_helpwin.h), 128 KiB since
    # v0.0.77-dev2 (DBG-CATALOGUE-HEADROOM-77)
    limits = {'debug-commands.txt': 131072, 'camera-marks.txt': 16384, 'mwconsole-help.txt': 32768,
              'mwconsole-functions.txt': 32768, 'gym-kits.txt': gym_kits.FILE_LIMIT,
              'amiwind-credits.txt': credits_text.FILE_LIMIT}
    payloads = []
    for name, magic in files:
        raw = (ROOT/'config'/name).read_bytes()
        if not raw or len(raw) > limits.get(name, 4096):
            raise ValueError(f'Invalid debug catalogue size: {name}')
        if raw.splitlines()[0] != magic:
            raise ValueError(f'Invalid debug catalogue header: {name}')
        if name == 'camera-marks.txt':
            try:
                camera_marks.parse(raw, name)
            except camera_marks.MarkError as error:
                raise ValueError(f'Invalid camera marks: {error}') from None
        if name == 'teleport-names.txt':
            import world_doors
            world_doors.teleport_names(raw)
        if name == 'gym-kits.txt':
            try:
                gym_kits.parse(raw)
            except gym_kits.KitsError as error:
                raise ValueError(f'Invalid gym kits: {error}') from None
        if name == 'amiwind-credits.txt':
            try:
                credits_text.parse(raw)
            except credits_text.CreditsError as error:
                raise ValueError(f'Invalid credits: {error}') from None
        payloads.append((name, raw))
    preset = (ROOT/'config'/'hors-super.aws').read_bytes()
    if hashlib.sha256(preset).hexdigest() != 'df8e92317eecd28b3ea21c91f5fadbf6c1d7e00f7eea6752aed43ad123cf1d38':
        raise ValueError('Unexpected Hors preset. Check the conversion and update the reviewed digest.')
    payloads.append(('hors-super.aws', preset))
    picture = (ROOT/'config'/'arena-duel.awb').read_bytes()
    if hashlib.sha256(picture).hexdigest() != ARENA_PICTURE_SHA256:
        raise ValueError('Unexpected Vivec Arena picture: config/arena-duel.awb is not the approved file.')
    payloads.append(('arena-duel.awb', picture))
    for name, raw in payloads:
        (Path(id1)/name).write_bytes(raw)
    return {name: {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
            for name, raw in payloads}


SCRIPT_FILES_LIMIT = 8 * 1024 * 1024      # the library's play tests the image carries (2.4 MB on 23 December 2026)


def stage_script_catalogue(id1):
    """The script browser (dbg scriptmenu; DBG-SCRIPT-MENU-PLAYTHROUGH-76): id1/awdbg/menu.idx, every library entry
    that runs alone by its title and the whole main quest in one session, and every library file those entries run
    (tests/macros, byte for byte, at their names under awdbg/), so any copy of the game runs them with no host
    (tools/macro_library.py catalogue). What it ships that does not check (macro_library.catalogue_problems: an
    entry's own errors, a title, a name, a call naming no macro), or files over SCRIPT_FILES_LIMIT, stop the build.
    The library rules that read the register and the feature rows (Library.check) are the gate's library check, never
    this step's: the step reads the library as the catalogue does (CatalogueLibrary), so a tracker or docs edit
    neither re-keys nor stops the image (BUILD-AGA-KEY-UNCERTAIN-SCRIPT-CATALOGUE-76). The record goes into
    build.json "script_catalogue"."""
    import macro_library
    lib = macro_library.CatalogueLibrary(ROOT)
    errors = macro_library.catalogue_problems(lib)
    if errors:
        raise ValueError('The script browser\'s entries do not check (%d refusals; tools/macro_library.py check): %s'
                         % (len(errors), errors[0]))
    try:
        record = macro_library.write_catalogue(lib, Path(id1) / 'awdbg')
    except macro_library.MacroError as error:
        raise ValueError(f'Invalid script catalogue: {error}') from None
    if record['bytes'] + record['catalogue_bytes'] > SCRIPT_FILES_LIMIT:
        raise ValueError('The script browser\'s files are %d bytes, over %d' % (
            record['bytes'] + record['catalogue_bytes'], SCRIPT_FILES_LIMIT))
    # the names the image's filesystem holds and the formats its palette overlay knows, as the payload preflight checks
    # them (IMAGE-SCRIPT-NAMES-OVER-30-76: the v0.0.76-dev3 image step stopped there on these files after the world)
    from amiga_fs import check_payload_names
    from sky_palette_overlay import unknown_formats
    folder = Path(id1) / 'awdbg'
    check_payload_names(folder)
    bad = unknown_formats(['awdbg/' + p.relative_to(folder).as_posix() for p in sorted(folder.rglob('*'))
                           if p.is_file()])
    if bad:
        raise ValueError('The script browser\'s files have %d formats the image step does not know (first: %s)'
                         % (len(bad), bad[0]))
    record['folder'] = 'id1/awdbg'
    print('[script browser] id1/awdbg/%s: %d entries, the main quest in %d steps (%d bytes); %d library files of '
          '%d bytes, %d under a hashed name' % (macro_library.image_name(macro_library.CATALOGUE), record['rows'],
                                                record['chain'], record['catalogue_bytes'], record['files'],
                                                record['bytes'], record['hashed']), flush=True)
    return record


LIVE_LOGS_LINE = b'aw_logs_live 1\n'
DEBUG_TORCH_NAME = 'Debug torch (test only)'


def debug_torch_record(id1):
    """The debug torch switch as staged (aw_debug_torch in default-game.cfg, config/game.cfg: 1 until the
    final game). The build receipt (build.json "debug_torch") and the image step's log say it."""
    value = None
    path = Path(id1)/'default-game.cfg'
    for line in (path.read_text(encoding='utf-8').splitlines() if path.is_file() else []):
        words = line.split('//')[0].split()
        if len(words) == 2 and words[0] == 'aw_debug_torch':
            value = words[1]
    on = value not in (None, '0')
    return {'on': on, 'item': DEBUG_TORCH_NAME, 'config': 'id1/default-game.cfg',
            'line': 'aw_debug_torch ' + (value or '0 (absent)'),
            'note': ('given once at the census exit, never burns out (test only, preview builds)' if on
                     else 'not given')}


def stage_game_config(id1, debug_luma=False, live_logs=False):
    """Keep disabled compile-time controls out of the production startup file.

    live_logs (builder --live-logs, benchmark and diagnostic images): the engine writes its
    diagnostic logs as they happen (walk-profile.csv, frame-stalls.csv, heap-audit.log, ...),
    as every build did before BOOT-VOLUME-NOT-VALIDATED-33. Default: the logs stay in memory and
    are written at Exit game or with dbg savelogs."""
    raw = (ROOT/'config/game.cfg').read_bytes()
    if not debug_luma:
        raw = b''.join(line for line in raw.splitlines(keepends=True)
                       if not line.strip().startswith((b'aw_interiorluma ',b'aw_exteriorluma ')))
    raw = b''.join(line for line in raw.splitlines(keepends=True) if not line.strip().startswith(b'aw_logs_live '))
    if live_logs:
        if raw and not raw.endswith(b'\n'):
            raw += b'\n'
        raw += b'// Benchmark/diagnostic image (--live-logs): diagnostic logs written as they happen.\n' + LIVE_LOGS_LINE
    (Path(id1)/'default-game.cfg').write_bytes(raw)
    return {'diagnostic_logs': 'live' if live_logs else 'memory'}


# The image's starting fog/draw distance (FOG-300-DEFAULT-57: 300 is the universal default, it buys
# the frame rate back in the high-polygon towns). The builder's CHIM draw distance (the world's
# visibility reach, 540) is a world setting and stays; this is only the image's startup line.
DEFAULT_FOG_DISTANCE = 300


def startup_config(config, draw_distance=DEFAULT_FOG_DISTANCE):
    """Configure controls first; quake.rc selects the named start after autoexec.
    draw_distance: the starting fog/draw distance (300; a DEBUG ONLY MiniWind image may state another)."""
    config=re.sub(r'(?m)^r_max(?:surfs|edges) [^\n]*\n?', '', config)
    config=re.sub(r'(?m)^aw_drawdistance [^\n]*\n?', '', config)
    config=re.sub(r'(?m)^bind "?[123]"? "aw_drawdistance (?:450|540|700|1000)"\n?', "", config)
    config=config.replace('bind ESCAPE quit','bind ESCAPE togglemenu').replace('r_drawviewmodel 0','r_drawviewmodel 1')
    config,count=re.subn(r'(?m)^map (?:seyda|prison)\s*$',
        'r_maxsurfs 12288\nr_maxedges 24576\nshowram 0\nbind MOUSE1 +attack\nbind F10 toggleconsole\nbind e +aw_use\nbind f "impulse 202"\nbind q +movedown',config)
    if count!=1:raise ValueError('Expected exactly one startup map in the converted default.cfg')
    config=re.sub(r'(?m)^(?:bind |unbindall)[^\n]*\n?', '', config)
    # another starting distance (a DEBUG ONLY MiniWind) is the player's own value: Fog distance auto off with it
    # (REGIONAL-DRAW-DISTANCE-68; Auto, the default, would give each region its own)
    auto='' if int(draw_distance)==DEFAULT_FOG_DISTANCE else 'aw_drawdistance_auto 0\n'
    return 'exec keymaps-default.cfg\naw_drawdistance %d\n' % int(draw_distance)+auto+config.rstrip()+'\n'

def validate_quakec(path):
    """Reject incompatible compiler output before it reaches an Amiga image."""
    raw = Path(path).read_bytes()
    if len(raw) < 60:
        raise ValueError('QuakeC compiler produced a truncated progs.dat')
    header = struct.unpack_from('<15i', raw)
    if header[:2] != (6, 5927):
        raise ValueError(f'QuakeC output version/CRC {header[:2]} does not match engine (6, 5927); use standard Quake 1 output')
    for index, width in ((2, 8), (4, 8), (6, 8), (8, 36), (10, 1), (12, 4)):
        offset, count = header[index:index+2]
        if offset < 60 or count <= 0 or offset + count * width > len(raw):
            raise ValueError('QuakeC output has invalid program section bounds')
    # The original VM supports opcodes 0..65; FTE-only extensions cannot run here.
    for offset in range(header[2], header[2] + header[3]*8, 8):
        if struct.unpack_from('<H', raw, offset)[0] > 65:
            raise ValueError('QuakeC output contains an unsupported VM opcode')

def check_quakec(compiler, hands='3d'):
    """Compile our source in isolation; no game input or retained build output."""
    compiler = str(Path(compiler).resolve())
    with tempfile.TemporaryDirectory(prefix='amiwind-qcc-') as temp:
        directory = Path(temp)
        qc = directory/'qc'; qc.mkdir()
        for name in ('defs.qc', 'world.qc', 'progs.src'):
            shutil.copyfile(ROOT/'engine/aga/qc'/name, qc/name)
        if hands == 'sprites':
            source = qc/'world.qc'
            source.write_text(source.read_text().replace('progs/v_nord.mdl', 'progs/player.mdl'), newline='\n')
        result = subprocess.run([compiler], cwd=qc, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, errors='replace', timeout=30)
        if result.returncode or not (directory/'progs.dat').is_file():
            raise ValueError(f'Compiler failed (exit {result.returncode}):\n' + (result.stdout + result.stderr)[-4000:])
        validate_quakec(directory/'progs.dat')

def runtime_sources(source=None):
    """Use the checked-in runtime directly; ignore only local build products."""
    source=Path(source or RUNTIME_SOURCE)
    ignored={'build','obj','obj-nofpu','__pycache__','.git'}
    files={}
    for path in sorted(source.rglob('*')):
        rel=path.relative_to(source)
        if any(part in ignored for part in rel.parts):continue
        if path.is_symlink():raise ValueError('Runtime source symlink is not allowed: '+str(rel))
        if path.is_file():files[rel.as_posix()]=digest(path)
    for required in ('Makefile','COPYING','src/quakedef.h','src/aw_c2p.c','boot/bootcheck.asm','qc/world.qc'):
        if required not in files:raise ValueError('Bundled runtime source missing: '+required)
    return files

def verify_heap_loader_source_receipt(engine_record, source=None):
    """Bind the BSP estimate to the loader/heap source used by this engine."""
    source = Path(source or RUNTIME_SOURCE)
    recorded = engine_record.get('source_sha256')
    if not isinstance(recorded, dict):
        raise ValueError('Engine build receipt is missing runtime source hashes')
    current = {}
    stale = []
    for relative in HEAP_LOADER_SOURCE_PATHS:
        path = source / relative
        if not path.is_file():
            raise ValueError('Heap-critical runtime source is missing: ' + relative)
        actual = digest(path)
        current[relative] = actual
        if recorded.get(relative) != actual:
            stale.append(relative)
    if stale:
        raise ValueError('Engine build receipt is stale for heap-critical runtime sources: ' +
                         ', '.join(stale) + '; rebuild the engine before image assembly')
    return current

def audit_world_map_heap_with_receipt(engine_record, maps, sdk, out, source=None, jobs=1):
    """Run the map estimate only when it matches the engine's loader sources."""
    loader_hashes = verify_heap_loader_source_receipt(engine_record, source)
    from check_world_map_heap import audit_world_maps
    # The gate measures against the heap this engine was built with (engine-build.json heap_mb), not the
    # source default; receipts older than --heap-mb have none and were built with the default.
    report = audit_world_maps(maps, sdk, out, jobs=jobs, heap_mb=engine_record.get('heap_mb'))
    report['loader_source_sha256'] = loader_hashes
    out = Path(out)
    text = json.dumps(report, indent=2) + '\n'
    out.write_text(text, encoding='utf-8', newline='\n')
    # Return exactly what the receipt holds (tuples become lists), so later gates bind to the saved file
    # (BUILD-HEAP-RECEIPT-TUPLES-32: dev2's image failed after 20 min on a tuple in the harvest profile).
    return json.loads(text)

def stage_runtime(out, source=None):
    """Copy to a new external directory so compilation cannot dirty the repo."""
    source=Path(source or RUNTIME_SOURCE)
    hashes=runtime_sources(source)
    tree=out/RUNTIME_BUILD_DIR
    tree.mkdir(exist_ok=False)
    for name,expected in hashes.items():
        target=tree/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source/name,target)
        if digest(target)!=expected:raise ValueError('Runtime source changed during staging: '+name)
    shutil.copyfile(ROOT/'VERSION', tree/'VERSION')
    shutil.copyfile(ROOT/'CHIM_VERSION', tree/'CHIM_VERSION')
    (tree/'tools').mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'tools/project_version.py', tree/'tools/project_version.py')
    return tree,hashes

def world_coverage_build(record, kind):
    """Bind evidence to the completed build receipt, excluding this footer.

    Adapters use the same canonical identity before supplying --world-coverage.
    Repeated footer generation cannot alter the build identity it describes.
    """
    from world_asset_coverage import digest as coverage_digest
    if kind not in ('engine','image'):
        raise ValueError('Unknown world coverage build kind')
    binding={key:value for key,value in record.items() if key!='world_coverage'}
    return dict(id='sha256:'+coverage_digest(dict(kind=kind,receipt=binding)),
                kind=kind,version=record['version'])


def write_world_coverage(out, kind, evidence_path=None):
    """Always save and print coverage; absent evidence means unknown."""
    from world_asset_coverage import report,terminal
    out=Path(out)
    receipt_path=out/('engine-build.json' if kind=='engine' else 'build.json')
    record=json.loads(receipt_path.read_text(encoding='utf-8'))
    build=world_coverage_build(record,kind)
    evidence_raw=Path(evidence_path).read_bytes() if evidence_path is not None else None
    evidence=json.loads(evidence_raw) if evidence_raw is not None else None
    result=report(evidence,build=build)
    report_path=out/'world-coverage.json'
    if evidence_path is not None and Path(evidence_path).resolve()==report_path.resolve():
        raise ValueError('Coverage input must differ from generated report')
    report_path.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    record['world_coverage']=dict(report=report_path.name,sha256=digest(report_path),
        status=result['status'],build=build,
        evidence_sha256=hashlib.sha256(evidence_raw).hexdigest() if evidence_raw is not None else None)
    receipt_path.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(terminal(result),end='',flush=True)
    return result


def check_town_table():
    """The engine's town table must be generated from the current configs."""
    from town_table import check
    if not check():
        raise ValueError('engine/aga/src/aw_town_table.h differs from config/towns.json and the town configs; '
                         'run tools/town_table.py --write')


def check_fpcr_stores(disassembly,out):
    """ENGINE-FLOAT-INT-STORE-CLOBBER-72: fail when the engine stores a float-to-integer conversion through a register
    the conversion's FPCR switch overwrote (tools/check_fpcr_store_clobber.py): the value lands somewhere else. The
    result goes to out/fpcr-store-clobber.json; an acceptance condition, never a warning."""
    result=check_fpcr_store_clobber.check(disassembly)
    (out/'fpcr-store-clobber.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    if not result['passed']:
        raise SystemExit('Engine code stores a float-to-integer conversion through a register the conversion overwrote: '+
                         '; '.join('%s at %s (%s)'%(hit['function'],hit['address'],','.join(hit['registers']))
                                   for hit in result['hits'][:10])+' (see fpcr-store-clobber.json)')
    return {'passed':True,'switches':result['switches'],'report':'fpcr-store-clobber.json'}


def check_static_memory(objdir,sdk,out,judged):
    """ENGINE-STATIC-BUFFER-AUDIT-75: every .bss and .data reservation of 4 KiB or more in the engine objects
    (tools/static_memory.py) against config/engine-static-memory.json. JUDGED (the default build the baseline
    describes): a new or grown one, or a row without a reason, stops the build; a shrunk or gone one passes with a
    note. Any other build records the list without a verdict. The full result goes to out/static-memory.json."""
    nm=executable_path(Path(sdk).resolve()/'bin/m68k-amigaos-nm')
    try:
        rows,totals=static_memory.reservations(static_memory.read_objects(objdir,nm))
        result=static_memory.check(rows,static_memory.load_baseline(static_memory.BASELINE),judged)
    except (OSError,ValueError) as error:
        if judged:raise SystemExit(f'Engine static memory could not be read: {error}')
        return {'passed':None,'judged':False,'error':str(error)}
    result.update(rows=rows,totals=totals)
    (Path(out)/'static-memory.json').write_text(json.dumps(result,indent=1)+'\n',encoding='utf-8',newline='\n')
    for line in result['messages']:print('Static memory: '+line,flush=True)
    if judged and not result['passed']:
        raise SystemExit('Engine static memory: '+'; '.join(static_memory.describe(p,result['threshold'])
                                                            for p in result['problems'][:10])+' (see static-memory.json)')
    return {'passed':result['passed'],'judged':result['judged'],'bss':totals['.bss'],'data':totals['.data'],
            'reservations':len(rows),'problems':len(result['problems']),'notes':len(result['notes']),
            'report':'static-memory.json'}


def check_repeated_tables(objdir,sdk,out,judged):
    """ENGINE-STATIC-BUFFER-AUDIT-75: a table compiled into more than one unit (tools/repeated_tables.py: 512 or more
    equal bytes in two objects). JUDGED (the default build): one stops the build; any other build records it without a
    verdict. The full result goes to out/repeated-tables.json."""
    objcopy=executable_path(Path(sdk).resolve()/'bin/m68k-amigaos-objcopy')
    try:
        result=repeated_tables.check(repeated_tables.read_objects(objdir,objcopy))
    except (OSError,ValueError) as error:
        if judged:raise SystemExit(f'Engine tables could not be read: {error}')
        return {'passed':None,'judged':False,'error':str(error)}
    if not judged:result['passed']=None
    (Path(out)/'repeated-tables.json').write_text(json.dumps(result,indent=1)+'\n',encoding='utf-8',newline='\n')
    for line in result['messages']:print('Repeated tables: '+line,flush=True)
    if judged and not result['passed']:
        raise SystemExit('Engine tables: '+'; '.join(result['messages'][:5])+' (see repeated-tables.json)')
    return {'passed':result['passed'],'judged':bool(judged),'repeated':result['repeated'],'report':'repeated-tables.json'}


def check_engine_fpu(binary,map_path,sdk,out,engine_cpu='68040',static_memory_judged=False):
    """ENGINE-FPU-UNIMPL-31: fail when engine code can reach an instruction its target CPU does not
    implement, outside that CPU's allowlist: the 68040's unimplemented FPU instructions
    (tools/fpu-unimplemented-allowlist.json), or for the 68060-targeted build (--engine-cpu 68060,
    docs/68060.md) the 68060's set (tools/fpu-unimplemented-allowlist-68060.json). The full result goes
    to out/fpu-unimplemented.json, a summary into engine-build.json. The 68040 build also records, as
    information, the 68060 traps it has (out/fpu-unimplemented-68060.json, ENGINE-060-FSCC-41). Every
    build also lists its static memory (check_static_memory) and the tables compiled into more than one unit
    (check_repeated_tables), both judged for the default build only."""
    objdump=executable_path(Path(sdk).resolve()/'bin/m68k-amigaos-objdump')
    disassembly=subprocess.run([str(objdump),'-d','-r','-m','m68k:68040',str(binary)],check=True,capture_output=True,text=True).stdout
    map_text=Path(map_path).read_text(encoding='utf-8',errors='replace')
    allowlist=check_fpu_unimplemented.allowlist_path(engine_cpu)
    decode=check_fpu_unimplemented.decoder(objdump)     # the instructions at a start the listing decoded across
    result=check_fpu_unimplemented.check(disassembly,map_text,json.loads(allowlist.read_text(encoding='utf-8')),engine_cpu,decode)
    (out/'fpu-unimplemented.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    if not result['passed']:
        raise SystemExit(f'Engine code reaches {engine_cpu}-unimplemented instructions: '+'; '.join(
            ' -> '.join(row['path']) for row in result['engine_failures'][:10])+' (see fpu-unimplemented.json)')
    summary={'passed':True,'cpu':engine_cpu,'allowlist':allowlist.name,
             'unimplemented_instructions_in_binary':result['unimplemented_instructions'],
             'library_functions':sorted(result['functions_with_unimplemented']),'allowlist_unused':result['allowlist_unused']}
    summary['fpcr_store_clobber']=check_fpcr_stores(disassembly,out)
    summary['static_memory']=check_static_memory(Path(binary).parent.parent/'obj',sdk,out,static_memory_judged)
    summary['repeated_tables']=check_repeated_tables(Path(binary).parent.parent/'obj',sdk,out,static_memory_judged)
    if engine_cpu=='68060':
        summary['trap_kinds']=result['trap_kinds']
    else:
        info=check_fpu_unimplemented.check(disassembly,map_text,{'allowed':[]},'68060',decode)
        (out/'fpu-unimplemented-68060.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf-8',newline='\n')
        summary['traps_on_68060']={'trap_kinds':info['trap_kinds'],
            'engine_functions':sum(1 for row in info['functions_by_kind'].values() if row['engine']),
            'report':'fpu-unimplemented-68060.json'}
    return summary


def engine_060_files(engine_binary,engine_record):
    """(AmiWind060, AmiWindCPU) beside the engine binary, checked against the engine receipt; None for an engine
    stage without them (older stages, the 68020 build, an --engine-cpu 68060 main build)."""
    row=engine_record.get('engine_68060')
    if not row:return None
    folder=Path(engine_binary).parent
    pair=(folder/ENGINE_060,folder/CPU_SELECTOR)
    if not all(path.is_file() for path in pair) or digest(pair[0])!=row['binary_sha256'] or digest(pair[1])!=row['selector_sha256']:
        raise ValueError('AmiWind060/AmiWindCPU do not match the engine build receipt; rebuild the engine')
    for path in pair:check_binary(path.read_bytes())
    return pair


def fpu_loader_path(engine_binary):
    return Path(engine_binary).parent/FPU_LOADER


def stage_fpu_support(args, engine_record, boot):
    """--amiga-libs: the user's own 68040/68060.library into LIBS: plus AmiWindFPU.

    ENGINE-FPSP-MISSING-31. Without the option or a library the build continues;
    the receipt and the build report say "no FPU support library"."""
    directory=getattr(args,'amiga_libs',None)
    loader=None
    if directory is not None and fpu_support.find(directory):
        loader=fpu_loader_path(args.engine)
        if not loader.is_file() or engine_record.get('fpu_loader_sha256')!=digest(loader):
            raise ValueError('AmiWindFPU does not match the engine build receipt; rebuild the engine')
        check_binary(loader.read_bytes())
    receipt=fpu_support.stage(directory,boot,loader,policy=getattr(args,'amiga_libs_policy',None) or 'warn')
    for line in fpu_support.summary_lines(receipt):print(line,flush=True)
    return receipt


def engine(args):
    check_native_versions()
    check_town_table()
    # Optional legacy input only verifies provenance; it never replaces repo source.
    if args.archive and digest(args.archive)!=UPSTREAM_SHA256:raise ValueError('Upstream archive checksum mismatch')
    out=new_output(args.out)
    tree,source_hashes=stage_runtime(out)
    env=os.environ.copy();env['PATH']=str(args.sdk.resolve()/'bin')+os.pathsep+env.get('PATH','')
    jobs=resolve_jobs(args.jobs)
    debug_luma=bool(getattr(args,'debug_luma',True))
    # The game heap: exactly what --heap-mb asked (like --jobs), else the engine source's default; above
    # the measured safe size one loud warning, recorded, and the build goes on (never refused).
    from project_version import heap_plan
    heap=heap_plan(getattr(args,'heap_mb',None))
    heap['selected_by']='--heap-mb' if getattr(args,'heap_mb',None) is not None else 'engine default'
    if heap['heap_warning']:
        print('='*72+'\nWARNING: '+heap['heap_warning']+'\n'+'='*72,flush=True)
    # Experimental engine switches (docs/EXPERIMENTAL_FLAGS.md), off by default: only an asked one changes the
    # make command line (EXTRA_DEFINES), so the default engine command and binary stay the same.
    experiments=sorted(set(getattr(args,'engine_experiment',None) or []))
    for name in [n for n in experiments if n in RETIRED_EXPERIMENTS]:
        print(f'--engine-experiment {name}: {RETIRED_EXPERIMENTS[name]}; it changes nothing',flush=True)
    experiments=[n for n in experiments if n in ENGINE_EXPERIMENTS]
    # The serial debug link (docs/EXPERIMENTAL-SERIAL.md): compiled in by default, out for the minimal engine.
    link=serial_link(args)
    print('Serial debug link: '+('compiled in (closed until a local step sets its level)' if link=='in'
                                 else 'left out (the minimal engine, make SERIAL_LINK=out)'),flush=True)
    # The coordinate range (tools/coord_range.py): wide is the engine source's default, narrow adds its define.
    import coord_range
    coords=coord_range.current(getattr(args,'coord_range',None) or coord_range.DEFAULT)
    if coords=='narrow' and 'widecoord' in experiments:
        raise SystemExit('--coord-range narrow conflicts with --engine-experiment widecoord')
    defines=' '.join([ENGINE_EXPERIMENTS[name] for name in experiments]+
                     ([coord_range.RANGES[coords]['define']] if coord_range.RANGES[coords]['define'] else []))
    if experiments:
        print('EXPERIMENTAL engine switches: '+', '.join(experiments)+' ('+defines+')',flush=True)
    # the surface extent limit (tools/surface_extent.py): 256 (Quake's, the engine source's) unless asked
    import surface_extent
    surface_limit=surface_extent.limit(getattr(args,'surface_extent',None))
    print(f'Surface extent limit: {surface_limit} texels'+(' (EXPERIMENTAL, -DAW_SURF_EXTENT)' if surface_limit!=surface_extent.DEFAULT else ''),flush=True)
    print(f"Coordinate range: {coords} (bound {coord_range.RANGES[coords]['bound']}, "
          f"{coord_range.RANGES[coords]['bytes']} bytes per coordinate, protocol {coord_range.RANGES[coords]['protocol']})",flush=True)
    # The engine profile (docs/ENGINE_PROFILES.md): c = the C paths at -O1, the make command unchanged.
    profile=engine_profile.from_args(args,args.cpu)
    print('Engine profile: '+engine_profile.short(profile),flush=True)
    binary,fpu_check,primary_jobs=compile_engine(args,tree,env,jobs,heap,debug_luma,profile,out)
    profile_checks=(check_other_profiles(args,out,env,jobs,heap,debug_luma,profile,digest(binary))
                    if getattr(args,'check_profiles',False) else None)
    # Asset-free hardware benchmark for owners (engine/aga/bench, docs/HARDWARE-BENCHMARK.md).
    bench_output=run(['make','-B','bench','CC=m68k-amigaos-gcc'+CC_FLAGS,'NDK_INC='+str(args.sdk.resolve()/'m68k-amigaos/ndk-include'),
                      *serial_link_variables(args)],tree,env,capture=True)
    bench_warnings=[line for line in str(bench_output or '').splitlines() if ': warning: ' in line]
    if bench_warnings and not getattr(args,'allow_compiler_warnings',False):
        raise SystemExit(f'Benchmark build produced {len(bench_warnings)} compiler warning(s); it must be warning-free.')
    bench=tree/'build/awbench'
    check_binary(bench.read_bytes())
    shutil.copyfile(bench,out/'awbench')
    checker=tree/'build/AmiWindCheck'
    vasm=executable_path(args.vasm.resolve() if args.vasm else args.sdk.resolve()/'bin/vasmm68k_mot')
    ndk=args.sdk.resolve()/'m68k-amigaos/ndk-include'
    engine_profile.write_boot_include(tree/'build/version',profile)
    run([vasm,'-m68000','-Fhunkexe','-kick1hunks','-nosym','-I',ndk,'-I',tree/'build/version','-I',tree/'boot','-o',checker,tree/'boot/bootcheck.asm'])
    check_binary(checker.read_bytes())
    # AmiWindFPU opens the user's own FPU support library at boot (--amiga-libs).
    loader=tree/'build'/FPU_LOADER
    run([vasm,'-m68000','-Fhunkexe','-kick1hunks','-nosym','-I',ndk,'-I',tree/'boot','-o',loader,tree/'boot/fpulib.asm'])
    check_binary(loader.read_bytes())
    # The 68060 engine (docs/68060.md): the 68040 build stays the default and the baseline; the game disk also
    # carries AmiWind060 (the same source for the 68060) and AmiWindCPU, which picks it at boot on a 68060.
    engine060=None
    if args.cpu=='68040' and engine_profile.engine_cpu(profile)=='68040':
        selector=tree/'build'/CPU_SELECTOR
        run([vasm,'-m68000','-Fhunkexe','-kick1hunks','-nosym','-I',ndk,'-I',tree/'boot','-o',selector,tree/'boot/cpusel.asm'])
        check_binary(selector.read_bytes())
        engine060=build_engine_060(args,out,env,jobs,heap,debug_luma,profile,tree/'build'/ENGINE_060)
        engine060['selector_sha256']=digest(selector)
    (out/'engine-build.json').write_text(json.dumps({'version':VERSION,'hands':args.hands,'debug_luma':debug_luma,'compiler_jobs':primary_jobs,'source_kind':'repository engine/aga','source_sha256':source_hashes,'upstream_commit':UPSTREAM_COMMIT,'baseline_upstream_archive_sha256':UPSTREAM_SHA256,'binary':str(binary),'binary_sha256':digest(binary),'bootcheck_sha256':digest(checker),'fpu_loader_sha256':digest(loader),'hardware_benchmark_sha256':digest(out/'awbench'),'fpu_unimplemented_check':fpu_check,
        'engine_profile':profile,'engine_profile_checks':profile_checks,'assembler':assembler_identity(vasm),
        **({'engine_68060':engine060} if engine060 else {}),
        'heap_mb':heap['heap_mb'],'heap_mb_selected_by':heap['selected_by'],'heap_default_mb':heap['heap_default_mb'],
        'heap_safe_mb':heap['heap_safe_mb'],'heap_warning':heap['heap_warning'],
        'coord_range':coords,'protocol':coord_range.RANGES[coords]['protocol'],
        'surface_extent':surface_limit,'serial_link':link,
        **({'engine_experiments':experiments} if experiments else {})},indent=2)+'\n', newline='\n')
    print(binary)
    write_world_coverage(out,'engine',getattr(args,'world_coverage',None))

def assembler_identity(vasm):
    """The SDK's vasmm68k_mot (boot check, FPU loader and the upstream profile's assembly): its banner
    lines and SHA-256 for the engine receipt."""
    try:
        result=subprocess.run([str(vasm),'-v'],capture_output=True,text=True,errors='replace',timeout=30)
    except OSError as exc:
        return {'name':Path(vasm).name,'version':None,'sha256':None,'error':str(exc)}
    banner=[line.strip() for line in (result.stdout+result.stderr).splitlines() if line.strip().startswith('vasm')]
    return {'name':Path(vasm).name,'version':banner,'sha256':digest(vasm) if Path(vasm).is_file() else None}

def engine_experiment_variables(args):
    """make EXTRA_DEFINES for the asked --engine-experiment switches and the coordinate range (tools/coord_range.py:
    wide is the engine source's default, narrow adds -DAW_COORD_NARROW); none: the make command is unchanged."""
    import coord_range
    experiments=sorted(set(getattr(args,'engine_experiment',None) or [])&set(ENGINE_EXPERIMENTS))
    narrow=coord_range.RANGES[coord_range.current(getattr(args,'coord_range',None) or coord_range.DEFAULT)]['define']
    defines=[ENGINE_EXPERIMENTS[name] for name in experiments]+([narrow] if narrow else [])+surface_extent_defines(args)
    return [f'EXTRA_DEFINES={" ".join(defines)}'] if defines else []

def serial_link(args):
    """The serial debug link's choice (--serial-link): 'in', the default, or 'out' (the minimal engine). The retired
    --engine-experiment serialdebug asked for the link, so it conflicts with out."""
    link=getattr(args,'serial_link',None) or 'in'
    if link=='out' and 'serialdebug' in (getattr(args,'engine_experiment',None) or []):
        raise SystemExit('--serial-link out conflicts with --engine-experiment serialdebug (the link compiled in)')
    return link

def serial_link_variables(args):
    """make SERIAL_LINK=in or SERIAL_LINK=out (engine/aga/Makefile), the builder's resolved choice, passed on every make
    the builder runs, the default included: a variable on make's command line wins over one the environment holds
    (the Makefile's ?=), so a SERIAL_LINK inherited from the environment never changes what the builder builds and
    the receipt records."""
    return [f'SERIAL_LINK={serial_link(args)}']

def surface_extent_defines(args):
    """The surface extent limit's compile switch (tools/surface_extent.py; engine/aga/src/aw_surfext.h): none at 256,
    the engine source's own value, so the default make command and binary are unchanged; a tested larger value sizes
    the load check, the cache block and the lightmap scratch (ENGINE-SURFACE-EXTENT-67)."""
    import surface_extent
    define=surface_extent.engine_define(surface_extent.limit(getattr(args,'surface_extent',None)))
    return [define] if define else []

def _frame_heap_cache():
    """The image pass cache's folder for the CHIM frame-map heap reports (tools/pass_cache.py), or None when off."""
    from pass_cache import folder
    root = folder()
    return root / 'chim-frame-heap' if root else None

def compile_engine(args,tree,env,jobs,heap,debug_luma,profile,out,variables=None):
    """make the engine in TREE for the engine PROFILE: warning-free (compiler and assembler), binary
    structure, link map (exactly the selected assembly objects) and, for the 68040, the FPU check.
    VARIABLES replaces the profile's make variables (the c-explicit check)."""
    # BUILD-ENGINE-STAGE-UNDERUSED-73. Each make keeps its own -j. Sample the
    # scheduler again for every profile and CPU, keeping the initial share as
    # the fallback and the standalone --jobs unchanged.
    from build_parallel import live_jobs, stage_ceiling
    jobs=min(live_jobs(jobs),stage_ceiling(jobs))
    print(f'Native compiler jobs: {jobs}',flush=True)
    output=run(['make','-B','--output-sync=target',f'-j{jobs}',('nofpu' if args.cpu=='68020' else 'fpu'),make_python_assignment(),
                *([f'HEAP_MB={heap["heap_mb"]}'] if getattr(args,'heap_mb',None) is not None else []),'CC=m68k-amigaos-gcc'+CC_FLAGS+' -DAMIWIND_SPRITE_HANDS='+('1' if args.hands=='sprites' else '0')+(' -DAMIWIND_DEBUG_LUMA=1' if debug_luma else ''),'NDK_INC='+str(args.sdk.resolve()/'m68k-amigaos/ndk-include'),
                *(engine_profile.make_variables(profile) if variables is None else variables),
                *engine_experiment_variables(args),*serial_link_variables(args)],tree,env,capture=True)
    # vasm reports "warning NNN in line ..." (the upstream assembly units): counted like compiler warnings.
    warnings=[line for line in str(output or '').splitlines() if ': warning: ' in line or re.match(r'\s*warning \d+',line)]
    if warnings and not getattr(args,'allow_compiler_warnings',False):
        raise SystemExit(f'Engine build ({engine_profile.short(profile)}) produced {len(warnings)} compiler warning(s); it must be warning-free. '
                         'Fix them, or pass --allow-compiler-warnings for a local experiment only.')
    binary=tree/('build/AmiQuakeGCC-NoFPU' if args.cpu=='68020' else 'build/AmiQuakeGCC')
    check_binary(binary.read_bytes())
    link_map=tree/'build/AmiQuakeGCC.map'
    if args.cpu=='68040' and link_map.is_file():  # a missing map fails check_engine_fpu below
        problems=engine_profile.check_link_map(link_map.read_text(encoding='utf-8',errors='replace'),profile)
        if problems:raise SystemExit('Engine link map does not match the engine profile: '+'; '.join(problems))
    # The static memory baseline describes one build: the c profile for the 68040 with the plain make command, 3D
    # hands, the brightness menu compiled in, no experiment or coordinate define (each can change a static's size:
    # AMIWIND_SPRITE_HANDS, AMIWIND_DEBUG_LUMA), the serial debug link compiled in. Other builds record their list
    # without a verdict.
    static_memory_judged=(variables is None and engine_profile.is_default(profile) and args.hands!='sprites'
                          and bool(debug_luma) and not engine_experiment_variables(args)
                          and serial_link(args)=='in')
    fpu_check=(check_engine_fpu(binary,tree/'build/AmiQuakeGCC.map',args.sdk,out,engine_profile.engine_cpu(profile),
                                static_memory_judged=static_memory_judged)
               if args.cpu=='68040' else None)
    return binary,fpu_check,jobs

def build_engine_060(args,out,env,jobs,heap,debug_luma,profile,target):
    """AmiWind060: the main build's profile compiled for the 68060 (--engine-cpu 68060: -m68060 -mhard-float,
    its own FPU check) in a separate tree; the binary is copied to TARGET. Returns its receipt."""
    record=engine_profile.resolve(profile['profile'],','.join(profile['asm']) or 'none',profile['opt'],args.cpu,'68060')
    sub=out/'engine-68060';sub.mkdir()
    sub_tree,_=stage_runtime(sub)
    tick=time.monotonic()
    print('Engine for the 68060 (AmiWind060): '+engine_profile.short(record),flush=True)
    binary,fpu_check,used_jobs=compile_engine(args,sub_tree,env,jobs,heap,debug_luma,record,sub)
    shutil.copyfile(binary,target)
    row={'file':target.name,'compiler_jobs':used_jobs,'profile':engine_profile.short(record),'engine_profile':record,'binary_sha256':digest(target),
         'bytes':target.stat().st_size,'fpu_unimplemented_check':fpu_check,'seconds':round(time.monotonic()-tick,1)}
    print(f"Engine for the 68060: {row['bytes']:,} bytes, SHA-256 {row['binary_sha256']} ({row['seconds']} s)",flush=True)
    shutil.rmtree(sub/RUNTIME_BUILD_DIR,ignore_errors=True)
    return row


def check_other_profiles(args,out,env,jobs,heap,debug_luma,profile,binary_sha256):
    """--check-profiles (the gate's engine step): build every other engine profile and the -O2 experiment
    from the same source, each warning-free, link-map- and FPU-checked, so no path rots unnoticed. For a c build
    also c once more with its make variables spelled out (ENGINE_ASM empty, ENGINE_OPT=o1): it must
    give the same binary SHA-256 as the plain c build (the profile machinery adds nothing to c)."""
    variants=[(name,engine_profile.resolve(name,cpu=args.cpu,engine_cpu=engine_profile.engine_cpu(profile)),None)
              for name in engine_profile.PROFILES if name!=profile['label']]
    # and the -O2 experiment (upstream's assembly with every C file at -O2 except mathlib.c and in_amiga.c), so
    # an -O2-only warning or FPU instruction is found by the gate too
    variants.append(('upstream-o2',engine_profile.resolve('upstream',None,'o2',cpu=args.cpu,engine_cpu=engine_profile.engine_cpu(profile)),None))
    # (the 68060 engine of the same profile is built by every 68040 engine build: build_engine_060)
    if engine_profile.is_default(profile):
        variants.append(('c-explicit',profile,['ENGINE_ASM=','ENGINE_OPT=o1']))
    results=[]
    for name,record,variables in variants:
        sub=out/('profile-check-'+name);sub.mkdir()
        tree,_=stage_runtime(sub)
        tick=time.monotonic()
        binary,fpu_check,used_jobs=compile_engine(args,tree,env,jobs,heap,debug_luma,record,sub,variables)
        sha=digest(binary)
        row={'variant':name,'compiler_jobs':used_jobs,'profile':engine_profile.short(record),'binary_sha256':sha,
             'seconds':round(time.monotonic()-tick,1),'warnings':0,'fpu_unimplemented_check':fpu_check}
        if name=='c-explicit':
            row['same_as_default_build']=sha==binary_sha256
            if sha!=binary_sha256:
                raise SystemExit('Engine profile c with ENGINE_ASM= ENGINE_OPT=o1 spelled out built a different binary '
                                 f'({sha}) than the plain c build ({binary_sha256}): the profile machinery changes the c build')
        print(f'Engine profile check {name}: {row["profile"]} SHA-256 {sha} ({row["seconds"]} s)',flush=True)
        results.append(row)
        shutil.rmtree(sub/RUNTIME_BUILD_DIR,ignore_errors=True)
    return results

def install_world_scenery(overlay, id1, jobs=1):
    """Validate a complete full-world overlay, then replace its terrain BSPs.

    Hashing and the final copies run in up to `jobs` workers (shared pool)."""
    from build_parallel import copy_files, hash_existing
    overlay, id1 = Path(overlay), Path(id1)
    receipt_path = overlay / 'world-scenery.json'
    if not receipt_path.is_file():
        raise ValueError('World scenery overlay receipt is required')
    receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
    if receipt.get('format') != 'AmiWind world scenery overlay 1' or receipt.get('diagnostic_subset'):
        raise ValueError('A complete production world scenery overlay is required')
    region_dir = id1 / 'world/regions.awr'
    if not region_dir.is_file():
        raise ValueError('Complete terrain region directory is required before scenery installation')
    packet = region_dir.read_bytes()
    if len(packet) < 64 or packet[:4] != b'AWR2':
        raise ValueError('Invalid world terrain region directory')
    count = struct.unpack_from('<I', packet, 4)[0]
    if not count or count > 8192 or len(packet) != 64 + count * 52:
        raise ValueError('Invalid world terrain region directory size')
    expected_names = [f'vf{index:04d}' for index in range(count)]
    directory_names = [struct.unpack_from('<8s11f', packet, 64 + index * 52)[0].split(b'\0', 1)[0].decode('ascii')
                       for index in range(count)]
    if directory_names != expected_names:
        raise ValueError('World terrain region names differ from the expected runtime sequence')
    regions = receipt.get('regions')
    if not isinstance(regions, list) or [r.get('name') for r in regions] != expected_names:
        raise ValueError('World scenery overlay does not cover every terrain region in order')
    palette = id1 / 'gfx/palette.lmp'
    if not palette.is_file() or digest(palette) != receipt.get('palette_sha256'):
        raise ValueError('World scenery overlay palette differs from the boot scene')
    unique_references = set()
    replacements = []
    # CHIM region cells (docs/BUILD_MANIFEST.md step 2): no map was made for them; their rows carry no map
    chim = [r['name'] for r in regions if r.get('chim_region')]
    routing_only = [r['name'] for r in regions if r.get('routing_only')]
    not_made = set(chim + routing_only)
    for name in not_made:
        if (id1 / 'maps' / f'{name}.bsp').exists() or (overlay / name / 'scene.bsp').exists():
            raise ValueError('A legacy map of a CHIM region cell is staged: ' + name)
    made = [name for name in expected_names if name not in not_made]
    retained = hash_existing([id1 / 'maps' / f'{name}.bsp' for name in made], jobs)
    overlays = hash_existing([overlay / name / 'scene.bsp' for name in made], jobs)
    for region, source_sha, baked_sha in zip([r for r in regions if r['name'] not in not_made], retained, overlays):
        name = region['name']
        if not re.fullmatch(r'vf\d{4}', name):
            raise ValueError('Invalid world scenery region name')
        source = id1 / 'maps' / f'{name}.bsp'
        if source_sha is None or source_sha != region.get('original_terrain_sha256'):
            raise ValueError('World scenery overlay does not match retained terrain: ' + name)
        baked = overlay / name / 'scene.bsp'
        if baked_sha is None or baked_sha != region.get('sha256'):
            raise ValueError('World scenery BSP is missing or changed: ' + name)
        expected_bytes = region.get('bytes')
        # Legacy empty-region receipts omitted size; only unchanged terrain is
        # eligible. Both hashes were checked above; populated regions stay strict.
        if ('bytes' not in region and region.get('retained_terrain_only') is True
                and region.get('instances') == 0 and region.get('unique_models') == 0
                and region.get('source_references') == []
                and region.get('sha256') == region.get('original_terrain_sha256')):
            expected_bytes = source.stat().st_size
        if baked.stat().st_size != expected_bytes:
            raise ValueError('World scenery BSP size differs from receipt: ' + name)
        references = region.get('source_references')
        if not isinstance(references, list) or len(references) != region.get('instances'):
            raise ValueError('World scenery reference count differs from receipt: ' + name)
        local_references = set()
        for reference in references:
            if reference.get('kind') not in ('rock', 'giant_mushroom'):
                raise ValueError('Unexpected source placement in rc3 scenery overlay')
            identity = (json.dumps(reference.get('cell'), sort_keys=True, separators=(',', ':')),
                        reference.get('number'))
            if identity in local_references:
                raise ValueError('Duplicate source placement within overlay region: ' + name)
            local_references.add(identity)
            unique_references.add(identity)
        replacements.append((baked, source))
    if len(unique_references) != receipt.get('covered_source_references'):
        raise ValueError('World scenery coverage total differs from region references')
    copy_files(replacements, jobs)
    result = {'status': 'passed', 'format': receipt['format'], 'regions': count,
              'chim_region_maps_not_made': chim,
              'routing_only_maps_not_made': routing_only,
              'covered_source_references': len(unique_references),
              'palette_sha256': receipt['palette_sha256'],
              'terrain_directory_sha256': receipt.get('terrain_directory_sha256'),
              'scenery_index_sha256': receipt.get('scenery_index_sha256'),
              'receipt_sha256': digest(receipt_path)}
    return result


def town_region_map_names(directory, prefix):
    """Fingerprint the actual native region table, including adaptive additions."""
    rows=Path(directory).read_text(encoding='ascii').splitlines()
    if not rows:raise ValueError('Missing town region header: '+str(directory))
    header=rows[0].split()
    try:
        count=int(header[1])
        values=list(map(float,header[2:]))
    except (ValueError,IndexError) as exc:
        raise ValueError('Invalid town region header: '+str(directory)) from exc
    if (len(header)!=12 or header[0]!='AWBR1' or not 1<=count<=64 or
        len(rows)!=count+1 or not all(math.isfinite(v) for v in values) or
        not 0<=values[0]<=128 or values[1]!=540):
        raise ValueError('Invalid town region header/count: '+str(directory))
    names=[]
    for index,line in enumerate(rows[1:]):
        parts=line.split()
        try:xy=list(map(float,parts[1:]))
        except ValueError as exc:raise ValueError('Invalid town region bounds') from exc
        name=f'{prefix}{index:03d}'
        if (len(parts)!=9 or parts[0]!=name or not all(math.isfinite(v) for v in xy) or
            any(not (xy[i]<xy[i+2] and xy[i+4]<=xy[i] and xy[i+6]>=xy[i+2] and
                     abs(xy[i+4])<32768 and abs(xy[i+6])<32768) for i in range(2))):
            raise ValueError('Invalid town region row: '+str(directory))
        names.append('maps/'+name+'.bsp')
    return names

def retire_chim_special_catalogues(id1):
    """Harvest catalogues of special maps that run on CHIM in this image (the frame map maps/<name>-chim.chim
    or .bsp present, maps/<name>.bsp absent, <name> not a region of a CHIM town): the engine names a map's catalogue after
    the loaded map (harvest-<map>.txt), so the legacy catalogue would never load; it is left out of the
    image and the save fingerprint, and listed (CHIM-HARVEST-SPECIALS-33)."""
    from map_files import map_file
    root=Path(id1);regions=set()
    for table in sorted(root.glob('*-regions.txt')):
        regions.update(line.split()[0] for line in table.read_text(encoding='ascii').splitlines()[1:] if line.split())
    retired=[]
    for path in sorted(root.glob('harvest-*.txt')):
        name=path.name[len('harvest-'):-len('.txt')]
        if (map_file(root/'maps',name+'-chim').is_file() and not (root/'maps'/(name+'.bsp')).is_file()
                and name not in regions):
            path.unlink();retired.append(path.name)
    return retired

def harvest_fingerprint_entries(id1, *, plant_capacity=None, removed=()):
    """Bind optional pickup contents to saves, preserving the legacy namespace.

    removed: legacy town maps a pure CHIM image left out (id1-relative 'maps/x.bsp'). Their regions
    stay in the town's region table and the engine keeps their harvest catalogues per region on the
    CHIM frame map (CHIM-HARVEST-REMOVED-MAPS-33).

    Check the bounded catalogue envelope here; the native parser and original
    source/placement admission still own semantic validation. Hash every byte.
    """
    root=Path(id1);result=[];catalogue_kind=None;global_index=None;model_files={}
    if plant_capacity is None:
        source=(RUNTIME_SOURCE/'src/aw_harvest.h').read_text(encoding='utf-8')
        bound=re.search(r'^\s*#define\s+AW_HARVEST_PLANTS\s+(\d+)\s*$',source,re.M)
        if not bound:raise ValueError('Cannot identify runtime harvest placement bound')
        plant_capacity=int(bound[1])
    if type(plant_capacity) is not int or not 1<=plant_capacity<=4096:
        raise ValueError('Invalid runtime harvest placement bound')
    # Regions of towns that run on CHIM (maps/<town>-chim.chim or .bsp present): their region maps are gone from a
    # pure CHIM image, their catalogues stay and the engine loads them per region (CHIM-HARVEST-REMOVED-MAPS-33).
    from map_files import map_file
    chim_regions=set()
    for table in sorted(root.glob('*-regions.txt')):
        town=table.name[:-len('-regions.txt')]
        if map_file(root/'maps',town+'-chim').is_file():
            chim_regions.update(line.split()[0] for line in table.read_text(encoding='ascii').splitlines()[1:] if line.split())
    for path in sorted(root.glob('harvest-*.txt'),key=lambda item:item.name):
        match=re.fullmatch(r'harvest-([a-z0-9_]{1,24})\.txt',path.name)
        if not match or path.is_symlink() or not path.is_file():
            raise ValueError('Invalid harvest catalogue path: '+path.name)
        if (not map_file(root/'maps',match[1]).is_file() and 'maps/'+match[1]+'.bsp' not in removed
                and match[1] not in chim_regions):
            if map_file(root/'maps',match[1]+'-chim').is_file():
                # A special map on CHIM: the engine never loads this catalogue; every caller skips it and the
                # save fingerprint step leaves it out of the image (CHIM-HARVEST-SPECIALS-33).
                continue
            raise ValueError('Harvest catalogue has no matching map: '+path.name)
        if not 0 < path.stat().st_size <= 65536:
            raise ValueError('Harvest catalogue exceeds runtime byte bound: '+path.name)
        raw=path.read_bytes()
        try:text=raw.decode('ascii')
        except UnicodeDecodeError:
            raise ValueError('Harvest catalogue is not ASCII: '+path.name) from None
        lines=text.splitlines()
        # an AWH4 header may end in 'bases K' and K pairs of slots and digest: the earlier generations of the global
        # index (prepare_harvest.index_generations, FLORA-FAUNA-COVERAGE-62)
        header=re.fullmatch(r'AWH([1234]) ([0-9]+) ([0-9]+) ([0-9]+)(?: ([0-9]+) ([0-9a-f]{64}))?(?: ([0-9]+))?'
                            r'(?: bases ([1-4])((?: [0-9]+ [0-9a-f]{64})+))?',lines[0]) if lines else None
        if not header or any(ord(c)<32 and c not in '\r\n\t' for c in text):
            raise ValueError('Invalid harvest catalogue envelope: '+path.name)
        version,nodes,edges,plants,slots,identity,models,base_count,bases=header.groups()
        if base_count is not None and (version!='4' or len(bases.split())!=2*int(base_count)):
            raise ValueError('Invalid harvest catalogue envelope: '+path.name)
        indexed=version in ('3','4')
        if indexed != (slots is not None):
            raise ValueError('Invalid harvest catalogue envelope: '+path.name)
        counts=tuple(map(int,(nodes,edges,plants)))
        external=version=='4'
        if external != (models is not None):
            raise ValueError('Invalid external harvest catalogue envelope: '+path.name)
        models=int(models) if external else 0
        if (external and not 1<=models<=16) or any(n>limit for n,limit in zip(counts,(64,256,plant_capacity))) or len(lines)!=1+sum(counts)+models:
            raise ValueError('Invalid harvest catalogue counts: '+path.name)
        if catalogue_kind is not None and catalogue_kind!=indexed:
            raise ValueError('Mixed legacy and indexed harvest catalogues: '+path.name)
        catalogue_kind=indexed
        if indexed:
            index=(int(slots),identity)
            if not 1<=index[0]<=4096 or identity=='0'*64:
                raise ValueError('Invalid harvest global index: '+path.name)
            if global_index is not None and global_index!=index:
                raise ValueError('Mismatched harvest global index: '+path.name)
            global_index=index
        result.append((path.name,hashlib.sha256(raw).hexdigest()))
        if external:
            from harvest_alias import model_entries
            for name,hash_value in model_entries(root,lines[1:1+models]):
                if name in model_files and model_files[name]!=hash_value:
                    raise ValueError('Conflicting external harvest model binding: '+name)
                model_files[name]=hash_value
    result.extend(sorted(model_files.items()))
    return result


def staged_extra_towns(id1):
    """Towns after Seyda and Balmora (config/towns.json) whose directory is staged."""
    from town_config import FIXED_TOWNS, runtime_towns
    return [town for town in runtime_towns()[len(FIXED_TOWNS):] if (Path(id1)/town['regions']).is_file()]


def write_content_fingerprint(id1, jobs=1, partial=False, removed=(), excluded=(), kept_extra=()):
    """Hash every bound asset (up to `jobs` hashing workers); fold in fixed order.

    partial: a MiniWind partial-area image (tools/miniwind.py) binds the maps it
    ships; the Seyda Neen maps and region table it leaves out are not required.
    True or 'full' is the full MiniWind scope; 'exterior' leaves the Balmora
    interiors out as well.
    removed: legacy town maps a pure CHIM image left out (id1-relative 'maps/x.bsp'); they are not
    required, and the CHIM frame maps of towns and special maps are bound instead (found by their
    "_chim_frame" key, tools/map_files.py; region frames are bound with the open-world maps).
    excluded: quick-test groups; with 'interiors' the room maps the build left out
    (every interior except the prison ship and the Census office) are not required.
    kept_extra: maps a MiniWind image keeps for its direct start (tools/miniwind.py start_maps)."""
    from build_parallel import hash_files
    fingerprint=hashlib.sha256()
    from area_config import SCENES
    seyda=Path(id1)/'seyda-regions.txt'
    balmora=Path(id1)/'balmora-regions.txt'
    if partial:
        import miniwind
        scope,town=(partial if isinstance(partial,tuple) else
                    (miniwind.DEFAULT_SCOPE if partial is True else partial,miniwind.TOWN))
    # a MiniWind of another town (--miniwind-town) holds no Balmora region table (BUILD-MINIWIND-BALMORA-ASSUMED-36)
    with_balmora=not partial or town=='balmora' or balmora.is_file()
    town_maps=((town_region_map_names(seyda,'sn') if seyda.is_file() or not partial else [])
               +(town_region_map_names(balmora,'bm') if with_balmora else []))
    scenes=[s for s in SCENES if not ('interiors' in excluded and s.get('interior') is True
            and s['map'] not in ('prison','census') and not (Path(id1)/'maps'/(s['map']+'.bsp')).is_file())]
    names=[*(f"maps/{s['map']}.bsp" for s in scenes), 'maps/intro_docks.bsp', 'maps/sncourt.bsp', 'seyda-regions.txt', *(['balmora-regions.txt'] if with_balmora else []), *town_maps, 'progs.dat', 'character/catalog.awc', 'world/map.awm', 'world/journal.awj', 'world/entries.dat', 'world/quests.awq', 'world/region-names.awn']
    if partial:
        kept,prefix=miniwind.kept_maps(scope=scope,town=town,extra=kept_extra)
        names=[name for name in names if name!='seyda-regions.txt' and
               not (name.startswith('maps/') and not miniwind.keep_map(name[5:-4],kept,prefix))]
    # Optional extra towns follow, so images without them keep their fingerprint.
    for town in staged_extra_towns(id1):
        names+=[town['regions'],'maps/'+town['name']+'.bsp',*town_region_map_names(Path(id1)/town['regions'],town['prefix'])]
    names+=['maps/'+name+'.bsp' for name in staged_town_interiors(id1)]
    if removed:
        removed=set(removed)
        names=[name for name in names if name not in removed]
        from map_files import is_chim_frame, map_files
        names+=['maps/'+p.name for p in map_files(Path(id1)/'maps')
                if not re.fullmatch(r'vf[0-9]{4}', p.stem) and is_chim_frame(p)]
    # A room map the CHIM rooms install made into maps/<room>.chim is that room as the engine opens it (map_rel):
    # the fingerprint names the file the image holds (IMAGE-ROOM-MAPS-FINGERPRINT-48); without CHIM rooms nothing changes.
    from map_files import map_rel
    names=[map_rel(id1,name[5:-4]) if name.startswith('maps/') and name.endswith('.bsp') and
           not (Path(id1)/name).is_file() else name for name in names]
    for name in names:
        if not (Path(id1)/name).is_file():raise ValueError('Required character-creation asset missing: '+name)
    for name,value in zip(names,hash_files([Path(id1)/name for name in names],jobs)):
        fingerprint.update(name.encode('ascii')+b'\0'+bytes.fromhex(value))
    directory=Path(id1)/'world/regions.awr'
    if directory.is_file():
        fingerprint.update(b'world/regions.awr\0'+bytes.fromhex(digest(directory)))
        raw=directory.read_bytes()
        if raw[:4]!=b'AWR2' or len(raw)!=64+struct.unpack_from('<I',raw,4)[0]*52:
            raise ValueError('Invalid world region directory')
        from map_files import map_rel
        from chim.frame_map import alias_rows
        # a divided CHIM region cell's alias rows have no map (the directory bytes above bind them)
        aliases=alias_rows(raw)
        world=[map_rel(id1,f'vf{index:04d}') for index in range(struct.unpack_from('<I',raw,4)[0])
               if f'vf{index:04d}' not in aliases or (Path(id1)/map_rel(id1,f'vf{index:04d}')).is_file()]
        # Routing rows retain stable indices after a higher-priority town
        # replaces their entire core. Only explicitly retired payload paths
        # may be absent; an undeclared missing map must still fail this gate.
        world=[name for name in world if name not in removed]
        for name,value in zip(world,hash_files([Path(id1)/name for name in world],jobs)):
            fingerprint.update(name.encode('ascii')+b'\0'+bytes.fromhex(value))
    from prepare_guard_torches import fingerprint_entries
    def optional_asset(name):
        path=Path(id1)/name
        return path.read_bytes() if path.is_file() else None
    for name,hash_value in fingerprint_entries(optional_asset):
        fingerprint.update(name.encode('ascii')+b'\0'+bytes.fromhex(hash_value))
    from night_lighting import TABLES as night_lighting_tables
    for name in night_lighting_tables:  # absent from stages built before the tables
        if (Path(id1)/name).is_file():
            fingerprint.update(name.encode('ascii')+b'\0'+bytes.fromhex(digest(Path(id1)/name)))
    retired=retire_chim_special_catalogues(id1)
    if retired:
        print('Harvest catalogues of special maps on CHIM left out (no CHIM catalogue yet, CHIM-HARVEST-SPECIALS-33): '
              +', '.join(retired),flush=True)
    for name,hash_value in harvest_fingerprint_entries(id1,removed=set(removed or ())):
        fingerprint.update(name.encode('ascii')+b'\0'+bytes.fromhex(hash_value))
    from interior_sections import fingerprint_entries as section_fingerprint_entries
    for name,hash_value in section_fingerprint_entries(id1):
        fingerprint.update(name.encode('ascii')+b'\0'+bytes.fromhex(hash_value))
    (Path(id1)/'save-content.bin').write_bytes(fingerprint.digest())


def image_jobs(args):
    """The image step's worker count: an explicit --jobs N exactly, otherwise the
    scheduled stage budget (AMIWIND_BUILD_JOBS) or auto. Every per-map pass gets
    it explicitly; converters called with their default see it through the
    inherited budget. Steps run one after another, so N workers is the total."""
    jobs = resolve_jobs(getattr(args, 'jobs', None))
    os.environ['AMIWIND_BUILD_JOBS'] = str(jobs)
    return jobs


def image_waivers(args):
    """Waiver options in use for this image (private tests only)."""
    return [name for name, used in (
        ('--allow-known-actor-ground-findings', getattr(args, 'allow_known_actor_ground_findings', None)),
        ('--accept-known-stair-findings', getattr(args, 'accept_known_stair_findings', None)),
        ('--map-budget-policy warning', getattr(args, 'map_budget_policy', 'strict') == 'warning'),
        ('--exclude ' + ','.join(excluded_groups(args)), bool(excluded_groups(args))),
        ('--direct-start', getattr(args, 'direct_start', None)),
        ('--skip-census', getattr(args, 'skip_census', None)),
        ('--quick-character', getattr(args, 'quick_character', None)),
        ('--allow-placeholder ' + ','.join(sorted(allowed_placeholders(args))), bool(allowed_placeholders(args)))) if used]


def allowed_placeholders(args):
    """The stand-ins this test build may ship (--allow-placeholder; tools/placeholder_policy.py)."""
    from placeholder_policy import parse
    return parse(getattr(args, 'allow_placeholder', None))


def placeholder(args, name, reason, unit=None, inputs=()):
    """Refuse a stand-in asset unless --allow-placeholder NAME (SKY-FLAT-PALETTE-DRIFT-41)."""
    from placeholder_policy import check as check_placeholder
    if not hasattr(args, 'placeholder_records'):
        args.placeholder_records = []
    return check_placeholder(name, reason, allowed_placeholders(args), unit=unit, inputs=inputs, records=args.placeholder_records)


def excluded_groups(args):
    """Quick test build: the content groups this image leaves out (tools/build_exclusions.py)."""
    from build_exclusions import parse
    return parse([args.exclude] if getattr(args, 'exclude', None) else [])


def stage_excluded_content(boot, groups):
    """The quick-test markers: id1/excluded-content.txt (read by the engine,
    aw_excluded.c) and QUICK-TEST-BUILD.txt at the boot volume's root. A complete
    image carries neither (a stale one from the scene is removed)."""
    import build_exclusions
    marker = Path(boot)/'id1'/build_exclusions.MARKER
    root = Path(boot)/build_exclusions.ROOT_MARKER
    if not groups:
        marker.unlink(missing_ok=True)
        root.unlink(missing_ok=True)
        return build_exclusions.record([])
    marker.write_text(build_exclusions.marker_text(groups), encoding='ascii', newline='\n')
    lines = ['AmiWind v' + VERSION + ': ' + build_exclusions.summary(groups),
             'Built by the repository builder with --exclude; this image does not match a release.']
    lines += [f"{name}: {build_exclusions.GROUPS[name]['in_game']}" for name in groups]
    root.write_text('\n'.join(lines) + '\n', encoding='ascii', newline='\n')
    print('Quick test build: ' + build_exclusions.summary(groups) + ' (marker id1/' + build_exclusions.MARKER + ')', flush=True)
    return build_exclusions.record(groups)


def chim_native_towns(args):
    """The towns of --chim-town outputs (tools/chim_town.py): on CHIM with no legacy region maps."""
    towns=[]
    for path in getattr(args,'chim_town',None) or []:
        towns.append(json.loads((Path(path)/'entities.json').read_text(encoding='utf-8'))['town'])
    return towns


def flora_image_inputs(args):
    """The inputs a complete flora image needs. A CHIM-native Balmora holds its town flora in the CHIM world, so
    the legacy Balmora cache is not one of them (BUILD-IMAGE-NATIVE-BALMORA-CACHE-36)."""
    fields=['town_flora_source_index','town_flora_scene_report']
    if 'balmora' not in chim_native_towns(args):
        fields.append('balmora_cache')
    return fields


def chim_town_rows(args):
    """{town: frame-map entity rows} of the --chim-town outputs, with the shared exterior sky keys the
    sky pass gives every exterior map's worldspawn (exterior_sky_build.transform)."""
    from exterior_sky_build import SHARED_SKY_PATH
    rows={}
    for path in getattr(args,'chim_town',None) or []:
        record=json.loads((Path(path)/'entities.json').read_text(encoding='utf-8'))
        town=[dict(e) for e in record['rows']]
        town[0]['_aw_sky_mode']='exterior'
        town[0]['_aw_sky_asset']=SHARED_SKY_PATH
        rows[record['town']]=town
    return rows


def chim_town_specials(args):
    """({special map: frame-map entity rows}, {town or special map: activated object rows}) of the --chim-town
    outputs: a CHIM-native Seyda Neen's special frame maps (the intro docks, the Census courtyard) and the objects
    the engine activates as edicts, both made from the game data (tools/chim_town.py prepare_seyda); the specials'
    worldspawns get the shared exterior sky keys as the towns' (chim_town_rows)."""
    from exterior_sky_build import SHARED_SKY_PATH
    rows, activated = {}, {}
    for path in getattr(args,'chim_town',None) or []:
        record=json.loads((Path(path)/'entities.json').read_text(encoding='utf-8'))
        if record.get('activated') is not None:
            activated[record['town']]=record['activated']
        for name, special in (record.get('specials') or {}).items():
            special_rows=[dict(e) for e in special['rows']]
            special_rows[0]['_aw_sky_mode']='exterior'
            special_rows[0]['_aw_sky_asset']=SHARED_SKY_PATH
            rows[name]=special_rows
            activated[name]=special['activated']
    return rows, activated


def town_source_cell(town):
    """The game cell of a town's CHIM frame: its converter settings' source_cell, Seyda Neen's from chim.seyda."""
    if town == 'seyda':
        from chim.seyda import source_cell
        return tuple(source_cell())
    from town_config import load_settings
    return tuple(load_settings(town)['source_cell'])


def chim_town_grounding(args):
    """{town: the town stage's actor fit results on its CHIM frame} (entities.json 'grounding') of the
    --chim-town outputs, for the actor placement gate (BUILD-ACTOR-GATE-CHIM-FRAMES-36)."""
    out={}
    for path in getattr(args,'chim_town',None) or []:
        record=json.loads((Path(path)/'entities.json').read_text(encoding='utf-8'))
        out[record['town']]=list(record.get('grounding') or [])
    return out


def empty_miniwind_actor_evidence(args, maps):
    """Prove no resident contact is expected; retain deferred creature spawns as missing coverage."""
    if not getattr(args, 'miniwind', False) or getattr(args, 'miniwind_scope', None) != 'exterior':
        return None
    town = getattr(args, 'miniwind_town', None)
    frames = chim_town_grounding(args)
    if not town or set(frames) != {town} or frames[town]:
        return None
    from map_files import scene_maps   # x.bsp and the CHIM room maps (IMAGE-ROOM-MAPS-LATE-PASSES-48)
    if any(p.stem not in ('torchtest', 'lighttest', 'gym') for p in scene_maps(maps)):   # the test rooms of every image
        return None
    from mwad.audit import load_esm
    from mwad.paths import child_ci
    from mwad.masters import master_path
    from town_config import load_settings
    from import_town import in_frame
    master = master_path(args.data_files)
    original = load_esm(master)
    settings = load_settings(town)
    deferred_spawns = []
    # Scan every exterior cell: actor ownership is by origin, including cross-cell placements.
    for cell, record in original['cells'].items():
        for ref in record['refs']:
            if ref.get('deleted'):
                continue
            obj = original['objects'].get(ref['id'].casefold())
            placed = dict(ref, cell=list(cell))
            if in_frame(placed, settings):
                if obj is None or obj['type'] in ('NPC_', 'CREA'):
                    return None
                if obj['type'] == 'LEVC':
                    # import_town.split_references defers these markers: no creature is instantiated.
                    # This is missing gameplay coverage, not a supported or contact-tested actor.
                    deferred_spawns.append({'reference': ref['number'], 'id': ref['id'],
                                            'position': ref['position'], 'status': 'unconverted creature spawn'})
    return {'scope': 'MiniWind exterior without ground residents; creature spawns remain unconverted', 'town': town,
            'source_master_sha256': hashlib.sha256(master.read_bytes()).hexdigest(),
            'source_resident_count': 0, 'deferred_creature_spawns': deferred_spawns, 'bounds': settings['bounds']}


def chim_town_placements(args, id1, world=None):
    """{'<town>-chim': reference numbers} for each --chim-town town: its CHIM world placements, its frame
    actors and its region harvest catalogues (the entity tracker counts them as the legacy region maps
    would have). world: the CHIM world already read (chim_world_once); without it each town reads it again."""
    if not getattr(args,'chim_town',None):
        return {}
    from chim.frame_map import chim_placements
    from entity_tracker import harvest_refs
    from town_config import runtime_towns
    out={}
    for town, rows in chim_town_rows(args).items():
        refs={int(e['aw_ref']) for e in rows if str(e.get('aw_ref','')).isdigit()}
        refs|=set(chim_placements(args.chim_world, town_source_cell(town), world=world))
        row=next(t for t in runtime_towns() if t['id']==town)
        for name in town_region_map_names(Path(id1)/row['regions'], row['prefix']):
            catalogue=Path(id1)/('harvest-'+Path(name).stem+'.txt')
            if catalogue.is_file():
                refs|=harvest_refs(catalogue.read_bytes())
        out[town+'-chim']=refs
    return out


def chim_region_placements(args, id1, world=None):
    """{'vfNNNN': reference numbers} of each CHIM region cell whose legacy map no stage made (docs/BUILD_MANIFEST.md
    step 2): the CHIM world's placements of its frame and the plants of the catalogue the harvest step wrote for its
    frame map (harvest-vfNNNN.txt, HARVEST-CHIM-REGION-LOSS-41), which the entity tracker counts as the cell's map
    would have. world: the CHIM world already read (chim_world_once)."""
    if not getattr(args, 'chim_world', None):
        return {}
    from chim.frame_map import chim_placements, load, region_map_names
    # one name per cell (a divided cell's alias rows are not counted again: CHIM-REGION-DIVIDED-CELLS-36)
    owned = {name: cell for name, cell in region_map_names(id1, args.chim_world, primary_only=True).items()
             if not (Path(id1)/'maps'/(name+'.bsp')).is_file()}
    if not owned:
        return {}
    from entity_tracker import harvest_refs
    world = world if world is not None else load(args.chim_world)
    out = {}
    for name, cell in sorted(owned.items()):
        refs = set(chim_placements(args.chim_world, cell, world=world))
        catalogue = Path(id1)/('harvest-%s.txt' % name)
        if catalogue.is_file():
            refs |= harvest_refs(catalogue.read_bytes())
        out[name] = refs
    return out


def never_built_maps(id1, towns, world_terrain=None):
    """id1-relative legacy exterior maps of CHIM towns built without them (their region tables name them;
    Seyda Neen's special scenes too: the intro docks and the Census courtyard)."""
    from town_config import runtime_towns
    from chim.frame_map import SPECIALS
    names=[]
    for town in runtime_towns():
        if town['id'] in towns:
            names.append('maps/'+town['name']+'.bsp')
            if town['id']=='seyda':
                names+=['maps/'+name+'.bsp' for name in SPECIALS]
            table=Path(id1)/town['regions']
            if table.is_file():
                names+=town_region_map_names(table,town['prefix'])
    if world_terrain:
        from exterior_plan import omitted_paths
        names += omitted_paths(world_terrain, id1)
    return names


def chim_world_receipt(chim_world):
    """Read and check a CHIM world's receipts (read only): its files are there, it passed validation
    against its source and names the chim builder. Returns (receipt, areas). Shared by chim_frame_maps
    and the payload preflight (tools/payload_preflight.py)."""
    chim_world = Path(chim_world)
    receipt_path, validate_path = chim_world/'chim-receipt.json', chim_world/'chim-validate.json'
    stats_path = chim_world/'chim-stats.json'
    for path in (chim_world/'chim/world.cwi', receipt_path, validate_path, stats_path):
        if not path.is_file():
            raise ValueError('CHIM world is incomplete: missing '+str(path))
    receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
    report = json.loads(validate_path.read_text(encoding='utf-8'))
    if not report.get('ok') or not report.get('source_checked'):
        raise ValueError('CHIM world did not pass validation against its source: '+str(validate_path))
    if receipt.get('builder') != 'chim':
        raise ValueError('CHIM world receipt does not name the chim builder')
    areas = receipt.get('areas') or ([receipt['town']] if receipt.get('town') else [])
    # CHIM region frames (tools/chim/regions.py, --chim-regions) are no towns: chim_region_frames lists them
    regions = chim_region_table(chim_world)
    if regions:
        ids = {f['id'] for f in regions['frames']}
        areas = [a for a in areas if a not in ids]
    return receipt, areas


def image_content_fingerprint(args, id1, jobs, removed_files, excluded):
    """Bind content and return validated omissions for the disk packer."""
    omitted = removed_files + never_built_maps(
        id1, chim_native_towns(args), getattr(args, 'exterior_terrain', None)
        or getattr(args, 'world_terrain', None))
    write_content_fingerprint(id1, jobs=jobs, partial=getattr(args, 'miniwind', False) and
                              ((getattr(args, 'miniwind_scope', None) or 'full', args.miniwind_town)
                               if getattr(args, 'miniwind_town', None) else
                               (getattr(args, 'miniwind_scope', None) or True)), removed=omitted,
                              excluded=excluded, kept_extra=mini_start_maps(args))
    return omitted


def chim_region_table(chim_world):
    """The CHIM world's ownership table of CHIM region frames (chim-regions.json, tools/chim/regions.py), or None."""
    from chim.regions import TABLE_FILE, read_table
    return read_table(Path(chim_world)/TABLE_FILE) if chim_world else None


def chim_world_once(chim_world, held):
    """The CHIM world read and checked ONCE for the whole image step (chim.frame_map.load, a timed phase): the
    entity tracker's placements, the frame maps and the frame-map heap gate all take this one copy (read only by
    them). HELD: a dict the image step keeps ({} at first); the world is read the first time and held there. Each
    of them used to read the whole world again: six reads of about 30 s each on one core in the dev2 image step
    (BUILD-IMAGE-REGION-MAPS-SERIAL-43). None without a CHIM world."""
    if not chim_world:
        return None
    if 'world' not in held:
        import build_profile
        from chim.frame_map import load
        with build_profile.phase('Image: CHIM world read', detail=str(Path(chim_world).name)) as timer:
            held['world'] = load(chim_world)
            timer.done('Image: CHIM world read: %d frames, %d models (read once for the image step; serial: one '
                       'pass over the world files, checked and held in this process for its readers)'
                       % (len(held['world']['frames']), len(held['world']['models'])))
    return held['world']


def chim_frame_maps(chim_world, id1, town_rows=None, jobs=1, hand_fields=None, special_rows=None, activated=None,
                    keep_catalogues=None, world=None, region_actors=None):
    """Check a CHIM world's receipts and write its frame maps into id1: maps/<town>-chim.chim for each
    area (.bsp with chim_frame_ext bsp; tools/map_files.py; the engine loads it instead of the town's
    region maps when CHIM is on), and for Seyda Neen its special maps (format 0.5). Each is checked against the town's final legacy maps, which must
    still be in id1. The CHIM world is read and checked once for all of them (chim.frame_map.load); the
    region frame maps are made on the shared worker pool (jobs) and taken from the image pass cache when
    unchanged (BUILD-IMAGE-CHIM-MAPS-SERIAL-36). Every part is a timed phase (build_profile.phase).
    hand_fields: the open-world maps' hand fields (hand_metadata), for region frame maps made from the game data
    (chim.frame_map region_rows_mode, docs/BUILD_MANIFEST.md step 2); without them the legacy method is used.
    special_rows / activated: a CHIM-native Seyda Neen's special frame rows and the activated objects of its maps
    (chim_town_specials): those frame maps take them instead of legacy maps.
    keep_catalogues: {map name: SHA-256} of the harvest step's catalogues for the region frame maps (they stay with
    their frame map: chim.frame_map.install_region, HARVEST-CHIM-REGION-LOSS-41).
    world: the CHIM world already read (chim_world_once); without it it is read here.
    region_actors: the region frames' actors (region_actor_inputs, EXPERIMENTAL --chim-region-actors on), or None.
    Returns {'areas', 'receipt', 'frame_maps', 'region_maps', 'region_cache'}."""
    import build_profile
    import progress_line
    chim_world = Path(chim_world)
    receipt, areas = chim_world_receipt(chim_world)
    # Written before the partition, so a refused entity stops the image here.
    from chim.frame_map import SPECIALS
    world = chim_world_once(chim_world, {'world': world} if world is not None else {})
    town_rows = town_rows or {}
    special_rows, activated = special_rows or {}, activated or {}
    specials = list(SPECIALS) if 'seyda' in areas else []
    # Each area's frame map, and Seyda Neen's special maps (the intro docks, the Census courtyard: further frame maps
    # of its frame, format 0.5, maps/intro_docks-chim.chim, maps/sncourt-chim.chim), on the shared worker pool: each
    # unit gets only its frame's part of the world (chim.frame_map.frame_subworld) and writes only its own map;
    # results in this order, the same bytes with any worker count (BUILD-IMAGE-REGION-MAPS-SERIAL-43).
    from build_parallel import ordered_map
    from chim.frame_map import frame_subworld, town_cell, town_unit
    units = [('town', area, town_rows.get(area)) for area in areas] +             [('special', name, special_rows.get(name)) for name in specials]
    town_workers = max(1, min(resolve_jobs(jobs), len(units) or 1))
    with build_profile.phase('Image: CHIM town frame maps', detail='%s; %d workers (one per map)'
                             % (', '.join(list(areas) + specials), town_workers),
                             total=len(units), unit='maps') as timer:
        tasks = [(kind, str(id1), name, str(chim_world),
                  frame_subworld(world, town_cell(name) if kind == 'town' else town_cell('seyda')),
                  [dict(e) for e in rows] if rows is not None else None,
                  activated.get(name) if rows is not None else None)
                 for kind, name, rows in units]
        frame_maps = []
        for (kind, name, _), record in zip(units, ordered_map(town_unit, tasks, town_workers,
                                                                    history='image-town-frame-maps', key=lambda t: t[2])):
            frame_maps.append(record)
            timer.step(label=name)
            build_profile.progress(progress_line.line('Image: CHIM town frame maps', name, record['map'][5:],
                                                      (timer.count, timer.total, 'maps')))
        timer.done('Image: CHIM town frame maps: %d written on %d workers' % (len(frame_maps), town_workers))
    # CHIM region frames (EXPERIMENTAL, --chim-regions): each cell's open-world map is replaced in place by
    # its frame map (chim.frame_map.build_regions; the legacy file is recorded in 'replaced').
    region_maps, region_cache = [], None
    table = chim_region_table(chim_world)
    if table:
        from chim.frame_map import build_regions, region_cache as open_region_cache, region_rows_mode
        cache = open_region_cache()
        rows = region_rows_mode() if hand_fields is not None else 'legacy'
        workers = max(1, min(resolve_jobs(jobs), len(table['frames'])))
        with build_profile.phase('Image: CHIM region frame maps', detail='%d frames, %d workers, pass cache %s, rows '
                                 'from %s' % (len(table['frames']), workers, 'on' if cache is not None else 'off', rows),
                                 total=len(table['frames']), unit='maps') as timer:
            def progress(record, reused):
                timer.step(label=record['map'][5:])
                build_profile.progress(progress_line.line('Image: CHIM region frame maps', record['map'][5:],
                                                          'reused' if reused else 'made',
                                                          (timer.count, timer.total, 'maps')))
            region_maps, reused = build_regions(id1, table['frames'], chim_world, world=world, jobs=workers,
                                                cache=cache, progress=progress, rows=rows, hand_fields=hand_fields,
                                                keep_catalogues=keep_catalogues, actors=region_actors)
            region_cache = dict(cache.summary() if cache is not None else {'status': 'off'}, reused=reused,
                                made=len(region_maps) - reused, rows=rows)
            timer.done('Image: CHIM region frame maps: %d written (%d from the pass cache, %d made)'
                       % (len(region_maps), reused, len(region_maps) - reused))
        frame_maps += region_maps
    # CHIM frames over or near the 16 MB budget (the CHIM stage's heap gate, receipt 'fast_ram_32mb'): their frame
    # maps carry the 32 MB mark the engine reads at the crossing into them (CHIM-FRAME-16MB-REFUSAL-48)
    fast = (receipt.get('fast_ram_32mb') or {}).get('frame_records') or []
    if fast:
        from chim.heap import FRAME_FAST_KEY, SAFE_FAST_MB, frame_cells, mark_frame_maps
        marked = set(mark_frame_maps(id1, frame_cells(fast), maps=[r['map'][5:] for r in frame_maps]))
        for record in frame_maps:
            if Path(record['map']).stem in marked:
                record['fast_mb'] = SAFE_FAST_MB
                if 'bytes' in record:
                    record['bytes'] = (Path(id1) / record['map']).stat().st_size
        print('[chim] CHIM frame maps marked "%s" "%d" (the player is kept out on less Fast RAM): %d of %d frames: %s'
              % (FRAME_FAST_KEY, SAFE_FAST_MB, len(marked), len(fast), ', '.join(sorted(marked)) or 'none'),
              flush=True)
    # Each frame map's far terrain (chim.far): maps/<frame map>.far beside it, like a Quake .lit file.
    with build_profile.phase('Image: CHIM far terrain', total=len(frame_maps), unit='maps') as timer:
        for record in frame_maps:
            record['far_terrain'] = chim_far_sidecar(chim_world, id1, record)
            timer.step()
        timer.done('Image: CHIM far terrain: %d sidecars' % sum(1 for r in frame_maps if r['far_terrain']))
    # Each frame map's whole-structure cut groups (chim.cuts): maps/<frame map>.cut beside it.
    with build_profile.phase('Image: CHIM cut groups', total=len(frame_maps), unit='maps') as timer:
        for record in frame_maps:
            record['cut_groups'] = chim_cut_sidecar(chim_world, id1, record)
            timer.step()
        timer.done('Image: CHIM cut groups: %d sidecars' % sum(1 for r in frame_maps if r['cut_groups']))
    return {'areas': areas, 'receipt': receipt, 'frame_maps': frame_maps, 'region_maps': region_maps,
            'region_cache': region_cache}


def legacy_maps_summary(id1, removed_legacy):
    """Legacy maps of CHIM cells in an image: the map files the CHIM step removed (built, never shipped), those
    still in the payload as legacy maps (must be none: a CHIM frame map written under the legacy name, chim_frame_ext
    bsp, is a frame map), and the payload's maps by kind (CHIM frame maps, far terrain, open-world legacy maps,
    interiors and other maps)."""
    from map_files import is_chim_frame, is_chim_room, is_map_name, map_stem
    maps = Path(id1)/'maps'
    removed = [row for row in removed_legacy or [] if row['file'].startswith('maps/')]
    shipped = sorted(row['file'] for row in removed
                     if (Path(id1)/row['file']).is_file() and not is_chim_frame(Path(id1)/row['file']))
    kinds = {}
    for path in sorted(maps.iterdir()) if maps.is_dir() else []:
        if not path.is_file():
            continue
        if path.suffix == '.far':
            kind = 'far terrain'
        elif not is_map_name(path.name):
            kind = 'other files'
        elif is_chim_frame(path):                       # by its key, whatever its extension (tools/map_files.py)
            kind = 'CHIM frame maps'
        elif is_chim_room(path):                        # IMAGE-ROOM-MAPS-LATE-PASSES-48: not counted as room maps
            kind = 'CHIM room maps'
        elif re.fullmatch(r'vf[0-9]{4}', map_stem(path.name)):
            kind = 'open-world legacy maps'
        else:
            kind = 'interiors and other maps'
        row = kinds.setdefault(kind, {'files': 0, 'bytes': 0})
        row['files'] += 1
        row['bytes'] += path.stat().st_size
    removed_bytes = sum(row['bytes'] for row in removed)
    line = ('legacy maps of CHIM cells: %d built / %d shipped (%d bytes kept out of the image)'
            % (len(removed), len(shipped), removed_bytes))
    return {'built': len(removed), 'shipped': shipped, 'removed_bytes': removed_bytes,
            'payload_by_kind': dict(sorted(kinds.items())), 'line': line}


from chim.sidecars import chim_far_sidecar, chim_cut_sidecar  # noqa: E402 (BUILD-AGA-AT-TEXT-LIMIT-60: moved there)


def add_chim_volume(chim_world, id1, out, index, xdftool, mib=None, frames=None, packed=None, disk_root=None):
    """The CHIM world as world volume AW_WORLD<index> (partition DW<index>, files under id1/chim/),
    written in pack order, read back and gated (tools/chim/disk.py); world/volumes.awv then counts it.
    frames: chim_frame_maps' result when the image wrote the frame maps earlier (pure CHIM); else
    they are written here. packed: the pack_partition result when the compact layout wrote the volume
    already (world_volumes.write_layout, which also wrote world/volumes.awv): only the record is made.
    Returns (the volume entry for the hardfile, the build.json record)."""
    from chim.disk import IMAGE_BASE, pack_partition
    chim_world = Path(chim_world)
    if frames is None:
        frames = chim_frame_maps(chim_world, id1)
    if not 0 <= index < 8:
        raise ValueError('World payload exceeds the eight-volume runtime limit')
    volume = 'AW_WORLD%d' % index
    if packed is None:
        packed = pack_partition(disk_root or chim_world/'chim', out/('world%d-partition.hdf' % index), volume, mib, xdftool,
                                IMAGE_BASE)
        from world_volumes import write_volumes_file
        write_volumes_file(id1, index+1)
    entry = dict(file=packed['file'], volume=volume, partition='DW%d' % index, bytes=packed['bytes'],
                 sha256=packed['sha256'], files=packed['files'], readback=packed['readback'])
    return entry, chim_disk_record(chim_world, out, frames, packed, volume, entry['partition'])


def chim_disk_record(chim_world, out, frames, packed, volume, partition):
    from chim.disk import IMAGE_BASE
    from map_files import frame_ext
    receipt_path, validate_path = chim_world/'chim-receipt.json', chim_world/'chim-validate.json'
    stats_path = chim_world/'chim-stats.json'
    receipt, areas, frame_maps = frames['receipt'], frames['areas'], frames['frame_maps']
    for path in (receipt_path, validate_path, stats_path):
        shutil.copyfile(path, out/path.name)
    record = {'status': 'packed', 'builder': receipt['builder'], 'chim_version': receipt.get('chim_version'),
              'world_format': receipt.get('world_format'), 'areas': areas,
              'volume': volume, 'partition': partition, 'path': IMAGE_BASE,
              'files': len(packed['files']), 'payload_bytes': sum(f['bytes'] for f in packed['files']),
              'partition_mib': packed['mib'], 'layout_gate': packed['layout'],
              'receipt_sha256': digest(receipt_path), 'validate_sha256': digest(validate_path),
              'stats_sha256': digest(stats_path), 'frame_maps': frame_maps,
              'frame_map_extension': frame_ext(), 'region_frame_cache': frames.get('region_cache')}
    return record


def miniwind_options(args):
    """None for a normal image; for --miniwind (tools/miniwind.py) the checked options:
    a private -devN version, the generated feature line and the optional description."""
    if not getattr(args, 'miniwind', False):
        if getattr(args, 'miniwind_features', None) or getattr(args, 'miniwind_description', None) or \
                getattr(args, 'miniwind_scope', None) or getattr(args, 'miniwind_town', None) or \
                getattr(args, 'miniwind_debug', False) or getattr(args, 'miniwind_map_inspection', False) or getattr(args, 'default_draw_distance', None):
            raise ValueError('--miniwind-features/--miniwind-description/--miniwind-scope/--miniwind-town/'
                             '--miniwind-debug/--default-draw-distance require --miniwind')
        if getattr(args, 'world_scenery', None) is None:
            raise ValueError('--world-scenery is required (a complete world scenery overlay)')
        return None
    import miniwind
    require_private_test_version(VERSION, [miniwind.OPTION])
    features = getattr(args, 'miniwind_features', None)
    if not features:
        raise ValueError('--miniwind needs --miniwind-features (tools/build.py generates it from its stage plan)')
    town = miniwind.check_town(getattr(args, 'miniwind_town', None) or miniwind.TOWN)
    debug = bool(getattr(args, 'miniwind_debug', False))
    boot = miniwind.boot_line([c for c in (getattr(args, 'miniwind_boot', None) or '').split(';') if c.strip()])
    inspection = bool(getattr(args, 'miniwind_map_inspection', False))
    if inspection:
        boot = miniwind.inspection_boot(boot)
    miniwind.data_file(features, town, debug=debug, boot=boot)
    for name in ('world_scenery', 'world_terrain', 'world_flora', 'seyda_recorded', 'gallery'):
        if getattr(args, name, None) is not None:
            raise ValueError('--miniwind builds one town only; drop --' + name.replace('_', '-'))
    scope = miniwind.check_scope(getattr(args, 'miniwind_scope', None) or miniwind.DEFAULT_SCOPE)
    if miniwind.label(scope) and not getattr(args, 'no_npc_gallery', False):
        raise ValueError(miniwind.SCOPE_OPTION + ' ' + scope + ' implies --no-npc-gallery')
    draw = getattr(args, 'default_draw_distance', None)
    if draw is not None and (not debug or not 128 <= draw <= 540):
        raise ValueError('--default-draw-distance is DEBUG ONLY (--miniwind-debug) and 128..540')
    return {'features': features, 'scope': scope, 'town': town, 'debug': debug, 'draw_distance': draw or DEFAULT_FOG_DISTANCE, 'boot': boot,
            'map_inspection': inspection,
            'description': miniwind.check_description(getattr(args, 'miniwind_description', None))}


_DIRECT_START = [None]


def direct_start_option(args=None):
    """The image's parsed --direct-start (tools/direct_start.py), or None."""
    if args is not None:
        text = getattr(args, 'direct_start', None)
        import direct_start
        _DIRECT_START[0] = direct_start.parse(text) if text else None
    return _DIRECT_START[0]


def direct_start_map(args):
    """The map of an interior direct start (the scene rows' cell ID), or None."""
    start = direct_start_option()
    if start is None or start.kind != 'interior':
        return None
    import direct_start
    scenes = {row['cell'].casefold(): row['map'] for row in direct_start.scene_rows() if row.get('cell')}
    return scenes.get(start.cell.casefold())


def mini_start_maps(args):
    """Maps outside Balmora a MiniWind image keeps for its direct start (the prison ship), else ()."""
    import miniwind
    return (miniwind.start_maps(direct_start_map(args), getattr(args, 'miniwind_scope', None) or miniwind.DEFAULT_SCOPE)
            if getattr(args, 'miniwind', False) else ())


def test_header(mini, start, font_path=None):
    """The title screen header of a test build (id1/miniwind.txt "header", aw_menu.c): MiniWind
    "MINIWIND TEST UNIT: <description>", another direct start "QUICK TEST BUILD: <scene>".
    Returns (text, record with the lines the game font wraps it to)."""
    import miniwind
    from prepare_logo import fallback_width, load_font, text_width
    if mini:
        text = miniwind.header_line(mini.get('description'))
    else:
        text = miniwind.header_line(start.describe() if start else None, prefix='QUICK TEST BUILD: ',
                                    fallback='direct start')
    if font_path and Path(font_path).is_file():
        font = load_font(font_path)
        measure = lambda line: text_width(font, line)
    else:
        measure = fallback_width
    lines, cut = miniwind.header_lines(text, measure)
    if cut:
        print('[warning] Title screen header cut to two lines: ' + ' / '.join(lines), flush=True)
    return text, {'text': text, 'lines': lines, 'cut': cut, 'width_px': miniwind.HEADER_WIDTH}


def stage_skip_census(args, id1):
    """--skip-census: aw_skip_census 1 at the end of the game's default settings (default-game.cfg), so
    New Game makes the character on the quick character screen (aw_quickchar.c). Returns the record."""
    if not getattr(args, 'skip_census', False):
        return {'on': False}
    path = Path(id1) / 'default-game.cfg'
    raw = path.read_bytes()
    if not raw.endswith(b'\n'):
        raw += b'\n'
    raw += SKIP_CENSUS_LINES
    path.write_bytes(raw)
    print('Quick character screen: New Game skips the ship and the census (aw_skip_census 1)', flush=True)
    return {'on': True, 'config': 'id1/default-game.cfg', 'line': 'aw_skip_census 1'}


def stage_world_bounds(args, id1):
    """--world-bounds (the builder's default, tools/world_bounds.py): aw_world_bounds 1 at the end of the
    game's default settings (default-game.cfg): the sea near the edge of the open world carries the player
    along it and back in (docs/WORLD_BOUNDS.md). Off: nothing is written (the game as before). Returns the
    record, or None when off."""
    if not getattr(args, 'world_bounds', False):
        return None
    path = Path(id1) / 'default-game.cfg'
    raw = path.read_bytes()
    if not raw.endswith(b'\n'):
        raw += b'\n'
    raw += WORLD_BOUNDS_LINES
    path.write_bytes(raw)
    print('World bounds: on (aw_world_bounds 1; --world-bounds off leaves it out)', flush=True)
    return {'on': True, 'config': 'id1/default-game.cfg', 'line': 'aw_world_bounds 1'}


WORLD_BOUNDS_LINES = (b'// World bounds (builder default, --world-bounds on|off): the sea near the edge of the open\n'
                      b'// world carries you along it and back in (an AmiWind extension; dbg worldbounds).\n'
                      b'aw_world_bounds 1\n')


def stage_chim_crossing(args, id1):
    """--chim-crossing 1 (tools/chim_crossing.py; build.py --chim-crossing, default 1 since v0.0.47): "chim crossing 1"
    at the end of the game's default settings (default-game.cfg), which run before any map, so the first map starts
    with type 1 cell crossings (docs/chim/CELL_CROSSINGS.md). Type 0 (this step's own default; build.py passes 1 by
    default): nothing is written (the game as before). Returns the record, or None for type 0."""
    if str(getattr(args, 'chim_crossing', None) or '0') != '1':
        return None
    path = Path(id1) / 'default-game.cfg'
    raw = path.read_bytes()
    if not raw.endswith(b'\n'):
        raw += b'\n'
    raw += CHIM_CROSSING_LINES
    path.write_bytes(raw)
    print('Crossing: type 1 (chim crossing 1 in default-game.cfg; chim crossing 0 in the console for the old '
          'crossing)', flush=True)
    return {'type': 1, 'config': 'id1/default-game.cfg', 'line': 'chim crossing 1'}


def stage_chim_actor_table_config(args, id1):
    """--chim-actor-table on (build.py's default since v0.0.47; tools/chim/actors.py, CHIM-EXTERIOR-ACTORS-MISSING-46):
    the image ships maps/chim-actors.cca, and the engine reads it only with "chim actors table 1" (aw_actors.c, off
    by default, not saved), so the game's default settings (default-game.cfg, run before any map, as "chim crossing
    1") turn it on. Off: nothing is written. Returns the record, or None."""
    if getattr(args, 'chim_actor_table', 'off') != 'on':
        return None
    path = Path(id1) / 'default-game.cfg'
    raw = path.read_bytes()
    if not raw.endswith(b'\n'):
        raw += b'\n'
    raw += CHIM_ACTOR_TABLE_LINES
    path.write_bytes(raw)
    print('Actor table: on (chim actors table 1 in default-game.cfg; chim actors table 0 in the console for the '
          'actors of the frame maps)', flush=True)
    return {'on': True, 'config': 'id1/default-game.cfg', 'line': 'chim actors table 1'}


CHIM_ACTOR_TABLE_LINES = (b'// Actor table (builder option --chim-actor-table on|off, default on): a joining frame takes its\n'
                          b'// actors from maps/chim-actors.cca. Not saved; "chim actors table 0" in the console gives\n'
                          b'// the actors of the frame maps back.\n'
                          b'chim actors table 1\n')


def stage_actor_logic_config(id1):
    """The compiled game logic on by default (v0.0.57, DBG-MWSCRIPT-SILENT-56, NPC-WANDER-NOT-EXECUTED-35): the
    compiled scripts (id1/mwscript.awm, aw_mwscript) and the compiled Wander packages (id1/npc-ambient.lut, "chim
    actors ambient") are the engine's defaults too; the lines state them in the game's default settings so the
    image says what it starts with. The off switches stay: dbg mwscript off, chim actors ambient off."""
    path = Path(id1) / 'default-game.cfg'
    raw = path.read_bytes()
    if not raw.endswith(b'\n'):
        raw += b'\n'
    path.write_bytes(raw + ACTOR_LOGIC_LINES)
    return {'on': True, 'config': 'id1/default-game.cfg', 'lines': ['aw_mwscript 1', 'chim actors ambient on', 'aw_player_cache 1']}


ACTOR_LOGIC_LINES = (b'// Compiled game logic (default on since v0.0.57): the game\'s compiled scripts and the actors\'\n'
                     b'// Wander packages. "dbg mwscript off" and "chim actors ambient off" in the console switch them off.\n'
                     b'aw_mwscript 1\n'
                     b'chim actors ambient on\naw_player_cache 1\naw_ambient_areas 1\naw_npc_tables_areas 1\n'
                     b'aw_player_stances 1\naw_fp_sway 2\naw_fp_view 1\nchim actors ambient settle on\n'
                     b'// Walking creatures without a baked ground point drop onto what is under them (OpenMW\'s\n'
                     b'// placement rule, CREATURE-FLOATING-62); off = the 32-unit snap of every actor.\n'
                     b'chim actors ambient drop on\n'
                     b'// Wanderers keep off doors as the original\'s do: one idle in front of a door it faces walks\n'
                     b'// on, one stuck by a door takes another destination (WANDER-DOOR-RULE-66); off = no door rule.\n'
                     b'chim actors ambient doors on\n'
                     b'// A wanderer\'s walk starts at the grid point nearest where it stands, and a step along a wall it\n'
                     b'// walks into counts as a stuck step, as the original\'s (GUARD-STUCK-FACING-WALL-70); off = the\n'
                     b'// old way (from the walk before\'s destination; only a step that does not move counts).\n'
                     b'chim actors ambient routestart on\nchim actors ambient progress on\n'
                     b'// A walker far from the player, where the collision does not hold the ground, walks its route\n'
                     b'// without it and stands on the floor again once it is held; an actor\'s step whose box meets a\n'
                     b'// too-steep face holds where the player slides on (CHIM-COLLISION-WALKS-67); off = the old way.\n'
                     b'chim actors ambient offground on\nchim actors ambient steep on\n'
                     b'// Bodies that already overlap collide as the original\'s actors: only a move toward the other\'s\n'
                     b'// centre stops, so they walk apart; an arrival steps the player off an actor on the point\n'
                     b'// (DOOR-ARRIVAL-INSIDE-ACTOR-66). 0 = Quake\'s box clip / no step, the methods before v0.0.66.\n'
                     b'aw_body_overlap 1\naw_arrival_clear 1\n'
                     b'// A creature collides only up to its drawn body, never in a column of air over a low creature\n'
                     b'// or above the water over a swimming one; a step never lands on a body (SOL-SEA-INVISIBLE-\n'
                     b'// BLOCKER-68). 0 = the person box for every actor, the method before v0.0.69.\n'
                     b'aw_actor_clip 1\n'
                     b'// A creature is aimed at and struck in the box of its own model, as in the original: the cliff\n'
                     b'// racer\'s body high above its point is where the aim names it and a swing connects (CREATURE-\n'
                     b'// RACER-BODY-ABOVE-POSITION-69). 0 = the person box, the method before v0.0.70.\n'
                     b'aw_creature_box 1\n'
                     b'// Fight slots (sixteen since v0.0.68): the actors that fight at a time. "dbg combat slots 4" in\n'
                     b'// the console gives the cap before, for a comparison (MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68).\n'
                     b'aw_combat_slots 16\n'
                     b'// The jump, the air move, the fall and Levitate by the original\'s rules (v0.0.72,\n'
                     b'// JUMP-LEVITATE-ICARIAN-PHYSICS-72): 0 = the fixed jump and the engine\'s own gravity, as before.\n'
                     b'aw_jump_rules 1\n')


def stage_water_plane_config(id1):
    """MWSCRIPT-WATER-LEVEL-STATIC-67 (v0.0.68): a room's water moves with the scripts (SetWaterLevel, ModWaterLevel;
    engine/aga/src/aw_water.c, aw_water_movable, 1 in the engine too); the line states it in the game's default
    settings so the image says what it starts with. "aw_water_movable 0" in the console keeps every room's water where
    the builder put it (the method before, for an A/B)."""
    path = Path(id1) / 'default-game.cfg'
    raw = path.read_bytes()
    if not raw.endswith(b'\n'):
        raw += b'\n'
    path.write_bytes(raw + WATER_PLANE_LINES)
    return {'on': True, 'config': 'id1/default-game.cfg', 'line': 'aw_water_movable 1'}


WATER_PLANE_LINES = (b'// Moving water (default on since v0.0.68): a room\'s water rises and falls when a script sets\n'
                     b'// its level (the levers and cranks of Old Mournhold). "aw_water_movable 0" in the console\n'
                     b'// keeps the water where the builder put it.\n'
                     b'aw_water_movable 1\n')


CHIM_CROSSING_LINES = (b'// Cell crossings (builder option --chim-crossing 0|1, default 1 since v0.0.47): type 1, the\n'
                       b'// region frames around the player as one window. Read when a map starts; not saved.\n'
                       b'// "chim crossing 0" in the console before a map starts gives the old crossing back.\n'
                       b'chim crossing 1\n')


SKIP_CENSUS_LINES = (b'// --skip-census (quick test build): New Game makes the character on the quick character\n'
                     b'// screen and goes straight to the scene, without the ship and the census office.\n'
                     b'aw_skip_census 1\n')


def stage_direct_start(args, boot, out, mini, excluded):
    """Resolve the direct start against the final maps and write the quick-start lines
    (id1/miniwind.txt, aw_miniwind.c): a MiniWind build adds them to its notice file; any other
    build gets the file with the quick-test title. Returns the build.json record, or None."""
    import direct_start, miniwind
    from town_config import runtime_towns
    start = direct_start_option()
    character = direct_start.parse_character(
        getattr(args, 'quick_character', None), getattr(args, 'data_files', None)) if getattr(args, 'quick_character', None) else None
    if start is None and character is None:
        return None
    id1 = Path(boot)/'id1'
    towns = direct_start.town_rows(runtime_towns())
    if start is not None:
        if start.kind == 'interior':
            scenes = {row['cell'].casefold(): row['map'] for row in direct_start.scene_rows() if row.get('cell')}
            start.map = scenes.get(start.cell.casefold())
            if start.map is None:
                raise ValueError('%s "%s": the interior "%s" is not in this build. %s.'
                                 % (direct_start.OPTION, start.text, start.cell, direct_start.interior_reason(start.cell)))
        if start.kind == 'area' and start.town not in {t['name'] for t in towns if (id1/t['regions']).is_file()}:
            raise ValueError('%s %s: %s is not in this image' % (direct_start.OPTION, start.text, start.title))
        if start.kind == 'area' and not any(t['name'] == start.town and 'teleport_arrival' in t['flags'] for t in towns):
            # A town without a teleport arrival (Seyda Neen): its region table's arrival point.
            from arrival_spot import read_directory
            table = read_directory(id1/next(t['regions'] for t in towns if t['name'] == start.town))
            line = 'map %s %s %s %s %s' % (start.town, *(direct_start._number(v) for v in (*table['arrival'], table['yaw'])))
            resolved = {'kind': 'map', 'map': start.town, 'arrival': list(table['arrival']), 'yaw': table['yaw'],
                        'from': 'the town region table arrival'}
        else:
            line, resolved = direct_start.resolve(start, id1, towns)
    else:
        line, resolved = None, None
    character_value = direct_start.character_line(character) if character else None
    path = id1/miniwind.DATA_FILE
    if mini:
        data = miniwind.data_file(mini['features'], mini.get('town', miniwind.TOWN), start=line, character=character_value,
                                  debug=mini.get('debug', False),
                                  header=test_header(mini, start, id1/'gfx/magic16.awf')[0], boot=mini.get('boot'))
    else:
        data = miniwind.data_file(direct_start.notice_features(start, excluded) if start else 'QUICK TEST BUILD',
                                  town=direct_start.town_of(start, resolved or {}) if start else 'seyda',
                                  start=line, character=character_value, title=direct_start.QUICK_TITLE,
                                  features_prefix=None, header=test_header(None, start, id1/'gfx/magic16.awf')[0])
    path.write_bytes(data)
    record = {'start': start.record() if start else None, 'summary': direct_start.summary(start) if start else None,
              'engine_line': line, 'resolved': resolved,
              'character': character or direct_start.parse_character(None), 'notice_file': 'id1/' + miniwind.DATA_FILE,
              'notice_sha256': digest(path)}
    (Path(out)/'direct-start.json').write_text(json.dumps(record, indent=2)+'\n', encoding='utf-8', newline='\n')
    print('Direct start: ' + (record['summary'] or 'MiniWind town') + (' -> ' + line if line else '')
          + '; character ' + record['character']['race'] + ' ' + record['character']['class'] + ' ' + record['character']['name'],
          flush=True)
    return record


def image_start(args, boot, out, direct_start_record):
    """The start check of a partial-area build (MiniWind, direct start) on the final payload (tools/direct_start.py
    image_start_check); None for a full build (the new game)."""
    import direct_start, miniwind
    resolved = (direct_start_record or {}).get('resolved')
    if resolved:
        start = {'map': resolved.get('map') or resolved.get('town'), 'arrival': resolved.get('arrival'),
                 'source': 'direct start ' + ((direct_start_record.get('start') or {}).get('text') or '') + ' ('
                           + str(resolved.get('from') or 'town arrival') + ')'}
    elif getattr(args, 'miniwind', False):
        start = {'map': getattr(args, 'miniwind_town', None) or miniwind.TOWN, 'arrival': None,
                 'source': "the MiniWind town's arrival point (no explicit start)"}
    else:
        return None
    record = direct_start.image_start_check(Path(boot)/'id1', start, report=Path(out)/'start-check.json')
    print('Start check: %s (%s): %s' % (record['map'], record['map_file'], record['source']), flush=True)
    return record


def startup_lines(mini, font_path, chim=False):
    """The startup screen's lines under the logo: the normal two lines of a
    legacy build, the one CHIM line of a CHIM build (chim=True: a CHIM world
    volume is packed), or for MiniWind its name, the version line from VERSION
    and CHIM_VERSION (its "CHIM v..." segment in the console font) and the
    optional "Scene:" line, wrapped with the game font (tools/miniwind.py).
    The engine draws MiniWind's "Press ENTER to start" under them."""
    from prepare_logo import (CHIM_STARTUP_LINES, STARTUP_LINES, TEXT_WIDTH, fallback_width, load_font,
                              text_width)
    if not mini:
        start = direct_start_option()
        if start is None:
            return CHIM_STARTUP_LINES if chim else STARTUP_LINES
        import direct_start
        from project_version import chim_version
        if font_path and Path(font_path).is_file():
            font = load_font(font_path)
            measure = lambda text: text_width(font, text)
        else:
            measure = fallback_width
        try:
            chim_ver = chim_version(ROOT/'VERSION') if (ROOT/'CHIM_VERSION').is_file() else None
        except (OSError, ValueError):
            chim_ver = None
        return tuple(direct_start.logo_lines(VERSION, chim_ver, start.describe(), measure=measure, width=TEXT_WIDTH))
    import miniwind
    from project_version import chim_version
    if font_path and Path(font_path).is_file():
        font = load_font(font_path)
        measure = lambda text: text_width(font, text)
    else:
        measure = fallback_width
    return tuple(miniwind.logo_lines(VERSION, chim_version(ROOT/'VERSION'), mini['description'],
                                     measure=measure, width=TEXT_WIDTH, debug=mini.get('debug', False)))


def flora_support_check(args, out):
    """Every bracket fungus of the CHIM world touches the tree it grows on (tools/chim/flora_support_audit.py,
    FLORA-FLOATING-DEV1-66): read only, on the finished CHIM stage, before the image's slow work. Fails on a floating
    plant that config/flora-support.json does not list under known_floating (each listed with its reason).
    The seat rule (HARVEST-HYPHA-FACIA-FLOATING-65): a fungus the reduced support no longer touches is seated on the
    support this CHIM world draws; the report's "seats" place the harvest catalogues' plants (finalize_image,
    tools/flora_support.py measured_seats).
    Its measurements go to OUT/flora-support.json, the image's own folder, as the image's other diagnostics do: written
    into the run folder's root, the file was an entry outside every declared stage path, and every stage running beside
    the image recorded it as its own undeclared output, its record refused for reuse
    (BUILD-CELL-PROGRESS-UNDECLARED-OUTPUT-67)."""
    if not getattr(args, 'chim_world', None) or not getattr(args, 'data_files', None):
        return
    import build_profile
    from chim.flora_support_audit import main as flora_audit
    with build_profile.phase('Image: flora support check'):
        rc = flora_audit([str(args.chim_world), '--data-files', str(args.data_files), '--jobs', str(image_jobs(args)),
                          '--json', str(Path(out) / 'flora-support.json'), '--known-from-config'])
    if rc:
        raise ValueError('Flora support check: bracket fungi float away from their trees '
                         '(image/flora-support.json of this run; FLORA-FLOATING-DEV1-66)')


def image(args):
    """Package the NPC gallery by default; fail if any required payload is absent.

    The sole opt-out is explicit --no-npc-gallery, recorded in build.json and
    the image itself. Asset-free boot-notice images use build_dry_run.py.
    """
    if getattr(args, 'payload_preflight_only', False):
        # Read-only: the payload preflight alone on an existing run's staged payload (tools/build.py --check-payload).
        return payload_preflight(args, ensure_external(args.out, 'prepared AGA image'), excluded_groups(args),
                                 image_jobs(args), pending=seyda_pending(args, args.scene))
    require_private_test_version(VERSION, image_waivers(args))
    mini = miniwind_options(args)
    direct_start_option(args)
    jobs = image_jobs(args)
    if getattr(args, 'allow_known_actor_ground_findings', None):
        from check_actor_ground import load_approved_report
        args.allow_known_actor_ground_findings = args.allow_known_actor_ground_findings.resolve()
        approved, _ = load_approved_report(args.allow_known_actor_ground_findings)
        # the same maintainer-accepted findings reach the CHIM frame map writer's own actor check (private test only;
        # require_private_test_version above): exactly these references, nothing else
        import os
        from chim.frame_map import ACCEPTED_ACTORS_VARIABLE
        os.environ[ACCEPTED_ACTORS_VARIABLE] = ','.join(sorted({str(e['reference']) for e in approved['errors']
                                                               if str(e.get('reference', '')).isdigit()}))
    if getattr(args, 'world_flora', None):
        for field in flora_image_inputs(args):
            value = getattr(args, field, None)
            if not value or not Path(value).exists():
                raise ValueError('Complete flora image requires --' + field.replace('_', '-'))
    check_binary(args.engine.read_bytes())
    checker=args.bootcheck or args.engine.parent/'AmiWindCheck'
    check_binary(checker.read_bytes())
    receipt=args.engine.parents[2]/'engine-build.json'
    if not receipt.is_file():raise ValueError('Engine build receipt is required')
    engine_record=json.loads(receipt.read_text())
    if engine_record.get('version')!=VERSION or engine_record.get('binary_sha256')!=digest(args.engine) or engine_record.get('bootcheck_sha256')!=digest(checker):
        raise ValueError('Engine/preflight does not match the current versioned build receipt')
    heap_loader_source_sha256=verify_heap_loader_source_receipt(engine_record)
    build_mode=engine_record.get('hands','3d')
    if build_mode!=args.hands:raise ValueError('Image hands choice must match engine build')
    excluded=excluded_groups(args)
    if 'music' not in excluded and not getattr(args,'music',None):
        raise ValueError('--music is required unless the quick test build leaves the music out (--exclude music)')
    scene=ensure_external(args.scene,'AGA scene');out=new_output(args.out)
    if 'music' not in excluded:ensure_external(args.music,'converted music')
    # THE TRAVERSAL MEMORY CHECK, in seconds, before any slow work (SOL-SEA-CROSSING-68,
    # IMAGE-FRAME-HEAP-LAYER-STORES-UNCHECKED-68): every frame of every store (the base world, Solstheim's, its open sea's,
    # Mournhold's districts) with its own store index, every room, every store edge and every door at 32 MB
    # (tools/chim/traversal_heap.py); an overflow stops the image step here, naming the place
    traversal_memory_check(args, out)
    # before the image's slow work, its measurements in the image's own folder (BUILD-CELL-PROGRESS-UNDECLARED-OUTPUT-67)
    flora_support_check(args, out)
    boot=out/'boot';copy_tree(scene/'id1',boot/'id1');(boot/'S').mkdir()
    seyda_native='seyda' in chim_native_towns(args)
    if seyda_native and (boot/'id1/maps/seyda.bsp').is_file():
        # The scene's complete converted town is the chim-town-seyda stage's source, no map of the game: a
        # CHIM-native Seyda Neen stages no legacy map at all (BUILD-LEGACY-TOWN-MAPS-SHIPPED-36).
        (boot/'id1/maps/seyda.bsp').unlink()
        print('Seyda Neen is CHIM-native: no Seyda Neen legacy map is staged or cut (frame maps from the '
              'chim-town-seyda stage)',flush=True)
    if mini:
        # Balmora only: every other area's maps leave before any pass runs.
        import miniwind
        from chim.frame_map import remove_legacy_areas
        mini['prune']=miniwind.prune(boot/'id1',scope=mini['scope'],remove_legacy=remove_legacy_areas,town=mini['town'],
                                     extra=mini_start_maps(args),census_files=bool(getattr(args,'skip_census',False)),
                                     chim_town=mini['town'] in chim_native_towns(args))
        (out/'miniwind-prune.json').write_text(json.dumps(mini['prune'],indent=2)+'\n',encoding='utf-8',newline='\n')
    excluded_content=stage_excluded_content(boot, excluded)
    (out/'excluded-content.json').write_text(json.dumps(excluded_content,indent=2)+'\n',encoding='utf-8',newline='\n')
    terrain = getattr(args, 'world_terrain', None)
    if terrain:
        from install_world_terrain import install as install_world_terrain
        terrain_acceptance = install_world_terrain(terrain, boot/'id1')
        (out/'world-terrain-staging.json').write_text(json.dumps(terrain_acceptance,indent=2)+'\n',encoding='utf-8',newline='\n')
    if mini:
        world_scenery_acceptance={'status':'not_built','reason':'--miniwind: no open world'}
    else:
        world_scenery_acceptance=install_world_scenery(args.world_scenery,boot/'id1',jobs=jobs)
    (out/'world-scenery-staging.json').write_text(json.dumps(world_scenery_acceptance,indent=2)+'\n',encoding='utf-8',newline='\n')
    flora = getattr(args, 'world_flora', None)
    if flora:
        from install_world_flora import install as install_world_flora
        flora_acceptance = install_world_flora(flora, boot/'id1', world_scenery_acceptance, jobs=jobs)
        (out/'world-flora-staging.json').write_text(json.dumps(flora_acceptance, indent=2)+'\n', encoding='utf-8', newline='\n')
    # The payload preflight as soon as the payload it reads is staged (scene copy, world terrain, scenery and
    # flora installed): an error is reported in the image step's first minute instead of after its passes
    # (BUILD-IMAGE-NO-RESUME-33). finalize_image runs it again on what the steps in between added.
    # The Seyda Neen region maps this step converts (or installs, --seyda-recorded) further down are
    # checked as planned here and as written there (BUILD-SEYDA-CONVERTED-NOT-STAGED-35).
    # The script browser's files are staged before it, so the layout plan counts them (DBG-SCRIPT-MENU-PLAYTHROUGH-76).
    args.image_script_catalogue_record=stage_script_catalogue(boot/'id1')  # build.json "script_catalogue"
    payload_preflight(args, out, excluded, jobs, pending=None if mini else seyda_pending(args, scene))
    cfg=boot/'id1/default.cfg'
    cfg.write_text(startup_config(cfg.read_text(), mini['draw_distance'] if mini else DEFAULT_FOG_DISTANCE), newline='\n')
    shutil.copyfile(ROOT/'config/keymaps.cfg',boot/'id1/keymaps-default.cfg')
    logs_record=stage_game_config(boot/'id1', debug_luma=engine_record.get('debug_luma',False),
                                  live_logs=getattr(args,'live_logs',False))
    skip_census_record=stage_skip_census(args, boot/'id1')
    args.image_skip_census_record=skip_census_record  # finalize_image writes it into build.json
    args.image_world_bounds_record=stage_world_bounds(args, boot/'id1')  # build.json, only when on
    args.image_chim_crossing_record=stage_chim_crossing(args, boot/'id1')  # build.json, only for type 1
    args.image_chim_actor_table_config=stage_chim_actor_table_config(args, boot/'id1')  # build.json, only when on
    args.image_actor_logic_config=stage_actor_logic_config(boot/'id1')  # compiled scripts + Wander packages on
    args.image_water_plane_config=stage_water_plane_config(boot/'id1')  # moving water (aw_water_movable 1)
    # --death-retry off (tools/prepare_player_view.py): aw_death_retry 0 in the game defaults.
    from prepare_player_view import stage_death_retry
    args.image_death_retry_record=stage_death_retry(getattr(args,'no_death_retry',False), boot/'id1')
    (out/'diagnostic-logs.json').write_text(json.dumps(logs_record,indent=2)+'\n', encoding='utf-8', newline='\n')
    args.image_debug_torch_record=debug_torch_record(boot/'id1')  # build.json "debug_torch"
    print('[debug torch] %s: %s (%s)' % ('ON' if args.image_debug_torch_record['on'] else 'off',
          DEBUG_TORCH_NAME, args.image_debug_torch_record['note']), flush=True)
    if logs_record['diagnostic_logs']=='live':
        print('[diagnostics] --live-logs: this image writes its diagnostic logs as they happen (benchmark/diagnostic image)',flush=True)
    stage_debug_catalogues(boot/'id1', debug_luma=engine_record.get('debug_luma',False))
    stage_talk_pack(args, boot/'id1')
    from boot_cfg_fit import check as check_boot_cfgs   # the whole file must fit the engine (CFG-OVER-COMMAND-BUFFER-68)
    check_boot_cfgs(boot/'id1')
    if args.data_files:
        from prepare_ui import convert as convert_ui
        from ui_palette import reserve as reserve_ui_palette
        try:
            reserve_ui_palette(args.data_files,boot/'id1')
            convert_ui(args.data_files,boot/'id1/gfx/palette.lmp',boot/'id1/gfx')
        except FileNotFoundError as exc:
            placeholder(args,'ui-font','original font inputs missing: '+str(exc),unit='gfx fonts',
                        inputs=[boot/'id1/gfx/palette.lmp'])
    from prepare_logo import prepare_logo,prepare_menu_logo
    # NPC skins can use the palette bank first introduced for status bars.
    # A copied old lighting table maps those colours back to grey sky pixels.
    from ui_palette import sync_lookups
    sync_lookups(boot/'id1',check=True)
    if not args.data_files:raise ValueError('Owned data files are required to convert the original carried torch')
    # The carried torch (about 6 s on one core) reads the game data and the palette and writes only progs/v_torch.mdl
    # and gfx/torch.*: a spawned worker beside the gallery and the torch test map, which neither read nor write
    # them (BUILD-IMAGE-FINALIZE-UNDERUSED-48). One job: it runs here, as before.
    from build_parallel import Background
    from prepare_torch import prepare_image as prepare_torch_image
    print('Converting original torch and first-person holding animation...',flush=True)
    torch_job=Background(prepare_torch_image,args.data_files,boot/'id1',jobs=jobs)
    # Magic effects (docs/MAGIC_EFFECTS.md): the effect table, sprites and sounds; shown only with aw_magic_fx 1/2
    from prepare_magic import prepare as prepare_magic
    print('Converting magic effects (cast, bolt, hit and area sprites and particles)...',flush=True)
    (out/'magic-effects.json').write_text(json.dumps(prepare_magic(args.data_files,boot/'id1'),indent=2,default=str)+'\n',encoding='utf-8',newline='\n')
    from build_gallery import stage_required, omit_gallery
    if args.no_npc_gallery:
        gallery_report=omit_gallery(boot/'id1')
    elif getattr(args,'gallery_v2',False):
        # NPC Gallery v2.0: its room now, its catalogue from the finished maps (finalize_image, gallery_v2.catalogue_step)
        from gallery_v2 import stage_room
        gallery_report=stage_room(boot/'id1',out/'npc-gallery-v2-room',args.qbsp,args.vis,args.light)
    else:
        gallery_report=stage_required(args.gallery,boot/'id1')
    (out/'npc-gallery-staging.json').write_text(json.dumps(gallery_report,indent=2)+'\n', newline='\n')
    from build_torchtest import build as build_torchtest
    torchtest_report=build_torchtest(boot/'id1/gfx/palette.lmp',boot/'id1/maps/torchtest.bsp',
                                    out/'torchtest-build',args.qbsp,args.vis,args.light)
    (out/'torchtest-staging.json').write_text(json.dumps(torchtest_report,indent=2)+'\n', newline='\n')
    # LIGHTTEST-MAP-67: the dark light test corridor (dbg lighttest, dbg cycleitems; docs/ITEM_CYCLING.md), beside the
    # torch room
    from build_lighttest import build as build_lighttest
    lighttest_report=build_lighttest(boot/'id1/gfx/palette.lmp',boot/'id1/maps/lighttest.bsp',
                                     out/'lighttest-build',args.qbsp,args.vis,args.light)
    (out/'lighttest-staging.json').write_text(json.dumps(lighttest_report,indent=2)+'\n',encoding='utf-8',newline='\n')
    # STATS-GYM-73: the stats gym (dbg gym; docs/STATS_GYM.md), a lit grid room with the Security room's box
    from build_gym import build as build_gym
    gym_report=build_gym(boot/'id1/gfx/palette.lmp',boot/'id1/maps/gym.bsp',out/'gym-build',args.qbsp,args.vis,args.light)
    (out/'gym-staging.json').write_text(json.dumps(gym_report,indent=2)+'\n',encoding='utf-8',newline='\n')
    torch_report=torch_job.result()
    (out/'torch-conversion.json').write_text(json.dumps(torch_report,indent=2)+'\n', newline='\n')
    # The world UI (map, journal, region names and weather: about 10 s on one core) reads only the game data and the
    # final palette and writes only id1/world: it runs in a spawned worker beside the combat data, the player view
    # and the inventory (none of which reads or writes either), and is validated where it ran before
    # (BUILD-IMAGE-FINALIZE-UNDERUSED-48). One job: it runs there, in this process, as before.
    world_ui=quest_job=None
    if args.data_files:
        from build_parallel import Background
        from prepare_world_ui import prepare_image as prepare_world_ui_image
        # the districts this build presents as exterior cells: their chimneys' smoke rows (DISTRICT-SMOKE-NOT-IN-TABLE-72)
        world_ui=Background(prepare_world_ui_image,args.data_files,boot,presented_places(args)[0],jobs=jobs)
        # where every quest stage is set (DBG-QUEST-STAGES-69, dbg quest): about a second on one core beside the world UI
        quest_job=start_quest_sources(args,boot/'id1',jobs)
    # The Halloween cast (dbg halloween, docs/HALLOWEEN.md) is made into a staging folder in a worker beside the
    # combat data, the player view and the inventory (it only reads the game data and the palette) and installed into
    # id1 where it was made before, so the image holds the same files (BUILD-IMAGE-FINALIZE-UNDERUSED-48: about 50 s on
    # a few cores after the inventory in the v0.0.57-dev5 full build).
    import halloween_cast
    if halloween_cast.custom_ost(args) and 'music' in excluded:
        raise ValueError('--custom-ost needs the music (drop --exclude music)')
    halloween_job=halloween_stage=None
    if getattr(args,'halloween',False):
        from build_parallel import Background
        halloween_stage=out/'.scratch'/'halloween-cast-stage'
        shutil.rmtree(halloween_stage,ignore_errors=True);halloween_stage.mkdir(parents=True)
        print('Halloween scene: the cast (skeletons, dancers, Dagoth Ur) on their animation tables...',flush=True)
        halloween_job=Background(halloween_cast.stage_cast,args.data_files,boot/'id1',halloween_stage,jobs,jobs=jobs)
    # The player's view (docs/THIRD_PERSON.md): camera and death-scene settings, the bodies (--player-body on|off,
    # tools/prepare_player_view.py) in a spawned worker beside the combat data (BUILD-IMAGE-FINALIZE-UNDERUSED-48),
    # then the first-person arm parts (tools/prepare_player_fp_parts.py image_step).
    from prepare_player_view import prepare_image as prepare_player_view_image
    print('Converting the player view data (camera settings, player bodies)...',flush=True)
    view_job=Background(prepare_player_view_image,args.data_files,boot/'id1',jobs,
                        not getattr(args,'no_player_body',False),jobs=jobs)
    # Melee combat for every NPC and the Vivec Arena minigame (docs/COMBAT.md):
    # game settings, one combat sheet per NPC record, the hit/miss sounds and the
    # Arena fighters' combat-frame models, all from the owned master.
    from prepare_combat import prepare as prepare_combat
    print('Converting combat data (settings, NPC sheets, sounds, Arena fighters)...',flush=True)
    combat_report=prepare_combat(args.data_files,boot/'id1',jobs=jobs)
    (out/'combat-data.json').write_text(json.dumps(combat_report,indent=2)+'\n',encoding='utf-8',newline='\n')
    # The jail's way out (CRIME-59): every prison marker of the master and its prison's evidence chest, for GotoJail
    # and PayFine (engine aw_crime.c; tools/world_doors.py prison_markers)
    write_prison_markers(args,boot/'id1',out)
    # The solid boxes (OPENING-BARRIERS-PER-BOX-68): the opening's by reference, the game's other collision markers
    # (Mournhold's lids, the wall at 15,5, the falling mage's platform) as boxes (engine aw_barrier.c)
    write_world_barriers(args,boot/'id1',out)
    view_report=view_job.result()
    (out/'player-view.json').write_text(json.dumps(view_report,indent=2)+'\n',encoding='utf-8',newline='\n')
    if not getattr(args,'no_player_body',False):
        from prepare_player_fp_parts import image_step;image_step(args.data_files,boot/'id1',out,jobs)
    from prepare_inventory import prepare as prepare_inventory
    print('Converting original inventory metadata and selected item resources...',flush=True)
    # The item model table (ITEM-WORLD-MODELS-58): every item's world model from its own stage, installed first so
    # the catalogue names each item's model; without the stage only the selected items' models, as before.
    item_model_table=None
    if getattr(args,'item_models',None):
        item_model_table,item_models_staging=install_item_models(args.item_models,boot/'id1')
        (out/'item-models-staging.json').write_text(json.dumps(item_models_staging,indent=2)+'\n',encoding='utf-8',newline='\n')
    inventory_report=prepare_inventory(args.data_files,boot/'id1',jobs=jobs,model_table=item_model_table)
    (out/'inventory-data.json').write_text(json.dumps(inventory_report,indent=2)+'\n',encoding='utf-8',newline='\n')
    write_opening_item_sweep(args,boot/'id1',out)
    # The Halloween scene (dbg halloween, docs/HALLOWEEN.md): its cast on their shared tables, installed here (made
    # in the worker started above). A --halloween image: every full-world build (tools/build.py adds it unless
    # --halloween-cast off) and the MiniWind preset --miniwind-halloween.
    if halloween_job is not None:
        halloween_report=halloween_cast.install_cast(halloween_job.result(),halloween_stage,boot/'id1')
        shutil.rmtree(halloween_stage,ignore_errors=True)
        (out/'halloween-cast.json').write_text(json.dumps(halloween_report,indent=2,default=str)+'\n',encoding='utf-8',newline='\n')
    from prepare_world_ui import validate as validate_world_ui
    if world_ui is not None:world_ui.result()
    validate_world_ui(boot/'id1')
    # The Ghostfence (GHOSTFENCE-PARTICLES-NOT-DRAWN-68): the pylons' glow and the blight cloud's plume, and the
    # curtain's scrolling layers, into id1/world after the world UI's own files (engine aw_atmos.c, aw_curtain.c)
    write_ghostfence(args,boot/'id1',out)
    # The effect kinds (EFFECT-ACTIVATORS-DRAWN-72): one design a kind (waterfall mist, water spray, steam, smoke,
    # bubbles) from its own model's particle system, into id1/world/efx.dat and efx.spr (engine aw_efx.h; DemoWind 10-14)
    write_effects(args,boot/'id1',out)
    # Sotha Sil's hot oil pools (OIL-POOL-SURFACE-LOOK-72): their setting's line beside the Ghostfence's, before the
    # boot configs are checked (the table itself once the CHIM rooms are installed: write_oil)
    write_oil_setting(boot/'id1')
    # where every quest stage is set (DBG-QUEST-STAGES-69), made beside the world UI: its report
    write_quest_sources(quest_job,out)
    # The draw distance by region (REGIONAL-DRAW-DISTANCE-68): config/region-draw-distance.json in the image's region
    # catalogue order (the world UI's masters), read once by the engine (aw_fog.c)
    if args.data_files:
        import region_draw
        region_draw_report=region_draw.write(args.data_files,boot/'id1')
        (out/'region-draw.json').write_text(json.dumps(region_draw_report,indent=2)+'\n',encoding='utf-8',newline='\n')
        print('Region draw distance: %d rows (%d trial, off by default), universal %d'%(len(region_draw_report['rows']),
              region_draw_report['trial_rows'],region_draw_report['universal']),flush=True)
    logo=ROOT/'resources/media/AmiWind_wordmark.png'
    # Menu logo: the gold name without the rule, on the palette's gold ramp
    # (UI-MENU-LOGO-32); --menu-logo legacy keeps the old wordmark method.
    menu_logo_style=getattr(args,'menu_logo','gold') or 'gold'
    if menu_logo_style=='legacy':
        prepare_menu_logo(logo,boot/'id1/gfx/palette.lmp',boot/'id1/gfx/amiwind.awi',style='legacy')
    else:
        prepare_menu_logo(ROOT/'resources/media/AmiWind_logo_name_only.png',boot/'id1/gfx/palette.lmp',
                          boot/'id1/gfx/amiwind.awi')
    logo_stream=boot/'id1/intro/amiwind.awv'
    if logo_stream.exists():logo_stream.unlink()
    # MiniWind: the stream ends on the full screen, which the engine holds with its
    # "Press ENTER to start" line until Enter (aw_movie.c); normal builds fade out.
    if not (boot/'id1/gfx/magic16.awf').is_file():
        placeholder(args,'logo-font','the converted game font is not staged',unit='intro/amiwind.awv',
                    inputs=[boot/'id1/gfx/magic16.awf'])
    prepare_logo(logo,logo_stream,boot/'id1/gfx/magic16.awf',lines=startup_lines(mini,boot/'id1/gfx/magic16.awf',chim=bool(getattr(args,'chim_world',None))),
                 **({'prompt_top':miniwind.PROMPT_Y} if mini or direct_start_option() else {}))
    movie=boot/'id1/intro/mw_intro.awv'
    if movie.exists():
        from prepare_video import validate as validate_video
        movie_info=validate_video(movie)
        if getattr(args,'intro_captions',None):
            from prepare_logo import prepare_opening_card
            prepare_opening_card(args.intro_captions,boot/'id1/gfx/magic16.awf',
                                 boot/'id1/intro/opening.awt',movie_info['frames'])
    elif 'video' in excluded_groups(args):
        print('Quick test build: intro video left out (--exclude video).',flush=True)
    else:
        placeholder(args,'intro-video','the converted intro video is not staged',unit='intro/mw_intro.awv',inputs=[movie])
    (boot/'id1/quake.rc').write_text('exec default.cfg\nexec default-game.cfg\nexec config.cfg\nexec keymap.cfg\nexec keymaps.cfg\nexec autoexec.cfg\naw_controls_migrate\naw_gallery_migrate\naw_horizon_migrate\naw_startup\n', newline='\n')
    if mini and mini.get('map_inspection'):
        mini['inspection_setup'] = miniwind.install_map_inspection(boot/'id1')
    if mini:
        # The engine reads the notice and starts in the town (aw_miniwind.c, aw_scene.c aw_quick_start).
        mini['header']=test_header(mini,None,boot/'id1/gfx/magic16.awf')[1]
        (boot/'id1'/miniwind.DATA_FILE).write_bytes(miniwind.data_file(mini['features'],mini['town'],debug=mini['debug'],
                                                                     header=mini['header']['text'],boot=mini.get('boot')))
        (boot/miniwind.MARKER_FILE).write_text(miniwind.marker_text(VERSION,mini['features'],mini['description'],
                                                                    scope=mini['scope'],town=mini['town'],
                                                                    debug=mini['debug']),newline='\n')
        print('Default start: logo fade, "'+miniwind.PROMPT+'", then '+mini['town']+' (Hors preset); New Game starts '
              'there again. '+('DEBUG ONLY, not a playtest. ' if mini['debug'] else '')
              +miniwind.partial_area(mini['scope'],mini['town'])+'.',flush=True)
    else:
        print('Default start: logo fade then main menu; New Game plays the optional movie then ship + track 04.',flush=True)
    shutil.copyfile(args.engine,boot/'AmiWind')
    shutil.copyfile(checker,boot/'AmiWindCheck')
    pair=engine_060_files(args.engine,engine_record)
    if pair:
        shutil.copyfile(pair[0],boot/ENGINE_060)
        shutil.copyfile(pair[1],boot/CPU_SELECTOR)
        print('Engines: AmiWind (68040 build, default) and AmiWind060 (68060 build); AmiWindCPU picks at boot',flush=True)
    fpu_receipt=stage_fpu_support(args,engine_record,boot)
    (out/'fpu-support.json').write_text(json.dumps(fpu_receipt,indent=2)+'\n',encoding='utf-8',newline='\n')
    (boot/'S/startup-sequence').write_text(fpu_support.startup_sequence(fpu_receipt,**fpu_support.engine_start(bool(pair))), newline='\n')
    # --workbench-icon (default launch): an icon for someone who opens the boot volume from Workbench (tools/workbench_launcher.py).
    import workbench_launcher
    workbench=workbench_launcher.install(boot,getattr(args,'workbench_icon',None) or workbench_launcher.DEFAULT,VERSION,
                                         pair=bool(pair),fpu=fpu_receipt.get('status')=='installed')
    if workbench:
        (out/'workbench-icon.json').write_text(json.dumps(workbench,indent=2)+'\n',encoding='utf-8',newline='\n')
        print('Workbench icon: "%s" (%s) on %s:'%(workbench['name'],workbench['mode'],workbench['volume']),flush=True)
    if not mini:
        for name in ['seyda.map','town.wad']:shutil.copyfile(scene/name,out/name)
    if (scene/'scene-ready.json').is_file():
        ready=json.loads((scene/'scene-ready.json').read_text())
        from prepare_mesh_bsp import CARRIER_SCENE_FORMAT
        if ready.get('format')==CARRIER_SCENE_FORMAT:
            # The bsp stage's source-only carrier (--seyda-source carrier, BUILD-SEYDA-HULL2-32): entities and
            # model boxes, no geometry. Only a CHIM-native Seyda Neen takes it (chim_town.prepare_seyda); the
            # legacy chain cuts region maps from the compiled town and refuses it.
            if not seyda_native and not mini:
                raise ValueError('Scene %s is a Seyda Neen source carrier (no compiled town): it needs a CHIM-native '
                                 'Seyda Neen; build the scene with the bsp stage\'s --seyda-source compiled for the '
                                 'legacy chain'%scene)
        elif ready.get('format')!='AmiWind compiled mesh BSP29':raise ValueError('Unknown compiled scene format')
        from player_hull import PROFILE
        if ready.get('standing_hull_profile')!=PROFILE:raise ValueError('Rebuild the scene: standing collision hull does not match this runtime')
        if not ready.get('hands'):raise ValueError('Prepare first-person hands before building this runtime')
        if not mini and not seyda_native:shutil.copyfile(scene/'seyda.bsp',out/'seyda.bsp')
    else:
        raise ValueError('Prepare the matching mesh scene before building this runtime image')
    if not mini and not seyda_native:
        shutil.copyfile(out/'seyda.bsp',boot/'id1/maps/seyda.bsp')
        from prepare_seyda_regions import convert_builder_scene
        convert_builder_scene(boot/'id1/maps', scene_map=out/'seyda.map',
                              palette=boot/'id1/gfx/palette.lmp', ericw_bin=args.qbsp.parent,
                              work_dir=out/'bounded-seyda', vis_mode=getattr(args,'vis_mode','fast'),
                              canonical_land_source=getattr(args,'canonical_land_source',None), jobs=jobs,
                              recorded=getattr(args,'seyda_recorded',None),
                              terrain_cull=getattr(args,'seyda_terrain_cull','on')!='off')
    # Recorded-stage exception (BUILD-SEYDA-REGEN-30): later passes keep these maps byte for byte.
    import recorded_stage
    frozen=recorded_stage.frozen_maps(out/'bounded-seyda')
    native=chim_native_towns(args)
    if native:
        # A CHIM-native town's listed rooms first (tools/chim_rooms.py): their door bank links the doors into the rooms,
        # and chim_town.install keeps it instead of its own unlinked bank (BUILD-MINIWIND-ARENA-PIT-REFUSED-36).
        from chim_rooms import install as install_chim_rooms
        rooms=[install_chim_rooms(path,boot/'id1') for path in (getattr(args,'chim_rooms',None) or [])]
        if rooms:
            (out/'chim-rooms.json').write_text(json.dumps(rooms,indent=2)+'\n',encoding='utf-8',newline='\n')
            print('CHIM town rooms: '+'; '.join(r['town']+' '+', '.join(r['rooms']) for r in rooms),flush=True)
        from chim_town import install as install_chim_town
        installed=[install_chim_town(path,boot/'id1') for path in args.chim_town]
        (out/'chim-towns.json').write_text(json.dumps(installed,indent=2)+'\n',encoding='utf-8',newline='\n')
        print('CHIM towns from the game data (no legacy region maps): '+', '.join(native),flush=True)
    if getattr(args,'chim_room_batches',None):
        # Interior rooms by batch (tools/chim_room_batches.py): their shell room maps, residents and door banks; the
        # CHIM rooms install makes their .chim maps; the door links follow the frame maps (finalize_image)
        from room_batches import install as install_room_batches
        batches=install_room_batches(args.chim_room_batches,boot/'id1',jobs=jobs)
        print('Room batches %s: %d rooms installed (%d files)'%(batches['record']['selection'],len(batches['rooms']),
                                                               batches['files']),flush=True)
    if getattr(args, 'balmora_cache', None):
        from repair_balmora_maps import repair as repair_balmora_maps
        print('Preparing measured bounded Balmora layout from complete source cache...', flush=True)
        repair_balmora_maps(boot/'id1/maps', cache=args.balmora_cache,
                           palette=boot/'id1/gfx/palette.lmp', ericw_bin=args.qbsp.parent,
                           work_dir=out/'bounded-balmora', threads=jobs, vis_mode=getattr(args,'vis_mode','fast'),
                           night_lamps=(__import__('mwad.masters',fromlist=['master_path']).master_path(args.data_files)
                                        if getattr(args,'night_lamp_lightmaps',False) else None))
    if flora:
        from install_town_flora import install as install_town_flora
        from prepare_quake import CENTRE
        town_palette = args.scene/'id1/gfx/palette.lmp'
        seyda_origin = [CENTRE[0]*.25, CENTRE[1]*.25, 0.]
        if 'seyda' in native:
            # The CHIM world holds Seyda Neen's town flora meshes and solid sprites' collision (chim.seyda), the
            # chim-town-seyda stage its flora sprites (the same rule, chim_town.seyda_flora); no legacy maps.
            towns = {'seyda': {'status': 'in the CHIM world and the chim-town-seyda frame rows (no legacy region maps)'}}
        elif frozen:
            actual = json.loads((boot/'id1/seyda-regions.json').read_text(encoding='utf-8'))
            towns = {'seyda':recorded_stage.keep_town_flora(boot, flora, [e['name']+'.bsp' for e in actual['regions']])}
        else:
            actual = json.loads((boot/'id1/seyda-regions.json').read_text(encoding='utf-8'))
            seyda_entries = [{**entry, 'origin':seyda_origin} for entry in actual['regions']]
            towns = {'seyda':install_town_flora(boot, flora, town_palette,
                entries=seyda_entries, town_source_index=args.town_flora_source_index,
                town_scene_report=args.town_flora_scene_report, work_dir=out/'town-flora-seyda')}
            shutil.copyfile(boot/'id1/maps'/(actual['fallback_alias']+'.bsp'), boot/'id1/maps/seyda.bsp')
        from install_town_flora import town_entries
        if 'balmora' in native:
            # The CHIM world holds Balmora's town flora as meshes (chim_build --flora); no legacy maps.
            towns['balmora'] = {'status': 'in the CHIM world (no legacy region maps)'}
        else:
            towns['balmora'] = install_town_flora(boot, flora, town_palette,
                entries=town_entries('balmora'),
                town_source_index=args.balmora_cache/'scenery/scenery-index.json',
                work_dir=out/'town-flora-balmora')
            # Match the installed runtime directory's named fallback alias.
            rows=(boot/'id1/balmora-regions.txt').read_text(encoding='ascii').splitlines()
            point=tuple(map(float,rows[0].split()[4:6]))
            fallback=next(row.split()[0] for row in rows[1:] if
                float(row.split()[1]) <= point[0] < float(row.split()[3]) and
                float(row.split()[2]) <= point[1] < float(row.split()[4]))
            shutil.copyfile(boot/'id1/maps'/(fallback+'.bsp'), boot/'id1/maps/balmora.bsp')
        flora_acceptance['towns'] = {name:{k:v for k,v in result.items() if k!='maps'} for name,result in towns.items()}
        (out/'world-flora-staging.json').write_text(json.dumps(flora_acceptance,indent=2)+'\n',encoding='utf-8',newline='\n')
    if getattr(args,'harvest',None):
        # Harvestable mushrooms replace baked ones before the final map passes (BUILD-HARVEST-NOT-BUILT-32).
        from harvest_build import clear_baked
        clear_baked(args.harvest,boot/'id1',out/'harvest',data_files=args.data_files,jobs=jobs,native=native,
                    chim_world=getattr(args,'chim_world',None),
                    # CHIM rooms: a room whose record keeps its plants keeps them baked (CHIM-ROOM-HARVEST-DOUBLE-48)
                    chim_interiors=getattr(args,'chim_interiors',None))
    compile_quakec(args, out, boot, scene)
    # Saved mutable state is only restored against this exact converted content.
    if args.data_files:
        from actor_grounding import annotate, bake_ground
        from mwad.paths import child_ci
        from mwad.masters import master_path
        grounding=annotate(boot/'id1/maps',master_path(args.data_files),jobs=jobs,exclude=frozen)
        (out/'actor-grounding.json').write_text(json.dumps(grounding,indent=2)+'\n', newline='\n')
        (out/'actor-ground-support.json').write_text(json.dumps(bake_ground(boot/'id1/maps',jobs=jobs,exclude=frozen),indent=2)+'\n', newline='\n')
    recorded_stage.check(boot/'id1',out/'bounded-seyda','image map passes (flora, harvest removal, actor grounding)',jobs=jobs)
    return finalize_image(args)


def compile_quakec(args, out, boot, scene):
    """The game code (engine/aga/qc) compiled into id1/progs.dat (out/qc the work folder) and checked; a timed phase
    of the image step (build_profile PHASES)."""
    qc=out/'qc';qc.mkdir()
    for name in ['defs.qc','world.qc']:shutil.copyfile(ROOT/'engine/aga/qc'/name,qc/name)
    if args.hands=='sprites':
        if not (scene/'id1/gfx/hands.aws').is_file():raise ValueError('Bake hand sprites first')
        q=qc/'world.qc';q.write_text(q.read_text().replace('progs/v_nord.mdl','progs/player.mdl'), newline='\n')
    (qc/'progs.src').write_text('../boot/id1/progs.dat\ndefs.qc\nworld.qc\n', newline='\n');run([args.qcc],qc)
    validate_quakec(boot/'id1/progs.dat')


def miniwind_hdf_tag(args):
    """'' for a normal image; a MiniWind image's HDF tag (-MiniWind-PARTIAL-AREA, plus
    -quick-playtest-no-NPC-gallery for --miniwind-scope exterior)."""
    if not getattr(args, 'miniwind', False):
        return ''
    import miniwind
    return miniwind.hdf_tag(getattr(args, 'miniwind_scope', None) or miniwind.DEFAULT_SCOPE,
                            getattr(args, 'miniwind_town', None) or miniwind.TOWN,
                            bool(getattr(args, 'miniwind_debug', False)))


def miniwind_start(town=None):
    """build.json default_start of a MiniWind image (aw_movie.c, aw_scene.c aw_quick_start)."""
    import miniwind
    return {'profile': 'logo-fade-enter-then-quick-start', 'movie': 'intro/amiwind.awv', 'prompt': miniwind.PROMPT,
            'new_game_map': town or miniwind.TOWN,
            'character': 'Hors preset (Nord, Barbarian, The Steed)', 'notice_file': 'id1/' + miniwind.DATA_FILE}


def miniwind_receipt(args, out, boot):
    """build.json build_type of a MiniWind image: what it is, its notice, logo lines and pruning."""
    import miniwind
    prune = json.loads((out / 'miniwind-prune.json').read_text(encoding='utf-8'))
    notice = boot / 'id1' / miniwind.DATA_FILE
    logo = startup_lines(miniwind_options(args), boot / 'id1/gfx/magic16.awf')
    scope = miniwind.check_scope(getattr(args, 'miniwind_scope', None) or miniwind.DEFAULT_SCOPE)
    town = getattr(args, 'miniwind_town', None) or miniwind.TOWN
    debug = bool(getattr(args, 'miniwind_debug', False))
    return {'name': miniwind.NAME, 'scope': scope, 'label': miniwind.label(scope),
            'partial_area': miniwind.partial_area(scope, town), 'town': town,
            'debug_only': debug, 'draw_distance': getattr(args, 'default_draw_distance', None) or DEFAULT_FOG_DISTANCE,
            'notice': [miniwind.notice_title(debug), args.miniwind_features],
            'notice_file': 'id1/' + miniwind.DATA_FILE, 'notice_sha256': digest(notice),
            'marker_file': miniwind.MARKER_FILE, 'description': getattr(args, 'miniwind_description', None),
            'logo_lines': [miniwind.line_text(line) for line in logo],
            'logo_console_font': [text for line in logo if not isinstance(line, str)
                                  for text, font in line if font == miniwind.CONSOLE_FONT],
            'prompt': miniwind.PROMPT,
            'maps_removed': len(prune['maps_removed']),
            'bytes_removed': prune['bytes_removed'], 'maps_kept': len(prune['maps_kept']),
            'interiors_missing': prune['interiors_missing']}


def staged_exterior_map_names(id1, chim_world=None, exterior_terrain=None):
    """Explicit runtime directories identify exterior cells; sky is not a classifier. chim_world: the build's CHIM
    world; the open-world maps its region frames own have no legacy map (docs/BUILD_MANIFEST.md step 2) and are left
    out until their frame maps exist; any other missing map stays listed (and fails the passes)."""
    id1 = Path(id1)
    from town_config import runtime_towns
    towns = runtime_towns()
    names = {name for name in (*(town['name'] for town in towns), 'intro_docks', 'sncourt')
             if (id1 / 'maps' / (name + '.bsp')).is_file()}
    for town in towns:
        directory = id1 / town['regions']
        if directory.is_file():
            # A CHIM town built from the game data has a region table but no region maps.
            names.update(Path(name).stem for name in town_region_map_names(directory, town['prefix'])
                         if (id1 / name).is_file())
    directory = id1 / 'world/regions.awr'
    if directory.is_file():
        raw = directory.read_bytes()
        if len(raw) < 64 or raw[:4] != b'AWR2':
            raise ValueError('Invalid world region directory for hidden-surface pass')
        count = struct.unpack_from('<I', raw, 4)[0]
        if len(raw) != 64 + count * 52:
            raise ValueError('World region count mismatch for hidden-surface pass')
        owned = {}
        if chim_world:
            from chim.frame_map import region_map_names
            owned = region_map_names(id1, chim_world)
        names.update(name for name in (f'vf{index:04d}' for index in range(count))
                     if name not in owned or (id1 / 'maps' / (name + '.bsp')).is_file())
    if exterior_terrain:
        from exterior_plan import omitted_paths
        # These passes precede frame generation. Bind omissions to validated
        # town plans now; the final fingerprint requires actual owner frames.
        planned = set(chim_world_receipt(chim_world)[1]) if chim_world else None
        names.difference_update(Path(name).stem for name in
                                omitted_paths(exterior_terrain, id1, planned_towns=planned))
    return names


def staged_town_interiors(id1):
    """Converted town interiors (config/towns.json town lists) present in the stage, as a room map or, after the
    CHIM rooms install, as a CHIM room map (map_files.map_file)."""
    from map_files import map_file
    from town_config import town_interiors
    return [room['map'] for room in town_interiors() if map_file(Path(id1) / 'maps', room['map']).is_file()]


def presented_places(args):
    """MOURNHOLD-EXTERIOR-CELLS-66: (places, report) of the presented districts this build converts whole
    (tools/presented_exterior.py build_places, from --presented-receipt and --presented-cells); ({}, None) without the
    presented-data stage, so every reader's input is then the same as before."""
    path = getattr(args, 'presented_receipt', None)
    if not path:
        return {}, None
    import presented_exterior
    receipt = json.loads(Path(path).read_text(encoding='utf-8'))
    return presented_exterior.build_places(receipt,
                                           presented_exterior.cells_of_text(getattr(args, 'presented_cells', '') or ''))


def traversal_memory_check(args, out):
    """The image step's first check (tools/chim/traversal_heap.py run): OUT/traversal-memory.json, a ValueError naming
    every frame, room, store edge or door over 32 MB. Nothing without a CHIM world (a MiniWind of legacy maps)."""
    if getattr(args, 'miniwind', False) or not getattr(args, 'chim_world', None):
        return None
    from chim import traversal_heap
    return traversal_heap.run(out, chim_world=args.chim_world, layer_worlds=getattr(args, 'chim_layer_world', None),
                              chim_interiors=getattr(args, 'chim_interiors', None),
                              room_batches=getattr(args, 'chim_room_batches', None),
                              data_files=getattr(args, 'data_files', None))


def effect_link_layers(args):
    """The world folders of the stores of frames this image installs (--chim-layer-world stores of kind 'frames',
    tools/chim/layer_stores.py; --chim-sol-world): tools/effect_links.py writes the hide rows of their placements
    (OUTDOOR-DISABLE-NOT-HIDDEN-68). [] without one."""
    out = []
    values = getattr(args, 'chim_layer_world', None)
    if values:
        from chim.layer_stores import parse, store_kinds
        kinds = store_kinds()
        out += [str(world) for store, world in parse(values) if kinds.get(store) == 'frames']
    if getattr(args, 'chim_sol_world', None):
        out.append(str(args.chim_sol_world))
    return out


def layer_region_frames(args):
    """{(x, y): (frame map, origin)} of the region frames this image installs as stores of their own (the
    expansions' modules, --chim-layer-world: Mournhold's districts as mhNNNN; tools/chim/layer_stores.py
    frame_holders); {} without one, so the door tables are then the ones before."""
    values = getattr(args, 'chim_layer_world', None)
    if not values:
        return {}
    from chim.layer_stores import frame_holders
    return frame_holders(values)


def write_prison_markers(args, id1, out):
    """id1/prison-markers.txt (CRIME-59): every prison marker of the owned master (its place in original units, facing,
    prison and that prison's evidence chest), written whole for every build: the engine teleports by original
    coordinates and refuses a marker whose map the image does not hold. A marker in a presented district this build
    converts is written at its moved place (presented_places). Returns the markers (also OUT/prison-markers.json)."""
    import world_doors
    from mwad.paths import child_ci
    from mwad.masters import master_path
    markers = world_doors.prison_markers(master_path(args.data_files).read_bytes(), presented_places(args)[0])
    (Path(id1)/world_doors.PRISON_MARKERS).write_text(world_doors.prison_markers_text(markers), encoding='cp1252',
                                                      newline='\n')
    (Path(out)/'prison-markers.json').write_text(json.dumps(markers, indent=1, sort_keys=True)+'\n', encoding='utf-8',
                                                 newline='\n')
    print('Prison markers: %d (%d with an evidence chest) (prison-markers.txt)' %
          (len(markers), sum(1 for m in markers if m['chest'])), flush=True)
    return markers


def awb1_rows(path):
    """The row count of an AWB1 barrier table (tools/prepare_character.py barriers), None without the file."""
    path = Path(path)
    if not path.is_file():
        return None
    raw = path.read_bytes()
    return raw[4] | raw[5] << 8 if raw[:4] == b'AWB1' and len(raw) >= 6 else None


def image_room_cells(args, id1):
    """MINIWIND-SOLID-BOX-ROOM-REFUSED-70: {cell casefold} of the rooms this image holds, by the table the image stamps
    its rooms' cells from (tools/cell_numbers.py interior_map_cells: the scene catalogue, the town lists and the repo's
    room list) over the maps staged in ID1 (a MiniWind's after its prune), and every room the room batch stage made
    (--chim-room-batches: room_batches.install puts each room of its record into the image later in this step)."""
    import room_batches
    from cell_numbers import interior_map_cells
    from map_files import map_files, map_stem
    staged = {map_stem(path) for path in map_files(Path(id1) / 'maps')}
    rooms = {cell.casefold() for cell in interior_map_cells(staged).values()}
    stage = getattr(args, 'chim_room_batches', None)
    if stage:
        record = json.loads((Path(stage) / room_batches.RECORD).read_text(encoding='utf-8'))
        rooms.update(row['room'].casefold() for row in record.get('rooms') or ())
    return rooms


def write_world_barriers(args, id1, out):
    """id1/world-barriers.txt (OPENING-BARRIERS-PER-BOX-68, INVISIBLE-WALLS-NOT-BUILT-68): the references of the opening's
    boxes, row for row with intro/barriers.awb and barriers-ship.awb, so a script's Disable reaches each one; and every
    other collision marker of the game masters as a solid box in the original's units, a box in a district this build
    presents at its moved place (tools/world_barriers.py collision_boxes; engine aw_barrier.c). A box in a room this
    image does not hold (image_room_cells: a district a MiniWind does not present) is left out and counted by master and
    room (MINIWIND-SOLID-BOX-ROOM-REFUSED-70); one in a room it holds stops the step. A reference count that is not the
    AWB1 table's stops the step. Also OUT/world-barriers.json."""
    import world_barriers
    from collections import Counter
    boxes, opening, left_out = world_barriers.collision_boxes(args.data_files, presented_places(args)[0],
                                                              image_room_cells(args, id1))
    for name, refs in (('barriers.awb', opening['exterior']), ('barriers-ship.awb', opening['ship'])):
        for where in (Path(id1)/'intro'/name, Path(args.scene)/'id1/intro'/name):
            rows = awb1_rows(where)
            if rows is not None:
                if rows != len(refs):
                    raise SystemExit('world barriers: %s holds %d boxes, the master %d of its references' %
                                     (where, rows, len(refs)))
                break
    (Path(id1)/world_barriers.WORLD_BARRIERS).write_text(world_barriers.world_barriers_text(boxes, opening),
                                                         encoding='ascii', newline='\n')
    counts = world_barriers.left_out_counts(left_out)
    (Path(out)/'world-barriers.json').write_text(json.dumps({'opening': opening, 'boxes': boxes, 'left_out': counts,
                                                             'left_out_boxes': left_out}, indent=1)+'\n',
                                                 encoding='utf-8', newline='\n')
    print('Solid boxes: the opening %d + %d by reference, %d more of the game (%s) (world-barriers.txt)' % (
        len(opening['exterior']), len(opening['ship']), len(boxes),
        ', '.join('%s %d' % (k, v) for k, v in sorted(Counter(b['id'].casefold() for b in boxes).items()))), flush=True)
    if left_out:
        where = '; '.join('%s: %s' % (master, ', '.join('%s %d' % (room, n) for room, n in sorted(rooms.items())))
                          for master, rooms in sorted(counts.items()))
        print('Solid boxes left out: %d in rooms this image does not hold (%s) (world-barriers.json)' % (
            len(left_out), where), flush=True)
    return boxes


def start_quest_sources(args, id1, jobs):
    """DBG-QUEST-STAGES-69: where every quest stage is set (id1/world/quest-sources.awq, tools/quest_sources.py: the
    Journal and SetJournalIndex calls of every dialogue result and script of the selected masters), for dbg quest. A
    spawned worker beside the world UI (it reads only the game data and writes only that file); write_quest_sources
    collects it. None without the game data."""
    if not getattr(args, 'data_files', None):
        return None
    from build_parallel import Background
    import quest_sources
    return Background(quest_sources.write, args.data_files, id1, jobs=jobs)


def write_quest_sources(job, out):
    """The quest source table's report into OUT/quest-sources.json (rows, quests, the calls naming no journal quest of
    the masters, bytes, nothing resident) and one line. Returns the report (None without the job)."""
    if job is None:
        return None
    report = job.result()
    (Path(out)/'quest-sources.json').write_text(json.dumps(report, indent=1, sort_keys=True)+'\n', encoding='utf-8',
                                                newline='\n')
    print('Quest sources: %d rows for %d of %d journal quests, %d bytes on disk, nothing resident (%s)' % (
        report['rows'], report['quests_set'], report['quests'], report['bytes'], report['file']), flush=True)
    return report


def write_ghostfence(args, id1, out):
    """GHOSTFENCE-PARTICLES-NOT-DRAWN-68: the Ghostfence pylons' glow and the blight cloud's plume (id1/world/glow.awg
    and glow.spr, each emitter's plume baked from its own particle system) and the curtain's scrolling layers
    (id1/world/curtain.awc, from the CHIM stores this image is made from), the settings' lines in default-game.cfg and
    OUT/ghostfence-effects.json (tools/ghostfence_effects.py; engine aw_atmos.c, aw_curtain.c). Returns the receipt."""
    import ghostfence_effects
    return ghostfence_effects.write(args, id1, out)


def write_effects(args, id1, out):
    """The effect kinds (EFFECT-ACTIVATORS-DRAWN-72): ID1/world/efx.dat and efx.spr, one design a kind from the kind's own
    model's particle system, and OUT/effect-kinds.json (tools/effect_kinds.py; engine aw_efx.h). Returns the receipt."""
    import effect_kinds
    return effect_kinds.write(args, id1, out)


def write_oil_setting(id1):
    """OIL-POOL-SURFACE-LOOK-72: aw_oil 1 at the end of id1/default-game.cfg (tools/oil_surface.py write_setting; engine
    aw_oil.c), with the image step's other settings, before the boot configs are checked. Returns the line."""
    import oil_surface
    return oil_surface.write_setting(id1)


def write_oil(args, id1, out):
    """OIL-POOL-SURFACE-LOOK-72: Sotha Sil's hot oil pools' drifting layers (id1/world/oil.awo, tools/oil_surface.py;
    engine aw_oil.c), with the checksums of the oil rooms' "*lava" textures as the installed room maps hold them (after
    the palette overlay), and OUT/oil-surface.json. Returns the receipt."""
    import oil_surface
    return oil_surface.write(args, id1, out)


def write_opening_item_sweep(args, id1, out):
    """CENSUS-SHELF-PLATE-BAKED-67: the item sweep of the opening's two compiled rooms (tools/room_item_census.py):
    every placed reference of the original cell by category against the room map's entities and the placed item list,
    into OUT/opening-item-sweep.json and .md. A takeable item that could be neither aimed at nor taken, or a container
    that could not be opened, stops the image here, naming it. An image without those maps (a MiniWind) lists them
    as absent. Returns the receipt (None without the game data)."""
    if not getattr(args, 'data_files', None):
        return None
    from cell_numbers import load_table, room_numbers
    from mwad.masters import master_path
    from mwad.paths import resolve_data_files
    from room_item_census import opening_sweep
    # OPENING-SWEEP-BEFORE-STAMP-69: the maps get their room numbers later in this step (stamp_staged_cells); the
    # sweep reads the placed list under the same table's numbers
    sweep = opening_sweep(master_path(args.data_files), id1,
                          numbers=room_numbers(load_table(resolve_data_files(Path(args.data_files)))[0]))
    (out / 'opening-item-sweep.md').write_text(''.join(r.pop('md') for r in sweep['rooms'].values()) or
                                               'No opening room in this image.\n', encoding='utf-8', newline='\n')
    (out / 'opening-item-sweep.json').write_text(json.dumps(sweep, indent=1) + '\n', encoding='utf-8', newline='\n')
    for cell, result in sweep['rooms'].items():
        counts = {k: sum(c[k] for c in result['categories'].values()) for k in ('placed', 'entity', 'placed list')}
        print('Opening item sweep: %s: %d placed, %d entities, %d on the placed list, %d problem(s)' % (
            cell, counts['placed'], counts['entity'], counts['placed list'], len(result['problems'])), flush=True)
    if sweep['problems']:
        raise ValueError('Opening item sweep: %d takeable item(s) or container(s) cannot be used: %s' % (
            len(sweep['problems']), '; '.join(sweep['problems'][:6])))
    return sweep


def write_world_doors(args, id1, out, chim_frames):
    """The world door table (tools/world_doors.py, v0.0.50 The Doors): every load door and teleport marker of the
    master resolved by one holder rule (town frame box, else the CHIM region frame of the cell, else the room), written
    into id1's door banks (a missing door's row added, a "-" row filled) and to OUT/world-doors.json. Raises when a door
    or marker does not resolve: every entrance of the game and every way back out must be linked
    (CHIM-REGION-DOORS-NO-ROOMS-48). Returns the receipt."""
    import room_batches
    import world_doors
    from map_files import map_file
    from mwad.interior import original_doors
    from mwad.paths import child_ci
    from mwad.masters import master_path
    from town_config import load_registry
    from town_interiors import door_mesh_bounds, room_offsets
    id1 = Path(id1)
    maps = id1 / 'maps'
    registered = {row['id'] for row in load_registry()['towns']}
    towns = world_doors.town_holders([a for a in chim_frames['areas'] if a in registered])
    regions = room_batches.region_frames(chim_region_table(args.chim_world), (chim_frames or {}).get('region_maps'))
    # the frames of the expansions' own worlds (Mournhold's districts, a store of their own): holders like the base
    # world's region frames, so a district's doors are linked both ways
    layer_frames = layer_region_frames(args)
    regions.update(layer_frames)
    rooms = {cell: name for cell, name in room_batches.listed_maps().items() if name and map_file(maps, name).is_file()}
    held_back = {}
    if getattr(args, 'chim_room_batches', None):
        record = json.loads((Path(args.chim_room_batches) / room_batches.RECORD).read_text(encoding='utf-8'))
        rooms.update({r['room'].casefold(): r['map'] for r in record['rooms'] if map_file(maps, r['map']).is_file()})
        # the rooms the batch stage records as not made: their doors are held back, named, not unresolved
        held_back = {cell: why for cell, why in world_doors.held_back_places(record).items() if cell not in rooms}
    master_raw = master_path(args.data_files).read_bytes()
    # MOURNHOLD-EXTERIOR-CELLS-66: the doors as the presented world has them (tools/presented_exterior.py present_doors:
    # a door in a district this build converts is an exterior door at its moved place, a door into one leads outdoors
    # to its moved arrival); without the presented-data stage the same doors as before
    import presented_exterior
    places, presented = presented_places(args)
    doors = presented_exterior.present_doors(places, original_doors(master_raw))
    # dbg tp's list box: one "(interior)" row for every room this image holds (tools/tp_places_lut.py,
    # TP-MENU-INTERIORS-63); it opens the room through dbg tp <map>, at its door's arrival
    from tp_places_lut import image_rooms as tp_places_rooms
    tp_places_rooms(id1, rooms, master_raw, out)
    # the path grids of the exterior cells and of the rooms this image holds (tools/path_grid_lut.py, DBG-PATHFIND-73):
    # the route of dbg goto ... path and dbg interact ... path, read only while such a run plans it
    from path_grid_lut import image_step as path_grid_step
    path_grid_step(id1, rooms, master_raw, room_offsets(), out)
    # the validated stretches a stalled waypoint walk's recovery reads (tools/route_stretch_lut.py,
    # GOTO-VALIDATED-ROUTE-RECOVERY-77): id1/route-stretches.lut from the repository's digest of the walked legs
    from route_stretch_lut import image_step as route_stretch_step
    route_stretch_step(id1, out)
    # and the roads between them, which a debug walk plans over (tools/route_road_lut.py,
    # WALK-STUCK-NEAREST-ROAD-77): made from that table's bytes, checked against them here
    from route_road_lut import image_step as route_road_step
    route_road_step(id1, out)
    # and one outdoor row for every district this build presents outdoors (Mournhold's), at its console name's arrival
    # (else a door's into it), from the build's own presentation (DBG-TP-ALL-NAMED-PLACES-68); none without that stage
    import expansion_arrivals
    from tp_places_lut import image_presented as tp_places_presented
    tp_places_presented(id1, places, presented, doors, out, expansion_arrivals.load())
    # the exterior cells the build plans (exterior_plan.planned_cells): a door in a cell only an expansion adds is
    # held back, named (EXPANSION-DOORS-HELD-BACK-66)
    from exterior_plan import planned_cells
    planned = planned_cells(getattr(args, 'exterior_terrain', None))
    if planned is not None and layer_frames:
        planned = planned | set(layer_frames)        # a module's own cells are planned by the module, not the checklist
    rows = world_doors.table(doors, rooms, towns, regions, room_offsets(), planned, held_back)
    wanted = {row['reference'] for row in rows if row['kind'] == 'door' and 'source' in row and 'target' in row}
    bounds = door_mesh_bounds(args.data_files, [d for d in doors if d['number'] in wanted])
    # DISTRICT-GATE-ON-CELL-BORDER-67: a district door next to an inner border of its block is also a row of the
    # neighbouring frame's bank (the use key reads the bank of the frame the player stands in); none without a module
    copies = world_doors.border_copies(rows, bounds, layer_frames)
    applied = world_doors.apply(id1, rows + copies, bounds)
    problems = world_doors.unresolved_problems(rows)
    # the named places of dbg tp (teleport-names.txt) lead into rooms of this image too, and a being place
    # (DBG-TP-LORDVIVEC-69: dbg tp lordvivec) to exactly one being row of this image's teleport list, the table
    # tp_places_rooms wrote above
    # the literal file name: a path built from a variable reads as the whole config/ folder to the stage keys
    # (BUILD-SURVEY-KEY-CONFIG-35), and every stage would key the option history
    from tp_places_lut import NAME as TP_PLACES_NAME, being_ids
    beings = being_ids((id1/TP_PLACES_NAME).read_bytes()) if (id1/TP_PLACES_NAME).is_file() else None
    problems += world_doors.teleport_name_problems(
        world_doors.teleport_names((ROOT/'config'/'teleport-names.txt').read_bytes()), rooms, beings)
    # dbg tp's arrivals in the expansions (tools/expansion_arrivals.py, DBG-TP-EXPANSION-ARRIVALS-66): the image's
    # teleport-names.txt gains a row per name of config/expansion-arrivals.json, a working destination when this build
    # selected the expansion and this image holds the place, else a row whose label says why (nothing moves)
    import expansion_arrivals
    from mwad.masters import selected_masters
    arrivals = expansion_arrivals.rows(presented_exterior.present_arrivals(places, expansion_arrivals.load()),
                                       selected_masters(), rooms,
                                       lambda point: world_doors.holder(point, towns, regions) is not None,
                                       room_offsets())
    (id1/'teleport-names.txt').write_bytes(
        expansion_arrivals.text((ROOT/'config'/'teleport-names.txt').read_bytes(), arrivals))
    receipt = {'format': world_doors.FORMAT, 'towns': [t[0] for t in towns], 'region_frames': len(regions),
               'rooms': len(rooms), 'summary': world_doors.summary(rows), 'added': applied['added'],
               'filled': applied['filled'], 'banks_changed': applied['banks_changed'], 'unresolved': problems,
               'rows': rows, 'arrivals': expansion_arrivals.summary(arrivals)}
    held = [row for row in rows if 'held_back' in row]
    if held:
        # only with held-back places (the expansions), so a base game receipt does not move
        receipt['held_back'] = len(held)
    if copies:
        # only with a module's frames, so a base game receipt does not move
        receipt['border_copies'] = [{'reference': c['reference'], 'from': c['border_copy_of'], 'to': c['source']}
                                    for c in copies]
        print('World doors: %d district doors next to an inner cell border also written into the neighbouring '
              "frame's bank (%s)" % (len(copies), ', '.join('%d %s>%s' % (c['reference'], c['border_copy_of'],
                                                                          c['source']) for c in copies)), flush=True)
    (Path(out)/'world-doors.json').write_text(json.dumps(receipt, indent=1, sort_keys=True)+'\n', encoding='utf-8',
                                              newline='\n')
    print('World doors: %d doors and markers, %d rows added to the door banks, %d filled, %d unresolved '
          '(world-doors.json)' % (len(rows), applied['added'], applied['filled'], len(problems)), flush=True)
    if held:
        outdoors = sum('does not plan' in row['held_back'] for row in held)
        print('World doors: %d doors and markers held back (world-doors.json held_back rows): %d in exterior cells '
              'this build does not plan, %d at rooms the room batch stage did not make' % (
                  len(held), outdoors, len(held) - outdoors), flush=True)
    if presented is not None:
        # MOURNHOLD-EXTERIOR-CELLS-66: which districts this build presents and converts whole, and their doors and
        # markers linked or still held back (only with the presented-data stage, so another receipt does not move)
        built = {name.casefold() for name in presented['built']}
        every = built | {name.casefold() for name in presented['held']}

        def touches(row, names):
            return (row['source_cell'] or '').casefold() in names or (row['destination_cell'] or '').casefold() in names
        released = sum(1 for row in rows if touches(row, built) and 'held_back' not in row and 'problem' not in row)
        still = sum(1 for row in rows if touches(row, every) and 'held_back' in row)
        receipt['presented'] = dict(presented, released=released, still_held=still)
        (Path(out)/'world-doors.json').write_text(json.dumps(receipt, indent=1, sort_keys=True)+'\n', encoding='utf-8',
                                                  newline='\n')
        print('Presented districts: %d built (%s), %d held back, their whole block not converted (%s); %d doors and '
              'markers into or out of them linked, %d still held back (world-doors.json presented)' % (
                  len(presented['built']), ', '.join(presented['built']) or 'none', len(presented['held']),
                  ', '.join(presented['held']) or 'none', released, still), flush=True)
    states = receipt['arrivals']['states']
    print('dbg tp expansion arrivals: %d names, %d present, %d need their expansion, %d not held by this image '
          '(teleport-names.txt, world-doors.json arrivals)' % (len(arrivals), states.get('present', 0),
                                                              states.get('needs the expansion', 0),
                                                              states.get('not held', 0)), flush=True)
    # the travel services by the same holder rule (TRAVEL-SERVICES-CHIM-51, tools/prepare_travel.py): id1/travel.txt
    import prepare_travel
    travel = prepare_travel.write(id1, args.data_files, rooms, towns, regions, room_offsets())
    (Path(out)/'travel.json').write_text(json.dumps(travel, indent=1, sort_keys=True)+'\n', encoding='utf-8', newline='\n')
    print('Travel services: %d destinations of %d providers offered, %d left out (travel.json)'
          % (travel['destinations'], travel['providers_offered'], len(travel['left_out'])), flush=True)
    # Divine and Almsivi Intervention (DIVINE-ALMSIVI-INTERVENTION-74, tools/intervention_markers.py): the masters'
    # shrine and temple markers, where each lands in this image by the same holder rule, the districts this image
    # presents, and the marker the original's door search reaches from every interior cell number
    # (id1/intervention-markers.txt, OUT/intervention-markers.json)
    import intervention_markers
    intervention_markers.image_step(id1, out, master_raw, args.data_files, rooms, places,
                                    lambda point: world_doors.holder(point, towns, regions) is not None,
                                    room_offsets())
    if problems:
        raise ValueError('World doors: %d door(s) or marker(s) do not resolve (every entrance and every way out must be '
                         'linked, CHIM-REGION-DOORS-NO-ROOMS-48):\n  ' % len(problems) + '\n  '.join(problems[:40]))
    return receipt


def write_door_check(args, id1, out):
    """The door check of the image (DOOR-ENTRANCE-AUDIT-51): the door audit (tools/door_audit.py: door, then
    entrance, then interior, and the way back, as the image holds them, with the original's locks) and the door engine
    check (tools/door_engine_check.py: the engine's own door code, compiled for the host, over this id1: every
    exterior entrance after a walk over a frame border into its frame, its prompt, its use and a script's Activate
    into the room, and the way back out; for region-frame doors also the wall between the player and the door in the
    CHIM world's own collision). Writes OUT/door-audit.{json,md}, OUT/door-checklist.csv and
    OUT/door-engine-check.{json,md} (private: from your game data). Raises when a whole-world image uses fewer
    entrances than config/door-check-baseline.json: the usable count only goes up from build to build. Returns the
    receipt."""
    import door_audit
    import door_engine_check
    from mwad.interior import original_doors
    from mwad.paths import child_ci
    from mwad.masters import master_path
    jobs = resolve_jobs(getattr(args, 'jobs', None))
    id1, out = Path(id1), Path(out)
    engine_src = ROOT/'engine'/'aga'/'src'
    # the doors as the world door table read them (a presented district's doors at their moved places)
    import presented_exterior
    doors = presented_exterior.present_doors(presented_places(args)[0],
                                             original_doors(master_path(args.data_files).read_bytes()))
    world_rows = json.loads((out/'world-doors.json').read_text(encoding='utf-8'))['rows']
    # the doors the world door table holds back (places this build does not hold: write_world_doors,
    # EXPANSION-DOORS-HELD-BACK-66) are not entrances of this image
    held_back = {row['reference'] for row in world_rows if 'held_back' in row}
    if held_back:
        doors = [d for d in doors if d['number'] not in held_back]
        print('Door check: %d held-back doors and markers left out (world-doors.json)' % len(held_back), flush=True)
    stores = [p for p in (getattr(args, 'chim_interiors', None),) if p]
    # the stores of frames this image installs beside the base world (Solstheim's, Mournhold's districts): their
    # frames hold doors like any region frame, so the audit reads their source frames and the engine check walks
    # their rows files and traces their own collision (DOOR-CHECK-MODULE-FRAME-MAPS-67)
    layers = list(getattr(args, 'chim_layer_world', None) or [])
    image = door_audit.Image(id1, engine_src, args.chim_world, jobs, stores, door_audit.layer_frame_worlds(layers))
    audit = door_audit.audit(doors, world_rows, image, door_audit.regions_by_cell(args.data_files, jobs))
    door_audit.write_outputs(audit, out)
    # the literal file name: a path built from a variable reads as the whole config/ folder to the stage keys
    baseline = ROOT/'config'/'door-check-baseline.json'
    known = ROOT/'config'/'door-check-known.json'
    # the stages of the placements a script switches (tools/script_stages.py): a door no player reaches is traced
    # again without the ones its script never shows with it (a colony's earlier stages, a quest's plug in front of
    # an entrance; DOOR-USE-COLLISION-EXPANSIONS-68)
    import script_stages
    stages = script_stages.read(args.data_files)
    report, problem = door_engine_check.run(id1=id1, engine_src=engine_src, audit_rows=audit['rows'], out=out,
                                            baseline=baseline if baseline.is_file() else None, jobs=jobs,
                                            chim_world=args.chim_world, known=known if known.is_file() else None,
                                            layers=layers, stages=stages)
    a, c = audit['counts'], report['counts']
    print('Door check: %d exterior entrances; the audit: %d usable on arrival, %d locked, %d with a problem; the '
          'engine after walking in: %d usable, %d both ways, %d with the wall traced (door-audit.md, '
          'door-engine-check.md)' % (a['doors'], a['usable_on_arrival'], a['locked'], a['with_problems'],
                                     c['usable_after_crossing'], c['both_ways'], c['reachable']), flush=True)
    if problem:
        raise ValueError('Door check: ' + problem)
    return {'audit': a, 'engine': c}


def write_room_batch_links(args, id1, out, chim_frames):
    """The door links of the batch rooms (tools/room_batches.py link_banks) into id1's door banks; the receipt goes to
    OUT/room-batch-links.json. Returns it."""
    import room_batches
    from map_files import map_file, town_map_present
    from mwad.interior import original_doors
    from mwad.paths import child_ci
    from mwad.masters import master_path
    from town_interiors import frame_towns, room_offsets
    id1 = Path(id1)
    maps = id1 / 'maps'
    record = json.loads((Path(args.chim_room_batches) / room_batches.RECORD).read_text(encoding='utf-8'))
    batch = {r['room'].casefold(): r['map'] for r in record['rooms'] if map_file(maps, r['map']).is_file()}
    present = {cell: name for cell, name in room_batches.listed_maps().items()
               if name and map_file(maps, name).is_file()}
    present.update(batch)
    towns = [t for t in frame_towns(prefer=chim_native_towns(args)) if town_map_present(maps, t[0])]
    regions = room_batches.region_frames(chim_region_table(args.chim_world), (chim_frames or {}).get('region_maps'))
    regions.update(layer_region_frames(args))        # the expansions' own worlds' frames (Mournhold's districts)
    listed = {r['room'].casefold() for r in room_batches.rows(room_batches.load())}
    # MOURNHOLD-EXTERIOR-CELLS-66: a batch room's door into a district this build presents and converts leads outdoors
    # to its moved arrival (tools/presented_exterior.py present_doors), linked through that block's region frame
    import presented_exterior
    doors = presented_exterior.present_doors(presented_places(args)[0],
                                             original_doors(master_path(args.data_files).read_bytes()))
    receipt = room_batches.link_banks(id1, batch, present, doors, {'towns': towns, 'regions': regions}, room_offsets(),
                                      listed)
    receipt.update(rooms=len(batch), town_frames=[t[0] for t in towns], region_frames=len(regions))
    (Path(out)/'room-batch-links.json').write_text(json.dumps(receipt, indent=1, sort_keys=True)+'\n',
                                                   encoding='utf-8', newline='\n')
    print('Room batches: door links %s; %d rows left unlinked (room-batch-links.json)'
          % (', '.join('%s %d' % kv for kv in receipt['linked'].items()), receipt['unlinked_count']), flush=True)
    return receipt


def staged_interior_map_names(id1, room_batches=None):
    """Only explicit authored scene catalogue interior classifications apply, plus the town lists' rooms and the batch
    rooms the image holds (room_batches: the --chim-room-batches stage folder; tools/room_batches.py)."""
    from area_config import SCENES
    from room_batches import staged_rooms
    id1 = Path(id1)
    return {scene["map"] for scene in SCENES if scene.get("interior") is True
            and (id1 / "maps" / (scene["map"] + ".bsp")).is_file()} | set(staged_town_interiors(id1)) \
        | set(staged_rooms(id1, room_batches))


def require_complete_media_outputs(media_coverage):
    """Fail image creation when an available original has no validated output.

    Missing original sources remain separate coverage warnings; they are not
    treated as failed conversions.
    """
    categories = media_coverage.get('categories') if isinstance(media_coverage, dict) else None
    if not isinstance(categories, dict):
        raise ValueError('Media coverage report is missing category counts')
    expected_categories = ('videos', 'music', 'voices', 'effects')
    missing = {}
    for category in expected_categories:
        counts = categories.get(category)
        if not isinstance(counts, dict):
            raise ValueError('Media coverage report is missing counts for ' + category)
        count = counts.get('missing_output')
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            raise ValueError('Media coverage report has an invalid missing_output count for ' + category)
        if count:
            missing[category] = count
    if missing:
        details = ', '.join(f'{category}={count}' for category, count in missing.items())
        raise ValueError(
            'Available original media lacks validated converted output: ' + details +
            '. Missing original sources are warnings and are tracked separately; '
            'see media-coverage.json for the retained coverage counts.'
        )
    if media_coverage.get('status') != 'complete':
        raise ValueError('Media coverage status is not complete; see media-coverage.json')
    return True

# The special scenes prepare_seyda_regions.convert writes after the regions (its `specials`).
SEYDA_SPECIAL_MAPS = ('intro_docks', 'sncourt')

def seyda_pending(args, scene):
    """The Seyda Neen files the image step writes itself before its CHIM frame maps, read only:
    {id1-relative file: the region names a table lists, or None}, or None when it writes none (MiniWind) or its inputs are not
    there (then the preflight reports them missing). Converted (the default): the region conversion's
    plan, from the scene's complete seyda.bsp and seyda.map; --seyda-recorded DIR: the pinned recorded
    set, after the same pin check the install makes (BUILD-SEYDA-CONVERTED-NOT-STAGED-35)."""
    if getattr(args, 'miniwind', False):
        return None
    if 'seyda' in chim_native_towns(args):
        return None   # CHIM-native: the image step writes no Seyda Neen map (chim-town-seyda gives the region table)
    recorded = getattr(args, 'seyda_recorded', None)
    if recorded is not None:
        # The same pin check install() makes (tools/recorded_stage.py), then its shipped set.
        import recorded_stage
        from chim.frame_map import region_table
        _, files, aliases = recorded_stage.check_source(recorded)
        plan = {}
        for name, source in recorded_stage.shipped(files, aliases).items():
            plan[name] = (tuple(n for n, _ in region_table(Path(recorded)/'id1'/source)[1])
                          if name.endswith('-regions.txt') else None)
        return plan
    if scene is None or not all((Path(scene)/name).is_file() for name in ('seyda.bsp', 'seyda.map')):
        return None
    # convert() (tools/prepare_seyda_regions.py): one map per layout region, the special scenes, the
    # fallback seyda.bsp, and the region table listing the regions in layout order.
    import prepare_seyda_regions as seyda_regions
    names = tuple(entry['name'] for entry in seyda_regions.regions())
    plan = {'seyda-regions.txt': names}
    for name in names + SEYDA_SPECIAL_MAPS + ('seyda',):
        plan['maps/'+name+'.bsp'] = None
    return plan

def payload_preflight(args, out, excluded, jobs, pending=None):
    """The image step's read-only payload checks over the staged payload, before it writes anything
    (tools/payload_preflight.py; CHIM-HARVEST-SPECIALS-33 stopped three image runs at their end).
    pending: files the image step still writes before its frame maps (seyda_pending); finalize_image
    passes none, so the written files are checked there."""
    import payload_preflight as preflight
    return preflight.run(out, chim_world=getattr(args, 'chim_world', None), pending=pending,
                         music=None if 'music' in excluded else getattr(args, 'music', None), jobs=jobs,
                         harvest=getattr(args, 'harvest', None), data_files=getattr(args, 'data_files', None),
                         report_path=None if getattr(args, 'payload_preflight_only', False) else out/'payload-preflight.json',
                         chim_towns=chim_native_towns(args), chim_town_dirs=getattr(args, 'chim_town', None) or (),
                         exterior_terrain=getattr(args, 'exterior_terrain', None) or getattr(args, 'world_terrain', None),
                         layout=disk_layout_settings(args), media=getattr(args, 'media', None),
                         media_catalogue=getattr(args, 'media_catalogue', False),
                         # the actor library finalize_image installs after the plan (only with the actor table on)
                         # is counted in it (IMAGE-LAYOUT-PLAN-ACTOR-LIBRARY-48)
                         actor_library=installed_actor_library(args),
                         # the room batches and the CHIM rooms install the image step adds after a preflight
                         # (IMAGE-BOOT-PAYLOAD-OVER-2GIB-48)
                         room_batches=getattr(args, 'chim_room_batches', None),
                         chim_interiors=getattr(args, 'chim_interiors', None),
                         # the expansions' stores the image step installs after its preflights (the layers' and the
                         # build modules': Solstheim, Mournhold; IMAGE-BOOT-PAYLOAD-OVER-2GIB-48)
                         layer_worlds=getattr(args, 'chim_layer_world', None),
                         # the layout plan the image step follows (tools/layout_plan.py): written by every run of the
                         # preflight on a real image run, so finalize_image follows the latest one
                         layout_plan_path=None if getattr(args, 'payload_preflight_only', False) else out/'layout-plan.json')

def installed_actor_library(args):
    """The actor library stage finalize_image installs into id1 (--actor-library with --chim-actor-table on or
    --chim-region-actors on), or None: the payload preflight counts its files in the layout plan."""
    if (getattr(args, 'chim_actor_table', 'off') == 'on' or region_actors_on(args)) and \
            getattr(args, 'actor_library', None):
        return args.actor_library
    return None


def write_actor_table(args, out, boot, library, actor_tables):
    """The actor table (--chim-actor-table on, tools/chim/actors.py, CHIM-EXTERIOR-ACTORS-MISSING-46): every exterior
    NPC and creature reference in one table beside the frame maps, for the type 1 window; its report in OUT."""
    from chim.actors import FILE_NAME, write_table
    from mwad.paths import child_ci
    from mwad.masters import master_path
    actor_table = write_table(boot/'id1/maps'/FILE_NAME, master_path(args.data_files), boot/'id1/maps',
                              Path(args.chim_world)/'chim' if getattr(args, 'chim_world', None) else None, library,
                              tables=actor_tables.result())
    (out/'chim-actor-table.json').write_text(json.dumps(actor_table, indent=1, sort_keys=True)+'\n', encoding='utf-8',
                                             newline='\n')
    print('Image: actor table: %d records (%d with a model), %d bases, %d bytes' % (
        actor_table['records'], actor_table['spawnable_records'], actor_table['bases'], actor_table['bytes']),
        flush=True)
    return actor_table


def region_actors_on(args):
    """True with --chim-region-actors on (EXPERIMENTAL, tools/chim/region_actors.py) and a CHIM world."""
    return getattr(args, 'chim_region_actors', 'off') == 'on' and bool(getattr(args, 'chim_world', None))


def region_actor_inputs(args, census, town_rows, special_rows, heap_mb):
    """The region frames' actor inputs (chim.frame_map.build_regions actors=) with --chim-region-actors on, else
    None: the census of the master's exterior actors (CENSUS: a Background of chim.region_actors.census_file), the
    actor library's base texts and models, the references the town frames place, the actors the start scripts hold
    out (--start-disabled original) and the unit cache."""
    if not region_actors_on(args):
        return None
    if not getattr(args, 'actor_library', None):
        raise ValueError('--chim-region-actors on needs the actor library stage (--actor-library)')
    from chim import region_actors
    import start_disabled
    refs = census.result()
    town_refs = {int(float(e['aw_ref'])) for rows in list((town_rows or {}).values()) + list((special_rows or {}).values())
                 for e in rows if e.get('classname') in ('aw_npc', 'aw_corpse') and e.get('aw_ref')}
    held = {}
    if start_disabled.mode() == 'original':
        _, rows = start_disabled.held([r for r in refs if r['type'] != 'LEVC'], start_disabled.table_for(args.data_files))
        held = {r['reference']: r['reason'] for r in rows}
    return {'refs': region_actors.by_cell(refs), 'texts': region_actors.library_texts(args.actor_library),
            'library_id1': Path(args.actor_library) / 'id1', 'town_refs': town_refs, 'held': held,
            'cache': region_actors.cache(), 'heap_mb': heap_mb}


def layer_actor_inputs(args, heap_mb):
    """A call (store, world folder) -> the actor inputs of an expansion store's frames, or None, for
    chim.layer_stores.install; None itself without --chim-region-actors on or without the actor library stage.
    The same inputs as region_actor_inputs gives the open world's frames, read from the store's OWN presented master
    (the data stage beside its world folder: there a district's cells are exterior cells and its people's positions
    are the moved ones), so a district's people stand in its frame maps (DISTRICT-PEOPLE-NOT-PLACED-67). No town
    frame places a district's people. A store whose data stage wrote no master gets None (its maps stay as they
    were)."""
    if not region_actors_on(args) or not getattr(args, 'actor_library', None):
        return None

    def inputs(store, world):
        from chim import region_actors
        from chim.sol_test import presented_master
        import start_disabled
        master = presented_master(world, store)
        if master is None:
            return None
        refs = region_actors.census_file(master)
        held = {}
        if start_disabled.mode() == 'original':
            _, rows = start_disabled.held([r for r in refs if r['type'] != 'LEVC'],
                                          start_disabled.table_for(args.data_files))
            held = {r['reference']: r['reason'] for r in rows}
        return {'refs': region_actors.by_cell(refs), 'texts': region_actors.library_texts(args.actor_library),
                'library_id1': Path(args.actor_library) / 'id1', 'town_refs': set(), 'held': held,
                'cache': region_actors.cache(), 'heap_mb': heap_mb}
    return inputs


def disk_layout_settings(args):
    """The disk layout settings of the image (tools/layout_plan.py): --disk-layout, --partition-headroom-mib and
    --boot-partition-headroom-mib over the build config over config/build-defaults.json."""
    import layout_plan
    result = layout_plan.resolve(getattr(args, 'disk_layout', None), getattr(args, 'partition_headroom_mib', None),
                                 getattr(args, 'boot_partition_headroom_mib', None),
                                 getattr(args, 'build_config', None))
    for kind in ('model', 'sound', 'area'):
        step = getattr(args, kind + '_blocks', None)
        if step is not None:
            result[kind + '_step'] = step
    if getattr(args, 'chim_single_volume', False):
        from chim.single_volume import settings
        return settings(args, result)
    return result


def legacy_layout_findings(receipts, settings):
    """The legacy layout's partitions the compact layout's headroom gate would refuse, as findings (printed, recorded;
    the legacy layout is kept for A/B and is not gated by them)."""
    import layout_plan
    found = []
    for r in receipts:
        want = settings['headroom_mib'] * layout_plan.MIB
        if r['bytes'] > layout_plan.SMALL_PARTITION and r['free_bytes'] > want + r['bytes'] // 2:
            found.append('%s mostly empty: %d of %d bytes free (payload %d bytes)'
                         % (r['partition'], r['free_bytes'], r['bytes'], r['payload_bytes']))
    for line in found:
        print('Disk layout (legacy) finding: ' + line, flush=True)
    return found


def compact_layout(args, boot, out, part, omitted_maps, chim_frames, settings, jobs, drive_name, shrink=None,
                   disk_root=None, boot_world_files=None):
    """The compact disk layout (tools/layout_plan.py): plan the staged payload, require that it follows the plan the
    payload preflight wrote (OUT/layout-plan.json: same partitions and maps, every payload within its headroom),
    gate the planned drives, then write every partition at once (world_volumes.write_layout). Returns (world
    volume entries, the CHIM world record, drive plans, the boot check, the boot files as written, the layout
    record for build.json). SHRINK: {partition: bytes} the image step removed after the payload preflight planned
    (tools/payload_share.py); the plan is followed with those bytes added back."""
    import disk_folders
    import layout_plan
    from world_volumes import plan_drives, region_map_paths, write_layout
    id1 = boot/'id1'
    # the files of the crowded folders go into subfolders on the boot partition (FILE-LOOKUPS-FEWER-SHORTER-79): the list
    # the engine reads, staged before the plan counts the payload
    print('Disk folders: %s' % (', '.join(disk_folders.write_list(boot)) or 'none split'), flush=True)
    maps = region_map_paths(id1, omitted_maps) or []
    map_set = set(maps)
    boot_rows = {p.relative_to(boot).as_posix(): p.stat().st_size for p in boot.rglob('*')
                 if p.is_file() and p not in map_set}
    chim_root = disk_root or (Path(args.chim_world)/'chim' if getattr(args, 'chim_world', None) else None)
    planned_path = out/'layout-plan.json'
    planned = json.loads(planned_path.read_text(encoding='utf-8')) if planned_path.is_file() else None
    map_rows = [(p.relative_to(boot).as_posix(), p.stat().st_size) for p in maps]
    chim_rows = layout_plan.walk(chim_root) if chim_root else None
    single = settings.get('single_volume')
    if single:
        from chim import single_volume
        if boot_world_files is None or chim_frames is None:
            raise ValueError('DH0 requires CHIM frame metadata and a readback manifest')
        chim_rows = list(chim_rows or ())
        plan = single_volume.plan(boot_rows, map_rows, chim_rows, settings, planned, shrink)
        source = planned_path.name if planned is not None else 'image step'
    elif planned is not None:
        # the boot units the preflight's plan moved to world volumes go where it put them (follow); a payload that
        # changed after the plan, also one DH0 can no longer hold with only the planned units moved, is planned ONCE,
        # fresh, from the staging folder as it is now (no follow), so the layout is minimal for what is actually
        # staged (rc1-try5 followed the 3-partition plan after payload sharing had made 2 enough, and require_minimal
        # refused it; v0.0.68-dev3 stopped on following a plan that moved nothing: IMAGE-BOOT-PAYLOAD-OVER-2GIB-48)
        plan, grown = layout_plan.plan_following(boot_rows, map_rows, chim_rows, settings['headroom_mib'],
                                                 settings['boot_headroom_mib'], planned, shrink=shrink)
        if grown is None:
            print('Layout plan followed: the staged payload matches %s (%d partitions, every payload within its '
                  'headroom)' % (planned_path.name, len(plan['partitions'])), flush=True)
            source = planned_path.name
        else:
            print('WARNING: the staged payload changed by %+d bytes after the payload preflight planned it (%s); '
                  'planned again from the staging folder: %d partitions' % (grown[0], grown[1], len(plan['partitions'])),
                  flush=True)
            source = 'image step (planned again from the staged files: the payload changed after %s)' % planned_path.name
    else:
        plan = layout_plan.plan_compact(boot_rows, map_rows, chim_rows, settings['headroom_mib'],
                                        settings['boot_headroom_mib'])
        print('Layout plan: no plan from the payload preflight in this run; planned now from the staged payload',
              flush=True)
        source = 'image step'
    layout_plan.require_minimal(plan)
    for line in layout_plan.lines(plan):
        print(line, flush=True)
    (out/'layout-plan-image.json').write_text(json.dumps(plan, indent=1)+'\n', encoding='utf-8', newline='\n')
    check_payload_names(boot)
    # The disk-layout gate on the PLAN, before any partition or drive is written (BUILD-WORLD-PARTITION-MOUNT-33):
    # partitions below 2 GiB and starting below 2 GiB, files well under 2 GiB, drives below 4 GiB.
    placed = layout_plan.assign(plan, maps)
    rows = {row['partition']: row for row in plan['partitions']}
    # the boot units the plan moved to world volumes (layout_plan.movable_unit): on their volume, not on DH0
    units = layout_plan.assign_units(plan, sorted(boot_rows))
    unit_paths = {rel for pairs in units.values() for _, rel in pairs}
    dh0_files = [dict(path=k, bytes=v) for k, v in sorted(boot_rows.items())
                 if k != layout_plan.VOLUMES_FILE and k not in unit_paths]
    dh0_files += [dict(path=p.relative_to(boot).as_posix(), bytes=p.stat().st_size) for p in placed['DH0']]
    if plan['world_volumes']:
        dh0_files.append(dict(path=layout_plan.VOLUMES_FILE, bytes=layout_plan.VOLUMES_BYTES))
    if single:
        dh0_files.extend(dict(path='id1/chim/' + k, bytes=v) for k, v in chim_rows)
    worlds_planned = []
    for row in plan['partitions'][1:]:
        files = [dict(path='id1/maps/'+p.name, bytes=p.stat().st_size) for p in placed[row['partition']]]
        files += [dict(path=rel, bytes=boot_rows[rel]) for _, rel in units[row['partition']]]
        if row['role'] == 'chim':
            files = [dict(path='id1/chim/'+k, bytes=v) for k, v in layout_plan.walk(chim_root)] + files
        worlds_planned.append(dict(partition=row['partition'], volume=row['volume'], bytes=row['bytes'], files=files))
    drive_plans = plan_drives(dict(partition='DH0', volume='AMIWIND', bytes=rows['DH0']['bytes'], files=dh0_files),
                              worlds_planned, name=drive_name)
    if single and (len(drive_plans) != 1 or drive_plans[0]['ide_bytes'] != plan['ide_bytes']):
        raise ValueError('DH0 drive plan differs from final sizing')
    root_check, worlds, timings = write_layout(plan, boot, out, args.xdftool, part, chim_root, omitted_maps, jobs,
                                               log=lambda line: print(line, flush=True))
    chim_world = {'status': 'not_requested'}
    if single:
        files, gate = single_volume.read_world(part, chim_root, jobs)
        boot_world_files.extend(files)
        packed = dict(files=files, layout=gate, mib=rows['DH0']['mib'])
        chim_world = chim_disk_record(Path(args.chim_world), out, chim_frames, packed, 'AMIWIND', 'DH0')
        chim_world['frame_maps_on_volume'] = len(rows['DH0']['maps'])
    for index, row in enumerate(plan['partitions'][1:]):
        if row['role'] == 'chim':
            entry, chim_world = add_chim_volume(args.chim_world, id1, out, index, args.xdftool, frames=chim_frames,
                                                packed=worlds[index])
            chim_world['frame_maps_on_volume'] = len(row['maps'])
            worlds[index] = entry
    # the open-world maps of each world volume, as the legacy layout recorded them, and the boot units the plan moved
    # there (size ledger, reference build): every file of the volume but the CHIM world's own
    (out/'world-partitions.json').write_text(json.dumps(dict(
        format='AmiWind terrain partitions 1', version=VERSION, layout='compact',
        partitions=[dict(file=w['file'], volume=w['volume'], partition=w['partition'], role=row['role'],
                         files=[f for f in w['files'] if not f['path'].startswith('id1/chim/')])
                    for w, row in zip(worlds, plan['partitions'][1:]) if row['maps'] or row.get('moved')]),
        indent=2)+'\n',
        encoding='utf-8', newline='\n')
    boot_paths = [p for p in sorted(boot.rglob('*')) if p.is_file()]
    summary = dict(plan, partitions=[dict(r, maps=len(r['maps']), moved=len(r.get('moved') or ()))
                                     for r in plan['partitions']])
    record = {'mode': 'compact', 'headroom_mib': settings['headroom_mib'],
              'boot_headroom_mib': settings['boot_headroom_mib'], 'plan_source': source, 'plan': summary,
              'write_seconds': timings}
    return worlds, chim_world, drive_plans, root_check, boot_paths, record


def sol_test_module_record(layer_worlds):
    """chim-sol-image.json "solstheim_module" of a --chim-sol-test image: its Solstheim is only the named cells, the
    test world as the store chimsol, and the build module bloodmoon-solstheim is left out of such a build
    (tools/bloodmoon_solstheim_module.py resolve; CHIM-SOL-TEST-TWO-CHIMSOL-STORES-68). None when LAYER_WORLDS (the
    image's --chim-layer-world values) hold a store chimsol too: the image step refuses that."""
    if any(str(value).startswith('chimsol=') for value in layer_worlds or ()):
        return None
    return {'built': False, 'text': 'the Solstheim build module is not in this test image: its Solstheim is only the '
                                    'named cells (--chim-sol-test), never a release'}


def finalize_image(args):
    """Finalize an already prepared private image stage through every normal gate.

    This is the shared image tail, not a skip-validation/resume CLI. A separate
    controlled continuation must verify its frozen stage before invoking it.
    """
    out=ensure_external(args.out,'prepared AGA image')
    boot=out/'boot'
    excluded=excluded_groups(args)
    music=ensure_external(args.music,'converted music') if 'music' not in excluded else None
    args.hands=getattr(args,'hands','3d')
    # One worker budget for every per-map pass (--jobs; shared pool, tools/build_parallel.py).
    jobs=image_jobs(args)
    checker=getattr(args,'bootcheck',None) or args.engine.parent/'AmiWindCheck'
    check_binary(args.engine.read_bytes())
    check_binary(checker.read_bytes())
    receipt=args.engine.parents[2]/'engine-build.json'
    if not receipt.is_file():raise ValueError('Engine build receipt is required')
    engine_record=json.loads(receipt.read_text())
    if engine_record.get('version')!=VERSION or engine_record.get('binary_sha256')!=digest(args.engine) or engine_record.get('bootcheck_sha256')!=digest(checker):
        raise ValueError('Engine/preflight does not match the current versioned build receipt')
    if digest(boot/'AmiWind')!=engine_record['binary_sha256'] or digest(boot/'AmiWindCheck')!=engine_record['bootcheck_sha256']:
        raise ValueError('Staged engine/preflight differs from its verified build receipt')
    fpu_receipt=fpu_support.load_receipt(out/'fpu-support.json')
    if (boot/FPU_LOADER).is_file() and digest(boot/FPU_LOADER)!=engine_record.get('fpu_loader_sha256'):
        raise ValueError('Staged AmiWindFPU differs from its verified build receipt')
    row060=engine_record.get('engine_68060')
    if (boot/ENGINE_060).is_file()!=bool(row060) or (row060 and (digest(boot/ENGINE_060)!=row060['binary_sha256']
                                                                  or digest(boot/CPU_SELECTOR)!=row060['selector_sha256'])):
        raise ValueError('Staged AmiWind060/AmiWindCPU differ from the verified engine build receipt')
    if (boot/FPU_LOADER).is_file()!=(fpu_receipt['status']=='installed'):
        raise ValueError('Staged AmiWindFPU and the FPU support receipt disagree')
    if engine_record.get('hands','3d')!=args.hands:
        raise ValueError('Image hands choice must match engine build')
    heap_loader_source_sha256=verify_heap_loader_source_receipt(engine_record)
    # The actor table's master part (chim.actors.master_tables: about 5 s on one core, the master only) in a spawned
    # worker beside the checks and passes below; the table itself is written where it was (BUILD-IMAGE-FINALIZE-
    # UNDERUSED-48). One job: worked out there, in this process, as before.
    actor_tables=None
    if getattr(args, 'chim_actor_table', 'off') == 'on':
        from build_parallel import Background
        from chim.actors import master_tables
        from mwad.paths import child_ci
        from mwad.masters import master_path
        actor_tables=Background(master_tables, master_path(args.data_files), jobs=jobs)
    # The region frames' actor census (EXPERIMENTAL --chim-region-actors on: chim.region_actors.census_file, the
    # master only) beside the same checks
    region_census=None
    if region_actors_on(args):
        from build_parallel import Background
        from chim.region_actors import census_file
        from mwad.paths import child_ci
        from mwad.masters import master_path
        region_census=Background(census_file, master_path(args.data_files), jobs=jobs)
    # Every read-only payload check first, all errors together, before any write (tools/payload_preflight.py).
    payload_preflight(args, out, excluded, jobs)
    # The boot configs once more on the stage as finalized (the image step checked them after its last default line):
    # this tail is shared with a continued image, and a later step that adds a line is caught here before any write
    # (CFG-OVER-COMMAND-BUFFER-68).
    from boot_cfg_fit import check as check_boot_cfgs
    check_boot_cfgs(boot/'id1')
    gallery_report=json.loads((out/'npc-gallery-staging.json').read_text())
    torch_report=json.loads((out/'torch-conversion.json').read_text())
    combat_data=json.loads((out/'combat-data.json').read_text()) if (out/'combat-data.json').is_file() else None
    torchtest_report=json.loads((out/'torchtest-staging.json').read_text())
    lighttest_report=json.loads((out/'lighttest-staging.json').read_text()) if (out/'lighttest-staging.json').is_file() else None
    gym_report=json.loads((out/'gym-staging.json').read_text()) if (out/'gym-staging.json').is_file() else None
    world_scenery_acceptance=json.loads((out/'world-scenery-staging.json').read_text())
    movie=boot/'id1/intro/mw_intro.awv'
    # Owned cloud conversion/palette reservation is source-reproducible and runs
    # before map/contact/heap gates and content fingerprints. Explicit shared
    # sources and local-skybox debug retain their caller-owned behavior.
    from prepare_shared_sky_assets import prepare_staged_sky
    sky_asset_preparation = prepare_staged_sky(boot / 'id1',
        getattr(args, 'data_files', None), out / 'sky-asset-preparation',
        shared_sky_source=getattr(args, 'shared_sky_source', None),
        local_skybox=getattr(args, 'local_skybox', 'false'))
    # A fallback here leaves the converted maps' one-colour placeholder as the shared sky: every
    # exterior ships a flat sky with no clouds (SKY-FLAT-PALETTE-DRIFT-41, v0.0.40 to v0.0.41, only a
    # warning line then). With the game's own data files it stops the build (tools/placeholder_policy.py).
    if sky_asset_preparation.get('status')=='fallback_warning' and getattr(args, 'data_files', None):
        placeholder(args, 'shared-sky', 'shared sky not prepared: ' + str(sky_asset_preparation.get('warning')),
                    unit='gfx/aw_shared_sky.lmp', inputs=[boot / 'id1/gfx/palette.lmp', boot / 'id1/gfx/aw_shared_sky.lmp'])
    night_sky = sky_asset_preparation.get('night_sky') or {}
    if night_sky.get('status') in ('fallback_warning', 'legacy_fallback_warning') and getattr(args, 'data_files', None):
        placeholder(args, 'night-sky', 'night sky not prepared: ' + str(night_sky.get('warning')),
                    unit='gfx/aw_night_sky.lmp', inputs=[boot / 'id1/gfx/palette.lmp', boot / 'id1/gfx/aw_night_sky.lmp'])
    # The sky reservation remaps AWM1 pixels and rebinds their receipt. Check the
    # final palette contract, including reuse/custom-sky paths, before packaging.
    from prepare_world_ui import validate as validate_world_ui
    validate_world_ui(boot / 'id1')
    if getattr(args,'mwscript',None):
        (out/'mwscript-staging.json').write_text(json.dumps(install_mwscript(args.mwscript,boot/'id1'),indent=2)+'\n',
                                                 encoding='utf-8',newline='\n')
    if getattr(args,'focus',None):
        (out/'focus-staging.json').write_text(json.dumps(install_focus(args.focus,boot/'id1'),indent=2)+'\n',
                                              encoding='utf-8',newline='\n')
        from prepare_area_tables import stage;stage(boot/'id1',args.focus,out)
    if getattr(args,'books',None):
        (out/'books-staging.json').write_text(json.dumps(install_books(args.books,boot/'id1'),indent=2)+'\n',
                                              encoding='utf-8',newline='\n')
    if getattr(args,'chargen',None):
        (out/'chargen-staging.json').write_text(json.dumps(install_chargen(args.chargen,boot/'id1'),indent=2)+'\n',
                                                encoding='utf-8',newline='\n')
    if getattr(args,'hand_catalog',None):
        # Per-race hands after the sky palette bank: converted against this final
        # palette, so no remap touches them (BUILD-HANDS-NOT-BUILT-32).
        from prepare_hand_catalog import install as install_hand_catalog
        if args.hands!='3d':raise ValueError('The per-race hand catalogue applies to 3D hands only')
        hand_catalog=install_hand_catalog(args.hand_catalog,boot/'id1')
        (out/'hand-catalog-staging.json').write_text(json.dumps(hand_catalog,indent=2)+'\n',encoding='utf-8',newline='\n')
    # READY-MAGIC-SHOWS-WEAPON-65 (v0.0.66): readied magic shows the open hands and the bare hands the fists on both
    # first-person paths (tools/ready_hands.py): the table of the arms from parts and the baked arms installed above are
    # measured here, and a failure stops the image before it is packed
    from ready_hands import image_check as ready_hands_check
    (out/'ready-hands.json').write_text(json.dumps(ready_hands_check(args.data_files,boot/'id1'),indent=2)+'\n',
                                        encoding='utf-8',newline='\n')
    # Apply explicit sky policy after every mesh/overlay, before all final gates.
    from exterior_sky_build import configure_staged_maps
    exterior_sky_path = out / 'exterior-sky' / 'exterior-sky.json'
    exterior_sky = configure_staged_maps(boot / 'id1',
        exterior_maps=staged_exterior_map_names(boot / 'id1', getattr(args, 'chim_world', None), getattr(args, 'exterior_terrain', None)),
        interior_maps=staged_interior_map_names(boot / 'id1', getattr(args, 'chim_room_batches', None)),
        local_skybox=getattr(args, 'local_skybox', 'false'),
        shared_sky_source=sky_asset_preparation['shared_sky_source'],
        work_dir=exterior_sky_path.parent, jobs=jobs,
        # the CHIM frame maps (written later) name the shared sky too (CHIM-NATIVE-IMAGE-NO-SHARED-SKY-36)
        frame_exterior=bool(getattr(args, 'chim_world', None)))
    from recorded_stage import check as check_recorded
    check_recorded(boot/'id1', out/'bounded-seyda', 'sky asset preparation and exterior sky', jobs=jobs)
    if excluded:
        # Quick test build: the shared assets maps and the engine find by name (the sky,
        # palette, fonts, menus) are kept by every exclusion (build_exclusions.ALWAYS_INCLUDED).
        from build_exclusions import check_always_included, worldspawn_sky_keys
        always_included=check_always_included(boot/'id1', exterior=bool(staged_exterior_map_names(boot/'id1', getattr(args, 'chim_world', None), getattr(args, 'exterior_terrain', None)))
                                              or bool(getattr(args, 'chim_world', None)),
                                              maps=worldspawn_sky_keys(boot/'id1/maps'))
        (out/'always-included.json').write_text(json.dumps(always_included,indent=2)+'\n',encoding='utf-8',newline='\n')
    # Run after all meshes/overlays, before compaction, contact/heap and fingerprints.
    from hidden_surface_build import cull_staged_maps, enabled_value
    hidden_surface_path = out / 'hidden-surface-cull' / 'hidden-surfaces.json'
    hidden_surfaces = cull_staged_maps(boot / 'id1/maps', hidden_surface_path.parent,
        staged_exterior_map_names(boot / 'id1', getattr(args, 'chim_world', None), getattr(args, 'exterior_terrain', None)),
        enabled=enabled_value(getattr(args, 'hidden_surface_cull', 'true')),
        jobs=jobs)
    check_recorded(boot/'id1', out/'bounded-seyda', 'hidden-surface cull', jobs=jobs)
    # Regional map generation can replace a worldspawn after hands conversion.
    # Stamp all final maps from the same authored animation report before gates.
    from hand_metadata import stamp_staged_hands, write_hand_table
    hand_source = json.loads((Path(args.scene)/'scene-ready.json').read_text())['hands']
    write_hand_table(boot/'id1', hand_source)   # the clips: the image's, not the maps' (FIRST-PERSON-HANDS-IN-C-54)
    hand_metadata = stamp_staged_hands(boot/'id1', hand_source,
        staged_exterior_map_names(boot/'id1', getattr(args, 'chim_world', None), getattr(args, 'exterior_terrain', None)) | staged_interior_map_names(boot/'id1', getattr(args, 'chim_room_batches', None)), jobs=jobs)
    (out/'hand-metadata.json').write_text(json.dumps(hand_metadata,indent=2)+'\n', newline='\n')
    check_recorded(boot/'id1', out/'bounded-seyda', 'first-person hand metadata', jobs=jobs)
    # Stable interior cell numbers + full cell IDs for the debug HUD and `dbg cell`;
    # the lookup table goes into the build folder.
    from cell_numbers import stamp_staged_cells
    cell_numbers = stamp_staged_cells(boot/'id1', args.data_files, staged_interior_map_names(boot/'id1', getattr(args, 'chim_room_batches', None)),
                                      out/'cell-numbers.json', jobs=jobs)
    check_recorded(boot/'id1', out/'bounded-seyda', 'interior cell numbers', jobs=jobs)
    if getattr(args,'chim_interiors',None):
        # CHIM rooms (EXPERIMENTAL, docs/chim/INTERIOR_STORE.md): the interior store into id1/chimi/ and every room
        # map the image holds made into its CHIM room map. After every pass that writes a room's worldspawn (interior
        # sky, hand metadata, cell numbers: the room map keeps that worldspawn) and before the optimizer, which keeps
        # the room maps as written (IMAGE-ROOM-MAPS-SKIP-PASSES-48).
        from chim.interior import install as install_chim_interiors
        interiors=install_chim_interiors(args.chim_interiors,boot/'id1',jobs=jobs)
        (out/'chim-interiors.json').write_text(json.dumps(interiors,indent=2)+'\n',encoding='utf-8',newline='\n')
        print('CHIM rooms: %d rooms on the interior store (%d bytes; their room maps were %d bytes), %d kept as room maps'
              %(len(interiors['rooms']),interiors['store_bytes']+interiors['room_map_bytes'],
                interiors['replaced_bsp_bytes'],len(interiors['kept_room_maps'])),flush=True)
    # Sotha Sil's hot oil pools (OIL-POOL-SURFACE-LOOK-72): their drifting layers and the checksums of the oil rooms'
    # "*lava" textures as the room maps just installed hold them (id1/world/oil.awo; engine aw_oil.c)
    write_oil(args,boot/'id1',out)
    # The residents of every CHIM room map fitted on the room's store collision, the collision the actor ground check
    # below measures (ROOM-ACTORS-FLOATING-48, a regression of ACTOR-GROUND-BAKE-CHIM-ROOMS-48: the map bake skips CHIM room and shell maps, so a batch room's residents
    # kept their game-data height; AMIWIND_ROOM_ACTOR_BAKE=off is the method before)
    from room_actor_bake import bake_room_ground, require_fitted
    from mwad.paths import child_ci as _child_ci
    from mwad.masters import master_path
    room_actor_bake=bake_room_ground(boot/'id1/maps',jobs=jobs,
                                     master=master_path(args.data_files) if args.data_files else None)
    (out/'room-actor-ground-support.json').write_text(json.dumps(room_actor_bake,indent=2)+'\n',encoding='utf-8',newline='\n')
    if room_actor_bake['mode']!='off' and args.data_files:   # the map bake runs with the game data (image step above)
        # every ground resident of every scene map went through a ground bake (a skipped scene kind stops here,
        # ROOM-ACTORS-FLOATING-48); recorded-stage maps keep their recorded placements
        from recorded_stage import frozen_maps
        require_fitted(boot/'id1/maps',exclude=frozen_maps(out/'bounded-seyda'))
    # Finish immutable BSP sharing before contact/heap gates and fingerprinting.
    # This step is interpreted Python only; it never creates a native helper.
    from optimize_world_maps import optimize_maps, verify_optimized_maps, bind_heap_report
    optimization_path = out/'optimize-world-maps.json'
    print('Verifying exact staged map geometry/light/PVS sharing...', flush=True)
    optimization = optimize_maps(boot/'id1/maps', optimization_path, jobs=jobs)
    check_recorded(boot/'id1', out/'bounded-seyda', 'world map optimisation', jobs=jobs)
    # Harvest catalogues for the final maps: geometry gate, heap admission (BUILD-HARVEST-NOT-BUILT-32).
    from harvest_build import image_step as harvest_image_step
    # each bracket fungus on the support this CHIM world draws: the seats flora_support_check measured on it
    from flora_support import measured_seats
    harvest = harvest_image_step(args, boot/'id1', out/'harvest', jobs=jobs,
                                 seats=measured_seats(out/'flora-support.json'))
    # Placement correction is not its own proof: independently read the final
    # BSP/MDL payload, and stop before fingerprinting or HDF creation on failure.
    from check_actor_ground import require as require_actor_ground
    # residents of CHIM-native town frames: their town stage's fit on the frame collision, judged by the same gate
    actor_report = require_actor_ground(boot/'id1/maps', out/'actor-initial-contact.json',
                                       getattr(args, 'allow_known_actor_ground_findings', None),
                                       findings_only=True, jobs=jobs, chim_frames=chim_town_grounding(args),
                                       empty_scene=empty_miniwind_actor_evidence(args, boot/'id1/maps'))
    actor_acceptance = actor_report['acceptance']
    (out/'actor-ground-acceptance.json').write_text(json.dumps(actor_acceptance, indent=2)+'\n', newline='\n')
    # Count original versus placed entities on the final maps; an unexplained
    # loss against the previous build stops here, before any disk is made.
    from entity_tracker import build_gate as entity_gate
    from mwad.paths import child_ci
    from mwad.masters import master_path
    from prepare_mesh_bsp import DRESSING_EXCLUDED
    # the CHIM world is read once here and held for the frame maps and their heap gate below
    chim_world_held = {}
    chim_world_data = chim_world_once(getattr(args, 'chim_world', None), chim_world_held)
    entity_tracker = entity_gate(out, boot/'id1/maps', master_path(args.data_files),
        getattr(args,'entity_baseline',None), getattr(args,'accept_entity_loss',None), jobs=jobs,
        dressing_terms=DRESSING_EXCLUDED, extra_maps={**chim_town_placements(args, boot/'id1', world=chim_world_data),
                                                     **chim_region_placements(args, boot/'id1', world=chim_world_data)})
    # The NPC voice table (tools/greeting_lut.py, NPC-GREETINGS-LIBRARY-MUTE-48): every NPC record's voice lines and
    # conversation greeting for the engine to look up by record (id1/npc-voices.lut); one unit, cached on its inputs.
    # Its sounds are the media stage's converted voices (no voice converted again).
    from greeting_lut import image_step as voice_table_step
    voice_table_step(args.data_files, boot/'id1', out, jobs=jobs, media=getattr(args, 'media', None))
    # The dialogue table (tools/dialogue_lut.py, DIALOGUE-57): every NPC record's topics, answers, result scripts and
    # links, and every quest's journal entries (id1/dialogue.lut); one unit, cached on its inputs; its NPC rows are
    # the voice table's just written (checked by the step).
    from dialogue_lut import image_step as dialogue_table_step
    dialogue_table_step(args.data_files, boot/'id1', out, jobs=jobs)
    # The ambient table (tools/ambient_lut.py, NPC-WANDER-NOT-EXECUTED-35): every placed actor's Wander package and
    # its cell's path grid routes (id1/npc-ambient.lut); one unit, cached on its inputs; the engine runs it with
    # "chim actors ambient on" (default off until the A/B is recorded).
    from ambient_lut import image_step as ambient_table_step
    ambient_table_step(args.data_files, boot/'id1', out, jobs=jobs)
    # The settlements table (tools/tp_places_lut.py, TP-PICKER-57): every named place of the island and its arrival
    # on the street (id1/tp-places.lut), read by `dbg tp` with no argument only while its list box is open.
    from tp_places_lut import image_step as tp_places_step
    tp_places_step(args.data_files, boot/'id1', out, jobs=jobs, args=args)
    # EXPERIMENTAL actor table (--chim-actor-table on, tools/chim/actors.py, CHIM-EXTERIOR-ACTORS-MISSING-46): every
    # exterior NPC and creature reference in one table beside the frame maps, for the type 1 window; off by default
    actor_library_texts = None
    if installed_actor_library(args):
        # the actor library stage's models (tools/actor_library.py): installed here, named by the table's bases and
        # the region frame maps' actor rows; the payload preflight's layout plan counts them (installed_actor_library,
        # IMAGE-LAYOUT-PLAN-ACTOR-LIBRARY-48)
        from actor_library import install as install_actor_library
        actor_library_texts, installed = install_actor_library(args.actor_library, boot/'id1', jobs=jobs)
        print('Image: actor library: %d files installed, %d base texts' % (installed, len(actor_library_texts)),
              flush=True)
        # the actor animation coverage table (CENSUS-NPC-NO-ATTACK-ANIM-65): install refused a fighter without
        # attack frames; the table is the lookup for later (docs/ANIMKIT.md)
        from actor_library import write_coverage
        coverage = write_coverage(boot/'id1', out)
        print('Image: actor animation coverage: %d placed actors, all with attack frames (actor-anim-coverage.json)'
              % len(coverage), flush=True)
    # With --chim-region-actors on the table is written after the frame maps, so it takes the region frames' placed
    # rows (positions grounded on the frame collision) as built rows; otherwise here, as before.
    if getattr(args, 'chim_actor_table', 'off') == 'on' and not region_actors_on(args):
        write_actor_table(args, out, boot, actor_library_texts, actor_tables)
    # World progress map data: topomap coverage plus entity and POI layers.
    from world_progress import build_step as world_progress_step
    if getattr(args, 'miniwind', False):
        world_progress = {'status': 'not_built', 'reason': '--miniwind: no open-world region directory'}
    else:
        world_progress = world_progress_step(out, boot/'id1/world/regions.awr', out/'entity-tracker.json',
            master_path(args.data_files), Path(__file__).resolve().parents[1]/'docs/trackers/checked.json')
    # Audit the final prepared payload after subdivision and actor annotation;
    # an earlier audit cannot authorize maps subsequently regenerated here.
    world_heap_path=out/'world-map-heap.json'
    verify_optimized_maps(boot/'id1/maps', optimization, jobs=jobs)
    # Every town arrival and return point is a standing spot on the final
    # collision, by the engine's own arrival search (VIVEC-ARENA-TP-ARRIVAL-32).
    from arrival_spot import require as require_arrivals
    from town_config import runtime_towns
    require_arrivals(boot/'id1', out/'arrival-check.json',
                     towns=[t for t in runtime_towns() if t['id'] not in chim_native_towns(args)])
        # A direct start (tools/direct_start.py): resolved here, on the final maps, before a pure CHIM
    # image removes the legacy maps (the region maps hold the same collision as the CHIM chunks).
    direct_start_record=stage_direct_start(args, boot, out, miniwind_options(args), excluded)
    # Night lamp, glowing glass and location fog tables from the final maps (read only; before a pure CHIM image
    # removes the CHIM towns' legacy maps below).
    from night_lighting import stage as stage_night_lighting, image_sources
    night_lighting = stage_night_lighting(boot/'id1', master=master_path(args.data_files),
        maps=staged_exterior_map_names(boot/'id1', getattr(args, 'chim_world', None), getattr(args, 'exterior_terrain', None)), sources=image_sources(args),
        palette=boot/'id1/gfx/palette.lmp', data_files=args.data_files, work_dir=out/'night-lighting',
        lighting_type=getattr(args, 'chim_lighting_type', None))
    # NIGHT-WINDOWS-LOST-CHIM-36: an empty table means no glowing glass anywhere at night.
    window_maps=night_lighting['tables']['world/night-windows.txt'].get('maps',0)
    ships_exterior=bool(staged_exterior_map_names(boot/'id1', getattr(args, 'chim_world', None), getattr(args, 'exterior_terrain', None))
                        or getattr(args, 'chim_world', None))
    if ships_exterior and (not window_maps or night_lighting['night_windows'].get('sources_skipped')):
        placeholder(args,'night-windows','{} maps with glowing glass; scenery sources skipped: {}'.format(window_maps,
                    ', '.join(e['name']+' ('+e['reason']+')' for e in night_lighting['night_windows'].get('sources_skipped',[])) or 'none'),
                    unit='world/night-windows.txt',inputs=[boot/'id1/world/night-windows.txt'])
    # Pure CHIM (--builder chim): each CHIM town's frame maps are written and checked against its
    # final legacy maps (statics both ways, origin, harvest representation), then those legacy maps
    # leave the image (chim.frame_map.remove_legacy_areas, recorded): the stair and heap gates below
    # see only what ships, and the CHIM world carries its own (tools/chim_build.py).
    chim_frames, removed_legacy, not_on_chim = None, [], []
    if getattr(args, 'chim_world', None):
        special_rows, activated_rows = chim_town_specials(args)
        # the harvest step's catalogues for the region frame maps stay with them (HARVEST-CHIM-REGION-LOSS-41)
        staging_path = out/'harvest'/'harvest-staging.json'
        keep_catalogues = ({n: r['sha256'] for n, r in json.loads(staging_path.read_text(encoding='utf-8'))
                            .get('chim_region_catalogues', {}).items()} if staging_path.is_file() else {})
        chim_frames = chim_frame_maps(args.chim_world, boot/'id1', town_rows=chim_town_rows(args), jobs=jobs,
                                      special_rows=special_rows, activated=activated_rows,
                                      hand_fields=hand_metadata['worldspawn_fields'], keep_catalogues=keep_catalogues,
                                      world=chim_world_data,
                                      region_actors=region_actor_inputs(args, region_census, chim_town_rows(args),
                                                                        special_rows, engine_record.get('heap_mb')))
        if region_actors_on(args):
            # the region frames' actors (EXPERIMENTAL): the receipt, island-wide counts first, then every frame's record
            from chim.region_actors import summary as region_actor_summary
            actor_records = [r['actors'] for r in chim_frames['region_maps'] if r.get('actors')]
            actor_summary = region_actor_summary(actor_records)
            (out/'chim-region-actors.json').write_text(json.dumps({'summary': actor_summary, 'frames': actor_records},
                                                                  indent=1, sort_keys=True)+'\n', encoding='utf-8',
                                                       newline='\n')
            print('[chim] region frame actors: %d placed (%s) in %d frames; %d authored off the ground (%d with a '
                  'script); deferred %s; left out %s; over the 16 MB Cache room: %d frames, over the larger heap\'s: %d'
                  % (actor_summary['placed_total'], actor_summary['placed'], actor_summary['frames_with_actors'],
                     actor_summary['off_the_ground'], len(actor_summary['off_the_ground_with_script']),
                     actor_summary['deferred'], actor_summary['left_out'],
                     len(actor_summary['over_budget']['baseline']), len(actor_summary['over_budget']['more_ram'])),
                  flush=True)
            if getattr(args, 'chim_actor_table', 'off') == 'on':
                write_actor_table(args, out, boot, actor_library_texts, actor_tables)
        from chim.frame_map import remove_legacy_areas, remove_towns_not_on_chim
        removed_legacy = remove_legacy_areas(boot/'id1', chim_frames['areas'], 'the town runs on CHIM')
        # Extra towns not on CHIM yet (the Vivec Arena) leave a CHIM image whole: exterior maps, region and
        # door tables, harvest catalogues; the engine then finds no such destination (CHIM-LEGACY-CHAIN-33).
        not_on_chim = [town['id'] for town in staged_extra_towns(boot/'id1') if town['id'] not in chim_frames['areas']]
        removed_legacy += remove_towns_not_on_chim(boot/'id1', not_on_chim)
        # CHIM region frames (EXPERIMENTAL): the open-world maps replaced in place (and their harvest catalogues)
        region_replaced = [row for record in chim_frames['region_maps'] for row in record['replaced']]
        removed_legacy += region_replaced
        # Town-first world routing can also make neighbouring legacy region
        # cores unreachable. Keep explicit payload dependencies and all partial
        # cores; record the remaining removals before image gates and packing.
        from world_payload import prune as prune_world_payload
        removed_legacy += prune_world_payload(boot/'id1', out/'world-payload-pruning.json')
        if getattr(args, 'chim_room_batches', None):
            # Interior rooms by batch: every door of a batch room linked both ways now that the image knows its rooms and
            # its frames (tools/room_batches.py link_banks): exterior doors into them (town and region frame banks),
            # their exits (a town frame, else the CHIM region frame of the exit's cell), room to room; a door to a room
            # or a place this build does not hold stays "-" and is listed.
            write_room_batch_links(args, boot/'id1', out, chim_frames)
        if chim_frames['region_maps'] and getattr(args, 'data_files', None):
            # Every door and marker of the game through one table, the towns' included; the image fails when one
            # does not resolve (v0.0.50 The Doors, CHIM-REGION-DOORS-NO-ROOMS-48).
            write_world_doors(args, boot/'id1', out, chim_frames)
            # the door check of these tables runs below, once the stores of frames are installed
            # (DOOR-CHECK-MODULE-FRAME-MAPS-67)
        if getattr(args, 'harvest', None):
            # The final payload: every harvestable plant the CHIM world leaves out is in a shipped catalogue,
            # each CHIM region cell's in its own frame map's (HARVEST-CHIM-REGION-LOSS-41).
            from harvest_build import native_towns, require_chim_coverage
            coverage = require_chim_coverage(args.harvest, boot/'id1', out/'harvest', data_files=args.data_files,
                                             chim_world=args.chim_world, native=native_towns(args), frame_maps=True,
                                             report_name='harvest-chim-coverage-final.json',
                                             partial_area=bool(getattr(args, 'miniwind', False)))
            if coverage is not None:
                harvest['chim_coverage_final'] = dict(plants=coverage['plants'], placed=coverage['placed'],
                                                      missing=len(coverage['missing']),
                                                      region_frame_catalogues=coverage['region_frame_catalogues'])
        if chim_frames['region_maps']:
            print('[chim] CHIM region frames: %d open-world maps replaced in place by CHIM frame maps (%d legacy '
                  'bytes out, %d frame-map bytes in)' % (len(chim_frames['region_maps']),
                  sum(r['bytes'] for r in region_replaced if r['file'].startswith('maps/')),
                  sum(r['bytes'] for r in chim_frames['region_maps'])), flush=True)
        (out/'chim-removed-legacy.json').write_text(json.dumps(removed_legacy, indent=2)+'\n', encoding='utf-8',
                                                   newline='\n')
        # Each frame map's whole-map heap (CHIM-SEYDA-MEMORY-33): the zone the engine can take beside
        # the frame map's own Hunk, its rings with the streamed statics' models, on this build's heap.
        from chim.heap import require_frame_map_heap
        frame_heap = require_frame_map_heap(args.chim_world, boot/'id1', args.sdk, heap_mb=engine_record.get('heap_mb'),
                                            report_path=out/'chim-frame-heap.json',
                                            extra_maps=[r['map'][5:] for r in chim_frames['region_maps']],
                                            # all frames over the shared pool, unchanged frames from the image pass
                                            # cache by their SHA-256 content key (maintainer order 2026-10-11 10:08)
                                            jobs=resolve_jobs(args.jobs), cache_dir=_frame_heap_cache(),
                                            world=chim_world_data)
        for name, m in sorted(frame_heap.get('maps', {}).items()):
            print(f"[chim] frame-map heap {name}: zone {m['zone_bytes']} B (after the map {m['after_zone_bytes']} B), "
                  f"active ring {m['peak_bytes']} / load ring {m['load_ring']['peak_bytes']} of {m['budget_bytes']} B, "
                  f"streamed models {m['streamed_bytes']} B, largest block {m['largest_block_bytes']} B", flush=True)
        sol = layer_stores = None
        # the stores' worlds are read once from here to the effect links below, which read them again
        # (tools/chim/world_hold.py, BUILD-IMAGE-FINALIZE-UNDERUSED-48); a failure in between ends the image step
        from chim import world_hold
        held_worlds = world_hold.begin()
        if getattr(args, 'chim_sol_world', None):
            # TEST BUILDS ONLY (--chim-sol-test): the Bloodmoon layer's frames as the store chimsol (chim.sol_test),
            # after the base frame-map heap check (it reads every frame map against the base world); the layer's
            # frame heap is its own stage's (run/chim-sol/chim-heap.json)
            from chim.sol_test import install as install_chim_sol
            alternatives = [tuple(a.split('=', 1)) for a in (getattr(args, 'chim_sol_alt', None) or [])]
            sol = install_chim_sol(args.chim_sol_world, boot/'id1', hand_metadata['worldspawn_fields'], alternatives)
            # a look-only world (--chim-sol-test-look-only, tools/solstheim_test_world.py: its gates reported instead
            # of stopping): the image's record says so, and the builder refuses that option for any release
            # (SOL-GLACIER-METHODS-AB-COMPARE-68)
            sol_receipt = Path(args.chim_sol_world) / 'chim-receipt.json'
            look_only = (json.loads(sol_receipt.read_text(encoding='utf-8')).get('look_only')
                         if sol_receipt.is_file() else None)
            if look_only:
                sol['look_only'] = dict(look_only, image='holds frames that do not fit 32 MB: look only')
                print('[chim] WARNING: the Solstheim test store holds frames that do not fit 32 MB: look only, never '
                      'a release (%d gate(s) reported)' % len(look_only.get('gates', [])), flush=True)
            module_record = sol_test_module_record(getattr(args, 'chim_layer_world', None))
            if module_record is not None:
                sol['solstheim_module'] = module_record
                print('[chim] the Solstheim test store: %s' % module_record['text'], flush=True)
        if getattr(args, 'chim_layer_world', None):
            # the selected expansion layers' stores, one per layer (tools/chim/layer_stores.py); none = no change
            from chim.layer_stores import install as install_layer_stores
            if getattr(args, 'chim_sol_world', None) and any(str(v).startswith('chimsol=')
                                                             for v in args.chim_layer_world):
                raise SystemExit('--chim-sol-world and --chim-layer-world chimsol=... both name the store chimsol')
            layer_stores = install_layer_stores(args.chim_layer_world, boot/'id1', hand_metadata['worldspawn_fields'],
                                                actors=layer_actor_inputs(args, engine_record.get('heap_mb')))
            for layer_record in layer_stores:
                with_actors = [m['actors'] for m in layer_record.get('maps') or [] if m.get('actors')]
                if with_actors:
                    # the deferred ones are the levelled creature points the actor table rolls when their cell
                    # loads (tools/chim/region_actors.py); the actor spec check judges their path
                    # (tools/chim/levelled_paths.py, SOL-ACTORS-860-DEFERRED-76)
                    print('[chim-layer] store %s: %d actors placed in %d frame maps, %d levelled points deferred to the '
                          'actor table (rolled when their cell loads), %d left out' % (
                        layer_record['store'], sum(a.get('placed', 0) for a in with_actors),
                        sum(1 for a in with_actors if a.get('placed')),
                        sum(len(a.get('deferred') or ()) for a in with_actors),
                        sum(len(a.get('left_out') or ()) for a in with_actors)), flush=True)
        # PALETTE-PER-AREA-72: the palette sets of the areas in this image (tools/palette_sets.py,
        # config/palette-sets.json): the frame maps of a set's stores get "_chim_palette" beside "_chim_world" (the
        # stores' records follow the rewritten maps), and gfx/palsetNNN.aps is written for every set an area asks for
        from palette_sets import install as install_palette_sets, text as palette_sets_text
        palette_sets = install_palette_sets(
            boot/'id1', records=[m for record in [sol, *(layer_stores or [])] if record for m in record.get('maps') or []])
        if palette_sets['sets'] or palette_sets['not_in_image']:
            print(palette_sets_text(palette_sets), flush=True)
        (out/'palette-sets.json').write_text(json.dumps(palette_sets, indent=1, sort_keys=True)+'\n', encoding='utf-8',
                                             newline='\n')
        if sol is not None:
            (out/'chim-sol-image.json').write_text(json.dumps(sol, indent=1, sort_keys=True)+'\n', encoding='utf-8',
                                                   newline='\n')
        if layer_stores is not None:
            (out/'chim-layer-stores.json').write_text(json.dumps(layer_stores, indent=1, sort_keys=True)+'\n',
                                                      encoding='utf-8', newline='\n')
        if chim_frames['region_maps'] and getattr(args, 'data_files', None) and getattr(args, 'chim_world', None):
            # every exterior entrance through the engine's own door code, the usable count only going up
            # (DOOR-ENTRANCE-AUDIT-51, config/door-check-baseline.json). After the stores of frames are installed:
            # their frame maps and rows files are then in the image, so a door of Solstheim or of a Mournhold
            # district is walked and traced like any other (DOOR-CHECK-MODULE-FRAME-MAPS-67: before, the check ran
            # ahead of them and called every such entrance not usable)
            write_door_check(args, boot/'id1', out)
        # frame maps the gate marked 32 MB itself (over the 16 MB budget by this exact check, not by the CHIM stage's
        # estimate; BUILD-CHIM-HEAP-GATE-LATE-36): their records follow the marked file
        late = set(frame_heap.get('marked_32mb_late') or [])
        if late:
            from chim.heap import SAFE_FAST_MB
            for record in chim_frames['region_maps']:
                if Path(record['map']).stem in late:
                    record['fast_mb'] = SAFE_FAST_MB
                    if 'bytes' in record:
                        record['bytes'] = (boot/'id1'/record['map']).stat().st_size
            print('[chim] CHIM frame maps marked 32 MB by the image heap gate (the CHIM stage\'s estimate passed them): '
                  '%d: %s' % (len(late), ', '.join(sorted(late))), flush=True)
        # TAKEN-LIGHT-FLAME-61: a carriable light's CHIM placements, frame map flames and night lamp rows tied to it in
        # its cell's own record of areas.awa (tools/effect_links.py), checked over the whole world
        from effect_links import stage as stage_effect_links
        # OUTDOOR-DISABLE-NOT-HIDDEN-68: the placements a script can switch off get their rows too, in the base world
        # and in every store of frames this image installs (Solstheim's, Mournhold's districts at their presented
        # cells), so the first image that holds such a store has its rows
        stage_effect_links(boot/'id1', args.data_files, chim_world_data, out, layers=effect_link_layers(args),
                           places=presented_places(args)[0])
        world_hold.end(held_worlds)
        # the CHIM world read once for the image step is not needed after its last reader (the heap gate)
        chim_world_held.clear()
        chim_world_data = None
        # The optimizer receipt follows the new map set (frame maps in, removed maps out) before the gates.
        from optimize_world_maps import rebind_chim_maps
        optimization = rebind_chim_maps(boot/'id1/maps', optimization, optimization_path,
                                        [row['file'] for row in removed_legacy], jobs=jobs,
                                        replaced=[r['map'][5:] for r in chim_frames['region_maps'] if r['replaced']])
    # Every placed person's recipe for the body drawn from parts (NPC-PARTS-RUNTIME-59, tools/npc_body_recipes.py), the
    # body's method line and the per-character methods: after the CHIM frame maps and the actor table, which place the
    # people of the towns, the regions and the stores (PERSON-RECIPES-BEFORE-FRAME-MAPS-72: from the Wander tables'
    # step above, the person tables lacked them). Read by method 2 and dbg camera npcs only; never stops the image.
    from npc_body_recipes import image_step as person_recipes_step
    person_recipes_step(boot/'id1', out, args.data_files)
    # Guard torches after the CHIM frame maps are written: the towns and regions on CHIM hold the outdoor guards,
    # so a scan before them found only the indoor ones (GUARD-TORCH-CHIM-FRAMES-44); before the heap gates and the
    # content fingerprint, which read its companions.
    from prepare_guard_torches import prepare as prepare_guard_torches
    guard_torches = prepare_guard_torches(args.data_files, boot / 'id1')
    (out/'guard-torch-conversion.json').write_text(json.dumps(guard_torches,indent=2)+'\n', newline='\n')
    if gallery_report.get('status')=='room staged':
        # NPC Gallery v2.0: every actor the finished maps and the actor table hold, one catalogue row each (seconds)
        from gallery_v2 import catalogue_step
        gallery_report=catalogue_step(boot/'id1',master_path(args.data_files),out,gallery_report,jobs=jobs)
    # FAUNA-COVERAGE-62: every creature record of the masters is built, or not built for a reason that
    # config/creature-census.json names (tools/creature_census.py); an unnamed one stops a full build (seconds)
    from creature_census import stage as creature_census_stage, partial_reason as creature_census_partial
    creature_census_stage(boot/'id1', args.data_files, out, library=installed_actor_library(args),
                          partial=creature_census_partial(args), jobs=jobs)
    # BUILD-ACTOR-SPEC-CHECK-66: the people and creatures per area kind (interiors, region and town exteriors, water)
    # against the original's references, and every actor record against the original's fields (level, stats,
    # behaviour values, the carried weapon class...): a drop or a field gap beyond the tracked allowlists stops the build (~35 s)
    # It takes the actor table's master part worked out above for the table (actor_tables), not again
    # (IMAGE-SERIAL-STRETCHES-LEFT-77: the v0.0.77-dev2 build's check took 58.9 s on one core; on its inputs, the
    # same report, 46.6 to 71.3 s of CPU before and 20.7 to 23.8 s after)
    if creature_census_partial(args) is None:
        from actor_spec_check import stage as actor_spec_stage
        actor_spec_stage(out.parent, args.data_files, out,
                         tables=actor_tables.result() if actor_tables is not None else None)
    else:
        print('Actor spec check skipped: %s.' % creature_census_partial(args), flush=True)
    # Original NPC heads take world, combat and guard models past 2,000 vertices:
    # each gets its byte-matching model-budgets.txt line (NPC-HEAD-DECIMATION-33).
    from audit_gallery_budgets import world_allowances
    world_budgets = world_allowances(boot / 'id1')
    (out/'world-model-budgets.json').write_text(json.dumps(world_budgets,indent=2)+'\n', newline='\n')
    print(f"World model allowances: {len(world_budgets['added'])} extended NPC models listed in model-budgets.txt.", flush=True)
    # Every map that ships fits the engine's per-map tables: edicts, model and sound precaches, static
    # entities, the scenery catalogue (tools/map_engine_limits.py, BUILD-BUDGET-ENGINE-LIMITS-35); a map
    # over one stops the game at load ("no free edicts", precache overflow), so it never ships.
    from map_engine_limits import check_maps as check_engine_map_limits
    engine_map_limits = check_engine_map_limits(boot/'id1/maps', out/'engine-map-limits.json', jobs=jobs)
    print('Engine map limits passed: %d maps; tightest: %s.' % (engine_map_limits['maps'], ', '.join(
        '%s %s %d/%d' % (key, row['top'][0]['map'], row['top'][0]['value'], row['limit'])
        for key, row in engine_map_limits['worst'].items() if row['top'])), flush=True)
    # ENTITY-HEADROOM-TYPICAL-PLAYTHROUGH-77: the room play needs beyond the load peak (a room's levelled creatures, the
    # window's actors around a home map, the play reserve) under the line where the engine refuses an actor (seconds)
    from entity_headroom import check_maps as check_entity_headroom
    entity_headroom = check_entity_headroom(boot/'id1/maps', engine_map_limits, out/'entity-headroom.json', jobs=jobs)
    print('Entity headroom passed: %d maps under the actor line %d with the play reserve %d; tightest: %s.' % (
        entity_headroom['maps'], entity_headroom['actor_line'], entity_headroom['play_reserve']['slots'], ', '.join(
            '%s %d' % (row['map'], row['with_play']) for row in entity_headroom['tightest'][:3])), flush=True)
    # TAKEN-LIGHT-FLAME-61: every room flame of a carriable light names it, every lamp row of one outdoors is linked
    from effect_links import check_image;check_image(boot/'id1', args.data_files, out)
    # Every flight of stairs in every map can be walked up and down by the
    # standing box (COLLISION-STAIR-SLOPE-32); on with follow_original_stair_rules.
    # The recorded Seyda Neen stage (BUILD-SEYDA-REGEN-30) is reported, not gated.
    from mesh_geometry_env import stair_rules_enabled
    import stair_walk
    if stair_walk.walk_off():   # BUILD-STAIR-WALK-OFF-46: the builder's default
        print('Image stair walk: off (the default; --stair-walk flights|all walks)', flush=True)
    elif stair_rules_enabled():
        from stair_parallel import require as require_stairs   # every core (BUILD-IMAGE-STAIR-WALK-SERIAL-36)
        from recorded_stage import frozen_maps
        from chim.known import known_stair_findings
        # Private -devN tests only (image_waivers above): known findings accepted by tracker ID.
        accepted = known_stair_findings(getattr(args, 'accept_known_stair_findings', None) or [])
        require_stairs(boot/'id1', out/'stair-walk.json', jobs=jobs,
                       exempt=[name[:-4] for name in frozen_maps(out/'bounded-seyda')], accepted=accepted)
    if getattr(args,'chim_interiors',None):
        # The BSP heap estimate below sees a CHIM room map's shell and entities only; the room loads its record's
        # models and textures into the map's zone (IMAGE-ROOM-MAPS-LATE-PASSES-48): each room against its zone.
        # It marks the rooms that need 32 MB in their maps, after the optimizer: the receipt is checked right before
        # and follows exactly the marked maps after, before the final heap audit binds to it
        # (CHIM-ROOM-FAST-MB-AFTER-OPTIMIZER-48; tests/test_post_optimizer_map_writers.py).
        from chim.heap import ROOM_FAST_KEY, SAFE_FAST_MB, require_room_map_heap
        from optimize_world_maps import rebind_marked_maps
        verify_optimized_maps(boot/'id1/maps', optimization, jobs=jobs)
        room_heap=require_room_map_heap(boot/'id1', args.sdk, heap_mb=engine_record.get('heap_mb'),
                                        report_path=out/'chim-room-heap.json',jobs=jobs)
        # the rooms' fine dressing under its budget: every room that carries it keeps the class it had without it, by
        # this gate of record (chim.room_dressing.image_check, WORLD-OBJECT-PARITY-SWEEP-72)
        from chim.room_dressing import image_check
        image_check(args.chim_interiors, room_heap)
        for name, r in sorted(room_heap.get('rooms', {}).items()):
            print('[chim] room heap %s: %d models, %d textures, %d of %d zone bytes%s' % (
                name, r['models'], r['textures'], r['need_bytes'], r['zone_bytes'],
                '' if r['fits_16mb'] else '; needs %d MB of Fast RAM (%d of %d bytes there): marked' % (
                    r['fast_mb'], r['need_bytes'], r['zone_32mb_bytes'])), flush=True)
        if 'marked_32mb' in room_heap:
            # CHIM-ROOM-16MB-REFUSAL-48: the engine refuses these at their door on 16 MB or with Extra RAM off
            print('[chim] rooms that need 32 MB of Fast RAM (refused at their door on less): %d' %
                  len(room_heap['marked_32mb']), flush=True)
            optimization = rebind_marked_maps(boot/'id1/maps', optimization, optimization_path,
                                              [room_heap['rooms'][n]['map'] for n in room_heap['marked_32mb']],
                                              '"%s" "%d"' % (ROOM_FAST_KEY, SAFE_FAST_MB), jobs=jobs)
    world_heap=audit_world_map_heap_with_receipt(engine_record,boot/'id1/maps',args.sdk,world_heap_path,jobs=jobs)
    bind_heap_report(optimization, world_heap, world_heap_path, optimization_path)
    heap_watcher=heap_watcher_summary(world_heap,world_heap_path)
    if (out/'dressing-track.json').is_file():
        # Dressing track: each map's placed dressing with its modelled heap (BUILD-DRESSING-EXCLUDED-32).
        from entity_tracker import add_heap
        add_heap(out/'dressing-track.json', world_heap)
    (out/'heap-watcher.json').write_text(json.dumps(heap_watcher,indent=2)+'\n',encoding='utf-8',newline='\n')
    budget_policy_path = out / 'map-budget-policy.json'
    budget_decision = apply_map_budget_policy(world_heap,
        getattr(args, 'map_budget_policy', 'strict'), budget_policy_path,
        maps_dir=boot/'id1/maps', builder=getattr(args, 'builder', 'legacy'))
    for row in budget_decision['temporary_pre_chim_bypass']:
        print(f"[heap] {row['map']}: {BYPASS_STATUS} ({row['bug']}; ends with {row['until']}); "
              f"modelled clearance {row['estimated_clearance_bytes']} bytes.", flush=True)
    for row in budget_decision['bypass_refused']:
        print(f"[heap] {row['map']}: {BYPASS_STATUS} refused: {row['reason']}.", flush=True)
    heap_watcher['status'] = budget_decision['status']
    heap_watcher['budget_policy'] = budget_decision
    (out/'heap-watcher.json').write_text(json.dumps(heap_watcher,indent=2)+'\n',encoding='utf-8',newline='\n')
    prefix = ('World-map heap estimate passed with a temporary pre-CHIM bypass:'
              if budget_decision['status'] == 'estimate_passed_with_temporary_pre_chim_bypass' else
              '[warning: needs adjustment]' if world_heap['failing_maps'] else 'World-map heap estimate passed:')
    print(f"{prefix} {world_heap['passing_maps']}/{world_heap['map_count']} maps clear the modeled allowance; "
          f"minimum clearance {world_heap['minimum_estimated_clearance_bytes']} bytes after unchanged baseline "
          f"and safety reserves. Policy={budget_decision['policy']}; runtime validation pending.",flush=True)
    verify_optimized_maps(boot/'id1/maps', optimization, jobs=jobs)
    # The player starts inside what a partial-area build holds (maintainer order 2026-10-11; BUILD-MINIWIND-DIRECT-START-
    # TOWN-36): the boot start's map is in the final payload and its spot stands on collision, in seconds, before packing.
    start_check=image_start(args, boot, out, direct_start_record)
    # Every map write is above: the recorded maps ship exactly as recorded.
    removed_files = [row['file'] for row in removed_legacy]
    recorded_stage = check_recorded(boot/'id1', out/'bounded-seyda', 'final image payload', jobs=jobs,
                                    removed=removed_files)
    omitted_maps = image_content_fingerprint(args, boot/'id1', jobs, removed_files, excluded)
    if 'music' in excluded:
        # Quick test build without music (--exclude music): no soundtrack, no playlist;
        # the game stays silent and says so once (aw_excluded.c).
        manifest={'tracks':[]};groups={'title':None,'explore':[],'battle':[]};opening_track=None;music_catalogue=None
        print('Quick test build: music left out (--exclude music).',flush=True)
    else:
        manifest=json.loads((music/'soundtrack.json').read_text());groups=playlists(manifest['tracks'])
        opening_track=manifest['tracks'][4] if 4 in groups['explore'] else None
        if opening_track:
            print('Opening music track 04: '+opening_track['source'],flush=True)
        else:
            print('[warning] Track 04 is not available in the exploration playlist; runtime will use normal music selection.',flush=True)
        target=boot/'id1/music';target.mkdir()
        for track in manifest['tracks']:
            source=music/track['file'];unpack_stream(source.read_bytes())
            if digest(source)!=track['sha256']:raise ValueError('Music manifest mismatch')
            shutil.copyfile(source,target/track['file'])
        shutil.copyfile(music/'soundtrack.json',target/'soundtrack.json')
        import halloween_cast
        if halloween_cast.custom_ost(args):
            # the custom OST slot (CUSTOM-OST-SLOT-53): the user's own track, one more special track of this image
            # only; with the Halloween cast in the image the dance takes its measured beat
            track,bpm=halloween_cast.soundtrack(halloween_cast.custom_ost(args),target)
            halloween_cast.set_beat(boot/'id1',bpm,track['leading_silence_ms'])
            print('Custom OST: %s, %.0f s, %.1f BPM, leading silence %d ms (the scene pre-roll; this image only)'%(track['file'],track['seconds'],bpm,track['leading_silence_ms']),flush=True)
        from music_catalogue import write_catalogue
        music_catalogue = write_catalogue(target/'soundtrack.json', target/'catalogue.txt')
        (target/'playlist.txt').write_text('\n'.join(' '.join(map(str,[len(groups[g]),*groups[g]])) for g in ['explore','battle'])+'\n'+str(groups['title'])+'\n', newline='\n')
    # Reconcile source inventory with the bytes actually staged for the image.
    from prepare_media_assets import stage_catalogue
    intro_receipt_path = Path(args.scene)/'intro-conversion.json'
    intro_receipt = json.loads(intro_receipt_path.read_text()).get('movie') if intro_receipt_path.is_file() else None
    media_coverage = stage_catalogue(args.media, boot/'id1', manifest, intro_receipt,
                                     excluded=['music'] if 'music' in excluded else [], jobs=jobs,
                                     on_disk=getattr(args, 'media_catalogue', False))
    media_coverage_path = out/'media-coverage.json'
    media_coverage_path.write_text(json.dumps(media_coverage,indent=2)+'\n',encoding='utf-8',newline='\n')
    # Missing original inputs remain warnings, but every available source must
    # have a validated converted output before any image packing begins.
    require_complete_media_outputs(media_coverage)
    # Leave filesystem metadata and future saves room; retain legacy-safe sizes.
    verify_heap_loader_source_receipt(engine_record)
    # Before the world volumes take their files: every shipped text file is checked once.
    check_payload_host_paths(boot, [out.resolve()])
    # Safety net of a CHIM build: no legacy exterior map of a CHIM area is packed (the removal above is the
    # step that guarantees it; anything found here, e.g. re-added by a later pass, stops the build).
    legacy_check = None
    if chim_frames is not None:
        from chim.frame_map import require_no_legacy_areas
        legacy_check = require_no_legacy_areas(boot/'id1', chim_frames['areas'], 'final image payload',
                                               not_on_chim=not_on_chim)
    # Legacy maps of CHIM cells (docs/BUILD_MANIFEST.md): how many this build still made, how many ship (must be
    # 0) and the payload's maps by kind, printed and recorded (BUILD-LEGACY-TOWN-MAPS-SHIPPED-36).
    legacy_summary = legacy_maps_summary(boot/'id1', removed_legacy)
    (out/'legacy-maps-of-chim-cells.json').write_text(json.dumps(legacy_summary,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(legacy_summary['line'], flush=True)
    print('Payload maps by kind: ' + ', '.join('%s %d (%d bytes)' % (kind, row['files'], row['bytes'])
                                               for kind, row in legacy_summary['payload_by_kind'].items()), flush=True)
    if legacy_summary['shipped']:
        raise ValueError('Legacy maps of CHIM cells in the payload: ' + ', '.join(legacy_summary['shipped'][:8]))
    # Repeated content stored once (tools/payload_share.py; build.py turns each on by default): the last payload pass,
    # after every check above that reads the payload by name or size (heap, budgets, legacy maps). The layout plan of
    # the payload preflight allows for the bytes it removes from DH0 (layout_plan.require_follows shrink).
    from payload_share import share_payload
    payload_sharing = share_payload(boot/'id1', file_aliases=getattr(args, 'file_aliases', False),
                                    shared_skins=getattr(args, 'shared_skins', False),
                                    shared_shapes=getattr(args, 'shared_shapes', False),
                                    skin_tiles=getattr(args, 'skin_tiles', False), jobs=jobs,
                                    log=lambda line: print(line, flush=True))
    suffix = '' if actor_acceptance['production_gate_passed'] and budget_decision['production_memory_gate_passed'] else '-private-test'
    if suffix:
        require_private_test_version(VERSION, ['a failed production gate'])
    # A MiniWind image says PARTIAL-AREA (and its scope's label) in its file names (tools/miniwind.py);
    # a quick test build (--exclude) says -quick-test.
    from build_exclusions import HDF_TAG
    tag = miniwind_hdf_tag(args) + (HDF_TAG if excluded else '')
    part=out/'partition.hdf';hdf=out/f'AmiWind-v{VERSION}{tag}{suffix}.hdf'
    drive_name=lambda index:hdf.name if index==0 else f'AmiWind-v{VERSION}{tag}{suffix}-world-{index:02d}.hdf'
    from chim.filepack import image_store
    if getattr(args, 'chim_file_blocks', None) and not getattr(args, 'chim_world', None):
        raise ValueError('--chim-file-blocks requires --chim-world')
    layout_settings=disk_layout_settings(args)
    boot_world_files = []
    layout_record={'mode':layout_settings['mode'],'headroom_mib':layout_settings['headroom_mib'],
                   'boot_headroom_mib':layout_settings['boot_headroom_mib']}
    from world_volumes import assemble_drives, plan_drives
    from build_parallel import hash_files
    from chim.filepack import image_stores
    from chim import assetpack, modelpack
    with (image_stores(args, boot, out, jobs) as store_report,
          modelpack.image_models(args, boot, out, jobs) as model_report,
          assetpack.image_sounds(args, boot, out, jobs) as sound_report,
          assetpack.image_areas(args, boot, out, jobs) as area_report):
        if layout_settings['mode']=='legacy':
            # LEGACY layout (--disk-layout legacy): the open-world maps balanced against the boot payload into their own
            # volumes, the CHIM world one more volume, every partition payload + 20 % + 16 MiB in 128 MiB steps.
            print('Disk layout: LEGACY (--disk-layout legacy): partitions sized payload + 20 % + 16 MiB in 128 MiB '
                  'steps, open-world maps on volumes of their own',flush=True)
            from world_volumes import pack as pack_world_volumes
            world_images=pack_world_volumes(boot/'id1',out,VERSION,args.xdftool,args.rdbtool,jobs=jobs,
                                           omitted=omitted_maps)
            chim_world={'status':'not_requested'}
            if getattr(args,'chim_world',None):
                with image_store(args, out, jobs) as disk_root:
                    volume,chim_world=add_chim_volume(args.chim_world,boot/'id1',out,len(world_images),args.xdftool,
                                                      frames=chim_frames, disk_root=disk_root)
                world_images.append(volume)
            check_payload_names(boot)
            from world_volumes import partition_mib as planned_mib, planned_partition, write_boot_partition
            payload_bytes=sum(p.stat().st_size for p in boot.rglob('*') if p.is_file())
            partition_mib=planned_mib(payload_bytes)
            boot_paths=[p for p in sorted(boot.rglob('*')) if p.is_file()]
            # The disk-layout gate on the PLAN, before the boot partition or any drive is written: every
            # partition starts below 2 GiB and is below 2 GiB, files well under 2 GiB, drives below 4 GiB
            # (BUILD-WORLD-PARTITION-MOUNT-33). hardfile_groups groups the partitions into drives.
            drive_plans=plan_drives(planned_partition('DH0',[dict(path=p.relative_to(boot).as_posix(),bytes=p.stat().st_size)
                                                             for p in boot_paths],'AMIWIND'),world_images,name=drive_name)
            root_check=write_boot_partition(args.xdftool,part,boot,partition_mib)
            images=None
        else:
            # COMPACT layout (default; tools/layout_plan.py, BUILD-PARTITION-GROWTH-UNGATED-36): the plan the payload
            # preflight made, checked against the staged payload, then every partition written at the same time.
            with image_store(args, out, jobs) as disk_root:
                world_images,chim_world,drive_plans,root_check,boot_paths,layout_record=compact_layout(
                    args,boot,out,part,omitted_maps,chim_frames,layout_settings,jobs,drive_name,
                    shrink={'DH0':payload_sharing['bytes_removed']}, disk_root=disk_root,
                    boot_world_files=boot_world_files)
            images={volume['partition']:volume for volume in world_images}
        if getattr(args,'chim_world',None):
            if getattr(args, 'chim_file_blocks', None):
                chim_world['file_blocks'] = dict(step=args.chim_file_blocks, receipt='chim-file-blocks.json',
                                                 sha256=digest(out/'chim-file-blocks.json'))
            chim_world['removed_legacy']=removed_legacy
            chim_world['legacy_check']=legacy_check
            chim_world['not_on_chim']=not_on_chim
        boot_files=[dict(path=p.relative_to(boot).as_posix(),bytes=p.stat().st_size,sha256=value)
                    for p,value in zip(boot_paths,hash_files(boot_paths,jobs))]
        boot_files.extend(boot_world_files)
        from disk_folders import on_disk, staged_rows
        boot_files=on_disk(boot_files,staged_rows(boot))
        # Every planned drive written (rdbtool), read back and gated again as written: require_mountable and
        # require_disk_layout(drive.name, drive.stat().st_size, checked, partitions); the measured layout goes
        # into build.json.
        layout,drive_receipts,disk_layout=assemble_drives(args.rdbtool,drive_plans,out,part,boot_files,jobs=jobs,run=run,
                                                          images=images)
        # buffers and lookup_blocks: each partition's buffers and its name lookups in header blocks (BUILD-HDF-BUFFERS-32,
        # IMAGE-LOADS-SLOWER-66; world_volumes.assemble_drives)
        layout_record['partitions']=[dict(partition=r['partition'],volume=r.get('volume'),bytes=r['bytes'],
                                          payload_bytes=r['payload_bytes'],free_bytes=r['free_bytes'],
                                          free_share=round(r['free_bytes']/r['bytes'],4),files=r['files'],
                                          buffers=r.get('buffers'),lookup_blocks=r.get('lookup_blocks'))
                                     for r in layout]
        import layout_plan
        if layout_settings['mode']=='compact':
            # The headroom gate as written: every partition keeps its headroom free and none is mostly empty.
            layout_record['headroom_gate']=layout_plan.require_headroom(layout,layout_record['plan'])
        else:
            layout_record['legacy_findings']=legacy_layout_findings(layout,layout_settings)
        if layout_settings.get('single_volume'):
            from chim.single_volume import check_readback
            layout_record['single_volume'] = check_readback(layout, drive_receipts, layout_record['plan'])
        if store_report is not None:
            layout_record['store_blocks'] = store_report
        for kind, report, select in (('model', model_report, modelpack.is_model),
                                     ('sound', sound_report, assetpack.is_sound),
                                     ('area', area_report, assetpack.is_area)):
            if report is not None:
                modelpack.check_rows(report, boot_files, world_images, select, kind)
                layout_record[kind + '_blocks'] = {k: v for k, v in report.items() if k != 'files'}
        if any((store_report, model_report, sound_report, area_report, layout_settings.get('single_volume'))):
            # After the mirrors close, image/boot is logical again. Retain the
            # folder totals of the files actually verified by assemble_drives.
            from size_ledger import physical_boot_groups
            layout_record['boot_groups'] = physical_boot_groups(boot_files, layout)
    for volume in world_images:(out/volume['file']).unlink()
    part.unlink()
    verify_heap_loader_source_receipt(engine_record)
    build_json={
        'version':VERSION,'hands':args.hands,'debug_luma':engine_record.get('debug_luma',False),'actor_ground_audit':actor_acceptance,
        'npc_gallery':gallery_report,'torch_test':torchtest_report,'light_test':lighttest_report,'stats_gym':gym_report,
        'world_scenery':world_scenery_acceptance,
        'world_flora':json.loads((out/'world-flora-staging.json').read_text(encoding='utf-8')) if (out/'world-flora-staging.json').is_file() else {'status':'not_requested'},
        'sky_asset_preparation':sky_asset_preparation,
        'placeholders_allowed':getattr(args,'placeholder_records',[]),
        'guard_torches':guard_torches,
        'night_lighting':night_lighting,
        'hand_metadata':hand_metadata,
        'cell_numbers':{'report':'cell-numbers.json','interior_cells':cell_numbers['interior_cells'],
            'stamped_maps':len(cell_numbers['maps']),'masters_sha256':cell_numbers['masters_sha256']},
        'exterior_sky':{'local_skybox':exterior_sky['local_skybox'],
            'report':str(exterior_sky_path.relative_to(out)),
            'report_sha256':digest(exterior_sky_path),'status':exterior_sky['status'],
            'map_count':len(exterior_sky['maps']),
            'removed_sky_faces':exterior_sky['removed_sky_faces'],
            'unknown_maps_preserved':exterior_sky['unknown_maps_preserved'],
            'shared_resource_source':exterior_sky['shared_resource_source'],
            'shared_resource_sha256':exterior_sky['shared_resource_sha256']},
        'hidden_surface_cull':{'enabled':hidden_surfaces['enabled'],
            'report':str(hidden_surface_path.relative_to(out)),
            'report_sha256':digest(hidden_surface_path),'status':hidden_surfaces['status'],
            'removed_stored_faces':hidden_surfaces['removed_stored_faces'],
            'file_bytes_saved':hidden_surfaces['file_bytes_saved'],
            'acceptance':hidden_surfaces['acceptance']},
        'heap_watcher':heap_watcher,
        'world_map_optimization':{
            'report':optimization_path.name,'report_sha256':digest(optimization_path),
            'map_count':optimization['map_count'],'file_bytes_saved':optimization['file_bytes_saved'],
            'acceptance':optimization['acceptance']},
        'world_map_heap':{
            'status':budget_decision['status'],'budget_policy':budget_decision['policy'],
            'policy_receipt':budget_policy_path.name,'policy_receipt_sha256':digest(budget_policy_path),
            'production_memory_gate_passed':budget_decision['production_memory_gate_passed'],
            'production_memory_gate':budget_decision['production_memory_gate'],
            'temporary_pre_chim_bypass':budget_decision['temporary_pre_chim_bypass'],
            'runtime_validation':'pending','report':world_heap_path.name,
            'report_sha256':digest(world_heap_path),'map_count':world_heap['map_count'],
            'minimum_estimated_clearance_bytes':world_heap['minimum_estimated_clearance_bytes'],
            'baseline_reserve_bytes':world_heap['baseline_reserve_bytes'],
            'safety_headroom_bytes':world_heap['safety_headroom_bytes'],
            'loader_source_sha256':heap_loader_source_sha256,
            'acceptance':world_heap['acceptance']},
        'torch':torch_report,'combat_data':combat_summary(combat_data),'hdf_file':hdf.name,'hdf_files':drive_receipts,'disk_layout':disk_layout,'disk_layout_plan':layout_record,'chim_world':chim_world,
        'default_start':{'profile':'logo-fade-then-main-menu','movie':'intro/amiwind.awv',
            'music_track':groups['title'],'new_game_map':'prison',
            'new_game_movie':'intro/mw_intro.awv' if movie.exists() else None,
            'new_game_music_track':4,
            'new_game_music_source':opening_track['source'] if opening_track else None}
            if not getattr(args, 'miniwind', False) else miniwind_start(getattr(args, 'miniwind_town', None)),
        'hdf_bytes':hdf.stat().st_size,'hdf_sha256':digest(hdf),
        'binary_sha256':digest(boot/'AmiWind'),'bootcheck_sha256':digest(checker),
        'engine_profile':engine_record.get('engine_profile') or {'label':'c','note':'engine receipt predates engine profiles'},
        'fpu_support':fpu_receipt,
        'payload_bytes':sum(p['payload_bytes'] for p in layout),'partitions':layout,
        'media_coverage':{'report':media_coverage_path.name,'sha256':digest(media_coverage_path),
            'categories':media_coverage['categories'],'excluded':media_coverage.get('excluded',[]),
            'catalogue_on_disk':media_coverage.get('catalogue_on_disk',False),
            'payload_sharing':payload_sharing,
            'payload_readback':'passed'},
        'direct_start':direct_start_record,
        'start':start_check,
        'skip_census':getattr(args,'image_skip_census_record',None),
        'excluded_content':(json.loads((out/'excluded-content.json').read_text(encoding='utf-8'))
            if (out/'excluded-content.json').is_file() else stage_excluded_content(boot, excluded)),
        'music_tracks':len(manifest['tracks']),'music_catalogue':music_catalogue,'heap_reservation_bytes':world_heap['heap_budget_bytes'],
        'tested_minimum':False,'filesystem':'DOS1 FFS partitions in legacy-safe RDB HDF drives',
        'legacy_root_check':root_check}
    if getattr(args, 'retired_flags_used', None):
        # A flag retired since CHIM v0.1.0 (tools/retired_flags.py): the image receipt says so loudly.
        build_json['retired_flags_used'] = {'flags': args.retired_flags_used,
            'warning': 'WARNING: DO NOT USE EXCEPT FOR ANTIQUATED REGRESSION PURPOSES (retired since CHIM v0.1.0)'}
        print('RETIRED FLAGS USED: ' + args.retired_flags_used, flush=True)
    if getattr(args, 'image_world_bounds_record', None):
        build_json['world_bounds'] = args.image_world_bounds_record
    if getattr(args, 'image_chim_crossing_record', None):
        build_json['chim_crossing'] = args.image_chim_crossing_record
    if getattr(args, 'image_chim_actor_table_config', None):
        build_json['chim_actor_table_config'] = args.image_chim_actor_table_config
    if getattr(args, 'image_water_plane_config', None):
        build_json['water_plane'] = args.image_water_plane_config
    recipe_record = os.environ.get('AMIWIND_BUILD_RECIPE')
    if recipe_record:
        # The build's recipe (tools/build_recipe.py ENV, set by tools/build.py; never part of a stage key): a reused
        # image step keeps the record of the run that made it (its "run" names that run).
        build_json['build_recipe'] = json.loads(recipe_record)
        # the toolchain the image was made on (tools/toolchain_parity.py image_record): "toolchain" ("reference" or
        # "not reference") and "toolchain_differences", which the release check reads (tools/release_completeness.py)
        build_json.update(build_json['build_recipe'].pop('toolchain', None) or {})
    if getattr(args, 'image_debug_torch_record', None):
        build_json['debug_torch'] = args.image_debug_torch_record
    if getattr(args, 'image_script_catalogue_record', None):
        build_json['script_catalogue'] = args.image_script_catalogue_record
    build_json['player_view'] = {'player_body': not getattr(args, 'no_player_body', False),
                                 'death_retry': not getattr(args, 'no_death_retry', False)}
    if getattr(args, 'miniwind', False):
        build_json['build_type'] = miniwind_receipt(args, out, boot)
    (out/'build.json').write_text(json.dumps(build_json,indent=2)+'\n', newline='\n')
    from emulator_configs import write_configs
    configs = write_configs(hdf, getattr(args, 'kickstart_file', None))
    build_record = json.loads((out/'build.json').read_text(encoding='utf-8'))
    build_record['emulator_configs'] = configs
    (out/'build.json').write_text(json.dumps(build_record,indent=2)+'\n',encoding='utf-8',newline='\n')
    if not actor_acceptance['production_gate_passed']:
        print('PRIVATE TEST image assembled. Production actor gate DID NOT PASS; see actor-ground-acceptance.json.', flush=True)
    from emulator_configs import print_outputs
    print_outputs(hdf)
    build_record = json.loads((out/'build.json').read_text(encoding='utf-8'))
    build_record['entity_tracker'] = entity_tracker
    build_record['world_progress'] = world_progress
    build_record['harvest'] = harvest
    build_record['recorded_stage'] = ({'exception':recorded_stage['exception'],'pin':recorded_stage['pin'],
        'pin_sha256':recorded_stage['pin_sha256'],'files':len(recorded_stage['files']),
        'checks':recorded_stage['checks']} if recorded_stage else {'status':'none'})
    (out/'build.json').write_text(json.dumps(build_record,indent=2)+'\n',encoding='utf-8',newline='\n')
    write_world_coverage(out,'image',getattr(args,'world_coverage',None))

# Experimental engine compile switches by name -> the define (engine/aga/Makefile EXTRA_DEFINES).
# widecoord: positions as 24 bits of 1/256 units, +/-32,768 (engine/aga/src/aw_coord.h, CHIM-FRAME-COORD-RANGE-33).
ENGINE_EXPERIMENTS={'widecoord':'-DAW_EXP_WIDECOORD'}
# Switch names that no longer change the engine, kept so older commands still run: what each means now.
# serialdebug: the serial debug link is compiled in by default (--serial-link in; engine/aga/Makefile SERIAL_LINK,
# docs/EXPERIMENTAL-SERIAL.md, SERIAL-LINK-IN-DEFAULT-BUILD-77).
RETIRED_EXPERIMENTS={'serialdebug':'the serial debug link is compiled in by default (--serial-link in)'}

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    e=sub.add_parser('engine');e.add_argument('--cpu',choices=['68020','68040'],default='68040');e.add_argument('--archive',type=Path,help='Optional legacy provenance check; source is always engine/aga in this repository');e.add_argument('--out',type=Path,required=True);e.add_argument('--sdk',type=Path,required=True);e.add_argument('--vasm',type=Path,help='68000 preflight assembler; defaults to the SDK vasm')
    add_jobs(e)
    e.add_argument('--allow-compiler-warnings',action='store_true',help='Local experiments only: do not fail the build on compiler warnings')
    engine_profile.add_options(e)
    e.add_argument('--check-profiles',action='store_true',help='Gate check: also build every other engine profile (and c with its make variables spelled out) from the same source, each warning-free, link-map- and FPU-checked; recorded in engine-build.json')
    e.add_argument('--engine-experiment',action='append',choices=sorted([*ENGINE_EXPERIMENTS,*RETIRED_EXPERIMENTS]),metavar='NAME',
                   help='EXPERIMENTAL engine compile switch, off by default (docs/EXPERIMENTAL_FLAGS.md): '
                        +', '.join('%s (%s)'%(k,v) for k,v in sorted(ENGINE_EXPERIMENTS.items()))
                        +'; kept so older commands still run, changing nothing: '
                        +', '.join('%s (%s)'%(k,v) for k,v in sorted(RETIRED_EXPERIMENTS.items())))
    e.add_argument('--serial-link',choices=('in','out'),default='in',help="The serial debug link (docs/EXPERIMENTAL-SERIAL.md): in (default) = compiled in, closed until a local step sets its level; out = the minimal engine without it (make SERIAL_LINK=out); recorded in engine-build.json")
    e.add_argument('--coord-range',choices=('wide','narrow'),help="How the engine sends positions (tools/coord_range.py): wide (default, 24 bits of 1/256 units) or narrow (Quake's 1/8-unit shorts, -DAW_COORD_NARROW)")
    e.add_argument('--heap-mb',type=int,metavar='N',help="Game heap (Quake's Hunk) in MiB, exactly as asked (default: the engine source's AMIWIND_HEAP_MB); above the measured safe size one warning, recorded in engine-build.json and printed by the boot check")
    import surface_extent
    e.add_argument('--surface-extent',type=int,choices=surface_extent.SUPPORTED,help="EXPERIMENTAL surface extent limit in texels (tools/surface_extent.py, engine/aga/src/aw_surfext.h): 256 (default, Quake's) or a tested larger value; sizes the load check, the surface cache block and the lightmap scratch; recorded in engine-build.json")
    luma=e.add_mutually_exclusive_group()
    luma.add_argument('--disallow-luma-controls','--no-luma-controls',dest='debug_luma',action='store_false',help='Compile out brightness settings, scaling and menu; retain explanatory console messages')
    luma.add_argument('--interior-brightness','--debug-luma',dest='debug_luma',action='store_true',help='Enable brightness controls (the default); legacy aliases retained')
    e.set_defaults(debug_luma=True)
    i=sub.add_parser('image')
    from hidden_surface_build import add_options as add_hidden_surface_options
    add_hidden_surface_options(i)
    from exterior_sky_build import add_options as add_exterior_sky_options
    add_exterior_sky_options(i)
    i.add_argument('--kickstart-file',type=Path,help='Optional owned ROM for generated local emulator configurations; never bundled or downloaded')
    i.add_argument('--sdk',type=Path,required=True,help='AmigaPorts SDK used to compile the exact target ABI heap profile')
    i.add_argument('--map-budget-policy', choices=['strict', 'warning'], default='strict', help='Explicit private warning policy for modeled reserve allowance only; runtime allocation ceiling and all other gates stay unchanged')
    i.add_argument('--allow-known-actor-ground-findings', type=Path, help='PRIVATE TEST ONLY: accept an exact previously reviewed contact audit; strict production gate remains failed')
    i.add_argument('--accept-known-stair-findings', action='append', default=[], metavar='ID', help='PRIVATE -devN TESTS ONLY: the stair gate records the failures of this known finding (tracker ID, config/known-stair-findings.json) as accepted; refused for rc and final')
    i.add_argument('--data-files',type=Path,required=True,help='Owned original game assets')
    gallery_choice=i.add_mutually_exclusive_group(required=True)
    gallery_choice.add_argument('--gallery-v2',action='store_true',help='NPC Gallery v2.0 (the default): the actors this image holds, listed from its finished maps (tools/gallery_v2.py); nothing baked')
    gallery_choice.add_argument('--gallery',type=Path,help='Verified baked NPC gallery from build_gallery.py (--npc-gallery-method baked)')
    gallery_choice.add_argument('--no-npc-gallery',action='store_true',help='DEBUGGING ONLY: omit inspection gallery, never required game NPCs; gallery commands in game (dbg npcgallery etc.) print a built-without-the-NPC-gallery notice')
    i.add_argument('--live-logs',action='store_true',help='BENCHMARK/DIAGNOSTIC IMAGES: write the engine diagnostic logs (walk-profile.csv, frame-stalls.csv, heap-audit.log, ...) as they happen (aw_logs_live 1), as before BOOT-VOLUME-NOT-VALIDATED-33; default keeps them in memory until Exit game or dbg savelogs')
    i.add_argument('--menu-logo',choices=['gold','legacy'],default='gold',help='Menu logo method: gold (default, name only on the palette gold ramp) or legacy (previous wordmark, whole-palette nearest colours; comparison only)')
    i.add_argument('--intro-captions',type=Path,help='Private JSON title cards; first card becomes a switchable opening overlay')
    i.add_argument('--seyda-terrain-cull',choices=('on','off'),default='on',help='off: convert Seyda Neen without the terrain visual cull (a CHIM build: its Seyda Neen region maps are only a check reference for the frame maps and leave the image)')
    i.add_argument('--seyda-recorded',type=Path,help='Optional: user-provided recorded v0.0.31 Seyda Neen maps (tools/recorded_stage.py, BUILD-SEYDA-REGEN-30), kept byte for byte by every later pass; without it Seyda Neen is converted from the data files')
    i.add_argument('--canonical-land-source',type=Path,help='World-survey terrain-source.npz (survey_vvardenfell.py); required while Seyda terrain culling is enabled')
    i.add_argument('--world-terrain',type=Path,help='Complete validated refined terrain receipt and runtime directory, staged before scenery')
    i.add_argument('--exterior-terrain',type=Path,help='Prebuild ownership terrain receipt, required to bind never-compiled exterior maps at image finalization')
    i.add_argument('--world-scenery',type=Path,help='Complete validated full-world rock and giant-mushroom overlay directory; required except with --miniwind')
    i.add_argument('--miniwind',action='store_true',help='AmiWind "MiniWind" Playtester Build (tools/miniwind.py; tools/build.py --miniwind): a PARTIAL-AREA test image of Balmora on CHIM; private -devN versions only')
    i.add_argument('--miniwind-features',help='With --miniwind: the boot notice feature line tools/build.py generated from its stage plan ("FEATURES ONLY: ...")')
    i.add_argument('--miniwind-description',help='With --miniwind: optional "Scene:" line of the startup screen')
    i.add_argument('--miniwind-boot',metavar='CMD[;CMD]',help='With --miniwind: dbg commands run once on arrival')
    i.add_argument('--halloween',action='store_true',help='The Halloween scene\'s cast (tools/halloween_cast.py; dbg halloween, aw bench halloween)')
    i.add_argument('--custom-ost','--halloween-soundtrack',dest='custom_ost',type=Path,metavar='FILE',help='The custom OST slot: the user\'s own audio or video file, its audio converted into this image\'s music (also AMIWIND_CUSTOM_OST; docs/HALLOWEEN.md)')
    i.add_argument('--miniwind-town',help='With --miniwind: the town the image holds and boots into (default balmora)')
    i.add_argument('--miniwind-map-inspection',action='store_true',help='With --miniwind: direct inspection with god, noclip and debug HUD')
    i.add_argument('--miniwind-debug',action='store_true',help='With --miniwind: a DEBUG ONLY image, not a playtest')
    i.add_argument('--default-draw-distance',type=int,help='DEBUG ONLY (--miniwind-debug): the starting draw distance, '
                   '128..540 (default 300)')
    i.add_argument('--miniwind-scope',choices=('full','exterior','interior'),help='With --miniwind: full (default; Balmora exterior and interiors), exterior (the Balmora exterior only; implies --no-npc-gallery) or interior (the start room of an interior:<cell> start only)')
    i.add_argument('--world-flora',type=Path,help='Complete validated private world vegetation overlay; preserves rock/mushroom inputs')
    i.add_argument('--harvest',type=Path,help='Harvest source from harvest_build.py prepare (builder step harvest); the builder default')
    i.add_argument('--hand-catalog',type=Path,help='Per-race first-person hand catalogue from prepare_hand_catalog.py --runtime-palette; the builder default')
    i.add_argument('--mwscript',type=Path,help='The compiled game scripts from prepare_mwscript.py (id1/mwscript.awm; docs/MWSCRIPT_BYTECODE.md); the builder default')
    i.add_argument('--item-models',type=Path,help='The item model table from prepare_item_models.py (id1/progs/items/: every item world model, keyed by mesh path); the builder default')
    i.add_argument('--chargen',type=Path,help='The class questions from prepare_chargen.py (id1/character/questions.awq); the builder default')
    i.add_argument('--books',type=Path,help='The book texts from prepare_books.py (id1/books.awb: the reader\'s readable books); the builder default')
    i.add_argument('--focus',type=Path,help='The focus table from prepare_focus.py (id1/focus.awf: the framed box of placed things); the builder default')
    i.add_argument('--chim-actor-table', choices=('off', 'on'), default='off',
                   help='write the CHIM actor table (maps/chim-actors.cca: every exterior NPC and creature reference, '
                        'for the type 1 window; CHIM-EXTERIOR-ACTORS-MISSING-46); off (the default of this step): none; '
                        'build.py passes on by default since v0.0.47')
    i.add_argument('--actor-library', type=Path,
                   help='With --chim-actor-table on or --chim-region-actors on: the actor library stage '
                        '(tools/actor_library.py): its models are installed and named by the actor table and the '
                        'region frame maps')
    i.add_argument('--chim-sol-world', type=Path, default=None,
                   help='TEST BUILDS ONLY (tools/build.py --chim-sol-test): the Bloodmoon layer\'s CHIM world '
                        '(run/chim-sol) into the image as the store chimsol, one frame map sol<cell> per '
                        'frame (tools/chim/sol_test.py); off by default')
    i.add_argument('--chim-layer-world', action='append', default=None, metavar='STORE=WORLD',
                   help='A selected expansion layer\'s CHIM world (run/chim-layer-<layer>) into the image as its own '
                        'store (chimsol: Bloodmoon, chimiti: Tribunal; tools/chim/layer_stores.py); given by '
                        'tools/build.py for each selected layer the plan builds, none with --no-dlc')
    i.add_argument('--chim-sol-alt', action='append', default=None, metavar='METHOD=WORLD',
                   help='TEST BUILDS ONLY, with --chim-sol-world: another build of the same Solstheim frames whose models '
                        'go into the store as the alternative models of aw_tree_crowns METHOD (tools/chim/alt_models.py)')
    i.add_argument('--chim-region-actors', choices=('off', 'on'), default='off',
                   help='EXPERIMENTAL: the CHIM region frame maps place every exterior NPC and creature reference of '
                        'their cells at its authored spot, grounded as the towns\' residents '
                        '(tools/chim/region_actors.py, CHIM-EXTERIOR-ACTORS-MISSING-46; needs --actor-library); off '
                        '(the default): no actor rows')
    from chim.filepack import add_option
    add_option(i)
    i.add_argument('--chim-world',type=Path,help='CHIM world (tools/chim_build.py output: chim/, chim-receipt.json, '
                   'chim-validate.json, chim-stats.json), added as one more world volume; tools/build.py --builder chim')
    i.add_argument('--chim-lighting-type',default=None,help='With --chim-world: the CHIM lighting type (tools/chim/light_types.py); it selects the night lamp table classes (none: empty, lamps: the warm lamp classes, hybrid: every class that adds light); default: the legacy lamp table')
    i.add_argument('--town-flora-source-index',type=Path,help='Exact original Seyda scenery reference bindings for flora installation')
    i.add_argument('--town-flora-scene-report',type=Path,help='Original alias conversion model mapping; required with --world-flora')
    i.add_argument('--chim-rooms',dest='chim_rooms',type=Path,action='append',default=[],
                   help='The listed rooms of a CHIM-native town (tools/chim_rooms.py output), repeatable: their maps, '
                        'residents and room door banks, and the town door bank with the doors into them, installed '
                        'before the --chim-town outputs (BUILD-MINIWIND-ARENA-PIT-REFUSED-36)')
    i.add_argument('--chim-interiors',dest='chim_interiors',type=Path,default=None,
                   help='CHIM rooms (tools/chim/interior.py output; EXPERIMENTAL, docs/chim/INTERIOR_STORE.md): the '
                        'interior store and every room map the image holds made into its CHIM room map')
    i.add_argument('--chim-room-batches',dest='chim_room_batches',type=Path,default=None,
                   help='Interior rooms by batch (tools/chim_room_batches.py output; EXPERIMENTAL, --room-batches): their '
                        'room maps, residents and door banks installed after the CHIM towns; every door of a batch room '
                        'linked both ways once the frame maps are written (tools/room_batches.py link_banks)')
    i.add_argument('--presented-receipt',dest='presented_receipt',type=Path,default=None,
                   help='The presented-data stage\'s receipt (tools/presented_data.py, presented-data.json), given by '
                        'tools/build.py only when that stage runs: Mournhold\'s districts as exterior cell blocks '
                        '(MOURNHOLD-EXTERIOR-CELLS-66); with --presented-cells, the doors, dbg tp\'s arrivals and the '
                        'jail\'s markers of the districts whose whole block this build converts are read where the '
                        'presented world has them (tools/presented_exterior.py build_places)')
    i.add_argument('--presented-cells',dest='presented_cells',default='',
                   help='The CHIM cells the build converts ("x,y:k ..." as the chim stage takes them), with '
                        '--presented-receipt')
    i.add_argument('--chim-town',dest='chim_town',type=Path,action='append',default=[],
                   help='A CHIM town made from the game data (tools/chim_town.py output), repeatable: its residents, '
                        'region table and door bank are installed and its CHIM frame map takes its entities; the '
                        'town has no legacy region maps (CHIM-LEGACY-CHAIN-33)')
    i.add_argument('--retired-flags-used',metavar='TEXT',help='Set by tools/build.py when the build uses a flag retired '
                   'since CHIM v0.1.0 (tools/retired_flags.py): recorded in build.json retired_flags_used and printed loudly')
    i.add_argument('--night-lamp-lightmaps',action='store_true',help='EXPERIMENTAL (off by default): bake night-lamp '
                   'lightmaps (lightstyle 32) into the rebuilt Balmora cores (tools/lamp_lightmaps.py, prototype)')
    i.add_argument('--balmora-cache',type=Path,help='Complete owned Balmora preparation cache for measured layout repair before final actor/heap audits')
    i.add_argument('--town-scenery',type=Path,help='Seyda Neen scenery (prepare_scenery.py output) for the night window table; defaults to the directory of --town-flora-source-index')
    i.add_argument('--balmora-scenery',type=Path,help='Balmora scenery (the Balmora cache scenery/) for the night window table; defaults to --balmora-cache/scenery')
    add_vis_option(i)
    add_jobs(i)
    i.add_argument('--bootcheck',type=Path,help='Defaults to AmiWindCheck beside the engine binary')
    i.add_argument('--amiga-libs',type=Path,help='Optional folder from your own Workbench/accelerator installation; '
                   'its 68040.library/68060.library (in DIR or DIR/LIBS) go into LIBS: and are opened at boot. '
                   'See docs/FPU_SUPPORT_LIBRARY.md')
    i.add_argument('--workbench-icon',choices=('off','requester','launch'),default='launch',
                   help='Icon on the boot volume for Workbench users (docs/WORKBENCH_ICON.md): launch (default: starts '
                   'the game from Workbench), requester (says to boot from the disk) or off')
    i.add_argument('--amiga-libs-policy',choices=known_inputs.POLICIES,default='warn',
                   help='warn (default): unknown builds used with a warning, invalid files not used; '
                   'fail: an invalid file stops the build; require-known: only known builds (docs/KNOWN_INPUTS.md)')
    i.add_argument('--entity-baseline',type=Path,help="Previous build's entity-tracker.json; placements lost against it stop the build")
    i.add_argument('--allow-placeholder',action='append',default=[],metavar='NAME',help='TEST BUILDS ONLY: let this named stand-in asset ship (tools/placeholder_policy.py NAMES); refused for release candidates and finals')
    i.add_argument('--accept-entity-loss',help='Recorded reason that makes an intended entity loss pass the --entity-baseline gate')
    for name in ['scene','media','engine','out','qcc','qbsp','vis','light','xdftool','rdbtool']:i.add_argument('--'+name,type=Path,required=True)
    i.add_argument('--music',type=Path,help='Converted soundtrack (prepare_music.py); required unless --exclude music')
    i.add_argument('--talk',type=Path,help='The talk stage\'s folder (tools/talk_pack.py): its talk.awt, the original heads\' '
                   'Talk morph for the skeletal NPCs\' mouths, goes into the image (NPC-TALK-MOUTH-STILL-69)')
    i.add_argument('--file-aliases',action='store_true',
                   help='build.py --file-aliases on (its default since v0.0.47): store byte-identical models, sounds, sprites and tags '
                        'once, the other names in id1/file-aliases.txt (tools/payload_share.py, IMAGE-DUPLICATE-FILES-46)')
    i.add_argument('--shared-skins',action='store_true',
                   help='build.py --shared-skins on (its default since v0.0.47): store a skin several actor models repeat once in '
                        'progs/skins/ (tools/payload_share.py, IMAGE-ACTOR-SKIN-REPEATS-46)')
    i.add_argument('--shared-shapes',action='store_true',
                   help='build.py --shared-shapes on (its default since v0.0.63): store the texture coordinates and triangles '
                        'several actor models repeat once in progs/shapes/ (tools/payload_share.py, IMAGE-BIGGER-THAN-ORIGINAL-62)')
    i.add_argument('--skin-tiles',action='store_true',
                   help='EXPERIMENTAL (build.py --skin-tiles on, off by default): cut the actor skins into 16x16 tiles '
                        'stored once in progs/tiles/, each model keeping a table of tile numbers (tools/payload_share.py, '
                        'IMAGE-BIGGER-THAN-ORIGINAL-62)')
    i.add_argument('--media-catalogue',action='store_true',
                   help='DEBUGGING ONLY (build.py --media-catalogue on): also put the media catalogue (the media coverage '
                        'report, about 64 MB) on the boot disk as id1/media/catalogue.json. Nothing in the game reads it; '
                        'by default it stays beside the image as media-coverage.json (IMAGE-MEDIA-CATALOGUE-ON-DISK-46)')
    i.add_argument('--disk-layout',choices=('compact','legacy'),default=None,
                   help='compact (default, config/build-defaults.json disk_layout): the fewest partitions the payload '
                        'needs, each sized from its payload + headroom (tools/layout_plan.py); legacy: the earlier '
                        'layout (open-world maps on volumes of their own, payload + 20 %% + 16 MiB in 128 MiB steps)')
    i.add_argument('--partition-headroom-mib',type=int,default=None,metavar='MIB',
                   help='Free space each partition keeps (default 100, config partition_headroom_mib)')
    i.add_argument('--boot-partition-headroom-mib',type=int,default=None,metavar='MIB',
                   help='Free space the boot partition DH0 keeps for saves and settings (default: the partition '
                        'headroom, config boot_partition_headroom_mib)')
    i.add_argument('--payload-preflight-only',action='store_true',help='Read only: run the payload preflight of the image step (tools/payload_preflight.py) on the already staged payload in --out and stop')
    i.add_argument('--direct-start',metavar='START',
                   help='Quick test build (-devN only): boot straight into START (tools/direct_start.py forms); '
                        'resolved against the final maps and written to id1/miniwind.txt')
    i.add_argument('--quick-character',metavar='RACE,CLASS[,NAME]',
                   help='The ready-made character of the quick start (default: the Hors preset)')
    i.add_argument('--skip-census',action='store_true',
                   help='Quick test builds (-devN only): New Game makes the character on the quick character '
                        'screen, without the ship and the census (aw_skip_census 1 in default-game.cfg)')
    i.add_argument('--world-bounds',action='store_true',
                   help='The sea near the edge of the open world carries the player along it and back in '
                        '(aw_world_bounds 1 in default-game.cfg; tools/world_bounds.py, docs/WORLD_BOUNDS.md)')
    i.add_argument('--chim-crossing',choices=('0','1'),default='0',
                   help='1: the image starts with type 1 cell crossings ("chim crossing 1" in default-game.cfg; '
                        'tools/chim_crossing.py, docs/chim/CELL_CROSSINGS.md; build.py passes 1 by default since '
                        'v0.0.47); 0: nothing written')
    i.add_argument('--no-player-body',action='store_true',
                   help="No player body for the third-person view (tools/prepare_player_view.py; build.py --player-body off)")
    i.add_argument('--no-death-retry',action='store_true',
                   help='No quick retry after a lost fight (aw_death_retry 0 in default-game.cfg; build.py --death-retry off)')
    i.add_argument('--exclude',metavar='GROUP[,GROUP...]',
                   help='DEBUGGING ONLY (quick test builds, -devN only): content groups the builder left out '
                        '(tools/build_exclusions.py); written to id1/excluded-content.txt for the game')
    for parser in (e,i):
        parser.add_argument('--hands',choices=['3d','sprites'],default='3d',help='Compile-time first-person renderer; retain both conversion paths')
        parser.add_argument('--world-coverage',type=Path,help='Optional normalized world coverage evidence bound to this exact build; absent evidence is reported as unknown')
    import world_estimate
    w=sub.add_parser('estimate',help='Estimate every world map from your own Morrowind files (docs/WORLD_ESTIMATE.md)')
    world_estimate.add_estimate_options(w)
    c=sub.add_parser('estimate-calibrate',help='Refit the world estimate from maps converted by estimate --sample-convert')
    world_estimate.add_calibrate_options(c)
    import asset_census
    a=sub.add_parser('census',help='Asset census for the world streamer from your own Morrowind files (docs/ASSET_CENSUS.md)')
    asset_census.add_census_options(a)
    args=p.parse_args()
    import build_profile;build_profile.instrument('build_aga '+args.action)  # sub-stage timers (docs/BUILD_PROFILE.md)
    if args.action=='census':
        if args.jobs==0:
            from build_jobs import resolve_jobs
            args.jobs=resolve_jobs(None)
        try:return asset_census.census(args)
        except (OSError,ValueError) as exc:p.exit(1,f'Error: {exc}\n')
    if args.action in ('estimate','estimate-calibrate'):
        args=world_estimate.resolve(args)
        try:return (world_estimate.estimate if args.action=='estimate' else world_estimate.calibrate)(args)
        except (OSError,ValueError,subprocess.CalledProcessError) as exc:p.exit(1,f'Error: {exc}\n')
    # Resolve executables before subprocess cwd changes.
    for name in ['qcc','qbsp','vis','light','xdftool','rdbtool','engine','bootcheck']:
        if getattr(args,name,None) is not None:setattr(args,name,getattr(args,name).resolve())
    try:(engine if args.action=='engine' else image)(args)
    except (OSError,ValueError,subprocess.CalledProcessError) as exc:p.exit(1,f'Error: {exc}\n')
if __name__=='__main__':raise SystemExit(main())
