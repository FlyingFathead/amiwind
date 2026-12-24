/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg spawn (DBG-SPAWN-MENU-67, aw_dbgspawn.h): a list box of the people and creatures the build has a model for, as
 * the dbg tp box shows the places (aw_listbox.c: type to find, Up/Down, Enter or a click), with the buttons All / NPCs /
 * Creatures, the selected one's level, health, magicka and Fight with its race and class (a creature: its type), and
 * the switch "spawn in with base attributes" (Space or a click; on by default). The rows come from the actor table's
 * bases (aw_actors.c AW_ActorsBaseEach: the record id and the name of every base that spawns a living actor), held only
 * while the box is open and freed when it closes; a row's properties are read from the actor record (ACTB) when it is
 * selected. Enter spawns the selected one in front of the player (aw_mwhost.c AW_MwscriptSpawn): with the switch on as
 * the game makes it (stats, behaviour, items, its script), off its model only. dbg spawn ID [model] does the same
 * without the box; dbg despawn (aw_companion.c) and dbg despawn all (aw_mwhost.c) take them away again.
 */
#ifndef AW_DBGSPAWN_RULES_ONLY
#include "quakedef.h"
#include "aw_listbox.h"
#include "aw_actors.h"
#include "aw_actorstate.h"
#include "aw_tryalloc.h"
#include "aw_combat_were.h"   /* AW_CombatWerewolfFightAdd: the werewolf's Fight in the stance (GYM-MENU-SPAR-PICKER-75) */
#else
#include <stdio.h>
#include <string.h>
#endif
#include "aw_dbgspawn.h"

/* ---- the rules (no engine dependency) ---- */
static int fold(int c){return c>='A' && c<='Z'?c+32:c;}
int AW_SpawnLabel(const char *name,const char *id,char *out,int size){
    int ni=id?(int)strlen(id):0,nn=name?(int)strlen(name):0,i,k=0;
    if(!ni || size<2 || ni+1>size)return -1;
    if(nn && nn+ni+2>size)nn=size-ni-2;          /* the name gives way: the id must stay whole to be spawned */
    if(nn<0)nn=0;
    for(i=0;i<nn;i++)out[k++]=(char)((unsigned char)name[i]<32?' ':name[i]);   /* a tab or a control: a space */
    if(k)out[k++]='\t';
    memcpy(out+k,id,(size_t)ni);k+=ni;out[k]=0;
    return k;
}
int AW_SpawnLabelId(const char *label,char *out,int size){
    const char *s=label?strchr(label,'\t'):NULL;int n;
    s=s?s+1:label;
    if(size>0)out[0]=0;
    if(!s || !*s || (n=(int)strlen(s))+1>size)return 0;
    memcpy(out,s,(size_t)n+1);
    return 1;
}
/* by name (up to the tab, which sorts before every character: "Rat" before "Rat Queen"), case ignored, then by id */
int AW_SpawnCompare(const char *a,const char *b){
    int x,y;
    for(;;a++,b++){
        x=fold((unsigned char)*a);y=fold((unsigned char)*b);
        if(x!=y || !x)return x-y;
    }
}
/* GYM-MENU-SPAR-PICKER-75 (aw_dbgspawn.h): the on-sight line, declared by its callers (aw_combat.h keys the CHIM world
 * stage) */
