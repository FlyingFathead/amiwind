/* SPDX-License-Identifier: GPL-2.0-or-later */
/* CONTAINER-WINDOW-59: the container strip in the game (aw_cstrip.h). E on an unlocked container opens it; the strip
 * is a box along the bottom of the screen, up to the view, with one row of cells (picture and count), the selected
 * entry's name below and the keys. Its second side lists what the player carries, to put in. Keys: A / D or the
 * arrows select, E or Enter takes (or puts) one, Q the whole stack, T takes everything, Tab / W / S the other side,
 * Esc closes. Mouse: a cell selects, the selected cell again takes (or puts) one; the title row's side names, Take
 * All and Close. All of it is allocated on open and freed on close (no resident cost while closed). The same strip
 * shows a companion's things (Companion Share) and a dead actor's body (BODY-SEARCH-NOT-ACTOR-RECORD-70), both from
 * the actor's record through the script host's hooks (aw_cstrip.h aw_cstrip_share). */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_were_rules.h"   /* the werewolf robe is never listed (WEREWOLF-BODY-63) */
#include "aw_icons.h"
#include "aw_tryalloc.h"
#include "aw_cstrip.h"
#include "aw_ui_arrow.h"
#include "aw_msgbox.h"      /* the share's closing question goes through the box pipeline (aw_msgbox_rules.c) */
#include "aw_levelup.h"     /* the share's words are the game's own (levelup/settings.txt, tools/prepare_levelup.py) */
#include "aw_textdef.h"     /* the key line names the bound use key and the strip's own keys (PROMPT-KEYS-BOUND-75) */
#include "aw_statswin.h"    /* the count box over a stack, the world UI's one box (LOOT-STACK-TAKEN-ONE-BY-ONE-76) */
#include "aw_layout.h"      /* DBG-SCREEN-REPORT-73: the strip's lines into the frame's record while one is made */
#include "aw_screen.h"      /* DBG-SCREEN-REPORT-73: the strip's part of the screen report (AW_CStripScreen) */
extern qboolean keydown[256];   /* keys.c: Ctrl takes one, Shift the whole stack (as the barter's cells, aw_dialwin.c) */
/* LOOT-WINDOW-LAYOUT-60: the rows and their room (aw_cstrip_rules.c AW_CStripLayout, native-tested) */
#define STRIP_CELL AW_CSTRIP_CELL
#define STRIP_COLUMNS AW_CSTRIP_COLUMNS
typedef struct {
    aw_cstrip_list_t list;
    aw_icon_t icon[STRIP_COLUMNS];
    unsigned reference;
    int owned;
    char title[64];      /* the whole name; SHOWN: as it stands in the names' row (title_fit) */
    char shown[68];
    const void *world;   /* CONTAINER-WINDOW-SURVIVES-PLACE-CHANGE-67: the map and the player's spot it opened at */
    float at[3];
    /* DIALOGUE-COMPANION-SHARE-MISSING-68: a share (the companion's things through aw_cstrip_share): the profit while its
     * script has minimumprofit, its load and capacity (read with every fill, never per frame), the game's words, and
     * the closing question while it is up */
    int share,has_profit,profit;
    float load,capacity;
    char profit_word[32];
    aw_msgbox_t *ask;
    /* BODY-SEARCH-NOT-ACTOR-RECORD-70: a dead actor's body, its side the actor's record through the same hooks as a
     * share (no profit, no load, no question: a search, as of a container) */
    int body;
    /* CORPSE-DISPOSE-MISSING-65: opened on a dead actor's body (aw_body_open, with or without a record): DISPOSABLE
     * while the script host may dispose of it (read once at the open: the original shows no button on a body that
     * must stay), its button's word and the refusal's (the game's own, read once at the open) */
    int corpse,disposable,words_read;
    char dispose_word[32],dispose_fail[80];
    /* LOOT-STACK-TAKEN-ONE-BY-ONE-76: the count box's question (sTake) and the stack it was asked for: the side and the
     * thing (OK moves only while that thing is still the one selected there) */
    char take_word[24];
    int stack_side;
    char stack_id[33];
} strip_t;
/* what the first side is: a container's contents (data and deltas), a companion's things, a dead actor's things */
enum {STRIP_CONTAINER,STRIP_SHARE,STRIP_BODY};
#define STRIP_CORPSE 8   /* with either first side: opened on a dead actor's body (CORPSE-DISPOSE-MISSING-65) */
static strip_t *strip;
aw_cstrip_share_t aw_cstrip_share;
/* the first side is an actor record's things (a share or a body): moved through the share's hooks */
static int on_record(void){return strip->share || strip->body;}
/* a share asked for from the talk window (AW_CStripShareLater), opened on the next drawn frame in play */
static unsigned share_pending;static char share_pending_name[40];static const void *share_pending_world;
static int mouse_x=160,mouse_y=160;
/* CONTAINER-STRIP-REDRAW-COST-59: the whole screen is copied out only for a few frames after the strip changed (open,
 * a key, the mouse, a take or a put); in between only the view is (the strip is drawn into the buffer every frame) */
#define STRIP_DIRTY_FRAMES 2
static int strip_dirty;
static int strip_pictures_pending;   /* AREA-TABLES-59: the next drawn frame's picture loads are measured */
extern int scr_copyeverything;
int AW_CStripActive(void){return strip!=NULL;}
/* DBG-INTERACT-FIND-LADDER-75: whose things the open strip shows, 0 none open (aw_interact.c: a container opened is
 * proven by its own reference, not by a strip being open) */
unsigned AW_CStripReference(void);
unsigned AW_CStripReference(void){return strip?strip->reference:0;}
int AW_CStripShareActive(void){return strip && strip->share;}
const aw_cstrip_list_t *AW_CStripList(void){return strip?&strip->list:NULL;}
static int strip_open(unsigned reference,const char *name,int owned);
static int strip_open_as(unsigned reference,const char *name,int owned,int side);
static int body_open(unsigned reference,const char *name);
/* PLANT-PICK-DIRECT-DEFAULT-69: Options > Prefs "Plant and mushroom picking", one saved value (also dbg plantpick):
 * 1 AmiWind (the default), a plant is picked with one press and no window (aw_inventory.c plant_pick); 0 Original,
 * every organic container opens its window. The pick sound is the mushrooms' (aw_harvest_runtime.c PICKUP_SOUND, the
 * original's Fx/item/item.wav), the room's placement of a picked plant goes out of the view (chim_room.c). */
static cvar_t plant_pick={"aw_plant_pick","1",true};
extern int (*aw_plant_pick_amiwind)(void);
extern void (*aw_plant_pick_sound)(void);
extern int (*aw_plant_hide)(unsigned reference,int hide);
static int plant_pick_amiwind(void){return plant_pick.value!=0;}
#define PLANT_PICK_SOUND "pool/a031af0520e9edfa2.wav"
static void plant_pick_sound(void){
    static int available;FILE *f=NULL;int bytes;
    if(!available){bytes=COM_FOpenFile("sound/" PLANT_PICK_SOUND,&f);available=bytes>=44 && f?1:-1;if(f)fclose(f);}
    if(available>0)S_LocalSound(PLANT_PICK_SOUND);
}
/* aw_placed.c AW_PlacedInit: E on containers opens the strip; the input, drawing and prompt reach it (hooks only,
 * nothing allocated); and the plant pick's setting and hooks */
void AW_CStripInit(void){
    aw_container_open=strip_open;aw_container_lock=AW_ObjectLockLevel;aw_body_open=body_open;
    aw_cstrip_mouse=AW_CStripMouse;aw_cstrip_key=AW_CStripKey;aw_cstrip_draw=AW_CStripDraw;aw_cstrip_open_now=AW_CStripActive;
    Cvar_RegisterVariable(&plant_pick);
    aw_plant_pick_amiwind=plant_pick_amiwind;aw_plant_pick_sound=plant_pick_sound;aw_plant_hide=ChimRoom_Hide;
}
static void strip_close(void){
    AW_WorldUICountBoxOverClose();   /* LOOT-STACK-TAKEN-ONE-BY-ONE-76: a count box over it goes with it */
    if(strip){free(strip->list.row[0]);free(strip->list.row[1]);free(strip->ask);free(strip);strip=NULL;}
    AW_ContainerRelease();      /* CONTAINER-STRIP-TAKE-STALL-59 */
    strip_dirty=STRIP_DIRTY_FRAMES;   /* the frames after it closed show the view without it */
    IN_AWClearButtons();
}
/* the player's spot now (NULL without a player) */
static const float *player_at(void){
    return svs.clients && svs.clients[0].edict?svs.clients[0].edict->v.origin:NULL;
}
/* CONTAINER-WINDOW-SURVIVES-PLACE-CHANGE-67: the window stays with its place: off the game, a new map or a teleport
 * (aw_cstrip_rules.c AW_CStripPlaceChanged) closes it. A debug teleport left the Hall of Wails chest's window open in
 * the Temple's basement, and E there took the chest's coin. */
