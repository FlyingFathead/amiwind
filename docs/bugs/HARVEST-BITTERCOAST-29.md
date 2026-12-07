# HARVEST-BITTERCOAST-29: Only one of three nearby Bitter Coast mushrooms can be picked

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.36 (date not recorded) |
| Last checked | 10 October 2026, in v0.0.33, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.33 (38 releases); the last look: a sighting, 10 October 2026. |
| Filed | By the maintainer, on a date not recorded, in a version not recorded |
| Closed | Not closed |
| Where | Bitter Coast cluster 266620-266622 (map vf0850 and its neighbours); aw_harvest_runtime.c target() |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 6 October 2026, in v0.0.29-rc2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.29-rc2, v0.0.33 (last seen) |
| Severity | medium: Placed mushrooms that are drawn cannot be picked: 51 of 934 plants island-wide |
| Family | Harvestable plants (`harvest`) |
| Feature | Plants, ores and other harvested containers (`organic-containers`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-06 | v0.0.29-rc2 | noticed | - | - | - | - | maintainer | - |
| 2026-10-10 | v0.0.33 | seen again | - | - | - | - | - | HARVEST-BITTERCOAST-29 and HARVEST-PLANTS-IN-COLLISION-33: HARVEST-BITTERCOAST-29: seen again in v0.0.33 at the same Bitter Coast cluster. |
| unknown | unknown | filed | - | - | - | - | the maintainer | - |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-06: reported in v0.0.29-rc2
- 2026-10-06: HARVEST-BITTERCOAST-29: one of three nearby mushrooms usable: Open RC2 playtest report in Bitter Coast: only one of three nearby mushrooms could be eaten.
- 2026-10-10: seen again in v0.0.33: HARVEST-BITTERCOAST-29 and HARVEST-PLANTS-IN-COLLISION-33: HARVEST-BITTERCOAST-29: seen again in v0.0.33 at the same Bitter Coast cluster.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.42-dev1 (17 October 2026)._

## Status: 10 October 2026

Cause found and fixed in source for v0.0.34 (engine pick rule plus an island-wide pick audit that
gates the image); maintainer playtest pending. Seen again by the maintainer in v0.0.33 at the same cluster.

## Symptom

In the Bitter Coast, of three Luminous Russula growing together, one can be picked; looking at the
other two shows no prompt and the use key does nothing. Reported in v0.0.29-rc2 (global about
-15287 -59485 735) and again in v0.0.33 (global -15174 -59631 692, local -209 -59 -210, map vf0850,
facing west).

## Where

- The three plants are references 266620, 266621 and 266622 (`flora_bc_mushroom_02`, `_01`, `_05`;
  all Luminous Russula, organic containers with the same leveled list). All three are in the
  harvest catalogues of the maps around them (vf0770 to vf0852); species and catalogues are not the
  cause.
- Engine: `aw_harvest_runtime.c` `target()`, the pick ray of the prompt and the use key.

## How it happened

`target()` traces a point 72 units along the view (`SV_Move`, world and solid entities) and accepts a
plant only when its box is entered before that trace hits something. Collision of converted scenery
is an approximation: the Bitter Coast tree beside the cluster (reference 266608, drawn as a sprite)
has a convex collision piece that also fills the open space under its roots, where 266621 and 266622
grow. The view trace stops on that invisible solid before it reaches either plant, so neither can be
the target; 266620 stands just outside it.

## Why it was not caught

The v0.0.29 report was recorded without map or reference IDs and never reproduced. No check replayed
the pick ray: the harvest gates check catalogues, bounds, heap and geometry clearance, not whether a
placed plant can actually be picked.

## Reproduction

Offline, with `tools/harvest_pick_audit.py audit` on the v0.0.33 image: at the maintainer's position the
replayed pick ray picks 266620 and is stopped by 266608's collision for the other two (both have
their centre inside that solid). Island-wide, 51 of the 934 placed plants could not be picked from
any standing position within reach (32 Luminous Russula, 19 Violet Coprinus). Every one of the 51 has
its centre inside a solid: 32 inside world collision (terrain), 19 inside a tree's or rock's
collision entity.

## Repair

