/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_goldlog.h: dbg gold and dbg transactionlog (DBG-GOLD-TRANSACTION-LOG-75): the player's gold read, and every change
 * of what the player carries printed as it happens, with the item, the count before and after, the change and its
 * cause, and each deal summed up (what he gave, what he received), so a test or a trade macro reads what moved (the
 * console log, AWCTL:console.log in a session, dbg logtofile's file):
 *   dbg gold                     Gold: N carried (gold_001)          the purse, the count the original's console line
 *                                                                    player->getitemcount gold_001 gives
 *   dbg transactionlog on        Transaction log: on (...)           every change of what the player carries from now on
 *   dbg transactionlog off       Transaction log: off; while on: ... the hooks unbound; the sums while it was on
 *   dbg transactionlog [status]  Transaction log: on; since on: N changes of things carried, D deals; gold gained G,
 *                                lost L, net +X; gold now Y
 * While on, each change prints one line (NAME the item's game name from its record, left out when it has none):
 *   Transaction: ID "NAME": B -> A (+D); cause: WORDS
 *   Transaction: ID "NAME": B -> A (-D); cause unknown, asked from 0xADDRESS (tools/map_pc.py names it from the link map)
 * and a deal (a barter offer accepted, a service paid, a dialogue result's rewards and hand-overs, a potion brewed, an
 * item enchanted) one more line when it ends, if anything moved:
 *   Transaction: deal: WORDS; the player gave N ID "NAME", ...; received N ID "NAME", ... ("no item" for a side with none)
 * WORDS are the path's own (aw_state.h AW_TX_CAUSE, AW_TX_DEAL_CLOSE) and name the other side where the game knows it:
 * a barter's sale and purchase and the offer's balance with the merchant and its gold before and after, the merchant
 * taking back what was stolen from it, a bribe, a service (a travel fare, training, a spell bought, a spell made, an
 * enchantment, a repair), a script's AddItem, RemoveItem, Drop, AddSoulGem, RemoveSoulGem or DropSoulGem with the
 * script named, the console's AddItem and RemoveItem, a container's take or put (stolen from its owner when it was), a
 * pick-up (owned when it was) or a drop, a plant harvested, a body's or a companion's take or give, the crime's
 * confiscation of stolen goods (a fine paid or jail), a potion drunk, an ingredient eaten, ingredients used and a
 * potion made by alchemy, a scroll read, a round shot or thrown, a light burnt out or put out in the water, a lockpick,
 * probe or repair tool worn out, a soul gem spent on an enchantment or a recharge, a bound item given or taken by its
 * spell, the werewolf form's robe, the opening's papers, the census captain's reward and the courtyard ring, the
 * starting outfit, and the debug commands that give or take things. A path that names no cause still prints its line,
 * with the address that asked for the change.
 * The hook is aw_state.c's aw_tx_item, at item_set: the one place where the count of anything the player carries
 * changes, so no path is left out by a copy of the rule. A load, New Game and the save decoder set the counts without
 * it: no line (the next line's count before is the loaded one).
 * COST: off (the default) leaves the hooks NULL: one pointer test per change of an item count and one at each named
 * path, nothing a frame, no words made, nothing allocated. On: one console line per change (the item's record read for
 * its name), one per deal; the path's words formatted into a 256-byte buffer of aw_state.c. Not saved; New Game and a
 * load keep the switch, as dbg events.
 */
#ifndef AW_GOLDLOG_H
#define AW_GOLDLOG_H
#include <stdint.h>

/* the line of one change, without its line end, into OUT (CAPACITY bytes): ID and its game NAME ("" or NULL: none),
 * BEFORE, AFTER, the change, CAUSE (NULL or "": unknown, with CALLER); the length written */
int AW_TransactionLine(char *out,int capacity,const char *id,const char *name,int32_t before,int32_t after,
                       const char *cause,unsigned long caller);
/* the open deal's line (the changes the log was told since the deal opened), without its line end, into OUT: WORDS,
 * what the player gave and what he received; 0 and nothing written when nothing moved */
int AW_TransactionDealLine(char *out,int capacity,const char *words);
/* the commands aw_gold and aw_transactionlog (dbg gold, dbg transactionlog; aw_debug.c AW_DebugInit), the hooks NULL */
void AW_GoldLogInit(void);
#endif