static int strip_gone(void){
    return !sv.active || cls.state!=ca_connected || key_dest!=key_game ||
           AW_CStripPlaceChanged(strip->world,sv.worldmodel,strip->at,player_at()) ||
           /* DIALOGUE-COMPANION-SHARE-MISSING-68: a share closes when its companion is no longer here alive */
           (strip->share && (!aw_cstrip_share.here || !aw_cstrip_share.here(strip->reference)));
}
/* the name an entry already had on either side (no disk read for it again after a take or a put) */
static const aw_cstrip_entry_t *strip_known(const aw_cstrip_list_t *old,const char *id){
    int s,i;
    if(!old)return NULL;
    for(s=0;s<2;s++)for(i=0;i<old->count[s];i++)if(!Q_strcasecmp((char *)old->row[s][i].id,(char *)id))return &old->row[s][i];
    return NULL;
}
/* CONTAINER-STRIP-OPEN-MANY-KINDS-61: the inventory side, every carried kind in the item table's order. Names come
 * from the old list first: both lists are in that order, so a cursor finds them in one walk (a full search only when
 * the cursor misses: 415 kinds x 415 string compares per take otherwise). The kinds still unnamed are read the way the
 * inventory window reads them (aw_inventory.c AW_InventoryCarried): above STRIP_SEARCHES of them one pass over
 * items.awi in file order, else one search each. One binary search per kind held the open of a body 10.3 s with 415
 * kinds on FS-UAE (about 25 ms each). A kind the catalogue has no row for is left out, as before. */
#define STRIP_SEARCHES 8
typedef struct {aw_cstrip_entry_t *row;const int *at;unsigned char *named;int named_now;} strip_pass_t;
static void strip_pass_row(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row){
    strip_pass_t *p=(strip_pass_t *)ctx;int k=p->at[state_row];aw_cstrip_entry_t *e;(void)file_row;
    if(k<0 || p->named[k] || !it)return;
    e=&p->row[k];
    Q_strcpy_bounded(e->id,it->id,sizeof(e->id));Q_strcpy_bounded(e->name,it->name,sizeof(e->name));
    p->named[k]=1;p->named_now++;
}
static void strip_fill_inventory(aw_cstrip_list_t *l,const aw_cstrip_list_t *old,int kinds){
    aw_cstrip_entry_t *row=l->row[AW_CSTRIP_INVENTORY];const aw_cstrip_entry_t *known;aw_inventory_item_t item;
    int *at=NULL;unsigned char *named=NULL;int i,k,n=0,missing=0,cursor=0,oldn=old?old->count[AW_CSTRIP_INVENTORY]:0;
    l->count[AW_CSTRIP_INVENTORY]=0;
    if(kinds<1)return;
    at=(int *)AW_TryMalloc(sizeof(int)*kinds);named=(unsigned char *)AW_TryCalloc((unsigned long)kinds,1);
    if(!at || !named){free(at);free(named);return;}
    for(i=0;i<kinds;i++){
        aw_cstrip_entry_t *e;const char *id;
        at[i]=-1;
        if(AW_ITEM_ROW(&aw_state,i)->value<=0)continue;
        id=AW_ITEM_ID(&aw_state,i);
        /* WEREWOLF-BODY-63: the werewolf robe is never listed, so never put away (OpenMW 0.51 mwworld/class.cpp
         * showsInInventory 289-295, read not copied) */
        if(AW_WERE_ROBE_ID(id))continue;
        e=&row[n];
        e->count=AW_ITEM_ROW(&aw_state,i)->value;
        Q_strcpy_bounded(e->id,id,sizeof(e->id));e->name[0]=0;
        known=NULL;
        if(cursor<oldn && !Q_strcasecmp((char *)old->row[AW_CSTRIP_INVENTORY][cursor].id,(char *)id))
            known=&old->row[AW_CSTRIP_INVENTORY][cursor++];
        else if(oldn || (old && old->count[AW_CSTRIP_CONTAINER])){
            known=strip_known(old,id);
            /* found further on the old inventory side (a kind before it is gone): the cursor follows it */
            if(known && known>=old->row[AW_CSTRIP_INVENTORY] && known<old->row[AW_CSTRIP_INVENTORY]+oldn)
                cursor=(int)(known-old->row[AW_CSTRIP_INVENTORY])+1;
        }
        if(known){Q_strcpy_bounded(e->id,known->id,sizeof(e->id));Q_strcpy_bounded(e->name,known->name,sizeof(e->name));named[n]=1;}
        else missing++;
        at[i]=n++;
    }
    if(missing>STRIP_SEARCHES){
        strip_pass_t p;p.row=row;p.at=at;p.named=named;p.named_now=0;
        AW_InventoryCarried(strip_pass_row,&p);   /* every carried kind; the named ones are skipped */
    }else if(missing){
        for(i=0;i<kinds;i++){
            if(at[i]<0 || named[at[i]])continue;
            if(AW_InventoryRead(row[at[i]].id,&item)){
                Q_strcpy_bounded(row[at[i]].id,item.id,sizeof(row[at[i]].id));
                Q_strcpy_bounded(row[at[i]].name,item.name,sizeof(row[at[i]].name));named[at[i]]=1;
            }
        }
    }
    for(i=k=0;i<n;i++)if(named[i]){if(k!=i)row[k]=row[i];k++;}   /* the kinds without a catalogue row left out */
    l->count[AW_CSTRIP_INVENTORY]=k;
    free(at);free(named);
}
/* DIALOGUE-COMPANION-SHARE-MISSING-68: a share's first side, the companion's things from its record (aw_cstrip_share
 * items), as the container contents are listed; and its profit and load, read with every fill (an open, a take, a
 * put), never per drawn frame */
static int share_contents(aw_container_item_t *items,int max){
    aw_cstrip_entry_t *got;int n,i;
    if(!aw_cstrip_share.items || max<1 || !(got=(aw_cstrip_entry_t *)AW_TryMalloc(sizeof(aw_cstrip_entry_t)*max)))return 0;
    n=aw_cstrip_share.items(strip->reference,got,max);
    for(i=0;i<n && i<max;i++){Q_strcpy_bounded(items[i].id,got[i].id,sizeof(items[i].id));items[i].count=got[i].count;}
    free(got);
    return n<0?0:n>max?max:n;
}
static void share_state(void){
    strip->has_profit=aw_cstrip_share.profit && aw_cstrip_share.profit(strip->reference,&strip->profit);
    if(!strip->has_profit)strip->profit=0;
    strip->capacity=0;strip->load=aw_cstrip_share.load?aw_cstrip_share.load(strip->reference,&strip->capacity):0;
}
/* the two sides from the container's contents now (data + deltas) and the player's items; names already known are
 * kept, so a take or a put reads only the contents again, never every item's catalogue row */
static void strip_fill(void){
    aw_container_item_t items[AW_CONTAINER_ITEMS];aw_inventory_item_t item;aw_cstrip_list_t *l=&strip->list,oldl,*old=&oldl;
    const aw_cstrip_entry_t *known;int n,i,k,kinds=AW_ItemCount(&aw_state);aw_cstrip_entry_t *side[2];
    /* new arrays for both sides (the inventory side as long as the kinds carried); the old ones lend their names */
    side[0]=(aw_cstrip_entry_t *)AW_TryMalloc(sizeof(aw_cstrip_entry_t)*AW_CSTRIP_ROWS);
    side[1]=(aw_cstrip_entry_t *)AW_TryMalloc(sizeof(aw_cstrip_entry_t)*(kinds>0?kinds:1));
    if(!side[0] || !side[1]){free(side[0]);free(side[1]);return;}   /* the lists stay as they were */
    oldl=*l;l->row[0]=side[0];l->row[1]=side[1];l->cap[0]=AW_CSTRIP_ROWS;l->cap[1]=kinds;
    AW_InventoryBatchBegin();   /* the names below share one open of the item file (TRADEHOUSE-LONG-FRAME-59) */
    /* DIALOGUE-COMPANION-SHARE-MISSING-68, BODY-SEARCH-NOT-ACTOR-RECORD-70: a companion's or a body's things, its record */
    if(strip->share || strip->body)n=share_contents(items,AW_CONTAINER_ITEMS);
    else n=AW_ContainerContents(strip->reference,items,AW_CONTAINER_ITEMS,NULL);
    for(i=k=0;i<n && k<AW_CSTRIP_ROWS;i++){
        aw_cstrip_entry_t *e=&l->row[AW_CSTRIP_CONTAINER][k];
        if(items[i].count<=0)continue;
        if((known=strip_known(old,items[i].id))!=NULL){
            Q_strcpy_bounded(e->id,known->id,sizeof(e->id));Q_strcpy_bounded(e->name,known->name,sizeof(e->name));
        }else if(AW_InventoryRead(items[i].id,&item)){
            Q_strcpy_bounded(e->id,item.id,sizeof(e->id));Q_strcpy_bounded(e->name,item.name,sizeof(e->name));
        }else{Q_strcpy_bounded(e->id,items[i].id,sizeof(e->id));Q_strcpy_bounded(e->name,items[i].id,sizeof(e->name));}
        e->count=items[i].count;k++;
    }
    l->count[AW_CSTRIP_CONTAINER]=k;
    strip_fill_inventory(l,old,kinds);
    AW_InventoryBatchEnd();
    free(oldl.row[0]);free(oldl.row[1]);
    AW_CStripClamp(l);
    if(strip->share)share_state();
}
/* the hook E reaches (aw_inventory.c container_open): an unlocked container that opens */
static int strip_open(unsigned reference,const char *name,int owned){return strip_open_as(reference,name,owned,STRIP_CONTAINER);}
/* BODY-SEARCH-NOT-ACTOR-RECORD-70: 1 when the script host has the record of the actor REFERENCE (the share's hooks;
 * the list a fill reads, here only asked whether there is one: aw_mwhost.c share_items also moves a save's old body
 * changes onto it then) */
