# OUTDOOR-PLANTS-NOT-DRAWN-69: Outdoor plants such as the Draggle-Tail, and Fargoth's hollow treestump, are not drawn, though the aim offers them and they can be picked or opened

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 28 November 2026, in v0.0.70-dev1 |
| Last checked | 28 November 2026, in v0.0.69-dev8, in play, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed in play, v0.0.69-dev8 (2aa7b52aa), 28 November 2026. |
| Filed | By the maintainer, on 27 November 2026, time not recorded, in v0.0.69-dev7 |
| Closed | By someone not recorded, on 28 November 2026, time not recorded, in v0.0.70-dev1; the maintainer's approval not recorded; fixed (f93d442) |
| Where | Seyda Neen and around it (seen on the Draggle-Tail plants north of the town and the hollow treestump); outdoor organic containers |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 27 November 2026, in v0.0.69-dev7 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.69-dev8 |
| Severity | high: plants and a quest stash are invisible in the world |
| Family | Harvestable plants (`harvest`) |
| Feature | Plants, ores and other harvested containers (`organic-containers`) |
| Playtest version | v0.0.69-dev7 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |
| Platform or emulator | FS-UAE, 32 MB Fast |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.69-dev8 (f93d4428) | 2026-11-28 | gate 13701 | Seyda Neen's frame draws every plant and muck pond of its own cells that nothing else drew, as CHIM statics with the island's reduced meshes; a picked one leaves the view and comes back on its refill; an outdoor plant count runs after every full build |
| confirmed in play | a session | v0.0.69-dev8 (2aa7b52aa) | 2026-11-28 | an emulator session on the v0.0.69-dev8 image: the Draggle-Tail, its neighbours and the mushrooms north of Seyda Neen drawn where the v0.0.69-dev7 image drew nothing; the build's plant count holds (organic placements drawn by none: 0 in the three game files) | every outdoor plant the original shows must be drawn |
| shipped | the v0.0.69-dev8 build | v0.0.69-dev8 (2aa7b52aa, build 2026_11_28_v0.0.69-dev8_full-v0.0.69-dev8_2aa7b52) | 2026-11-28 | the delivered build holds f93d44287 (git merge-base --is-ancestor) | the fix that draws the plants of the town frame reached a numbered build; its play check on that image is already recorded |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-27: reported in v0.0.69-dev7
- 2026-11-28: fixed in source: a gated commit, v0.0.69-dev8 (f93d4428); gate 13701: Seyda Neen's frame draws every plant and muck pond of its own cells that nothing else drew, as CHIM statics with the island's reduced meshes; a picked one leaves the view and comes back on its refill; an outdoor plant count runs after ...
- 2026-11-28: confirmed in play: a session, v0.0.69-dev8 (2aa7b52aa); an emulator session on the v0.0.69-dev8 image: the Draggle-Tail, its neighbours and the mushrooms north of Seyda Neen drawn where the v0.0.69-dev7 image drew nothing; the build's plant count holds (organic placements drawn by none: 0 in the three game files): every outdoor plant the original shows must be drawn
- 2026-11-28: shipped: the v0.0.69-dev8 build, v0.0.69-dev8 (2aa7b52aa, build 2026_11_28_v0.0.69-dev8_full-v0.0.69-dev8_2aa7b52); the delivered build holds f93d44287 (git merge-base --is-ancestor): the fix that draws the plants of the town frame reached a numbered build; its play check on that image is already recorded

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Harvestable plants (`harvest`). Harvest catalogues are built by the builder for the shipped maps and counted by the entity tracker. See [families](README.md#families).

- [CHIM-HARVEST-SPECIALS-33](CHIM-HARVEST-SPECIALS-33.md): The intro docks on CHIM have no harvestable plants: their catalogue is named after the legacy map, which a pure CHIM image leaves out
- [CHIM-NATIVE-HARVEST-MISSING-36](CHIM-NATIVE-HARVEST-MISSING-36.md): Extra CHIM-native areas get no harvest catalogue: their plants cannot be picked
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
- [PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69](PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69.md): A plant picked outdoors stays drawn until it refills, while a plant picked in a room disappears

Related bugs in other categories:

- [SEYDA-GROUND-BRIDGES-PONDS-69](SEYDA-GROUND-BRIDGES-PONDS-69.md): The coarse terrain of the town map fills in small ponds and dips around the Bitter Coast town, so some lily pads and roots are hidden

<!-- END GENERATED CATEGORY -->
