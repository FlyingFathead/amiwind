# Waypoint files: routes to walk

A waypoint file is a way meant to be walked: the points of a road, a path round an obstacle, the way through a
town. `dbg goto waypoint NAME` walks it point after point with the player's own movement (dbg goto's walk, the same
as `dbg goto route`), never a teleport. A route here that a recorded run walked to its end is a **preset**: the way
to take from one place to another when in doubt. Every file here ships in the game image (`awdbg/waypoints/`), with
the route index beside them. The format line by line, the commands, the index and what the walk prints:
[Waypoint paths](../../../docs/WAYPOINT_PATHS.md).

## The format

```
AWPOINT 1
TITLE Seyda Neen to Pelagiad using regular roads
# from: Seyda Neen, by the Balmora signpost
# to: Pelagiad, at the Balmora signpost west of the town
# drawn by: the map page (a role: the map page, a macro's points, a playtester)
EXTERIOR
FOLLOWGROUND on
-10768 -67728 243
NOTE requires swimming or Water Walking to get across here
-10640 -67792 216
```

Every line kind (`AWPOINT 1`, `TITLE`, `EXTERIOR` or `INTERIOR "MAP"`, `FOLLOWGROUND on`, the points, `NOTE`,
comments, the closing `FIND npc ...` or `FIND door ...`) and every refusal: [Waypoint
paths](../../../docs/WAYPOINT_PATHS.md#the-format-line-by-line).

## The library's files

- Named by lower-case words of a-z and 0-9 joined by `_`, at most 30 characters with `.awpoint` (the game disk's
  names): after the places at its ends, `FROM_to_TO.awpoint` (`seyda_neen_to_pelagiad.awpoint`), cut to fit, or a
  name of its own. The title holds the places in full.
- The head comments name the start (`# from:`), the end (`# to:`) and who drew it (`# drawn by:`, a role, never a
  person's name). Coordinates only: no game data.
- Lines end with LF only. `python3 tools/waypoint_presets.py check` reads every file as the game reads it (the
  engine's reader and its host twin, tools/awpoint.py, are held to the same answers by tests/test_waypoint.py).

## How a macro walks one

```
call quests/main/seg_waypoint seyda_neen_to_pelagiad
```

`quests/main/seg_waypoint FILE` walks the file by `dbg goto waypoint FILE run path`; a point the walk does not
reach is walked again from that point (`resume`), a fight on the way first, never skipped and never a teleport. A
session that runs a macro carries the waypoint files its macros name (`awpoint waypoints/NAME N`, tools/macro_library.py
session). At the console: `dbg goto waypoint ID|NAME|"TITLE" [walk|run] [path] [from N] [to M] [reverse]
[resume] [followground on]`, `dbg goto waypoint list`, `dbg goto status`, `dbg goto stop`.

## Status: from the runs, never typed

A route's status comes from the tries ledger ([tests/macros/tries.json](../tries.json)), the record of every run
`tools/macro_library.py try` reads: **verified** when the newest try that walked this file's very bytes walked every
point to `goto: done: reached` (its build, date and run named; a file's FIND found counts as part of it), **failed at
point N** when it ended failed there (**failed at its FIND after point N** when only its FIND failed),
**drawn** when no try walked these bytes (a new file, or one edited since). `python3 tools/waypoint_presets.py find
FROM TO` prints the verified routes between two places; `--any` adds the others, marked not verified. The table below
is generated with the pages of the library (`tools/macro_library.py index write`); do not edit it.

## The routes

_Generated from `tests/macros/waypoints` with AmiWind v0.0.77-dev1._

| Id | Start | End | Title | Points | Status | The run behind it |
| --- | --- | --- | --- | --- | --- | --- |
| `r010` | east of Balmora, by its signpost 323901: map balmora, Exterior, cell -2,-3, global -10352 -18864 620 | Caius Cosades' House, its door (reference 32637): map balmora, Exterior, cell -2,-2, global -15259 -12649 565 | East of Balmora to Caius Cosades' House by the town's streets ([balmora_east_to_caius.awpoint](balmora_east_to_caius.awpoint)) | 50 | drawn |  |
| `r008` | the road from Fort Moonmoth to Balmora, east of Balmora (cell -2,-3, global -10695 -18966) | Caius Cosades' House in Balmora, its door (reference 32637, cell -2,-2) | Over the hills east of Balmora to Caius Cosades' House ([balmora_hills_to_caius.awpoint](balmora_hills_to_caius.awpoint)) | 24 | drawn |  |
| `r009` | central Balmora, on the canal west of the Odai: map balmora, Exterior, cell -3,-2, global -20295 -14061 156 | Caius Cosades' House, its door (reference 32637): map balmora, Exterior, cell -2,-2, global -15259 -12649 565 | Balmora (central area) to Caius Cosades' House, one more route (checked) ([central_area_to_caius.awpoint](central_area_to_caius.awpoint)) | 21 | drawn |  |
| `r003` | Fort Moonmoth, at the Balmora signpost of Fort Moonmoth (reference 363253, cell -1,-3) | Balmora, the door of the house of Caius Cosades (reference 32637, cell -2,-2) | Fort Moonmoth to Balmora using regular roads (from the macro's road points) ([moonmoth_to_balmora.awpoint](moonmoth_to_balmora.awpoint)) | 14 | drawn |  |
| `r011` | Fort Moonmoth, its Balmora signpost (reference 363253): map vf0940, Exterior, cell -1,-3, global -7138 -18973 972 | Caius Cosades' House, its door (reference 32637): map balmora, Exterior, cell -2,-2, global -15259 -12649 565 | Fort Moonmoth to Caius Cosades' House by road (from the macro's road points) ([moonmoth_to_caius.awpoint](moonmoth_to_caius.awpoint)) | 55 | drawn |  |
| `r002` | Pelagiad, at the Balmora signpost west of Pelagiad (reference 6130, cell -1,-7) | Fort Moonmoth, at the Balmora signpost of Fort Moonmoth (reference 363253, cell -1,-3) | Pelagiad to Fort Moonmoth using regular roads (from the macro's road points) ([pelagiad_to_moonmoth.awpoint](pelagiad_to_moonmoth.awpoint)) | 45 | drawn |  |
| `r006` | Seyda Neen (cell -2,-9, global -11931 -73397) | Caius Cosades' House in Balmora, its door (reference 32637, cell -2,-2) | Seyda Neen to Caius Cosades' House ([seyda_neen_to_caius.awpoint](seyda_neen_to_caius.awpoint)) | 193 | drawn |  |
| `r005` | Seyda Neen (cell -2,-9, global -11931 -73397) | Moonmoth Legion Fort (cell -1,-3, global -6558 -18278) | Seyda Neen to Moonmoth Legion Fort ([seyda_neen_to_moonmoth.awpoint](seyda_neen_to_moonmoth.awpoint)) | 138 | drawn |  |
| `r001` | Seyda Neen, by the Balmora signpost of Seyda Neen (reference 363698, cell -2,-9) | Pelagiad, at the Balmora signpost west of Pelagiad (reference 6130, cell -1,-7) | Seyda Neen to Pelagiad using regular roads (from the macro's road points) ([seyda_neen_to_pelagiad.awpoint](seyda_neen_to_pelagiad.awpoint)) | 22 | drawn |  |
| `r004` | Seyda Neen (cell -2,-9, global -11965 -73535) | Pelagiad (cell 0,-7, global 1543 -56698) | Seyda Neen to Pelagiad ([seyda_to_pelagiad.awpoint](seyda_to_pelagiad.awpoint)) | 62 | drawn |  |
| `r007` | Balmora's silt strider port (cell -3,-3, global -21325 -18170) | Caius Cosades' House in Balmora, its door (reference 32637, cell -2,-2) | Balmora Silt Strider port to Caius Cosades' House ([strider_port_to_caius.awpoint](strider_port_to_caius.awpoint)) | 31 | drawn |  |
