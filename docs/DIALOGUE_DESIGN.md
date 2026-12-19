# Dialogue: design (topics, conditions, choices, disposition, journal)

_Last updated with AmiWind v0.0.75-dev3 (18 December 2026)._

<!-- contents start -->
## Contents

- [The game's data, measured](#the-games-data-measured)
- [What OpenMW 0.51 does (the rules we follow; our own code)](#what-openmw-051-does-the-rules-we-follow-our-own-code)
- [Plan](#plan)
  - [1. Build time: the dialogue table (tools/dialogue_lut.py, id1/dialogue.lut, AWDL1)](#1-build-time-the-dialogue-table-toolsdialogue_lutpy-id1dialoguelut-awdl1)
  - [2. Run time: one conversation](#2-run-time-one-conversation)
  - [3. The window](#3-the-window)
  - [4. Saves](#4-saves)
- [The two cheap fixes first](#the-two-cheap-fixes-first)
- [Order of work](#order-of-work)
- [Built so far](#built-so-far)

<!-- contents end -->

Status (DIALOGUE-57, updated for v0.0.61-dev3): the table, the first-match reader, the window, result scripts, choices,
disposition and persuasion (Admire, Intimidate, Taunt, Bribe) are built and run since v0.0.57 and v0.0.58; the
services open from the conversation. The open parts, row by row with their proof, are in
[DIALOGUE_FEATURES.md](DIALOGUE_FEATURES.md). This note is the design they were built from, so that the 32 MB Fast
machine keeps only a small index in memory; the sections "Plan" and "Order of work" are kept as written, and "Built
so far" at the end says what was done. Before the dialogue window the game ran the greetings and the voice lines (the
NPC voice table, docs/NPC_VOICE_TABLE.md), the compiled game scripts with MessageBox and the journal calls
(docs/MWSCRIPT_BYTECODE.md), the earned journal book (docs/WORLD_MAP_AND_JOURNAL.md), the Talk prompt and its rule
(engine/aga/src/aw_talk.c).

## The game's data, measured

Morrowind.esm, read in a container (the same reader as tools/greeting_lut.py), 30 October 2026:

| Kind | Topics (DIAL) | Responses (INFO) | Response text | Conditions | Result script source |
| --- | --- | --- | --- | --- | --- |
| Topic | 1,698 | 13,082 | 2.37 MB | 15,801 | 426 KB |
| Greeting | 10 | 3,025 | 339 KB | 4,352 | 74 KB |
| Voice | 8 | 4,614 | 127 KB | 4,257 | 64 KB |
| Persuasion | 10 | 483 | 31 KB | 425 | 10 KB |
| Journal | 632 | 2,489 | 391 KB | - | - |
| **All** | **2,358** | **23,693** | **3.25 MB** | **24,835** | **573 KB** |

The longest response is 512 bytes. Speaker filters: 11,594 responses name one actor, 4,756 a race, 2,223 a class,
2,287 a faction, 2,436 a cell. The biggest topics: "latest rumors" with 266 responses, "Service Refusal" with 256.
Condition kinds (the SCVR type letter, OpenMW's selectwrapper.cpp order): journal 8,212, function 5,486, global
4,746, not-local 2,593, dead 1,258, item 1,048, not-id 427, local 358, not-class 237, not-race 189, not-cell 142,
not-faction 139.

None of this fits in memory as it is (3.8 MB of text and scripts against 32 MB in all), and almost none of it is
needed at once: one conversation reads one actor's topics.

## What OpenMW 0.51 does (the rules we follow; our own code)

Read in the amiwind-openmw:0.51.0 image, apps/openmw/mwdialogue/:

- **First match** (filter.cpp `Filter::search`, `list`): a topic's responses are tried in the data's order; the first
  that passes the actor tests, the player tests, every condition and the disposition test is the answer. When some
  response failed **only** on disposition, the answer comes from the topic "Info Refusal" instead.
- **Disposition** (`testDisposition`): the actor's derived disposition must be at least the response's. Creatures
  skip the test. Service refusals invert it.
- **Greeting** (dialoguemanagerimp.cpp `startDialogue`): the ten Greeting topics in order; the first that has a
  matching response (no Info Refusal fallback) opens the conversation; its result script runs; the topic names found
  in its text become known to the player (`addTopicsFromText`, keyword search over the text).
- **The topic list** (`updateActorKnownTopics`, `getAvailableTopics`): a topic shows when the player knows it AND
  this actor has an answer for it; sorted by name without case. A topic whose answer is already in the journal
  shows as exhausted (greyed), unless its answer leads to a topic the player does not know yet.
- **A topic chosen** (`executeTopic`): the answer's text (with %PCName style defines filled), its result script, the
  journal's topic page gets the response, the topics named in it become known.
- **Choices** (`questionAnswered`, `addChoice`): a result script's `Choice "text" n` lists its options as rows at the
  end of the conversation text; the player's pick sets the Choice condition and the same topic is searched again from
  its first answer with every filter; no topic and no Goodbye while a choice is open.
- **Persuasion** (`persuade`): admire, intimidate, taunt, bribe 10/100/1000; the mechanics manager's formula
  (`getPersuasionDispositionChange`) gives success, a temporary and a permanent change; the answer is the topic
  "<Kind> Success/Fail".
- **Goodbye**: a result script's `Goodbye` ends it; the dialogue then shows only Goodbye.

## Plan

### 1. Build time: the dialogue table (tools/dialogue_lut.py, id1/dialogue.lut, AWDL1)

The same method as the voice table, which already compiles the greetings this way (tools/greeting_lut.py):

- **Static filters are decided at build time.** For each Topic response, the tests that read only the speaker's
  record (actor id, race, class, faction and rank, sex, NotId/NotRace/NotClass/NotFaction, cell when the speaker
  stands in one cell only) are evaluated for every NPC record. A response that can never be said by an NPC is not
  listed for it.
- **Per NPC record: its topic list.** The topics this NPC can ever answer, each with the ordered list of its
  candidate responses (shared between NPCs with the same list, as the voice table shares its lists). On disk; one
  row read when a conversation opens.
- **Run-time conditions** (globals, locals, journal, items, the dead, the player's stats and faction, disposition,
  Choice, Random) become the voice table's 8-byte condition records with its opcode table (the same functions,
  `SCVR_FUNCTIONS` in src/mwad/npc.py, `AW_GLUT_*` in engine/aga/src/aw_glut.h); new functions get new opcodes there,
  so greetings, voice lines and topics share one evaluator.
- **Result scripts** are compiled by the game-script compiler (tools/mwscript/) into the same bytecode as the
  object scripts, each as a small program with its own string table; on disk, loaded when the response is said.
- **Texts** stay on disk in one block, Latin-1, the defines (%PCName, %Name, ...) filled at run time.
- **Hyperlinks**: the topic names found in each response are listed at build time (a few topic numbers per
  response), so the engine never searches text for keywords.
- **Journal**: every quest's entries (2,489) with their index, the quest's name and the Finished/Restart flags; the
  book reads them by quest and index.

Expected sizes (to be measured by the tool, in its report): text 3.25 MB and compiled result scripts about 0.3 MB
on disk; the resident index about 30 KB: 2,358 topic names' offsets and lengths (8 bytes each, 19 KB), the known
topic set (2,358 bits, 295 bytes, saved), the per-NPC row offsets (4 bytes each for about 2,700 NPC records,
11 KB). Everything else is read per conversation and freed when it ends: one NPC row (a few hundred bytes), the
condition records and the texts of the responses that are tried (a topic's list, usually under 2 KB).

Measured in v0.0.57 (the tool's report on the real master): 26.6 KB resident with the factions and the disposition
settings in the table (the image step's budget is 32 KB), 17,613 table entries and 28,954 run-time conditions once
script locals are named by slot, 3.5 MB on disk; a conversation reads 34.5 to 53.6 KB and frees it at Goodbye.

### 2. Run time: one conversation

1. E on a talkable actor (aw_talk.c) opens the dialogue window and reads the NPC's row.
2. Greeting: the voice table's greeting (already the first match) is said and shown.
3. The topic list: the NPC's topics that the player knows, each checked with the first-match rule (the conditions
   of its candidates evaluated in order until one holds; disposition last, Info Refusal when only that failed).
   About 30 to 100 topics per NPC, each a few condition records: a few milliseconds on a 68040.
4. A topic chosen: its answer's text, its result script (the existing interpreter, with the host calls for Choice,
   Goodbye, AddTopic, ModDisposition, Journal, and the rest the scripts already use), the named topics marked known,
   the journal's topic entry.
5. Choice: buttons in the window, the pick sets the Choice value, the topic is searched again.
6. Persuasion: a sub-list in the window, OpenMW's formula with the game's GMSTs (fPersMod, fLuckMod, fRepMod,
   fLevelMod, fBribe*Mod, iPerMinChance, iPerMinChange), the answer from the Persuasion topics.
7. Goodbye or Escape closes it; the row and the read responses are freed.

Disposition: the NPC record's base, plus the derived terms OpenMW adds (same race, faction, personality,
reputation, crime), plus the conversation's temporary and permanent changes, which are saved per actor in the
actor state table (aw_actorstate.c).

### 3. The window

The console-font list box of the settlement list (engine/aga/src/aw_listbox.c, aw_listbox_rules.c): the topic list
with search as you type, Up/Down/Enter and the mouse, drawn over the game (the paused view kept, no redraw cost).
Beside or above it a text pane for the answer (the existing dialogue text wrapping, docs/DIALOGUE_AND_WAIT.md
"Dialogue display"), and a row of buttons for choices and persuasion. A greyed (exhausted) topic is drawn dimmer.
The box component gains: a second column (the text pane), an item colour per row, a button row. dbg weapon and
dbg gear use the same component.

### 4. Saves

The known topic set (295 bytes), the actors' disposition changes (in the actor records), the journal entries
earned (already saved), the topics' journal pages (a bit per response said that leads to the journal).

## The two cheap fixes first

- **TALK-PROMPT-NOT-TALKABLE-54**: already fixed in v0.0.55 by TALK-PROMPT-RULES (engine/aga/src/aw_talk.c: the
  prompt and E share one rule; dead, hostile, knocked down or without anything to say: no talk; tests/aga_talk_test.c).
  The register entry is closed with that.
- **NPC-GREETING-PICK-33**: the conversation greeting already takes the first match in the voice table
  (tools/greeting_lut.py, the engine's AW_Glut*). What is left is the build-time fixture `greeting_fixture` in
  src/mwad/npc.py, which picks one approach line per NPC for the older per-NPC fields (aw_voice / aw_line) with the
  highest disposition threshold at 50. Changing it to the first match changes those fields in every NPC placement,
  which re-keys the NPC and CHIM world stages (a whole-world rebuild for a fallback field the voice table overrides
  wherever it has a row). Proposal: change it together with the next change that rebuilds the world anyway, not
  alone.

## Order of work

1. tools/dialogue_lut.py with its report (the sizes above, measured) and tests on a synthetic master; the image step
   beside the voice table's.
2. The engine reader and the first-match search with the shared condition evaluator; a native test against the
   tool's own answers for a few NPCs (as tests/test_ambient_lut.py does).
3. The window on the list box; the use key ("E: Talk") opens it; greeting, topics, answers, Goodbye.
4. Result scripts and choices on the existing interpreter.
5. Disposition and persuasion; the journal entries of every quest.
6. A/B with headless OpenMW 0.51 for a few NPCs (the same topics, the same answers), and FS-UAE pictures at 32 MB
   Fast.

## Built so far

**1. The table** (`tools/dialogue_lut.py`, `id1/dialogue.lut`, AWDL1; the image step runs right after the voice
table's and checks that its NPC rows are the voice table's). Measured on Morrowind.esm, 30 October 2026:

| Part | Size | When it is in memory |
| --- | --- | --- |
| Topic rows (1,708 topics: 1,698 Topic, 10 Persuasion), NPC row offsets (2,673), fixture | 24.8 KB | the whole session |
| Globals (23) and names (1,243) the condition records name, with their strings | 25.0 KB | while a conversation is open |
| One conversation's buffer (that, the NPC's row, every candidate answer and its conditions) | 34.5 KB median, 53.6 KB at most (Eno Hlaalu, 747 answers) | while it is open (budget 80 KB) |
| Rows (1,835 distinct; 40 topics per NPC on average, 258 at most), lists, 14,901 entries, 22,482 conditions, 36,817 links, 632 quests with 2,489 journal entries, 263 KB of result scripts, 2.06 MB of texts | 3.5 MB | on disk, read as needed |

The table takes 16 s on 8 cores. The image step refuses a table past the budgets (32 KB resident, 40 KB of names,
80 KB per conversation). Topics are listed by name without case; a topic's answers keep the data's order, cut after
the first that has no run-time condition; Choice is a run-time condition here (the greeting fixes it to "no choice
open"). Result scripts are stored as their source for now (step 4 compiles them). Hyperlinks: the Topic names an answer's text
names, longest first, not inside a word, each once.

**Links in the text (v0.0.62).** OpenMW 0.51's keyword search (keywordsearch.cpp) finds a topic name where it starts
the text or follows a space, tab, line break, quote, `(` or `[`; it checks nothing at the name's end, and the longest
of overlapping names wins. OpenMW searches only the topics in the current topic list, so a short name inside a longer
word rarely shows. The builder searches every topic once for the whole table, so it adds one rule of its own: a name
must also end the word (no letter or digit right after it), except a plural "s" (a possessive "'s" ends the word
anyway). A short topic such as "plan" is therefore never lit inside "Plantation", whatever the list holds, while
"Plantations" still links "Plantation". Measured over every response of the three masters (36,825 texts, 2,098
topics): without the end rule 79,265 links, with it and no exception 72,524, so 6,741 removed. The largest groups:
the plural "s" 2,898 (guards, outlanders, needs, plans, scrolls: real links in another form, so "s" is allowed),
"ed" 990 (reported, enchanted), "l" 625 ("Shal" in "shall"), "ing" 462 (talking), "guard" 148 ("wraith" in
Wraithguard), "her" 113 ("rat" in "Rather"), "ful" 101 (faithful), then a long tail; "plan" alone sat inside
"Plantation(s)" 60 times, "planting", "planning", "plant" and "plane" over 160 times. Only "s" is on the allow-list;
the other endings change the word and stay unlinked. With the allow-list: 75,200 links, 4,065 removed. In the
window a found name is drawn and answered as a link only while its topic is in the topic list (the topics the
player knows that this speaker answers), as in OpenMW. A click on a link, or Enter on the link chosen with the arrow
keys, asks that topic exactly as choosing it in the list does; nothing is asked after Goodbye or while a choice is
open. A topic an answer names becomes known only when this speaker answers it. `tests/test_dialogue_links.py` checks
every dialogue text of the three masters (with the tester's own data): each link is a whole-word topic name.

**Topic colours (v0.0.62).** As OpenMW's optional topic colours: a topic whose current answer is written for this
speaker alone (the answer names the actor) is drawn blue (0.45, 0.5, 0.8), and a topic with nothing new left (its
answer is already on the journal's topic page and every topic it names that this speaker answers is known) grey
(0.3); the speaker-specific colour wins. One switch: Options > Prefs > Topic colours, the console word
`aw_topic_colours` (`dbg ui topiccolours`), the setting `aw_dialogue_topic_colours`. On by default here; OpenMW ships
it off. Links in the text keep the one link colour.

**2. The engine reader and first match** (`engine/aga/src/aw_dial.c`). A conversation reads the NPC's row and its
candidates into one buffer; the answer to a topic is the first candidate whose conditions all hold; when none holds
but one failed only on its disposition test, the answer comes from "Info Refusal". The condition records are tested by
the voice table's evaluator (`aw_glut.c AW_GlutCond`, now shared: greetings, voice lines and topics), which also reads
the open Choice. `tests/test_dialogue_lut.py` checks the engine against the tool's own answers (synthetic data; and on
Morrowind.esm, 11,135 answers of 32 NPCs matched).

**3. The window** (`engine/aga/src/aw_dialwin.c`). Talk (E) on an NPC with a dialogue row opens it with the
greeting (an NPC without one keeps the greeting as a subtitle); `dbg npcs talk [ID]` opens it with the nearest such
NPC, for checks. On the right: the topics the
player knows that this NPC answers (an answer or a refusal; OpenMW's getAvailableTopics), by name, with search as
you type, Up/Down, Enter and the mouse. On the left: the conversation, each chosen topic's name over its answer
(PgUp/PgDn or the wheel scroll it). The topics an answer names become known. Goodbye (the button, Escape or F10)
ends it. A new character knows the topics the census captain's answers add (their AddTopic calls, read from the
data: nine on Morrowind.esm). When this step was written, result scripts, choices, disposition changes and
persuasion were still to come; they are in since v0.0.57 and v0.0.58 (see the paragraphs below and
[DIALOGUE_FEATURES.md](DIALOGUE_FEATURES.md)).

**The window's keys and layers (v0.0.61).** Tab moves the keys between the topic list and the conversation; the pane
that has them is framed. In the list, Up and Down move the highlighted topic or answer and Enter picks it; in the
conversation, the arrow keys step through its links (the current one on a band) and Enter asks it; PgUp and PgDn
scroll it (v0.0.62). The answer the player picks from
a choice is shown as the player's line, in the same heading style as a picked topic.

**Choices (v0.0.62, DIALOGUE-CHOICES-62).** A result script's `Choice "text" n ...` shows its options as rows in the
conversation text under the answer, in the link colour, as the original and OpenMW 0.51 show them. A click on a row,
or the arrow keys (the current row on a band) and Enter, picks it; typed letters never pick a row (the topic list's
search used to match a typed letter against the options). Until a row is picked, the topic list is dimmed and
refused, the links ask nothing, and Goodbye and Escape do not end the conversation (OpenMW: no topic, no exit while a
choice is open). The pick sets the Choice value and the same topic is searched again from its first answer with
every filter, as OpenMW's `questionAnswered` does: a roadside robber's pay row pays only when the player carries the
gold (another answer says he has not got it), and the refusal row leads to the fight. `tools/dialogue_choices.py`
checks every Choice of the masters branch by branch and writes `docs/dialogue-choices.json`: on Morrowind.esm, 2,005
of 2,043 branches reach an answer whose filters the runner reads; the rest are listed there with the reason.

The window stands on a plain
black screen with no status bars behind it, and the messages a conversation raises (an item or gold received, a
journal update, a script's message box) are drawn over it. A result script's disposition change (for example the
ring's reward) shows on the bar at once, as in OpenMW (Fargoth's ring: 40 to 90, +50 as the original data gives). An
answer that gives or takes an item writes "... has been added to your inventory" or its removal line into the
conversation, as the original does. Moving the mouse pointer with the arrow keys is not in.

**Live state (v0.0.57 rc1).** The conditions read the game as it is, through the script host: journal indexes,
dead counts, the player's items, globals, the speaker's script locals (the table names each local by its slot in
the speaker's script, read by the script compiler's own declaration rule), the player's faction ranks and expelled
marks, and the character's level, sex, attributes and skills. Measured on Morrowind.esm before this: 9,775 of the
22,482 run-time conditions read a fixed start value and 1,814 could never pass. Still the start value: SameRace,
SameSex, RankRequirement and the rest of the player's state the engine does not keep yet.

**Rank requirements (v0.0.58).** RankRequirement reads the speaker's faction's requirements for the player's next
rank from the table's last section (format version 3: per faction its two favoured attributes, seven favoured skills
and, per rank, the two attribute values, the two skill values and the faction reputation; 112 bytes a faction, on
disk). The answer is 1 when the attributes and the best two favoured skills meet them, 2 when the faction reputation
does, 3 for both, 0 at the last rank. The engine keeps one faction's row (112 bytes) between reads.
FactionRankDifference is the player's rank in the speaker's faction (-1 when not a member) minus the speaker's.

**The disposition bar (v0.0.57 rc1).** Across the top of the window, blue, with its number: the NPC's disposition
toward the player as OpenMW works it out (MechanicsManager::getDerivedDisposition, our own code): the NPC's own
(its record, with the scripts' changes) plus the same-race bonus, the player's Personality, the faction term (its
reaction toward the player's factions, by rank) and the crime level, with the game's own settings (fDisp*) and
faction reactions, which the table now carries. OpenMW has no reputation term; disease and a drawn weapon were read
later (DIALOGUE-COMPLETE-58), and a Charm on the NPC since v0.0.72 (DIALOGUE-DISPOSITION-CHARM-ZERO-67). Every
Disposition test of the conversation reads this value. Read only: persuasion comes later.

**The right column as the original's (v0.0.68).** Since v0.0.68 the talk window's right column is laid out as the
original's (OpenMW 0.51 DialogueWindow::updateTopicsPane and updateDisposition, our own code), in the console font:
the speaker's name on the window's top bar (the original's title bar with the name in the game's header font, drawn as
the inventory, map and magic windows draw their titles, with a thin line along its bottom edge; the conversation text and the column stay in the console
font); the disposition bar on top of the column, with "N/100" on it, for a person only (a creature has none); then the
special entries, each only when the speaker offers it, in the original's order: Persuasion (a person only), Barter,
Spells, Travel, Spellmaking, Enchanting, Training and Repair, their words from the game settings (sPersuasion,
sBarter, sSpells, sTravel, sSpellmakingMenuTitle, sEnchanting, sServiceTrainingTitle, sRepair); then a separator
row (an empty row of its own, one row's height, with the line across its middle; the arrows step over it and a click on
it does nothing); then the topics; Goodbye at the bottom. The search line (type to find a topic) stays under the bar. The
conversation text on the left now starts on the bar's row, two rows more than before. Companion Share, the
original's last entry, is offered since v0.0.70 (below). The entries' order and the separator rule run as native tests
(tests/aga_dial_links_test.c); the change adds no memory (the column is drawn from the list the window keeps).

**Companion Share (v0.0.70).** The original's rules as OpenMW 0.53 keeps them, written as our own code. A person or
creature whose script declares the variable `companion` and holds it not 0 shows Companion Share (the game's
sCompanionShare) as the last special entry, after the services (mwgui/dialogue.cpp 619-620, 883-895); the entry is
asked again whenever the column is made, so a result that sets it (Calvus Horatius' contract) offers it at once. In the
three masters three scripts declare it: Calvus Horatius' Mercenary_Calvus (Tribunal), the pack rat's packrat (Tribunal)
and the Good Beast's beastbearScript (Bloodmoon). Choosing the entry asks no service refusal (dialogue.cpp 441-442); the
conversation ends and the share opens on the next frame, on the container window (the strip of the loot and container
windows): the companion's things on the first side, the player's on the second, a thing moved either way with no theft.
The companion's side is its actor record, the store its scripts' AddItem, RemoveItem and GetItemCount use (gold: what it
carries beyond its record's barter gold, which OpenMW keeps out of the inventory, npc.cpp 376); a thing no row of its
record names is kept for it beside the record (the merchants' kept list), and both are saved with the game. The title
row shows the companion's load on the inventory's burden bar (Strength x 5, npc.cpp 1002-1010, creature.cpp 571-575)
where a container shows Take All. While its script declares `minimumprofit` (Mercenary_Calvus), every thing put in adds
its value x the count and every thing taken out takes it off (companionitemmodel.cpp 8-58), the name line shows "Profit
Value N" (sProfitValue; in red below 0, an AmiWind cue), and closing the share with the profit below 0 asks the game's question
(sCompanionWarningMessage) with its two buttons (sCompanionWarningButtonOne and Two): the first lets the mercenary quit
and closes the share (his script then ends the contract), the second goes back to the share (companionwindow.cpp
193-216). A companion with no conversation opens its share at once when talked to (dialogue.cpp 495-503). The words are
the game's own (Tribunal's and Bloodmoon's game settings, levelup/settings.txt; a base-game build shows the English).
Differences from the original, by design or still to come: the conversation does not resume after the share closes
(talk again to go on); the companion does not put on what it is given (MWSCRIPT-ADDITEM-NO-EQUIP-68); a summoned
thing is not refused (no actor carries one here yet). Cost: nothing resident while closed; an open or a move reads
the companion's record and the item names as a container's take does; the variables' slots come from the script
table's names once per script (8 kept). Native tests: tests/aga_dial_links_test.c (the entry), tests/aga_container_strip_test.c (the profit and the
question), tests/aga_container_strip_open_test.c (the strip as a share), tests/test_actorstate.py (the companion's
things), tests/test_levelup.py (the words), tests/test_companion_share.py (the wiring).

**Defines (v0.0.57 rc1).** %PCRank and %NextPCRank (the player's rank in the speaker's faction, rank 0 when not a
member, as OpenMW; "%" when the speaker has none; the rank names from the table) and %Cell (the player's place, as
the HUD names it), besides the speaker's and the player's defines filled before.
