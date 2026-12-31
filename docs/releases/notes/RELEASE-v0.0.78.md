# AmiWind v0.0.78: Vivec Arena Is Open

_Last updated with AmiWind v0.0.78 (31 December 2026)._

Release, 31 December 2026. Running on CHIM Engine v0.2.2. Previous release: [v0.0.77: And The Seventh Brings Return](RELEASE-v0.0.77.md).
Made from the sixth snapshot of the version. The main changes are a first two-player duel in the Vivec Arena over a
null-modem serial cable (experimental), a serial link that another computer can play over (experimental), an automated
playthrough that reaches further, weapons in first person that keep the part nearest to the eye, and changes to the
inventory, combat, the title menu and networking. The six snapshots are [v0.0.78-dev1](RELEASE-v0.0.78-dev1.md),
[dev2](RELEASE-v0.0.78-dev2.md), [dev3](RELEASE-v0.0.78-dev3.md), [dev4](RELEASE-v0.0.78-dev4.md),
[dev5](RELEASE-v0.0.78-dev5.md) and [dev6](RELEASE-v0.0.78-dev6.md). The emulator presets are
`AmiWind-v0.0.78-FS-UAE.fs-uae` and `AmiWind-v0.0.78-WinUAE.uae`, both with 32 MB of Fast RAM.

## What v0.0.78 is

The version is about the two-player Vivec Arena duel and the networking it needs, and about the player that is a program:
the automated playthrough of the main quest and fights fought over the serial link. No space is new. The
[roadmap](../../ROADMAP.md) follows it.

32 MB of Fast RAM is required. The duel between two games over a null-modem cable, and the serial link as a whole, are
experimental and off until the player asks for them. They have been used between emulated Amigas; not yet on a real Amiga
or over a real cable. The duel over TCP/IP is not offered as working.

The changes are checked by the native and Python tests. What has been seen in play is listed below; the rest is changed
and not yet seen in play.

## New

### The Vivec Arena duel (experimental, off by default)

- `aw_pit host` on one machine and `aw_pit join` on the other start a duel over a null-modem serial cable (also listed as
  `dbg duel host` and `dbg duel join`). The cable warning comes first, with Cancel selected. It needs AmigaOS to be able to
  open `serial.device` ([the serial link](../../EXPERIMENTAL-SERIAL.md)).
- The duel is fought to its end between two complete games. Both screens show and sound the fight: your own sword and arm,
  the other fighter winding up, striking, reeling and falling, the hit's sound and red flash, both health bars and the
  taunts in a box with their voice.
- In an Arena fight T taunts, with a line of the player's own race and sex. The inventory, stats and magic windows pause
  nothing; the journal, the map, Wait, Rest, New, Save and Load are refused with a box, and Always use best attack is left
  out of the duel.
- A quick attack tap by the other player still swings once, and a duel map that is started again hands your own weapon
  back to the single-player game.
- `tools/pit_client.py` plays the other side of the cable from a PC.

### Arena practice fights

- A weapon loadout is really held: the hands, the weapon box, the sounds and the blows are the loadout's, and the
  character's own gear is neither used nor worn down. A loadout with a shield puts a carried torch or lantern away while
  the shield is held, a loadout set before an Arena visit comes back after it, and a loadout typed during an Arena fight is
  refused.
- The wait between two taunts is a setting, `aw_arena_taunt_seconds`: 5 seconds by default, 5 to 60 allowed.

### The game

- **First person:** a weapon, shield or light in the hand no longer loses the part nearest to the eye, as a long axe head
  lost a blade ([HELD-WEAPON-NEAR-CUT-78](../../bugs/HELD-WEAPON-NEAR-CUT-78.md)). The longest weapons still reach past the
  top of the picture. The hands hold still by default, and the swaying style stays in the options (Controls, Weapon sway).
  A setting saved by an earlier version changes once: whoever likes the swaying style picks it again.
- **The inventory:** sort buttons, and stolen items marked (Options, Additional AmiWind settings, Quality of Life, Mark
  stolen items).
- **Combat:** Always use best attack is off by default again, so a swing follows the direction of movement. A setting saved
  by an earlier version is set to off once.
- **Dropping items:** a drop says what was dropped and plays no use sound; potions and ingredients drop silently.
- **The title menu:** Exit game is the last row, Extras above it.
- **Bodies:** a body is searched as long as its actor is dead.
- **The journal and the stats window:** topic pages list the topics of earlier entries too, and a custom class shows its
  name.
- **Fighters on bridges:** a fighter who starts a fight from a bridge, a deck or a quay far from you waits there and walks
  over it to you, where he used to be set on the ground below.

### Networking

TCP/IP starts only when a network game asks for it, a failed network start or server lookup no longer ends the game, and
quitting closes every connection. The duel over TCP/IP is not offered as working ([networking](../../NETWORKING.md)).

### The serial link and the Toolkit (experimental, off by default)

- A script can be staged on the Amiga and read back without being run, an approved macro can be copied off it, and
  `tools/aw_serial.py bridge` gives one local two-way terminal on the same computer, with a timeline of every step.
  `aw_serial_poll 0` to `4` sets how often the game serves the link (2 by default).