int AW_CombatAttacksOnSight(int rating);
int AW_SpawnStance(const aw_combat_ai_t *ai,int kind,int fight,int disposition,int were){
    int rating;
    if(!ai)return AW_SPAWN_STANCE_UNKNOWN;
    rating=AW_CombatFightRating(ai,fight,kind?AW_SPAWN_STANCE_CREATURE_DISPOSITION:disposition,AW_SPAWN_STANCE_DISTANCE)+
           (kind?0:were);
    return AW_CombatAttacksOnSight(rating)?AW_SPAWN_STANCE_HOSTILE:AW_SPAWN_STANCE_PEACEFUL;
}
const char *AW_SpawnStanceWord(int stance){
    return stance==AW_SPAWN_STANCE_HOSTILE?"hostile":stance==AW_SPAWN_STANCE_PEACEFUL?"not hostile":"";
}
int AW_SpawnDetail(const aw_spawn_facts_t *f,char *out,int size){
    static const char *const types[4]={"creature","daedra","undead","humanoid"};
    char line[192],stance[20];int n;
    if(size<1)return 0;
    if(!f){out[0]=0;return 0;}
    stance[0]=0;
    if(*AW_SpawnStanceWord(f->stance))sprintf(stance," (%s)",AW_SpawnStanceWord(f->stance));
    if(f->kind)sprintf(line,"Level %d, health %d, magicka %d, Fight %d%s\t%s",f->level,f->health,f->magicka,f->fight,stance,
                       f->type>=0 && f->type<4?types[f->type]:"creature");
    else sprintf(line,"Level %d, health %d, magicka %d, Fight %d%s\t%.31s%s%.31s",f->level,f->health,f->magicka,f->fight,
                 stance,f->race,f->race[0] && f->cls[0]?" ":"",f->cls);
    n=(int)strlen(line);if(n>size-1)n=size-1;
    memcpy(out,line,(size_t)n);out[n]=0;
    return n;
}
int AW_SpawnMissWords(const char *id,int found,int kind,long places,long rooms,const char *map,char *out,int size){
    static const char *const kinds[]={"nothing","a person","a creature","a container","a door","an activator","a light",
                                      "an item","a levelled list"};
    char line[400];int n;
    if(size<1)return 0;
    if(!id)id="";
    if(found<0)
        sprintf(line,"dbg spawn: %.63s is not in the spawnable table (the id table could not be read to say where it "
                "stands).\n",id);
    else if(!found)
        sprintf(line,"dbg spawn: %.63s is no person or creature of the selected games: neither the spawnable table nor "
                "the id table holds it.\n",id);
    else if(kind!=1 && kind!=2)
        sprintf(line,"dbg spawn: %.63s is %s by the id table, not a person or creature.\n",id,
                kind>=0 && kind<(int)(sizeof(kinds)/sizeof(kinds[0]))?kinds[kind]:"no person or creature");
    else if(rooms>0 && rooms==places)
        sprintf(line,"dbg spawn: %.63s is not in the spawnable table: %s that lives only in rooms (map %.15s%s, %ld "
                "placement%s), its model and parts in the room's own map, which dbg spawn does not read yet; dbg tp id "
                "%.63s goes to it.\n",id,kinds[kind],map,rooms>1?" and others":"",places,places==1?"":"s",id);
    else
        sprintf(line,"dbg spawn: %.63s is not in the spawnable table: %s with %ld placement%s (%ld in rooms%s%.15s); dbg "
                "tp id %.63s goes to it.\n",id,kinds[kind],places,places==1?"":"s",rooms,rooms?", the first ":"",
                rooms?map:"",id);
    n=(int)strlen(line);if(n>size-1)n=size-1;
    memcpy(out,line,(size_t)n);out[n]=0;
    return n;
}
int AW_SpawnHow(const char *word){
    if(!word || !*word)return 1;
    if(!strcmp(word,"full") || !strcmp(word,"attributes"))return 1;
    if(!strcmp(word,"model") || !strcmp(word,"placeholder"))return 0;
    return -1;
}

#ifndef AW_DBGSPAWN_RULES_ONLY
/* ---- the box ---- */
extern int AW_MwscriptActors(void);
static struct {
    char *labels;unsigned long used,cap;     /* the labels one after another, each ending in a NUL */
    unsigned long *at;unsigned char *kind;   /* per row: where its label starts, 0 NPC 1 creature */
    int count,max,shown,failed;
    int *order;                              /* the rows the box shows, sorted, each label once */
    unsigned char *stance;                   /* GYM-MENU-SPAR-PICKER-75: per shown row, AW_SPAWN_STANCE_*; made at the
                                              * first press of Hostile or Not hostile (stance_tried), freed with the rows */
    int stance_tried;
} rows;
static int spawn_full=1;                     /* "spawn in with base attributes": on by default */
static char detail_line[AW_SPAWN_DETAIL];
static int detail_row=-1;
static void (*pick_then)(const char *id);    /* AW_SpawnPick: the chosen id's taker (dbg gym spar), else NULL */

