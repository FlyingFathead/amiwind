/* SPDX-License-Identifier: GPL-2.0-or-later
 * Explicit little-endian schema; no raw structs, pointers or model caches. */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <math.h>
#include "aw_save.h"
#include "aw_maps.h"
#include "aw_tryalloc.h"	/* a load's rows and sections in buffers of their own sizes (SAVE-ACTOR-ROWS-256-66) */
#include "aw_debuguse.h"	/* the debug-use mark's bits (SAVE-ANCESTRY-75); its names only, nothing linked */
#include "aw_placemark.h"	/* what a moved entry's facing says of its place (OUTDOOR-CREATURES-REGRESSION-66) */
int aw_save_rows_form;
int (*aw_save_explored_encode)(unsigned char *out,int capacity);
void (*aw_save_explored_import)(const unsigned char *p,int bytes);
static int short_bytes;   /* AW_SaveDecodeShort */
int (*aw_save_changes_export)(aw_changes_t *changes);
void (*aw_save_changes_import)(const aw_changes_t *changes);
int (*aw_save_objects_export)(aw_changes_t *changes);
void (*aw_save_objects_import)(const aw_changes_t *changes);
int (*aw_save_actors_export)(unsigned char *out,int capacity);
void (*aw_save_actors_import)(const unsigned char *data,int bytes);
int (*aw_save_ledger_rows)(const struct aw_ledger_s *ledger);
int (*aw_save_script_export)(struct aw_ledger_s *ledger);
void (*aw_save_script_import)(const struct aw_ledger_s *ledger);
int (*aw_save_ledger_encode)(const struct aw_ledger_s *ledger,unsigned char *out,int capacity);
int (*aw_save_journal_encode)(const struct aw_jhist_s *h,unsigned char *out,int capacity);
int (*aw_save_journal_decode)(const unsigned char *data,int size,struct aw_jhist_s *into);
int (*aw_save_ledger_decode)(const unsigned char *data,int size,struct aw_ledger_s *into);
int (*aw_save_markers_encode)(unsigned char *out,int capacity);
int (*aw_save_markers_decode)(const unsigned char *p,int n,int commit);
void (*aw_save_markers_loaded)(void);
void (*aw_save_markers_reset)(void);
void (*aw_save_cast_loaded)(void);     /* SAVE-STATE-PARITY-73 (aw_save.h) */
void (*aw_save_breath_loaded)(void);
/* AWS4 feature bit 16: the actor record's block, u32 length then its bytes (checked by aw_actorstate.c's import);
 * read straight into the caller's buffer (its contents count only when the decode succeeds) */
static int actor_scratch_bytes;
static unsigned char *writing;
static const unsigned char *reading;
static int at,end,error;
/* SAVE-REFUSED-VALUE-RANGE-NIBANI-75: the first check that refused the last encode or decode, by name: the field, its
 * value and the range it must be in, or what is wrong with it (AW_SaveRefusedField; "" when none refused). Before,
 * every check set the one error flag unnamed and the refusal said "a value out of its range" whatever it was. A check
 * that refuses a whole save is for a state that is broken (a damaged file, a table that contradicts itself), never for
 * a value the game itself can reach: those ranges are the field's width in the file or in memory (AW_SAVE_FLOAT_ANY:
 * any finite number). */
static char why[200];
static const char *const attribute_names[8]={"strength","intelligence","willpower","agility","speed","endurance",
                                             "personality","luck"};
