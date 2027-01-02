# Look book page WEAPON-BESIDE-RAISED-SHIELD

_Generated from tests/lookbook/pages.json with AmiWind v0.0.79-dev3._

The weapon stays in the right hand while the shield is raised, in first person.

## What the maintainer confirmed

Everything that one hand holds (swords, axes, maces, daggers, throwing weapons) is drawn in the right hand of the raised shield's arms, and again on the ordinary arms when the shield comes down.

- 2027-01-01, on v0.0.79: the maintainer's look at the recordings of five weapons beside the raised shield, before and after the repair; the repair goes out with v0.0.79 (BLOCK-HIDES-WEAPON-79). The look of the fingers and of the bare arms is not part of it

## How it is checked

A scripted session step of the look book (`tests/lookbook/weapon_beside_raised_shield.txt`), run with every other page in one emulator session on every development build before it is delivered. Its numbers are the check; its pictures are compared with their references where it has them.

- picture `axe-and-shield-first`: the steel war axe in the right hand beside the raised steel shield
- picture `knife-and-shield-first`: the throwing knife in the right hand beside the raised steel shield

- with the shield down the right hand draws the axe in the one-handed stance (aw_camera, "First-person right hand")
- with the shield held up (aw_combat_cmd says guarding) it still draws the axe, and a throwing knife in the thrown stance
- the guard's arms and the shield were loaded without a complaint, and the axe is there again after the guard

Status: checked on every development build.

## The code it lives in

- `engine/aga/src/aw_hand_models.c`: `block_weapon`, `AW_HandWeaponItemApply`, `AW_HandWeaponDrawn` (the weapon on the guard's arms, the item drawn in the right hand, and what was drawn last)

## The code it guards

No code is marked yet: the marker goes on the code once the page passes.

## Feature pages

- [COMBAT.md](../COMBAT.md)

## Register entries

<!-- the register history below is rendered from docs/bugs/bugs.json when the page is rendered -->

### [BLOCK-HIDES-WEAPON-79](../bugs/BLOCK-HIDES-WEAPON-79.md)

In first person the weapon disappears from the right hand while the shield is raised. State: open; found in v0.0.79-dev2.

- 2027-01-01 fixed in source: developer, v0.0.79 (commit fcf1086f84 on the release line) (Seen in the game with the repaired engine on the v0.0.79-dev2 image, beside the engine before it: a longsword, a war axe, a mace, a dagger and throwing knives stay in the right hand while the shield is raised. In the stats gym two blows of a guard were blocked by the shield and the axe stayed in the hand. A test fails on the code before and passes on the repair.)
