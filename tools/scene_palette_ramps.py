# SPDX-License-Identifier: GPL-3.0-only
"""The scene palette's two ramps, checked in the first minutes of a build (BUILD-PALETTE-RAMP-PILLOW-VERSION-75;
docs/PALETTE_PER_AREA.md "The ramps and the Pillow version").

tools/prepare_quake.py scene_palette quantizes the scene's sampled texture colours to 224 entries, then writes the
ice ramp (config/scene-palette-ramp.json) and the dark red ramp (config/scene-palette-red-ramp.json) over their 16
entries each. The entries were chosen on one sampled palette, the measured one, whose SHA-256 both files record, and
the ramps are written only on it: other sampled colours make the scene step leave the ramps out, and the image step
refuses the palette in the last stage of the build (palette_sets.install). Up to v0.0.75 the colours were decoded,
resampled and quantized with Pillow, and Pillow 13.0.0 resampled differently and lost both ramps. Since v0.0.76 every
step that makes the palette is the builder's own and gives Pillow 12.3.0's results with any Pillow: the texture
decoder (tools/texture_decode.py), the two resamplings (tools/resample.py) and the median cut (tools/median_cut.py).
Pillow still remaps the textures and the light table onto the palette. This module stops a build that would differ
in its first minutes:

- fingerprint(): the operations the scene palette and the textures pass through (the builder's decoder, its two
  resamplings and its median cut, and Pillow's remap onto a palette), run on made-up inputs and hashed; REFERENCE
  holds their results with the reference Pillow (REFERENCE_PILLOW, which tools/build_dependencies.py pins).
- the builder's early checks (tools/build_preflight.py EARLY_CHECKS): inputs (the fingerprint against REFERENCE, before
  any stage), stored (the palette of a scene stage this build takes from an earlier run) and after:scene (the palette
  the scene stage has just made, about three minutes into a build from nothing): a palette without every ramp entry, or
  a Pillow whose operations give other results, stops the build with what to do.
- the frozen palette (since v0.0.76): the reference holds the scene palette's SHA-256 and one SHA-256 per step
  that makes it (tools/scene_palette_steps.py: the texture selection, the decoder, the builder's own resampling, the
  sampling, the colour picker, the fixed entries and the ramps). A palette that is not the frozen one stops the build
  at the same moments as above; the check then measures the steps again from the run folder and names the first step
  that gave other results, and what to do about it.
- report_lines(): the build report's lines on the Pillow in use and what it means for the palette and the textures.

No colour sampled from the game is kept in the source tree: the ramps' own files hold the only colours. numpy and
Pillow are imported inside the functions that use them; the module itself needs neither.
"""
import hashlib
import json
from pathlib import Path

SAMPLED = 224                    # entries 0..223 are the sampled colours; 224..255 the fog grey, the cream and black
SAMPLED_BYTES = SAMPLED * 3
STAGE, STAGE_OUTPUT = 'scene', 'alias-scene'         # tools/build.py: the scene stage writes RUN/alias-scene
PALETTE_FILE = 'id1/gfx/palette.lmp'
REPORT_FILE = 'scene-report.json'
# The reference Pillow and its operations' results (fingerprint(), made-up inputs only; measured with Pillow 12.3.0
# and NumPy 2.5.3, 22 December 2026) are the reference manifest's, tools/build-reference.json ("packages" and
# "fingerprints"), which tools/toolchain_parity.py holds every image build to at its start; tools/build_dependencies.py
# pins the version. A changed operation shows as another hash.
_MANIFEST = json.loads(Path(__file__).with_name('build-reference.json').read_text(encoding='utf-8'))
REFERENCE_PILLOW = _MANIFEST['packages']['Pillow']
REFERENCE = dict(_MANIFEST['fingerprints']['Pillow'])
OPERATIONS = {
    'dds-dxt1': 'the builder\'s own DXT1 texture decoder',
    'dds-dxt5': 'the builder\'s own DXT5 texture decoder',
    'thumbnail-lanczos': 'the builder\'s own LANCZOS resampling of the scenery textures',
    'resize-box': 'the builder\'s own BOX resampling of the ground textures',
    'quantize-224': 'the builder\'s own median cut (224 colours)',
    'remap-palette': 'the remap of colours onto a palette (the textures, the light table)',
}
# the builder's own operations (Pillow 12.3.0's results with any Pillow): a difference there is the builder's or the
# machine's (for the resampling, the C library's sine in the filter weights), never cured by another Pillow; the remap
# is Pillow's and does not touch the palette itself, only the textures and the light table made on it
OWN_OPERATIONS = ('dds-dxt1', 'dds-dxt5', 'thumbnail-lanczos', 'resize-box', 'quantize-224')
GUIDE = 'docs/LINUX_BUILD.md, "The build stopped"'
# how a build gets the reference Pillow: --install-dependencies installs the pinned list (tools/install_dependencies.py)
# even over another installed version; --autoinstall only installs what is missing. No file name in these texts: a
# constant naming a repository file makes that file part of the stage keys of the code that reaches it.
INSTALL = ('run the builder once with --install-dependencies, which installs it into the builder\'s own environment, '
           'or use the builder Docker image made from this version')


