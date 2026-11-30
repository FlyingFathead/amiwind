# AmiWind v0.0.71-dev1 (in development)

_Last updated with AmiWind v0.0.71-dev1 (30 November 2026)._

Development snapshot, 30 November 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.70: Weather The Storm](RELEASE-v0.0.70.md).

The first snapshot of v0.0.71 (title to come), the first after the v0.0.70 release. It takes four faults found in play
on v0.0.70's last snapshot: a body's search now shows what the person or creature really carried in play, the combat
readout shows what each of the player's blows takes from its target's fatigue and health, and in third person the
player's hands meet the wrists again and the body walks, runs, sneaks and jumps with a weapon drawn instead of gliding
on one pose. Its emulator presets, `AmiWind-v0.0.71-dev1-FS-UAE.fs-uae` and
`AmiWind-v0.0.71-dev1-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs. Each change below is fixed
in the source, covered by tests and the gate of its commit, and still to be seen in play; the checklist lists what to
look at.

## New since v0.0.70

### Bodies

- **A body's search shows what the person or creature carried in play.** The search of a dead person or creature (E on
  the body, or `aw_placed body` in the console) now lists its actor record: the things the game data gave it, its
  levelled entries as the builder picks them, and every change made while it lived, whatever made it: a script's or a
  conversation's AddItem and RemoveItem, a sale to a merchant, Companion Share. A hired mercenary's contract gold is on
  his body, and what a script took from a person is no longer there to take again. Before, the search read the body's
  list from the game data and kept its own changes apart, so it missed every change of the living person. A take or a
  put changes the record, so a script that counts the dead actor's items reads the same; taking from a body is never
  theft, and the record's barter gold is not on the body, as in the original. A saved game of v0.0.70 or before keeps
  its bodies' takes and puts: at a body's first search they move onto its record once. A dead actor that has no record
  in the actor table shows its game-data list as before. Covered by tests that play the real search on a test person
  (the levelled pick, a script's gift and removal, Companion Share, an old save's takes)
  ([BODY-SEARCH-NOT-ACTOR-RECORD-70](../../bugs/BODY-SEARCH-NOT-ACTOR-RECORD-70.md);
  [the actor record](../../ACTOR_STATE.md#a-bodys-things),
  [the container strip](../../INVENTORY.md#the-container-strip)).

### Fighting

- **The combat readout shows what each blow takes.** The player's fists follow the original's rule, now checked number
  for number against a fight in Ulummusa: a blow on a target that stands takes fatigue only, the Hand-to-hand skill
  times (0.1 + 0.4 x the swing's strength), and once the target's fatigue falls below 0 it is out and the blows take
  health, a tenth of that times 1.5, at least 1 after armour, until its fatigue comes back and it gets up. A skill
  raised during the fight counts at once, as it has since v0.0.65, not yet seen in play. The fists seemed to do almost
  nothing because the health bar shows no fatigue, a blow's readout line did not say what the target had left, and a
  swing that reached no one printed nothing. Now every blow of the player's that lands ends its readout line with the
  target's fatigue and health, for example `[fatigue 42 of 180, health 61 of 61]`, with `down`, `out` or `dead` when it
  is; a swing that reaches no one says `out of reach`, with the gap and the reach, or that it swings at no one in reach
  while a fight is on. The readout is `dbg combat readout on`, on by default
  ([HAND-TO-HAND-NO-HIT-64](../../bugs/HAND-TO-HAND-NO-HIT-64.md);
  [combat, with a worked example](../../COMBAT.md#how-combat-works)).

### The player's body

- **The player's hands meet the wrists again in third person.** Every race's hand is three shapes of its own model, the
  fingers, the thumb and the palm, and only the palm meets the wrist. The builder shared a hand's 32 triangles by the
  shapes' own counts, so the palm kept 7 and its wrist end folded to a point: a gap of light showed between each wrist
  and hand on every race and sex, plainest against fog. It had been so since the first assembled body, in v0.0.59-dev5.
  Now the palm takes 20 of the 32 and the fingers and thumb share the rest, at the same cap. Measured on the game's
  data, every race's and sex's wrist now stands 0.55 to 1.56 units off its hand (the body is about 124 units tall),
  where 26 of the 40 hands stood more than 2 units off before, up to 3.99. The build now measures every wrist against
  its hand as the game poses them and stops past 2 units. Gloves and gauntlets keep the previous split for now (see
  the list below)
  ([PLAYER-3P-HAND-SEAMS-DETACHED-70](../../bugs/PLAYER-3P-HAND-SEAMS-DETACHED-70.md);
  [the player's body](../../PLAYER_BODY.md#the-hands-at-the-wrists-third-person),
  [third person](../../THIRD_PERSON.md#the-assembled-body)).
- **The player's body walks, runs, sneaks and jumps in third person with a weapon drawn.** Once the player had taken a
  damaging blow, the body picked that ended hit again every frame and set its stance's clock back each time, so every
  looping stance with a weapon drawn (the walk, the run, the sneak, the turn and the idle), and the sneak and the turn
  with nothing drawn, showed only its first frame: the body glided instead of walking and floated instead of crouching.
  It had been so since v0.0.66-dev4, when the hit recovery came to the player's body. Now a hit that has played is not
  picked again, and each looping stance keeps its own clock: its lead-in once, then its loop. Nothing drawn, the fists
  and swimming play their own group in every direction, the walk or the run follows the run key and not the speed,
  and the jump takes off and lands. A draw, a swing or a put-away while moving plays on the upper body only and the
  legs go on, and the spell and crossbow stances keep their upper-body pose over the walk. `aw_player_stances 0` keeps
  the old way. Still to come: the swim run plays the swim walk, the side and back directions play at their forward
  group's speed, the shield block poses the whole body, the cost of the upper-body layer in a frame is not measured,
  and first person is unchanged. Covered by tests over every weapon kind and stance
  ([PLAYER-READY-MOVEMENT-39](../../bugs/PLAYER-READY-MOVEMENT-39.md);
  [third person, every stance](../../THIRD_PERSON.md#every-stance-one-mapping-v0071),
  [the animation kit](../../ANIMKIT.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.70](RELEASE-v0.0.70.md#in-game-checklist-for-this-release) stands, with the checklists of its
snapshots. Switch on the developer commands first (`developer 1`). Nothing in this list has been seen in play on this
snapshot's image:

- **A mercenary's body.** In Mournhold's Royal Palace: Courtyard (`dbg tp palacecourtyard`, with Tribunal),
  `dbg god on` and `player->additem gold_001 1000`. Ask `"calvus horatius"->getitemcount gold_001`, then hire Calvus
  Horatius through his topic "available for hire" (`dbg npcs talk "calvus horatius"`): his count rises by 250, the
  contract's gold. Talk to him again and choose Companion Share, the last entry: Tab to your side, select your gold and
  Q gives him the stack; Escape, and his count rises by what you gave. Then `"calvus horatius"->sethealth 0` and search
  his body (`aw_placed body`, or E on it): it lists his armour and weapon, as the Companion Share window showed them,
  and all his gold, 250 plus what you gave, and the console says how many milliseconds the search took to open. T
  takes everything: your gold is back and `"calvus horatius"->getitemcount gold_001` answers 0. Search him again:
  "Empty."; go away (`dbg tp Seyda Neen`) and come back: still "Empty.".
- **The fists against Terenu Uveran.** `dbg tp Ulummusa`, `dbg god on`, `aw_combat_readout 1`, `dbg maxstats`
  (Hand-to-hand 100), then `"terenu uveran"->startcombat player`, keep the view on her
  (`aw_aim follow "terenu uveran"`) and raise the fists (F). Ten quick taps: each line ends
  `[fatigue F of 180, health 61 of 61]`, F falling by about 12 to 16 a tap. Full swings (the attack held about a
  second) take 50 each; once her fatigue is below 0 the line ends with `out` and the next blows take health, about 1 for
  a tap and 5.6 for a full swing (5.57, which the line shows cut to one decimal: 5.5), and no knockdown line shows.
  Leave her for 20 seconds: about 14 seconds after a full swing from about 0 fatigue she gets up ("gets up from its
  knockout"). Back away and swing: the line says `out of reach` with the gap and your reach, or that you swing at no
  one in reach, never nothing. With the werewolf robe worn as clothing (`dbg give werewolfrobe`,
  `aw_inventory equip werewolfrobe`), the fists stay fists, fatigue first. `aw_aim follow off` and `dbg combat calm`
  after.
- **The hands at the wrists.** `dbg camera third`, `dbg camera distance 60`, then fog or a storm (`dbg weather foggy`,
  or `dbg tp Ald'ruhn` and `dbg weather ash`) and `dbg camera vanity now` to turn the view round the body: no gap of
  light shows between a wrist and its hand, from the front, the side or the back. `dbg race` lists the races;
  `dbg race NAME m` and `dbg race NAME f` swap race and sex in place: the same on a few of them, a beast race among
  them. `dbg camera vanity off` and `dbg weather auto` after.
