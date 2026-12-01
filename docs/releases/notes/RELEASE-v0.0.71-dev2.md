# AmiWind v0.0.71-dev2 (in development)

_Last updated with AmiWind v0.0.71-dev2 (30 November 2026)._

Development snapshot, 30 November 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.70: Weather The Storm](RELEASE-v0.0.70.md); previous snapshot: [v0.0.71-dev1](RELEASE-v0.0.71-dev1.md).

The second snapshot of v0.0.71 (title to come). It takes a fault seen in play on v0.0.70's last snapshot, bodies that
sank into the ground, a fault found while looking into the missing wild creatures, levelled creature points that stayed
empty for good, and gaps in the checks. A dead body now rests on the ground where its death is drawn instead of sinking
into a slope, a levelled creature point that rolled nothing at one visit rolls again at the next, as in the original, and
the boot smoke now looks for creatures near the player in the open country and for the third-person stance after a blow.
Code that broke once and was fixed now carries a marker that ties it to its test. Its emulator presets,
`AmiWind-v0.0.71-dev2-FS-UAE.fs-uae` and `AmiWind-v0.0.71-dev2-WinUAE.uae`, both start with 32 MB of Fast RAM, which the
game needs. Each change below is fixed in the source, covered by tests and the gate of its commit, and still to be seen
in play; the checklist lists what to look at.

## New since v0.0.71-dev1

### Bodies

