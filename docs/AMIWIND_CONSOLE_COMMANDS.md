# AmiWind console commands

_Generated from `config/debug-commands.txt` with AmiWind v0.0.79._

Open the console with F10 or the backquote key and type
a command, for example `dbg headlamp on`. This page is generated from
`config/debug-commands.txt`, the catalogue the game itself reads, by
`tools/console_commands_doc.py`; do not edit it by hand.

At start-up, on every map load and with the `version` command the console shows the
game and CHIM versions, the AmiQuake version and where help is (on a map load the
AmiQuake line ends with `SERVER (<game code CRC>)`):

```text
AmiWind v<version> / CHIM v<CHIM version>
AmiQuake: VERSION 1.09
Type: "dbg help" for help.
```

`dbg` and `dbg help` open the help window: every command below in its group, the command in one
colour and what it does in another; the arrow keys, the mouse wheel and Page Up / Page Down (Shift and
an arrow key) scroll it, Home and End jump to its ends, in either console editing mode;
the grey line under the list says what the keys do. F opens a find line at the top of the list: what you
type narrows it to the commands whose words or text hold it (letters and digits, any case, as the place
search of `dbg tp`), Backspace widens it again, Enter or a click on a row keeps it, and Esc clears it (the
whole list again, at the row you clicked); with no find, Esc closes the window and the console is there
again. I shows the topic index, the groups as a list: the arrow keys, the wheel or the mouse pick one, and
Enter or a click opens the whole list at that group (Esc goes back to the list). A click plays the menus'
click sound. `dbg help find <words>` opens the window with the find filled, `dbg help index` at the index.
`dbg help <word>` shows the commands that start with
the word, or the whole list at the group it names (`dbg help audio`). `dbg help type 1` lists the
commands in the console instead (`dbg help type 2`, the default, brings the window back; the choice
is saved); `dbg help here` lists them in the console once and `dbg help win` opens the window once.
Scripts and the remote console get the list in the console, unless they ask for the window.

Long listings in the console are shown one console screen at a time, with the
line `---------- [ more: ENTER | stop: q ] ----------` between the pages: Enter shows the next page, q
stops the listing; Shift, Ctrl or Alt alone leave it waiting, and any other key ends it and works as
usual. A group's title never ends a page.

The original game's console commands (tgm, coc, SetStrength and the rest) also work, typed as in the
original: [the table of them](CONSOLE_COMMANDS_MORROWIND.md).

Waypoint routes (`dbg goto waypoint`, `dbg goto waypoint list [WORD ...] [N]`, `dbg writemap`): the file
format line by line, following the ground, the route index and its list a page at a time, and what a walk
prints are on [Waypoint paths](WAYPOINT_PATHS.md).

The console stream has three levels (`dbg consolestream on|off|silent|status`, also `dbg verbose`,
`dbg consoleout` and `dbg consolelog`; saved as `aw_consolestream` 2, 1 or 0; on by default; also
Options > Prefs > Console stream):

- on: every console line, as before.
- off: the running feed of lines nobody asked for is not printed, logged or drawn over the view. The replies
  to what you type, replies a script asks for, the game's own messages and errors to act on still show.
- silent (also `dbg quietconsole`): the replies are not shown either; only errors to act on (and the switch's
  own replies) reach the screen. A reply a script or the remote console asked for still goes to its result
  file and to the remote log while that is on.

For a bug report, turn it on (`dbg consolestream on`) before reproducing: off or silent, the other lines are
not in DEBUG.TXT or the remote log either. `dbg all on` restores it, and `dbg all off` turns every debug
display off at once, the console stream to off (`dbg status` lists what is on). Results printed later with
the console closed (`dbg bench`) are in their files, not on screen. In a build without the switch,
`con_notifytime 0` in id1/autoexec.cfg keeps the lines off the view (they still go to the console and the
logs).

## The debug-use mark