static int body_record(unsigned reference){
    aw_cstrip_entry_t one;
    return aw_cstrip_share.items && aw_cstrip_share.move && reference && aw_cstrip_share.items(reference,&one,1)>=0;
}
/* the hook E on a body reaches (aw_corpse.c, aw_inventory.h aw_body_open): the body's things are what its actor
 * record holds, the one store of them (OpenMW 0.51 mwgui/container.cpp 163-175: a dead actor's window over its
 * inventory store); a dead actor the actor table has no record for shows its data's list (nothing can differ from it) */
static int body_open(unsigned reference,const char *name){
    return strip_open_as(reference,name,0,(body_record(reference)?STRIP_BODY:STRIP_CONTAINER)|STRIP_CORPSE);
}
/* the game's words of the count box (sTake) and of Dispose of Corpse (its button, its refusal), from levelup/settings.txt
 * (tools/prepare_levelup.py TEXTS) in one pass of that file (AW_LevelupGameRead) when first needed: a body's at its
 * open, any other strip's at its first count box; AmiWind's words where the image has none */
static void strip_words(void){
    static const char *const keys[3]={"sTake","sDisposeofCorpse","sDisposeCorpseFail"};
    static const char *const words[3]={"Take","Dispose of Corpse","This body cannot be disposed of."};
    char text[3][80];int i;
    if(strip->words_read)return;
    strip->words_read=1;
    if(AW_LevelupGameRead(keys,3,text[0],(int)sizeof(text[0]),NULL,0,NULL,NULL)<0)for(i=0;i<3;i++)text[i][0]=0;
    for(i=0;i<3;i++)if(!text[i][0])Q_strcpy_bounded(text[i],words[i],sizeof(text[i]));
    Q_strcpy_bounded(strip->take_word,text[0],sizeof(strip->take_word));
    Q_strcpy_bounded(strip->dispose_word,text[1],sizeof(strip->dispose_word));
    Q_strcpy_bounded(strip->dispose_fail,text[2],sizeof(strip->dispose_fail));
}
static int strip_open_as(unsigned reference,const char *name,int owned,int side){
    int corpse=(side&STRIP_CORPSE)!=0;
    side&=~STRIP_CORPSE;
    if(strip || key_dest!=key_game || !sv.active)return 0;
    if(!(strip=(strip_t *)AW_TryMalloc(sizeof(strip_t)))){AW_UISubtitle(name,"Not enough memory to open it.",3);return 1;}
    memset(strip,0,sizeof(*strip));
    strip->reference=reference;strip->owned=owned;Q_strcpy_bounded(strip->title,name,sizeof(strip->title));
    strip->world=sv.worldmodel;
    {const float *at=player_at();if(at){strip->at[0]=at[0];strip->at[1]=at[1];strip->at[2]=at[2];}}
    strip->list.columns=1;
    strip->body=side==STRIP_BODY;
    /* CORPSE-DISPOSE-MISSING-65: a dead actor's body offers Dispose of Corpse unless it must stay (its record is
     * Persistent: the original shows no button there), with the game's words */
    if((strip->corpse=corpse)!=0){
        strip->disposable=aw_cstrip_share.dispose && aw_cstrip_share.disposable && aw_cstrip_share.disposable(reference)>0;
        strip_words();
    }
    /* DIALOGUE-COMPANION-SHARE-MISSING-68: the game's "Profit Value" (sProfitValue, Tribunal's and Bloodmoon's), read
     * once with the open */
    if((strip->share=side==STRIP_SHARE)!=0 && (!AW_LevelupGameText("sProfitValue",strip->profit_word,sizeof(strip->profit_word)) ||
                                               !strip->profit_word[0]))
        Q_strcpy_bounded(strip->profit_word,"Profit Value",sizeof(strip->profit_word));
    {   /* CONTAINER-STRIP-TAKE-STALL-59: the container's data read once here, not again on every take or put;
         * TRADEHOUSE-LONG-FRAME-59: an open of 100 ms or more says so */
        double t0=Sys_FloatTime(),t1;
        /* a share and a body hold no container data: their side is the actor record */
        if(side==STRIP_CONTAINER)AW_ContainerHold(reference);
        t1=Sys_FloatTime();
        strip_fill();
        if(Sys_FloatTime()-t0>=.1)Con_Printf("Container strip: the open held the frame %d ms (contents and owner %d ms, names %d ms).\n",
            (int)((Sys_FloatTime()-t0)*1000),(int)((t1-t0)*1000),(int)((Sys_FloatTime()-t1)*1000));
        /* AREA-TABLES-59: every open measured with developer 1 (the pictures follow in the first drawn frame) */
        else Con_DPrintf("Container strip: open %d ms (contents and owner %d ms, names %d ms).\n",
            (int)((Sys_FloatTime()-t0)*1000),(int)((t1-t0)*1000),(int)((Sys_FloatTime()-t1)*1000));
        strip_pictures_pending=1;
    }
    strip_dirty=STRIP_DIRTY_FRAMES;
    IN_AWClearButtons();
    return 1;
}
/* DIALOGUE-COMPANION-SHARE-MISSING-68 (aw_cstrip.h): the share on a companion, now or after the talk window */
int AW_CStripShareOpen(unsigned reference,const char *name){
    if(!aw_cstrip_share.items || !aw_cstrip_share.move || !reference ||
       (aw_cstrip_share.here && !aw_cstrip_share.here(reference)))return 0;
    if(!strip_open_as(reference,name?name:"",0,STRIP_SHARE))return 0;
    Con_DPrintf("Companion Share: %s, %d things, %s\n",name?name:"",strip?strip->list.count[AW_CSTRIP_CONTAINER]:0,
                strip && strip->has_profit?"with a profit":"no profit kept");
    return strip!=NULL;
}
void AW_CStripShareLater(unsigned reference,const char *name){
    share_pending=reference;share_pending_world=sv.worldmodel;
    Q_strcpy_bounded(share_pending_name,name?name:"",sizeof(share_pending_name));
}
/* the share asked for from the talk window opens once play has the keys again (the window has gone); a new map or no
 * game drops it (a load, a New Game, a teleport by a script) */
static void share_later(void){
    unsigned reference=share_pending;
    if(!reference)return;
    if(!sv.active || share_pending_world!=sv.worldmodel){share_pending=0;return;}
    if(key_dest!=key_game || AW_WorldUIActive())return;
    share_pending=0;
    if(!AW_CStripShareOpen(reference,share_pending_name))Con_Printf("Companion Share: %s cannot share now.\n",share_pending_name);
}
/* LOOT-WINDOW-LAYOUT-60 / CORPSE-DISPOSE-MISSING-65: the rows with the buttons laid out together from their labels'
 * widths in the UI's small font (Close; Take All, or a share's load bar of a least button's width; a body's Dispose of
 * Corpse when the strip offers it) and the two side names' widths: the drawing, the clicks and the screen report all
 * take the second name's place from here (aw_cstrip_rules.c AW_CStripLayoutNames).
 * title_fit: the title as it is shown, in the small font set by the caller: whole, or, when it is wider than ROOM even on
 * a row of its own, as many letters as fit with "..." after them (as aw_miniwind.c AW_MenuHeaderLines ends a header);
 * its width. No name of the game is that wide on 320 pixels. */