static void rows_free(void){
    free(rows.labels);free(rows.at);free(rows.kind);free(rows.order);free(rows.stance);
    memset(&rows,0,sizeof(rows));detail_row=-1;detail_line[0]=0;pick_then=NULL;
}
/* a block of WANT bytes holding the HAVE bytes of P (P freed); NULL no memory (P kept) */
static void *grown(void *p,unsigned long have,unsigned long want){
    void *q=AW_TryMalloc(want);
    if(!q)return NULL;
    if(p){memcpy(q,p,have);free(p);}
    return q;
}
static void take(void *ctx,const char *id,const char *name,int kind){
    char text[AW_SPAWN_LABEL];int n;void *q;
    (void)ctx;
    if(rows.failed || (n=AW_SpawnLabel(name,id,text,sizeof(text)))<0)return;
    if(rows.count>=rows.max){
        int wanted=rows.max?rows.max*2:512;
        if(!(q=grown(rows.at,sizeof(unsigned long)*(unsigned long)rows.count,sizeof(unsigned long)*(unsigned long)wanted))){rows.failed=1;return;}
        rows.at=(unsigned long *)q;
        if(!(q=grown(rows.kind,(unsigned long)rows.count,(unsigned long)wanted))){rows.failed=1;return;}
        rows.kind=(unsigned char *)q;rows.max=wanted;
    }
    if(rows.used+(unsigned long)n+1>rows.cap){
        unsigned long cap=rows.cap?rows.cap*2:16384;
        while(cap<rows.used+(unsigned long)n+1)cap*=2;
        if(!(q=grown(rows.labels,rows.used,cap))){rows.failed=1;return;}
        rows.labels=(char *)q;rows.cap=cap;
    }
    rows.at[rows.count]=rows.used;rows.kind[rows.count]=(unsigned char)(kind?1:0);rows.count++;
    memcpy(rows.labels+rows.used,text,(size_t)n+1);rows.used+=(unsigned long)n+1;
}
static const char *label_of(int i){return rows.labels+rows.at[i];}
static int by_label(const void *a,const void *b){
    int x=AW_SpawnCompare(label_of(*(const int *)a),label_of(*(const int *)b));
    return x?x:strcmp(label_of(*(const int *)a),label_of(*(const int *)b));
}
static const char *label(void *ctx,int row){(void)ctx;return row>=0 && row<rows.shown?label_of(rows.order[row]):"";}
static int category(void *ctx,int row){
    (void)ctx;
    return row>=0 && row<rows.shown?(rows.kind[rows.order[row]]?AW_SPAWN_CAT_CREATURE:AW_SPAWN_CAT_NPC):AW_SPAWN_CAT_ALL;
}
/* GYM-MENU-SPAR-PICKER-75: a record's stance by the engine's on-sight rule (AW_SpawnStance); unknown without the image's
 * aggro settings */
