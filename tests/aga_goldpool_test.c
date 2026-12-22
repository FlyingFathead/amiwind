/* SPDX-License-Identifier: GPL-3.0-only
 * TRANSACTIONS-AS-ORIGINAL-75 (fix c, BARTER-TRADE-WINDOW-MISSING-67): the merchants' gold as the original keeps it.
 * The engine's own code: the live records (aw_actorstate.c over a table the builder's own writer made,
 * tests/test_actorstate.py build: fixed_npc's record gold 30, auto_npc's 7), the gold table there (AW_GoldPool*), and
 * the script host's merchant calls and the barter step cut out of aw_mwhost.c as they are (goldpool_slice.c,
 * tests/test_merchant_gold_native.py): merchant_base, merchant_minute, AW_MwscriptMerchantRestock / Gold / Paid,
 * AW_MwscriptPlayerGold and AW_MwscriptTrade, with speaker_actor and the disposition steps it calls.
 *
 * The rule (OpenMW 0.53): a merchant pays the player out of its gold pool and refuses a sale it cannot pay for
 * (mwgui/tradewindow.cpp 421-424, sBarterDialog2; 473-474 the pool less the balance); every price paid to it goes in
 * (the trade; merchantrepair.cpp 167, spellbuyingwindow.cpp 193, spellcreationdialog.cpp 661, trainingwindow.cpp 201,
 * travelwindow.cpp 197, enchanting.cpp 414); a conversation that opens fBarterGoldResetDelay hours (24) after the last
 * restock puts it back to the record's gold (mwgui/dialogue.cpp restock 525-541); the pool and the restock time are the
 * actor's saved state (mwmechanics/creaturestats.cpp writeState mGoldPool, mLastRestock). Every value the game can
 * reach is saved and read back (SAVE-REFUSED-VALUE-RANGE-NIBANI-75); a full table refuses neither a trade nor a save.
 * Each step is its own statement: a value is printed after the call that changes it (C leaves the order of a call's
 * arguments open).
 *
 * Usage: aga_goldpool_test OUT FILE.awm */
#include "quakedef.h"
#include "aw_character.h"
#include "aw_actorstate.h"
#include "aw_ledger.h"
#include "aw_tryalloc.h"
#include "aw_dial.h"
#include "aw_state.h"
#include "aw_clock.h"
#include "aw_levelup.h"
#include "aw_inventory.h"
#include "aw_crime.h"
#include <assert.h>
#include <ctype.h>
#include <stdarg.h>

server_t sv;
server_static_t svs;
edict_t *sv_player;
static dprograms_t fake_progs;
dprograms_t *progs=&fake_progs;
static ddef_t defs[2];
ddef_t *pr_fielddefs=defs;
static char strings[256];
char *pr_strings=strings;
aw_character_t aw_character;
aw_state_t aw_state;
/* dbg transactionlog's hook (aw_state.c; DBG-GOLD-TRANSACTION-LOG-75): off here, as in a game that never turned it on */
void (*aw_tx_item)(const char *id,int32_t before,int32_t after,const char *cause,unsigned long caller);
void AW_TxFrom(unsigned long caller){(void)caller;}
void AW_TxCause(const char *fmt,...){(void)fmt;}
void AW_TxCauseEnd(void){}
static FILE *out;
#define P(...) fprintf(out,__VA_ARGS__)

void AW_MwvmStateChanged(void){}
/* the theft the confiscation reports (the take paths' hook, aw_crime.c binds it) and a thing's record value
 * (aw_inventory.c): stand-ins that keep what they were told */
static char crime_owner[40];static int crime_faction=-1,crime_value=-1;
static void theft_seen(const char *owner,int faction,const char *id,int count,int value){
    snprintf(crime_owner,sizeof(crime_owner),"%s",owner);crime_faction=faction;crime_value=count*value;(void)id;}