static int title_fit(int room){
    int w,cut=(int)strlen(strip->title);
    strcpy(strip->shown,strip->title);
    while((w=AW_UIWidth(strip->shown))>room && cut>1)strcpy(strip->shown+--cut,"...");
    return w;
}
static void layout(aw_cstrip_layout_t *o){
    int label[AW_CSTRIP_BUTTONS],second_w,title_w;
    AW_UISmallBegin();
    label[AW_CSTRIP_CLOSE]=AW_UIWidth("Close");
    label[AW_CSTRIP_TAKE_ALL]=strip && strip->share?1:AW_UIWidth("Take All");
    label[AW_CSTRIP_DISPOSE]=strip && strip->disposable && strip->dispose_word[0]?AW_UIWidth(strip->dispose_word):0;
    second_w=AW_UIWidth("Inventory");
    title_w=strip?title_fit(AW_CStripTitleRoom((int)vid.width,second_w)):0;
    AW_UISmallEnd();
    AW_CStripLayoutNames((int)vid.width,(int)vid.height,r_refdef.vrect.y+r_refdef.vrect.height,AW_ConsoleCharWidth(),
                         AW_ConsoleCharHeight(),title_w,second_w,label,o);
}
/* INVENTORY-BROWSER-ARROWS-66: the page arrows are the race page's triangles (aw_ui_arrow.h), always drawn, left in
 * the frame's margin and right after the last cell, centred on the cells; greyed when the side shown has no more that
 * way, lit under the pointer and for a moment after a key moved that way; a click pages by the cells in view. */
#define ARROW_SLACK 2
#define ARROW_KEY_LIT .25
static int arrow_key_dir=-1;static double arrow_key_until;
static void arrow_place(const aw_cstrip_layout_t *o,int dir,int *x,int *y){
    *x=dir==AW_UI_ARROW_LEFT?AW_CSTRIP_FRAME:o->left+o->columns*STRIP_CELL;
    *y=o->cells_y+(STRIP_CELL-2-AW_UI_ARROW_SPAN)/2;
}
static int arrow_can(const aw_cstrip_list_t *l,int dir){
    return dir==AW_UI_ARROW_LEFT?l->first[l->side]>0:l->first[l->side]+l->columns<l->count[l->side];
}
static int arrow_under_pointer(const aw_cstrip_layout_t *o,int dir){
    int x,y;
    arrow_place(o,dir,&x,&y);
    return AW_UIArrowHit(x,y,dir,ARROW_SLACK,mouse_x,mouse_y);
}
static void arrow_key(int dir){arrow_key_dir=dir;arrow_key_until=Sys_FloatTime()+ARROW_KEY_LIT;}
/* LOOT-WINDOW-LAYOUT-60: a line in the console font (the key help, the name and the properties), clipped at RIGHT;
 * RED (a palette index) for an owned container's entries, -1 the console's own colour */
static void ctext(int x,int y,const char *s,int right,int red){
    int w=AW_ConsoleCharWidth(),n=0;
    if(w<1)w=8;
    for(;s && s[n] && x+(n+1)*w<=right;n++){
        if(red>=0)AW_ConsoleCharacterRed(x+n*w,y,(unsigned char)s[n],red);
        else AW_ConsoleCharacter(x+n*w,y,(unsigned char)s[n]);
    }
    /* DBG-SCREEN-REPORT-73: the line as drawn, one text, while the screen report records the frame (aw_layout.h
     * AW_LayoutRecording, NULL in play: one test a line drawn) */
    if(AW_LayoutRecording && n){
        char shown[AW_SCREEN_TEXT];int h=AW_ConsoleCharHeight();
        if(n>(int)sizeof(shown)-1)n=(int)sizeof(shown)-1;
        memcpy(shown,s,(size_t)n);shown[n]=0;
        AW_LayoutRecord(AW_LAYOUT_TEXT,x,y,n*w,h<1?8:h,shown);
    }
}
/* DIALOGUE-COMPANION-SHARE-MISSING-68: COUNT of ID out of the companion (PUT 0) or into it (1), through its hook; and
 * out of a body or into it (BODY-SEARCH-NOT-ACTOR-RECORD-70: the same record, no theft, no profit) */
static int share_move(const char *id,int count,int put,const char **why){
    *why="item";
    return aw_cstrip_share.move?aw_cstrip_share.move(strip->reference,id,count,put,why):0;
}
/* the closing question (companionwindow.cpp 193-216) through the box pipeline: the game's text and buttons, the frame
 * of aw_msgbox_rules.c AW_MsgBoxPlan for the text's lines, the buttons sized to their labels. Read when it opens. */
static void ask_open(void){
    static const char *const keys[3]={"sCompanionWarningMessage","sCompanionWarningButtonOne","sCompanionWarningButtonTwo"};
    static const char *const words[3]={"Your mercenary is poorer now than when he contracted with you. Your mercenary will "
        "quit if you do not give him gold or goods to bring his Profit Value to a positive value.",
        "Let the mercenary quit.","Return to Companion Share display."};
    char (*text)[400];const char *buttons[2];int k;   /* the words on the heap while it opens (the 68k stack is small) */
    if(strip->ask || !(text=(char (*)[400])AW_TryMalloc(3*400)))return;
    if(!(strip->ask=(aw_msgbox_t *)AW_TryMalloc(sizeof(aw_msgbox_t)))){free(text);return;}
    for(k=0;k<3;k++)if(!AW_LevelupGameText(keys[k],text[k],400) || !text[k][0])Q_strcpy_bounded(text[k],words[k],400);
    buttons[0]=text[1];buttons[1]=text[2];
    AW_MsgBoxReset(strip->ask);AW_MsgBoxOpen(strip->ask,text[0],buttons,2);
    free(text);
    strip->ask->selection=1;                   /* the keys start on going back (no quitting by a stray Enter) */
    Con_DPrintf("Companion Share: closing with the profit at %d asks first\n",strip->profit);
}
/* SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72: the question's layout as a game box's (aw_msgbox.c box_frame): aw_msgbox_rules.c
 * AW_MsgBoxPlan from the text as it is drawn and the labels in the UI font (its two long labels stand one under the
 * other; before, each was held to half the row and drawn over the frames) */
static int ask_frame(aw_msgbox_plan_t *p,int *shown){
    char line[160];const char *rest,*labels[AW_MSGBOX_BUTTONS];int lh,n=0,i,lw,widest=0,w=vid.width-16<300?(int)vid.width-16:300;
    lh=AW_UIHeight();if(lh<8)lh=8;
    for(rest=strip->ask->text;rest && *rest && n<AW_MSGBOX_LINES;n++){
        rest=AW_UILine(rest,w-12-16,line,sizeof(line));
        if((lw=AW_UIWidth(line))>widest)widest=lw;
    }
    for(i=0;i<strip->ask->count && i<AW_MSGBOX_BUTTONS;i++)labels[i]=strip->ask->button[i];
    AW_MsgBoxPlan(p,strip->ask->count,labels,AW_UIWidth,lh,widest,n,vid.width,vid.height);
    /* UI-TEXT-FIT-ALL-BOXES-73 (3): as aw_msgbox.c box_frame, the text in the console font when its lines do not fit */
    if(p->lines<n){int small_widest,small_lines_n=AW_MsgBoxSmallText(strip->ask->text,w-12-16,&small_widest);
        AW_MsgBoxPlanSmallText(p,strip->ask->count,labels,AW_UIWidth,lh,small_widest,small_lines_n,vid.width,vid.height);}
    if(shown)*shown=p->lines;
    return p->lines*p->line_h;
}
/* a key while the question is up: button one closes the share, two (and Escape) goes back to it */
static int ask_key(int key){
    int k=0,chosen;aw_msgbox_plan_t plan;
    if(key==K_ESCAPE){free(strip->ask);strip->ask=NULL;return 1;}
    if(key==K_LEFTARROW || key==K_UPARROW || key=='a' || key=='A' || key=='w' || key=='W')k=AW_MSGKEY_PREVIOUS;
    else if(key==K_RIGHTARROW || key==K_DOWNARROW || key==K_TAB || key=='d' || key=='D' || key=='s' || key=='S')
        k=AW_MSGKEY_NEXT;
    else if(key==K_ENTER || key==K_SPACE || key=='e' || key=='E')k=AW_MSGKEY_CHOOSE;
    else if(key=='1' || key=='2')k=AW_MSGKEY_DIGIT+(key-'0');
    else if(key==K_MOUSE1){
        int i;ask_frame(&plan,NULL);
        if((i=AW_MsgBoxPlanButtonAt(&plan,mouse_x,mouse_y))<0)return 1;
        strip->ask->selection=i;k=AW_MSGKEY_CHOOSE;
    }
    if(!k || (chosen=AW_MsgBoxKey(strip->ask,k))<0)return 1;
    Con_DPrintf("Companion Share: question answered with button %d\n",chosen+1);
    if(chosen==0)strip_close();               /* the mercenary quits: his script reads the profit below 0 */
    else{free(strip->ask);strip->ask=NULL;}
    return 1;
}
static void ask_draw(void){
    int i,*f,h,lines,shown,gold=AW_UIColor(223,199,144),grey=AW_UIColor(150,130,100),colour;aw_msgbox_plan_t plan;
    char line[AW_MSGBOX_LABEL];
    lines=ask_frame(&plan,&shown);f=plan.frame;
    AW_UIBox(f[0],f[1],f[2],f[3]);
    if(plan.text_small)AW_MsgBoxSmallTextDraw(f,strip->ask->text,(vid.width-16<300?(int)vid.width-16:300)-12-16,shown,gold);
    else AW_UICenteredLinesUpTo(f[0]+6,f[1]+4,f[2]-12,lines+8,strip->ask->text,shown);
    for(i=0;i<strip->ask->count;i++){   /* as aw_msgbox.c button_draw */
        const int *r=plan.rect[i];
        colour=i==strip->ask->selection?gold:grey;
        AW_UIBox(r[0],r[1],r[2],r[3]);
        if(i==strip->ask->selection)AW_UIFill(r[0]+3,r[1]+3,r[2]-6,r[3]-6,AW_UIColor(70,52,30));
        if(plan.small[i]){AW_MsgBoxSmallLabelDraw(r,strip->ask->button[i],colour);continue;}
        if(!plan.split[i]){AW_UITextBox(r[0],r[1],r[2],r[3],strip->ask->button[i],colour);continue;}
        h=(r[3]-8)/2;
        AW_UITextBox(r[0],r[1]+4,r[2],h,AW_MsgBoxPlanLabelLine(&plan,i,strip->ask->button[i],0,line,sizeof(line)),colour);
        AW_UITextBox(r[0],r[1]+4+h,r[2],h,AW_MsgBoxPlanLabelLine(&plan,i,strip->ask->button[i],1,line,sizeof(line)),colour);
    }
}
const char *AW_InventoryBoundLine(const char *id);   /* aw_inventory.c: a bound item's refusal line, NULL else */
/* LOOT-STACK-TAKEN-ONE-BY-ONE-76: what the count box chose (HOW 3) */
static int act_count;
/* CORPSE-DISPOSE-MISSING-65: 1 when the last Take All left something the player could not carry */
static int take_all_refused;
/* ITEM-UP-DOWN-SOUNDS-SILENT-73 (SFX-ALL-MAPPED-73): the window's moves sound as the original's, through the windows'
 * sound player (aw_inventory.h aw_worldui_sound: the record's own sound): a thing taken or put in one step, its kind's
 * down sound (OpenMW 0.53 apps/openmw/mwgui/itemtransfer.hpp apply 69, the window's one-step move); Take All, the first
 * thing's up sound (mwgui/container.cpp onTakeAllButtonClicked 259-267); nothing when nothing moved. */
