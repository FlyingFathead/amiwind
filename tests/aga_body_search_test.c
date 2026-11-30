/* SPDX-License-Identifier: GPL-3.0-only
 * BODY-SEARCH-NOT-ACTOR-RECORD-70: a body's search shows what the person carried at its death, its actor record. The
 * real search (aw_corpse.c corpse_use through aw_corpse_use, the aim and the fight state stood in for), the real strip
 * (aw_cstrip.c), the real item table, world change list and actor record (aw_actorstate.c on the actor table
 * tests/test_body_search.py builds from a small synthetic game data set: tests/test_actorstate.py's). The script host's
 * two hooks are what aw_mwhost.c binds (share_items, share_move: the record of the reference's actor, a move between it
 * and the player's inventory), the focus file holds the body's game-data inventory (its NPCO list, flag 8) as a build
 * writes it.
 *
 * Fixed_NPC (reference BODY) carries in the game data two swords, a cuirass, 5 gold beyond his record's barter pool of
 * 30 and the ring his levelled list picked. A script gives him a second ring and takes his cuirass; Companion Share
 * gives him the player's 250 gold (Calvus Horatius' contract); he dies. His body holds the two swords, both rings and
 * 255 gold, not the cuirass: the record (OpenMW 0.51 mwclass/npc.cpp 846-849 getContainerStore is the inventory store
 * that mwscript/containerextensions.cpp 158 and 271 change, and mwgui/container.cpp 163-175 shows a dead actor's from
 * it). Before the fix the body showed the focus file's list (swords, cuirass, 5 gold): the record's changes were lost,
 * and the cuirass a script had taken could be taken again. A take moves out of the record (no world change list entry,
 * no theft), a put back into it, Take All empties it, the body stays empty when searched again and through a save of
 * the records; a script's AddItem on the dead body shows on it; a creature likewise; a dead actor without a record
 * (none in the actor table) shows its game data, as before. */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_ledger.h"
