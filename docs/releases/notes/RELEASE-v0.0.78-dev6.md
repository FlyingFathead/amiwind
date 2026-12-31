# AmiWind v0.0.78-dev6 (in development)

_Last updated with AmiWind v0.0.78-dev6 (31 December 2026)._

Development snapshot, 31 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.77: And The Seventh Brings Return](RELEASE-v0.0.77.md). Previous snapshot:
[v0.0.78-dev5](RELEASE-v0.0.78-dev5.md).

The sixth development snapshot of v0.0.78, "Vivec Arena Is Open". It is about the player that is a program: the one that
plays the main quest by itself, and the one that fights over the serial link. The weapon in the hand is repaired too.

- **First person:**
  - A weapon, shield or light in the hand no longer loses the part nearest to the eye. A long axe head lost a blade,
    with a straight edge inside the picture ([HELD-WEAPON-NEAR-CUT-78](../../bugs/HELD-WEAPON-NEAR-CUT-78.md)). The
    longest weapons still reach past the top of the picture.
  - The hands and the weapon hold still by default. The swaying style, AmiWind groove, stays under Options, Controls,
    Weapon sway. A setting saved by an earlier version changes to still hands once: whoever likes the groove picks it
    again, and that choice stays.
- **The automated playthrough of the main quest:**
  - A walk to a person follows them when they walk on. On the prison ship the guard goes up to the deck; the walk now
    comes up after him, where it used to turn back and end below him.
  - A walk that would end under or over the person takes the way to their own floor.
  - A path point that lies inside the slope of a staircase or a ramp counts when the player stands on it. In the Balmora
    Guild of Fighters the walk down to Hasphat Antabolis stopped at such a point. The stairs themselves are unchanged,
    and so is the player's own walking.
  - The road into Balmora follows a new route of the library, and the rest, the bandits and the crank at Arkngthand are
    each taken in the order they need. Where an enemy that keeps its distance refuses the rest, the player goes back down
    the road and rests there. The Hall of Centrifuge is crossed to the puzzle box.
- **The serial console (experimental, off by default):**
  - `dbg playstate line` prints the fight as one line, once or one to five times a second: both fighters' health, where
    the opponent is and what it is doing, whether a blow would land on it now, and how far the body can go to each side
    with what stands there ([the fight in one line](../../EXPERIMENTAL-SERIAL.md#the-fight-in-one-line)).
  - A move that goes nowhere for a quarter of a second answers with one line, BLOCKED, that says what is in the way.
- **Debug:** `dbg inventory wear` refused for an item that cannot be put on no longer leaves a second copy of the worn
  item in the save.
- **The engine's check for the 68060:** a build is refused when an instruction the 68060 lacks stands in any case of a
  jump table. The check missed two forms of such tables; the engine itself had none there.

## Needs 32 MB Fast RAM

As in dev5, the game needs at least 32 MB of Fast RAM; both emulator presets have it.

## In-game checklist for this snapshot

- A two-handed axe held ready in first person: both blades are there up to the edge of the picture, with either sway style
  and in a swing.
- The hands hold still after an update from an earlier version; AmiWind groove chosen in the options is kept over a
  restart.
- With the serial link on, in an Arena practice fight: `dbg playstate line 4` prints four lines a second, and walking
  into the pit's wall gives a BLOCKED line that names the wall.
- Everything in the [dev5 checklist](RELEASE-v0.0.78-dev5.md#in-game-checklist-for-this-snapshot) still stands.

## Known in this build

- The automated playthrough has not played the main quest from its start to its end in one go. How far each step has been
  played, with and without help, is on [the main quest: tries and outcomes](../../macros/quest-main.md).
- A spell that the target resists shows no message
  ([SPELL-RESISTED-NO-MESSAGE-78](../../bugs/SPELL-RESISTED-NO-MESSAGE-78.md)).
- The serial link has been used on emulated Amigas only, not yet on a real Amiga or over a real cable.
- The Known list of [v0.0.78-dev5](RELEASE-v0.0.78-dev5.md#known-in-this-build) stands unchanged.