# ---------------------------------------------------------------- the ramps on a palette

def rows(ramps):
    """[(index, (r, g, b), ramp name)] of RAMPS in the order they are written (prepare_quake.palette_ramps)."""
    out = []
    for ramp in ramps:
        name = ramp.get('name', 'ice')
        out += [(int(row['index']), tuple(int(v) for v in row['rgb']), name) for row in ramp['entries']]
    return out


def missing(palette, ramps):
    """[(index, (r, g, b), ramp name)] of the ramp entries PALETTE (768 values or bytes) does not hold."""
    values = list(palette)
    return [(index, rgb, name) for index, rgb, name in rows(ramps) if tuple(values[index * 3:index * 3 + 3]) != rgb]


def pillow():
    """The installed Pillow's version, None without one."""
    try:
        import importlib.metadata
        return importlib.metadata.version('Pillow')
    except Exception:  # noqa: BLE001 - no record: ask the module
        try:
            import PIL
            return PIL.__version__
        except Exception:  # noqa: BLE001
            return None


# ---------------------------------------------------------------- the Pillow operations the palette passes through

def _noise(count, seed):
    """COUNT bytes of a fixed integer hash sequence: the same on every machine and every NumPy (made-up data)."""
    import numpy as np
    mask = np.uint64(0xffffffff)
    x = (np.arange(count, dtype=np.uint64) * np.uint64(2654435761) + np.uint64(seed)) & mask
    x ^= x >> np.uint64(15)
    x = (x * np.uint64(2246822519)) & mask
    x ^= x >> np.uint64(13)
    x = (x * np.uint64(3266489917)) & mask
    x ^= x >> np.uint64(16)
    return (x >> np.uint64(24)).astype(np.uint8)


