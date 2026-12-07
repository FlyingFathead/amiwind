# PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69: A plant picked outdoors stays drawn until it refills, while a plant picked in a room disappears

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 28 November 2026, in v0.0.70-dev1 |
| Last checked | 28 November 2026, in v0.0.69-dev8, in play, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed in play, v0.0.69-dev8 (2aa7b52aa), 28 November 2026. |
| Filed | By the maintainer, on 27 November 2026, time not recorded, in v0.0.69-dev7 |
| Closed | By someone not recorded, on 28 November 2026, time not recorded, in v0.0.70-dev1; the maintainer's approval not recorded; fixed (635db1e) |
| Where | the plant pick outdoors (the AmiWind pick, the default): every harvestable plant drawn by the world pieces |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 27 November 2026, in v0.0.69-dev7 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.69-dev8 |
| Severity | medium: an outdoor plant looks unpicked after the pick |
| Family | Harvestable plants (`harvest`) |
| Feature | Plants, ores and other harvested containers (`organic-containers`) |
| Playtest version | v0.0.69-dev7 |
| From commit | source e7a15c7, engine e7a15c7, CHIM world e7a15c7 |
| CHIM engine version | CHIM 0.2.2, engine e7a15c7, world format 0.11 |
| Build note | known from the build's source and notes |
| Platform or emulator | not in game (stated in the dev7 build's notes from its source; the outdoor pick itself was seen in the dev7 check session) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.69-dev8 (2907f19c) | 2026-11-27 | gate 13663 | a plant picked outdoors is taken out of the view by its world pieces' hide rows, as one in a room is, and comes back when it refills (the change is 635db1e0f) |
| fixed in source | a gated commit | v0.0.69-dev8 line (635db1e0f, gate 13663; merged as fa0780c74) | 2026-11-28 | the effect links carry hide rows for picked plants; the engine hides a picked plant outdoors and shows it again when it refills (focus_respawn); tests in test_effect_links | a plant picked outdoors stayed drawn after the pick, as if it had not been taken |
| confirmed in play | a session | v0.0.69-dev8 (2aa7b52aa) | 2026-11-28 | an emulator session on the v0.0.69-dev8 image (32 MB Fast, its own engine): the Draggle-Tail north of Seyda Neen (cell -2,-8) drawn before the press, gone at the press with the notice Picked up 1 Coda Flower; clip and stills kept | the picked plant must leave the view at once, as in the original |
| shipped | the v0.0.69-dev8 build | v0.0.69-dev8 (2aa7b52aa, build 2026_11_28_v0.0.69-dev8_full-v0.0.69-dev8_2aa7b52) | 2026-11-28 | the delivered build holds 635db1e0f (git merge-base --is-ancestor) | the fix that hides a picked plant outdoors reached a numbered build; its play check on that image is already recorded |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-27: reported in v0.0.69-dev7
- 2026-11-27: fixed in source: a gated commit, v0.0.69-dev8 (2907f19c); gate 13663: a plant picked outdoors is taken out of the view by its world pieces' hide rows, as one in a room is, and comes back when it refills (the change is 635db1e0f)
- 2026-11-28: fixed in source: a gated commit, v0.0.69-dev8 line (635db1e0f, gate 13663; merged as fa0780c74); the effect links carry hide rows for picked plants; the engine hides a picked plant outdoors and shows it again when it refills (focus_respawn); tests in test_effect_links: a plant picked outdoors stayed drawn after the pick, as if it had not been taken
- 2026-11-28: confirmed in play: a session, v0.0.69-dev8 (2aa7b52aa); an emulator session on the v0.0.69-dev8 image (32 MB Fast, its own engine): the Draggle-Tail north of Seyda Neen (cell -2,-8) drawn before the press, gone at the press with the notice Picked up 1 Coda Flower; clip and stills kept: the picked plant must leave the view at once, as in the original
- 2026-11-28: shipped: the v0.0.69-dev8 build, v0.0.69-dev8 (2aa7b52aa, build 2026_11_28_v0.0.69-dev8_full-v0.0.69-dev8_2aa7b52); the delivered build holds 635db1e0f (git merge-base --is-ancestor): the fix that hides a picked plant outdoors reached a numbered build; its play check on that image is already recorded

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
- [OUTDOOR-PLANTS-NOT-DRAWN-69](OUTDOOR-PLANTS-NOT-DRAWN-69.md): Outdoor plants such as the Draggle-Tail, and Fargoth's hollow treestump, are not drawn, though the aim offers them and they can be picked or opened

Related bugs in other categories:

- [OUTDOOR-ITEM-CHIM-COPY-STAYS-69](OUTDOOR-ITEM-CHIM-COPY-STAYS-69.md): Outdoors, a takeable item that the world's scenery also places is drawn twice at the same spot, and its scenery copy stays after the item is taken

<!-- END GENERATED CATEGORY -->