static const char *const dynamic_names[3]={"health","magicka","fatigue"};
const char *AW_SaveRefusedField(void){return why;}
static void refuse(const char *field,int index,const char *const *names,const char *what)
{
    if(!error){
        if(index<0)snprintf(why,sizeof(why),"%s %s",field,what);
        else if(names)snprintf(why,sizeof(why),"%s[%s] %s",field,names[index],what);
        else snprintf(why,sizeof(why),"%s[%d] %s",field,index,what);
    }
    error=1;
}
static void refuse_int(const char *field,int index,const char *const *names,long value,long low,long high)
{
    char what[96];
    snprintf(what,sizeof(what),"%ld is out of its range %ld..%ld",value,low,high);
    refuse(field,index,names,what);
}
static void refuse_float(const char *field,int index,const char *const *names,float value,float low,float high)
{
    char what[160];
    if(value!=value)strcpy(what,"is not a number");
    else if(value>AW_SAVE_FLOAT_ANY || value<-AW_SAVE_FLOAT_ANY)
        snprintf(what,sizeof(what),"is %s",value>0?"infinite":"minus infinite");
    else snprintf(what,sizeof(what),"%.2f is out of its range %.2f..%.2f",(double)value,(double)low,(double)high);
    refuse(field,index,names,what);
}
static int row_order(const void *a,const void *b);
/* SAVE-SLOT-TITLES-SHOWN-77 round 5: the checksum in steps (aw_save.h), so a file's bytes are checked in pieces too */
uint32_t AW_SaveCrcStep(uint32_t crc,const unsigned char *p,int n)
{
    int i;
    while(n-->0){crc^=*p++;for(i=0;i<8;i++)crc=(crc>>1)^((crc&1)?0xedb88320U:0);}
    return crc;
}
static uint32_t crc32(const unsigned char *p,int n){return AW_SaveCrcStep(0xffffffffU,p,n)^0xffffffffU;}
static void bytes(void *value,int size)
{
    if(size<0 || at>end-size){
        char what[96];
        snprintf(what,sizeof(what),writing?"of %d bytes has no room for %d more at byte %d":
                                           "of %d bytes ends before %d more at byte %d",end,size,at);
        refuse(writing?"the save's buffer":"the file",-1,NULL,what);
        return;
    }
    if(writing)memcpy(writing+at,value,size);else memcpy(value,reading+at,size);
    at+=size;
}
static void word(uint32_t *value)
{
    unsigned char raw[4];
    if(writing){raw[0]=*value;raw[1]=*value>>8;raw[2]=*value>>16;raw[3]=*value>>24;}
    else memset(raw,0,sizeof(raw));
    bytes(raw,4);
    if(!writing)*value=(uint32_t)raw[0]|((uint32_t)raw[1]<<8)|((uint32_t)raw[2]<<16)|((uint32_t)raw[3]<<24);
}
/* a whole number of FIELD (INDEX into NAMES, or a number; -1 none) within LOW..HIGH */
static void integer(int *v,int low,int high,const char *field,int index,const char *const *names)
{
    uint32_t n=writing?(uint32_t)*v:0;word(&n);
    if(!writing)*v=(int)(int32_t)n;
    if(*v<low || *v>high)refuse_int(field,index,names,*v,low,high);
}
static void floating(float *v,float low,float high,const char *field,int index,const char *const *names)
{
    uint32_t n=0;
    if(writing)memcpy(&n,v,4);
    word(&n);
    if(!writing)memcpy(v,&n,4);
    if(!(*v>=low && *v<=high))refuse_float(field,index,names,*v,low,high);
}
static void string(char *s,int size,const char *field)
{
    int i;bytes(s,size);
    if(error)return;
    if(!memchr(s,0,size)){refuse(field,-1,NULL,"has no end within its bytes");return;}
    for(i=0;s[i];i++)if((unsigned char)s[i]<32){refuse(field,-1,NULL,"holds a control character");break;}
}
static void id(int *index,int type,const char *field)
{
    char value[64],what[128];int i,count=type==0?aw_race_count:type==1?aw_class_count:type==2?aw_birth_count:aw_part_count;
    /* the player's own class (CHARGEN-CENSUS-57): the slot after the catalogue's, its "~" ID holding its definition
     * (aw_character.c checks it and fills the fields from it) */
    if(type==1 && count>0 && count<32 && aw_classes[count].id[0]=='~')count++;
    memset(value,0,sizeof(value));
    if(writing){
        if(*index<0 || *index>=count){refuse_int(field,-1,NULL,*index,0,count-1);return;}
        memset(value,0,sizeof(value));
        strcpy(value,type==0?aw_races[*index].id:type==1?aw_classes[*index].id:type==2?aw_births[*index].id:aw_parts[*index].id);
    }
    string(value,64,field);
    if(error)return;
    if(!writing){
        for(i=0;i<count;i++)if(!strcmp(value,type==0?aw_races[i].id:type==1?aw_classes[i].id:type==2?aw_births[i].id:aw_parts[i].id))break;
        if(i==count && type==1 && value[0]=='~' && aw_class_count>0 && aw_class_count<32){
            /* a saved own class: into the slot; aw_character.c rejects an invalid definition when it is used */
            memcpy(aw_classes[aw_class_count].id,value,64);*index=aw_class_count;
        }else if(i==count){snprintf(what,sizeof(what),"\"%s\" is not in this game's catalogue",value);refuse(field,-1,NULL,what);}
        else *index=i;
    }
}
static void fields(aw_save_t *s)
{
    int i,j,k,n;uint32_t number;aw_character_t *c=&s->character;aw_story_t *q=&s->story;char what[128];
    word(&s->sequence);word(&s->profile);bytes(s->content,32);
    if(!s->sequence)refuse("the generation number",-1,NULL,"is 0");
    if(!s->profile)refuse("the character's profile number",-1,NULL,"is 0");
    string(s->scene,16,"the place");string(s->label,32,"the save's label");string(q->name,32,"the character's name");
    if(error)return;
    if(AW_MapId(s->scene)<0){snprintf(what,sizeof(what),"\"%s\" is no place of this game",s->scene);refuse("the place",-1,NULL,what);}
    /* the player's place: any the game can be at (the change list's range); was the frame's +-32767, and a player who
     * fell through the world past it refused every save */
    for(i=0;i<3;i++){floating(&s->position[i],-AW_SAVE_PLACE_MAX,AW_SAVE_PLACE_MAX,"the player's position",i,NULL);
                     floating(&s->angles[i],-360,360,"the player's view angle",i,NULL);}
    id(&c->race,0,"the character's race");id(&c->clas,1,"the character's class");id(&c->birth,2,"the character's birthsign");
    id(&c->head,3,"the character's head");id(&c->hair,3,"the character's hair");
    integer(&c->female,0,1,"the character's sex",-1,NULL);integer(&c->level,1,0x7fffffff,"the character's level",-1,NULL);c->valid=1;
    /* the sheet's whole numbers are shorts in memory (aw_character.h): their range here is the short's, so a value the
     * game holds is never refused (was 0..1000, and a Fortify past +1000, or a Drain Skill past the skill, refused) */
    for(i=0;i<8;i++){
        n=c->attributes[i];integer(&n,-32768,32767,"the character's attribute",i,attribute_names);c->attributes[i]=(short)n;
        n=c->modifiers[i];integer(&n,-32768,32767,"the character's attribute fortify",i,attribute_names);c->modifiers[i]=(short)n;
        n=c->damage[i];integer(&n,-32768,32767,"the character's attribute damage",i,attribute_names);c->damage[i]=(short)n;
    }
    for(i=0;i<27;i++){n=c->skills[i];integer(&n,-32768,32767,"the character's skill",i,NULL);c->skills[i]=(short)n;}
    /* health, magicka and fatigue: any finite number, a current above its maximum included. The game holds one (a Drain
     * Fatigue that ends after the fatigue came back, a script's ModCurrentHealth over a lowered maximum: aw_mwhost.c
     * player_store keeps "100 of 40"), and so does the original (OpenMW 0.53 stat.cpp DynamicStat::setCurrent 69-80
     * keeps a current already above the maximum; statsextensions.cpp OpModDynamic 296-297 sets one above it, and a
     * negative fatigue maximum). Was 0..100000 and -100000..100000, and a current above the maximum refused every
     * save until the stat came down (SAVE-REFUSED-VALUE-RANGE-NIBANI-75) */
    for(i=0;i<3;i++){
        floating(&c->maximum[i],-AW_SAVE_FLOAT_ANY,AW_SAVE_FLOAT_ANY,"the character's maximum",i,dynamic_names);
        floating(&c->current[i],-AW_SAVE_FLOAT_ANY,AW_SAVE_FLOAT_ANY,"the character's current",i,dynamic_names);
    }
    integer(&q->stage,AW_STAGE_RELEASED,AW_STAGE_RELEASED,"the opening's stage",-1,NULL);
    integer(&q->dock,-1,50,"the opening's dock step",-1,NULL);integer(&q->census,-1,30,"the opening's census step",-1,NULL);
    integer(&q->hall,0,1,"the opening's hall step",-1,NULL);integer(&q->captain,-1,0,"the opening's captain step",-1,NULL);
    integer(&q->ship_disabled,0,1,"the opening's ship switch",-1,NULL);
    integer(&q->captain_hint,0,1,"the opening's captain hint",-1,NULL);integer(&q->hall_open,0,1,"the opening's hall door",-1,NULL);
    floating(&q->dock_timer,0,100000,"the opening's dock timer",-1,NULL);
    floating(&q->census_timer,0,100000,"the opening's census timer",-1,NULL);
    floating(&q->hall_timer,0,100000,"the opening's hall timer",-1,NULL);
    if(!q->ship_disabled)refuse("the opening's ship switch",-1,NULL,"is not off after the opening");
    if(q->captain!=-1)refuse("the opening's captain step",-1,NULL,"is not done after the opening");
    if(!q->name[0])refuse("the character's name",-1,NULL,"is empty");
    for(i=0;i<2;i++){
        const char *kind=i?"the quest stage":"the global";
        integer(&s->state.count[i],0,AW_STATE_VALUES,i?"the quest stages' count":"the globals' count",-1,NULL);if(error)return;
        for(j=0;j<s->state.count[i];j++){
            aw_value_t *v=&s->state.values[i][j];
            string(v->id,64,kind);if(error)return;
            number=writing?(uint32_t)v->value:0;word(&number);
            if(!writing)v->value=(int32_t)number;
            if(!v->id[0])refuse(kind,j,NULL,"has no name");
            for(k=0;k<j;k++)if(!strcmp(v->id,s->state.values[i][k].id)){
                snprintf(what,sizeof(what),"\"%s\" is there twice",v->id);refuse(kind,j,NULL,what);}
        }
    }
    /* the item rows (INVENTORY-ORIGINAL-LIMITS-61): the same bytes as before (a count, then a 64-byte id and a count
     * per row, in table order); read into the decoded state's own table (aw_state.h OWNERSHIP). The writer checks what
     * the reader refuses, so a save the game wrote is never one that cannot be loaded */
    n=writing?s->state.items.count:0;integer(&n,0,AW_ITEM_KINDS_MAX,"the item kinds' count",-1,NULL);if(error)return;
    for(j=0;j<n;j++){
        char item[64];int32_t value=0;
        memset(item,0,sizeof(item));
        if(writing){strcpy(item,AW_ITEM_ID(&s->state,j));value=AW_ITEM_ROW(&s->state,j)->value;}
        string(item,64,"an item's ID");if(error)return;
        number=writing?(uint32_t)value:0;word(&number);
        value=(int32_t)number;
        if(!item[0]){refuse("the item",j,NULL,"has no ID");return;}
        if(value<0){snprintf(what,sizeof(what),"\"%s\" count %ld is below 0",item,(long)value);refuse("the item",j,NULL,what);return;}
        if(writing)continue;
        if(AW_ItemIndex(&s->state,item)>=0){snprintf(what,sizeof(what),"\"%s\" is there twice",item);refuse("the item",j,NULL,what);return;}
        /* SAVE-SLOT-TITLES-SHOWN-77: the table's refusal here is memory (the ID, its length, the kinds' count and a
         * second row of it are checked above), so it is said as one: a file not read, never one that holds no save
         * (the writer would take it as free). The append does not say which of its allocations failed (a block of
         * rows, the blocks' directory, the name pool), so the count is a block's size: an estimate when it was the
         * directory or the name pool */
        if(!AW_ItemAppend(&s->state,item,value)){
            short_bytes=(int)(sizeof(aw_item_row_t)*AW_ITEM_BLOCK);
            refuse("the item",j,NULL,"could not be added to the table (memory)");return;
        }
    }
    if(AW_StateGet(&s->state,AW_GLOBAL,"CharGenState")!=-1)
        refuse_int("the global CharGenState",-1,NULL,AW_StateGet(&s->state,AW_GLOBAL,"CharGenState"),-1,-1);
    if(!error && (aw_parts[c->head].race!=c->race || aw_parts[c->hair].race!=c->race ||
       aw_parts[c->head].female!=c->female || aw_parts[c->hair].female!=c->female ||
       aw_parts[c->head].kind!=0 || aw_parts[c->hair].kind!=1))
        refuse("the character's head and hair",-1,NULL,"are not of the character's race and sex");
    /* the 48-byte actor rows of the fields (AWS1-4 before v0.0.66, at most 256): a save now writes none here (its rows
     * are packed, feature 8192) unless aw_save_rows_form is 1; read into the decoded save's own rows, sorted */
    n=writing?(aw_save_rows_form==1?s->actor_count:0):0;
    integer(&n,0,AW_SAVE_ACTORS,"the old actor rows' count",-1,NULL);
    if(error)return;
    if(!writing){s->actor_count=0;if(n && !AW_SaveActorsReserve(s,n)){refuse("the old actor rows",-1,NULL,"could not be held (memory)");return;}s->actor_count=n;}
    for(i=0;i<n;i++){
        aw_saved_actor_t *a=&s->actors[i];int scene=a->scene;
        word(&a->reference);integer(&scene,0,AW_SCENE_COUNT-1,"the old actor row's place",i,NULL);
        if(!writing){a->scene=(unsigned short)scene;a->fields=AW_ROW_ALL;}
        /* The ID range has a gap between interiors and extra towns. */
        if(!a->reference || a->reference>0xffffffU)refuse_int("the old actor row's reference",i,NULL,(long)a->reference,1,0xffffff);
        if(!error && !AW_MapName(a->scene)[0])refuse_int("the old actor row's place",i,NULL,a->scene,0,AW_SCENE_COUNT-1);
        for(j=0;j<3;j++){floating(&a->position[j],-32767,32767,"the old actor row's position",i,NULL);
                         floating(&a->angles[j],-360,360,"the old actor row's angle",i,NULL);}
        floating(&a->health,-10000,100000,"the old actor row's health",i,NULL);
        integer(&a->hello_count,0,10000000,"the old actor row's hello count",i,NULL);
        integer(&a->manual_count,0,10000000,"the old actor row's greeting count",i,NULL);
        integer(&a->hello_done,0,1,"the old actor row's greeting done",i,NULL);
        if(writing)for(j=0;j<i;j++)if(a->reference==s->actors[j].reference && a->scene==s->actors[j].scene)
            refuse("the old actor row",i,NULL,"is there twice");
        if(error)return;
    }
    if(!writing && n>1){   /* sorted once, a row twice refused (was a search of every earlier row) */
        qsort(s->actors,(size_t)n,sizeof(aw_saved_actor_t),row_order);
        for(i=1;i<n;i++)if(!row_order(&s->actors[i-1],&s->actors[i]))refuse("the old actor row",i,NULL,"is there twice");
    }
}
/* AWS4 feature bit 8192 (SAVE-ACTOR-ROWS-256-66): the saved actor rows, packed. u8 form (1), u16 places; per place
 * (ascending) u16 scene, u16 rows; per row (ascending) a u24 reference, a u8 of what follows (ROW_*), then only that,
 * in bit order. Whole units for the place (the rows' range, +-32767), 360/256 degrees for a facing: a greeted NPC is
 * 4 to 6 bytes, a builder's role 11 to 15, the most any row takes 25 (was 48 for every row). */
#define ROW_POSITION 1U   /* 3 x s16 position, u8 yaw */
#define ROW_TILT 2U       /* u8 pitch, u8 roll (with ROW_POSITION only; written when either is not 0) */
#define ROW_HEALTH16 4U   /* s16 a whole health */
#define ROW_HEALTH32 8U   /* f32 any other health (never with ROW_HEALTH16) */
#define ROW_HELLO 16U     /* the hello count, 7 bits a byte from the low end (1..10,000,000) */
#define ROW_MANUAL 32U    /* the manual greeting count, the same */
#define ROW_DONE 64U      /* the greeting done (no bytes) */
/* SAVE-REFUSED-VALUE-RANGE-NIBANI-75: with ROW_POSITION, a place past the whole units' +-32767 (an actor that fell
 * through the world, a role carried past the frame): 3 x f32 instead of 3 x s16, any finite number within the change
 * list's +-1,000,000 (was a refused save). Written only for such a row, so every other save is byte for byte as
 * before; a reader before it refuses the bit (ROW_KNOWN) instead of losing the place */
