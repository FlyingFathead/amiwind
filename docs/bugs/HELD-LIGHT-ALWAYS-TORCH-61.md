# HELD-LIGHT-ALWAYS-TORCH-61: Any carried light held in the hand is drawn and lit as the torch

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 7 November 2026, in v0.0.62-dev1 |
| Last checked | 18 December 2026, in v0.0.75-dev1, in play, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed in play, v0.0.75-dev1 (15b584dd6, build 2026_12_18_v0.0.75-dev1_full-v0.0.75-dev1_15b584d), 18 December 2026. |
| Filed | By someone not recorded, on 7 November 2026, time not recorded, in v0.0.61 |
| Closed | By someone not recorded, on 7 November 2026, time not recorded, in v0.0.62-dev1; the maintainer's approval not recorded; fixed |
| Where | engine held light (torch and hand models); reproduced by the automated run of the macro mechanics/carried-lights/held_light_in_hand (tests/lookbook/held_light_in_hand.txt, the step at line 94; page docs/MACROS.md) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 6 November 2026, in v0.0.61-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.61 |
| Severity | medium: every held light other than a torch looks and lights wrong; nothing breaks |
| Family | First-person hands and torch (`torch-hands`) |
| Feature | Lights that can be carried (`carried-lights`) |
| Regression guard | look book [HELD-LIGHT-IN-HAND](../lookbook/HELD-LIGHT-IN-HAND.md) ([regression markers](../LOOKBOOK.md#regression-markers)) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source and engine afa644d |
| CHIM engine version | none: legacy engine |
| Platform or emulator | not in game (found by reading the engine code; to be seen on the dev2 image) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| confirmed in play | a scripted test session | v0.0.75-dev1 (15b584dd6, build 2026_12_18_v0.0.75-dev1_full-v0.0.75-dev1_15b584d) | 2026-12-18 | The look book page HELD-LIGHT-IN-HAND (macro mechanics/carried-lights/held_light_in_hand) on the v0.0.75-dev1 image in FS-UAE at 32 MB Fast: each carried light is drawn as itself in the hand, the glass lantern as a lantern and the candle as a candle, not as the torch. The page passed; stills and a clip in the gallery. | The fix seen working in play on the current image. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-06: reported in v0.0.61-dev2
- 2026-11-06: HELD-LIGHT-ALWAYS-TORCH-61: every carried light is held as the torch: HELD-LIGHT-ALWAYS-TORCH-61: a candle, candlestick or lantern equipped from the inventory goes into the left hand as in the original, but the hand shows the torch model ...
- 2026-11-18: v0.0.67-dev2: Guarded by the look book page HELD-LIGHT-IN-HAND (docs/lookbook/HELD-LIGHT-IN-HAND.md): A carried light (the debug torch, the glass lantern, a candle) is held in the left hand in first and in third person; a change to the code it lives in ...
- 2026-12-18: confirmed in play: a scripted test session, v0.0.75-dev1 (15b584dd6, build 2026_12_18_v0.0.75-dev1_full-v0.0.75-dev1_15b584d); The look book page HELD-LIGHT-IN-HAND (macro mechanics/carried-lights/held_light_in_hand) on the v0.0.75-dev1 image in FS-UAE at 32 MB Fast: each carried light is drawn as itself in the hand, the glass lantern as a lantern and the candle as a candle, not as the torch. The page passed; stills and a clip in the gallery.: The fix seen working in play on the current image.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.61-dev2 (6 November 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 6 November 2026](#status-6-november-2026)
- [Symptom](#symptom)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Records](#records)
- [Repair](#repair)
- [Verification](#verification)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 6 November 2026

Open, repaired on the v0.0.61 line (tracker HELD-LIGHT-OWN-MODEL-61) and seen working in a MiniWind of the repair;
fixed once a numbered build carries it.

## Symptom

Equipping a candle, a candlestick or a lantern from the inventory puts it in the left hand as in the original, but
the hand shows the torch, in first and third person, with the torch's flame and the torch's light radius. A candle
lights as far as a torch; a three-candle holder shows one torch flame; a paper lantern, which has no flame, shows one.

## How it happened

The carried torch came first (one model, one flame, one light). When the item catalogue learned every carried light
(their weight, value, burn time, radius and colour), equipping any of them was tied to the torch's switch, so the
torch's model, flame and light stood in for all of them. The radius and colour read from the record were not used.

## Why it was not caught

The in-game checks equipped the debug torch, which is the torch.

## Records

Measured from the game data (LHDT): torch radius 256. Candle (light_de_candle_03) 128; Pewter and Silver Candlesticks
(light_com_candle_09, light_com_candle_10, three flames each) 256; Travel Lantern (light_com_lantern_01), Glass Lantern
(light_de_lantern_02, blue) and Paper Lantern (light_de_lantern_01, no flame, steady light) 256. Of the 165 carriable
light records the radius runs from 16 to 512 (median 128); two are above the torch's.

## Repair

- The builder writes beside each carried light's item model a small text file (`tools/held_lights.py`: the model's
  place on the left hand's Shield Bone, the original's carried-light turn about its BoneOffset, and up to four flame
  emitters with the same numbers a placed copy's flame has) and puts the record's flicker and fire flags into the item
  catalogue (byte 511). Nothing new is converted: the light's model is the one the item model table already holds. The
  torch's own mesh gets no such file and keeps its own hand, flame and light.
- First person: the arms from parts gain a light stance in the first-person table (the bare hands with the left arm on
  the original's first-person torch group); the light's model rides their shield bone, its flames are drawn over the
  view as the torch's are.
- Third person: the assembled body's left arm takes the table's torch group (as a skeletal guard holds his torch), the
  light's model hangs on the shield bone and its flames are drawn as the placed copy's.
- The dynamic light reaches the torch's current reach times the record's radius over the torch's (256), never further,
  and flickers only when the record flickers or pulses.

Not yet: the light's colour (the dynamic lights are one shade), the burn time counting down (no light burns down yet,
TORCH-FUEL-29), the light in the inventory picture, and the baked body (`aw_player_body_parts 0`), which still shows
the torch. Lanterns hang below the hand, so in first person only their handle shows at the bottom of the view.

## Verification

Native tests: the held light file read once per item, the reach (192 for a 256 record, 96 for the candle's 128 at
the torch's default 192), steady against flickering, the torch back on unequip, the catalogue's byte 511, the
first-person light stance. In game (MiniWind of Seyda Neen, Arrille's Tradehouse, FS-UAE at 32 MB Fast, JIT): the
torch as before; the candle, both three-candle holders (three flames each), the glass, paper and travel lanterns in
first and third person; the console reports each light's reach (candle 96, the rest 192, the paper lantern steady).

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
- [WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74](WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74.md): In werewolf form, sneaking in first person with the claws put away shows no paws, while the original shows them
- [WEREWOLF-FP-CLAWS-NOT-GREY-74](WEREWOLF-FP-CLAWS-NOT-GREY-74.md): In werewolf form the first-person claws are drawn reddish-brown, while the original's first-person texture gives them a neutral dark grey

<!-- END GENERATED CATEGORY -->