static int stance_of(const aw_actor_base_t *b){
    if(!AW_CombatAiLoaded())return AW_SPAWN_STANCE_UNKNOWN;
    return AW_SpawnStance(&aw_combat_ai,b->kind,b->fight,b->disposition,b->kind?0:AW_CombatWerewolfFightAdd(1));
}
/* the selected row's properties from its actor record: read when the selection changes, kept while it stays */
static const char *detail(void *ctx,int row){
    aw_spawn_facts_t f;aw_actor_base_t b;char id[64];int r;
    (void)ctx;
    if(row==detail_row)return detail_line;
    detail_row=row;detail_line[0]=0;
    if(row<0 || row>=rows.shown || !AW_SpawnLabelId(label(NULL,row),id,sizeof(id)) || !AW_MwscriptActors() ||
       (r=AW_ActorFind(id))==AW_ACTOR_NONE || !AW_ActorBase(r,&b))return detail_line;
    memset(&f,0,sizeof(f));
    f.kind=b.kind;f.level=b.level;f.health=b.health;f.magicka=b.magicka;f.fight=b.fight;f.flee=b.flee;f.type=b.type;
    f.stance=stance_of(&b);
    if(!b.kind){(void)AW_ActorString((int)b.race,f.race,sizeof(f.race));(void)AW_ActorString((int)b.clas,f.cls,sizeof(f.cls));}
    (void)AW_SpawnDetail(&f,detail_line,sizeof(detail_line));
    return detail_line;
}
/* ---- the stance of every row (GYM-MENU-SPAR-PICKER-75), made when Hostile or Not hostile is first pressed ----
 * The actor table (ACTB) is sorted by the folded id (A-Z folded, every other byte as it is, an unsigned compare: the
 * order AW_ActorFind searches): the shown rows are sorted the same way (a temporary list of their numbers), and one pass
 * down the table reads each record once (its row and its id string) and gives its stance to the rows of that id. A
 * search per row (AW_ActorFind: about twelve probes of three reads) would read the table about twelve times over. */
static const char *id_part(const char *label){const char *s=strchr(label,'\t');return s?s+1:label;}
static int id_order(const char *a,const char *b){
    int x,y;
    for(;;a++,b++){
        x=(unsigned char)*a;y=(unsigned char)*b;
        if(x>='A' && x<='Z')x+=32;
        if(y>='A' && y<='Z')y+=32;
        if(x!=y || !x)return x-y;
    }
}
static int by_id(const void *a,const void *b){
    return id_order(id_part(label(NULL,*(const int *)a)),id_part(label(NULL,*(const int *)b)));
}
static void stance_make(void){
    int *by,n=rows.shown,i,j,k,count,hostile=0,known=0;aw_actor_base_t b;char id[64];double t0=Sys_FloatTime();
    rows.stance_tried=1;
    if(!AW_MwscriptActors() || !AW_CombatAiLoaded()){
        Con_Printf("dbg spawn: no stance shown: this image has no %s.\n",AW_MwscriptActors()?
                   "aggro settings (combat/settings.txt ai lines)":"actor table");
        return;
    }
    if(n<1 || !(rows.stance=(unsigned char *)AW_TryMalloc((unsigned long)n)))return;
    if(!(by=(int *)AW_TryMalloc(sizeof(int)*(unsigned long)n))){
        free(rows.stance);rows.stance=NULL;Con_Printf("dbg spawn: not enough memory for the stances.\n");return;}
    memset(rows.stance,AW_SPAWN_STANCE_UNKNOWN,(size_t)n);
    for(i=0;i<n;i++)by[i]=i;
    qsort(by,(size_t)n,sizeof(int),by_id);
    count=AW_ActorCount();
    for(i=j=0;i<count && j<n;i++){
        if(!AW_ActorBase(i,&b) || !AW_ActorString((int)b.id,id,sizeof(id)))continue;
        while(j<n && id_order(id_part(label(NULL,by[j])),id)<0)j++;         /* a row whose record is not in the table */
        for(k=j;k<n && !id_order(id_part(label(NULL,by[k])),id);k++){
            rows.stance[by[k]]=(unsigned char)stance_of(&b);known++;hostile+=rows.stance[by[k]]==AW_SPAWN_STANCE_HOSTILE;}
        j=k;
    }
    free(by);
    Con_Printf("dbg spawn: the stance of %d of %d by the on-sight rule at %d units: %d hostile, %d not hostile; %d bytes "
               "while the list is open, %.2f s.\n",known,n,(int)AW_SPAWN_STANCE_DISTANCE,hostile,known-hostile,n,
               Sys_FloatTime()-t0);
}
/* the filter row's value of a row: AW_SPAWN_STANCE_HOSTILE (button 1) or AW_SPAWN_STANCE_PEACEFUL (button 2); asked
 * only while a button is on */
