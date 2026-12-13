# AmiWind v0.0.73-dev10 (in development)

_Last updated with AmiWind v0.0.73-dev10 (13 December 2026)._

Development snapshot, 13 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release: [v0.0.72: On
The Roadmap Again](RELEASE-v0.0.72.md).

The tenth development snapshot of v0.0.73, Enchant, Automate And Repair. It carries the changes of
[v0.0.73-dev1](RELEASE-v0.0.73-dev1.md) to [v0.0.73-dev9](RELEASE-v0.0.73-dev9.md), and adds the changes below. Its
emulator presets, `AmiWind-v0.0.73-dev10-FS-UAE.fs-uae` and `AmiWind-v0.0.73-dev10-WinUAE.uae`, both start with 32 MB of
Fast RAM, which the game needs.

## New since v0.0.73-dev9

The game itself is as in v0.0.73-dev9: no engine, world or model source changed. This snapshot carries what test
sessions in the emulator saw on v0.0.73-dev9, from the bug tracker's own records as of 13 December 2026.

### Earlier changes seen in play on v0.0.73-dev9

Test sessions in the emulator on v0.0.73-dev9 saw these changes of earlier snapshots work, as the bug tracker's records
show (each entry holds the session's steps); the entries are closed:

- [CAST-DROPPED-AFTER-LOAD-73](../../bugs/CAST-DROPPED-AFTER-LOAD-73.md): A spell cast shortly after a load can be
  dropped without any message. Seen working in play: eight Recall spells, each cast shortly after a load, all went off.
- [EXEC-DEATH-EVENT-ON-MAP-LOAD-73](../../bugs/EXEC-DEATH-EVENT-ON-MAP-LOAD-73.md): In the first frames after a map
  loads, before the player has spawned, a test batch reports the player's death. Seen working in play: a test batch with
  a death handler went into the stats gym, back to Seyda Neen and on to Mournhold, and the handler fired on none of the
  map loads.
- [GUARD-ORDER-DEAD-SPAWNED-TARGET-72](../../bugs/GUARD-ORDER-DEAD-SPAWNED-TARGET-72.md): Guards who helped kill a
  creature brought in by the debug spawn command start a fight against its body again every second. Seen working in
  play: guards who killed a creature brought in by the debug spawn command left its body alone afterwards.
- [SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72](../../bugs/SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72.md): In a shrine's blessing box
  two button labels are wider than their buttons and run over the frames beside them. Seen working in play: a shrine's
  blessing box keeps every button label inside its frame.
- [ENCHANT-WINDOW-IN-DIALOGUE-LIST-73](../../bugs/ENCHANT-WINDOW-IN-DIALOGUE-LIST-73.md): self-enchanting in its own
  window, listed as seen in play in the [v0.0.73-dev9 notes](RELEASE-v0.0.73-dev9.md), is closed too.

### The roadmap and the notes

- **Lights that can be carried, Repair and Enchanting are marked seen in play** on the [roadmap](../../ROADMAP.md), each
  move naming its picture from a v0.0.73-dev9 session and, for repair and enchanting, the tests that check them; repair
  and enchanting stay partial there, with what is still missing listed.
- **The front page, the notes and the changelog say change by change what was seen in play,** from the bug tracker's own
  records; a test refuses a page of the line being made that says in one sentence that nothing of a snapshot was seen in
  play ([NOTES-NONE-SEEN-IN-PLAY-STALE-73](../../bugs/NOTES-NONE-SEEN-IN-PLAY-STALE-73.md)).

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The dialogue topic under the pointer lit brighter than the others,** as in the original
  ([DIALOGUE-HOVER-COLOURS-MISSING-73](../../bugs/DIALOGUE-HOVER-COLOURS-MISSING-73.md)).
- **Rebaking one character at a time, the remaining sounds, more rooms in the stats gym, scripted play tests of the
  other game windows and of whole quests,** and **the character and creature models brought to the model shape check**,
  as in [v0.0.73-dev9](RELEASE-v0.0.73-dev9.md#work-in-progress).

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

Most items are debug console commands; open the console and type them.

- Cast Mark, save, load the save and cast Recall at once: the spell goes off.
- Ask for a blessing at a shrine: every button label of the box stays inside its frame.

The checklists of [v0.0.73-dev9](RELEASE-v0.0.73-dev9.md#in-game-checklist-for-this-snapshot) and of the earlier
snapshots stand, and the [checklist of v0.0.72](RELEASE-v0.0.72.md#in-game-checklist-for-this-release) for everything
else.

## Known in this build

The Known list of [v0.0.73-dev9](RELEASE-v0.0.73-dev9.md#known-in-this-build) stands, carried whole: among others, the
character and creature models do not pass the model shape check and ship as an exception, by the maintainer's decision
([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)), and the werewolf's first-person arms can
still go after a view switch. Found since v0.0.73-dev9:

- The dialogue topic under the pointer barely stands out from the other topics, and a held press shows no colour of its
  own; the original lights the topic under the pointer.
  ([DIALOGUE-HOVER-COLOURS-MISSING-73](../../bugs/DIALOGUE-HOVER-COLOURS-MISSING-73.md))
- Some characters' hair is not drawn: the top of the head shows bare skin where the original has hair.
  ([NPC-HAIR-COLOUR-NOT-DRAWN-73](../../bugs/NPC-HAIR-COLOUR-NOT-DRAWN-73.md))
- A page of the paged debug command list is taller than the console shown on screen, so its first lines are out of view.
  ([DBG-HELP-PAGER-PAGE-TALLER-THAN-VIEW-73](../../bugs/DBG-HELP-PAGER-PAGE-TALLER-THAN-VIEW-73.md))
- Every other open entry is in the [bug tracker](../../BUGS.md).
