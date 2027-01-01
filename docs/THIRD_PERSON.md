# Third person, vanity camera and the death scene

_Last updated with AmiWind v0.0.76-dev4 (24 December 2026)._

<!-- contents start -->
## Contents

- [Keys](#keys)
- [The death scene](#the-death-scene)
  - [While dead](#while-dead)
- [Sources](#sources)
- [The player's body](#the-players-body)
- [The assembled body](#the-assembled-body)
  - [The drawn weapon's stance (v0.0.61)](#the-drawn-weapons-stance-v0061)
  - [Every stance, one mapping (v0.0.71)](#every-stance-one-mapping-v0071)
  - [The inventory picture](#the-inventory-picture)
- [First-person arms](#first-person-arms)
  - [The swing follows the attack (v0.0.76)](#the-swing-follows-the-attack-v0076)
  - [The first-person view](#the-first-person-view)
  - [What the hands hold in first person](#what-the-hands-hold-in-first-person)
- [The werewolf](#the-werewolf)
  - [The rules of the form (v0.0.69)](#the-rules-of-the-form-v0069)
- [Console](#console)
- [Build switches](#build-switches)

<!-- contents end -->

The player's view works as in the original game: first person at the start, a third-person view on the
Toggle POV key, a slow orbit around the character after a while without input (the vanity camera), and on
death the camera moves behind the falling body, the picture fills the screen, the death music plays and the game
asks whether to load the most recent save. AmiWind adds one choice to that question: **Retry fight** after a lost fight.

## Keys

| Key | What it does |
| --- | --- |
| Tab (Toggle POV) | A short press switches between first and third person. Held longer than a quarter of a second, the mouse turns the camera around the character instead of turning the character; on release the character turns to face the camera's heading. In third person the orbit starts at once. A tap shorter than one frame (a quick press, or a slow frame on the Amiga) counts as a short press. |
| Mouse wheel | Third person: closer / further (2.5 units a click, between 7.5 and 200). Wheel in at the closest distance goes to first person; wheel out in first person goes to third person at the closest distance. |
| (no input for a while) | The vanity camera: after `fVanityDelay` seconds (the game's own setting, 30 in Morrowind) the camera turns slowly around the character, 3 degrees a second, until any key, mouse movement or movement. While it orbits, the view fills the whole screen with nothing over it: no stat bars, compass, names, prompts or subtitles, as the original hides its interface in the vanity camera. Any input ends the orbit and brings the interface and the normal view size back. `aw_vanity_fullview 0` (saved) keeps the orbit inside the normal interface. A turn the game makes while the orbit runs (a script turning the character, an arrival's facing, the check commands `aw_view` and `aw_aim`) is the character's new heading: the orbit ends there and the view keeps it, as OpenMW's camera takes the character's own rotation when it leaves an orbit (it went back to where the orbit began, VIEW-VANITY-UNDOES-SET-VIEW-67). While `dbg vanish photo` (vanish and photo mode in one switch, for clean shots) is on, the idle orbit does not start and a running one ends, however long the view is held; one started by hand (`dbg vanitycamera on`) still runs. |

Tab, the wheel and the bindings are written into new and older key configurations (`aw_controls_migrate`
fills them only when the key is free).

## The death scene

1. The player dies (in a fight, in lava or any other way): talking, activating, attacking, waiting and moving
   stop at once; nobody can be talked to any more.
2. The camera moves behind the character (the original's death camera) and the body plays its death
   animation. The death music plays (the original's death track). The body is drawn from the death camera's first
   frame on; until v0.0.74 it was missing on that one frame, because the frame's list of objects to draw was made
   before the camera moved out of the player (WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73; the same held for a switch to third
   person and an orbit). `dbg camera` counts these frames ("Body at a camera's move out of the player"). The way back
   is handled the same way: on the frame the camera moves back into the player (a retry ends the death camera, a
   switch to first person) the body is taken out of that frame's list, so it is no longer drawn from the first-person
   eye beside the hands for one frame ("Body at a camera's move into the player"). To see what a frame drew,
   `dbg drawlist death` writes the draw list of the frame the death camera starts (`dbg drawlist next`: the next
   frame) to the console and to drawlist.txt in the remote folder: every entity in it with its number, model, origin,
   angles, frame, skin and drawn box, and whether the relink, the body join or a later step of the frame listed it
   (an NPC drawn from parts is named by its entity). It keeps nothing in memory while it is off.
   The death fills the whole screen, as the vanity camera does: the health, magicka and fatigue bars and the black
   strip below the picture are gone from the first frame of the death and come back after a load or a retry
   (DEATH-VIEW-FULL-SCREEN-79, from v0.0.79), at every `viewsize`. With `aw_view_death 0`, the first-person death
   view, they stay. `dbg camera` prints the size of the picture in the last death's first frame and in the first
   frame after it.
3. The world goes on while the character falls, and the camera looks down after the body, so it is seen on the ground:
   the camera stays where it stood behind the player, only its pitch turns, eased over the fall (`aw_death_follow`, saved;
   0 keeps the player's own pitch, as the original's death camera does, and a body that falls towards the camera leaves
   the picture below). It lies there for a second and a half (`aw_death_pause`, in seconds, 0 to 10, saved; 0 asks as soon
   as it lies, as the original does), counted from the moment the body you see has come to lie. A lost round in the Vivec
   Arena is seen the same way, with the round's result in place of the question. Then the game stands still and the original question appears: *"The most recent Save Game is '...'.
   Would you like to load it?"* The save is named as the save list names it: by its title, or by the
   character, the place and the game time, as much of it as the box holds. **Yes** loads it, **No** goes
   to the main menu. The text and the button
   labels are the game's own settings (`sLoadLastSaveMsg`, `sYes`, `sNo`). With no save at all the original
   goes straight to the main menu.
4. AmiWind extension, on by default: after a lost fight a third button, **Retry fight**, puts everyone back
   where the fight began, with the health and fatigue they had then, and the fight goes on. With no save,
   the question is "Try the fight again?" (Yes: retry, No: main menu). In the Vivec Arena minigame its own
   rematch screen stays in charge.

### While dead

Dead is dead: nothing more is shown or done until a choice is made. One check in the engine (the player's health
is gone) is asked by every path that shows or starts an interaction:

| What | While dead |
| --- | --- |
| Names under the crosshair (people, the silt strider driver, plants) | not shown |
| Prompts ("E: Talk", "E: Pick", door names and "E: Enter", the opening's hints) | not shown |
| The use key (talk, doors, travel, picking), attack, jump, movement, waiting | do nothing |
| The crosshair (and the red companion-pick crosshair) | not shown |
| The enemy's health bar | not shown |
| Greetings and voice lines aimed at the player (with the speaker's name on screen) | none; the line on screen at the moment of death is cleared |
| The health, magicka and fatigue bars, and the strip below the picture | not shown: the picture fills the screen (an AmiWind choice; the original keeps the bars, health shown empty) |
| The Arena's result and rematch screen, and its taunt line | stay, over the picture |

The original does the same for activation and greetings (OpenMW: `Player::activate` refuses a dead player,
`Actors` greets only a living one) and shows no crosshair in the third-person death view (`camera.lua`
`updateCrosshair`: first person only). No voice lines at all while dead (also fight and idle lines) is an AmiWind
rule. The crosshair is also hidden in third person in general, as in the original.

Keys on the question: Left/Right (or A/D, Tab) choose, Enter (or E, Space) accepts, Y and N answer directly.
Escape still opens the menu; the question comes back after it.

## Sources

Every rule comes from the original game as OpenMW 0.51 reproduces it, or from the game's own settings. All
lengths are scaled 0.25 to game units, as the whole world is.

| Rule | Value (original units) | Source |
| --- | --- | --- |
| Toggle POV default key | Tab | `apps/openmw/mwinput/bindingsmanager.cpp` (default key bindings) |
| Short press switches, longer hold orbits | 0.25 s | `files/data/scripts/omw/camera/camera.lua` `updatePOV` (switchLimit) |
| Third-person distance at the start | 192 | `scripts/omw/camera/third_person.lua` (baseDistance) |
| Zoom range | 30 to 800 | `camera.lua` (minDistance, maxDistance), `zoom` |
| Zoom step | 10 per wheel click | `scripts/omw/input/actionbindings.lua` (Zoom3rdPerson) |
| Camera height | 124 above the feet | `apps/openmw/mwrender/camera.cpp` (mHeight) |
| Camera in front of a wall | 5 | `camera.cpp` `updatePosition` (cameraObstacleLimit) |
| Vanity delay | game setting `fVanityDelay` (30) | `camera.lua` `updateVanity`; read from the owned master at build time |
| Vanity turn | 3 degrees a second | `camera.lua` `updateVanity` |
| Death: third-person camera and the body's death animation | | `apps/openmw/mwmechanics/character.cpp` `playRandomDeath` -> `World::useDeathCamera` |
| Death: the question after the animation; Yes loads, No opens the main menu; no save: main menu | | `apps/openmw/mwmechanics/actors.cpp` (`Result_DeathAnimJustFinished`), `apps/openmw/mwstate/statemanagerimp.cpp` `askLoadRecent`, `update` |
| Death question text and buttons | `sLoadLastSaveMsg`, `sYes`, `sNo` | the owned master's game settings |

AmiWind simplifications, labelled as such: the original turns the character towards the orbit camera's
heading gradually after an orbit (deferred rotation); AmiWind turns it at once. The original's
over-the-shoulder offset is an OpenMW option that is off by default; AmiWind keeps the centred camera. The death camera keeps the player's own pitch, as in the original.

## The player's body

The body is baked by the builder through the same pipeline as the town's NPCs, one model per playable race
and sex (20 models, about 0.5 MB each): the original's new-game player record (a common shirt, pants and
shoes) over the race's own skin, the race and sex's first head and hair, and the animation kit's groups from
the skeleton's own text keys (idle, walk, run, hit, death and the shield block; female humans take the female skeleton's walk,
beast races their own skeleton). The engine picks the model of the character's race and sex and plays walk
or run by the real speed, and death when the player dies. A candidate adds the
original jump takeoff/held-air and landing sections from ground and velocity
state. All twenty regenerated models/layouts passed RC1 readback; matched
original-game and broader native verification remain pending under
[PLAYER-JUMP-THIRDPERSON-38](bugs/PLAYER-JUMP-THIRDPERSON-38.md).

In the image step the 80 bakes (body, torch body, water body and inventory poses per race and sex) run in one
worker pool for the whole step, the longest first, and each is kept in the image unit cache
(`WORKSPACE/cache/image-passes/player-view`) by the SHA-256 of its inputs: the game data (the build's input lock),
the palette, race and sex, the body fields a torch or water body reads, the code and the settings it reads. A
build with the same inputs takes every model from there byte for byte (about 3 s instead of about a minute);
`player-view.json` counts the units reused and made, and `--rebuild-unit "player-view:body nord male"` makes one
again ([BUILD-PLAYER-VIEW-UNDERUSED-48](bugs/BUILD-PLAYER-VIEW-UNDERUSED-48.md)).

A source candidate also selects original `idlehh`, `walkforwardhh`,
`runforwardhh` and `jumphh` clips from the first-person rules' bare-hand ready
state. Their own movement speeds drive playback; female normal walking keeps
its override while missing female ready sections use the base skeleton. Changing
stance in the air preserves takeoff/landing progress. Swimming, torch carrying,
death and an old model without the ready groups retain their separate paths.
The RC1 source passed Amiga compilation on 13 October 2026. This does not
establish an accepted visual fix. All 20 actual RC1 body models/layouts passed readback within the existing
alias budgets. Loaded memory and matched original-game views still need
verification. Five extra layout groups model 3,900 bytes across the
64 model entries plus the player layout at 12 bytes/group; target layout size,
stack and frame costs still require target measurement.

Bare-hand draw/lower is connected in the source candidate through an offline
grid of original upper-body poses and independently advancing leg poses. It uses
the existing QuakeC hand-state clock, with no runtime skeletal blending. The
normal/ready gait fraction is retained across stance changes. Its body-only ANM
words are `$ACTION:MOTION_BASE:MOTION_COUNT:GRID_BASE:ARM_PHASES` (actions 1 draw,
4 lower); the loader requires both actions for all five movement groups, checks
frame bounds/overlap and binds each row to the normal animation layout. Old or
invalid layouts retain ordinary body playback. Requested/minimum frame counts
are 253/93; fitting retains arm endpoints within the unchanged alias budgets.
All twenty actual RC1 body models/layouts passed readback. Nord male
ready/lower, movement, jump and camera changes were inspected in one scene.
Other appearances, matched original-game motion, memory and performance
acceptance remain unverified.

This baked body is the previous method since v0.0.59: the default body is assembled from what is worn (below), with
the character's own head and hair. Not yet on either body (the next steps): punch transitions on the assembled body, armed-weapon and torch poses, verified equip/lower playback, other weapon-specific jump variants, and more walk/run frames (the 512 KB model budget is mostly the skin page, so the walk and run
cycles keep 3 to 5 frames).

## The assembled body

Since v0.0.59 the third-person body is, by default, put together from parts by what the player wears, as the
original does: the race's own skin parts per slot, the head and hair chosen at character creation, and over them the
body parts of the clothing and armour worn, slot by slot by the original's priority (armour over clothing, a robe or
skirt over what it covers, a helmet hiding the hair). Changing a shirt, boots, a cuirass or a helmet changes the body
at once. The equipped weapon shows in the right hand while it is drawn, and a shield on the left arm whenever one is
worn, except while a two-handed weapon is drawn (the rule OpenMW follows in `actoranimation.cpp`
`updateCarriedLeftVisible`; the original shows no weapon at the hip).

How it is built (`tools/prepare_player_parts.py`, in the image step beside the baked bodies):

- Every body part mesh of the playable races and of every clothing and armour piece becomes **one model in the
  shared model table** (`progs/parts/`), whoever wears it: a skeletal model of one rest pose on the shared humanoid
  animation table (`progs/humanoid.awsk`, the beast races `progs/humanoid_kna.awsk`), so skinned pieces such as
  cuirasses, shirts and gauntlets bend with the body as the rigid ones (helmets, boots) do. Each part is built at the
  unit size; the game scales the whole body by the race's weight and height after posing, as the original scales
  the actor.
- Each part has a triangle cap by its slot (head 96, chest 72, an upper leg 32, a wrist 12 and so on), so the body in
  the starting clothes stays near the baked body's cost; its skin is cut to the rows it uses.
- A hand keeps its wrist end. Every race's hand is three shapes of its skin mesh (the fingers, the thumb and the palm:
  180, 38 and 72 triangles, the beast races 212, 46 and 72). Shared by their triangles, the palm kept 7 of the hand's
  32 and its wrist end folded to a point, so up to v0.0.70 a gap showed between the wrist and the hand, most plainly
  against fog. In a race's own hand the shape nearest the hand bone's joint (the palm) now takes 20 of the 32 and the
  fingers and thumb share the rest, at the same cap. The build measures every race's and sex's wrists against its
  hands as the game poses them and stops when one stands more than 2 units off (`player-view.json` "parts"
  "wrist_seams"; the body is about 124 units tall). Measured on the game's data: the unreduced hands 0.25 to 1.15, the
  previous split 0.14 to 3.99 (26 of the 40 hands over 2), now 0.55 to 1.56. `tools/prepare_player_parts.py`
  `HAND_QUOTAS` ('wrist'; 'faces' = the previous split).
- A glove or gauntlet keeps its wrist end too (v0.0.71). Its hand part is one to ten shapes (fingers, thumb,
  a palm, a cuff, a plate along the forearm, studs), and what meets it differs: the item's own wrist part, the race's
  forearm where the item covers the wrist with nothing, else the race's bare wrist. No one rule holds them all, so each
  glove's and gauntlet's hand part tries a ladder of splits at its 32-triangle cap (the split by triangles, then the
  shape nearest the joint, each shape reaching the joint from the arm's side alone and those shapes together, each at a
  quarter to fifteen sixteenths of the cap), measures every rung against every arm part that meets it on every race
  and sex as the game poses them, and keeps the one nearest the split by triangles whose arm ends stand at most 1.75
  units off, every split held to the triangle count of the split by triangles or the cap of 32, whichever is more, so no
  hand model draws more than it did before. The gap counted is the arm
  part's own end, within 3 units of it: a gauntlet's plate reaching back along the forearm is no gap. The build then
  measures every glove and gauntlet worn on every race and sex and stops when one stands more than 2 units off
  (`player-view.json` "parts" "item_wrist_seams"), except the parts listed with their register entry and measured gap
  in `config/player-hand-seams-known.json`, which may not stand off further. Measured on the game's data with its
  three masters, as the build reads it (118 hand parts, 1,123 hand and arm pairs): the previous split 264 pairs over 2
  (worst 4.44, the Bear gauntlets on an Orc man; the Netch Leather gauntlet on an Orc man 4.19, now 1.65); now 37
  over, all in the 9 listed hand parts, whose meshes no split at the cap can hold (PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71):
  one shape holds the whole gauntlet in the Fist of Randagulf (2.21 and 2.00 on an Orc man), Dark Brotherhood (up to
  3.51 on an Orc man), Ice Armor (up to 2.74) and Nordic Mail left (2.02) gauntlets, and the left Daedric gauntlet's
  hand is also the Wraithguard's (2.15 on a Breton man's bare wrist). These figures are the stage's own check
  (`item_wrist_seams`) on the builder's models; they are read back from the dev4 build's `player-view.json`. Some
  gloves already drew 45 to 60 triangles for a hand before (PLAYER-3P-GLOVE-PART-OVER-CAP-71). `tools/prepare_player_parts.py` `ITEM_HAND_QUOTAS` ('ladder'; 'faces' = the previous
  split).
- `view/parts.txt` (the recipe table) lists per race and sex its scale and skin parts, the heads and hairs it may
  choose, and per clothing or armour piece its parts per slot (male and female, human and beast).
- About 2,200 part models, about 42 MB on the disk; each is a unit of the image unit cache (`player-parts`), so a
  rebuild with the same inputs takes them from there.

In the game (`engine/aga/src/aw_player_parts.c`, `aw_view.c`): the recipe is read only when the race, sex, head,
hair or a worn item changes, and not kept in memory; the parts load as ordinary models (about 0.3 MB for a full
outfit). Every part draws at the body's frame of the shared table; the bones are posed once per frame for all of
them, the vertices per part. The body plays the same groups as the baked one (idle, walk, run, jump, the block,
death, the hand-to-hand ready sections and, since v0.0.61, swimming: the original's `idleswim` and
`swimwalkforward` from the same shared table), so a swimming player wears what is worn, not the baked swimmer's
starting clothes.

A changed outfit loads its parts over several frames; since v0.0.61-dev3 the inventory picture waits for them (at most
5 seconds) and is drawn once, so a cuirass, a robe or trousers put on or taken off show in the window and on the body
at once. A held candle, candlestick or lantern is drawn on the left hand with its own model and flames, and the left
arm takes the light's pose ([INVENTORY.md](INVENTORY.md), "World models"); the light is not in the inventory picture.

The baked body stays selectable (`aw_player_body_parts 0`, saved, or `dbg camera parts off`), and it is still the
body while a torch is carried (its own baked pose), and while swimming in an image whose layout has no swim groups.
Not yet on the assembled body: the
draw/lower and punch arm layers of the bare hands and the torch pose.

### The drawn weapon's stance (v0.0.61)

With a weapon drawn, the assembled body plays the original's groups for that kind of weapon from the shared table,
the same groups and the same choice the residents use (OpenMW 0.51 `character.cpp` and `weapontype.cpp`):

| What the player does | Group played |
| --- | --- |
| Draws the weapon | the weapon's group from `equip start` to `equip stop` |
| Puts it away | `unequip start` to `unequip stop` |
| Swings | the weapon's `chop`, `slash` or `thrust` from its start to its large follow-through (the same attack the strike uses: by the movement at the swing's start, or the best attack) |
| Stands, walks, runs (forward, back, left, right) | the stance's own set: `idle1h`, `walkforward2c`, `runleft2w` ... |
| Jumps | `jump1h`, `jump2c`, `jump2w` |

The weapon groups by type: short blades, one-handed long blades, blunt weapons and axes play the one-handed set
(`weapononehand`, `1h`); two-handed long blades, blunt weapons and axes the two-handed close set (`weapontwohand`,
`2c`); staffs, warhammers and spears the two-handed wide set (`weapontwowide`, `2w`). The draw, the swing and the
putting away follow the first-person hand clock, so both views and the strike's hit key stay together. A raised
shield still plays the shield's block, and swimming and a carried torch without a held model of its own keep the
body's own poses.

The bare hands (v0.0.68) play the original's `handtohand` group the same way: raising the fists its `equip`, a punch its
`chop`, `slash` or `thrust` by the movement, lowering them its `unequip`; the ready fists keep their own idle, walk and
run (`idlehh`, `walkforwardhh`, `runforwardhh`). From v0.0.59 to v0.0.67 the assembled body had no draw, punch or
lower for the fists: a punch was heard and struck while the body stood still, and the raised fists showed only once
the draw had run its time. A held light in the left hand rides the stance on its arm (see "A light and a one-handed
weapon together" below). Register: PLAYER-PUNCH-THIRDPERSON-39, TP-DRAW-WEAPON-LAGS-67 ([BUGS.md](BUGS.md)). Tests:
`tests/test_tp_fists.py`, `tests/aga_animpick_test.c`.

A lockpick or a probe readied in the right hand (v0.0.73) is held in that hand and plays the original's `pickprobe`
group, as the original's PickProbe type (OpenMW 0.51 `weapontype.cpp`: short group `1h`, long group `pickprobe`;
`character.cpp`): raising it plays the group's `equip start` to `equip stop`, putting it away `unequip start` to
`unequip stop`, using it on a lock or a trap `start` to `stop` (no wind-up), and standing, walking or running with it
plays the one-handed set (`idle1h`, `walkforward1h` ...). A table without the group's draw keys plays the one-handed
long blade's draw (`weapononehand`), as the original falls back to it. A light in the left hand stays, the pick not
being a two-handed type. Before, the player body took no stance for a tool: the fists' `handtohand` group played with
the pick in the hand, and the hands' strike was the only sign of the use. Register: PICKPROBE-DRAWN-EMPTY-HAND-70
([BUGS.md](BUGS.md)). Tests: `tests/aga_animpick_test.c`, `tests/test_hand_models_native.py`.

### Every stance, one mapping (v0.0.71)

Since v0.0.71-dev1 every state of the assembled body takes its group from that one mapping, for every race and sex
(PLAYER-READY-MOVEMENT-39). From v0.0.66 to v0.0.70, once the player had taken a blow, the body picked the ended hit
group again every frame whenever the player's fight state was live (in a fight, after a swing, while fatigue was
below full), and then the stance, and the stance's clock went back to its start at each change: every gait with a
weapon drawn showed its first frame, so the body glided instead of walking, and crouched it slid along on one pose.
Without a weapon the body's own layout walked, which is why only a drawn weapon showed it.
What the body plays now, by the original's rules (OpenMW 0.51 `character.cpp` `refreshMovementAnims`,
`refreshIdleAnims`, `refreshJumpAnims`, `fallbackShortWeaponGroup`; `animation.cpp` `Animation::play`):

| | Nothing drawn | The fists | One-handed, short blade, blunt, axe, bow, thrown | Two-handed long blade, blunt, axe | Staff, warhammer, spear | Crossbow | Spell stance |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Standing | `idle` | `idlehh` | `idle1h` | `idle2c` | `idle2w` | `idlecrossbow` | `idlespell` |
| Walk, run (forward, back, left, right) | `walkback`, `runleft` ... | `walkbackhh` ... | `walkback1h` ... | `walkback2c` ... | `walkback2w` ... | `walkback1h` on the legs, `idlecrossbow` on the upper body | `walkback` on the legs, `idlespell` on the upper body |
| Sneak (four ways) | `sneakleft` ... | `sneaklefthh` ... | `sneakleft1h` ... | `sneakleft2c` ... | `sneakleft2w` ... | `sneakleft1h` on the legs, `idlesneak` above | `sneakleft` on the legs, `idlesneak` above |
| Sneaking, standing | `idlesneak` | `idlesneak` | `idlesneak` | `idlesneak` | `idlesneak` | `idlesneak` | `idlesneak` |
| Turning on the spot | `turnleft` | `turnlefthh` | `turnleft1h` | `turnleft2c` | `turnleft2w` | `turnleft1h` on the legs, `idlecrossbow` above | `spellturnleft` |
| Jump (takeoff, held in the air, landing) | `jump` | `jumphh` | `jump1h` | `jump2c` | `jump2w` | `jump1h` on the legs, `idlecrossbow` above | `jump` on the legs, `idlespell` above |
| In water | `idleswim`, `swimwalkforward`, `swimwalkback`, `swimwalkleft`, `swimwalkright`, `swimturnleft` (no stance in water, as the original) | | | | | | |

- Each group the body plays round has its own clock: the gait plays its lead-in once from its `start` and then goes
  round between its `loop start` and `loop stop` keys, and it goes on where it was after a hit, a swing or a draw that
  played over it. A hit's recovery plays once.
- Walk or run follows the run key, as in the original; before, the speed decided, so a fast walker showed the run.
  The play rate is the speed over the gait's own speed (capped at 10 times, as the original), a sneak at the sneak
  animation's own speed.
- A draw, a swing or a put-away while walking, running, turning, sneaking or jumping plays on the upper body only and
  the legs go on with their own group (the original's weapon groups sit under the movement on the lower body); before,
  the swing posed the whole body and the legs stopped. Standing, it poses the whole body, as before.
- A stance with no gait of its own (the spell stance, the crossbow, whose one-handed set serves its legs only) moves
  on the plain or one-handed group from the hips down and keeps its standing group on the upper body. The upper body
  is the torso from Bip01 Spine2 (the shared table keeps Spine2, which carries the original's Spine1 lean).
- A woman's own groups (her walk) are played first, as the original layers `base_anim_female.nif` over
  `base_anim.nif`; a beast player's cast finds its keys in the beast file's second `spellcast` place, as every actor's
  does.

`dbg camera` shows it: "Stance clock" names the group played round, whether it is in its first round or its loop,
the upper body's group or frame when it plays apart, the legs' group under a swing, and whether the last hit has
played. Not yet: the swim run groups (the layout keeps no own speed for them, so the swim walk plays in water), and
each direction and stance of a gait plays at its forward group's own speed. Tests: `tests/test_tp_stances.py`,
`tests/aga_animpick_test.c` (the whole matrix, the clocks, the jump).

Nothing new is loaded for it: the groups are in the table the body already uses, and a group is looked up by name
only when what the player does changes. `aw_player_stances 0` (saved, or `dbg camera stances off`) gives the previous
way: the body's own poses with the weapon on the hand bone. `dbg camera` shows the group playing.

**The body is kept in memory** (`aw_player_cache 1`, the default, in the game's default settings). Its parts
load over several frames, at most 40 ms of loading in one frame, and then stay in memory: the model cache never
evicts them to make room. A change of what is worn loads only the changed part. The first-person arms' parts are
kept the same way. `aw_player_cache 0` gives the previous way (every part in the frame that first needs the body,
the parts free to be evicted) for a comparison on the same image. The console says what each assembly cost:
"Assembled player body: 21 parts, N file lookups, T ms over F frames (K KB kept)".

Since v0.0.75 the kept parts sit at the top end of the model cache: a part moves up there when it is first kept, and
again when a map load or a file read moves it. Kept where they happened to load, the 29 parts of the body and the
arms (about 960 KB) cut the cache into pieces smaller than one person's model, so in a room whose people and items
fit the cache in all, each frame still found no room in one piece, evicted the models it had just drawn and read them
all from disk again (Arrille's Tradehouse by its back door ran at about 2 frames a second, with 135 to 150 file
lookups a frame, FIGHT-FRAMES-REOPEN-MODELS-74). At the top end they leave the rest of the cache in one piece, and a
room's models are read once and stay while they are drawn, as in the original. Nothing drawn changes.

Since v0.0.76 a fight no longer keeps reading its fallen fighters' models. Every frame of a fight poses each
fighter's weapon and shield, the fallen ones' too until the fight ends, and each pose asked the fighter's model for
its animation table: a model nobody saw was made the most recent in the cache, and read from disk again when the
cache had let it go. With the view's own models that was more than the cache held, and the cache then read every one
of them again in every frame (at 32 MB, the Black Shalk Cornerclub in Vivec after the attackers fell: about a hundred
file lookups a frame). Two changes, both part of the Model cache setting (`aw_cache_peek`, Options > Video > Model
cache, `dbg cache peek`; Drawn first, the default):

- the held items take the animation table of a model that is in memory without making it the most recent, and
  otherwise the table they were posed on last, which the table store keeps apart from the cache; nothing is read from
  disk for them. A set taken out now (a weapon drawn, a torch lit) is posed from its model as before.
- the cache keeps each frame's models apart from the previous frame's. When a frame needs more models than the cache
  holds, the model given up first is one neither of the last two frames used, then the previous frame's newest, and
  only then this frame's oldest, so only what does not fit is read again, not every model.

Classic (`aw_cache_peek 0`) gives the previous way, unchanged. Tests: `tests/test_fight_frames_cache.py`,
`tests/aga_fight_frames_cache_test.c` (the real cache: no file lookup in a frame after the deaths; seventeen models
in room for sixteen read two models a frame instead of seventeen; Classic the same cache byte for byte). Not yet
measured in the game.

Measured on 3 November 2026 (v0.0.59-dev6 image, FS-UAE, JIT, 68040, 32 MB Fast RAM, Seyda Neen):

| | Previous way (dev5, dev6 engines) | Kept body |
|---|---|---|
| First frame after arriving | 12.2 to 15.3 s (the parts, the script file's journal names, the actor rows) | about 1.0 s |
| Body assembly | all 21 parts inside that frame | 1.6 s of loading spread over 21 frames |
| Reload of the parts later in play | one frame of 4.2 to 5.6 s | none |
| Wearing a cuirass | (not measured) | 1 part loaded, 50 ms over 2 frames |
| Memory kept | none | 281 KB (body and arms) |

### The inventory picture

Since v0.0.59 the character picture in the inventory window draws the same assembled body: the parts of what the
player wears (the same recipe and the same worn items as the third-person view, assembled again only when one of
them changes), posed at the start of the original's inventory pose for the weapon in the right hand (the
`inventory...` groups of the shared table: hand to hand, short blade, one- and two-handed, blunt, two-handed wide),
with the weapon and shield on the table's item bones. Equipping or taking off an item in the window redraws the
picture once; every other frame copies the kept picture, as before. A two-handed weapon hides the shield, as in the
original (OpenMW `characterpreview.cpp` `InventoryPreview::update` picks the pose; the rule is the one the baked
poses used).

The picture follows the body's switch: with `aw_player_body_parts 0` (or `dbg camera parts off`) it draws the
previous picture, the race's baked inventory companion (`progs/body/*_i.mdl`) in its own starting outfit. A carried
torch keeps its torch body in the picture in both. The baked companions therefore stay in the image: they are the
picture with the baked body, and whenever the parts cannot be assembled (an image without `view/parts.txt`, or a
table without the inventory groups).

## First-person arms

Since v0.0.59 the first-person arms are, by default, put together from the same kind of parts: the race's own hand,
wrist, forearm and upper-arm parts, and over them the parts the worn gloves, gauntlets, bracers, shirt sleeves and
cuirasses give those slots, by the same priority as the body. Where the game has a first-person version of a part (a
record of the same name ending in `.1st`: the race's hands, the gloves and most gauntlets), that version is used, as
the original does (the rule OpenMW follows in `npcanimation.cpp`). A robe shows its own first-person sleeves (its
`.1st` chest record) and covers the arms under them; a robe without one leaves the arms as they are. Changing gloves
or gauntlets in the inventory changes the hands at once. The drawn weapon is held in the same stances as before.

The whole player body, first and third person, per race and sex: [PLAYER_BODY.md](PLAYER_BODY.md).

**Every race and sex has its own first-person hands (v0.0.67).** Decided for the project on 18 November 2026, a
deliberate departure from the original's data, which OpenMW follows (it draws the mesh a record names as it is): four
of the game's first-person hand records (Morrowind.esm; Tribunal and Bloodmoon do not change them) name another race's
or sex's mesh, whose textures are that one's skin:

| Race and sex | Record | Mesh it names | Drawn instead (the game's own, used by no record) |
| --- | --- | --- | --- |
| Nord man | `b_n_nord_m_hands.1st` | `b\B_N_Imperial_M_Hands.1st.nif` (`TX_B_N_Imperial_M_Hfinger`, `_Hthumb`, `_Hpalm`) | `b\b_n_nord_m_hands.1st.nif` (`TX_B_N_Nord_M_Hfinger`, `_Hthumb`, `_Hpalm`) |
| Imperial woman | `b_n_imperial_f_hands.1st` | `b\B_N_Nord_F_Hands.1st.nif` (`TX_B_N_Nord_F_H...`) | `b\b_n_imperial_f_hands.1st.nif` (`TX_B_N_Imperial_F_H...`) |
| Dark Elf man | `b_n_dark elf_m_hand.1st` | `b\B_N_Dark Elf_F_Hands.1st.NIF` (`TX_B_N_Dark Elf_F_H...`) | `b\b_n_dark elf_m_hands.1st.nif` (`TX_B_N_Dark Elf_M_H...`) |
| Redguard man | `b_n_redguard_m_hands.1st` | `b\B_N_Redguard_F_Hands.1st.nif` (`TX_B_N_Redguard_F_H...`) | `b\b_n_redguard_m_hands.1st.nif` (`TX_B_N_Redguard_M_H...`) |

The own meshes have the same 580 triangles as the ones named. The rule is general (`tools/player_own_skin.py`
`own_hand_mesh`: a hand record whose mesh's file name says another race or sex takes the race's and sex's own
first-person hand mesh when the game has it) and on the game's data it changes exactly those four; every first-person
path takes it (the arms from parts, the baked hands, the carried torch's arms and the shield guard's arms). Every other
part is the race's own record by the original's order (the sex's first-person part, then its third-person one, then for
a woman the man's: the Argonian woman's forearm is the man's, the game has no other).

**No steep colour step at the seams of the arm.** In first person the hand meets the wrist part (slots 8 and 9) and
the wrist meets the forearm, and a part's colour where it meets the next is not its whole colour. Measured as drawn
(the skin texels of each part's triangles at its vertices within 0.75 units of the other part, on the game palette),
the step where the hand meets the wrist was up to 54.9 per channel on the v0.0.67-dev2 image (the Nord man), and the
game's own wrist and forearm parts step by up to 36.6 (the Khajiit man). The image step now tints, along each arm of
every race and sex, the wrist to the forearm at their seam and then the hand to the wrist as it now draws (a factor per
channel, measured, at most four bakes, the best kept), aiming within 8 (one step of the palette's skin colours), and
stops the image when a seam is left more than 16 off or a hand is another race's or sex's (`player-fp-parts.json`
"seam_gaps", "own_hand_meshes"). Every race's and sex's records, meshes, textures and measured seams:
[FP-HANDS-PER-RACE-67](bugs/FP-HANDS-PER-RACE-67.md). Tests: `tests/test_fp_hands_per_race.py`,
`tests/test_fp_bare_hand_skin.py`.

Switches (in the source, the shipped default first): `tools/player_own_skin.py` `OWN_HAND_MESHES` (True; False = the
records' meshes as the game names them); `tools/prepare_player_fp_parts.py` `SEAM_MATCH` ('seams'; 'forearm' = the
first v0.0.67 method, each hand tinted to its forearm's whole colour; 'off' = no tint, the seams only reported) and
`OWN_SKIN` (True: a hand of another race's or sex's textures takes the race's own) and `SWING_STANCES` (the bare hands,
one-handed, two-handed close and wide stances, v0.0.76: their slash and thrust swings; `()` = none, the arms chop for
every attack as before, "The swing follows the attack" below). The original's look: `SEAM_MATCH` 'off', `OWN_SKIN`
False and `OWN_HAND_MESHES` False.

**Part models are released when they leave.** On a race, sex or outfit change the part models the new body and arms
no longer draw are released at once (their slots in the engine's model table freed), and `dbg race` releases both sets
at the swap. Before, they were only unpinned and kept their slots; after a few race or outfit changes in one place the
first-person arm parts found no slot and the arms fell back to an old hand model without the held light
(FP-ARMS-NO-MODEL-SLOT-67). `dbg camera` prints the model table by number ("Model table: N slots in use of M known, P of
them player parts").

**The arms stay the same through every map change (v0.0.72).** The arms, the worn pieces shown on them (a robe's or
a shirt's sleeves, gloves, gauntlets, bracers) and the readied weapon on them look the same after a door, a travel or a
load as before it. A new map hands every model slot back to the engine's model table, and since v0.0.59 the arms kept
their slots without claiming them again: once a session had loaded more models than the table's fixed part (256), a
later map's model could take an arm part's slot, and first person drew that model in the arms' place (pieces of a body
fixed on the screen) with the weapon on it, until a race change put the arms together again. Now the arms' slots are
claimed again right after the new map's flush, before its first model is loaded; every frame that draws the arms
checks each part's slot by its name first, and a part found gone is put together again by name (the console says
which); the arms are put together anew only when the race, the form (the werewolf) or what is worn changes, never by
a map change or a change of view. `dbg camera` prints "First-person arms' model slots: N of M held by name; kept
through K map changes", with a "!" after any part another model has taken. The readied weapon or fists through doors
are the server's (HANDS-STATE-LOST-THROUGH-DOORS-67). Register: VIEW-FIRST-PERSON-OWN-BODY-SHOWN-72. Tests:
`tests/test_fp_arms_map_change.py`.

### The swing follows the attack (v0.0.76)

The arms from parts swing the attack the blow deals, as the body does in third person (the table above): a chop, a
slash or a thrust of the drawn weapon's first-person group, chosen once at the swing's start by the same rule as the
damage. The first-person table holds a slash and a thrust for the bare hands and the one-handed, two-handed close and
two-handed wide stances (80 frames, on the chop's clock, so the blow lands at the same moment); the weapon and a held
light ride the frame drawn. The baked arms, the werewolf's claws, the bare hand beside a held light and an older image
keep the chop. Before, the arms always chopped (`ATTACK-TYPE-ANIMS-62`). The weapon groups, the fallbacks, the memory,
the coarser vertex grid of the arm parts it costs, and `dbg camera swings`, a line per swing naming the attack and the
clips the arms and the body played:
[COMBAT.md](COMBAT.md#first-person-attacks-v0076).

### The first-person view

Since v0.0.61 the arms, the drawn weapon, the torch, a held light and their flames are drawn as the original draws
its first-person model (OpenMW 0.51 `npcanimation.cpp`), `aw_fp_view 1` (the default, saved):

- with their own field of view, 60 degrees high (OpenMW's "first person field of view"; `OverrideFieldOfViewCallback`),
  whatever the world's: the world's fov 90 across a view 2.1 times as wide as high is only about 51 degrees high, and
  drawn with it the arms were larger and only the hands reached into the bottom edge. Only the projection's scale
  changes (one tangent a frame); the centre, the clipping and the depth stay the world's;
- turned by 0.75 of the view's pitch (OpenMW's first-person neck, `runAnimation`; the skeleton's Camera rides Bip01
  Head on Bip01 Neck, so seen from the eye the arms turn a quarter of the pitch the other way): looking down they rise
  into the view with the forearms and the sleeves, looking up they sink. The eye and the aim do not change.

`aw_fp_view 0` (or `dbg camera fpview off`) keeps the previous method: the world's projection and the arms following
the whole pitch. Reference frames of OpenMW 0.51 at the same poses (first person, shirt and robe, fists and a dagger,
level and 45 degrees down) were taken for the comparison. With the fists raised and the view looking down the forearms
show, and a worn shirt's or robe's sleeves cover them. A lantern hangs below the hand, so in first person only its
handle shows. Not yet seen in game: the glass lantern in first person, a still in the middle of a swing, and the frame
times of this view on the Raspberry Pi 4B. Register: FP-FOREARMS-BELOW-VIEW-61 ([BUGS.md](BUGS.md)).
Tests: `tests/aga_viewmodel_bob_test.c`.

### What the hands hold in first person

Since v0.0.67 every held item in first person has one placement, the original's: the item on its own hand's bone of
the first-person arms it is drawn with (the drawn weapon on the right hand's Weapon Bone, a carried light on the left
hand's Shield Bone, OpenMW 0.51 `npcanimation.cpp`), at the frame drawn, then the item's own carried place on the bone
(a light's turn and offset, the same numbers third person uses), and nothing else. The left arm holding a light plays
the original's first-person `torch` group (the raised arm and the fingers round the handle). From v0.0.61 to
v0.0.67-dev2 a carried light was also moved 4 units forward along the view, which the arms it rides were not: its grip
sat 4 units from the hand (on the v0.0.67-dev2 image the torch's nearest point 4.2 units from the hand, the glass
lantern's 3.2, a candle's 1.9; now 1.7, 0.1 and 0.1, as in third person). The drawn weapon's place is the same as
before (its earlier tags agree with its bone within 0.05 units). In the normal view the hand holding a light sits below
the screen's lower edge; it shows looking down. Register: FP-TORCH-OUT-OF-HAND-67 ([BUGS.md](BUGS.md)). Tests:
`tests/test_fp_held_item.py`, `tests/aga_held_item_test.c`.

**A light and a one-handed weapon together (v0.0.68).** A carried light in the left hand and a one-handed or thrown
weapon in the right are held at once, as in the original: both are drawn in first person, in third person and in the
inventory picture. In first person the arms take the weapon's stance and the left arm alone takes the light stance (a
layer from the left arm's root, as the third-person body holds a light on the original's `torch` group over the rest);
the weapon rides the right hand's bone and the light the left's. The light is lit by default: raising the hands (F by
default) with a light equipped lights it, and the light key (V by default) after that puts out only the light, or lights it again,
each with a short notice naming the light and the key bound to it; the light stays in the hand while it is out. The
light key with the hands down does what it did before. A two-handed weapon, the bow or the crossbow drawn, or readied
magic, puts the light away until it is sheathed again (OpenMW 0.51 `updateCarriedLeftVisible`). In third person a lit
light no longer takes the weapon's stance away. Before, the held light took the hands' place in first person and the
weapon showed only while the light was out, raising the hands left the light out and an unlit light was not drawn, and
the inventory picture showed a shield in the left hand but never a light. Register: LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67
([BUGS.md](BUGS.md)). Tests: `tests/test_light_and_weapon.py`, `tests/aga_torch_qc_test.c`, `tests/aga_torch_test.c`.

**A lockpick or probe in the hand (v0.0.73).** A readied lockpick or probe is drawn in the right hand with its own
model, on the Weapon Bone of the arms from parts, as a weapon is; the arms play the original's first-person `pickprobe`
group in a stance of their own (the table's `pp` stance, the engine's stance 11): its draw (`equip start` to
`equip stop`), its put-away (`unequip`) and its use (`start` to `stop`, at the hands' strike), and over the one-handed
idle while held. A clip the skeleton lacks is the one-handed stance's clip (`player-fp-parts.json` "tool_stance"
names any), and an image whose table has no `pp` stance holds the pick in the one-handed stance. A light in the left
hand stays. The baked arms have no such stance: with `aw_hand_parts 0`, while a torch is carried or while the shield
guards, the pick is not drawn (the empty hand, as before). Before, the arms showed the empty hand with a pick or probe
readied: only weapons were given to them. Since v0.0.75 a lockpick's or probe's model is built at least one game unit
across its length both ways (`tools/npc_items.py` held_tool_model, the held blades' one unit), and the item model stage
stops on one that is thinner: the lockpicks, 0.34 by 0.19 units across as made, drew no pixel at the hand's distance and
the hand looked empty while the probes, 0.88 across, showed. The world's lockpicks and probes use the same model and
are as thick. `AMIWIND_ITEM_MIN_THICKNESS=0` builds them as made. `dbg camera` names what the right hand holds: "First-person right hand:
progs/... stance 11 (a lockpick or probe: pickprobe), on the arms' weapon bone", or "First-person right hand: no item
model drawn". No sound is added: the original plays none for the pick's draw or its use beyond the lock's and the
trap's own (`Open Lock`, `Open Lock Fail`, `Disarm Trap`, `Disarm Trap Fail`), which were already played. Register:
PICKPROBE-DRAWN-EMPTY-HAND-70 ([BUGS.md](BUGS.md)). Tests: `tests/test_hand_models_native.py`
(`tests/aga_hand_pickprobe_test.c`), `tests/test_player_fp_parts.py`.

How it is built (`tools/prepare_player_fp_parts.py`, in the image step after the player view):

- The first-person skeleton (`meshes/base_anim.1st.nif`) becomes a small animation table of its two arms, every finger
  joint kept (`progs/humanoid_1st.awsk`, 42 bones; at first 112 frames, about 30 KB): 28 frames for each of the four stances
  (bare hands, one-handed, two-handed close, two-handed wide) in the same frame order the baked arms use; since then the
  bow, crossbow and thrown stances, the held light's, the three spell stances and (v0.0.73) the lockpick's and probe's
  `pp` follow, twelve stances of 28 frames (336 frames). Its root
  carries the view (the camera of each stance turned to the view axes), so a posed part is already where the baked
  arms are drawn and the drawn weapon sits on the Weapon Bone as before.
- Every arm part mesh of the playable races and of every worn piece becomes one model in the shared model table
  (`progs/parts/`, separate from the body's). A part keeps its authored triangles and vertices, each vertex shared by
  the triangles that use it, as the baked arms do (the textures in one small atlas per part); a part that the shared
  form cannot take, or one with more than twice its slot's cap of triangles (a hand 320, a forearm 120, an upper arm
  80, a wrist 48), is reduced to that cap instead. A race's bare arms are 852 vertices on 1,172 triangles; the
  reduced form of the first version gave every triangle its own three vertices (2,988 on 996).
- `view/parts_1st.txt` (the recipe, the body's format) lists per race and sex its arm parts and per piece its parts.
- 456 part models (357 in the shared form), about 24 MB on the disk; each is a unit of the image unit cache
  (`player-fp-parts`).

In the game (`aw_view.c`, `aw_hand_models.c`, `r_main.c`): the recipe is read only when the race, sex or a worn item
changes, and not kept in memory. The first part is the view model at the hands' frame of the stance, the others are
drawn at the same frame and place; the bones are posed once per frame for all of them. Measured at 32 MB Fast on
FS-UAE with the JIT, the bare hands raised at the same pose and clothes in Seyda Neen, both in one session: the arms
take about 0.35 ms a frame from parts and about 0.35 ms baked (15-second samples: 0.34 to 0.38 ms from parts, 0.34 to
0.35 ms baked). The first version, with unshared vertices, took about 0.5 ms against 0.36 ms. Not measured yet on
the Pi 4B or a 68040.

The baked arms stay selectable (`aw_hand_parts 0`, saved, or `dbg camera hands off`), and they are still the arms
while a torch is carried and while the shield is raised to guard (their own baked poses). While magic is ready the
torch, a held light and the shield are put away and both paths show the open hands of the spell stance, whatever is
equipped; the third-person body puts them away too (since v0.0.66-dev2; [MAGIC_EFFECTS.md](MAGIC_EFFECTS.md)).

## The werewolf

Since v0.0.68 a player in werewolf form is drawn as the werewolf in both views (WEREWOLF-BODY-63). How the original
draws a werewolf (OpenMW 0.51, read for the logic only): on the werewolf's own skeleton (`meshes/wolf/skin.nif`, in
first person `meshes/wolf/skin.1st.nif`) with the werewolf's own animation and no other, with no skin part of the
player's race, the werewolf's head (`WerewolfHead`) instead of the race's head and hair, and as its body the part of the
werewolf robe it equips on the change (`WerewolfSkin`, in first person `WerewolfSkin.1st`); the robe is kept out of the
inventory and of taking (`npcanimation.cpp` `updateNpcBase` and `getBodyParts`, `mechanicsmanagerimp.cpp`
`setWerewolf`, `class.cpp`). A skinned part file gives only its skinned shapes named after the slot's bone, here the
chest (`attach.cpp`), so the original draws the skin's ten chest shapes and the head part whole; the head's hair part
(`wolf/hair.nif`) has no shape and draws nothing.

The builder (`tools/werewolf_parts.py`, inside the player parts stages) makes, when the selected game files hold
Bloodmoon's werewolf robe:

- the body as **one part model** on a table of its own, `progs/werewolf.awsk`: the werewolf's own keyframes
  (`wolf/xskin.kf`, every group of the file, on the bones they move), with the player's groups (idle, walk, run, the
  jump and landing, the hand-to-hand ready set, swimming, hit, death; the block stands on the idle, the werewolf has no
  shield group) in `view/parts_wm.txt`, the same file for both sexes; the attacks are the table's own `handtohand`
  group, played by name;
- the first-person arms as one part model on `progs/werewolf_1st.awsk`, in the first-person table's own frame contract
  (28 frames a stance, the engine's stance order, the root carrying the view): the werewolf's file
  (`wolf/xskin.1st.kf`) has only the hand-to-hand group, so every stance the engine can ask for (the weapons, the held
  light, the spells) stands on the hand-to-hand frames, as a werewolf fights with its claws only; then, since v0.0.74,
  two stances for the sneak with the claws put away (`tools/werewolf_sneak.py`, the engine's stances 12 and 13): the 8
  frames of `idlesneak` and, per sneak gait (`sneakforward`, `sneakback`, `sneakleft`, `sneakright`), the 4 frames of
  its lead-in (`start` to `loop start`) and the 8 of its loop (`loop start` to `loop stop`), each frame seen from its own
  camera (the original's first-person camera is the skeleton's `Camera` node at every frame, and over a sneak gait it
  moves by 11 to 14 units); a file that lacks one of these groups, or whose group lasts otherwise than the engine plays
  it (2 s for the idle, 1.333 s for each lead-in and loop), stops the bake;
- the recipes' rows: the pseudo-race `werewolf` of both sexes on the skeleton letter `w` (`T w progs/werewolf.awsk ...`,
  `A w 0|1 view/parts_wm.txt`, `R werewolf 0|1 w 1.0000 1.0000`, `S werewolf 0|1 3 <the body part>`; in
  `view/parts_1st.txt` `T w progs/werewolf_1st.awsk ...`, `A w 0|1 -`, `R`, and `S werewolf 0|1 6 <the arms>`), no
  head, hair or worn item. The game draws that race while the werewolf robe is worn.

The head is a switch in the source (`werewolf_parts.HEAD_FROM`): `skin` (the default, decided for the project on 21
November 2026 with the werewolf's budget sheet) takes the skin's own head, which the skin file carries as four
textured shapes (660 triangles, the head part's own box at a lower detail, which the original does not draw), and the
head part's two eyes; `part` takes the head part whole, as the original does. The werewolf robe is worn only by a
werewolf, so its part is baked on the werewolf's skeleton alone and counted there by the parts coverage check (before,
the stage tried it on the humanoid skeleton, where it cannot be posed by its tail bones, and listed it as known
missing: PLAYER-WEREWOLF-ROBE-NOT-BAKED-66). The werewolf's head and hair records name the Argonian race and are flagged
not playable; they are no longer offered as an Argonian's head and hair.

Both parts are reduced by the shared-vertex route of [MODEL_REDUCTION.md](MODEL_REDUCTION.md) section 8 at its least
passing count, judged as drawn by the outer-hull check by the werewolf's own bones. Measured on the game's data on 23
November 2026 (the source as drawn; the reduced model on shared vertices):

| | Source | Reduced | Outer hull (as drawn) | Model | Table |
| --- | --- | --- | --- | --- | --- |
| Body (third person) | 3,666 triangles, 2,918 vertices | 1,214 triangles, 1,180 vertices | extent 1.005 / 0.999 / 0.998, least girth 0.85 (right hand), nothing lost, hull 99.4 %, no new open edge, joins closed | 124,960 bytes | 431,734 bytes, 1,599 frames, 40 bones, 74 groups |
| Arms (first person) | 2,562 triangles, 1,375 vertices | 362 triangles, 208 vertices | extent 1.003 / 1.000 / 1.006, least girth 0.91 (left upper arm), nothing lost, hull 100 %, no new open edge, joins closed | 78,176 bytes | 80,460 bytes, 308 frames, 41 bones |

With the sneak stances (since v0.0.74; measured on the game's data on 14 December 2026, the bake's own report and the
decoded table) the arms keep the same model (362 triangles, 208 vertices; the reducer's row: extent 0.997 / 1.001 /
1.006, least girth 0.938 at the right hand, nothing lost, no new open edge) and the table holds 392 frames in 109,284
bytes (336 frames and 87,716 bytes before). Three bones that barely move in the earlier stances (both collarbones and
the weapon bone) were stored at the middle of their range and now carry their positions, so those stances are stored
closer to the original: the largest bone-position error over their 336 frames goes from 0.77 to 0.02 units, and the
sneak frames' is 0.01. Posed as the engine poses them and projected as the first-person view draws them, 35 to 45 % of
the model's vertices are in the view on every one of the 56 sneak frames (37 to 44 % on the hand-to-hand idle).

The arms' claws keep the original's colour (since v0.0.74-dev2, WEREWOLF-FP-CLAWS-NOT-GREY-74). In the original each
claw is a small cone with a texture piece of its own on the dark square of the first-person texture (RGB 24, 20, 21).
The reduction folds the claws into the fingertips, and the shared-vertex route gives a reduced face the texture piece
of the original triangle nearest its centre, so before, nine of the ten fingertips took the finger's end of the hand
picture and were drawn reddish-brown (palette colours around RGB 88..100, 64..75, 40..48). Now a texture piece that no
reduced face takes, whose nearest reduced point lies within its own size, is given to the faces at that point
(`werewolf_parts.detail_shapes`, the first-person bake only): 30 fingertip faces take the ten claws' dark square and are
drawn in palette colour 25, 23, 17. The shape is the same: the same 362 triangles on the same points and bones, the
same outer-hull row; the model has 238 shared vertices (30 more, the claws' own texture coordinates), 79,136 bytes. The
other 332 faces keep their texture coordinates and draw the same texels; the third-person body is unchanged (in its
model the pieces no face takes are other parts, which this rule would recolour). Measured on the game's data on 14
December 2026.

With the head part whole (`part`) the body passes at no count up to 1,600 triangles: the route leaves the head part
itself whole (WEREWOLF-HEAD-NOT-REDUCED-68). Each model is a unit of the player-parts or player-fp-parts unit cache,
keyed also by the code that bakes it. Tests: `tests/test_werewolf_parts.py`.

In play the look follows the robe slot, whichever way the werewolf robe got there: `dbg werewolf on` and `off`, a
script's `BecomeWerewolf` and `UndoWerewolf` (the same change, the original's rule), the console's, or the robe worn and
taken off by hand after `dbg give werewolfrobe`. The look is checked once a frame before anything is drawn, so the set
of the look that ended is let go at the next frame even when that frame draws neither the assembled body nor the arms
from parts (a torch carried has its own baked body and arms). In first person the werewolf's arms are drawn when its
claws are readied (the ready-weapon key), and since v0.0.74 while it sneaks with the claws put away
(WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74), as in the original: there the first-person idle, walk and run with the
claws put away hold the paws below the view, and the sneak groups hold them in it (`character.cpp`: `idlesneak` while
sneaking, the sneak gait by the movement, sideways only when the side movement is over twice the forward one, the gait's
lead-in once and then its loop, at the movement's speed over the sneak's own; `camera.cpp`: the camera on the `Camera`
node). Standing, the paws move on `idlesneak` (2 s, looped, from its start whenever the movement stops); moving, on the
gait of the movement, from its start whenever the gait changes. The server sends the arms while the paws show
(`aw_hands.c`), the client picks the frame (`aw_view.c`); in third person, with an older image whose table lacks the
sneak stances, or with the claws readied, it is as before. They are assembled then, on every change, however often. On
the change back the werewolf's two animation tables (`progs/werewolf.awsk`, `progs/werewolf_1st.awsk`) are given back
with its part models (their indexes, the frames read and their open files) and loaded again by the next change; a table
a loaded model still uses is kept and given back at the next change back (WEREWOLF-TABLES-STAY-LOADED-68). `dbg
werewolf` prints the look, each set only when it is assembled (with why the arms are not: the hands put away), the model
table, the pinned bytes and the werewolf's tables held; since v0.0.73 also what each view draws now: the view (first or
third person, the death camera), the hands (up or put away, their state) and the view model the server sends, whether
the last first-person frame drew the arms from parts and at which frame, how often the arms were assembled and parts
lost from their model slots, each arm part with a note when it is no longer in its slot, and the model the third person
draws as the body (assembled or baked); since v0.0.74 also the sneak with the claws put away: the group the paws are on
(`idlesneak`, or a gait's lead-in or loop), the sneak frame, its stance and frame, or why no paws are drawn while
sneaking (the arms not assembled, or a table without the sneak stances). A view switch in the form keeps the werewolf's
arms on the real part sets, model table, hand models and view model draw (`tests/test_werewolf_view_switch.py`); a
session that loses them after a switch reads these lines before and after it. Tests: `tests/test_werewolf_change.py` (on
the real code: four routes of 30 changes each with the claws readied before, after and never, the tables given back
every time; the table store's give-back on the builder's own tables); `tests/test_werewolf_sneak_paws.py` (the sneak
stances in the table, each frame on its own camera; on the real server hands, part sets and view model draw, the paws on
`idlesneak` and on each gait's lead-in and loop, and none when not sneaking, in third person, with the claws readied or
with an older table).

The view in werewolf form is the original's since v0.0.74 (WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 in the
[bug register](BUGS.md); before, the form kept the player's own view, eye height and HUD picture). While the player is a
werewolf in his own first person (OpenMW 0.51, read for the rules only: `mwworld/player.cpp`, `mwgui/hud.cpp`,
`mwgui/windowmanagerimp.cpp`, `mwrender/camera.cpp`):

- **The field of view** is Morrowind.ini's `Werewolf FOV` ([General], 100 as the game ships it; 0 leaves the view as it
  is), in place of the `fov` setting's value (90 by default). It is applied in the setting's own unit, the horizontal
  angle (OpenMW applies it as its own, vertical, field of view). The setting itself is not changed: out of the form, in
  third person, an orbit, the death camera, photo mode, `dbg vanish` or a debug camera shot the view is drawn with the
  setting's value, and the arms keep their own projection. The builder writes the value into `combat/settings.txt`
  (`werewolf General_Werewolf_FOV`, `tools/werewolf_view.py`; 100 when no Morrowind.ini is found).
- **The overlay.** The original lays the picture `textures\werewolfoverlay.dds` over the whole screen: a dark red frame,
  clear in the middle (its opacity 12 of 255 at the centre, up to 230 in the corners). Here the view is darkened by the
  picture's opacity through the game's light table (`gfx/colormap.lmp`): the builder writes the picture as a 64 x 64 map
  of light-table rows, `gfx/werewolf-overlay.awo` (4,108 bytes in the image; read at the first frame in the form and kept,
  4,108 bytes of memory), and each pixel of the view goes through the row of the cell over it, once per frame the world
  is drawn, under every line and box drawn over the view. The picture's own colour (RGB 23, 12, 12) is left out: the edges
  are the scene darkened, not tinted red. `aw_werewolf_overlay 0` (saved) draws none, as OpenMW's `werewolf overlay`
  setting. While a palette set shows a palette of its own (none does today) it is not drawn, as the light table is the
  shared palette's.
- **The eye height.** The original's first-person camera is the first-person skeleton's `Camera` node, and the werewolf
  has its own (`meshes\wolf\skin.1st.nif`): at "idle: start" it stands 114.58 units over the feet against the player's
  124.71 (`meshes\base_anim.1st.nif`), 0.918787 of it (measured on the game's data on 14 December 2026). In the form the
  eye is the player's own times that ratio, in either view (the third person's focal point is the character's height in
  both forms): for a race of height 1, 28.64 units over the feet instead of 31.18. The builder measures the ratio from the
  game's files (`werewolf eye_1st_ratio`); an image without it keeps the own eye. Not carried: the werewolf's camera also
  sits about 17 units (4.3 here) further forward than the player's, and it rises and falls with its idle and walk groups.
- **The HUD.** Unarmed in the form, the hand-to-hand box shows the werewolf's hand (`icons\k\tx_werewolf_hand.dds`, the
  icon table's row `hud:werewolf`, 18 x 18 like the player's own); an image without it shows the player's own hand.

`dbg werewolf` prints the field of view (the form's, the setting's and the one drawn now, with why), the overlay (on or
off and why, its picture, the frames and pixels it darkened and its time on the last frame), the eye (the own, the form's
and the view offset now) and which picture the HUD's box showed. Cost: in the form's first person, one light-table lookup
per pixel of the view per frame (48,640 on the 320 x 152 view; the time on a 68040 is not measured yet); nothing outside
the form. Tests: `tests/test_werewolf_first_person_view.py` (the rules and the overlay's drawing natively, the HUD box with
and without the werewolf's picture, the builder on synthetic pictures).

The characters a script turns into werewolves (NPC-WEREWOLF-NO-MODEL-66, since v0.0.68: the Skaal hunt at the Felsaad
Coast, the ceremony's and the maze's werewolves, the Wild Hunt, Tharsten Heart-Fang, the wilderness werewolves the
levelled lists give at night) are drawn the same way, as the original draws any character in werewolf form
(`npcanimation.cpp` `updateNpcBase` and `getBodyParts` for every NPC, `setWerewolf` for every actor): with the very
werewolf body model and table the player's werewolf uses (the body recipe's werewolf row; both sexes name the same
skin), one model and one table for all of them and the player. At each server frame the characters a script turned
that are on the map are named and their frames picked on the werewolf's table by the actors' own rules (the original's
group names: idle, walk, run, hand to hand, hit, death; a werewolf fights with its claws, a sidestep walks sideways, a
state the table has no group for stands on the idle); the renderer draws the werewolf body for exactly those, a swap
for the drawing only (collision, scripts and the character's own model stay). They hold nothing: no weapon, shield or
carried light is shown. `UndoWerewolf` on one draws its own body again at the next frame; a character that dies as a
werewolf keeps the werewolf's body as its corpse (the form holds after death, as in the original). The list of turned
characters holds every werewolf of the game at once (up to 255, as many as the saved game's block holds; it held 16
before), kept in saved games and cleared by New Game.

The werewolf set is loaded when the first turned character is on the map (one recipe read, one model lookup) and let
go when none is, unless the player draws it: one count of who draws the set (the player's body and arms, and the turned
characters), and the last one out releases the model and gives its table back. The player's change back while a
character is a werewolf keeps the shared body and its table (his arms and their table go); a character's going while
the player is a werewolf keeps his. `dbg werewolf` lists the turned characters on the map drawn as the werewolf (name,
record, entity and the werewolf's frame) and the set's loads and releases. Since v0.0.68 a werewolf also fights with
its claws only, the player and the turned characters alike ([COMBAT.md](COMBAT.md), "The werewolf's claws"). Not
handled yet: a turned character's own stats stay (the original keeps them too; only the player takes the werewolf's).
Tests: `tests/test_werewolf_npc.py` (on the real view code: three characters sharing the set, the player turning too in
three orders 50 times, the model table, the pinned bytes and the tables as before; the list sized from the game's own
script table).

The werewolf is drawn at the size of the race of the one turned (WEREWOLF-RACE-SCALE-68, since v0.0.68), as the original
scales any character by its race and sex, in werewolf form too (`npc.cpp` `adjustScale`: the race's weight across, its
height up). The werewolf's own recipe rows carry 1 (one body for every race), so the size comes from the race rows of
the same body recipe (`view/parts.txt`, `R <race> <sex> <skeleton> <weight> <height>`): the player's werewolf at his own
race and sex's row (read once when the look becomes the werewolf's or his race or sex changes under it), each turned
character at its record's race and sex (asked of the script host once while it is drawn as the werewolf, its record's
row kept there; at most four new ones a server frame, so a crowd turned at once is spread over a few frames, drawn at
the unit size until then), times the character's own scale, for the drawing only. A Nord man's werewolf is drawn
taller and broader than a Breton woman's. First person is unchanged (the arms stand in the view as the player's own
do). Cost: about 2 KB resident (the races' rows, about 22 of them, and the sizes of up to 64 turned characters on the
map), one row read per record and one name read per race, none in a frame after that. `dbg werewolf` prints each
turned character's size and the player's werewolf's. Tests: section (j) of `tests/aga_werewolf_parts_test.c` on the
real view code (run by `tests/test_werewolf_npc.py`) and `tests/test_werewolf_fight.py`.

### The rules of the form (v0.0.69)

The change of form follows the original's rules beyond the look (WEREWOLF-TRANSFORM-RULES-PARTIAL-68,
WEREWOLF-RUN-SPEED-63; OpenMW 0.51 `player.cpp` `setWerewolfStats` and `restoreStats`, `mechanicsmanagerimp.cpp`
`setWerewolf`, `npc.cpp` `getMaxSpeed` and `getEncumbrance`, `worldimp.cpp` `canRest`, read for the logic only):

- the werewolf's attributes and skills stand at the game's settings whatever fortified or drained them before: a
  birthsign's Speed bonus no longer adds to the werewolf's Speed (Bloodmoon gives 90); the player's own modifiers are
  kept aside and come back with the change back (kept in saved games);
- the health's base is multiplied by fWereWolfHealth (2) and the health is full at the change; the change back divides
  it again;
- the run is 1.3 times a man's (fWereWolfRunMult) only while the claws are put away; with the claws readied it is a
  man's run;
- nothing carried weighs while the form holds;
- the rest window only waits, unless a bed is used;
- an NPC within the alarm radius who sees the change, either way, makes the player a known werewolf (the game's
  PCKnownWerewolf); one with an Alarm above 0 reports it and the bounty rises by iWereWolfBounty (1000 with
  Bloodmoon). The game's own line for it is shown when the image carries it.

`dbg werewolf` prints the last change's health, the modifiers set aside or given back and its witnesses; `aw_placed
crime` counts the changes seen and reported. Tests: `tests/aga_werewolf_change_test.c`, `tests/aga_move_rules_test.c`,
`tests/aga_move_test.c`, `tests/aga_wait_test.c`, `tests/test_werewolf_change.py`.

## Console

`dbg camera` (aliases `dbg pov`, `dbg thirdperson`):

| Command | What it does |
| --- | --- |
| `dbg camera` | Status: mode, distance, vanity delay and idle time, death camera, retry, body model. |
| `dbg camera first` / `third` / `toggle` | Switch the view. |
| `dbg camera distance N` | Third-person distance (7.5 to 200 game units; saved as `aw_view_distance`). |
| `dbg camera vanity on/off/now` | The idle orbit on or off (saved), or start it now (the same as `dbg vanitycamera auto/off/on`). |
| `dbg camera death on/off` | The death camera; off keeps the first-person death view (the previous method). |
| `dbg camera deathpause N` | The seconds between the end of the fall and the question (`aw_death_pause`, 1.5 by default, 0 to 10, saved); without a number it prints them. |
| `dbg camera deathfollow on/off` | The death camera looks down after the falling body (on, the default) or keeps the player's own pitch (off, the previous method); `aw_death_follow`, saved. |
| `dbg camera retry on/off` | "Retry fight" after a lost fight (`aw_death_retry`). |
| `dbg camera body on/off` | Draw the body; off means first person only (`aw_player_body`). |
| `dbg camera parts on/off` | The body assembled from what is worn (on, the default) or the baked body (off); `aw_player_body_parts`, saved. `dbg camera` lists the assembled body's parts, its scale and the last assembly's time. |
| `dbg camera stances on/off` | The drawn weapon's stance on the assembled body (on, the default) or the body's own poses (off); `aw_player_stances`, saved. |
| `dbg camera fpview on/off` | The original's first-person view (on, the default: the arms, weapon and held light with their own 60-degree field of view, lagging the pitch) or the world's projection with the arms following the whole pitch (off, the previous method); `aw_fp_view`, saved. `dbg camera` shows it with the view's and the arms' pitch. |
| `dbg camera hands on/off` | The first-person arms assembled from what is worn (on, the default) or the baked arms (off); `aw_hand_parts`, saved. `dbg camera` lists the arms' parts, their frame and the last assembly's time. |
| `dbg camera swings [on/off]` | One console line per swing (off by default, not saved): the attack, the first-person arms' group and the body's group and first key, each with whether it follows the attack, their table frames, and what chose the attack ([COMBAT.md](COMBAT.md#first-person-attacks-v0076)). Alone: on or off, and the arms' table's slash and thrust groups. |
| `dbg camera motion restart on/off` | The restart of the body's animation on camera and control changes (on, the default); off is the earlier way, for a before/after comparison (not saved). |
| `dbg camera die` | Test the death scene: the player dies as from world damage (like lava). |

`dbg setpov`, the view locked for test pictures and checks:

| Command | What it does |
| --- | --- |
| `dbg setpov 1` (or `first`) | First person, locked. |
| `dbg setpov 2` (or `vanity`) | The vanity camera circling the player, locked. |
| `dbg setpov 3` (or `third`) | Third person, locked. |
| `dbg setpov off` | Unlocks it; the view rules apply again (the idle vanity camera after its delay, Toggle POV, the wheel). |
| `dbg setpov` | The current view by its number (1 first, 2 vanity, 3 third; 0 another, such as the death camera) and whether it is locked. |

Each setting says so on the screen and in the console ("POV locked: first person (setpov 1)", "POV unlocked: ...").
While the view is locked the idle vanity camera never starts, and Toggle POV, the wheel, `dbg camera first/third/
toggle` and `dbg camera vanity now` do not change it (the console says it is locked). Every test session and look book
page locks the view before its pictures and reads it back with `dbg setpov`. Tests: `tests/test_setpov.py`,
`tests/aga_view_lock_test.c`.

`dbg race`, the player's race and sex swapped in place, for checks of the body and the first-person arms of every race
(DBG-RACE-SWAP-67):

| Command | What it does |
| --- | --- |
| `dbg race` | The playable races with their numbers, and the current race and sex. |
| `dbg race 5` or `dbg race khajiit` | Swaps the race (by its number in the list or its name, `dark elf` or `darkelf`). |
| `dbg race f`, `dbg race nord m` | Swaps the sex, or both. |

Stats, class, birthsign, name and level stay; a valid head and hair are chosen. The game's rules for the new race apply
at once: what it cannot wear (a beast race: nothing over the head, nothing on the feet) goes back into the inventory,
one console line per item. The old race's body and first-person arm parts are released at once ("Player parts
released: model table N slots in use ... before, M after") and both are assembled again; one line reads the result back
("Player race: 5: Khajiit, sex f, a beast race ..."). It is a debug command: a save made after it keeps the swap.

`dbg vanitycamera` (alias `dbg vanitycam`), the vanity camera on its own:

| Command | What it does |
| --- | --- |
| `dbg vanitycamera` | State: auto or off, the delay, the turn rate, the idle seconds now, orbiting or not, and "held off by dbg vanish photo" while that switch holds the idle orbit off. |
| `dbg vanitycamera auto` | The original behaviour and the default: the orbit starts after the game's own setting `fVanityDelay` (30 s in Morrowind) without input and turns 3 degrees a second (`aw_view_vanity 1`). |
| `dbg vanitycamera off` | Never orbit (`aw_view_vanity 0`, saved); stops an orbit that is running. |
| `dbg vanitycamera on` (or `now`) | Orbit now, until any key, mouse movement or movement (also when the automatic orbit is off). |
| `dbg vanitycamera delay N` / `delay default` | For testing only: a delay of N seconds (not saved); `default` returns to the game's own setting. |
| `dbg vanitycamera fullview on/off` | The orbit full screen with no interface (on, the default) or inside the normal interface (off); `aw_vanity_fullview`, saved. |

Keys typed in the console (the command itself, closing the console) do not count as input, so an orbit started
from the console keeps running until the first key or mouse movement in the game.

The body's animation after a camera or control change (v0.0.67): the body's walk, run, jump and landing clocks, the
drawn weapon's stance and the turn on the spot start again whenever the view mode changes (first or third person,
the Toggle POV orbit, the vanity orbit in and out, the death camera), noclip goes on or off, the player goes into or
out of the water, a menu, the dialogue window or the console comes over play or goes, or the body starts or stops
being drawn, the same way a new map starts them. Before, after an idle vanity orbit the walk and run could stay
stuck in third person (the body glided in its standing pose) until the next map load. `dbg camera` shows the body's
motion: its speed, whether it stands on the ground, the jump or landing state, how often its move group and its air
state changed in the last second (walking, a few times at most; a group started again every frame shows as one
change a frame) and the restarts with the last one's cause.

Named shots for inspection and screenshots: `dbg cam mark NAME` saves where you stand and look (with the
time of day, headlamp and fog distance), `dbg cam recall NAME` brings that shot back, `dbg cam list` lists the
marks ([CAMERA_MARKS.md](CAMERA_MARKS.md)).

## Build switches

| Switch | Default | Meaning |
| --- | --- | --- |
| `--player-body on` | on | Bake the player's bodies (`id1/progs/body/`, `id1/view/bodies.txt`). |
| `--player-body off` | | No body: the game stays in first person (Tab says why). |
| `--death-retry on` | on | The death question offers "Retry fight" after a lost fight. |
| `--death-retry off` | | Only the original's choices (`aw_death_retry 0` in the game defaults). |

The camera settings (`id1/view/settings.txt`: `fVanityDelay`, `sLoadLastSaveMsg`, `sYes`, `sNo`) are
always written from the owned master.