#include "aw_cstrip.h"
#include "aw_icons.h"
#include "aw_character.h"
#include "aw_actorstate.h"
#include <assert.h>
#include <stdarg.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
static client_t client;
static edict_t entities[8];
static model_t world;
char *pr_strings;
static char strings[32]="\0Fixed NPC";
aw_character_t aw_character;
#define BODY 900u          /* Fixed_NPC, as Calvus Horatius */
#define RAT 910u           /* test_rat */
#define NORECORD 800u      /* a dead actor the actor table has no row for */
static eval_t body_ref;static int state;   /* the body's aw_ref and its fight state (2 dead) */
static byte focus_file[308],item_file[8+4*512];
/* the engine pieces the strip, the search and the take reach */
void Cvar_RegisterVariable(cvar_t *v){v->value=(float)atof(v->string);}
void S_LocalSound(char *name){(void)name;assert(0);}
int ChimRoom_Hide(unsigned reference,int hide){(void)reference;(void)hide;assert(0);return 0;}
keydest_t key_dest;viddef_t vid;refdef_t r_refdef;int scr_copyeverything;
int (*aw_cstrip_mouse)(int dx,int dy);int (*aw_cstrip_key)(int key);void (*aw_cstrip_draw)(void);int (*aw_cstrip_open_now)(void);
int (*aw_scene_intercept)(unsigned reference);
int (*aw_corpse_prompt)(char *line,int size,const char **name);
int (*aw_corpse_use)(void);
void Con_Printf(char *format,...){(void)format;}
void Con_DPrintf(char *format,...){(void)format;}
char *va(char *format,...){static char s[64];va_list a;va_start(a,format);vsnprintf(s,sizeof(s),format,a);va_end(a);return s;}
double Sys_FloatTime(void){return 0;}
void CDAudio_Update(void){}
void S_ExtraUpdate(void){}
edict_t *EDICT_NUM(int i){assert(i>=0 && i<8);return &entities[i];}
eval_t *GetEdictFieldValue(edict_t *e,char *field){return e==&entities[2] && !strcmp(field,"aw_ref")?&body_ref:NULL;}
void *AW_TryMalloc(int size){return calloc(1,size);}
static int serve(const void *data,int size,FILE **file){
    *file=tmpfile();assert(*file);assert(fwrite(data,1,size,*file)==(size_t)size);rewind(*file);return size;
}
int COM_FOpenFile(char *name,FILE **file){
    *file=NULL;
    if(!strcmp(name,"focus.awf"))return serve(focus_file,sizeof(focus_file),file);
    if(!strcmp(name,"inventory/items.awi"))return serve(item_file,sizeof(item_file),file);
    return -1;
}
int AW_WorldToSource(const char *name,const float *local,float *out){(void)name;(void)local;(void)out;return 0;}
int AW_SourceToWorld(const char *name,const float *in,float *local){(void)name;(void)in;(void)local;return 0;}
void AW_MwscriptRoomShift(float shift[3]){shift[0]=shift[1]=shift[2]=0;}
int AW_ObjectDisabled(unsigned reference){(void)reference;return 0;}
int AW_ObjectTake(unsigned reference,int stolen){(void)reference;(void)stolen;assert(0);return 0;}
int AW_ObjectLockLevel(unsigned reference,int original){(void)reference;return original;}
int ChimRoom_Has(unsigned reference){(void)reference;return 0;}
void AW_UIPickupNotice(const char *name,double duration){(void)name;(void)duration;}
void AW_UISubtitle(const char *speaker,const char *text,double duration){(void)speaker;(void)text;(void)duration;}
void AW_CombatEquipmentChanged(void){}
void IN_AWClearButtons(void){}
int AW_UIColor(int r,int g,int b){return (r+g+b)&255;}
void AW_UIBox(int x,int y,int w,int h){(void)x;(void)y;(void)w;(void)h;}
void AW_UIFill(int x,int y,int w,int h,int c){(void)x;(void)y;(void)w;(void)h;(void)c;}
void AW_UISmallBegin(void){}
void AW_UISmallEnd(void){}
void AW_UIText(int x,int y,const char *s,int c){(void)x;(void)y;(void)s;(void)c;}
void AW_UITextBox(int x,int y,int w,int h,const char *s,int c){(void)x;(void)y;(void)w;(void)h;(void)s;(void)c;}
int AW_UIWidth(const char *s){return (int)strlen(s)*6;}
int AW_ConsoleCharWidth(void){return 8;}
int AW_ConsoleCharHeight(void){return 8;}
void AW_ConsoleCharacter(int x,int y,int c){(void)x;(void)y;(void)c;}
void AW_ConsoleCharacterRed(int x,int y,int c,int red){(void)x;(void)y;(void)c;(void)red;}
int AW_UICursor(int x,int y){(void)x;(void)y;return 1;}
int AW_IconLoad(aw_icon_t *slot,const char *key){(void)slot;(void)key;return 0;}
void AW_IconDraw(const aw_icon_t *icon,int x,int y){(void)icon;(void)x;(void)y;}
int AW_SceneNameLabelsAmiWind(void){return 1;}
void AW_UIButton(int x,int y,int w,int h,const char *text,int lit,int colour){(void)x;(void)y;(void)w;(void)h;(void)text;(void)lit;(void)colour;}
void AW_UIBar(int x,int y,int w,int h,int color,float fraction){(void)x;(void)y;(void)w;(void)h;(void)color;(void)fraction;}
void AW_SmallStringColor(int x,int y,int w,const char *s,int c){(void)x;(void)y;(void)w;(void)s;(void)c;}
int AW_UIHeight(void){return 8;}
const char *AW_UILine(const char *s,int w,char *out,int size){(void)w;Q_strcpy_bounded(out,s,(size_t)size);return s+strlen(s);}
void AW_UICenteredLinesUpTo(int x,int y,int w,int h,const char *s,int most){(void)x;(void)y;(void)w;(void)h;(void)s;(void)most;}
int AW_WorldUIActive(void){return 0;}
int AW_LevelupGameText(const char *key,char *out,int size){(void)key;if(size>0)out[0]=0;return 0;}
int AW_IconLoadItem(aw_icon_t *slot,const char *id){(void)slot;(void)id;return 0;}
void AW_IconDrawFit(const aw_icon_t *icon,int x,int y,int slot_w,int slot_h,int colour){(void)icon;(void)x;(void)y;(void)slot_w;(void)slot_h;(void)colour;}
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
int Cmd_Argc(void){return 0;}
char *Cmd_Argv(int i){(void)i;return "";}
/* the aim at the body and its fight state (aw_scene.c, aw_combat.c) */
edict_t *AW_ActivateActor(edict_t *player,vec3_t angles){(void)player;(void)angles;return &entities[2];}
edict_t *AW_NPCTarget(edict_t *player,vec3_t angles){(void)player;(void)angles;return &entities[2];}
int AW_CombatSlotState(edict_t *e,float *health){(void)health;return e==&entities[2]?state:0;}
int ChimActors_ListsValid(const unsigned char *s,unsigned long bytes,unsigned bases){(void)s;(void)bytes;(void)bases;return 0;}
int ChimActors_LevelledPick(const unsigned char *s,unsigned index,int level,unsigned *st){(void)s;(void)index;(void)level;(void)st;return -1;}
static void put32(byte *p,unsigned long v){p[0]=(byte)v;p[1]=(byte)(v>>8);p[2]=(byte)(v>>16);p[3]=(byte)(v>>24);}
static void item(byte *at,const char *id,const char *name){memcpy(at,id,strlen(id));memcpy(at+64,name,strlen(name));put32(at+160,AW_INV_MISC);put32(at+168,1);}
/* focus.awf (AWF3) as a build writes it: one room, the body's row, no owners, the contents of two dead actors (flag 8,
 * an actor's inventory): NORECORD's ring, and BODY's NPCO list (test_sword 2, test_cuirass 1, gold_001 5; its levelled
 * list is the record's pick, the focus file keeps no levelled entry). The item table names the four items. */
