/* SPDX-License-Identifier: GPL-3.0-only
 * BARTER-STOCK-OWNED-CONTAINERS-MISSING-75: what a merchant sells out of the place it stands in, through the real focus
 * table (AWF3 with its owners and contents lists) and the real world change list: AW_InventoryOwnedWares lists the
 * contents of every container of the room the merchant owns by its record (not a faction's, not another's, not an
 * organic one) and every placed thing it owns that the room draws; AW_InventoryOwnedTake takes one out of them, the
 * containers first, the loose things after, never as a theft, and the change is the world change list's, kept through a
 * save. Rule: OpenMW 0.53 mwgui/tradewindow.cpp setPtr 208-217, mwworld/worldimp.cpp getContainersOwnedBy 2488-2522
 * (no container without capacity: the original's rule) and getItemsOwnedBy 2524-2534, mwgui/containeritemmodel.cpp
 * update 163-216 and removeItem 122-161.
 * The cases are the main quest's two books as the masters keep them, owned loose things on a bookseller's shelf and in
 * no record or container: Progress of Truth, reference 218312 in "Vivec, Jobasha's Rare Books" (map vqi016, local
 * 231.1 22.6 -32.3, ANAM jobasha), and Words of the Wind, reference 294914 in "Ald-ruhn, Codus Callonus: Bookseller"
 * (map rie9133221ca, local -67.2 -24.4 -26.8); beside the first, containers of every kind in the same room. Before this
 * change no such list existed: a merchant's page offered only what its record carried, so this fixture does not build
 * there. MERCHANT-RESTOCK-WARES-RUN-OUT-75: Nilvyn Drothan's potion chest in Ghostgate, whose restocking things a
 * purchase leaves in it (restock). */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_ledger.h"
#include <assert.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
static client_t client;
static edict_t entities[8];
static model_t world,world2;
char *pr_strings;
static char strings[16];
#define ROOMS 3
#define ROWS 10
#define OWNERS 9
#define POOL 58
#define CONTAINERS 6
#define ENTRIES 7
static byte focus_file[8+ROOMS*12+ROWS*96+12+OWNERS*8+POOL+12+CONTAINERS*12+ENTRIES*36];
#define JOBASHA_ROOM 1601   /* "Vivec, Jobasha's Rare Books" (vqi016) */
#define CODUS_ROOM 1602     /* "Ald-ruhn, Codus Callonus: Bookseller" (rie9133221ca) */
#define TOWER_ROOM 1603     /* MERCHANT-RESTOCK-WARES-RUN-OUT-75: Nilvyn Drothan's room in Ghostgate */
#define CHEST 500u          /* jobasha's chest: two quills */
#define GUILD 501u          /* the guild's chest (owned by a faction): five quills */
#define PLANT 502u          /* jobasha's potted plant (organic): three petals */
#define OTHER 503u          /* arrille's crate: a ladle */
#define THEIRS 505u         /* arrille's Progress of Truth on the counter */
#define LOOSE 506u          /* a pen nobody owns */
#define TRUTH 218312u       /* Jobasha's Progress of Truth on his shelf (the masters' own reference) */
#define WIND 294914u        /* Codus Callonus's Words of the Wind on his shelf (the masters' own reference) */
/* Nilvyn Drothan's chest (chest_01_v_potion_p_03, the masters' own reference): among its eleven entries five Standard
 * Restore Health, restocking, and two Cheap Fortify Health, not; beside it, made up here, a second box of his with two
 * more Standard Restore Health that do not restock */
#define POTIONS 409115u
#define BOX 409116u
void Con_Printf(char *format,...){(void)format;}
void CDAudio_Update(void){}
void S_ExtraUpdate(void){}
edict_t *EDICT_NUM(int i){assert(i>=0 && i<8);return &entities[i];}
eval_t *GetEdictFieldValue(edict_t *e,char *field){(void)e;(void)field;return NULL;}
void *AW_TryMalloc(int size){return calloc(1,size);}
static int serve(const void *data,int size,FILE **file){
    *file=tmpfile();assert(*file);assert(fwrite(data,1,size,*file)==(size_t)size);rewind(*file);return size;
}
int COM_FOpenFile(char *name,FILE **file){
    *file=NULL;
    if(!strcmp(name,"focus.awf"))return serve(focus_file,sizeof(focus_file),file);
    return -1;
}
int AW_WorldToSource(const char *name,const float *local,float *out){(void)name;(void)local;(void)out;return 0;}
int AW_SourceToWorld(const char *name,const float *in,float *local){(void)name;(void)in;(void)local;return 0;}
void AW_MwscriptRoomShift(float shift[3]){shift[0]=shift[1]=shift[2]=0;}
/* the object state as aw_mwhost.c keeps it with the world change list on (AW_ObjectDisabled, ledger_take): a taken
 * placed thing is a TAKEN row (STOLEN when stolen), saved with the list; the calls are counted */
