# AmiWind v0.0.78-dev2 (in development)

_Last updated with AmiWind v0.0.78-dev2 (30 December 2026)._

Development snapshot, 30 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.77: And The Seventh Brings Return](RELEASE-v0.0.77.md). Previous snapshot:
[v0.0.78-dev1](RELEASE-v0.0.78-dev1.md).

The second development snapshot of v0.0.78, "Vivec Arena Is Open". The game is the same as in dev1. This snapshot
changes how the builder records which version it is working on, so that a version change no longer leaves an older
version line behind in its own records.

- **The working version record (builder):** the record of the version being worked on has one schema and one writer.
  A publish writes it once, under its own lock, and reads it back before the publish counts: the commit, the version,
  the record's checksum and the publication journal must agree, and an interrupted publication can be resumed instead
  of being written again. A record that disagrees with the tree is refused.

## Needs 32 MB Fast RAM

As in dev1, the game needs at least 32 MB of Fast RAM; both emulator presets have it.

## In-game checklist for this snapshot

- Nothing new in play: the game is the dev1 game. Everything in the
  [dev1 checklist](RELEASE-v0.0.78-dev1.md#in-game-checklist-for-this-snapshot) still stands.

## Known in this build

The Known list of [v0.0.78-dev1](RELEASE-v0.0.78-dev1.md#known-in-this-build) stands unchanged. Among it:

- `dbg ver` shows no build line yet
  ([DBG-VER-BUILD-LINE-NEVER-WRITTEN-78](../../bugs/DBG-VER-BUILD-LINE-NEVER-WRITTEN-78.md)).
- The serial debug link's short commands still send more bytes than they need
  ([SERIAL-CONSOLE-ROUNDTRIP-SLOW-78](../../bugs/SERIAL-CONSOLE-ROUNDTRIP-SLOW-78.md)).
- The creature and character models still ship as an exception to the model shape check
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
