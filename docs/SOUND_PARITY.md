# Sound parity: every sound of the original and where AmiWind plays it

_Last updated with AmiWind v0.0.76-dev3 (24 December 2026)._

<!-- contents start -->
## Contents

- [What the table is](#what-the-table-is)
- [How it is checked](#how-it-is-checked)
- [The runs](#the-runs)
- [Every event](#every-event)
- [The routes](#the-routes)
- [Every sound record](#every-sound-record)

<!-- contents end -->

## What the table is

Every sound record (SOUN) of Morrowind, Tribunal and Bloodmoon, with every place the original game asks for it, and
where AmiWind asks for the same sound. The places come from the game data itself and from OpenMW's source, which is
the reference for how the original behaves:

- the records that name a sound: a light's loop, a door's opening and closing, a region's ambient sounds, a creature's
  sound generators, a magic effect's cast, bolt, hit and area sounds (and its school's, when the effect names none);
- the scripts (PlaySound, PlaySound3D, PlayLoopSound3D and their volume and pitch forms, StopSound,
  GetSoundPlaying) and the dialogue results;
- the sound keys of the animation files (a 'sound:' text key names a record);
- Morrowind.ini's weather and water sounds;
- every sound id OpenMW's engine code and its own scripts name, with the file and line.

`tools/sound_parity.py census` writes that list (config/sound-census.json). config/sound-parity.json holds the
routes: each one is an event of the game (a footstep, a door, a spell's cast), the uses it covers, its state in
AmiWind and the code that asks for the sound there. The tables below are generated from both
(`tools/sound_parity.py render`); they are not written by hand.

The states of a route:

- **plays**: AmiWind asks for the sound at that event; the file and line are given.
- **partial**: it plays in some of the original's cases; an open register entry holds the rest.
- **missing**: AmiWind plays nothing there; an open register entry holds it.
- **not-implemented**: the event itself is not in AmiWind yet; an open register entry holds it.
- **outside**: a use that is not the original game's (OpenMW's game pad support, its own script interface).
- **not-a-sound**: a name in OpenMW's code that equals a sound id but plays nothing (a weather's name).

A record's row is **plays** when every one of its uses in the game plays, **partly** when some do, **missing** when
none does.

Every place is also a row of its own, an **event row**:

- every call site of OpenMW's game code and of its own scripts that plays, says or stops a sound: its file and line
  in that tree, the function it is in and what it plays (a record, an item's up or down sound, a voice line of a
  topic, a light's or a door's own sound). The census reads them from OpenMW's source; the table's events give each
  one its event, its state and where AmiWind plays it;
- every record and kind of use outside that code (a record field, a script, a dialogue result, a Morrowind.ini value,
  an animation key), with its route's state;
- every record nothing uses (**unused**).

An event row is **plays**, **partly** (a partial event or route), **missing** (missing or not implemented),
**outside** or **unused**. A call site that only passes on the sound its caller names (the window manager's own
playSound, an action's sound, the dialogue's voice line, the script interface's sound bindings) is a **relay**: it is
listed and not counted, since its callers are the rows. A missing event whose register entry is still to be written
says so (to be filed); it counts as missing like the others.

## How it is checked

`tools/sound_parity.py check` runs at every gate (tests/test_sound_parity.py). It refuses:

- a use of a sound that no route covers (a new sound the original plays, with no counterpart and no entry);
- a call site of OpenMW's code that no event covers, and an event that covers none;
- a route that covers nothing any more;
- a **plays** or **partial** route or event whose code is gone (the text it names is no longer in the file);
- a **partial**, **missing** or **not-implemented** route or event without an open register entry (or, for an event,
  one still to be filed), or whose entry is fixed or closed (the sound plays now and the table says otherwise);
- a missing route whose expected code is in the engine now (the table is stale: the route moves to plays);
- a history whose last run has other figures than the table;
- a page whose tables differ from what the data renders.

The table says where the engine asks for a sound. Hearing it is a separate check, made in a session of the native
build with the sound list of that session.

## The runs

Every census, and every change of the table that moves its figures, adds one run (one line) to
config/sound-parity-history.json: when, the version and the commit it ran on, the OpenMW tree, what ran, and the
figures per state, of the event rows, of the records and of the routes, and of the event rows per kind
(`tools/sound_parity.py census`, `tools/sound_parity.py render`). The line is never written by hand. The game's
tracker row for sound effects is drawn from the same figures: `tools/sound_parity.py tracker` writes the event rows
in the game and those that play.

<!-- sound history start -->

**The last run:** 2026-12-24 05:22 UTC, v0.0.76-dev3 at commit 22d3a1b015, OpenMW c0790fc755, the table changed. Event rows: plays 409, partly 253, missing 117, outside 30, unused 47, relays 20. Records: plays 508, partly 6, missing 40, outside 0, unused 47.

**The run before:** 2026-12-24 05:15 UTC, v0.0.76-dev3 at commit 22d3a1b015, OpenMW c0790fc755, the table changed. Event rows: plays 409, partly 253, missing 116, outside 31, unused 47, relays 20. Records: plays 508, partly 6, missing 40, outside 0, unused 47.

**What changed:** events: missing +1, outside -1; records: no change; routes: no change.

| Run | Version | Commit | What | Events (plays / partly / missing / outside / unused) | Records (plays / partly / missing / outside / unused) |
|---|---|---|---|---|---|
| 2026-12-24 05:22 UTC | v0.0.76-dev3 | 22d3a1b015 | table | 409 / 253 / 117 / 30 / 47 | 508 / 6 / 40 / 0 / 47 |
| 2026-12-24 05:15 UTC | v0.0.76-dev3 | 22d3a1b015 | table | 409 / 253 / 116 / 31 / 47 | 508 / 6 / 40 / 0 / 47 |
| 2026-12-24 05:15 UTC | v0.0.76-dev3 | d4780ca68f | table | 399 / 253 / 126 / 31 / 47 | 506 / 8 / 40 / 0 / 47 |
| 2026-12-24 03:52 UTC | v0.0.76-dev3 | d4780ca68f | census | not counted | 490 / 9 / 55 / 0 / 47 |

<!-- sound history end -->

## Every event

<!-- sound events start -->

**856 event rows**: one per call site of OpenMW's game code that plays, says or stops a sound (195, OpenMW c0790fc755), one per record and kind of use outside that code (a record field, a script, a dialogue result, a Morrowind.ini value, an animation key), and one per record nothing uses. plays 409, partly 253, missing 117, outside 30, unused 47. In the game: 779 rows, 409 play (52 %). Relays, listed and not counted (they pass on what their caller names, and the callers are the rows): 20.

| Kind | plays | partly | missing | outside | unused | relay |
|---|---|---|---|---|---|---|
| OpenMW code | 96 | 25 | 31 | 28 | 0 | 16 |
| OpenMW Lua | 10 | 0 | 3 | 2 | 0 | 4 |
| creature sound generators | 229 | 0 | 0 | 0 | 0 | 0 |
| magic effects | 0 | 48 | 0 | 0 | 0 | 0 |
| scripts | 33 | 109 | 0 | 0 | 0 | 0 |
| dialogue results | 1 | 0 | 0 | 0 | 0 | 0 |
| Morrowind.ini | 9 | 2 | 0 | 0 | 0 | 0 |
| lights | 6 | 0 | 0 | 0 | 0 | 0 |
| doors | 0 | 27 | 0 | 0 | 0 | 0 |
| regions | 0 | 42 | 0 | 0 | 0 | 0 |
| animation keys | 25 | 0 | 83 | 0 | 0 | 0 |
| records nothing uses | 0 | 0 | 0 | 0 | 47 | 0 |

**The events of OpenMW's call sites**, first match first (the call sites each one covers, its state, where AmiWind plays it):

| Event | What happens | Sites | State | Where AmiWind plays it | Register |
|---|---|---|---|---|---|
| `relays` | A call that only passes on the sound its caller names: the window manager's own playSound, an action's sound, the dialogue's voice line, the script interface's sound bindings and its sound events | 20 | relay | its callers are the rows: each of them is listed with the event it plays | - |
| `menu-size` | The window sound (Menu Size): OpenMW plays it when a game pad moves the focus from window to window | 1 | missing | none: OpenMW plays it only when a game pad moves the focus from window to window, with its controller menus on (mwgui/windowmanagerimp.cpp setActiveControllerWindow), never for the mouse; no record field, script, dialogue result or Morrowind.ini value names it; when the original's own program plays it is not read yet, so it stays missing until it is | MENU-SIZE-SOUND-SILENT-73 |
| `controller` | A game pad's buttons in the windows, and the window focus a game pad moves | 27 | outside | OpenMW's game controller support, not the original game's | - |
| `lua-buttons` | A button of OpenMW's own script interface | 1 | outside | OpenMW's own script interface (its settings pages), not the original game's | - |
| `esm4-door` | A door of a later game's data files opened | 1 | outside | OpenMW's handler for the doors of later games' data files (ESM4), not Morrowind's | - |
| `npc-load-door` | A person, not the player, uses a door that leads to another place | 1 | outside | OpenMW's own: it makes such a use a no-op, as the original does, and gives it the locked sound (mwclass/door.cpp 116-123) | - |
| `equip-use` | An item put on or readied from the inventory: its up sound | 6 | plays | aw_worldui.c:916, aw_fight.c:372 | - |
| `drink-eat` | Drinking a potion, eating an ingredient | 2 | plays | aw_alchemy.c:215, aw_alchemy.c:248 | - |
| `world-pickup` | An item taken in the world: its up sound | 1 | plays | aw_inventory.c:5492: the use key on an item in the world, its take from a book's or scroll's window too (since v0.0.76) | - |
| `werewolf-refusals` | A werewolf refused what it cannot do: take an item, open a container, read, use | 1 | missing | none | WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 |
| `container-window` | The container window: a thing taken or put in one step (its down sound), Take All (the first thing's up sound) | 2 | plays | aw_cstrip.c:512, aw_cstrip.c:496: since v0.0.76 | - |
| `drag-drop` | An item picked up in a window and laid down in another one or in the world | 2 | plays | aw_worldui.c:952, aw_cstrip.c:512: the windows move things by keys and buttons, with no dragging: the inventory's Drop plays both sounds, the container window its move's | - |
| `barter` | The Barter window: a thing put into the offer or taken out of it, refused, the trade closed | 5 | plays | aw_dialwin.c:1453, aw_dialwin.c:1506, aw_dialwin.c:1642 | - |
| `inventory-pickup` | An item taken from the world while the inventory is open | 1 | missing | none: the inventory window takes no item from the world | ITEM-UP-DOWN-SOUNDS-SILENT-73 |
| `script-drop` | A script drops an item from an actor (Drop): its down sound | 1 | missing | none | ITEM-UP-DOWN-SOUNDS-SILENT-73 |
| `ready-weapon` | A weapon, a lockpick or a probe readied and put away: its up and down sounds | 2 | plays | aw_mwhost.c:11285 | - |
| `thrown-drawn` | A thrown weapon (a dart, a star, a throwing knife) drawn into the hand for the next throw: its up sound | 1 | missing | none | to be filed (thrown-drawn) |
| `quick-keys` | An item or spell set on a Quick Key: its down sound | 1 | missing | none: there is no Quick Keys menu | to be filed (quick-keys) |
| `window-slot` | A thing chosen for a window's slot: another repair tool in the repair window, an apparatus in the alchemy window: its down sound | 2 | missing | none: the repair window keeps the tool it was opened with; the alchemy window takes the best apparatus of each kind by itself | to be filed (window-slot) |
| `lights` | A placed light that names a sound loops it at its place | 1 | plays | aw_mwhost.c:7442 | - |
| `carried-light` | A carried light that names a sound (a torch) loops it in the hand of the player or a person, and stops when it is put away | 2 | missing | none | to be filed (carried-light) |
| `torch-out` | The water puts out the player's held light | 1 | plays | aw_mwhost.c:11174, aw_inventory.c:1824 | - |
| `locks-traps` | A lock picked or opened by a spell or a key, a trap disarmed or sprung, a locked door or chest tried | 13 | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272: a trapped chest opened by its key not checked apart | - |
| `doors-load` | A door to another place opened: its opening sound | 1 | plays | aw_door_audio.c:85 | - |
| `doors-swing` | A door that turns opens or closes, or turns back while it moves | 4 | partly | aw_hinged_door.c:504: doors on a vertical hinge; a sound that turns back is cut, not faded; gates, trapdoors and counter flaps do not move | DOOR-MOVERS-NOT-IN-55 |
| `door-blocked` | A turning door stopped by something in its way: its sound stops | 2 | plays | aw_hinged_door.c:558, aw_hinged_door.c:501 | - |
| `werewolf` | The werewolf's own sounds: putting on, its run, its swing, its hit | 5 | plays | aw_mwhost.c:11262, aw_mwhost.c:11274, aw_combat.c:902, aw_combat.c:900: tests/test_werewolf_sounds.py | - |
| `fight` | A fight: the swing's swish, a miss, the armour struck, Health Damage, a critical hit, a punch | 13 | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571: a critical hit by a shot not checked apart | - |
| `voices` | A person's voice lines: the greeting, idle lines, attack, hit, flee and death lines, the crime lines | 11 | plays | aw_anim.c:587, aw_anim.c:589, aw_anim.c:590, world.qc:155, world.qc:158, aw_crime.c:228, aw_crime.c:342: its register entries, still open, read as done in the code and are not checked in play | NPC-VOICE-BARKS-33, COMBAT-VOICES-SILENT-33, NPC-VOICE-INTRUDER-THIEF-NO-EVENT-58 |
| `voice-friendly-hit` | A companion or a friendly person hit by the player: the hit line | 1 | missing | none | NPC-VOICE-BARKS-33 |
| `chargen-voice` | Character creation: the class questions read aloud | 1 | plays | aw_intro.c:120 | - |
| `script-say` | A script makes an actor speak a voice file (Say) | 1 | partly | aw_mwhost.c:481 | SAY-NO-ENTITY-SILENT-70 |
| `script-sound` | A script plays a sound to the player (PlaySound) | 1 | plays | aw_mwhost.c:404 | - |
| `script-sound-vp` | A script plays a sound to the player at a volume and pitch (PlaySoundVP) | 1 | partly | aw_mwhost.c:404: the pitch is not applied | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| `script-sound-3d` | A script plays a sound at an object (PlaySound3D, PlaySound3DVP) | 2 | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| `script-stop` | A script stops a sound (StopSound) | 1 | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| `potion-made` | A potion made or failed at the alchemy apparatus | 2 | plays | aw_alchemy.c:482, aw_alchemy.c:488 | - |
| `alchemy-ingredient` | An ingredient put into a slot of the alchemy window: its up sound | 1 | plays | aw_alchemy.c:400: since v0.0.76 | - |
| `book-take` | A book or a scroll taken from its window | 2 | plays | aw_reader.c:629, aw_inventory.c:5492: the take goes through the world pick-up, its up sound (since v0.0.76) | - |
| `book-pages` | A book's pages turned | 2 | missing | none | BOOK-JOURNAL-SOUNDS-SILENT-73 |
| `book-open-close` | A book or a scroll opened and closed | 3 | missing | none | BOOK-OPEN-SOUND-SILENT-73, BOOK-JOURNAL-SOUNDS-SILENT-73 |
| `journal` | The journal's pages turned, its topics and quests opened, the journal closed | 10 | missing | none | BOOK-JOURNAL-SOUNDS-SILENT-73 |
| `merchant-repair` | A merchant's Repair service: an item repaired for gold | 1 | plays | aw_dialwin.c:1804 | - |
| `spell-bought` | A spell bought from a merchant: Item Gold Up | 1 | plays | aw_dialwin.c:2464: since v0.0.76 | - |
| `dialogue-services` | A service of the dialogue: a spell made, the guild guide's travel | 2 | missing | none | DIALOGUE-SERVICE-SOUNDS-SILENT-73 |
| `enchanting` | An item enchanted, recharged with a soul gem, a soul trapped | 5 | plays | aw_soulgem.c:160, aw_soulgem.c:334, aw_soulgem.c:335, aw_dialwin.c:2098, aw_dialwin.c:2069: its register entry, still open, holds the item and the soul gem chosen for the window's slots | ENCHANT-SOUNDS-SILENT-73 |
| `enchant-slot` | An item or a soul gem chosen for the Enchanting or Recharge window: its down sound | 3 | missing | none | ENCHANT-SOUNDS-SILENT-73 |
| `repair-self` | Repairing an item with a repair tool: the tool taken up, success and failure | 4 | plays | aw_security.c:555, aw_security.c:557, aw_security.c:591, aw_security.c:566 | - |
| `dialogue-clicks` | A dialogue topic, answer or Goodbye chosen: Menu Click | 3 | plays | aw_dialwin.c:2540: since v0.0.76; with the menus' click sound on | - |
| `menu-click` | A button of a window pressed with the mouse | 1 | partly | aw_worldui.c:1210, aw_dialwin.c:1768, aw_dialwin.c:2384, aw_helpwin.c:216: the inventory, Barter, Enchanting and help windows; the rest window, the message boxes and the other windows not yet | MENU-CLICK-SOUND-MISSING-73 |
| `main-menu-click` | A main menu choice: Menu Click | 1 | missing | none | MENU-CLICK-SOUND-MISSING-73 |
| `skill-raise` | A skill raised | 1 | plays | aw_levelup.c:139 | - |
| `drown` | Drowning: the drown sound while the breath is gone | 1 | plays | aw_breath.c:222, aw_drown.c:62 | - |
| `underwater` | The camera under water: the underwater loop | 1 | plays | aw_breath.c:142, prepare_combat.py:99 | - |
| `near-water` | The water's lapping near the sea, a lake or a room's water | 1 | partly | aw_breath.c:196, prepare_combat.py:788 | NEAR-WATER-SOUND-SILENT-70 |
| `regions` | A region's random ambient sounds outdoors | 1 | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| `weather-loops` | A weather's loop: rain, a heavy rain, an ash storm, a blight storm, a blizzard; the old one stopped as the weather changes | 4 | plays | aw_weathersnd.c:107 | - |
| `thunder` | A thunderstorm's strikes | 1 | plays | aw_weathersnd.c:74 | - |
| `weather-stop` | The weather's sounds stopped (inside, a change of place) | 3 | plays | aw_weathersnd.c:93 | - |
| `scene-unload` | The sounds of a place stopped as it is left | 1 | plays | aw_mwhost.c:8100 | - |
| `world-hurt` | Lava, or an object that hurts whoever stands on or touches it: Health Damage | 2 | partly | aw_lava.c:64, aw_lava.c:54 | LAVA-HURT-SOUND-SILENT-73 |
| `harvest` | A plant picked | 1 | plays | aw_harvest_runtime.c:28, aw_cstrip.c:95 | - |
| `fall-damage` | A landing that costs health: Health Damage | 1 | plays | aw_move.c:435, aw_fall.c:134 | - |
| `landing` | A person or the player lands after a jump or a fall | 1 | plays | aw_move.c:448, aw_fall.c:120, aw_glut.c:638 | - |
| `creature-generators` | A creature's sound generator at its animation's soundgen keys | 2 | plays | aw_anim.c:474 | CREATURE-ANIM-SOUND-54 |
| `anim-keys` | An animation's own sound keys: a creature's, an object's, a shot's | 1 | partly | aw_animkit.c:653, aw_combat.c:3614: the record rows of the animation keys say which play | CREATURE-SOUND-KEYS-SILENT-73, OBJECT-GROUP-SOUND-KEYS-SILENT-70, PLACED-ANIMATED-OBJECT-SOUND-SILENT-70 |
| `spell-bolt-stop` | A spell's bolt ends: its loop stops | 1 | plays | aw_magic.c:112 | - |
| `spells` | A spell cast, its bolt, its hit, its area and a failed cast | 10 | partly | aw_magic.c:180: with the spell look (on by default); a bolt in flight is not kept in a saved game | CAST-LOOK-AFTER-RELEASE-66, SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72 |
| `sound-effect` | The Sound spell effect on its target | 2 | missing | none | MAGIC-SOUND-EFFECT-SILENT-73 |

**Every call site of OpenMW's game code** (its file and line in that tree, the function, what it plays), its event, its state and where AmiWind plays it (none: not played; a relay and a site outside the game name nothing):

| OpenMW place | In | Plays | Event | State | Where AmiWind plays it |
|---|---|---|---|---|---|
| mwdialogue/dialoguemanagerimp.cpp:658 | DialogueManager::say | a voice file | `relays` | relay | - |
| mwgui/windowmanagerimp.cpp:2480 | WindowManager::playSound | soundId | `relays` | relay | - |
| mwlua/soundbindings.cpp:152 | initAmbientPackage | sound | `relays` | relay | - |
| mwlua/soundbindings.cpp:159 | initAmbientPackage | VFS::Path::Normalized(fileName) | `relays` | relay | - |
| mwlua/soundbindings.cpp:165 | initAmbientPackage | sound | `relays` | relay | - |
| mwlua/soundbindings.cpp:168 | initAmbientPackage | VFS::Path::Normalized(fileName) | `relays` | relay | - |
| mwlua/soundbindings.cpp:188 | initAmbientPackage | a voice file | `relays` | relay | - |
| mwlua/soundbindings.cpp:228 | initCoreSoundBindings | sound | `relays` | relay | - |
| mwlua/soundbindings.cpp:232 | initCoreSoundBindings | sound | `relays` | relay | - |
| mwlua/soundbindings.cpp:241 | initCoreSoundBindings | VFS::Path::Normalized(fileName) | `relays` | relay | - |
| mwlua/soundbindings.cpp:248 | initCoreSoundBindings | sound | `relays` | relay | - |
| mwlua/soundbindings.cpp:252 | initCoreSoundBindings | VFS::Path::Normalized(fileName) | `relays` | relay | - |
| mwlua/soundbindings.cpp:268 | initCoreSoundBindings | a voice file | `relays` | relay | - |
| mwworld/action.cpp:43 | MWWorld::Action::execute | mSoundId | `relays` | relay | - |
| mwworld/action.cpp:49 | MWWorld::Action::execute | mSoundId | `relays` | relay | - |
| mwworld/action.cpp:53 | MWWorld::Action::execute | mSoundId | `relays` | relay | - |
| scripts/omw/mechanics/actorcontroller.lua:14 | PlaySound3d | data.sound | `relays` | relay | - |
| scripts/omw/mechanics/actorcontroller.lua:16 | PlaySound3d | data.file | `relays` | relay | - |
| scripts/omw/mechanics/globalcontroller.lua:19 | onPlaySound3d | data.sound | `relays` | relay | - |
| scripts/omw/mechanics/globalcontroller.lua:21 | onPlaySound3d | data.file | `relays` | relay | - |
| mwgui/windowmanagerimp.cpp:999 | WindowManager::setActiveControllerWindow | Menu Size | `menu-size` | missing | none |
| mwgui/alchemywindow.cpp:561 | AlchemyWindow::filterListButtonHandler | Menu Click | `controller` | outside | - |
| mwgui/alchemywindow.cpp:620 | AlchemyWindow::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/dialogue.cpp:182 | PersuasionDialog::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/dialogue.cpp:948 | DialogueWindow::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/inventorywindow.cpp:1071 | InventoryWindow::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/inventorywindow.cpp:1085 | InventoryWindow::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/levelupdialog.cpp:390 | LevelupDialog::onControllerButtonEvent | Item Gold Up | `controller` | outside | - |
| mwgui/mapwindow.cpp:1417 | MapWindow::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/mapwindow.cpp:1422 | MapWindow::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/recharge.cpp:148 | Recharge::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/repair.cpp:162 | Repair::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/savegamedialog.cpp:503 | SaveGameDialog::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/savegamedialog.cpp:515 | SaveGameDialog::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/settingswindow.cpp:1246 | SettingsWindow::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/settingswindow.cpp:1254 | SettingsWindow::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/spellcreationdialog.cpp:1038 | EffectEditorBase::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/spellcreationdialog.cpp:1043 | EffectEditorBase::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/spellcreationdialog.cpp:401 | EditEffectDialog::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/spellcreationdialog.cpp:408 | EditEffectDialog::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/spellview.cpp:351 | SpellView::onControllerButton | Menu Click | `controller` | outside | - |
| mwgui/textinput.cpp:95 | TextInputDialog::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/tradewindow.cpp:728 | TradeWindow::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/tradewindow.cpp:742 | TradeWindow::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/travelwindow.cpp:268 | TravelWindow::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/waitdialog.cpp:345 | WaitDialog::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwgui/waitdialog.cpp:352 | WaitDialog::onControllerButtonEvent | Menu Click | `controller` | outside | - |
| mwinput/controllermanager.cpp:154 | ControllerManager::buttonPressed | Menu Click | `controller` | outside | - |
| scripts/omw/input/button.lua:40 | buttonFocus | Menu Click | `lua-buttons` | outside | - |
| scripts/omw/activationhandlers.lua:13 | ESM4DoorActivation | the door's opening sound | `esm4-door` | outside | - |
| mwclass/door.cpp:121 | Door::activate | LockedDoor | `npc-load-door` | outside | - |
| mwclass/armor.cpp:404 | Armor::use | the item's up sound | `equip-use` | plays | aw_worldui.c:916, aw_fight.c:372 |
| mwclass/clothing.cpp:235 | Clothing::use | the item's up sound | `equip-use` | plays | aw_worldui.c:916, aw_fight.c:372 |
| mwclass/light.cpp:198 | Light::use | the item's up sound | `equip-use` | plays | aw_worldui.c:916, aw_fight.c:372 |
| mwclass/lockpick.cpp:132 | Lockpick::use | the item's up sound | `equip-use` | plays | aw_worldui.c:916, aw_fight.c:372 |
| mwclass/probe.cpp:131 | Probe::use | the item's up sound | `equip-use` | plays | aw_worldui.c:916, aw_fight.c:372 |
| mwclass/weapon.cpp:313 | Weapon::use | the item's up sound | `equip-use` | plays | aw_worldui.c:916, aw_fight.c:372 |
| mwclass/ingredient.cpp:78 | Ingredient::use | Swallow | `drink-eat` | plays | aw_alchemy.c:215, aw_alchemy.c:248 |
| mwclass/potion.cpp:129 | Potion::use | Drink | `drink-eat` | plays | aw_alchemy.c:215, aw_alchemy.c:248 |
| mwworld/class.cpp:357 | Class::defaultItemActivate | the item's up sound | `world-pickup` | plays | aw_inventory.c:5492 |
| mwworld/class.cpp:374 | Class::getWerewolfRefusalAction | the werewolf's refusal sound | `werewolf-refusals` | missing | none |
| mwgui/container.cpp:266 | ContainerWindow::onTakeAllButtonClicked | the item's up sound | `container-window` | plays | aw_cstrip.c:512, aw_cstrip.c:496 |
| mwgui/itemtransfer.hpp:69 | ItemTransfer::apply | the item's down sound | `container-window` | plays | aw_cstrip.c:512, aw_cstrip.c:496 |
| mwgui/draganddrop.cpp:105 | DragAndDrop::drop | the item's down sound | `drag-drop` | plays | aw_worldui.c:952, aw_cstrip.c:512 |
| mwgui/draganddrop.cpp:70 | DragAndDrop::startDrag | the item's up sound | `drag-drop` | plays | aw_worldui.c:952, aw_cstrip.c:512 |
| mwgui/inventorywindow.cpp:309 | InventoryWindow::onItemSelectedFromSourceModel | the item's down sound | `barter` | plays | aw_dialwin.c:1453, aw_dialwin.c:1506, aw_dialwin.c:1642 |
| mwgui/inventorywindow.cpp:318 | InventoryWindow::onItemSelectedFromSourceModel | the item's down sound | `barter` | plays | aw_dialwin.c:1453, aw_dialwin.c:1506, aw_dialwin.c:1642 |
| mwgui/inventorywindow.cpp:435 | InventoryWindow::sellItem | the item's up sound | `barter` | plays | aw_dialwin.c:1453, aw_dialwin.c:1506, aw_dialwin.c:1642 |
| mwgui/tradewindow.cpp:325 | TradeWindow::sellItem | the item's up sound | `barter` | plays | aw_dialwin.c:1453, aw_dialwin.c:1506, aw_dialwin.c:1642 |
| mwgui/tradewindow.cpp:479 | TradeWindow::onOfferButtonClicked | Item Gold Up | `barter` | plays | aw_dialwin.c:1453, aw_dialwin.c:1506, aw_dialwin.c:1642 |
| mwgui/inventorywindow.cpp:881 | InventoryWindow::pickUpObject | the item's down sound | `inventory-pickup` | missing | none |
| mwscript/miscextensions.cpp:751 | OpDrop::execute | the item's down sound | `script-drop` | missing | none |
| mwmechanics/character.cpp:1416 | CharacterController::updateWeaponState | the item's down sound | `ready-weapon` | plays | aw_mwhost.c:11285 |
| mwmechanics/character.cpp:1478 | CharacterController::updateWeaponState | the item's up sound | `ready-weapon` | plays | aw_mwhost.c:11285 |
| mwrender/weaponanimation.cpp:76 | WeaponAnimation::attachArrow | the item's up sound | `thrown-drawn` | missing | none |
| mwgui/quickkeysmenu.cpp:269 | QuickKeysMenu::onAssignItem | the item's down sound | `quick-keys` | missing | none |
| mwgui/alchemywindow.cpp:341 | AlchemyWindow::onItemSelected | the item's down sound | `window-slot` | missing | none |
| mwgui/repair.cpp:133 | Repair::onItemSelected | the item's down sound | `window-slot` | missing | none |
| mwclass/light.cpp:57 | Light::insertObject | the light's own sound | `lights` | plays | aw_mwhost.c:7442 |
| mwrender/npcanimation.cpp:740 | NpcAnimation::removeIndividualPart | a playing sound it holds | `carried-light` | missing | none |
| mwrender/npcanimation.cpp:820 | NpcAnimation::addOrReplaceIndividualPart | the carried light's sound | `carried-light` | missing | none |
| mwmechanics/actors.cpp:1144 | updateEquippedLight | Torch Out | `torch-out` | plays | aw_mwhost.c:11174, aw_inventory.c:1824 |
| mwclass/container.cpp:176 | Container::activate | Disarm Trap | `locks-traps` | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272 |
| mwclass/container.cpp:199 | Container::activate | Disarm Trap Fail | `locks-traps` | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272 |
| mwclass/container.cpp:206 | Container::activate | LockedChest | `locks-traps` | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272 |
| mwclass/door.cpp:167 | Door::activate | Disarm Trap | `locks-traps` | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272 |
| mwclass/door.cpp:180 | Door::activate | Disarm Trap Fail | `locks-traps` | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272 |
| mwclass/door.cpp:237 | Door::activate | LockedDoor | `locks-traps` | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272 |
| mwmechanics/character.cpp:1746 | CharacterController::updateWeaponState | the pick's or the probe's result sound | `locks-traps` | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272 |
| mwmechanics/spelleffects.cpp:1280 | applyMagicEffect | Open Lock | `locks-traps` | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272 |
| mwmechanics/spelleffects.cpp:1306 | applyMagicEffect | Open Lock | `locks-traps` | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272 |
| mwmechanics/spelleffects.cpp:1316 | applyMagicEffect | Open Lock Fail | `locks-traps` | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272 |
| scripts/omw/spellcasting/lockable.lua:45 | onApplyMagicEffects | Open Lock | `locks-traps` | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272 |
| scripts/omw/spellcasting/lockable.lua:59 | onApplyMagicEffects | Open Lock | `locks-traps` | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272 |
| scripts/omw/spellcasting/lockable.lua:64 | onApplyMagicEffects | Open Lock Fail | `locks-traps` | plays | aw_security.c:222, aw_security.c:242, aw_security.c:388, aw_security.c:451, aw_hinged_door.c:1311, aw_security.c:272 |
| mwclass/door.cpp:197 | Door::activate | the door's opening sound | `doors-load` | plays | aw_door_audio.c:85 |
| mwclass/door.cpp:215 | Door::activate | the door's closing sound | `doors-swing` | partly | aw_hinged_door.c:504 |
| mwclass/door.cpp:220 | Door::activate | the door's opening sound | `doors-swing` | partly | aw_hinged_door.c:504 |
| mwclass/door.cpp:224 | Door::activate | the door's opening sound | `doors-swing` | partly | aw_hinged_door.c:504 |
| mwclass/door.cpp:227 | Door::activate | the door's closing sound | `doors-swing` | partly | aw_hinged_door.c:504 |
| mwworld/worldimp.cpp:1484 | World::rotateDoor | the door's opening sound | `door-blocked` | plays | aw_hinged_door.c:558, aw_hinged_door.c:501 |
| mwworld/worldimp.cpp:1491 | World::rotateDoor | the door's closing sound | `door-blocked` | plays | aw_hinged_door.c:558, aw_hinged_door.c:501 |
| mwmechanics/character.cpp:1489 | CharacterController::updateWeaponState | WolfEquip1, WolfEquip2, WolfEquip3, WolfEquip4, WolfEquip5 | `werewolf` | plays | aw_mwhost.c:11262, aw_mwhost.c:11274, aw_combat.c:902, aw_combat.c:900 |
| mwmechanics/character.cpp:2537 | CharacterController::update | WolfRun | `werewolf` | plays | aw_mwhost.c:11262, aw_mwhost.c:11274, aw_combat.c:902, aw_combat.c:900 |
| mwmechanics/character.cpp:2542 | CharacterController::update | WolfRun | `werewolf` | plays | aw_mwhost.c:11262, aw_mwhost.c:11274, aw_combat.c:902, aw_combat.c:900 |
| mwmechanics/character.cpp:3086 | CharacterController::playSwishSound | WolfSwing, WolfSwing1, WolfSwing2, WolfSwing3, Weapon Swish | `werewolf` | plays | aw_mwhost.c:11262, aw_mwhost.c:11274, aw_combat.c:902, aw_combat.c:900 |
| mwmechanics/combat.cpp:522 | getHandToHandDamage | WolfHit1, WolfHit2, WolfHit3 | `werewolf` | plays | aw_mwhost.c:11262, aw_mwhost.c:11274, aw_combat.c:902, aw_combat.c:900 |
| mwclass/npc.cpp:653 | Npc::hit | critical damage | `fight` | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571 |
| mwmechanics/combat.cpp:144 | blockMeleeAttack | Light Armor Hit | `fight` | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571 |
| mwmechanics/combat.cpp:146 | blockMeleeAttack | Medium Armor Hit | `fight` | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571 |
| mwmechanics/combat.cpp:148 | blockMeleeAttack | Heavy Armor Hit | `fight` | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571 |
| mwmechanics/combat.cpp:287 | projectileHit | critical damage | `fight` | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571 |
| mwmechanics/combat.cpp:411 | applyElementalShields | Health Damage | `fight` | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571 |
| mwmechanics/combat.cpp:528 | getHandToHandDamage | Hand To Hand Hit, Hand to Hand Hit 2 | `fight` | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571 |
| scripts/omw/combat/local.lua:110 | onHit | Health Damage | `fight` | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571 |
| scripts/omw/combat/local.lua:120 | onHit | miss | `fight` | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571 |
| scripts/omw/combat/local.lua:41 | applyArmor | Light Armor Hit | `fight` | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571 |
| scripts/omw/combat/local.lua:43 | applyArmor | Medium Armor Hit | `fight` | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571 |
| scripts/omw/combat/local.lua:45 | applyArmor | Heavy Armor Hit | `fight` | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571 |
| scripts/omw/combat/local.lua:47 | applyArmor | Hand To Hand Hit | `fight` | plays | aw_combat.c:879, aw_combat.c:2870, aw_combat.c:2571 |
| mwclass/npc.cpp:776 | Npc::onHit | a voice line of the topic 'hit' | `voices` | plays | aw_anim.c:587, aw_anim.c:589, aw_anim.c:590, world.qc:155, world.qc:158, aw_crime.c:228, aw_crime.c:342 |
| mwmechanics/actors.cpp:1829 | Actors::killDeadActors | a voice line of the topic 'hit' | `voices` | plays | aw_anim.c:587, aw_anim.c:589, aw_anim.c:590, world.qc:155, world.qc:158, aw_crime.c:228, aw_crime.c:342 |
| mwmechanics/actors.cpp:452 | Actors::playIdleDialogue | a voice line of the topic 'idle' | `voices` | plays | aw_anim.c:587, aw_anim.c:589, aw_anim.c:590, world.qc:155, world.qc:158, aw_crime.c:228, aw_crime.c:342 |
| mwmechanics/actors.cpp:549 | Actors::updateGreetingState | a voice line of the topic 'hello' | `voices` | plays | aw_anim.c:587, aw_anim.c:589, aw_anim.c:590, world.qc:155, world.qc:158, aw_crime.c:228, aw_crime.c:342 |
| mwmechanics/aicombat.cpp:274 | AiCombat::attack | a voice line of the topic 'flee' | `voices` | plays | aw_anim.c:587, aw_anim.c:589, aw_anim.c:590, world.qc:155, world.qc:158, aw_crime.c:228, aw_crime.c:342 |
| mwmechanics/aicombat.cpp:353 | AiCombat::attack | a voice line of the topic 'flee' | `voices` | plays | aw_anim.c:587, aw_anim.c:589, aw_anim.c:590, world.qc:155, world.qc:158, aw_crime.c:228, aw_crime.c:342 |
| mwmechanics/aicombat.cpp:693 | AiCombatStorage::startAttackIfReady | a voice line of the topic 'attack' | `voices` | plays | aw_anim.c:587, aw_anim.c:589, aw_anim.c:590, world.qc:155, world.qc:158, aw_crime.c:228, aw_crime.c:342 |
| mwmechanics/mechanicsmanagerimp.cpp:1182 | MechanicsManager::commitCrime | a voice line of the topic 'thief' | `voices` | plays | aw_anim.c:587, aw_anim.c:589, aw_anim.c:590, world.qc:155, world.qc:158, aw_crime.c:228, aw_crime.c:342 |
| mwmechanics/mechanicsmanagerimp.cpp:1326 | MechanicsManager::reportCrime | a voice line of the topic 'intruder' | `voices` | plays | aw_anim.c:587, aw_anim.c:589, aw_anim.c:590, world.qc:155, world.qc:158, aw_crime.c:228, aw_crime.c:342 |
| mwmechanics/mechanicsmanagerimp.cpp:1690 | MechanicsManager::startCombat | a voice line of the topic 'attack' | `voices` | plays | aw_anim.c:587, aw_anim.c:589, aw_anim.c:590, world.qc:155, world.qc:158, aw_crime.c:228, aw_crime.c:342 |
| mwmechanics/mechanicsmanagerimp.cpp:1752 | MechanicsManager::startCombat | a voice line of the topic 'attack' | `voices` | plays | aw_anim.c:587, aw_anim.c:589, aw_anim.c:590, world.qc:155, world.qc:158, aw_crime.c:228, aw_crime.c:342 |
| mwmechanics/combat.cpp:802 | friendlyHit | a voice line of the topic 'hit' | `voice-friendly-hit` | missing | none |
| mwgui/charactercreation.cpp:685 | CharacterCreation::showClassQuestionDialog | a voice file | `chargen-voice` | plays | aw_intro.c:120 |
| mwscript/soundextensions.cpp:42 | OpSay::execute | a voice file | `script-say` | partly | aw_mwhost.c:481 |
| mwscript/soundextensions.cpp:82 | OpPlaySound::execute | the script's sound | `script-sound` | plays | aw_mwhost.c:404 |
| mwscript/soundextensions.cpp:101 | OpPlaySoundVP::execute | the script's sound | `script-sound-vp` | partly | aw_mwhost.c:404 |
| mwscript/soundextensions.cpp:117 | OpPlaySound3D::execute | the script's sound | `script-sound-3d` | partly | aw_mwhost.c:417 |
| mwscript/soundextensions.cpp:139 | OpPlaySoundVP3D::execute | the script's sound | `script-sound-3d` | partly | aw_mwhost.c:417 |
| mwscript/soundextensions.cpp:155 | OpStopSound::execute | the script's sound | `script-stop` | partly | aw_mwhost.c:357, aw_mwhost.c:441 |
| mwgui/alchemywindow.cpp:145 | AlchemyWindow::createPotions | potion success | `potion-made` | plays | aw_alchemy.c:482, aw_alchemy.c:488 |
| mwgui/alchemywindow.cpp:155 | AlchemyWindow::createPotions | potion fail | `potion-made` | plays | aw_alchemy.c:482, aw_alchemy.c:488 |
| mwgui/alchemywindow.cpp:408 | AlchemyWindow::onSelectedItem | the item's up sound | `alchemy-ingredient` | plays | aw_alchemy.c:400 |
| mwgui/bookwindow.cpp:146 | BookWindow::onTakeButtonClicked | Item Book Up | `book-take` | plays | aw_reader.c:629, aw_inventory.c:5492 |
| mwgui/scrollwindow.cpp:116 | ScrollWindow::onTakeButtonClicked | Item Book Up | `book-take` | plays | aw_reader.c:629, aw_inventory.c:5492 |
| mwgui/bookwindow.cpp:206 | BookWindow::nextPage | book page2 | `book-pages` | missing | none |
| mwgui/bookwindow.cpp:217 | BookWindow::prevPage | book page | `book-pages` | missing | none |
| scripts/omw/ui.lua:146 | onUiModeChangedEvent | book open | `book-open-close` | missing | none |
| scripts/omw/ui.lua:149 | onUiModeChangedEvent | book close | `book-open-close` | missing | none |
| scripts/omw/ui.lua:153 | onUiModeChangedEvent | scroll | `book-open-close` | missing | none |
| mwgui/journalwindow.cpp:439 | notifyTopicClicked | book page | `journal` | missing | none |
| mwgui/journalwindow.cpp:467 | notifyQuestClicked | book page | `journal` | missing | none |
| mwgui/journalwindow.cpp:499 | notifyJournal | book page | `journal` | missing | none |
| mwgui/journalwindow.cpp:542 | notifyIndexLinkClicked | book page | `journal` | missing | none |
| mwgui/journalwindow.cpp:558 | notifyTopics | book page | `journal` | missing | none |
| mwgui/journalwindow.cpp:623 | SetNamesInactive::notifyQuests | book page | `journal` | missing | none |
| mwgui/journalwindow.cpp:648 | notifyCancel | book page | `journal` | missing | none |
| mwgui/journalwindow.cpp:655 | notifyClose | book close | `journal` | missing | none |
| mwgui/journalwindow.cpp:678 | notifyNextPage | book page | `journal` | missing | none |
| mwgui/journalwindow.cpp:696 | notifyPrevPage | book page | `journal` | missing | none |
| mwgui/merchantrepair.cpp:161 | MerchantRepair::onRepairButtonClick | Repair | `merchant-repair` | plays | aw_dialwin.c:1804 |
| mwgui/spellbuyingwindow.cpp:197 | SpellBuyingWindow::onSpellButtonClick | Item Gold Up | `spell-bought` | plays | aw_dialwin.c:2464 |
| mwgui/spellcreationdialog.cpp:663 | SpellCreationDialog::onBuyButtonClicked | mysticism hit | `dialogue-services` | missing | none |
| mwgui/travelwindow.cpp:191 | TravelWindow::onTravelButtonClick | mysticism cast | `dialogue-services` | missing | none |
| mwgui/enchantingdialog.cpp:376 | EnchantingDialog::onBuyButtonClicked | enchant success | `enchanting` | plays | aw_soulgem.c:160, aw_soulgem.c:334, aw_soulgem.c:335, aw_dialwin.c:2098, aw_dialwin.c:2069 |
| mwgui/enchantingdialog.cpp:382 | EnchantingDialog::onBuyButtonClicked | enchant fail | `enchanting` | plays | aw_soulgem.c:160, aw_soulgem.c:334, aw_soulgem.c:335, aw_dialwin.c:2098, aw_dialwin.c:2069 |
| mwmechanics/actors.cpp:225 | soulTrap | conjuration hit | `enchanting` | plays | aw_soulgem.c:160, aw_soulgem.c:334, aw_soulgem.c:335, aw_dialwin.c:2098, aw_dialwin.c:2069 |
| mwmechanics/recharge.cpp:78 | rechargeItem | enchant success | `enchanting` | plays | aw_soulgem.c:160, aw_soulgem.c:334, aw_soulgem.c:335, aw_dialwin.c:2098, aw_dialwin.c:2069 |
| mwmechanics/recharge.cpp:84 | rechargeItem | enchant fail | `enchanting` | plays | aw_soulgem.c:160, aw_soulgem.c:334, aw_soulgem.c:335, aw_dialwin.c:2098, aw_dialwin.c:2069 |
| mwgui/enchantingdialog.cpp:229 | EnchantingDialog::onItemSelected | the item's down sound | `enchant-slot` | missing | none |
| mwgui/enchantingdialog.cpp:251 | EnchantingDialog::onSoulSelected | the item's down sound | `enchant-slot` | missing | none |
| mwgui/recharge.cpp:125 | Recharge::onItemSelected | the item's down sound | `enchant-slot` | missing | none |
| mwgui/repair.cpp:66 | Repair::setPtr | Item Repair Up | `repair-self` | plays | aw_security.c:555, aw_security.c:557, aw_security.c:591, aw_security.c:566 |
| mwmechanics/repair.cpp:107 | Repair::repair | Item Repair Up | `repair-self` | plays | aw_security.c:555, aw_security.c:557, aw_security.c:591, aw_security.c:566 |
| mwmechanics/repair.cpp:75 | Repair::repair | Repair | `repair-self` | plays | aw_security.c:555, aw_security.c:557, aw_security.c:591, aw_security.c:566 |
| mwmechanics/repair.cpp:80 | Repair::repair | repair fail | `repair-self` | plays | aw_security.c:555, aw_security.c:557, aw_security.c:591, aw_security.c:566 |
| mwgui/dialogue.cpp:297 | Choice::activated | Menu Click | `dialogue-clicks` | plays | aw_dialwin.c:2540 |
| mwgui/dialogue.cpp:303 | Topic::activated | Menu Click | `dialogue-clicks` | plays | aw_dialwin.c:2540 |
| mwgui/dialogue.cpp:309 | Goodbye::activated | Menu Click | `dialogue-clicks` | plays | aw_dialwin.c:2540 |
| mwinput/mousemanager.cpp:184 | MouseManager::mousePressed | Menu Click | `menu-click` | partly | aw_worldui.c:1210, aw_dialwin.c:1768, aw_dialwin.c:2384, aw_helpwin.c:216 |
| mwgui/mainmenu.cpp:172 | MainMenu::onButtonClicked | Menu Click | `main-menu-click` | missing | none |
| scripts/omw/playerskillhandlers.lua:101 | skillLevelUpHandler | skillraise | `skill-raise` | plays | aw_levelup.c:139 |
| mwmechanics/actors.cpp:1043 | updateDrowning | drown | `drown` | plays | aw_breath.c:222, aw_drown.c:62 |
| mwsound/soundmanagerimp.cpp:1209 | SoundManager::updateSounds | Underwater | `underwater` | plays | aw_breath.c:142, prepare_combat.py:99 |
| mwsound/soundmanagerimp.cpp:1008 | SoundManager::updateWaterSound | the loop near water | `near-water` | partly | aw_breath.c:196, prepare_combat.py:788 |
| mwsound/soundmanagerimp.cpp:979 | SoundManager::updateRegionSound | the region's sound | `regions` | partly | aw_regionsnd.c:92 |
| mwworld/weather.cpp:942 | WeatherManager::update | a playing sound it holds | `weather-loops` | plays | aw_weathersnd.c:107 |
| mwworld/weather.cpp:947 | WeatherManager::update | the weather's loop | `weather-loops` | plays | aw_weathersnd.c:107 |
| mwworld/weather.cpp:957 | WeatherManager::update | a playing sound it holds | `weather-loops` | plays | aw_weathersnd.c:107 |
| mwworld/weather.cpp:962 | WeatherManager::update | the weather's rain loop | `weather-loops` | plays | aw_weathersnd.c:107 |
| mwworld/weather.cpp:207 | Weather::lightningAndThunder | the weather's thunder | `thunder` | plays | aw_weathersnd.c:74 |
| mwworld/weather.cpp:974 | WeatherManager::stopSounds | a playing sound it holds | `weather-stop` | plays | aw_weathersnd.c:93 |
| mwworld/weather.cpp:981 | WeatherManager::stopSounds | a playing sound it holds | `weather-stop` | plays | aw_weathersnd.c:93 |
| mwworld/weather.cpp:993 | WeatherManager::stopSounds | the weather's thunder | `weather-stop` | plays | aw_weathersnd.c:93 |
| mwworld/scene.cpp:422 | Scene::unloadCell | a playing sound it holds | `scene-unload` | plays | aw_mwhost.c:8100 |
| mwworld/worldimp.cpp:2426 | World::hurtStandingActors | Health Damage | `world-hurt` | partly | aw_lava.c:64, aw_lava.c:54 |
| mwworld/worldimp.cpp:2460 | World::hurtCollidingActors | Health Damage | `world-hurt` | partly | aw_lava.c:64, aw_lava.c:54 |
| mwworld/actionharvest.cpp:24 | ActionHarvest::ActionHarvest | Item Ingredient Up | `harvest` | plays | aw_harvest_runtime.c:28, aw_cstrip.c:95 |
| mwmechanics/character.cpp:2261 | CharacterController::update | Health Damage | `fall-damage` | plays | aw_move.c:435, aw_fall.c:134 |
| mwmechanics/character.cpp:2290 | CharacterController::update | DefaultLand, DefaultLandWater | `landing` | plays | aw_move.c:448, aw_fall.c:120, aw_glut.c:638 |
| mwmechanics/character.cpp:1051 | CharacterController::handleTextKey | the sound generator's sound | `creature-generators` | plays | aw_anim.c:474 |
| mwmechanics/character.cpp:1056 | CharacterController::handleTextKey | the sound generator's sound | `creature-generators` | plays | aw_anim.c:474 |
| mwmechanics/character.cpp:1014 | CharacterController::handleTextKey | the animation's sound key | `anim-keys` | partly | aw_animkit.c:653, aw_combat.c:3614 |
| mwworld/projectilemanager.cpp:707 | ProjectileManager::cleanupMagicBolt | a playing sound it holds | `spell-bolt-stop` | plays | aw_magic.c:112 |
| mwmechanics/spellcasting.cpp:274 | CastSpell::cast | the school's failure sound | `spells` | partly | aw_magic.c:180 |
| mwmechanics/spellcasting.cpp:364 | CastSpell::cast | the school's failure sound | `spells` | partly | aw_magic.c:180 |
| mwmechanics/spellcasting.cpp:498 | CastSpell::playSpellCastingEffects | the effect's cast sound | `spells` | partly | aw_magic.c:180 |
| mwmechanics/spellcasting.cpp:500 | CastSpell::playSpellCastingEffects | the effect's cast sound | `spells` | partly | aw_magic.c:180 |
| mwmechanics/spellcasting.cpp:512 | playEffects | the effect's hit sound | `spells` | partly | aw_magic.c:180 |
| mwmechanics/spellcasting.cpp:514 | playEffects | the effect's hit sound | `spells` | partly | aw_magic.c:180 |
| mwmechanics/spellcasting.cpp:87 | CastSpell::explodeSpell | the effect's area sound | `spells` | partly | aw_magic.c:180 |
| mwmechanics/spellcasting.cpp:89 | CastSpell::explodeSpell | the effect's area sound | `spells` | partly | aw_magic.c:180 |
| mwworld/projectilemanager.cpp:416 | ProjectileManager::launchMagicBolt | the effect's bolt sound | `spells` | partly | aw_magic.c:180 |
| mwworld/projectilemanager.cpp:854 | ProjectileManager::readRecord | the effect's bolt sound | `spells` | partly | aw_magic.c:180 |
| mwmechanics/spelleffects.cpp:1061 | removeMagicEffect | magic sound | `sound-effect` | missing | none |
| mwmechanics/spelleffects.cpp:430 | playMagicSound | magic sound | `sound-effect` | missing | none |

**The record uses that do not play everywhere** (311; the rows that play are counted above and listed with their records below, their routes naming the code):

| Sound | Used as | By (examples) | Route | State | Where AmiWind plays it | Register |
|---|---|---|---|---|---|---|
| alteration area | magic effect ASND x3 | effect 137, effect 49, effect 50 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| alteration area | magic effect ASND (the school's) x14 | effect 0, effect 1, effect 10 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| alteration bolt | magic effect BSND x3 | effect 137, effect 49, effect 50 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| alteration bolt | magic effect BSND (the school's) x14 | effect 0, effect 1, effect 10 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| alteration cast | magic effect CSND x3 | effect 137, effect 49, effect 50 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| alteration cast | magic effect CSND (the school's) x14 | effect 0, effect 1, effect 10 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| alteration hit | magic effect HSND x3 | effect 137, effect 49, effect 50 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| alteration hit | magic effect HSND (the school's) x14 | effect 0, effect 1, effect 10 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| Ambient Factory Ruins | script GetSoundPlaying | Sound_Dwemer_Ambient | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Ambient Factory Ruins | script PlayLoopSound3DVP | Sound_Dwemer_Ambient | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| bell1 | script PlaySound3D | Sixth_Bell_01 | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| bell2 | script PlaySound3D | Sixth_Bell_02 | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| bell3 | script PlaySound3D | Sixth_Bell_03 | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| bell4 | script PlaySound3D | Sixth_Bell_04 | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| bell5 | script PlaySound3D | Sixth_Bell_05 | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| bell6 | script PlaySound3D | Sixth_Bell_06 | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| BM Wilderness | a region's ambient sound x5 | Brodir Grove Region, Felsaad Coast Region, Hirstaang Forest Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| BM Wilderness2 | a region's ambient sound x4 | Brodir Grove Region, Felsaad Coast Region, Hirstaang Forest Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| BM Wilderness3 | a region's ambient sound x3 | Brodir Grove Region, Felsaad Coast Region, Hirstaang Forest Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| BM_Ice_Sheet | script GetSoundPlaying | Sound_BM_IceSheet | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| BM_Ice_Sheet | script PlayLoopSound3DVP | Sound_BM_IceSheet | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Boat Creak | script GetSoundPlaying | Sound_Boat_Creak | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Boat Creak | script PlayLoopSound3DVP | Sound_Boat_Creak | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Boat Hull | script GetSoundPlaying | Sound_Boat_Hull | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Boat Hull | script PlayLoopSound3DVP | Sound_Boat_Hull | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Bubbles | script GetSoundPlaying | Sound_Bubbles | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Bubbles | script PlayLoopSound3DVP | Sound_Bubbles | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Cave Drip | script GetSoundPlaying | Sound_Cave_Drip | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Cave Drip | script PlayLoopSound3DVP | Sound_Cave_Drip | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Cave Wind | script GetSoundPlaying | Sound_Cave_Wind | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Cave Wind | script PlayLoopSound3DVP | Sound_Cave_Wind | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Cave_Waterfall | script GetSoundPlaying | Sound_Water_Spout | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Cave_Waterfall | script PlayLoopSound3DVP | Sound_Water_Spout | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| chimes wood | script GetSoundPlaying | Sound_chimes_wood | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| chimes wood | script PlayLoopSound3DVP | Sound_chimes_wood | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| conjuration area | magic effect ASND | effect 140 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| conjuration area | magic effect ASND (the school's) x31 | effect 101, effect 102, effect 103 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| conjuration bolt | magic effect BSND | effect 140 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| conjuration bolt | magic effect BSND (the school's) x31 | effect 101, effect 102, effect 103 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| conjuration cast | magic effect CSND | effect 140 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| conjuration cast | magic effect CSND (the school's) x31 | effect 101, effect 102, effect 103 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| conjuration hit | magic effect HSND | effect 140 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| conjuration hit | magic effect HSND (the school's) x31 | effect 101, effect 102, effect 103 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| Crystal Ringing | script GetSoundPlaying | Sound_Crystal_Ringing | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Crystal Ringing | script PlayLoopSound3DVP | Sound_Crystal_Ringing | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Daedric Chant | script GetSoundPlaying | Sound_Daedric_Chant | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Daedric Chant | script PlayLoopSound3DVP | Sound_Daedric_Chant | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| destruction area | magic effect ASND (the school's) x27 | effect 132, effect 133, effect 135 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| destruction bolt | magic effect BSND (the school's) x27 | effect 132, effect 133, effect 135 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| destruction cast | magic effect CSND (the school's) x27 | effect 132, effect 133, effect 135 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| destruction hit | magic effect HSND (the school's) x27 | effect 132, effect 133, effect 135 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| Disarm Trap | script PlaySound3D | PlagueRock3 | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| Dock Creak | script GetSoundPlaying | Sound_Creeky_Wood | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Dock Creak | script PlayLoopSound3DVP | Sound_Creeky_Wood | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Door Creaky Close | a door's closing sound x45 | CharGen_cabindoor, chargen_shipdoor, door_cavern_doors00 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Door Creaky Open | a door's opening sound x56 | CharGen_cabindoor, chargen_shipdoor, door_cavern_doors00 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Door Creaky Open | script PlaySound3D | BarDoor | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| Door Heavy Close | a door's closing sound x37 | door_cavern_doors20, Ex_colony_door01.NIF, Ex_colony_door01_1B.NIF | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Door Heavy Open | a door's opening sound x54 | door_cavern_doors20, ex_cave_door_01, Ex_Cave_Door_01_Koal | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Door Latched One Close | a door's closing sound x75 | chargen customs door, chargen door captain, chargen door exit | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Door Latched One Open | a door's opening sound x42 | chargen customs door, chargen door captain, chargen door exit | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Door Latched Two Close | a door's closing sound x29 | Ex_colony_door04_2b, Ex_colony_door07, ex_common_door_balcony | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Door Latched Two Open | a door's opening sound x35 | chargen door hall, Ex_colony_door04_2b, Ex_colony_door07 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Door Metal Close | a door's closing sound x18 | CharGen_ship_trapdoor, door_dwe_00_exp, ex_co_ship_trapdoor | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Door Metal Open | a door's opening sound x19 | CharGen_ship_trapdoor, door_dwe_00_exp, door_dwrv_loaddown00 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Door Stone Close | a door's closing sound x22 | BM_KA_door, door_sotha_imp_door, door_sotha_load | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Door Stone Close | script PlaySound3D | shrineGnisisSecret | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| Door Stone Open | a door's opening sound x21 | BM_KA_door, door_sotha_imp_door, door_sotha_load | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Door Stone Open | script PlayLoopSound3D x2 | PlagueRock1, PlagueRock2 | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Door Stone Open | script PlaySound3D x2 | DagothUrCreature1 | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| Door Stone Open | script PlaySound3DVP | MoveTriolith | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| Door Stone Open | script StopSound x2 | PlagueRock1, PlagueRock2 | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Drink | a door's opening sound | clutter_whouse_door_01 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Dwe_waterfall | script GetSoundPlaying | Sound_Water_break | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Dwe_waterfall | script PlayLoopSound3DVP | Sound_Water_break | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Dwemer Door Close | a door's closing sound x7 | door_dwrv_double00, door_dwrv_double01, door_dwrv_inner00 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Dwemer Door Open | a door's opening sound x5 | door_dwrv_double00, door_dwrv_double01, door_dwrv_inner00 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Dwemer Door Open | script PlaySound3D | changeWater_-550_400 | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| Dwemer Door Open | script PlaySound3DVP x4 | GG_OpenGate1, GG_OpenGate2 | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| Dwemer Fan | script GetSoundPlaying | Sound_Dwemer_Fan | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Dwemer Fan | script PlayLoopSound3DVP | Sound_Dwemer_Fan | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| endboom4 | an animation key meshes/i/xact_dwe_cavein00.kf | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| endrumble | script GetSoundPlaying | LorkhanHeart | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| endrumble | script PlayLoopSound3D | LorkhanHeart | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| FabBossClank | an animation key meshes/r/xfabricant_imperfect.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| FabBossGyro | an animation key meshes/r/xfabricant_imperfect.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| FabBossWhir | an animation key meshes/r/xfabricant_imperfect.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| Fire | script GetSoundPlaying x2 | Sound_Fire, Sound_Fire_Small | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Fire | script PlayLoopSound3DVP x2 | Sound_Fire, Sound_Fire_Small | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Flies | script GetSoundPlaying | Sound_Flies | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Flies | script PlayLoopSound3DVP | Sound_Flies | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| frost area | magic effect ASND | effect 16 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| frost_bolt | magic effect BSND | effect 16 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| frost_cast | magic effect CSND | effect 16 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| frost_hit | magic effect HSND | effect 16 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| ghostgate sound | script GetSoundPlaying | GhostfenceScript | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| ghostgate sound | script PlayLoopSound3DVP | GhostfenceScript | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| ghostgate sound | script StopSound | GhostfenceScript | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| greneat | an animation key meshes/r/xudyrfrykte.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| Haunted | script GetSoundPlaying | Sound_Haunted | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Haunted | script PlayLoopSound3DVP | Sound_Haunted | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Heart | script GetSoundPlaying x3 | LorkhanHeart | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Heart | script PlayLoopSound3D | LorkhanHeart | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Heart | script StopSound x2 | LorkhanHeart | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| heartsunder | script GetSoundPlaying x3 | LorkhanHeart | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| heartsunder | script PlayLoopSound3D | LorkhanHeart | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| heartsunder | script StopSound x2 | LorkhanHeart | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| howl1 | a region's ambient sound x2 | Ashlands Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| howl2 | a region's ambient sound x2 | Ashlands Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| howl3 | a region's ambient sound x2 | Ashlands Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| howl4 | a region's ambient sound x2 | Ashlands Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| howl5 | a region's ambient sound x3 | Ashlands Region, Moesring Mountains Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| howl6 | a region's ambient sound x2 | Ashlands Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| howl7 | a region's ambient sound x2 | Ashlands Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| howl8 | a region's ambient sound x2 | Ashlands Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| illusion area | magic effect ASND (the school's) x12 | effect 39, effect 40, effect 41 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| illusion bolt | magic effect BSND (the school's) x12 | effect 39, effect 40, effect 41 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| illusion cast | magic effect CSND (the school's) x12 | effect 39, effect 40, effect 41 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| illusion hit | magic effect HSND (the school's) x12 | effect 39, effect 40, effect 41 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| Lava Layer | script GetSoundPlaying x2 | lava, Sound_Lava_Vat | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Lava Layer | script PlayLoopSound3DVP x2 | lava, Sound_Lava_Vat | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Machinery | script GetSoundPlaying | Sound_Machinery | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Machinery | script PlayLoopSound3DVP | Sound_Machinery | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| MournDayAmb | script GetSoundPlaying | Sound_MournEnv | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| MournDayAmb | script PlayLoopSound3DVP | Sound_MournEnv | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| MournGates | a door's opening sound x3 | Ex_MH_Palace_gate, EX_MH_temple_door_01, EX_MH_temple_door_01_ch | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| MournGatesClose | a door's closing sound x3 | Ex_MH_Palace_gate, EX_MH_temple_door_01, EX_MH_temple_door_01_ch | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| MournNightAmb | script GetSoundPlaying x2 | Sound_MournEnv | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| MournNightAmb | script PlayLoopSound3DVP x2 | Sound_MournEnv | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| MournSpray | script GetSoundPlaying | Sound_MournFount | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| MournSpray | script PlayLoopSound3DVP | Sound_MournFount | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| MournTempleAmb | script GetSoundPlaying | Sound_MournTempleAm | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| MournTempleAmb | script PlayLoopSound3DVP | Sound_MournTempleAm | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| mud bubbles | script GetSoundPlaying | Sound_mud_bubbles | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| mud bubbles | script PlayLoopSound3DVP | Sound_mud_bubbles | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| mysticism area | a door's closing sound x3 | BM_mazegate_01, BM_mazegate_02, BM_mazegate_03 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| mysticism area | a door's opening sound x3 | BM_mazegate_01, BM_mazegate_02, BM_mazegate_03 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| mysticism area | magic effect ASND x3 | effect 54, effect 55, effect 56 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| mysticism area | magic effect ASND (the school's) x13 | effect 53, effect 57, effect 58 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| mysticism bolt | magic effect BSND x3 | effect 54, effect 55, effect 56 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| mysticism bolt | magic effect BSND (the school's) x13 | effect 53, effect 57, effect 58 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| mysticism cast | magic effect CSND x3 | effect 54, effect 55, effect 56 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| mysticism cast | magic effect CSND (the school's) x13 | effect 53, effect 57, effect 58 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| mysticism hit | magic effect HSND x3 | effect 54, effect 55, effect 56 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| mysticism hit | magic effect HSND (the school's) x13 | effect 53, effect 57, effect 58 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| oil bubbly | script GetSoundPlaying | SothaHotOil | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| oil bubbly | script PlayLoopSound3DVP | SothaHotOil | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Open Lock | script PlaySound3D | CharGenDoorGuardTalker | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| power hummer | script GetSoundPlaying | Sound_Power_Thrum | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| power hummer | script PlayLoopSound3DVP | Sound_Power_Thrum | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Power Light | script GetSoundPlaying | Sound_Power_light | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Power Light | script PlayLoopSound3DVP | Sound_Power_light | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| restoration area | magic effect ASND x7 | effect 123, effect 127, effect 85 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| restoration area | magic effect ASND (the school's) x28 | effect 100, effect 117, effect 69 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| restoration bolt | magic effect BSND x7 | effect 123, effect 127, effect 85 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| restoration bolt | magic effect BSND (the school's) x28 | effect 100, effect 117, effect 69 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| restoration cast | magic effect CSND x7 | effect 123, effect 127, effect 85 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| restoration cast | magic effect CSND (the school's) x28 | effect 100, effect 117, effect 69 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| restoration hit | magic effect HSND x7 | effect 123, effect 127, effect 85 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| restoration hit | magic effect HSND (the school's) x28 | effect 100, effect 117, effect 69 | `spell-school` | partly | aw_magic.c:180 | CAST-LOOK-AFTER-RELEASE-66 |
| RightM | an animation key meshes/r/xdaedroth.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| rock and roll | script GetSoundPlaying | Sound_Rock_Crumble | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| rock and roll | script PlayLoopSound3DVP | Sound_Rock_Crumble | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| rocks1 | a door's closing sound | door_load_darkness00 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| rocks1 | a door's opening sound | door_load_darkness00 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| rocks1 | a region's ambient sound x3 | Ashlands Region, Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| rocks2 | a door's opening sound | In_MH_Pav_Ladder | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| rocks2 | a region's ambient sound x3 | Ashlands Region, Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| rocks3 | a region's ambient sound x3 | Ashlands Region, Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| rocks4 | a door's closing sound | Ex_MH_Pav_Ladder_01 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| rocks4 | a door's opening sound | Ex_MH_Pav_Ladder_01 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| rocks4 | a region's ambient sound x3 | Ashlands Region, Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| rocks5 | a region's ambient sound x3 | Ashlands Region, Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| rocks6 | a region's ambient sound x3 | Ashlands Region, Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| rocks7 | a region's ambient sound x3 | Ashlands Region, Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| rocks8 | a region's ambient sound x3 | Ashlands Region, Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| rumble1 | a region's ambient sound x3 | Moesring Mountains Region, Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| rumble2 | a region's ambient sound x3 | Moesring Mountains Region, Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| rumble3 | a region's ambient sound x3 | Moesring Mountains Region, Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| rumble4 | a region's ambient sound x3 | Moesring Mountains Region, Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| shock area | magic effect ASND | effect 15 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| shock bolt | magic effect BSND | effect 15 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| shock cast | magic effect CSND | effect 15 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| shock hit | magic effect HSND | effect 15 | `spell-own` | partly | aw_magic.c:180 | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| Silt_3 | an animation key meshes/r/xsiltstrider.kf | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| SkaalAttackNoise | script PlayLoopSound3D | skaaldoorSound | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| SkaalAttackNoise | script StopSound | skaaldoorSound | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| SothaAmbient | script GetSoundPlaying | Sound_SothaAmbient | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| SothaAmbient | script PlayLoopSound3DVP | Sound_SothaAmbient | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| SothaBladeRoll | script GetSoundPlaying | Sound_SothaRoll | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| SothaBladeRoll | script PlayLoopSound3DVP | Sound_SothaRoll | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| SothaDoorClose | an animation key meshes/i/xact_sotha_door.kf | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| SothaDoorClose | an animation key meshes/i/xact_sotha_mach_door.kf | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| SothaDoorClose | an animation key meshes/i/xact_sotha_oilbridge.kf | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| SothaDoorClose | an animation key meshes/i/xact_sotha_pre_door.kf | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| SothaDoorOpen | an animation key meshes/i/xact_sotha_door.kf | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| SothaDoorOpen | an animation key meshes/i/xact_sotha_mach_door.kf | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| SothaDoorOpen | an animation key meshes/i/xact_sotha_oilbridge.kf | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| SothaDoorOpen | an animation key meshes/i/xact_sotha_pre_door.kf | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| SothaGear | an animation key meshes/i/xact_sotha_oilbridge.kf | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| SothaGear | script GetSoundPlaying | Sound_SothaGears | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| SothaGear | script PlayLoopSound3DVP | Sound_SothaGears | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| SothaGiantBlade | an animation key meshes/i/act_sotha_dicer.nif | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| SothaLab | script GetSoundPlaying | Sound_SothaLab | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| SothaLab | script PlayLoopSound3DVP | Sound_SothaLab | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| SothaLever | an animation key meshes/i/xact_sotha_lever.kf | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| SothaSpark | script GetSoundPlaying | Sound_SothaSparks | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| SothaSpark | script PlayLoopSound3DVP | Sound_SothaSparks | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Sound Test | script PlaySound3D | SoundTest | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| Sound Test | script PlaySound3DVP | SoundTest | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| Sound Test | script PlaySoundVP | SoundTest | `script-sound-vp` | partly | aw_mwhost.c:404 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Sound Test Loop | script GetSoundPlaying | SoundTest | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Sound Test Loop | script PlayLoopSound3D | SoundTest | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Sound Test Loop | script PlayLoopSound3DVP | SoundTest | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Sound Test Loop | script StopSound | SoundTest | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| spiderATTACK1 | an animation key meshes/r/xg_centurionspider.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| spiderATTACK2 | an animation key meshes/r/xg_centurionspider.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| Spirit Ambient Voices | script GetSoundPlaying | Sound_Spirit_Whisper | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Spirit Ambient Voices | script PlayLoopSound3DVP | Sound_Spirit_Whisper | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| sprigganmagic | an animation key meshes/xspriggan_summon.kf | - | `placed-objects` | missing | none | PLACED-ANIMATED-OBJECT-SOUND-SILENT-70 |
| Steam | an animation key meshes/i/xact_sotha_steam00.kf | - | `object-groups` | missing | none | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| Steam | script GetSoundPlaying | Sound_Steam | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| Steam | script PlayLoopSound3DVP | Sound_Steam | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| steamATTACK1 | an animation key meshes/r/xsphere_centurions.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| steamATTACK1 | an animation key meshes/r/xspherearcher.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| steamATTACK2 | an animation key meshes/r/xsphere_centurions.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| steamATTACK2 | an animation key meshes/r/xspherearcher.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| steamROLL | an animation key meshes/r/xsphere_centurions.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| steamROLL | an animation key meshes/r/xspherearcher.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| Swallow | a door's opening sound | clutter_whouse_door_02 | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| SwishL | an animation key meshes/r/xatronach_fire.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xatronach_frost.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xatronach_storm.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xclannfear_daddy.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xdagothr.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xduskyalit.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xgoblin02.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xgoblin03.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xgreatbonewalker.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xguar.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xguar_white.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xguar_withpack.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xkwama worker.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xnetch_betty.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xnetch_bull.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/r/xsteam_centurions.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishL | an animation key meshes/xatronach_frost.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xancestorghost.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xashghoul.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xashslave.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xashvampire.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xashzombie.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xbonelord.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xbonewalker.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xcavemudcrab.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xclannfear.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xcliffracer.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xdaedroth.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xdagothr.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xdurzog.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xdurzog_collar.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xdwarvenspecter.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xgoblin01.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xhunger.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xkwama warior.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xlame_corprus.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xleastkagouti.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xnixhound.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xscamp_fetch.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xspherearcher.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishM | an animation key meshes/r/xwingedtwilight.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishS | an animation key meshes/r/xkwama forager.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishS | an animation key meshes/r/xminescrib.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishS | an animation key meshes/r/xpackrat.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishS | an animation key meshes/r/xrust rat.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| SwishS | an animation key meshes/r/xshalk.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| Torch Out | script PlaySound3D | barAssScript | `script-sound-3d` | partly | aw_mwhost.c:417 | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| Water Layer | Morrowind.ini Water.NearWaterIndoorID | Water | `near-water` | partly | aw_breath.c:196, prepare_combat.py:788 | NEAR-WATER-SOUND-SILENT-70 |
| Water Layer | Morrowind.ini Water.NearWaterOutdoorID | Water | `near-water` | partly | aw_breath.c:196, prepare_combat.py:788 | NEAR-WATER-SOUND-SILENT-70 |
| waterfall small | script GetSoundPlaying | Sound_Waterfall | `script-stop-ask` | partly | aw_mwhost.c:357, aw_mwhost.c:441 | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| waterfall small | script PlayLoopSound3DVP | Sound_Waterfall | `script-loop` | partly | aw_mwhost.c:393 | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| werehowl | an animation key meshes/xwere_morph.kf | - | `placed-objects` | missing | none | PLACED-ANIMATED-OBJECT-SOUND-SILENT-70 |
| werehowl | an animation key meshes/xwere_morph01.kf | - | `placed-objects` | missing | none | PLACED-ANIMATED-OBJECT-SOUND-SILENT-70 |
| wind calm1 | a region's ambient sound x8 | Ascadian Isles Region, Azura's Coast Region, Bitter Coast Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind calm2 | a region's ambient sound x8 | Ascadian Isles Region, Azura's Coast Region, Bitter Coast Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind calm3 | a region's ambient sound x8 | Ascadian Isles Region, Azura's Coast Region, Bitter Coast Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind calm4 | a region's ambient sound x9 | Ascadian Isles Region, Azura's Coast Region, Bitter Coast Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind calm5 | a region's ambient sound x8 | Ascadian Isles Region, Azura's Coast Region, Bitter Coast Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind des1 | a region's ambient sound x4 | Ashlands Region, Moesring Mountains Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind des2 | a region's ambient sound x4 | Ashlands Region, Moesring Mountains Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind des3 | a region's ambient sound x4 | Ashlands Region, Moesring Mountains Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind des4 | a region's ambient sound x4 | Ashlands Region, Moesring Mountains Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind low1 | a region's ambient sound x2 | Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind low2 | a region's ambient sound x2 | Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind low3 | a region's ambient sound x2 | Molag Mar Region, Red Mountain Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind trees1 | a region's ambient sound x7 | Ascadian Isles Region, Azura's Coast Region, Bitter Coast Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind trees2 | a region's ambient sound x5 | Ascadian Isles Region, Azura's Coast Region, Bitter Coast Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind trees3 | a region's ambient sound x5 | Ascadian Isles Region, Azura's Coast Region, Bitter Coast Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind trees4 | a region's ambient sound x9 | Ascadian Isles Region, Azura's Coast Region, Bitter Coast Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind trees5 | a region's ambient sound x6 | Ascadian Isles Region, Azura's Coast Region, Bitter Coast Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind trees6 | a region's ambient sound x6 | Ascadian Isles Region, Azura's Coast Region, Bitter Coast Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wind trees7 | a region's ambient sound x6 | Ascadian Isles Region, Azura's Coast Region, Bitter Coast Region | `regions` | partly | aw_regionsnd.c:92 | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| wolfhowl | an animation key meshes/r/xhircinewolf.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| wolfhowl | an animation key meshes/r/xiceminion.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| wolfhowl | an animation key meshes/r/xiceminion2.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| wolfhowl | an animation key meshes/r/xwolf_black.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| wolfhowl | an animation key meshes/r/xwolf_red.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| wolfhowl | an animation key meshes/r/xwolf_white.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| wolfskhowl | an animation key meshes/r/xundeadwolf_2.kf | - | `creature-keys` | missing | none | CREATURE-SOUND-KEYS-SILENT-73 |
| Wooden Door Close 1 | a door's closing sound x3 | door_cavern_doors10, door_cavern_vassir_un, door_ravenrock_mine | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |
| Wooden Door Open 1 | a door's opening sound x3 | door_cavern_doors10, door_cavern_vassir_un, door_ravenrock_mine | `doors` | partly | aw_hinged_door.c:504, aw_door_audio.c:85 | DOOR-MOVERS-NOT-IN-55 |

<!-- sound events end -->

## The routes

<!-- sound routes start -->

**52 routes.** plays: 29, partial: 12, missing: 8, outside: 2, not-a-sound: 1.

| Route | The event | In the original | Where AmiWind plays it | State | Register |
|---|---|---|---|---|---|
| `footsteps` | A person's footstep, the player's included: by the boots' armour class, in shallow water and swimming | OpenMW (mwclass/npc.cpp:77, mwclass/npc.cpp:78, mwclass/npc.cpp:83, mwclass/npc.cpp:84 and 8 more) | aw_anim.c:465 `SV_StartSound(emitting.e,AW_ANIM_FEET_CHANNEL,(char *)name,`; aw_glut.c:622 `S_StartSound(1,AW_ANIM_FEET_CHANNEL,sfx,p->v.origin,player_step_volume.value,1)` | plays: the player's own steps are off by default (Options > Audio, dbg footsteps) (12 uses) | - |
| `creature-generators` | A creature's sound generator at its animation's soundgen keys: its steps, swimming, moan, roar, scream and landing | creature sound generator LeftFoot; creature sound generator RightFoot; creature sound generator SwimLeft; creature sound generator SwimRight; creature sound generator Moan; creature sound generator Roar; creature sound generator Scream; creature sound generator Land | aw_anim.c:474 `aw_creature_sound(emitting.e,m,gen,sizeof(gen))` | plays: the generators that name no creature (the defaults) not checked; its register entry, still open, reads as done in the code (the soundgen moments are played) and is not checked in play (229 uses) | CREATURE-ANIM-SOUND-54 |
| `landing` | A person or the player lands after a jump or a fall: DefaultLand on the ground, DefaultLandWater in or on water | OpenMW (mwmechanics/character.cpp:2287, mwmechanics/character.cpp:2285) | aw_move.c:448 `if(land_air && !in_jump && !levitate && p->v.health>0)AW_GlutLand(p,water);`; aw_fall.c:120 `"aw_npc"))AW_GlutLand(e,water);`; aw_glut.c:638 `water?AW_SLOT_DEFAULT_LAND_WATER:AW_SLOT_DEFAULT_LAND` | plays: the player and people; a creature's landing is its sound generator's (2 uses) | - |
| `fall-damage` | A landing that costs health: Health Damage on the one who fell | OpenMW 'Health Damage' (mwmechanics/character.cpp:2261) | aw_move.c:435 `AW_CombatSoundPlay(AW_SND_HEALTH);   /* character.cpp: Health Damage on the fall damage */`; aw_fall.c:134 `play(e,AW_SND_HEALTH,1);` | plays (1 uses) | - |
| `world-hurt` | Lava, or an object that hurts whoever stands on or touches it: Health Damage while the actor is hurt | OpenMW (mwworld/worldimp.cpp:2424, mwworld/worldimp.cpp:2458) | aw_lava.c:64 `if(p->v.health<before)hurt_sound(p);`; aw_lava.c:54 `if(aw_lava_script_hurt!=script_hurt_seen){script_hurt_seen=aw_lava_script_hurt;hurt_sound(p);}` | partial: the player in the lava and under a script's HurtStandingActor; people, creatures and HurtCollidingActor not yet (2 uses) | LAVA-HURT-SOUND-SILENT-73 |
| `drown` | Drowning: the drown sound while the breath is gone | OpenMW 'drown' (mwmechanics/actors.cpp:1041) | aw_breath.c:222 `S_LocalSoundBeside(sound_path);sound_next=realtime+sound_seconds;`; aw_drown.c:62 `S_StartSound(NUM_FOR_EDICT(e),4,s,e->v.origin,1,1);` | plays (1 uses) | - |
| `underwater` | The camera under water: the underwater loop | OpenMW 'Underwater' (mwsound/soundmanagerimp.cpp:1209) | aw_breath.c:142 `if(under_sfx)AW_AreaLoopFlat(UNDER_SLOT,under_sfx,AW_AreaLoopRecordVolume(under_volume));`; prepare_combat.py:99 `UNDERWATER_SOUND = ('underwater', 'Underwater')` | plays: without OpenMW's underwater filter on the other sounds (1 uses) | - |
| `near-water` | The water's lapping near the sea, a lake or a room's water (Morrowind.ini [Water]) | Morrowind.ini Water.NearWaterIndoorID; Morrowind.ini Water.NearWaterOutdoorID | aw_breath.c:196 `if(near_sfx)AW_AreaLoopFlat(NEAR_SLOT,near_sfx,level*AW_AreaLoopRecordVolume(near_volume[which]));`; prepare_combat.py:788 `lines.append(f'breath nearwater {place} combat/{key}.wav {first(fields, "DATA")[0]}')` | partial: outdoors from the CHIM far layer's ground, indoors from the room's water plane; a map that is no CHIM world and a room with lava carved beside its water have none (2 uses) | NEAR-WATER-SOUND-SILENT-70 |
| `torch-out` | The water puts out the player's held light | OpenMW 'Torch Out' (mwmechanics/actors.cpp:1145) | aw_mwhost.c:11174 `light_out_row=console_sound_row("torch out");`; aw_inventory.c:1824 `if(aw_inventory_light_out_sound)aw_inventory_light_out_sound();` | plays (1 uses) | - |
| `werewolf` | The werewolf's own sounds: its run, its swing, its hit, putting on | OpenMW (mwmechanics/character.cpp:1486, mwmechanics/combat.cpp:520, mwmechanics/character.cpp:62, mwmechanics/character.cpp:3080) | aw_mwhost.c:11262 `static int wolf_sound(const char *prefix){wolf_sounds_asked++;return wolf_play(wolf_row(prefix),0,NULL);}`; aw_mwhost.c:11274 `wolf_run_until=realtime+(wolf_play(wolf_row("WolfRun"),CHAN_WOLF_RUN,&seconds)?seconds:1.0);`; aw_combat.c:902 `if(wolf&AW_WOLF_HIT)aw_combat_wolf_sound("WolfHit");`; aw_combat.c:900 `if((wolf&AW_WOLF_SWING) && !aw_combat_wolf_sound("WolfSwing"))wolf&=~AW_WOLF_SWING;` | plays: since v0.0.74 (tests/test_werewolf_sounds.py); its register entry, still open, holds the silver weapons and the people's readiness to attack (13 uses) | WEREWOLF-FIGHT-RULES-LEFT-68 |
| `werewolf-refusals` | A werewolf refused what it cannot do: take an item, open a container, read, use, talk | OpenMW (mwclass/activator.hpp:41, mwclass/container.hpp:55, mwclass/creature.hpp:73, mwclass/apparatus.hpp:28 and 12 more) | MISSING | missing (45 uses) | WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 |
| `fight` | A fight: the swing's swish, a miss, the armour struck, Health Damage, a critical hit, a punch | OpenMW 'Weapon Swish'; OpenMW 'miss'; OpenMW 'Light Armor Hit'; OpenMW 'Medium Armor Hit'; OpenMW 'Heavy Armor Hit'; OpenMW 'Health Damage'; OpenMW 'critical damage'; OpenMW 'Hand To Hand Hit'; OpenMW 'Hand to Hand Hit 2' (mwclass/npc.cpp:654, mwmechanics/combat.cpp:288, mwmechanics/combat.cpp:527, scripts/omw/combat/local.lua:47 and 10 more) | aw_combat.c:879 `static void sound(int which) {if(which>=0 && which<AW_SND_COUNT && sound_path[which][0])S_LocalSoundBeside(sound_path[which]);}`; aw_combat.c:2870 `sound(out.critical?SND_CRITICAL:out.outcome==AW_HIT_HEALTH?SND_HEALTH:SND_PUNCH);` | plays (15 uses) | - |
| `shots` | A bow or crossbow drawn and shot (the shot groups' sound keys) | an animation key 'bowPull'; an animation key 'bowShoot'; an animation key 'crossbowPull'; an animation key 'crossbowShoot' (meshes/xbase_anim.1st.kf, meshes/xbase_anim.kf, meshes/xbase_animkna.kf) | aw_combat.c:3614 `if(weapon==10)ev=release?AW_SE_BOW_SHOOT:AW_SE_BOW_DRAW;` | plays: the player's shots; a person's shots not checked (12 uses) | - |
| `object-idle` | An animated object's idle sound keys: the silt striders' call, the Clockwork City's spike traps | an animation key 'Silt_1'; an animation key 'Silt_2'; an animation key 'SothaSpikes' (meshes/r/xsiltstrider.kf, meshes/i/xact_sotha_spikes.kf) | aw_mwhost.c:7478 `AW_AreaLoopPulse(AW_AREALOOP_OBJECT(r)` | plays (3 uses) | - |
| `object-movers` | The end game's collapse of Akulakhan's Chamber and its rope bridge (the groups a script plays on cut movers) | an animation key (meshes/i/xin_akulakhan00.kf, meshes/i/xin_dagoth_bridge00.kf) | aw_trackplay.c:256 `static void sound_at(const char *id,const float *at,int key){AW_MwscriptSoundAt(id,at,key);}` | plays (5 uses) | - |
| `object-groups` | The sound keys of an animated object's moves that a script plays: the Clockwork City's doors, levers, gears, steam and blades, a Dwemer cave-in, the silt strider's other call | an animation key; an animation key 'Silt_3' (meshes/i/xact_dwe_cavein00.kf, meshes/r/xsiltstrider.kf, meshes/i/xact_sotha_door.kf, meshes/i/xact_sotha_mach_door.kf and 5 more) | MISSING | missing (14 uses) | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| `heart` | The Heart of Lorkhan struck and destroyed (its own groups' sound keys) | an animation key (meshes/r/xheart_akulakhan.kf) | aw_animkit.c:653 `if(j)AW_MwscriptKeySound(e,id);` | plays (5 uses) | - |
| `placed-objects` | An animated object a script places: the werewolf change's effect, a spriggan's summoning | an animation key 'werehowl'; an animation key 'sprigganmagic' (meshes/xspriggan_summon.kf, meshes/xwere_morph.kf, meshes/xwere_morph01.kf) | MISSING | missing (3 uses) | PLACED-ANIMATED-OBJECT-SOUND-SILENT-70 |
| `creature-keys` | A creature's own sound keys in its animations: the swish of its swing, the centurions' steam, the Imperfect's machinery, the wolves' howl | an animation key (meshes/r/xfabricant_imperfect.kf, meshes/r/xudyrfrykte.kf, meshes/r/xdaedroth.kf, meshes/r/xg_centurionspider.kf and 52 more) | MISSING | missing (66 uses) | CREATURE-SOUND-KEYS-SILENT-73 |
| `drink-eat` | Drinking a potion, eating an ingredient | OpenMW 'Drink'; OpenMW 'Swallow' (mwclass/potion.cpp:129, mwclass/ingredient.cpp:78) | aw_alchemy.c:215 `d=data_load();sound(d,S_DRINK);free(d);`; aw_alchemy.c:248 `sound(d,S_SWALLOW);free(d);` | plays (2 uses) | - |
| `potion-made` | A potion made or failed at the alchemy apparatus | OpenMW 'potion success'; OpenMW 'potion fail' (mwgui/alchemywindow.cpp:155, mwgui/alchemywindow.cpp:145) | aw_alchemy.c:482 `sound(win->d,S_SUCCESS);`; aw_alchemy.c:488 `sound(win->d,S_FAIL);` | plays (2 uses) | - |
| `harvest` | A plant picked | OpenMW 'Item Ingredient Up' (mwworld/actionharvest.cpp:24) | aw_harvest_runtime.c:28 `if(pickup_available>0)S_LocalSound(PICKUP_SOUND);`; aw_cstrip.c:95 `if(available>0)S_LocalSound(PLANT_PICK_SOUND);` | plays (1 uses) | - |
| `repair-self` | Repairing an item with a repair tool: the tool taken up, success and failure | OpenMW (mwgui/repair.cpp:66, mwmechanics/repair.cpp:107, mwmechanics/repair.cpp:75, mwmechanics/repair.cpp:80) | aw_security.c:555 `repaired++;ui_sound(S_REPAIR);`; aw_security.c:557 `}else{ui_sound(S_REPAIR_FAIL);`; aw_security.c:591 `ui_sound(S_REPAIR_UP);return 1;`; aw_security.c:566 `AW_InventorySetCondition(tool.id,1);ui_sound(S_REPAIR_UP);` | plays (4 uses) | - |
| `locks-traps` | A lock picked or opened by a spell, a trap disarmed or sprung, a locked door or chest tried | OpenMW 'Open Lock'; OpenMW 'Open Lock Fail'; OpenMW 'Disarm Trap'; OpenMW 'Disarm Trap Fail'; OpenMW 'LockedChest'; OpenMW 'LockedDoor' (mwclass/container.cpp:177, mwclass/door.cpp:168, mwmechanics/security.cpp:117, mwclass/container.cpp:199 and 12 more) | aw_security.c:222 `sound_at(r==AW_SEC_SUCCESS?S_OPEN:S_OPEN_FAIL,t->origin);`; aw_security.c:242 `sound_at(r==AW_SEC_SUCCESS?S_DISARM:S_DISARM_FAIL,t->origin);`; aw_security.c:388 `t->level=0;opened++;sound_at(S_OPEN,t->origin);`; aw_security.c:451 `locked_chest++;sound_at(S_LOCKED_CHEST,origin);`; aw_hinged_door.c:1311 `sounds[locked_sound].volume` | plays (16 uses) | - |
| `doors` | A door opens and closes (the door record's opening and closing sounds) | a door's opening sound; a door's closing sound | aw_hinged_door.c:504 `S_StartSound(sound_entity(d),HD_CHANNEL,s,d->origin,sounds[sample].volume,1);`; aw_door_audio.c:85 `S_StartSound(cl.viewentity,4,s,cl_entities[cl.viewentity].origin,p->volume[closing],0);` | partial: load doors and doors on a vertical hinge; gates, trapdoors and counter flaps do not move (27 uses) | DOOR-MOVERS-NOT-IN-55 |
| `item-up-down` | An item taken, put on, taken off or dropped: the item kind's up and down sounds, the gold's | OpenMW (mwworld/store.cpp:921, mwworld/store.cpp:922, mwclass/apparatus.cpp:76, mwclass/apparatus.cpp:70 and 40 more) | aw_worldui.c:916 `if(ok){AW_CombatEquipmentChanged();inventory_sound(sound);inventory_did(worn?"Unequipped":"Equipped",1,name);}`; aw_worldui.c:952 `if(ok){inventory_sound(up);inventory_sound(down);}`; aw_mwhost.c:11285 `Con_DPrintf("Hands: %s %s\n",id,ui_sound(id)`; aw_inventory.c:5492 `taken_sound(item.id);`; aw_cstrip.c:512 `if(moved)strip_sound(e->id,0);`; aw_cstrip.c:496 `if(moved)strip_sound(first,1);` | partial: the inventory window's equip, unequip and drop (DBG-WINDOW-TARGETS-73, merged in the v0.0.73-dev3 line); a weapon, lockpick or probe readied and put away (PICKPROBE-HELD-MODEL-70, v0.0.73); an item taken in the world, the container window's takes, puts and Take All (v0.0.76); a script's Drop, the Quick Keys, the window slots and the arrow put to the bow not yet (58 uses) | ITEM-UP-DOWN-SOUNDS-SILENT-73, INVENTORY-ACTIONS-NO-SOUND-73 |
| `book-take` | A book or a scroll taken from its window | OpenMW 'Item Book Up' (mwgui/bookwindow.cpp:146, mwgui/scrollwindow.cpp:116, scripts/omw/ui.lua:148, scripts/omw/ui.lua:152) | aw_reader.c:629 `return was_book && take?AW_PlacedTake(reference):1;`; aw_inventory.c:5492 `taken_sound(item.id);` | plays: through the world pick-up, its up sound (v0.0.76) (4 uses) | - |
| `books-journal` | A book, a scroll or the journal opened, its pages turned, closed | OpenMW 'book open'; OpenMW 'book close'; OpenMW 'book page'; OpenMW 'book page2'; OpenMW 'scroll' (mwgui/journalwindow.cpp:655, scripts/omw/ui.lua:149, scripts/omw/ui.lua:146, mwgui/bookwindow.cpp:217 and 11 more) | MISSING | missing (15 uses) | BOOK-OPEN-SOUND-SILENT-73, BOOK-JOURNAL-SOUNDS-SILENT-73 |
| `barter-trade` | A trade on the Barter page closed: an offer accepted, a purchase or a sale | OpenMW 'Item Gold Up' (mwgui/tradewindow.cpp:479) | aw_dialwin.c:1642 `if(aw_worldui_sound)(void)aw_worldui_sound("Item Gold Up");` | plays (1 uses) | - |
| `merchant-repair` | A merchant's Repair service: a weapon or armour piece repaired for gold | OpenMW 'Repair' (mwgui/merchantrepair.cpp:161) | aw_dialwin.c:1804 `if(aw_worldui_sound)(void)aw_worldui_sound("Repair");` | plays (1 uses) | - |
| `spell-bought` | A spell bought from a merchant | OpenMW 'Item Gold Up' (mwgui/spellbuyingwindow.cpp:197) | aw_dialwin.c:2464 `if(aw_worldui_sound!=NULL)(void)aw_worldui_sound("Item Gold Up");` | plays (1 uses) | - |
| `dialogue-services` | A service of the dialogue: a spell made, the guild guide's travel | OpenMW 'Mysticism Hit'; OpenMW 'mysticism cast' (mwgui/travelwindow.cpp:191, mwgui/spellcreationdialog.cpp:663) | MISSING | missing (2 uses) | DIALOGUE-SERVICE-SOUNDS-SILENT-73 |
| `enchanting` | An item enchanted, recharged with a soul gem, a soul trapped | OpenMW 'enchant success'; OpenMW 'enchant fail'; OpenMW 'conjuration hit' (mwmechanics/actors.cpp:226, mwgui/enchantingdialog.cpp:382, mwmechanics/recharge.cpp:84, mwgui/enchantingdialog.cpp:376 and 1 more) | aw_soulgem.c:160 `sound_at(S_SOUL_TRAP,origin);`; aw_soulgem.c:334 `recharged++;ui_sound(S_SUCCESS);}`; aw_soulgem.c:335 `else ui_sound(S_FAIL);`; aw_dialwin.c:2098 `AW_SoulGemPlay(AW_SOULGEM_SOUND_SUCCESS);   /* "enchant success" (OpenMW onBuyButtonClicked; ENCHANTING-61) */`; aw_dialwin.c:2069 `AW_SoulGemPlay(AW_SOULGEM_SOUND_FAIL);` | plays: its register entry, still open, holds the item and the soul gem chosen for the window's slots (their down sounds) (5 uses) | ENCHANT-SOUNDS-SILENT-73 |
| `spell-school` | A spell cast, its bolt, its hit, its area and a failed cast: the school's sounds when the effect names none | magic effect CSND (the school's); magic effect BSND (the school's); magic effect HSND (the school's); magic effect ASND (the school's); OpenMW (scripts/omw/esmfallbacks.lua:90, scripts/omw/esmfallbacks.lua:91, scripts/omw/esmfallbacks.lua:92, scripts/omw/esmfallbacks.lua:94 and 1 more) | aw_magic.c:180 `if(sounds[fx][phase])S_StartSound(SOUND_ENT,channel,sounds[fx][phase],at,1,1);` | partial: with the spell look (on by default); the cast sound starts when the spell leaves (54 uses) | CAST-LOOK-AFTER-RELEASE-66 |
| `spell-own` | A spell cast, its bolt, its hit and its area: the effect's own sounds | magic effect CSND; magic effect BSND; magic effect HSND; magic effect ASND | aw_magic.c:180 `if(sounds[fx][phase])S_StartSound(SOUND_ENT,channel,sounds[fx][phase],at,1,1);` | partial (24 uses) | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| `sound-effect` | The Sound spell effect on its target | OpenMW 'magic sound' (mwmechanics/spelleffects.cpp:1062, mwmechanics/spelleffects.cpp:430) | MISSING | missing (2 uses) | MAGIC-SOUND-EFFECT-SILENT-73 |
| `skill-raise` | A skill raised | OpenMW 'skillraise' (scripts/omw/playerskillhandlers.lua:101) | aw_levelup.c:139 `if(raise_sound[0])S_LocalSoundBeside(raise_sound);` | plays (1 uses) | - |
| `menu-click` | A button of a window pressed with the mouse, a dialogue topic, answer or Goodbye chosen, a main menu choice | OpenMW 'Menu Click' (mwgui/dialogue.cpp:297, mwgui/dialogue.cpp:303, mwgui/dialogue.cpp:309, mwgui/mainmenu.cpp:172 and 1 more) | aw_worldui.c:1210 `inventory_sound("Menu Click");inventory_action(what[row]);return;}`; aw_worldui.c:995 `inventory_sound("Menu Click");count_box_ok();return;}`; aw_dialwin.c:2540 `static void dial_click(void){if(aw_worldui_sound && AW_UIClickSound())(void)aw_worldui_sound("Menu Click");}`; aw_dialwin.c:1768 `if(a.click)AW_SoulGemPlay(AW_SOULGEM_SOUND_CLICK);   /* "Menu Click": a tab, a button (mousemanager.cpp 178-185) */`; aw_helpwin.c:216 `if(aw_worldui_sound && AW_UIClickSound())aw_worldui_sound("Menu Click");` | partial: the inventory window's buttons, its count box (since v0.0.74 also over the alchemy window) and Tab (DBG-WINDOW-TARGETS-73, merged in the v0.0.73-dev3 line); the Barter and Enchanting windows' buttons, the help window; the dialogue's topics, answers and Goodbye (v0.0.76); the main menu, the rest window and the message boxes not yet (5 uses) | MENU-CLICK-SOUND-MISSING-73, INVENTORY-ACTIONS-NO-SOUND-73 |
| `menu-size` | The menus opened (more than one window at once) | OpenMW 'Menu Size' (mwgui/windowmanagerimp.cpp:999) | MISSING | missing: OpenMW plays it only when a game pad moves the focus from window to window, with its controller menus on (mwgui/windowmanagerimp.cpp setActiveControllerWindow), never for the mouse; no record field, script, dialogue result or Morrowind.ini value names it; when the original's own program plays it is not read yet, so it stays missing until it is (1 uses) | MENU-SIZE-SOUND-SILENT-73 |
| `controller` | A game pad's buttons in the windows | OpenMW (mwgui/levelupdialog.cpp:390, mwgui/alchemywindow.cpp:561, mwgui/alchemywindow.cpp:620, mwgui/dialogue.cpp:182 and 23 more) | OpenMW's game controller support, not the original game's | outside (27 uses) | - |
| `lua-buttons` | A button of OpenMW's own script interface | OpenMW (scripts/omw/input/button.lua:40) | OpenMW's own script interface (its settings pages), not the original game's | outside (1 uses) | - |
| `dialogue-result` | A dialogue answer's result plays a sound | dialogue result PlaySound | aw_mwhost.c:404 `if(how==AW_MWSND_2D){entity=cl.viewentity;VectorCopy(r_origin,at);}` | plays (1 uses) | - |
| `script-sound` | A script plays a sound to the player (PlaySound) | script PlaySound | aw_mwhost.c:404 `if(how==AW_MWSND_2D){entity=cl.viewentity;VectorCopy(r_origin,at);}` | plays (33 uses) | - |
| `script-sound-vp` | A script plays a sound to the player at a volume and pitch (PlaySoundVP) | script PlaySoundVP | aw_mwhost.c:404 `if(how==AW_MWSND_2D){entity=cl.viewentity;VectorCopy(r_origin,at);}` | partial: the pitch is not applied (1 uses) | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| `script-sound-3d` | A script plays a sound at an object (PlaySound3D, PlaySound3DVP) | script PlaySound3D; script PlaySound3DVP | aw_mwhost.c:417 `S_StartSound(loops[slot].entity,CHAN_SCRIPT,s,at,gain,attenuation);` | partial (17 uses) | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| `script-loop` | A script loops a sound at an object (PlayLoopSound3D, PlayLoopSound3DVP), the sound markers' among them | script PlayLoopSound3D; script PlayLoopSound3DVP | aw_mwhost.c:393 `AW_AreaLoopStart(AW_AREALOOP_SCRIPT(slot)` | partial (44 uses) | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| `script-stop-ask` | A script stops a sound or asks whether it plays (StopSound, GetSoundPlaying) | script StopSound; script GetSoundPlaying | aw_mwhost.c:357 `if(how==AW_MWSND_STOP){`; aw_mwhost.c:441 `static int host_sound_playing(int instance,int target,int sound){` | partial (47 uses) | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| `regions` | A region's random ambient sounds outdoors | a region's ambient sound | aw_regionsnd.c:92 `if((token=AW_AreaLoopOnce(next_sfx,next_level))!=0)played++;` | partial (42 uses) | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| `weather-loops` | A weather's loop: rain, a heavy rain, an ash storm, a blight storm, a blizzard (Morrowind.ini [Weather]) | Morrowind.ini Weather.Ambient Loop Sound ID; Morrowind.ini Weather.Rain Loop Sound ID; OpenMW (scripts/omw/esmfallbacks.lua:304) | aw_weathersnd.c:107 `AW_AreaLoopFlat(0,loops[0].sfx,(float)level*loops[0].record);` | plays: the open register entry WEATHER-SOUNDS-MISSING-68 waits for its check in play (6 uses) | - |
| `thunder` | A thunderstorm's strikes (Morrowind.ini [Weather] Thunder Sound ID) | Morrowind.ini Weather.Thunder Sound ID N | aw_weathersnd.c:74 `if(sounds && (!thunder.sfx \|\| !AW_AreaLoopOnce(thunder.sfx,thunder.record)))strikes_unheard++;` | plays (4 uses) | - |
| `lights` | A placed light that names a sound (fires, braziers, Dwemer lamps) loops it at its place | a light's sound | aw_mwhost.c:7442 `AW_AreaLoopStart(AW_AREALOOP_LIGHT(r)` | plays (6 uses) | - |
| `names` | A name equal to a sound id: a weather's, the Blight disease type's, a window's, a service's | OpenMW (scripts/omw/esmfallbacks.lua:207, scripts/omw/esmfallbacks.lua:318, scripts/omw/weather.lua:8, mwlua/contentbindings.cpp:490 and 9 more) | nothing is played there | not-a-sound (14 uses) | - |

<!-- sound routes end -->

## Every sound record

<!-- sound records start -->

**601 sound records, 554 used.** Every use mapped to a route. Played: 508 (every use), partly: 6, missing: 40, only outside the game: 0, unused: 47. The animation files' sound generator keys (soundgen, which name no record): land 83, land 0.3 2, land 0.5 6, land 0.7 2, left 81, left 0.5 3, left,, 2, moan 79, moan 0.1 1, moan 0.3 2, moan 0.4 3, moan 0.5 4, moan 0.5 1.0 2, moan 1.0 1, right 81, right 0.5 3, roar 68, scream 84, swimleft 4, swimright 4.

| Sound | File | Used by (the original) | Route and state in AmiWind | Row |
|---|---|---|---|---|
| alitMOAN | Cr\alit\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| alitROAR | Cr\alit\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| alitSCRM | Cr\alit\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Alma_att0 | Cr\alamlexia\alamATT01.wav | creature sound generator Roar x2 | `creature-generators` plays | plays |
| Alma_hit0 | Cr\alamlexia\alamHIT01.wav | creature sound generator Scream x2 | `creature-generators` plays | plays |
| Alma_hit1 | Cr\alamlexia\alamHIT02.wav | creature sound generator Moan x2 | `creature-generators` plays | plays |
| alteration area | Fx\magic\altrA.wav | magic effect ASND x3; magic effect ASND (the school's) x14; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:90 | `spell-own` partial; `spell-school` partial | plays |
| alteration bolt | Fx\magic\altrT.wav | magic effect BSND x3; magic effect BSND (the school's) x14; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:91 | `spell-own` partial; `spell-school` partial | plays |
| alteration cast | Fx\magic\altrC.wav | magic effect CSND x3; magic effect CSND (the school's) x14; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:92 | `spell-own` partial; `spell-school` partial | plays |
| alteration hit | Fx\magic\altrH.wav | magic effect HSND x3; magic effect HSND (the school's) x14; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:94 | `spell-own` partial; `spell-school` partial | plays |
| Ambient Factory Ruins | Fx\envrn\factCREAK.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| ancestor ghost moan | Cr\ancghst\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| ancestor ghost roar | Cr\ancghst\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ancestor ghost scream | Cr\ancghst\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| animalLARGEleft | Fx\FOOT\anmlLRGleft.wav | creature sound generator LeftFoot x8 | `creature-generators` plays | plays |
| animalLARGEright | Fx\FOOT\anmlLRGright.wav | creature sound generator RightFoot x8 | `creature-generators` plays | plays |
| animalSMALLleft | Fx\FOOT\anmlSMLleft.wav | creature sound generator LeftFoot x2 | `creature-generators` plays | plays |
| animalSMALLright | Fx\FOOT\anmlSMLright.wav | creature sound generator RightFoot x2 | `creature-generators` plays | plays |
| ash ghoul moan | Cr\ashgl\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| ash ghoul roar | Cr\ashgl\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ash ghoul scream | Cr\ashgl\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| ash slave moan | Cr\ashslv\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| ash slave roar | Cr\ashslv\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ash slave scream | Cr\ashslv\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| ash vampire moan | Cr\ashvamp\moan.wav | creature sound generator Moan x2 | `creature-generators` plays | plays |
| ash vampire roar | Cr\ashvamp\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ash vampire scream | Cr\ashvamp\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| ash zombie moan | Cr\ashzm\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| ash zombie roar | Cr\ashzm\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ash zombie scream | Cr\ashzm\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Ashstorm | Fx\envrn\wind_lt.wav | Morrowind.ini Weather.Ambient Loop Sound ID; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:207; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:318; OpenMW files/data-mw/scripts/omw/weather.lua:8 | `weather-loops` plays; `names` not-a-sound | plays |
| atroflame moan | Cr\atrofl\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| atroflame roar | Cr\atrofl\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| atroflame scream | Cr\atrofl\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| atrofrost moan | Cr\atrofr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| atrofrost roar | Cr\atrofr\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| atrofrost scream | Cr\atrofr\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| atrostorm moan | Cr\atrost\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| atrostorm roar | Cr\atrost\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| atrostorm scream | Cr\atrost\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| bear moan | Cr\bear\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| bear roar | Cr\bear\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| bear scream | Cr\bear\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| bell1 | Fx\envrn\bell1.wav | script PlaySound3D | `script-sound-3d` partial | plays |
| bell2 | Fx\envrn\bell2.wav | script PlaySound3D | `script-sound-3d` partial | plays |
| bell3 | Fx\envrn\bell3.wav | script PlaySound3D | `script-sound-3d` partial | plays |
| bell4 | Fx\envrn\bell4.wav | script PlaySound3D | `script-sound-3d` partial | plays |
| bell5 | Fx\envrn\bell5.wav | script PlaySound3D | `script-sound-3d` partial | plays |
| bell6 | Fx\envrn\bell6.wav | script PlaySound3D | `script-sound-3d` partial | plays |
| Blight | Fx\envrn\wind_hvy.wav | Morrowind.ini Weather.Ambient Loop Sound ID; OpenMW apps/openmw/mwlua/contentbindings.cpp:490; OpenMW apps/openmw/mwlua/magicbindings.cpp:216; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:208; OpenMW files/data-mw/scripts/omw/weather.lua:8 | `weather-loops` plays; `names` not-a-sound | plays |
| BM big fire | Fx\bm_large_fire.wav | a light's sound | `lights` plays | plays |
| BM Blizzard | Fx\envrn\blight.wav | Morrowind.ini Weather.Ambient Loop Sound ID | `weather-loops` plays | plays |
| BM Nord attack | Fx\BM_nord_attack.wav | script PlaySound x3 | `script-sound` plays | plays |
| BM Nord attackF | Fx\BM_Nord_attack_F.wav | script PlaySound | `script-sound` plays | plays |
| BM pipe large | Fx\bm_pipe01.wav | script PlaySound x5 | `script-sound` plays | plays |
| BM pipe medium | Fx\bm_pipe00.wav | script PlaySound x7 | `script-sound` plays | plays |
| BM pipe small | Fx\bm_pipe02.wav | script PlaySound x7 | `script-sound` plays | plays |
| BM Sun | Fx\icecollapse.wav | script PlaySound | `script-sound` plays | plays |
| BM Wilderness | Fx\bm_amb00.wav | a region's ambient sound x5 | `regions` partial | plays |
| BM Wilderness2 | Fx\bm_amb01.wav | a region's ambient sound x4 | `regions` partial | plays |
| BM Wilderness3 | Fx\bm_amb02.wav | a region's ambient sound x3 | `regions` partial | plays |
| BM_Ice_Sheet | Fx\icecracking.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| boar moan | Cr\boar\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| boar roar | Cr\boar\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| boar scream | Cr\boar\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Boat Creak | Fx\envrn\dockCREAK.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Boat Hull | Fx\envrn\boat_waves.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Body Fall Large | Fx\bodyfallHVY.wav | creature sound generator Land x5 | `creature-generators` plays | plays |
| Body Fall Medium | Fx\bodyfallMED.wav | creature sound generator Land x3 | `creature-generators` plays | plays |
| Body Fall Small | Fx\bodyfallSML.wav | creature sound generator Land x4 | `creature-generators` plays | plays |
| bonelord moan | Cr\bnlrd\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| bonelord roar | Cr\bnlrd\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| bonelord scream | Cr\bnlrd\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| bonewalkerMOAN | Cr\bnwlk\moan.wav | creature sound generator Moan x2 | `creature-generators` plays | plays |
| bonewalkerROAR | Cr\bnwlk\roar.wav | creature sound generator Roar x2 | `creature-generators` plays | plays |
| bonewalkerSCRM | Cr\bnwlk\scrm.wav | creature sound generator Scream x2 | `creature-generators` plays | plays |
| book close | Fx\item\bookclose.wav | OpenMW apps/openmw/mwgui/journalwindow.cpp:655; OpenMW files/data/scripts/omw/ui.lua:149 | `books-journal` missing | missing |
| book open | Fx\item\bookopen.wav | OpenMW files/data/scripts/omw/ui.lua:146 | `books-journal` missing | missing |
| book page | Fx\item\bookpag1.wav | OpenMW apps/openmw/mwgui/bookwindow.cpp:217; OpenMW apps/openmw/mwgui/journalwindow.cpp:439; OpenMW apps/openmw/mwgui/journalwindow.cpp:467; OpenMW apps/openmw/mwgui/journalwindow.cpp:499; OpenMW apps/openmw/mwgui/journalwindow.cpp:542; OpenMW apps/openmw/mwgui/journalwindow.cpp:558; 4 more | `books-journal` missing | missing |
| book page2 | Fx\item\bookpag2.wav | OpenMW apps/openmw/mwgui/bookwindow.cpp:206 | `books-journal` missing | missing |
| bowPull | Fx\item\bowpull.wav | an animation key meshes/xbase_anim.1st.kf; an animation key meshes/xbase_anim.kf; an animation key meshes/xbase_animkna.kf | `shots` plays | plays |
| bowShoot | Fx\item\bowshoot.wav | an animation key meshes/xbase_anim.1st.kf; an animation key meshes/xbase_anim.kf; an animation key meshes/xbase_animkna.kf | `shots` plays | plays |
| Bubbles | Fx\envrn\lava_flow2.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Cave Drip | Fx\envrn\cave_drip.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Cave Wind | Fx\envrn\cave_wind.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Cave_Waterfall | Fx\envrn\watrfallSML.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| cavein | Fx\REGN\rocks8.wav | script PlaySound | `script-sound` plays | plays |
| cent proj moan | Cr\centsphr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| cent proj roar | Cr\centsphr\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| cent sphere moan | Cr\centsphr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| cent sphere roar | Cr\centsphr\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| cent sphere scream | Cr\centsphr\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| cent spider moan | Cr\centspd\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| cent spider roar | Cr\centspd\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| cent spider scream | Cr\centspd\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| cent steam fall | Cr\centstm\steamfall.wav | creature sound generator Land | `creature-generators` plays | plays |
| cent steam moan | Cr\centstm\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| cent steam roar | Cr\centstm\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| cent steam scream | Cr\centstm\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| chimes wood | Fx\envrn\woodchimes.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| clannfear moan | Cr\clannf\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| clannfear roar | Cr\clannf\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| clannfear scream | Cr\clannf\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| cliff racer moan | Cr\cliffr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| cliff racer roar | Cr\cliffr\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| cliff racer scream | Cr\cliffr\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| conjuration area | Fx\magic\conjA.wav | magic effect ASND; magic effect ASND (the school's) x31; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:90 | `spell-own` partial; `spell-school` partial | plays |
| conjuration bolt | Fx\magic\conjT.wav | magic effect BSND; magic effect BSND (the school's) x31; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:91 | `spell-own` partial; `spell-school` partial | plays |
| conjuration cast | Fx\magic\conjC.wav | magic effect CSND; magic effect CSND (the school's) x31; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:92 | `spell-own` partial; `spell-school` partial | plays |
| conjuration hit | Fx\magic\conjH.wav | magic effect HSND; magic effect HSND (the school's) x31; OpenMW apps/openmw/mwmechanics/actors.cpp:226; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:94; script PlaySound x11 | `spell-own` partial; `spell-school` partial; `enchanting` plays; `script-sound` plays | plays |
| corpDRAG | Cr\corp\corpDRAG.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| corpus stalker moan | Cr\corpstlk\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| corpus stalker roar | Cr\corpstlk\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| corpus stalker scream | Cr\corpstlk\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| corpuslameMOAN | Cr\corp\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| corpuslameROAR | Cr\corp\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| corpuslameSCRM | Cr\corp\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| critical damage | Fx\criticalDMG.wav | OpenMW apps/openmw/mwclass/npc.cpp:654; OpenMW apps/openmw/mwmechanics/combat.cpp:288 | `fight` plays | plays |
| crossbowPull | Fx\item\cbowpull.wav | an animation key meshes/xbase_anim.1st.kf; an animation key meshes/xbase_anim.kf; an animation key meshes/xbase_animkna.kf | `shots` plays | plays |
| crossbowShoot | Fx\item\cbowshoot.wav | an animation key meshes/xbase_anim.1st.kf; an animation key meshes/xbase_anim.kf; an animation key meshes/xbase_animkna.kf | `shots` plays | plays |
| crowd booing | Fx\boo.wav | script PlaySound x10 | `script-sound` plays | plays |
| Crystal Ringing | Fx\envrn\crystal1.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Daedric Chant | Fx\envrn\chant.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| daedroth moan | Cr\daed\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| daedroth roar | Cr\daed\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| daedroth scream | Cr\daed\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Dagoth Ur Moan | Cr\dagoth\Hit_DU016.wav | creature sound generator Roar | `creature-generators` plays | plays |
| Dagoth Ur Scream | Cr\dagoth\Hit_DU017.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Default Moan | Cr\alit\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| Default Roar | Cr\alit\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| Default Scream | Cr\alit\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| DefaultLand | Fx\bodyfallMED.wav | OpenMW apps/openmw/mwmechanics/character.cpp:2287 | `landing` plays | plays |
| DefaultLandWater | Fx\FOOT\splsh.wav | OpenMW apps/openmw/mwmechanics/character.cpp:2285 | `landing` plays | plays |
| destruction area | Fx\magic\destA.wav | magic effect ASND (the school's) x27; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:90 | `spell-school` partial | plays |
| destruction bolt | Fx\magic\destT.wav | magic effect BSND (the school's) x27; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:91 | `spell-school` partial | plays |
| destruction cast | Fx\magic\destC.wav | magic effect CSND (the school's) x27; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:92 | `spell-school` partial | plays |
| destruction hit | Fx\magic\destH.wav | magic effect HSND (the school's) x27; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:94 | `spell-school` partial | plays |
| Disarm Trap | Fx\disarm.wav | OpenMW apps/openmw/mwclass/container.cpp:177; OpenMW apps/openmw/mwclass/door.cpp:168; OpenMW apps/openmw/mwmechanics/security.cpp:117; script PlaySound; script PlaySound3D | `locks-traps` plays; `script-sound` plays; `script-sound-3d` partial | plays |
| Disarm Trap Fail | Fx\trans\lever.wav | OpenMW apps/openmw/mwclass/container.cpp:199; OpenMW apps/openmw/mwclass/door.cpp:180; OpenMW apps/openmw/mwmechanics/security.cpp:107 | `locks-traps` plays | plays |
| Dock Creak | Fx\envrn\dockCREAK.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Door Creaky Close | Fx\trans\drcreak_cls.wav | a door's closing sound x45 | `doors` partial | plays |
| Door Creaky Open | Fx\trans\drcreak_opn.wav | a door's opening sound x56; script PlaySound3D | `doors` partial; `script-sound-3d` partial | plays |
| Door Heavy Close | Fx\trans\drhvy_cls.wav | a door's closing sound x37 | `doors` partial | plays |
| Door Heavy Open | Fx\trans\drhvy_opn.wav | a door's opening sound x54 | `doors` partial | plays |
| Door Latched One Close | Fx\trans\drlatch_cls.wav | a door's closing sound x75 | `doors` partial | plays |
| Door Latched One Open | Fx\trans\drlatch_opn.wav | a door's opening sound x42 | `doors` partial | plays |
| Door Latched Two Close | Fx\trans\drlatch_cls2.wav | a door's closing sound x29 | `doors` partial | plays |
| Door Latched Two Open | Fx\trans\drlatch_opn2.wav | a door's opening sound x35 | `doors` partial | plays |
| Door Metal Close | Fx\trans\drmtl_cls.wav | a door's closing sound x18 | `doors` partial | plays |
| Door Metal Open | Fx\trans\drmtl_opn.wav | a door's opening sound x19 | `doors` partial | plays |
| Door Stone Close | Fx\trans\drstn_cls.wav | a door's closing sound x22; script PlaySound3D | `doors` partial; `script-sound-3d` partial | plays |
| Door Stone Open | Fx\trans\drstn_opn.wav | a door's opening sound x21; script PlayLoopSound3D x2; script PlaySound x9; script PlaySound3D x2; script PlaySound3DVP; script StopSound x2 | `doors` partial; `script-loop` partial; `script-sound` plays; `script-sound-3d` partial; `script-stop-ask` partial | plays |
| dremora moan | Cr\drem\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| dremora roar | Cr\drem\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| dremora scream | Cr\drem\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| dreugh moan | Cr\druegh\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| dreugh roar | Cr\druegh\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| dreugh scream | Cr\druegh\scrm.wav | creature sound generator Scream x2 | `creature-generators` plays | plays |
| drgr moan | Cr\drgr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| drgr roar | Cr\drgr\roar.wav | creature sound generator Roar x2 | `creature-generators` plays | plays |
| drgr scream | Cr\drgr\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Drink | Fx\item\drink.wav | a door's opening sound; OpenMW apps/openmw/mwclass/potion.cpp:129 | `doors` partial; `drink-eat` plays | plays |
| drown | Fx\drown.wav | OpenMW apps/openmw/mwmechanics/actors.cpp:1041 | `drown` plays | plays |
| dwarven ghost moan | Cr\dwrvg\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| dwarven ghost roar | Cr\dwrvg\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| dwarven ghost scream | Cr\dwrvg\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Dwe_waterfall | Fx\envrn\watrfall.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Dwemer Door Close | Fx\trans\drfact_cls.wav | a door's closing sound x7; script PlaySound | `doors` partial; `script-sound` plays | plays |
| Dwemer Door Open | Fx\trans\drfact_opn.wav | a door's opening sound x5; script PlaySound x3; script PlaySound3D; script PlaySound3DVP x4 | `doors` partial; `script-sound` plays; `script-sound-3d` partial | plays |
| Dwemer Fan | Fx\envrn\Dwemer_Fan.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| enchant fail | Fx\magic\enchantFAIL.wav | OpenMW apps/openmw/mwgui/enchantingdialog.cpp:382; OpenMW apps/openmw/mwmechanics/recharge.cpp:84 | `enchanting` plays | plays |
| enchant success | Fx\magic\enchant.wav | OpenMW apps/openmw/mwgui/enchantingdialog.cpp:376; OpenMW apps/openmw/mwmechanics/recharge.cpp:78 | `enchanting` plays | plays |
| endboom1 | Fx\boom1.wav | an animation key meshes/i/xin_akulakhan00.kf | `object-movers` plays | plays |
| endboom2 | Fx\boom3.wav | an animation key meshes/i/xin_akulakhan00.kf | `object-movers` plays | plays |
| endboom3 | Fx\boom2.wav | an animation key meshes/i/xin_akulakhan00.kf | `object-movers` plays | plays |
| endboom4 | Fx\boom4.wav | an animation key meshes/i/xact_dwe_cavein00.kf; an animation key meshes/i/xin_akulakhan00.kf | `object-groups` missing; `object-movers` plays | partly |
| endrumble | Fx\envrn\endrumble.wav | script GetSoundPlaying; script PlayLoopSound3D | `script-stop-ask` partial; `script-loop` partial | plays |
| FabBossAlive | Cr\fabBoss\FabBossAlive.wav | script PlaySound | `script-sound` plays | plays |
| FabBossClank | Fx\FabBossClank.wav | an animation key meshes/r/xfabricant_imperfect.kf | `creature-keys` missing | missing |
| fabBossDead | Cr\fabBoss\FabBossDead.wav | creature sound generator Land | `creature-generators` plays | plays |
| FabBossGyro | Fx\FabBossGryo.wav | an animation key meshes/r/xfabricant_imperfect.kf | `creature-keys` missing | missing |
| fabBossLeft | Cr\fabBoss\FabBossStepLeft.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| fabBossRight | Cr\fabBoss\FabBossStepRight.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| FabBossRoar | Cr\fabBoss\FabBossRoar.wav | script PlaySound; creature sound generator Moan; creature sound generator Roar | `script-sound` plays; `creature-generators` plays | plays |
| FabBossWhir | Fx\FabBossWhir.wav | an animation key meshes/r/xfabricant_imperfect.kf | `creature-keys` missing | missing |
| FabHulkLeft | Cr\fabHulk\fabHulkFoot01.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| fabHulkMoan | Cr\fabHulk\fabHulkMoan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| FabHulkRight | Cr\fabHulk\fabHulkFoot02.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| fabHulkRoar | Cr\fabHulk\fabHulkRoar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| fabHulkScream | Cr\fabHulk\fabHulkScream.wav | creature sound generator Scream | `creature-generators` plays | plays |
| fabVermLeft | Cr\fabVerm\fabVermLeft.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| fabVermMoan | Cr\fabVerm\fabVermMoan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| fabVermRight | Cr\fabVerm\fabVermRight.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| fabVermRoar | Cr\fabVerm\fabVermRoar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| fabVermScream | Cr\fabVerm\fabVermScream.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Fire | Fx\envrn\fire.wav | a light's sound; script GetSoundPlaying x2; script PlayLoopSound3DVP x2 | `lights` plays; `script-stop-ask` partial; `script-loop` partial | plays |
| Fire 40 | Fx\envrn\fire.wav | a light's sound x52 | `lights` plays | plays |
| Fire 50 | Fx\envrn\fire.wav | a light's sound x37 | `lights` plays | plays |
| Flies | Fx\envrn\flies.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| FootBareLeft | Fx\FOOT\walkl_br.wav | OpenMW apps/openmw/mwclass/npc.cpp:77; creature sound generator LeftFoot x2 | `footsteps` plays; `creature-generators` plays | plays |
| FootBareRight | Fx\FOOT\walkr_br.wav | OpenMW apps/openmw/mwclass/npc.cpp:78; creature sound generator RightFoot | `footsteps` plays; `creature-generators` plays | plays |
| FootHeavyLeft | Fx\FOOT\walkl_hv.wav | OpenMW apps/openmw/mwclass/npc.cpp:83 | `footsteps` plays | plays |
| FootHeavyRight | Fx\FOOT\walkr_hv.wav | OpenMW apps/openmw/mwclass/npc.cpp:84 | `footsteps` plays | plays |
| FootLightLeft | Fx\FOOT\walkl_lt.wav | OpenMW apps/openmw/mwclass/npc.cpp:79 | `footsteps` plays | plays |
| FootLightRight | Fx\FOOT\walkr_lt.wav | OpenMW apps/openmw/mwclass/npc.cpp:80 | `footsteps` plays | plays |
| FootMedLeft | Fx\FOOT\walkl_md.wav | OpenMW apps/openmw/mwclass/npc.cpp:82 | `footsteps` plays | plays |
| FootMedRight | Fx\FOOT\walkr_md.wav | OpenMW apps/openmw/mwclass/npc.cpp:81 | `footsteps` plays | plays |
| FootWaterLeft | Fx\FOOT\swimLEFT.wav | OpenMW apps/openmw/mwclass/npc.cpp:75 | `footsteps` plays | plays |
| FootWaterRight | Fx\FOOT\swimRIGHT.wav | OpenMW apps/openmw/mwclass/npc.cpp:76 | `footsteps` plays | plays |
| frgiant moan | Cr\frgt\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| frgiant roar | Cr\frgt\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| frgiant scream | Cr\frgt\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| frgtLeft | Cr\frgt\frgtLeft.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| frgtRight | Cr\frgt\frgtRight.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| frost area | Fx\magic\frstA.wav | magic effect ASND | `spell-own` partial | plays |
| frost_bolt | Fx\magic\frstT.wav | magic effect BSND | `spell-own` partial | plays |
| frost_cast | Fx\magic\frstC.wav | magic effect CSND | `spell-own` partial | plays |
| frost_hit | Fx\magic\frstH.wav | magic effect HSND | `spell-own` partial | plays |
| ghostgate sound | Fx\envrn\forcefield.wav | script GetSoundPlaying; script PlayLoopSound3DVP; script StopSound | `script-stop-ask` partial; `script-loop` partial | plays |
| goblin large moan | Cr\gblnLRG\gblnLM.wav | creature sound generator Moan x4 | `creature-generators` plays | plays |
| goblin large roar | Cr\gblnLRG\gblnLR.wav | creature sound generator Roar x3 | `creature-generators` plays | plays |
| goblin large scream | Cr\gblnLRG\gblnLS.wav | creature sound generator Scream x4 | `creature-generators` plays | plays |
| goblin moan | Cr\gbln\gblnM.wav | creature sound generator Moan x2 | `creature-generators` plays | plays |
| goblin roar | Cr\gbln\gblnR.wav | creature sound generator Roar x2 | `creature-generators` plays | plays |
| goblin scream | Cr\gbln\gblnS.wav | creature sound generator Scream x2 | `creature-generators` plays | plays |
| gold saint moan | Cr\gldsnt\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| gold saint roar | Cr\gldsnt\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| gold saint scream | Cr\gldsnt\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| gren moan | Cr\gren\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| gren roar | Cr\gren\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| gren scream | Cr\gren\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| greneat | Fx\eating.wav | an animation key meshes/r/xudyrfrykte.kf | `creature-keys` missing | missing |
| guar moan | Cr\guar\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| guar roar | Cr\guar\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| guar scream | Cr\guar\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Hand To Hand Hit | Fx\punch 1.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:527; OpenMW files/data-mw/scripts/omw/combat/local.lua:47 | `fight` plays | plays |
| Hand to Hand Hit 2 | Fx\punch 2.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:527 | `fight` plays | plays |
| Haunted | Fx\envrn\haunted.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Health Damage | Fx\body hit.wav | OpenMW apps/openmw/mwmechanics/character.cpp:2261; OpenMW apps/openmw/mwmechanics/combat.cpp:412; OpenMW apps/openmw/mwworld/worldimp.cpp:2424; OpenMW apps/openmw/mwworld/worldimp.cpp:2458; OpenMW files/data-mw/scripts/omw/combat/local.lua:110 | `fall-damage` plays; `fight` plays; `world-hurt` partial | plays |
| Heart | Fx\heart.wav | script GetSoundPlaying x3; script PlayLoopSound3D; script StopSound x2 | `script-stop-ask` partial; `script-loop` partial | plays |
| heartdead | Fx\heartdead.wav | an animation key meshes/r/xheart_akulakhan.kf | `heart` plays | plays |
| hearthit1 | Fx\hearthit1.wav | an animation key meshes/r/xheart_akulakhan.kf | `heart` plays | plays |
| hearthit2 | Fx\hearthit2.wav | an animation key meshes/r/xheart_akulakhan.kf | `heart` plays | plays |
| hearthit3 | Fx\hearthit3.wav | an animation key meshes/r/xheart_akulakhan.kf | `heart` plays | plays |
| hearthit4 | Fx\hearthit4.wav | an animation key meshes/r/xheart_akulakhan.kf | `heart` plays | plays |
| heartsunder | Fx\heart2.wav | script GetSoundPlaying x3; script PlayLoopSound3D; script StopSound x2 | `script-stop-ask` partial; `script-loop` partial | plays |
| Heavy Armor Hit | Fx\Heavy Armor Hit.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:148; OpenMW files/data-mw/scripts/omw/combat/local.lua:45 | `fight` plays | plays |
| hirc moan | Cr\hirc\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| hirc roar | Cr\hirc\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| hirc scream | Cr\hirc\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| howl1 | Fx\REGN\howl.wav | a region's ambient sound x2 | `regions` partial | plays |
| howl2 | Fx\REGN\howl2.wav | a region's ambient sound x2 | `regions` partial | plays |
| howl3 | Fx\REGN\howl3.wav | a region's ambient sound x2 | `regions` partial | plays |
| howl4 | Fx\REGN\howl4.wav | a region's ambient sound x2 | `regions` partial | plays |
| howl5 | Fx\REGN\howl5.wav | a region's ambient sound x3 | `regions` partial | plays |
| howl6 | Fx\REGN\howl6.wav | a region's ambient sound x2 | `regions` partial | plays |
| howl7 | Fx\REGN\howl7.wav | a region's ambient sound x2 | `regions` partial | plays |
| howl8 | Fx\REGN\howl8.wav | a region's ambient sound x2 | `regions` partial | plays |
| hrkr moan | Cr\hrkr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| hrkr roar | Cr\hrkr\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| hrkr scream | Cr\hrkr\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| hrkRight | Cr\hrkr\hrkRight.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| ice troll moan | Cr\icet\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| ice troll roar | Cr\icet\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ice troll scream | Cr\icet\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| illusion area | Fx\magic\illuA.wav | magic effect ASND (the school's) x12; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:90 | `spell-school` partial | plays |
| illusion bolt | Fx\magic\illuT.wav | magic effect BSND (the school's) x12; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:91 | `spell-school` partial | plays |
| illusion cast | Fx\magic\illuC.wav | magic effect CSND (the school's) x12; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:92 | `spell-school` partial | plays |
| illusion hit | Fx\magic\illuH.wav | magic effect HSND (the school's) x12; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:94 | `spell-school` partial | plays |
| Item Ammo Down | Fx\item\arrow2.wav | OpenMW apps/openmw/mwworld/store.cpp:921; OpenMW apps/openmw/mwworld/store.cpp:922 | `item-up-down` partial | plays |
| Item Ammo Up | Fx\item\arrow.wav | OpenMW apps/openmw/mwworld/store.cpp:921; OpenMW apps/openmw/mwworld/store.cpp:922 | `item-up-down` partial | plays |
| Item Apparatus Down | Fx\item\item.wav | OpenMW apps/openmw/mwclass/apparatus.cpp:76 | `item-up-down` partial | plays |
| Item Apparatus Up | Fx\item\item.wav | OpenMW apps/openmw/mwclass/apparatus.cpp:70 | `item-up-down` partial | plays |
| Item Armor Heavy Down | Fx\item\armrHVY.wav | OpenMW apps/openmw/mwclass/armor.cpp:213 | `item-up-down` partial | plays |
| Item Armor Heavy Up | Fx\item\armrHVY.wav | OpenMW apps/openmw/mwclass/armor.cpp:198 | `item-up-down` partial | plays |
| Item Armor Light Down | Fx\item\armrlite.wav | OpenMW apps/openmw/mwclass/armor.cpp:211 | `item-up-down` partial | plays |
| Item Armor Light Up | Fx\item\armrlite.wav | OpenMW apps/openmw/mwclass/armor.cpp:196 | `item-up-down` partial | plays |
| Item Armor Medium Down | Fx\item\armrmed.wav | OpenMW apps/openmw/mwclass/armor.cpp:212 | `item-up-down` partial | plays |
| Item Armor Medium Up | Fx\item\armrmed.wav | OpenMW apps/openmw/mwclass/armor.cpp:197 | `item-up-down` partial | plays |
| Item Book Down | Fx\item\bookclose.wav | OpenMW apps/openmw/mwclass/book.cpp:86 | `item-up-down` partial | plays |
| Item Book Up | Fx\item\bookopen.wav | OpenMW apps/openmw/mwclass/book.cpp:80; OpenMW apps/openmw/mwgui/bookwindow.cpp:146; OpenMW apps/openmw/mwgui/scrollwindow.cpp:116; OpenMW files/data/scripts/omw/ui.lua:148; OpenMW files/data/scripts/omw/ui.lua:152 | `item-up-down` partial; `book-take` plays | plays |
| Item Clothes Down | Fx\item\clothes.wav | OpenMW apps/openmw/mwclass/clothing.cpp:134 | `item-up-down` partial | plays |
| Item Clothes Up | Fx\item\clothes.wav | OpenMW apps/openmw/mwclass/clothing.cpp:122; script PlaySound | `item-up-down` partial; `script-sound` plays | plays |
| Item Gold Down | Fx\item\money.wav | OpenMW apps/openmw/mwclass/misc.cpp:121 | `item-up-down` partial | plays |
| Item Gold Up | Fx\item\money.wav | OpenMW apps/openmw/mwclass/misc.cpp:111; OpenMW apps/openmw/mwgui/levelupdialog.cpp:390; OpenMW apps/openmw/mwgui/spellbuyingwindow.cpp:197; OpenMW apps/openmw/mwgui/tradewindow.cpp:479 | `item-up-down` partial; `controller` outside; `spell-bought` plays; `barter-trade` plays | plays |
| Item Ingredient Down | Fx\item\item.wav | OpenMW apps/openmw/mwclass/ingredient.cpp:91 | `item-up-down` partial | plays |
| Item Ingredient Up | Fx\item\item.wav | OpenMW apps/openmw/mwclass/ingredient.cpp:85; OpenMW apps/openmw/mwworld/actionharvest.cpp:24 | `item-up-down` partial; `harvest` plays | plays |
| Item Lockpick Down | Fx\item\shrtblad.wav | OpenMW apps/openmw/mwclass/lockpick.cpp:88 | `item-up-down` partial | plays |
| Item Lockpick Up | Fx\item\shrtblad.wav | OpenMW apps/openmw/mwclass/lockpick.cpp:82 | `item-up-down` partial | plays |
| Item Misc Down | Fx\item\item.wav | OpenMW apps/openmw/mwclass/light.cpp:139; OpenMW apps/openmw/mwclass/misc.cpp:122 | `item-up-down` partial | plays |
| Item Misc Up | Fx\item\item.wav | OpenMW apps/openmw/mwclass/light.cpp:133; OpenMW apps/openmw/mwclass/misc.cpp:112 | `item-up-down` partial | plays |
| Item Potion Down | Fx\item\potion.wav | OpenMW apps/openmw/mwclass/potion.cpp:78 | `item-up-down` partial | plays |
| Item Potion Up | Fx\item\potion.wav | OpenMW apps/openmw/mwclass/potion.cpp:72 | `item-up-down` partial | plays |
| Item Probe Down | Fx\item\shrtblad.wav | OpenMW apps/openmw/mwclass/probe.cpp:87 | `item-up-down` partial | plays |
| Item Probe Up | Fx\item\shrtblad.wav | OpenMW apps/openmw/mwclass/probe.cpp:81 | `item-up-down` partial | plays |
| Item Repair Down | Fx\item\shrtblad.wav | OpenMW apps/openmw/mwclass/repair.cpp:77 | `item-up-down` partial | plays |
| Item Repair Up | Fx\item\shrtblad.wav | OpenMW apps/openmw/mwclass/repair.cpp:71; OpenMW apps/openmw/mwgui/repair.cpp:66; OpenMW apps/openmw/mwmechanics/repair.cpp:107 | `item-up-down` partial; `repair-self` plays | plays |
| Item Ring Down | Fx\item\ring.wav | OpenMW apps/openmw/mwclass/clothing.cpp:133 | `item-up-down` partial | plays |
| Item Ring Up | Fx\item\ring.wav | OpenMW apps/openmw/mwclass/clothing.cpp:121 | `item-up-down` partial | plays |
| Item Weapon Blunt Down | Fx\item\axeAWAY.wav | OpenMW apps/openmw/mwworld/store.cpp:902; OpenMW apps/openmw/mwworld/store.cpp:904; OpenMW apps/openmw/mwworld/store.cpp:906; OpenMW apps/openmw/mwworld/store.cpp:910; OpenMW apps/openmw/mwworld/store.cpp:912; OpenMW apps/openmw/mwworld/store.cpp:919 | `item-up-down` partial | plays |
| Item Weapon Blunt Up | Fx\item\axeOUT.wav | OpenMW apps/openmw/mwworld/store.cpp:902; OpenMW apps/openmw/mwworld/store.cpp:904; OpenMW apps/openmw/mwworld/store.cpp:906; OpenMW apps/openmw/mwworld/store.cpp:910; OpenMW apps/openmw/mwworld/store.cpp:912; OpenMW apps/openmw/mwworld/store.cpp:919 | `item-up-down` partial | plays |
| Item Weapon Bow Down | Fx\item\bowAWAY.wav | OpenMW apps/openmw/mwworld/store.cpp:914 | `item-up-down` partial | plays |
| Item Weapon Bow Up | Fx\item\bowOUT.wav | OpenMW apps/openmw/mwworld/store.cpp:914 | `item-up-down` partial | plays |
| Item Weapon Crossbow Down | Fx\item\cbowAWAY.wav | OpenMW apps/openmw/mwworld/store.cpp:916 | `item-up-down` partial | plays |
| Item Weapon Crossbow Up | Fx\item\cbowOUT.wav | OpenMW apps/openmw/mwworld/store.cpp:916 | `item-up-down` partial | plays |
| Item Weapon Longblade Down | Fx\item\longbladAWAY.wav | OpenMW apps/openmw/mwworld/store.cpp:898; OpenMW apps/openmw/mwworld/store.cpp:900 | `item-up-down` partial | plays |
| Item Weapon Longblade Up | Fx\item\longbladOUT.wav | OpenMW apps/openmw/mwworld/store.cpp:898; OpenMW apps/openmw/mwworld/store.cpp:900 | `item-up-down` partial | plays |
| Item Weapon Shortblade Down | Fx\item\shrtbladAWAY.wav | OpenMW apps/openmw/mwworld/store.cpp:896 | `item-up-down` partial | plays |
| Item Weapon Shortblade Up | Fx\item\shrtbladOUT.wav | OpenMW apps/openmw/mwworld/store.cpp:896 | `item-up-down` partial | plays |
| Item Weapon Spear Down | Fx\item\spearAWAY.wav | OpenMW apps/openmw/mwworld/store.cpp:908 | `item-up-down` partial | plays |
| Item Weapon Spear Up | Fx\item\spearOUT.wav | OpenMW apps/openmw/mwworld/store.cpp:908 | `item-up-down` partial | plays |
| kagouti moan | Cr\kgout\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| kagouti roar | Cr\kgout\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| kagouti scream | Cr\kgout\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| kwama forager slither | Cr\kwamf\slither.wav | creature sound generator Land | `creature-generators` plays | plays |
| kwamaF left | Cr\kwamf\slither.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| kwamaF right | Cr\kwamf\slither.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| kwamF moan | Cr\kwamf\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| kwamF roar | Cr\kwamf\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| kwamF scream | Cr\kwamf\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| kwamQ moan | Cr\kwanq\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| kwamQ roar | Cr\kwanq\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| kwamQ scream | Cr\kwanq\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| kwamWK moan | Cr\kwamwk\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| kwamWK roar | Cr\kwamwk\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| kwamWK scream | Cr\kwamwk\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| kwamWR moan | Cr\kwamwr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| kwamWR roar | Cr\kwamwr\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| kwamWR scream | Cr\kwamwr\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Lava Layer | Fx\envrn\lava_flow.wav | script GetSoundPlaying x2; script PlayLoopSound3DVP x2 | `script-stop-ask` partial; `script-loop` partial | plays |
| lich lord moan | Cr\lchlrd\lchlrdM.wav | creature sound generator Moan | `creature-generators` plays | plays |
| lich lord roar | Cr\lchlrd\lchlrdR.wav | creature sound generator Roar | `creature-generators` plays | plays |
| lich lord scream | Cr\lchlrd\lchlrdS.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Light Armor Hit | Fx\Light Armor Hit.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:144; OpenMW files/data-mw/scripts/omw/combat/local.lua:41 | `fight` plays | plays |
| LockedChest | Fx\trans\contnr_lokd.wav | OpenMW apps/openmw/mwclass/container.cpp:206 | `locks-traps` plays | plays |
| LockedDoor | Fx\trans\drlatch_lokd.wav | OpenMW apps/openmw/mwclass/door.cpp:114; script PlaySound x8 | `locks-traps` plays; `script-sound` plays | plays |
| Machinery | Fx\envrn\factory.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| magic sound | Fx\magic\sound.wav | OpenMW apps/openmw/mwmechanics/spelleffects.cpp:1062; OpenMW apps/openmw/mwmechanics/spelleffects.cpp:430 | `sound-effect` missing | missing |
| Medium Armor Hit | Fx\Medium Armor Hit.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:146; OpenMW files/data-mw/scripts/omw/combat/local.lua:43 | `fight` plays | plays |
| Menu Click | Fx\menu click.wav | OpenMW apps/openmw/mwgui/alchemywindow.cpp:561; OpenMW apps/openmw/mwgui/alchemywindow.cpp:620; OpenMW apps/openmw/mwgui/dialogue.cpp:182; OpenMW apps/openmw/mwgui/dialogue.cpp:297; OpenMW apps/openmw/mwgui/dialogue.cpp:303; OpenMW apps/openmw/mwgui/dialogue.cpp:309; 26 more | `controller` outside; `menu-click` partial; `lua-buttons` outside | plays |
| Menu Size | Fx\Maximize.wav | OpenMW apps/openmw/mwgui/windowmanagerimp.cpp:999 | `menu-size` missing | missing |
| miss | Fx\miss.wav | OpenMW files/data-mw/scripts/omw/combat/local.lua:120 | `fight` plays | plays |
| MournDayAmb | Fx\envrn\MournExtAmb.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| MournGates | Fx\envrn\MournGatesOpen.wav | a door's opening sound x3 | `doors` partial | plays |
| MournGatesClose | Fx\envrn\MournGatesClose.wav | a door's closing sound x3 | `doors` partial | plays |
| MournNightAmb | Fx\envrn\MournExtAmbN.wav | script GetSoundPlaying x2; script PlayLoopSound3DVP x2 | `script-stop-ask` partial; `script-loop` partial | plays |
| MournSpray | Fx\envrn\MournFountain.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| MournTempleAmb | Fx\envrn\MournTempleAmb.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| mud bubbles | Fx\envrn\mudbubbles.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| mudcrab moan | Cr\mdcrb\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| mudcrab roar | Cr\mdcrb\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| mudcrab scream | Cr\mdcrb\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| mysticism area | Fx\magic\mystA.wav | a door's closing sound x3; a door's opening sound x3; magic effect ASND x3; magic effect ASND (the school's) x13; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:90 | `doors` partial; `spell-own` partial; `spell-school` partial | plays |
| mysticism bolt | Fx\magic\mystT.wav | magic effect BSND x3; magic effect BSND (the school's) x13; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:91 | `spell-own` partial; `spell-school` partial | plays |
| mysticism cast | Fx\magic\mystC.wav | dialogue result PlaySound x3; magic effect CSND x3; magic effect CSND (the school's) x13; OpenMW apps/openmw/mwgui/travelwindow.cpp:191; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:92; script PlaySound | `dialogue-result` plays; `spell-own` partial; `spell-school` partial; `dialogue-services` missing; `script-sound` plays | partly |
| mysticism hit | Fx\magic\mystH.wav | magic effect HSND x3; magic effect HSND (the school's) x13; OpenMW apps/openmw/mwgui/spellcreationdialog.cpp:663; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:94 | `spell-own` partial; `spell-school` partial; `dialogue-services` missing | partly |
| netchBET moan | Cr\ntchbt\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| netchBET roar | Cr\ntchbt\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| netchBET scream | Cr\ntchbt\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| netchBUL moan | Cr\ntchbl\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| netchBUL roar | Cr\ntchbl\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| netchBUL scream | Cr\ntchbl\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| nix hound moan | Cr\nix\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| nix hound roar | Cr\nix\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| nix hound scream | Cr\nix\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| ogrim moan | Cr\ogrim\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| ogrim roar | Cr\ogrim\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ogrim scream | Cr\ogrim\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| oil bubbly | Fx\envrn\mudbubbles.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Open Lock | Fx\trans\chain_pul2.wav | OpenMW apps/openmw/mwmechanics/security.cpp:67; OpenMW apps/openmw/mwmechanics/spelleffects.cpp:1281; OpenMW apps/openmw/mwmechanics/spelleffects.cpp:1307; OpenMW files/data-mw/scripts/omw/spellcasting/lockable.lua:45; OpenMW files/data-mw/scripts/omw/spellcasting/lockable.lua:59; script PlaySound x2; 1 more | `locks-traps` plays; `script-sound` plays; `script-sound-3d` partial | plays |
| Open Lock Fail | Fx\trans\lever.wav | OpenMW apps/openmw/mwmechanics/security.cpp:57; OpenMW apps/openmw/mwmechanics/spelleffects.cpp:1317; OpenMW files/data-mw/scripts/omw/spellcasting/lockable.lua:64 | `locks-traps` plays | plays |
| potion fail | Fx\item\potionFAIL.wav | OpenMW apps/openmw/mwgui/alchemywindow.cpp:155 | `potion-made` plays | plays |
| potion success | Fx\item\potion.wav | OpenMW apps/openmw/mwgui/alchemywindow.cpp:145 | `potion-made` plays | plays |
| power hummer | Fx\envrn\forcefield.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Power Light | Fx\envrn\power_light.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Power light 50 | Fx\envrn\power_light.wav | a light's sound x8 | `lights` plays | plays |
| Rain | Fx\envrn\rain.wav | Morrowind.ini Weather.Rain Loop Sound ID; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:205; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:304 | `weather-loops` plays; `names` not-a-sound | plays |
| rain heavy | Fx\envrn\rainHVY.wav | Morrowind.ini Weather.Rain Loop Sound ID | `weather-loops` plays | plays |
| rat moan | Cr\rat\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| rat roar | Cr\rat\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| rat scream | Cr\rat\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Repair | Fx\item\repair.wav | OpenMW apps/openmw/mwgui/merchantrepair.cpp:161; OpenMW apps/openmw/mwgui/repair.hpp:26; OpenMW apps/openmw/mwlua/types/servicesoffered.hpp:13; OpenMW apps/openmw/mwlua/types/types.cpp:36; OpenMW apps/openmw/mwlua/uibindings.cpp:57; OpenMW apps/openmw/mwmechanics/repair.cpp:75 | `merchant-repair` plays; `names` not-a-sound; `repair-self` plays | plays |
| repair fail | Fx\item\repairFAIL.wav | OpenMW apps/openmw/mwmechanics/repair.cpp:80 | `repair-self` plays | plays |
| restoration area | Fx\magic\restA.wav | magic effect ASND x7; magic effect ASND (the school's) x28; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:90 | `spell-own` partial; `spell-school` partial | plays |
| restoration bolt | Fx\magic\restT.wav | magic effect BSND x7; magic effect BSND (the school's) x28; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:91 | `spell-own` partial; `spell-school` partial | plays |
| restoration cast | Fx\magic\restC.wav | magic effect CSND x7; magic effect CSND (the school's) x28; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:92 | `spell-own` partial; `spell-school` partial | plays |
| restoration hit | Fx\magic\restH.wav | magic effect HSND x7; magic effect HSND (the school's) x28; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:94; script PlaySound | `spell-own` partial; `spell-school` partial; `script-sound` plays | plays |
| riek moan | Cr\riek\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| riek roar | Cr\riek\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| riek scream | Cr\riek\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| RightM | Fx\FOOT\walkr_md.wav | an animation key meshes/r/xdaedroth.kf | `creature-keys` missing | missing |
| rmnt moan | Cr\rmnt\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| rmnt roar | Cr\rmnt\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| rmnt scream | Cr\rmnt\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| rock and roll | Fx\REGN\rocks4.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| rocks1 | Fx\REGN\rocks1.wav | a door's closing sound; a door's opening sound; a region's ambient sound x3 | `doors` partial; `regions` partial | plays |
| rocks2 | Fx\REGN\rocks2.wav | a door's opening sound; a region's ambient sound x3 | `doors` partial; `regions` partial | plays |
| rocks3 | Fx\REGN\rocks3.wav | a region's ambient sound x3 | `regions` partial | plays |
| rocks4 | Fx\REGN\rocks4.wav | a door's closing sound; a door's opening sound; a region's ambient sound x3 | `doors` partial; `regions` partial | plays |
| rocks5 | Fx\REGN\rocks5.wav | a region's ambient sound x3 | `regions` partial | plays |
| rocks6 | Fx\REGN\rocks6.wav | a region's ambient sound x3 | `regions` partial | plays |
| rocks7 | Fx\REGN\rocks7.wav | a region's ambient sound x3 | `regions` partial | plays |
| rocks8 | Fx\REGN\rocks8.wav | a region's ambient sound x3 | `regions` partial | plays |
| ropebridge | Fx\envrn\bridgebreak.wav | an animation key meshes/i/xin_dagoth_bridge00.kf | `object-movers` plays | plays |
| rumble1 | Fx\REGN\rumble.wav | a region's ambient sound x3 | `regions` partial | plays |
| rumble2 | Fx\REGN\rumble2.wav | a region's ambient sound x3 | `regions` partial | plays |
| rumble3 | Fx\REGN\rumble3.wav | a region's ambient sound x3 | `regions` partial | plays |
| rumble4 | Fx\REGN\rumble4.wav | a region's ambient sound x3 | `regions` partial | plays |
| scamp moan | Cr\scamp\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| scamp roar | Cr\scamp\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| scamp scream | Cr\scamp\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| scrib moan | Cr\scrib\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| scrib roar | Cr\scrib\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| scrib scream | Cr\scrib\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| scribLEFT | Cr\scrib\scribLEFT.wav | creature sound generator LeftFoot x2 | `creature-generators` plays | plays |
| scribRIGHT | Cr\scrib\scribRIGHT.wav | creature sound generator RightFoot x2 | `creature-generators` plays | plays |
| scroll | Fx\item\bookpag2.wav | OpenMW apps/openmw/mwgui/scrollwindow.hpp:26; OpenMW apps/openmw/mwlua/uibindings.cpp:54; OpenMW files/data/scripts/omw/ui.lua:153 | `names` not-a-sound; `books-journal` missing | missing |
| shalk moan | Cr\shalk\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| shalk roar | Cr\shalk\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| shock area | Fx\magic\shokA.wav | magic effect ASND | `spell-own` partial | plays |
| shock bolt | Fx\magic\shokT.wav | magic effect BSND; script PlaySound | `spell-own` partial; `script-sound` plays | plays |
| shock cast | Fx\magic\shokC.wav | magic effect CSND | `spell-own` partial | plays |
| shock hit | Fx\magic\shokH.wav | magic effect HSND | `spell-own` partial | plays |
| Silt_1 | Cr\silt\silt01.wav | an animation key meshes/r/xsiltstrider.kf | `object-idle` plays | plays |
| Silt_2 | Cr\silt\silt02.wav | an animation key meshes/r/xsiltstrider.kf | `object-idle` plays | plays |
| Silt_3 | Cr\silt\silt03.wav | an animation key meshes/r/xsiltstrider.kf | `object-groups` missing | missing |
| SkaalAttackNoise | Fx\SkaalWolfAttack.wav | script PlayLoopSound3D; script StopSound | `script-loop` partial; `script-stop-ask` partial | plays |
| skeleton moan | Cr\skel\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| skeleton roar | Cr\skel\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| skeleton scream | Cr\skel\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| skillraise | Fx\inter\levelUP.wav | OpenMW files/data-mw/scripts/omw/playerskillhandlers.lua:101 | `skill-raise` plays | plays |
| slaughterfish moan | Cr\slfish\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| slaughterfish roar | Cr\slfish\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| slaughterfish scream | Cr\slfish\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| sludgeworm fall | Cr\sludge\sludgeFALL.wav | creature sound generator Land x3 | `creature-generators` plays | plays |
| sludgeworm left | Cr\sludge\sludgeLEFT.wav | creature sound generator LeftFoot x3 | `creature-generators` plays | plays |
| sludgeworm moan | Cr\sludge\slydgeM.wav | creature sound generator Moan x3 | `creature-generators` plays | plays |
| sludgeworm right | Cr\sludge\sludgeRIGHT.wav | creature sound generator RightFoot x3 | `creature-generators` plays | plays |
| sludgeworm roar | Cr\sludge\sludgeR.wav | creature sound generator Roar x3 | `creature-generators` plays | plays |
| sludgeworm scream | Cr\sludge\sludgeS.wav | creature sound generator Scream x3 | `creature-generators` plays | plays |
| SothaAmbient | Fx\envrn\SothaAmbient.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| SothaBladeRoll | Fx\envrn\lava_flow.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| SothaDoorClose | Fx\envrn\SothaDoorClose.wav | an animation key meshes/i/xact_sotha_door.kf; an animation key meshes/i/xact_sotha_mach_door.kf; an animation key meshes/i/xact_sotha_oilbridge.kf; an animation key meshes/i/xact_sotha_pre_door.kf | `object-groups` missing | missing |
| SothaDoorOpen | Fx\envrn\SothaDoorOpen.wav | an animation key meshes/i/xact_sotha_door.kf; an animation key meshes/i/xact_sotha_mach_door.kf; an animation key meshes/i/xact_sotha_oilbridge.kf; an animation key meshes/i/xact_sotha_pre_door.kf | `object-groups` missing | missing |
| SothaFabMachine | Fx\envrn\SothaFabMachine.wav | script PlaySound | `script-sound` plays | plays |
| SothaGear | Fx\envrn\SothaGear.wav | an animation key meshes/i/xact_sotha_oilbridge.kf; script GetSoundPlaying; script PlayLoopSound3DVP | `object-groups` missing; `script-stop-ask` partial; `script-loop` partial | partly |
| SothaGiantBlade | Fx\envrn\SothaGiantBlade.wav | an animation key meshes/i/act_sotha_dicer.nif | `object-groups` missing | missing |
| SothaLab | Fx\envrn\SothaLabAmbient.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| SothaLever | Fx\envrn\SothaLever.wav | an animation key meshes/i/xact_sotha_lever.kf; script PlaySound | `object-groups` missing; `script-sound` plays | partly |
| SothaSpark | Fx\envrn\SothaSparks.wav | a light's sound x2; script GetSoundPlaying; script PlayLoopSound3DVP | `lights` plays; `script-stop-ask` partial; `script-loop` partial | plays |
| SothaSpikes | Fx\envrn\SothaSpikes.wav | an animation key meshes/i/xact_sotha_spikes.kf | `object-idle` plays | plays |
| Sound Test | Fx\Jetsons Doorbell.wav (no file) | script PlaySound; script PlaySound3D; script PlaySound3DVP; script PlaySoundVP | `script-sound` plays; `script-sound-3d` partial; `script-sound-vp` partial | plays |
| Sound Test Loop | Fx\enghum.wav | script GetSoundPlaying; script PlayLoopSound3D; script PlayLoopSound3DVP; script StopSound | `script-stop-ask` partial; `script-loop` partial | plays |
| Spell Failure Alteration | Fx\magic\altrFAIL.wav | OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:93 | `spell-school` partial | plays |
| Spell Failure Conjuration | Fx\magic\conjFAIL.wav | OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:93 | `spell-school` partial | plays |
| Spell Failure Destruction | Fx\magic\destFAIL.wav | OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:93 | `spell-school` partial | plays |
| Spell Failure Illusion | Fx\magic\illuFAIL.wav | OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:93 | `spell-school` partial | plays |
| Spell Failure Mysticism | Fx\magic\mystFAIL.wav | OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:93 | `spell-school` partial | plays |
| Spell Failure Restoration | Fx\magic\restFAIL.wav | OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:93 | `spell-school` partial | plays |
| spiderATTACK1 | Cr\centspd\spidATTACK1.wav | an animation key meshes/r/xg_centurionspider.kf | `creature-keys` missing | missing |
| spiderATTACK2 | Cr\centspd\spidATTACK2.wav | an animation key meshes/r/xg_centurionspider.kf | `creature-keys` missing | missing |
| spiderLEFT | Cr\centspd\spidLEFT.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| spiderRIGHT | Cr\centspd\spidRIGHT.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| Spirit Ambient Voices | Fx\envrn\hauntedWHSPR.wav | script GetSoundPlaying; script PlayLoopSound3DVP; script PlaySound | `script-stop-ask` partial; `script-loop` partial; `script-sound` plays | plays |
| spriggan moan | Cr\sggn\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| spriggan roar | Cr\sggn\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| spriggan scream | Cr\sggn\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| sprigganmagic | Fx\sggnmagic.wav | an animation key meshes/xspriggan_summon.kf | `placed-objects` missing | missing |
| Steam | Fx\envrn\steam.wav | an animation key meshes/i/xact_sotha_steam00.kf; script GetSoundPlaying; script PlayLoopSound3DVP; script PlaySound | `object-groups` missing; `script-stop-ask` partial; `script-loop` partial; `script-sound` plays | partly |
| steamATTACK1 | Cr\centstm\steamATTACK.wav | an animation key meshes/r/xsphere_centurions.kf; an animation key meshes/r/xspherearcher.kf | `creature-keys` missing | missing |
| steamATTACK2 | Cr\centstm\steamATTACK2.wav | an animation key meshes/r/xsphere_centurions.kf; an animation key meshes/r/xspherearcher.kf | `creature-keys` missing | missing |
| steamLEFT | Cr\centstm\steamLEFT.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| steamRIGHT | Cr\centstm\steamRIGHT.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| steamROLL | Cr\centsphr\steamROLL.wav | an animation key meshes/r/xsphere_centurions.kf; an animation key meshes/r/xspherearcher.kf | `creature-keys` missing | missing |
| Stone Door Open 1 | Fx\Stone01.wav | script PlaySound | `script-sound` plays | plays |
| StoneSound | Fx\BMstone.wav | script PlaySound x6 | `script-sound` plays | plays |
| Swallow | Fx\item\swallow.wav | a door's opening sound; OpenMW apps/openmw/mwclass/ingredient.cpp:78 | `doors` partial; `drink-eat` plays | plays |
| Swim Left | Fx\FOOT\swimLEFT.wav | OpenMW apps/openmw/mwclass/npc.cpp:73; creature sound generator SwimLeft | `footsteps` plays; `creature-generators` plays | plays |
| Swim Right | Fx\FOOT\swimRIGHT.wav | OpenMW apps/openmw/mwclass/npc.cpp:74; creature sound generator SwimRight | `footsteps` plays; `creature-generators` plays | plays |
| SwishL | Fx\swoosh 3.wav | an animation key meshes/r/xatronach_fire.kf; an animation key meshes/r/xatronach_frost.kf; an animation key meshes/r/xatronach_storm.kf; an animation key meshes/r/xclannfear_daddy.kf; an animation key meshes/r/xdagothr.kf; an animation key meshes/r/xduskyalit.kf; 11 more | `creature-keys` missing | missing |
| SwishM | Fx\swoosh 1.wav | an animation key meshes/r/xancestorghost.kf; an animation key meshes/r/xashghoul.kf; an animation key meshes/r/xashslave.kf; an animation key meshes/r/xashvampire.kf; an animation key meshes/r/xashzombie.kf; an animation key meshes/r/xbonelord.kf; 18 more | `creature-keys` missing | missing |
| SwishS | Fx\swoosh 2.wav | an animation key meshes/r/xkwama forager.kf; an animation key meshes/r/xminescrib.kf; an animation key meshes/r/xpackrat.kf; an animation key meshes/r/xrust rat.kf; an animation key meshes/r/xshalk.kf | `creature-keys` missing | missing |
| Thunder0 | Fx\envrn\thndr_cls3.wav | Morrowind.ini Weather.Thunder Sound ID N; script PlaySound | `thunder` plays; `script-sound` plays | plays |
| Thunder1 | Fx\_Thunder0.wav | Morrowind.ini Weather.Thunder Sound ID N; script PlaySound x6 | `thunder` plays; `script-sound` plays | plays |
| Thunder2 | Fx\_Thunder1.wav | Morrowind.ini Weather.Thunder Sound ID N; script PlaySound x10 | `thunder` plays; `script-sound` plays | plays |
| Thunder3 | Fx\envrn\thndr_far2.wav | Morrowind.ini Weather.Thunder Sound ID N | `thunder` plays | plays |
| ThunderClap | Fx\_Thunder1.wav | script PlaySound x2 | `script-sound` plays | plays |
| Torch Out | Fx\envrn\trch_out.wav | OpenMW apps/openmw/mwmechanics/actors.cpp:1145; script PlaySound3D | `torch-out` plays; `script-sound-3d` partial | plays |
| Underwater | Fx\envrn\undrwatr.wav | OpenMW apps/openmw/mwsound/soundmanagerimp.cpp:1209 | `underwater` plays | plays |
| Water Layer | Fx\envrn\watr_wave.wav | Morrowind.ini Water.NearWaterIndoorID; Morrowind.ini Water.NearWaterOutdoorID | `near-water` partial | plays |
| waterfall small | Fx\envrn\watrfallSML.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Weapon Swish | Fx\swoosh 1.wav | OpenMW apps/openmw/mwmechanics/character.cpp:3070 | `fight` plays | plays |
| were moan | Cr\were\moan.wav | creature sound generator Moan x2 | `creature-generators` plays | plays |
| were roar | Cr\were\roar.wav | creature sound generator Roar x2 | `creature-generators` plays | plays |
| were scream | Cr\were\scrm.wav | creature sound generator Scream x2 | `creature-generators` plays | plays |
| werehowl | Fx\werehowl.wav | an animation key meshes/xwere_morph.kf; an animation key meshes/xwere_morph01.kf | `placed-objects` missing | missing |
| wind calm1 | Fx\REGN\wndCALM.wav | a region's ambient sound x8 | `regions` partial | plays |
| wind calm2 | Fx\REGN\wndCALM2.wav | a region's ambient sound x8 | `regions` partial | plays |
| wind calm3 | Fx\REGN\wndCALM3.wav | a region's ambient sound x8 | `regions` partial | plays |
| wind calm4 | Fx\REGN\wndCALM4.wav | a region's ambient sound x9 | `regions` partial | plays |
| wind calm5 | Fx\REGN\wndCALM5.wav | a region's ambient sound x8 | `regions` partial | plays |
| wind des1 | Fx\REGN\wndDES.wav | a region's ambient sound x4 | `regions` partial | plays |
| wind des2 | Fx\REGN\wndDES2.wav | a region's ambient sound x4 | `regions` partial | plays |
| wind des3 | Fx\REGN\wndDES3.wav | a region's ambient sound x4 | `regions` partial | plays |
| wind des4 | Fx\REGN\wndDES4.wav | a region's ambient sound x4 | `regions` partial | plays |
| wind low1 | Fx\REGN\wndLOW.wav | a region's ambient sound x2 | `regions` partial | plays |
| wind low2 | Fx\REGN\wndLOW2.wav | a region's ambient sound x2 | `regions` partial | plays |
| wind low3 | Fx\REGN\wndLOW3.wav | a region's ambient sound x2 | `regions` partial | plays |
| wind trees1 | Fx\REGN\wndTREE.wav | a region's ambient sound x7 | `regions` partial | plays |
| wind trees2 | Fx\REGN\wndTREE2.wav | a region's ambient sound x5 | `regions` partial | plays |
| wind trees3 | Fx\REGN\wndTREE3.wav | a region's ambient sound x5 | `regions` partial | plays |
| wind trees4 | Fx\REGN\wndTREE4.wav | a region's ambient sound x9 | `regions` partial | plays |
| wind trees5 | Fx\REGN\wndTREE5.wav | a region's ambient sound x6 | `regions` partial | plays |
| wind trees6 | Fx\REGN\wndTREE6.wav | a region's ambient sound x6 | `regions` partial | plays |
| wind trees7 | Fx\REGN\wndTREES7.wav | a region's ambient sound x6 | `regions` partial | plays |
| WindBag | Fx\BMWind.wav | script PlaySound | `script-sound` plays | plays |
| winged twil moan | Cr\wngtwl\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| winged twil roar | Cr\wngtwl\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| winged twil scream | Cr\wngtwl\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| wolf moan | Cr\wolf\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| wolf roar | Cr\wolf\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| wolf scream | Cr\wolf\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| WolfActivator1 | Cr\were\wolf pissed 10.wav | OpenMW apps/openmw/mwclass/activator.hpp:41 | `werewolf-refusals` missing | missing |
| WolfContainer1 | Cr\were\wolf pissed 03.wav | OpenMW apps/openmw/mwclass/container.hpp:55 | `werewolf-refusals` missing | missing |
| WolfContainer2 | Cr\were\wolf pissed 12.wav | OpenMW apps/openmw/mwclass/container.hpp:55 | `werewolf-refusals` missing | missing |
| WolfCreature1 | Cr\were\wolf pissed 02.wav | OpenMW apps/openmw/mwclass/creature.hpp:73 | `werewolf-refusals` missing | missing |
| WolfCreature2 | Cr\were\wolf pissed 10.wav | OpenMW apps/openmw/mwclass/creature.hpp:73 | `werewolf-refusals` missing | missing |
| WolfCreature3 | Cr\were\wolf pissed 07.wav | OpenMW apps/openmw/mwclass/creature.hpp:73 | `werewolf-refusals` missing | missing |
| WolfEquip1 | Cr\were\wolf growl 14.wav | OpenMW apps/openmw/mwmechanics/character.cpp:1486 | `werewolf` plays | plays |
| WolfEquip2 | Cr\were\wolf growl 01.wav | OpenMW apps/openmw/mwmechanics/character.cpp:1486 | `werewolf` plays | plays |
| WolfEquip3 | Cr\were\wolf growl 09.wav | OpenMW apps/openmw/mwmechanics/character.cpp:1486 | `werewolf` plays | plays |
| WolfEquip4 | Cr\were\wolf growl 12.wav | OpenMW apps/openmw/mwmechanics/character.cpp:1486 | `werewolf` plays | plays |
| WolfEquip5 | Cr\were\wolf growl 03.wav | OpenMW apps/openmw/mwmechanics/character.cpp:1486 | `werewolf` plays | plays |
| WolfHit1 | Cr\were\wolf hit 01.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:520 | `werewolf` plays | plays |
| WolfHit2 | Cr\were\wolf hit 02.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:520 | `werewolf` plays | plays |
| WolfHit3 | Cr\were\wolf hit 03.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:520 | `werewolf` plays | plays |
| wolfhowl | Fx\wolfhowl.wav | an animation key meshes/r/xhircinewolf.kf; an animation key meshes/r/xiceminion.kf; an animation key meshes/r/xiceminion2.kf; an animation key meshes/r/xwolf_black.kf; an animation key meshes/r/xwolf_red.kf; an animation key meshes/r/xwolf_white.kf | `creature-keys` missing | missing |
| WolfItem1 | Cr\were\wolf pissed 02.wav | OpenMW apps/openmw/mwclass/apparatus.hpp:28; OpenMW apps/openmw/mwclass/armor.hpp:28; OpenMW apps/openmw/mwclass/book.hpp:26; OpenMW apps/openmw/mwclass/clothing.hpp:26; OpenMW apps/openmw/mwclass/ingredient.hpp:26; OpenMW apps/openmw/mwclass/light.hpp:41; 6 more | `werewolf-refusals` missing | missing |
| WolfItem2 | Cr\were\wolf pissed 03.wav | OpenMW apps/openmw/mwclass/apparatus.hpp:28; OpenMW apps/openmw/mwclass/armor.hpp:28; OpenMW apps/openmw/mwclass/book.hpp:26; OpenMW apps/openmw/mwclass/clothing.hpp:26; OpenMW apps/openmw/mwclass/ingredient.hpp:26; OpenMW apps/openmw/mwclass/light.hpp:41; 6 more | `werewolf-refusals` missing | missing |
| WolfItem3 | Cr\were\wolf pissed 07.wav | OpenMW apps/openmw/mwclass/apparatus.hpp:28; OpenMW apps/openmw/mwclass/armor.hpp:28; OpenMW apps/openmw/mwclass/book.hpp:26; OpenMW apps/openmw/mwclass/clothing.hpp:26; OpenMW apps/openmw/mwclass/ingredient.hpp:26; OpenMW apps/openmw/mwclass/light.hpp:41; 6 more | `werewolf-refusals` missing | missing |
| WolfNPC1 | Cr\were\wolf howl 01.wav | OpenMW apps/openmw/mwclass/npc.hpp:93 | `werewolf-refusals` missing | missing |
| WolfNPC2 | Cr\were\wolf howl 01.wav | OpenMW apps/openmw/mwclass/npc.hpp:93 | `werewolf-refusals` missing | missing |
| WolfNPC3 | Cr\were\wolf howl 01.wav | OpenMW apps/openmw/mwclass/npc.hpp:93 | `werewolf-refusals` missing | missing |
| WolfRun | Cr\were\wolf pant.wav | OpenMW apps/openmw/mwmechanics/character.cpp:62 | `werewolf` plays | plays |
| wolfskel moan | Cr\wosk\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| wolfskel roar | Cr\wosk\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| wolfskel scream | Cr\wosk\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| wolfskhowl | Fx\wolfskhowl.wav | an animation key meshes/r/xundeadwolf_2.kf | `creature-keys` missing | missing |
| WolfSwing | Cr\were\wolf attack 03.wav | OpenMW apps/openmw/mwmechanics/character.cpp:3080 | `werewolf` plays | plays |
| WolfSwing1 | Cr\were\wolf attack 01.wav | OpenMW apps/openmw/mwmechanics/character.cpp:3080 | `werewolf` plays | plays |
| WolfSwing2 | Cr\were\wolf attack 02.wav | OpenMW apps/openmw/mwmechanics/character.cpp:3080 | `werewolf` plays | plays |
| WolfSwing3 | Cr\were\wolf attack 03.wav | OpenMW apps/openmw/mwmechanics/character.cpp:3080 | `werewolf` plays | plays |
| Wooden Door Close 1 | Fx\trans\drcreak_opn.wav | a door's closing sound x3 | `doors` partial | plays |
| Wooden Door Open 1 | Fx\trans\drcreak_cls.wav | a door's opening sound x3 | `doors` partial | plays |

Unused (47): Alma_att1, Alma_att2, Alma_hit2, bearsniff, blackoutin, BM Wind, boarsniff, boat docked, bonewalkerWAR moan, bonewalkerWAR roar, bonewalkerWAR scream, cent proj scream, cent proj shoot, chest close, chest open, Creeky Wood, CrowdBoo, drowning damage, FabBossHit, Flag, forcefield, Gate Large Locked, hrkLeft, hrkrbellow, Item Bodypart Down, Item Bodypart Up, LeftL, LeftM, LeftS, Pack, RightL, RightS, SatchelBlast, shalk scream, Sixth_Bell, SothaBlade, sound_boat_creak, spellmake fail, spellmake success, spriggan resurrect, swamp 1, swamp 2, swamp 3, volcano rumble, weregrowl, weresniff, Wind Light.

<!-- sound records end -->