static int stance_filter(void *ctx,int row){
    (void)ctx;
    if(!rows.stance_tried)stance_make();
    return rows.stance && row>=0 && row<rows.shown?rows.stance[row]:AW_SPAWN_STANCE_UNKNOWN;
}
static void chosen(void *ctx,int row){
    char id[64];
    (void)ctx;
    if(row<0 || row>=rows.shown || !AW_SpawnLabelId(label(NULL,row),id,sizeof(id)))return;
    if(pick_then)pick_then(id);              /* the box closes after (closed(): the rows go) */
    else (void)AW_MwscriptSpawn(id,spawn_full);
}
static void closed(void *ctx){(void)ctx;rows_free();}
static int open_box(const char *title,void (*then)(const char *id)){
    static const char *const names[AW_SPAWN_CATS]={"All","NPCs","Creatures"};
    static const char *const stances[AW_SPAWN_STANCES-1]={"Hostile","Not hostile"};
    aw_listbox_spec_t s;int i,k,n;
    if(AW_ListBoxActive()){Con_Printf("dbg spawn: another list is open.\n");return 0;}
    rows_free();
    n=AW_ActorsBaseEach(take,NULL);
    if(n<0 || rows.failed || !rows.count ||
       !(rows.order=(int *)AW_TryMalloc(sizeof(int)*(unsigned long)rows.count))){
        Con_Printf(n<0?"dbg spawn: this build has no actor table (maps/chim-actors.cca).\n":
                   rows.failed || rows.count?"dbg spawn: not enough memory for the list (dbg spawn ID).\n":
                   "dbg spawn: no person or creature of this build has a model.\n");
        rows_free();return 0;
    }
    for(i=0;i<rows.count;i++)rows.order[i]=i;
    qsort(rows.order,(size_t)rows.count,sizeof(int),by_label);
    for(i=k=0;i<rows.count;i++)   /* a record with two bases (a scaled copy) is listed once */
        if(!k || strcmp(label_of(rows.order[i]),label_of(rows.order[k-1])))rows.order[k++]=rows.order[i];
    rows.shown=k;
    memset(&s,0,sizeof(s));
    s.title="Spawn: people and creatures";s.count=rows.shown;s.label=label;s.chosen=chosen;s.closed=closed;
    s.category_names=names;s.categories=AW_SPAWN_CATS;s.category=category;
    s.detail=detail;s.check="spawn in with base attributes";s.checked=&spawn_full;
    s.filter_names=stances;s.filters=AW_SPAWN_STANCES-1;s.filter=stance_filter;
    if(then){s.title=title;s.check=NULL;s.checked=NULL;}   /* the taker spawns it its own way */
    if(!AW_ListBoxOpen(&s)){Con_Printf("dbg spawn: the list cannot open now (dbg spawn ID).\n");rows_free();return 0;}
    pick_then=then;
    Con_Printf("dbg spawn: %d people and creatures, %lu bytes held while the list is open.\n",rows.shown,
               rows.cap+(sizeof(unsigned long)+1+sizeof(int))*(unsigned long)rows.max);
    return 1;
}
int AW_SpawnStanceOf(const char *id){
    aw_actor_base_t b;int r;
    if(!id || !*id || !AW_MwscriptActors() || (r=AW_ActorFind(id))==AW_ACTOR_NONE || !AW_ActorBase(r,&b))
        return AW_SPAWN_STANCE_UNKNOWN;
    return stance_of(&b);
}
int AW_SpawnPick(const char *title,void (*then)(const char *id)){
    if(!sv.active){Con_Printf("dbg spawn: start the game first.\n");return 0;}
    return then?open_box(title?title:"Pick one",then):0;
}
void AW_SpawnCommand(const char *id,const char *how){
    int full;
    if(!sv.active){Con_Printf("dbg spawn: start the game first.\n");return;}
    if(!id || !*id){(void)open_box(NULL,NULL);return;}
    if((full=AW_SpawnHow(how))<0){
        Con_Printf("Usage: dbg spawn [ID [model]] (no ID: the list; model: only its model, a placeholder)\n");return;}
    (void)AW_MwscriptSpawn(id,full);
}
#endif
