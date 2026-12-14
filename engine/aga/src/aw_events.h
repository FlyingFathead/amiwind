/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg events (DBG-GAME-EVENT-LINES-73): while it is on, the game's own changes of its state print as console lines
 * with their record ids, so a test or a quest macro reads what the game did (the console log, AWCTL:console.log in a
 * session) instead of guessing it from the screen:
 *   Event: Journal updated (id: QUEST, index N)            a Journal command dated an entry (the game's own notice
 *                                                           "Your journal has been updated." comes with it)
 *   Event: Journal notice (text: TEXT, shown)              that notice as it was put on the screen (aw_dialwin.c
 *                                                           journal_updated; "not shown yet": a held notice shows first)
 *   Event: Journal entry (id: QUEST, index N, text: TEXT)  the entry as the journal book's page reads it (its text
 *                                                           defines filled, whole, on one line; "(cut)" at the end when
 *                                                           longer than a console line holds)
 *   Event: Quest status (id: QUEST, name: NAME, active)    the quest's row in the journal's quest list after the entry:
 *                                                           active or finished, as the book replays the marks ("no name:
 *                                                           not in the quest list" for a quest the list leaves out)
 *     (the four journal lines are the journal chain of DBG-AUTODIALOGUE-73: a topic whose answer runs Journal gives the
 *     notice, the update, the page's entry and the quest's row, in that order, each a line a batch's waitfor can hold
 *     on; the quest kind's finished or restarted line comes before the status line)
 *   Event: Journal index set (id: QUEST, index N, was M)   SetJournalIndex (no entry, no notice in the original)
 *   Event: Quest finished (id: QUEST, index N)             the dated entry is marked finished in the journal table
 *   Event: Quest restarted (id: QUEST, index N)            ... marked restart
 *   Event: Topic added (id: TOPIC)                         a topic joined the known list (AddTopic, a link heard)
 *   Event: Item added (id: ITEM, count N, now M)           the player's inventory count of ITEM rose by N to M
 *   Event: Item removed (id: ITEM, count N, now M)         ... fell by N to M
 *   Event: Bounty changed (now N, was M)                   the crime level (SetPCCrimeLevel, ModPCCrimeLevel, a crime)
 *   Event: Reputation changed (now N, was M)
 *   Event: Faction rank changed (id: FACTION, rank N, was M)   -1: not a member (joined, raised, lowered, left)
 *   Event: Faction reputation changed (id: FACTION, now N, was M)
 *   Event: Faction expelled (id: FACTION)
 *   Event: Faction expulsion cleared (id: FACTION)
 *   Event: Spell added (id: SPELL, actor: ID)              ID "player" for the player
 *   Event: Spell removed (id: SPELL, actor: ID)
 *   Event: Global set (id: GLOBAL, value V, was W, script: SCRIPT)   a script's set of a global (the game's clock
 *                                                           globals the engine moves itself are not script sets)
 *   Event: Death (id: ACTOR, reference R)                  an actor's record died (every path: a blow, a spell, a
 *                                                           fall, a script's health, a debug kill)
 * Each line is written at the one place where the game makes that change (aw_mwhost.c host_journal_set and the known
 * topics, aw_dialwin.c journal_updated for the notice, aw_state.c item_set, aw_pcstanding.c, aw_actorstate.c AW_ActorKill and its spell changes, aw_mwvm.c's global
 * set), through a hook pointer that is set only while the feed is on: off (the default, not saved, kept across New
 * Game and loads like the other debug switches) leaves every pointer NULL, so the game runs exactly as without it. The
 * lines only read: they never change the game. A load of a saved game, the New Game reset and the save import change
 * the state without these places, so they print nothing; ids are the ones the engine keeps (items folded to lower
 * case, as the original compares ids without case).
 * Sounds: no line carries a sound id, because none of these places plays one. The original plays no sound for a
 * journal, topic, standing, spell or global change (OpenMW mwdialogue/journalimp.cpp shows the message box alone; its
 * script commands play sounds only in mwscript/soundextensions.cpp and the Drop command). An item's pick-up and
 * put-down sounds (OpenMW mwworld/class.cpp defaultItemActivate, mwgui/inventorywindow.cpp) are not played by the
 * engine yet (SFX-ALL-MAPPED-73); a drink's, a meal's, a plant pick's and a light going out are, after the item line,
 * at their own places; a death's sounds are its animation's sound keys, later than the death.
 * Pure declarations: the hooks live in the files above, the switch and the printing in aw_events.c (engine only). */
#ifndef AW_EVENTS_H
#define AW_EVENTS_H
#include <stdint.h>

#define AW_EV_JOURNAL 1u
#define AW_EV_QUEST 2u
#define AW_EV_TOPIC 4u
#define AW_EV_ITEM 8u
#define AW_EV_BOUNTY 16u
#define AW_EV_FACTION 32u
#define AW_EV_SPELL 64u
#define AW_EV_GLOBAL 128u
#define AW_EV_DEATH 256u
#define AW_EV_KINDS 9
#define AW_EV_ALL 511u

/* the kinds on (0: the feed is off) */
extern unsigned aw_events_mask;
/* aw_mwhost.c's hooks (NULL while off): HOW 0 a Journal command dated QUEST's entry at INDEX (the notice), 1 a
 * SetJournalIndex moved the kept index from WAS to INDEX; a TOPC row joined the known topics */
extern void (*aw_event_journal)(const char *quest,int32_t index,int32_t was,int how);
extern void (*aw_event_topic)(int row);
/* aw_dialwin.c's hook (NULL while the journal kind is off): the journal-updated notice TEXT was put on the screen,
 * SHOWN 1 when it is the line shown now (0: a held notice shows first, aw_ui.c AW_UIHeldNotice) */
extern void (*aw_event_journal_notice)(const char *text,int shown);
/* the kind bit of WORD ("journal", "quest", "topic", "item", "bounty", "faction", "spell", "global", "death"; any
 * case), 0 none; the name of kind bit K (0..AW_EV_KINDS-1), NULL past the end */
unsigned AW_EventsKind(const char *word);
const char *AW_EventsKindName(int k);
/* the command and the hooks' binding (aw_debug.c AW_DebugInit) */
void AW_EventsInit(void);
/* The readers the lines ask (engine files): the journal table's marks of QUEST's entry at INDEX (aw_worldui.c; 1
 * finished, 2 restart, aw_questbook.h AW_QB_FINISHED / AW_QB_RESTART; 0 none or no entry); the name of TOPC row ROW
 * and the compiled scripts' string INDEX (aw_mwhost.c; the length, 0 none) */
int AW_JournalEntryFlags(const char *quest,int32_t index);
/* The journal chain's reader (aw_worldui.c, DBG-AUTODIALOGUE-73): what the journal book shows of QUEST's entry at
 * INDEX, read as the book reads it: the entry's text, its text defines filled, into TEXT (CAPACITY bytes); the quest's
 * row in the quest list: its name into NAME ("" when the list leaves it out; NULL: not asked) and *FINISHED (1 when
 * the row shows finished, 0 active; NULL: not asked). 0: the journal table has no such entry (TEXT ""); 1 read; 2 read
 * and cut to CAPACITY. Reads the files each time and keeps nothing. */
int AW_JournalEntryShown(const char *quest,int32_t index,char *text,int capacity,char *name,int name_capacity,int *finished);
int AW_MwscriptTopicName(int row,char *out,int capacity);
int AW_MwscriptString(int index,char *out,int capacity);
#endif