static void strip_sound(const char *id,int up){
    aw_inventory_item_t it;const char *s;
    if(id && id[0] && aw_worldui_sound && AW_InventoryRead(id,&it) && (s=AW_InventoryItemSound(&it,up))!=NULL)
        (void)aw_worldui_sound(s);
}
/* HOW: 0 one, 1 the stack, 2 everything in the container, 3 the count box's number (act_count) */
static void strip_act(int how){
    aw_cstrip_list_t *l=&strip->list;const aw_cstrip_entry_t *e=AW_CStripSelected(l);const char *why="",*bound;
    char line[96],first[64];int moved=0,i,refused=-1,amount;
    strip_dirty=STRIP_DIRTY_FRAMES;
    if(how==2){
        if(l->side!=AW_CSTRIP_CONTAINER)return;
        first[0]=0;
        if(l->count[AW_CSTRIP_CONTAINER]>0)Q_snprintf(first,sizeof(first),"%s",l->row[AW_CSTRIP_CONTAINER][0].id);
        for(i=0;i<l->count[AW_CSTRIP_CONTAINER];i++){
            const aw_cstrip_entry_t *t=&l->row[AW_CSTRIP_CONTAINER][i];
            int n=on_record()?share_move(t->id,t->count,0,&why):
                  AW_ContainerTake(strip->reference,t->id,t->count,strip->owned,&why);
            if(!n && !strcmp(why,"capacity")){refused=i;break;}
            moved+=n;
        }
        take_all_refused=refused>=0;
        if(moved)strip_sound(first,1);
        if(refused>=0)AW_InventoryRefused(strip->title,l->row[AW_CSTRIP_CONTAINER][refused].id,
                                          l->row[AW_CSTRIP_CONTAINER][refused].count);
        if(moved && AW_SceneNameLabelsAmiWind()){   /* the AmiWind style says it; the Morrowind style shows no text */
            AW_CStripTakeLine(line,sizeof(line),NULL,0,strip->owned,strip->title,moved);
            AW_UIPickupNotice(line,3);
        }
        strip_fill();return;
    }
    if(!e)return;
    amount=how==3?act_count:how?e->count:1;
    if(amount>e->count)amount=e->count;
    if(amount<1)amount=1;
    if(l->side==AW_CSTRIP_CONTAINER){
        moved=on_record()?share_move(e->id,amount,0,&why):
              AW_ContainerTake(strip->reference,e->id,amount,strip->owned,&why);
        if(moved)strip_sound(e->id,0);
        if(moved && AW_SceneNameLabelsAmiWind()){AW_CStripTakeLine(line,sizeof(line),e->name,moved,strip->owned,NULL,0);AW_UIPickupNotice(line,3);}
        else if(!strcmp(why,"capacity"))AW_InventoryRefused(strip->title,e->id,amount);
    }else if((bound=AW_InventoryBoundLine(e->id))!=NULL){
        /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72: a bound item stays with the player, put in no container, given to no companion
         * and left on no body: the original's line (sBarterDialog12; OpenMW 0.53 mwgui/itemtransfer.hpp 33-36,
         * companionwindow.cpp 85-88, draganddrop.cpp 107-113) */
        AW_UISubtitle(strip->title,bound,3);
    }else{
        moved=on_record()?share_move(e->id,amount,1,&why):AW_ContainerPut(strip->reference,e->id,amount,&why);
        if(moved)strip_sound(e->id,0);
        else AW_UISubtitle(strip->title,"Cannot put it here.",3);
    }
    strip_fill();
}
/* CONTAINER-STRIP-TAKE-STALL-59: a take or a put that holds the frame for long says so in the console (and the
 * remote console log), so a slow one is measured, never mistaken for a hang */
static void strip_act_timed(int how){
    double start=Sys_FloatTime(),took;
    strip_act(how);
    if((took=Sys_FloatTime()-start)>=.1)Con_Printf("Container strip: the %s held the frame %d ms.\n",
        strip && strip->list.side==AW_CSTRIP_INVENTORY?"put":"take",(int)(took*1000));
    else Con_DPrintf("Container strip: %s %d ms.\n",strip && strip->list.side==AW_CSTRIP_INVENTORY?"put":"take",(int)(took*1000));
    strip_pictures_pending=1;
}
/* LOOT-STACK-TAKEN-ONE-BY-ONE-76: Enter, or a click on the selected cell, over a stack of more than one asks how many
 * first: the world UI's count box (aw_statswin.h AW_WorldUICountBoxOver, the box the barter and the inventory use),
 * the game's sTake over the thing's name, 1 to the stack, starting at the whole stack; OK moves that many (HOW 3),
 * Cancel nothing. Both ways: a take from the container side, a put from the inventory side. The original's rule as
 * OpenMW 0.51 keeps it (mwgui/container.cpp onItemSelected 86-109 and inventorywindow.cpp 337-349: a stack opens the
 * count dialog with "#{sTake}" and the name; Ctrl takes one, Shift the whole stack without it; countdialog.cpp
 * openCountDialog sets the slider to the whole stack). A single thing, a bound one (refused as before) or no box to
 * open moves one at once. E, the use key, Q and T keep moving one, the stack and everything. */
static void stack_ok(int count){
    const aw_cstrip_entry_t *e;
    if(!strip || strip->list.side!=strip->stack_side || !(e=AW_CStripSelected(&strip->list)) ||
       Q_strcasecmp((char *)e->id,strip->stack_id))return;   /* the list changed under the box: nothing moves */
    act_count=count;
    strip_act_timed(3);
}
static void strip_stack(void){
    const aw_cstrip_entry_t *e=AW_CStripSelected(&strip->list);
    if(!e)return;
    if(e->count>1 && !(strip->list.side==AW_CSTRIP_INVENTORY && AW_InventoryBoundLine(e->id))){
        strip_words();
        if(AW_WorldUICountBoxOver(strip->take_word,e->name[0]?e->name:e->id,e->count,stack_ok)){
            strip->stack_side=strip->list.side;Q_strcpy_bounded(strip->stack_id,e->id,sizeof(strip->stack_id));
            return;
        }
    }
    strip_act_timed(0);
}
/* CORPSE-DISPOSE-MISSING-65: Dispose of Corpse, the button or its key, on a dead actor's body (the rules of OpenMW 0.51
 * mwgui/container.cpp onDisposeCorpseButtonClicked 280-342, our own code): everything is taken first, as Take All
 * takes it (the container side shown); then the window closes and the script host disposes of the body
 * (aw_cstrip.h DISPOSE: gone for good, its death and death count kept). A body that must stay (Persistent) shows the
 * game's refusal (sDisposeCorpseFail) and stays, as does one whose things the player could not all carry (the
 * refusal of the take is shown; the original carries everything, over-encumbered). */