#define ROW_FAR 128U
#define ROW_KNOWN 255U
static int row_compare(const aw_saved_actor_t *a,unsigned scene,uint32_t reference)
{
    if(a->scene!=scene)return a->scene<scene?-1:1;
    return a->reference==reference?0:a->reference<reference?-1:1;
}
static int row_order(const void *a,const void *b)
{
    const aw_saved_actor_t *y=(const aw_saved_actor_t *)b;
    return row_compare((const aw_saved_actor_t *)a,y->scene,y->reference);
}
int AW_SaveActorFind(const aw_save_t *s,uint32_t reference,int scene)
{
    int lo=0,hi=s->actor_count-1,mid,c;
    while(lo<=hi){
        mid=(lo+hi)/2;c=row_compare(&s->actors[mid],(unsigned)scene,reference);
        if(!c)return mid;
        if(c<0)lo=mid+1;else hi=mid-1;
    }
    return -1-lo;
}
int AW_SaveActorsReserve(aw_save_t *s,int want)
{
    aw_saved_actor_t *grown;int capacity;
    if(want<=s->actor_capacity)return 1;
    if(want>AW_SAVE_ACTOR_ROWS_MAX)return 0;
    capacity=(want+AW_SAVE_ACTOR_ROW_BLOCK-1)/AW_SAVE_ACTOR_ROW_BLOCK*AW_SAVE_ACTOR_ROW_BLOCK;
    grown=(aw_saved_actor_t *)AW_TryRealloc(s->actors,(unsigned long)sizeof(aw_saved_actor_t)*(unsigned long)capacity);
    if(!grown){short_bytes=(int)sizeof(aw_saved_actor_t)*capacity;return 0;}
    s->actors=grown;s->actor_capacity=capacity;return 1;
}
int AW_SaveActorsCopy(aw_save_t *to,const aw_saved_actor_t *rows,int count)
{
    aw_saved_actor_t *copy=NULL;int capacity=0;
    if(count>0){
        capacity=(count+AW_SAVE_ACTOR_ROW_BLOCK-1)/AW_SAVE_ACTOR_ROW_BLOCK*AW_SAVE_ACTOR_ROW_BLOCK;
        copy=(aw_saved_actor_t *)AW_TryMalloc((unsigned long)sizeof(aw_saved_actor_t)*(unsigned long)capacity);
        if(!copy){short_bytes=(int)sizeof(aw_saved_actor_t)*capacity;return 0;}
        memcpy(copy,rows,sizeof(aw_saved_actor_t)*(size_t)count);
    }
    to->actors=copy;to->actor_count=count;to->actor_capacity=capacity;
    return 1;
}
void AW_SaveActorsFree(aw_save_t *s)
{
    if(!s)return;
    free(s->actors);s->actors=NULL;s->actor_count=s->actor_capacity=0;
}
/* a place's save ID a row may name: one this engine names, or one of an expansion's ranges (named or not: an engine
 * without that expansion's table keeps the row for the save it came from) */
static int scene_known(int s){return s>=0 && s<AW_LAYER_ROOM_END && (AW_MapName(s)[0] || AW_MapLayer(s));}
/* The land a map lies in, for the gameplay recorder's place rows (aw_recorder.c, GAME-RECORDER-61): 1 the base game,
 * 2 Tribunal, 3 Bloodmoon, 0 not a map of the game (aw_maps.h: the room layers, the open world's islands). It lives
 * here, beside the map tables this file already holds for the saves' place IDs, so the recorder takes no second copy
 * of them; declared where it is called. */
int AW_SaveMapGame(const char *map);
int AW_SaveMapGame(const char *map)
{
    int id=map?AW_MapId(map):-1;const char *layer=id>=0?AW_MapLayer(id):NULL,*land;
    if(layer)return !strcmp(layer,"Tribunal")?2:3;
    if(map && AW_TerrainId(map)>=0){land=AW_IslandOf(map);return !strcmp(land,"Mournhold")?2:!strcmp(land,"Solstheim")?3:1;}
    return id>=0?1:0;
}
static int angle_byte(float a){return (int)floorf((a-360.0f*floorf(a/360.0f))*256.0f/360.0f+.5f)&255;}
static int whole16(float h){return h==floorf(h) && h>=-32768.0f && h<=32767.0f;}
/* what a row writes (ROW_*): 0 when it holds nothing */
static unsigned row_mask(const aw_saved_actor_t *a)
{
    unsigned m=0;int j;
    if(a->fields&AW_ROW_PLACE){
        m|=ROW_POSITION;if(angle_byte(a->angles[0]) || angle_byte(a->angles[2]))m|=ROW_TILT;
        for(j=0;j<3;j++)if(!(floorf(a->position[j]+.5f)>=-32767 && floorf(a->position[j]+.5f)<=32767))m|=ROW_FAR;
    }
    if(a->fields&AW_ROW_HEALTH)m|=whole16(a->health)?ROW_HEALTH16:ROW_HEALTH32;
    if(a->fields&AW_ROW_GREET){
        if(a->hello_count)m|=ROW_HELLO;
        if(a->manual_count)m|=ROW_MANUAL;
        if(a->hello_done)m|=ROW_DONE;
    }
    return m;
}
static int count_bytes(uint32_t v){int n=1;while(v>=128){v>>=7;n++;}return n;}
static int row_bytes(const aw_saved_actor_t *a,unsigned m)
{
    return 4+((m&ROW_POSITION)?((m&ROW_FAR)?13:7):0)+((m&ROW_TILT)?2:0)+((m&ROW_HEALTH16)?2:0)+((m&ROW_HEALTH32)?4:0)+
           ((m&ROW_HELLO)?count_bytes((uint32_t)a->hello_count):0)+((m&ROW_MANUAL)?count_bytes((uint32_t)a->manual_count):0);
}
int AW_SaveActorRowsBytes(const aw_save_t *s)
{
    int i,n=0,places=0,scene=-1;unsigned m;
    for(i=0;i<s->actor_count;i++){
        if(!(m=row_mask(&s->actors[i])))continue;
        if(s->actors[i].scene!=scene){scene=s->actors[i].scene;places++;}
        n+=row_bytes(&s->actors[i],m);
    }
    return n?4+3+4*places+n:0;
}
static void put8(unsigned v){unsigned char b=(unsigned char)v;bytes(&b,1);}
static void put16(unsigned v){unsigned char b[2];b[0]=(unsigned char)v;b[1]=(unsigned char)(v>>8);bytes(b,2);}
static unsigned get8(void){unsigned char b=0;bytes(&b,1);return b;}
static unsigned get16(void){unsigned char b[2]={0,0};bytes(b,2);return (unsigned)b[0]|((unsigned)b[1]<<8);}
static void put_count(uint32_t v){do{put8((v&127U)|(v>=128?128U:0U));v>>=7;}while(v);}
static uint32_t get_count(void)
{
    uint32_t v=0,b;int shift=0;
    do{b=get8();if(shift>21){refuse("an actor row's greeting count",-1,NULL,"runs past 4 bytes");return 0;}
       v|=(b&127U)<<shift;shift+=7;}while((b&128U) && !error);
    if(!error && (v<1 || v>10000000))refuse_int("an actor row's greeting count",-1,NULL,(long)v,1,10000000);
    return v;
}
static void rows_encode(const aw_save_t *s)
{
    int i,j,k,places_at=0,places=0,count_at=0,rows=0,scene=-1;unsigned m;uint32_t length=0;int length_at=at,start;char name[40];
    word(&length);start=at;put8(1);places_at=at;put16(0);
    for(i=0;i<s->actor_count && !error;i++){
        const aw_saved_actor_t *a=&s->actors[i];
        if(i && row_order(&s->actors[i-1],a)>=0){refuse("the actor row",i,NULL,"is out of order or there twice");return;}   /* sorted, each once */
        if(!a->reference || a->reference>0xffffffU){refuse_int("the actor row's reference",i,NULL,(long)a->reference,1,0xffffff);return;}
        if(!scene_known(a->scene)){refuse_int("the actor row's place",i,NULL,a->scene,0,AW_LAYER_ROOM_END-1);return;}
        if(!(m=row_mask(a)))continue;
        if(a->scene!=scene){
            if(scene>=0){writing[count_at]=(unsigned char)rows;writing[count_at+1]=(unsigned char)(rows>>8);}
            if(places==65535){refuse_int("the actor rows' places",-1,NULL,places+1,1,65535);return;}
            scene=a->scene;places++;put16((unsigned)scene);count_at=at;put16(0);rows=0;
        }
        put8(a->reference&255U);put8((a->reference>>8)&255U);put8((a->reference>>16)&255U);put8(m);
        snprintf(name,sizeof(name),"the actor row %06lx's",(unsigned long)a->reference);
        if(m&ROW_POSITION){
            for(j=0;j<3;j++){
                if(m&ROW_FAR){
                    float p=a->position[j];char field[64];
                    snprintf(field,sizeof(field),"%s position",name);
                    floating(&p,-AW_SAVE_PLACE_MAX,AW_SAVE_PLACE_MAX,field,j,NULL);continue;
                }
                k=(int)floorf(a->position[j]+.5f);put16((unsigned)k&0xffffU);
            }
            put8((unsigned)angle_byte(a->angles[1]));
            if(m&ROW_TILT){put8((unsigned)angle_byte(a->angles[0]));put8((unsigned)angle_byte(a->angles[2]));}
        }
        /* a role's health: any finite number (a blow far past its health leaves it far below 0; was -10000..100000) */
        if(m&ROW_HEALTH16)put16((unsigned)(int)a->health&0xffffU);
        if(m&ROW_HEALTH32){
            float h=a->health;char field[64];
            snprintf(field,sizeof(field),"%s health",name);
            floating(&h,-AW_SAVE_FLOAT_ANY,AW_SAVE_FLOAT_ANY,field,-1,NULL);
        }
        if(a->hello_count<0 || a->hello_count>10000000){refuse_int("the actor row's hello count",i,NULL,a->hello_count,0,10000000);return;}
        if(a->manual_count<0 || a->manual_count>10000000){refuse_int("the actor row's greeting count",i,NULL,a->manual_count,0,10000000);return;}
        if(a->hello_done<0 || a->hello_done>1){refuse_int("the actor row's greeting done",i,NULL,a->hello_done,0,1);return;}
        if(m&ROW_HELLO)put_count((uint32_t)a->hello_count);
        if(m&ROW_MANUAL)put_count((uint32_t)a->manual_count);
        if(++rows>65535){refuse_int("the actor rows of a place",-1,NULL,rows,1,65535);return;}
    }
    if(error)return;
    if(scene>=0){writing[count_at]=(unsigned char)rows;writing[count_at+1]=(unsigned char)(rows>>8);}
    writing[places_at]=(unsigned char)places;writing[places_at+1]=(unsigned char)(places>>8);
    length=(uint32_t)(at-start);
    writing[length_at]=(unsigned char)length;writing[length_at+1]=(unsigned char)(length>>8);
    writing[length_at+2]=(unsigned char)(length>>16);writing[length_at+3]=(unsigned char)(length>>24);
}
static void rows_decode(aw_save_t *s)
{
    uint32_t length=0,reference;int stop,places,p,rows,r,scene,last_scene=-1,j;unsigned m;char name[40];
    word(&length);
    if(error)return;
    if(length<3 || at>end-(int)length){refuse_int("the actor rows' length",-1,NULL,(long)length,3,end-at);return;}
    stop=at+(int)length;
    if((p=(int)get8())!=1){refuse_int("the actor rows' form",-1,NULL,p,1,1);return;}
    places=(int)get16();
    if(error)return;
    if(places<1){refuse_int("the actor rows' places",-1,NULL,places,1,65535);return;}
    for(p=0;p<places && !error;p++){
        uint32_t last_reference=0;
        scene=(int)get16();rows=(int)get16();
        if(error)return;
        if(scene<=last_scene || !scene_known(scene)){refuse_int("the actor rows' place",p,NULL,scene,last_scene+1,AW_LAYER_ROOM_END-1);return;}
        if(rows<1 || stop-at<4*rows){refuse_int("the actor rows of a place",p,NULL,rows,1,(stop-at)/4);return;}
        if(!AW_SaveActorsReserve(s,s->actor_count+rows)){refuse("the actor rows",-1,NULL,"could not be held (memory)");return;}
        last_scene=scene;
        for(r=0;r<rows && !error;r++){
            aw_saved_actor_t *a=&s->actors[s->actor_count];
            reference=get8();reference|=get8()<<8;reference|=get8()<<16;m=get8();
            if(error)return;
            if(!reference || reference<=last_reference){refuse_int("the actor row's reference",s->actor_count,NULL,(long)reference,(long)last_reference+1,0xffffff);return;}
            if(!m || (m&~ROW_KNOWN) || ((m&ROW_TILT) && !(m&ROW_POSITION)) || ((m&ROW_FAR) && !(m&ROW_POSITION)) ||
               ((m&ROW_HEALTH16) && (m&ROW_HEALTH32))){refuse_int("the actor row's parts",s->actor_count,NULL,(long)m,1,ROW_KNOWN);return;}
            last_reference=reference;
            memset(a,0,sizeof(*a));a->reference=reference;a->scene=(unsigned short)scene;
            snprintf(name,sizeof(name),"the actor row %06lx's",(unsigned long)reference);
            if(m&ROW_POSITION){
                for(j=0;j<3;j++){
                    if(m&ROW_FAR){
                        char field[64];snprintf(field,sizeof(field),"%s position",name);
                        floating(&a->position[j],-AW_SAVE_PLACE_MAX,AW_SAVE_PLACE_MAX,field,j,NULL);
                    }
                    else a->position[j]=(float)(int16_t)get16();
                }
                a->angles[1]=get8()*360.0f/256.0f;
                if(m&ROW_TILT){a->angles[0]=get8()*360.0f/256.0f;a->angles[2]=get8()*360.0f/256.0f;}
                a->fields|=AW_ROW_PLACE;
            }
            if(m&ROW_HEALTH16){a->health=(float)(int16_t)get16();a->fields|=AW_ROW_HEALTH;}
            if(m&ROW_HEALTH32){
                char field[64];snprintf(field,sizeof(field),"%s health",name);
                floating(&a->health,-AW_SAVE_FLOAT_ANY,AW_SAVE_FLOAT_ANY,field,-1,NULL);a->fields|=AW_ROW_HEALTH;
            }
            if(m&(ROW_HELLO|ROW_MANUAL|ROW_DONE)){
                a->fields|=AW_ROW_GREET;
                if(m&ROW_HELLO)a->hello_count=(int)get_count();
                if(m&ROW_MANUAL)a->manual_count=(int)get_count();
                a->hello_done=(m&ROW_DONE)?1:0;
            }
            if(at>stop){refuse("the actor rows",-1,NULL,"run past their length");return;}
            s->actor_count++;
        }
    }
    if(!error && at!=stop)refuse("the actor rows",-1,NULL,"end before their length");
}
static void journal_fields(aw_state_t *s)
{
    int i,j,n;aw_journal_entry_t *e;
    integer(&s->journal_count,0,AW_JOURNAL_ENTRIES,"the journal entries' count",-1,NULL);if(error)return;
    for(i=0;i<s->journal_count;i++){
        e=&s->journal[i];integer(&e->quest,0,s->count[AW_JOURNAL]-1,"the journal entry's quest",i,NULL);
        n=e->stage;integer(&n,1,2147483647,"the journal entry's stage",i,NULL);e->stage=n;
        n=e->days;integer(&n,0,365000,"the journal entry's day",i,NULL);e->days=n;
        n=e->milliseconds;integer(&n,0,86399999,"the journal entry's time of day",i,NULL);e->milliseconds=n;
        for(j=0;j<i;j++)if(e->quest==s->journal[j].quest && e->stage==s->journal[j].stage)
            refuse("the journal entry",i,NULL,"is there twice (its quest and stage)");
        if(error)return;
    }
}
/* Dense state in RAM; only encountered slots on disk. Reject malformed
 * facts, duplicate/unordered indices and nonzero unused storage atomically. */