- **The stances after a blow.** In Ulummusa (`dbg tp Ulummusa`), `dbg maxstats`, `dbg give adamantium_axe`,
  `aw_inventory equip adamantium_axe`, raise it (F), third person (`dbg setpov 3`), then
  `"terenu uveran"->startcombat player` and take a blow from her. Then in Seyda Neen (`dbg tp Seyda Neen`,
  `dbg setpov 3`), one swing at no one, and walk forward, back, left and right, run (Shift held), sneak (`+aw_sneak`
  once) standing and walking, swing while walking, and jump: the body walks, runs, crouches and jumps with the axe
  instead of gliding on one pose, the legs go on under the swing, and the jump takes off and lands. `dbg camera` twice,
  a second apart while walking forward: "Weapon stance: playing ... group walkforward2c ..." and
  "Stance clock: walkforward2c at T s ..., hit played yes", T different in the two. Then the spell stance (R) walking
  (the legs on `walkforward`, the upper body `idlespell`), a crossbow (`walkforward1h`, the upper body `idlecrossbow`),
  a spear (`walkforward2w`) and the fists walking back (`walkbackhh`), and `dbg race khajiit f` with the axe walking
  back (`walkback2c`).

## Known in this build

The [Known list of v0.0.70](RELEASE-v0.0.70.md#known-in-this-build) and the lists it names stand, except what is fixed
above. Seen in play on v0.0.70-dev7 on 30 November 2026, or found while fixing the faults above:

- **A body can lie mostly under the ground or the floor:** a Dark Brotherhood attacker killed outdoors in the Ascadian
  Isles, and a body in the Ulummusa mine
  ([CORPSE-SINKS-INTO-GROUND-70](../../bugs/CORPSE-SINKS-INTO-GROUND-70.md)). The same attacker's body was empty, where
  the original leaves his armour and weapon on it; whether this snapshot's search shows them is still to be seen
  ([BODY-SEARCH-NOT-ACTOR-RECORD-70](../../bugs/BODY-SEARCH-NOT-ACTOR-RECORD-70.md)).
- **In the Ulummusa mine the hammocks are drawn as their frame only,** without the cloth between
  ([HAMMOCK-CANVAS-NOT-DRAWN-70](../../bugs/HAMMOCK-CANVAS-NOT-DRAWN-70.md)).
- **No outdoor creatures were met while roaming on the v0.0.70-dev7 image,** where the v0.0.69 build placed every
  outdoor creature of its regions: the entry is reopened, to be measured with a count of the creatures near the places
  visited ([OUTDOOR-CREATURES-REGRESSION-66](../../bugs/OUTDOOR-CREATURES-REGRESSION-66.md)).
- **The Bitter Coast trees are flat pictures:** bracket fungi that grow from a trunk float beside the tree, and a
  luminous russula right beside a tree often cannot be picked, because the tree's picture takes the aim first. How these
  trees are drawn is to change, so that the fungi sit on a trunk and the aim reaches past it
  ([FUNGI-FLOATING-62](../../bugs/FUNGI-FLOATING-62.md),
  [HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47](../../bugs/HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47.md),
  [CHIM-BC-TREE-PYRAMID-BOX-47](../../bugs/CHIM-BC-TREE-PYRAMID-BOX-47.md)).
- **Gloves and gauntlets keep the previous split of a hand's triangles for now:** measured against a bare wrist, the new
  split brought 56 of their 70 third-person hand parts closer and took 14 further, so a worn glove's or gauntlet's wrist
  is still to be measured and may show a gap
  ([the player's body](../../PLAYER_BODY.md#the-hands-at-the-wrists-third-person)).
- **A person's or creature's levelled carried items are picked once when the game is built,** by the actor's own level
  and always the same entry, where the original rolls them by the player's level when the actor is first met; a body's
  search shows that pick ([ACTOR-LEVELLED-ITEMS-BUILD-PICK-70](../../bugs/ACTOR-LEVELLED-ITEMS-BUILD-PICK-70.md)).
- **Moved to v0.0.71 by the v0.0.70 release:**
  the jagged inland shoreline ([INLAND-SHORE-29](../../bugs/INLAND-SHORE-29.md));
  the container window's Take All and Close buttons, with too little room above and below them
  ([LOOT-WINDOW-LAYOUT-60](../../bugs/LOOT-WINDOW-LAYOUT-60.md));
  a scripted test session that stops after a long frame, confirmed fixed once on the v0.0.69 build and waiting for a
  second confirming run
  ([SESSION-STALL-AFTER-LONG-FRAME-62](../../bugs/SESSION-STALL-AFTER-LONG-FRAME-62.md));
  the gate's boot smoke, which now and then gets no remote control after boot
  ([GATE-SMOKE-NO-REMOTE-CONTROL-60](../../bugs/GATE-SMOKE-NO-REMOTE-CONTROL-60.md));
  and seven of the builder: parts of the image step on few cores
  ([BUILD-IMAGE-UNDERUSED-32](../../bugs/BUILD-IMAGE-UNDERUSED-32.md)), its map scan and ground check
  ([BUILD-IMAGE-SCAN-GROUND-UNDERUSED-52](../../bugs/BUILD-IMAGE-SCAN-GROUND-UNDERUSED-52.md)), the room batches under
  their cores ([BUILD-ROOM-BATCHES-UNDERUSED-54](../../bugs/BUILD-ROOM-BATCHES-UNDERUSED-54.md)), the player bodies'
  bake, fixed and waiting for a build that bakes them
  ([BUILD-PLAYER-VIEW-UNDERUSED-48](../../bugs/BUILD-PLAYER-VIEW-UNDERUSED-48.md)), the NPC appearances baked again
  without their unit cache ([NPC-LIBRARY-NO-UNIT-CACHE-63](../../bugs/NPC-LIBRARY-NO-UNIT-CACHE-63.md)), unit keys that
  reach more than a unit reads ([BUILD-UNIT-KEYS-REACH-64](../../bugs/BUILD-UNIT-KEYS-REACH-64.md)) and the memory
  leases that kept a large build waiting behind the gates
  ([AW-LEASE-MEMORY-DEADLOCK-36](../../bugs/AW-LEASE-MEMORY-DEADLOCK-36.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
