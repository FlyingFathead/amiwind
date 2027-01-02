# Look book page PLAYER-DEATH-FULL-SCREEN

_Generated from tests/lookbook/pages.json with AmiWind v0.0.79-dev3._

The player's death fills the screen until the body lies on the ground.

## What the maintainer confirmed

When the player dies the camera shows the fall from behind on the whole screen, without the bars, until the body lies on the ground. The question about the last save comes one and a half seconds after that. A load brings back the view and the bars as they were.

- 2026-12-31, on v0.0.79-dev2: the maintainer's look at recordings of the same death before and after the change: the full-screen view and the fall stay as they are

## How it is checked

A scripted session step of the look book (`tests/lookbook/player_death_full_screen.txt`), run with every other page in one emulator session on every development build before it is delivered. Its numbers are the check; its pictures are compared with their references where it has them.

- picture `question-over-the-body`: the question over the body on the ground, the whole screen without bars

- the death's first frame is drawn 320 x 200 at 0 0, the whole screen, and the view is the death camera (aw_camera)
- the question is up within ten seconds of the death with the shipped pause of 1.5 seconds
- with a pause of 10 seconds the body lies (the same frame of the death twice) on the death camera with no question on the screen, and the question comes at least 11 seconds after the blow
- after the load the view is first person and the picture has its bars again

Status: checked on every development build.

## The code it lives in

- `engine/aga/src/aw_view.c`: `death_camera`, `AW_ViewVanityFullscreen`, `begin_death`, `death_body`, `end_death` (the death camera and its full picture, from the death's first frame to a load, a retry or the menu)
- `engine/aga/src/aw_view_rules.c`: `AW_DeathBegin`, `AW_DeathStep` (the question waits for the body at rest and the pause after it)

## The code it guards

No code is marked yet: the marker goes on the code once the page passes.

## Feature pages

- [THIRD_PERSON.md](../THIRD_PERSON.md)

## Register entries

<!-- the register history below is rendered from docs/bugs/bugs.json when the page is rendered -->

### [COMBAT-PLAYER-DEATH-FALL-33](../bugs/COMBAT-PLAYER-DEATH-FALL-33.md)

The player does not collapse on death. State: open; found in v0.0.33-rc1.

- 2026-10-09 ARENA-PIT-NO-INTERIOR-33, COMBAT-SETUP-DICE-BLOCK-33, COMBAT-VOICES-SILENT-33, MUSIC-DEATH-SILENT-33, COMBAT-PLAYER-DEATH-FALL-33: The maintainer playtest findings for a later release: ARENA-PIT-NO-INTERIOR-33 the Vivec Arena minigame fights on the test floor: the Arena Pit interior is not in v0.0.33 builds; COMBAT-SETUP-DICE-BLOCK-33 the Arena setup offers no dice/style choice before a fight, and there is no block button; COMBAT-VOICES-SILENT-33 player pain grunts and hostile NPC taunts are not heard in fights; MUSIC-DEATH-SILENT-33 no death music when the player dies; COMBAT-PLAYER-DEATH-FAL
- 2026-10-10 PLAYER-DEATH-LIMBO-35 and COMBAT-PLAYER-DEATH-FALL-33 repaired in source: PLAYER-DEATH-LIMBO-35: a dead player can no longer talk, activate, attack, wait or move; after the death animation the original question appears (load the most recent save / main menu, straight to the main menu with no save), plus the AmiWind Retry fight after a lost fight (`--death-retry`, default on). COMBAT-PLAYER-DEATH-FALL-33: death switches to the third-person death camera and the player's new body plays its death animation, as the original (OpenMW playRandomDeath -> useDeathCamera). The death track now also plays

### [PLAYER-DEATH-LIMBO-35](../bugs/PLAYER-DEATH-LIMBO-35.md)

After the player dies there is no way out: the game stays in a limbo with no reload or retry. State: open; found in v0.0.35.