static void harvest_fields(aw_harvest_state_t *h)
{
    uint32_t used=0,index=0,fact=0,previous=0,level;int i,nonzero=0;
    word(&h->slots);bytes(h->catalogue,32);
    if(error)return;
    if(h->slots<1 || h->slots>AW_HARVEST_SLOTS){refuse_int("the harvest slots",-1,NULL,(long)h->slots,1,AW_HARVEST_SLOTS);return;}
    for(i=0;i<32;i++)nonzero|=h->catalogue[i];
    if(!nonzero){refuse("the harvest catalogue",-1,NULL,"is empty");return;}
    if(writing){
        for(i=0;i<(int)h->slots;i++)if(h->facts[i])used++;
        for(i=(int)h->slots;i<AW_HARVEST_SLOTS;i++)if(h->facts[i]){refuse_int("the harvest fact",i,NULL,i,0,(long)h->slots-1);break;}
    }
    word(&used);if(error)return;
    if(used>h->slots){refuse_int("the harvest facts' count",-1,NULL,(long)used,0,(long)h->slots);return;}
    index=0;
    for(i=0;i<(int)used;i++){
        if(writing){while(index<h->slots && !h->facts[index])index++;fact=h->facts[index++];}
        word(&index);word(&fact);level=(fact>>20)&1023U;
        if(error)return;
        if(index<=previous || index>h->slots){refuse_int("the harvest fact's slot",i,NULL,(long)index,(long)previous+1,(long)h->slots);return;}
        if(!(fact&0xfffffU) || level<1 || level>1000 || (fact&0xc0000000U)==0xc0000000U){
            char what[64];snprintf(what,sizeof(what),"0x%08lx is not a fact",(unsigned long)fact);
            refuse("the harvest fact",(int)index-1,NULL,what);return;}
        previous=index;if(!writing)h->facts[index-1]=fact;
    }
}
/* AWS4 feature bit 256 (COLLECT-CAPACITY-REJECTED-60): more than 32 kinds of item. The item rows themselves need
 * nothing new (a count, then the rows); the condition and charge marks, one word for 32 items before, are followed by
 * AW_ITEM_WORDS-1 more words. Written only when the table holds more than 32 rows, so a save of up to 32 is
 * byte for byte as before; older readers refuse the bit (and the count) instead of losing items. */
/* INVENTORY-ORIGINAL-LIMITS-61, AWS4 feature bit 512: any number of kinds; the marks are ceil(kinds / 32) words. A
 * feature 256 save (the 128-kind table of the v0.0.61 line) has 4 words and up to 128 kinds; neither bit: 1 word,
 * up to 32 kinds (a save of up to 32 kinds is written byte for byte as before). */
static int mark_words;
static int items_marked(const aw_state_t *s,unsigned flag){
    int i;for(i=0;i<s->items.count;i++)if(AW_ITEM_FLAGS(AW_ITEM_ROW(s,i))&flag)return 1;
    return 0;
}
/* the mark words of FLAG, then the value of every marked row (condition 0..1 or charge 0..1000000) */
static void item_marks(aw_state_t *s,unsigned flag){
    int w,b,i;uint32_t bits;
    for(w=0;w<mark_words && !error;w++){
        bits=0;
        if(writing)for(b=0;b<32;b++){i=w*32+b;if(i<s->items.count && (AW_ITEM_FLAGS(AW_ITEM_ROW(s,i))&flag))bits|=1U<<b;}
        word(&bits);
        for(b=0;b<32 && !error;b++)if(bits&(1U<<b)){
            aw_item_row_t *r;i=w*32+b;
            const char *what=flag==AW_ITEM_CONDITION?"the item's condition mark":"the item's charge mark";
            if(i>=s->items.count){refuse_int(what,-1,NULL,i,0,s->items.count-1);return;}
            if((r=AW_ITEM_ROW(s,i))->value<1){refuse(what,i,NULL,"is on a row with none of the item");return;}
            if(!writing)AW_ITEM_SET_FLAG(r,flag);
            if(flag==AW_ITEM_CONDITION)floating(&r->condition,0,1,"the item's condition",i,NULL);
            else floating(&r->charge,0,1000000,"the item's charge",i,NULL);
        }
    }
}
/* AWS4 feature bit 2 adds bounded equipment and dropped-world identities.
 * Older files remain byte-compatible; older readers reject this feature rather
 * than silently discarding owned items. No pointers or transient edicts persist. */