def _dds(fourcc, width, height, blocks):
    """A DDS file of compressed BLOCKS (a 124-byte header, no mip levels)."""
    import struct
    block = 8 if fourcc == b'DXT1' else 16
    header = struct.pack('<4s7I44s8I5I', b'DDS ', 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x80000, height, width,
                         (width // 4) * (height // 4) * block, 0, 0, bytes(44),
                         32, 0x4, int.from_bytes(fourcc, 'little'), 0, 0, 0, 0, 0,
                         0x1000, 0, 0, 0, 0)
    return header + bytes(blocks)


def samples():
    """The made-up colours the quantizer runs on: 262,144 colours of the fixed sequence (more than the quantizer's
    65,536 distinct colours, so its colour reduction runs as on the real samples) and a warm ramp."""
    import numpy as np
    noise = _noise(196608 * 3, 76).reshape(-1, 3)
    level = np.arange(65536, dtype=np.uint32)
    warm = np.stack([(level * 7) % 256, (level * 5) % 200, (level * 3) % 150], axis=1).astype(np.uint8)
    return np.concatenate([noise, warm])


def fingerprint():
    """{'pillow': version, 'numpy': version, 'operations': {name: SHA-256 of its result}} of every operation of
    OPERATIONS, each on made-up inputs as the scenery and scene stages call it (tools/prepare_scenery.py export_refs,
    tools/prepare_quake.py prepare, ground_copy and scene_palette, colormap_bytes). Under a second."""
    import numpy as np
    from PIL import Image
    from median_cut import median_cut
    from resample import resize_box, thumbnail_rgba
    from texture_decode import decode_rgba
    digest = lambda data: hashlib.sha256(bytes(data)).hexdigest()     # noqa: E731
    result = {}
    # the builder's own decoder (Pillow 12.3.0's Image.open(...).convert('RGBA') results)
    for name, fourcc, size in (('dds-dxt1', b'DXT1', 8), ('dds-dxt5', b'DXT5', 16)):
        raw = _dds(fourcc, 16, 16, _noise(16 * size, len(name) * 7919 + size))
        result[name] = digest(decode_rgba(raw).tobytes())
    # the scenery stage's 64-pixel thumbnails of RGBA textures (the builder's own LANCZOS thumbnail): square, flat and
    # small (256 x 256, 256 x 128, 96 x 80); half of the texels opaque as on most textures, half with alpha
    # (resampled premultiplied). The same results as Pillow 12.3.0's image.thumbnail((64, 64), LANCZOS).
    lanczos = []
    for width, height, seed in ((256, 256, 3), (256, 128, 4), (96, 80, 6)):
        pixels = _noise(width * height * 4, seed).reshape(-1, 4)
        pixels[::2, 3] = 255
        lanczos.append(np.ascontiguousarray(thumbnail_rgba(pixels.reshape(height, width, 4), (64, 64))).tobytes())
    result['thumbnail-lanczos'] = digest(b''.join(lanczos))
    # the scene stage's 32 x 32 ground copies (the builder's own BOX resampling; Pillow 12.3.0's resize BOX results)
    ground = _noise(64 * 64 * 3, 5).reshape(64, 64, 3)
    result['resize-box'] = digest(np.ascontiguousarray(resize_box(ground, (32, 32))).tobytes())
    # the builder's own median cut (Pillow 12.3.0's quantize(colors=224) results)
    palette = median_cut(samples(), SAMPLED)[:SAMPLED_BYTES]
    result['quantize-224'] = digest(palette)
    full = palette + [0] * (768 - len(palette))
    pal = Image.new('P', (1, 1))
    pal.putpalette(full)
    colours = Image.frombytes('RGB', (64, 64), _noise(64 * 64 * 3, 11).tobytes())
    result['remap-palette'] = digest(colours.quantize(palette=pal, dither=Image.Dither.NONE).tobytes())
    return {'pillow': pillow(), 'numpy': np.__version__, 'operations': result}


def differing(found, reference=None):
    """The OPERATIONS whose result in FOUND (fingerprint()) is not the reference one, in OPERATIONS order."""
    reference = REFERENCE if reference is None else reference
    ops = (found or {}).get('operations') or {}
    return [name for name in OPERATIONS if ops.get(name) != reference.get(name)]


def split(names):
    """(Pillow's operations, the builder's own) among NAMES, in OPERATIONS order."""
    return [n for n in names if n not in OWN_OPERATIONS], [n for n in names if n in OWN_OPERATIONS]


def verdict_lines(found, reference=None):
    """What FOUND (fingerprint()) means for the scene palette, in plain lines (the build's log)."""
    names = differing(found, reference)
    version = (found or {}).get('pillow') or 'not installed'
    if not names:
        return ['The builder\'s own decoder, resampling and median cut, and Pillow %s\'s remap onto a palette, give '
                'the reference results in all %d operations the scene palette and the textures pass through: with '
                'the reference game data the scene palette is the measured one, its ramps written as measured.'
                % (version, len(OPERATIONS))]
    theirs, own = split(names)
    lines = []
    if theirs:
        lines.append('Pillow %s (the reference is %s) gives other results than the reference in %s: the scene '
                     'palette is the builder\'s own and keeps its ramps, but the textures and the light table made on '
                     'it would not be the reference build\'s.'
                     % (version, REFERENCE_PILLOW, ', '.join(OPERATIONS[n] for n in theirs)))
    if own:
        lines.append('%s give%s other results than the reference on this machine: the scene palette would not be '
                     'the measured one and would lack its ice and dark red ramps. Another Pillow does not change '
                     'this; it is a fault of the builder or of this machine (for the resampling, the C library\'s '
                     'sine in the filter weights).'
                     % (_capital(' and '.join(OPERATIONS[n] for n in own)), '' if len(own) > 1 else 's'))
    return lines


def _capital(text):
    return text[:1].upper() + text[1:]


# ---------------------------------------------------------------- the builder's early checks

SETUP_MODES = ('install_dependencies', 'install_sdk', 'versions')   # build.py NO_CONVERSION_MODES that run before the tools


def _ramps():
    from prepare_quake import palette_ramps
    return palette_ramps()


def early(context):
    """Phase inputs: the ramp files, and the Pillow operations the scene palette passes through against the reference:
    a problem (the build stops before any stage) when they differ, unless the build gives the whole palette with
    --palette (then nothing is sampled). Stores the verdict on the build's options (scene_palette_check) for the build
    report. Not run in a setup mode (--install-dependencies, --install-sdk, --versions; build.py NO_CONVERSION_MODES):
    those run before the tools exist, and the packages this check measures are the ones they install
    (tests/test_build_bootstrap_imports.py); every build that converts runs it."""
    args = context.args
    if args is not None and any(getattr(args, mode, False) for mode in SETUP_MODES):
        context.log('  not run in a setup mode: the Python packages it measures are not installed yet; the build runs it')
        return []
    try:
        ramps = _ramps()
    except (OSError, ValueError, KeyError) as exc:
        return ['the scene palette ramps cannot be read (%s); see %s' % (exc, GUIDE)]
    if not rows(ramps):
        return ['the scene palette ramp files hold no entries; see %s' % GUIDE]
    try:
        found = fingerprint()
    except ModuleNotFoundError:
        raise                     # a missing package: the early checks name it and what installs it
    except Exception as exc:  # noqa: BLE001 - an operation that does not run is this check's problem, named
        return ['the operations the scene palette and the textures pass through do not run with Pillow %s (%s: %s); '
                'build with Pillow %s: %s, or report it with this log (%s)'
                % (pillow() or 'not installed', type(exc).__name__, str(exc).strip()[:200] or '-', REFERENCE_PILLOW,
                   INSTALL, GUIDE)]
    names = differing(found)
    theirs, own = split(names)
    given = getattr(context.args, 'palette', None) if context.args is not None else None
    if context.args is not None:
        context.args.scene_palette_check = {'pillow': found['pillow'], 'reference': REFERENCE_PILLOW,
                                            'differs': names, 'palette_given': bool(given)}
    for line in verdict_lines(found):
        context.log('  ' + line)
    if not names:
        return []
    if given:
        context.log('  the whole palette is given with --palette, so no colour is sampled and the ramps are the given '
                    'palette\'s own; the textures are still remapped with this Pillow')
        return []
    problems = []
    if theirs:
        problems.append('Pillow %s gives other results than the reference %s in %s: the textures and the light '
                        'table this build would make on the scene palette are not the reference build\'s (the '
                        'palette itself is the builder\'s own and keeps its ramps). Build with Pillow %s: %s (%s)'
                        % (found['pillow'] or 'not installed', REFERENCE_PILLOW,
                           ', '.join(OPERATIONS[n] for n in theirs), REFERENCE_PILLOW, INSTALL, GUIDE))
    if own:
        problems.append('%s give%s other results than the reference on this machine: the scene palette this build '
                        'would make lacks its ice and dark red ramps, and the image step would refuse it in the last '
                        'stage. Another Pillow does not change this: it is a fault of the builder or of this '
                        'machine (for the resampling, the C library\'s sine in the filter weights); report it with '
                        'this log, or give the whole palette with --palette (%s)'
                        % (_capital(' and '.join(OPERATIONS[n] for n in own)), '' if len(own) > 1 else 's', GUIDE))
    return problems


def ramps_digest(ramps):
    """SHA-256 of the ramps' entries (name, index, colour, in order): the reference records the ramps it was measured
    with, so a changed ramp file is seen before a build."""
    rows = [[ramp.get('name', 'ice'), row['index'], list(row['rgb'])] for ramp in ramps for row in ramp['entries']]
    return hashlib.sha256(json.dumps(rows, separators=(',', ':')).encode('ascii')).hexdigest()


def frozen_reference():
    """The frozen scene palette: its SHA-256, the colour picker's, and each step's (tools/scene_palette_steps.py), as
    measured on the reference build with the reference game data."""
    path = Path(__file__).resolve().parents[1] / 'config' / 'scene-palette-reference.json'
    return json.loads(path.read_text(encoding='utf-8'))


def _short(digest):
    return (digest or 'not recorded')[:16]


def step_cause(step):
    """What a difference first seen at STEP (tools/scene_palette_steps.py STEPS) means, and what to do."""
    if step == 'selection':
        return ('the scene samples other textures, or other bytes of them: the game data is not the reference game '
                'data (the build\'s --check lists what it found), or the builder\'s scenery or ground selection has '
                'changed, which needs the ramps chosen again on the new palette and the reference measured again '
                '(docs/PALETTE_PER_AREA.md, "The frozen scene palette")')
    if step in ('decoded', 'resampled', 'samples', 'sampled_palette'):
        return ('this is the builder\'s own code (its decoder, resampling, sampling and median cut give Pillow %s\'s '
                'results on every machine by design): another Pillow does not change it; report it with this log, '
                'or give the whole palette with --palette' % REFERENCE_PILLOW)
    if step == 'palette':
        return ('the sampled colours are the reference ones, so the fixed entries or the ramp files differ from the '
                'ones the reference was measured with: a changed ramp needs the reference measured again '
                '(docs/PALETTE_PER_AREA.md, "The frozen scene palette")')
    return 'the steps could not be measured again from the run folder (%s)'


def palette_file_problems(folder, ramps=None, reference=None, measure=None):
    """[problem] of the scene palette in a scene stage's output FOLDER (RUN/alias-scene): the frozen palette with every
    ramp entry, unless the palette was given whole with --palette (the scene report's palette_source: it owns every
    entry). A palette that is not the frozen one names the first step that gave other results: its steps measured
    again from the run folder (MEASURE, default tools/scene_palette_steps.py measure) against REFERENCE (default
    frozen_reference()). None when the folder holds no palette."""
    from scene_palette_steps import STEPS, first_difference
    folder = Path(folder)
    path = folder / PALETTE_FILE
    if not path.is_file():
        return None
    try:
        report = json.loads((folder / REPORT_FILE).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        report = {}
    if isinstance(report, dict) and report.get('palette_source'):
        return []
    raw = path.read_bytes()
    if len(raw) != 768:
        return ['%s is %d bytes, not 768' % (path.name, len(raw))]
    reference = frozen_reference() if reference is None else reference
    found = hashlib.sha256(raw).hexdigest()
    lost = missing(raw, _ramps() if ramps is None else ramps)
    if found == reference['palette_sha256'] and not lost:
        return []
    if measure is None:
        from scene_palette_steps import measure
    try:
        recorded, failure = measure(folder.parent, raw)['steps'], None
    except Exception as exc:  # noqa: BLE001 - the stop stands; only the step stays unnamed, with the reason
        recorded, failure = {}, '%s: %s' % (type(exc).__name__, str(exc).strip()[:200] or '-')
    steps = dict(recorded, palette=found)
    frozen = dict(reference.get('steps') or {}, palette=reference['palette_sha256'])
    step, unknown = first_difference(steps, frozen)
    names = dict(STEPS)
    if found == reference['palette_sha256']:
        text = 'the scene palette (%s) is the frozen reference (%s)' % (PALETTE_FILE, _short(found))
    else:
        text = ('the scene palette (%s, SHA-256 %s) is not the frozen reference (%s)'
                % (PALETTE_FILE, _short(found), _short(reference['palette_sha256'])))
    if lost:
        text += (' %s %d ramp entries (first: entry %d %s of the %s ramp), so the image step would refuse it in the '
                 'last stage' % ('but lacks' if found == reference['palette_sha256'] else 'and lacks', len(lost),
                                 lost[0][0], list(lost[0][1]), lost[0][2]))
    if not recorded:
        text += '. %s' % _capital(step_cause(None) % failure)
    elif step is None:
        text += '. %s' % _capital(step_cause('palette'))
    else:
        text += ('. The first step that gives other results is %s (%s, the reference %s): %s'
                 % (names[step], _short(steps.get(step)), _short(frozen.get(step)), step_cause(step)))
        if unknown:
            text += ('. Not compared before it, so one of these may be the cause instead: %s'
                     % ', '.join(names[n] for n in unknown))
    return [text + ' (%s)' % GUIDE]


def stored(context):
    """Phase stored: the scene stage's stored output this build takes from an earlier run."""
    if STAGE not in context.steps:
        return []
    source = context.reused.get(STAGE)
    if source is None:
        context.log('  %s: made by this build; its palette is checked the moment it has passed' % STAGE)
        return []
    found = palette_file_problems(Path(source) / STAGE_OUTPUT)
    if found is None:
        context.log('  %s: %s keeps no palette to check' % (STAGE, Path(source).name))
        return []
    if not found:
        context.log('  %s: the palette of its output (from %s) holds every ramp entry' % (STAGE, Path(source).name))
    return ['the %s stage this build takes from %s: %s' % (STAGE, Path(source).name, problem) for problem in found]


def after(context):
    """Phase after:scene: the palette the scene stage has just made, in the run folder."""
    found = palette_file_problems(Path(context.run) / STAGE_OUTPUT)
    if found:
        return found
    if found is not None:
        context.log('  %s: its palette holds every ramp entry' % STAGE)
    return []


# ---------------------------------------------------------------- the build report

def report_lines(rows_, check=None):
    """The build report's lines on the scene palette: the Pillow in use against the reference and the start's check
    (CHECK: the early check's verdict, None when it did not run)."""
    row = next((r for r in rows_ or () if str(r.get('name', '')).casefold() == 'pillow'), None)
    found = (row or {}).get('detected') or pillow()
    names = (check or {}).get('differs') or []
    if found == REFERENCE_PILLOW and not names:
        return ['Scene palette: Pillow %s is the reference; with the reference game data the scene palette is the '
                'measured one and carries its ice and dark red ramps' % found]
    lines = []
    if found != REFERENCE_PILLOW:
        lines.append('Scene palette: Pillow %s is in use, not the reference %s. The scene palette is the builder\'s '
                     'own (its decoder, resampling and median cut give Pillow %s\'s results with any Pillow); Pillow '
                     'remaps the textures and the light table onto it, and a version whose remap gives other results '
                     'stops the build.' % (found or 'not installed', REFERENCE_PILLOW, REFERENCE_PILLOW))
    else:
        lines.append('Scene palette: Pillow %s is the reference version.' % found)
    if check is not None:
        lines.append('  Checked at the start of this build: %s.' % (
            'all %d operations the scene palette passes through give the reference results' % len(OPERATIONS)
            if not names else '%d of %d operations give other results (%s)%s'
            % (len(names), len(OPERATIONS), ', '.join(OPERATIONS.get(n, n) for n in names),
               '; the whole palette was given with --palette' if check.get('palette_given') else '')))
    lines.append('  For the reference textures, build with Pillow %s: %s. See %s.' % (REFERENCE_PILLOW, INSTALL, GUIDE))
    return lines
