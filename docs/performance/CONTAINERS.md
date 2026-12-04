# Containers: what opens

_Last updated with AmiWind v0.0.72-dev2 (4 December 2026)._

<!-- contents start -->
## Contents

- [The columns](#the-columns)
- [Measurements](#measurements)
- [How to count](#how-to-count)
- [Outdoor plants: what draws them](#outdoor-plants-what-draws-them)

<!-- contents end -->

Every placed container of the game (baskets, crates, barrels, chests, urns, sacks, closets, desks) of Morrowind,
Tribunal and Bloodmoon, counted against what a build makes openable. The builder counts it after every full build
(`container-census.json` in the run folder); this page and [CONTAINERS.json](CONTAINERS.json) keep the measurements,
newest last, and a gate test reads the newest: a container that stops opening, or a new reason for one not to, fails
the gate.

## The columns

For every container that opens in the original (a container that is not a plant; plants are harvested), five answers
read from the build's own files, by the rules the engine uses. The 46 containers of the Imperial Prison Ship never open
in the original: nothing is taken or opened before the release papers allow the inventory, and the ship is left behind
before them; they are counted apart ("closed in the original"). The 12 of the Census and Excise Office open after the
papers.

| Column | Means |
| --- | --- |
| In the build | The master that places it is one the build reads. |
| Drawn | Indoors its room draws it (a CHIM room's placement, or a compiled room's own brush); outdoors a frame of a CHIM world (the island, Mournhold, Solstheim, its sea) owns and draws it. Mournhold's districts count outdoors, as the build presents them. |
| Aimable | It has a container row in the use table the engine reads, and the engine aims at it: where the view ray meets its placement box in a room, its own brush, or its measured box. |
| Opens | The use key opens its strip: unlocked, or locked and opened by its key (named in its area record), or by a lockpick or the Open spell when the game's best lockpick can pick its level at all. A lock past every lockpick opens by its key only, and is counted apart. |
| Contents filled | Its area record holds every entry of its contents: items and levelled lists (rolled on the first open). |

Each container also counts its kind: fixed items, levelled lists, empty, scripted, a script that takes the activation,
owned (taking is theft), locked, trapped, keyed, respawning.

## Measurements

### v0.0.66 release build, by the v0.0.66 engine (17 November 2026)

Build `2026_11_17_v0.0.66_full-v0.0.66-release-try2_ad5e9a0`, counted with tools/container_census.py
(`--engine-rules v0.0.66`).

| Master | Side | Placed | Open in the original | In the build | Drawn | Aimable | Opens | Contents filled |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Morrowind | interior | 17,180 | 13,409 | 13,409 | 13,409 | 13,397 | 12,371 | 13,409 |
| Morrowind | exterior | 22,225 | 987 | 987 | 973 | 972 | 960 | 987 |
| Tribunal | interior | 1,271 | 872 | 872 | 826 | 826 | 744 | 872 |
| Bloodmoon | interior | 916 | 883 | 883 | 883 | 883 | 728 | 883 |
| Bloodmoon | exterior | 452 | 152 | 152 | 0 | 0 | 0 | 152 |
| All | | 42,044 | 16,303 | 16,303 | 16,091 | 16,078 | 14,803 | 16,303 |

Besides these, 46 containers of the Imperial Prison Ship (closed in the original) and the plants (harvested).

Why the rest did not open:

| Containers | Cells | Reason | Register |
| ---: | ---: | --- | --- |
| 1,139 | 520 | Locked, no key: no lockpick or Open spell in the game, and the engine used no key on a container | [LOCKED-CONTAINERS-NEVER-OPEN-67](../bugs/LOCKED-CONTAINERS-NEVER-OPEN-67.md) |
| 136 | 99 | Locked, its key in the game data, the engine did not use it | [LOCKED-CONTAINERS-NEVER-OPEN-67](../bugs/LOCKED-CONTAINERS-NEVER-OPEN-67.md) |
| 152 | 45 | Solstheim's exterior is not in the CHIM world yet | [BUILD-EXPANSIONS-31](../bugs/BUILD-EXPANSIONS-31.md) |
| 14 | 5 | Seyda Neen's frame leaves its containers out | [SEYDA-CONTAINERS-NOT-DRAWN-67](../bugs/SEYDA-CONTAINERS-NOT-DRAWN-67.md) |
| 12 | 1 | Drawn as a brush of its own, its row skipped (the Census and Excise Office) | [CONTAINER-BRUSH-ROWS-67](../bugs/CONTAINER-BRUSH-ROWS-67.md) |
| 46 | 2 | Mournhold's Great Bazaar and Godsreach are not in the build | [BUILD-EXPANSIONS-31](../bugs/BUILD-EXPANSIONS-31.md) |
| 1 | 1 | The courtyard barrel is the opening's own object: E takes Fargoth's ring | [CHIM-COURT-BARREL-USE-33](../bugs/CHIM-COURT-BARREL-USE-33.md) |

Besides: in the 150 built rooms of Tribunal and Bloodmoon the room records name their placements by the merged master's
number, so 1,709 containers there were aimed by their measured box only, and a placed item there could not be taken
(REF-IDENTITY-MERGED-MASTER-66 in [the register](../BUGS.md)). 35 containers have a script that takes
the activation; they open directly ([CONTAINER-SCRIPT-ACTIVATE-67](../bugs/CONTAINER-SCRIPT-ACTIVATE-67.md)).
For a new game this meant: no container of the Census and Excise Office or Seyda Neen could be opened (the Imperial
Prison Ship's stay closed in the original; its dishes could be taken, PRISON-SHIP-ITEMS-TAKEABLE-65).

### The same build, by the v0.0.67 engine's rules (17 November 2026)

The engine fixes alone (a container drawn as a brush keeps its row; a room's placement is matched by its stable
reference id; a locked container opens with its key; nothing is taken or opened before the release papers allow the
inventory), judged on the same build's data. The builder fixes (every container's key in its area record; Seyda
Neen's containers drawn, a later build) show in the next counts.

| Master | Side | Open in the original | Drawn | Aimable | Opens |
| --- | --- | ---: | ---: | ---: | ---: |
| Morrowind | interior | 13,409 | 13,409 | 13,409 | 12,380 |
| Morrowind | exterior | 987 | 973 | 972 | 960 |
| Tribunal | interior | 872 | 826 | 826 | 744 |
| Bloodmoon | interior | 883 | 883 | 883 | 728 |
| Bloodmoon | exterior | 152 | 0 | 0 | 0 |
| All | | 16,303 | 16,091 | 16,090 | 14,812 |

### v0.0.72-dev1 whole-world build, the count corrected (4 December 2026)

Build `2026_12_04_v0.0.72-dev1_full-v0.0.72-dev1_d47fca2`. Since v0.0.69 only an organic container of a harvested kind
is picked in the world; every other one, the Solstheim and Mournhold plants among them, opens its window and is counted
to open. The build's own count found 1,781 containers that did not open; three of its rules were out of date, and
counted again with them corrected (13 seconds on the build's workers) one is left:

| Master | Side | Placed | Open in the original | Drawn | Aimable | Opens | Of them locked: by a key | by a pick or Open |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Morrowind | interior | 17,180 | 15,896 | 15,896 | 15,896 | 15,896 | 126 | 903 |
| Morrowind | exterior | 22,225 | 20,567 | 20,567 | 20,566 | 20,566 | 2 | 10 |
| Tribunal | interior | 1,100 | 1,051 | 1,051 | 1,051 | 1,051 | 4 | 78 |
| Tribunal | Mournhold's districts | 171 | 171 | 171 | 171 | 171 | 0 | 6 |
| Bloodmoon | interior | 916 | 916 | 916 | 916 | 916 | 4 | 151 |
| Bloodmoon | exterior | 452 | 452 | 452 | 452 | 452 | 1 | 2 |
| All | | 42,044 | 39,053 | 39,053 | 39,052 | 39,052 | 137 | 1,150 |

Every container in the build has its contents. The three corrections (CENSUS-LOCKED-STALE-REASON-72 in
[the register](../BUGS.md)):

| Containers | The build's count said | Counted again |
| ---: | --- | --- |
| 1,142 | Locked, no key: lockpicks and the Open spell are not in the game yet | Both open containers since v0.0.70 (LOCKPICK-OPEN-67). Every lock of the game can be picked: the original's chance, at the natural cap of agility, luck and Security and full fatigue, stays above 0 up to level 162 with the apprentice's lockpick and 812 with the Skeleton Key; the game's locks go to 100. No lock is past every lockpick. |
| 467 | Not drawn: no CHIM world region holds it | The count read the island world's scenery lists alone. Solstheim's 452 (the holly and belladonna plants, the crates and barrels of its villages) and 15 near Seyda Neen (Bitter Coast ferns and the hollow treestump) are drawn by the frames of their worlds. |
| 171 | Not drawn: its room is not in this build | The count read Mournhold's four districts as rooms; the build presents them as exterior cells, and their worlds draw them. |

The one left is the courtyard barrel, the opening's own object (E takes Fargoth's ring,
[CHIM-COURT-BARREL-USE-33](../bugs/CHIM-COURT-BARREL-USE-33.md)). 285 containers indoors and 5 outdoors are trapped;
whether the trap springs as in the original is counted on [the world object page](WORLD_PARITY.md).

## How to count

In the build's container (the game data folder and a finished full build's run folder):

    python3 tools/container_census.py --data-files DATA --run RUN [--summary FILE] [--out FILE] [--engine-rules v0.0.66]

It prints one line per master and side, the gaps with the number of containers and cells, and the verdict against the
gaps the register allows (`KNOWN_GAPS`). The builder runs the same count after every full build; it never fails the
build, and its verdict is printed.

## Outdoor plants: what draws them

The plants are counted apart, by what draws each one where it stands. Every outdoor placement of a plant of the three
masters counts: a flora mesh of any record type (trees, grass, ferns, roots, lily pads, the pickable plants), every
organic container (the plants, kollops, egg sacks and ore rocks the player harvests) and the green muck discs of the
Bitter Coast ponds. Outdoors means an exterior cell, or one of Mournhold's districts. For each, the route that draws it
in a build:

| Route | Means |
| --- | --- |
| CHIM static | A CHIM world (the island, Mournhold, Solstheim and its sea) owns a placement of it with a model that draws. |
| Sprite | A frame map draws it as a flora sprite. |
| Harvest entity | The harvest stage places it as a pickable entity of its own (the small mushrooms and the bracket fungi). |
| None | It stands in the game, the aim may offer it, and nothing draws it. |

### v0.0.69-dev7 (27 November 2026)

Build `2026_11_27_v0.0.69-dev7_full-v0.0.69-dev7_e7a15c7`, counted with tools/flora_draw_census.py.

| Master | Side | Placed | CHIM static | Sprite only | Harvest entity | None |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Morrowind | exterior | 63,143 | 60,561 | 378 | 1,658 | 546 |
| Tribunal | Mournhold's districts | 563 | 563 | 0 | 0 | 0 |
| Bloodmoon | exterior | 5,468 | 5,468 | 0 | 0 | 0 |

The CHIM static column counts 235 placements that a sprite also draws. 534 of the 546 drawn by nothing were in Seyda
Neen's own cells. The town's frame left out its flora and its muck ponds by a dressing rule (392 lily pads, Bitter
Coast roots, moss and vines, and 24 muck discs). Its selection also held statics only, so the 118 organic containers of
its cells were left out, among them the Draggle-Tails that the aim offered with nothing where they stood. The frame now
places all of them as the rest of the island does, as CHIM statics with the same reduced meshes
(OUTDOOR-PLANTS-NOT-DRAWN-69 in [the register](../BUGS.md)). A picked plant leaves the view by the same rule
as every other CHIM-drawn plant, and comes back when it refills. The other 12 are construction-stage pieces of Tel
Uvirith, which the cell's fixed stronghold state leaves out
([SCRIPTED-TARGETS-NOT-IN-IMAGE-68](../bugs/SCRIPTED-TARGETS-NOT-IN-IMAGE-68.md)). The editor markers are counted
apart, and none of them is drawn, as in the original.

The switches in `config/outdoor-plants.json` choose how the restored plants are drawn: 1, a CHIM static (the default),
or 2, a flora sprite. `seyda_plants` covers the roots, moss and vines; the lily pads and muck discs are flat and keep
their mesh. `stash_stump` covers Fargoth's hollow treestump. Both are measured side by side before the default is set.

In the build's container:

    python3 tools/flora_draw_census.py --data-files DATA --run RUN [--summary FILE] [--out FILE]

The builder runs it after every full build (`flora-draw-census.json` in the run folder); it never fails the build, and
its verdict against the known gaps (`KNOWN_GAPS`, each with its register entry) is printed.
