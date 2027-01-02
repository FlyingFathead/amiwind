# CHIM-NATIVE-HARVEST-MISSING-36: Extra CHIM-native areas get no harvest catalogue

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 31 October 2026, in v0.0.57 |
| Last checked | 27 October 2026 13:33 UTC, in v0.0.54-dev1, a report |
| Status reason | Fixed in v0.0.57; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on 11 October 2026, time not recorded, in v0.0.36 |
| Closed | By someone not recorded, on 31 October 2026, time not recorded, in v0.0.57; the maintainer's approval not recorded; fixed |
| Reopened | &bull; 27 October 2026, 13:33 UTC, version v0.0.54-dev1 |
| Where | tools/harvest_build.py plan_rows: CHIM-native harvest planned only for Seyda Neen and Balmora |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 10 October 2026, in v0.0.36-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.57 |
| Severity | high: Every CHIM town beyond Seyda Neen and Balmora has no pickable plants (regression, found in v0.0.54-dev1). |
| Family | Harvestable plants (`harvest`) |
| Regression guard | No guard recorded: no look book page and no REGRESSION marker names it |
| Regression window | Came back between v0.0.41 (commit not recorded) and v0.0.54-dev1 (commit not recorded) |
| CHIM | Engine streaming and memory ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source be5d6d3, engine be5d6d3, CHIM world be5d6d3 |
| CHIM engine version | CHIM 0.1.0, engine be5d6d3, world format 0.5 |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-10 | v0.0.36-dev1 | noticed | source | - | - | - | build | - |
| 2026-10-11 | v0.0.36 | filed | - | - | - | - | a build check | - |
| 2026-10-27T13:33Z | v0.0.54-dev1 | came back | not recorded | - | - | - | someone not recorded | Came back between v0.0.41 (commit not recorded) and v0.0.54-dev1 (commit not recorded). |
| 2026-10-31 | v0.0.57 | fixed | - | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |
| unknown | v0.0.41 | fixed | - | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Reopened, oldest first (each return, with its regression window: the cause lies between the closing's commit and the commit it was seen at):

| n | When | Version | Window | Where | What |
| --- | --- | --- | --- | --- | --- |
| 1 | 27 October 2026, 13:33 UTC | v0.0.54-dev1 | Came back between v0.0.41 (commit not recorded) and v0.0.54-dev1 (commit not recorded) | not recorded | Found by the combat playground MiniWind of v0.0.54-dev1: harvest_build.plan_rows uses runtime_towns()[:2] and the engine's AW_HarvestFollow follows only those, so a CHIM town made from the game data (Vivec and every other) has no pickable ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-10: reported in v0.0.36-dev1
- 2026-10-27T13:33Z: came back in v0.0.54-dev1 (fixed in v0.0.41 before): Found by the combat playground MiniWind of v0.0.54-dev1: harvest_build.plan_rows uses runtime_towns()[:2] and the engine's AW_HarvestFollow follows only those, so a CHIM town made from the game data (Vivec and every other) has no pickable ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.41-dev5 (16 October 2026)._

## Status: 27 October 2026

Reopened as a regression (fixed in v0.0.41). Found by the combat playground MiniWind of v0.0.54-dev1: harvest
catalogues exist only for the two fixed towns, Seyda Neen and Balmora (`harvest_build.plan_rows` takes the first two
runtime towns, and the engine's harvest follow code follows only those). A CHIM town made from the game data, Vivec and
every other, has no pickable plants. The coverage failure HARVEST-CHIM-COVERAGE-ONE-AREA-48 was its symptom. A MiniWind
mitigation (a warning instead of a failure at the check) is on branch v0.0.54-combat and not merged; catalogues for
every CHIM town are still to do.

## Status: 10 October 2026

Open. Found while fixing BUILD-IMAGE-CHIM-NATIVE-TOWN-36.

## Symptom

A CHIM-native area other than Seyda Neen and Balmora (first case: the Bitter Coast test area) is built with no
harvest catalogue, so its mushrooms and plants are expected not to be pickable, although the legacy maps of the same
cells had them.

## Where

`tools/harvest_build.py`, `plan_rows`: CHIM-native harvest rows are planned only for the two towns.

## How it happened

CHIM-native harvest was written for the two CHIM towns; extra areas from the town table were not part of it.

## Why it was not caught

No build had an extra CHIM-native area before, and no check compares an area's harvest catalogue with the
harvestable placements of its cells.

## Reproduction

Always: build an extra town CHIM-native (`--chim-native-towns on --extra-town ID`) and look for its catalogue.

## Repair

Planned: plan harvest rows for every CHIM-native area from the area list, reusing what the legacy harvest stage made
for those cells.

## Verification

To do: the Bitter Coast area's catalogue lists its harvestable placements; a pick test in game.

## Prevention

A check that every CHIM area's harvestable placements are in its catalogue.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Open, regression (27 October 2026, v0.0.54-dev1, found by the combat playground MiniWind): harvest catalogues exist only for the two fixed towns, Seyda Neen and Balmora: tools/harvest_build.plan_rows takes runtime_towns()[:2] and the engine's AW_HarvestFollow follows only those, so a CHIM town made from the game data (Vivec and every other) has no pickable plants at all. A MiniWind-side mitigation (a warning instead of a failure at the coverage check) is on branch v0.0.54-combat (5da351c3), not merged; the real fix, catalogues for every CHIM town, is not made yet. Fixed in v0.0.57 (2026-10-31, branch v0.0.57-rel-actors): the image step makes harvest catalogues for every region of every town whose region table the image ships, not only Seyda Neen and Balmora (tools/harvest_build.py plan_rows took runtime_towns()[:2]); the engine already followed any town's regions on its frame map (aw_region.c AW_RegionAt, aw_harvest_runtime.c AW_HarvestFollow). Image step only: the CHIM world is not re-keyed (it left these plants out before). The preflight check for a town without region frames around it (BUILD-HARVEST-TOWN-PLAN-54) no longer applies to a town with a region table. Tests: tests/test_harvest_build.py, tests/test_build_preflight.py. In-game proof waits for a build. Saves (checked 2026-10-31): the engine refuses a save whose content fingerprint differs from the image's (aw_save.c: AW_SLOT_OTHER_DATA, the slot is not loaded; nothing is misplaced). The fingerprint (build_aga.py, id1/save-content.bin) already covers every world map file, the guard torch, night lighting and section tables and every harvest catalogue, so a save of an earlier release is already refused by any new release image; the new town catalogues add no new loss.
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Harvestable plants (`harvest`). Harvest catalogues are built by the builder for the shipped maps and counted by the entity tracker. See [families](README.md#families).

- [CHIM-HARVEST-SPECIALS-33](CHIM-HARVEST-SPECIALS-33.md): The intro docks on CHIM have no harvestable plants: their catalogue is named after the legacy map, which a pure CHIM image leaves out
- [ENGINE-HARVEST-MESSAGE-BOUND-35](ENGINE-HARVEST-MESSAGE-BOUND-35.md): The harvest pickup message joined lines into a fixed buffer without a bound
- [ENTITY-TRACKER-HARVEST-32](ENTITY-TRACKER-HARVEST-32.md): The entity tracker did not count plants placed by harvest catalogues
- [FUNGI-FLOATING-62](FUNGI-FLOATING-62.md): Bracket fungi float in the air on the Bitter Coast with no tree under them
- [HARVEST-BITTERCOAST-29](HARVEST-BITTERCOAST-29.md): Only one of three nearby Bitter Coast mushrooms reportedly usable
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

Related bugs in other categories:

- [BUILD-IMAGE-CHIM-NATIVE-TOWN-36](BUILD-IMAGE-CHIM-NATIVE-TOWN-36.md): The image step of a CHIM-native town read legacy region maps that are never built: the Bitter Coast test build failed at the end of its image step on maps/bc000.bsp
- [HARVEST-CHIM-COVERAGE-ONE-AREA-48](HARVEST-CHIM-COVERAGE-ONE-AREA-48.md): The image step harvest coverage check failed on every CHIM world of one area (every MiniWind sandbox of one town)

<!-- END GENERATED CATEGORY -->
