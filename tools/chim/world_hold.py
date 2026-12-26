# SPDX-License-Identifier: GPL-3.0-only
"""The stores' CHIM worlds read once for the image step (BUILD-IMAGE-FINALIZE-UNDERUSED-48).

The image step reads every store of frames it installs twice over: tools/chim/sol_test.py install (the store's frame
maps) and, later, tools/effect_links.py stage (the hide rows of the store's placements) both called
chim.frame_map.load on the same world folders, which nothing writes in between (the stores are copied out of them).
In the v0.0.76 final the second read of the three stores (Mournhold's districts, Solstheim, the sea; 11, 153 and 440
frames) ran from 576.9 s to 584.7 s of the image stage, inside the 82 s between the frame-map heap check and the
optimizer's rebind. Inside a hold, load() reads a world folder once and hands the same loaded world to its next
caller (a loaded world is read only by its users, chim.frame_map.load; chim.sol_test.install and its helpers never
write into it); outside one, load() is chim.frame_map.load as before. The hold keeps the worlds until it ends.
"""
from contextlib import contextmanager
from pathlib import Path

_HELD = None


def begin():
    """Start holding (as held() does); returns True when this call started it, False inside an outer hold."""
    global _HELD
    if _HELD is not None:
        return False
    _HELD = {}
    return True


def end(started=True):
    """Let go of the held worlds (STARTED: what begin() returned; an outer hold keeps its worlds)."""
    global _HELD
    if started:
        _HELD = None


@contextmanager
def held():
    """Within the block every world folder is read once (load); a block inside another uses the outer one."""
    started = begin()
    try:
        yield
    finally:
        end(started)


def load(world_dir):
    """chim.frame_map.load(WORLD_DIR), read once per world folder inside held()."""
    from chim.frame_map import load as load_world
    if _HELD is None:
        return load_world(world_dir)
    key = str(Path(world_dir).resolve())
    if key not in _HELD:
        _HELD[key] = load_world(world_dir)
    return _HELD[key]


def count():
    """How many worlds the current block holds (0 outside one)."""
    return len(_HELD or ())
