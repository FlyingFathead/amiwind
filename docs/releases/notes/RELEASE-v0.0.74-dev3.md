# AmiWind v0.0.74-dev3 (in development)

_Last updated with AmiWind v0.0.74-dev3 (15 December 2026)._

Development snapshot, 15 December 2026, in development. Running on CHIM Engine v0.2.2. Previous snapshot:
[v0.0.74-dev2](RELEASE-v0.0.74-dev2.md). Previous release: [v0.0.73: Enchant, Automate And Repair](RELEASE-v0.0.73.md).

The third development snapshot of v0.0.74. It carries the werewolf's first-person view as the original has it, the
werewolf's death camera drawing the body from its first frame and a debug command that writes one frame's draw list,
the item under the view taking the focus (the lighthouse skill book) and the automated walk stopping beside a low
target, two more stations of the stats gym (the fall shaft and the shooting line), a debug script's line condition that
survives a place load, and two more recorded passes of the seen-in-play sweep, each tested and gated and listed below,
each with what is seen in play of it. Its emulator presets, `AmiWind-v0.0.74-dev3-FS-UAE.fs-uae` and
`AmiWind-v0.0.74-dev3-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records: a change with a recorded test session
in the emulator says so, and every other change is not yet seen in play; each change below says which it is.

## New since v0.0.74-dev2

- **The werewolf's first-person view is the original's.** While the player is a werewolf in his own first person, the
  field of view is the game's own werewolf setting (100 as the game ships it) in place of the usual one; the dark red
  frame of the original's overlay darkens the edges of the view; the eye stands lower, at 0.918787 of the player's own
  eye height, as the original's werewolf eye does; and the hand-to-hand box of the HUD shows the werewolf's hand. The
  field-of-view setting itself is never changed, so third person, orbits, photo mode and the arms keep it, and
  `aw_werewolf_overlay 0` switches the overlay off. `dbg werewolf` prints the field of view, the overlay, the eye and the
  HUD box ([the werewolf's view](../../THIRD_PERSON.md#the-werewolf),
  [WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md)). That entry's earlier steps
  are on record: the form's refusals (taking, reading, opening, using an activator, talking, searching a body, a bed and
  readying magic) were fixed in source and shipped with v0.0.71-dev6, and the view is fixed in source on this line.
  Made and tested, not seen in play yet; the overlay's frame time on the 68040 is not measured yet.
- **The werewolf's death camera draws the body from its first frame, and a debug command names what a frame drew.** The
  frame's list of objects to draw is made before the view decides its camera, so on the frame the camera moved out of
  the player (the death camera's start, a switch to third person, an orbit) the body was missing for one frame; the
  view's frame hook now puts the body, its parts and its held items into that frame's list. The way back is handled the
  same way: on the frame the camera moves back into the player (a retry ends the death camera, a switch to first person)
  the body leaves that frame's list, so it is no longer drawn from the first-person eye beside the hands.
  `dbg werewolf` names the death camera only while it runs and says so when the player is dead without it, `dbg camera`
  counts these frames, and the new `dbg drawlist` writes one frame's draw list (every entity with its number, model,
  origin, angles, frame, skin and drawn box, and which step listed it) to the console and to a file in the remote folder:
  `dbg drawlist next` the next frame, `dbg drawlist death` the frame the death camera starts, `dbg drawlist off` to
  disarm it. It keeps nothing while it is off, and a write uses a 2 KB buffer on the stack
  ([the werewolf's death](../../THIRD_PERSON.md#the-werewolf),
  [the console commands](../../AMIWIND_CONSOLE_COMMANDS.md),
  [WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73](../../bugs/WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73.md)). Made and tested, not seen in
  play yet. The shape drawn at the werewolf's death is still open and is in the Known list; the new command is the way to
  name it.
- **Looking at items: the item under the view wins.** In the Seyda Neen lighthouse the Unarmored skill book lies on the
  floor under the bench's edge with a paper and bread on the bench above it. With the crosshair on the book, the view
  ray met the book with a clear line, yet the paper took the focus and the use key. Now an item whose own drawn shape the
  ray meets takes the aim from one that only a near-the-origin guess ranked first, and a guess never takes it from such an
  item; a container's or named activator's coarse box keeps its rule
  ([LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74](../../bugs/LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74.md), fixed in source on this line). Made and tested, not seen in play yet.
- **The automated interact walk stops beside a low target.** `dbg interact` used to stop when the eye was within the
  walk's stop of the aim point in three dimensions, and the eye stands about 32 units over the floor, so for an object on
  the floor the walk ended only standing on it: the route climbed the bench to the book and walked over the bar flap of a
  shop. A good place is now one where the eye is within the use reach less 8, the level distance is within the stop, and
  the view tilts at most 70 degrees down or 60 up; there is no walk when the player already stands at such a place with a
  clear line, a step back when he is over or right under the target, and a named out-of-reach when no place on the
  player's level is within reach. It also moves the crosshair over what shows of a measured object before it fails
  ([INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74](../../bugs/INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74.md), fixed in source on this line;
  [automated walks](../../FS-UAE-DEVELOPMENT.md)). Made and tested, not seen in play yet.
- **The stats gym trains Acrobatics through the game's own fall.** `dbg gym fall [TIMES] [HEIGHT]` stands the player at
  the fall spot, under a new shaft in the gym's ceiling walled up to 2,048 map units, so every drop the original's fall
  rule needs fits. Each drop puts the player over the spot at the drop's height (logged as a drop event, nobody
  climbs) and the game's own fall takes him down: the height, the health lost, the knockdown, the Health Damage sound and
  the Acrobatics use are the movement code's, by the original's fall settings. Without a height the drops take turns just
  over the lowest height that costs health, in the middle of the band and just under a knockdown; a drop that would leave
  under a third of the health waits for a rest; god mode and `dbg vanish` refuse the station. Every judged landing is a
  `fall` row of the gym's log, and the reference model gets a fall verdict ([the stats gym](../../STATS_GYM.md#the-fall-shaft)).
  Seen in play on this snapshot: at Acrobatics 15 the station worked out that health is lost from 423 original units
  and a knockdown comes from 666, dropped from 435, 544 and 654, and each landing cost health without a knockdown and
  trained Acrobatics once.
- **The stats gym trains Marksman through the player's own shots.** `dbg gym shoot [SHOTS] [bow|crossbow|thrown]` is
  the ring's strike role with shots: the partner spawned with `dbg gym spawn` is held in place 30 map units ahead, the
  attack key is pressed and let go when the shot leaves, and the rest is the game's own shot (the round spent, the
  flight, the hit chance by Marksman, the damage by the draw, the skill use); a word puts the marksman kit's bow,
  crossbow or thrown weapons on first. The log gets `shot` rows, and the reference model judges them by the original's
  rule: a shot that rolls at or over the hit chance misses and trains nothing, a hit trains Marksman once with damage or
  without, a shot that strikes no actor trains nothing, and a shot is never blocked. The gym's menu sends Marksman there
  ([the stats gym](../../STATS_GYM.md#the-shooting-line)). Checked by tests, but in play on this snapshot the station
  does not start: it refuses every bow, crossbow and thrown weapon as not in hand, even with the kit's bow worn
  ([GYM-SHOOT-RANGED-WEAPON-UNSEEN-74](../../bugs/GYM-SHOOT-RANGED-WEAPON-UNSEEN-74.md)). The gym's parity notes in its
  page say what is and is not carried.
- **A debug script's line condition finds a reply however much the step printed after it.** A `waitfor line` after a
  command that loads a place could miss the command's reply: the executor kept only the newest 2,047 bytes of each step's
  console text, and the quest run's start command printed its reply and then 2,102 bytes of the new game's place load,
  so the next step's wait timed out with the reply on the console ([DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74](../../bugs/DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74.md); the gym's
  entry line was lost the same way, [EXEC-WAITFOR-REPLY-LOST-IN-LOAD-73](../../bugs/EXEC-WAITFOR-REPLY-LOST-IN-LOAD-73.md)).
  The prints are now matched as they come against the texts the batch's line conditions name, with no size limit, and no
  copy of the console is kept: about 1 KB of static state in place of four buffers of 2,048 bytes (on the 68040 build
  7,208 bytes less static data and 824 bytes more code). With the console stream silent, a reply a step asked for now
  reaches the line conditions too, where before they saw no line at all ([DBGSCRIPT-LINE-UNSEEN-SILENT-74](../../bugs/DBGSCRIPT-LINE-UNSEEN-SILENT-74.md)). The quest
  ladder's first rung also needs the start stage's state checks (the journal at 1, the package carried) completed after the
  load, as well as the character's line ([the debug cost](../../performance/DEBUG_COST.md),
  [the console stream](../../DEBUG_OVERLAYS.md)). Checked by tests, not run in the game yet.
- **The seen-in-play sweep has its first recorded passes.** On the v0.0.74-dev1 image two of the sweep's macros ran in the
  game and passed, and the library records them: the scroll of The First Barrier taken in Veloth Ancestral Tomb, cast once
  and used up, lands Shield 5 for 30 seconds (the entry switches god mode off first, since god mode makes a Cast Once item
  free, and reads the effect by its number); and the shack door of Seyda Neen that refuses the use opens after the Open
  scroll ([the macro library](../../MACROS.md#the-seen-in-play-sweep)). The other macros of the sweep are not run in the game yet.

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The automated playthroughs in the game:** the quest macro and the rest of the sweep's macros run in the emulator, each
  with its stills and its verdict, now that the line condition survives the place load.
- **The werewolf form:** the paws while running, the form's refusal sounds and quick keys, and naming the shape drawn at
  the werewolf's death with `dbg drawlist death`.
- **The stats gym:** the fall shaft and the shooting line in play, the remaining stations, a slope station, and kits for
  the training types that have none yet.
- **Checks in play** of everything above and of the earlier changes that are made and tested and not yet seen in play,
  among them the dialogue window's colours.

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#in-game-checklist-for-this-snapshot) and
[v0.0.74-dev2](RELEASE-v0.0.74-dev2.md#in-game-checklist-for-this-snapshot) stand. Switch on the developer commands first
(`developer 1`). Each part below is made and tested and is not yet seen in play:

- **The werewolf's view.** Become a werewolf (`BecomeWerewolf` or `dbg werewolf on`), outdoors, in first person: the view
  is wider than the usual one, the edges of the screen are darkened, the eye is lower than the player's own, and with no
  weapon drawn the hand-to-hand box shows the werewolf's hand. In third person, in an orbit and out of the form the usual
  view is back. `dbg werewolf` names the field of view, the overlay, the eye and the HUD box and why each is as it is.
- **The werewolf's death.** As a werewolf, die in a fight: the
  body is drawn from the death camera's first frame, and when the camera moves back into the player (retry, or a switch
  to first person) it is not drawn beside the hands. Take `dbg drawlist death` before the death and look at what the file
  lists for the frame the camera starts: the shape seen there is the open entry of the Known list.
- **The lighthouse book.** In the Seyda Neen lighthouse, put the crosshair on the Unarmored skill book on the floor under
  the bench: the book is the focus and its name shows, not the paper or the bread above it, and the use key takes the book.
- **The automated walk.** `dbg interact` to the same book, and to the flap of a shop's bar: the walk stops beside the
  target and does not climb the bench or walk over the flap; standing already in reach it does not walk at all.
- **The gym's fall shaft.** `dbg gym` enters it; `dbg gym log on`, `dbg gym fall 3`: three falls, low, middle and high;
  health goes down and comes back by rest, a hard fall knocks the player down and trains nothing, a fall that costs health
  without a knockdown trains Acrobatics once; then `dbg gym leave` and `tools/gym_reference.py check` on the log.
- **The gym's shooting line.** Not on this snapshot: `dbg gym shoot` refuses every bow, crossbow and thrown weapon
  ([GYM-SHOOT-RANGED-WEAPON-UNSEEN-74](../../bugs/GYM-SHOOT-RANGED-WEAPON-UNSEEN-74.md)); a spawned mudcrab attacks
  meanwhile.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.74-dev2](RELEASE-v0.0.74-dev2.md#known-in-this-build), which carries those of
[v0.0.74-dev1](RELEASE-v0.0.74-dev1.md#known-in-this-build) and [v0.0.73](RELEASE-v0.0.73.md#known-in-this-build)
whole, stands, except where a change of this snapshot is said. Still open, among others:

- **On a Raspberry Pi 4B the frame rate drops on the prison ship's decks, on the Seyda Neen docks and in the towns,**
  more than in v0.0.72; the stairway, the census office and the wilderness stay fast
  ([PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73](../../bugs/PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73.md)).
- **Townspeople sometimes run instead of walking on their daily rounds,** and walkers can gather around one person for a
  while before they pass, as they step straight toward their next point without going round each other
  ([PLAYER-WALK-PLAYS-RUN-GROUP-69](../../bugs/PLAYER-WALK-PLAYS-RUN-GROUP-69.md),
  [SEYDA-GUARDS-BUNCH-AROUND-RESIDENT-73](../../bugs/SEYDA-GUARDS-BUNCH-AROUND-RESIDENT-73.md)).

- **The character and creature models are today's and do not pass the model shape check; they ship as an exception, by
  the maintainer's decision.** No reduction, geometry check or stop of the bake changed in this version except the head
  and hair change of dev6. The check of a reduced model's outer measurements against the original failed 102 of the 106
  models it measured in the v0.0.72-dev7 build, and the builder stops on a model in two cases only, the cliff racer's
  whole-model check and a model that measures worse than its recorded outer-hull row, so models with openings, broken
  joins or thinned limbs reach the game
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md),
  [MESH-REDUCTION-SEAMS-62](../../bugs/MESH-REDUCTION-SEAMS-62.md),
  [ACTOR-MODELS-WORSE-THAN-V067-72](../../bugs/ACTOR-MODELS-WORSE-THAN-V067-72.md)).
- **Some characters' hair is not drawn:** the top of the head shows bare skin where the original has hair
  ([NPC-HAIR-COLOUR-NOT-DRAWN-73](../../bugs/NPC-HAIR-COLOUR-NOT-DRAWN-73.md)); and some characters are drawn without a
  face or with a flattened one, a change of v0.0.73-dev6 being in this build and not yet measured on the baked models or
  seen in play ([NPC-FACE-TEXTURE-BROKEN-BALMORA-73](../../bugs/NPC-FACE-TEXTURE-BROKEN-BALMORA-73.md)). The character
  bake can still drop a head's minimum share without a message
  ([NPC-HEAD-FLOOR-DROPPED-SILENTLY-72](../../bugs/NPC-HEAD-FLOOR-DROPPED-SILENTLY-72.md)), and a flat dark panel stands
  beside an Imperial woman's ear in the model gallery
  ([NPC-FLAT-PANEL-BESIDE-HEAD-72](../../bugs/NPC-FLAT-PANEL-BESIDE-HEAD-72.md)).
- **The dialogue topic colours are not yet seen in play:** the palette change of v0.0.73 is made and tested, and the
  three colours are drawn from palette entries reserved for the window; the entry stays open until a session shows the
  topics in the gold the maintainer picked
  ([DIALOGUE-HOVER-COLOURS-MISSING-73](../../bugs/DIALOGUE-HOVER-COLOURS-MISSING-73.md)). **The window's links and
  Choice rows are drawn in a light blue** near the original's link colour but not its own, and a Choice row uses the link
  colour where the original uses its answer colours
  ([DIALOGUE-LINK-CHOICE-COLOURS-74](../../bugs/DIALOGUE-LINK-CHOICE-COLOURS-74.md)).
- **The werewolf form.** The claws strike once they are readied with F, as in the original; that was seen in play on the
  v0.0.74-dev1 image, the entry is recorded as shipped in that snapshot
  ([WEREWOLF-PLAYER-NO-ATTACK-73](../../bugs/WEREWOLF-PLAYER-NO-ATTACK-73.md)), and the paws came back after a view
  switch in the same session, while that entry stays open until its own step is recorded
  ([WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73](../../bugs/WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73.md);
  `dbg werewolf` prints what each view draws). **The first-person claws are cut back into the fingertips:** the
  reduced model keeps nine of the ten claws only as blunt dark tips, where the original has small pointed cones, and
  the model shape check does not judge parts as small as a claw
  ([WEREWOLF-FP-CLAWS-CUT-BACK-74](../../bugs/WEREWOLF-FP-CLAWS-CUT-BACK-74.md)); their colour was fixed in the
  previous snapshot and is not seen in play yet
  ([WEREWOLF-FP-CLAWS-NOT-GREY-74](../../bugs/WEREWOLF-FP-CLAWS-NOT-GREY-74.md)). The sneaking werewolf's paws are
  made and tested and not seen in play, so their entry stays open
  ([WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74](../../bugs/WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74.md)). The
  first-person view, overlay, eye height and HUD hand of the form are made in this snapshot and not seen in play yet
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md); the change does not cover
  the refusal sounds or quick keys the entry also names, and the entry's register status has not been checked again
  since v0.0.72). **The shape drawn at the werewolf's death is still open:** the dead player is drawn as a normal body
  where the original shows the werewolf's, and this snapshot only makes the body present on the death camera's first
  frame and adds `dbg drawlist` to name what a frame drew
  ([WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73](../../bugs/WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73.md)).
- **The stats gym:** the ring aims at its partner by itself (seen in play since v0.0.74-dev2), but with the inspect view
  on, the strike ring's presses still become pins instead of blows; the fall shaft works in play, the shooting line
  refuses every bow, crossbow and thrown weapon, the ring's end at the first kill is not seen in play, and the gym's
  help and its other stations are checked by tests only
  ([GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74](../../bugs/GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74.md),
  [GYM-SHOOT-RANGED-WEAPON-UNSEEN-74](../../bugs/GYM-SHOOT-RANGED-WEAPON-UNSEEN-74.md),
  [GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74](../../bugs/GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74.md)). A weapon's skill use on a blocked blow is
  checked by tests, not seen in play
  ([MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74](../../bugs/MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74.md)). **The debug script's line
  condition** runs in the game on this snapshot: the main quest's opening macro now gets past its start, walks and
  teleports the nine legs of the road to Balmora, finds Caius Cosades and opens his dialogue, then stops at its first
  guided dialogue step, whose topic:NAME form the console splits at the colon. Of the sweep's ten entries four are seen in
  play; the others stop where the debug tools aim at an object's placement point or find no focus on it.
- **Held lockpicks and probes are not yet seen in play**
  ([PICKPROBE-DRAWN-EMPTY-HAND-70](../../bugs/PICKPROBE-DRAWN-EMPTY-HAND-70.md)); **Travel services:** the silt
  strider's destination list takes only the keyboard, with no pointer and no hover highlight, and the status bars stay
  drawn below it, so Travel services moves back in the road to a feature-complete game, from playing as the original to
  seen in play ([TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73](../../bugs/TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73.md)); **a page of the paged debug
  command list** is taller than the console shown on screen, so its first lines are out of view
  ([DBG-HELP-PAGER-PAGE-TALLER-THAN-VIEW-73](../../bugs/DBG-HELP-PAGER-PAGE-TALLER-THAN-VIEW-73.md)); whether the
  automated fight's crosshair pick finds a low creature, or one in water, is not yet seen
  ([DBG-NPCATTACK-NO-SWINGS-73](../../bugs/DBG-NPCATTACK-NO-SWINGS-73.md)); and the bare form of `dbg aw hors 0` is not
  yet seen in play ([DBG-HORS-TUTORIAL-BOX-LEFT-72](../../bugs/DBG-HORS-TUTORIAL-BOX-LEFT-72.md)).
- **Enchanting and repair are not finished:** a shot's area burst is not done, a Soultrap cast by someone other than the
  player fills nothing, and other characters' armour does not wear
  ([WEAPON-STRIKE-ENCHANT-NOT-CAST-61](../../bugs/WEAPON-STRIKE-ENCHANT-NOT-CAST-61.md),
  [NPC-GEAR-CONDITION-NOT-KEPT-73](../../bugs/NPC-GEAR-CONDITION-NOT-KEPT-73.md)). The inventory has no drag to the doll
  or the world, no item information on hover, and a worn piece shares a row with a carried copy
  ([INVENTORY-NO-DRAG-TO-DOLL-OR-WORLD-73](../../bugs/INVENTORY-NO-DRAG-TO-DOLL-OR-WORLD-73.md),
  [INVENTORY-HOVER-NO-ITEM-INFO-73](../../bugs/INVENTORY-HOVER-NO-ITEM-INFO-73.md),
  [INVENTORY-WORN-COPY-SHARES-ROW-73](../../bugs/INVENTORY-WORN-COPY-SHARES-ROW-73.md)).
- **Sounds not finished:** 55 of the original's sound records the game uses do not play yet, among them the dialogue's
  services, enchanting, a creature's animation keys and the Sound spell effect
  ([DIALOGUE-SERVICE-SOUNDS-SILENT-73](../../bugs/DIALOGUE-SERVICE-SOUNDS-SILENT-73.md),
  [ENCHANT-SOUNDS-SILENT-73](../../bugs/ENCHANT-SOUNDS-SILENT-73.md),
  [CREATURE-SOUND-KEYS-SILENT-73](../../bugs/CREATURE-SOUND-KEYS-SILENT-73.md),
  [MAGIC-SOUND-EFFECT-SILENT-73](../../bugs/MAGIC-SOUND-EFFECT-SILENT-73.md),
  [MAGIC-SCHOOL-CAST-SOUNDS-NOT-IN-IMAGE-73](../../bugs/MAGIC-SCHOOL-CAST-SOUNDS-NOT-IN-IMAGE-73.md),
  [LAVA-HURT-SOUND-SILENT-73](../../bugs/LAVA-HURT-SOUND-SILENT-73.md),
  [SOUND-LOST-IN-LONG-FRAME-73](../../bugs/SOUND-LOST-IN-LONG-FRAME-73.md)). The dialogue's answers and topics are still
  drawn in the console font without accents
  ([DIALOGUE-ACCENTS-DROPPED-CONSOLE-FONT-73](../../bugs/DIALOGUE-ACCENTS-DROPPED-CONSOLE-FONT-73.md)), and the Daedric
  letters of books and scrolls in the book font
  ([BOOK-DAEDRIC-FACE-DRAWN-LATIN-73](../../bugs/BOOK-DAEDRIC-FACE-DRAWN-LATIN-73.md)). A checkerboard still surrounds a
  creature hit by Soul Trap
  ([SPELL-HIT-CHECKERBOARD-73](../../bugs/SPELL-HIT-CHECKERBOARD-73.md)).
- **The prison ship's upper deck** was seen drawn whole; its entry stays open
  ([PRISON-SHIP-UPPER-DECK-WORLD-GONE-73](../../bugs/PRISON-SHIP-UPPER-DECK-WORLD-GONE-73.md)), and **Balmora's memory fix** at
  32 MB is not yet seen in play, so Vvardenfell: the open land moves back in the road to a feature-complete game, from
  plays as the original to seen in play ([BALMORA-LF5-CACHE-32MB-73](../../bugs/BALMORA-LF5-CACHE-32MB-73.md)).
- **The builder and its tools:** rebaking one character at a time waits for a builder fix, because an edit of the bake
  table's own bookkeeping re-keyed every stage that reads it
  ([BUILD-METHOD-TABLE-REKEYS-STAGES-73](../../bugs/BUILD-METHOD-TABLE-REKEYS-STAGES-73.md)); the game image's flora check
  refused a valid world index once and passed on the next run
  ([BUILD-FLORA-CHECK-INDEX-ORDER-FAIL-73](../../bugs/BUILD-FLORA-CHECK-INDEX-ORDER-FAIL-73.md)); the console slows the
  game while it is up ([CONSOLE-UP-FRAME-RATE-LOW-73](../../bugs/CONSOLE-UP-FRAME-RATE-LOW-73.md)); and the source
  hand-over of a development snapshot was once built before the register held the snapshot's own fixes
  ([DEV-KIT-REGISTER-DOCS-STALE-72](../../bugs/DEV-KIT-REGISTER-DOCS-STALE-72.md)). The six parallel parts of the test
  suite take uneven times, the slowest about three times as long as the fastest, and the engine stage uses a fraction of
  its workers when it runs alone
  ([CI-TEST-SHARDS-UNBALANCED-73](../../bugs/CI-TEST-SHARDS-UNBALANCED-73.md),
  [BUILD-ENGINE-STAGE-UNDERUSED-73](../../bugs/BUILD-ENGINE-STAGE-UNDERUSED-73.md)).
- **Carried from v0.0.72,** none of it fixed by this version: large rooms still take seconds to load
  ([ROOM-FIRST-LOAD-SLOW-67](../../bugs/ROOM-FIRST-LOAD-SLOW-67.md)); a spell cast by a person or creature keeps acting
  after the caster dies, and a game saved while an Absorb with its caster is active cannot be read whole by an earlier
  build ([MAGIC-DEAD-CASTER-SPELLS-KEEP-ACTING-72](../../bugs/MAGIC-DEAD-CASTER-SPELLS-KEEP-ACTING-72.md),
  [SAVE-EFFECTS-V4-LOST-IN-OLDER-BUILD-72](../../bugs/SAVE-EFFECTS-V4-LOST-IN-OLDER-BUILD-72.md)); Azura's spirit is
  drawn solid, two sprites of Dagoth Ur's first form's spell are left out, his death effect is drawn unlike the
  original's, and the collapse's entry stays open until its fix is seen in play
  ([AZURA-SPIRIT-NO-FADE-72](../../bugs/AZURA-SPIRIT-NO-FADE-72.md),
  [SPRITE-BAD-TYPE-THREADED-56](../../bugs/SPRITE-BAD-TYPE-THREADED-56.md),
  [FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72](../../bugs/FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72.md),
  [ENDGAME-CHAMBER-COLLAPSE-63](../../bugs/ENDGAME-CHAMBER-COLLAPSE-63.md)); the sparks and ash of torches, sconces,
  braziers and fire pits are not drawn, and the smoke puffs may be hard to see against a grey sky
  ([TORCH-PARTICLES-NOT-DRAWN-72](../../bugs/TORCH-PARTICLES-NOT-DRAWN-72.md),
  [SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72](../../bugs/SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72.md)); only the player gets the
  original's jump and fall ([PHYSICS-GRAVITY-SCALE-36](../../bugs/PHYSICS-GRAVITY-SCALE-36.md); its register status has
  not been checked again since v0.0.72); Mournhold's districts give no light from their lamps, lanterns and light
  sources ([DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](../../bugs/DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md)); every book,
  note, letter and scroll opens in one plain one-page reader
  ([READER-ONE-VIEW-NO-SCROLL-WINDOW-72](../../bugs/READER-ONE-VIEW-NO-SCROLL-WINDOW-72.md)); the opening journey test
  fails its autosave check now and then, a fault of the test
  ([JOURNEY-AUTOSAVE-HELD-BY-FIGHT-FAILS-72](../../bugs/JOURNEY-AUTOSAVE-HELD-BY-FIGHT-FAILS-72.md)); and, among others,
  lines of the race window's stats box drawn close enough to touch, a person fighting the player showing the greeting
  subtitle, an item put into a container losing its own condition and charge, the carried load rising while items are
  dropped, a body's loot window staying open after a save and a load, and GetPos on a person reading the old place after
  Position
  ([CHARGEN-LINES-TOUCH-IMAGE-FONT-72](../../bugs/CHARGEN-LINES-TOUCH-IMAGE-FONT-72.md),
  [COMBAT-NPC-GREETING-SUBTITLE-72](../../bugs/COMBAT-NPC-GREETING-SUBTITLE-72.md),
  [CONTAINER-ITEM-OWN-STATE-LOST-72](../../bugs/CONTAINER-ITEM-OWN-STATE-LOST-72.md),
  [INVENTORY-LOAD-RISES-ON-DROP-72](../../bugs/INVENTORY-LOAD-RISES-ON-DROP-72.md),
  [LOOT-WINDOW-OPEN-AFTER-LOAD-72](../../bugs/LOOT-WINDOW-OPEN-AFTER-LOAD-72.md),
  [MWSCRIPT-GETPOS-STALE-AFTER-POSITION-72](../../bugs/MWSCRIPT-GETPOS-STALE-AFTER-POSITION-72.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