void (*aw_inventory_theft)(const char *owner,int faction,const char *id,int count,int value)=theft_seen;
int AW_InventoryRead(const char *id,aw_inventory_item_t *it){memset(it,0,sizeof(*it));it->value=12;(void)id;return 1;}
int AW_MwscriptActors(void){return AW_ActorStateReady();}
void AW_CombatSheetsStore(void);
void AW_CombatSheetsStore(void){}
void Con_Printf(char *fmt,...){va_list v;va_start(v,fmt);vfprintf(out,fmt,v);va_end(v);}
int Q_strcasecmp(char *a,char *b){
    while(*a && tolower((unsigned char)*a)==tolower((unsigned char)*b)){a++;b++;}
    return tolower((unsigned char)*a)-tolower((unsigned char)*b);
}
/* the player's things: a stand-in for aw_state.c's item table (gold_001 and the things sold) */
static struct {char id[40];int32_t count;} held[16];
static int slot(const char *id,int make){
    int i;
    for(i=0;i<16;i++)if(held[i].id[0] && !Q_strcasecmp(held[i].id,(char *)id))return i;
    if(make)for(i=0;i<16;i++)if(!held[i].id[0]){snprintf(held[i].id,sizeof(held[i].id),"%s",id);return i;}
    return -1;
}
int32_t AW_StateGet(const aw_state_t *state,int kind,const char *id){int i=slot(id,0);(void)state;(void)kind;return i<0?0:held[i].count;}
int AW_StateSet(aw_state_t *state,int kind,const char *id,int32_t value){(void)state;(void)kind;held[slot(id,1)].count=value;return 1;}
int AW_ItemAdd(aw_state_t *state,const char *id,int32_t count){
    int i=slot(id,1);(void)state;
    if(held[i].count+count<0)return 0;
    held[i].count+=count;return 1;
}
/* BARTER-SELL-PAGE-HIDES-WORN-KIND-75 (aw_inventory.c): one copy sold, a plain one here (no copy is worn in this fixture;
 * tests/test_barter_worn_native.py runs the real one) */
int AW_InventoryRemoveCopy(aw_state_t *state,const char *id,uint32_t serial);
int AW_InventoryRemoveCopy(aw_state_t *state,const char *id,uint32_t serial){(void)serial;return AW_ItemAdd(state,id,-1);}
/* the game clock (aw_clock.c) and the game's delay (levelup/settings.txt, Morrowind.esm's 24) */
static int clock_days,clock_hour,clock_minute;
int AW_ClockDays(void){return clock_days;}
void AW_ClockDate(int *year,int *month,int *day,int *hour,int *minute){*year=427;*month=7;*day=16;*hour=clock_hour;*minute=clock_minute;}
int AW_LevelupGameValue(const char *name,float *value){if(strcmp(name,"fBarterGoldResetDelay"))return 0;*value=24.0f;return 1;}
/* BARTER-STOCK-OWNED-CONTAINERS-MISSING-75: what the merchant owns in the place it stands in (aw_inventory.c
 * AW_InventoryOwnedWares and AW_InventoryOwnedTake, tested over the real focus table in tests/aga_merchant_place_test.c):
 * a stand-in that keeps the fixed NPC's chest and shelf, and the two booksellers' shelves of the main quest's books (the
 * masters' own: Jobasha's Progress of Truth, reference 218312 in "Vivec, Jobasha's Rare Books"; Codus Callonus's Words of
 * the Wind, reference 294914 in "Ald-ruhn, Codus Callonus: Bookseller"; owned loose things, in no record or container),
 * and counts the takes out of them. MERCHANT-RESTOCK-WARES-RUN-OUT-75: a restocking stack of the place gives and stays
 * (2) for as many as it holds past PAST, then the next */