static int inventory_used(const aw_state_t *s){
    const aw_inventory_state_t *v=&s->inventory;
    int i;if(v->next_serial || v->initialized || items_marked(s,AW_ITEM_CONDITION))return 1;
    for(i=0;i<AW_INVENTORY_SLOTS;i++)if(v->equipped[i][0])return 1;
    for(i=0;i<AW_INVENTORY_DROPS;i++)if(v->dropped[i].count)return 1;
    return 0;
}
static void inventory_fields(aw_state_t *s){
    aw_inventory_state_t *v=&s->inventory;aw_dropped_item_t *d;
    int i,j,k,used=0,index=0,previous=-1,n;
    word(&v->next_serial);
    word(&v->initialized);if(error)return;
    if(v->initialized>1){refuse_int("the inventory's started mark",-1,NULL,(long)v->initialized,0,1);return;}
    item_marks(s,AW_ITEM_CONDITION);if(error)return;

    for(i=0;i<AW_INVENTORY_SLOTS;i++){
        string(v->equipped[i],64,"a worn slot's item");if(error)return;
        if(v->equipped[i][0]){
            n=0;for(j=0;j<AW_INVENTORY_SLOTS;j++)if(!strcmp(v->equipped[i],v->equipped[j]))n++;
            if(n>AW_StateGet(s,AW_ITEM,v->equipped[i])){
                char what[160];snprintf(what,sizeof(what),"\"%s\" is worn %d times, held %ld",v->equipped[i],n,
                                        (long)AW_StateGet(s,AW_ITEM,v->equipped[i]));
                refuse("the worn slot",i,NULL,what);
            }
        }
    }
    if(writing)for(i=0;i<AW_INVENTORY_DROPS;i++)if(v->dropped[i].count)used++;
    integer(&used,0,AW_INVENTORY_DROPS,"the dropped items' count",-1,NULL);if(error)return;
    for(i=0;i<used;i++){
        if(writing)while(index<AW_INVENTORY_DROPS && !v->dropped[index].count)index++;
        integer(&index,0,AW_INVENTORY_DROPS-1,"the dropped item's slot",i,NULL);
        if(error)return;
        if(index<=previous){refuse_int("the dropped item's slot",i,NULL,index,previous+1,AW_INVENTORY_DROPS-1);return;}
        previous=index;d=&v->dropped[index];index++;
        word(&d->serial);string(d->id,64,"the dropped item's ID");string(d->scene,16,"the dropped item's place");
        n=d->count;integer(&n,1,2147483647,"the dropped item's count",previous,NULL);d->count=n;
        /* aw_inventory.c AW_InventoryDrop takes no drop past these (the game never holds one) */
        for(j=0;j<3;j++)floating(&d->position[j],-32767,32767,"the dropped item's position",j,NULL);
        floating(&d->yaw,-360,360,"the dropped item's facing",previous,NULL);
        word(&d->condition_known);if(error)return;
        if(d->condition_known>1){refuse_int("the dropped item's condition mark",previous,NULL,(long)d->condition_known,0,1);return;}
        floating(&d->condition,0,1,"the dropped item's condition",previous,NULL);
        if(error)return;
        if(!d->id[0])refuse("the dropped item",previous,NULL,"has no ID");
        else if(!d->serial || d->serial>v->next_serial)refuse_int("the dropped item's serial",previous,NULL,(long)d->serial,1,(long)v->next_serial);
        else if(AW_MapId(d->scene)<0){char what[64];snprintf(what,sizeof(what),"\"%s\" is no place of this game",d->scene);
            refuse("the dropped item's place",previous,NULL,what);}
        for(k=0;k<previous;k++)if(v->dropped[k].count && v->dropped[k].serial==d->serial)refuse("the dropped item's serial",previous,NULL,"is there twice");
        if(error)return;
    }
}
/* AWS4 feature bit 4: the selected magic item and current enchantment charges
 * (HUD-STATS-29). Older readers reject the bit instead of losing the charge. */
static int magic_used(const aw_state_t *s){return s->magic.selected[0] || items_marked(s,AW_ITEM_CHARGE);}
static void magic_fields(aw_state_t *s){
    aw_magic_state_t *m=&s->magic;
    string(m->selected,64,"the selected magic item");if(error)return;
    if(m->selected[0] && AW_StateGet(s,AW_ITEM,m->selected)<1){
        char what[128];snprintf(what,sizeof(what),"\"%s\" is not held",m->selected);
        refuse("the selected magic item",-1,NULL,what);return;}
    item_marks(s,AW_ITEM_CHARGE);
}
/* AWS4 feature bit 64 (LEVEL-UP-58): the player's levelling (aw_levelup.h): each skill's progress, the level
 * progress, the raises per attribute and per specialization. Written only when any of it is set; older saves load
 * with all of it 0, older readers refuse the bit instead of losing it. */
static int levelling_used(const aw_character_t *c){
    int i;if(c->level_progress)return 1;
    for(i=0;i<27;i++)if(c->progress[i]!=0)return 1;
    for(i=0;i<8;i++)if(c->raises[i])return 1;
    for(i=0;i<3;i++)if(c->special[i])return 1;
    return 0;
}
static void levelling_fields(aw_character_t *c){
    int i,n;
    /* each below 1 (aw_levelup_rules.c AW_LevelupSkillUsed raises the skill at 1 and starts again from 0) */
    for(i=0;i<27;i++)floating(&c->progress[i],0,1,"the character's skill progress",i,NULL);
    /* shorts in memory, never below 0: their range is the short's (was 0..10000; 27 skills raised to 100 make about 2,700) */
    n=c->level_progress;integer(&n,0,32767,"the character's level progress",-1,NULL);c->level_progress=(short)n;
    for(i=0;i<8;i++){n=c->raises[i];integer(&n,0,32767,"the character's attribute raises",i,attribute_names);c->raises[i]=(short)n;}
    for(i=0;i<3;i++){n=c->special[i];integer(&n,0,32767,"the character's specialization raises",i,NULL);c->special[i]=(short)n;}
}
/* AWS4 feature bit 1024 (SKILL-BOOKS-MISSING-62): the skill books read, u32 words (1..AW_BOOKS_READ_MAX/32: up to
 * the last word with a bit) then the words; written only when any book is read, older readers refuse the bit. */
static int books_words(const aw_character_t *c){
    int n=AW_BOOKS_READ_MAX/32;
    while(n>0 && !c->books_read[n-1])n--;
    return n;
}
static void books_fields(aw_character_t *c){
    int n=books_words(c),i;
    integer(&n,1,AW_BOOKS_READ_MAX/32,"the skill books' words",-1,NULL);if(error)return;
    for(i=0;i<n && !error;i++){uint32_t w=(uint32_t)c->books_read[i];word(&w);c->books_read[i]=w;}
}
/* AWS4 feature bit 32768 (PLAYER-FORTIFY-END-AS-DAMAGE-61): the player's skills' parts kept apart (aw_character.h
 * skill_mod, skill_damage): 27 x (i32 the effects' share modifier - damage, i32 the damage, 0 or more). Written while
 * any of them or any attribute's damage is not 0; a save without it has the skills' parts worked out again from its
 * effects after its load, and its attributes' modifier and damage taken apart (aw_mwhost.c player_parts_loaded). Older
 * readers refuse the bit instead of losing it. */
static int parts_used(const aw_character_t *c){
    int i;
    for(i=0;i<27;i++)if(c->skill_mod[i] || c->skill_damage[i])return 1;
    for(i=0;i<8;i++)if(c->damage[i])return 1;
    return 0;
}
static void parts_fields(aw_character_t *c){
    int i,n;
    for(i=0;i<27;i++){
        n=c->skill_mod[i];integer(&n,-32768,32767,"the character's skill modifier",i,NULL);c->skill_mod[i]=(short)n;
        n=c->skill_damage[i];integer(&n,0,32767,"the character's skill damage",i,NULL);c->skill_damage[i]=(short)n;
    }
    if(!writing)c->skill_parts_saved=1;
}
/* AWS4 feature bit 16384 (SAVE-ITEM-INSTANCES-ONE-PER-KIND-66): the item instances (aw_state.h: a copy, or equal
 * copies, of a kind with a condition or charge of its own, or the copy a slot wears), and which copy each slot wears and
 * the magic selection names: u32 instances, each u32 serial, u32 row, i32 count, u32 flags, f32 condition with the
 * condition mark, f32 charge with the charge mark; then AW_INVENTORY_SLOTS x u32 the slots' serials (0 a plain copy),
 * u32 the selected serial. Checked: serials unique and within the drops' allocator, rows of the table, a row's instance
 * copies never more than its count, a slot's or the selection's serial an instance of the kind it holds. Written only
 * when there is an instance or a serial, so a save without them is byte for byte as before; older readers refuse the bit
 * rather than merging the copies. */
static int instances_used(const aw_state_t *s){
    int i;
    if(s->items.inst_count || s->magic.selected_serial)return 1;
    for(i=0;i<AW_INVENTORY_SLOTS;i++)if(s->inventory.equipped_serial[i])return 1;
    return 0;
}
static void instance_fields(aw_state_t *s){
    int n=writing?s->items.inst_count:0,i,k;uint32_t u;
    integer(&n,0,AW_ITEM_INSTANCES_MAX,"the item instances' count",-1,NULL);if(error)return;
    for(i=0;i<n && !error;i++){
        aw_item_inst_t x;int c;
        if(writing)x=s->items.inst[i];else memset(&x,0,sizeof(x));
        word(&x.serial);u=(uint32_t)x.row;word(&u);x.row=(int32_t)u;
        c=x.count;integer(&c,1,2147483647,"the item instance's count",i,NULL);x.count=c;word(&x.flags);
        if(error)return;
        if(!x.serial || x.serial>s->inventory.next_serial){refuse_int("the item instance's serial",i,NULL,(long)x.serial,1,(long)s->inventory.next_serial);return;}
        if(x.flags&~(AW_ITEM_CONDITION|AW_ITEM_CHARGE)){refuse_int("the item instance's marks",i,NULL,(long)x.flags,0,AW_ITEM_CONDITION|AW_ITEM_CHARGE);return;}
        if(x.row<0 || x.row>=s->items.count){refuse_int("the item instance's row",i,NULL,(long)x.row,0,s->items.count-1);return;}
        if(x.flags&AW_ITEM_CONDITION)floating(&x.condition,0,1,"the item instance's condition",i,NULL);
        if(x.flags&AW_ITEM_CHARGE)floating(&x.charge,0,1000000,"the item instance's charge",i,NULL);
        if(error)return;
        if(!writing){
            if(AW_ItemInstFind(s,x.serial)>=0){refuse("the item instance's serial",i,NULL,"is there twice");return;}
            if(x.count>AW_ItemPlain(s,x.row)){refuse_int("the item instance's count",i,NULL,x.count,1,AW_ItemPlain(s,x.row));return;}
            /* memory too (the count is checked against AW_ITEM_INSTANCES_MAX above): said as such */
            if(!AW_ItemInstAppend(s,&x)){
                short_bytes=(int)sizeof(aw_item_inst_t)*(s->items.inst_capacity?s->items.inst_capacity*2:8);
                refuse("the item instance",i,NULL,"could not be added (memory)");return;
            }
        }
    }
    for(k=0;k<AW_INVENTORY_SLOTS && !error;k++){
        word(&s->inventory.equipped_serial[k]);
        if(!error && s->inventory.equipped_serial[k]){
            int j=AW_ItemInstFind(s,s->inventory.equipped_serial[k]);
            if(j<0 || !s->inventory.equipped[k][0] || AW_ItemIndex(s,s->inventory.equipped[k])!=AW_ItemInst(s,j)->row)
                refuse("the worn slot's instance",k,NULL,"is not an instance of the item it wears");
        }
    }
    if(error)return;
    word(&s->magic.selected_serial);
    if(!error && s->magic.selected_serial){
        int j=AW_ItemInstFind(s,s->magic.selected_serial);
        if(j<0 || !s->magic.selected[0] || AW_ItemIndex(s,s->magic.selected)!=AW_ItemInst(s,j)->row)
            refuse("the selected magic item's instance",-1,NULL,"is not an instance of the selected item");
    }
}
/* AWS4 feature bit 8: the world-state change list (aw_save.h). Entries strictly ascending by key, each checked
 * field by field; 36 bytes each on disk. SAVE-CHANGE-ENTRIES-FIXED-TABLES-72: the writer's sorted copy is taken for
 * the write only, the reader's entries in a buffer of the save's own count (change_read), handed to the caller's list
 * when the whole save is good (before, both were a fixed table of 2,048 here for the whole game). */
