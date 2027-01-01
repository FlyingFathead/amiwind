# AmiWind v0.0.79-dev3 (in development)

_Last updated with AmiWind v0.0.79-dev3 (1 January 2027)._

Development snapshot, 1 January 2027, in development. Running on CHIM Engine v0.2.2. Snapshot before it:
[v0.0.79-dev2](RELEASE-v0.0.79-dev2.md). Previous release: [v0.0.78: Vivec Arena Is Open](RELEASE-v0.0.78.md).

The third development snapshot of v0.0.79, "Slim Fit", made after the first evenings on a real THEA1200. Loading asks the
disk for far less, sound at low picture rates repeats much less, and a fault that could end the game in a tomb is repaired.
Dead creatures lie as whole bodies, the mist of tombs is a haze instead of white dots, and the Vivec Arena Duel has its own
pages in the Extras menu. It does not draw faster than v0.0.79-dev2; that work follows.

- **No more end of the game near a dead skeleton.** A head drawn partly below the picture could overwrite the store of drawn
  surfaces.
- **Loading asks the disk for less.** Five loads in a row took 30,858 disk commands instead of 170,322.
- **Dead creatures lie whole.** Some kinds were pressed flat.
- **Sound at low picture rates.** The game prepares as much sound as its long pictures need.
- **Clicks, blows and doors** join the prepared sound soon after they start, however far ahead the music is prepared.
- **The Vivec Arena Duel** is a submenu of its own under Extras.
- **Goodbye lights up** under the pointer in a conversation.

Its emulator presets, `AmiWind-v0.0.79-dev3-FS-UAE.fs-uae` and `AmiWind-v0.0.79-dev3-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.79-dev2

### Repaired

- **The store of drawn surfaces stays whole.** An actor's stiff parts, such as a head, were drawn without clipping when their
  middle was inside the picture. A point below the last row then wrote outside it. Each point is checked now, and a test
  draws people and things in random views to hold it
  ([SURFACE-CACHE-CHAIN-BROKEN-79](../../bugs/SURFACE-CACHE-CHAIN-BROKEN-79.md)).
- **Dead creatures.** A creature that borrows a fall from the people's animations was pressed onto the sides of its own box.
  The builder now refuses a creature model that the game could not draw whole in one of these poses, or that it cannot read
  ([DEAD-CREATURES-PRESSED-FLAT-79](../../bugs/DEAD-CREATURES-PRESSED-FLAT-79.md)).
- **The mist** in tombs and caves was a screen of white dots. It is a faint haze in the room's own light now
  ([MIST-STATIC-WHITE-SCREEN-79](../../bugs/MIST-STATIC-WHITE-SCREEN-79.md)).
- **Goodbye** shows that the pointer is on it, as the topics do
  ([DIALOGUE-HOVER-COLOURS-MISSING-73](../../bugs/DIALOGUE-HOVER-COLOURS-MISSING-73.md)).

### On slow machines

- **Fewer disk commands.** Folders with thousands of files are divided into smaller ones, a file asked for again is handed
  on, and every partition has at least 160 buffers
  ([FILE-LOOKUPS-FEWER-SHORTER-79](../../ROADMAP.md)). How much time it saves on a real drive is not measured yet.
- **Sound.** When a picture took longer than the prepared sound lasted, old sound was played again. The game remembers its long
  pictures and prepares that much more
  ([SOUND-BREAKS-UP-LOW-FPS-79](../../bugs/SOUND-BREAKS-UP-LOW-FPS-79.md)).
- **Effects join the prepared sound** soon after they start. This takes 32 KiB of Fast RAM; `dbg prompteffects off` brings the
  old way back.
- **Typing a name.** Every key pressed during a long picture counts
  ([NAME-ENTRY-KEYS-SLOW-LOW-FPS-79](../../bugs/NAME-ENTRY-KEYS-SLOW-LOW-FPS-79.md)).
- **Start options** can be given on the start line, such as the size of the surface store
  ([ENGINE-ARGS-32](../../bugs/ENGINE-ARGS-32.md)).

### The Vivec Arena Duel

- **Its own submenu** under Extras, with the duel's pages for the null modem link.

### The automated playthrough and the debug tools

- **Fighters find their way to another floor** over the room's own path grid, such as an archer waiting above the player
  ([ARCHER-WAITS-UNDER-PLAYER-79](../../bugs/ARCHER-WAITS-UNDER-PLAYER-79.md)).
- **A fighter with bare hands and a shield** no longer waits for a block that cannot come, and someone who stands behind the
  enemy no longer holds the blow
  ([FIGHT-WAITS-BLOCK-WITH-FISTS-79](../../bugs/FIGHT-WAITS-BLOCK-WITH-FISTS-79.md),
  [FIGHT-SPARES-BYSTANDER-BEHIND-FOE-79](../../bugs/FIGHT-SPARES-BYSTANDER-BEHIND-FOE-79.md)).
- **A walk that is stuck** can go on over the nearest recorded road: `dbg goto roads stuck on`, off at the start.
- **`dbg interact`** uses at once what the use key would already reach
  ([DBG-INTERACT-SEARCHES-BEFORE-USE-79](../../bugs/DBG-INTERACT-SEARCHES-BEFORE-USE-79.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklist of [v0.0.79-dev2](RELEASE-v0.0.79-dev2.md) stands. Also:

- **Andrano Ancestral Tomb, the last room:** fight the skeletons, stand over the dead ones and look down and up.
- **A conversation:** Goodbye lights up under the pointer and only there.
- **Music and clicks on a slow machine,** without `_snd_mixahead` set by hand: no repeated sound, no late clicks.
- **A new game on a slow machine:** the name is typed as it is pressed.
- **Extras, Vivec Arena Duel:** every page opens and closes with the mouse and with the keys.

## Not tested in this build

- **The Vivec Arena Duel over a real null modem cable** and between two machines, and its page that waits for the other player.
- **The prompt effects by ear.** They were measured in recordings.
- **Loading times on real hardware,** the THEA1200 among it. This version has not been started on one.

## Known in this build

The Known list of [v0.0.79-dev2](RELEASE-v0.0.79-dev2.md) stands. Above all:

- **The character and creature models are still unsettled.** They are the models of v0.0.78, unchanged. The model shape
  check only warns about them, and they ship as an exception to it until they are repaired
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- **A pose with a speaking mouth** is not covered by the repair of the pressed poses and can still be pressed.
- **Roads painted on the ground** still have steps at their edges
  ([CHIM-TERRAIN-TEXTURE-BLOCKY-43](../../bugs/CHIM-TERRAIN-TEXTURE-BLOCKY-43.md)).
