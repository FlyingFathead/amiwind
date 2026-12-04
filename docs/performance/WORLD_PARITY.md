# World object parity: what the game places, what the build carries

_Last updated with AmiWind v0.0.72-dev1 (4 December 2026)._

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
| In the build | A table of the build carries it: a piece of a CHIM world (the island, Mournhold, Solstheim, its sea), a placement of a CHIM room, a compiled room's bake, a room's liquid (a lava pool), an entity of a map, the placed item list, the actor table, the door table or a harvest catalogue. |
| Nothing to draw | The original draws nothing of it either: an editor marker, or an object with no model of a kind that is drawn by its model. |
| Missing | No table of the build carries it. It gets the first reason that applies: its land is not read by the build; its room is not in the build; nothing of its outdoor cell is; its actor row cannot be spawned; a room's actor or item that the room's actors or the placed item list leave out; a light with no model; a lava pool or an effect object; the room converter's rule; its model is converted nowhere; else carried by no table, the cause still to find. |
| Not usable | In the build, but a narrower count finds it cannot be used as in the original (an item not taken, a container not opened), or a door that leads somewhere without a row in the door table. |

Water is counted per room: a room whose original has water against the water of its built room.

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
| 431 | effect objects outdoors (volcano steam, particles, waterfall mist, spray): their models are converted nowhere |
| 349 | lava pools outdoors in 27 cells: their models are converted nowhere |
| 65 | activators outdoors carried by no table: the parts of the player's stronghold at Uvirith's Grave, Seyda Neen's signs and the road signs around it, floating wreck pieces |
| 44 | smaller classes: Seyda Neen's lanterns, log piles, fire, lantern hooks, ropes and chimney smoke, the dock lantern, two parts of the stronghold, a blight cloud, a summoning effect, two people, three rats and four levelled creature points of rooms |
| 20 | the hot-oil pools of two Sotha Sil rooms: their model is converted nowhere |

Every room whose original has water (232) has water in the build. The "not usable" column is the container count's:
locked containers without a key use yet, and the containers it cannot match to a world store.