AW_RESIDENT_GROWS("saved change entries of a list (SAVE-CHANGE-ENTRIES-FIXED-TABLES-72)",AW_SAVE_CHANGES_MAX,AW_CHANGE_RAM_BYTES);
static aw_change_t *change_read;static int change_read_count;
static int encode_short;   /* AW_SaveEncodeShort */
aw_change_t *AW_SaveChangeAdd(aw_changes_t *c,uint32_t key)
{
    aw_change_t *e;
    if(!c || c->count<0 || c->count>=AW_SAVE_CHANGES_MAX)return NULL;
    if(c->count>=c->capacity){
        int grown=c->capacity>0?c->capacity*2:16;aw_change_t *more;
        if(grown>AW_SAVE_CHANGES_MAX)grown=AW_SAVE_CHANGES_MAX;
        if(grown<=c->count || !(more=(aw_change_t *)AW_TryRealloc(c->entry,sizeof(aw_change_t)*(unsigned long)grown)))
            return NULL;
        c->entry=more;c->capacity=grown;
    }
    e=&c->entry[c->count++];memset(e,0,sizeof(*e));e->key=key;
    return e;
}
void AW_SaveChangesClear(aw_changes_t *c)
{
    if(!c)return;
    free(c->entry);c->entry=NULL;c->count=c->capacity=0;
}
int AW_SaveEncodeShort(void){return encode_short;}
static int change_order(const void *a,const void *b)
{
    uint32_t x=((const aw_change_t *)a)->key,y=((const aw_change_t *)b)->key;
    return x<y?-1:x>y;
}
uint32_t AW_SaveChangeKey(uint32_t reference)
{
    return reference>=0x800000U && reference<=0xffffffU?AW_CHANGE_BUILDER|(reference-0x800000U):reference;
}
/* a moved actor's entry outdoors: its place's mark (aw_placemark.h) is above the 16 flag bits in memory and in its facing
 * in the save; changes_fields puts it there in the sorted copy its caller writes from, and takes it out again */
static int place_entry(const aw_change_t *e)
{
    return (e->flags&AW_CHANGE_MOVED) && !(e->flags&(AW_CHANGE_ROOM|AW_CHANGE_SCENE));
}
/* COUNT entries of *ENTRIES: written from them, or read into a buffer of the count's size the decoder takes (only for
 * entries the save holds: a damaged count asks for nothing) */
static void changes_fields(aw_change_t **entries,int *count)
{
    int i;uint32_t packed,previous=0,where;
    integer(count,1,AW_SAVE_CHANGES_MAX,"the change entries' count",-1,NULL);if(error)return;
    if(!writing){
        if(*count>(end-at)/AW_CHANGE_ENTRY_BYTES){refuse_int("the change entries' count",-1,NULL,*count,1,(end-at)/AW_CHANGE_ENTRY_BYTES);return;}
        if(!(*entries=(aw_change_t *)AW_TryMalloc(sizeof(aw_change_t)*(unsigned long)*count))){
            short_bytes=(int)sizeof(aw_change_t)**count;refuse("the change entries",-1,NULL,"could not be held (memory)");return;}
        memset(*entries,0,sizeof(aw_change_t)*(size_t)*count);
    }
    for(i=0;i<*count;i++){
        aw_change_t *e=&(*entries)[i];
        /* a mark on any other entry, or both at once, stays above the 16 bits: refused below as no flags of this game's */
        if(writing && place_entry(e) && !AW_PLACE_BOTH(AW_PLACE_OF_ENTRY(e->flags))){
            e->yaw=AW_PlaceYawSaved(e->yaw,AW_PLACE_OF_ENTRY(e->flags));
            e->flags&=~AW_PLACE_IN_ENTRY(AW_PLACE_STATES);
        }
        word(&e->key);
        packed=writing?(e->flags&0xffffU)|((e->pick&0xffffU)<<16):0;word(&packed);
        if(!writing){e->flags=packed&0xffffU;e->pick=packed>>16;}
        where=writing?(uint32_t)e->where:0;word(&where);if(!writing)e->where=(int32_t)where;
        {
            char name[48],field[64];
            snprintf(name,sizeof(name),"the change entry %08lx's",(unsigned long)e->key);
            snprintf(field,sizeof(field),"%s position",name);
            floating(&e->position[0],-1000000,1000000,field,0,NULL);floating(&e->position[1],-1000000,1000000,field,1,NULL);
            floating(&e->position[2],-1000000,1000000,field,2,NULL);
            snprintf(field,sizeof(field),"%s facing",name);floating(&e->yaw,-720,720,field,-1,NULL);
            /* aw_actors.c Capture keeps a health and an hour within these */
            snprintf(field,sizeof(field),"%s health",name);floating(&e->health,-10000,100000,field,-1,NULL);
            snprintf(field,sizeof(field),"%s hour",name);floating(&e->hours,0,10000000,field,-1,NULL);
        }
        if(error)return;
        if(!e->key || (e->key&0x7f000000U) || !(e->key&0xffffffU) || (i && e->key<=previous)){
            char what[96];snprintf(what,sizeof(what),"key 0x%08lx is no reference's or is out of order",(unsigned long)e->key);
            refuse("the change entry",i,NULL,what);return;}
        if(!e->flags || (e->flags&~AW_CHANGE_FLAGS) || e->flags>0xffffU ||
           ((e->flags&AW_CHANGE_LOCK_LEVEL) && !(e->flags&AW_CHANGE_LOCK))){
            char what[96];snprintf(what,sizeof(what),"0x%04lx are not this game's",(unsigned long)e->flags);
            refuse("the change entry's flags",i,NULL,what);return;}
        if(((e->flags&AW_CHANGE_LOCK_LEVEL)>>AW_CHANGE_LOCK_SHIFT)>100U){
            refuse_int("the change entry's lock level",i,NULL,(long)((e->flags&AW_CHANGE_LOCK_LEVEL)>>AW_CHANGE_LOCK_SHIFT),0,100);return;}
        if((e->flags&AW_CHANGE_PICK)?(e->pick<1 || e->pick>0x8001U):e->pick!=0){
            refuse_int("the change entry's levelled pick",i,NULL,(long)e->pick,(e->flags&AW_CHANGE_PICK)?1:0,(e->flags&AW_CHANGE_PICK)?0x8001:0);return;}
        if(e->flags&AW_CHANGE_ROOM){
            if(e->flags&AW_CHANGE_SCENE){refuse("the change entry's place",i,NULL,"is a room and a map at once");return;}
            if(e->where<1 || e->where>0xffffff){refuse_int("the change entry's room",i,NULL,(long)e->where,1,0xffffff);return;}}
        else if(e->flags&AW_CHANGE_SCENE){if(e->where<0 || e->where>=AW_SCENE_COUNT || !AW_MapName(e->where)[0]){
            refuse_int("the change entry's place",i,NULL,(long)e->where,0,AW_SCENE_COUNT-1);return;}}
        else{
            int cx=(int16_t)((uint32_t)e->where>>16),cy=(int16_t)((uint32_t)e->where&0xffffU);
            if(cx<-1024 || cx>1024){refuse_int("the change entry's cell x",i,NULL,cx,-1024,1024);return;}
            if(cy<-1024 || cy>1024){refuse_int("the change entry's cell y",i,NULL,cy,-1024,1024);return;}
        }
        if(!writing && place_entry(e))e->flags|=AW_PLACE_IN_ENTRY(AW_PlaceYawRead(&e->yaw));
        previous=e->key;
    }
}
int AW_SaveFoldActors(const aw_save_t *state,aw_changes_t *changes)
{
    int i,j,added=0;uint32_t key;
    for(i=0;i<state->actor_count;i++){
        const aw_saved_actor_t *a=&state->actors[i];
        if(!(a->fields&AW_ROW_PLACE))continue;   /* a row of greetings only: no place to fold */
        key=AW_SaveChangeKey(a->reference);
        for(j=0;j<changes->count;j++)if(changes->entry[j].key==key)break;
        if(j<changes->count)continue;
        {
            /* an old save's rows: 256 at most (the fixed rows of saves before v0.0.66), so the guard is never met;
             * memory refusing one leaves that actor at the game data's place (counted in the return) */
            aw_change_t *e=AW_SaveChangeAdd(changes,key);
            if(!e)continue;
            e->flags=AW_CHANGE_MOVED|AW_CHANGE_SCENE;e->where=a->scene;
            memcpy(e->position,a->position,sizeof(e->position));e->yaw=a->angles[1];e->health=a->health;
            added++;
        }
    }
    return added;
}
int AW_SaveEncode(unsigned char *out,int capacity,const aw_save_t *state)
{
    return AW_SaveEncodeChanges(out,capacity,state,NULL);
}
/* SAVE-ANCESTRY-75: the debug-use mark in the label's two last bytes (aw_save.h, aw_debuguse.h). They are written and
 * read with the label's 32 bytes, and no reader of any build looks past the label's end (string: its end within its
 * bytes, no control character before it), so an older build reads a clean save of this build as ever; a kind in the
 * mark adds feature bit AW_SAVE_FEATURE_DEBUG_USE, which an older build refuses by name (its range is 0..65535). */
