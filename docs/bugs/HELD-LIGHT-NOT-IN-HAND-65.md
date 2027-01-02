# HELD-LIGHT-NOT-IN-HAND-65: An equipped candlestick is not held in the hand; readying shows only the fists

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 5 December 2026, in v0.0.72-dev4 |
| Last checked | 18 December 2026, in v0.0.75-dev1, in play, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed in play, v0.0.75-dev1 (15b584dd6, build 2026_12_18_v0.0.75-dev1_full-v0.0.75-dev1_15b584d), 18 December 2026. |
| Filed | By the maintainer, on 12 November 2026, time not recorded, in v0.0.65 |
| Closed | By someone not recorded, on 5 December 2026, time not recorded, in v0.0.72-dev4; the maintainer's approval not recorded; fixed (7c3718b) |
| Where | Census and Excise Office: the candlestick from the table, equipped; reproduced by the automated run of the macro mechanics/carried-lights/held_light_in_hand (tests/lookbook/held_light_in_hand.txt, the step at line 56; page docs/MACROS.md) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 12 November 2026, in v0.0.65-rc3 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.72-dev1 |
| Severity | medium: a carried light cannot be used to see by; the light is equipped but not shown |
| Family | First-person hands and torch (`torch-hands`) |
| Feature | Placed objects (`world-objects`) |
| Regression guard | look book [HELD-LIGHT-IN-HAND](../lookbook/HELD-LIGHT-IN-HAND.md) ([regression markers](../LOOKBOOK.md#regression-markers)) |
| Playtest version | v0.0.65-rc3 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |
| Platform or emulator | Raspberry Pi 4B, Amiberry, the v0.0.65-rc3 image with the rc4 test engine (the maintainer's playtest) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.72-dev2 (7c3718be, after v0.0.72-dev1) | 2026-12-04 | gate 15181 | An equipped light is held and lit in the left hand with nothing readied, in first and third person, as in the original |
| shipped | a numbered build | v0.0.72-dev1 (d47fca2, build 2026_12_04_v0.0.72-dev1_full-v0.0.72-dev1_d47fca2) | 2026-12-04 | the delivered build's commit holds the fix commit 7c3718be (git merge-base, checked 2026-12-04) | a numbered build the master builder passed holds the fix (the earliest found, searching its builds in date order) |
| confirmed in play | a play session | v0.0.72-dev4 (1d7ed40) | 2026-12-05 | the three-candle candlestick equipped outdoors at night with nothing readied: in first person it is held and lit in the left hand while the view turns (clip b3-held-light-first, stills b3-h1 to b3-h3); F raises the right fist beside it and F again lowers it, the candlestick held throughout; in third person it is held up in the left hand with its three flames (clip b3-held-light-third-orbit, still b3-h4b) | an equipped candlestick is held and lit in the left hand with nothing readied, in first and third person |
| confirmed in play | a scripted test session | v0.0.75-dev1 (15b584dd6, build 2026_12_18_v0.0.75-dev1_full-v0.0.75-dev1_15b584d) | 2026-12-18 | The look book page HELD-LIGHT-IN-HAND (macro mechanics/carried-lights/held_light_in_hand) on the v0.0.75-dev1 image in FS-UAE at 32 MB Fast: the debug torch, the glass lantern and a candle are each worn in the left hand and drawn in it in first person (three views looking down) and in third person, within the page's gap limits. The page passed; stills and a clip in the gallery. | The fix of v0.0.72-dev2 seen working in play on the current image. |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-11-12 | v0.0.65 | filed | - | - | - | - | the maintainer | - |
| 2026-11-12 | v0.0.65-rc3 | noticed | v0.0.65-rc3 | - | - | - | maintainer | - |
| 2026-12-04 01:30 +0200 | v0.0.71 | seen again | - | - | - | - | - | Seen again on the v0.0.71 release, in part: readying with F now shows the equipped candlestick in the left hand with its flames, but while nothing is readied it is not held, neither in first person nor in third person, where the original ... |
| 2026-12-05 | v0.0.72-dev4 | fixed | 7c3718b | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-12: reported in v0.0.65-rc3
- 2026-11-18: v0.0.67-dev2: Guarded by the look book page HELD-LIGHT-IN-HAND (docs/lookbook/HELD-LIGHT-IN-HAND.md): A carried light (the debug torch, the glass lantern, a candle) is held in the left hand in first and in third person; a change to the code it lives in ...
- 2026-12-04: fixed in source: a gated commit, v0.0.72-dev2 (7c3718be, after v0.0.72-dev1); gate 15181: An equipped light is held and lit in the left hand with nothing readied, in first and third person, as in the original
- 2026-12-04: shipped: a numbered build, v0.0.72-dev1 (d47fca2, build 2026_12_04_v0.0.72-dev1_full-v0.0.72-dev1_d47fca2); the delivered build's commit holds the fix commit 7c3718be (git merge-base, checked 2026-12-04): a numbered build the master builder passed holds the fix (the earliest found, searching its builds in date order)
- 2026-12-04 01:30 +0200: seen again in v0.0.71: Seen again on the v0.0.71 release, in part: readying with F now shows the equipped candlestick in the left hand with its flames, but while nothing is readied it is not held, neither in first person nor in third person, where the original ...
- 2026-12-05: confirmed in play: a play session, v0.0.72-dev4 (1d7ed40); the three-candle candlestick equipped outdoors at night with nothing readied: in first person it is held and lit in the left hand while the view turns (clip b3-held-light-first, stills b3-h1 to b3-h3); F raises the right fist beside it and F again lowers it, the candlestick held throughout; in third person it is held up in the left hand with its three flames (clip b3-held-light-third-orbit, still b3-h4b): an equipped candlestick is held and lit in the left hand with nothing readied, in first and third person
- 2026-12-18: confirmed in play: a scripted test session, v0.0.75-dev1 (15b584dd6, build 2026_12_18_v0.0.75-dev1_full-v0.0.75-dev1_15b584d); The look book page HELD-LIGHT-IN-HAND (macro mechanics/carried-lights/held_light_in_hand) on the v0.0.75-dev1 image in FS-UAE at 32 MB Fast: the debug torch, the glass lantern and a candle are each worn in the left hand and drawn in it in first person (three views looking down) and in third person, within the page's gap limits. The page passed; stills and a clip in the gallery.: The fix of v0.0.72-dev2 seen working in play on the current image.

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: First-person hands and torch (`torch-hands`). First-person hands, punches and the carried torch. See [families](README.md#families).

- [AW-20260928-18](AW-20260928-18.md): Punch blocked after Census office exit
- [BLOCK-HIDES-WEAPON-79](BLOCK-HIDES-WEAPON-79.md): In first person the weapon disappears from the right hand while the shield is raised
- [DEBUG-GALLERY-TIMING-29](DEBUG-GALLERY-TIMING-29.md): Hands unavailable in the combat and torch test rooms
- [DEBUG-TORCH-64](DEBUG-TORCH-64.md): The debug torch no longer lights with V: the console says no light is equipped
- [DEBUG-TORCH-OUT-IN-WATER-73](DEBUG-TORCH-OUT-IN-WATER-73.md): The debug torch goes out in water and is removed from the inventory
- [FIRST-PERSON-BLOCK-ITEM-TABLE-59](FIRST-PERSON-BLOCK-ITEM-TABLE-59.md): The first-person shield block refuses a shield whose model comes from the shared item model table
- [FIRST-PERSON-WEAPON-SETS-MISSING-54](FIRST-PERSON-WEAPON-SETS-MISSING-54.md): First-person hands have only 4 of the 103 original animation groups: no weapon stance or attack, spellcast, hit, swim or storm
- [FP-ARMS-CUT-62](FP-ARMS-CUT-62.md): In first person, looking down shows the forearms ending in mid-air, with no upper arms or shoulders behind them
- [FP-ARMS-LANTERN-NOT-DRAWN-HANDSIMAGE-67](FP-ARMS-LANTERN-NOT-DRAWN-HANDSIMAGE-67.md): On a test build of the per-race first-person hands, the first-person arms, the held lantern and its light are not drawn at all, looking ahead or down; the same walk on the earlier build showed the arm, the lantern and its light
- [FP-ARMS-NO-MODEL-SLOT-67](FP-ARMS-NO-MODEL-SLOT-67.md): After the race or sex is changed several times in one place, the first-person arms turn into an old hand model with holes and the held lantern is not drawn
- [FP-BARE-HAND-OTHER-SKIN-67](FP-BARE-HAND-OTHER-SKIN-67.md): In first person the bare hand of some races has another race's skin and looks gloved, unlike the arm
- [FP-FINGER-COLOUR-79](FP-FINGER-COLOUR-79.md): In first person an Argonian's bare fingers are grey and glitter like metal beside the brown arm
- [FP-FISTS-LUMP-67](FP-FISTS-LUMP-67.md): Drawing the fists in first person shows a lump in the top left corner of the view instead of the fists
- [FP-FOREARMS-BELOW-VIEW-61](FP-FOREARMS-BELOW-VIEW-61.md): In first person only the hands show: the forearms and the sleeves worn on them stay below the view
- [FP-GAUNTLET-BARE-WRIST-79](FP-GAUNTLET-BARE-WRIST-79.md): In first person the bare wrist shows through the cuff of worn gauntlets
- [FP-GUARD-ARMS-BARE-79](FP-GUARD-ARMS-BARE-79.md): In first person the arms are bare while the shield is raised, whatever gauntlets or sleeves are worn
- [FP-HANDS-PER-RACE-67](FP-HANDS-PER-RACE-67.md): In first person the Nord man, the Imperial woman and the Dark Elf and Redguard men show another race's or sex's hand, as the game's records name it, and the skin steps at the wrist
- [FP-KHAJIIT-ARM-RED-79](FP-KHAJIIT-ARM-RED-79.md): In first person a Khajiit man's arm is redder than the game's own picture of it
- [FP-WEAPON-SWAY-60](FP-WEAPON-SWAY-60.md): The weapon in first-person view moves more while walking than in the original
- [HAND-IDLE-BLINK-29](HAND-IDLE-BLINK-29.md): Fists disappear once per idle breathing cycle
- [HAND-PUNCH-COVERAGE-29](HAND-PUNCH-COVERAGE-29.md): Near-plane opening at maximum punch extension
- [HAND-PUNCH-TRANSITION-29](HAND-PUNCH-TRANSITION-29.md): Hands briefly disappear when changing into the punch animation
- [HELD-LIGHT-ALWAYS-TORCH-61](HELD-LIGHT-ALWAYS-TORCH-61.md): Any carried light held in the hand is drawn and lit as a torch
- [HELD-WEAPON-NEAR-CUT-78](HELD-WEAPON-NEAR-CUT-78.md): A long weapon held in first person loses the part nearest to the eye
- [LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67](LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67.md): With a light and a one-handed weapon equipped together, the two held items replace each other and the light shines from no visible model
- [LIGHT-NOT-PUT-AWAY-BY-KEY-72](LIGHT-NOT-PUT-AWAY-BY-KEY-72.md): A carried light that was put out stays in the hand; only the inventory puts it away
- [LOOKBOOK-CANDLE-BURNS-OUT-AT-ONCE-73](LOOKBOOK-CANDLE-BURNS-OUT-AT-ONCE-73.md): A held Iron Candlestick goes out at once, which fails the look book's held-light page
- [PICKPROBE-DRAWN-EMPTY-HAND-70](PICKPROBE-DRAWN-EMPTY-HAND-70.md): A lockpick or probe held in the hand is drawn as the empty hand and the hands play the punch
- [PLAYER-3P-HELD-ITEM-STALE-65](PLAYER-3P-HELD-ITEM-STALE-65.md): After a new weapon is given and readied, the third-person body still holds the light that was equipped before
- [PLAYER-BODY-LEG-SHAPE-39](PLAYER-BODY-LEG-SHAPE-39.md): Nord player legs appear abnormally thin in RC1
- [PLAYER-EQUIPMENT-NOT-WORN-54](PLAYER-EQUIPMENT-NOT-WORN-54.md): The player body shows no chosen head or hair, no worn clothing or armour and no weapon: it is baked per race and sex with fixed new-game looks
- [PLAYER-LIGHT-WATER-NOT-OUT-73](PLAYER-LIGHT-WATER-NOT-OUT-73.md): A light the player holds stays lit and is kept when the player swims; the original puts it out and takes it from the inventory
- [PLAYER-MOVEMENT-FRAME-SKIP-39](PLAYER-MOVEMENT-FRAME-SKIP-39.md): Third-person Nord and Khajiit fast movement loses smooth foot animation
- [PLAYER-PARTS-BAKE-REFUSED-59](PLAYER-PARTS-BAKE-REFUSED-59.md): Two body part meshes are refused by the assembled player body's parts library
- [PLAYER-PARTS-HAIR-FALSE-STOP-67](PLAYER-PARTS-HAIR-FALSE-STOP-67.md): The player-view stage stops on two of Tribunal's own Dark Elf hairs, calling them another race's part: their mesh names write the race without its space
- [PLAYER-PUNCH-THIRDPERSON-39](PLAYER-PUNCH-THIRDPERSON-39.md): Third-person punches have no visible player-body attack animation
- [PLAYER-READY-THIRDPERSON-38](PLAYER-READY-THIRDPERSON-38.md): Third-person player lacks fists-up and weapon-draw animation
- [PLAYER-TORCH-THIRDPERSON-38](PLAYER-TORCH-THIRDPERSON-38.md): Player torch and holding pose disappear in third person while light remains
- [TORCH-ACTIVATE-CRASH-25](TORCH-ACTIVATE-CRASH-25.md): Raising the fists and pressing V crashed the game: a dynamic light was marked through a negative collision root
- [TORCH-FLAME-VISIBILITY-29](TORCH-FLAME-VISIBILITY-29.md): Torch flame not visible after changing styles
- [TORCH-FUEL-29](TORCH-FUEL-29.md): Torch never burns out; no unlit or fuel state
- [TORCH-HAND-NORD-29](TORCH-HAND-NORD-29.md): Detached-looking left grip fragment in dev4
- [TORCH-HAND-SEPARATION-29](TORCH-HAND-SEPARATION-29.md): Torch grip and hand appear to break during idle and running
- [TORCH-HAND-TO-HAND-64](TORCH-HAND-TO-HAND-64.md): With a torch equipped the fists cannot fight, raising them brings the torch back and V cannot put it away
- [TORCH-INPUT-29](TORCH-INPUT-29.md): F cannot raise hands; V only prints torch state
- [TORCH-INVENTORY-PICTURE-64](TORCH-INVENTORY-PICTURE-64.md): Unequipping the torch in the inventory still shows a torch in the hand
- [WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73](WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73.md): In werewolf form, switching to third person and back to first person leaves the werewolf paws undrawn
- [WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74](WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74.md): In werewolf form, sneaking in first person with the claws put away shows no paws, while the original shows them
- [WEREWOLF-FP-CLAWS-NOT-GREY-74](WEREWOLF-FP-CLAWS-NOT-GREY-74.md): In werewolf form the first-person claws are drawn reddish-brown, while the original's first-person texture gives them a neutral dark grey

<!-- END GENERATED CATEGORY -->