static aw_owned_ware_t place[3];static int places,place_takes,place_restocks[3];static const char *place_owner="fixed_npc";
static aw_owned_ware_t shelf[2]={{"bk_progressoftruth",1,218312u,1},{"bk_words_of_the_wind",1,294914u,1}};
static const char *const shelf_owner[2]={"jobasha","codus callonus"};
int AW_InventoryOwnedWares(const char *owner,aw_owned_ware_t *out,int max){
    int i,n=0;
    for(i=0;i<2 && n<max;i++)if(shelf[i].count>0 && !Q_strcasecmp((char *)owner,(char *)shelf_owner[i]))out[n++]=shelf[i];
    if(Q_strcasecmp((char *)owner,(char *)place_owner))return n;
    for(i=0;i<places && n<max;i++)if(place[i].count>0)out[n++]=place[i];
    return n;
}
int AW_InventoryOwnedTake(const char *owner,const char *id,int past){
    int i;
    for(i=0;i<2;i++)
        if(shelf[i].count>0 && !Q_strcasecmp((char *)owner,(char *)shelf_owner[i]) && !Q_strcasecmp(shelf[i].id,(char *)id)){
            shelf[i].count--;place_takes++;return 1;}
    if(Q_strcasecmp((char *)owner,(char *)place_owner))return 0;
    for(i=0;i<places;i++)if(place[i].count>0 && !Q_strcasecmp(place[i].id,(char *)id)){
        if(!place_restocks[i]){place[i].count--;place_takes++;return 1;}
        if(past<place[i].count)return 2;
        past-=place[i].count;
    }
    return 0;
}

#include "goldpool_slice.c"

static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *o,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(o,file+off,n);return 0;}
static void at(int days,int hour,int minute){clock_days=days;clock_hour=hour;clock_minute=minute;}
static int gold(const char *record,unsigned long reference){return AW_MwscriptMerchantGold(record,reference);}
static void ware(aw_dial_ware_t *w,const char *id,int row){memset(w,0,sizeof(*w));snprintf(w->id,sizeof(w->id),"%s",id);w->row=row;w->count=1;}
/* a trade's result, then the merchant's gold, the player's gold and the player's things after it */
static void traded(const char *what,int ok){
    int merchant=gold("fixed_npc",1234),player=AW_MwscriptPlayerGold(0),things=AW_StateGet(&aw_state,AW_ITEM,"misc_thing");
    P("%s %d merchant %d player %d things %d\n",what,ok,merchant,player,things);
}
static unsigned char saved[1<<16];
/* the row of ID in the record list or changes of RECORD's actor at REFERENCE, -1 none; how many it holds of it */
static int row_of(const char *record,unsigned long reference,const char *id){
    int items[64],counts[64],equipped[64],n,i;char got[40];aw_actor_t *a=speaker_actor(record,reference);
    n=a?AW_ActorItems(a,items,counts,equipped,64):0;
    for(i=0;i<n;i++)if(AW_ActorItemId(items[i],got,sizeof(got)) && !Q_strcasecmp(got,(char *)id))return items[i];
    return -1;
}
static int count_of(const char *record,unsigned long reference,const char *id){
    int row=row_of(record,reference,id);
    return row<0?0:AW_ActorItemCount(speaker_actor(record,reference),row);
}