static void tables(void){
    byte *row=focus_file+8+12,*t;
    memset(focus_file,0,sizeof(focus_file));memset(item_file,0,sizeof(item_file));
    memcpy(focus_file,"AWF3",4);put32(focus_file+4,1);
    put32(focus_file+8,763);put32(focus_file+12,0);put32(focus_file+16,1);
    row[0]='A';put32(row+4,BODY);put32(row+8,4000);memcpy(row+28,"Fixed NPC",9);
    t=row+96;memcpy(t,"AWO1",4);put32(t+4,0);put32(t+8,0);
    t+=12;memcpy(t,"AWC1",4);put32(t+4,2);
    put32(t+8,NORECORD);put32(t+12,0);t[16]=1;t[18]=8;
    put32(t+20,BODY);put32(t+24,1);t[28]=3;t[30]=8;
    put32(t+32,4);t+=36;
    memcpy(t,"test_ring",9);put32(t+32,1);t+=36;
    memcpy(t,"test_sword",10);put32(t+32,2);t+=36;
    memcpy(t,"test_cuirass",12);put32(t+32,1);t+=36;
    memcpy(t,"gold_001",8);put32(t+32,5);t+=36;
    assert(t==focus_file+sizeof(focus_file));
    memcpy(item_file,"AWI2",4);put32(item_file+4,4);
    item(item_file+8,"gold_001","Gold");item(item_file+8+512,"test_cuirass","Test Cuirass");
    item(item_file+8+1024,"test_ring","Test Ring");item(item_file+8+1536,"test_sword","Test Sword");
}
static void level(void){
    memset(&sv,0,sizeof(sv));memset(&svs,0,sizeof(svs));memset(entities,0,sizeof(entities));
    pr_strings=strings;sv.active=1;sv.num_edicts=3;strcpy(sv.name,"palacecourtyard");svs.maxclients=1;svs.clients=&client;
    client.edict=&entities[1];entities[1].v.movetype=MOVETYPE_WALK;entities[2].v.netname=1;
    world.entities="{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"763\"\n}\n";
    sv.worldmodel=&world;cls.state=ca_connected;key_dest=key_game;
    vid.width=320;vid.height=200;r_refdef.vrect.width=320;r_refdef.vrect.height=200;
}
/* the actor table (argv[1]) through the record's read function */
static unsigned char *awm;static long awm_size;
static int awm_read(void *c,uint32_t off,void *out,uint32_t n){(void)c;if(off+n>(uint32_t)awm_size)return 1;memcpy(out,awm+off,n);return 0;}
/* the script host's hooks as aw_mwhost.c binds them: the record of the reference's actor (its loaded edict's; here the
 * records made below) and a move between it and the player's inventory (share_items, share_move) */