- Another computer can play over the link: `dbg sendkeycombo` holds keys together, `dbg sendmouse` clicks, strikes and
  turns, `dbg playstate` prints the player's state and the foes, and `dbg playstate line` prints a fight as one line, up to
  five times a second ([the fight in one line](../../EXPERIMENTAL-SERIAL.md#the-fight-in-one-line)). A move that goes
  nowhere answers with a line that says what is in the way. A practice fight in the Arena keeps the link open; a duel
  between two machines closes it.
- A burst of output larger than the link can keep no longer ends the session, and a command still queued when the link is
  disconnected is cancelled before it is sent.
- The Toolkit has a Serial tab that shows the link of an emulated Amiga or of one on a Linux serial adapter, with logs that
  page in whole lines; a reloaded page takes over its running session with a new code
  ([the Toolkit](../../AMIWIND_TOOLKIT.md)).
- The Pi boot image's emulated serial port answers on the Pi itself only, or can be a USB serial adapter for a null-modem
  cable to another machine.

### The automated playthrough

- A walk to a person follows them when they walk on and goes to the floor or deck they stand on, and a path point that
  lies inside the slope of a staircase or ramp counts when the player stands on it.
- A walk to a door ends where the door can be used. Two routes join the library, from Caius Cosades' house and from the
  Guild of Mages in Balmora to Arkngthand. The road into Balmora follows a new route, and the rest, the bandits and the
  crank at Arkngthand are taken in the order they need.
- A recording of a route that reaches its limit is marked full, so its file reads back, and `tools/awr_read.py` lists what
  was played in a gameplay recording.

### Debug and the builder

- `dbg inventory wear` refused for an item that cannot be put on no longer leaves a second copy of the worn item.
- The record of the version being worked on has one schema and one writer, the game map is made again when a file it is
  made from changes and only then, and the engine check for the 68060 reads every case of a jump table.

## Seen in play, and not yet

**The automated playthrough** uses the player's own keys and windows and a character set up by its script:

- **Without help:** one character went from a new game to the Dwemer puzzle box in Arkngthand in one sitting of about 23
  minutes, on v0.0.78-dev6 on 31 December 2026. It walked the roads, bought its axe and a healing potion, won its six
  fights and rested when it was hurt. In the Hall of Centrifuge it stepped off the edge of the upper ramp, fell to the
  lower floor with 17 of its 55 health left, and drank the potion. At six points it saved its game and loaded that save
  again at once; it never went back to an earlier one. A character before it, the same day, needed three sittings.
- **With debug help:** most steps from there to the cure of corprus, one at a time, and the ending in one run.
- Most steps between the cure and the ending have no recorded run. The main quest has never been played from start to end
  in one go. Every step and the recorded tries: [the main quest: tries and outcomes](../../macros/quest-main.md).

The rest beside the crank of Arkngthand is seen in play: the character of that run rested three hours there, healed to
full health, turned the crank and entered the Hall. Walking back down the road when no rest is offered there has not been
seen in play.

**First person:** ten melee weapons were held and swung on the dev6 engine with the dev5 image, and a mace with a shield, a
longbow and a steel crossbow were held. The battle axe and the claymore were filmed before and after the repair, the axe in
both hand styles, and the maintainer has confirmed the axe. In the run without help, Snowy Granius was fought and beaten on
the bridge before Arkngthand.

**The duel** was fought from its first step to the winning blow between two emulated Amigas with their serial ports joined,
and both agreed on the result. Two Arena practice fights were also played and won over the serial link, on an emulated
Amiga.

These have not been seen in play on this version yet:

- bows, crossbows and the two Dwarven darts while they are fired;
- the hands holding still after an update from an earlier version, and the swaying style kept over a restart;
- the inventory's sort buttons and stolen marks, a drop's line and sound, and a body searched twice;
- leaving a duel by losing or with Esc while a weapon of your own is in hand.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM, and both emulator presets are set to it. With less memory parts of the game run, but
that is below the requirement.

## In-game checklist for this release

The checklists of [v0.0.77](RELEASE-v0.0.77.md#in-game-checklist-for-this-release),
[v0.0.78-dev1](RELEASE-v0.0.78-dev1.md#in-game-checklist-for-this-snapshot),
[dev3](RELEASE-v0.0.78-dev3.md#in-game-checklist-for-this-snapshot),
[dev4](RELEASE-v0.0.78-dev4.md#in-game-checklist-for-this-snapshot),
[dev5](RELEASE-v0.0.78-dev5.md#in-game-checklist-for-this-snapshot) and
[dev6](RELEASE-v0.0.78-dev6.md#in-game-checklist-for-this-snapshot) stand. The first checks to make:

- Fire a crossbow and throw a Dwarven dart in first person: no part of the weapon is cut away.
- Sort the inventory, drop a weapon and a potion and listen, and search a body twice.
- `dbgmode arenapit` with a weapon loadout: the loadout's weapon and shield are in the hands and the weapon box.
- The duel on two machines: `aw_pit host` and `aw_pit join`, then swings, hits, health bars, taunts on T and the fall on
  both screens, with the same result.

## Known in this build

The Known list of [v0.0.77](RELEASE-v0.0.77.md#known-in-this-build) stands, except for the changes of this version that
are to be tested. Also open:

The duel and the serial link:

- The duel and the serial link have been used on emulated Amigas only, not yet on a real Amiga or over a real cable. The
  duel's memory, frame time and input delay are not measured.
- The duel shows no blocking pose: the arena's fighter model has none. A beaten fighter lies below the winner's view, so
  look down to see the body.
- The serial link's short commands still send more bytes than they need, and the live times of the new poll modes are not
  measured ([SERIAL-CONSOLE-ROUNDTRIP-SLOW-78](../../bugs/SERIAL-CONSOLE-ROUNDTRIP-SLOW-78.md)).
- The Pi's emulated serial port has not been tried on a Pi yet, with the loopback address or with an adapter.

The game and the playthrough:

- The creature and character models are not repaired yet: they still ship as an exception to the model shape check, and
  their shape checks still only warn, as since v0.0.72
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- The longest weapons still reach past the top of the picture in first person.
- The automated walk can still step off a ledge onto a lower floor and lose health there, seen twice on the upper ramp of
  the Hall of Centrifuge ([WALK-FALLS-OFF-RAMP-EDGE-78](../../bugs/WALK-FALLS-OFF-RAMP-EDGE-78.md)); and it does not find
  a way that needs a planned drop ([GOTO-NO-DROP-TO-LOWER-FLOOR-76](../../bugs/GOTO-NO-DROP-TO-LOWER-FLOOR-76.md)).
- A spell that the target resists shows no message
  ([SPELL-RESISTED-NO-MESSAGE-78](../../bugs/SPELL-RESISTED-NO-MESSAGE-78.md)).
- Ghosts, and anyone under a Chameleon or Invisibility effect, are drawn solid instead of see-through; the effect counts in
  fights, crime and sneaking ([ACTOR-CHAMELEON-DRAWN-SOLID-78](../../bugs/ACTOR-CHAMELEON-DRAWN-SOLID-78.md)).
- The road to Arkngthand is dangerous for a new character without a weapon: Snowy Granius waits on the bridge before it.
- The main quest has not been played by the automated playthrough from its start to its end in one go.
- `dbg ver` shows no build line yet
  ([DBG-VER-BUILD-LINE-NEVER-WRITTEN-78](../../bugs/DBG-VER-BUILD-LINE-NEVER-WRITTEN-78.md)).
- The changes for the line a drop says, a drop's sound, searching a body again and a custom class's name are not yet
  confirmed in play ([DROP-NAME-ONLY-BOX-78](../../bugs/DROP-NAME-ONLY-BOX-78.md),
  [DROP-PLAYS-USE-SOUND-78](../../bugs/DROP-PLAYS-USE-SOUND-78.md),
  [CORPSE-LOOT-ONCE-ONLY-78](../../bugs/CORPSE-LOOT-ONCE-ONLY-78.md),
  [STATS-CUSTOM-CLASS-DASH-78](../../bugs/STATS-CUSTOM-CLASS-DASH-78.md)).
- Also open in the bug tracker: the journal's topics index after an imported save
  ([JOURNAL-TOPICS-NOT-FROM-SAVED-ENTRIES-78](../../bugs/JOURNAL-TOPICS-NOT-FROM-SAVED-ENTRIES-78.md)), the page arrows of
  the body and container windows ([BODY-WINDOW-ARROWS-PLACED-78](../../bugs/BODY-WINDOW-ARROWS-PLACED-78.md)), a Dremora
  drawn with its joints apart or staying on a rock in a fight
  ([DREMORA-JOINTS-APART-78](../../bugs/DREMORA-JOINTS-APART-78.md),
  [DREMORA-STUCK-ON-ROCK-78](../../bugs/DREMORA-STUCK-ON-ROCK-78.md)), the frame rate in the Daedric ruins
  ([DAEDRIC-RUINS-FRAME-RATE-78](../../bugs/DAEDRIC-RUINS-FRAME-RATE-78.md)), seams in the player's body with the Umbra
  sword held ([PLAYER-FP-BODY-SEAMS-UMBRA-78](../../bugs/PLAYER-FP-BODY-SEAMS-UMBRA-78.md)) and a step between 34 and 35
  units that is not climbed from a standstill
  ([STEP-RISER-34-TO-35-NOT-CLIMBED-78](../../bugs/STEP-RISER-34-TO-35-NOT-CLIMBED-78.md)).

The size:

- The disk image is about 3.9 GB: the converted files are not packed, and many models are stored again for every tilt
  they stand at. A smaller installation is planned for v0.0.79. The growth of the outdoor world's sector stores in v0.0.76 is still unexplained
  ([CHIM-SECTOR-STORES-GROWTH-016GIB-76](../../bugs/CHIM-SECTOR-STORES-GROWTH-016GIB-76.md)).
