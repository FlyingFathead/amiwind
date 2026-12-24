# Streamed music and speech

_Last updated with AmiWind v0.0.76-dev2 (23 December 2026)._

<!-- contents start -->
## Contents

- [The sound log (v0.0.76)](#the-sound-log-v0076)
- [Tomb ambience and the death music (v0.0.61)](#tomb-ambience-and-the-death-music-v0061)
- [Sound events and the coverage line: 2 November 2026](#sound-events-and-the-coverage-line-2-november-2026)
- [The mixer's limits: 31 October 2026](#the-mixers-limits-31-october-2026)
- [Every NPC's voice lines: 23 October 2026](#every-npcs-voice-lines-23-october-2026)
- [Sounds the game's scripts start: 23 October 2026](#sounds-the-games-scripts-start-23-october-2026)
- [Music on and off, and the packet fix: 11 October 2026](#music-on-and-off-and-the-packet-fix-11-october-2026)
- [Music reads never stop the game: 10 October 2026](#music-reads-never-stop-the-game-10-october-2026)
- [Host CPU load: 9 October 2026](#host-cpu-load-9-october-2026)
- [Start-up and opening music: 7 October 2026](#start-up-and-opening-music-7-october-2026)
- [Loading-audio candidate evidence: 6 October 2026](#loading-audio-candidate-evidence-6-october-2026)
- [RC1 playtester updates and next mix default: 6 October 2026](#rc1-playtester-updates-and-next-mix-default-6-october-2026)
- [Current AGA candidate: music-only read-ahead, 4 October 2026](#current-aga-candidate-music-only-read-ahead-4-october-2026)
- [Earlier audio design and implementation records](#earlier-audio-design-and-implementation-records)
- [Opening / terrain walk implementation (v0.0.1–v0.0.3)](#opening--terrain-walk-implementation-v001v003)
- [Complete soundtrack streaming (v0.0.4)](#complete-soundtrack-streaming-v004)
- [Async refill scheduler (v0.0.5)](#async-refill-scheduler-v005)
- [Playlist policy (v0.0.6)](#playlist-policy-v006)
- [Authored door sounds (dev5)](#authored-door-sounds-dev5)
- [5 October: long-stall playback clock recovery, next development source](#5-october-long-stall-playback-clock-recovery-next-development-source)
- [6 October: sub-second music pause on Enter (investigation open)](#6-october-sub-second-music-pause-on-enter-investigation-open)
- [RC1 Audio options candidate](#rc1-audio-options-candidate)

<!-- contents end -->

## The sound log (v0.0.76)

`dbg soundlog on [TEXT]` writes one console line for every sound the game starts from then on, so a test can wait
for a sound by its line and a log tells which sounds played without listening to a clip; `dbg soundlog off` ends
it and `dbg soundlog` alone gives the status (on or off, the filter, the sounds logged and left out, the last line).
It is off by default and not saved. TEXT keeps only the files whose name holds it, in either case
(`dbg soundlog on alchemy`). Each line:

    Sound log: NAME, SOURCE, at X Y Z, D from the listener (within its reach R: heard), volume V%, attenuation A

- NAME is the sound's file as the sound system names it.
- SOURCE is `local (the interface or the player's own, no place)` for a sound played at the listener's own place
  (the interface's sounds; such a line has only its volume after it), `the player (entity N)`, `the world (entity
  0)`, `entity N (NAME)` for any other entity that started it, or `a fixed loop` for an ambient sound a map places.
- The place is in the engine's units of the map in play, rounded; the reach is where the original's falloff reaches
  silence (1000 divided by the attenuation; an attenuation of 0 is heard everywhere), and the line says whether the
  listener is within it. The volume is the start's own, before the falloff.

Every start is logged, before the mixer decides whether it is audible or has a free channel. The area sounds' loops
are mixed apart (`dbg areasounds status` lists them) and the music is streamed; neither is a start of the sound
system, so neither is in this log. Its cost: off, one pointer test at each sound's start; on, one console line per
sound ([DEBUG_COST.md](performance/DEBUG_COST.md)). A script waits for a sound with `waitfor line "Sound log:
NAME"` after `dbg soundlog on` (tests/macros/mechanics/tooling/soundlog_sound_event.awdbg).

## Tomb ambience and the death music (v0.0.61)

- Inside ancestral tombs the tomb ambience plays instead of the exploration music, and battle music still starts when
  an enemy attacks (after the fight the ambience alone returns). This is a deliberate difference from the original,
  which keeps the exploration music on (`TOMB-MUSIC-OVER-AMBIENT-60`; [COMBAT.md](COMBAT.md), "Battle music").
- The death music plays only when the player dies, never as exploration or battle music and never when an area
  changes: the player's health was read before it was restored on arrival, which started the track on some crossings
  (`MUSIC-DEATH-TRACK-RANDOM-60`).
- The spell sounds of a cast (the school's cast, bolt, hit, area and failure sounds) play with the look of the spell
  when `dbg magicfx` is on ([MAGIC_EFFECTS.md](MAGIC_EFFECTS.md)). The tomb ambience with battle music on a ghost
  attack and the absence of the death music on area crossings were still listed as not yet seen in game in the
  [v0.0.61-dev2 notes](releases/notes/RELEASE-v0.0.61-dev2.md).

## Sound events and the coverage line: 2 November 2026

Every voice and sound moment of the game has one named engine hook that plays the sound the voice table maps for it
(34 events: the Voice topics, your pain line, the melee, ranged and spell sounds, knockdown and death, the creature
moments). `dbg sound MOMENT [N]` plays one on the actor you aim at; the list and what each plays are in
[COMBAT.md](COMBAT.md) "Sound events", the state of each moment on [VOICE_FEATURES.md](VOICE_FEATURES.md). The voice
table gained the critical strike and each magic school's cast, hit and failure as named sounds, and the Alarm topic.

Every build's report carries the voice coverage line: NPCs with a voice and creatures with a sound out of all, then
each character, creature moment, named sound and sound record without a sound, by name (sound records are judged
when the build has its media catalogue).

## The mixer's limits: 31 October 2026

Measured in the v0.0.57 release image while planning complete voice and sound coverage for v0.0.58.

- **What the image holds.** 2,673 NPCs in the voice table (every base-game NPC but two, whose record ids carry
  accented letters: NPC-VOICE-NONASCII-IDS-48), 7,247 voice entries over 4,490 sounds, for the moments hello,
  greeting, idle, intruder, thief, hit, attack, flee and alarm. All 396 creatures have sounds: 1,321 moments their
  own, 1,760 borrowed under the shared fallback, none silent. 599 of the 601 sound records are mapped.
- **The format is already the cheapest.** All 7,347 sound files on the boot disk, voices included, are mono,
  11,025 Hz, 8-bit; only the music is stereo.
- **The hardware.** Paula's four channels: the music keeps two, speech and effects share the other two through the
  engine's software mixer (Quake's).
- **At one moment** the mixer plays up to 8 sounds from characters and things (MAX_DYNAMIC_CHANNELS) beside 4
  ambient loops and the placed sounds, 128 channels in all. One blow in a fight can be three sounds (the swing, the
  armour struck, health damage); when all 8 are busy the oldest or farthest is replaced, so a sound is cut short and
  nothing else happens. Counted on the code (v0.0.58): a blow plays at most four (Weapon Swish, the armour piece
  struck, Health Damage, critical damage), all on the player's side; until v0.0.58 each of them was started as a
  "local" sound, which in Quake replaces every other sound of the player, so only the last one of a blow was heard
  (AUDIO-LOCAL-SOUND-CUTS-58). Now they play side by side (`S_LocalSoundBeside`): each takes a free channel of the
  8, and when none is free the one nearest its end is dropped first; the player's sounds are never dropped for
  another character's.
- **Slot reuse (v0.0.58, in source).** When the 512 names are all taken, the oldest name whose cached data has been
  freed, that no channel is playing, that no level precache names and that no long-lived holder keeps (the
  temporary-entity sounds, the spell effects) is given to the new sound. Nothing more stays in memory; the console
  says "Sound table full" only when no slot is free at all.
- **The name table is the real limit.** The mixer keeps one entry per different sound played, 512 at most, each a
  64-byte copy of its path plus a 4-byte pointer to its cached data (34,816 bytes), and never empties it during a
  session. Once 512 different sounds have played, every new one is refused and stays silent
  (AUDIO-SFX-NAME-TABLE-FULL-58). The more sounds are mapped, the sooner a long session reaches it.
- **The planned fix (v0.0.58, AUDIO-SFX-TABLE-58).** The builder already knows every sound in the image (its sound
  catalogue). The mixer keys sounds by catalogue number instead of by name: the names stay on disk, each sound
  needs only its 4-byte data pointer, so one slot for every sound in the game takes about 29 KB, less than today's
  table, and it cannot fill. A sound named at run time that is not in the catalogue goes to a small overflow table
  whose slots are reused when their data has been freed.

## Every NPC's voice lines: 23 October 2026

[NPC-GREETINGS-LIBRARY-MUTE-48](bugs/NPC-GREETINGS-LIBRARY-MUTE-48.md): the NPCs of the actor library (the outdoor
region actors) had no greeting at all, and town residents said only the few bark lines their model's layout named.
The image now carries the [NPC voice table](NPC_VOICE_TABLE.md) (`id1/npc-voices.lut`, 757 KB): every NPC record's
Hello, Idle, Intruder, Thief, Hit, Attack and Flee lines and its conversation greeting, chosen by the original's
rules, with the conditions that change in play kept as small condition records the engine tests when the line is
said.

- **No voice is converted twice:** the table names the media stage's converted files (`sound/pool/a<16 hex>.wav`).
  It needs 4,224 of them (108.4 MB); a full build's payload already has 4,223 (the one missing has no source in the
  game data). The image grows by the table only.
- **Greetings:** an NPC placed without its own hello says the table's when the player comes near; a town resident
  keeps its own. A talk with an NPC that has no conversation greeting of its own opens with the table's.
- **Barks:** Idle, Hit, Attack and Flee come from the table for every NPC, town residents too. Intruder and Thief
  have no event in the engine yet.
- A line whose voice file the build lacks (a MiniWind build keeps only the voices its actors can say) is shown and
  stays quiet. `aw_npc_voice_lut 0` brings back the previous method (each model's own bark lines).
## Sounds the game's scripts start: 23 October 2026

The game's own scripts start most of its incidental audio: ambient loops at sound markers (cave wind, water spouts,
creaking boats), activator sounds, NPC lines and music cues. From v0.0.48 the builder compiles every script
(stage `mwscript`) and maps each sound, voice and music file a script names to the converted file the media stage
already made, by index: nothing is converted or stored a second time. Of the 82 sounds the scripts name, 81 map;
of 132 voice files, 131; the one music file a script names is not in the soundtrack (a developer's test door). The
engine plays them through Quake's mixer, loops included, with each sound record's own volume and hearing distance.
EXPERIMENTAL and off by default (`dbg mwscript on`) until the in-game check. Design, the unmapped names and their
reasons, and the costs: [MWSCRIPT_BYTECODE.md](MWSCRIPT_BYTECODE.md#sounds-voices-and-music-by-index).

## Music on and off, and the packet fix: 11 October 2026

- **`dbg music on|off`** (also `true`/`false`, `1`/`0`; no argument shows the switch and the stream status): the
  background music switch, default on, not saved. Off closes the stream at once; a read still on its way is left to
  finish into its own buffer and packet and is closed when its reply comes; nothing is opened or read until the music
  is on again, which starts the title or the current group. The console variable is `aw_music`
  ([ENGINE-MUSIC-NO-OFF-SWITCH-36](bugs/ENGINE-MUSIC-NO-OFF-SWITCH-36.md); a switch in the audio settings menu comes
  later, see the roadmap).
- [CHIM-DEV3-MAPLOAD-CRASH-36](bugs/CHIM-DEV3-MAPLOAD-CRASH-36.md): the asynchronous reader below used the pointer
  `AllocDosObject(DOS_STDPKT)` returns as a StandardPacket, but it is the DosPacket part. Every music read wrote its
  packet 20 bytes off and sent a broken message to the file system. On the v0.0.36-dev3 image the emulator died a few
  seconds after a map load. Fixed: the reader sends the DosPacket it was given; everything else below is unchanged.

## Music reads never stop the game: 10 October 2026

[HANG-IDLE-DUSK-35](bugs/HANG-IDLE-DUSK-35.md): a soak run caught the game waiting forever in one music read
whose reply never came, with the audio hardware repeating its last buffer. The music stream now reads
asynchronously (`engine/aga/src/aw_aread.c`):

- each read is one `ACTION_READ` packet sent with `SendPkt()` to the file's handler, with the reader's own reply
  port, and collected with `GetMsg()` on a later frame; nothing waits for a reply (the packet-level pattern of
  asyncio.library; the opening demo's v0.0.5 scheduler below used the same packets but waited at track changes);
- one whole 16 KiB block (8,192 stereo frames) is read per request, up from 4 KiB slices; the four-block queue
  (64 KiB, about 3 seconds) is unchanged;
- the mixer no longer fills an empty block synchronously; it takes replies already there and otherwise plays
  silence for that span;
- a read without a reply for 2 seconds is logged once (`read-stalled` in the music event log, one console line per
  session); a late reply resumes the stream; after 6 seconds the stream is abandoned and the next track opened;
  an abandoned reader closes its file only when its reply arrives; with every reader waiting the music is off
  until they return;
- `aw_music_status` prints the stall, recovery, abandon and silent-span counts; `music-profile.txt` records them
  (`read_stalls`, `read_recoveries`, `read_abandons`, `silent_spans`).

Opening the track file is still a normal DOS call (once per track). The other file calls the game makes during
play are listed in [ENGINE-SYNC-IO-MAIN-LOOP-36](bugs/ENGINE-SYNC-IO-MAIN-LOOP-36.md).

## Host CPU load: 9 October 2026

[AUDIO-HOST-LOAD-33](bugs/AUDIO-HOST-LOAD-33.md): CHIM Preview 1 crackled and snapped throughout
play on a PC whose CPU was saturated by build jobs, and was clean on an idle second PC. The emulator
cannot feed the host sound system in time when every host thread is busy; the game's mixer is not
involved. Audio is judged only on an unloaded machine (like emulator timings), and playtest reports
note the host load. In-game loading crackle stays under [AUDIO-LOAD-29](BUGS.md#music-and-sound-audio).

## Start-up and opening music: 7 October 2026

Music start points were moved away from disk-heavy moments, and two
regressions from that move were found by the maintainer in v0.0.31-dev3 and
repaired for dev4. Status lives in the [bug register](BUGS.md).

- [AUDIO-03](bugs/AUDIO-03.md): the opening track no longer starts as the ship
  map begins loading; the scene holds until loaded and settled (4 frames and
  0.25 s), then fades in from black while the music starts.
- [AUDIO-LOGO-31](bugs/AUDIO-LOGO-31.md): the startup logo no longer starts the
  title music; the main menu starts it half a second after it appears.
- [MUSIC-STARTUP-TRACK-31](bugs/MUSIC-STARTUP-TRACK-31.md) (dev3 regression):
  start-up opened a random world track, which then played under the silent
  logo. With a title track in the playlist, start-up now opens nothing.
  This also explains the old start-up crackle, as the maintainer spotted: start-up
  pre-read a random track, the logo threw it away and opened the title, while
  the logo video streamed from the same disk.
- [MUSIC-OPENING-CLIP-31](bugs/MUSIC-OPENING-CLIP-31.md) (dev3 regression): the
  ship's map load sends Quake's CD-track message, which resumed the paused
  title stream's buffered blocks during the opening hold. The hold now stops
  and empties the music and ignores resumes until the opening track starts.

Lesson: every music start point and every engine resume path (`svc_cdtrack`,
pause/unpause) is checked together, by test and by ear, before packaging.

## Loading-audio candidate evidence: 6 October 2026

The next candidate limits loading-only asset reads to 4 KiB and services audio
between reads. Steady gameplay reads retain their prior policy; no new audio
buffer or global latency increase was added. Nine focused Linux Docker checks
and a target compile/link passed before the subsequent door/test-scene changes.

Actual loader/mixer/absolute-clock routines under deterministic synthetic I/O
showed missed samples drop from 49,568 to zero at 32 KiB/s. At 25 KiB/s the
candidate still missed 53,312 samples; keeping playback serviced also increased
total load duration. These are synthetic source experiments, not WinUAE timings.
Treat this as a mitigation candidate. Ship-to-deck crackle and guard-follow Enter
jump remain open until target replay; appearance-selection entry already has
separate maintainer RC1 acceptance.

## RC1 playtester updates and next mix default: 6 October 2026

Recorded 2026-10-06T13:09:20+00:00. The maintainer confirms **appearance-selection entry music is
fixed on WinUAE in RC1**. The small Enter jump at the prison-ship follow-guard
prompt remains, and the ship-to-deck load produces OST crackling. These are
separate acceptance cases: AUDIO-APPEARANCE-29 is accepted, AUDIO-ENTER-29 and
AUDIO-LOAD-29 remain open. Earlier native profiles did not reproduce the latter
reports. See [the current matrix](history/checkpoints/BUGS-v0.0.29-RC1.md#rc1-owner-playtest-follow-up-6-october-2026).

The **next source candidate defaults Effects to 75%** for the requested mix.
Master, Music and Dialogue defaults remain as before. Saved configuration loads
after defaults and still overrides them. The delivered RC1 archive is unchanged;
its user can select 75% through Audio now. Eight focused default-only Docker
checks passed; next-package startup/persistence acceptance remains required.

## Current AGA candidate: music-only read-ahead, 4 October 2026

The v0.0.28 candidate keeps four 8,192-frame stereo PCM source blocks
(64 KiB total), up from two blocks (32 KiB). Refills remain bounded to
one 4 KiB read per service call. `music_status` reports the block count,
buffer bytes and queued frames; `music-profile.txt` records `buffer_blocks`
and `buffer_bytes` after normal shutdown.

The PCM queue adds 32,768 static bytes; the complete executable's allocation
totals are recorded separately in the bug journal. The shared mixer schedule,
DMA buffer, speech and guard voices are unchanged. A proposed increase of shared
`_snd_mixahead` from 0.1 to 0.25 seconds was withdrawn, with the original mixer
source restored before compilation.

The synthetic player fixture verifies 30,000 prebuffered stereo frames without
another file read or synchronous fill, alongside track/tail/history checks.
Both full host suites and matching Amiga compiles pass. The maintainer initially
reported 5/5 audio in the current WinUAE opening session, then immediately
qualified that impression because audible trouble remained, mostly at load-ins
and in heavy scenes. The later report supersedes the initial verdict:
**the audible issue remains OPEN**. Publication proceeds with this known
limitation; further audio investigation is deferred until after publication. Additional
read-ahead is a functionally tested mitigation, not a verified cure or a proven
hardware/backend diagnosis. The complete attempts, corrected test oracle,
memory accounting and listening chronology are in
[WIN-05](BUGS.md).

## Earlier audio design and implementation records

Both target machines have Paula's four 8-bit DMA audio channels. DMA playback
buffers must be in Chip RAM. The storage driver, refill scheduling and any
software mixing still consume resources; DMA does not perform disk streaming.

Convert the player's music and voice files on the PC to signed 8-bit PCM with
proper low-pass resampling and dithering. Do not make a 7 MHz 68000 decode the
original MP3 files during gameplay. The opening builder performs this conversion; the native v0.0.4 runtime streams the resulting music blocks.

| PCM stream | Bytes/second | KiB/second |
| --- | ---: | ---: |
| 11,025 Hz mono | 11,025 | 10.77 |
| 22,050 Hz mono | 22,050 | 21.53 |
| 22,050 Hz stereo | 44,100 | 43.07 |
| 22,050 Hz stereo music + 11,025 Hz mono speech | 55,125 | 53.83 |

These are payload calculations, not measurements. Paula's integer period means
the actual rate is slightly different: convert against a chosen PAL/NTSC
playback period to avoid pitch drift. For example, PAL period 161 is about
22,030.4 samples/second; a nominal 22,050 Hz budget remains a useful estimate.

The preferred first policy keeps music in stereo on channels 0 (right) and
1 (left). Channels 2 (left) and 3 (right) form a shared speech/effects pair:

| Active sounds above music | Channel 2, left | Channel 3, right |
| --- | --- | --- |
| Dialogue only | Dialogue | Same dialogue |
| One effect only | Effect | Same effect |
| Dialogue and effect | Dialogue | Effect |
| Neither | Silent | Silent |

A lone sound is centred by playing the same mono buffer on both sides. This
does not double disk data or buffer storage. On overlap, reclaim one side for
the new sound and let the existing sound continue on the other. When only one
sound remains, duplicate its current playback position onto both sides again.
The stereo music channels remain allocated throughout.

The full effects/voice sharing policy is proposed; stereo music plus centred
speech is implemented in the demo. Buffer-boundary
handoffs must preserve sample position; blindly restarting a sample on the
returned channel would create an echo. Brief fades may be needed to avoid clicks.
The audible tradeoff is movement from centre to one side during overlap.
Simultaneously centred dialogue and effects require software mixing or another
compromise. Multiple effects need a priority/voice-stealing policy as well.

As a bandwidth fallback, dual-mono music can read one shared music buffer on two
opposite-side channels. That halves music storage/reads compared with stereo at
the same sample rate. It still occupies two hardware channels.

Use two or more buffers and refill before a buffer finishes. A total 16 KiB
mono buffer holds about 0.74 seconds at 22,050 Hz; with two 8 KiB halves the
refill deadline is about 0.37 seconds, not 0.74. Storage stalls and competing
world reads must fit this deadline. Prioritize audio requests; postpone scenery
work when needed. A fade before a known interruption is preferable to underrun.

Cache a few probable nearby greetings in advance. Play speech over the music,
with optional music volume reduction. Dialogue selection, conditions and voice
timing require game logic separately from sample playback.

The base BSA inspected for the initial experiment had no audio entries. The ESM
references voice MP3 paths under `Data Files/Sound/Vo`; the soundtrack is under
`Data Files/Music` in an installed copy. Supply those external folders for future
audio conversion; they are not included in the source repository.

Reference: Commodore's [Audio Hardware chapter](https://www.theflatnet.de/pub/cbm/amiga/AmigaDevDocs/hard_5.html).

## Opening / terrain walk implementation (v0.0.1–v0.0.3)

Those early builds used channels 0/right and 1/left for an eight-second stereo loop
at nominal 11,015 Hz (8-bit signed PCM). Channels 2/left and 3/right share one
mono voice buffer, so the voice is centred while the music continues at a lower
volume. Paula reloads a silence word after the voice to prevent repetition.
PAL period 322 and NTSC period 325 are selected by raster timing; only PAL has
been emulator-tested. This is preloaded audio. Streaming, effects/voice
arbitration and general sample mixing remain planned.

## Complete soundtrack streaming (v0.0.4)

The host converts every installed Music MP3 without clipping its duration.
MWA1 consists of a 16-byte big-endian header (magic, u16 rate, u16 block frames,
u32 original frame count, u32 block count), followed by right/left planar signed
8-bit blocks. Each side has 8192 frames; only the final block is zero-padded.
The format is independently decoded during conversion to verify its PCM bytes.

Three stereo blocks occupy 49,152 Chip bytes. At nominal 11,015 Hz each lasts
0.7437 s; when one completes, about 1.49 s of queued audio remains. Task-context
DOS reads refill only completed buffers, then queue one write per side. Device
BeginIO preserves ADIOF_PERVOL; Exec SendIO clears that flag. Stop/Start on both
channels synchronizes initial stereo playback. AbortIO/WaitIO collect all
requests before switching tracks or unloading the program. Input goes through
input.device instead of taking its CIA keyboard events.

In v0.0.4, F6/F7 selected tracks and EOF advanced through the full playlist,
including battle and special cues. The v0.0.6 policy below supersedes that behaviour. A track
may have up to 0.744 s of final zero padding. No MP3 decoder runs on the Amiga.

The first saved streaming implementation uses synchronous DOS reads, so refill
latency also stalls rendering. Native exit counters record completed 16 KiB
reads, maximum latency, detected queue starvations, track opens and read errors.
The measured sustained test had zero starvations/errors; this does not establish
all controllers or worst-case scenery. Audio quality was not listening-tested.
Full effects/voice arbitration remains separate work.

## Async refill scheduler (v0.0.5)

The default scheduler fills each completed 16 KiB stereo block with four 4 KiB
ACTION_READ packets. Rendering continues between replies. A separate aligned
message/packet and reply port track one outstanding read; shutdown and track
changes collect it before closing a file or reusing its buffer. The 48 KiB audio
queue remains unchanged. Long terrain/wireframe passes service the scheduler at
coarse row/depth boundaries after four PAL ticks, so refills do not depend only
on whole-frame completion. `sync`, `async` and `async8k` build options preserve the
comparison strategies. See PROFILING.md for measured frame pacing and what the
elapsed refill counters include.

Music files span three OFS partitions in one RDB image. Paths use volume names,
so shell working-directory changes do not affect selection. A missing or truncated
file disables further refills and records an error; native fault-injection tests
verify that rendering continues and the program returns to DOS.

## Playlist policy (v0.0.6)

The installed `Special/morrowind title.mp3` and `Explore/Morrowind Title.mp3`
are byte-identical. The old sequential playlist played them consecutively.
The converter now computes canonical identities using converted PCM hashes.
All 18 source files remain available, but duplicate content occupies one entry
in a playback group. Exploration has eight unique songs; battle has seven.
Death/triumph remain in the archive for later event use, outside both groups.

The title starts once, continues into exploration without restarting, and reaches
EOF normally. Automatic exploration selection consumes a shuffled bag, then
refills/shuffles it. A boundary guard skips the current canonical identity when
another song is available. A singleton group must repeat. Empty exploration is
rejected by this prototype's converter; empty battle falls back to exploration.
This is not full OpenMW behaviour for every modded/empty playlist.

F6/F7 are ordered audition controls within the current group. F8 switches between
exploration/battle for testing; there is no implemented combat-state detection.
Manual changes retain the existing blocking stop/open/preload behaviour. Normal
walking, turning and fog changes do not restart the current song. Shuffle state
is in-memory for one run; it is not saved across launches.

OpenMW's music scripts were reviewed as a behaviour reference, without copying
code. See LICENSING_AND_CREDITS.md for the pinned revision. The Amiga implementation
uses a small independent shuffled bag and canonical content identities.
`MWBOOT:MWMUSIC.BIN` is a 136-byte big-endian diagnostic: `MWM1`, uint16 count,
uint16 final group (0 exploration, 1 battle), then 64 uint16 track IDs. It records
the first 64 successful opens. It does not claim to record audible start times.

## Authored door sounds (dev5)

`prepare_door_audio.py` resolves placed DOOR references, their SNAM/ANAM IDs and
the corresponding SOUN files/volumes: every load door of the game data (a door
reference with a destination) and the Census hall door, so every converted door
plays its own record's sounds whatever form its map has (room map, CHIM room,
CHIM frame, town interior: all name their doors by the game's reference number).
Until 22 October 2026 it listed only the opening scene's doors (28 rows: Seyda
Neen and the prison ship), and every Balmora door was silent (AW-20260928-10).
It converts each source file once (16 door sounds in Morrowind.esm). The
AWSFX2 catalogue (`id1/door-sounds.txt`) stores each sound pair once (paths,
volumes, durations: `p` rows) and one `<reference> <pair>` row per door, in
ascending order; the engine reads it once at the first door and finds a door by
binary search (up to 64 pairs and 8,192 doors; the earlier AWSFX1 form, one row
per door and at most 256 rows, is still read). Native
`aw_door_sounds` defaults on and persists; `dbg door sounds on/off` is the short
command. Transition openings play before the map change (at most a one-second
lead-in); their closing sample plays after sign-on. The existing Census hall
action plays the opening sample without adding a close action.

## 5 October: long-stall playback clock recovery, next development source

The maintainer reports renewed crackling in the dev2 WinUAE playtest, with much less
in FS-UAE. This renews WIN-05 investigation; it does not establish whether the
remaining noise comes from guest deadlines, OST reads or the host audio backend.
The delivered WinUAE template explicitly sets `sound_output=exact`, stereo,
44,100 Hz, `sound_max_buff=16384`, anti interpolation and emulated filtering.
The delivered FS-UAE template does not pin sound frequency, buffer or backend.
Those presets are not a controlled comparison of effective host sound settings;
current UI overrides and FS-UAE defaults were not measured. No preset was changed.

A separate, reproducible guest accounting bug was found in `GetSoundtime`.
The 32 KiB stereo DMA ring holds 16,384 sample pairs, approximately 1.487 seconds
at the PAL playback rate. The old clock counted only an observed backwards ring
position. A stall spanning one or more complete wraps could therefore lose
elapsed time and falsely report no late mixing. In the real-mixer synthetic
fixture, a 16,584-frame gap lost 16,384 elapsed frames and reported zero late
frames instead of 15,482. A 32,968-frame gap lost 32,768 frames and also reported
zero. A shorter 1,323-frame gap correctly reported 221 late frames.

The next source candidate obtains elapsed sample pairs directly from the
Amiga driver's existing EClock-based estimate, retaining fractional Paula rate
and double-precision start time. This is an absolute clock estimate, not a new
hardware DMA-position reader. Its signed-counter epoch is a multiple of the
ring length. On an epoch/device-time reset, old channel deadlines are cancelled,
stale mixed PCM is cleared, and the existing mixer primes the current cursor.
The ordinary 0.1-second mix-ahead, DMA size, four-block OST queue and world
rendering gates are unchanged. This cannot undo sound already missed during a
stall or establish that every crackle has the same cause.

Four focused Linux Docker methods pass: actual mixer refill/recovery and late
accounting across 50 ms, 120 ms and longer multi-wrap gaps; clock reset and epoch
cancellation even during loading; the actual driver with synthetic PAL/NTSC
device calls, long unpolled intervals and shutdown; existing loading and speech
preservation. The unchanged scheduler fails the three long-gap and both reset
cases. New fixtures use undefined-behavior and float-cast-overflow sanitizers.
Both changed C files compile for Amiga 68040; `snd_amiga.c` retains three
pointer-signedness warnings at the existing audio-device buffer interfaces,
while `snd_dma.c` reports none in this bounded compile.

The original maintainer listening report remains OPEN. This is a tested source
recovery/accounting repair for a future build; sealed dev2 artifacts are
unchanged. Matched native listening and frame/music profiles remain pending.
Low late-update counts from the old clock cannot rule out long guest stalls.

## 6 October: sub-second music pause on Enter (investigation open)

A reported regression in v0.0.29-dev4 is a sub-second soundtrack cut when
Enter opens race/head selection and at the intro prompt "Enter to follow the
guard." The earliest build that introduced it is unknown; independent native
reproduction is pending. Reported negative cases are exiting character selection,
Census attribute and starsign menus, and final confirmation. No cause or fix is
claimed. Investigation is checking explicit stop/restart calls and whether
Enter-triggered rendering/loading starves audio service. A world/graphics freeze
is only a hypothesis; retain the intended world pause while music continues.
Preserve soundtrack priority; do not mask the cut with a fade or global latency
change.

## RC1 Audio options candidate

Open **Options → Audio** for **Master**, **Music**, **Effects** and **Dialogue**
sliders. Left/Right adjusts the selected level by 5 percentage points; Shift
uses 1-point steps. Home/End selects 0/100%, and the mouse can position or drag
the slider. Back/Escape returns to Audio's row in Options.

`volume` remains the master output and `bgmvolume` the music gain. The new
archived `effectsvolume` and `dialoguevolume` gains default to 1 in the shipped
RC1. For the next build, Effects defaults to 75% (`effectsvolume 0.75`);
Master, Music and Dialogue defaults stay unchanged. This applies to fresh
settings: saved `config.cfg` values load after gameplay defaults and retain the
player's chosen levels. Existing RC1 packages are unchanged.

Muted effects and voices keep advancing, and changing
a level does not reopen a track, refill from disk or restart a sample. Detached
speech tails retain Dialogue control across scene handoffs. Values are bounded
to 0–1 through the normal configuration path.

The intro movie has a premixed soundtrack; its components cannot be separated
by these controls. It retains its existing master-volume behavior.

Seven focused actual mixer/menu checks and the isolated 1,041-test suite pass,
with zero failures/errors and four existing suite skips. The Amiga target links.
These are source checks; final-package menu appearance, audible independence and
saved-setting replay still require native acceptance. The separate Enter-music
regression remains open; this feature does not establish its resolution.
