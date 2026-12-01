# AmiWind v0.0.71-dev3 (in development)

_Last updated with AmiWind v0.0.71-dev3 (1 December 2026)._

Development snapshot, 1 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.70: Weather The Storm](RELEASE-v0.0.70.md); previous snapshot: [v0.0.71-dev2](RELEASE-v0.0.71-dev2.md).

The third snapshot of v0.0.71 (title to come). It takes two faults found by looking at the v0.0.71-dev2 build: the
hammocks of the mines drawn as their frame only, and the dead bodies of the previous snapshot that, on a slope, lay over
the ground instead of under it. The cloth of the hammocks, the see-through parts of the tapestries and the lanterns and
the cobwebs are now drawn in the rooms, where until now they were drawn nowhere, and a dead body now lies on the ground
under the point where its death is drawn, so it no longer hovers on a slope. Its emulator presets,
`AmiWind-v0.0.71-dev3-FS-UAE.fs-uae` and `AmiWind-v0.0.71-dev3-WinUAE.uae`, both start with 32 MB of Fast RAM, which the
game needs. Each change below is fixed in the source, covered by tests and the gate of its commit, and still to be seen
in play; the checklist lists what to look at.

## New since v0.0.71-dev2

### Rooms

- **The hammocks' cloth, the tapestries' and lanterns' see-through parts and the cobwebs are drawn in rooms.** Every
  placement of a CHIM room is its own entity, and the pass that draws the see-through faces (the faces whose texture has
  see-through texels) clipped and projected a placement's faces from the world's origin, which put them off screen.
  Since v0.0.64-dev4, when that pass came on by default, every see-through face of every room placement was drawn
  nowhere: the cloth of a hammock, the see-through parts of tapestries and lantern panes, cobwebs, tents and the plants
  of rooms. On the v0.0.71-dev2 build that is 953 of its 1,326 rooms, 10,445 placements of 610 store models. The pass now
  draws a room placement's faces from the placement's own origin, as the brush model pass does for the same entity,
  while a room is loaded. `aw_seethrough_placed` (`dbg seethroughplaced`) has three values: 2, the default, is so in rooms
  and as before outdoors; 1 is so everywhere (the rally-game trees' panes need it outdoors); 0 is the method before, from
  the world's origin, for a comparison. The outdoor look is left as it was until its pictures are seen
  ([FENCE-PLACED-ORIGIN-68](../../bugs/FENCE-PLACED-ORIGIN-68.md)), and the maintainer's decision on it stands. Cost: no
  resident memory and no work in a frame without see-through faces; in a room the pass draws faces it did not draw
  before, so its time grows with the faces in view. That time is not yet measured on the emulator or the Pi: `dbg rcount
  1` prints the pass's counters (the `fn` field: faces drawn, texels visited, texels written and microseconds a frame)
  once a second for a measurement. Covered by
  a native test that runs the pass itself, with its clipping, projection and span drawer, on a room placement's face 500
  units from the world origin and 20 units ahead of the eye: it is drawn where it stands with the default in a room and
  with 1, and not drawn with 0 or with the default outdoors, which is what the old pass did
  ([HAMMOCK-CANVAS-NOT-DRAWN-70](../../bugs/HAMMOCK-CANVAS-NOT-DRAWN-70.md);
  [interiors on a shared store](../../chim/INTERIOR_STORE.md), [the tree sprites page](../../WORLD_TREE_SPRITES.md),
  [the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)).

### Bodies

- **A rested body lies on the ground under its drawn root.** The rest of v0.0.71-dev2 walks the actor's standing box to
  where the death's root is drawn and took the body's height from the box's floor. A box on a slope stands on its uphill
  corner, and on anything higher under its 14.6 by 14.2 units, never on the ground under its middle, so a body killed on
  a slope that rises about 8 units over the 28 its death falls back lay 5 to 7.5 units over the ground. The box still
  carries the walk (walls, steps, ledges, water). Where the walk ends, the height is now that of the ground under the
  drawn root itself, found with one trace down from just over the box's floor, as deep as a box on walkable ground can
  stand over the ground under its middle. A ground deeper than that (a gap narrower than the box, the edge of a ledge) or
  too steep to lie on keeps the box's height, so the body bridges it. Cost: one more point trace at each change of the
  body's drawn frame while its death plays (about 14 a death), none in a frame after. Covered by the tests of the walk: on the slope cases the body now rests 7.70 units
  over where it fell uphill (the first rule gave 10.43) and 7.14 under it downhill (the first rule gave 4.41 under), a
  case built on the engine's own numbers of the play session of the first fix gives 0.28 over the ground under the root
  where the first rule gives 7.53, and a gap narrower than the box keeps the box's height. `dbg combat bodyrest off` keeps
  a body at the height where the actor fell, the method before v0.0.71-dev2, for a comparison (it lies in the slope on a
  rise; the rule of v0.0.71-dev2 can no longer be switched on) ([CORPSE-SINKS-INTO-GROUND-70](../../bugs/CORPSE-SINKS-INTO-GROUND-70.md);
  [where a body comes to rest](../../COMBAT.md#where-a-body-comes-to-rest-v0071)).

### The checks

- **Both fixes carry a regression marker.** The see-through origin rule broke in v0.0.64-dev4 and the body's height in
  v0.0.71-dev2, and each now names its register entry, the commit that broke it, the commit that fixed it and the test
  that fails on the old behaviour, so an edit of the marked lines meets a warning and the gate and the pregate check the
  marker ([the look book, regression markers](../../LOOKBOOK.md#regression-markers)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.71-dev2](RELEASE-v0.0.71-dev2.md#in-game-checklist-for-this-snapshot) stands, with those of
[v0.0.71-dev1](RELEASE-v0.0.71-dev1.md#in-game-checklist-for-this-snapshot), of v0.0.70 and of their snapshots, except
the first of dev2's steps (a body on a slope), which the third step of this list replaces. Switch on the developer
commands first (`developer 1`). Take every picture in first person (`dbg setpov 1`). Nothing in this list has been seen
in play on this snapshot's image:

- **The hammocks of the Ulummusa mine.** `dbg tp Ulummusa`, go to a hammock and look at it from two sides. The cloth
  hangs between the frame's posts, with the rope's see-through texels showing what is behind it. `dbg seethroughplaced 0`
  is the method before: the frame alone, as in the report, and `dbg seethroughplaced 2` is the default again. With
  `dbg rcount 1` the console prints a line once a second; its last field, `fn a/b/c/d`, is the see-through pass per
  frame (a faces drawn, b texels visited, c texels written, d microseconds): with 0 the pass should draw no faces of the
  room's placements, with 2 the faces in view (report the numbers and the frame rate).
- **Other rooms with see-through parts.** `dbg tp rid6e5dd1a19` (a house in Dagon Fel with a hammock),
  `dbg tp ribedc19c245` (a shack in Khuul with one) and `dbg tp ri8c361151ce` (the Andrano Ancestral Tomb, where the
  cobwebs are; a cobweb drawn solid there is [ROOM-DECAL-ALPHA-62](../../bugs/ROOM-DECAL-ALPHA-62.md), still open): look
  at the hammock or the cobwebs with 0 and with 2 (the hammock is within about 50 units of where you arrive in both
  houses; in the tomb the nearest cobweb is close to the start). A tapestry or a lantern in any room should show its
  see-through parts, with what is behind them. Then go outdoors: the trees, vines and moss look as they did on v0.0.71-dev2.
- **A body on a slope.** With Tribunal: `dbg tp -9817 -48542` (the Ascadian Isles), `dbg god on`, `dbg combat bodyrest off`,
  then `dbg dbattack` (Tribunal's night attack, made certain; it needs a place where Rest is offered: in the open
  country, not in a town or a house, and the console says so when it is not). Once the attacker stands by you, take the
  record id from the line `dbg dbattack` printed and enter `"db_assassinN"->sethealth 0`. `aw_placed body look` stands you by the
  body and prints the rest lines; take a first-person picture (`dbg setpov 1`) of it lying with the method before (in the slope), aimed at the body. Then
  `dbg combat bodyrest on` and the same again: the lying body's lowest point (the figure after "its lowest point" in the
  third rest line) is between about -2 and
  +1 against the ground, and the picture shows it lying on the slope, not in it and not over it. The same in the Ulummusa
  mine and in Seyda Neen as in dev2's checklist.

## Known in this build

The [Known list of v0.0.71-dev2](RELEASE-v0.0.71-dev2.md#known-in-this-build) and the lists it names stand, except what
is fixed above. Still open, or found while fixing the faults above:

- **A knocked-out person is drawn lying about 18 units from where it stands** and jumps back to its place when it gets
  up; on a slope its body lies in or over the ground, as the dead ones did before v0.0.71-dev2. It was found by reading
  the build's animation table, and not yet seen in play
  ([ACTOR-KNOCKOUT-DRAWN-AWAY-71](../../bugs/ACTOR-KNOCKOUT-DRAWN-AWAY-71.md)).
- **The werewolf form draws neither fight nor flight from townsfolk and guards:** found on v0.0.71-dev2 in Seyda Neen and
  Balmora with the player in werewolf form; a guard starts talking to it, and its bounty never reaches the crime level.
  The cause is not known and it is not seen in play on this snapshot
  ([WEREWOLF-FORM-NO-REACTION-71](../../bugs/WEREWOLF-FORM-NO-REACTION-71.md)).
- **Outdoor see-through faces are drawn as before:** the setting that fixes the rooms is left at the world's origin
  outdoors until the outdoor pictures are seen, where the spruce needle cards and other placed faces past the list of the
  pass show as solid sheets, or not at all
  ([FENCE-PLACED-ORIGIN-68](../../bugs/FENCE-PLACED-ORIGIN-68.md)).
- **No outdoor creatures were met while roaming on the v0.0.70-dev7 image,** and scripted sessions of v0.0.70-dev7 and
  of v0.0.67 did not reproduce it. The entry stays open, to be measured on the platform and with the save of the report
  ([OUTDOOR-CREATURES-REGRESSION-66](../../bugs/OUTDOOR-CREATURES-REGRESSION-66.md)).
- **The body of the Dark Brotherhood attacker killed outdoors was empty,** where the original leaves his armour and
  weapon on it; whether the search shows them is still to be seen
  ([BODY-SEARCH-NOT-ACTOR-RECORD-70](../../bugs/BODY-SEARCH-NOT-ACTOR-RECORD-70.md)).
- **The stance check of the boot smoke does not run at the gate,** only in the delivery: the gate's own smoke image is
  older than the assembled third-person body.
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
