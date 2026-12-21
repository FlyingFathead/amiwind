/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg gold and dbg transactionlog (DBG-GOLD-TRANSACTION-LOG-75; engine/aga/src/aw_goldlog.h) on the real aw_goldlog.c
 * and aw_state.c: the hooks are NULL by default and nothing is formatted or printed while they are; "on" binds them and
 * every change of what the player carries prints one Transaction: line with the item's id and game name, the count
 * before and after, the change and the cause the path gave, held for every change until the path ends it (a take that
 * gives back the rest); a cause inside another adds its words and its end gives the outer words back; a change no path
 * named prints "cause unknown" with the address that asked for it (inside the function that called AW_ItemAdd or
 * AW_StateSet), never a stale one after a refused change; another state, the same count again, a refused change and the
 * save decoder's rows print nothing. A deal (a barter both ways, a sale, a gift handed over by a dialogue result, a
 * service, an enchanting inside its service, the census captain's reward) prints one more line when it closes with what
 * the player gave and received; a deal where nothing moved prints none; an inner deal is part of the outer; more kinds
 * than the line holds are counted; a deal open when the log went off or opened while it was off is gone when it comes
 * on again. Status and off give the sums since on; off unbinds the hooks. Fails on the gold-only form (v0.0.75-dev12
 * 5b550223b): its hook has no item id and no deal. */
#include "quakedef.h"
#include "aw_goldlog.h"
#include "aw_state.h"
#include "aw_inventory.h"
#include "aw_save.h"
#include <assert.h>
#include <stdarg.h>
#include <stdlib.h>
#include <strings.h>
aw_race_t aw_races[16];aw_class_t aw_classes[32];aw_birth_t aw_births[16];aw_part_t aw_parts[384];
int aw_race_count=1,aw_class_count=1,aw_birth_count=1,aw_part_count=2;

/* the console: every line kept, and whether each was printed as an asked reply (the stream off too) */
int con_asked_reply;
static char con_log[16384];static size_t con_len;static int asked_always=1;
void Con_Printf(char *fmt,...){
    va_list a;int n;
    if(con_asked_reply<1)asked_always=0;
    va_start(a,fmt);n=vsnprintf(con_log+con_len,sizeof(con_log)-con_len,fmt,a);va_end(a);
    assert(n>=0 && con_len+(size_t)n<sizeof(con_log));con_len+=(size_t)n;
}
static void con_clear(void){con_len=0;con_log[0]=0;asked_always=1;}
static xcommand_t gold_cmd,log_cmd;static int argc;static char *argv[4];
void Cmd_AddCommand(char *name,xcommand_t f){
    if(!strcmp(name,"aw_gold"))gold_cmd=f;
    else if(!strcmp(name,"aw_transactionlog"))log_cmd=f;
}
int Cmd_Argc(void){return argc;}
char *Cmd_Argv(int i){return i>=0 && i<argc?argv[i]:"";}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
/* the item records: a game name for these ids, no record for the rest (the line then gives the id alone) */
int AW_InventoryRead(const char *id,aw_inventory_item_t *out){
    static const char *const names[][2]={{"gold_001","Gold"},{"iron dagger","Iron Dagger"},
        {"potion_cyro_brandy_01","Cyrodiilic Brandy"},{"misc_soulgem_petty","Petty Soul Gem"}};
    int i;
    for(i=0;i<(int)(sizeof(names)/sizeof(names[0]));i++)if(id && !strcasecmp(id,names[i][0])){
        memset(out,0,sizeof(*out));
        snprintf(out->id,sizeof(out->id),"%s",names[i][0]);snprintf(out->name,sizeof(out->name),"%s",names[i][1]);
        return 1;
    }
    return 0;
}
static void run(xcommand_t f,const char *word){
    argc=word?2:1;argv[0]="aw_transactionlog";argv[1]=(char *)word;con_clear();f();
}
#define SAID(text) do{if(strcmp(con_log,(text))){printf("expected: %s\n     got: %s\n",(text),con_log);fflush(stdout);\
    assert(0);}}while(0)
#define HAS(text) do{if(!strstr(con_log,(text))){printf("missing: %s\n     in: %s\n",(text),con_log);fflush(stdout);\
    assert(0);}}while(0)

