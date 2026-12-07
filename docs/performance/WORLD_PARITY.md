# World object parity: what the game places, what the build carries

_Last updated with AmiWind v0.0.72-dev7 (6 December 2026)._

Every object Morrowind, Tribunal and Bloodmoon place in a room or outdoors, of every kind (statics, plants, activators,
doors, containers, lights, items, people, creatures, levelled creatures and items), counted against what a build
carries into the game. What is in the game is built: a place the build leaves out is counted by
[release_completeness](../../tools/release_completeness.py); this count is for the things placed in those places. The
builder makes it after every full build (`world-parity.json` and `world-parity.md` in the run folder, private: they name
the game's record ids and cells) and the build summary shows its numbers. A report: it never fails a build.

The narrower counts of the same build keep their own pages: the items a player can take
([WORLD_ITEMS.md](WORLD_ITEMS.md)), the containers ([CONTAINERS.md](CONTAINERS.md)). This count reads their findings as
its "not usable" column.

## How a placed object is counted

Each placed object of the game is one of:

| State | Means |
| --- | --- |
| In the build | A table of the build carries it: a piece of a CHIM world (the island, Mournhold, Solstheim, its sea), a placement of a CHIM room (an object the room cuts into moving parts, as Akulakhan and the rope bridge of the last chamber, by its parts: the room's track file names the object of each part), a compiled room's bake, a room's liquid (a lava pool), the ground's lava liquid outdoors (a lava pool the world builder carves into the ground of every frame it reaches, [LAVA.md](../LAVA.md)), an entity of a map, the placed item list, the actor table, the door table or a harvest catalogue. An effect object outdoors is also in the build when one of the engine's effect tables draws it: the smoke table (a row of smoke or steam at its own place), the glow table (a plume baked from its own particles, by reference) or the effect placement table (the effect kinds' mist and spray, by reference, [DEMOWIND.md](../DEMOWIND.md#effect-kinds-in-the-game)). An effect object in a room is in the build by its room's effect rows (the effect kinds' rows of its room map, by reference, [the rooms' effects](../chim/INTERIOR_STORE.md#the-rooms-effects-v0072)); a waterfall sheet, a lava vent or a steam pipe is drawn by its model, so its emitter's row alone does not put it in the build. A light source with no model of its own is in the build when a light bake lights with it: its room's light bake, or the light table the game uses outdoors. |
| Nothing to draw | The original draws nothing of it either: an editor marker, an object with no model of a kind that is drawn by its model, or a light with no model that is off in the original. |
| Missing | No table of the build carries it. It gets the first reason that applies: its land is not read by the build; its room is not in the build; nothing of its outdoor cell is; its actor row cannot be spawned; a room's actor or item that the room's actors or the placed item list leave out; a light with no model that no light bake uses; a lava pool no frame carves and no table carries; an effect object (one outdoors that its area keeps in its emitter table, an effect of particles only with no drawn shape, is named so: nothing draws that table yet; a room's sheet whose model the room leaves out gets the rooms' fine dressing reason, its emitter's row named); the room converter's rule (a room's small decorations: by the CHIM rooms stage's method and the room's Fast RAM class, [the rooms' fine dressing](../chim/INTERIOR_STORE.md#the-rooms-fine-dressing-v0072)); its model is converted nowhere; else carried by no table, the cause still to find. |
| Not usable | In the build, but a narrower count finds it cannot be used as in the original (an item not taken, a container not opened), a door that leads somewhere without a row in the door table, or an effect the engine draws only with a setting the game's default configuration leaves off (the glow; the effect kinds when the configuration turns them off). |

Water is counted per room: a room whose original has water against the water of its built room.

A lava pool is any object the builder draws as molten liquid: one whose script hurts whoever stands on it (the lava
pools and Sotha Sil's hot oil), the builder's own rule ([LAVA.md](../LAVA.md)), whatever its name. The outdoor lava
pools are counted by reference from the pool tables of the areas the world stores name, and checked by cell against the
stores' own lava count (the sum of their frames' lava sections); the record lists the pools by cell.
The effect objects (waterfalls, mist, steam, smoke, bubbles, particles, sparkles, vents) have a table of their own: by side, what
becomes of each (drawn by its model, drawn by an effect table, kept in the emitter table, left out by the room converter)
with its models.

Every placed light is also listed with the light bake that lights with it (the record's light table): a room's light
bake (the lights of the room's own source index, matched by reference, else by position) or the light table outdoors
(matched by cell and position). The light of a lamp, a torch or a candle with a model counts there as well as its
model.

### Traps, locks, keys, owners and scripts

What a placed object asks of the game besides being drawn is counted per object, against the tables of the build that
carry it to the engine, read as the engine reads them:

| What | Carried by |
| --- | --- |
| Trap | the door table's trap row, naming the spell, and the spell among those the engine can cast; the engine springs it when the door or container is opened |
| Lock and key | a container's row in its area's table; a door's row in the door table |
| Owner | a container's or an item's owned row in its area's table; a bed's row in the rest table; a locked or trapped door's owner row in the door table |
| Faction rank | asked above the first rank: the bed rows only |
| Owner's global variable | the variable that frees an owned object once set (a rented room): the bed rows only |
| Script | compiled into the script table and attached to the object, or carried by the engine's own code |

The owner of anything else matters to nothing in the original (only taking, opening, picking a lock and sleeping in a
bed can be a crime); a script that does nothing seen outside its own values is not a gap; an object missing from the
build is counted with the missing.

## Measurements

### v0.0.72-dev1 (4 December 2026)

The whole-world build of the v0.0.72-dev1 line; the count took 65 seconds on the build's worker pool.

| Kind | Placed | In the build | Nothing to draw | Missing | Not usable |
| --- | --- | --- | --- | --- | --- |
| static | 200,158 | 193,528 | 1,311 | 5,319 | 0 |
| plant | 25,786 | 25,786 | 0 | 0 | 0 |
| activator | 10,913 | 6,588 | 2,608 | 1,717 | 0 |
| door | 4,747 | 4,747 | 0 | 0 | 0 |
| container | 22,190 | 22,190 | 0 | 0 | 1,276 |
| harvest plant | 19,854 | 19,854 | 0 | 0 | 505 |
| light | 21,758 | 16,619 | 0 | 5,139 | 0 |
| item | 40,010 | 40,010 | 0 | 0 | 0 |
| person | 3,441 | 3,439 | 0 | 2 | 0 |
| creature | 1,357 | 1,354 | 0 | 3 | 0 |
| levelled creature | 7,478 | 7,474 | 0 | 4 | 0 |
| all | 357,692 | 341,589 | 3,919 | 12,184 | 1,781 |

Missing, by reason, largest first:

| Count | Reason |
| --- | --- |
| 5,303 | small decorations in rooms (bones, skulls, ropes, hooks, hanging baskets): the room converter defers them |
| 2,812 | light sources with no model in rooms: no table of the build names them |
| 2,315 | light sources with no model outdoors: no table of the build names them |
| 845 | effect objects in rooms (waterfalls, mist, steam, bubbles, lava vents): the room converter leaves them out |
| 431 | effect objects outdoors (volcano steam, particles, waterfall mist, spray): their models are converted nowhere (corrected below: effects of particles only, kept in the emitter tables) |
| 349 | lava pools outdoors in 27 cells: their models are converted nowhere (a miscount, corrected below: all 349 are the ground's lava liquid) |
| 65 | activators outdoors carried by no table: the parts of the player's stronghold at Uvirith's Grave, Seyda Neen's signs and the road signs around it, floating wreck pieces |
| 44 | smaller classes: Seyda Neen's lanterns, log piles, fire, lantern hooks, ropes and chimney smoke, the dock lantern, two parts of the stronghold, a blight cloud, a summoning effect, two people, three rats and four levelled creature points of rooms |
| 20 | the hot-oil pools of two Sotha Sil rooms: their model is converted nowhere |

Every room whose original has water (232) has water in the build. The "not usable" column is the container count's:
locked containers without a key use yet, and the containers it cannot match to a world store (both corrected below).

### v0.0.72-dev1, the light bakes (4 December 2026)

The same build, counted again with the light table (78 seconds; 1,325 room source indexes read, 3,316 rows of the
light table outdoors). The 5,127 light sources with no model of their own:

| Where | Lit by a light bake | Not lit |
| --- | --- | --- |
| In rooms (2,812) | 2,807 by their room's light bake | 5: one cave whose bake leaves out all its lights |
| Outdoors (2,315) | 2,300 by the light table | 15: 12 darkening lights (the light table only adds light), 3 in Mournhold's districts |

All lights, with a model or not:

| Lights | Lit by a light bake | Not lit | Off in the original |
| --- | --- | --- | --- |
| In rooms, with a model | 15,809 | 12 (the same cave) | 2 |
| In rooms, with no model | 2,807 | 5 | 0 |
| Outdoors, with a model | 731 | 77 (the street lamps and lanterns of Mournhold's districts) | 0 |
| Outdoors, with no model | 2,300 | 15 | 0 |

The light count of the table is now 21,726 of 21,758 lights in the build; the 32 left are the 20 light sources with no
model above and 12 lanterns outdoors near Seyda Neen whose model no table carries (their light is in the light table).
The cave is Addamasartus: its room is baked with its ambient light only. The 322 darkening lights in rooms are in their
rooms' light bakes, which add them as light instead of taking light away.

### v0.0.72-dev1, the rooms' small decorations (4 December 2026)

The largest class above, the small decorations of the rooms (bones, skulls, ribs, stakes, ropes, hooks, hanging
baskets), is carried back by the CHIM rooms stage by a method
([the rooms' fine dressing](../chim/INTERIOR_STORE.md#the-rooms-fine-dressing-v0072)). The stage run alone on every
room of the same build, once per method; the census counts a carried one as a room placement:

| Method | Rooms at 16 MB | Their decorations carried | Rooms at 32 MB | Their decorations carried | Rooms that change class |
| --- | --- | --- | --- | --- | --- |
| deferred (before) | 481 | 0 of 5,182 | 10 | 0 of 42 | 0 |
| budget (the default) | 481 | 5,182 of 5,182 | 10 | 42 of 42 | 0 |
| carried | 481 | 5,182 of 5,182 | 10 | 42 of 42 | 0 |

The 79 decorations of the Imperial Prison Ship, the opening's compiled room, are not in these rooms; from v0.0.72-dev3
the interior stage carries them back by the same method, within the ship's own map budget
([SHIP_INTERIOR.md](../SHIP_INTERIOR.md#the-holds-fine-dressing)). The census of a full build with the budget is still
to be made.

### v0.0.72-dev1, the outdoor lava and the effect objects (4 December 2026)

The v0.0.72-dev1 build counted again after two corrections of the count itself (88 seconds). The first count above
listed the 349 outdoor lava pools as missing: the world builder carves every one of them into the ground of the frames
it reaches as lava liquid, a route the count did not read. All 349 are in the build, in all 27 cells that have them
(1,363 pools over the frames that carve them, equal by cell to the world stores' own lava count). The activators are
now 6,937 in the build, 2,608 with nothing to draw and 1,368 missing.

The effect objects, which the first count named "converted nowhere" outdoors:

| Side | What becomes of them | Count | Most placed |
| --- | --- | --- | --- |
| outdoors | drawn by their model (pieces of the world) | 244 | Vivec's canal waterfalls 89, lava vents 100, chimney smoke 45, steam over lava rivers 9 |
| outdoors | effects of particles only, with no drawn shape: kept in their areas' emitter tables, which nothing draws yet | 431 | volcano steam 194, the Ghostfence's particles 132, waterfall mist 99, Mournhold's fountain spray 6 |
| outdoors | carried by no table | 3 | Seyda Neen's three chimney smokes |
| outdoors | nothing to draw (editor markers) | 6 | |
| rooms | drawn by their model | 7 | chimney smoke 6, a Sotha Sil steam vent |
| rooms | left out by the room converter's rule | 845 | waterfall mist 324, Vivec's waterfalls 284, bubbles 94, lava vents 45, volcano steam 23 |
| rooms | converted nowhere | 1 | a summoning effect of Sotha Sil's dome |
| rooms | nothing to draw (editor markers) | 9 | |

### v0.0.72-dev1, counted again: containers, the hot oil, traps, locks, owners and scripts (4 December 2026)

The same build counted a third time (108 seconds), after three more corrections of the counts themselves: the container
count's own corrections ([CONTAINERS.md](CONTAINERS.md): lockpicks and the Open spell open what they reach, every world
store's frames draw, Mournhold's districts are outdoors), and Sotha Sil's 20 hot-oil pools, which the count missed
because it knew a lava pool by its name only: the room stage draws all 20 as their rooms' molten liquid (19 in the Dome
of Udok, one in the Central Gearworks), with the bubbling loop and the 20 health a second of the script, the player hurt
by the liquid as in every lava pool.

| Kind | Placed | In the build | Nothing to draw | Missing | Not usable |
| --- | --- | --- | --- | --- | --- |
| static | 200,158 | 193,528 | 1,311 | 5,319 | 0 |
| plant | 25,786 | 25,786 | 0 | 0 | 0 |
| activator | 10,913 | 6,957 | 2,608 | 1,348 | 0 |
| door | 4,747 | 4,747 | 0 | 0 | 0 |
| container | 22,190 | 22,190 | 0 | 0 | 1 |
| harvest plant | 19,854 | 19,854 | 0 | 0 | 0 |
| light | 21,758 | 21,726 | 0 | 32 | 0 |
| item | 40,010 | 40,010 | 0 | 0 | 0 |
| person | 3,441 | 3,439 | 0 | 2 | 0 |
| creature | 1,357 | 1,354 | 0 | 3 | 0 |
| levelled creature | 7,478 | 7,474 | 0 | 4 | 0 |
| all | 357,692 | 347,065 | 3,919 | 6,708 | 1 |

Against the first count of this build: 5,476 more in the build (the 349 outdoor lava pools, the 20 hot-oil pools, 5,107
lights lit by their bakes), 5,476 fewer missing, and 1,780 fewer not usable (the one left is the courtyard barrel of the
opening, whose ring the opening takes). The missing that remain: the rooms' small decorations (5,303, which the CHIM
rooms stage's budget method above carries back), the effect objects (845 in rooms, 431 particle effects outdoors, 3 chimney smokes of
Seyda Neen), and 126 smaller ones, among them Seyda Neen's lanterns, lantern hooks, ropes and signs.

Traps, locks, keys, owners and scripts:

| What | Placed | Carried | Not a gap | Gaps |
| --- | --- | --- | --- | --- |
| trap | 468 | 468 | 0 | 0 |
| lock | 1,728 | 1,728 | 0 | 0 |
| key | 437 | 437 | 0 | 0 |
| owner | 45,083 | 44,230 | 853 | 0 |
| faction rank | 1,951 | 20 | 6 | 1,925 |
| owner's global | 35 | 19 | 1 | 15 |
| script | 11,171 | 10,932 | 239 | 0 |

Every trap (290 containers, 178 doors) is carried with a spell the engine can cast; every lock and key; every owner
(containers, items, lights and plants in their areas' tables, the 866 owned beds in the rest table, the 105 locked or
trapped doors in the door table; the owners of 510 other activators and 121 open doors matter to nothing in the original;
222 belong to activators missing from the build). Every script is compiled and attached (10,904) or carried by the
engine's own code (28); 239 people's scripts do nothing seen outside them. The gaps: the faction rank 1,919 containers,
items and lights ask, and 6 locked or trapped doors, reaches no table, so any member of the faction takes or picks them;
the global variable that frees 2 owned containers and 13 locked rent-room doors reaches no table, so they stay owned once the
room is rented. The owned beds carry both.

### v0.0.72-dev1, the engine's effect tables (4 December 2026)

The same build counted a fourth time (115 seconds), after one more correction of the count itself: it read neither of
the engine's own effect tables, so the effects they carry outdoors were counted as missing. The smoke table draws a
plume of smoke or steam at each of its rows, on by default; the glow table carries the plumes baked from an emitter's
own particles, by reference, and the engine draws them only with its glow setting on, which the game's default
configuration leaves off until its frame cost is measured.

| Side | What becomes of them | Count | Most placed |
| --- | --- | --- | --- |
| outdoors | drawn by their model (pieces of the world) | 244 | as above |
| outdoors | drawn by the smoke table | 197 | volcano steam 194, Seyda Neen's three chimney smokes |
| outdoors | carried by the glow table, drawn only with the glow on (not usable) | 132 | the Ghostfence's particles 132 |
| outdoors | effects of particles only, with no drawn shape: kept in their areas' emitter tables, which nothing draws yet | 105 | waterfall mist 99, Mournhold's fountain spray 6 |
| rooms | left out by the room converter's rule | 845 | waterfall mist 324, Vivec's waterfalls 295, bubbles 94, lava vents 45, steam 65, Mournhold's indoor waterfalls 16, Solstheim's pipes 6 |

The glow table also carries the blight cloud. The activators are now 7,287 in the build, 2,608 with nothing to draw and
1,018 missing; 133 are in the build but not usable while the glow is off. All kinds together: 347,395 in the build,
6,378 missing, 134 not usable.

### v0.0.72-dev5, the effect kinds placed (5 December 2026)

The effect kinds are placed where the original places them, on by default. The count reads them as two routes of their
own: a room map's effect row (an entity of its own class, by reference; before, any entity of a room map counted as a
map entity) and the image's effect placement table outdoors (by reference, as the glow table). A room's sheet (a
waterfall, a lava vent, a steam pipe) is in the build only when its room carries its model; its emitter's row is named in
its reason when the room's budget leaves the sheet out. The engine's switch is read from the image's default
configuration: off, the effects are counted in the build but not usable. Expected from the build inputs: the 105
outdoor effects of particles only (waterfall mist 99, Mournhold's fountain spray 6) drawn by the effect placement table;
in the rooms, the 474 effects of particles only (waterfall mist 324, bubbles 94, steam 56) drawn by their rows and the
371 sheets as far as their rooms carry them. Counted on the next full build.

### v0.0.72-dev6 (6 December 2026)

The whole-world build of v0.0.72-dev6, counted by the builder after the image (45 seconds), then counted again with one
correction of the count itself: the last chamber's collapse cuts Akulakhan and the rope bridge into moving parts (16
placements of the room, a part number each, and the room's track file naming the object of each part), which the count
did not read, so it listed both as converted nowhere. It now counts an object a room cuts into parts by its parts, and it
names the first form's death sparkles among the effect objects.

| Kind | Placed | In the build | Nothing to draw | Missing | Not usable |
| --- | --- | --- | --- | --- | --- |
| static | 200,158 | 198,847 | 1,311 | 0 | 0 |
| plant | 25,786 | 25,786 | 0 | 0 | 0 |
| activator | 10,913 | 8,295 | 2,608 | 10 | 133 |
| door | 4,747 | 4,747 | 0 | 0 | 0 |
| container | 22,190 | 22,190 | 0 | 0 | 1 |
| harvest plant | 19,854 | 19,854 | 0 | 0 | 0 |
| light | 21,758 | 21,738 | 0 | 20 | 0 |
| item | 40,010 | 40,010 | 0 | 0 | 0 |
| person | 3,441 | 3,441 | 0 | 0 | 0 |
| creature | 1,357 | 1,357 | 0 | 0 | 0 |
| levelled creature | 7,478 | 7,478 | 0 | 0 | 0 |
| all | 357,692 | 353,743 | 3,919 | 30 | 134 |

Against the fourth count of v0.0.72-dev1: 6,348 fewer missing. The rooms' small decorations are carried by the budget
method (5,590 of 5,599 decorations and effect sheets; every room keeps its Fast RAM class), the effect kinds draw the
rooms' and the outdoor effects, and the parts of the stronghold at Uvirith's Grave, the signs and wreck pieces outdoors,
Seyda Neen's lanterns, hooks and ropes and the rooms' nine actors are in the build.

The 30 still missing:

| Count | What | Why |
| --- | --- | --- |
| 12 | darkening lights outdoors | the light table outdoors only adds light |
| 6 | Vivec waterfall sheets in one room of Norenen-dur (the Basilica of Divine Whispers) | the room's budget: a 16 MB room with 24,800 bytes free before any decoration, under the 32,768 bytes every dressed room keeps free; its mist is drawn |
| 5 | light sources with no model in one cave (Addamasartus) | its room's light bake has no light at all |
| 3 | lights in Mournhold's districts | the light table outdoors does not carry them |
| 3 | lava vents in Dun-Ahhe | the room's budget: a 16 MB room with 55,568 bytes free with the store's growth, and a vent (970 triangles) does not fit with 32,768 bytes kept free; their smoke is drawn |
| 1 | a summoning effect of Sotha Sil's dome | its model has no triangles to convert |

The effect objects:

| Side | What becomes of them | Count | Most placed |
| --- | --- | --- | --- |
| outdoors | drawn by their model (pieces of the world) | 247 | as before, and Seyda Neen's three chimney smokes |
| outdoors | drawn by the smoke table | 194 | volcano steam 194 |
| outdoors | carried by the glow table, drawn only with the glow on (not usable) | 132 | the Ghostfence's particles 132 |
| outdoors | drawn by the effect placement table | 105 | waterfall mist 99, Mournhold's fountain spray 6 |
| rooms | drawn by their rows | 474 | waterfall mist 324, bubbles 94, steam 56 |
| rooms | drawn by their model | 312 | Vivec's waterfalls 289, Mournhold's indoor waterfalls 16, chimney smoke 6, a Sotha Sil steam vent |
| rooms | drawn by their model and their rows | 57 | lava vents 42, Dwemer steam pipes 15 |
| rooms | drawn by their model and two flames | 1 | the first form's death sparkles |
| rooms | left out by their room's budget | 9 | Vivec's waterfalls 6, lava vents 3 (their smoke drawn) |
| rooms | converted nowhere | 1 | the summoning effect |