unsigned AW_SaveDebugMarks(const aw_save_t *s)
{
    return (unsigned)(unsigned char)s->label[30]|((unsigned)(unsigned char)s->label[31]<<8);
}
void AW_SaveSetDebugMarks(aw_save_t *s,unsigned marks)
{
    s->label[30]=(char)(marks&255U);s->label[31]=(char)((marks>>8)&255U);
}
int AW_SaveEncodeChanges(unsigned char *out,int capacity,const aw_save_t *state,const aw_changes_t *changes)
{
    aw_save_t copy=*state;uint32_t size=0,crc;int listed=changes && changes->count>0;
    int actors=changes && changes->actors && changes->actor_bytes>0;
    int ledgered=changes && changes->ledger && aw_save_ledger_rows && aw_save_ledger_rows(changes->ledger)>0;
    int dated=changes && changes->journal && aw_save_journal_encode && aw_save_journal_encode(changes->journal,NULL,0)>0;
    int marked=changes && changes->markers && aw_save_markers_encode && aw_save_markers_encode(NULL,0)>0;
    int explored=changes && changes->explored && aw_save_explored_encode && aw_save_explored_encode(NULL,0)>0;
    int packed=!aw_save_rows_form && AW_SaveActorRowsBytes(state)>0;
    int instanced=instances_used(&state->state);
    /* SAVE-ANCESTRY-75: a kept mark with a kind sets feature 65536; the mark needs the label's two last bytes free */
    unsigned debug=AW_SaveDebugMarks(state);int debugged=(debug&AW_DEBUG_USE_KEPT) && (debug&AW_DEBUG_USE_KINDS);
    encode_short=0;why[0]=0;
    if(capacity<12 || capacity>AW_SAVE_MAX_BYTES){
        snprintf(why,sizeof(why),"the save's buffer of %d bytes is out of its range 12..%d",capacity,AW_SAVE_MAX_BYTES);return 0;}
    writing=out;reading=NULL;at=12;end=capacity;error=0;
    memset(out,0,capacity);
    if((debug&AW_DEBUG_USE_KEPT) && !memchr(copy.label,0,30))
        refuse("the save's label",-1,NULL,"is longer than 29 characters, with the debug-use mark after it");
    fields(&copy);if(!error)journal_fields(&copy.state);
    mark_words=copy.state.items.count>32?(copy.state.items.count+31)/32:1;
    {uint32_t features=(copy.state.harvest.slots?1U:0U)|(inventory_used(&copy.state)?2U:0U)|
        (magic_used(&copy.state)?4U:0U)|(listed?8U:0U)|(actors?16U:0U)|(ledgered?32U:0U)|
        (levelling_used(&copy.character)?64U:0U)|(dated?128U:0U)|(copy.state.items.count>32?512U:0U)|
        (books_words(&copy.character)?1024U:0U)|(marked?2048U:0U)|(explored?4096U:0U)|(packed?8192U:0U)|
        (instanced?16384U:0U)|(parts_used(&copy.character)?32768U:0U)|(debugged?AW_SAVE_FEATURE_DEBUG_USE:0U);
     word(&features);}
    if(!error && copy.state.harvest.slots)harvest_fields(&copy.state.harvest);
    if(!copy.state.harvest.slots){
        int i;for(i=0;i<32;i++)if(copy.state.harvest.catalogue[i]){refuse("the harvest catalogue",-1,NULL,"is set with no slots");break;}
        for(i=0;i<AW_HARVEST_SLOTS;i++)if(copy.state.harvest.facts[i]){refuse("the harvest fact",i,NULL,"is set with no slots");break;}
    }
    word(&copy.equipment);
    if((copy.equipment&~AW_EQUIPMENT_MASK) ||
       ((copy.equipment&AW_EQUIPMENT_TORCH) && !(copy.equipment&AW_EQUIPMENT_DRAWN))){
        char what[64];snprintf(what,sizeof(what),"0x%08lx are not a hand's",(unsigned long)copy.equipment);
        refuse("the hand's equipment bits",-1,NULL,what);}
    if(!error && inventory_used(&copy.state))inventory_fields(&copy.state);
    if(!error && magic_used(&copy.state))magic_fields(&copy.state);
    if(!error && levelling_used(&copy.character))levelling_fields(&copy.character);
    if(!error && books_words(&copy.character))books_fields(&copy.character);
    if(!error && parts_used(&copy.character))parts_fields(&copy.character);   /* feature 32768: the skills' parts */
    if(!error && instanced)instance_fields(&copy.state);   /* feature 16384: the item instances */
    if(!error && packed)rows_encode(&copy);   /* feature 8192: the saved actor rows, packed (SAVE-ACTOR-ROWS-256-66) */
    if(!error && listed){
        /* the sorted copy for this write only (SAVE-CHANGE-ENTRIES-FIXED-TABLES-72); memory refusing it says so
         * (AW_SaveEncodeShort), never a list cut */
        int count=changes->count;aw_change_t *sorted;
        if(count>AW_SAVE_CHANGES_MAX){refuse_int("the change entries' count",-1,NULL,count,1,AW_SAVE_CHANGES_MAX);return 0;}
        if(!changes->entry){refuse("the change entries",-1,NULL,"are counted but not there");return 0;}
        if(!(sorted=(aw_change_t *)AW_TryMalloc(sizeof(aw_change_t)*(unsigned long)count))){
            encode_short=(int)sizeof(aw_change_t)*count;refuse("the change entries",-1,NULL,"could not be sorted (memory)");return 0;}
        memcpy(sorted,changes->entry,sizeof(aw_change_t)*(size_t)count);
        qsort(sorted,(size_t)count,sizeof(aw_change_t),change_order);
        changes_fields(&sorted,&count);
        free(sorted);
    }
    if(!error && actors){
        uint32_t n=(uint32_t)changes->actor_bytes;
        if(n>AW_SAVE_ACTOR_MAX_BYTES){refuse_int("the actor block's bytes",-1,NULL,(long)n,1,AW_SAVE_ACTOR_MAX_BYTES);return 0;}
        if(changes->actor_bytes>changes->actor_capacity){refuse_int("the actor block's bytes",-1,NULL,(long)n,1,changes->actor_capacity);return 0;}
        word(&n);bytes(changes->actors,(int)n);
    }
    /* each section's own form: its length, then its bytes, which must be the length it gave (the save's buffer has
     * room for each: aw_save.c encode_world adds it) */
#define SECTION(name,need,written) do{ \
        if(error)return 0; \
        if(at>end-(need)){char what[96];snprintf(what,sizeof(what),"of %d bytes has no room in the save's buffer of %d " \
            "bytes at byte %d",(need),end,at);refuse(name,-1,NULL,what);return 0;} \
        if((written)!=(need)){refuse(name,-1,NULL,"did not write the bytes it said it needs");return 0;} \
    }while(0)
    /* feature 128 (JOURNAL-ORIGINAL-VIEW-59): u32 length, then the dated journal history's own form (aw_jhist.c) */
    if(!error && dated){
        int need=aw_save_journal_encode(changes->journal,NULL,0);uint32_t n=(uint32_t)need;
        word(&n);
        SECTION("the dated journal",need,aw_save_journal_encode(changes->journal,out+at,need));
        at+=need;
    }
    /* feature 2048 (MAP-MULTI-MARKERS-66): u32 length, then the map markers' own block (aw_mapmarks.c AWMK) */
    if(!error && marked){
        int need=aw_save_markers_encode(NULL,0);uint32_t n=(uint32_t)need;
        word(&n);
        SECTION("the map markers",need,aw_save_markers_encode(out+at,need));
        at+=need;
    }
    /* feature 4096 (MAP-EXPLORED-SAVE-BLOCK-66): u32 length, then the explored map's own form (aw_mapfog.c AWFG) */
    if(!error && explored){
        int need=aw_save_explored_encode(NULL,0);uint32_t n=(uint32_t)need;
        word(&n);
        SECTION("the explored map",need,aw_save_explored_encode(out+at,need));
        at+=need;
    }
    /* feature 32: u32 length, then the world change list's own form (aw_ledger.c), checked row by row */
    if(!error && ledgered){
        int need=aw_save_ledger_encode?aw_save_ledger_encode(changes->ledger,NULL,0):0;uint32_t n=(uint32_t)need;
        if(need<=0){refuse("the world change list",-1,NULL,"did not say its bytes");return 0;}
        word(&n);
        SECTION("the world change list",need,aw_save_ledger_encode(changes->ledger,out+at,need));
        at+=need;
    }
#undef SECTION
    if(error)return 0;
    size=at;memcpy(out,"AWS4",4);at=4;word(&size);
    crc=crc32(out+12,size-12);word(&crc);return size;
}
int AW_SaveDecode(const unsigned char *data,int size,aw_save_t *out)
{
    return AW_SaveDecodeChanges(data,size,out,NULL);
}
static int decode(const unsigned char *data,int size,aw_save_t *out,aw_changes_t *changes,aw_save_t *candidate);
/* INVENTORY-ORIGINAL-LIMITS-61: the decoded save owns its item table (aw_state.h OWNERSHIP); a refused save gives its
 * rows back here. The candidate lives off the Amiga task stack. */
