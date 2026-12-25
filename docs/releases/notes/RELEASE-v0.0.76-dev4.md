# AmiWind v0.0.76-dev4 (in development)

_Last updated with AmiWind v0.0.76-dev4 (24 December 2026)._

Development snapshot, 24 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.75: Waiting For The Nerevarine](RELEASE-v0.0.75.md). Previous snapshot: [v0.0.76-dev3](RELEASE-v0.0.76-dev3.md).

The fourth development snapshot of v0.0.76, and the candidate the final v0.0.76 is made from. It is about saves that
survive a change of build, scripts that reach the actors they name, people and creatures that follow, wander and fight
by the original's rules, the main quest's automated walk going further on its own, a faster build, and a Toolkit that
shows what runs and what the stale register entries hold.

- **A save made by another build keeps its characters' changes and who is dead.**
- **A script's greeting and flight settings reach the actor it names,** and a death script runs once after a load and not
  again.
- **The inventory's key line** names the action each kind of item has.
- **Standing people no longer shake in place,** guards chasing the player for a crime no longer fight each other, and the
  travel menu takes the pointer with no status bars behind it.
- **Followers keep up** by the original's distances, and people wander near their start by its rule.
- **The Seyda Neen houses have windows with depth** and the Heart of Lorkhan's shells and death light are drawn from its
  own model.
- **The main quest's automated walk goes further on its own:** more rides, a ready dagger, the death box awaited, the
  Tribunal levelling block's first rungs and paid training.
- **A build is faster:** the visibility units, the reuse of stages and the image's early checks.
- **The Toolkit header says what runs,** and the Dev Tracker has the stale entries' review and a History tab.

