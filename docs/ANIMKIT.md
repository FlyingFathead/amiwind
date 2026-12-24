# Animation kit

_Last updated with AmiWind v0.0.76-dev2 (23 December 2026)._

<!-- contents start -->
## Contents

- [The build switch](#the-build-switch)
- [Skeletal actors: the layout from the table](#skeletal-actors-the-layout-from-the-table)
  - [An NPC's own animation file](#an-npcs-own-animation-file)
- [Console: dbg animkit](#console-dbg-animkit)
  - [The animation stage (MiniWind)](#the-animation-stage-miniwind)
- [Morrowind's groups: wired and not wired yet](#morrowinds-groups-wired-and-not-wired-yet)
- [Every group hooked up](#every-group-hooked-up)
  - [The wander idles](#the-wander-idles)
  - [Sneaking by a script](#sneaking-by-a-script)
  - [An NPC's spell stance](#an-npcs-spell-stance)
  - [Why an NPC never jumps](#why-an-npc-never-jumps)
- [Every mode of the original](#every-mode-of-the-original)
  - [The first report](#the-first-report)
  - [The report after the groups were hooked up](#the-report-after-the-groups-were-hooked-up)
- [Walk or run: the rules and their sources](#walk-or-run-the-rules-and-their-sources)
- [Actor animation coverage table](#actor-animation-coverage-table)
  - [Placed actor census](#placed-actor-census)
- [MiniWind sandbox](#miniwind-sandbox)
- [Known limits](#known-limits)

<!-- contents end -->

The animation kit maps Morrowind's own animation groups (the text keys of the skeleton files, such as
`walkforward: loop start`) onto the engine's actor models. The builder samples the groups an actor needs
into its model and writes a layout beside it; the engine plays walk, run or swim by the actor's real speed,
at a playback rate matched to that speed, and plays hit, knockdown, death, attack and block when they
happen. How the frames are baked: [ANIMATION.md](ANIMATION.md).

## The build switch

| Switch | Default | Meaning |
| --- | --- | --- |
| `--anim-kit on` | on | Residents get the `react+full` kit: a standing model with idle, hit and death, and a full model (walk, run, swim, knockdown, attack) worn only while the actor moves. |
| `--anim-kit off` | | The previous method: 8 idle frames per resident (`--npc-anim idle`). |
| `--npc-anim PROFILE` | from `--anim-kit` | Picks a profile directly (`idle`, `react`, `move`, `full`, `react+full`) and wins over `--anim-kit`. |
| `--npc-anim-type 2` | 2 | Skeletal actors (from v0.0.52): every humanoid resident and actor-library model is one rest frame on the shared animation table of its skeleton, and its layout names the table's frames. No mover models, no baked frames. |
| `--npc-anim-type 1` | | The baked kit as before: each actor's groups baked into its own vertex frames, a standing model and a mover. Only for a build compiled with it on purpose (an A/B test build). |

In the engine the kit can also be switched at run time (`aw_animkit 0` or `dbg animkit off`): movers then
play their idle frames, as before. Both methods stay selectable.

## Skeletal actors: the layout from the table

With `--npc-anim-type 2` (the default) the kit's game logic is unchanged: the engine reads the same layout
beside each model (`NAME:BASE:COUNT:STEP[:X]`, events, sounds, voice lines) and plays it the same way. Only
the numbers come from somewhere else: a skeletal model's frames are the frames of its shared animation table
([MODULAR_NPCS.md](MODULAR_NPCS.md#getting-npc-movement-right)), so the builder looks each kit group's start
and stop keys up among the table's text keys (`tools/npc_anim.py` `table_groups`):

| Kit group | Table group and keys |
| --- | --- |
| `idle` | `idle`: start to stop |
| `walk`, `run` | `walkforward`, `runforward`: loop start to loop stop |
| `swim`, `swimidle` | `swimwalkforward` loop, `idleswim` |
| `hit`, `knock`, `death` | `hit1`, `knockdown`, `death1` |
| `attack` | `handtohand` (or the weapon stance's set, `weapontwowide` for spears): chop start to chop large follow stop |
| `block` | `shield`: block start to block stop (the enhanced combat's shield block) |
| `dodgel`, `dodger` | the `walkleft` / `walkright` loops (the enhanced combat's dodge; the table also names them `dodgel` and `dodger`) |

Loops and one-shot groups end before the stop key's frame (it is the start's pose again), held groups (death,
jump) end on it, as the baked kit samples them. Each group plays at its own frame time in the table (about 8
frames a second); the own speed of walk and run (so feet do not slide) and the attack's hit fraction are the
baked kit's, from the same skeleton; footsteps are the table's `soundgen` keys inside the group. A group the
table lacks stands on the idle's first frame, as OpenMW falls back to idle. Every actor plays every group of
the profile (`react+full`: idle, walk, run, swim, hit, knockdown, death, attack, block and both dodges), so the
region NPCs move and fight like the town NPCs.

The tables, each written once into the image: `progs/humanoid.awsk` (every humanoid, and a female human's own
groups under `f:`: her walk and two idles from `base_anim_female.nif`, which OpenMW stacks over `base_anim.nif`;
her model names the view `progs/humanoid.awsk|f`, one loaded table for both), `progs/humanoid_kna.awsk`
(Argonians and Khajiit, their own walk and
tail; a beast female plays it alone, as the baked kit does). An actor that starts dead keeps its one death pose
as a one-frame model.

### An NPC's own animation file

An NPC record can name an animation file of its own (its model field). The base game has one,
`anim_dancingGirl.nif`, named by the three dancers of Desele's House of Earthly Delights in Suran and by Yakov
of the Suran slave market. Its only group is `idle9`: the dance. As OpenMW does, its groups play over the common
and female ones. The builder appends the file's groups to `progs/humanoid.awsk` under `d:` (`d:idle9`, about
115 frames), built from your own game data like the rest of the table, and the NPC's model names the view
`progs/humanoid.awsk|d`, or `progs/humanoid.awsk|d|f` for a woman: her own file's groups first, then the female
ones, then the common ones. The original picks a standing NPC's idle by the eight idle chances of its wander
package, and so does the game (below, "The wander idles"). The dancers' `idle9` chance is 80 against 20 or less, so
the dance is most of what they play; between two idles, and with the packages off, they loop the dance (the
entity's `aw_idle_base` and `aw_idle_count`). Yakov's is 5 against 40, so he dances only now and then.
`dbg animkit play idle9` (or `d:idle9` on any humanoid) plays the dance. The files the table appends are listed
in `tools/skeletal_actor.py` (`OWN_ANIMATIONS`). An NPC naming a file that is not listed plays the common table. The carried weapon and shield hang on the table's weapon and shield bones (the item tag
`AWTS1` beside the model: the item models, the two bone indices and the actor's scale).

A baked actor whose layout names a skeletal mover (the opening's people wear an actor-library model to walk and
fight) has the mover's item tag read when it spawns with the tag's own frame count: the mover is registered by name
then and loads only when it is worn, and its frames are checked against the tag at that moment (in earlier versions
the tag was read against the unloaded mover's count and refused, so those actors fought with nothing in their hands).
`dbg animkit pick` also lists the level's item tag tables (how many are in use of the level's 64, how many were read
with the tag's own count, how many were given on from a model nobody used any more), how many actors hold the weapon
and shield their own record has equipped and how many those of their model's tag, how many item model names are in
use, and the table of the NPC under the crosshair (see [the actor records](ACTOR_RECORDS.md#held-weapons)).

The engine keeps one item tag table per armed actor model, 64 at a time. A session on the joined world never changes
level, so once 64 different armed models have been met the table is full. A full table gives the entry of a model that
no actor on the map stands on, wears, may wear as its walking and fighting model, or carries a light for, to the next
armed model that arrives; in earlier versions it took no new model, and every armed actor met after the 64th drew no
weapon, shield or torch until the next load. Only when all 64 are in use by actors on the map at once does a new model
go without its items; the console says so once. The game data names 354 armed actor models. The cost is one pass over
the map's entities when an armed model arrives at a full table, once for all the actors that arrive in the same
moment, and no memory.

## Console: dbg animkit

Open the console (F10) and type:

| Command | What it does |
| --- | --- |
| `dbg animkit` | Status: on or off, playback speed, a forced group. |
| `dbg animkit on` / `dbg animkit off` | Walk, run and swim by speed, or idle frames only. Kept in the configuration. |
| `dbg animkit list` | The groups of the NPC under the crosshair with their frame counts, then Morrowind's whole group table: which rows are wired to an engine group, and which are present in the data but not wired yet. Without a target it shows the table. |
| `dbg animkit groups` | The groups of the skeletal NPC under the crosshair's shared table: number, name and table frames. |
| `dbg animkit play <group>` | Plays a group on the NPC under the crosshair until `dbg animkit stop`. A skeletal NPC plays any group of its table by its Morrowind name (`sneakforward`, `weapontwohand`, `spellcast`, `idle7` ...), from its first to its last table frame, looped. Engine names (`idle`, `walk`, `run`, `swim`, `hit`, `knock`, `death`, `attack`, `block`) and their wired rows (`runforward`, `death1` ...) work on every NPC; on a baked NPC a row that is not wired yet says so. |
| `dbg animkit stage [1..8]` | The animation stage: lines up to 8 skeletal NPCs of the map (default 8) in a row in front of you, nearest first: a guard with his carried torch, an Argonian or Khajiit (the beast table), a woman (the female table), an armed NPC (weapon and shield shown), a man of the common table, then the nearest others. Each stands still with its items shown until `dbg animkit stop` puts it back. |
| `dbg animkit cycle` / `cycle all` | The full animation cycle: every group of the table one after another, each once, its name, frame count and time into the cycle on the console (`124/141 weapononehand (41 frames) at 300.2 s`). `cycle` plays it on the NPC under the crosshair; `cycle all` on the whole stage, every NPC playing the same group by name from its own table (a group its table lacks stands on its idle). Ends with the time it took. |
| `dbg animkit stop` | Ends every forced group and the stage. |
| `dbg animkit speed <x>` | Scales every kit playback rate (0.1 to 4; 1 = matched to the real speed). Not saved. |

Examples: `dbg animkit play run`, `dbg animkit play death1`, `dbg animkit play crossbow`, `dbg animkit speed 0.5`,
`dbg guardtorch on`, `dbg animkit stage`, `dbg animkit cycle all`.

### The animation stage (MiniWind)

```sh
python3 tools/build.py --miniwind-anim-stage --data-files "<Data Files>"
```

builds Balmora's exterior with skeletal NPCs (the default `--npc-anim-type 2`) and boots into the stage: the
guard torches forced on (`dbg guardtorch on`), the cast lined up (`dbg animkit stage`) and the full cycle running
(`dbg animkit cycle all`). Nothing is baked: every frame shown is posed from the shared tables at run time. Built
with `--npc-anim-type 1` the same stage has no skeletal NPCs and says so (the baked kit's A/B is
`--miniwind-animkit`).

## Morrowind's groups: wired and not wired yet

A player-body candidate adds `jump` takeoff/held-air and landing sections, plus
bare-hand `idlehh`, `walkforwardhh`, `runforwardhh` and `jumphh`. It
is separate from the NPC profiles below: compilation, body bakes, model-budget
gates and native comparison remain pending. Bare-hand equip/lower now has source
wiring through offline movement/arm grids and the authoritative QuakeC clock;
its appearance and cost remain unverified. Punch overlays, other weapon variants
and torch-holding poses remain open. See [player-body coverage](THIRD_PERSON.md#the-players-body)
and [PLAYER-JUMP-THIRDPERSON-38](bugs/PLAYER-JUMP-THIRDPERSON-38.md).

Wired (Morrowind group -> engine group): `idle` -> idle, `walkforward` -> walk, `runforward` -> run,
`swimwalkforward` -> swim, `idleswim` -> swimidle, `hit1` -> hit, `knockdown` -> knock, `death1` -> death, `handtohand` -> attack,
`shield` -> block. The sidesteps `dodgel` / `dodger` are an AmiWind extension sampled from `walkleft` /
`walkright` (Morrowind has no dodge group).

The table above is the kit's own (the engine groups the game logic drives). On a skeletal actor (the default) every
other group of the table is played as well, by the actor's state: see the next section. `dbg animkit list` prints
the kit's table; the engine table is `engine/aga/src/aw_animkit_rules.c`.

## Every group hooked up

From v0.0.54 every group of the humanoid tables is played by the game, not only by name from the console. The
drivers (combat, the companion, the residents' idle, the walk) still move an actor through the kit's groups; just
before the server sends the frames, a skeletal actor's frame is moved into the group the original game (as OpenMW
plays it) shows in the same state, and given back after the send, so no driver sees a changed frame. A one-shot or a
gait keeps the driver's progress through its group (its timing, the attack's hit, the feet's speed); a standing
group plays on its own clock. `dbg animkit pick off` is the previous method: the kit's groups only (not saved).

| State | Groups | Rule (OpenMW 0.51, read, not copied) |
| --- | --- | --- |
| Moving | `walk`/`run`/`sneak`/`swimwalk`/`swimrun` + `forward`/`back`/`left`/`right` by the motion against the facing; with a weapon drawn the stance's own set (`walkforward1h`, `runleft2c`, `sneakbackhh`, ...) | `mwmechanics/character.cpp` `refreshMovementAnims`; a missing stance group falls back to the long blade's (`1s`, `1b`, `bow`, `1t` to `1h`, `2b` to `2c`), a missing swim group to its land group, a missing run to walk |
| Turning on the spot | `turnleft`/`turnright` (+ stance), `swimturnleft`/`-right`, `spellturnleft`/`-right` | `refreshMovementAnims` (not while sneaking) |
| Standing | `idle`, `idlehh`, `idle1h`, `idle2c`, `idle2w`, `idlespell`, `idlecrossbow`; `idlesneak`, `idleswim`; the wander idles `idle2` to `idle9` by the package's chances; `idlestorm` on the torso and the right arm facing into an ash storm, a blight storm or a blizzard (a layer over the rest, each character on its own clock: up, held, down; since v0.0.70 every person and the player's body) | `refreshIdleAnims`, `aiwander.cpp` `getRandomIdle`, `updateIdleStormState` |
| Hit | `hit1` to `hit5` at random, `knockdown`, `knockout` (round its loop while out; once the fatigue is back it plays on to its stop key, the get-up, and the fighter stays down until then, since v0.0.70-dev6), `swimknockdown`, `swimknockout`, `shield` (block) | `refreshHitRecoilAnims` |
| Death | `death1` to `death5` at random, `deathknockdown`, `deathknockout`, `swimdeath`, `swimdeathknockdown`, `swimdeathknockout` | `playRandomDeath` |
| Attack | the weapon's group (`handtohand`, `weapononehand`, `weapontwohand`, `weapontwowide`, `bowandarrow`, `crossbow`, `throwweapon`) from `chop`/`slash`/`thrust` (or `shoot`) `start` to its follow; since v0.0.70-dev6 a melee swing by its strength in three sections: the wind-up to the strength's point between `min attack` and `max attack`, the release from `max attack` (a weaker blow skipping more of its way to `min hit`) to `hit`, and the `small`, `medium` or `large` follow-through (`dbg animkit pick` prints them) | `updateWeaponState`, `getWeaponAnimation`, `aicombat.cpp` `updateAttack` |
| Drawing, putting away | the same group's `equip start` to `equip stop` when a fight starts, `unequip` when it ends | `updateWeaponState` |
| Casting | `spellcast` from `self`/`touch`/`target start` to its `stop` (the beast file keeps these keys in its second `spellcast` place) | `updateWeaponState` |
| Others | `jump` + stance, `pickprobe`, the `inventory` poses, `torch` (the left arm while a light is carried) | `refreshJumpAnims`, `characterpreview.cpp` |

The stance is the actor's own weapon (its record's weapon type), drawn while it fights; the swing (chop, slash,
thrust) is the one combat chose. A woman's own groups and an NPC's own animation file (the Suran dancers) answer the
plain names first, as before.

What the picks keep for an actor (its stance, whether it fights, a draw under way) belongs to that actor alone, as the
original keeps one animation state per actor. Every new map, the same map loaded again included, starts them afresh,
and so does every actor's spawn into a place another actor had. Before, the combat playground's second fighter on
the same pit could keep the first one's stance: a skeleton champion with an axe and a shield, coming after a skeleton
with a warhammer, held its weapons in the warhammer's two-handed grip (the shield over its striking hands, the axe
hidden behind it) and swung the two-handed chop. `dbg animkit pick` counts both kinds of fresh start.

The engine keeps this state in a table of 96 actors (about 300 bytes each; 48 up to v0.0.71-dev6), and an actor
driven in the last two sends keeps its place there. When the table is full, a newly seen resident is shown on the
kit's own groups until a place frees, and a fighter (or a person turned into a werewolf) takes the place of the
resident seen longest ago: the draw and the swing are part of the fight, a resident's pick is only its look. Before
v0.0.71-dev7 a full table gave the place seen longest ago to each new actor, whatever its age; every actor of one send
is seen at the same moment, so with more actors in a send than the table held, the last ones of every send started
afresh in every send. From v0.0.71-dev2 Seyda Neen held more than 48 of them (its empty levelled creature points roll
again), and the opening journey's summoned guard, the last one, started its weapon draw again in every send; a fight
starts no swing under a draw, so it never struck. A draw that is no longer shown (the actor not driven in the last two
sends) no longer holds the fight either. `dbg animkit pick` shows the table: how many places are in use, the actors
driven and left past it in this send, the most in one send, and how often a fighter took a resident's place.

### The wander idles

A resident with a Wander package plays `idle2` to `idle9` by its record's eight idle chances, as OpenMW's
`aiwander.cpp` picks them: when it stands and its idle has ended, every idle rolls 0 to 100 and the highest roll at or
under its chance wins, all of it only with the chance `fIdleChanceMultiplier` (0.75); the winner plays once, and when
it is over the next is rolled. A woman's own `idle4` and `idle5` and a dancer's `idle9` play before the common ones.
An idle the actor's table lacks is never tried again (OpenMW's bad idles). The builder stores the roll's exact
distribution per set of chances ([NPC_PATHFINDING.md](NPC_PATHFINDING.md)), so the engine draws one number.

Since v0.0.76 an NPC a script turned into a werewolf plays the werewolf's own `idle2` to `idle9`, on the table its
body is drawn with, and its idle ends when that group is over (before, its package stepped its own body's idle frames
and the werewolf it is drawn as stood on its first idle, ACTOR-ANIM-GROUPS-NEVER-PLAYED-76). `dbg animkit pick`
counts those idles, and `chim actors ambient` counts them with the choices made again while a just-turned NPC had
not yet been drawn as the werewolf.

### Sneaking by a script

Since v0.0.76 an NPC a script's `ForceSneak` holds sneaking plays the sneak gaits and `idlesneak` by its motion and
the weapon it has drawn (`sneakforward`, `sneakleft1h`, `sneakback2c` ...; no turning on the spot while it sneaks), as
OpenMW's character rules play an actor whose sneak stance is on, never in water. Its walk is the sneak's, the walk
times `fSneakSpeedMultiplier` (0.75), as the original's walk speed takes it; a creature's walk keeps its speed, as in
the original. `ClearForceSneak` ends it, and the flag is kept in saved games. Four scripts of the masters call it, the
lookout's on Fargoth for his night walk to his hiding place among them. Before, the flag counted only for the
detection rules and the actor walked upright. `dbg animkit pick` shows the sneak of the NPC under the crosshair and whether a script's `ForceSneak` holds it.

### An NPC's spell stance

Since v0.0.76 an NPC or creature whose next action in a fight is a spell or a magic item readies the spell first, as
OpenMW's fight readies it (the spell's draw state): it puts its weapon away (its group's put-away), raises its hands
(`spellcast` equip), stands in `idlespell`, turns on the spot with `spellturnleft` and `spellturnright`, and walks or
runs with `idlespell` on its upper body over the gait of its legs. It casts only once the spell is up, by the first
effect's range (`spellcast` self, touch or target), and when its next action is a blow or a shot it lowers the spell
(`spellcast` unequip) and draws its weapon again before it strikes. The weapon leaves its hand at its put-away's
detach key and comes back at the draw's attach key; the shield stays on its arm. A werewolf never readies a spell.
Before, an NPC cast from its weapon's stance with the weapon in its hand, and nothing readied, held or lowered the
spell. `dbg combat` counts the weapons put away for the stance and the reactions held while a stance comes round.

The same upper-body rule now holds for every stance of an NPC whose gait serves the legs only (the crossbow's
one-handed gait too): its standing group stays on the torso and arms while it moves, as the player's body has done
since v0.0.71.

### Why an NPC never jumps

The jump groups of a person's table (`jump`, `jumphh`, `jump1h`, `jump2c`, `jump2w`) stay unplayed by NPCs on
purpose. No actor of the original jumps by its own behaviour: at an obstacle its walk side-steps or opens a door, its
fight never jumps, and an NPC jumps only while a script's `ForceJump` or `ForceMoveJump` holds it (read in OpenMW
0.53, `obstacle.cpp`, `aicombat.cpp`, `character.cpp`). No script of Morrowind, Tribunal or Bloodmoon uses either
of the two, so in the game as shipped no NPC jumps, and AmiWind does the same. The script host keeps `ForceJump` and
`ForceMoveJump` for the player only; an NPC's jump under them is left for a script that asks for it. The player's
body plays the jump groups.

Some groups wait for a caller from other work: an NPC jumps only under a script (above),
and the inventory poses are the player's (`pickprobe` too, which the player plays since v0.0.73). Their entry points are in the engine
(`engine/aga/src/aw_animpick.h`) and the console reaches them now:

| Command | What it does |
| --- | --- |
| `dbg animkit pick` | On or off, frames placed, the picks started afresh (new maps, spawns into an edict that had picks), the table of picks (in use, driven and left past it in this send, the most in one send, a resident's place given to a fighter), and the group and rule of the NPC under the crosshair. |
| `dbg animkit pick on` / `off` | Every group by state, or the kit's groups only (not saved). |
| `dbg animkit pick cast self` / `touch` / `target` | The NPC under the crosshair casts. |
| `dbg animkit pick sneak on` / `off` | It sneaks (the sneak gaits and `idlesneak`). |
| `dbg animkit pick idle C2 C3 C4 C5 C6 C7 C8 C9` | Its wander idle chances (0 to 100 each), for an actor the console tries them on (a resident's own package plays its record's). |
| `dbg animkit modes` / `modes all` / `modes player` / `modes 1p` / `modes play` | Every animation mode of the original checked against the target's table, the player's third-person body or the first-person hands (v0.0.76; [below](#every-mode-of-the-original)). |
| (creatures) | A creature on its own table attacks with one of its own `attack1`..`attackN` (`swimattackN` in water), start to stop, as the original picks a creature's attack; hits and deaths take a random `hitN` / `deathN` of its table (v0.0.57). Since v0.0.70-dev6 the fight rolls which of the groups its table has it plays, the group's number gives the blow's type and damage (`attack1` chop, `attack2` slash, `attack3` thrust), and the swing is timed by that group, its blow at the group's `hit` key or its start, as in the original (before, the picture's group and the damage were rolled apart, and every attack took the first one's time). |
| `dbg animkit tables` | The animation tables' bytes: index blocks, frames held against frames on disk (v0.0.57). |
| `dbg animkit tables paged` / `whole` | Frames read when posed (the default) or the whole file in one block, for the next table loaded. |

The coverage: `python3 tools/anim_coverage.py <build>/.../progs/humanoid.awsk <build>/.../progs/humanoid_kna.awsk
--markdown coverage.md` lists every group of a build's tables: in which table, hooked by what, and the caller still
to come; a group nothing plays is reported as never played (`--check` fails on it). The gate test
(`tests/test_anim_coverage.py`) proves every group reachable through the rules.

The player audit (v0.0.66): `python3 tools/anim_coverage.py --player groups.json [--json out.json] [--check]` takes
the group lists of the original player files (read from your own game data: base_anim.nif, base_anim_female.nif,
base_animkna.nif and their first-person files) and lists, per file, any group missing from the engine catalogue
(`--check` fails on it) and the groups the player body does not play yet, with what is missing for them
(`PLAYER-ANIM-GROUPS-NOT-PLAYED-66`). Since v0.0.66 the player plays the spell stance and the cast by range
(`idlespell`, `spellcast`) in third person and on the first-person arms. Also since v0.0.66 the assembled player body
in third person plays, by OpenMW 0.51's character rules: the sneak idle and gaits while sneaking (the sneak key or a
script's ForceSneak), turning on the spot while standing and not sneaking (`turnleft`, `turnright`, the stance's own
and `spellturn*`, held 0.05 s after the last turn), the hit recovery `hit1`..`hit5` at random after a blow that did
damage and did not knock the player down (`swimhit` in water), `knockdown` held until the player gets up and
`knockout` looping from its loop key while out, over any stance. Since v0.0.73 a readied lockpick or probe plays
`pickprobe` (its draw, its use and its put-away; standing and moving with it the one-handed set), in third person and on
the first-person arms (PICKPROBE-HELD-MODEL-70, [THIRD_PERSON.md](THIRD_PERSON.md)). Left: the inventory picture's
poses, turning in water. Cost: one group lookup by name when the state changes, as for the stance.
Since v0.0.69 the sneak gaits play at the player's speed over the sneak animation's own speed, as OpenMW plays a
movement group at the speed over that group's own velocity (the original's third-person sneak gait covers 33.5452
original units a second, OpenMW 0.53 `character.cpp`, 8.39 AmiWind units); before, they played at the walk's rate,
about 4.6 times too slowly at a sneak's pace, so the crouched body seemed to glide. `dbg camera` prints the rate
("Stance rate") and the sneak state. The body's speed is the player's own velocity: before v0.0.69 it was the copy the
server sends to the screen side in steps of 16 units, which made every gait a tenth to a fifth too slow (a sneak at
40.7 units a second read as 32).

Since v0.0.71-dev1 every state of the assembled player body goes through the same choice (PLAYER-READY-MOVEMENT-39): with
nothing drawn, with the fists up, with every weapon and the spell stance, walking, running, sneaking, turning, standing,
jumping and swimming, each in its own direction (`walkback`, `runlefthh`, `swimwalkright` ...; before, nothing drawn,
the ready fists and swimming played the forward group for every direction). A moving group plays its lead-in once and
then goes round its `loop start` .. `loop stop` keys on a clock of its own, which a hit, a swing or a draw played over
it does not set back (the group choice's `AW_PickLoopStep`); a hit's recovery plays once. The spell stance and the
crossbow move on the plain or one-handed group with their standing group on the upper body (the original's lower-body
fallback), and a draw, swing or put-away over a gait, a jump or a sneak plays on the upper body only. The table per
stance and weapon: [THIRD_PERSON.md](THIRD_PERSON.md#every-stance-one-mapping-v0071). The non-player actors are
unchanged, but for a turn on the spot, which now also plays its lead-in once and then its loop keys.

## Every mode of the original

Since v0.0.76 every animation mode a character has in the original is checked, in play and on a build's tables
(ANIM-ALL-CHARACTERS-57). A mode is a group, or a section inside one: each attack (chop, slash, thrust; a shot), each
cast by its range, each draw and put-away. The list is `config/anim-modes.json`: the 139 groups of the original's
humanoid file (base_anim.nif) as 165 modes, 129 of them in its first-person file (base_anim.1st.nif), and the 61
states the original plays a creature in; each with its family, the state that plays it, the original files that have
its group, and for the first person the hands' pose for it. It is the engine's own list (`AW_PickModes`,
`aw_animpick_rules.inc`, built from the same rules as the group choice above): the gate test
`tests/test_anim_modes.py` holds the two equal row for row, and its C part (`tests/aga_animmodes_test.c`) proves every
mode's state plays its own group on a full table and the fallbacks on a beast's, a creature's and a table without a
section's key.

| Command | What it does |
|---|---|
| `dbg animkit modes` | Every mode of the original against the table of the actor under the crosshair (with none, the player's third-person body), each by the group the game plays for its state: present; falls back to another group (a run that becomes the walk, a beast's fourth death that becomes one of its three); its group without the section's key; or missing. One line for each mode that is not present, then the counts by family and `Animation modes: N present, N fall back, N without the key, N missing, of N.` A creature that is not two-legged is checked against a creature's states and its own groups only, as the game looks them up. |
| `dbg animkit modes all` | The same, with every mode on its own line. |
| `dbg animkit modes player` | The player's third-person body, whatever is under the crosshair. |
| `dbg animkit modes 1p` | The first-person hands: each mode of the original's first-person file, with the hands' stance and pose for it (idle, draw, lower, the swing) or "no first-person pose". |
| `dbg animkit modes play` | The check, then every group of the target's table in turn, as `dbg animkit cycle`. |

Cost: only while typed: nothing a frame, nothing allocated, no command or setting of its own (a word of
`dbg animkit`; [DEBUG_COST.md](performance/DEBUG_COST.md)).

The build side: `python3 tools/anim_modes.py report <run folder> --data <game data> --markdown modes.md [--json
modes.json] [--check]` checks every table of a build's run folder against the list, per kind of character: an NPC, an
Argonian or Khajiit, a woman's and the dancers' own groups, the player in third and in first person, the werewolf in
both, and every creature model of the three masters. For each it lists the modes its original has, those its table
holds, those the game does not play yet (the callers still to come, from `tools/anim_coverage.py` above), and the gap
list; for a creature also the groups of its original files that no state of the original plays. `--check` fails when
a mode the original has is missing from its table (its group, or the section's key). `python3 tools/anim_modes.py original --data <game data>` checks the
list's source groups against the game data (names only are read). The playtest macro
`mechanics/animation/anim_modes_check` runs the check on the player in both views, on NPCs and on creatures at known
places.

### The first report

On the v0.0.76-dev2 build:

- An NPC, an Argonian or Khajiit, a woman's and the dancers' own groups, the player in third person and the werewolf
  in third person: every mode of the original is in the tables. In the tables but not played yet: an NPC's wander
  idles (`idle2` to `idle9`), sneaking, jumps, the spell stance (`idlespell`, `spellturnleft`, `spellturnright`) and
  casting; the inventory picture's poses (the player's too).
- The player in first person: the hands pose 34 of the 129 modes of the original's first-person file: each stance's
  idle, draw, put-away and one swing (the chop, or the shot, or the cast). No gaits, turns or jumps, no slash or thrust
  swing, no block, hit, knockdown, knockout or storm pose. The werewolf in first person: 4 of 44.
- Creatures: every creature model's table holds all the groups of its original files and their sections (a cast's
  range where its files have it), but for the storm atronach (a
  baked model of the few kit groups: its skeletal table was refused at the build), and two models with no table in the
  run (the god Vivec's and the werewolf creature record's; how they are drawn in play is not checked here). The horkers'
  files have `swimdeath2` and `swimdeath3`, which no state of the original plays.

### The report after the groups were hooked up

The same v0.0.76-dev2 tables, with the callers of v0.0.76 (the wander idles of a turned NPC, a script's sneak, an
NPC's spell stance): the modes in the tables that the game does not play yet, by kind of character.

| Kind | Before | After | Played now | Still not played |
|---|---|---|---|---|
| An NPC | 47 | 10 | the wander idles `idle2` to `idle9` (8), the sneak gaits and `idlesneak` (21), the casts by range (5), `idlespell` (1), `spellturnleft` and `spellturnright` (2) | the jumps (5, [why](#why-an-npc-never-jumps)), `pickprobe` (1, the player's), the inventory picture's poses (4, the player's) |
| An Argonian or Khajiit | 47 | 10 | the same | the same |
| A woman's own groups | 2 | 0 | `idle4`, `idle5` | none |
| The dancers' own group | 1 | 0 | `idle9` | none |
| The player in third person | 12 | 12 | none | the wander idles (8: the original's player stands with `idle`), the inventory picture's poses (4) |
| The werewolf in third person | 19 | 2 | the wander idles (8), the sneak gaits and `idlesneak` (9) | `jump`, `jumphh` (2) |

This is what the engine's callers reach, read from the code (`tools/anim_coverage.py`); seeing each group play is the
playtest macro `mechanics/animation/npc_groups_in_play`: a person in Seyda Neen at her wander idles, Fargoth sneaking
under the console's `ForceSneak`, and a hostile caster readying, holding and casting its spell.

## Walk or run: the rules and their sources

The rules come from the OpenMW 0.51 source (the behaviour of the original game as OpenMW reproduces it)
and the game's own settings (GMSTs). None is invented.

| Rule | Source |
| --- | --- |
| A follower runs when it is more than 450 units from its leader and walks again under 325 (in between it keeps what it was doing); it does not look at whether the leader runs. | `apps/openmw/mwmechanics/aifollow.cpp`, `AiFollow::execute` |
| An escort always walks. | `aiescort.cpp` |
| A hostile in combat always runs (unless sneaking). | `aicombat.cpp`, `AiCombat::execute` |
| Walk speed = fMinWalkSpeed + Speed/100 x (fMaxWalkSpeed - fMinWalkSpeed), less fEncumberedMoveEffect x encumbrance; run speed = walk x (fBaseRunMultiplier + Athletics/100 x fAthleticsRunBonus). Defaults 100, 200, 0.3, 1.75, 1.0. | `apps/openmw/mwclass/npc.cpp` `getWalkSpeed`, `getRunSpeed` |
| Creatures move at their walk speed even when running; only the animation differs. | `apps/openmw/mwclass/creature.cpp` |
| Playback rate = actual speed / the animation's own speed (its root bone's travel between the group's text keys), so feet do not slide. | `mwmechanics/character.cpp`, `mwrender/animation.cpp` |
| A missing run group falls back to walk, played at the run speed. | `mwmechanics/character.cpp` |

In AmiWind: the engine picks walk or run by the speed an actor really moves at, nearer to the walk or the
run group's own speed, and scales the playback rate by speed / own speed (0.25 to 4). Fighters in combat
play their run group (walk when a model has no run group). The companion's default **mimic speed** mode
(`dbg companion mimic speed on`) copies the player's speed, so it runs when the player runs: this is an
AmiWind extension, not the original rule (the original follower runs only when it falls behind). With
mimic speed off it follows the distance rule.

## Actor animation coverage table

Every image build writes `actor-anim-coverage.json` into its run folder (beside the other build tables): one
row per actor placed in the image's `.bsp` maps (the census office and the prison ship; the rooms, towns and
regions are `.chim` maps and are covered by the placed actor census below), with its record id, map, name, model, which of idle, walk, run,
attack, hit and death its fights can play (from its own layout or its full-kit model), the full-kit model it
is linked to, whether it can turn hostile, and any exception. The image step refuses an actor that can turn
hostile and has no attack group, unless it is a named exception (`COVERAGE_EXCEPTIONS` in
`tools/actor_library.py`, each with the script line that keeps it out of every fight; none at present).
The table can be read later without playing the game.

Each row also says how the actor reaches its own record (`record_binding`): its combat sheet (level,
attributes, skills, health, magicka, fatigue, fight and flee from the original record), whether its
reference number is that record's in the game data, whether its room's area record holds its stat entry
(stats, AI settings, faction, spells, gold), and whether it has a wander row. The image step refuses an
actor that misses any of the first three, naming the record and what is missing.

The opening's own characters (the census office, the prison ship, the dock) have standing models with only
their talk, blink and walk frames. The actor library also bakes their appearances with the full kit, and
each standing model's layout (`np_<name>.anm`) names that model; the engine wears it when a fight starts and
takes it off when the fight ends. A scripted walk of the opening keeps the standing model
(CENSUS-NPC-NO-ATTACK-ANIM-65).

### Placed actor census

Since v0.0.69 the image step also writes `actor-placed-census.json` (`tools/actor_placed_census.py`): one row
per actor and body placed in every map of the image, `.bsp` and `.chim`, and one per base of the actor table
(the exterior cells' actors), judged on the model the actor stands in. Each row holds the map, record id, reference, model, the groups of the model's own layout (without those
of a linked fight model), the linked fight model and its groups, and the item tags of both. Four findings are
counted:

| Finding | Meaning |
| --- | --- |
| opening role kept | the row keeps an opening role 1 to 5: no talk, name, greeting, idle line, behaviour package or engage check |
| fight groups only on the fight model | the standing model's own layout has no attack group; run, attack, hit and death exist only on the model swapped in for a fight |
| no item tag on the standing model | the fight model carries a weapon or shield, the standing model none |
| no layout | the model is in the image without a layout |

`config/actor-placed-census.json` allows each finding up to a count and names the register entry that tracks
it; a count over it stops the image. In v0.0.69-dev5 the findings are the opening's eight people on eleven map
rows ([OPENING-PEOPLE-STAND-IN-OLD-BAKED-MODEL-69](bugs/OPENING-PEOPLE-STAND-IN-OLD-BAKED-MODEL-69.md),
[OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69](bugs/OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69.md)), the storm
atronach (its mesh keeps a standing and a fight model, see [the actor records](ACTOR_RECORDS.md)) and Vivec,
who is idle only by design. The actor record audit reads this table for the model a record is really placed with
([ACTOR-CHECKS-MISS-PLACED-MODELS-69](bugs/ACTOR-CHECKS-MISS-PLACED-MODELS-69.md)). To run it on an image:
`python3 tools/actor_placed_census.py --id1 <image>/boot/id1`.

## MiniWind sandbox

```sh
python3 tools/build.py --miniwind-animkit --data-files "<Data Files>"
```

builds a quick test of Balmora's exterior with the kit on and starts there. The preset sets the scene up on
arrival (its `boot_commands`: `dbg companion test` spawns a companion, `dbg combat on` makes the NPCs
fight). Run and walk to compare the gaits; `dbg combat loadout NAME` gives the test fighters their
equipment.

The kit can also be compiled out: build the engine with `-DAW_ANIMKIT=0` (movers then play idle and
`dbg animkit` says the kit is not in the build). The default is 1.

## Known limits

- On a baked actor (`--npc-anim-type 1`) only the kit's groups play; every group by state needs the skeletal
  tables (the default).
- A group the state picks plays over the driver's timing: a variant longer or shorter than the kit's group plays
  faster or slower to fit it. OpenMW blends groups per body part (a weapon stance over the legs, the storm pose on the
  upper body); here one group plays on the whole body, the carried torch's left arm excepted.
- The near and far NPC models (`--npc-lod on`) are for idle-only residents; with the baked kit
  (`--npc-anim-type 1`) an actor has one model plus its mover, and a skeletal actor has none.
- A skeletal actor's head is reduced to the budget detail for now: the skeletal block is read only by the
  alias stream reader, which takes at most 2,000 vertices
  ([SKEL-VERTEX-LIMIT-52](BUGS.md)).
- The mimic speed mode differs from the original follower rule (above).
- `dbg animkit play` drives one NPC at a time and is not saved.
