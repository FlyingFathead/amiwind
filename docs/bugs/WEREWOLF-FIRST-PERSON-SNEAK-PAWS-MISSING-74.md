# WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74: In werewolf form, sneaking in first person with the claws put away shows no paws, while the original shows them

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 15 December 2026, in v0.0.74-dev3 |
| Last checked | 15 December 2026, in v0.0.74-dev3, in play, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed in play, v0.0.74-dev3 (d3b490c4d, build 2026_12_15_v0.0.74-dev3_full-v0.0.74-dev3_d3b490c), 15 December 2026. |
| Filed | By a worker, on 14 December 2026 at 11:32 UTC, in v0.0.73 |
| Closed | By the developer, on 15 December 2026 at 05:53 UTC, in v0.0.74-dev3; approved by the maintainer; fixed (716b1ed, gate 17997) |
| Where | the player in werewolf form, first person, sneaking with the claws put away (anywhere; checked at Skaal Village) |
| Map | `sl0112` (exterior, Bloodmoon) |
| Coordinates | global -159040 213038 3014; local 175 -1012 753; facing N 000, tilt P:0; cell Skaal Village (-20, 26); Felsaad Coast Region; from a session report |
| First noticed | 14 December 2026, in v0.0.73 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.74-dev2 |
| Severity | low: a sneaking werewolf shows no paws in first person; play goes on |
| Family | First-person hands and torch (`torch-hands`) |
| Feature | The player's body and gear (`player-body`) |
| Playtest version | v0.0.73 |
| From commit | source 1f6e3ae, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine unknown, world format unknown |
| Unknown because | found in the code of the v0.0.73 release line and the original's animation data, not from a build receipt |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| confirmed in play | a scripted session | v0.0.74-dev2 (716b1ed52) | 2026-12-15 | a scripted emulator session at 32 MB Fast in the stats gym (map gym.bsp, interior), local -36 0 16 facing east (090), tilt 0; werewolf form, claws put away, player->ForceSneak; stills standing, walking forward (local -23 0 16) and stepping left (local -23 19 16), and a clip | the paws are drawn in the first-person view while sneaking with the claws put away, standing (dbg werewolf: the paws on idlesneak, stance 12, frames 5 and 3) and while moving forward and sideways; standing up again they leave the view (no paws drawn, not sneaking), as in the original. The moving gait's group was not named by a status line in this run; the stills show the paws only. |
| confirmed in play | a session | v0.0.74-dev3 (d3b490c4d, build 2026_12_15_v0.0.74-dev3_full-v0.0.74-dev3_d3b490c) | 2026-12-15 | the session wolfsneak on the delivered v0.0.74-dev3 image, 32 MB Fast: the werewolf form with the claws put away, sneaking (Ctrl), walking while sneaking, Tab to third person and back while sneaking; stills s1 to s6, clip wolfsneak.mp4; PLACE map gym (the stats gym), interior, local XYZ -36 0 16 to -23 0 16, facing E 090, tilt P:0 (the overlay in every still) | the paws are drawn in first person while sneaking with the claws put away (s2, s3) and after Tab while sneaking (s5); standing with the claws put away draws none (s1), as in the original |
| shipped | the v0.0.74-dev2 snapshot build | v0.0.74-dev2 (716b1ed52, build 2026_12_14_v0.0.74-dev2_full-v0.0.74-dev2_716b1ed) | 2026-12-15 | the delivered v0.0.74-dev2 build holds the sneak paws change (its notes and the third-person page name it); seen working in play on the v0.0.74-dev3 image, session wolfsneak: stills s2, s3, s5, clip wolfsneak.mp4; PLACE map gym (the stats gym), interior, local XYZ -36 0 16 to -23 0 16, facing E 090, tilt P:0 | the first-person paws are drawn while the werewolf sneaks with the claws put away, and after Tab while sneaking |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-14: reported in v0.0.73
- 2026-12-15: confirmed in play: a scripted session, v0.0.74-dev2 (716b1ed52); a scripted emulator session at 32 MB Fast in the stats gym (map gym.bsp, interior), local -36 0 16 facing east (090), tilt 0; werewolf form, claws put away, player->ForceSneak; stills standing, walking forward (local -23 0 16) and stepping left (local -23 19 16), and a clip: the paws are drawn in the first-person view while sneaking with the claws put away, standing (dbg werewolf: the paws on idlesneak, stance 12, frames 5 and 3) and while moving forward and sideways; standing up again they leave the view (no ...
- 2026-12-15: confirmed in play: a session, v0.0.74-dev3 (d3b490c4d, build 2026_12_15_v0.0.74-dev3_full-v0.0.74-dev3_d3b490c); the session wolfsneak on the delivered v0.0.74-dev3 image, 32 MB Fast: the werewolf form with the claws put away, sneaking (Ctrl), walking while sneaking, Tab to third person and back while sneaking; stills s1 to s6, clip wolfsneak.mp4; PLACE map gym (the stats gym), interior, local XYZ -36 0 16 to -23 0 16, facing E 090, tilt P:0 (the overlay in every still): the paws are drawn in first person while sneaking with the claws put away (s2, s3) and after Tab while sneaking (s5); standing with the claws put away draws none (s1), as in the original
- 2026-12-15: shipped: the v0.0.74-dev2 snapshot build, v0.0.74-dev2 (716b1ed52, build 2026_12_14_v0.0.74-dev2_full-v0.0.74-dev2_716b1ed); the delivered v0.0.74-dev2 build holds the sneak paws change (its notes and the third-person page name it); seen working in play on the v0.0.74-dev3 image, session wolfsneak: stills s2, s3, s5, clip wolfsneak.mp4; PLACE map gym (the stats gym), interior, local XYZ -36 0 16 to -23 0 16, facing E 090, tilt P:0: the first-person paws are drawn while the werewolf sneaks with the claws put away, and after Tab while sneaking

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Possibly related

Entries that are probably the same fault seen another way, or that may share its cause; each keeps its own timeline. One listed here as fixed or closed may have come back: read its history and check its guard before calling this one new.

- Possibly related: [WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73](WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73.md) (fixed in v0.0.74-dev3): In werewolf form, switching to third person and back to first person leaves the werewolf paws undrawn. Why: both are the werewolf's first-person paws: the paws after a view switch with the claws readied, and the sneak stance with the claws put away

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
- [HELD-LIGHT-NOT-IN-HAND-65](HELD-LIGHT-NOT-IN-HAND-65.md): An equipped candlestick is not held in the hand; readying shows only the fists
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
- [WEREWOLF-FP-CLAWS-NOT-GREY-74](WEREWOLF-FP-CLAWS-NOT-GREY-74.md): In werewolf form the first-person claws are drawn reddish-brown, while the original's first-person texture gives them a neutral dark grey

Related bugs in other categories:

- [WEREWOLF-PLAYER-NO-ATTACK-73](WEREWOLF-PLAYER-NO-ATTACK-73.md): In werewolf form the player cannot attack in first or third person

<!-- END GENERATED CATEGORY -->