static aw_actor_t *record_of(unsigned reference){return AW_ActorGet(reference,AW_ACTOR_NONE,0);}
static int host_items(unsigned reference,aw_cstrip_entry_t *out,int max){
    aw_share_item_t got[16];aw_actor_t *a=record_of(reference);int n,i;
    if(!a)return -1;
    if(max>16)max=16;
    n=AW_ActorShareItems(a,reference,got,max);
    for(i=0;i<n;i++){Q_strcpy_bounded(out[i].id,got[i].id,sizeof(out[i].id));out[i].name[0]=0;out[i].count=got[i].count;}
    return n;
}
static int host_move(unsigned reference,const char *id,int count,int put,const char **why){
    aw_actor_t *a=record_of(reference);aw_inventory_item_t it;int moved;int32_t carried;
    *why="item";
    if(!a || count<1 || !id || !AW_InventoryRead(id,&it))return 0;
    if(put){
        carried=AW_StateGet(&aw_state,AW_ITEM,it.id);
        if(carried<count){*why="carry";return 0;}
        if(!(moved=AW_ActorShareGive(a,reference,it.id,count))){*why="kept";return 0;}
        AW_ItemAdd(&aw_state,it.id,-moved);
    }else{
        int have=AW_ActorShareCount(a,reference,it.id);
        if(count>have)count=have;
        if(count<1){*why="none";return 0;}
        if(!AW_ItemAdd(&aw_state,it.id,count)){*why="capacity";return 0;}
        moved=AW_ActorShareTake(a,reference,it.id,count);
        if(moved<count)AW_ItemAdd(&aw_state,it.id,moved-count);
        if(!moved){*why="kept";return 0;}
    }
    return moved;
}
static int host_here(unsigned reference){return record_of(reference) && state!=2;}
/* the strip's container side is exactly the N (id, count) pairs, in any order */
static void expect(int n,...){
    const aw_cstrip_list_t *l=AW_CStripList();int i,j;va_list a;
    assert(l);
    if(l->count[AW_CSTRIP_CONTAINER]!=n){
        for(i=0;i<l->count[AW_CSTRIP_CONTAINER];i++)printf("  body: %s %d\n",l->row[0][i].id,l->row[0][i].count);
        fflush(stdout);
    }
    assert(l->count[AW_CSTRIP_CONTAINER]==n);
    va_start(a,n);
    for(i=0;i<n;i++){
        const char *id=va_arg(a,const char *);int count=va_arg(a,int);
        for(j=0;j<n;j++)if(!Q_strcasecmp((char *)l->row[0][j].id,(char *)id))break;
        if(j==n || l->row[0][j].count!=count){
            int k;printf("  body: want %s %d; it holds",id,count);
            for(k=0;k<l->count[AW_CSTRIP_CONTAINER];k++)printf(" %s %d",l->row[0][k].id,l->row[0][k].count);
            printf("\n");fflush(stdout);
        }
        assert(j<n && l->row[0][j].count==count);
    }
    va_end(a);
}
/* the cursor onto ID on the container side */
static void select_entry(const char *id){
    int guard;
    for(guard=0;guard<16;guard++)assert(aw_cstrip_key('a'));   /* the first entry (the selection stops there) */
    for(guard=0;guard<16;guard++){
        const aw_cstrip_entry_t *e=AW_CStripSelected(AW_CStripList());
        assert(e);if(!Q_strcasecmp((char *)e->id,(char *)id))return;
        assert(aw_cstrip_key('d'));
    }
    assert(0);
}
static int body_deltas(unsigned reference){int first;return AW_LedgerContentOf(&aw_ledger,reference,&first);}
int main(int argc,char **argv){
    FILE *f;aw_actorstate_io_t io={awm_read,NULL};aw_actor_t *a,*r;int row,rat,sword,ring,cuirass,n;
    static unsigned char saved[65536];
    assert(argc==5);
    sword=atoi(argv[2]);ring=atoi(argv[3]);cuirass=atoi(argv[4]);
    assert((f=fopen(argv[1],"rb")) && !fseek(f,0,SEEK_END) && (awm_size=ftell(f))>0 && !fseek(f,0,SEEK_SET));
    awm=malloc((size_t)awm_size);assert(awm && fread(awm,1,(size_t)awm_size,f)==(size_t)awm_size);fclose(f);
    assert(AW_ActorStateOpen(awm,(uint32_t)awm_size,&io));
    row=AW_ActorFind("fixed_npc");rat=AW_ActorFind("test_rat");assert(row!=AW_ACTOR_NONE && rat!=AW_ACTOR_NONE);
    aw_ledger_on=1;AW_LedgerClear(&aw_ledger);AW_StateReset();tables();level();
    AW_CStripInit();AW_CorpseInit();
    aw_cstrip_share.items=host_items;aw_cstrip_share.move=host_move;aw_cstrip_share.here=host_here;
    body_ref._float=(float)BODY;state=0;
    a=AW_ActorGet(BODY,row,1);assert(a);
    /* the game data: two swords, the cuirass, the levelled list's ring, 5 gold beyond the barter pool of 30 */
    assert(AW_ActorItemCount(a,sword)==2 && AW_ActorItemCount(a,cuirass)==1 && AW_ActorItemCount(a,ring)==1);
    assert(AW_ActorShareCount(a,BODY,"gold_001")==5);
    /* a script's AddItem of a ring and RemoveItem of the cuirass on him (aw_mwhost.c host_item: his record) */
    assert(AW_ActorAddItem(a,ring,1) && AW_ActorRemoveItem(a,cuirass,1)==1);
    /* Companion Share: the player gives him 250 gold, the stack from the strip's inventory side */
    assert(AW_ItemAdd(&aw_state,"gold_001",250));
    assert(AW_CStripShareOpen(BODY,"Fixed NPC") && AW_CStripShareActive());
    assert(aw_cstrip_key(K_TAB) && aw_cstrip_key('q'));
    assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==0 && AW_ActorShareCount(a,BODY,"gold_001")==255);
    assert(aw_cstrip_key(K_ESCAPE) && !AW_CStripActive());
    /* he dies: no share any more; E on his body searches it */
    AW_ActorKill(a);state=2;
    assert(!AW_CStripShareOpen(BODY,"Fixed NPC"));
    {unsigned long reads=AW_ActorStateStats()->reads;
     assert(aw_corpse_use() && AW_CStripActive() && !AW_CStripShareActive());
     /* the cost of an open on the actor table's file: the probe and the fill, each the row and the base list's run
      * read once, then the item rows of what it lists (4 base rows here): 25 reads, measured 30 November 2026 on this
      * fixture; 83 with a read per row and per count (the share's listing as v0.0.70 had it, growing with the rows
      * squared: about 5,000 for a merchant's 40) */
     reads=AW_ActorStateStats()->reads-reads;
     if(reads>32){printf("body open: %lu actor table reads\n",reads);fflush(stdout);}
     assert(reads<=32);}
    /* what he carried at his death: both swords, both rings (the levelled pick and the script's), all 255 gold; not
     * the cuirass the script took. Before the fix: test_sword 2, test_cuirass 1, gold_001 5 (the focus file's list) */
    expect(3,"test_sword",2,"test_ring",2,"gold_001",255);
    /* a take comes out of his record: no world change list entry, no theft (a dead actor's things are free) */
    select_entry("test_ring");assert(aw_cstrip_key('e'));
    assert(AW_StateGet(&aw_state,AW_ITEM,"test_ring")==1 && AW_ActorItemCount(a,ring)==1);
    assert(!body_deltas(BODY) && !AW_LedgerStolenCount(&aw_ledger,"test_ring",NULL,0));
    expect(3,"test_sword",2,"test_ring",1,"gold_001",255);
    /* a put goes into it */
    assert(aw_cstrip_key(K_TAB) && aw_cstrip_key('e'));
    assert(AW_StateGet(&aw_state,AW_ITEM,"test_ring")==0 && AW_ActorItemCount(a,ring)==2 && !body_deltas(BODY));
    /* Take All: everything he carried, his barter pool not among it */
    assert(aw_cstrip_key(K_TAB) && aw_cstrip_key('t'));
    assert(AW_StateGet(&aw_state,AW_ITEM,"test_sword")==2 && AW_StateGet(&aw_state,AW_ITEM,"test_ring")==2);
    assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==255 && !AW_StateGet(&aw_state,AW_ITEM,"test_cuirass"));
    assert(AW_ActorItemCount(a,sword)==0 && AW_ActorItemCount(a,ring)==0 && AW_ActorItemCount(a,0)==30);
    expect(0);
    assert(aw_cstrip_key(K_ESCAPE) && !AW_CStripActive() && !body_deltas(BODY));
    /* searched again: still empty, the game data's list never comes back */
    assert(aw_corpse_use() && AW_CStripActive());expect(0);assert(aw_cstrip_key(K_ESCAPE));
    /* through a save of the records and a load: still empty; a script's AddItem on the dead body then shows on it */
    n=AW_ActorStateExportRecords(saved,sizeof(saved));assert(n>0);
    AW_ActorStateImport(NULL,0);assert(!record_of(BODY));
    assert(AW_ActorStateImportRecords(saved,n) && (a=record_of(BODY))!=NULL && (a->flags&AWL_DEAD));
    level();body_ref._float=(float)BODY;state=2;
    assert(aw_corpse_use() && AW_CStripActive());expect(0);assert(aw_cstrip_key(K_ESCAPE));
    assert(AW_ActorAddItem(a,sword,1));
    assert(aw_corpse_use() && AW_CStripActive());expect(1,"test_sword",1);assert(aw_cstrip_key(K_ESCAPE));
    /* a creature: a ring a script gave it is on its body */
    r=AW_ActorGet(RAT,rat,1);assert(r && AW_ActorAddItem(r,ring,1));AW_ActorKill(r);
    body_ref._float=(float)RAT;
    assert(aw_corpse_use() && AW_CStripActive());expect(1,"test_ring",1);
    assert(aw_cstrip_key('e') && AW_StateGet(&aw_state,AW_ITEM,"test_ring")==3 && !AW_ActorItemCount(r,ring));
    assert(aw_cstrip_key(K_ESCAPE));
    /* a dead actor the actor table has no row for: its game data, as before (no record that could differ) */
    body_ref._float=(float)NORECORD;
    assert(aw_corpse_use() && AW_CStripActive());expect(1,"test_ring",1);assert(aw_cstrip_key(K_ESCAPE));
    AW_LedgerClear(&aw_ledger);AW_ActorStateClose();free(awm);
    puts("aga_body_search_test ok");
    return 0;
}