int AW_SaveDecodeChanges(const unsigned char *data,int size,aw_save_t *out,aw_changes_t *changes)
{
    static aw_save_t candidate;int ok;
    memset(&candidate,0,sizeof(candidate));
    short_bytes=0;change_read=NULL;change_read_count=0;
    ok=decode(data,size,out,changes,&candidate);
    if(!ok){AW_ItemsFree(&candidate.state);AW_SaveActorsFree(&candidate);}
    free(change_read);change_read=NULL;change_read_count=0;   /* the change entries no list took */
    memset(&candidate,0,sizeof(candidate));
    return ok;
}
void AW_SaveRelease(aw_save_t *save){if(save){AW_ItemsFree(&save->state);AW_SaveActorsFree(save);}}
int AW_SaveBlockBytes(float kb)
{
    int k;
    if(kb!=kb)k=AW_SAVE_BLOCK_KB_DEFAULT;          /* NaN */
    else if(kb<AW_SAVE_BLOCK_KB_MIN)k=AW_SAVE_BLOCK_KB_MIN;
    else if(kb>AW_SAVE_BLOCK_KB_MAX)k=AW_SAVE_BLOCK_KB_MAX;
    else k=(int)kb;
    return k*1024;
}
void AW_SaveChangesFree(aw_changes_t *c)
{
    if(!c)return;
    if(c->take){free(c->actors);c->actors=NULL;c->actor_capacity=c->actor_bytes=0;}
    free(c->explored_data);c->explored_data=NULL;c->explored_bytes=0;
    AW_SaveChangesClear(c);
}
int AW_SaveDecodeShort(void){return short_bytes;}
/* a kept section's copy in a buffer of its own size; NULL when memory says no (counted in short_bytes) */
static unsigned char *taken(const unsigned char *p,uint32_t n)
{
    unsigned char *b=(unsigned char *)AW_TryMalloc((unsigned long)n);
    if(!b){short_bytes=(int)n;return NULL;}
    memcpy(b,p,n);return b;
}
static int decode(const unsigned char *data,int size,aw_save_t *out,aw_changes_t *changes,aw_save_t *candidate_p)
{
#define candidate (*candidate_p)
    uint32_t length=0,crc=0,features=0,dated_n=0,marks_n=0,explored_n=0;
    const unsigned char *dated=NULL,*marks=NULL,*explored=NULL,*actor_src=NULL;int actor_kept=0;
    why[0]=0;
    if(size<12 || size>AW_SAVE_MAX_BYTES){
        snprintf(why,sizeof(why),"the file's size %d is out of its range 12..%d",size,AW_SAVE_MAX_BYTES);return 0;}
    if(memcmp(data,"AWS1",4) && memcmp(data,"AWS2",4) && memcmp(data,"AWS3",4) && memcmp(data,"AWS4",4)){
        snprintf(why,sizeof(why),"the file's header is not a save's (AWS1 to AWS4)");return 0;}
    writing=NULL;reading=data;at=4;end=size;error=0;word(&length);word(&crc);
    if(length!=(uint32_t)size){snprintf(why,sizeof(why),"the file's size field %lu is not its size %d",(unsigned long)length,size);return 0;}
    if(crc!=crc32(data+12,size-12)){snprintf(why,sizeof(why),"the file's checksum does not match its bytes (damaged)");return 0;}
    memset(&candidate,0,sizeof(candidate));fields(&candidate);
    /* Older saves have quest indices but no chronological evidence. Do not
     * fabricate earlier entries or dates when decoding them. */
    if(!error && data[3]!='1')journal_fields(&candidate.state);
    if(!error && data[3]=='4'){word(&features);if(!error && features>0x1ffff)refuse_int("the save's feature bits",-1,NULL,(long)features,0,0x1ffff);}   /* bits 1..65536 */
    /* SAVE-ANCESTRY-75: the debug-use mark (the label's two last bytes) and feature 65536 say the same: a kept mark
     * with a kind has the feature, and the feature has a kind (a mark without its kept bit is a save of an older
     * build: unknown, read as it is) */
    if(!error){
        unsigned debug=AW_SaveDebugMarks(&candidate);int kinds=(debug&AW_DEBUG_USE_KEPT) && (debug&AW_DEBUG_USE_KINDS);
        if((features&AW_SAVE_FEATURE_DEBUG_USE) && !kinds)
            refuse("the save's feature bits",-1,NULL,"hold the debug-use mark (65536) with no kind in the mark");
        else if(kinds && !(features&AW_SAVE_FEATURE_DEBUG_USE))
            refuse("the debug-use mark",-1,NULL,"holds a kind without its feature bit (65536)");
    }
    /* more than 32 kinds of item: feature 256 (4 mark words, up to 128 kinds; the v0.0.61 line's 128-kind table) or
     * feature 512 (ceil(kinds / 32) words), never both; 32 or fewer: neither (none before AWS4) */
    if(!error && (features&256) && (features&512))refuse("the save's feature bits",-1,NULL,"hold both item mark forms (256 and 512)");
    if(!error && ((features&768)!=0)!=(candidate.state.items.count>32))
        refuse_int("the item kinds' count",-1,NULL,candidate.state.items.count,(features&768)?33:0,(features&768)?AW_ITEM_KINDS_MAX:32);
    if(!error && (features&256) && candidate.state.items.count>128)refuse_int("the item kinds' count",-1,NULL,candidate.state.items.count,33,128);
    mark_words=(features&256)?4:(features&512)?(candidate.state.items.count+31)/32:1;
    if(!error && (data[3]=='3' || (data[3]=='4' && (features&1))))harvest_fields(&candidate.state.harvest);
    if(!error && data[3]=='4'){
        word(&candidate.equipment);
        if(!error && ((candidate.equipment&~AW_EQUIPMENT_MASK) ||
           ((candidate.equipment&AW_EQUIPMENT_TORCH) && !(candidate.equipment&AW_EQUIPMENT_DRAWN)))){
            char what[64];snprintf(what,sizeof(what),"0x%08lx are not a hand's",(unsigned long)candidate.equipment);
            refuse("the hand's equipment bits",-1,NULL,what);}
    }
    if(!error && data[3]=='4' && (features&2))inventory_fields(&candidate.state);
    if(!error && data[3]=='4' && (features&4))magic_fields(&candidate.state);
    if(!error && data[3]=='4' && (features&64))levelling_fields(&candidate.character);
    if(!error && data[3]=='4' && (features&1024))books_fields(&candidate.character);
    if(!error && data[3]=='4' && (features&32768))parts_fields(&candidate.character);   /* the skills' parts */
    if(!error && data[3]=='4' && (features&16384))instance_fields(&candidate.state);   /* the item instances */
    /* feature 8192: the packed actor rows, never beside the old form (a writer gives one or the other) */
    if(!error && data[3]=='4' && (features&8192)){
        if(candidate.actor_count)refuse("the actor rows",-1,NULL,"are there in both forms");else rows_decode(&candidate);
    }
    if(!error && data[3]=='4' && (features&8))changes_fields(&change_read,&change_read_count);
    actor_scratch_bytes=0;
    /* each section: its length within the file, then its own check */
#define SECTION_LENGTH(name,n,least) do{ \
        if(!error && ((n)<(least) || at>end-(int)(n))){char what[96]; \
            snprintf(what,sizeof(what),"length %lu is out of its range %d..%d",(unsigned long)(n),(least),end-at); \
            refuse(name,-1,NULL,what);} \
    }while(0)
    if(!error && data[3]=='4' && (features&16)){
        uint32_t n=0;word(&n);
        /* MAP-EXPLORED-SAVE-BLOCK-66: up to the largest block the setting gives, so every 32 KB block before it too */
        SECTION_LENGTH("the actor block",n,1);
        if(!error && n>AW_SAVE_ACTOR_MAX_BYTES)refuse_int("the actor block's bytes",-1,NULL,(long)n,1,AW_SAVE_ACTOR_MAX_BYTES);
        if(!error){actor_src=reading+at;actor_scratch_bytes=(int)n;at+=(int)n;}
    }
    /* feature 128: checked here, read into the caller's history only when the whole save is good (below) */
    if(!error && data[3]=='4' && (features&128)){
        word(&dated_n);
        SECTION_LENGTH("the dated journal",dated_n,8);
        if(!error && (!aw_save_journal_decode || !aw_save_journal_decode(reading+at,(int)dated_n,NULL)))
            refuse("the dated journal",-1,NULL,"does not read (its own checks)");
        if(!error){dated=reading+at;at+=(int)dated_n;}
    }
    /* feature 2048: the map markers, checked here, kept as the pending load only when the whole save is good */
    if(!error && data[3]=='4' && (features&2048)){
        word(&marks_n);
        SECTION_LENGTH("the map markers",marks_n,8);
        if(!error && (!aw_save_markers_decode || !aw_save_markers_decode(reading+at,(int)marks_n,0)))
            refuse("the map markers",-1,NULL,"do not read (their own checks)");
        if(!error){marks=reading+at;at+=(int)marks_n;}
    }
    /* feature 4096: the explored map, framed here (its rows are read at the load's spawn, aw_save_explored_import) */
    if(!error && data[3]=='4' && (features&4096)){
        word(&explored_n);
        SECTION_LENGTH("the explored map",explored_n,6);
        if(!error && memcmp(reading+at,"AWFG",4))refuse("the explored map",-1,NULL,"does not start with its mark");
        if(!error){explored=reading+at;at+=(int)explored_n;}
    }
    /* feature 32 (CELL-CHANGES-59): the world change list, read into the caller's list only when the whole save is
     * good (it is the last section: nothing after it can still refuse); without a list it is checked, not kept */
    if(!error && data[3]=='4' && (features&32)){
        uint32_t n=0;const unsigned char *list;
        word(&n);
        SECTION_LENGTH("the world change list",n,8);
        if(!error){
            list=reading+at;at+=(int)n;
            if(at!=size)refuse_int("the world change list's end",-1,NULL,at,size,size);
            else if(!aw_save_ledger_decode || !aw_save_ledger_decode(list,(int)n,changes?changes->ledger:NULL)){
                /* SAVE-SLOT-TITLES-SHOWN-77: read into a list, its refusal may be memory: a list whose own checks
                 * pass (read again without keeping it, which holds nothing) was refused for that */
                if(changes && changes->ledger && aw_save_ledger_decode && aw_save_ledger_decode(list,(int)n,NULL)){
                    short_bytes=(int)n;refuse("the world change list",-1,NULL,"could not be held (memory)");
                }else refuse("the world change list",-1,NULL,"does not read (its own checks)");
            }
        }
    }
#undef SECTION_LENGTH
    if(!error && at!=size){refuse_int("the save's end",-1,NULL,at,size,size);}
    if(error)return 0;
    /* the actor block and the explored map: with TAKE (a load) in buffers of their own sizes, taken now that the whole
     * save is good (MAP-EXPLORED-SAVE-BLOCK-66); else into the caller's buffer when it holds the block */
    if(changes && changes->take){
        AW_SaveChangesFree(changes);
        if(actor_scratch_bytes && !(changes->actors=taken(actor_src,(uint32_t)actor_scratch_bytes)))return 0;
        changes->actor_capacity=actor_scratch_bytes;actor_kept=1;
        if(explored && changes->explored){
            if(!(changes->explored_data=taken(explored,explored_n))){AW_SaveChangesFree(changes);return 0;}
            changes->explored_bytes=(int)explored_n;
        }
    }else if(changes && changes->actors && actor_scratch_bytes<=changes->actor_capacity){
        if(actor_scratch_bytes)memcpy(changes->actors,actor_src,(size_t)actor_scratch_bytes);
        actor_kept=1;
    }
    /* the dated journal history (feature 128; none: emptied, an older save's is taken over on load). Both sections
     * passed their own checks above, so a refusal now is memory (SAVE-SLOT-TITLES-SHOWN-77: said as such) */
    if(changes && changes->journal){
        if(dated){if(!aw_save_journal_decode(dated,(int)dated_n,changes->journal)){
            short_bytes=(int)dated_n;AW_SaveChangesFree(changes);return 0;}}
        else if(aw_save_journal_decode)aw_save_journal_decode(NULL,0,changes->journal);
    }
    if(changes && changes->markers && aw_save_markers_decode && !aw_save_markers_decode(marks,(int)marks_n,1)){
        short_bytes=(int)marks_n;AW_SaveChangesFree(changes);return 0;}
    *out=candidate;
    if(changes){   /* the entries read become the list's (its earlier ones given back) */
        AW_SaveChangesClear(changes);
        changes->entry=change_read;changes->count=changes->capacity=change_read?change_read_count:0;change_read=NULL;
        changes->actor_bytes=actor_kept?actor_scratch_bytes:0;}
    memset(&candidate.state.items,0,sizeof(candidate.state.items));   /* OUT owns the table now */
    candidate.actors=NULL;candidate.actor_count=candidate.actor_capacity=0;   /* and the actor rows */
    return 1;
#undef candidate
}
