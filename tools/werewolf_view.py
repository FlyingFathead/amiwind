#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The werewolf's first-person view for the image (WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69, v0.0.74;
docs/THIRD_PERSON.md "The werewolf"; the engine side: engine/aga/src/aw_were_view.h).

As the original shows it (OpenMW 0.51, read for the rules only: mwworld/player.cpp 469-482, mwgui/hud.cpp 447-451,
mwgui/windowmanagerimp.cpp 483-488, mwrender/camera.cpp 87-99 and 361-367), while the player is a werewolf in first
person the view is drawn with Morrowind.ini's "Werewolf FOV" and the picture textures\\werewolfoverlay.dds over it, the
first-person camera is the werewolf's own first-person skeleton's "Camera" node, and the HUD's hand-to-hand box shows
icons\\k\\tx_werewolf_hand.dds. This step brings each of them into the image:

  combat/settings.txt        'werewolf General_Werewolf_FOV VALUE': Morrowind.ini [General] "Werewolf FOV" (the data
                             folder's, else its parent's; 100, the value the game ships, when there is none or it is
                             not a number from 0 to 170; 0 means no change, as the original) and 'werewolf eye_1st_ratio
                             VALUE': the werewolf's first-person Camera height over the player's, both at their own
                             "idle: start" (meshes/wolf/skin.1st.nif, meshes/base_anim.1st.nif; only when the game data
                             has the werewolf's skeleton). tools/prepare_combat.py writes them (combat_lines).
  gfx/werewolf-overlay.awo   the overlay picture as the engine draws it: 'AWO1', u16 width, u16 height (at most 64 x 64
                             cells, the picture box-filtered down), the picture's colour (3 bytes, its opacity-weighted
                             mean) and a pad byte, then each cell's light-table row (0..63 = round(opacity x 63), row by
                             row from the top). The engine darkens each view pixel through gfx/colormap.lmp's row of the
                             cell over it (the colour itself is left out). tools/prepare_icons.py writes it
                             (write_overlay), only when the game data has the picture.
  gfx/icons.awl row hud:werewolf   the hand-to-hand box's picture in the form (tools/prepare_icons.py, the same 18 x 18
                             route as the player's own hand-to-hand picture, skill:26).
