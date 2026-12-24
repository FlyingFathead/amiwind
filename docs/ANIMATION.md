# Character animation

_Last updated with AmiWind v0.0.76 (22 December 2026)._

<!-- contents start -->
## Contents

- [Quake mechanism](#quake-mechanism)
- [The original animation data](#the-original-animation-data)
- [Builder: the animation kit](#builder-the-animation-kit)
  - [Profiles](#profiles)
  - [Sampling](#sampling)
  - [Block and dodge](#block-and-dodge)
  - [Footstep sounds](#footstep-sounds)
  - [The layout file](#the-layout-file)
- [Engine](#engine)
  - [Choosing a group](#choosing-a-group)
  - [Mover models](#mover-models)
  - [Combat](#combat)
- [Voices](#voices)
- [Memory](#memory)
- [Visibility](#visibility)
- [Since this page was written](#since-this-page-was-written)
- [Not done yet](#not-done-yet)
- [Tests](#tests)

<!-- contents end -->

The build switch (`--anim-kit`), the `dbg animkit` console commands, the group table and the walk/run rules with their sources: [ANIMKIT.md](ANIMKIT.md).

How AmiWind animates its people: which of the original animation groups a
character model carries, how the builder samples them, and how the engine plays
them with their sounds. Tracked as
[NPC-ANIM-IDLE-ONLY-33](bugs/NPC-ANIM-IDLE-ONLY-33.md).

## Quake mechanism

A character is a Quake alias model with vertex frames, exactly like Quake's
monsters; animating it means changing the entity's frame, as Quake's QuakeC
does with `$walk1` to `$walk8`. Sounds go through `SV_StartSound`, with their
names precached by the spawn function; footsteps on a channel of their own (the
feet channel, 7), so a step never cuts the actor's other sounds on its body
channel and those never cut a step. The kit adds no renderer feature.

## The original animation data

Morrowind keeps all humanoid animation on one timeline per skeleton file, with
text keys marking each group: `WalkForward: Loop Start`, `WalkForward: Loop Stop`,
`Death1: Start`, `HandToHand: Chop Hit` and so on, plus sound keys
(`SoundGen: Left`, `SoundGen: Right`, `Sound: <id>`).

| Character | Skeleton | Groups from |
| --- | --- | --- |
| Men (human, elf, orc) | `base_anim.nif` | the shared keyframes |
| Women (not beast) | `base_anim_female.nif` | the shared keyframes, with Idle4, Idle5 and WalkForward from the female file |
| Khajiit, Argonians | `base_animkna.nif` | their own file (Argonians add their own swim groups) |
| Creatures | their model | their own keyframes (bipedal creatures also the shared ones) |

The original engine moves a walking character by the root bone's (Bip01)
forward motion in the group, and plays the group at the actor's speed divided
by that motion's speed. Measured root speeds (Quake units per second): walk 38.5
(women 31.5, beast races 24.6), run 55.7, swim 26.3.

## Builder: the animation kit

`tools/npc_anim.py`, used by every resident path (`tools/prepare_area.py`,
`tools/import_town.py`) and by the Arena fighters' run frames
(`tools/prepare_combat.py`). Option: `build.py --npc-anim PROFILE`, recorded in
`build.json` (`npc_anim`).

### Profiles

`config/npc-anim-kit.json`. Every profile starts with the 8 idle frames, so
anything that only knows the idle (QuakeC's idle cycle, older tools) keeps
working.

| Profile | Groups (frames) | Frames |
| --- | --- | --- |
| `idle` (default) | idle 8: the previous method, byte-identical models | 8 |
| `react` | idle 8, hit 3, death 5 | 16 |
| `move` | idle 8, walk 8, run 6, hit 3, death 5 | 30 |
| `full` | idle 8, walk 8, run 6, swim 6, swimidle 4, hit 3, knock 4, death 6, attack 8, block 5, dodgel 3, dodger 3 | 64 |
| `react+full` | standing model `react` (idle 8, hit 3, death 6) plus a mover model `full` | 17 + 64 |

Project decision (9 October 2026), for the release after v0.0.33: standing
residents ship `react`; an actor that moves (the companion, followers,
fighters) wears its `full` model only while it moves: `react+full`. `idle`
stays the builder default until that release
([NPC-ANIM-MEMORY-33](bugs/NPC-ANIM-MEMORY-33.md)).

With `react+full` one bake gives both models: the standing model is a subset of
the mover's frames (same faces and skin), written as `<model>.mdl`, the mover as
`<model>_m.mdl`; the standing layout names its mover (`>PATH`).

**Byte budget.** Frames are limited by bytes, not by count
([TOOL-ALIAS-FRAMES-33](bugs/TOOL-ALIAS-FRAMES-33.md)): the alias writer's frame
budget (`npc_geometry.animated_mdl`, at most 256 frames), and the kit keeps every
actor model within the actors' byte budget, 768 KiB (`npc_anim.ACTOR_BYTE_BUDGET`,
sized for 32 MB of Fast RAM, ALIAS-BUDGET-32MB-48 in the [register](BUGS.md)): the engine's
direct alias stream limit (`AW_ALIAS_STREAM_LIMIT`), which decodes a model straight
into its Cache block, so a model over the older 512 KiB staging limit loads the same
way on 16 MB. Every kit fits it at the first vertex rung its outfit allows (at most
666 faces and 64 samples: 720,032 bytes). `npc_anim.fit` still guards it: idle stays
whole, the largest other group loses a frame first (loops keep two, others one),
steps grow so each group keeps its duration. The player's own models keep the 512 KiB
staging limit (`npc_anim.ALIAS_BYTE_BUDGET`).

Measured on 23 October 2026 (all 1,769 room residents and 415 actor library
appearances, read only): under the 512 KiB budget 161 kits were over it at their
first rung and were baked at a lower one (Neloth and Ienas Nadus fell back to their
standing model, no mover); with the 32 MB budget none is reduced and none falls back.

**When the kit does not fit.** A resident whose kit model is over the byte budget
at every rung of the vertex budget ladder (480 to 192), or whose frames do not
fit even at the smallest counts, is not an error any more
([RESIDENT-ANIM-BYTE-BUDGET-48](bugs/RESIDENT-ANIM-BYTE-BUDGET-48.md)): it is baked
again with the kit's standing profile alone (`react`, no mover), else with the
idle-only model (the previous method). The record says which level it got and
why (`anim_fallback`), the room batches stage counts them by level, and the build
summary prints the line. The same appearance always takes the same level.

### Sampling

- Each group is sampled on the shared skeleton timeline between its keys (loop
  keys for cyclic groups); every part of an actor is posed at the same samples,
  so frames are shared by construction ([modular NPCs](MODULAR_NPCS.md)).
- Moving loops (walk, run, swim) are sampled in place: the root keeps its idle
  x and y. The removed motion is written as the group's own speed.
- Death keeps its root motion (the body falls back) and ends on the final pose. Since v0.0.71 the body is set on
  the ground under where that motion draws it, as the original moves a dying actor by its root
  ([COMBAT.md](COMBAT.md#where-a-body-comes-to-rest-v0071)). Since v0.0.76 a body on a slope is also turned onto the
  ground under it as it falls (pitch and roll from a plane fitted under its pose; `dbg combat bodytilt off` draws it
  level, as before; [COMBAT.md](COMBAT.md#a-body-on-a-slope-lies-along-it-v0076)).
- A group the skeleton lacks repeats the idle start (the original falls back too).
- Frames are named by group (`walk03`); the face reduction is the idle model's
  (`reference_frames=8`), so the idle frames keep their topology.

### Block and dodge

- **Block** is the original shield group (`shield: block start` to `block stop`,
  1.33 s; X = the `block hit` fraction). OpenMW plays it when a block succeeds
  (CharacterController, hit recoil animations), from `block start`; so does
  AmiWind since v0.0.70-dev6 (it began at `block hit` before), and the next
  attack may start under it. The miss style's block (a failed roll shown as a
  block) starts at `block hit`, so the shield is up at contact.
- **Dodge** is an AmiWind extension: Morrowind has no dodge group (none of the
  142 groups of base_anim is a dodge, evade or parry). `dodgel` and `dodger` are
  3 in-place frames of `walkleft` and `walkright` (about 16 to 22 KB a model);
  the combat code moves the actor sideways through collision. Since
  v0.0.70-dev6 an actor with an animation table shows the side step as the
  original's combat side step: the run to the side in its weapon's stance
  (`runleft1h`, `runright2w`, `runlefthh`; the walk when the table has no run),
  where it showed those plain walk frames with no stance. Inspiration for
  showing misses: see [implementation ideas](IMPLEMENTATION_IDEAS.md) "Combat:
  make dice-roll outcomes visible".

### Footstep sounds

As in the original: footsteps depend on water and boots only (no ground
surface). Barefoot or non-armour boots: `FootBareLeft`/`Right`; armour boots by
weight class against the `iBootsWeight`, `fLightMaxMod` and `fMedMaxMod` game
settings: light, medium or heavy; beast races are barefoot. Standing in water:
`FootWaterLeft`/`Right`; swimming: `Swim Left`/`Right`. NPCs ignore the land,
moan, roar and scream keys (creatures use their sound generator records). The
sound records are read from the master file and converted to 11,025 Hz 8-bit
mono under `sound/aw/fx/`.

### The layout file

Written beside each model as `<model>.anm` (one line):

    NAME:BASE:COUNT:STEP[:X]   a group: first frame, frames, seconds per frame; X = own speed
                               (units/s) for walk, run and swim, hit fraction for attack
    @NAME:OFFSET:EVENT         a footstep (left, right) on a group frame
    ~EVENT:DRY:WADE:SWIM       its sound files (relative to sound/)
    >PATH                      the mover model, worn only while the actor moves
    !TOPIC:HEX16[:KOPV[:KOPV]] a voice line (attack, hit, flee, idle): sound/pool/aHEX16.wav;
                               conditions K h|p|r (speaker health %, player health %,
                               Random100), OP = ! > g < l

Readers skip words they do not know, so the combat layout reader and the kit
reader share the format.

The engine takes a group of at most 255 frames (`AW_ANIM_GROUP_FRAMES`, the
range of its count); a layout with a longer group is refused whole. It was 64
until a creature table sampled faster than 8 frames a second needed longer
groups: the Heart of Lorkhan's table runs at 24 frames a second
(`tools/creature_tables.py` `RATES`), so its death spin keeps its turn, and its
idle and death groups are 102 and 103 frames. The builder lets a creature
table's group run to 255 (`creature_tables.LAYOUT_MAX`, and the payload's frame
check for a skeletal actor); an alias model's group and an NPC table's group
stay within 64. A build bakes every model of `RATES` at its start (the early
check `creature-table-rates`, about 5 seconds for the Heart). Events and
footsteps play on a group's frames 0 to 31 only.

## Engine

`engine/aga/src/aw_anim.c`. The resident spawn function calls builtin #81
`aw_animprep`, which loads the model's layout once per model and precaches its
sounds (spawn time only). A model without a layout keeps the previous frames
(idle 0 to 7; the 21-frame intro actors walk on 13 to 20). Console:
`aw_npc_footsteps 0|1`, `aw_npc_footstep_volume` (default 0.6).

### Choosing a group

In water: swim (swimidle when still); otherwise idle below 1 unit per second,
else walk or run by the nearer own speed (the actors have no run flag), played
at the actor's speed over the group's own speed (clamped 0.25 to 10; the original
caps the played speed at 10 times the group's own, as OpenMW 0.51's character
controller does), so the feet match the ground. Footsteps play when the frame
carrying the event is entered; the medium (dry, wading, swimming) is read at the
actor's feet and chest. The NPC companion test uses it.

The speed is the distance the actor really covered (from v0.0.57): a wandering
resident's walk plays by the length of each step it took, so a step cut short by
a wall or a waypoint plays that much of the cycle, and a fighter's chase and
flight play their run by the distance run over the run group's own speed, not by
the clock. The feet stay planted at any chase speed (`aw_combat_speed`).

### Mover models

A mover is registered at spawn by name only (the server's model list and the
client's, `Mod_FindName`: nothing is loaded). When the companion starts to follow
or a resident starts to fight, `AW_AnimMover` loads it into the Cache and the
actor wears it; when it stops (companion released, fight over, or a dead
fighter's death clip done) the actor goes back to its standing model and the
mover's Cache block is freed at once. Saves name the standing model. Console:
`aw_npc_movers 0|1`.

An outdoor session is one level for the whole island and every room it joins, so
the engine's per-level tables must hold everything met in a long session: the
mover name table holds 64 names (the game has 39 movers; 16 ran out, and every
creature met later glided on its standing idle), and a full layout table (64
models) gives an entry no live actor uses to the next model instead of leaving
it on the default idle frames. `tools/actor_anim_reach.py --id1 <image id1>
--library <build>/actor-library/creature-library.json` checks a build: every
creature whose original animation has walk, run or attack reaches those groups
through its layout or its mover, and the movers fit the name table.

### Combat

The combat layer (`aw_combat.c`) takes a kit model's own groups for its idle,
run, attack, hit, knockdown and death (run falls back to walk, others to idle);
fighters with their own layout string are unchanged. A resident engaged without
a layout of its own wears its mover.

## Voices

The original's voice topics (dialogue type Voice: Hello, Idle, Attack, Hit,
Flee, Thief, Intruder), mapped onto the engine's moments with the rules of
OpenMW 0.51 and the game settings:

| Moment | Topic | Rule (source) |
| --- | --- | --- |
| A fight starts | Attack | always (MechanicsManager::startCombat) |
| Each new swing | Attack | 10 % (`iVoiceAttackOdds`; AiCombat startAttackIfReady) |
| Hit, losing health | Hit | 30 % (`iVoiceHitOdds`; Npc::onHit) |
| Flight starts | Flee | always (AiCombat) |
| Death | Hit | always (Actors::killDeadActors) |
| Standing near the player | Idle | `fVoiceIdleOdds` 10: 0.6 % a second, within 3,000 original units (750 here), in sight, not fighting (Actors::playIdleDialogue) |
| The player comes near | Hello | the greeting already in game |

- **Since v0.0.48-dev2** every NPC whose record is in the [NPC voice table](NPC_VOICE_TABLE.md)
  (`id1/npc-voices.lut`, all NPC records of the game) takes these lines from it, with the original's full filter
  and its run-time conditions as condition records; the per-model lines below are the previous method
  (`aw_npc_voice_lut 0`) and what creatures use.
- An actor already speaking says nothing new (DialogueManager::say); there is
  no global voice cooldown in the original.
- **Which line:** the first line whose conditions hold, in file order (OpenMW
  Filter::search); `aw_npc_voice_pick 1` picks at random among them instead (an
  AmiWind option). The builder keeps, per actor and topic, the lines the static
  filters allow (actor, race, class, faction, sex, disposition 50) and stops at
  the first line without a runtime condition (later ones are never said); at
  most 12. Runtime conditions: the speaker's health percent (Hit lines), the
  player's health percent and the global Random100, which the game's own Main
  script rolls every frame ("Set Random100 to Random, 101"): it is what varies
  the idle, attack and hit lines. Lines needing anything else (rank, the
  player's faction, cell, journal, other functions) are left out, never guessed.
- **Files:** the lines are the converted voice pool's files
  (`sound/pool/aHEX16.wav`, the same naming as the media stage); the reference
  closure already keeps every line an included actor can say, so they are in
  the build's referenced voice set. A line left out of a build is silent.
  Played through Quake's client sound system on the voice channel (2) at the
  actor, loaded into the Cache when first said. Console: `aw_npc_voices 0|1`.
- **Cost:** Balmora's dark elf men: 12 attack, 12 hit, 5 flee and 9 idle lines
  (about 2 s each, 22 KB as 11 kHz 8-bit); the layout adds about 1 KB of text per
  model; the engine keeps 672 bytes of line table per model in use.
- Creatures: their moan, roar and scream play only from their own animations'
  sound keys and sound generator records. Since v0.0.58 (CREATURE-ANIM-SOUND-54,
  in source, not yet heard in a build) the creature builders write each group's
  `soundgen` keys into the layout (`@attack:2:roar`, `@idle:5:moan`, `@run:1:left`;
  creature_pose.py and creature_tables.py) and the engine plays them from the
  creature's row of the [voice table](NPC_VOICE_TABLE.md): steps on the feet
  channel at the footstep volume (swim left and right in deep water), moan, roar
  and scream on the voice channel, land on the body. They play while a creature
  walks or wanders, in its fights (the combat layer's groups) and in forced groups
  (`dbg animkit`). `aw_npc_footsteps 0` silences the steps only.
- The player's own footsteps (v0.0.58, PLAYER-FOOTSTEPS-NONE-58): off by default,
  `dbg footsteps on` or Options > Audio > Your footsteps, saved. The same rule as
  the NPCs' (the boots' armour class, water, swimming), one step every
  `aw_player_footstep_stride` units walked (26 by default: an AmiWind
  approximation, the original plays them from the player's walk and run keys),
  at `aw_player_footstep_volume` (0.6), heard as the player's own sound (no
  distance falloff).
- **One channel for every actor's steps** (since v0.0.70,
  STEP-CUTS-BODY-CHANNEL-SOUNDS-70 in the [register](BUGS.md)):
  the player's, the NPCs' and the creatures' steps play on the feet channel (7),
  which no other sound uses. On the body channel (4) the mixer's rule that a sound
  replaces the one of the same actor and channel let a step cut a load door's
  opening or closing sound (the first step after an arrival came about 0.9 s into
  a closing sound of 1.4 to 2.2 s), a landing, the drowning and the water sounds,
  and let them cut a step. A step still replaces only the same actor's step
  before it, so one actor never sounds two steps at once.
- **What the player's steps cost** (measured in a host test of the engine code,
  `tests/aga_footsteps_test.c`, on the v0.0.70-dev4 image's own sound table): on
  the ground the water is looked at (two point tests of the map) only in the frame
  a step is due, nothing in the frames between and nothing while standing; in the
  air every frame, as only a swimmer steps there. A step is one short 8-bit mono
  sample at 11,025 Hz on one of the eight dynamic channels: bare feet 5,007 and
  5,627 bytes (0.45 and 0.51 s), light boots 3,279 and 1,957, medium 3,670 and
  4,091, heavy 5,741 and 6,943, water and swimming 10,592 and 11,584, each loaded
  once into the sound cache. Walking at 29 units a second the player steps about
  once every 0.9 s, so a step sounds about half the time he walks. Mixing it costs
  what any sound on a channel costs: at the 70 ns a channel sample the area sounds
  measured in FS-UAE (15.6 ms for 223,821 channel samples in 1,351 frames) about
  0.35 ms a bare-foot step (5,000 samples), 0.8 ms a second of step sound, which is
  12 microseconds a frame at that session's 15.6 ms frames and 39 at 20 frames a
  second, and nothing while no step sounds. Not yet measured as frame time in the
  emulator.

## Memory

A frame costs 28 bytes plus 4 bytes per vertex; converted actors share no
vertices (three per face), so a frame is 5.4 to 7.3 KB. On Balmora's 15
exterior residents: `react` adds 45 KB per actor, `move` 125 KB, `full` 257 KB
(2.2 times the idle models). See [NPC-ANIM-MEMORY-33](bugs/NPC-ANIM-MEMORY-33.md).

Actor models live in Quake's Cache, not in the CHIM zone: the zone and the
Hunk are unchanged. Measured in FS-UAE (MiniWind, CHIM Balmora, `aw_heap_audit`):

| Build | Hunk low used | Zone largest free | Cache after load | Cache peak at load |
| --- | --- | --- | --- | --- |
| idle only | 9,428,752 | 29,792 | 1,997,344 | 3,274,048 |
| react + full | 9,428,752 | 29,760 | 2,012,368 | 3,574,512 |

Standing models (react, 17 frames) cost 4.00 MB on disk for the 15 actors instead
of 3.21 MB, the movers another 6.97 MB on disk (never all in memory); a worn mover is one more Cache block (the Hlaalu guard's: 522,292
bytes), freed when the actor stops (Cache measured 2,001,536 while following,
1,477,936 after the release). The CHIM frame-map heap gate reports the actors'
Cache demand per map (`actor_cache`: standing models plus two movers against the
Hunk gap); an overflow evicts least recently used models, so it is recorded, not
fatal.

The 32 MB actor budget (ALIAS-BUDGET-32MB-48) changes 161 of the 2,184 actor bakes
(140 room residents in 132 rooms, 21 library appearances): their standing models grow
by 12.6 KB on average (largest +89.6 KB; 2.2 MB in all), their movers by 3.8 MB in
all, the largest mover 720,032 bytes. Two movers at once (`MOVERS_AT_ONCE`) are at
most 1.44 MB of the Cache: within the 2 MiB Hunk gap the 16 MB baseline keeps
(`chim_reserve_kib`, older models evicted for them), about a third of what the 13 MiB
heap leaves at 32 MB.

## Visibility

No new entities: an animated actor is the same single entity, linked to the
leaves it touches and culled whole by the PVS and frustum as before. Frame
changes cost nothing in the visibility pass; the frame bounds grow with poses
that reach further (death lying down).

## Since this page was written

The sections above describe the baked kit (v0.0.33 to v0.0.58). Later versions moved most of the former gaps:

- Every humanoid, resident and player, moves by one shared skeleton and one shared action table
  ([ANIMKIT.md](ANIMKIT.md), [MODULAR_NPCS.md](MODULAR_NPCS.md)), with the walk and run groups in every direction, the
  weapon stances and the swim groups; residents walk their own paths by their records' packages (v0.0.57).
- The player's third-person body plays the stance of the drawn weapon (one-handed, two-handed close and wide, the swings,
  the draw and putting away) and swims in its own clothes, and the first-person arms have bow, crossbow and thrown
  stances ([THIRD_PERSON.md](THIRD_PERSON.md), [FIRST_PERSON_HANDS.md](FIRST_PERSON_HANDS.md); v0.0.61).
- A creature that starts a fight while walking its route keeps its walking model's frames and fights with its own run
  and attack poses; before v0.0.61-dev3 it was handed its standing model (16 frames instead of 38) and asked for frames
  it did not have ([CREATURE-COMBAT-FRAMES-MISSING-61](bugs/CREATURE-COMBAT-FRAMES-MISSING-61.md)).
- The Thief voice line is said by the witnesses of a theft (v0.0.61-dev3, [COMBAT.md](COMBAT.md)).

## Not done yet

- The casting gesture of the first-person hands and of the assembled body ([MAGIC_EFFECTS.md](MAGIC_EFFECTS.md)).
- The punch transitions and the torch pose on the assembled body ([THIRD_PERSON.md](THIRD_PERSON.md)).
- The Intruder voice (there is no trespass detection yet).
- Women on their own skeleton in the baked kit ([NPC-FEMALE-SKELETON-33](bugs/NPC-FEMALE-SKELETON-33.md)).
- Creatures' sound generators from their animations are written in source and not yet heard in a build.

## Tests

`tests/test_npc_anim.py` (profiles, sampling on a synthetic skeleton, in-place
root, female layer, events, layout, footstep classes, named frames, builtin and
wiring contracts, mover models and the byte budget, block and dodge, voice line
selection, the actors' Cache figure) and `tests/aga_anim_test.c` (layout parsing,
group by speed, rate, stepping, events, mover token, voice picks).
`tests/test_footsteps.py` with `tests/aga_footsteps_test.c`: the engine's own
footstep code and mixer channels on the builder's sound table (and on a build's
own tables when `AMIWIND_FOOTSTEPS_ID1` names its image id1 folder): the player's
steps off by default and saved, every stride walked when switched on, left and
right in turn, bare feet, wading and swimming, none in the air or standing still,
the water looked at only when a step is due; the NPCs' steps on by default; every
actor's steps on the one feet channel, and a load door's closing sound and a
landing still playing through the next step.
