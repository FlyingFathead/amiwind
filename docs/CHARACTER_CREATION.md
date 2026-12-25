# Next milestone: dock and Census Office character creation

_Last updated with AmiWind v0.0.76 (24 December 2026)._

<!-- contents start -->
## Contents

- [Census Office registration plan (v0.0.58)](#census-office-registration-plan-v0058)
  - [Class questions and the own class (step c)](#class-questions-and-the-own-class-step-c)
  - [The class step as in the original (v0.0.72)](#the-class-step-as-in-the-original-v0072)
- [Original source audit](#original-source-audit)
  - [Authored barriers](#authored-barriers)
  - [Persistent rule: opening access is conditional world state](#persistent-rule-opening-access-is-conditional-world-state)
- [Diagnostic race shortcut, 14 October 2026](#diagnostic-race-shortcut-14-october-2026)
- [Deliverable sequence](#deliverable-sequence)
- [Character record and OpenMW comparison](#character-record-and-openmw-comparison)
  - [View Stats on the race page (v0.0.57)](#view-stats-on-the-race-page-v0057)
  - [What the abilities do (v0.0.66)](#what-the-abilities-do-v0066)
- [Acceptance before the next playable](#acceptance-before-the-next-playable)
- [References inspected](#references-inspected)
- [Class mechanics reference checklist](#class-mechanics-reference-checklist)
  - [Independent action and container facts (v0.0.21-dev3)](#independent-action-and-container-facts-v0021-dev3)
- [dev4 confirmation and review navigation](#dev4-confirmation-and-review-navigation)
- [dev5 playtest follow-up](#dev5-playtest-follow-up)
- [Character UI V2: completion controls and remaining artwork](#character-ui-v2-completion-controls-and-remaining-artwork)
- [What a new character starts with (v0.0.61)](#what-a-new-character-starts-with-v0061)
- [Levelling](#levelling)

<!-- contents end -->

**Status:** bounded implementation present in v0.0.21-dev1; acceptance remains
in progress. See [checkpoint scope](releases/notes/RELEASE-v0.0.21-dev1.md). The audit below
remains the behavioral target. Numeric journal indices, globals and inventory
counts are distinct from the intro UI stage; no universal linear quest enum.
NPCs retain individual local state and timers. A general script/condition
interpreter and full dialogue-topic state remain future work.
The maintainer chose maintenance first on 28 September 2026, then this work. Keep
[the intermittent freezes](BUGS.md) open throughout implementation and testing.

## Census Office registration plan (v0.0.58)

The original registers the character in this order (the CharGen scripts in
Morrowind.esm): race and appearance on the dock, then in the Census Office the
class (chosen from the list, by answering the questions, or made by the player),
the birthsign, and the review sheet. The engine already has the race page, a
class page, a birthsign page and a review page; this work completes them.

| Step | Content | Data | State |
| --- | --- | --- | --- |
| (a) | Class list: the playable classes as a scrolled list, chosen by arrows or a click; beside it the class's specialization, two favored attributes, five major and five minor skills. Review sheet: name and level, race, class and sign, the eight attributes, health, magicka and fatigue, then the skills grouped major, minor and miscellaneous. | CLAS and SKIL records in `character/catalog.awc` (unchanged) | done |
| (b) | Birthsign page: the signs as a scrolled, clickable list beside the sign's picture and its abilities, powers and spells by name and kind. The names are read once each time another sign is shown, never while drawing; a spell without a name shows its record ID. | BSGN records; spell names from `character/spells.aws` (unchanged) | done |
| (c) | The class questions: Q or the Questions button on the class page asks the ten questions; each first answer counts toward combat, each second toward magic, each third toward stealth, and the original's rule turns the three counts into a class, which the list then shows chosen. The own class: M or the Make own button sets the specialization, two different favored attributes and five major and five minor skills, all different; OK makes "Custom class". | The questions come from the install's `Morrowind.ini` through a build stage of its own (`tools/prepare_chargen.py`, `character/questions.awq`); the rule is engine code | done; replaced by (d) |
| (d) | The class step as in the original (CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71, v0.0.72): the officer's script opens the choice of the three ways and Back; the questions one at a time, each read aloud by the officer; the class they give in its own window; the list and the own class each with Back to the choice. See [The class step as in the original](#the-class-step-as-in-the-original-v0072). | The window texts are the master's own game settings and each question's voice line is the original's, both through the question stage (`character/questions.awq` format AWQ2, `sound/intro/chargenqa<N>.wav`) | in source |

### Class questions and the own class (step c)

The original keeps the ten questions in the install's `Morrowind.ini`
(sections `[Question 1]` to `[Question 10]`), not in `Morrowind.esm`. The
builder looks for that file beside the `Data Files` folder or inside it, and
its stage depends on nothing else, so no other stage's cache key changes. When
the install has no `Morrowind.ini` (a game data folder copied on its own), the
stage writes an empty question file: the class page then shows the Questions
button greyed out and offers only the list and the own class. Greyed out means a
dotted dark overlay across the button: a dimmer text colour alone did not show,
because the menu font recolours only the brightest shade of each letter
(CHARGEN-BIRTHSIGN-REVIEW-58, seen on v0.0.58-dev5).

The debug pages (`dbg characterchange PAGE`, `dbg quickchar ...`) keep the
original order: a page asked for while another is still open replaces it, the
open one closing unchanged, and a review asked for before any name was given
asks for the name first. The review sheet never shows an empty name.

The class the answers give follows the original's rule, as OpenMW 0.51 applies
it: eight or more answers of one kind give the Warrior, Mage or Thief; otherwise
the combat count, then the magic count, then the stealth count picks the class,
some counts split further by another count. The rule is engine code, not game
data. Escape leaves the questions or the own class and returns to the list
unchanged.

The own class is held in the slot after the game's classes. Its ID carries its
whole definition (specialization, favored attributes, skills), so a save names
it like any other class and the save format is unchanged. The own class has a
fixed name, "Custom class"; typing a name is not supported yet. The questions
take memory only while they are being asked (at most 6 KB).

Not yet compared: the class each set of answers gives has not yet been checked
side by side against OpenMW 0.51 running the same answers.

### The class step as in the original (v0.0.72)

Until v0.0.71 the officer's EnableClassMenu opened the class list at once, with the
questions and the own class as two buttons beside it, and the questions were a page
of that window, silent. The original first offers a choice, and so does AmiWind now
(CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71; the flow read from OpenMW 0.51
`apps/openmw/mwgui/charactercreation.cpp` and `class.cpp`, the texts and voices
from the game's own files). The look is AmiWind's: its boxes, fonts and colours.

| Window | What it holds | Its buttons |
| --- | --- | --- |
| The choice | The three ways and Back, one under another, in a box of their own | The questions (greyed out when the build has no `Morrowind.ini`), the class list, the own class; Back opens the race window, whose OK comes back to the choice |
| A question | The question over its three answers, one question at a time; the officer reads each one aloud as it opens, and the reading stops when it is answered | An answer is taken by a click, Enter or 1 to 3; Escape goes back to the choice without an answer |
| The generated class | The class's picture (the level-up picture of that class), the game's line and the class's name | Back keeps the class chosen and goes back to the choice; OK takes it |
| The class list | As before (step a) | Back to the choice (also Escape), OK |
| The own class | As before (step c) | Back to the choice (also Escape), OK makes and takes the class |

The review's class key opens the choice as well, and a class taken there goes back to
the review. The texts of the choice and of the generated class window are the
master's game settings (`sClassChoiceMenu1` to `3`, `sBack`, `sMessageQuestionAnswer1`
to `3`), read at build time; an image without them shows AmiWind's own short words.

The question stage (`tools/prepare_chargen.py`, its new part in `tools/chargen_voices.py`, so the stages that read
its ini reader keep their cache keys) reads the game data too: the window
texts from the master and each question's voice line (the ini's `Sound` line, the
original's `CharGen QA1` to `QA10`), converted as the opening's lines are (11025 Hz,
8-bit, mono, with the mouth envelope) with the question as its subtitle. A voice line
the ini names but the game data lacks, or a missing window text, stops the stage. The
questions file gains a format beside the old one (AWQ2: a voice stem for each
question and the window texts); the engine reads both, and the stage writes the old
one with `--format awq1`.

A question's text uses the small font; its answers use the console font, because the
longest of the original's questions with its three answers would not fit 200 rows in
the small font. A question that still does not fit closes up its answers' lines, then
writes the question in the console font too: no text is cut. (Before v0.0.72 the
answers were cut after two lines.)

Each change of window is written on the console (`Class step: the class choice`,
`Class step: question 3/10`, the answer counts, `Class step: the generated class`), and
each voice line as the opening's are (`Intro speech: chargenqa1 (11572 ms)`).

Cost: the questions file is read once when the step opens and held only while the
questions are asked (about 5 KB); the window texts stay (448 bytes); each question's
voice line is loaded into the sound cache when the question opens (about 60 to 230 KB
for 5 to 21 seconds of speech), as the officer's own lines are; the generated class's
picture is read once when its window opens and freed when it closes (8 KB). The image
gains the ten voice lines (about 1.6 MB of disk).

Starting values follow the original's rules (checked against OpenMW 0.51):
attributes are the race's for the chosen sex, plus 10 for each favored
attribute; every skill starts at 5, plus the race's bonus, plus 5 when it is of
the class's specialization, plus 25 for a major or 10 for a minor skill. Health
is half of Strength plus Endurance; magicka is Intelligence times one plus the
race's and the sign's magicka bonuses (a tenth per point); fatigue is Strength,
Willpower, Agility and Endurance added together.

Steps (a) and (b) add no data: the pages read the catalogue the race page
already holds and the existing spell name table. The resident cost is the added
code, a few counters and about 300 bytes for the shown sign's spell names. No
builder stage changes in steps (a) and (b); step (c) adds the question stage
and the image's copy of its file, and no other stage's key changes.

## Original source audit

Inspected the owned base Morrowind.esm scripts and object/reference records.
Original dialogue, models and raw script extracts remain private conversion data.

| Stage | Original script / record | Required behavior |
| --- | --- | --- |
| Arrival | CharGen / CharGenWalkNPC | Preserve name entry, escort and authored control restrictions; exit via the real hatch link. |
| Dock guard | CharGenRaceNPC | Walk to the plank, approach threshold 108 source units, disable movement, play CharGenDock1, wait for speech, then open race selection. |
| Accepted appearance | CharGenRaceNPC | After the menu and 1.5-second delay, play CharGenDock2; wait for speech, restore movement and walk toward the office. CharGenDock3 is the later nearby reminder. |
| Census registration | CharGenClassNPC | Socucius Ergalla greets the player, then class selection, birthsign and stat review with the authored voice-completion gates. |
| Papers | CharGen StatsSheet / CharGenDoorGuardTalker | Expose the papers only after review; possession permits the hall guard to unlock passage. |
| Courtyard / captain | CharGenDoorEnterCaptain / CharGenDialogueMessage | Preserve the ring check and Sellus Gravius conversation/release conditions. |
| Completion | CharGenDoorExitCaptain | Check the required package/duties state before setting CharGenState to -1 and completing release. |

The dock guard starts at an authored placement and AITravel targets
(-8914,-73093,126) before the plank, then (-9944,-72481,126) near the office.
These are **source-world coordinates**, not the runtime's quarter-scale coordinates.
The exterior path grids store cell-local points: add cell coordinates times 8192
before subtracting the runtime centre and scaling. The two named Seyda Neen grids
have 95 and 11 nodes; do not mistake them for a single interior coordinate system.

### Authored barriers

The source has 22 exterior placements of ACTI `CharGenCollision - extra`,
using `EditorMarker_box_01.NIF` and `CharGenDisable`. Its collision node has local
bounds (-128,-128,-32)..(128,128,32). References include rotations around multiple
axes; an unrotated box or arbitrary fence would not reproduce their shape.
The script keeps them while CharGenState is nonnegative and disables them after
completion. This confirms authored invisible blockers exist; it does not prove
these boxes alone enclose every route. Audit the visible fence/ship/dock meshes
and every exit as well. Convert blockers as collision only, never editor artwork.

Do not remove the barriers immediately on hatch exit or race confirmation.
The class NPC's script separately disables the ship and its listed attachments
and actors during registration. Preserve those source identities, hide the full
assembly together and release unused interior resources safely. Debug scene
travel remains independent of story progression.

### Persistent rule: opening access is conditional world state

The intended opening route is ship deck -> plank -> pier -> Census Office ->
enclosed courtyard -> captain -> release. Before the relevant conditions are
satisfied, the player must be able to follow that route but must not walk off
its sides into the sea or town, or leave the courtyard to bypass registration.
This is an acceptance condition for the entire sequence, not just the plank.

Model this using the original independent facts and reference identities:

| Source condition | Effect and lifetime |
| --- | --- |
| `CharGenState >= 0` | `CharGenDisable` leaves its collision references enabled. Hatch exit, race confirmation and entering another cell do not remove them. |
| `CharGenState < 0` | `CharGenDisable` disables those references. The completed state must survive save/load and later visits. |
| Dock guard local state and speech completion | Stop the player for race selection, then permit following the guard to the office. This does not complete registration. |
| Class NPC local state | Hide the specifically listed ship assembly and actors during registration; this is separate from releasing the invisible barriers. |
| Papers, ring and duties conditions | Gate the hall/captain/release interactions using their source item counts and journal/global conditions, not merely the current map or proximity to a door. |
| Original input-control scripts | `CharGen` switches the controls, jumping, fighting, magic, the view switch and vanity off at the new game's start; since v0.0.66 the engine sets these switches from the script's own calls when the opening starts on the ship. The ship guard (`CharGenWalkNPC`) switches the controls on after the movement box, the dock guard (`CharGenRaceNPC`) off at his greeting and on after the race window, and the clerk (`CharGenClassNPC`) on after the stat review, with the view switch and vanity after his instruction about the papers. Fighting and magic come on when the papers are taken (`CharGenStatsSheet`), when the hall guard opens his door (`CharGenDoorGuardTalker`), near the courtyard barrel (`CharGenFatigueBarrel`, which also switches jumping on) and at the exit door. Keep this distinct from barrier removal. The opening's own rule stays beside the switches: no drawing or punching before the papers, no jumping until the release. |

The UI stage coordinates implemented menus; it is not a replacement for globals,
journal indices, actor script locals, inventory or reference enable state.
Keep those facts separate when extending quests, transitions, NPC actions and
save/load. A source barrier placement is an oriented collision shape in world
space, not a guessed two-dimensional allowed area. Validate deck/plank/pier
sideways movement, visible railings, courtyard enclosure and later release as
well as forward travel. Preserve both passage and containment.

The dev1 blocker conversion applied compound rotations in the wrong order.
For these placed objects the corrected column-vector transform is
`Rx(-x) @ Ry(-y) @ Rz(-z)`, followed by scale/translation into the runtime frame.
The regression test must use combined rotations: yaw-only fixtures cannot
detect this error. Compare against OpenMW `Misc::Convert::makeOsgQuat` and its
direct scene-node rotation, accounting for OSG quaternion multiplication order.

## Diagnostic race shortcut, 14 October 2026

The new source candidate accepts dbg set race or dbg set playerrace with a
strict zero-based loaded-catalogue ID or a case-insensitive name, ignoring
spaces/underscores/hyphens. No value or list prints IDs/names and the current
race. Print the current catalogue before choosing an ID; the mapping is not a
fixed original-game enumeration.

The refined testing contract preserves gender, name, class, birthsign, level,
attributes/skills, resource maxima/current health and equipment. It validates a
temporary character through AW_CharacterSet, then changes only race and valid
head/hair choices plus live eye height; body and hands use the existing race
detection. Choose the first valid target race/gender head and hair. A same-race
request does nothing and preserves the selected head/hair. This shortcut deliberately does not reapply racial statistics.
Use normal character creation/review for a character with race-derived stats.

A live local game and permitted story/menu/death state are required for a
change; bad input and unavailable contexts are refused.
Route this diagnostic through the existing on-demand AWDC1 dbg dispatcher;
its first direct registration exceeded the resident budget and was rejected.
The corrected existing setter dispatch and unchanged registry budget pass in
twenty focused checks. New exact target/full-gate/native/package verification
remains pending. Full selected-head/hair
body composition remains a separate limitation. Fourteen final focused
preservation/command checks pass; new target/native behavior and package
acceptance remain pending. The existing
[characterchange record](bugs/PLAYER-READY-MOVEMENT-39.md) separates older menu
checks from this new shortcut.

## Deliverable sequence

1. Dock actor route and original speech, with explicit states for walking,
   speaking, choosing appearance and continuing. Pause timers in menus.
2. Race/appearance screen with an actual rotating head preview, race, sex,
   face and hair controls; keyboard and mouse; clear accept/cancel behavior.
   Race changes must rebuild valid head/hair choices and reset incompatible
   selections. Preview only one bounded appearance at a time and release replaced
   preview resources. Do not replace it with a text-only race picker.
3. Convert the required Census and Excise Office interior rooms and door links
   from the owned data. Include Socucius Ergalla, the hall guard and Sellus Gravius,
   their original placements, appearances and dialogue. Existing converted NPC
   models are inputs, not proof that their interiors or scripts work.
4. Class selection, birthsign and complete stat review, then papers, ring and
   captain checks. Preserve the order; do not move class/birthsign onto the dock
   merely to avoid building the office. Start with class-list selection, retaining
   quiz/custom-class work as explicit follow-ups if not yet implemented.
5. Make this same milestone saveable and loadable: persist the completed character
   attributes and story state through [the save implementation](SAVEGAME_PLAN.md),
   with player-adjustable retention of the last X autosave snapshots.
   Do not expose ordinary Save as complete while required state is discarded.

## Character record and OpenMW comparison

OpenMW 0.49.0 was used as a behavior/format reference, not copied as a native UI.
Its race dialog provides head rotation and distinct race, sex, head and hair
selections. Its body-part enumeration checks playable skin parts, part category,
sex, race and first-person exclusions. Follow the source flags and explicitly
check unusual/beast race combinations; the existing humanoid converter rejects
beast skeletons and cannot silently stand in for a complete creator.

The owned playable RACE records contain the eight attributes as interleaved
male/female pairs. OpenMW's RADT accessor confirms that indexing. Its player
rebuild uses race/sex values, then selected-class bonuses and birthsign powers.
Keep base values, active modifiers and current resources distinct.
Save name, stable race/head/hair/class/birthsign IDs, sex, level, all eight
attributes and skills; do not save only the displayed numbers or selector indices.
The current Nord hands are not proof that selected-race first-person appearance
has been implemented. Audit those assets as a separate acceptance item.

### View Stats on the race page (v0.0.57)

The race page has a **View Stats** button under the four choices, between Hair
and OK: arrows up and down reach it (Race, Sex, Face, Hair, View Stats, OK),
Enter or V opens it, and the mouse clicks it. A box shows the race's base
attributes for the chosen sex, its skill bonuses and its specials, from the
same catalogue the page already reads (`character/catalog.awc`, built from the
game's RACE records: attributes, skill bonuses, powers), so nothing more is
loaded. The original's race menu lists the skill bonuses and specials (the
rule as OpenMW 0.51 shows it: `apps/openmw/mwgui/race.cpp`, updateSkills and
updateSpellPowers); the base attributes are the record's own, shown beside
them. Enter, Escape, V or a click closes the box.

### What the abilities do (v0.0.66)

The birthsign window and the race's View Stats box say what each special does.
Until v0.0.66-dev1 the birthsign window showed only a kind and a name ("Ability",
"Akaviri Danger-sense") at the top of the page, and the race box showed the
spells' record IDs.

Now both list the spells the way the original does (the rules as OpenMW 0.51
words them, written independently: `apps/openmw/mwgui/birth.cpp` updateSpells,
`apps/openmw/mwgui/widgets.cpp` MWSpellEffect::updateWidgets,
`apps/openmw/mwmechanics/magiceffects.cpp` getMagicEffectString,
`components/esm3/loadmgef.cpp` getMagnitudeDisplayType):

- the groups **Abilities**, **Powers** and **Spells**, in that order, each only
  when the race or sign has one;
- each spell by name, and under it every effect on a line of its own: the
  effect's icon, its name with the attribute or skill it names ("Fortify
  Personality"), the magnitude ("10 pts", "50%", "0.5x INT", "5 to 20 pts");
- for a power or a spell also the duration, the area and the range ("Shield 50
  pts for 60 secs on Self"); an ability's effects are always on, so they have
  none.

The text is in the console font, so a long line wraps instead of crowding the
window. The birthsign list sits in a panel between the list of signs and the
sign's picture; the race's specials sit under its skill bonuses in the View
Stats box. A long list scrolls with the mouse wheel, Page Up and Page Down, or
its scroll bar.

The spells are the ones the player is given (the same race and birthsign rows
of the shared stats record). Their names, effects and magic-effect names come
from the actor table, and the icons from the active-effect row's file
(`gfx/effects.awe`). A window without those tables (an old build) shows the
names as before.

Every birthsign spell has its row in the actor table since v0.0.67. Before, the
table gave a row only to the spells some character, race, starting
rule or trap named, so 15 of the 19 spells of the 13 signs had none: the window
showed the list for the first two signs only (The Tower and The Ritual, and
those without Tower Key and Mara's Gift), and The Steed showed only "Ability"
and "Charioteer". The same rows give the new character the sign's spells, so
those 15 were not given either. The builder now adds every sign's spells after
every other row (the rows already there keep their numbers), and the area
tables refuse a birthsign spell without a row, naming it
(`tests/test_chargen_spells.py`).

Cost, measured on the code: about 11 KB resident (the list and up to 32 icons of
12 x 12, static). Showing another race or sign reads its spell rows from the
actor table and opens the effect file once for all its icons. Drawing reads
nothing. Checked by `tests/aga_spelllist_test.c` (the lines and groups) and
`tests/aga_spelllist_windows_test.c`, which draws both windows and checks that
every pixel the list adds lies inside its panel.

Race-based height is also original data. The complete male/female multiplier
table and its source are recorded in
[player movement](PLAYER_MOVEMENT.md#original-race-based-heights). Dev2 exports
those proportions for the first-person eye and applies the confirmed race/sex,
replacing the fixed Nord camera. This does not implement race-specific hands or
change the shared physical collision box.

## Acceptance before the next playable

- New Game through hatch, dock greeting, race choice and office entry without
  debug teleporting; menu cancellation/re-entry and speech timing remain correct.
- Authored barriers block unintended escapes during creation and are removed
  at the correct completion state; ordinary town/demo play stays available.
- Head rotation, all valid race/sex/face/hair combinations, switching repeatedly,
  and a measured memory plateau; no stale entity/model/preview pointers.
- Interior entry/exit, all three office NPCs, class/birthsign/stat review, papers,
  ring and captain completion; ship removal is source-driven and reversible via
  independent debug travel.
- Attribute values compared with the same selections in the source game/OpenMW;
  saved/reloaded selections and values match exactly.
- Repeat the ship-exit and dock/menu-idle cases on FS-UAE 3.1.66; record executable
  and HDF hashes. A passing character-creation run does not close the freeze report.

## References inspected

Owned Morrowind.esm: SCPT, ACTI, NPC_, CELL, PGRD and RACE records named above;
owned collision NIF. Raw extracts and fingerprints accompany private evidence.

- [OpenMW race dialog](https://github.com/OpenMW/openmw/blob/openmw-0.49.0/apps/openmw/mwgui/race.cpp)
- [Character-creation coordinator](https://github.com/OpenMW/openmw/blob/openmw-0.49.0/apps/openmw/mwgui/charactercreation.cpp)
- [Player stat construction](https://github.com/OpenMW/openmw/blob/openmw-0.49.0/apps/openmw/mwmechanics/mechanicsmanagerimp.cpp)
- [RACE accessor](https://github.com/OpenMW/openmw/blob/openmw-0.49.0/components/esm3/loadrace.cpp)

## Class mechanics reference checklist

User-supplied UESP Classes text is linked in REFERENCES.md. The existing
starting-stat builder uses the owned RACE/CLAS/SKIL records: two favored
attributes gain 10; skills start at 5, with an additional 25 for major or 10 for
minor, then race bonuses and 5 for matching specialization. Preserve the
interleaved minor/major CLAS layout. Twenty-one playable predefined classes,
NPC-only classes and future custom classes are distinct sets.

Future progression needs specialization experience factor0.8, major0.75,
minor1.0 and miscellaneous1.25, checked against game settings/OpenMW before
implementation. Only major/minor increases contribute to character leveling.
Keep skill experience, skill governing attributes and character level progress
separate. Quiz and custom-class creation remain pending; custom classes require
five distinct major and five distinct minor skills, two favored attributes and
one specialization. Choice review must permit changes until final confirmation.
This reference does not claim progression, class quiz or custom classes exist.

Architectural ACTI records may carry tutorial scripts while still providing real
walls and floors. `chargen stuff room` (reference172861) is one such room section:
its geometry/collision is permanent, even when its tutorial stops after release.
Do not classify all scripted activators as dispensable scenery or editor markers.


### Independent action and container facts (v0.0.21-dev3)

`CharGenDoorGuardTalker` enables fighting when it unlocks the hall after checking
papers. `CharGenDoorExit` and `CharGenFatigueBarrel` contain later safety enables.
The runtime uses the persisted hall acceptance for drawing/punching permission;
`CharGenState` still controls the outside enclosure. Release/demo allows both
attack and jump, while readers and character menus temporarily consume controls.
Future status effects add independent restrictions; clearing a tutorial gate must
not cancel Paralyze or treat Silence as a ban on physical attacks.

From v0.0.66-dev5 the new game starts with the switches the carried `CharGen`
script sets in its first calls: player controls, fighting, jumping, magic, the
view switch and vanity are off. The ship's guard and the dock guard switch the
controls as their scripts do, and the opening's later scripts switch each one on
again as in the original. The key that readies magic honours a script's
`DisablePlayerMagic`, and the build refuses a switch that no script turns on again.

The courtyard barrel holds Fargoth's ring (the Engraved Ring of Healing,
`ring_keley`). Its
contents are independent of UI stage and the player's present item count.
The namespaced runtime fact `amiwind:ref:172851:ring_taken` records depletion;
atomic pickup changes that fact and inventory together. Returning, dropping or
losing the ring later cannot restock it. Full containers, loot lists, item icons
and Fargoth's keep/return dialogue remain on the roadmap.


## dev4 confirmation and review navigation

Choose is highlighted by default in character confirmation dialogs. Enter accepts;
move Left to Cancel when revising a choice. Character review has a centered title,
`Review your character (page 1/5)`, updated as pages change. During registration,
the Census front door back to the pier is locked; continue through the courtyard.

## dev5 playtest follow-up

Appearance entry selects Race; zero mouse movement preserves keyboard focus.
Race, sex, face and hair each have clickable gold left/right arrows. Label clicks
select a row; arrow clicks change that row. Choose remains the confirmation
default. The debug preset `dbg aw hors 0` uses normal catalogue rebuilding for
a male Nord, Barbarian and The Steed (source ID `Charioteer`) and starts in
Seyda Neen square. Since v0.0.73 it gives the same state as `dbg aw hors`, read
from the game's own registration scripts (the generated `AW_AfterCensus`): every
step of the census office, its courtyard and the street door run to its end,
Sellus Gravius's duties done by his own dialogue results, so none of the
opening's tutorial hints shows again near the office. The builder checks that
every script with a message box placed there is ended by that state; the bed's
hint still shows the first time the bed is used, as in the original for a
player who did not use it during the registration.

## Character UI V2: completion controls and remaining artwork

`aw_ui_mode 2` is the new default, retaining `aw_ui_mode 1` as the legacy layout.
All four selection/review pages have a visible bottom-right OK control alongside
their keyboard hints. Mouse OK and keyboard acceptance share the existing
validation/confirmation path. The appearance selector exposes OK as the next
focus after Hair. This does not alter the modal freeze/blackout flags or stop music.
Use `dbg tpscene headselection` for a fresh test entry; see DEBUG_OVERLAYS.md for
its unsaved-progress reset and prerequisites.

Missing components requested on 5 October 2026:

- Class illustrations: study the original class-selection assets and record-to-
  texture mapping, then show the matching owned-converted illustration in V2.
  Do not guess an image association or bundle proprietary art in public source.
  Retain a readable text-only fallback and bounded memory/draw cost when art is
  missing. Current class selection is functional but has no illustration panel.
- Custom class creation: retain as explicit missing functionality alongside the
  existing quiz follow-up. Specify specialization, favored attributes, major/
  minor skills, validation and saved-character representation before claiming
  support. Preset class selection is not custom-class creation.

The maintainer confirmed appearance/head rotation and class selection work in the
preceding target build. That observation does not verify the new V2 controls,
class artwork or custom-class functionality.

## What a new character starts with (v0.0.61)

- **Clothes and inventory.** After character creation the inventory opens and the character is dressed at the same
  moments as in the original, also after leaving the Census and Excise Office (`CHARGEN-INVENTORY-LOCKED-60`,
  `CHARGEN-NO-STARTING-CLOTHES-60`).
- **Spells.** A new character knows the powers and abilities of its race, the spells of its birth sign and, since
  v0.0.61-dev3, the starting spells the original works out from its class and skills: a Breton mage under the Mage sign
  has 9 spells (10 before v0.0.76, with Feet of Notorgo, which the original refuses under a base Speed of 70), a warrior
  none. The class spells are chosen from the character as character creation builds it, and
  never later; the list is 12 rows in the game data and about 6 KB only while a character is chosen
  ([PLAYER-START-SPELLS-NOT-KNOWN-61](bugs/PLAYER-START-SPELLS-NOT-KNOWN-61.md); the rule in
  [MAGIC_EFFECTS.md](MAGIC_EFFECTS.md), "Starting spells").
- **The Magic window** (O) stays closed during the opening, as the original keeps it, until the courtyard ring; it is
  not yet seen in game after that point.

## Levelling

Since v0.0.59 the character levels up as in the original game. The rules are the original's, written
independently; OpenMW 0.51 is the reference used to check them (`files/data-mw/scripts/omw/playerskillhandlers.lua`,
`apps/openmw/mwgui/levelupdialog.cpp`, `apps/openmw/mwmechanics/npcstats.cpp`). Every number is read from your own
master file when the image is built (`levelup/settings.txt`, written by `tools/prepare_levelup.py`); nothing of the
game is kept in the source tree.

**Skills rise with use.** Each use adds the skill's own use value (the skill record's four values, one per kind of
use) divided by the progress the skill needs for its next point: (current value + 1) x fMajorSkillBonus (0.75) for a
major skill, fMinorSkillBonus (1.0) for a minor one, fMiscSkillBonus (1.25) for the rest, and x fSpecialSkillBonus
(0.8) when the skill belongs to your class's specialization. When the progress reaches the requirement the skill
rises by one, the game's "Your ... skill increased to ..." line shows and the skill-raise sound plays. A skill at
100 gains nothing.

| Use reported today | Skill | Kind of use |
| --- | --- | --- |
| Your blow lands | the weapon's skill, Hand-to-hand for fists | successful hit |
| You block a blow | Block | successful block |
| A blow hurts you | the armour skill of the piece it lands on, Unarmored for an empty slot | hit by an opponent |
| You jump (a tapped jump key counts as well as a held one) | Acrobatics | jump |
| A landing that hurts without knocking you down | Acrobatics | fall |
| A second of running on the ground (not sneaking) | Athletics | run one second |
| A second of swimming | Athletics | swim one second |
| A trainer's lesson | the skill trained (one point, its progress kept) | trainer |
| A persuasion in conversation (admire, intimidate, taunt, bribe) | Speechcraft | success or failure |
| A trade accepted in Barter | Mercantile | success, scaled by the share haggled (0 at the merchant's own price) |
| Making a potion in the alchemy window, eating an ingredient | Alchemy | create potion, use ingredient |
| The first read of a skill book | the book's skill (one point) | book |

**How long a raise takes.** The rates are the original's, so most skills rise slowly. A major skill at 35 needs
(35 + 1) x 0.75 = 27 progress, and a second of running gives Athletics 0.02: about 22 minutes of running for one
point (less for a skill of your specialization). A weapon hit gives its skill 1 (an axe 1.2): about 20 to 30 hits
for a major weapon skill in the thirties. Low misc skills rise fastest. `dbg levelup` shows each skill's progress.

**Effects on a skill.** The requirement and the cap of 100 are the skill's base, without its active effects (since
v0.0.76, as in the original): a skill under a Fortify still rises with use (an Icarian Flight scroll's Fortify
Acrobatics of 1000 no longer stops Acrobatics from training while it lasts), and the raise stays when the effect ends.
A Damage Skill lowers the skill until a Restore Skill gives it back. Training prices and checks read the base skill
against the governing attribute with its effects. `dbg levelup` shows each skill's base, and after it its value with
the effects while one moves it.

**Skill books.** Opening a skill book in the reader for the first time raises its skill by one, with the game's book
line before the usual "Your ... skill increased to ..." line, and the skill-raise sound (rule from OpenMW 0.53
`apps/openmw/mwworld/actionread.cpp`, the "book" source). It makes no difference where the book is read: where it
lies (E on it) or from the inventory (Read, or a double-click), so a book bought from a merchant, given, taken from a
container or picked up raises its skill the first time it is read from the pack (since v0.0.70; before, only a book
read where it lies did). The rise counts toward the level like any other, and the skill's own progress toward its
next point is kept. The book is remembered as read, also in the save (AWS4 feature 1024), whether or not its skill
could still rise, so reading it again, by either route and after a load, does nothing. A book whose own script takes
the use (a sealed letter that asks first) is not read, so it raises nothing. During a fight a book or scroll in the
pack is not read at all: the inventory shows the game's own line for it and stays open, and nothing rises; a book
lying in the world can still be read, so it can be picked up (since v0.0.70, as in the original). The list of skill
books and their skills is read from your master when the image is built (`levelup/books.txt`). Checked by `tests/aga_skillbooks_test.c` (the
real reader on both routes), `tests/aga_levelup_rules_test.c` (the rule) and `tests/aga_character_state_test.c` (the
mark through a save and load).

**The line stays.** The skill-raise line is held on screen for its first 3 seconds: a line that comes meanwhile (the
voice and hit lines of the same blow) waits and follows it. In a view with no strip under it (the third-person and
idle cameras) the line shows over the bottom of the view.

The other uses of the original wait for their part of the game; until then `dbg levelup use SKILL [N [TYPE]]` raises
any skill by the same rules. Where each will report:

| Use | Skill | Waits for |
| --- | --- | --- |
| Casting a spell | the spell's school | spell casting (today only the test casts) |
| Using or recharging a magic item, casting on strike, making one | Enchant | casting from items, recharging, the enchanting window of your own |
| Picking a lock, disarming a trap | Security | lockpicks and probes: a successful pick or disarm trains it (since v0.0.70; [GAME_FORMULAS.md](GAME_FORMULAS.md)) |
| Not being noticed while sneaking, picking a pocket | Sneak | the detection rule and pickpocketing |
| Haggling a better price | Mercantile | an offer you can change: every accepted trade already reports its use, scaled by the share haggled, and Barter takes the merchant's own price today, so it adds nothing yet (as in the original) |
| Repairing with a hammer | Armorer | in since v0.0.70: a successful repair with a hammer or tongs from the inventory trains it (a merchant's repair trains nothing) |
| Ranged hits | Marksman | bows, crossbows and thrown weapons in combat |

**Level progress.** Every rise of a major or minor skill adds iLevelupMajorMult or iLevelupMinorMult (1) to the
level progress; misc skills add nothing. Every rise also counts for the skill's governing attribute
(iLevelupMajorMultAttribute, iLevelupMinorMultAttribute, iLevelupMiscMultAttriubte) and for its specialization. When
the level progress reaches iLevelupTotal (10), the game's "You should rest and meditate on what you've learned."
shows. The Stats window (P) shows the level progress as a bar under the level.

**The level-up box** opens when a rest (T, Rest) runs its full length with the level-up due
([RESTING.md](RESTING.md#the-level-up-after-a-rest)); `dbg levelup rest [HOURS]` does the same without the window.
The box shows the level's picture (by how your
raises split over combat, magic and stealth, as the original picks it), "You have ascended to Level N", the level's
own sentence (from the install's Morrowind.ini when it has one, else the game's general line), the three gold coins,
and the eight attributes with their multipliers: x2 to x5 by the number of raises of each attribute since the last
level (iLevelUp01Mult .. iLevelUp10Mult). Click an attribute (or press 1 to 8) to place a coin on it; click it again
to take the coin back; a fourth pick replaces the last. Fewer coins are given when fewer than three attributes are
below 100. OK (or Enter) is accepted only with every coin placed. The level-up music plays when the box opens.

On OK each picked attribute rises by its multiplier (at most 100), the level rises by one, health (maximum and
current) grows by a tenth of Endurance (fLevelUpHealthEndMult, after this level's raise), the level progress drops by
iLevelupTotal (any extra carries over) and the attribute and specialization counts start again. The raised stats are
your character's own, so the combat rolls ([COMBAT.md](COMBAT.md)), fatigue and the Stats window use them at once.

**Saved.** Each skill's progress, the level progress and the counts travel with the save (save format AWS4 feature
64; older saves load with all of it at 0).

**Debug route** (`dbg levelup`, also `dbg skill progress`; saved like play):

| Command | What it does |
| --- | --- |
| `dbg levelup` | level, level progress, each attribute's raises and multiplier, every skill's base value, progress and requirement (and `(modified N)` while an effect moves it) |
| `dbg levelup use SKILL [N [TYPE]]` | N uses of a skill (name, its start, or 0..26) by the rules above; TYPE 0..3 the kind of use; prints the skill's base, its progress and the level progress (and `(modified N)` while an effect moves it) |
| `dbg levelup raise SKILL [N]` | N rises of a skill, as if by use; prints the same line |
| `dbg levelup book ID` | a skill book's first read by its record ID (its skill +1, once), without opening the reader |
| `dbg levelup read REF` | opens the reader on a placed book of this map by its reference, as E on it does; since v0.0.76 only from within the use reach of the book (the activation distance, more with Telekinesis), else refused with the distance; the assisted lane (`dbg lane assisted`) makes no check and says so |
| `dbg levelup check` | the level-up box, when it is due |
| `dbg levelup rest [HOURS]` | rest HOURS (default 8), then the level-up box when it is due |
| `dbg setlvl N` (also `dbg setlevel`) | the level, 1 to 83, as the game's SetLevel sets it, plus the health each level-up between gives (Endurance x fLevelUpHealthEndMult a level; taken off again going down); no attribute is raised, since which three a level-up raises is the player's choice; alone: a list box to type the level in |
| `dbg restorestats` (also `dbg restore stats`, `dbg stats restore`) | health, magicka and fatigue back to their maximum |
| `dbg maxstats` (also `dbg maxstat`) | every attribute and skill to 100 and the level to 83, then health, magicka and fatigue worked out again by the character builder's own rules (health (Strength + Endurance) / 2 plus each level's gain, magicka Intelligence x the race's and birthsign's multiplier, fatigue Strength + Willpower + Agility + Endurance) and full |
| `dbg setattr NAME VALUE [NAME VALUE ...] [uncapped]` (also `dbg setattribute`, `dbg settattr`) | (v0.0.73) the base value of one or more attributes, each by the original console's own line on the player (`player->SetStrength VALUE` and the rest: the base set, its modifier and damage cleared); then what the original works out from it: Intelligence moves the magicka maximum (Intelligence x the race's and birthsign's multiplier), Strength, Willpower, Agility and Endurance the fatigue maximum (their sum), each current kept at its share of the old maximum; health is not touched. NAME is the full name, the short name (`str`, `int`, `wil`, `agi`, `spd`, `end`, `per`, `lck`) or the number 0 to 7, in any case; VALUE is a whole number from 0 to 100, or up to 255 with the word `uncapped` at the end (OpenMW 0.51's SetStrength clamps nothing; 255 is the most the fight keeps). Every pair is checked before any is set, so a refusal (an unknown name, a value out of range, a name given twice, a fight going on) sets nothing. Alone, `dbg setattr` opens the DEBUG MODE ATTRIBUTE SETTING MENU, a list box in the console font with the eight attributes (base value, short name, number, modified value) and the magicka and fatigue under them: each row sits between two triangles, and Left/Right or a click on a triangle sets that attribute one lower or higher (0 to 100) the same way, the menu staying open; typing filters the rows by name, short name or number; Enter opens a box to type the value in (as `dbg setlvl`'s), and the menu comes back after it |

The level cap of 83: the original and OpenMW 0.51 have no cap of their own (SetLevel takes any level and changes
nothing else); 78 is the highest level the levelling reaches by skill use (the ten major and minor skills from 30 and
15 to 100 are 775 raises, ten a level) and 83 counting the skill books. Each of the three prints the sheet before and
after on the console. `dbg setattr` prints one line per attribute (its base and modified value before and after, and the
magicka or fatigue it moved), and its last line is `dbg setattr: OK, N set (...)` or `dbg setattr: REFUSED: ...`, so a
scripted run reads whether it took. Tests: `tests/aga_levelup_rules_test.c`, `tests/aga_console_test.c`.

**Seen in play** on the v0.0.67-dev3 image (19 November 2026, 32 MB of Fast RAM in the emulator, a Nord Barbarian with
the Steed's +25 Speed, set to level 40, on the Bitter Coast, walking): `dbg levelup raise Axe 10` gave "Your Axe skill
increased to 55." with the rest line and a full level progress (10 of 10); the Stats window showed level 40 with its
bar full. A 12-hour rest cut after 9 hours opened no box and left the level at 40 (the level-up stays due). The next
full 12-hour rest opened the box with "You have ascended to Level 41", the level's sentence, three coins and the
level-up music; Strength carried the multiplier x5. With coins on Strength, Speed and Endurance: Strength 60 to 65,
Speed 50 to 51 (76 with the Steed's 25), Endurance 50 to 51, health 250 to 255 (a tenth of Endurance 51), level
progress back to 0 of 10. The same values showed in the Stats window and the console after a map change and back, after
a quicksave and after loading it; the save list names the level (L41). Open: the Stats window draws the Speed value
near-black and the birthsign icons brown from the start of a game until a save is loaded, while the numbers are right
([STATS-WINDOW-COLOURS-UNTIL-LOAD-67](bugs/STATS-WINDOW-COLOURS-UNTIL-LOAD-67.md)); a new game through character
creation was not checked.

As in the original, the box has no cancel: Esc does nothing, the box stays until every coin is placed and OK is
pressed. Only the console key (a debugging aid) closes it; the level-up then stays due and the next rest opens the box
again. Not yet: jail time comes with that part of the game.
