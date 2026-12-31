# AmiWind v0.0.78-dev5 (in development)

_Last updated with AmiWind v0.0.78-dev5 (30 December 2026)._

Development snapshot, 30 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.77: And The Seventh Brings Return](RELEASE-v0.0.77.md). Previous snapshot:
[v0.0.78-dev4](RELEASE-v0.0.78-dev4.md).

The fifth development snapshot of v0.0.78, "Vivec Arena Is Open". It repairs what the first long sessions over the serial
link, the practice fights and the road to Arkngthand showed.

- **Fighters on bridges:** a fighter who starts a fight from a bridge, a deck, a quay or a rock far from you waits on it
  until you come near, and then walks over it to you. Before, he was set on the ground below at his first step: Snowy
  Granius, on the Dwemer bridge before Arkngthand, could then not be reached, and could not reach you.
- **Practice loadouts (`dbg combat loadout`, `dbgmode arenapit`):**
  - A loadout with a shield puts your own torch or lantern away while the shield is held. The shield blocked before, but
    the torch was drawn in its place. The light key says why the light stays away.
  - A loadout without a shield keeps your light, or puts it away for a weapon that needs both hands: the loadout's
    weapon decides, not the one you wear.
  - A loadout set before you enter the Arena comes back when you leave it.
  - A loadout typed during an Arena fight is refused, so a fighter who is down stays down.
- **The serial console (experimental, off by default):** a burst of output larger than the link can keep ended the whole
  session. The console now says that lines are missing, marks the place in the saved log and goes on.
- **The Toolkit's Serial page (experimental):**
  - A page that was reloaded or closed gets its running session back: after ten seconds of silence the helper prints a
    new code.
  - When the link fails after the game took a command, the page says that the command was accepted, so it is not sent
    twice.
  - The page names the character that a command may not hold, and shows that more output has arrived while it is paused.
- **The Pi boot image:** the emulated serial port can be a USB serial adapter, for a null-modem cable to another machine.
  The start waits until the adapter is plugged in.
- **The builder:** the game map is made again when one of the files it is made from changes, and no longer when only a
  page's data does.

## Needs 32 MB Fast RAM

As in dev4, the game needs at least 32 MB of Fast RAM; both emulator presets have it.

## In-game checklist for this snapshot

- Carry a lit torch and a sword, then `dbg combat loadout sword_shield`: the steel shield is on the arm and the torch is
  away. `dbg combat loadout off`: your sword and the burning torch are back.
- On the road to Arkngthand: Snowy Granius is on the bridge before the ruin, not under it, and the fight takes place on
  the bridge. Bring a weapon and full health.
- With the serial link on: a command with very long output leaves a line about missing output, and the next command
  works.
- Everything in the [dev4 checklist](RELEASE-v0.0.78-dev4.md#in-game-checklist-for-this-snapshot) still stands.

## Known in this build

- The serial link has been used on emulated Amigas only, not yet on a real Amiga or over a real cable.
- The Pi's emulated serial port has not been tried on a Pi yet, with the loopback address or with an adapter.
- A new character without a weapon does not survive the road to Arkngthand: Snowy Granius waits on the bridge before it.
- The Known list of [v0.0.78-dev4](RELEASE-v0.0.78-dev4.md#known-in-this-build) stands unchanged. Among it:
  - `dbg ver` shows no build line yet
    ([DBG-VER-BUILD-LINE-NEVER-WRITTEN-78](../../bugs/DBG-VER-BUILD-LINE-NEVER-WRITTEN-78.md)).
  - The serial debug link's short commands still send more bytes than they need
    ([SERIAL-CONSOLE-ROUNDTRIP-SLOW-78](../../bugs/SERIAL-CONSOLE-ROUNDTRIP-SLOW-78.md)).
  - The creature and character models still ship as an exception to the model shape check
    ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