static void strip_dispose(void){
    unsigned reference=strip->reference;char title[sizeof(strip->title)],fail[80];int gone;
    if(!strip->corpse || !aw_cstrip_share.dispose)return;
    strip_words();
    if(!strip->disposable){AW_UISubtitle(strip->title,strip->dispose_fail,3);return;}
    AW_CStripSide(&strip->list,AW_CSTRIP_CONTAINER);
    take_all_refused=0;
    strip_act_timed(2);
    if(!strip || take_all_refused)return;
    Q_strcpy_bounded(title,strip->title,sizeof(title));Q_strcpy_bounded(fail,strip->dispose_fail,sizeof(fail));
    strip_close();
    gone=aw_cstrip_share.dispose(reference);
    if(gone<0)AW_UISubtitle(title,fail,3);
    Con_DPrintf("Container strip: Dispose of Corpse on %u: %s\n",reference,gone>0?"the body is gone":gone<0?
                "it must stay":"no dead actor here");
}
int AW_CStripMouse(int dx,int dy){
    if(!strip)return 0;
    if(dx || dy)strip_dirty=STRIP_DIRTY_FRAMES;
    mouse_x+=dx;mouse_y+=dy;
    if(mouse_x<0)mouse_x=0;
    if(mouse_x>(int)vid.width-1)mouse_x=(int)vid.width-1;
    if(mouse_y<0)mouse_y=0;
    if(mouse_y>(int)vid.height-1)mouse_y=(int)vid.height-1;
    /* LOOT-STACK-TAKEN-ONE-BY-ONE-76: the count box's slider follows the pointer while the button is held */
    AW_WorldUICountBoxOverPointer(mouse_x,mouse_y,keydown[K_MOUSE1]);
    if(strip->ask && (dx || dy)){   /* the pointer over a button of the closing question chooses it (as a game box) */
        aw_msgbox_plan_t plan;int i;
        ask_frame(&plan,NULL);
        if((i=AW_MsgBoxPlanButtonAt(&plan,mouse_x,mouse_y))>=0)strip->ask->selection=i;
    }
    return 1;
}
/* CORPSE-DISPOSE-MISSING-65: the Dispose of Corpse button stands with Take All and Close (LOOT-WINDOW-LAYOUT-60: the
 * layout's buttons, as the original's window has the three in one row), as wide as its word in the UI's small font
 * needs; the layout has none when the strip offers none (no body, or one that must stay). */
