# AmiWind v0.0.71-dev4 (in development)

_Last updated with AmiWind v0.0.71-dev4 (1 December 2026)._

Development snapshot, 1 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.70: Weather The Storm](RELEASE-v0.0.70.md); previous snapshot: [v0.0.71-dev3](RELEASE-v0.0.71-dev3.md).

The fourth snapshot of v0.0.71 (title to come). It takes one fault of the player's own body in third person: the gloves
and gauntlets that stand off the wrist or the forearm they are worn on. The first snapshot joined the bare hands to the
wrists; a worn glove or gauntlet kept the earlier split of its triangles, and the build's own measure found 264 of the
1,123 pairs of a worn hand and the arm that meets it more than 2 units apart (the game with its two expansions), the
worst 4.44, the Bear gauntlets on an Orc man's forearm. The gloves and gauntlets now meet the wrist or forearm they are
worn on in all but 37 of those pairs, all of them in 9 gauntlet hand parts that no split can hold, which are listed
with the reason. Its emulator presets, `AmiWind-v0.0.71-dev4-FS-UAE.fs-uae` and
`AmiWind-v0.0.71-dev4-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs. The change is fixed in the
source, covered by tests and the gate of its commit, and still to be seen in play; the checklist lists what to look at.

## New since v0.0.71-dev3

### The player's body

- **Gloves and gauntlets meet the wrist or forearm they are worn on in third person.** A glove's or gauntlet's hand part
  is one to ten shapes of its mesh (the fingers, the thumb, a palm, a cuff, a plate along the forearm, studs), and what
  meets it differs from item to item: the item's own wrist part, the race's forearm where the item covers the wrist with
  nothing, else the race's bare wrist. Each hand part is reduced to the same 32 triangles as a bare hand, and no single
  way of sharing them holds every item. The build now tries a ladder of splits for each hand part (the split by the
  mesh's own triangles first, then the shape nearest the hand bone's joint, each shape that reaches the joint from the
  arm's side alone and those shapes together, each at a quarter to fifteen sixteenths of the 32), measures every rung
  against every arm part that meets it on every race and sex as the game poses them, and keeps the rung nearest the
  split by triangles whose arm ends stand at most 1.75 units off. Every split is held to the triangle count of the split
  by triangles or the cap of 32, whichever is more, so no hand model draws more than it did before. The gap
  counted is the arm part's own end, within 3 units of it, so a gauntlet's plate reaching back along the forearm is no
  gap. The player-view step then measures every glove and gauntlet worn on every race and sex and stops when one stands
  more than 2 units off, except the 9 parts listed in `config/player-hand-seams-known.json` with their register entry,
  which may not stand further off. The figures that follow were measured by that stage check (`item_wrist_seams`,
  written into `player-view.json` under "parts") on the builder's models, with the body about 124 units tall; they are to
  be read back from this snapshot's build:
  with the base game and its two expansions, as the build reads them, 118 hand parts and 1,123 hand and arm pairs; the
  earlier split 264 pairs over 2 units (worst 4.44); now 37 over, all in the 9 listed parts. 49 of the 118 hand parts
  take another split than before. The Netch leather gauntlets on an Orc man go from 4.19 to
  1.65 (right) and from 3.44 to 1.63 (left), on a Khajiit woman from 2.92 to 0.99 and from 2.56 to 0.95. Cost: no
  hand model draws more than the cap of 32 triangles, or more than before where it already drew more (some gloves drew
  45 to 60 for a hand, which is
  [PLAYER-3P-GLOVE-PART-OVER-CAP-71](../../bugs/PLAYER-3P-GLOVE-PART-OVER-CAP-71.md)); the 118 hand models draw 3,941
  triangles in all, 3,885 before. The time the ladder adds to the
  player-view step is estimated at about 500 CPU-seconds, not yet measured in a build.
  `HAND_QUOTAS` and `ITEM_HAND_QUOTAS` in `tools/prepare_player_parts.py` select the method ('ladder', the default, or
  'faces', the earlier split by triangles) for a comparison. Covered by `tests/test_player_glove_wrists.py`, which builds
  a gauntlet of the game's proportions and checks the ladder, the measure and the list
  ([PLAYER-3P-HAND-SEAMS-DETACHED-70](../../bugs/PLAYER-3P-HAND-SEAMS-DETACHED-70.md);
  [the hands at the wrists](../../PLAYER_BODY.md#the-hands-at-the-wrists-third-person),
  [the assembled body](../../THIRD_PERSON.md#the-assembled-body)).

### The checks

- **The gauntlets that no split can hold are listed, not hidden.** Nine gauntlet hand parts: the Fist of Randagulf, the
  Dark Brotherhood (Tribunal) and the Ice Armor (Bloodmoon) gauntlets and the Nordic Mail left gauntlet (Bloodmoon) are
  each one shape that holds the fingers, the palm and the cuff (383 to 646 triangles), and the left Daedric gauntlet
  shares its hand with the Wraithguard, which leaves the wrist bare, so no split at the cap moves triangles to their
  wrist end. They stand 2.00 to 3.51 off some races' forearms (the Dark Brotherhood left gauntlet 3.51 on an Orc man, the
  Fist of Randagulf 2.21 and 2.00, the Ice Armor left 2.74, the Nordic Mail left 2.02) and 2.15 off a Breton man's bare
  wrist. They are in `config/player-hand-seams-known.json` with their measured gap, and the build stops if one stands
  further off ([PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71](../../bugs/PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.71-dev3](RELEASE-v0.0.71-dev3.md#in-game-checklist-for-this-snapshot) stands, with those of
[v0.0.71-dev2](RELEASE-v0.0.71-dev2.md#in-game-checklist-for-this-snapshot), of
[v0.0.71-dev1](RELEASE-v0.0.71-dev1.md#in-game-checklist-for-this-snapshot), of v0.0.70 and of their snapshots. Switch on
the developer commands first (`developer 1`). The subject of this list is the player's own body, so the pictures are in
third person: `dbg setpov 3` locks that view and `dbg camera distance 40` brings the camera close; `dbg setpov 2` is the
idle orbit around the body (3 degrees a second, so 30 seconds is a quarter turn), for the side. Nothing in this list has
been seen in play on this snapshot's image:

- **An Orc man in gauntlets.** `dbg tp seydaneen`, `dbg timeofday midday`, `dbg god on`, then `dbg race orc m` (the
  console lists the races with `dbg race` and prints the current one). Give the gear: `dbg give netch_leather_gauntlet_left`
  and `dbg give netch_leather_gauntlet_right` (the Netch leather gauntlets), `dbg give "imperial left gauntlet"` and
  `dbg give "imperial right gauntlet"`, `dbg give common_glove_left_01` and `dbg give common_glove_right_01` (the common
  gloves), `dbg give gauntlet_fists_l_unique` and `dbg give gauntlet_fists_r_unique` (the Fist of Randagulf). Wear one
  pair at a time: `aw_inventory equip netch_leather_gauntlet_left` and `aw_inventory equip netch_leather_gauntlet_right`;
  then `aw_inventory equip "imperial left gauntlet"` and `aw_inventory equip "imperial right gauntlet"`; then
  `aw_inventory equip common_glove_left_01` and `aw_inventory equip common_glove_right_01`; then
  `aw_inventory equip gauntlet_fists_l_unique` and `aw_inventory equip gauntlet_fists_r_unique`. `dbg camera` prints the
  parts drawn now, the hand models among them. From behind and from the side (`dbg setpov 2`, a quarter turn), the
  gauntlet should join the forearm with no light between them. The Netch leather and the Imperial pairs should show
  no gap; the common gloves the same; the Fist of Randagulf is the listed part and may show a thin line at the right
  wrist (2.21 measured) and at the left (2.00).
- **A Khajiit woman (the beast skeleton).** `dbg race khajiit f`, then the same four pairs one at a time, from behind
  and from the side. All of them are measured under 1.5 (the Netch leather 0.99 and 0.95, the common gloves 0.59 on the
  right, the Fist of Randagulf 1.24 and 1.13) and should show no gap.
- **A Breton man with the left Daedric gauntlet.** `dbg race breton m`, then `dbg give` with no argument opens the list
  of the game's items: type "daedric" and take the left gauntlet, wear it with `aw_inventory equip` and its id, and look
  at the left wrist from behind and from the side. This is a listed part, whose hand is also the Wraithguard's: a
  thin line is measured at 2.15.
- **An Orc man with the Dark Brotherhood gauntlets (Tribunal).** `dbg race orc m`, `dbg give "darkbrotherhood gauntlet_l"`
  and `dbg give "darkbrotherhood gauntlet_r"`, wear them with `aw_inventory equip` and the same ids, and look at both
  wrists from behind and from the side. These are listed parts, one shape each: the largest gap measured, 3.51 at the
  left wrist and 2.86 at the right.
- **Report.** For each pair worn, whether a gap or a thin line of background shows at either wrist, and on which race.
  A pair that shows one, with the console line of `dbg camera` for it, is the finding.

## Known in this build

The [Known list of v0.0.71-dev3](RELEASE-v0.0.71-dev3.md#known-in-this-build) and the lists it names stand, except what
is fixed above. Still open, or found while fixing the fault above:

- **Nine gauntlet hand parts stand 2.0 to 3.5 units off the arm they are worn on in third person,** on some races: the
  Dark Brotherhood gauntlets (up to 3.51, an Orc man's left forearm), the Ice Armor gauntlets (up to 2.74), the Fist of
  Randagulf gauntlets (2.21 and 2.00 on an Orc man's forearm), the Nordic Mail left gauntlet (2.02) and the left
  Daedric gauntlet on a Breton man's bare wrist (2.15), whose meshes no split at the cap can hold. A thin line of
  background can show at those wrists
  ([PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71](../../bugs/PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71.md)).
- **Two gloves draw their third-person hands with 45 to 60 triangles,** over the 32 the builder allows a hand, so they
  cost nearly twice the hand's triangle budget; nothing breaks
  ([PLAYER-3P-GLOVE-PART-OVER-CAP-71](../../bugs/PLAYER-3P-GLOVE-PART-OVER-CAP-71.md)).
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
- **The room fixes of v0.0.71-dev3 are still to be seen in play:** the hammocks' cloth, the tapestries', lanterns' and
  cobwebs' see-through parts in rooms and the body resting under its drawn root on a slope
  ([HAMMOCK-CANVAS-NOT-DRAWN-70](../../bugs/HAMMOCK-CANVAS-NOT-DRAWN-70.md),
  [CORPSE-SINKS-INTO-GROUND-70](../../bugs/CORPSE-SINKS-INTO-GROUND-70.md)).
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
