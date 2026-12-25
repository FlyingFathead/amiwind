# Scripted actors: Dagoth Ur, the Heart of Lorkhan and Vivec

_Last updated with AmiWind v0.0.76-dev3 (23 December 2026)._

<!-- contents start -->
## Contents

- [Who they are](#who-they-are)
- [Dagoth Ur, the first meeting](#dagoth-ur-the-first-meeting)
- [Dagoth Ur in the chamber](#dagoth-ur-in-the-chamber)
- [The Heart of Lorkhan](#the-heart-of-lorkhan)
- [The end of the quest](#the-end-of-the-quest)
- [Vivec](#vivec)
- [What AmiWind does today](#what-amiwind-does-today)

<!-- contents end -->

A handful of the base game's actors are not ordinary residents: they are creature records with their own scripts,
and the end of the main quest depends on what those scripts do. This page says, in our own words, what the original
data asks of each of them and how much of it AmiWind does today. The facts come from the creature records and the
scripts attached to them in the player's own `Morrowind.esm` (read by the builder, never shipped); the game's
dialogue and voice lines are not repeated here. Placement in general: [actor placement](ACTOR_PLACEMENT.md).

## Who they are

| Actor | Record | Model | Script | Where |
| --- | --- | --- | --- | --- |
| Dagoth Ur (first meeting) | `dagoth_ur_1`, creature | `r\Dagothr.NIF` | `DagothUrCreature1` | Dagoth Ur, Facility Cavern |
| Dagoth Ur (the chamber) | `dagoth_ur_2`, creature | `r\Dagothr.NIF` | `DagothUrCreature2` | Akulakhan's Chamber |
| The Heart of Lorkhan | `heart_akulakhan`, creature | `r\heart_Akulakhan.NIF` | `LorkhanHeart` | Akulakhan's Chamber |
| Vivec | `vivec_god`, creature | `r\LordVivec.NIF` | none | Vivec, Palace of Vivec |

Three more scripts name them: each ash vampire's script, the dreamer workers' script in the chamber, and the global
`EndGame` script that ends the quest.

## Dagoth Ur, the first meeting

The first Dagoth Ur speaks once when the player comes within 800 units: one greeting if the player carries all
three of Kagrenac's tools (Keening, Sunder, Wraithguard), another if not. He is a fighting creature (health 300,
magicka 300, fatigue 500, fight 40). He can also be talked to; the dialogue's last choice, to end it and prepare to
fight, sets his fight value to 90 and the quest `C3_DestroyDagoth` to stage 5. Nothing requires that talk. Only three
things in the three masters write that quest: that dialogue choice (5), `EndGame` (20) and `AzuraEnd` (50). Stage 10
exists in the journal data, but nothing writes it.

His death is unconditional: the branch tests no dialogue, journal stage, item or global, and the script moves the
player nowhere. It is the same script text in all three masters (Morrowind, Tribunal and Bloodmoon). When he dies, in
order: the object `dagoth ur death sparkles` is enabled; both spherical doors (the activators `akula door a` and
`akula door b`, one spot, 0x42199 and 0x4219A) play the stone door sound; for 4.5 seconds `akula door b` turns minus 10
and `akula door a` plus 10 degrees a second (45 degrees in all); his body is disabled after half a second. He is a
fake death: no journal entry is written and the Heart is untouched. The way on is the two unlocked cell doors behind the
spheres (`door_dwrv_double00` and `door_dwrv_double01`, 0x3F035 and 0x3F036), which the player enters by hand; nothing
teleports the player. The Heart Ring (`heart ring`, 0x67E3A) is an ordinary placed ring on the floor there. The
sparkles object is a particle effect with no animation group of its own, so the death script's `PlayGroup Death1` has
nothing to play: the model (`i\active_dag_port10.NIF`) is two particle systems of camera-facing textured quads (125
particles each, emitting for the first 1.67 seconds of a 3.33 second loop) beside one small plain mesh of 24 vertices.
Like every reference of the base game's cells it is placed enabled; no cell reference of the base game is marked
initially disabled, and each hidden object is hidden by a script.

## Dagoth Ur in the chamber

He is the one the player fights (health, magicka and fatigue 1,000, fight 100; placed near the exit crank at the top of
the chamber, 0x3FF7E). His script stops Recall and Intervention for as long as he exists, speaks his
welcome once, a second after the player arrives, and keeps him alive: whenever his health drops under 1,000 it is
set back, and his magicka is refilled, so he cannot be killed while the Heart lives. His protective shield spells
follow the Heart: a different shield for each Keening strike the Heart has taken (`dagoth_ur_shield_01` fire at none,
`02` frost after one, `03` lightning after two, `04` the plain shield after three, each of magnitude 50), none after the
fourth. The script has a slip at the third strike (it removes shield 01 where it meant 03), so the lightning shield
stays beside the plain one until the next strike. Once the
Heart is destroyed his health is capped low and his magicka emptied, and he can die.

His "aggro from the start" is the Heart's script, not his: when the player first comes within 500 units of the
Heart, the Heart moves him to a fixed spot of the chamber, facing the player, and starts his combat with the player.
Every ash vampire killed earlier makes him weaker (a little strength, willpower and speed, some health, fatigue
and magicka each); when the quest's last stage is reached, any ash vampire still alive dies with him.

## The Heart of Lorkhan

The Heart cannot be killed by damage: its script sets its health to 5,000 every frame until it is destroyed (nothing
in the script tests an enchantment). It beats (the looping sound `heart`, `Fx\heart.wav`), and only a hit with Sunder
(`HitOnMe`) changes it to the second loop (`heartsunder`, `Fx\heart2.wav`; the first loop is not stopped then) and
makes Keening hits count. Keening hits before the Sunder hit count for nothing; the five do not have to follow one
another closely. Each of the first four Keening strikes plays one of the Heart's own animation groups (Idle2 to
Idle5) and a voice line spoken through the Heart's own script (`Hit Heart 1` to `4`); the first one also sets Dagoth
Ur's fight value to 100 and starts his combat. The fifth plays the fifth voice file `Hit Heart 6` (there is a `Hit Heart
5` file the script never plays), the death group (Death1), stops both loops and sets the global `HeartDestroyed`.
After that the loop `endrumble` (`Fx\envrn\endrumble.wav`) plays until the player leaves, and the Heart is disabled
when the cell changes. The model's animation groups carry their own sounds as text keys: `hearthit1` to `hearthit4`
on Idle2 to Idle5 and `heartdead` on Death1.

What the Heart looks like is the model's own work (`r\heart_Akulakhan.NIF`, with its keyframe file); no other object
is enabled for it. A translucent orb surrounds the solid heart: four shells (nodes `fire`, `frost`, `shock`, `magica`,
textures `vfx_firealpha01`, `vfx_frost_shield`, `vfx_lightning_shield` and `vfx_purplehaze`), each drawn additively
(source alpha, destination one) with scrolling textures, shown one at a time by the Idle groups: the red-orange `fire`
shell while it rests, then the others with the strikes. Death1 runs 4.27 seconds: the heart turns while it shrinks to
7 percent of its size (2.3 seconds from the group's start), then is hidden; a burst of particles (0.33 seconds, size
50) and six camera-facing flare nodes (`large rays`, `small rays` and four `Mesh` quads with textures
`vfx_blulite02`, `vfx_restore_glow` and others, additive, fading in from about 2.3 seconds after the start and turning)
play around it. In the chamber a light named `akul_glow_1024` (no model, radius 1,024, red, slowly pulsing) is placed
twice near the Heart (0x7497C and 0x75F74); it lights the room and draws nothing.

### The Heart's effects

Read from the model (`r\heart_Akulakhan.NIF` and `r\xheart_akulakhan.kf`); every time is the animation's own clock,
which the original gives the model's controllers while a group plays (OpenMW drives an actor's visibility, texture,
alpha and particle controllers with the time of its animation):

| Part | Kind | Texture | Shown |
| --- | --- | --- | --- |
| `fire` | shell, radius 20.8 map units, alpha 0.6, additive, texture scrolled | `vfx_firealpha01` | Idle (0 to 4.27 s) |
| `frost` | shell, radius 19.2 | `vfx_frost_shield` | Idle2 (4.33 to 8.6 s) |
| `shock` | shell, radius 17.6 | `vfx_lightning_shield` | Idle3 (8.67 to 12.93 s) |
| `magica` | shell, radius 16.0 | `vfx_purplehaze` | Idle4 (13.0 to 17.27 s) |
| `large rays`, `small rays` | camera-facing cards, alpha keyed from 0 | `vfx_blulite02` | Death1, 24.13 to 25.73 s |
| `Mesh01`, `Mesh03`, `Mesh04`, `Mesh05` | camera-facing glows, alpha keyed from 0 | `vfx_restore_glow` | Death1, 23.93 to 25.93 s |
| `idle1` and `idle07` to `idle10`, `idle2` to `idle5`, `idle06` | ten particle bursts, every direction, life 1.33 s | the Heart's own, cloud, mist, spark, bubble | two at the start of each strike group (0.33 s) and of Death1 (21.67 to 22.0 s) |

The model holds no light. No shell shows in Idle5 or Death1; the heart itself is hidden from 24.0 s, while its rays
and glows burn out around where it was: the flash of its death.

AmiWind draws them beside the opaque skeletal model (since v0.0.76, read from the code and tested at the source level,
not yet seen in a played run): the builder (`tools/actor_effects.py`) works out for every frame of the Heart's
animation table which part shows and how, from each part's own keys, and writes a record (`progs/<model>.afx`, named
by the model's layout) and one sprite of their pictures. The engine (`aw_actorfx.c`, setting `aw_actorfx`, on by
default) reads the Heart's table frame each frame and draws:

- each shell as a sprite that faces the view, placed toward the viewer by most of the shell's radius and drawn at the
  width that covers the angle the shell's ball covers from the view (so near or far it shows no larger than the
  original's shell): the shell's own triangles and texture seen from the front at one of six steps a turn of its scroll
  each way, its texels dithered at its alpha so the Heart's own texture shows through between them (21 pictures for
  `fire`, 6 for each other shell);
- each ray and glow as a sprite at one of the magic effects' four fade strengths, the one nearest its alpha at that
  moment, and not at all below half the faintest;
- each burst as Quake particles on the magic effects' rule (thrown every way at its speed, living its life, in the
  colours of its texture), as many as its count says it has out by that frame.

The record is 13,688 bytes and the sprite 205,836 bytes (50 pictures of 64 by 64 pixels); the engine reads them the
first time the Heart is seen, into about 220 KB of its own, and gives them back when the next place is loaded. Where no
model names a record nothing is read and the frame's call returns at once. Not like the original: the sprites are flat
(a shell's two layers seen as one picture), the particles are dots, and a card's own turn about the view is not drawn.

## The end of the quest

When the Heart is destroyed, the global `EndGame` script advances the main quest's journal, plays the collapse of
Akulakhan and the bridge (their Death1 groups), removes the blight cloud over Red Mountain and clears its weather,
kills Dagoth Ur and his remaining Ash Vampires, allows teleporting again, sets the global `DestroyBlight` to -1 and
rewards the player's reputation (plus 10). The dreamer workers in the chamber die by their own script
(`dreamerWorkerScript`: health 0 once `HeartDestroyed` is set, disabled once `DestroyBlight` is -1). The same script
text of `EndGame` is in all three masters.

`EndGame` does not start at the last strike. Two markers in the chamber (the activator `dagoth destroy detector`, a
Dwemer bucket model, script `DagothDoorDetector`), 0x3FF80 at (131.12, 1326.75, 1725.76) near the top exit and 0x3FF81
at (-224.98, 245.97, -10.93) beyond the rope bridge, start it once `HeartDestroyed` is 1, `DestroyBlight` is 0 and the
player comes within 1,200 units of either. The Heart is more than 3,200 units from both, so the collapse begins only
as the player leaves it. The collapse is two separate animated objects, each with its own Death1 group: Akulakhan
(`in_akulakhan00`) and the rope bridge (`in_dagoth_bridge00`, whose group carries a sound key). `DestroyBlight` is
stored in the master as a tiny non-zero float, which the game reads as the short 0; a reader that keeps the float
never starts the end script. The journal stage written is 20 of `C3_DestroyDagoth`; `GhostfenceScript` disables its
object and stops its sound at 20 or more. From the Heart's destruction on, Dagoth Ur's script holds his health at 200
at most, until `EndGame` sets it to 0.

The way out of the chamber is the exit crank (`in_dwrv_crank_akula00`, script `Akula_innerdoors`, at (-378.05,
2009.06, 1830.00)). Its only condition is the activation: no journal stage, global or state of either Dagoth Ur. It
plays a door sound, turns the crank 20 degrees a second for 9 seconds and turns the two exit doors (the statics
`akula_door00` and `akula_door01`) in opposite directions at 10 degrees a second, 90 degrees in all; the stone door
sound plays after 1 second. At 20 seconds the doors turn back for 9 seconds (with the stone sound again); at 29 seconds
the doors are set to their start angles and the crank can be used again. A second activation while it runs is ignored.

The quest itself ends in Dagoth Ur, Facility Cavern. Azura's spirit there (`azura spirit`, script `AzuraEnd`, 0x67E39
at (4037.44, 5301.53, 14208.00)) is placed enabled and hidden by its own script on its first run below stage 20. At
stage 20 it enables itself again, but only if it is hidden, so a player who first enters the cavern at stage 20 finds
it enabled but idle for good: its script never moves on. Once enabled from hidden, it appears (Idle2) when the player
comes within 800 units. Within 250 it takes the controls; after 3 seconds it plays the ending video. Then it sets
`C3_DestroyDagoth` to 50, enables the Ring of Azura beside it and gives the controls back. Nine seconds later it is
gone. Tribunal.esm replaces this script with one that also sets `A1_SleepersAwake` to 50 (Morrowind.esm alone has no
such line, Bloodmoon.esm no copy of it), so with the full game that line is in force. The ring (`ring of azura`, a
placed ring with the script `ringAzuraScript`) is placed enabled, hides itself whenever the player arrives, and spins
until it is taken; taking it casts its own spell on the player.

In the original the ending video stops the game until it ends, and the script goes on after it. No session has reached
the ending video in AmiWind yet. Read from the engine's code only (not seen), the video would play over the scene while
the script goes on, so the last stage, the ring and the controls would come while it plays.

Sunder and Keening hurt the player every second while they are held unless Wraithguard is worn: their scripts
(`ouch_sunder`, `ouch_keening`) read the global `wraithguardEquipped`, which Wraithguard's script (`wraithguardScript`)
sets while it is worn. Picking up each tool also writes its journal entry (`C0_Act_C`).

## Vivec

Vivec has no script of his own: he floats above the floor of his palace in his crossed-leg idle (the `idle2`
group), which the builder keeps as his initial state (levitating, no floor snap).

## What AmiWind does today

- **Placed** (v0.0.52-dev2): both Dagoth Urs, the Heart and Vivec stand where the game data puts them. Dagoth Ur is
  his whole original model (every one of his 2,254 triangles); the Heart is kept at its authored height. Before
  v0.0.52-dev2 neither Dagoth Ur nor the Heart was placed ([CREATURE-DAGOTH-UR-ABSENT-52](BUGS.md)).
- **Not yet**: their scripts. Today they play their idle loop only: no greeting, no combat, no strike counting. The
  Heart needs its Idle2 to Idle5 and Death1 groups, Dagoth Ur his combat groups; both come with his own skeleton
  table and the MWScript work of v0.0.53, as do the voice lines, the doors, the collapse and the weather.
- **The Heart stays in place** (v0.0.66): its creature record can move by no means (no walk, swim, fly or biped
  flag), and such a creature no longer walks, wanders, chases, flees or dodges; in a fight it only strikes what
  comes within its reach. Before, a struck Heart left its spot and followed the player beside Dagoth Ur
  ([HEART-OF-LORKHAN-FOLLOWS-DAGOTH-65](BUGS.md)). The same holds for the Kwama Queens, the only other creatures
  of the base game with no way to move. The Heart's script itself was checked: its two calls on Dagoth Ur (move him
  to his spot, start his fight) are compiled with Dagoth Ur's own reference and act on him.
- **Dagoth Ur fights with his own animations** (v0.0.66): both of his records are one skeletal model on his own
  animation table (his own keyframe file over the shared humanoid one: 29 bones, 22 groups of his own), so he runs,
  swings, casts, flinches and dies with his own groups instead of looping 8 idle frames while his blows sounded
  ([DAGOTH-UR-NO-ANIMATIONS-65](BUGS.md)). His whole model (2,254 triangles) is more than the skeletal reader takes
  (1,024 faces, a 480-row skin that holds 960), so he is reduced to 948 faces with every seam locked: exactly the 41
  open edges of the original, none new. The Halloween bench scene's smaller model (457 faces) can be selected for
  the build with `AMIWIND_DAGOTH_MODEL=halloween`. Removing his `method` row in
  `config/interior_creatures.json` brings back the baked whole model.
- **The strike sequence is tested** (v0.0.66) as a scripted scene through the script compiler and interpreter
  (`tests/test_heart_strike_scene.py`, two scripts of the same rules written for the test): Keening before Sunder
  counts nothing; after Sunder the five Keening strikes play Idle2 to Idle5 and Death1, once each and in order;
  HeartDestroyed is set on the fifth; Dagoth Ur's health is set back to 1,000 after every blow until then and he can
  die only after it. Not yet seen in the game itself.
- **A test session plays the end** (v0.0.66, `tests/sessions/endgame_heart.txt`, [the gameplay journeys](GAME_RECORDER.md#gameplay-journeys)):
  a test character with the three tools, from the chamber's arrival to Azura in the Facility Cavern. Each strike, Dagoth
  Ur's part, the end script and the quest's last stages are checked from the game's own state. Its second run, on the
  v0.0.66-dev10 image, saw the Heart's script take one Sunder strike and five Keening strikes and play Idle2 to Idle5
  and Death1. It also saw HeartDestroyed set, and Dagoth Ur's script set his health back to 1,000 after a blow, then
  cap it at 200. The end script ran from the detector by the entrance: the quest at 20, the blight ended, 10
  reputation, the weather changed, teleporting back on.
- **Not yet**, all measured by that run:
  - Dagoth Ur's shield does not follow the Heart's count: a script's read of another object's local gives 0
    ([MWSCRIPT-MEMBER-READS-ID-AS-SCRIPT-66](BUGS.md)).
  - Dagoth Ur and the dreamer workers do not die when the scripts set their health to 0
    ([MWSCRIPT-SETHEALTH-ZERO-NO-DEATH-66](BUGS.md)).
  - The collapse is not animated ([ENDGAME-CHAMBER-COLLAPSE-63](BUGS.md)).
- **Changed in v0.0.72, read from the code and tested at the source level, not yet seen in a played run**:
  - The two spherical doors of the first meeting play the stone door sound: a script's 3D sound on a named object
    with no entity of its own (a scripted door, other scenery) now plays where that object stands; before, it was
    dropped ([MWSCRIPT-SOUND-NO-ENTITY-72](BUGS.md)).
  - The Ring of Azura spins: a script's Rotate on a loose item drawn in the world turns it; before, it was counted as
    a turn with no entity and the item stood still ([MWSCRIPT-ROTATE-PLACED-ITEM-72](BUGS.md)).
  - A dead body falls when the ground it lies on goes away, with the original's gravity, until it meets ground, a
    liquid or the fall's limit; before, a body never moved again once its death had played. Dagoth Ur's second form,
    killed by the end script on the collapsing bridge, falls once the bridge's collision is taken away by the collapse
    ([DEAD-BODY-FALLS-72](BUGS.md)).
- **The Heart's shells, rays, glows and bursts** (v0.0.76, read from the code and tested at the source level, not yet
  seen in a played run): drawn from the model's own controllers on its animation table
  ([the Heart's effects](#the-hearts-effects)); before, the skeletal model left them out and the Heart showed without
  its orb, its strike bursts and the light of its death ([HEART-EFFECT-SHELLS-OPAQUE-64](BUGS.md),
  [HEART-DEATH-LIGHT-BURST-MISSING-72](BUGS.md)).
- **Vivec** keeps a reduced model for now; his whole model is to be checked against the 1,999-vertex limit.