static unsigned taken[8];static int taken_stolen[8],takes;
int AW_ObjectDisabled(unsigned reference){
    int k=AW_LedgerFind(&aw_ledger,reference);
    return k>=0 && (aw_ledger.row[k].fields&(AW_LEDGER_TAKEN|AW_LEDGER_DISABLED));
}
int AW_ObjectTake(unsigned reference,int stolen){
    aw_ledger_row_t *r;
    if(AW_ObjectDisabled(reference) || takes>=8 || !(r=AW_LedgerPut(&aw_ledger,reference)))return 0;
    r->fields|=AW_LEDGER_TAKEN|(stolen?AW_LEDGER_STOLEN:0);
    taken[takes]=reference;taken_stolen[takes]=stolen;takes++;return 1;
}
/* the CHIM room draws the placed things (an item row counts in a room only when it is drawn) */
int ChimRoom_Has(unsigned reference){return reference==TRUTH || reference==WIND || reference==THEIRS || reference==LOOSE;}
void AW_UIPickupNotice(const char *name,double duration){(void)name;(void)duration;}
void AW_UISubtitle(const char *speaker,const char *text,double duration){(void)speaker;(void)text;(void)duration;}
void AW_CombatEquipmentChanged(void){}
void ED_Free(edict_t *e){(void)e;assert(0);}
edict_t *ED_Alloc(void){assert(0);return NULL;}
char *ED_NewString(char *s){(void)s;assert(0);return NULL;}
void SV_LinkEdict(edict_t *e,qboolean triggers){(void)e;(void)triggers;assert(0);}
model_t *Mod_ForName(char *name,qboolean crash){(void)name;(void)crash;assert(0);return NULL;}
void *Cache_Check(cache_user_t *c){(void)c;assert(0);return NULL;}
int SV_PointContents(vec3_t p){(void)p;assert(0);return 0;}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *pass){
    trace_t tr;(void)start;(void)mins;(void)maxs;(void)type;(void)pass;
    memset(&tr,0,sizeof(tr));tr.fraction=1;VectorCopy(end,tr.endpos);return tr;
}
static void put32(byte *p,unsigned long v){p[0]=(byte)v;p[1]=(byte)(v>>8);p[2]=(byte)(v>>16);p[3]=(byte)(v>>24);}
static void put16(byte *p,unsigned v){p[0]=(byte)v;p[1]=(byte)(v>>8);}
/* one row: KIND, OWNED, ACTION, REFERENCE, AT (game units), NAME, an item's ID */
static byte *row_at(int i){return focus_file+8+ROOMS*12+i*96;}
static void row(int i,char kind,int owned,int action,unsigned reference,int x,int y,int z,const char *name,const char *id){
    byte *r=row_at(i);
    r[0]=(byte)kind;r[1]=(byte)owned;r[2]=(byte)(action|(owned?4:0));r[3]=0;put32(r+4,reference);
    put32(r+8,(unsigned long)x);put32(r+12,(unsigned long)y);put32(r+16,(unsigned long)z);memcpy(r+28,name,strlen(name));
    if(id)memcpy(r+64,id,strlen(id));
}
/* Jobasha's room: his book on the shelf, his chest, the guild's chest (a faction's flag), his potted plant (organic),
 * arrille's crate and book, a pen nobody owns. Codus Callonus's room: his book on the shelf. */