"""
import io
import struct
from pathlib import Path

HAND = ('hud:werewolf', 'icons/k/tx_werewolf_hand.dds')
OVERLAY_SOURCE = 'textures/werewolfoverlay.dds'
OVERLAY_FILE = 'gfx/werewolf-overlay.awo'
OVERLAY_CELLS = 64
OVERLAY_LEVELS = 64
FOV_SHIPPED = 100.0
FOV_MAX = 170.0          # engine/aga/src/screen.c bounds the field of view to 10..170
PLAYER_1ST = 'meshes/base_anim.1st.nif'
WEREWOLF_1ST = 'meshes/wolf/skin.1st.nif'
EYE_TIME = 'idle: start'


def ini_text(data_files):
    """Morrowind.ini beside the data folder (the folder itself, then its parent), decoded; None when there is none."""
    for parent in (Path(data_files), Path(data_files).parent):
        for path in sorted(parent.iterdir()) if parent.is_dir() else ():
            if path.name.casefold() == 'morrowind.ini':
                return path.read_bytes().decode('cp1252', 'replace')
    return None


def fov_setting(data_files=None, text=None):
    """Morrowind.ini [General] "Werewolf FOV" (OpenMW's fallback General_Werewolf_FOV): (value, note). The note names
    why the shipped 100 stands in, or is None."""
    if text is None:
        text = ini_text(data_files) if data_files is not None else None
        if text is None:
            return FOV_SHIPPED, 'no Morrowind.ini'
    section, raw = '', None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('['):
            section = line.strip('[]').strip().casefold()
        elif section == 'general' and '=' in line and not line.startswith(';'):
            name, value = line.split('=', 1)
            if name.strip().casefold() == 'werewolf fov':
                raw = value.strip()
    if raw is None:
        return FOV_SHIPPED, 'no Werewolf FOV in Morrowind.ini'
    try:
        value = float(raw)
    except ValueError:
        return FOV_SHIPPED, 'Werewolf FOV is not a number: %r' % raw[:32]
    if not 0 <= value <= FOV_MAX:
        return FOV_SHIPPED, 'Werewolf FOV out of 0..%g: %g' % (FOV_MAX, value)
    return value, None


def camera_height(skeleton):
    """The skeleton's Camera node height at its own "idle: start" (its first frame when it has no such key): (z, time)."""
    if 'camera' not in skeleton.nodes:
        raise ValueError('no Camera node')
    time = skeleton.events.get(EYE_TIME, 0.0)
    return float(skeleton.pose(time)('Camera')[3, 2]), float(time)


def eye_ratio(assets):
    """The werewolf's first-person eye over the player's: (ratio rounded to 6 places or None, the report)."""
    from npc_geometry import Skeleton
    report = {'player': PLAYER_1ST, 'werewolf': WEREWOLF_1ST, 'at': EYE_TIME}
    try:
        player = camera_height(Skeleton(assets, PLAYER_1ST))
        werewolf = camera_height(Skeleton(assets, WEREWOLF_1ST))
    except (KeyError, OSError, ValueError, IndexError) as error:
        report['absent'] = '%s: %s' % (type(error).__name__, error)
        return None, report
    if not (player[0] > 0 and werewolf[0] > 0):
        report['absent'] = 'Camera heights %.4f and %.4f' % (player[0], werewolf[0])
        return None, report
    ratio = round(werewolf[0] / player[0], 6)
    report.update({'player_camera_z': round(player[0], 4), 'player_time': player[1],
                   'werewolf_camera_z': round(werewolf[0], 4), 'werewolf_time': werewolf[1], 'ratio': ratio})
    return ratio, report


def combat_lines(data_files, assets):
    """combat/settings.txt's werewolf view lines and their report (tools/prepare_combat.py prepare)."""
    fov, note = fov_setting(data_files)
    lines = ['werewolf General_Werewolf_FOV %.6g' % fov]
    ratio, eye = eye_ratio(assets)
    if ratio is not None:
        lines.append('werewolf eye_1st_ratio %.6f' % ratio)
    return lines, {'fov': fov, 'fov_fallback': note, 'eye': eye}


def overlay_bytes(raw):
    """The overlay picture (any format Pillow reads) as gfx/werewolf-overlay.awo: (bytes, report)."""
    import numpy as np
    from PIL import Image
    image = Image.open(io.BytesIO(raw)).convert('RGBA')
    pixels = np.asarray(image, dtype=np.float64)
    alpha = pixels[..., 3]
    weight = float(alpha.sum())
    colour = [int(round(float((pixels[..., c] * alpha).sum()) / weight)) if weight else 0 for c in range(3)]
    width, height = min(OVERLAY_CELLS, image.size[0]), min(OVERLAY_CELLS, image.size[1])
    cells = np.asarray(Image.fromarray(np.uint8(np.clip(alpha + .5, 0, 255)), 'L')
                       .resize((width, height), Image.Resampling.BOX), dtype=np.float64)
    levels = np.clip(np.rint(cells * (OVERLAY_LEVELS - 1) / 255), 0, OVERLAY_LEVELS - 1).astype(np.uint8)
    data = b'AWO1' + struct.pack('<HH', width, height) + bytes(colour) + b'\0' + levels.tobytes()
    return data, {'file': OVERLAY_FILE, 'bytes': len(data), 'cells': [width, height], 'source_size': list(image.size),
                  'colour': colour, 'opacity': {'min': int(alpha.min()), 'max': int(alpha.max()),
                                                'mean': round(float(alpha.mean()), 1)},
                  'levels': {'min': int(levels.min()), 'max': int(levels.max())}}


def write_overlay(assets, id1):
    """gfx/werewolf-overlay.awo from the game's picture; its report ({'absent': why} without the picture)."""
    try:
        raw = assets.read(OVERLAY_SOURCE)
    except (KeyError, OSError, ValueError) as error:
        return {'absent': '%s: %s' % (OVERLAY_SOURCE, error)}
    data, report = overlay_bytes(raw)
    path = Path(id1) / OVERLAY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    report['source'] = OVERLAY_SOURCE
    return report