A debug command that stands in for play sets its kind in the debug-use mark, which every later save carries
(how it is kept: [the debug-use mark](SAVEGAME_PLAN.md#the-debug-use-mark-v0076)). `dbg save status` shows
the mark the next save carries, and `tools/save_ancestry.py inspect SAVE.aws` reads a save file's own. A
command that only reads or shows sets nothing; New Game starts clean, and nothing in the game clears a kind.
Each kind is set where its command takes effect:

| Kind | Bit | Set by |
| --- | --- | --- |
| gym visit | 0 | dbg gym and its stations |
| teleport | 1 | dbg tp, tp id, tp map, tp menu, door roulette, door go, scene, tpscene, recall, unstuck, recover, reset location, view, shroompicker, the galleries and test rooms, cam recall, facetrack, aw hors, aw nerevarine; coc, coe; Position, PositionCell and SetPos on the player |
| items given | 2 | dbg give, additem, inventory grant, gear, weapon, torch, soulgem, consume, condition, cycleitems here, cast spell grant and make, aw nerevarine; AddItem, RemoveItem, Equip, Drop, AddSpell, RemoveSpell, the soul gem functions |
| god mode | 3 | dbg god, godmode, tp id ... god, tgm, god |
| no-clip | 4 | dbg noclip, noclip, tcl, fly |
| stats set | 5 | dbg setattr, levelup use, raise and book, setlevel, maxstats, restorestats, superspeed, noburden, werewolf, quickchar, race, set race, characterchange, aw hors, aw nerevarine; Set, Mod and ModCurrent of the player's stats; BecomeWerewolf on the player |
| quest set | 6 | dbg quest, quests, mwscript result, mwscript call journal, setglobal, raiserank and the faction and standing calls, aw hors, aw nerevarine; Journal, SetJournalIndex, AddTopic |
| world changed | 7 | dbg kill, despawn, spawn, creatures off, combat calm, door lock and unlock, doorlocks off, weather, worldbounds off, companion, pickcompanion, companiontest, dbattack, levitate, cast now, cast strike, mwscript off and its calls that set (disposition, setlocal, startscript, stopscript, placeatpc, controls, forcegreeting, aifollow, summon); Enable, Disable, the AI packages, PlaceAtPC, PlaceAtMe, PlaceItem, Position, SetPos, SetAngle and the stats of another, ChangeWeather, ModRegion, StartScript, StopScript, Cast, ExplodeSpell, RemoveSpellEffects, Lock, Unlock, Activate, StartCombat, StopCombat and the other functions that set |
| time set | 8 | dbg time, set time, settime, timeofday, 24hrcycle, daynight off, cam recall |
| vanish | 9 | dbg vanish, tp id ... vanish |

## Playtesting

| Command | Also | Arguments and notes |
| --- | --- | --- |
| `dbg give` | `dbg additem` | [ID [N] / money [N]] no argument: every item of the game in a list box by kind, its name with its record id beside it (type to search by name or id; Enter picks one, then a count from 1 to 1000); ID [N]: N of that item (1 to 99999, default 1); saved like any grant, with a message (docs/INVENTORY.md) |
| `dbg animkit` | - | [on/off / list / groups / play <group> / cycle [all] / stage [1..8] / stop / speed <0.1..4> / pick [on/off / cast / sneak / idle] / modes [all / player / 1p / play]] animation kit (docs/ANIMKIT.md): on/off gaits by speed; list/groups, play, cycle, stage: the target's groups; pick: every group by state; modes: the original's modes checked |
| `dbg arena` | `dbg arenapit`, `dbg arenatest`, `dbg battlearena`, `dbg playground` | [opponent / list / next / prev / here/pit/floor / seed N / rematch / setup / exit] Vivec Arena combat minigame (also dbgmode arenapit, testarena): title, fight, result, then Enter rematch / S same seed / N, B next, previous / P pick / Esc leave; opponent = Arena fighter, gallery # or NPC record ID; Ctrl+X returns (not saved) |
| `dbg autodialogue` | - | [id NPC [walk/run/tp/auto]] guided STEP .../explore/branch; status/stop/report: clicks as a player does; STEP one word: topic:NAME (_ a space), link:NAME, choice:N, service:NAME, row:NAME, goodbye, persuade:ACTION [until N] [max N], =ENTRY its INFO entry; ends done: OK/FAILED (TARGET NOT FOUND, HOVER FAILED, WRONG SELECTION, WRONG OUTCOME) |
| `dbg autoheal` | - | <PERCENT> [potion / spell / any] / off / status: at or below PERCENT of the maximum health, a carried Restore Health potion drunk with the window's keys (the weakest covering the loss, else the strongest; default potion), or a known Self spell cast with R and the attack button; health before and after logged (cost when on: one health test a frame) |
| `dbg autorest` | - | on / off / status: after each fight of the player's, a rest by the rest window's own Until Healed (its refusals, lines, roll, level-up; enemies near: asked again once gone, 300 s at most); nothing restored by it; healed: health at its maximum; a dbg goto walk attacked fights back, then holds for it, never on hurt after a rest that cannot heal |
| `dbg aw charplane` | `dbg gallery`, `dbg modelgallery`, `dbg npcgallery` | [number/name/ID; next/previous/body/exit; method N; view body/face/left/right/off [fov]] the model gallery (docs/CHARACTER_MODEL_GALLERY.md): R turns the camera 360 degrees round the model (again or Esc ends it), - and + slower and faster, H hides the HUD and text; method N or keys 1 to 9: reduction method N; view: stills (cost: off none) |
| `dbg aw hors` | - | [0 / super / supergear] (a new game, reset as New Game does, as Hors out of the census office as its scripts end it, at its door; 0: the same state at Seyda Neen's centre; in play or from the main menu; super: a partial save after the main quest, Tyravel Manor; supergear: in play, alive: its stats, items, worn items, spells; both mark debug use) |
| `dbg aw nerevarine` | - | a new game, reset as New Game does: Hors at level 30, every attribute and skill 100, the main quest done up to its last step, Wraithguard worn, Sunder, Keening, the Moon-and-Star, orcish armour, potions, levitation; at the door of Dagoth Ur's first chamber, facing it; in play or from the main menu |
| `dbg restartgame` | `dbg backtomainmenu`, `dbg mainmenu` | (ends the running game cleanly, memory back to the boot level, then the startup logo and the main menu, as at boot; also after a failed load) |
| `dbg barter` | - | [status / buy ITEM [COUNT] [offer N] / sell ITEM [COUNT] [offer N or max] / close] the Barter window by its keys: Barter row (Service Refusal answers), the merchant's or player's grid, COUNT into the offer (1-100; ITEM id or name), offer typed or Max Sale, then Offer (the haggle decides); close = Cancel; status lists it; done:/REFUSED:/FAILED: lines |
| `dbg batch` | - | [status / list / cancel] the step executor's batch from the test harness's command file (docs/FS-UAE-DEVELOPMENT.md "Batches"): status (alone too) names the batch, its state and the step running; list gives each step's state and time; cancel stops the running batch, its remaining steps not run |
| `dbg bench` | `dbg halloweenbench` | [halloween [skeletons]] the standard benchmark (docs/REAL_HARDWARE.md; also aw halloweenbench, dbg halloween bench): 600 fixed frames of the Halloween scene, FPS small at the bottom left, then the result (drawing and disk measured apart) on the console and in bench/halloween-BUILD-NNN.txt |
| `dbg cast` | - | [NAME [target / touch / self / fail] [npc] [area FEET] [dur S] [shape egg/sphere] [repeat] / list / stop / orb 0-3 / shell egg/sphere / view tint/veil; no argument: status] a spell's look and sound (docs/MAGIC_EFFECTS.md, dbg magicfx 1/2); shell: egg (default) or sphere; view: your own shell in first person, tint (default) or veil |
| `dbg cast casting` | - | [on/off; no argument toggles] the player's casting switch (default on): off lowers the magic and the attack button is the fight again |
| `dbg cast now` | - | cast the selected spell once, as the attack button does with magic ready (docs/MAGIC_EFFECTS.md) |
| `dbg cast ready` | - | raise or lower the magic (the R key): the hands come up as for a fight and the attack button casts the selected spell; a message says when no spell is selected |
| `dbg cast spell` | - | [list / none / N / mN / ID / grant N] your spells: no argument or list shows the known spells, the selected one, counts of casts, items used, Invisibility your acts ended, your active effects, worn ones held off, stat damage; N, mN or ID selects a spell, a made or a known spell by id; none clears it; grant N gives and selects spell row N (tests) |
| `dbg cast start` | - | the starting spells chosen for the character: what the start gave and why (report) |
| `dbg cast strike` | - | for tests: the held enchanted weapon's blow lands on the actor in reach and its enchantment casts; prints the count of strikes cast |
| `dbg census legacy` | - | [0 / 1; no argument prints it] the older name of census type: 1 = legacy, 0 = original |
| `dbg census type` | - | [amiwind / legacy / original (0 / 1 / 2); no argument prints it] census office registration (default amiwind, not saved; set before the office): amiwind = the scripts with AmiWind's own (the clerk talks as you walk up and holds you, lines boxed, nothing taken before his review); legacy = old hand-written; original = scripts alone |
| `dbg characterchange` | `dbg quickchar` | [race class birthsign review / all] reopen the pier race, gender, head and hair menu over the current scene; confirm to apply (after registration) |
| `dbg choosecompanion` | `dbg pickcompanion` | same as companion pick |
| `dbg combat` | - | [on/off / seed N / readout / music [hold N] / dice / style amiwind/original / block hold/auto / flee / sounds / bestattack / contact / melee / spells / potions / items / shotpass / bodyrest / bodytilt / knockrest / hit / shotaim straight/raised / loadout NAME/off / resistnormal N/off / ways / slots N / calm] bestattack: Prefs; contact off: ray |
| `dbg combat hit` | - | [FATIGUE] for tests: you take a blow without a fight or damage, as a damaging blow leaves you: the hit recovery plays and FATIGUE points of fatigue are taken (default a quarter of the maximum); the boot smoke's third-person stance check uses it |
| `dbg combat melee` | - | [exact / cone / large] save a melee hit mode under Options > Controls. Exact (default) uses the crosshair column. Cone picks the nearest actor in the original cone. Large adds room above and beside small creatures when Exact finds no target. |
| `dbg combat ways` | - | [on / off] (on as a game starts, not saved) a walking fighter in a room takes the room's path grid to a target on another floor out of its sight, or once its straight way is lost; off: the straight walk alone. dbg combat counts the searches and the ways |
| `dbg combattest` | - | [opponent] same as arenapit; combattest gallery (or floor): the empty floor test, current hands, then idle/draw/lower/punch/center/help/exit |
| `dbg companion` | - | [pick/choose/test/off/distance N/mimic speed on/off] NPC follower test (not saved): no argument = status and counters; pick = attack the NPC under the red crosshair; test = spawn one beside you; off = it goes home / is removed; distance 48..512 (default 96); mimic speed (default on) |
| `dbg companiontest` | - | [on/off] same as companion test / companion off; no argument: status |
| `dbg completegamerestart` | `dbg newgame` | [skipintro] (every reset New Game makes, then the new game from its very start: the intro video, none with skipintro, and the prison ship below deck; in play or from the main menu; last line: new game started (intro skipped / intro played); costs nothing untyped) |
| `dbg condition` | - | [helmet/cuirass/greaves/lpauldron/rpauldron/lgauntlet/rgauntlet/boots/weapon/shield / "item id" [0-100]] alone: the worn pieces' condition; a piece: its condition; with a percent, for tests: set it; nothing else changes |
| `dbg consume` | - | <ITEM_ID> use one carried potion or ingredient as the inventory window's Use does (drunk or eaten: its effects, the Alchemy roll and skill use, the item taken first); refused: not carried (hint: dbg give ID), not a potion or ingredient (not consumable); count, health, magicka, fatigue before and after; last line OK or REFUSED |
| `dbg creatures` | `dbg despawn`, `dbg kill` | [on/off, true/false or 1/0; no argument toggles / near [RANGE]] the outdoor creatures (default on; not saved): off removes the wild ones alive (state kept) and spawns none, to compare frame rate, memory and behaviour; on brings them back as their cells join; near counts those alive within RANGE units (2048), sent and drawn (read only) |
| `dbg cycleitems` | - | [start [N] / from N / kind KIND / here / status / stop] the item tester in the light test corridor (docs/ITEM_CYCLING.md): every item the hands can hold in turn: hands empty, held, the 20 s walk, its attack; the grip checked every frame; a console line per item, CYCLEITEMS RESULT at the end; its line at the top left |
| `dbg daycycle gallery` | - | [here/off] (eight-stage camera tour; here keeps this view; Esc returns) |
| `dbg dbattack` | - | (Tribunal; where Rest is offered) an 8-hour rest on which Tribunal's dbAttackScript attacks for certain: its roll made sure for that rest, the real path runs (asleep, its PlaceAtPC puts the Dark Brotherhood assassin by you, WakeUpPC, the fight, DBAttack 1); each step and any failure on the console |
| `dbg torch` | `dbg dbgtorch`, `dbg debugtorch`, `dbg give dbgtorch`, `dbg give debugtorch` | one more debug torch in the inventory (a light that never burns out; equip it like any light, carried-left slot), with a message |
| `dbg demowind` | - | [on / off / next / prev / effect 1-14 / dist 0-7 / storm 0-2 / efx 1-5 / status] DemoWind (docs/DEMOWIND.md), no world, cost on screen: 1, 2 skies; 3, 4 Ghostfence curtain; 5-9 storm sprites (storm 0 ash, 1 blight, 2 blizzard); 10-14 effect kinds (efx 1 mist, 2 spray, 3 steam, 4 smoke, 5 bubbles); Left/Right effect, Up/Down step, Esc off |
| `dbg difficulty` | - | [-100 to 100; no argument: query] the game's difficulty (default 0, saved; also Options > Prefs): above 0 the hits that strike you do more and yours less, below 0 the other way, by the game's fDifficultyMult (5); 0 as the hits are |
| `dbg duel` | - | [host / join] the Vivec Arena duel over a null-modem cable (experimental, off until asked): one Amiga hosts, the other joins, each from an ordinary local game after the cable warning (Cancel is selected); Esc leaves (docs/NETWORKING.md) |
| `dbg fightallhostiles` | - | [once / on] [RADIUS] [LIMIT] / off / status: every actor in combat with the player within RADIUS map units (default 2048; LIMIT s, once 300), nearest first, fought as npcattack fights; a line per enemy, then enemies, killed, failed, heals and the run mode; on keeps watching (cost when on: one pass over the 16 fight slots a frame) |
| `dbg focus` | - | [<record id> / ref <reference>]; alone: what the use key would take now, in its own order: kind, name, record id, reference, how far along the view, the use reach, what holds the key back (keys, knocked down, paralysed, DisablePlayerControls), the place; with a target: it / not it. The batch condition focus ID / focus ref N reads the same (cost: none) |
| `dbg gear` | - | every armour and clothing piece in a list box by piece and weight class (type to search: glass, heavy, boots; Enter gives one and wears it), test only, saved like any grant (docs/INVENTORY.md) |
| `dbg give money` | `dbg give coin`, `dbg give rich` | [N] N gold (default 1000000; at most 999999999, the gold limit, which every gold gain keeps to), saved like any grant, with a message |
| `dbg give spell` | - | [ID / all / list [N]] the game's spells and powers: no argument: a list box with Spells / Powers buttons (type to search, Enter learns one); ID: that one; all: every one in its base form; list [N]: page N on the console; saved with the game (docs/MAGIC_EFFECTS.md) |
| `dbg give weapons` | - | [stats] a kit of the game's own weapons, one of every type (blades, blunt, staff, spear, axes, bow, crossbow, thrown, arrows, bolts) and a light and a heavy shield, given at once and saved like any grant, with each one's stats from its record; stats: the table only (docs/INVENTORY.md) |
| `dbg goto` | `dbg goto roads`, `dbg goto waypoint` | <record id> [N]/ref <reference> / point X Y Z, walk/run/tp/auto/fly and path+drops [noorbit] [usable]; route [walk/run] [path] X Y Z ...; stop/status: to a being/thing/point (walked): own keys, any map; ref: tp-ids.lut, else the map in play; path: path grid + local route; tp/auto: teleport; fly: own Levitate; done: reached/failed: REASON, place, the route |
| `dbg gym` | `dbg gym cast`, `dbg gym fall`, `dbg gym jump`, `dbg gym menu`, `dbg gym ring`, `dbg gym run`, `dbg gym shoot`, `dbg gym spar`, `dbg gym spawn`, `dbg gym stop` | [leave / reset / report / state / log on/off / seed N / security pick/probe/both/world/stop / pace N / box LEVEL [TRAP] / kits [WORD] / give KIT [cond N] / ditch KIT or all / help] the stats gym (docs/STATS_GYM.md): enter as yourself, leave with every gain; F2 there: every word; kits by training type, gym copies only; cost: off none, log on a CSV row a try |
| `dbg halloween` | - | [dagoth / skeletons / bench [skeletons] / fps on/off / camera wide/director / stop / status] Halloween scene (docs/HALLOWEEN.md, an image with the cast): skeletons, Desele's dancers, Dagoth Ur dance on the beat; dagoth (default) or skeletons alone; bench: the standard benchmark, one result line |
| `dbg halloweentest` | - | [same words as halloween] the Halloween scene with the FPS counter on (bottom left) |
| `dbg hosterror` | - | [script / client / now] test aid: an error in play on purpose, in the next script step, in the next server message read or now; the place loads again (the same error within a minute: the last autosave, then the previous map) and the OK box says why (dbg loadfail N for a load) |
| `dbg interact` | - | <record id> [N]/ref <reference> walk/run/tp/auto/fly and path [noorbit] [jump] [magic any/NAME] [usable]; stop/status; aimed as dbg aim on a floor in reach; proof: WORD; done: OUTCOME/notice: TEXT/magic effect on the player/failed: missing reference/not reached/no route/blocked/out of reach/refused/interrupted/nothing happened/obstructed+the route |
| `dbg inventory equip` | - | ITEM: a carried thing put on through the inventory window with its own keys: the window opened by its key (I; the opening's checks: story, controls, alive, not a werewolf), the All tab, ITEM's row (id or name), the use key (E) once, Esc; the refusal line and the sound are the window's; done:/REFUSED:/FAILED: lines |
| `dbg inventory grant` | - | <quoted source item ID> <1..999> explicit diagnostic grant of actual catalogue items (not saved defaults) |
| `dbg inventory keys` | - | (no argument) the open inventory's key line as drawn for the selected row, read only: its row, id, tab and whether worn, the action it names (equip, unequip, use, drink, eat, read, alchemy or none) and both rows; none when the window is shut |
| `dbg inventory repair` | - | every damaged weapon and armour piece repaired with the carried tools, as played: each tool used from the inventory window (I, its row, E), its repair list worked with Home, Down, Enter (a try each), Esc; in hand, worn, then carried; the lowest-quality tool first; each try checked; start:/tool:/try N:/done:/REFUSED:/FAILED: lines |
| `dbg inventory use` | - | ITEM [COUNT]: a potion drunk or an ingredient eaten COUNT times (1 to 20), a scroll cast or a book read (one; the reader opens it) through the inventory window with its own keys: opened by its key (I; its checks), the All tab, ITEM's row (id or name), the use key (E), Esc; played, unlike dbg consume (the shortcut); done:/REFUSED:/FAILED: lines |
| `dbg landing` | - | [on / off / now]; alone: status; off by default. Once settled after a load, jump, fall, swim depth change, Levitate or Water Walking end, a WARNING with the place only if inside a solid, fallen through, off the loaded collision, unsettled in 12 s or a load's arrival missed; never a failure, never moves him; now: here (cost: off, none) |
| `dbg lane` | - | [honest / assisted]; alone: the lane now. goto, interact: honest (default): each ends by name; assisted: a walk, run, road point or flight that stops, or a STUCK walk, takes the teleport (a point: dbg tp X Y Z), done line teleport-assisted (an intervention, never a played pass); lines, debug HUD say so; tp, a room's point unchanged; not saved (cost: none) |
| `dbg levelup` | `dbg skill progress` | [use SKILL [N [TYPE]] / raise SKILL [N] / book ID / read REF / check / rest [HOURS] / bed REF] alone: level, progress, multipliers, stat modifier/damage, skills; use = N skill uses (TYPE 0..3); raise = N raises; book = a book's first read; read, bed: only within the use reach; check = the box when due; rest = HOURS (8), then the box when due (saved) |
| `dbg lightgallery` | - | [off] lighting switches at this spot in a strip below the view: night mode, tint, lamps, glow, headlamp, horizon veil, time preview; arrows change, Esc done |
| `dbg lighttest` | - | [1 / center / stop / exit] the dark light test corridor (docs/ITEM_CYCLING.md): the game's scripts paused, nothing on screen but the held items' names and ids; 1 also walks 20 s forward, looking down at the hands from 10 to 15 s; Ctrl+X or exit returns |
| `dbg loadfail` | - | [N [error/memory/lump/hang] / timeout [S]] test aid: the next N map loads fail (0 off); 1: the way back and the OK box naming the error, 2: the way back fails too (the last autosave), 3: the previous map, 4: the load menu; kinds: error, memory, lump (bad data in a lump), hang (never ends); timeout S: a stuck load fails after S s (120; 0 off) |
| `dbg loadgame` | - | [SLOT or file NAME] the character's save in SLOT (0-20, label) as dbg quickload, or the file saves/files/NAME.aws; none: its saves, a line each (dbg loadgame: has slot N ...) and a list box: Enter or a click loads; a line: dbg loadgame: loading slot N (LABEL) file F, or loading file F; path P; or refused: WHY (cost: off none; rows while open) |
| `dbg loadtrace` | - | [on / off / dump] the load trace (off by default; console aw_loadtrace 0/1): every file open, read, seek and close kept in memory with its time and load stage, printed and written to RAM:amiwind-loadtrace.txt when a scene is ready; dump: now |
| `dbg magic select` | - | ITEM: a magic item, scroll, spell or power selected to cast through the Magic window with its own keys: opened by its key (O; a character, the story, not a werewolf), the row (an item's id or a name) with the arrows, Enter, Esc; dbg ready magic and the attack cast it; done:/REFUSED:/FAILED: lines |
| `dbg maxstats` | `dbg maxstat` | every attribute and skill to 100 and the level to 83 (the highest the game's levelling reaches), health, magicka and fatigue worked out again by the character's own rules and full; the sheet before and after on the console |
| `dbg memcensus` | - | [owners [on/off]] (the free Fast RAM and its largest block, the map and the Hunk in use; a second line: the animation tables held, their files open and frames read, what map changes gave back, the table slots in use, free and reused; owners: the live blocks of 4 KiB or more by the address that asked for them, after owners on, off by default) |
| `dbg mempurge` | - | [on / off / test] emergency memory purge (on, not saved): a load that does not fit frees the re-makeable caches and runs once more, else the box with the KiB and the way back; no argument: the purges, KiB freed, loads retried and loaded; off: the box at once; test: the next map load is short of memory once |
| `dbg netstat` | - | [reset] the frame message: method (aw_net_method) and budget, room and its growth; the last frame's updates in sight, bytes wanted, sent, waiting; since the map or the reset: the fullest frame against the room, waits, frame time, the client's reading time; the models with the most bytes |
| `dbg nightgallery` | - | [here/off] (23:00 wide view, Masser, Secunda, stars; Esc returns) |
| `dbg npcaim` | - | [on / off / true / false / 1 / 0 / status]; alone: the setting now. dbg interact at a person: on (default): 0.75 of the height above the feet, then 0.83, 0.90, 0.70 of it while the use key's focus is another's; off: 0.75 alone; a creature: the middle of its body; a run keeps the setting it started with; not saved (cost: none) |
| `dbg npcattack` | - | <ID / REF> [take ITEM ... / noloot] [limit S]: the nearest fought with the player's keys: weapon readied (dbg ready; none: the best carried equipped), aimed as dbg aim actor, run at if it shoots, a swing only with the crosshair on it; then its body searched (Take All or ITEMs); trace lines; OK, or FAILED and why (cost when on: one pass a frame) |
| `dbg npcloot` | - | <ID / REF> [ITEM / count N ITEM ...] [dispose]: a dead one's body here, searched as the player does (walked to, the use key only with its focus on it, its window's keys: Take All, stacks, the count box); dispose: then Dispose of Corpse (X); OK, or FAILED after a line saying why and where (cost when on: one pass a frame) |
| `dbg oldplaces` | - | [next / cancel; no argument: the counts] an earlier version's outdoor places in a save: put right, still waiting, or written after this version (left as stored); next: the next load, once, judges these too, and can also move a creature a script put somewhere (Seyda Neen, Vivec): only on a copy (docs/SAVEGAME_PLAN.md) |
| `dbg opening dock` | - | [fixed / direct; no argument: the opening's state] the dock guard's walk in the opening (default fixed: along the middle of the pier to his place beside the census office door, then he faces you; direct: the earlier walk, to compare; not saved); no argument prints the opening's state, the guards' places and facing, the walk and its checks |
| `dbg plantpick` | - | [1 or 0; no argument: query] plant and mushroom picking (default 1, saved; also Options > Prefs): 1 AmiWind, one press picks a plant, egg sack, kollop or ore rock, the pick sound, no window; 0 Original, its container window; stashes keep their window in both; small mushrooms and bracket fungi keep their pick in both |
| `dbg printinventory` | - | [keys / mark / compare / clear] alone: under a header (who, when, where, the save) and rule lines: WORN, IN HAND, CARRIED (by record: count, each copy's condition, charge, soul, stolen mark), GOLD, TOTALS; one key=value line a fact into DEBUG.TXT; keys: those lines here; mark, then compare after a save and its load (cost: off none) |
| `dbg printstats` | - | [keys / mark / compare / clear] alone: under a header and rule lines: character, attributes, skills, health magicka fatigue, stance, active effects, diseases, spells (the selected one marked), powers, abilities, factions, crime, Mark, werewolf and vampire; one key=value line a fact into DEBUG.TXT; the words as printinventory (cost: off none) |
| `dbg quest` | `dbg quests` | [ID/words [N [quiet] / menu] / list [all]] alone: a list box like dbg tp's of every quest, the started first with their stage; Enter: its stages (> now, + earned); Enter on one sets it as Journal does (Space: quiet, as SetJournalIndex); ID: every stage, its text, who sets it; N [quiet]: set it; list: the started (all: others counted) |
| `dbg quickload` | - | [SLOT] this character's save in SLOT (0-20, or its label: Quicksave, Manual 1-4, Autosave 1-16; none: the quicksave), as the load menu loads it; one line: dbg quickload: loading slot N (LABEL) file saves/pXXXXXXXX/...; character, game time, map, local XYZ; or dbg quickload: refused: WHY; then Game restored (cost: off none) |
| `dbg quicksave` | - | the quick save key's save (slot 0) with its rule (a character, alive, walking, no window holding the game; the console it is typed in does not count), then one line: dbg quicksave: saved slot 0 (Quicksave) file saves/pXXXXXXXX/m00a.aws; character, game time, map, cell, region, local XYZ; or dbg quicksave: refused: WHY (cost: off none) |
| `dbg race` | - | [N / NAME] [m / f] swap the race (number or name) and sex in place (docs/PLAYER_BODY.md); no argument: the races with numbers, the current race and sex; stats, class, level kept; what the new race cannot wear goes back to the inventory, a line per item; old body and arm parts released; model table read back (a save keeps it) |
| `dbg reader` | - | [status / take / close / view N / original / back; bare: status] the open book, note or scroll for a script: status names it (id, reference, page, buttons) and its picture cards; take = its Take (Steal when owned), close = its Close; view N = the pages' Nth picture (V); original = a map's original (Tab); back = the page (Esc); done: or FAILED: |
| `dbg ready` | - | weapon / fists / magic / none / status / log on/off: the hands readied as the player does (F, R, the equip), only while still; weapon (fists if none, said so), fists (weapon taken off), magic (the selected spell or item, or nothing selected), none; a stance line names each hand; OK or FAILED and why (cost when on: one step a frame) |
| `dbg readycombat` | - | on / off / status: dbg ready weapon (on) or dbg ready none (off): the equipped weapon drawn, the fists when none is equipped, or everything put away; OK at once when already so (cost when on: one step a frame while it goes) |
| `dbg readymagic` | - | on / off / status: dbg ready magic (on) or dbg ready none (off): the selected spell or enchanted item readied, named with its record id (or nothing selected), or everything put away (cost when on: one step a frame while it goes) |
| `dbg recorder` | - | [on/off / start / stop / mark / play FILE / status / macro [TYPE/]NAME [feature F] [what T] / lines on/off / repeat [TYPE/]NAME [N / until COND] [here] [max N]] gameplay recorder (docs/GAME_RECORDER.md): F7 records, F3/mark: a segment; play 001: recordings/001.awr; macro: awdbg/NAME.awdbg .awr, parts NAME-002 on; repeat: RESULT line a pass |
| `dbg repair` | - | ["tool id"] the repair window of a carried hammer or tongs, as its use opens it (alone: the open window's line); each Enter or click is one try (docs/INVENTORY.md) |
| `dbg rest` | - | <HOURS 1..24 / healed: Until Healed> [bed REF] the rest window's rest without it, a bed only within the use reach: its refusals, lines (water, air, enemies, another's bed; Wait-only: dbg wait), health and magicka asleep, fatigue, wilderness roll, level-up after a full rest; before, after, sleep scripts (dbAttackScript roll, chance); OK or REFUSED |
| `dbg restorestats` | `dbg restore stats`, `dbg stats restore` | health, magicka and fatigue back to their maximum; the sheet before and after on the console |
| `dbg route` | - | record NAME / stop / list / play NAME [run] [path] / status: a way walked, by hand or with goto, kept by name (awdbg/routes/NAME.route: its points, each place, the door it left by) and walked again by goto route legs and interact ref for each door, never a teleport; play starts where the route does; done: reached/failed: REASON, place |
| `dbg savecheck` | - | [mark / list LABEL [PART ...]] dbg savecheck: PART HASH (what) for place, bars, character, inventory, journal, globals, objects, actors, levelled, packages, spells, effects, standing, clock; then all 14 parts equal to the last console save's mark, or K of 14 differ: NAMES; mark: one now; list: a line an entry (cost: off none) |
| `dbg savegame` | - | [SLOT or file NAME] a manual save (quick save rule): 1-4 or Manual N, none: the first free (all used: listed, none written); file NAME: the game folder's saves/files/NAME.aws (1-24 of a-z 0-9 - _); a line: dbg savegame: saved slot N (Manual N) file F, or saved file F; time, map, cell, XYZ; slots left N, or path P; or refused: WHY (cost: off none) |
| `dbg script` | - | [steps / loadfile NAME [--quiet/--silent] [--continue] [--loaded] / run [NAME] / status / list [WORDS] / menu [WORDS] / stop / editor [load NAME / status]] Lines or bars. NAME or VOL:folder/file. Shift-arrows line/page, Ctrl-Up/Down file ends, Help/F1, F2 DF0/game, F3 up, F5 refresh. Save validates. --loaded waits for play. docs/FS-UAE-DEVELOPMENT.md |
| `dbg scriptmenu` | `dbg scripts` | [all/msq/quests/tests/gym/user] [N] [WORDS] [last] / chain [FROM [TO] / stop] the script browser: the scripts of awdbg/ by title (type a title, file or rung), category buttons, where each starts; Enter: Load checkpoint and run, Run from the current game, View info, Back; chain: main quest rungs in one session (cost: off none; open: menu.idx) |
| `dbg set playerrace` | `dbg set race` | [ID / NAME / list] zero-based race list; switch appearance in place; retain gender/class/name/equipment/level/stats; choose valid head and hair |
| `dbg setattr` | `dbg setattribute`, `dbg settattr` | [NAME VALUE ...] [uncapped] alone: the attribute menu (Find; Left/Right or a row's triangles step it; Enter types the value); NAME VALUE: base attributes by the console's SetStrength and the rest, magicka and fatigue maxima following; NAME Strength/str/0 .. Luck/lck/7; VALUE 0..100 (255 uncapped); refused in a fight; last line OK or REFUSED |
| `dbg setlvl` | `dbg setlevel` | [1..83; no argument: a list box to type the level in] the level, as the game's SetLevel sets it, with the health each level-up between gives (Endurance x fLevelUpHealthEndMult a level; off again going down); no attribute is raised; the sheet before and after on the console |
| `dbg shroompicker` | - | [1..10/list] (default 1; preserves inventory and picked state) |
| `dbg shroomtracker` | - | (picked mushrooms in this save; excludes empty plants) |
| `dbg smite` | - | on [RADIUS] / off / status: debug help for route walks, never play: while on, every actor fighting the player within RADIUS map units (default 2048) dies at once by the game's own death (body, loot, sounds, OnDeath, crime rules as the player's kill); a line per death: who, how far, where (cost when on: one pass over the 16 fight slots a frame) |
| `dbg soulgem` | - | [NAME [SOUL] / list] soul gems without a fight (docs/INVENTORY.md): NAME (petty, lesser, common, greater, grand, azura or its id) given, filled with the soul of creature SOUL (mudcrab, scamp, "golden saint") or empty, saved like any grant; list: the gems held with their souls; alone: soul traps, uses and recharges so far |
| `dbg spawn` | - | [ID [model]] a person or creature in front of you where no one stands, else beside, behind or around you; no argument: a list box (find, All / NPCs / Creatures, Hostile / Not hostile on sight (Shift+Left/Right), level, health, Fight; Space: spawn in with base attributes, default on; Enter spawns); ID: the record as the game makes it; model: its model only |
| `dbg stucktest` | - | [on / off / auto / now] [UNITS [SECONDS]]; alone: status. Am I stuck: walk, run, hop in 8 directions by his own keys; the first past UNITS (8) ends it, the run goes on; none in SECONDS (40): STUCK: place, view, body, fatigue, gains, a failure. auto (default): a goto or interact walk 3 s unmoving; on: any keys; now (cost: auto, one test a frame) |
| `dbg torchgallery` | `dbg torchtest` | [npc ID/name] same as torchtest: one NPC in the dark room, V toggles your torch |
| `dbg tpscene` | - | [list/headselection] (fresh debug scene; resets unsaved progress) |
| `dbg travel` | - | [status / ride ROW / close; bare: status] the open travel menu for a script: status lists its rows (destination, map, price, hours) and the gold; ride ROW (its number or destination) presses the menu's own Down arrow and Enter as the player does (the fare, the clock, the fade and arrival; never a teleport); close is its Escape; done: or FAILED: lines |
| `dbg travelend` | - | [openmw / old; no argument names it] how a blocked AiTravel ends (default old, not saved): both side-step as OpenMW does; old gives it up after 7 side-steps that bring it no nearer (19 s held still) and its script goes on; openmw never, as OpenMW (docs/NPC_PATHFINDING.md) |
| `dbg ver` | `dbg version` | (the AmiWind build version, the build commit and date as the image records them, and the CHIM engine version) |
| `dbg wait` | - | <HOURS 1..24> wait as the rest window does, without it: its refusals and lines, fatigue only (no health or magicka, no roll, no level-up); where the window offers Rest it waits anyway (a debug intervention, said so); before and after on the console; last line OK or REFUSED |
| `dbg weapon` | - | every weapon and shield of the game in a list box by type (type to search, Enter or a click gives one and equips it; carry only: what this engine cannot equip yet), test only, saved like any grant (docs/INVENTORY.md) |
| `dbg werewolf` | - | [on / off; no argument: the status] the werewolf form as BecomeWerewolf and UndoWerewolf make it (items off, the robe worn, the werewolf drawn, inventory and magic shut; off: own stats back, the robe away); alone: the form, parts, tables, model slots, what each view draws now, its field of view, overlay, eye height and hand-to-hand box |
| `dbg writemap` | - | on [NAME] / off / status: the trail of a run (logs/writemap/NAME.csv, wmap: lines in the remote console log): a point every 64 units or 2 s, each change of place and its door, goto legs, points and failures, fights, talks, items; NAME of A-Z a-z 0-9 - _ (26), default trail0001 on; off: no cost |

## Audio

| Command | Also | Arguments and notes |
| --- | --- | --- |
| `dbg areasounds` | - | [on/off, true/false or 1/0; no argument toggles; status] area sounds (default on, saved): the sound markers' loops, the objects' (lava, steam), the lights' (fires, lamps), the animated objects' calls (silt striders) and the regions' random sounds (winds, howls), the original's falloff; the six loudest mixed; status: what plays, its cost |
| `dbg clicksound` | - | [on/off, true/false or 1/0; no argument toggles] the menus' mouse click sound (default on, saved; also Options > Audio): the click of a window's button, of a dialogue topic or answer and of the help window's rows and buttons; every other sound stays as it is |
| `dbg door sounds` | - | on/off (default on) |
| `dbg footsteps` | - | [on/off, true/false or 1/0; no argument toggles] your own footsteps (default off, saved; also Options > Audio): by your boots (bare, light, medium, heavy), in water and swimming; NPC and creature footsteps stay on (aw_npc_footsteps) |
| `dbg music` | - | [on/off, true/false or 1/0; no argument toggles; then the switch and the stream] background music (default on; not saved): off closes the stream at once and opens none until on again |
| `dbg music custom` | - | [play / stop; no argument: status] the custom OST player (an image built with --custom-ost FILE): play your own track alone, the playlist and its auto-advance waiting; stop gives the playlist back; without a custom track: silence, never the OST |
| `dbg mwscript` | `dbg mwscript global`, `dbg mwscript result`, `dbg mwscript stats`, `dbg mwscript status` | [on/off, true/false or 1/0; no argument: what it does] (default on, saved) the game's compiled scripts (docs/MWSCRIPT_BYTECODE.md): sounds, NPC lines, music cues, journal, globals, object state, AIWander; not-yet functions logged once. Answers with the file (id1/mwscript.awm: format, scripts, bytes kept) and the counts |
| `dbg ost play` | - | 00..98 / original music filename stem (spaces as underscores) |
| `dbg prompteffects` | - | [on/off, true/false or 1/0; no argument toggles] short sounds (clicks, steps, hits, doors) are heard a tenth of a second after they start, however far ahead the sound is prepared (default on, saved); off: after all that is prepared, up to 1.3 seconds in slow places; music and dialogue do not change; soundinfo: how many joined |
| `dbg sound` | - | [MOMENT [N] / list] a sound event on the actor aimed at, else you:hello idle intruder thief hit attack flee alarm taunt pain swish miss armorhit block damage critical punch punch2 bowdraw bowshoot crossbowdraw crossbowshoot throw projectilehit cast spellhit spellfail knockdown death creatureattack roar moan scream land; N: class, school, size |
| `dbg soundlog` | - | [on [TEXT] / off; no argument: status] (off by default, not saved) one console line for every sound the game starts: its file, who started it (local, the player, an entity by name, a fixed loop), where, how far from the listener and its reach, volume, attenuation; TEXT: only the files holding it (cost: off, none) |

## Video

| Command | Also | Arguments and notes |
| --- | --- | --- |
| `dbg ashfall` | - | 0..3 (not saved, default 0, a comparison): the ash of ash and blight storms falls as a blizzard's snow, grey in ash storms and brown in blight storms (1), blown at the old ash's speed (2), as the original's own dark specks, fast, as short streaks (3); 0 the thin drift of before; with dbg atmos 1 or 3 |
| `dbg atmos` | - | 0..3 (saved, default 3): 1 rain, snow and storm ash outdoors, 2 chimney, fire and steam smoke; 3 both; 2 the smoke alone, as before v0.0.73 |
| `dbg atmos status` | - | what falls now, and the cost since the last status: the update's time a frame, the particles drawn and their drawing time a frame, the drops started and the streak pixels a frame (for the dbg atmos 3 against 2 cost A/B); the storm sprites' step, drawing and pixels a frame |
| `dbg blizzardlook` | - | 0..1 (not saved, default 1): a blizzard's snow falls as the original's, fast and slanted along the wind (1); 0 the slow drift of before, to compare; with dbg atmos 1 or 3 |
| `dbg cache peek` | - | [on/off or 1/0; no argument toggles] model cache order (saved; default on; Options > Video > Model cache): on = passes over all actors and held items only look if a model is in memory, and a frame needing more than the cache rereads only the overflow; off = as before, every actor's model kept fresh; the rcount mc field counts reads and evictions |
| `dbg cam` | - | [mark NAME / recall NAME / list / orbit [photo] [speed DEG] [ref N / mark NAME] / orbit off / pan / track / fight] (docs/CAMERA_MARKS.md) mark saves place, view, time, headlamp, fog; recall a public mark (bm1..bm5, sn1..sn5, vivec-palace) or yours, as dbg tp; orbit circles the crosshair target, player detached: +/- speed, 0 holds, wheel zoom, right click/Esc ends |
| `dbg cam fight` | - | [distance N] [photo] / status / off: an observer view that keeps the player and his current enemy (the combat state's: the enemy health bar's, else who fights him) in frame and switches with it; the player plays on, aim and blows his own; N the least distance 8..1024 (default 96); no crosshair; off: one test a frame in first person (docs/CAMERA_MARKS.md) |
| `dbg cam pan` | `dbg pan cam` | [DEGREES] [HOLD] [speed DEG] [photo] / off: a tripod pan for video from the view now: DEGREES default 360 (negative: to the left), HOLD s on the opening and closing frame (default 3), eased start and stop; speed default the field of view over 6 s (15 deg/s); player detached; nothing on screen; Esc or right click ends (docs/CAMERA_MARKS.md) |
| `dbg cam track` | - | [SPEED] forward N / to MARK [HOLD] [speed U] [photo] / off: a steadicam glide for video from the view now: N map units along the heading (negative: back) or to a mark on this map, turning to its view; eased start and stop, HOLD s on each end frame (default 3), SPEED default 32 units/s; camera noclip, player stays; Esc or right click ends |
| `dbg camera` | `dbg pov`, `dbg thirdperson` | [first / third / toggle / distance 7.5..200 / vanity on/off/now / death on/off / deathpause N / deathfollow on/off / retry on/off / body on/off / stances on/off / sway 1/2/bench / motion restart on/off / die] player view: no argument = status; vanity = idle orbit; motion restart off = the earlier way; die = test death (docs/THIRD_PERSON.md) |
| `dbg camera fpview` | - | [on/off] the first-person view of the original (default on, saved): its own field of view and the arms lag the pitch; off is the world's projection with the arms following the whole pitch |
| `dbg camera hands` | - | [on/off] the first-person arms assembled from what is worn (default on, saved); off shows the baked arms |
| `dbg camera held` | - | (read only) the light in the left hand against the hand it is drawn in, in the view now (first or third person): the item, the hand's vertices, and how far the light's attach point and its nearest vertex are from them (the look book's grip check, docs/LOOKBOOK.md) |
| `dbg camera parts` | - | [on/off] the third-person player body assembled from what is worn (default on, saved); off shows the baked body |
| `dbg camera swings` | - | [on/off; no argument toggles; each answer names the state and the arms' slash and thrust groups] one console line per swing (default off, not saved): the attack, the first-person arms' group and the body's group and first key, each with whether it follows the attack, their frames and what chose the attack (docs/COMBAT.md) |
| `dbg campfires` | - | [on/off, true/false or 1/0] fires outdoors (default on; not saved): on = campfires, braziers, fire pits, torches and flame lamps burn and light the objects around them (and, at night, the ground near the nearest); off = no flame and no fire light outdoors, at once (interiors keep their fires) |
| `dbg crosshair` | `dbg crosshairs` | [on/off or 1/0; no argument toggles / colour NAME / shape NAME / style] show the crosshair (saved; default on; also Options > Prefs); colours Warm white (default), Yellow, Green, Blue; shapes Cross (default), Open cross, Small cross, Dot (saved); a number or a name's start is enough, no name lists them; style prints all three |
| `dbg cull` | - | far detail (saved; also Options > Video > Far detail): 1 Full (everything to the fog), 3 Light, 4 Strong (default; saves from before v0.0.42 keep Full), 6 Strong + small faces (distant models drop out sooner: faster); also 0 none, 2 fog-exact (same picture as 1), 5 small faces only, 7 debug view; on = 1, off = 0; +8 fog rule, +16 cut groups (see those) |
| `dbg cursortype` | - | [1 / 2; no argument shows the value] the mouse cursor in every window (saved; also Options > Prefs > Mouse cursor): 2 Morrowind's own pointer from your game data (default), 1 AmiWind's drawn cursor; an image without the original's pointer always shows AmiWind's |
| `dbg curtain` | - | [0 / 1; no argument shows the value] the Ghostfence curtain (default 0; not saved): 0 its texture ripples (Quake's warp, as before); 1 the original's three layers slide at their own speeds and sway, composed into one glowing texture with a slow pulse (needs id1/world/curtain.awc, written by the builder) |
| `dbg cut groups` | - | [on/off, 1/0; no argument toggles] whole-structure cuts (saved as aw_cull + 16; default off until the in-game A/B): the pieces of one long structure (walkways, town walls, bridges, the Ghostfence, hillside rocks; the frame map's .cut file) are drawn, fogged and left out together, tested on the structure's box; 0 each piece on its own |
| `dbg draw distance` | `dbg drawdistance`, `dbg fog distance` | [100..4096 local units / auto; default auto] the outdoor fog/draw distance: a number is your own value everywhere (Fog distance auto off), auto = each region's own default (300 most places); no argument says which, and what limits it here |
| `dbg edge hint` | - | [on/off or 1/0; no argument toggles] where a new polygon edge's search starts in its screen row (saved; default on): on = beside the row's last edge, off = at the row's left end, as before; the picture is the same, only the time differs (for A/B on the ship and the docks); a change counts from the next frame |
| `dbg facetrack` | - | ID [orbit] [dist N] / NAME / ID N (copy N) / ref N / orbit / front / status / off; alone: a find menu (docs/CAMERA_MARKS.md) a camera on the face's own front, the head centred and whole (fov F: narrower); from anywhere, as dbg tp id; you a ghost (vanish), the world runs on; Ctrl+X, Esc or right click: back where you typed it |
| `dbg flame pixels` | - | [8..64 pixels; no argument shows it] the largest side of one particle of a placed fire, candle or lantern (saved; default 64): 64 as before (small flames keep their 48 under it); lower for less work near fires (32: a quarter of a near hearth's pixel steps); a smaller flame and a held light draw the same |
| `dbg fog` | - | on/off or 1/0 (default on: exterior and interior fog; the console value 2 = exterior fog only, interiors without their cell fog as before) |
| `dbg fog auto` | - | [on/off or 1/0] fog distance auto (saved; default on; also Options > Video > Fog distance auto): each region uses its own default from id1/world/region-draw.txt (300 most places); off = your own fog distance everywhere; the location fog still only shortens it |
| `dbg fog indoors` | - | [100..4096 local units] the indoor fog distance, its own value (saved; default 300; also Options > Video > Fog distance indoors): where a large room's fog is full and its drawing stops (a room with its own floor in id1/world/large-rooms.txt, Akulakhan's Chamber, draws at least that far); aw_fog_distance stays the outdoor one |
| `dbg fog large rooms` | - | [on/off or 1/0] fog in large rooms (saved; default on; also Options > Video > Fog in large rooms): rooms at least 1,024 units across fade into their fog at the indoor fog distance and draw nothing past it; off = they draw as small rooms |
| `dbg fog location` | `dbg foglocation` | 1/0 places in id1/world/fog-locations.txt (the HUD title's place or region, or the map) set their own day/night fog distance (Ald'ruhn 300, Balmora 300 day, 250 night; default 1 on) |
| `dbg fog region trial` | - | [on/off or 1/0] the region table's trial rows (saved; default off): on = Solstheim's regions take 540 with fog distance auto, the distance still being measured before it becomes the default; off = 300 there as everywhere |
| `dbg fog room density` | - | [on/off or 1/0; no argument toggles] a large room's fog ramp (saved; default off): off = from 44 % of the room's fog distance to full at it, as before; on = the original's rule with the room's own fog density, from the distance x (255 - density) / 255 to full at it (Akulakhan's Chamber: fogged from the eye); the draw distance is the same |
| `dbg fog room floor` | - | [-1 / 0 / 100..4096 local units; no argument shows it] a large room's own draw floor (saved; default -1): -1 the room's floor in id1/world/large-rooms.txt (Akulakhan's Chamber 900); 0 none, the indoor fog distance alone; N that floor instead, never past the room's cap; only a room with a floor of its own; from the next frame |
| `dbg fog rows` | - | [on/off or 1/0; no argument toggles] outdoor fog pass by rows (saved; default on; Options > Video > Fog pass): on = scenery right of each row's last sky pixel is fogged without the sky ray (same picture, less work); off = as before; with skyline fill on, as off |
| `dbg fog rule` | - | [on/off, 1/0; no argument toggles] no distance cut before the fog is opaque (saved as aw_cull + 8; default off until the in-game A/B): the Light/Strong far detail cut-offs and the small-faces step start at the fog distance, so nothing pops out of clear air; 0 the cut-offs as before (faster) |
| `dbg ghostfence` | - | [on/off, true/false or 1/0] animated scrolling textures (default on; not saved): on = the Ghostfence curtain, waterfalls and other turbulent textures ripple over time; off = drawn straight and still (unlit, as they are built; also stills water in interiors) |
| `dbg glow` | - | [on/off, true/false or 1/0] the glow of the Ghostfence pylons and the plume of the blight cloud over Dagoth Ur (default off until its frame cost is measured; not saved): each emitter of the original drawn as one sprite baked from its own particle system, hidden when a script disables it |
| `dbg glow draw` | - | [0..16; default 8] how many glowing plumes are drawn at once, the nearest in front (not saved) |
| `dbg glow range` | - | [256..8192 local units; default 2048] how far a glowing plume is drawn (not saved) |
| `dbg killhud` | `dbg photomode` | [on/off, true/false or 1/0; no argument toggles; hud: Ctrl+Alt+H] clean shots: hides bars, crosshair, hands, prompts, names, subtitles and overlays; full view, free camera, the fog as in play (aw_photomode_nofog 1: off; aw_photomode_noclip, _hands); Ctrl+F fog, Ctrl+H dbg hud; off returns to the start point (not saved; Options > Video > Photo mode) |
| `dbg land fill` | `dbg landfill` | 1/0 (default 1): Land Fill Independence v1, enabled LAND passes with fog on or off; 0 disables for A/B |
| `dbg land method` | - | 1/0 legacy resident LAND rasterizer (default 0, experimental); separate from the CHIM far layer |
| `dbg magicfx` | - | [0 / 1 / 2; no argument shows the value] the look of spells (docs/MAGIC_EFFECTS.md): 0 off, 1 sprites and particles (the game's default, saved), 2 also their light |
| `dbg noclipbob` | `dbg noclipwobble` | same as noclipwobble |
| `dbg oil` | - | [0 / 1; no argument shows the value] Sotha Sil's hot oil pools (default 1; not saved): 1 the original's glowing oil and dark crust plates drift at their own speeds, composed into the pool's texture, which ripples through Quake's warp as well; 0 the baked texture ripples (Quake's warp, as before) (needs id1/world/oil.awo, written by the builder) |
| `dbg photomode ui` | - | [on/off or 1/0] photo mode's own notice box and hints (saved; default on; off hides them; the Halloween scene turns them off while it runs) |
| `dbg playvid` | `dbg playvideo`, `dbg videoplay`, `dbg vidplay` | <1..17 / 01..17 / catalogue name> (drains queued game audio first) |
| `dbg puff width` | - | [1 / 2; no argument shows the value] the width of the smoke's and the steam's puffs (saved; default 1): 1 each puff its particle size across, as before; 2 twice that, as the original draws a particle, and a steam puff covers a little more of what is behind it early in its life; the plumes and the bubbles are the same at either value |
| `dbg rainlook` | - | 0..1 (not saved, default 1): the rain's drops as the original's streaks, faint white lines along their fall (1); 0 the dots of before, to compare; with dbg atmos 1 or 3 |
| `dbg render order` | - | 1 legacy / 2 mesh intersections (default) |
| `dbg seethrough` | - | [0/1/2 or on/off; no value lists them] see-through textures (default 1; not saved): 1 = cobwebs, hanging moss and leaves drawn with their see-through parts instead of solid rectangles; 2 = also seen from behind; 0 = solid rectangles as before; build option --chim-fence-twosided-faces mirror builds the back sides in |
| `dbg seethroughplaced` | - | [0 / 1 / 2; no argument shows the value] see-through faces of placed models (default 2; not saved): 2 = from each placement's own origin in rooms (hammock cloth, tapestries, cobwebs), outdoors as 0; 1 = so everywhere (outdoor trees, vines, moss; the rally-game trees need it); 0 = from the world origin, as before (not drawn) |
| `dbg setpov` | - | [1 first / 2 vanity / 3 third / off; no argument: the state] lock the view (for test stills): no idle vanity camera, Toggle POV, wheel or camera command changes it until off; a message on the screen and in the console (docs/THIRD_PERSON.md) |
| `dbg span skip` | - | [on/off or 1/0; no argument toggles] overlapping models and faces in a screen row (saved; default on): on = leave out the looks that cannot change which one is in front, off = every look, as before; the picture is the same, only the time differs (for A/B on the ship and the docks); a change counts from the next frame |
| `dbg stormsprites` | - | 0..6 (not saved, default 6): sprites flying with the wind in ash storms (grey-brown), blight storms (red-brown), blizzards (white, blue); 6 each storm its own look: sprites in ash and blight storms, streaks in blizzards; everywhere: 1 dots (Quake), 2 streaks, 3 trails (Quake II), 4 flurry (Quake III), 5 sprites; 0 off; DemoWind 5-9 shows all |
| `dbg stormsprites count` | - | 0..192 (not saved, default 0): how many storm sprites fly at a storm's full strength; 0 each look's own (dots 160, streaks 128, trails 80, flurry 128, sprites 48) |
| `dbg treecrowns` | - | [0 to 5; no argument shows the value] how trees with an alternative in the image are drawn, from the next map load (saved; default 0; Options > Video > Tree crowns): 0 the originals, 1 star crowns, 2 to 5 rally-game trees of a test image (2 crown, 3 slices, 4 crown and simple trunk, 5 slices and simple trunk) |
| `dbg vanitycam` | `dbg vanitycamera` | same as vanitycamera |
| `dbg view reject` | - | [on/off or 1/0; no argument toggles] a placed model's face wholly off one side of the view (saved; default on): on = left out before its edges are clipped, off = clipped away edge by edge, as before; the picture is the same, only the time differs (for A/B in Akulakhan's Chamber); the rcount line's cf and lf fall while bf stays |

## World / Travel

| Command | Also | Arguments and notes |
| --- | --- | --- |
| `dbg aim` | - | [YAW PITCH / actor [NAME] / follow [NAME] / follow off] the view set once: YAW 0..359, PITCH -89 (up)..89 (down), the player's whole range; actor: to a person at 3/4 of its height, a creature at its drawn body's middle (NAME: shown name or record id; none: nearest live one); follow: kept on it each frame till follow off, gone or dead; you stay in play |
| `dbg breath` | - | (no argument) breath under water and drowning (docs/PLAYER_MOVEMENT.md): the breath left of fHoldBreathTime, head under water, Water Breathing, drowning damage taken, what god mode held back (world damage, script and spell losses); the underwater sound and the water's lapping near water (files, volumes, level now) |
| `dbg dbgmap` | - | [on/off, true/false or 1/0; no argument toggles] the debug map (M), map version 1: its DEBUG / IN-GAME / WORLD / LOCAL buttons, lava colour and legend; off: map version 2, the default (the original's map in the menus' frame, the place in its title); saved as aw_map_version, from the next opening |
| `dbg door` | `dbg doorlocks` | [status / list / security / pick; none: open or close the hinged door aimed at, locks ignored] hinged doors: status counts them, list prints each (reference, how far open, lock); security: the aimed lock, its trap and owner, what a door's box says, the tool in hand and the chance, refused uses; pick: its attempt on it, as the attack's |
| `dbg door roulette` | - | [SEED] one random interior: loads you straight into a room of this disk at the room's own start and prints which (name, map id, cell number) and the seed; the same SEED loads the same room again (random tests of interior loading) |
| `dbg god` | `dbg godmode` | [on/off, true/false or 1/0; no argument toggles] Quake god mode (no damage of any kind: blows, lava, falls, drowning, spells and scripts; the HUD shows GOD) (not saved) |
| `dbg jump` | - | [status] the last jump and one now (docs/PLAYER_MOVEMENT.md): getJump's terms (Acrobatics, Jump effect, load, run key, fatigue), the race's weight, the load's parts, the take-off speed up and along, and the flight measured: how far, how high, how long, where it ended |
| `dbg levitate` | - | [on [MAGNITUDE] / off / MAGNITUDE / status; no argument toggles] the player's own Levitate effect, 1..100 (default 10): flight along the view at its speed, HUD icon, no end until off; flies where scripts disable levitation, the switch untouched; not saved, off at a load and New Game; costs one test a frame while off (docs/PLAYER_MOVEMENT.md) |
| `dbg map compass` | - | 1/0 the compass strip at the top of the view: north and the hot marker's direction, here / near / far (default 0, saved; docs/WORLD_MAP_AND_JOURNAL.md) |
| `dbg map format` | - | 2 draws the v2 world map layers (default) / 1 draws a v2 map as the v1 map (terrain and settlements only) |
| `dbg map lava` | - | 1/0 molten lava pools on the world map (M), v2 maps only (default 1, saved) |
| `dbg map marker` | - | [find TEXT / show NAME or N / add NAME / del NAME or N / clear / hot [off / NAME]; no argument lists them] the named map markers (also the marker command): find lists them with their region, show opens the map on one, add sets one at the player, clear asks Yes/No, hot sets the hot marker (saved) |
| `dbg map markers max` | - | 1-4096 how many named map markers can be set (default 256, saved); lowering it keeps the markers already set |
| `dbg map picture` | - | 1/0 inside, the local map (M) is the room's picture from above, as the original's (default 1, saved); 0 draws the outline plan (docs/WORLD_MAP_AND_JOURNAL.md) |
| `dbg map tp` | `dbg tp map` | select a destination on the world map (alias) |
| `dbg maptype` | - | [1 / 2; no argument prints it] the map's version (M): 2 the default (the original's map in the menus' frame, the place in its title, no debug buttons, no lava colour), 1 the debug map before it (also dbg dbgmap on/off); saved as aw_map_version, from the next opening |
| `dbg mark` | - | [NAME / list / del N or NAME / clear [yes] / spell] numbered debug marks of where you stand, in saves/debug-marks.txt (never in a save); back with dbg recall; spell shows the game's own Mark, where Divine and Almsivi Intervention lead from here, the last travel spell's verdict and your followers (docs/CAMERA_MARKS.md) |
| `dbg noburden` | `dbg noweight`, `dbg unburdened` | [on/off, true/false or 1/0; no argument toggles] no burden (not saved; off at New Game): the carried weight counts in no rule, no slower walk, run, swim or jump, no extra fatigue, never over-encumbered; the inventory's bar shows the load over 999999; a message says on or off (docs/INVENTORY.md) |
| `dbg noclip` | - | [on/off, true/false or 1/0; no argument toggles] flight through walls and floors (look + WASD, E/Q up and down, Shift faster); off lands where you are when you can stand there, else dbg unstuck; no use line in it unless dbg noclip use on |
| `dbg noclip use` | - | [on / off; no argument prints it] the use line in noclip: on draws the aimed thing's name and its action (E: Open, E: Take ...) as when walking, for what the use reaches in noclip (containers, items, plants; doors and people only on foot); off: the flight's own look, no use line (default off; not saved) |
| `dbg recall` | - | N or NAME: back to that dbg mark by dbg tp's route; no cast, nobody along; alone: the list |
| `dbg recover` | - | - |
| `dbg reset location` | - | 0 |
| `dbg scene` | - | ship/town/balmora/<map name> |
| `dbg scene change` | `dbg tp menu` | (scene picker) |
| `dbg superspeed` | - | [on/off, true/false or 1/0; no argument toggles; then the speeds] the old fixed fast walk/run (cl_forwardspeed, Shift x cl_movespeedkey), not the original's speed from Speed, Athletics and load; endless stamina; Speed, Athletics, Acrobatics read as 100 while on (default off; not saved; also plain superspeed) |
| `dbg tp` | - | [X Y [Z] original coords (Z: floor at/below) / mark (map marker) / seydaneen / prisonship / balmora / vivec (city, else Arena) / lordvivec / teluvirith / heartchamber / suran / suranclub / aldruhn / khuul / arenapit / mournhold / solstheim / ravenrock / skaal / place/region/room/map; alone: list, All/Exteriors/Interiors/Beings; mid-load: on arrival] |
| `dbg tp id` | - | <record id> [N] / ref <reference> [god] [vanish] [photo] [use]: to a being or object; several: listed, N picks one; ref: tp-ids.lut, else the map in play; in reach, facing it (an object: its box's nearest point; not a door: where the use key's focus is it); says map, cell, XYZ, facing; god/vanish on arrival; use: the use key, what opened; photo last |
| `dbg unstuck` | - | (nearest clear standing spot below or beside you; never into a wall or water; leaves noclip) |
| `dbg vanish` | - | [on/off, true/false or 1/0; no argument toggles] unseen, for clean shots: no damage (as god), flight through walls (as noclip), no NPC or creature sees, greets, chases, reports or attacks you; your blows, shots and spells harm and alert no one; locks open; the HUD shows VANISH (not saved; a load or New Game ends it) |
| `dbg vanish photo` | - | [on/off, true/false or 1/0; no argument toggles] vanish and photo mode in one switch, for clean shots: unseen and unhurt, a free camera through walls, the whole screen with nothing over it, and no idle orbit camera while it is on; off ends both and puts you back where it began; photo mode's own fog setting, dbg fog beside it (not saved) |
| `dbg view` | - | x y z yaw pitch |
| `dbg worldbounds` | - | [on/off, true/false or 1/0; no argument toggles] the sea current along the edge of the open world that turns you back (an AmiWind extension; on in a default build) (not saved) |

## Sky / Lighting

| Command | Also | Arguments and notes |
| --- | --- | --- |
| `dbg 24hrcycle` | `dbg daytimecycle` | [seconds per hour 0.25..60, default 1; off] steps through 24 game hours, showing each hour that long (default 24 s in all); Esc stops |
| `dbg cloudcontrol` | - | legacy/new or 1/2 (legacy also disables midnight clearing) |
| `dbg clouds` | - | on/off true/false 1/0 (default on, independent of sun) |
| `dbg cloudtype` | - | classic/veil or 1/2 (classic default) |
| `dbg date` | `dbg set time`, `dbg settime`, `dbg time` | the game date and time in every form the game shows it: the journal (18 Last Seed (Day 3)), the rest and wait window (with 9 a.m.), a saved game, the lore form with the era year (18 Last Seed, 3E 427) and day/month/year (18/08/427); month names from the game data |
| `dbg dayclouds` | - | 0..100% in 10:00..14:00 core; 09:00..10:00/14:00..15:00 fade; dawn/sunset protected |
| `dbg daynight` | - | [on/off] off holds the clock at 12:00 midday (sky, light, lamps, windows; survives map changes, not saved); on resumes from the current time; no argument toggles |
| `dbg daynightcycle` | - | on/off true/false 1/0 (automatic time; explicit set/wait still work) |
| `dbg emissive` | - | [0 or 1] glowing lanterns, flames, lava and mushrooms (default 1); no argument: query |
| `dbg exterior luma` | `dbg luma exterior`, `dbg luma outdoor` | [0..4] no argument: query |
| `dbg guardtorch` | - | [on/off/auto] (everyone's carried lights; auto: guards_torch_cycle, the original's dark hours, weathers and dim rooms), light radius 0.1..2.0 of the player torch (default 0.33) or budget N (carried lights casting a light a frame, 0..5, default 2); no argument: the carriers now |
| `dbg headlamp` | `dbg hlamp` | [on/off, true/false or 1/0] torch light without holding a torch (not saved) |
| `dbg horizon veil` | - | 0..15 (default 0 off) haze the lowest sky bands into the far fog colour so distant gaps read as haze |
| `dbg indoor luma` | `dbg interior luma`, `dbg interiorluma`, `dbg luma indoor`, `dbg luma interior` | [0..4] (brightness-enabled builds; static interior multiplier; default 1.0; no argument queries) |
| `dbg lamp lights` | - | [0..4] nearest exterior lamps, lanterns, torches and fires lit at night, each a torch's worth (default 2; 0 off) |
| `dbg lamps` | - | status of the night lamps here: map, night, cached and lit lamps, night windows |
| `dbg light hue` | - | [R G B 0..255] colour of torch, lamp and window light (default 255 210 140); no argument: current |
| `dbg luma` | - | no argument: current indoor and outdoor luma, then how to set them |
| `dbg night light` | - | 1 light-space night (default): lamps, glows and torches keep their light / 0 old whole-frame night remap |
| `dbg night tint` | - | 0..100 hue strength of the night tint with night light 1 (default 100) |
| `dbg night windows` | - | 1/0 window glass glows at night (default 1; an AmiWind addition, the original windows never glow) |
| `dbg nightclouds` | - | auto/clear/partial/overcast (night-only, stable game-day prototype) |
| `dbg nightsky` | - | on/off true/false 1/0 (night layer including moons; default on) |
| `dbg nightskymode` | - | legacy/clear or 0/1 (midnight clear default, return by 04:00) |
| `dbg outdoorlantern` | - | [0.25..3.0] light radius of exterior lamps and lanterns at night, relative to the torch (default 1.0) |
| `dbg palette set` | - | the palette set showing here (0 the shared one, or an area's own: a whole set or light tables only, its flags), the one this place asks for, whether switching is on, and the last switch's time and bytes read (docs/PALETTE_PER_AREA.md) |
| `dbg palette sets` | - | 1/0 (default 1, saved) an area with a palette set of its own shows it: Solstheim's land and sea, Akulakhan's Chamber's light tables (config/palette-sets.json); 0 = the shared palette and light tables everywhere |
| `dbg red tint floor` | - | 0..100 (default 70, saved) the least share of the red light's hue on every light row in Akulakhan's Chamber (its palette set's flag) and the rooms of config/red-tint-floor-rooms.json (none today), so dim red-lit surfaces stay red, not brown; every other room uses the plain table; 0 = the plain table there too |
| `dbg sky` | - | on/off true/false 1/0 (sky/fog presentation; time control is separate) |
| `dbg skyhaze` | - | 1/0 (default 1): the sky fades toward the fog colour as the draw distance gets shorter (none at 540 and beyond), so fogged buildings and sky meet in one haze; 0 = the sky as before |
| `dbg skyline fill` | `dbg skylinefill` | 1/0 object silhouetting horizon: sky below fogged far scenery takes the fog colour; experimental and buggy (sprites need their shapes from the alpha channel); tested but subpar results, kept for future improvement (default 0: land-outline horizon) |
| `dbg skyspeed` | - | [0..100] (cloud multiplier; default 0.00333333333 = 1/300 of old speed) |
| `dbg skytype` | - | 1/2/3 or V1/V2/V3 (V3 extra stronk default) |
| `dbg starsky` | - | on/off true/false 1/0 (stars and nebula; default on) |
| `dbg startwinkle` | - | on/off true/false 1/0 (slow, faint pulse of a few bright stars; default on, saved; off = steady stars) |
| `dbg sun` | - | on/off true/false 1/0 (default on, clock still advances) |
| `dbg timeofday` | - | [0..23.999 or morning/night/midday/day/evening/sunset/sunrise/dusk/dawn] |
| `dbg torch flame` | - | [classic/brightbase/sparks or 1/2/3] no argument: current style |
| `dbg torch radius` | - | [32..288] (player + admitted guard lights; default 192, classic 144) |
| `dbg torch strength` | - | [0..1] (player + admitted guards; default 0.7; local light only) |
| `dbg warm light` | - | 1/0 torch, lamp and window light takes the light hue (default 1) |
| `dbg weather` | - | [on/off / skyonly / auto / reset / NAME / look on/off / sounds on/off / flash on/off] region weather (on, saved; skyonly: sky, fog; off: clear); NAME (clear .. blizzard) held until auto or reset; look: fog, clouds; sounds: rain, storms, thunder; flash: lightning (saved); none: weather, region id (ChangeWeather, ModRegion take it), chances |

## Ui / Console

| Command | Also | Arguments and notes |
| --- | --- | --- |
| `dbg console bg color` | - | black/blue/gray or R G B |
| `dbg console font` | - | small/normal |
| `dbg effects` | - | (no argument) the active effects on you (docs/HUD_ACTIVE_EFFECTS.md): each icon's effect and sources, the places taken by you and by the others and the effects refused for want of one, the pictures held and read, the strip lines the debug HUD gives them |
| `dbg effects bound` | - | [on/off or 1/0; no argument toggles] looks at the active effects (saved; default on): on = each look ends at the last effect in use, off = it goes through all 96 places; the same effects either way, for speed comparisons |
| `dbg font` | - | readable/retro |
| `dbg help` | - | [WORD] these commands, in the help window (arrows, wheel, Page Up/Down scroll; F finds, I the topic index; Esc back to the console) or listed here, as help type says; WORD: the commands it starts or the group it names (help audio); help mw: the original's console commands; scripts and the remote console get the list |
| `dbg help find` | - | [WORDS] the help window with its find line filled: only the commands whose words or text hold WORDS (letters and digits, any case), under their groups; F in the window, Backspace widens, Esc clears it; alone: the find line ready for typing |
| `dbg help here` | - | [WORD] the list in the console once, whatever the help type (Enter: next page, q: stop) |
| `dbg help index` | - | the help window at its topic index: the groups as a list (I in the window); Enter or a click opens the full list at that group, Esc goes back to the list |
| `dbg help type` | - | [1 / 2] how dbg help shows: 1 the list in the console, 2 the help window (default 2, saved: aw_console_help_displaystyle); no argument: which |
| `dbg help win` | `dbg help window` | [WORD] the help window once, whatever the help type |
| `dbg hudeffects` | - | [on/off, true/false or 1/0] the active-effect icons under the view and on the Stats window (default on, saved): up to three rows, the last place "+N" for the ones that do not fit; off hides them (V in the Stats window still lists every active effect) |
| `dbg journal` | - | [topic NAME] the journal book, as its key opens it; topic NAME: that topic page's entries as its reader reads them, one line each in the order heard (speaker, INFO entry, as said or with the values of now, its text), then the count; the book stays shut |
| `dbg mw help` | - | the original game's console commands that work in AmiWind (tgm, coc, player->AddItem, SetStrength and the rest; docs/CONSOLE_COMMANDS_MORROWIND.md), page by page from the disk; also dbg help mw |
| `dbg mw target` | - | [ID / clear; no argument: the finder] the target of the original's commands typed without id->: a list of this map's references with an id, nearest first (name, id, kind, distance), typed to filter; Enter sets it and the input line shows [id->]; clear: the player again |
| `dbg ui dialogue` | - | 1/2/3/4 (default 3) |
| `dbg ui font` | - | 16/14/12/fallback |
| `dbg ui ink` | - | original/readable |
| `dbg ui invstyle` | - | [1/2; no argument: the setting] the inventory's style (default 2, saved): 2 the item's information beside the pointer while it rests on a row, I on an item opens its information box, Q (aw_key_inv_close) or Esc back to the game; 1 the window as before: no tip, I or Esc closes it; P opens the box in both |
| `dbg ui journalbuttons` | - | [1-5; none prints it] journal index layout (default 5, saved): 1-4 two letter columns: 1 Topics, Quests in the bottom corners, Cancel on the tip; 2 all stacked between the columns; 3 Topics over Quests at the top, Cancel on the tip; 4 as 3 with a line between; 5 tabs at the top, letters in four rows between two rules, Cancel below |
| `dbg ui labels` | - | below/topright/hudleft |
| `dbg ui layout` | - | 1 legacy / 2 full width / 3 padded content (default) |
| `dbg ui loadingbar` | - | [1/0] the bar on the loading screens (default 1, saved): moved by the load's own reads and a room's models, drawn again when it moves, one console line per load step and one at the end, the step under the bar with dbg hud on; 0 the box without it, as before |
| `dbg ui namelabels` | - | amiwind/morrowind (amiwind: name and action only below the view, the default, with a status line under the action for a locked or trapped door or container, such as (Locked, level 50, trapped), and that action key first, such as (E: Unlock) or (Mouse1: Pick lock); morrowind: also the framed box over the view) |
| `dbg ui palette` | - | (no argument) the palette the screen is drawn through now: game palette (with its colour shifts), game palette (unshifted), title art palette (the title menu only), Duel page palette (its picture only), loading art palette or black palette; every other menu of a running game reads game palette |
| `dbg ui paused` | - | [1/0] the Paused caption on the menu Escape opens in play (default 1, saved): 0 shows the AmiWind logo there, as on the title menu (the original game has no caption) |
| `dbg ui preview` | - | - |
| `dbg ui readingfont` | - | [1/2; no argument: the setting and the font drawn] lettering of books, scrolls, notes and the journal: 2 font option 2, the reading font at 16 coverage levels, edges blended into the page (always the default; no menu row); 1 font option 1, the older lettering, this session only (never saved); same letter widths and lines |
| `dbg ui targetnames` | - | on/off (after creation) |
| `dbg ui targetplace` | - | below/topright/hudleft |
| `dbg ui textbox` | - | [1/2; no argument: the setting] text box type for spoken lines and notices: 1 the strip rises in and blackens the strip under the view, 2 the same box drawn at once with nothing outside it covered, the stat bars stay visible (default 2, saved; also Options > Prefs > Text box) |
| `dbg ui titlemenu` | - | [1/2/3; no argument: the style and every flag] the title menu (default 3, saved; also Options > Prefs > Title menu): 3 four rows centred, the version line in the console font; 2 four rows at the left; 1 every row, no scrollbar |
| `dbg ui topiccolours` | - | 1/0 the topic list's colours: a topic whose answer is for this speaker alone in blue, one with nothing new left in grey (default 1, saved; also Options > Prefs > Topic colours); no argument: the setting |

## Input

| Command | Also | Arguments and notes |
| --- | --- | --- |
| `dbg charactermenu` | - | name NAME / ok / race RACE / class CLASS / sign SIGN / review; list race/class/sign; status; stop: the opening's windows worked with their own keys (id or name, _ for a space; Yes in the box; never under a book or container window); waits 300 s for the window; at dbg menudelay's pace; last line: charactermenu: STEP WORD: done / FAILED: why |
| `dbg dialrows` | - | (no argument) the open conversation's topic rows (rectangle x y w h, label, state drawn: exhausted, specific, greyed), layout generation, what is lit under the pointer (topic row, link or choice; over or pressed), each gold row state's colour (ink entry, shown, wanted RGB); Enchanting: its name and targets (id, rectangle, off, hover, sel, key, label) |
| `dbg exitmenu` | - | (no argument) Escape, as a player presses it, until play has the keys: closes the pause menu, Options, a window or a conversation, skips a video; refused on the title menu (no game); at dbg menudelay's pace; done: / REFUSED: / FAILED: lines |
| `dbg input trace` | `dbg inputtrace` | on/off true/false 1/0 (alias; default off) |
| `dbg invrows` | - | (no argument) the open inventory's rows for a scripted click: layout generation, category, sort, count, top, selection; each visible row's rectangle (x y w h), count, worn mark, id, name; the row lit under the pointer (over, pressed or none, why); the item tip by it (caption, lines, box, tips made) or none, why; the last sound asked (id, played or not) |
| `dbg menu pick` | - | LABEL: a row of the title or pause menu, a question's button or a credits page, by its label, with the menu's own Up/Down and Enter; a greyed or absent row is refused; at dbg menudelay's pace; done: / REFUSED: / FAILED: lines |
| `dbg menudelay` | - | [MS / off; no argument: status] the pause in milliseconds before each scripted window key press (menus, conversations, character creation, the name entry) and the glide time of each scripted pointer move, to watch a test run at a set pace; 0 or off (the default): at once; not saved, a load and New Game set it off (cost when on: one queue look a frame) |
| `dbg menurows` | - | (no argument) the open menu's rows, tabs and buttons: rectangle x y w h, enabled or greyed, the selected one; the scroll and its bar |
| `dbg pointer` | - | move DX DY / to X Y / down / up / rdown / rup / where: moves the open window's pointer and presses or releases the left button (down, up) or the right (rdown, rup: the inventory's item menu) through the mouse's own input path; each step prints a Pointer line, and in a conversation, the inventory or the travel menu what is lit under it (for scripted tests) |
| `dbg screen` | - | [push on/off / status; no argument: one report of the next frame] the screen as lines of schema aw-screen 1 (docs/DEBUG_SCREEN_REPORT.md): windows top first, texts, clickable targets with rectangle, label and record id, pointer, generations; push: a report at each change. Off by default, costs nothing; push on 1 to 24 us a frame, a report 0.3 to 30 ms |
| `dbg sendkey` | - | KEY: tap one named key (Esc or Escape, Enter or Return, Tab, Space, Backspace, Delete, Left, Right, Up, Down, Home, End, PageUp, PageDown). Case insensitive. Use Esc in play to open the pause menu. Enter in Alchemy can brew a potion. |
| `dbg sendkeycombo` | - | COMBO [MS] / release: hold keys together (SHIFT+W 1500: run 1.5 s) by the player's bindings; MS 1 to 10000, none: one frame. SHIFT, CTRL, ALT, letters, digits, sendkey's names, F1-F12, MOUSE1-3, LMB/MMB/RMB. A second combo adds to it. Let go on time, on release, or when the link closes, a window opens or the map changes (held: a few compares a frame) |
| `dbg sendkeys` | - | TEXT: type into the focused opening player name or potion name. ASCII letters, digits, spaces, apostrophe and -._+,: only. Quote text containing spaces or punctuation. Preserves case. No Enter. A fresh potion suggestion is replaced. Refuses missing focus or overflow. |
| `dbg sendmouse` | - | LMB / MMB / RMB [MS] / move X Y / release: hold a mouse button as sendkeycombo does (LMB 600: a blow; no MS: one frame), or move the mouse (move 680 0: a right turn). With the debug HUD on too: LMB strikes and pins nothing, RMB and MMB leave it open (MOUSE1-3 in a combo are the player's click). In a combo: W+LMB (held: a few compares a frame) |
| `dbg sensitivity` | - | [0.1..20, one decimal; no argument prints it] mouse sensitivity, Quake's sensitivity setting (saved; default 3, unchanged; also Options > Controls > Mouse sensitivity, 0.5..10 in steps of 0.5) |
| `dbg watchpace` | - | [on / off; no argument: status] on: the automated walk, aim and fight turn the view at 120 degrees a second, not in one frame, and a scripted press under unread text (message box, conversation, book page, journal notice) waits 1 s per 3 words first (1.5 to 15 s); off (default): full speed; not saved (cost when on: one view compare a frame) |

## Diagnostics

| Command | Also | Arguments and notes |
| --- | --- | --- |
| `dbg actorclip` | - | [on/off, true/false or 1/0; no argument toggles] creatures collide only up to their drawn body, not in a person-sized box (on in a default build; off: the person box for every actor) (not saved) |
| `dbg actorstate` | - | [REF / fights / counts / trace [on/off]] an actor's health, magicka, fatigue, death, AI package, read directly (nothing written): record, fight sheet, entity field, reading; no argument: the actor aimed at; counts: frame, reads, records a read made, sheets loaded and stored; trace: each sheet load and store, its reason (cost: off none) |
| `dbg all` | - | [on/off, true/false or 1/0; no argument toggles] every debug display: off = the console stream, debug HUD, overlays, coordinates, FPS, RAM icon and the pushed reports (rcount, fpucount, input trace, loadtrace, combat readout, npclod show, events); on = the overlays, coordinates and console stream back; the compass stays |
| `dbg blockers` | - | - |
| `dbg cell` | - | (original Morrowind cell here: exterior grid CELL x,y, or interior INT n with its full cell ID; the debug HUD shows the same at the end of its shorter row) |
| `dbg compass` | - | on/off true/false 1/0 (default off) |
| `dbg consolestream` | `dbg consolelog`, `dbg consoleout`, `dbg quietconsole`, `dbg verbose` | [on/off/silent/status/bench [N]; bare: status] console text (saved, default on, Options > Prefs). off: no running feed; replies, errors still show. silent (quietconsole): replies only to scripts' files, remote log. Bug report: on before reproducing; dbg all on restores it. dbg bench results, console closed: in their files |
| `dbg coords` | - | on/off |
| `dbg creaturebox` | - | [on/off, true/false or 1/0; no argument toggles] creatures are aimed at and struck in the box of their own model (on in a default build; off: the person box for every actor); aw_aim actor prints the box and the melee contact height (not saved) |
| `dbg dimensions` | - | - |
| `dbg drawlist` | - | [next / death / off; bare: status] one frame's draw list to the console and drawlist.txt in the remote folder: every entity (number, model, origin, angles, frame, skin, drawn box; listed by the relink, the body join or later; an NPC from parts by its entity); next = the next frame, death = the death camera's first frame; nothing kept while off |
| `dbg edicts` | - | (read only) the entity table: its last line, edicts: MAP N of 600 used (the map's high-water mark), the live, the freed slots reusable now and still waiting their half second, the slots to spare, the session's peak and its map |
| `dbg ent` | - | print and pin the current crosshair target; raw entity, source id/ref when retained, model and position. Snapshot, not live; merged scenery may have no source identity. |
| `dbg events` | - | [on [KIND ...] / off / status] the game's changes as Event: lines with ids; KIND: journal (notice, entry, quest), quest, topic, item, bounty, faction, spell, global, death (your kills), box (notice, button), dialogue (opener, greeting, topic, choice), attack (cause, placer), all 3 with the place; none: all. Off by default, unsaved; off: a pointer test |
| `dbg eyeheight` | - | [offset above player origin] |
| `dbg fps` | - | on/off |
| `dbg fpu` | - | (CPU and FPU support library status: 68040.library/68060.library resident or none) |
| `dbg fpucount` | - | [0/1] once a second: per-frame counts of brush model rotations (and rebuilds), direction vectors, table sine/cosine lookups and NPC targeting (average/peak) |
| `dbg gold` | - | (read only) the gold the player carries, as Gold: N carried (gold_001): the count a script's player->GetItemCount gold_001 reads |
| `dbg hands` | - | - |
| `dbg heap` | - | (current hunk clearance and load peak) |
| `dbg hud` | - | on/off true/false 1/0 (no argument toggles); click-to-pin raw target identity (not saved), shown under the stat bars; a CHIM placement is named by mesh, reference and cell. Attack selects while on; right click or off leaves it and restores attacks after releasing the button. Use dbg overlay for overlays without inspection. |
| `dbg hud type` | - | 1 original / 2 compact (default) |
| `dbg logs live` | - | [on/off, true/false or 1/0] write the diagnostic logs (DEBUG.TXT, walk-profile.csv, frame-stalls.csv, heap-audit.log, cell-load-profile.tsv, music-events.csv, ...) as they happen, for benchmarks; default off: kept in memory (oldest lines drop) and written at Exit game or with dbg savelogs (saved once set) |
| `dbg logtofile` | - | [NAME / off / export NAME [log / frames / combat] [OUTPUTNAME]; bare: status] console into logs/NAME.log, tables logs/NAME/frames.csv and combat.csv, shots into shots/NAME/. Close with off before export to DF0: (cost: off a test a print, frame, blow; on 12 KiB; export 8 KiB) |
| `dbg npcfloors` | - | (read-only ground-contact report) |
| `dbg npclod` | - | [auto/0/1/2/3 / target <0..3/auto> / show on/off / bands <d0> <d1> <d2> / stats] NPC model levels (--npc-lod on builds): 0..3 forces a level on every NPC, auto = distance bands; target = the NPC under the crosshair; show labels level, triangles, KiB, distance; bands sets the edges live; stats (not saved) |
| `dbg npcs` | - | [talk [ID]] the NPCs of the area with their positions; talk: open the dialogue window with the nearest NPC or talking creature that has topics (or record ID), turned to face it, as Talk (E) does |
| `dbg overlay` | - | on/off true/false 1/0 |
| `dbg playstate` | - | [once / on / line / line 1-5 / off] the game as text, for play over serial. on, each second: P1 place, view, vitals; C1 aim, enemy, last hit; E1 the nearest 4 foes. line, now or 1-5 a second: S health, the foe's place and act, walls; BLOCKED what stops you. - none, ? not known; ends with the link; not saved (cost when on: 2 to 6 lines a second) |
| `dbg pos` | - | - |
| `dbg pose16` | - | [on/off, true/false or 1/0; no argument toggles] skeletal actors posed on the 16-bit grid (257 steps in each byte step: a claw or a finger keeps its width; faces: rigidhead) or on bytes (off, the default); 769 KiB of posed frames, 385 KiB when refused, bytes when both are; asked again at each map change, with a console line (not saved) |
| `dbg probe` | - | (slow floor audit) |
| `dbg rcount` | - | [0/1/2/3/4/5] once a second: renderer counts per frame (brush models, faces, clip fragments, edges, spans, surface cache, alias models) and times; mc = models read from disk / cache evictions in that second; 2 = state file only; 3 = 2 + brush models (walk/emit, distance x size, leaves per placement); 4 = 3 printed; 5 = where each model's faces end |
| `dbg rigidhead` | - | [on/off, true/false or 1/0; no argument toggles] a person's head and hair as one rigid piece on the head bone, not rounded to the posed grid: its points keep their places in every pose (the mouth still talks); on, the default; off: the whole body from the grid, as before; 1,568 bytes; a console line at each change (not saved) |
| `dbg save status` | - | the saves as they stand (read only): autosave on or off and how many kept, this character's autosaves, the next one due, what holds it now (a fight, a menu, the air, ...), a save queued for a script step, the last save's outcome, saved actor rows, change entries; Console saves: the console's save commands, manual slots used; debug-use mark |
| `dbg savelogs` | - | write the in-memory diagnostic logs to the game folder now (also done at Exit game) |
| `dbg screenshot` | - | [NAME] the last frame as a PCX in shots/ of the game folder (shots/SEGMENT/ while dbg logtofile is open): NAME.pcx (A-Z a-z 0-9 - _, up to 26) or shotNNNN.pcx, never over another; one line names it and its place: map, interior/exterior, game, cell, region, global and local XYZ, facing, tilt, game time, the dbg hud click (cost: off none) |
| `dbg sealevel` | - | on/off |
| `dbg serial` | - | [0 / 1 / 2 / 3; bare: the level] the serial debug link (experimental; 0, closed, by default): 1 reads the state and the console, 2 also runs scripts sent over it, 3 also captures lines the screen does not show; ordinary single-player play only; -awserial at start is 2 (docs/EXPERIMENTAL-SERIAL.md) |
| `dbg serial poll` | - | [0 / 1 / 2 / 3 / 4; bare: the mode] how many finished serial steps the open link takes each frame: 0 one every other frame, 1 one every frame (the earlier timing), 2 up to 3 (the default), 3 up to 6, 4 up to 12; set before the link opens or while it is connected, no reconnect; any other value means 1 |
| `dbg show fps` | - | [on/off] |
| `dbg showram` | - | on/off |
| `dbg speech` | - | (the voice lines playing now: speaker, sound, where the mouth timing comes from (the .lip beside it or its samples), level and pose frame; then the talk pack's counts and memory. A/B, not saved: aw_speech_envelope 0 = baked .lip only; aw_talk_skeletal 0 = skeletal mouths shut) |
| `dbg status` | - | (read only) which debug displays are on: the console stream, the debug HUD, the overlays and coordinates, the FPS counter and RAM icon, and the reports the engine pushes by itself; dbg all off turns them all off |
| `dbg sweep` | - | [actors/plants/doors/lights/statics] each entity class of the loaded area: what the image ships (map entities, door bank, harvest catalogue) against what is live; names each failure (actor without model or animation, disabled but drawn, harvestable but not pickable, door without a link; hidden ones counted); last line SWEEP RESULT ok/FAIL (read only) |
| `dbg transactionlog` | - | [on / off / status; bare: status] every change of what the player carries as a Transaction: line: the item, before -> after, its cause and the other side (a barter, service, script, take, drop, use); none named: its caller's address. Each deal one more line: what he gave and received. Off by default, unsaved; status: the sums |