Shared layer, one rule for every map type (legacy maps and CHIM, brush plants and alias proxies): a
solid that contains the plant's own centre does not hide that plant. `target()` keeps the earlier
test for every plant (box entered before the view trace's hit) and, only for a plant whose box lies
on the ray but beyond the hit, makes a point test at the box centre; if that point is inside a solid,
the plant stays a candidate. A wall between the eye and a plant in the open still hides it.

## Verification

- Native tests: the runtime fixture (brush plants) and the alias-proxy fixture each check that a
  solid in front hides the plant and that a solid enclosing the plant does not.
- `tools/harvest_pick_audit.py` on the v0.0.33 maps: 51 plants unpickable with the earlier rule, 0
  with the new one (934 plants, 325 maps); 9 plants have no standing position within reach (water or
  steep ground) and are reported, not judged.
- Not yet: maintainer playtest at the reported cluster.

## Prevention

The image step runs the pick audit on the final maps right after the harvest catalogues are
installed, before any disk is made, and stops the build if a placed plant cannot be picked
(`config/harvest-pick-known.json` lists accepted exceptions with their bug ID; it is empty). The
collision approximations that enclose plants are tracked as
[HARVEST-PLANTS-IN-COLLISION-33](HARVEST-PLANTS-IN-COLLISION-33.md).

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Harvestable plants (`harvest`). Harvest catalogues are built by the builder for the shipped maps and counted by the entity tracker. See [families](README.md#families).

- [CHIM-HARVEST-SPECIALS-33](CHIM-HARVEST-SPECIALS-33.md): The intro docks on CHIM have no harvestable plants: their catalogue is named after the legacy map, which a pure CHIM image leaves out
- [CHIM-NATIVE-HARVEST-MISSING-36](CHIM-NATIVE-HARVEST-MISSING-36.md): Extra CHIM-native areas get no harvest catalogue: their plants cannot be picked
- [ENGINE-HARVEST-MESSAGE-BOUND-35](ENGINE-HARVEST-MESSAGE-BOUND-35.md): The harvest pickup message joined lines into a fixed buffer without a bound
- [ENTITY-TRACKER-HARVEST-32](ENTITY-TRACKER-HARVEST-32.md): The entity tracker did not count plants placed by harvest catalogues
- [FUNGI-FLOATING-62](FUNGI-FLOATING-62.md): Bracket fungi float in the air on the Bitter Coast with no tree under them
- [HARVEST-CHIM-REGION-LOSS-41](HARVEST-CHIM-REGION-LOSS-41.md): Harvestable plants lost on CHIM region cells: six cells place fewer or different plants than the baseline
- [HARVEST-EXPANSION-FLORA-62](HARVEST-EXPANSION-FLORA-62.md): The plants placed by the Tribunal and Bloodmoon masters are not harvestable
- [HARVEST-EXTRA-TOWNS-32](HARVEST-EXTRA-TOWNS-32.md): Opt-in towns get no harvestable mushrooms
- [HARVEST-GEOMETRY-GATE-32](HARVEST-GEOMETRY-GATE-32.md): The harvest geometry gate was never re-run on the shipped Seyda Neen maps
- [HARVEST-HYPHA-FACIA-FLOATING-65](HARVEST-HYPHA-FACIA-FLOATING-65.md): In Seyda Neen a Hypha Facia mushroom that grows on a tree's side floats in the air
- [HARVEST-INTERIOR-PICK-47](HARVEST-INTERIOR-PICK-47.md): Mushrooms inside interiors cannot be picked
- [HARVEST-ORE-ROCKS-62](HARVEST-ORE-ROCKS-62.md): The ore and gem rocks in the mines cannot be mined
- [HARVEST-ORGANIC-PLANTS-47](HARVEST-ORGANIC-PLANTS-47.md): Only the small mushrooms can be picked; every other harvestable plant is scenery
- [HARVEST-PILOT-SHIPPING-32](HARVEST-PILOT-SHIPPING-32.md): 24 Seyda Neen maps still ship the six-plant pilot harvest catalogue
- [HARVEST-PLANTS-IN-COLLISION-33](HARVEST-PLANTS-IN-COLLISION-33.md): 51 placed harvest plants have their centre inside converted collision (terrain or a tree's convex root piece)
- [HARVEST-SEYDA-STALE-32](HARVEST-SEYDA-STALE-32.md): v0.0.31 ships Seyda Neen harvest catalogues made for older map versions
- [HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47](HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47.md): Some mushrooms in the Seyda Neen region cannot be picked: a tree sprite blocks the pick
- [HARVEST-TREE-FUNGUS-62](HARVEST-TREE-FUNGUS-62.md): The bracket fungi growing from the tree trunks cannot be picked
- [HARVEST-WORLD-29](HARVEST-WORLD-29.md): Original mushroom placement, picking and persistent state worldwide
- [HOLLY-BUSH-HARVEST-TWO-WAYS-72](HOLLY-BUSH-HARVEST-TWO-WAYS-72.md): On Solstheim one holly bush is harvested at once while the one next to it opens a "Holly Bush" container window with "Take All"
- [OUTDOOR-PLANTS-NOT-DRAWN-69](OUTDOOR-PLANTS-NOT-DRAWN-69.md): Outdoor plants such as the Draggle-Tail, and Fargoth's hollow treestump, are not drawn, though the aim offers them and they can be picked or opened
- [PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69](PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69.md): A plant picked outdoors stays drawn until it refills, while a plant picked in a room disappears

<!-- END GENERATED CATEGORY -->
