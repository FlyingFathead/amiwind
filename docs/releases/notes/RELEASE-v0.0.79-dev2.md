# AmiWind v0.0.79-dev2 (in development)

_Last updated with AmiWind v0.0.79-dev2 (31 December 2026)._

Development snapshot, 31 December 2026, in development. Running on CHIM Engine v0.2.2. Snapshot before it:
[v0.0.79-dev1](RELEASE-v0.0.79-dev1.md). Previous release: [v0.0.78: Vivec Arena Is Open](RELEASE-v0.0.78.md).

The second development snapshot of v0.0.79, "Slim Fit". The player's death is seen on the whole screen, in third person,
until the body lies on the ground; the question whether to load a save comes after it and names the save as the save list
does. Photo mode keeps the fog, a loaded game looks exactly where it was saved, and the automated playthrough walks Balmora
on the roads recorded in play.

- **The death fills the screen.** The bars and the black strip below the picture are gone from its first frame, and the
  camera turns down after the falling body.
- **The question waits.** It comes one and a half seconds after the body has come to rest; the pause can be set.
- **It loads the save it names.** A save that is damaged or was replaced in the meantime is not loaded unseen.
- **Photo mode keeps the fog.** Pictures show the world as it looks in play.
- **A loaded game keeps its view.** Each load used to turn the player a little.
- **The disk image** is one partition, as in v0.0.79-dev1.
- **It runs on a real THEA1200.** v0.0.79-dev1 was started on one, slowly for now. The steps and the best settings file
  known so far are in [AmiWind on the THEA1200](../../THEA1200.md).

Its emulator presets, `AmiWind-v0.0.79-dev2-FS-UAE.fs-uae` and `AmiWind-v0.0.79-dev2-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.79-dev1

### The player's death

- **The whole screen.** The death is drawn as large as the screen at every view size, without the health, magicka and
  fatigue bars. They come back after a load or a retried fight
  ([DEATH-VIEW-FULL-SCREEN-79](../../ROADMAP.md)).
- **The camera** stays where it is and looks down after the body, so that the body is in the picture when it reaches the
  ground. With a wall close behind the player part of the body can stay hidden.
- **The pause before the question** is 1.5 seconds. `dbg camera deathpause 0` to `10` sets it, `dbg camera deathfollow off`
  keeps the camera level ([the views](../../THIRD_PERSON.md)).
- **The save's name.** The question named the save's place by an internal map number in rooms; it names the cell now, as
  the save list does ([DEATH-BOX-SAVE-MAP-ID-79](../../bugs/DEATH-BOX-SAVE-MAP-ID-79.md)).
- **Only the named save is loaded.** The save is checked before it is named. When it cannot be read, or another save has
  taken its place, the question names the next one, and only a yes given after that name was drawn loads it.
- **The console and the Vivec Arena.** Opening and closing the console after a death no longer starts the fall again, and
  the Arena's result comes after the body has come to rest.

### Photo mode, saved games and quests

- **The fog in photo mode.** Photo mode switched the fog off when it was opened. It stays as in play now; Ctrl+F or
  `dbg fog` switches it, and `aw_photomode_nofog 1` brings the old way back ([photo mode](../../KEYMAPS.md)). Settings
  files of earlier versions are taken along.
- **The view after a load.** A load turned the player's view by up to 2.4 degrees, and saving and loading again added to
  it. The view is the saved one now
  ([SAVE-LOAD-TURNS-VIEW-ONE-STEP-79](../../bugs/SAVE-LOAD-TURNS-VIEW-ONE-STEP-79.md)).
- **A body a quest has laid out can be searched.** The body of Processus Vitellius near Seyda Neen did not open, so the
  tax money could not be found on it
  ([SCRIPTED-PLACED-BODY-NOT-SEARCHED-79](../../bugs/SCRIPTED-PLACED-BODY-NOT-SEARCHED-79.md)).

### The automated playthrough and the debug tools

- **Roads in Balmora.** The main quest's walks there follow recorded roads that were walked to their end, joined where they
  meet.
- **A planner over 151 such roads, which only reports so far.** On the first long plan outdoors of a run it compares the way
  along the roads with the game's own route, once, and writes in the log which is cheaper. No walk takes the roads from it
  yet ([Waypoint paths](../../WAYPOINT_PATHS.md)).
- **Fights.** An automated fighter goes at a foe that shoots or casts from afar without stopping on the way
  ([FIGHT-WALKS-AT-ARCHER-79](../../bugs/FIGHT-WALKS-AT-ARCHER-79.md)). With a shield it no longer holds back its blow
  while the block is automatic
  ([FIGHT-HOLDS-BLOW-FOR-AUTO-BLOCK-79](../../bugs/FIGHT-HOLDS-BLOW-FOR-AUTO-BLOCK-79.md)).
- **Long walks.** A walk whose local search runs out plans over the path grid again instead of ending.
- **Test sessions.** A script that runs twice in one session is judged by its own result
  ([SESSION-SCRIPT-STALE-RESULT-79](../../bugs/SESSION-SCRIPT-STALE-RESULT-79.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklist of [v0.0.79-dev1](RELEASE-v0.0.79-dev1.md) stands. Also:

- **A death outdoors and in a room.** The bars go at once, the body is seen to the ground, the question comes after the
  pause and names the right save.
- **A lost round in the Vivec Arena.** The bars go the same way; the round's result comes instead of a question about a save.
- **After a load and after a rematch** the bars and the view are as before the death. Look at once, or move: a player left
  alone for a while gets the idle camera, which hides the bars too.
- **Photo mode by day and by night:** the fog is there, and Ctrl+F takes it away and brings it back.

## Known in this build

The Known list of [v0.0.79-dev1](RELEASE-v0.0.79-dev1.md) stands. Above all:

- **The character and creature models are still unsettled.** They are the models of v0.0.78, unchanged. The model shape
  check only warns about them, and they ship as an exception to it until they are repaired
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- **An automated fighter with bare hands and a shield can wait for a block that does not come**, when manual blocking is
  switched on. It is off by default, and playing by hand is not affected.
