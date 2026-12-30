# AmiWind v0.0.78-dev3 (in development)

_Last updated with AmiWind v0.0.78-dev3 (30 December 2026)._

Development snapshot, 30 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.77: And The Seventh Brings Return](RELEASE-v0.0.77.md). Previous snapshot:
[v0.0.78-dev2](RELEASE-v0.0.78-dev2.md).

The third development snapshot of v0.0.78, "Vivec Arena Is Open". The two-player Vivec Arena duel over a null-modem
serial cable now runs between two complete games: two emulated Amigas with their serial ports joined fought it from the
first step to the winning blow, and both agreed on the result. Both players also see and hear the fight now. It has not
been played on two real Amigas or over a real cable yet.

- **The Vivec Arena cable duel (experimental, off by default):**
  - The duel starts and is fought to its end. Before, it stopped in its first step, because the guest was measured as
    standing on top of the other fighter's body.
  - Your own sword and arm swing, and the other fighter winds up, strikes, reels when hit and falls when beaten.
  - A blow has its sound and the red flash of a hit, both health bars go down, and a taunt on T is spoken and shown in
    a box on both screens.
  - A duel map that is started again hands your own weapon back to the single-player game afterwards.
- **The serial debug link and the Toolkit's Serial page (experimental, off by default):** a command still waiting in the
  queue when the link is disconnected is cancelled before it is sent, and the page says so. Before, it was dropped
  without a word.

## Needs 32 MB Fast RAM

As in dev2, the game needs at least 32 MB of Fast RAM; both emulator presets have it.

## In-game checklist for this snapshot

- The duel on two machines: `aw_pit host` on one, `aw_pit join` on the other, **Cable connected** on both. Swings, hits,
  health bars, taunts on T and the fall show and sound on both screens; the result is the same on both.
- After a duel, won, lost or left with Esc: your own weapon, view and health are as they were in the single-player game.
- Everything in the [dev1 checklist](RELEASE-v0.0.78-dev1.md#in-game-checklist-for-this-snapshot) still stands.

## Known in this build

- The duel shows no blocking pose: the arena's fighter model has none. A beaten fighter lies below the winner's view, so
  look down to see the body.
- Leaving a duel by losing or with Esc while a weapon of your own is in hand is checked by tests, not yet seen in play.
- The rest of the Known list of [v0.0.78-dev1](RELEASE-v0.0.78-dev1.md#known-in-this-build) stands unchanged. Among it:
  - `dbg ver` shows no build line yet
    ([DBG-VER-BUILD-LINE-NEVER-WRITTEN-78](../../bugs/DBG-VER-BUILD-LINE-NEVER-WRITTEN-78.md)).
  - The serial debug link's short commands still send more bytes than they need
    ([SERIAL-CONSOLE-ROUNDTRIP-SLOW-78](../../bugs/SERIAL-CONSOLE-ROUNDTRIP-SLOW-78.md)).
  - The creature and character models still ship as an exception to the model shape check
    ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
