# Town containers and inventory plan

_Last updated with AmiWind v0.0.75-dev13 (21 December 2026)._

<!-- contents start -->
## Contents

- [Status: 13 November 2026](#status-13-november-2026)
- [The original plan](#the-original-plan)
- [Host mapping](#host-mapping)
- [Small implementation stages](#small-implementation-stages)
- [Memory, lookup tables and tests](#memory-lookup-tables-and-tests)
- [Refresh policy and safer behavior](#refresh-policy-and-safer-behavior)

<!-- contents end -->

## Status: 13 November 2026

Containers open into the container strip ([INVENTORY.md](INVENTORY.md), "The container strip") with their original
contents (items and levelled lists), owners (taking is theft), lock levels and keys; taken items stay taken on the
world change list. The world-wide table below is counted from the base master and the v0.0.65 release build with
`tools/container_census.py --data-files DIR --run RUN` (add `--boxes` to count this tree's exterior boxes).

| | Interior | Exterior |
| --- | --- | --- |
| Placed containers | 17,180 | 22,225 |
| Organic (flora, harvested, never opened) | 3,725 | 21,238 |
| To open | 13,455 in 982 cells | 987 in 213 cells |
| Name a levelled list | 9,132 | 494 |
| Locked / trapped / keyed | 1,029 / 277 / 128 | 12 / 5 / 2 |
| Owned | 8,243 | 315 |
| Openable in the v0.0.65 build | 13,397 | 0 |

Indoors a container is aimed at by its drawn placement box in the room record. Outdoors there is no room record, and
the near-the-reference-point test missed nearly every container standing on the ground (OUTDOOR-CONTAINER-AIM-66).
From v0.0.66 the builder carries each exterior container's measured model box in its focus row (56 container models,
measured once from the original data), as the named signposts do, and the view ray is tested against it: all 987
exterior containers have a box; the most boxes in one 3 x 3 cell window is 154, in one room 99. Room containers carry
the box too: in a CHIM room the room record's placement box is asked first, and the two room maps of the opening that
are not CHIM rooms (the Imperial Prison Ship, 46 containers, and the Census and Excise Office, 12) use the box.

Plants and the other organic containers (v0.0.69-dev7): the small mushrooms and the bracket fungi on the Bitter Coast
trees are the harvest's, picked by the use key. Every other organic container is used by Options > Prefs > Plant and
mushroom picking ([KEYMAPS.md](KEYMAPS.md), "Options"). Under AmiWind, the default, a plant, kwama egg sack, kollop,
spore pod or ore or gem rock is picked with one press: its contents go into the inventory with the pick sound, no window
opens, and it is not aimed at again until it refills; a picked plant is taken out of the view, in a room and outdoors (v0.0.69-dev8), until it
refills; a rock always stays drawn. Under Original each one opens its container window, as in the
original, where an organic container opens like any other unless its mesh says it is picked. Stashes keep their window
under both values: Fargoth's hollow treestump in Seyda Neen ([FARGOTH-STASH-STUMP-69](bugs/FARGOTH-STASH-STUMP-69.md)),
Ahnassi's two barrels and the Fighters' and Mages' Guild supply chests. The respawn flag does not tell a plant from a
stash (the egg sacks, rocks and kollops do not respawn, the supply chests do), so the builder takes the groups of
`config/harvest-flora.json`. Counted on the three masters: 140 organic records, 12 of the harvest (2,945 placements),
101 picked (22,502), 22 rocks picked and kept drawn (234), 5 with their window (14). Counted on the
v0.0.69-dev5 data: 22,750 such placements are used now (19,880 outdoors, 2,870 in rooms); 2,945 stay picked. Indoors they are
aimed at by their room placement's box. Outdoors their 111 models carry measured boxes too (v0.0.69-dev7); a plant's box holds its leaves and stems whole, so what the view ray meets
inside it (an item, a sign, a person, a smaller plant, a mushroom to pick) is aimed and used first, a plant to pick
nearer than a container takes the use, and from inside a plant's box the plant is aimed at its centre point as before.
With them the most boxes in one 3 x 3 cell window is 1,183; the engine's box table holds as many boxes as rows (1,536),
and the builder refuses a place past it.

A trapped container or door casts its trap spell on the player when used and does not open; the trap is then used up
(saved), and the key that opens its lock disarms it (since v0.0.64). Levelled entries are rolled once, on the first
open, at the player's level then, by the list's flags (chance none, every level or the highest at or below, a roll
for each or one for the count), and kept on the world change list.

An entry with a negative count in the game's data restocks: a merchant who owns the container sells it without it
leaving ([BARTER_WINDOW.md](BARTER_WINDOW.md), "Trading"). Each entry keeps its own mark through the build (the count's
sign in the focus table and in the area tables), and what a restocking levelled entry gave carries a mark beside it on
the world change list, saved with the game. In a saved game made before v0.0.75-dev13 a ware already bought stays gone,
and what a levelled entry had given by then does not restock.

A script's AddItem, RemoveItem and GetItemCount on a placed container change and read its contents (the data's list with
the world change list's changes, kept and saved; a script's change is never theft), however the line names the
container: by its id from another object's script (Fargoth's hiding place is filled this way at night by the lighthouse
lookout's script: 300 gold, a journeyman's lockpick, and Fargoth's ring when he got it back), from the container's own
script with no target, or typed on the console with the container as the target (`"flora_treestump_unique"->additem
gold_001 300`). Up to v0.0.69-dev7 only the first form reached the contents; the other two answered 0
(CONSOLE-ADDITEM-PLACED-CONTAINER-69).

A container whose own script reads OnActivate takes the use key: the script decides, and only its Activate opens the
container (the lock, the trap and the window then come as for any other). Thirty-six containers of the three masters
work this way: the two cursed chests of the Daedric shrines (a Dremora Lord appears before they open), the nobleman's
chest of Sandas Ancestral Tomb (the first use wakes the skeletons and keeps it shut), Fargoth's hollow treestump, and
in Bloodmoon the 26 Stalhrim deposits (they open only with the Nordic pick), Antonius Nuncius' desk and closet, the
chest in Uryn Maren's house, the Greedy Man's Bag, Hircine's chest and the totem chest. Up to v0.0.70-dev3 the
Bloodmoon ones never opened at all: their script names them by another form of their reference number than the one
their row in the game's lists carries, and the script's Activate found no row (CONTAINER-SCRIPT-ACTIVATE-67). An item
whose script passes the use on is found the same way.

## The original plan

Planning status, 27 September 2026, after checkpoint-014. Native containers and
player inventory are not implemented. The current scenery pass selects STAT and
DOOR placements; including a CONT mesh alone would not implement its contents.

## Host mapping

Audit CONT base records and their placed CELL references within the agreed
[starting area](history/superseded/SEYDA_NEEN_SCOPE.md), including later interior destinations.
Keep a shared base definition separate from each placed container's identity.
Retain model, name, inventory entries/counts, capacity/flags and script links;
preserve placement metadata relevant to ownership, locks, traps and initial
state. Verify exact field semantics against owned records and primary reference
implementation before enabling a rule. Unsupported fields must be reported.

Resolve item IDs through an indexed item table, including their type, name,
weight and required presentation resources. Preserve leveled-list references
instead of pretending that the list ID is an ordinary item. Export provenance,
dependency hashes and missing-reference diagnostics. Original item data, text,
icons and meshes remain in the private converted output.

Do not infer that every visible barrel, sack or chest is interactive by its mesh
name. Use the record type and placement. Conversely, shared mesh identity must
not cause two containers to share mutable inventory.

## Small implementation stages

| Stage | Intended result | Acceptance gate |
| --- | --- | --- |
| Placement | Recognizable containers with appropriate collision and stable placed-reference IDs | No missing/duplicate placements or new blocked walking routes; source flags remain visible in the audit. |
| Basic interaction | Activate one supported container within reach/line of sight; readable item list, take/put/close | Correct quantities, no duplication/loss, no movement or attack input leaking through the panel. |
| Local state | Changes survive closing/reopening and exterior/interior round trips | Two instances of the same base remain independent; unloaded geometry does not reset contents. |
| Gameplay rules | Ownership, capacity, locks/traps, scripts, leveled contents and respawn behavior where supported | Match documented source behavior with focused fixtures; unsupported rules remain explicit. |
| Persistent saves | Player and container state survive quit/restart | Versioned state, consistent item counts and safe interrupted-write recovery. |

Start with a deliberately selected, audited simple container. Do not enable
general town looting before ownership/crime and script dependencies are understood.
Unsupported locked, trapped, scripted or unresolved containers should remain
noninteractive with clear prototype feedback. This is a temporary feature limit,
not an invented replacement for their original behavior.

Item transfers need one validated state change covering both inventories: check
item identity, quantity, available capacity and supported rules before committing.
Once leveled contents are supported, their resolved state must survive ordinary
area reloads; regeneration/respawn follows an explicit source-compatible policy.
Full equipment, barter, theft witnesses and quest reactions build on this layer.

## Memory, lookup tables and tests

Perform record resolution and dependency gathering on the host. Share immutable
base/item definitions; keep only nearby container headers, the open inventory
and needed text/icons resident. Store mutable changes by placed-reference ID.
Evaluate sparse deltas against bounded snapshots instead of assuming either is
always smaller. Disk storage is not permission for unbounded lookups per frame.

Measure open latency, lookup/cache reads, UI memory, state size and audio deadline
misses during interaction and scene transitions. Test identical-base instances,
partial stack transfers, zero/invalid quantities, capacity rejection, missing
item IDs, close/reopen and repeated scene round trips. Add save/restart and
interrupted-write tests when persistence exists. Public fixtures use fictional
items and records, never extracted game data.

## Refresh policy and safer behavior

The maintainer specifically requests sensible refresh/persistence. Ordinary scene
unload/re-entry is not a refresh trigger. Preserve taken/added items by placed
reference, including player storage, and resolve leveled contents once per
initialization/explicit reset event. Audit original flags, delays, scripts and
cell-reset eligibility before choosing compatibility semantics. Any safer-storage
or no-respawn alternative must be an explicit rule recorded in saves, rather than
silently changing source defaults. Tests must cover time jumps, unloaded cells,
re-entry, player-added items, quest containers and repeated save/load.

The private vicinity audit now inventories CONT references and retains ordered
base/reference fields; flag semantics are not yet implemented by that audit.
