# AmiWind v0.0.70-dev2 (in development)

_Last updated with AmiWind v0.0.70-dev2 (29 November 2026)._

Development snapshot, 29 November 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.69: Fix The World After You Put It Together](RELEASE-v0.0.69.md). Previous snapshot:
[v0.0.70-dev1](RELEASE-v0.0.70-dev1.md).

The second snapshot of v0.0.70 (title to come). Locks and traps now work as in the original: keys open their locks,
lockpicks and probes are used from the hand, the Open and Lock spells work on a lock in reach, a trapped door or
container casts its trap on whoever opens it, and repair hammers and tongs repair weapons and armour from the inventory.
Beside them, the cliff racer and every other creature are aimed at and struck in the box of their own model, scripts move
and turn the scenery they name in the rooms (the bar counter's flaps at Meldor's, the Dwemer cranks, the traps of the
Clockwork City), the model gallery turns a model a full 360 degrees, and the tutorial boxes after the ring no longer
repeat the box before them. The roadmap is now one forward page that opens with the road to a feature-complete game.
The emulator presets, `AmiWind-v0.0.70-dev2-FS-UAE.fs-uae` and `AmiWind-v0.0.70-dev2-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs. Each change below is fixed in the source, covered by tests and the gate of its
commit, and still to be seen in play; the checklist lists what to look at.

## New since v0.0.70-dev1

### Locks and traps

- **Keys open their locks, and lockpicks and probes work from the hand.** A lockpick or a probe is equipped in the right
  hand from the inventory. With the weapon stance up, the attack on a locked hinged door or container under the crosshair tries
  to pick it by the original's rule: the chance comes from Security, Agility, Luck, the pick's quality, the fatigue term
  and the lock's level; the game's own lines and sounds follow; one use is spent either way and the pick is gone with its
  last use. A picked lock stays open, in saved games too, and Security is trained. A locked container opens for its key and
  the key disarms its trap. A probe disarms a trapped door or container in the same way. Picking or probing an owned lock
  is trespassing, a crime when a witness sees it
  ([LOCKED-CONTAINERS-NEVER-OPEN-67](../../bugs/LOCKED-CONTAINERS-NEVER-OPEN-67.md);
  [lockpicks, probes and the Open spell](../../INVENTORY.md#lockpicks-probes-and-the-open-spell-v0070);
  [the rules](../../GAME_FORMULAS.md); [doors and locks](../../DOOR_MAPPING.md)).
- **The Open and Lock spells work on a lock in reach.** A Touch spell, scroll or item with Open unlocks a door or
  container of its magnitude or lower, with the game's sound and line; one with Lock locks it to its magnitude. Casting
  Open on an owned lock is trespassing as a pick is. A Target spell's bolt does not reach a lock yet (see Known).
- **A probe disarms a trap, and a trap that springs or is disarmed has its sounds.** A probe that succeeds disarms the
  trap of the door or container under the crosshair, by the original's chance, and the trap stays disarmed in saved
  games; the game's trap sound plays when a trap springs on whoever opens the object, and its disarm sound when the key
  that opens the lock disarms it. The focus box of a trapped container says Trapped. A trap's spell has landed on whoever
  opens a trapped door or container since v0.0.64, and has not been seen in play yet
  ([DOOR-TRAPS-NOT-SPRUNG-55](../../bugs/DOOR-TRAPS-NOT-SPRUNG-55.md)).
- **Repair hammers and tongs repair weapons and armour from the inventory.** Using a repair tool opens a list of every
  weapon and armour piece below its full condition. Each choice is one try by the original's rule (Strength, Luck, Armorer
  and the fatigue term, the tool's quality): a success adds condition and trains Armorer, a failure says so, one use is
  spent either way and the next copy of the same tool is taken when one is used up. With two or more copies of a piece
  carried, the worn copy's own wear is its own row in the list, marked worn
  ([REPAIR-WORN-COPY-NOT-LISTED-70](../../bugs/REPAIR-WORN-COPY-NOT-LISTED-70.md);
  [repair with a hammer or tongs](../../INVENTORY.md#repair-with-a-hammer-or-tongs-v0070)).

### Creatures

- **A cliff racer and every creature are aimed at and struck in the box of their own model.** Before, every creature was
  tested in one box about its placed position, so a cliff racer's body, drawn above that point, could not be hit or aimed
  at where it showed. Now the aim, the strike and the crosshair use the box of the model the creature is drawn with
  ([CREATURE-RACER-BODY-ABOVE-POSITION-69](../../bugs/CREATURE-RACER-BODY-ABOVE-POSITION-69.md);
  [combat](../../COMBAT.md)).

### Scripts in the rooms

- **Scripts move and turn the scenery they name, carry whoever stands on it and hurt whoever touches it.** A script's
  Rotate and SetAngle (and its moves) on a placed object that a room draws as scenery now turn it about its own axes and
  carry the one who stands on it. The bar counter's flaps swing up on their hinge, other turning parts such as the
  Dwemer cranks turn about their own axes, and the spikes, dicers and tenderizers of the Clockwork City hurt whoever touches them
  ([MWSCRIPT-MOVER-TURN-WRONG-AXIS-70](../../bugs/MWSCRIPT-MOVER-TURN-WRONG-AXIS-70.md),
  [MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69](../../bugs/MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69.md)). The signs and
  lanterns that swing outdoors are still still (see Known).

### The model gallery

- **The gallery turns a model a full 360 degrees and hides the HUD.** In `dbg npcgallery`, R turns the camera round the
  model on show until R or Escape ends it, - and + make the turn slower and faster, and H hides and shows the HUD and the
  gallery's text; the T turntable now also turns with the HUD hidden. It is the way to look at a model from every side
  ([NPCGALLERY-TURNTABLE-STILL-HUD-HIDDEN-70](../../bugs/NPCGALLERY-TURNTABLE-STILL-HUD-HIDDEN-70.md);
  [looking at a model from every side](../../CHARACTER_MODEL_GALLERY.md#looking-at-a-model-from-every-side)).

### The opening

- **The tutorial boxes after the ring no longer repeat the box before them,** and the ready-magic box names its key
  ([TUTORIAL-BOX-SHOWN-TWICE-65](../../bugs/TUTORIAL-BOX-SHOWN-TWICE-65.md)).

### The roadmap

- **The roadmap is one forward page.** It opens with the road to a feature-complete game: the worlds, the game systems,
  the scripts, the interactive things and the quests, each feature with its state, the way it follows and its open work,
  then the versions ahead. The log of earlier versions is on its own [history page](../../history/plans/ROADMAP_HISTORY_v0.0.30-v0.0.70.md)
  ([the roadmap](../../ROADMAP.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.70-dev1](RELEASE-v0.0.70-dev1.md#in-game-checklist-for-this-snapshot) stands. None of the
following has been seen in play yet:

- **A lockpick on a locked chest.** In the census office, give a lockpick with the console (`player->additem pick_apprentice_01 2`),
  open the inventory, equip it, raise the weapon stance and aim at the practice chest: the attack picks it. `Lock pick
  success!` and the lock sound, or `Lock pick failed.`, and the pick's uses left drop by one each try. With a low
  Security the pick may fail more often; `player->setsecurity 100` makes the result sure. A picked chest opens and stays
  open after a save and load. `dbg door security` names the lock, its level and the chance.
- **The Open spell.** In Seyda Neen, go into Eldafire's House. Give yourself the scroll with the console
  (`player->additem sc_ondusisunhinging 1`), aim at Eldafire's large chest (lock 30) with nobody in reach, and read the
  scroll from the inventory: the chest unlocks (`Open Lock` sound). A scroll or spell of lower magnitude than the
  lock's level does not.
- **A trap and a probe.** In the Andalen Ancestral Tomb (`dbg tp "Andalen Ancestral Tomb"`), aim at the urn (it says
  Trapped in its box) and open it without a probe: its frost trap lands on the player and the trap sound plays (a Nord
  resists frost, so judge by the sound and the Resistance line, or use another race). Equip a probe
  (`player->additem probe_apprentice_01 1`) and aim at the urn first: `Trap disarmed!` and the disarm sound, or `Disarm trap failed.`;
  once disarmed, the urn opens without the trap, and still so after a save and load.
- **A repair tool from the inventory.** Wear a damaged weapon or armour piece, give an armorer's hammer
  (`player->additem hammer_repair 1`) and use them from the inventory: the list shows every piece below full condition, the worn piece too. Choose one: a
  success reads `Your repair succeeded!` and the condition rises; a failure reads `Your repair failed!`; the tool's uses
  drop either way. Carry two copies of the same piece and wear one: the worn copy's own wear is its own row.
- **A cliff racer in the arena pit.** In the combat playground of the Vivec Arena Pit, fight a cliff racer: aim at its body, where it is drawn, and
  strike it. The crosshair names it and the blow lands where the body is, not only on a thin line below it.
- **The bar flaps at Meldor's in Balmora.** Walk to the counter's flaps: they swing up on their hinge when the script
  opens them, and a player who stands on a moving part is carried with it.
- **The Hall of Delirium in the Clockwork City.** Walk into the spikes of the hall: they hurt the player. The same holds
  for the dicers and tenderizers of the city. In Nchuleftingth, Test of Pattern, pull one of the Dwarven cranks: the crank
  turns about its own axis (no wrong-way twist). Akulakhan's Chamber is not asked for: it does not load reliably at 32 MB
  yet (CHIM-ROOM-HEART-CHAMBER-LOAD-50).
- **The model gallery turn.** In the console `dbg npcgallery fargoth`, press R: the camera turns round the model, a full
  turn in about ten seconds; - slows and + speeds it up by 6 degrees a second a press; H hides the HUD and the
  gallery's text, H again shows them; R or Escape ends the turn. T still turns the actor and now also turns with the HUD
  hidden.
- **The tutorial boxes in the opening.** After the barrel and the ring, read the boxes one by one: none is shown twice
  in a row, and the box about readying magic names the key that does it (R by default).

## Known in this build

- **The held lockpick or probe is drawn as an empty hand:** the pick works, but the tool's own model and the original's
  pick and probe animation are not drawn in the hand yet.
- **A Target Open spell's bolt does not reach a lock:** a Touch spell, scroll or item with Open works on a lock in
  reach, the bolt of a Target spell does not.
- **The signs and lanterns that swing outdoors do not move:** a script's Rotate on a streamed outdoor object without a
  room's scenery is not carried out
  ([MWSCRIPT-ROTATE-NO-ENTITY-59](../../bugs/MWSCRIPT-ROTATE-NO-ENTITY-59.md)).
- **The weathers have no sounds:** no rain, thunder, ash storm, blight storm or blizzard sound plays
  ([WEATHER-SOUNDS-MISSING-68](../../bugs/WEATHER-SOUNDS-MISSING-68.md)).
- **NPC weapon use does not follow the original yet** in its stance, attack types, reach, blocking and bows; the people's
  ranged weapons are not drawn or used as the original does
  ([ACTOR-RANGED-WEAPON-NOT-HELD-69](../../bugs/ACTOR-RANGED-WEAPON-NOT-HELD-69.md),
  [ACTOR-SHOTS-ONLY-AT-PLAYER-69](../../bugs/ACTOR-SHOTS-ONLY-AT-PLAYER-69.md)). An armed creature with a shield swings in an odd way, with the shield drawn on the striking
  hand and the hand-to-hand swing used in place of its weapon's attack
  ([CREATURE-SHIELD-ON-STRIKING-HAND-69](../../bugs/CREATURE-SHIELD-ON-STRIKING-HAND-69.md),
  [CREATURE-ARMED-SWINGS-HANDTOHAND-69](../../bugs/CREATURE-ARMED-SWINGS-HANDTOHAND-69.md)).
- **On the Seyda Neen pier the player can end up standing in a solid by the census office door:** for a few seconds in
  some opening runs, for good in one play session
  ([PIER-CENSUS-DOOR-PLAYER-STUCK-69](../../bugs/PIER-CENSUS-DOOR-PLAYER-STUCK-69.md)).
- **The talk window has no Companion Share entry** for a companion, and there is no share window
  ([DIALOGUE-COMPANION-SHARE-MISSING-68](../../bugs/DIALOGUE-COMPANION-SHARE-MISSING-68.md)).
- **The trap's spell lands with no hit effect on the player, and a trapped door's box does not say Trapped:** only a
  trapped container's box does.
- **A creature still collides in the box of a person's width:** the aim and the strike use the box of its own model, the
  collision box is unchanged
  ([CREATURE-BOX-NOT-OWN-MODEL-69](../../bugs/CREATURE-BOX-NOT-OWN-MODEL-69.md)).
- **Arrows and bolts cannot be equipped from the inventory yet**
  ([INVENTORY-EQUIP-KINDS-NOT-YET-67](../../bugs/INVENTORY-EQUIP-KINDS-NOT-YET-67.md)).
- **The open entries of v0.0.69's list stand,** the game rules first. The
  [Known list of v0.0.70-dev1](RELEASE-v0.0.70-dev1.md#known-in-this-build), the
  [Known list of v0.0.69-dev9](RELEASE-v0.0.69-dev9.md#known-in-this-build) and the lists before it stand, except what is
  fixed above. Every other open entry is in the [bug tracker](../../BUGS.md).