/* paths that name no cause (each its own function, so the line's address is inside it) */
static __attribute__((noinline)) int pay_unnamed(int n){return AW_ItemAdd(&aw_state,AW_GOLD_ID,-n);}
static __attribute__((noinline)) int set_unnamed(int32_t v){return AW_StateSet(&aw_state,AW_ITEM,"Gold_001",v);}
static __attribute__((noinline)) int refused_unnamed(void){return AW_ItemAdd(&aw_state,AW_GOLD_ID,-1000000);}
static __attribute__((noinline)) int take_unnamed(void){return AW_ItemAdd(&aw_state,"Iron Dagger",1);}
/* the address a cause-unknown line gives lies in FUNCTION (its first 512 bytes: a few calls and the sanitizers' checks) */
static void asked_from(const void *function){
    const char *at=strstr(con_log,"cause unknown, asked from 0x");unsigned long address,start=(unsigned long)function;
    assert(at);
    address=strtoul(at+strlen("cause unknown, asked from 0x"),NULL,16);
    if(!(address>start && address-start<512)){
        printf("address %lx not in %lx\n%s",address,start,con_log);fflush(stdout);assert(0);}
    HAS("(tools/map_pc.py names it from the link map)\n");
}
#define BARTER "barter with scamp_creeper (reference 175909)"