int main(int argc,char **argv){
    FILE *f;aw_dial_ware_t w;int ok,n,k,i,a,b,c;
    aw_actorstate_io_t io={rd,NULL};
    if(argc!=3 || !(out=fopen(argv[1],"w")))return 2;
    f=fopen(argv[2],"rb");assert(f);fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);
    file=malloc((size_t)size);assert(file && fread(file,1,(size_t)size,f)==(size_t)size);fclose(f);
    assert(AW_ActorStateOpen(file,(uint32_t)size,&io));
    AW_StateSet(&aw_state,AW_ITEM,"gold_001",100);AW_StateSet(&aw_state,AW_ITEM,"misc_thing",3);

    /* a merchant's gold is its record's until something changes it */
    a=gold("fixed_npc",1234);b=gold("auto_npc",1235);P("base %d %d rows %d\n",a,b,AW_GoldPoolCount());
    at(3,10,0);
    a=AW_MwscriptMerchantRestock("fixed_npc",1234,1);P("open %d rows %d\n",a,AW_GoldPoolCount());
    /* a sale is paid out of the merchant's gold; one it cannot pay for is refused and changes nothing */
    ware(&w,"misc_thing",-1);
    ok=AW_MwscriptTrade("fixed_npc",1234,&w,0,20);traded("sell",ok);
    ok=AW_MwscriptTrade("fixed_npc",1234,&w,0,20);traded("short",ok);
    ok=AW_MwscriptTrade("fixed_npc",1234,&w,0,10);traded("exact",ok);
    /* a purchase puts the price into it */
    ware(&w,"misc_thing",-2);
    ok=AW_MwscriptTrade("fixed_npc",1234,&w,1,25);traded("buy",ok);
    /* a service's price goes in too (training, travel, spells, spellmaking, enchanting, repair: one call) */
    a=AW_MwscriptMerchantPaid("fixed_npc",1234,40);P("service %d merchant %d\n",a,gold("fixed_npc",1234));
    /* the restock: not a minute before the day is up, then the record's gold again, the minute of it kept */
    at(4,9,59);a=AW_MwscriptMerchantRestock("fixed_npc",1234,1);P("early %d\n",a);
    at(4,10,0);a=AW_MwscriptMerchantRestock("fixed_npc",1234,1);P("restocked %d rows %d\n",a,AW_GoldPoolCount());
    a=AW_MwscriptMerchantPaid("fixed_npc",1234,-30);P("spent %d merchant %d\n",a,gold("fixed_npc",1234));
    at(5,9,0);a=AW_MwscriptMerchantRestock("fixed_npc",1234,1);P("next %d\n",a);
    /* an actor that does not buy (a trainer) keeps what it was paid until its day is up, then no row */
    at(5,9,30);(void)AW_MwscriptMerchantRestock("auto_npc",1235,0);
    a=AW_MwscriptMerchantPaid("auto_npc",1235,50);b=gold("auto_npc",1235);P("trainer %d %d rows %d\n",a,b,AW_GoldPoolCount());
    at(6,9,30);a=AW_MwscriptMerchantRestock("auto_npc",1235,0);P("trainer-day %d rows %d\n",a,AW_GoldPoolCount());

    /* a save, a restart from it: the gold and the restock minute come back; a fresh start has the record's */
    n=AW_GoldPoolExport(saved,sizeof(saved));
    AW_GoldPoolReset();a=gold("fixed_npc",1234);b=gold("auto_npc",1235);P("fresh %d %d\n",a,b);
    k=AW_GoldPoolImport(saved,n);
    P("load %d %d merchant %d\n",n,k==n,gold("fixed_npc",1234));
    at(6,9,0);a=AW_MwscriptMerchantRestock("fixed_npc",1234,1);P("loaded-next %d\n",a);

    /* every value the game can reach: the gold held at the i32 top, the latest minute the clock gives */
    at(0x7FFFFFFF,23,59);(void)AW_MwscriptMerchantRestock("auto_npc",1235,1);
    a=AW_MwscriptMerchantPaid("auto_npc",1235,0x7FFFFFFF);P("top %d %d\n",a,gold("auto_npc",1235));
    a=AW_MwscriptMerchantPaid("auto_npc",1235,5);P("over %d %d\n",a,gold("auto_npc",1235));
    a=AW_MwscriptMerchantPaid("auto_npc",1235,-0x7FFFFFFF-1);P("paid-out %d %d\n",a,gold("auto_npc",1235));
    n=AW_GoldPoolExport(saved,sizeof(saved));
    AW_GoldPoolReset();k=AW_GoldPoolImport(saved,n);
    P("load-top %d %d %d\n",n>0,k==n,gold("auto_npc",1235));
    at(0x7FFFFFFF,23,59);a=AW_MwscriptMerchantRestock("auto_npc",1235,1);P("top-restock %d\n",a);

    /* a full table: the row that holds its record's gold goes first, then the row restocked longest ago; neither the
     * trade nor the save is refused */
    AW_GoldPoolReset();
    for(i=1;i<=AW_GOLDPOOL_MAX;i++){ok=AW_GoldPoolAdd((uint32_t)(10000+i),5,i,i);assert(ok);}
    (void)AW_GoldPoolRestock(10500,5,100000,1440,1);   /* this one back at its record's gold */
    at(3,10,0);(void)AW_MwscriptMerchantRestock("fixed_npc",1234,1);
    a=AW_MwscriptMerchantPaid("fixed_npc",1234,7);b=AW_GoldPool(10500,5)==5;c=AW_GoldPool(10001,5);
    P("full %d rows %d gone %d kept %d merchant %d\n",a,AW_GoldPoolCount(),b,c,gold("fixed_npc",1234));
    a=AW_GoldPoolAdd(99999,5,3,200000);P("full-again %d rows %d oldest %d\n",a,AW_GoldPoolCount(),AW_GoldPool(10001,5));
    n=AW_GoldPoolExport(saved,sizeof(saved));
    k=AW_GoldPoolImport(saved,n);P("full-save %d %d rows %d\n",n,k==n,AW_GoldPoolCount());
    /* what the writer never makes is refused, and then nothing is kept */
    saved[4+2+4]=0x80;k=AW_GoldPoolImport(saved,n);P("bad %d rows %d\n",k,AW_GoldPoolCount());
    /* a respawned or freed actor's gold goes with it */
    (void)AW_GoldPoolAdd(77,5,3,1);a=AW_GoldPoolForget(77);P("forget %d %d\n",a,AW_GoldPool(77,5));
    AW_GoldPoolReset();

    /* row 9 of the audit: a restocking ware (a negative count in the record's list: Milie Hastien's second trousers,
     * tests/test_actorstate.py MERCHANT) is never used up by a purchase (OpenMW 0.53 mwgui/containeritemmodel.cpp
     * removeItem 133-138: "If this is a restocking quantity, just don't remove it"); a ware that does not restock (the
     * fixed NPC's two swords) goes one a purchase */
    at(3,10,0);AW_StateSet(&aw_state,AW_ITEM,"gold_001",100);
    (void)AW_MwscriptMerchantRestock("milie hastien",4321,1);
    ware(&w,"extravagant_pants_02",row_of("milie hastien",4321,"extravagant_pants_02"));
    a=AW_MwscriptTrade("milie hastien",4321,&w,1,5);b=count_of("milie hastien",4321,"extravagant_pants_02");
    c=AW_MwscriptTrade("milie hastien",4321,&w,1,5);k=count_of("milie hastien",4321,"extravagant_pants_02");
    P("restocking %d %d left %d %d bought %d\n",a,c,b,k,AW_StateGet(&aw_state,AW_ITEM,"extravagant_pants_02"));
    ware(&w,"test_sword",row_of("fixed_npc",1234,"test_sword"));
    a=count_of("fixed_npc",1234,"test_sword");b=AW_MwscriptTrade("fixed_npc",1234,&w,1,5);
    c=count_of("fixed_npc",1234,"test_sword");
    P("stock %d %d left %d\n",a,b,c);

    /* row 10: a thing stolen from the merchant offered back to it (OpenMW 0.53 tradewindow.cpp 426-443,
     * isItemStolenFrom, confiscateStolenItemToOwner): it is its owner's again, the stolen pair goes, the theft of its
     * value is reported; another merchant is not its owner */
    AW_StateSet(&aw_state,AW_ITEM,"misc_thing",2);
    (void)AW_LedgerStolenAdd(&aw_ledger,"misc_thing","fixed_npc",0,1);
    a=AW_MwscriptStolenFrom("fixed_npc",1234,"misc_thing");b=AW_MwscriptStolenFrom("milie hastien",4321,"misc_thing");
    ware(&w,"misc_thing",-1);
    c=AW_MwscriptConfiscate("fixed_npc",1234,&w,1);
    k=AW_LedgerStolenCount(&aw_ledger,"misc_thing","fixed_npc",0);
    P("stolen %d %d confiscated %d left %d pair %d crime %s %d %d\n",a,b,c,AW_StateGet(&aw_state,AW_ITEM,"misc_thing"),k,
      crime_owner,crime_faction,crime_value);
    a=AW_MwscriptStolenFrom("fixed_npc",1234,"misc_thing");P("stolen-after %d\n",a);

    /* row 22: a bribe taken goes into the speaker's own gold (OpenMW 0.53 dialoguemanagerimp.cpp persuade 549-563,
     * the actor's container), beside its barter gold, which it leaves alone; nothing for no gold */
    a=gold("fixed_npc",1234);b=AW_ActorItemCount(speaker_actor("fixed_npc",1234),0);   /* AITM row 0, the gold */
    i=AW_MwscriptSpeakerGold("fixed_npc",1234);   /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: as the persuasion lines read it */
    c=AW_MwscriptGiveSpeakerGold("fixed_npc",1234,100);k=AW_ActorItemCount(speaker_actor("fixed_npc",1234),0);
    n=AW_MwscriptGiveSpeakerGold("fixed_npc",1234,0);
    P("bribe %d carried %d %d %d nothing %d pool %d\n",a,b,c,k,n,gold("fixed_npc",1234));
    P("bribe-read %d %d %d %d made %d\n",i,AW_MwscriptSpeakerGold("fixed_npc",1234),AW_MwscriptSpeakerGold("fixed_npc",98765),
      AW_MwscriptSpeakerGold("no_such_npc",1234),AW_ActorGet(98765,AW_ActorFind("fixed_npc"),0)!=NULL);
    AW_GoldPoolReset();

    /* BARTER-STOCK-OWNED-CONTAINERS-MISSING-75: the page lists the merchant's own things, then what it owns in the place
     * (OpenMW 0.53 tradewindow.cpp setPtr 208-217). The fixed NPC carries one ring and wears its last sword (the record's
     * worn copy is never offered). Its chest holds two more rings, which stack onto its own row, and a sword, offered as a
     * row of the place (AW_DIAL_WARE_PLACE); a quill on its shelf too. A purchase takes its own ring first, then the
     * chest's (containeritemmodel.cpp removeItem 126-157); the sword comes out of the chest, the one it wears stays; the
     * quill comes off the shelf once. */
    {
        static aw_dial_ware_t page[16];int rows,ring=-1,sword=-1,quill=-1;
        memset(place,0,sizeof(place));places=0;place_takes=0;
        at(3,10,0);AW_StateSet(&aw_state,AW_ITEM,"gold_001",100);(void)AW_MwscriptMerchantRestock("fixed_npc",1234,1);
        rows=AW_MwscriptStock("fixed_npc",1234,page,16);P("place-own");
        for(i=0;i<rows;i++)P(" %s %d %d",page[i].id,page[i].count,page[i].row>=0);
        P("\n");
        snprintf(place[0].id,sizeof(place[0].id),"test_ring");place[0].count=2;place[0].source=500;
        snprintf(place[1].id,sizeof(place[1].id),"test_sword");place[1].count=1;place[1].source=500;
        snprintf(place[2].id,sizeof(place[2].id),"misc_quill");place[2].count=1;place[2].source=501;place[2].loose=1;
        places=3;
        rows=AW_MwscriptStock("fixed_npc",1234,page,16);
        for(i=0;i<rows;i++){
            if(!Q_strcasecmp(page[i].id,"test_ring"))ring=i;
            if(!Q_strcasecmp(page[i].id,"test_sword"))sword=i;
            if(!Q_strcasecmp(page[i].id,"misc_quill"))quill=i;
        }
        P("place-stock ring %d own %d sword %d row %d quill %d row %d\n",ring<0?-1:page[ring].count,
          ring<0?-9:page[ring].row>=0,sword<0?-1:page[sword].count,sword<0?-9:page[sword].row,
          quill<0?-1:page[quill].count,quill<0?-9:page[quill].row);
        a=AW_MwscriptTrade("fixed_npc",1234,&page[ring],1,5);b=count_of("fixed_npc",1234,"test_ring");c=place_takes;
        k=AW_MwscriptTrade("fixed_npc",1234,&page[ring],1,5);n=place_takes;
        P("place-ring %d own %d takes %d then %d takes %d chest %d\n",a,b,c,k,n,place[0].count);
        a=AW_MwscriptTrade("fixed_npc",1234,&page[sword],1,5);b=count_of("fixed_npc",1234,"test_sword");
        P("place-sword %d worn %d chest %d takes %d\n",a,b,place[1].count,place_takes);
        a=AW_MwscriptTrade("fixed_npc",1234,&page[quill],1,5);b=place[2].count;
        c=AW_MwscriptTrade("fixed_npc",1234,&page[quill],1,5);
        P("place-quill %d shelf %d again %d carried %d gold %d merchant %d\n",a,b,c,AW_StateGet(&aw_state,AW_ITEM,"misc_quill"),
          AW_MwscriptPlayerGold(0),gold("fixed_npc",1234));
        /* the page again: its own ring is gone, the chest's last one is a row of the place; no sword, no quill */
        rows=AW_MwscriptStock("fixed_npc",1234,page,16);ring=sword=quill=-1;
        for(i=0;i<rows;i++){
            if(!Q_strcasecmp(page[i].id,"test_ring"))ring=i;
            if(!Q_strcasecmp(page[i].id,"test_sword"))sword=i;
            if(!Q_strcasecmp(page[i].id,"misc_quill"))quill=i;
        }
        P("place-after ring %d row %d sword %d quill %d\n",ring<0?-1:page[ring].count,ring<0?-9:page[ring].row,sword,quill);
        /* another merchant owns none of it */
        rows=AW_MwscriptStock("milie hastien",4321,page,16);quill=-1;
        for(i=0;i<rows;i++)if(!Q_strcasecmp(page[i].id,"test_ring"))quill=i;
        P("place-other %d\n",quill);
        places=0;AW_GoldPoolReset();
    }
    /* MERCHANT-RESTOCK-WARES-RUN-OUT-75: a restocking ware of the merchant's containers stays in them; an offer for more
     * than the restocking stacks hold takes the rest out of the next place (OpenMW 0.53 containeritemmodel.cpp removeItem
     * 122-161). The fixed NPC's chest: two potions that restock, its box: three that do not; five in one offer, then five
     * in another: one was left. Milie Hastien carries one pair of restocking trousers, her chest holds two pairs that do
     * not: two in one offer leave hers and take one of the chest's; one in each of two offers takes none more. */
    {
        int m;
        at(3,10,0);AW_StateSet(&aw_state,AW_ITEM,"gold_001",1000);place_takes=0;
        memset(place,0,sizeof(place));snprintf(place[0].id,sizeof(place[0].id),"p_restore_health_s");place[1]=place[0];
        place[0].count=2;place_restocks[0]=1;place[1].count=3;places=2;
        ware(&w,"p_restore_health_s",AW_DIAL_WARE_PLACE);
        a=AW_MwscriptTrade("fixed_npc",1234,&w,1,5);b=AW_MwscriptTrade("fixed_npc",1234,&w,1,5);
        P("restock-place %d %d left %d %d bought %d\n",a,b,place[0].count,place[1].count,
          AW_StateGet(&aw_state,AW_ITEM,"p_restore_health_s"));
        for(i=n=0;i<4;i++){w.serial=(unsigned long)i;n+=AW_MwscriptTrade("fixed_npc",1234,&w,1,5);}
        P("restock-offer %d left %d %d\n",n,place[0].count,place[1].count);
        for(i=n=0;i<4;i++){w.serial=(unsigned long)i;n+=AW_MwscriptTrade("fixed_npc",1234,&w,1,5);}
        P("restock-short %d left %d %d\n",n,place[0].count,place[1].count);
        place_owner="milie hastien";snprintf(place[0].id,sizeof(place[0].id),"extravagant_pants_02");places=1;
        place[0].count=2;place_restocks[0]=0;
        ware(&w,"extravagant_pants_02",row_of("milie hastien",4321,"extravagant_pants_02"));
        for(i=n=0;i<2;i++){w.serial=(unsigned long)i;n+=AW_MwscriptTrade("milie hastien",4321,&w,1,5);}
        k=count_of("milie hastien",4321,"extravagant_pants_02");
        P("restock-own %d own %d chest %d\n",n,k,place[0].count);
        w.serial=0;
        a=AW_MwscriptTrade("milie hastien",4321,&w,1,5);b=AW_MwscriptTrade("milie hastien",4321,&w,1,5);
        m=count_of("milie hastien",4321,"extravagant_pants_02");
        P("restock-singles %d %d own %d chest %d\n",a,b,m,place[0].count);
        place_owner="fixed_npc";places=0;AW_GoldPoolReset();
    }
    /* the main quest's two books (tests/test_merchant_gold_native.py adds the two booksellers' records, carrying nothing):
     * each on its owner's Buy page from his shelf, bought, off the shelf, gone from the page; neither on the other's */
    {
        static aw_dial_ware_t page[16];int rows,j,row;
        static const char *const who[2]={"jobasha","codus callonus"};
        static const unsigned long ref[2]={1601,1602};
        static const char *const book[2]={"bk_progressoftruth","bk_words_of_the_wind"};
        for(j=0;j<2;j++){
            at(3,10,0);AW_StateSet(&aw_state,AW_ITEM,"gold_001",100);(void)AW_MwscriptMerchantRestock(who[j],ref[j],1);
            place_takes=0;
            rows=AW_MwscriptStock(who[j],ref[j],page,16);row=-1;
            for(i=0;i<rows;i++)if(!Q_strcasecmp(page[i].id,(char *)book[j]))row=i;
            P("book %s rows %d count %d row %d",who[j],rows,row<0?-1:page[row].count,row<0?-9:page[row].row);
            a=row<0?-1:AW_MwscriptTrade(who[j],ref[j],&page[row],1,30);
            P(" bought %d takes %d shelf %d carried %d gold %d merchant-paid %d",a,place_takes,shelf[j].count,
              AW_StateGet(&aw_state,AW_ITEM,book[j]),AW_MwscriptPlayerGold(0),gold(who[j],ref[j]));
            rows=AW_MwscriptStock(who[j],ref[j],page,16);row=-1;
            for(i=0;i<rows;i++)if(!Q_strcasecmp(page[i].id,(char *)book[j]))row=i;
            b=row<0?-1:AW_MwscriptTrade(who[j],ref[j],&page[row],1,30);
            P(" after rows %d again %d\n",rows,b);
            AW_GoldPoolReset();
        }
        shelf[0].count=shelf[1].count=1;
        rows=AW_MwscriptStock("codus callonus",1602,page,16);row=-1;
        for(i=0;i<rows;i++)if(!Q_strcasecmp(page[i].id,"bk_progressoftruth"))row=i;
        P("book-other %d\n",row);
    }
    P("done\n");
    fclose(out);
    return 0;
}
