/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_goldlog.c: dbg gold and dbg transactionlog [on / off / status] (DBG-GOLD-TRANSACTION-LOG-75; aw_goldlog.h has
 * the lines). The switch and the printing only: the hooks (aw_state.c aw_tx_item and aw_tx_deal) are bound while the
 * log is on and NULL again when it is off, so off is the game as without this file. The lines read the change they
 * are handed (and the item's record for its name) and change nothing. Not saved; New Game and a load keep the switch
 * (a debug switch, as dbg events). */
#include "quakedef.h"
#include "aw_goldlog.h"
#include "aw_state.h"
#include "aw_inventory.h"
#include <stdarg.h>

extern int con_asked_reply;   /* console.c: > 0, a reply somebody asked for */
/* the sums since the log went on: the changes of things carried, the deals summed up, the gold gained and lost (each
 * at most AW_GOLD_MAX a change) */
static unsigned long changes,deals,gained,lost;
/* the open deal: each kind's net change, in the order the kinds first changed; more kinds than DEAL_KINDS counted */
#define DEAL_KINDS 12
static struct {char id[48];long change;} deal[DEAL_KINDS];
static int deal_open,deal_kinds,deal_more;
/* one line at a time, and the game name of the item it is about (the hook runs inside the engine's own calls: nothing
 * big on the 68k stack) */
static char text[1024],item_name[96];

/* the game name of ID from its record into OUT, "" when it has none or no record */
static void name_of(const char *id,char *out,int capacity){
    static aw_inventory_item_t it;
    out[0]=0;
    if(id && id[0] && AW_InventoryRead(id,&it) && it.name[0])snprintf(out,(size_t)capacity,"%s",it.name);
}
/* FMT's text added to OUT (CAPACITY bytes) at *AT; *AT at the end, the text cut at the capacity */
static void put(char *out,int capacity,size_t *at,const char *fmt,...){
    va_list ap;int n;
    if(*at+1>=(size_t)capacity)return;
    va_start(ap,fmt);n=vsnprintf(out+*at,(size_t)capacity-*at,fmt,ap);va_end(ap);
    if(n<0)return;
    *at+=(size_t)n;if(*at>=(size_t)capacity)*at=(size_t)capacity-1;
}
static int ended(char *out,int capacity,int n){
    if(n<0){out[0]=0;return 0;}
    return n<capacity?n:capacity-1;
}
int AW_TransactionLine(char *out,int capacity,const char *id,const char *name,int32_t before,int32_t after,
                       const char *cause,unsigned long caller){
    long change=(long)after-(long)before;char what[160];
    if(!out || capacity<1)return 0;
    if(name && name[0])snprintf(what,sizeof(what),"%s \"%s\"",id?id:"?",name);
    else snprintf(what,sizeof(what),"%s",id?id:"?");
    if(cause && cause[0])
        return ended(out,capacity,snprintf(out,(size_t)capacity,"Transaction: %s: %ld -> %ld (%+ld); cause: %s",what,
                                           (long)before,(long)after,change,cause));
    return ended(out,capacity,snprintf(out,(size_t)capacity,"Transaction: %s: %ld -> %ld (%+ld); cause unknown, asked "
                                       "from 0x%08lx (tools/map_pc.py names it from the link map)",what,(long)before,
                                       (long)after,change,caller));
}
/* one side of the open deal added to OUT at *AT: "N id \"Name\", ..." of what left the player (GAVE) or came to him;
 * "no item" */
static void side(char *out,int capacity,size_t *at,int gave){
    int i,n=0;
    for(i=0;i<deal_kinds;i++){
        long c=deal[i].change;
        if(gave?c>=0:c<=0)continue;
        name_of(deal[i].id,item_name,(int)sizeof(item_name));
        put(out,capacity,at,"%s%ld %s%s%s%s",n?", ":"",gave?-c:c,deal[i].id,item_name[0]?" \"":"",item_name,
            item_name[0]?"\"":"");
        n++;
    }
    if(!n)put(out,capacity,at,"no item");
}
static void deal_note(const char *id,long change){
    int i;
    for(i=0;i<deal_kinds;i++)if(!strncmp(deal[i].id,id,sizeof(deal[i].id)-1)){deal[i].change+=change;return;}
    if(deal_kinds==DEAL_KINDS){deal_more++;return;}
    snprintf(deal[deal_kinds].id,sizeof(deal[0].id),"%s",id);deal[deal_kinds++].change=change;
}
/* the open deal's line into OUT: WORDS, what the player gave and what he received; 0 (nothing written) when nothing
 * moved either way */
int AW_TransactionDealLine(char *out,int capacity,const char *words){
    int i,moved=deal_more;size_t at=0;
    if(!out || capacity<1)return 0;
    out[0]=0;
    for(i=0;i<deal_kinds;i++)if(deal[i].change)moved=1;
    if(!moved)return 0;
    put(out,capacity,&at,"Transaction: deal: %s; the player gave ",words && words[0]?words:"?");
    side(out,capacity,&at,1);
    put(out,capacity,&at,"; received ");
    side(out,capacity,&at,0);
    if(deal_more)put(out,capacity,&at,"; and %d more kinds not listed",deal_more);
    return (int)at;
}
static void say(void){
    con_asked_reply++;   /* printed with the console stream off too (an asked reply, as dbg events' lines) */
    Con_Printf("%s\n",text);
    con_asked_reply--;
}
/* the hooks: one line per change; a deal's sum when it closes */
static void on_item(const char *id,int32_t before,int32_t after,const char *cause,unsigned long caller){
    long change=(long)after-(long)before;
    changes++;
    if(!strcmp(id,AW_GOLD_ID)){if(change>0)gained+=(unsigned long)change;else lost+=(unsigned long)-change;}
    if(deal_open)deal_note(id,change);
    name_of(id,item_name,(int)sizeof(item_name));
    (void)AW_TransactionLine(text,(int)sizeof(text),id,item_name,before,after,cause,caller);
    say();
}
static void on_deal(int open,const char *words){
    if(open){deal_open=1;deal_kinds=deal_more=0;return;}
    if(!deal_open)return;
    deal_open=0;
    if(AW_TransactionDealLine(text,(int)sizeof(text),words)>0){deals++;say();}
    deal_kinds=deal_more=0;
}
static long gold_now(void){return (long)AW_StateGet(&aw_state,AW_ITEM,AW_GOLD_ID);}
static void sums(char *out,int capacity){
    snprintf(out,(size_t)capacity,"%lu change%s of things carried, %lu deal%s; gold gained %lu, lost %lu, net %s%lu",
             changes,changes==1?"":"s",deals,deals==1?"":"s",gained,lost,gained>=lost?"+":"-",
             gained>=lost?gained-lost:lost-gained);
}
static void status(void){
    char line[200];
    if(!aw_tx_item){
        Con_Printf("Transaction log: off (dbg transactionlog on prints every change of what the player carries as a "
                   "Transaction: line, and the sum of each deal); gold now %ld\n",gold_now());
        return;
    }
    sums(line,(int)sizeof(line));
    Con_Printf("Transaction log: on; since on: %s; gold now %ld\n",line,gold_now());
}
static void log_command(void){
    const char *w=Cmd_Argc()>1?Cmd_Argv(1):"status";char line[200];
    if(!Q_strcasecmp((char *)w,"status")){status();return;}
    if(!Q_strcasecmp((char *)w,"off") || !strcmp(w,"0")){
        int was=aw_tx_item!=NULL;
        aw_tx_item=NULL;aw_tx_deal=NULL;deal_open=0;
        if(!was){Con_Printf("Transaction log: off\n");return;}
        sums(line,(int)sizeof(line));
        Con_Printf("Transaction log: off; while on: %s; gold now %ld\n",line,gold_now());
        return;
    }
    if(Q_strcasecmp((char *)w,"on") && strcmp(w,"1")){
        Con_Printf("Usage: dbg transactionlog [on / off / status]; no argument: status. While on, every change of what "
                   "the player carries prints a Transaction: line (the item, before, after, the change, its cause), and "
                   "a deal that moves things both ways one more line with what he gave and received. Not saved.\n");
        return;
    }
    changes=deals=gained=lost=0;deal_open=deal_kinds=deal_more=0;
    /* no words, deal or caller left from before: switched off inside a path or a deal, the path's end and the deal's
     * close are skipped (their macros test the hook), and the next "on" would carry those words onto unrelated changes
     * and never print another deal (tests/aga_goldlog_test.c: off with a deal open, on again) */
    AW_TxReset();
    aw_tx_deal=on_deal;aw_tx_item=on_item;
    Con_Printf("Transaction log: on (not saved; dbg transactionlog off stops it); gold now %ld\n",gold_now());
}
static void gold_command(void){
    Con_Printf("Gold: %ld carried (%s)\n",gold_now(),AW_GOLD_ID);
}
void AW_GoldLogInit(void){
    Cmd_AddCommand("aw_gold",gold_command);
    Cmd_AddCommand("aw_transactionlog",log_command);
    aw_tx_item=NULL;aw_tx_deal=NULL;changes=deals=gained=lost=0;deal_open=deal_kinds=deal_more=0;
}