#define STRIP_DISPOSE_KEY AW_CSTRIP_DISPOSE_KEY
#define STRIP_DISPOSE_CLICK -1
/* the title row's targets: the buttons (Close, Take All, a body's Dispose of Corpse) and the two side names */
static int click(void){
    int i;aw_cstrip_list_t *l=&strip->list;aw_cstrip_layout_t o;
    layout(&o);
    switch(AW_CStripButtonAt(&o,mouse_x,mouse_y)){
    case AW_CSTRIP_CLOSE:return K_ESCAPE;
    case AW_CSTRIP_TAKE_ALL:return strip->share?0:'t';   /* a share's load bar stands there */
    case AW_CSTRIP_DISPOSE:return STRIP_DISPOSE_CLICK;
    }
    if(mouse_y>=o.names_y && mouse_y<o.names_y+o.names_h)return mouse_x<AW_CSTRIP_SIDE_X(&o)?'1':'2';
    if(mouse_y>=o.title_y && mouse_y<o.title_y+AW_CSTRIP_TITLE)return 0;   /* the buttons' own row beside them */
    /* INVENTORY-BROWSER-ARROWS-66: an arrow pages (a greyed one does nothing) */
    if(arrow_under_pointer(&o,AW_UI_ARROW_LEFT)){if(arrow_can(l,AW_UI_ARROW_LEFT))return K_PGUP;return 0;}
    if(arrow_under_pointer(&o,AW_UI_ARROW_RIGHT)){if(arrow_can(l,AW_UI_ARROW_RIGHT))return K_PGDN;return 0;}
    i=AW_CStripCell(l,mouse_x,mouse_y,o.left,o.cells_y,STRIP_CELL,STRIP_CELL);
    if(i<0)return 0;
    /* LOOT-STACK-TAKEN-ONE-BY-ONE-76: the selected cell again: a stack asks how many (Enter's way); Ctrl one, Shift
     * the whole stack (OpenMW 0.51 container.cpp 88-90, as the barter's cells) */
    if(i==l->selected[l->side])return keydown[K_CTRL]?'e':keydown[K_SHIFT]?'q':K_ENTER;
    l->selected[l->side]=i;AW_CStripClamp(l);
    return 0;
}
int AW_CStripKey(int key){
    aw_cstrip_list_t *l;
    if(!strip)return 0;
    if(strip_gone()){strip_close();return 0;}
    l=&strip->list;
    strip_dirty=STRIP_DIRTY_FRAMES;
    if(strip->ask)return ask_key(key);   /* DIALOGUE-COMPANION-SHARE-MISSING-68: the closing question has the keys */
    /* LOOT-STACK-TAKEN-ONE-BY-ONE-76: the count box over a stack has every key and click until OK or Cancel / Esc */
    if(AW_WorldUICountBoxOverKey(key,mouse_x,mouse_y))return 1;
    if(key==K_MOUSE1 && !(key=click()))return 1;
    /* CORPSE-DISPOSE-MISSING-65: the button, or its key on a body (the key bound to the use command keeps its use) */
    if(key==STRIP_DISPOSE_CLICK || (strip->corpse && (key==STRIP_DISPOSE_KEY || key==STRIP_DISPOSE_KEY-'a'+'A') &&
                                    !AW_TextKeyIs(key,"+aw_use"))){strip_dispose();return 1;}
    switch(key){
    case K_ESCAPE:
        /* a share with its profit below 0 asks before it closes (companionwindow.cpp exit) */
        if(strip->share && AW_CStripShareAsks(strip->has_profit,strip->profit)){ask_open();if(strip->ask)return 1;}
        strip_close();return 1;
    case K_LEFTARROW:case 'a':case 'A':AW_CStripMove(l,-1);arrow_key(AW_UI_ARROW_LEFT);return 1;
    case K_RIGHTARROW:case 'd':case 'D':AW_CStripMove(l,1);arrow_key(AW_UI_ARROW_RIGHT);return 1;
    case K_PGUP:AW_CStripMove(l,-l->columns);arrow_key(AW_UI_ARROW_LEFT);return 1;
    case K_PGDN:AW_CStripMove(l,l->columns);arrow_key(AW_UI_ARROW_RIGHT);return 1;
    case K_TAB:case K_UPARROW:case K_DOWNARROW:case 'w':case 'W':case 's':case 'S':AW_CStripSide(l,-1);return 1;
    case '1':AW_CStripSide(l,AW_CSTRIP_CONTAINER);return 1;
    case '2':AW_CStripSide(l,AW_CSTRIP_INVENTORY);return 1;
    case 'e':case 'E':strip_act_timed(0);return 1;
    case K_ENTER:strip_stack();return 1;   /* LOOT-STACK-TAKEN-ONE-BY-ONE-76: a stack asks how many */
    case 'q':case 'Q':strip_act_timed(1);return 1;
    case 't':case 'T':strip_act_timed(2);return 1;
    }
    /* PROMPT-KEYS-BOUND-75: the key bound to the use command takes or puts too (the key line names it) */
    if(AW_TextKeyIs(key,"+aw_use")){strip_act_timed(0);return 1;}
    return 1;   /* every other key waits while the strip is open */
}
void AW_CStripDraw(void){
    static int white=-1,red,grey,gold;
    int left,columns,c,y,right=(int)vid.width-AW_CSTRIP_FRAME-4;aw_cstrip_list_t *l;const aw_cstrip_entry_t *e;char line[96];
    aw_cstrip_layout_t o;
    if(!strip)share_later();   /* DIALOGUE-COMPANION-SHARE-MISSING-68: a share the talk window asked for */
    if(!strip)return;
    if(strip_gone()){strip_close();return;}
    if(white<0){white=AW_UIColor(255,255,255);red=AW_UIColor(220,40,40);grey=AW_UIColor(150,140,120);
                gold=AW_UIColor(223,199,144);}
    l=&strip->list;
    layout(&o);left=o.left;columns=o.columns;
    if(l->columns!=columns){l->columns=columns;AW_CStripClamp(l);}
    AW_UIBox(0,o.top,(int)vid.width,o.bottom-o.top);
    AW_UISmallBegin();
    /* the title row: the container (red when owned: taking is theft), the inventory side, and the buttons together
     * (LOOT-WINDOW-LAYOUT-60: the house button, aw_ui.c AW_UIButton, its label centred inside the frame, the row as high
     * as the original's buttons; the layout's rectangles, the ones a click reads) */
    AW_UITextBox(left,o.names_y,AW_UIWidth(strip->shown),o.names_h,strip->shown,
                 l->side==AW_CSTRIP_CONTAINER?(strip->owned?red:gold):grey);
    AW_UITextBox(o.second_x,o.names_y,AW_UIWidth("Inventory"),o.names_h,"Inventory",
                 l->side==AW_CSTRIP_INVENTORY?gold:grey);
    {const int *b=o.button[AW_CSTRIP_DISPOSE];   /* CORPSE-DISPOSE-MISSING-65 */
     if(b[2])AW_UIButton(b[0],b[1],b[2],b[3],strip->dispose_word,0,white);
     b=o.button[AW_CSTRIP_TAKE_ALL];
     if(!strip->share)AW_UIButton(b[0],b[1],b[2],b[3],"Take All",0,strip->owned?red:white);
     b=o.button[AW_CSTRIP_CLOSE];
     AW_UIButton(b[0],b[1],b[2],b[3],"Close",0,white);}
    AW_UISmallEnd();
    if(strip->share){
        /* DIALOGUE-COMPANION-SHARE-MISSING-68: the companion's load where Take All stands, on the inventory's burden bar
         * (aw_worldui.c inventory_burden: the magicka bar's art, "N/M" in the item list's small glyphs with a shadow;
         * companionwindow.cpp updateEncumbranceBar: ceil of the encumbrance over the capacity), 8 rows high, centred
         * in the row */
        const int *b=o.button[AW_CSTRIP_TAKE_ALL];
        int shown=(int)strip->load,max=(int)strip->capacity,w,by=b[1]+(b[3]-8)/2;
        if((float)shown<strip->load)shown++;
        AW_UIBar(b[0],by,b[2],8,1,max>0?(float)shown/(float)max:shown>0?1.0f:0.0f);
        Q_snprintf(line,sizeof(line),"%d/%d",shown,max);
        w=(int)strlen(line)*4;if(w>b[2])w=b[2];
        AW_SmallStringColor(b[0]+(b[2]-w)/2+1,b[1]+(b[3]-5)/2+1,w,line,AW_UIColor(0,0,0));
        AW_SmallStringColor(b[0]+(b[2]-w)/2,b[1]+(b[3]-5)/2,w,line,white);
    }
    /* the cells: picture, count, the selected one framed */
    y=o.cells_y;
    {double t0=Sys_FloatTime();int loaded=0;
     for(c=0;c<columns;c++){
        int i=l->first[l->side]+c;char key[64];
        if(i>=l->count[l->side])break;
        /* ITEM-ICONS-MISSING-62: the item's own picture, the one the inventory window shows ("big:" then "inv:") */
        Q_snprintf(key,sizeof(key),"item*%s",l->row[l->side][i].id);
        if(strcmp(strip->icon[c].key,key))loaded++;
        AW_IconLoadItem(&strip->icon[c],l->row[l->side][i].id);
     }
     /* the pictures' share of an open or a change (aw_magic stats: how many came from the area tables) */
     if(strip_pictures_pending && loaded)
        Con_DPrintf("Container strip: %d pictures in %d ms.\n",loaded,(int)((Sys_FloatTime()-t0)*1000));
     strip_pictures_pending=0;}
    /* INVENTORY-BROWSER-ARROWS-66: the page arrows (were "<" and ">" in the console font, shown only with more) */
    {int dir,ax,ay,lit_key=arrow_key_dir>=0 && Sys_FloatTime()<arrow_key_until;
     if(arrow_key_dir>=0 && !lit_key){arrow_key_dir=-1;strip_dirty=STRIP_DIRTY_FRAMES;}   /* the key's light goes out */
     for(dir=AW_UI_ARROW_LEFT;dir<=AW_UI_ARROW_RIGHT;dir++){
        int can=arrow_can(l,dir);
        arrow_place(&o,dir,&ax,&ay);
        AW_UIPageArrow(ax,ay,dir,!can?AW_UI_ARROW_GREYED:
                       (arrow_under_pointer(&o,dir) || (lit_key && arrow_key_dir==dir))?AW_UI_ARROW_LIT:AW_UI_ARROW_ON);
     }}
    for(c=0;c<columns;c++){
        int i=l->first[l->side]+c,x=left+c*STRIP_CELL;
        AW_UIFill(x,y,STRIP_CELL-2,STRIP_CELL-2,AW_UIColor(0,0,0));   /* the item slots are black (ITEM-ICONS-MISSING-62) */
        if(i>=l->count[l->side])continue;
        e=&l->row[l->side][i];
        if(i==l->selected[l->side]){AW_UIFill(x-1,y-1,STRIP_CELL,1,gold);AW_UIFill(x-1,y+STRIP_CELL-2,STRIP_CELL,1,gold);
                                    AW_UIFill(x-1,y-1,1,STRIP_CELL,gold);AW_UIFill(x+STRIP_CELL-2,y-1,1,STRIP_CELL,gold);}
        /* the picture fills its cell, centred with an even margin (the shared slot fit, aw_icons.c AW_IconDrawFit,
         * ITEM-ICONS-MISSING-62); only an item that truly has no picture shows its name in the console font, wrapped
         * over the cell's lines (never cut to a few letters) */
        if(AW_IconLoadItem(&strip->icon[c],e->id)){
            AW_IconDrawFit(&strip->icon[c],x,y,STRIP_CELL-2,STRIP_CELL-2,AW_UIColor(0,0,0));
        }else{
            int cols=(STRIP_CELL-4)/o.char_w,rows=(STRIP_CELL-4)/o.char_h,r;const char *p=e->name;
            for(r=0;r<rows && p && *p;r++){
                int n,cut;
                while(*p==' ')p++;
                n=(int)strlen(p);cut=n>cols?cols:n;
                if(n>cols){int b=cut;while(b>0 && p[b]!=' ')b--;if(b>0)cut=b;}
                Q_strcpy_bounded(line,p,cut+1<(int)sizeof(line)?cut+1:(int)sizeof(line));
                ctext(x+2,y+2+r*o.char_h,line,x+STRIP_CELL-2,-1);
                p+=cut;
            }
        }
        if(e->count>1){Q_snprintf(line,sizeof(line),"%d",e->count);AW_UISmallBegin();
                       AW_UIText(x+STRIP_CELL-3-AW_UIWidth(line),y+STRIP_CELL-12,line,white);AW_UISmallEnd();}
    }
    /* the selected entry, its properties (LOOT-WINDOW-ITEM-PROPERTIES-60: as the original's item tooltip) and the keys,
     * in the console font */
    {   /* DIALOGUE-COMPANION-SHARE-MISSING-68: "Profit Value N" at the name line's right end while the companion's script
         * keeps a profit (companionwindow.cpp 179-184), the name cut before it */
        int name_right=right,text_right=right,text_columns=o.text_columns;
        if(strip->share && strip->has_profit){
            int cw=AW_ConsoleCharWidth(),n;if(cw<1)cw=8;
            Q_snprintf(line,sizeof(line),"%s %d",strip->profit_word,strip->profit);
            n=(int)strlen(line);
            ctext(right-n*cw,o.name_y,line,right,strip->profit<0?red:-1);
            name_right=right-(n+1)*cw;
        }
        if((e=AW_CStripSelected(l))!=NULL){
            Q_snprintf(line,sizeof(line),"%s%s",e->name,e->count>1?va(" (%d)",e->count):"");
            ctext(left,o.name_y,line,name_right,l->side==AW_CSTRIP_CONTAINER && strip->owned?red:-1);
            if(AW_InventoryPropertiesLine(e->id,text_columns,line,sizeof(line)))ctext(left,o.props_y,line,text_right,-1);
        }else ctext(left,o.name_y,l->side==AW_CSTRIP_CONTAINER?"Empty.":"You carry nothing to put in.",name_right,-1);
    }
    /* CONTAINER-STEAL-FLAG-CHECK-67 (the maintainer, 18 November 2026): an owned container's take reads "E: Steal" in
     * red (taking is theft), the rest of the keys in the line's own colour. PROMPT-KEYS-BOUND-75: the take or put key is
     * the one bound to the use command (the strip takes it, as E and Enter: AW_CStripKey), named as the controls menu
     * writes it; the strip's own keys by their key codes (aw_textdef.c AW_TextKeyName); before, fixed letters */
    {   char use[16],q[16],t[16],tab[16],x[16],first[40],rest[96];const char *u=AW_TextKeyLabel("+aw_use",use,sizeof(use));
        int container=l->side==AW_CSTRIP_CONTAINER,w=AW_ConsoleCharWidth(),n,k;
        if(w<1)w=8;
        AW_TextKeyName('q',q,sizeof(q));AW_TextKeyName('t',t,sizeof(t));AW_TextKeyName(K_TAB,tab,sizeof(tab));
        Q_snprintf(first,sizeof(first),"%s: %s",u?u:"Use",container?(strip->owned?"Steal":"Take"):"Put");
        n=(int)strlen(first);
        if(container && strip->disposable){
            /* CORPSE-DISPOSE-MISSING-65: a body's Dispose of Corpse key, named as the controls menu writes it; the put
             * key's words go when the whole line would not fit (Tab still turns to the other side) */
            AW_TextKeyName(STRIP_DISPOSE_KEY,x,sizeof(x));
            Q_snprintf(rest,sizeof(rest),"  %s: stack  %s: all  %s: dispose",q,t,x);
            k=(int)strlen(rest);
            if(n+k+7+(int)strlen(tab)<=o.text_columns)Q_snprintf(rest+k,sizeof(rest)-(size_t)k,"  %s: put",tab);
        }
        else if(container)Q_snprintf(rest,sizeof(rest),"  %s: stack  %s: all  %s: put",q,t,tab);
        else Q_snprintf(rest,sizeof(rest),"  %s: stack  %s: back",q,tab);
        ctext(left,o.keys_y,first,right,container && strip->owned?red:-1);
        ctext(left+n*w,o.keys_y,rest,right,-1);
    }
    if(strip->ask){ask_draw();strip_dirty=STRIP_DIRTY_FRAMES;}   /* the closing question over the strip */
    if(AW_WorldUICountBoxOverDraw())strip_dirty=STRIP_DIRTY_FRAMES;   /* LOOT-STACK-TAKEN-ONE-BY-ONE-76: the count box */
    if(!AW_UICursor(mouse_x,mouse_y)){AW_UIFill(mouse_x,mouse_y,2,6,white);AW_UIFill(mouse_x,mouse_y,6,2,white);}
    if(strip_dirty>0){scr_copyeverything=1;strip_dirty--;}
}
/* CONTAINER-STRIP-REDRAW-COST-59: frames left that copy the whole screen (the native test reads it) */
int AW_CStripDirty(void){return strip_dirty;}
/* DBG-SCREEN-REPORT-73 (aw_screen.h, docs/DEBUG_SCREEN_REPORT.md): the strip's part of the screen report: its frame
 * (container; it takes every key and click while open, so it is modal for the report although the keys stay on the
 * game), its title the container's name, its pointer, and its targets from the rectangles click() tests: the title
 * row's buttons (button:close, button:take all, a body's dispose button by its word, with their keys), the two side
 * names (side:container, side:inventory, the keys 1 and 2), the page arrows (arrow:left, arrow:right; on false when that
 * side has no more that way) and the cells in view (item:ID, its record id as rec; the selected cell's click takes or
 * puts, as Enter). While the closing question is up its two buttons are the targets (button:1, button:2), as a message
 * box's. While the count box is over a stack it holds every key and click: no target (its own are not given yet). Its
 * lines are the texts its letters drew (ctext) and the frame's own. */
