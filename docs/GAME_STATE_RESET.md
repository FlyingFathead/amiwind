# Game state reset and failed loads

_Last updated with AmiWind v0.0.77-dev3 (27 December 2026)._

## One reset for every game state

New Game (from the main menu) and the console command `dbg restartgame` both reset the game through one registry,
`engine/aga/src/aw_reset.c`. Every part of the engine that keeps game state registers a reset function there; nothing
else resets a game.

A state is anything a game changes that a fresh start does not have: the story stage, script globals and quest
stages, the world change list (objects taken, placed, moved, locked, lights and fires switched), effects, the
character, scene loads in progress, message boxes, the no-burden debug mode (`dbg noburden`), the sneak switched on by
the sneak key (`aw_sneak_toggle`), the placed flames read from the loaded map (its fires and candles; the module
"placed flames read from the map"), the speed the player carries through the air from the last jump (the module "the
player's air inertia", see `docs/PLAYER_MOVEMENT.md`), the debug Levitate switched on by `dbg levitate` (the module
"debug levitate (dbg levitate)"; a load ends it too, as it is never saved), a debug fight or autoheal left running (`dbg npcattack`,
`dbg npcloot`, `dbg fightallhostiles`, `dbg autoheal`, and a stance asked with `dbg ready`; the module
"automated fights and autoheal", see [COMBAT.md](COMBAT.md#automated-fights-v0073)): New Game stops it, lets go of
every control it held, gives the attack button back to the inspect HUD and switches the stance lines back to the
commands' own; `dbg smite` left on (the module "debug smite (dbg smite)", see
[COMBAT.md](COMBAT.md#automated-fights-v0073)): New Game turns it off and forgets its count; a conversation played by `dbg autodialogue` (the module "the dialogue autoclicker (dbg
autodialogue)", see [FS-UAE-DEVELOPMENT.md](FS-UAE-DEVELOPMENT.md#talking-by-script)): New Game ends the run, lets
go of the left button it holds and forgets its record; and the gameplay recorder's macro settings (the module "the macro recorder's settings": a macro armed by `dbg recorder macro` and
`dbg recorder lines off` go back to none armed and commands kept; a recording, a macro's run or a repeat going on is left
as it is, since a macro may start a new game as one of its steps and its recording's save holds its start; see
`docs/GAME_RECORDER.md`).

### Every map reads its own placed flames

The flames of a map's placed fires, candles, lanterns and braziers are read from the map once, when it is first drawn,
together with the links of the map's effect records (a taken or disabled light's flame goes with it) and, on a CHIM
map, the copy for its window of frames. Every server spawn forgets all three, so the new map's first frame reads its
own, and New Game forgets them through the registry, as at a fresh start. Before v0.0.72 the list was told by the
world's slot in the loaded-model table alone; once a session had loaded 256 models, a map of another name could take
the last map's slot, and was then drawn with the last map's flames. After a played game and a New Game the census
office got the docks' slot on the way through the opening and showed no hearth fire and no candle flame, while a fresh
game showed all 51. `tests/aga_flame_spawn_test.c` checks it on the real model table.

### Registering a new state

When you add a module that keeps game state, register it at start-up (today the list is in
`engine/aga/src/aw_loadfail.c`, `register_resets`, or from the module's own init function):

```c
AW_ResetRegister("my state", my_reset, my_digest);
```

- `my_reset(int new_game)` puts the module back to what a fresh start has (`new_game` is 1 for New Game, 0 for
  `dbg restartgame`).
- `my_digest()` returns a hash of that state (`AW_ResetHash`), or pass `NULL` when there is nothing to compare.

At the end of the start-up the engine records every digest as a New Game would leave it. After each New Game's reset
it compares them again and prints one console line: either all states are as at a fresh start, or which ones are
not. A state that survives a New Game is therefore named on the console at once. `tests/aga_reset_test.c` checks the
registry's rules.

### A reset in play leaves the last game's place behind

`dbg aw hors` and `dbg aw hors 0` started during play run New Game's reset while the place the player stands in is
still loaded, then load the new game's place. That first load does not record anything of the old place: no change
rows for its actors (the dead, the moved, the hurt) and no followers taken along. The console prints `New game: <map>
is left as the last game had it; nothing of it is kept.` Before v0.0.72 the old place's unload record went into the
emptied lists, so the last game's actors came back in the new one: Dagoth Ur's first form, killed in the Facility
Cavern in the last game, was laid down as a body on the next arrival there and disappeared after his greeting. A New
Game from the main menu ends the running game first and was never affected. `tests/aga_scene_test.c` checks it.

## dbg restartgame

`dbg restartgame` ends the running game (scene loads, message boxes, story, sounds, the map's memory back to the
level after start-up), then shows the start-up logo and the main menu, as at start-up, without quitting. It also
works after a failed load. The console prints `Boot:` at start-up and `Restart:` after a restart with the memory in
use, so the two can be compared. Since v0.0.77 `dbg backtomainmenu` and `dbg mainmenu` are the same command.

## dbg completegamerestart

`dbg completegamerestart` ends the running game as `dbg restartgame` does, then starts a new game from its very
beginning by New Game's own path: the intro video, then every reset New Game makes and the prison ship below deck.
`dbg completegamerestart skipintro` leaves the video out. It works in play and from the main menu, and a start-up logo
or a debug video still playing is closed first. Its last line, printed once the ship's opening has started, is
`dbg completegamerestart: new game started (intro skipped)` (or `(intro played)`), the line a test script waits for;
a ship that cannot start prints `dbg completegamerestart: FAILED:` with the reason instead. A build without the ship
opening (a partial-area build, a build that starts at the character screen) refuses it and changes nothing. Since
v0.0.77 `dbg newgame [skipintro]` is the same command. A new game started from the title menu's own New game row,
the way a player starts one, is `dbg menu pick` ([the menus by script](FS-UAE-DEVELOPMENT.md#the-menus-by-script)).

## Failed loads

When a load fails (a door, a teleport, travel, a script moving the player, any map load), the player is put back
exactly where they were before it, with the game running, and a message box with one button, **OK**, names the error
("Map bmcaius was found but could not be loaded." and the reason, with a short code such as LF4). If the way back fails
too, the load menu opens and names the error. The console holds a debug block with the details. Every kind, its code
and every way into a place: [LOAD_ERRORS.md](LOAD_ERRORS.md). `dbg loadfail N [KIND]` (a test aid) makes the next N
map loads fail on purpose: 1 shows the way back, 2 a way back that fails as well.

Every message box shows the mouse pointer; a click on a button chooses it, as the keys do.
