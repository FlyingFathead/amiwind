# FUNGI-FLOATING-62: Bracket fungi float in the air on the Bitter Coast with no tree under them

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Closed, since 23 December 2026, in v0.0.76-dev2 |
| Last checked | 30 November 2026 09:56 UTC, in v0.0.70-dev7, a report |
| Status reason | Closed: a duplicate of [HARVEST-HYPHA-FACIA-FLOATING-65](HARVEST-HYPHA-FACIA-FLOATING-65.md). |
| Filed | By the maintainer, on 9 November 2026, time not recorded, in v0.0.62 |
| Closed | By the developer, on 23 December 2026 at 04:43 UTC, in v0.0.76-dev2; the maintainer was not asked; a duplicate of [HARVEST-HYPHA-FACIA-FLOATING-65](HARVEST-HYPHA-FACIA-FLOATING-65.md) |
| Where | Bitter Coast: three bracket fungi in one spot |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 7 November 2026, in v0.0.62-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.62-dev1 (last seen) |
| Severity | medium: the fungi hang in the air where the tree should be, which breaks the scene and leaves nothing to pick them from |
| Family | Harvestable plants (`harvest`) |
| Feature | Placed objects (`world-objects`) |
| Playtest version | v0.0.62-dev1 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format unknown |
| Unknown because | a playtest report on the delivered dev image; the commit of the running build was not read back |
| Platform or emulator | the delivered v0.0.62-dev1 dev image (playtest) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-11-07 | v0.0.62-dev1 | noticed | v0.0.62-dev1 | - | - | - | maintainer | - |
| 2026-11-09 | v0.0.62 | filed | - | - | - | - | the maintainer | - |
| 2026-11-30 11:56 +0200 | v0.0.70-dev7 | seen again | - | - | - | - | - | Seen again on the v0.0.70-dev7 image on the Bitter Coast (cell -2,-8): bracket fungi that grow from the side of a tree trunk float beside the tree, because the tree is drawn as a flat picture that faces the viewer while the fungi keep ... |
| 2026-12-23T04:43Z | v0.0.76-dev2 | closed | - | - | - | - | the developer | a duplicate of [HARVEST-HYPHA-FACIA-FLOATING-65](HARVEST-HYPHA-FACIA-FLOATING-65.md); the maintainer was not asked |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-07: reported in v0.0.62-dev1
- 2026-11-30 11:56 +0200: seen again in v0.0.70-dev7: Seen again on the v0.0.70-dev7 image on the Bitter Coast (cell -2,-8): bracket fungi that grow from the side of a tree trunk float beside the tree, because the tree is drawn as a flat picture that faces the viewer while the fungi keep ...

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Harvestable plants (`harvest`). Harvest catalogues are built by the builder for the shipped maps and counted by the entity tracker. See [families](README.md#families).

- [CHIM-HARVEST-SPECIALS-33](CHIM-HARVEST-SPECIALS-33.md): The intro docks on CHIM have no harvestable plants: their catalogue is named after the legacy map, which a pure CHIM image leaves out
- [CHIM-NATIVE-HARVEST-MISSING-36](CHIM-NATIVE-HARVEST-MISSING-36.md): Extra CHIM-native areas get no harvest catalogue: their plants cannot be picked
- [ENGINE-HARVEST-MESSAGE-BOUND-35](ENGINE-HARVEST-MESSAGE-BOUND-35.md): The harvest pickup message joined lines into a fixed buffer without a bound
- [ENTITY-TRACKER-HARVEST-32](ENTITY-TRACKER-HARVEST-32.md): The entity tracker did not count plants placed by harvest catalogues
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

<!-- END GENERATED CATEGORY -->
