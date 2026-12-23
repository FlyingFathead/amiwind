# SPDX-License-Identifier: GPL-3.0-only
"""The scene palette's steps, one SHA-256 each (BUILD-PALETTE-RAMP-PILLOW-VERSION-75; docs/PALETTE_PER_AREA.md, "The
frozen scene palette").

The scene stage (tools/prepare_quake.py prepare) makes the scene palette from the game's textures in six steps. The
reference (config/scene-palette-reference.json) holds the frozen palette's SHA-256 and one SHA-256 per step, measured
on the reference build. When a build's scene palette is not the frozen one, the builder's check
(tools/scene_palette_ramps.py) measures the steps again from that build's run folder with measure() and names the first
step that gives other results:

  selection        which scenery textures (in the scenery index's order) and ground textures (in the scene stage's
                   order) the scene samples, and the SHA-256 of each one's bytes in the game's archives
  decoded          each of them decoded to colours (the scenery textures as RGBA, the ground textures as RGB)
  resampled        the scenery stage's 64-pixel thumbnails and the scene stage's 32 x 32 ground copies
  samples          the colours taken from them (every 4th thumbnail texel, every ground texel)
  sampled_palette  the 224 colours the colour picker (the median cut) gives, 672 bytes
  palette          the 768-byte palette: the sampled colours, the fixed entries and the ramps

measure() takes the scene stage's own functions where it has them (the ground copies, the colour picker, the archive
reader) and repeats its few lines of selection and sampling, which tests/test_scene_palette_ramps.py holds to the
stage's source. Only SHA-256 values and counts are recorded, never a colour.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct

FORMAT = 'amiwind-scene-palette-steps-1'
STEPS = (
    ('selection', "the texture selection (which textures the scene samples, and their bytes in the game's archives)"),
    ('decoded', 'the texture decoder'),
    ('resampled', "the builder's own resampling (the scenery thumbnails and the ground copies)"),
    ('samples', 'the sampling of the thumbnails and the ground copies'),
    ('sampled_palette', 'the colour picker (the median cut to 224 colours)'),
    ('palette', 'the fixed entries and the ramps written over the sampled colours'),
)


def array_digest(array):
    """SHA-256 of an image array: a line with its shape and element type, then its bytes in C order."""
    head = ('%s %s\n' % ('x'.join(str(int(n)) for n in array.shape), array.dtype.str)).encode('ascii')
    return hashlib.sha256(head + array.tobytes()).hexdigest()


def _lines(rows):
    return hashlib.sha256(''.join('\t'.join(str(v) for v in row) + '\n' for row in rows).encode('utf-8')).hexdigest()


class Recorder:
    """Collects the palette's inputs one texture at a time (no decoded texture is kept) and gives the steps.

    add_scenery in the scenery index's order; add_ground in the order the scene stage fills its ground copies (a key
    given again keeps its first place, as a dict does)."""

    def __init__(self):
        self.scenery = []
        self.ground = {}

    def add_scenery(self, source, raw, decoded, resampled):
        self.scenery.append((source, hashlib.sha256(raw).hexdigest(), array_digest(decoded), array_digest(resampled)))

    def add_ground(self, key, source, raw, decoded, resampled):
        self.ground[int(key)] = (source, hashlib.sha256(raw).hexdigest(), array_digest(decoded),
                                 array_digest(resampled))

    def finish(self, samples, sampled, palette):
        """The record: SAMPLES the sampled colours (an N x 3 array), SAMPLED the colour picker's 672 values, PALETTE
        the palette's 768 (fewer values when the samples hold fewer than 224 colours: hashed as they are)."""
        rows = [('scenery', source, sha) for source, sha, _, _ in self.scenery]
        rows += [('ground', key, source, sha) for key, (source, sha, _, _) in self.ground.items()]
        decoded = [row[2] for row in self.scenery] + [row[2] for row in self.ground.values()]
        resampled = [row[3] for row in self.scenery] + [row[3] for row in self.ground.values()]
        return {'format': FORMAT, 'scenery_textures': len(self.scenery), 'ground_textures': len(self.ground),
                'samples': int(samples.shape[0]),
                'steps': {'selection': _lines(rows), 'decoded': _lines([(d,) for d in decoded]),
                          'resampled': _lines([(d,) for d in resampled]), 'samples': array_digest(samples),
                          'sampled_palette': hashlib.sha256(bytes(sampled)).hexdigest(),
                          'palette': hashlib.sha256(bytes(palette)).hexdigest()}}