Its emulator presets, `AmiWind-v0.0.76-dev4-FS-UAE.fs-uae` and `AmiWind-v0.0.76-dev4-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.76-dev3

Checked by the native and Python tests and not yet seen in play.

### In the game

- **Saves of another build.** A save names its changed actor records, dead counts, levelled rolls and the player's spell
  changes by rows of the build's actor table, which another build numbers anew. A save now also carries the record ids of
  those rows, and a load of another build's save matches each row to this build's row of the same id, keeping a record
  only when its reference is in this game and still holds the same record. Before, such a load dropped them, so a body
  killed in an older build stood up again and a hurt one was whole
  (SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76). What is left out is
  named on one console line.
- **A death script runs once.** A save made with other game data laid its dead bodies down again, and the record read as
  a new death: the soul trap, an essential character's box and the death's script ran a second time (a message box of a
  Corprus script showed again after such a load). A body laid down again from a save is no new death
  (MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76).
- **Actor settings by a script.** SetHello, ModHello, SetFlee and ModFlee reach the actor: the greeting distance is the
  Hello times the game's greeting multiplier, an actor whose Hello is 0 speaks no idle line, and the Flee a fight weighs
  is the actor's own, as in OpenMW
  ([MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68](../../bugs/MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68.md)). A Hello is kept whole, up to
  65,535, where it was cut at 255
  ([ACTOR-HELLO-CLAMPED-61](../../bugs/ACTOR-HELLO-CLAMPED-61.md)).
- **A started script reads CellChanged only when the player's cell changed in that frame.** A script started by another
  script or by a dialogue answer read it as set on its first run, so a script waiting for the next cell change acted at
  once: Mehra Milo was moved to Holamayan Monastery in front of the player, and Ilnori Faustus and Therdon disabled
  themselves as their answers ended
  ([MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76](../../bugs/MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76.md)).
- **Journal topic pages keep an entry as it was said.** An answer with a define joins its topic page filled with the
  speaker's values at that moment, so a rank, a name or a race that changed since does not rewrite it
  ([JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67](../../bugs/JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67.md)). A save carries these
  copies in a new part; a save without it loads as before.
- **The inventory's key line** names the action by item kind (equip, use, drink, eat, read) and never offers equip on a
  potion, an ingredient or a book.
- **Standing people stay still.** A person turned toward the player by two rules a fraction of a degree apart, frame by
  frame, and the animation read each flip as a turn left or right and restarted it, so the census office's clerk and the
  opening's speakers shook in place. A turn is now read from the facing summed over a think (an eighth of a second), and
  a facing within two degrees is not set again
  ([STANDING-NPC-RAPID-SHAKE-73](../../bugs/STANDING-NPC-RAPID-SHAKE-73.md)). A real turn still plays once.
- **The travel menu takes the pointer.** The list of destinations of a caravaner, a shipmaster or a guild guide shows the
  menus' pointer from its first frame, lights the row under it in the original's highlight colour and rides a row that
  is clicked; a click beside the rows does nothing, and the keys work as before. The status bars, boxes and names are not
  drawn behind the list ([TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73](../../bugs/TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73.md)).
- **Followers.** The door's reach of followers and the follow's own distance are taken from feet to feet, as OpenMW's
  are; a follower runs while the player is farther than 450 original units and walks again under 325
  ([FOLLOWER-FALLS-BEHIND-ON-WALK-74](../../bugs/FOLLOWER-FALLS-BEHIND-ON-WALK-74.md)).
- **Wandering.** An actor with no path grid point within its wander distance walks to spots near its start by OpenMW's
  rule: spots hidden from its feet or beside another actor are skipped, an idle roll decides when it walks, and a walk
  ends when it side-steps, when the spot is taken or after ten think steps
  ([AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75](../../bugs/AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75.md)). A paralysed walker
  stands still and walks again when the effect ends.
- **Fights.**
  - `dbg npcattack` and `dbg fightallhostiles` with nothing in the right hand now ready the best carried weapon by the
    original's rule for an actor's weapon choice, where they fought with the fists.
  - A Paralyze on the player in god mode leaves him his evasion and block
    ([COMBAT-PARALYSED-PUNCH-66](../../bugs/COMBAT-PARALYSED-PUNCH-66.md)).
  - A fight no longer reads every model again on each frame
    ([FIGHT-FRAMES-REOPEN-MODELS-74](../../bugs/FIGHT-FRAMES-REOPEN-MODELS-74.md)), and an ask about a short base spell
    list reads nothing again after the first
    ([ACTOR-BASE-SPELL-ASK-READS-DISK-76](../../bugs/ACTOR-BASE-SPELL-ASK-READS-DISK-76.md)).
  - A person's weapon and shield wear and break, and ordinary weapons are judged for both sides by their own flags.
  - A guard chasing the player for a crime takes nobody's side, as in OpenMW, where it was counted as the player's
    companion: a second guard fighting the player no longer drew the first one into a fight against him
    ([GUARDS-FIGHT-EACH-OTHER-65](../../bugs/GUARDS-FIGHT-EACH-OTHER-65.md)). The player's first hits on his own
    followers and escorts in a fight are counted as friendly, as in the original, and the count ends with the fight.
- **Starting spells.** The rule that picks a new character's starting spells reads the effects' fixed skill and attribute
  marks and the base skills, as the original does; a Breton mage, healer or spellsword no longer starts with Feet of
  Notorgo ([PLAYER-START-SPELLS-NOT-KNOWN-61](../../bugs/PLAYER-START-SPELLS-NOT-KNOWN-61.md)).
- **Area effects and strikes.** Played checks cover a weapon's strike enchantment and a Touch spell with an area.
- **Walks.** A path run that ends blocked says who holds the link, where that one stands and how many waits it
  outlasted. The local route judges a rise between two points as the walk takes it, so the ramp up to the Dwemer bridge in
  the Hall of Centrifuge of Arkngthand can be walked; the bridge takes the room roof rule.
- **Sound.** The table of the original's sounds has a row for every place it plays one (856 rows); an item taken, a
  container's take and put, alchemy, spell and dialogue sounds are played as the original plays them, and the dialogue
  window's Goodbye plays the menus' click.
- **The Seyda Neen houses.** The two Nord window models are drawn as models again in Seyda Neen, where a flat panel had
  replaced them (25 window placements)
  ([SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76](../../bugs/SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76.md)).
- **Lights.** Every placed light of the three masters is checked against a build (21,758 on the dev2 build); the cave
  Addamasartus had been baked with none and now holds its 19 placed lights.
- **The Heart of Lorkhan.** Its four shells, the rays and glows of its death and its ten bursts are drawn from the model's
  own keys, and a shell's card covers the angle the ball covers from the view
  ([HEART-EFFECT-SHELLS-OPAQUE-64](../../bugs/HEART-EFFECT-SHELLS-OPAQUE-64.md),
  [HEART-DEATH-LIGHT-BURST-MISSING-72](../../bugs/HEART-DEATH-LIGHT-BURST-MISSING-72.md)).

### The automated playthrough and the debug tools

- **The main quest goes further on its own.**
  - The rides of rungs 30 to 33 (two boats, the guild guide and the silt strider) read the purse before and after, and the
    fare is judged by the gold that left it.
  - The census office's dagger is readied before the first road leg, so the walk to Balmora no longer meets its first
    creature bare-handed.
  - The quest macros wait up to 30 seconds for the death box after a death and report the screen they find; the verdict
    names the outcome (MACRO-DEATH-CHECK-BEFORE-BOX-76).
  - Rung 26's kept save is checked for the three Levitation potions, so a save from a shortcut chain is refused
    ([LADDER-START-SAVE-FROM-SHORTCUT-CHAIN-76](../../bugs/LADDER-START-SAVE-FROM-SHORTCUT-CHAIN-76.md)).
  - The Tribunal ladder has its levelling block: levels 2 to 9 by the player's own jumps, then five paid lessons of Light
    Armor, each judged by the price taken, the skill raised and two hours passed; a side run with the stats gym is
    marked as assisted and never as played.
  - A quest fight passes only on the player's own kill, which the engine now names under `dbg events death`, and a
    quest cast passes only on its effect read on the player (QUEST-VERDICT-FIGHT-KILLER-UNREAD-76,
    QUEST-VERDICT-CAST-EFFECT-UNREAD-76).
  - The chain check reads, at every kept save, what the next rung's start needs, so a hand-over that keeps too little is
    refused before the next rung runs (MSQ-HANDOVER-KEEPS-UNKEPT-76).
  - Macros for the Hand-to-hand lesson paid to Hasphat Antabolis, for escorting Tarvyn Faren to Pelagiad, for a paralysed
    walker, for a strike's area and for the Touch spell's area, for the census office entered again from its courtyard
    ([CENSUS-COURTYARD-REENTRY-CRASH-68](../../bugs/CENSUS-COURTYARD-REENTRY-CRASH-68.md), with a native check of that
    route), for the travel menu's pointer and for standing people's facing.
- **Debug readouts.** `dbg inventory keys` reads the inventory's key line back per item kind. `dbg savecheck` and the
  save ancestry record the kind of debug command that stood in for play, so a save made with one is counted as a rung not
  played.
- **The script browser's files are stored on the image under names the image takes** (a hash of the name when it is over
  30 bytes), where the v0.0.76-dev3 build stopped after its whole world was built
  (IMAGE-SCRIPT-NAMES-OVER-30-76).

### The builder and the Toolkit

- **Visibility units are keyed by what their sight lines read.** A ground change in a frame made all 64 of its units
  again; the v0.0.76-dev3 build made 64,620 of them and its visibility rows ran 5 h 25 min
  ([BUILD-CHIM-PVS-FULL-RECOMPUTE-HOURS-76](../../bugs/BUILD-CHIM-PVS-FULL-RECOMPUTE-HOURS-76.md)).
- **Reuse.** A stage after one with other outputs is kept when it read none of the files that differ, and the unit caches
  and stage keys take the units stored before the reduction memo
  ([BUILD-ACTOR-METHODS-REBAKE-SHARED-SCENE-TREE-76](../../bugs/BUILD-ACTOR-METHODS-REBAKE-SHARED-SCENE-TREE-76.md),
  RESIDENT-BAKE-VIVEC-COST-59).
- **Early checks.** The image step's checks of the checkout's own files run before the first stage, not after the world.
  The reuse planner's order of runs started in the same second is fixed.
- **Toolkit header.** The right end of the header says what runs now: a build with its stage and time left, a gate, the live
  sessions, a playtest; the page buttons carry a dot while their page has something running.
- **Dev Tracker.** A register folder given to it reads its own archives. The stale review opens from a button and every
  judged entry carries a mark that never reads as a fix; a History tab lists what was done on the proposals. A stale-signals
  report is written by tools/stale_hunter.py, and the register's archives are kept in their own files.
- **Gate tests.** The wrapper cost test measures without the waits for a CPU, and the reduction memo's prediction test judges
  against the code before it.
- **Documents.** The sound parity page, the light sources page, the model reduction page's window section and the scripted
  actors page are new or longer.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75](RELEASE-v0.0.75.md#in-game-checklist-for-this-release),
[v0.0.76-dev1](RELEASE-v0.0.76-dev1.md#in-game-checklist-for-this-snapshot),
[v0.0.76-dev2](RELEASE-v0.0.76-dev2.md#in-game-checklist-for-this-snapshot) and
[v0.0.76-dev3](RELEASE-v0.0.76-dev3.md#in-game-checklist-for-this-snapshot) stand. Also:

- **Saves.** Load a save made by v0.0.76-dev3 or earlier: a creature killed before the save stays dead and a hurt one
  stays hurt; the console names anything left out.
- **A death script.** Kill Dagoth Gares, save, load: his message box does not show again.
- **Seyda Neen.** Stand in front of the houses at an angle and close up (exterior, Seyda Neen): the windows have depth.
- **Mehra Milo.** Start the Holamayan errand and change cells: she is moved only when you leave the cell, not in front of you.
- **Followers.** Walk a long way with a follower and through a door: it keeps up and passes the door with you at about
  800 units.
- **People that wander.** Watch a person with no path grid near their start: they walk to spots near it and stop at a
  blocked one.
- **Hello.** Set an actor's Hello with a script, then walk up to it: it greets at the new distance; at 0 it speaks no
  idle line.
- **The inventory.** Open the Weapons, Potions, Ingredients and Books tabs: the key line names equip only on gear and
  drink on a potion.
- **Standing people.** Talk to the census office's clerk and watch the Imperial Guard by Fargoth's house in Seyda Neen:
  neither shakes in place.
- **The travel menu.** Ask a silt strider's caravaner for travel: the pointer shows over the list at once, the row under
  it lights, a click on a row rides it and no status bars show behind the list.
- **The census office.** Leave it by its back door into the courtyard and go in again, twice: the game goes on.
- **Guards.** Commit a crime in Seyda Neen and resist two guards: they both fight the player and never each other.
- **The Heart of Lorkhan.** At the end session's place in front of the Heart, look at its shells and its death light.
- **Addamasartus.** Enter the cave: its room has light from its 19 placed lights.
- **Starting spells.** Make a Breton mage: Feet of Notorgo is not among the spells.
- **The automated walk.** Play the main quest's macros from the opening to the rides of rungs 30 to 33: neither a
  teleport nor a debug step is used.

## Known in this build

The Known lists of [v0.0.75](RELEASE-v0.0.75.md#known-in-this-build),
[v0.0.76-dev1](RELEASE-v0.0.76-dev1.md#known-in-this-build),
[v0.0.76-dev2](RELEASE-v0.0.76-dev2.md#known-in-this-build) and
[v0.0.76-dev3](RELEASE-v0.0.76-dev3.md#known-in-this-build) stand, except for the changes of this snapshot to test. Also open:

- The creature and character models are not repaired yet: they still ship as an exception to the model shape check, and
  their shape checks still only warn, as since v0.0.72
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- The main quest is not yet played to its end in the honest automated run; the run on this build comes after it is built.
- The changes of this snapshot are not seen in play yet.
