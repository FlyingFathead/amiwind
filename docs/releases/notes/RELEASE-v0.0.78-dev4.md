# AmiWind v0.0.78-dev4 (in development)

_Last updated with AmiWind v0.0.78-dev4 (30 December 2026)._

Development snapshot, 30 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.77: And The Seventh Brings Return](RELEASE-v0.0.77.md). Previous snapshot:
[v0.0.78-dev3](RELEASE-v0.0.78-dev3.md).

The fourth development snapshot of v0.0.78, "Vivec Arena Is Open". The game can now be played from another computer over
the serial link: keys held together, mouse blows and turns, and a readout of what is happening. Practice fights in the
Vivec Arena can be fought that way.

- **Playing over the serial link (experimental, off by default):**
  - `dbg sendkeycombo` holds several keys at once for a set time, through your own key bindings. `SHIFT+W 1500` runs for a
    second and a half. Every key comes up again: on time, on `release`, or when the link closes, a window opens or the
    map changes.
  - `dbg sendmouse` clicks or holds a mouse button and moves the mouse, so a blow can be struck and the view turned.
  - `dbg playstate` prints the player's health, magicka, fatigue, place and facing, what the crosshair is on, and up to
    four foes with their health, distance and bearing.
  - A practice fight in the Arena against the computer (`dbgmode arenapit`) keeps the link open. A duel between two
    machines closes it, and it stays closed after the duel until you set it again.
- **Arena practice fights:**
  - With a weapon loadout on, the hands, the weapon box, the sounds and the blows are the loadout's. Before, they
    followed the character's own gear.
  - The character's own weapon, shield, lockpicks and spells are not used, worn down or put away by a practice fight.
  - The wait between two taunts is a setting, `aw_arena_taunt_seconds`: 5 seconds by default, 5 to 60 allowed.
- **Automatic walks and routes:**
  - A walk to a door ends where the door can be used. At Arkngthand's outer door it stopped a few steps short.
  - Two routes join the library, from Caius Cosades' house and from the Guild of Mages in Balmora to Arkngthand.
  - A route recording that reaches its limit is marked full, so the saved file can be read back.
- **Gameplay recordings:** `tools/awr_read.py` lists what was played in a recording.
- **The Toolkit's Serial page (experimental):** Earlier, Later and Latest page through a log on whole lines, also while it
  is still being written.
- **The Pi boot image:** the emulated serial port answers on the Pi itself only, not on the network.

## Needs 32 MB Fast RAM

As in dev3, the game needs at least 32 MB of Fast RAM; both emulator presets have it.

## In-game checklist for this snapshot

- `dbgmode arenapit`, then a weapon loadout: the weapon and shield of the loadout are in the hands and in the weapon box.
  After the fight, your own gear is as it was.
- Taunts on T: a new one after 5 seconds.
- `dbg goto waypoint caius_to_arkngthand run path` from Caius Cosades' house in Balmora: the walk ends at the outer door
  of Arkngthand, close enough to open it. The road is dangerous: bring a weapon.
- With the serial link on: `dbg sendkeycombo SHIFT+W 1500` runs and stops by itself; `dbg playstate` prints its lines.
- Everything in the [dev3 checklist](RELEASE-v0.0.78-dev3.md#in-game-checklist-for-this-snapshot) still stands.

## Known in this build

- The serial link has been used on emulated Amigas only, not yet on a real Amiga or over a real cable.
- The Pi's emulated serial port has not been tried on a Pi yet.
- A new character without a weapon does not survive the road to Arkngthand: Snowy Granius waits on the bridge before it.
- The Known list of [v0.0.78-dev3](RELEASE-v0.0.78-dev3.md#known-in-this-build) stands unchanged. Among it:
  - `dbg ver` shows no build line yet
    ([DBG-VER-BUILD-LINE-NEVER-WRITTEN-78](../../bugs/DBG-VER-BUILD-LINE-NEVER-WRITTEN-78.md)).
  - The serial debug link's short commands still send more bytes than they need
    ([SERIAL-CONSOLE-ROUNDTRIP-SLOW-78](../../bugs/SERIAL-CONSOLE-ROUNDTRIP-SLOW-78.md)).
  - The creature and character models still ship as an exception to the model shape check
    ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
