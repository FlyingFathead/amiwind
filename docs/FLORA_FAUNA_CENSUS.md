# Flora and fauna census: every plant and creature the game places

_Last updated with AmiWind v0.0.76-dev1 (22 December 2026)._

Every plant, tree and creature that Morrowind, Tribunal and Bloodmoon place, counted per land and region against what
a build carries into the game. What is in the game is built: a place the build leaves out is counted by
[release_completeness](../tools/release_completeness.py), every placed object of every kind by the
[world object parity](performance/WORLD_PARITY.md) count, and this census holds the plants and creatures to that
rule. The builder makes it after every full image, from the world object parity count of the same run, and fails the
build result when a plant or creature is missing, deferred or left out without a stated reason.

The tool is [tools/flora_fauna_census.py](../tools/flora_fauna_census.py); its stated reasons are in
[config/flora-fauna-census.json](../config/flora-fauna-census.json).

## What is counted

- **Flora**: a placed reference whose model file name holds `flora_` or `scum_` (the original names every plant mesh
  this way: trees, stumps, logs, grass, ferns, bushes, kelp, the pickable plants, and the green muck ponds), a static
  or container the builder files as a tree, plant, giant mushroom or harvest plant, and every organic container (the
  original's Organic flag: plants, fungi, egg sacks, shells and ore). An editor marker is never counted.
- **Fauna**: a placed reference of a creature record, dead bodies included, or of a levelled creature list.

Each reference gets its land (Vvardenfell, Mournhold, Solstheim, or the interiors of each, by the master that first
defines its region or room) and its region.

## The states

| State | Meaning | Passes |
|---|---|---|
| placed | a route of the build carries it: a plant drawn, a creature spawned when its place loads | yes |
| run time | a levelled creature point the build carries; the engine rolls its list when the cell loads, as the original does | yes |
| deferred | the image's own record of a land with a store of its own lists it as deferred, or only the actor table carries it there: no frame map row holds it. A deferred levelled point is stated per list: the player level from which the build's roll of its list gives a creature, or that its list gives nothing in this build | no |
| left out | no route, for a reason the build states (its master is not read, its room is not in the build, the image's record leaves it out) | no |
| partly missing | a levelled point the build carries whose list loses a share of its roll: an entry naming a person or creature that the build's actor table has no spawnable base for | no |
| missing | no route and no stated reason, or a levelled point whose list gives nothing in the build at every level where the original gives an actor | no |

A levelled list's roll is the engine's own rule: the chance of none first; every entry at or below the player's level,
or only the highest level's, by the list's flag; one picked at random; a list inside a list rolled again. The census
rolls each list at the player levels where its result can change and compares the original with the build.

## The gate

Each state that does not pass needs a group in `config/flora-fauna-census.json`: its class, its state, optionally its
lands, a pattern on the reason and record ids, the register entry that tracks it, its reason in plain words, and the
most references it may hold. A reference that no group covers, or a group past its most, is a problem. The builder
runs the census after the world object parity count; a problem, or a census that could not be made, ends the build
with exit code 7 ([BUILD_OUTPUT.md](BUILD_OUTPUT.md)). The stages passed and stay reusable. A group's most is lowered
as fixes land and is never raised without its register entry.

The run folder gets `flora-fauna-census.json`, `flora-fauna-census.md` and `flora-fauna-census-full.json`; they are
private, as they name the game's record ids, cells and positions. To count a finished run by hand:

```text
python3 tools/flora_fauna_census.py --data-files DIR --run RUN [--out FILE] [--md FILE] [--full FILE]
```

Without `--parity-refs`, the tool judges the run with the world object parity count itself; it reads the image's
world stores one frame at a time (on the v0.0.76-dev1 full image: about 1.2 GB of memory, 85 seconds with one worker).

Not counted here: what the engine draws or spawns in play (a cull at run time, a level of detail, a model that draws
nothing). Spots for that are checked in play.

## Measurements

### v0.0.76-dev1 (22 December 2026)

| Land | Plants | of them placed | Creatures | placed | run time | deferred | missing |
|---|---|---|---|---|---|---|---|
| Vvardenfell | 63,143 | 63,142 | 5,415 | 333 | 5,082 | 0 | 0 |
| Vvardenfell interiors | 9,386 | 9,386 | 1,800 | 530 | 1,245 | 0 | 25 |
| Mournhold districts | 563 | 563 | 8 | 8 | 0 | 0 | 0 |
| Mournhold interiors | 539 | 539 | 349 | 236 | 88 | 0 | 25 |
| Solstheim | 5,468 | 5,468 | 984 | 120 | 4 | 860 | 0 |
| Solstheim interiors | 44 | 44 | 279 | 130 | 103 | 0 | 46 |
| **All** | **79,143** | **79,142** | **8,835** | **1,357** | **6,522** | **860** | **96** |

Every Solstheim region's plants are placed (Isinfier Plains 2,273, Hirstaang Forest 2,201, Felsaad Coast 805, Brodir
Grove 97, Thirsk 92; the original places none in the Moesring Mountains).

The gaps, each with its stated reason:

- **One plant**: the ash tree a script reveals at Uvirith's Grave (SCRIPTED-TARGETS-NOT-IN-IMAGE-68).
- **96 levelled points in rooms spawn no one** (LEVELLED-LISTS-NPC-ENTRIES-GIVE-NOTHING-76): their lists name only
  people, and the actor table has no base for a person that only a list names. They are the Dark Brotherhood
  attackers' points in Old Mournhold (25), the vampire cattle of six vampire lairs (25), the hags of two Solstheim
  caves (29), the berserkers of one cave (15) and two barrows (2).
- **860 Solstheim levelled points are deferred** (SOL-ACTORS-860-DEFERRED-76): no frame map row holds them; the actor
  table carries them.
  - 634 of them roll a creature at run time: 423 from the first level, 35 from level 20, 72 from level 40 and 104 from
    level 60, each as its list does in the original.
  - 226 give nothing in this build (LEVELLED-LISTS-NPC-ENTRIES-GIVE-NOTHING-76): their lists name only people (four
    regions' lists of berserkers and hags, the smugglers, the reavers and the wilderness werewolves in their human
    form).

### In play (v0.0.76-dev1, 22 December 2026)

Stills at six camera spots in three Solstheim cells (Hirstaang Forest -20,18, Isinfier Plains -22,20, Felsaad Coast
-19,24), four directions each, compared plant by plant with the original's placements around each spot:

- Every tree, log and stump in clear view within about 1,300 units is drawn: 30 of 33 trees (the other 3 stand
  behind nearer trees) and 3 of 5 logs and stumps (the other 2 are too far in fog or behind a slope).
- The grass in clear view is drawn (3 of 7 tufts; the other 4 are too small at that range or behind a slope).
- Shrubs and the pickable plants (belladonna, holly) were 800 units or further away in every still: not judged yet;
  a closer look is next.
- No plant was seen missing.
- A spruce canopy about 170 units from the camera is drawn as one solid black shape; canopies further away are drawn
  with their needles (FENCE-PLACED-ORIGIN-68).

In Old Mournhold's Manor District the game places no actor at all, where the original rolls its 11 levelled assassin
points (LEVELLED-LISTS-NPC-ENTRIES-GIVE-NOTHING-76).

Not checked yet: whether the deferred points spawn in play.