static void tables(void){
    static const struct {unsigned reference;unsigned offset;int faction;} owners[OWNERS]={
        {CHEST,0,0},{GUILD,8,1},{PLANT,0,0},{OTHER,20,0},{THEIRS,20,0},{TRUTH,0,0},{WIND,28,0},
        {POTIONS,43,0},{BOX,43,0}};
    static const struct {unsigned reference;int first,items,flags;} conts[CONTAINERS]={
        {CHEST,0,1,0},{GUILD,1,1,0},{PLANT,2,1,4},{OTHER,3,1,0},{POTIONS,4,2,1},{BOX,6,1,0}};
    static const struct {const char *id;int count;} entries[ENTRIES]={
        {"misc_quill",2},{"misc_quill",5},{"ingred_petal",3},{"misc_ladle",1},
        {"p_restore_health_s",-5},{"p_fortify_health_c",2},{"p_restore_health_s",2}};
    byte *t;int i;
    memset(focus_file,0,sizeof(focus_file));
    memcpy(focus_file,"AWF3",4);put32(focus_file+4,ROOMS);
    put32(focus_file+8,JOBASHA_ROOM);put32(focus_file+12,0);put32(focus_file+16,7);
    put32(focus_file+20,CODUS_ROOM);put32(focus_file+24,7);put32(focus_file+28,1);
    put32(focus_file+32,TOWER_ROOM);put32(focus_file+36,8);put32(focus_file+40,2);
    row(0,'C',1,1,CHEST,100,0,0,"Chest",NULL);
    row(1,'C',1,1,GUILD,120,0,0,"Guild Chest",NULL);
    row(2,'C',1,0,PLANT,140,0,0,"Potted Plant",NULL);
    row(3,'C',1,1,OTHER,160,0,0,"Crate",NULL);
    row(4,'I',1,2,TRUTH,231,23,-32,"Progress of Truth","bk_progressoftruth");
    row(5,'I',1,2,THEIRS,180,0,0,"Progress of Truth","bk_progressoftruth");
    row(6,'I',0,1,LOOSE,200,0,0,"Quill Pen","misc_quill");
    row(7,'I',1,2,WIND,-67,-24,-27,"Words of the Wind","bk_words_of_the_wind");
    row(8,'C',1,1,POTIONS,100,0,0,"Chest",NULL);
    row(9,'C',1,1,BOX,120,0,0,"Box",NULL);
    t=row_at(ROWS);memcpy(t,"AWO1",4);put32(t+4,OWNERS);
    for(i=0;i<OWNERS;i++){put32(t+8+i*8,owners[i].reference);put16(t+12+i*8,owners[i].offset);t[14+i*8]=(byte)owners[i].faction;}
    t+=8+OWNERS*8;put32(t,POOL);memcpy(t+4,"jobasha\0mages guild\0arrille\0codus callonus\0nilvyn drothan\0",POOL);
    t+=4+POOL;memcpy(t,"AWC1",4);put32(t+4,CONTAINERS);
    for(i=0;i<CONTAINERS;i++){
        put32(t+8+i*12,conts[i].reference);put32(t+12+i*12,(unsigned long)conts[i].first);
        put16(t+16+i*12,(unsigned)conts[i].items);t[18+i*12]=(byte)conts[i].flags;
    }
    t+=8+CONTAINERS*12;put32(t,ENTRIES);
    for(i=0;i<ENTRIES;i++){memcpy(t+4+i*36,entries[i].id,strlen(entries[i].id));put32(t+4+i*36+32,(unsigned long)entries[i].count);}
}
/* the player in the room of cell CELL (a new map each time: the place's rows read again) */
static void level(int cell){
    static model_t *next;static char text[2][96];
    memset(&sv,0,sizeof(sv));memset(&svs,0,sizeof(svs));memset(entities,0,sizeof(entities));
    pr_strings=strings;sv.active=1;sv.num_edicts=2;strcpy(sv.name,"bookseller");svs.maxclients=1;svs.clients=&client;
    client.edict=&entities[1];entities[1].v.movetype=MOVETYPE_WALK;entities[1].v.origin[2]=16;entities[1].v.view_ofs[2]=13;
    next=next==&world?&world2:&world;
    snprintf(text[next==&world2],sizeof(text[0]),"{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"%d\"\n}\n",cell);
    next->entities=text[next==&world2];
    sv.worldmodel=next;
}
/* the list's entry of ID from SOURCE, -1 none */
static int entry(const aw_owned_ware_t *w,int n,const char *id,unsigned source){
    int i;for(i=0;i<n;i++)if(!strcmp(w[i].id,id) && w[i].source==source)return i;return -1;
}
static int stolen_row(unsigned reference){
    int k=AW_LedgerFind(&aw_ledger,reference);
    return k>=0 && (aw_ledger.row[k].fields&AW_LEDGER_STOLEN);
}
/* MERCHANT-RESTOCK-WARES-RUN-OUT-75: a chest with a restocking entry and one that does not: what is bought of the first
 * stays (OpenMW 0.53 mwgui/containeritemmodel.cpp removeItem 133-138), of the second leaves; two offers, a save and a
 * load, two more. Before, every ware left the chest for good, and five Standard Restore Health were five for the game. */