static int strip_pointer_in(const int r[4]){return mouse_x>=r[0] && mouse_x<r[0]+r[2] && mouse_y>=r[1] && mouse_y<r[1]+r[3];}
void AW_CStripScreen(const aw_screen_sink_t *k){
    aw_cstrip_layout_t o;aw_cstrip_list_t *l;const aw_cstrip_entry_t *e;
    int r[4],i,c,x,y,dir,under,on_button,inventory_w;char key[16];const char *word;
    if(!strip)return;
    layout(&o);
    r[0]=0;r[1]=o.top;r[2]=(int)vid.width;r[3]=o.bottom-o.top;
    if(k->window(k->report,"container",strip->title[0]?strip->title:NULL,1,r)<0)return;
    k->pointer(k->report,"container",mouse_x,mouse_y,keydown[K_MOUSE1]!=0);
    if(strip->ask){   /* ask_key(): the question's buttons, 1 and 2 their keys */
        aw_msgbox_plan_t plan;char number[4];
        ask_frame(&plan,NULL);
        under=AW_MsgBoxPlanButtonAt(&plan,mouse_x,mouse_y);
        for(i=0;i<strip->ask->count && i<AW_MSGBOX_BUTTONS && i<9;i++){
            number[0]=(char)('1'+i);number[1]=0;
            k->target(k->report,"container","button","button",number,plan.rect[i],strip->ask->button[i],NULL,1,i==under,
                      i==strip->ask->selection,i<2?number:NULL);
        }
        return;
    }
    if(AW_WorldUICountBoxOverCount()>0)return;
    l=&strip->list;
    on_button=AW_CStripButtonAt(&o,mouse_x,mouse_y);
    for(i=0;i<AW_CSTRIP_BUTTONS;i++){   /* click(): AW_CStripButtonAt, the share's load bar no button */
        if(o.button[i][2]<=0 || (i==AW_CSTRIP_TAKE_ALL && strip->share))continue;
        word=i==AW_CSTRIP_CLOSE?"Close":i==AW_CSTRIP_TAKE_ALL?"Take All":strip->dispose_word;
        if(i==AW_CSTRIP_CLOSE)Q_snprintf(key,sizeof(key),"Esc");
        else AW_TextKeyName(i==AW_CSTRIP_TAKE_ALL?'t':STRIP_DISPOSE_KEY,key,sizeof(key));
        k->target(k->report,"container","button","button",word,o.button[i],word,NULL,1,on_button==i,0,key);
    }
    /* click(): the names' row, left of AW_CSTRIP_SIDE_X the container's side, from there the inventory's */
    AW_UISmallBegin();inventory_w=AW_UIWidth("Inventory");AW_UISmallEnd();
    r[0]=o.left;r[1]=o.names_y;r[2]=AW_CSTRIP_SIDE_X(&o)-o.left;r[3]=o.names_h;
    k->target(k->report,"container","side","side","container",r,strip->title,NULL,1,on_button<0 && strip_pointer_in(r),
              l->side==AW_CSTRIP_CONTAINER,"1");
    r[0]=AW_CSTRIP_SIDE_X(&o);r[2]=o.second_x+inventory_w-r[0];
    k->target(k->report,"container","side","side","inventory",r,"Inventory",NULL,1,on_button<0 && strip_pointer_in(r),
              l->side==AW_CSTRIP_INVENTORY,"2");
    for(dir=AW_UI_ARROW_LEFT;dir<=AW_UI_ARROW_RIGHT;dir++){   /* click(): AW_UIArrowHit with its slack */
        arrow_place(&o,dir,&x,&y);
        r[0]=x-ARROW_SLACK;r[1]=y-ARROW_SLACK;r[2]=AW_UI_ARROW_W(dir)+2*ARROW_SLACK;r[3]=AW_UI_ARROW_H(dir)+2*ARROW_SLACK;
        k->target(k->report,"container","arrow","arrow",dir==AW_UI_ARROW_LEFT?"left":"right",r,"",NULL,arrow_can(l,dir),
                  arrow_under_pointer(&o,dir),0,dir==AW_UI_ARROW_LEFT?"PgUp":"PgDn");
    }
    under=AW_CStripCell(l,mouse_x,mouse_y,o.left,o.cells_y,STRIP_CELL,STRIP_CELL);
    for(c=0;c<l->columns;c++){   /* click(): AW_CStripCell over the same cells */
        i=l->first[l->side]+c;
        if(i>=l->count[l->side])break;
        e=&l->row[l->side][i];
        r[0]=o.left+c*STRIP_CELL;r[1]=o.cells_y;r[2]=STRIP_CELL;r[3]=STRIP_CELL;
        k->target(k->report,"container","cell","item",e->id,r,e->name[0]?e->name:e->id,e->id,1,i==under,
                  i==l->selected[l->side],i==l->selected[l->side]?"Enter":NULL);
    }
}
/* its change mark for the push: the side, its entries and selection, the page, the question, the count box */
unsigned long AW_CStripScreenMark(void){
    unsigned long m=2166136261UL;int v[10],i;const aw_cstrip_list_t *l;
    if(!strip)return 0;
    l=&strip->list;
    v[0]=l->side;v[1]=l->count[0];v[2]=l->count[1];v[3]=l->selected[l->side];v[4]=l->first[l->side];v[5]=l->columns;
    v[6]=strip->ask!=NULL;v[7]=strip->ask?strip->ask->selection:0;v[8]=strip->share?strip->profit:0;
    v[9]=AW_WorldUICountBoxOverCount();
    for(i=0;i<10;i++)m=(m^(unsigned long)v[i])*16777619UL;
    return m|1UL;
}