def measure(run, palette, data_files=None):
    """The record (Recorder.finish) of the scene palette PALETTE (the 768 bytes a scene stage wrote) that the scene
    stage of the run folder RUN made, its steps measured again as that stage makes them: the scenery stage's
    thumbnails (RUN/scenery), its textures read again through the selected masters' archives (as the scenery stage
    reads them) and decoded, the ground textures of the scene workspace's materials (RUN/work) from the base archive,
    their copies, the samples and the colour picker's 224 colours. DATA_FILES: the game's folder in place of the
    workspace's record. Seconds, not minutes: it decodes each texture once."""
    import numpy as np
    import prepare_quake
    from mwad.archives import layered_bsa
    from mwad.audit import BSA, normpath
    from mwad.esm import read_bsa_asset
    from mwad.paths import child_ci, read_workspace, resolve_data_files
    from mwad.scene import read_asset
    from texture_decode import decode_rgb, decode_rgba
    run = Path(run)
    scenery = run / 'scenery'
    workspace, state = read_workspace(run / 'work')     # tools/build.py: both stages' --workspace
    index = json.loads((scenery / 'scenery-index.json').read_text(encoding='utf-8'))
    data = resolve_data_files(data_files or state['data_files'])
    recorder, thumbnails = Recorder(), []
    layered = layered_bsa(data)
    with (scenery / 'scenery.mwpak').open('rb') as archive:
        for record in index['textures']:
            raw = read_asset(archive, record)
            magic, w, h = struct.unpack_from('>4sHH', raw)
            if magic != b'MWT1':
                raise ValueError('Texture magic')
            thumbnail = np.frombuffer(raw[8:], np.uint8).reshape(h, w, 4)
            source = read_bsa_asset(layered, record['source'])
            recorder.add_scenery(record['source'], source, decode_rgba(source), thumbnail)
            thumbnails.append(thumbnail)
    bsa = BSA(child_ci(data, 'Morrowind.bsa'))
    materials = json.loads((workspace / 'generated/seyda-neen/materials.json').read_text(encoding='utf-8'))
    ground = {}

    def one(key, name):
        raw = prepare_quake.bsa_read(bsa, name)
        ground[key] = prepare_quake.ground_copy(raw)
        recorder.add_ground(key, name, raw, decode_rgb(raw), np.asarray(ground[key]))
    for key, m in materials.items():
        if not m.get('texture'):
            continue
        path = normpath('textures/' + m['texture'])
        candidates = [str(PurePosixPath(path).with_suffix('.dds')), path]
        one(int(key), next(p for p in candidates if p in bsa.entries))
    one(0, 'textures/_land_default.dds')
    samples = np.concatenate([t[:, :, :3].reshape(-1, 3)[::4] for t in thumbnails]
                             + [np.array(i).reshape(-1, 3) for i in ground.values()])
    sampled = prepare_quake.scene_palette(samples, ramp=[])[:672]
    return recorder.finish(samples, sampled, palette)


def first_difference(found, reference):
    """(the first step whose digest differs, [the steps before it that could not be compared]) between two step
    records' 'steps'; (None, [...]) when every step both hold is equal."""
    found, reference = found or {}, reference or {}
    unknown = []
    for name, _ in STEPS:
        if not found.get(name) or not reference.get(name):
            unknown.append(name)
            continue
        if found[name] != reference[name]:
            return name, unknown
    return None, unknown