static void restock(void){
    static const char health[]="p_restore_health_s",fortify[]="p_fortify_health_c",who[]="Nilvyn Drothan";
    static unsigned char saved[1<<16];aw_owned_ware_t w[16];int n,k,i,bytes;
    AW_LedgerClear(&aw_ledger);level(TOWER_ROOM);
    n=AW_InventoryOwnedWares(who,w,16);
    assert(n==3 && (k=entry(w,n,health,POTIONS))>=0 && w[k].count==5);   /* the count without the restock sign */
    assert((k=entry(w,n,fortify,POTIONS))>=0 && w[k].count==2 && (k=entry(w,n,health,BOX))>=0 && w[k].count==2);
    assert(AW_InventoryOwnedTake(who,health,0)==2 && AW_InventoryOwnedTake(who,health,0)==2);   /* two offers of one */
    assert(AW_ContainerCount(POTIONS,health)==5 && AW_ContainerCount(BOX,health)==2);
    assert(!AW_LedgerContentDelta(&aw_ledger,POTIONS,health));           /* nothing for the save to keep */
    assert(AW_InventoryOwnedTake(who,fortify,0)==1 && AW_ContainerCount(POTIONS,fortify)==1);
    /* one offer of seven: the chest's five stay, the box's two leave; an eighth is nowhere */
    for(i=0;i<5;i++)assert(AW_InventoryOwnedTake(who,health,i)==2);
    assert(AW_InventoryOwnedTake(who,health,5)==1 && AW_ContainerCount(BOX,health)==1);
    assert(AW_InventoryOwnedTake(who,health,5)==1 && AW_ContainerCount(BOX,health)==0);
    assert(!AW_InventoryOwnedTake(who,health,5) && AW_ContainerCount(POTIONS,health)==5);
    /* a save and a load between: the five are there and restock, the one is the last */
    bytes=AW_LedgerEncode(&aw_ledger,saved,(int)sizeof(saved));assert(bytes>0);
    AW_LedgerClear(&aw_ledger);assert(AW_LedgerDecode(saved,bytes,&aw_ledger));level(TOWER_ROOM);
    assert(AW_ContainerCount(POTIONS,health)==5 && AW_ContainerCount(POTIONS,fortify)==1);
    assert(AW_InventoryOwnedTake(who,health,0)==2 && AW_ContainerCount(POTIONS,health)==5);
    assert(AW_InventoryOwnedTake(who,fortify,0)==1 && !AW_ContainerCount(POTIONS,fortify));
    assert(!AW_InventoryOwnedTake(who,fortify,0));
    n=AW_InventoryOwnedWares(who,w,16);assert(n==1 && w[0].count==5);    /* the page still offers them */
    /* a hand in the chest is no trade: what it takes is gone, what is left still restocks (container.cpp opens its
     * model without mTrading; containerstore.cpp subtractItems keeps the sign), and an emptied chest stays empty */
    assert(AW_ContainerChange(POTIONS,health,-3,1)==3 && AW_ContainerCount(POTIONS,health)==2);
    assert(AW_InventoryOwnedTake(who,health,0)==2 && AW_ContainerCount(POTIONS,health)==2);
    assert(AW_ContainerChange(POTIONS,health,-2,1)==2 && !AW_InventoryOwnedTake(who,health,0));
    /* a save made before: the five bought then are gone in it, as it was; nothing is refilled by the load */
    AW_LedgerClear(&aw_ledger);assert(AW_LedgerContentAdd(&aw_ledger,POTIONS,health,-3)==-3);
    assert(AW_ContainerCount(POTIONS,health)==2 && AW_InventoryOwnedTake(who,health,0)==2);
    assert(AW_ContainerCount(POTIONS,health)==2);
    AW_LedgerClear(&aw_ledger);
}
int main(void){
    aw_owned_ware_t w[16];int n,k,bytes;static unsigned char saved[1<<16];
    aw_ledger_on=1;AW_LedgerClear(&aw_ledger);AW_StateReset();
    tables();
    /* Jobasha's Rare Books: his Progress of Truth off his shelf and his chest's quills; never the guild's chest (a
     * faction's), his plant (organic), arrille's crate or book, or the pen nobody owns; his record id in any case */
    level(JOBASHA_ROOM);
    n=AW_InventoryOwnedWares("jobasha",w,16);
    assert(n==2);
    assert((k=entry(w,n,"misc_quill",CHEST))>=0 && w[k].count==2 && !w[k].loose);
    assert((k=entry(w,n,"bk_progressoftruth",TRUTH))>=0 && w[k].count==1 && w[k].loose);
    assert(AW_InventoryOwnedWares("JOBASHA",w,16)==2);
    n=AW_InventoryOwnedWares("arrille",w,16);
    assert(n==2 && entry(w,n,"misc_ladle",OTHER)>=0 && entry(w,n,"bk_progressoftruth",THEIRS)>=0);
    assert(!AW_InventoryOwnedWares("mages guild",w,16) && !AW_InventoryOwnedWares("nobody",w,16));
    assert(!AW_InventoryOwnedWares("codus callonus",w,16));               /* his shelf is not in this room */
    assert(AW_InventoryOwnedWares("jobasha",w,1)==1);                     /* at most MAX */
    /* bought: Progress of Truth off his shelf, a TAKEN row not marked stolen, and gone from his wares; a quill out of
     * his chest on the world change list, not stolen; the plant's petals are not his to sell */
    assert(AW_InventoryOwnedTake("jobasha","bk_progressoftruth",0)==1);
    assert(takes==1 && taken[0]==TRUTH && !taken_stolen[0] && AW_ObjectDisabled(TRUTH) && !stolen_row(TRUTH));
    assert(!AW_ObjectDisabled(THEIRS) && !AW_InventoryOwnedTake("jobasha","bk_progressoftruth",0) && takes==1);
    assert(AW_InventoryOwnedTake("jobasha","misc_quill",0)==1);
    assert(AW_ContainerCount(CHEST,"misc_quill")==1 && AW_ContainerCount(GUILD,"misc_quill")==5);
    assert(!aw_ledger.stolen_count && !AW_LedgerStolenCount(&aw_ledger,"misc_quill","jobasha",0));
    assert(!AW_InventoryOwnedTake("jobasha","ingred_petal",0) && AW_ContainerCount(PLANT,"ingred_petal")==3);
    n=AW_InventoryOwnedWares("jobasha",w,16);
    assert(n==1 && entry(w,n,"misc_quill",CHEST)>=0 && w[0].count==1);
    /* Codus Callonus: Bookseller: his Words of the Wind off his shelf the same way; nothing of Jobasha's here */
    level(CODUS_ROOM);
    n=AW_InventoryOwnedWares("codus callonus",w,16);
    assert(n==1 && entry(w,n,"bk_words_of_the_wind",WIND)==0 && w[0].loose);
    assert(!AW_InventoryOwnedWares("jobasha",w,16));
    assert(AW_InventoryOwnedTake("Codus Callonus","bk_words_of_the_wind",0)==1);
    assert(takes==2 && taken[1]==WIND && !taken_stolen[1] && !stolen_row(WIND));
    assert(!AW_InventoryOwnedWares("codus callonus",w,16));
    /* kept through a save: the world change list written and read back, each room read again */
    bytes=AW_LedgerEncode(&aw_ledger,saved,(int)sizeof(saved));
    assert(bytes>0);
    AW_LedgerClear(&aw_ledger);
    assert(!AW_ObjectDisabled(TRUTH) && !AW_ObjectDisabled(WIND));       /* the data's, without the change */
    assert(AW_LedgerDecode(saved,bytes,&aw_ledger));
    level(JOBASHA_ROOM);
    assert(AW_ObjectDisabled(TRUTH) && !stolen_row(TRUTH) && !AW_ObjectDisabled(THEIRS));
    assert(AW_ContainerCount(CHEST,"misc_quill")==1);
    n=AW_InventoryOwnedWares("jobasha",w,16);
    assert(n==1 && entry(w,n,"misc_quill",CHEST)>=0);
    level(CODUS_ROOM);
    assert(AW_ObjectDisabled(WIND) && !stolen_row(WIND) && !AW_InventoryOwnedWares("codus callonus",w,16));
    restock();
    /* nothing without a game, an owner or an id */
    assert(!AW_InventoryOwnedTake("jobasha",NULL,0) && !AW_InventoryOwnedTake(NULL,"misc_quill",0));
    sv.active=0;assert(!AW_InventoryOwnedWares("jobasha",w,16));
    AW_LedgerClear(&aw_ledger);
    puts("aga_merchant_place_test ok");
    return 0;
}