int main(void){
    static aw_state_t other;char line[512],words[400],id[8];int i;
    AW_StateReset();
    AW_GoldLogInit();
    assert(gold_cmd && log_cmd && aw_tx_item==NULL && aw_tx_deal==NULL);

    /* dbg gold: the purse, the scripts' count of gold_001 */
    argc=1;con_clear();gold_cmd();SAID("Gold: 0 carried (gold_001)\n");
    /* off (the default): no line, and words or deals given while off are not kept */
    con_clear();
    AW_TX_CAUSE(("never kept %d",1));
    AW_TX_DEAL_OPEN();
    assert(AW_ItemAdd(&aw_state,"gold_001",100) && AW_StateGet(&aw_state,AW_ITEM,"gold_001")==100);
    AW_TX_DEAL_CLOSE(("never printed"));
    assert(con_len==0);
    argc=1;con_clear();gold_cmd();SAID("Gold: 100 carried (gold_001)\n");
    run(log_cmd,NULL);
    SAID("Transaction log: off (dbg transactionlog on prints every change of what the player carries as a Transaction: "
         "line, and the sum of each deal); gold now 100\n");
    run(log_cmd,"status");HAS("Transaction log: off (");
    run(log_cmd,"bogus");HAS("Usage: dbg transactionlog [on / off / status]");assert(aw_tx_item==NULL);

    /* on */
    run(log_cmd,"on");SAID("Transaction log: on (not saved; dbg transactionlog off stops it); gold now 100\n");
    assert(aw_tx_item!=NULL && aw_tx_deal!=NULL);
    /* the words left from before on did not survive it: an unnamed change names its caller */
    con_clear();assert(pay_unnamed(10));asked_from((const void *)pay_unnamed);
    HAS("Transaction: gold_001 \"Gold\": 100 -> 90 (-10); cause unknown, asked from 0x");
    assert(asked_always);   /* printed with the console stream off too */
    /* any item, not only gold: its id (folded) and its game name */
    con_clear();assert(take_unnamed());asked_from((const void *)take_unnamed);
    HAS("Transaction: iron dagger \"Iron Dagger\": 0 -> 1 (+1); cause unknown, asked from 0x");
    /* an item with no record: the id alone */
    con_clear();
    AW_TX_CAUSE(("the opening: the release papers given"));
    assert(AW_ItemAdd(&aw_state,"chargen statssheet",1));
    AW_TX_CAUSE_END();
    SAID("Transaction: chargen statssheet: 0 -> 1 (+1); cause: the opening: the release papers given\n");
    /* held for every change until the path ends it: a take, then the rest given back */
    con_clear();
    AW_TX_CAUSE(("container take: %d %s from reference %u",25,"gold_001",9u));
    assert(AW_ItemAdd(&aw_state,"gold_001",25));
    assert(AW_ItemAdd(&aw_state,"gold_001",-5));
    AW_TX_CAUSE_END();
    SAID("Transaction: gold_001 \"Gold\": 90 -> 115 (+25); cause: container take: 25 gold_001 from reference 9\n"
         "Transaction: gold_001 \"Gold\": 115 -> 110 (-5); cause: container take: 25 gold_001 from reference 9\n");
    /* ended: the next change is unnamed again, its caller a set straight to a count (a script's AddItem's way) */
    con_clear();assert(set_unnamed(100));asked_from((const void *)set_unnamed);
    HAS("Transaction: gold_001 \"Gold\": 110 -> 100 (-10); cause unknown");

    /* nothing that is no change of the player's things: another state, the same count, a refused change, the save
     * decoder's rows */
    con_clear();
    memset(&other,0,sizeof(other));assert(AW_ItemAdd(&other,"gold_001",5));AW_ItemsFree(&other);
    assert(AW_StateSet(&aw_state,AW_ITEM,"gold_001",100));
    assert(!refused_unnamed());
    assert(AW_ItemAppend(&aw_state,"aw_test_appended",3) && AW_StateGet(&aw_state,AW_ITEM,"aw_test_appended")==3);
    assert(con_len==0);
    assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==100);
    /* the refused change left no caller behind: the next unnamed change names its own */
    con_clear();assert(pay_unnamed(20));asked_from((const void *)pay_unnamed);
    HAS("Transaction: gold_001 \"Gold\": 100 -> 80 (-20); cause unknown");

    /* a pick-up (aw_inventory.c take_row's words): one line, no deal */
    con_clear();
    AW_TX_CAUSE(("pick-up: %s, reference %u%s","iron dagger",4242u,", owned"));
    assert(AW_ItemAdd(&aw_state,"iron dagger",1));
    AW_TX_CAUSE_END();
    SAID("Transaction: iron dagger \"Iron Dagger\": 1 -> 2 (+1); cause: pick-up: iron dagger, reference 4242, owned\n");

    /* a barter offer both ways (aw_dialwin.c bw_offer and aw_mwhost.c AW_MwscriptTrade): each thing and the balance,
     * then the deal: what the player gave and what he received, the merchant's gold before and after */
    con_clear();
    AW_TX_DEAL_OPEN();
    AW_TX_CAUSE(("bought from %s (reference %lu)","scamp_creeper",175909ul));
    assert(AW_ItemAdd(&aw_state,"potion_cyro_brandy_01",1));
    AW_TX_CAUSE_END();
    AW_TX_CAUSE(("sold to %s (reference %lu)","scamp_creeper",175909ul));
    assert(AW_ItemAdd(&aw_state,"iron dagger",-1));
    AW_TX_CAUSE_END();
    AW_TX_CAUSE((BARTER ": the offer's balance (%s first); the merchant's gold %ld -> %ld","potion_cyro_brandy_01",5000l,
                 5080l));
    assert(AW_ItemAdd(&aw_state,"gold_001",-80));
    AW_TX_CAUSE_END();
    AW_TX_DEAL_CLOSE((BARTER ": %d bought, %d sold; the merchant's gold %ld -> %ld",1,1,5000l,5080l));
    SAID("Transaction: potion_cyro_brandy_01 \"Cyrodiilic Brandy\": 0 -> 1 (+1); cause: bought from scamp_creeper "
         "(reference 175909)\n"
         "Transaction: iron dagger \"Iron Dagger\": 2 -> 1 (-1); cause: sold to scamp_creeper (reference 175909)\n"
         "Transaction: gold_001 \"Gold\": 80 -> 0 (-80); cause: " BARTER ": the offer's balance (potion_cyro_brandy_01 "
         "first); the merchant's gold 5000 -> 5080\n"
         "Transaction: deal: " BARTER ": 1 bought, 1 sold; the merchant's gold 5000 -> 5080; the player gave 1 iron dagger "
         "\"Iron Dagger\", 80 gold_001 \"Gold\"; received 1 potion_cyro_brandy_01 \"Cyrodiilic Brandy\"\n");
    /* a sale: the thing given, the gold received */
    con_clear();
    AW_TX_DEAL_OPEN();
    AW_TX_CAUSE(("sold to %s (reference %lu)","scamp_creeper",175909ul));
    assert(AW_ItemAdd(&aw_state,"potion_cyro_brandy_01",-1));
    AW_TX_CAUSE_END();
    AW_TX_CAUSE((BARTER ": the offer's balance"));
    assert(AW_ItemAdd(&aw_state,"gold_001",100));
    AW_TX_CAUSE_END();
    AW_TX_DEAL_CLOSE((BARTER ": %d bought, %d sold; the merchant's gold %ld -> %ld",0,1,5080l,4980l));
    HAS("Transaction: gold_001 \"Gold\": 0 -> 100 (+100); cause: " BARTER ": the offer's balance\n"
        "Transaction: deal: " BARTER ": 0 bought, 1 sold; the merchant's gold 5080 -> 4980; the player gave 1 "
        "potion_cyro_brandy_01 \"Cyrodiilic Brandy\"; received 100 gold_001 \"Gold\"\n");

    /* a gift handed over by a dialogue result (aw_dialwin.c run_result's deal; aw_mwhost.c host_item's RemoveItem) */
    con_clear();
    AW_TX_DEAL_OPEN();
    AW_TX_CAUSE(("RemoveItem %ld by %s",1l,"global script fargothring on reference 42"));
    assert(AW_StateSet(&aw_state,AW_ITEM,"iron dagger",0));
    AW_TX_CAUSE_END();
    AW_TX_DEAL_CLOSE(("dialogue result: %s (reference %lu), topic \"%s\", entry %ld","fargoth",42ul,"Ring",7l));
    SAID("Transaction: iron dagger \"Iron Dagger\": 1 -> 0 (-1); cause: RemoveItem 1 by global script fargothring on "
         "reference 42\n"
         "Transaction: deal: dialogue result: fargoth (reference 42), topic \"Ring\", entry 7; the player gave 1 iron dagger "
         "\"Iron Dagger\"; received no item\n");
    /* a script's RemoveItem outside a deal: its line, no sum */
    con_clear();
    AW_TX_CAUSE(("RemoveItem %ld by %s",25l,"global script finetest"));
    assert(AW_ItemAdd(&aw_state,"gold_001",-25));
    AW_TX_CAUSE_END();
    SAID("Transaction: gold_001 \"Gold\": 100 -> 75 (-25); cause: RemoveItem 25 by global script finetest\n");

    /* a deal where nothing moved (a refused service, a result that moved nothing): no line */
    con_clear();
    AW_TX_DEAL_OPEN();AW_TX_DEAL_CLOSE(("nothing"));
    AW_TX_DEAL_OPEN();AW_TX_CAUSE(("training, refused"));AW_TX_SERVICE_END();
    assert(con_len==0);
    /* a service: the deal closed with its own words */
    con_clear();
    AW_TX_DEAL_OPEN();
    AW_TX_CAUSE(("training, Long Blade from %s (reference %lu), %d gold; the speaker's gold %ld -> %ld","trainer",9ul,40,
                 100l,140l));
    assert(AW_ItemAdd(&aw_state,"gold_001",-40));
    AW_TX_SERVICE_END();
    SAID("Transaction: gold_001 \"Gold\": 75 -> 35 (-40); cause: training, Long Blade from trainer (reference 9), 40 gold; "
         "the speaker's gold 100 -> 140\n"
         "Transaction: deal: training, Long Blade from trainer (reference 9), 40 gold; the speaker's gold 100 -> 140; the "
         "player gave 40 gold_001 \"Gold\"; received no item\n");
    /* an enchanting inside its service: the inner cause adds its words, its end gives the outer back; the inner deal is
     * part of the outer: one sum */
    AW_TX_CAUSE(("dbg give"));
    assert(AW_ItemAdd(&aw_state,"common_ring_01",1) && AW_ItemAdd(&aw_state,"misc_soulgem_petty",1));
    AW_TX_CAUSE_END();
    con_clear();
    AW_TX_DEAL_OPEN();
    AW_TX_CAUSE(("enchantment, %s from %s (reference %lu), %d gold","Spark","enchanter",8ul,30));
    AW_TX_DEAL_OPEN();
    AW_TX_CAUSE(("enchanting: %s made of %s with %s","Spark","common_ring_01","misc_soulgem_petty"));
    assert(AW_ItemAdd(&aw_state,"common_ring_01",-1) && AW_ItemAdd(&aw_state,"aw_made_0",1));
    assert(AW_ItemAdd(&aw_state,"misc_soulgem_petty",-1));
    AW_TX_CAUSE_END();
    AW_TX_DEAL_CLOSE(("enchanting: %s (%s)","Spark","aw_made_0"));
    assert(AW_ItemAdd(&aw_state,"gold_001",-30));
    AW_TX_SERVICE_END();