- **A dead body rests on the ground where its death is drawn.** A death animation carries the body away from where the
  actor stood: the humanoid deaths fall 21 to 32 map units back or aside. The
  engine drew that travel but kept the actor's origin at the height where it fell, so on a slope or an uneven cave floor
  the lying body was under the ground wherever the ground behind it rose, and in the air where it fell away. At the Dark
  Brotherhood attacker's place in the Ascadian Isles the ground 22 units back is 7.4 higher, all of a lying body's
  thickness. Now, while the death plays, the place of the body's root is followed over the world from where the actor
  fell, up a step or a walkable slope and down onto the ground or off a ledge, and the body is set a quarter unit over
  the ground there; a wall stops it, and a face too steep to lie on, a deep drop or the water's edge ends the move where
  it is. It is so for every kind of actor: people and creatures with an animation table by the table's root bone, a model
  with baked frames by the middle of its drawn frame. The original moves a dying actor by its death's root and keeps it
  on the ground (OpenMW 0.51, read and not copied). `dbg combat bodyrest off` keeps the earlier method for
  a comparison; it applies to the deaths that play, or are waiting to be rested, from then on, so switch it off before
  the kill and on afterwards to see the same body both ways, and a body already rested is not moved back.
  `dbg combat` counts the bodies rested, and `aw_placed body` prints the body's origin, where its root is
  drawn, the ground under both and the drawn pose's lowest point. Resident: one 3 KB pose buffer; each body costs something
  only while its death plays: one pose of its table's bones and, for a person's death (a travel of up to 32 units), at
  most 14 box traces at each of its drawn frames. The turn of
  the rest uses the engine's own sine and cosine, because the C library's cosine reaches instructions a 68040 does not
  have. Covered by tests of the walk in a world of slopes, a wall, a ledge and water, and of the fight's side
  ([CORPSE-SINKS-INTO-GROUND-70](../../bugs/CORPSE-SINKS-INTO-GROUND-70.md);
  [where a body comes to rest](../../COMBAT.md#where-a-body-comes-to-rest-v0071),
  [character animation](../../ANIMATION.md)).

### Creatures

- **A levelled creature point that rolled nothing rolls again.** Most of the wild's creatures are levelled points: the
  point's list is rolled when its map is first joined, and the list may roll nothing. The roll was kept for good, and as
  its numbers are the same in every game, the same points stayed empty in every game: around one spot of the Ascadian
  Isles 17 of the 29 levelled points rolled nothing (seed 0, level 1). In the original an empty
  point rolls again each time its cell is loaded, and the wild fills in as the player comes back (OpenMW 0.51, read and
  not copied: the cell's respawn at each load and the levelled creature's respawn and insert). Now a point that gave a
  creature keeps it, as before, and a point that gave nothing rolls again at each join with numbers of that load. The save
  keeps what it kept before: the pick of a point that gave a creature, and "nothing" for an empty one, which the next load
  rolls again. `chim actors reroll 0` gives the method before, for a comparison; the actor table's status line
  (`chim actors table`) counts the points rolled again and how many gave a creature. Cost: a few counters and one roll per
  empty point at a join, nothing in a frame. Covered by a native test that joins and leaves a cell twelve times and fails
  when no empty point ever gives a creature
  ([LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71](../../bugs/LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71.md);
  [the world change list](../../SAVEGAME_PLAN.md)).
- **`dbg creatures near` counts the creatures near the player.** `dbg creatures near [RANGE]` (also `chim actors creatures
  near`) prints how many creatures are alive within RANGE units of the player (2048 by default, one cell), how many of
  them reached the game's client in the last frame message and are in its draw list, the dead ones there, the alive ones
  farther away and the nearest one. It only reads.

### The checks

- **The boot smoke looks for creatures in the open country.** Its one wild stop lay inside the Seyda Neen town map and
  counted every creature of that whole map, so a build with no creature near the player in the wild passed. The smoke now
  stops at two spots that must be region maps, the Bitter Coast (cell -4 -9) and the Ascadian Isles (cell -2 -6), and
  after a walk of 2048 units north from the first, and at each it fails unless creatures are alive within one cell of the
  player, sent to the client and drawn. At gate 14794 the Bitter Coast stop counted 7 creatures near the player, all sent
  and drawn, and 5 after the walk north
  ([SMOKE-WILD-STOP-IN-TOWN-71](../../bugs/SMOKE-WILD-STOP-IN-TOWN-71.md);
  [the smoke](../../FS-UAE-DEVELOPMENT.md#engine-boot-and-map-load-smoke)).
- **The smoke reads the game's network status again.** Its reading of the frames since the last reading, the fullest
  frame, the frame messages not sent and the receive buffer looked for lines the game stopped printing in v0.0.67-dev3, so
  an update that overflowed its message would have passed unless the game also printed an error line. It now reads the
  game's own lines at Seyda Neen, Balmora and each wild stop
  ([SMOKE-NETSTAT-READING-NEVER-READ-71](../../bugs/SMOKE-NETSTAT-READING-NEVER-READ-71.md)).
- **The smoke checks the third-person stance after a blow.** On an image with the parts-assembled body (v0.0.59 and
  later) the delivery's smoke goes to third person, draws an axe, takes a test blow (`dbg combat hit [FATIGUE]`, a new
  command for tests: the hit recovery from now and some fatigue taken, with no fight), then walks and walks crouched, each
  read three times about a second apart from `dbg camera`. The body must take more than one frame of the gait, the stance
  must not be picked again every frame and the blow's recovery must have played. An engine without the stance clock
  readout, or with `aw_player_stances 0`, fails it ([the smoke's steps](../../RELEASE_WORKFLOW.md)).
- **Code that broke once carries a regression marker.** Until now only code the maintainer had confirmed in play was
  watched, and the third-person stance glide of PLAYER-READY-MOVEMENT-39, which came in v0.0.66-dev4, went unnoticed for
  five versions. A regression fix now marks its code with the register entry, the version and commits that broke it, the
  version and commit that fixed it and the test that fails on the old behaviour. The gate and the pregate check each
  marker (its end line, its entry in the register, its test), and an edit of a marked block meets a warning that names the
  entry, the commits and the test; from two regressions on, the edit must name the open tracker item that asks for it. Marked so
  far: the third-person stance (PLAYER-READY-MOVEMENT-39), the held torch's placement (FP-TORCH-OUT-OF-HAND-67), the door
  audit of the converter (CHIMPORT-DOOR-MARKER-AUDIT-36) and the outdoor creatures' home-cell join
  (OUTDOOR-CREATURES-REGRESSION-66, marked for its earlier fix; the entry is open again, see Known)
  ([the look book, regression markers](../../LOOKBOOK.md#regression-markers)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.71-dev1](RELEASE-v0.0.71-dev1.md#in-game-checklist-for-this-snapshot) stands, with the
[checklist of v0.0.70](RELEASE-v0.0.70.md#in-game-checklist-for-this-release) and those of its snapshots. Switch on the
developer commands first (`developer 1`). Nothing in this list has been seen in play on this snapshot's image:

- **A body on a slope.** With Tribunal: `dbg tp -9817 -48542` (the Ascadian Isles), `dbg god on`,
  `dbg combat bodyrest off`, then `dbg dbattack` (Tribunal's night attack, made certain; it needs a place where Rest is
  offered: in the open country, not in a town or a house, and the console says so when it is not). Once the attacker
  stands by you, take the record id from the line `dbg dbattack` printed (`dbg dbattack: ... (db_assassinN) is here`)
  and enter `"db_assassinN"->sethealth 0` (the game places one of db_assassin1, db_assassin1b, db_assassin2,
  db_assassin3 or db_assassin4 by your level). `aw_placed body look` stands you by the body and prints the rest lines: the body's
  origin against the ground under its drawn root, and the drawn pose's lowest point. Take a third-person picture
  (`dbg setpov 3`). Then `dbg combat bodyrest on`: the body is on the ground, its lowest point (L in the rest line)
  between about -2 and +1 against the ground, and the picture shows it lying on the slope, not in it or over it.
  `dbg setpov 1` after.
- **The same in a mine and a village.** `dbg tp Ulummusa`, `"terenu uveran"->sethealth 0`, and in Seyda Neen
  (`dbg tp seydaneen`) `"fargoth"->sethealth 0`, each with `dbg combat bodyrest off` set before the kill and `on` after it (a body already rested is not moved back): the lying body
  rests on the cave floor and on the street. A creature: `placeatpc "rat" 1 96 0`, then `"rat"->sethealth 0`. `dbg combat`
  says how many bodies it rested and how.
- **Creatures in the open country.** `dbg tp -9817 -48542`, wait about thirty seconds for the cells to join, then
  `dbg creatures near`: creatures alive within one cell, how many of them are sent and drawn, and the nearest. Do the same
  after `dbg tp seydaneen`, a walk out of the town to the north, and a return, a few times: the count near the player may
  change from visit to visit as the empty points roll again, and `chim actors table` counts the points rolled again and
  how many gave a creature. `chim actors reroll 0` and the same visits show the method before, where the same points stay
  empty. If you meet no creature at all in open country, say where, on which version, and send the saves folder.
- **The stances after a blow.** The step of v0.0.71-dev1's checklist stands (the axe, a blow from Terenu Uveran in
  Ulummusa, then walking, running, sneaking and jumping in third person). The delivery's smoke now takes a test blow with
  `dbg combat hit` and walks; a body that glides there is the first thing to report.

## Known in this build

The [Known list of v0.0.71-dev1](RELEASE-v0.0.71-dev1.md#known-in-this-build) and the lists it names stand, except what is
fixed above. Found while fixing the faults above, or still open from play on v0.0.70-dev7:

- **A knocked-out person is drawn lying about 18 units from where it stands** and jumps back to its place when it gets
  up; on a slope its body lies in or over the ground, as the dead ones did before this snapshot. It was found by reading
  the build's animation table, and not yet seen in play
  ([ACTOR-KNOCKOUT-DRAWN-AWAY-71](../../bugs/ACTOR-KNOCKOUT-DRAWN-AWAY-71.md)).
- **No outdoor creatures were met while roaming on the v0.0.70-dev7 image,** where the v0.0.69 build placed every outdoor
  creature of its regions. Scripted sessions of v0.0.70-dev7 and of v0.0.67 did not reproduce it: both had creatures alive
  near the player at the spot of the report. The entry stays open, to be measured on the platform and with the save of
  the report ([OUTDOOR-CREATURES-REGRESSION-66](../../bugs/OUTDOOR-CREATURES-REGRESSION-66.md)).
- **The body of the Dark Brotherhood attacker killed outdoors was empty,** where the original leaves his armour and
  weapon on it; whether this snapshot's search shows them is still to be seen
  ([BODY-SEARCH-NOT-ACTOR-RECORD-70](../../bugs/BODY-SEARCH-NOT-ACTOR-RECORD-70.md)).
- **The stance check of the boot smoke does not run at the gate,** only in the delivery: the gate's own smoke image is
  older than the assembled third-person body.
- **In the Ulummusa mine the hammocks are drawn as their frame only,** without the cloth between
  ([HAMMOCK-CANVAS-NOT-DRAWN-70](../../bugs/HAMMOCK-CANVAS-NOT-DRAWN-70.md)).
- **The Bitter Coast trees are flat pictures:** bracket fungi that grow from a trunk float beside the tree, and a
  luminous russula right beside a tree often cannot be picked, because the tree's picture takes the aim first
  ([FUNGI-FLOATING-62](../../bugs/FUNGI-FLOATING-62.md),
  [HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47](../../bugs/HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47.md),
  [CHIM-BC-TREE-PYRAMID-BOX-47](../../bugs/CHIM-BC-TREE-PYRAMID-BOX-47.md)).
- **Gloves and gauntlets keep the previous split of a hand's triangles for now:** measured against a bare wrist, the new
  split brought 56 of their 70 third-person hand parts closer and took 14 further, so a worn glove's or gauntlet's wrist
  is still to be measured and may show a gap
  ([the player's body](../../PLAYER_BODY.md#the-hands-at-the-wrists-third-person)).
- **The third-person stances with a weapon drawn are fixed in the source and still to be seen in play.** What the
  fix leaves undone (the swim run, the side and back directions, the shield block, the cost of the upper-body layer) is
  listed in the notes of v0.0.71-dev1
  ([PLAYER-READY-MOVEMENT-39](../../bugs/PLAYER-READY-MOVEMENT-39.md)).
- **A person's or creature's levelled carried items are picked once when the game is built,** by the actor's own level
  and always the same entry, where the original rolls them by the player's level when the actor is first met
  ([ACTOR-LEVELLED-ITEMS-BUILD-PICK-70](../../bugs/ACTOR-LEVELLED-ITEMS-BUILD-PICK-70.md)).
- **Moved to v0.0.71 by the v0.0.70 release,** still open: the jagged inland shoreline
  ([INLAND-SHORE-29](../../bugs/INLAND-SHORE-29.md));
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