#define ENCH "enchantment, Spark from enchanter (reference 8), 30 gold"
#define MADE ENCH "; enchanting: Spark made of common_ring_01 with misc_soulgem_petty"
    SAID("Transaction: common_ring_01: 1 -> 0 (-1); cause: " MADE "\n"
         "Transaction: aw_made_0: 0 -> 1 (+1); cause: " MADE "\n"
         "Transaction: misc_soulgem_petty \"Petty Soul Gem\": 1 -> 0 (-1); cause: " MADE "\n"
         "Transaction: gold_001 \"Gold\": 35 -> 5 (-30); cause: " ENCH "\n"
         "Transaction: deal: " ENCH "; the player gave 1 common_ring_01, 1 misc_soulgem_petty \"Petty Soul Gem\", 30 "
         "gold_001 \"Gold\"; received 1 aw_made_0\n");
    /* the census captain's reward (aw_state.c AW_CaptainDuties: the directions, the package and 87 gold, one deal) */
    con_clear();assert(AW_CaptainDuties());
#define DUTIES "the census captain's duties (A1_1_FindSpymaster 1)"
    SAID("Transaction: bk_a1_1_directionscaiuscosades: 0 -> 1 (+1); cause: " DUTIES ", 87 gold\n"
         "Transaction: bk_a1_1_caiuspackage: 0 -> 1 (+1); cause: " DUTIES ", 87 gold\n"
         "Transaction: gold_001 \"Gold\": 5 -> 92 (+87); cause: " DUTIES ", 87 gold\n"
         "Transaction: deal: " DUTIES "; the player gave no item; received 1 bk_a1_1_directionscaiuscosades, 1 "
         "bk_a1_1_caiuspackage, 87 gold_001 \"Gold\"\n");
    /* more kinds than the deal line lists: the rest counted */
    con_clear();
    AW_TX_DEAL_OPEN();
    AW_TX_CAUSE(("a test grant"));
    for(i=0;i<14;i++){snprintf(id,sizeof(id),"k%02d",i);assert(AW_ItemAdd(&aw_state,id,1));}
    AW_TX_CAUSE_END();
    /* the open deal's line cut at its buffer's size */
    assert(AW_TransactionDealLine(line,40,"fourteen kinds")==39 && strlen(line)==39 &&
           !strcmp(line,"Transaction: deal: fourteen kinds; the "));
    AW_TX_DEAL_CLOSE(("fourteen kinds"));
    HAS("Transaction: deal: fourteen kinds; the player gave no item; received 1 k00, 1 k01, 1 k02, 1 k03, 1 k04, 1 k05, "
        "1 k06, 1 k07, 1 k08, 1 k09, 1 k10, 1 k11; and 2 more kinds not listed\n");

    /* status: the sums since on (39 changes: 7 of the first lines, 1 pick-up, 3 + 2 barter, 1 gift, 1 script, 1
     * training, 2 + 4 enchanting, 3 duties, 14 kinds; 7 deals; gold +25 +100 +87, -10 -5 -10 -20 -80 -25 -40 -30) */
    run(log_cmd,NULL);
    SAID("Transaction log: on; since on: 39 changes of things carried, 7 deals; gold gained 212, lost 220, net -8; gold "
         "now 92\n");
    run(log_cmd,"status");HAS("since on: 39 changes of things carried, 7 deals;");

    /* the lines alone: the cap's sum, no name, words longer than the buffer kept to its size, an empty cause is unknown */
    assert(AW_TransactionLine(line,(int)sizeof(line),"gold_001","Gold",0,(int32_t)AW_GOLD_MAX,"dbg give money 999999999",
                              0)>0);
    assert(!strcmp(line,"Transaction: gold_001 \"Gold\": 0 -> 999999999 (+999999999); cause: dbg give money 999999999"));
    assert(AW_TransactionLine(line,(int)sizeof(line),"k00","",2,1,"x",0)>0);
    assert(!strcmp(line,"Transaction: k00: 2 -> 1 (-1); cause: x"));
    assert(AW_TransactionLine(line,(int)sizeof(line),"k00",NULL,5,4,"",0x1234ul)>0);
    assert(!strcmp(line,"Transaction: k00: 5 -> 4 (-1); cause unknown, asked from 0x00001234 (tools/map_pc.py names it "
                        "from the link map)"));
    assert(AW_TransactionLine(line,8,"k00",NULL,5,4,"x",0)==7 && strlen(line)==7);
    assert(AW_TransactionDealLine(line,(int)sizeof(line),"no deal open")==0 && line[0]==0);
    for(i=0;i<(int)sizeof(words)-1;i++)words[i]=(char)('a'+i%26);
    words[sizeof(words)-1]=0;
    con_clear();
    AW_TxCause("%s",words);assert(AW_ItemAdd(&aw_state,"gold_001",1));AW_TxCauseEnd();
    assert(con_len==strlen("Transaction: gold_001 \"Gold\": 92 -> 93 (+1); cause: ")+AW_TX_CAUSE_TEXT-1+1);

    /* off with a deal open: the sums while on, the hooks unbound, no more lines; on again starts anew with no deal */
    AW_TX_DEAL_OPEN();
    run(log_cmd,"off");
    SAID("Transaction log: off; while on: 40 changes of things carried, 7 deals; gold gained 213, lost 220, net -7; gold "
         "now 93\n");
    assert(aw_tx_item==NULL && aw_tx_deal==NULL);
    con_clear();assert(AW_ItemAdd(&aw_state,"gold_001",-8));assert(con_len==0);
    run(log_cmd,"off");SAID("Transaction log: off\n");
    run(log_cmd,"1");HAS("Transaction log: on (");
    run(log_cmd,NULL);
    SAID("Transaction log: on; since on: 0 changes of things carried, 0 deals; gold gained 0, lost 0, net +0; gold now "
         "85\n");
    con_clear();assert(AW_ItemAdd(&aw_state,"gold_001",-85));AW_TX_DEAL_CLOSE(("stale"));
    HAS("Transaction: gold_001 \"Gold\": 85 -> 0 (-85); cause unknown");
    assert(!strstr(con_log,"deal:"));
    /* a deal opened while off is no deal once on */
    run(log_cmd,"0");
    SAID("Transaction log: off; while on: 1 change of things carried, 0 deals; gold gained 0, lost 85, net -85; gold "
         "now 0\n");
    AW_TX_DEAL_OPEN();
    run(log_cmd,"on");
    con_clear();
    AW_TX_CAUSE(("a found coin"));assert(AW_ItemAdd(&aw_state,"gold_001",1));AW_TX_CAUSE_END();
    AW_TX_DEAL_CLOSE(("opened while off"));
    SAID("Transaction: gold_001 \"Gold\": 0 -> 1 (+1); cause: a found coin\n");
    /* and a fresh one prints */
    con_clear();
    AW_TX_DEAL_OPEN();AW_TX_CAUSE(("a found coin"));assert(AW_ItemAdd(&aw_state,"gold_001",1));AW_TX_CAUSE_END();
    AW_TX_DEAL_CLOSE(("a fresh deal"));
    HAS("Transaction: deal: a fresh deal; the player gave no item; received 1 gold_001 \"Gold\"\n");
    run(log_cmd,"0");HAS("while on: 2 changes of things carried, 1 deal; gold gained 2, lost 0, net +2; gold now 2\n");
    AW_StateReset();
    printf("goldlog ok\n");
    return 0;
}
