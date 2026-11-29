/* SPDX-License-Identifier: GPL-3.0-only
 * MWSCRIPT-PLACE-ROOM-CREATURE-NOTHING-70 (MARKS-SUMMON-CARRIERS-NOT-LIVE-63): the entity text a script's PlaceAtPC or
 * PlaceAtMe spawns an actor from (aw_mwhost.c placed_text, cut out of the file by tests/test_place_room_creature.py
 * into place_slice.c, with aw_mwvm.c AW_MwvmEntityBlock). A room's creature is written in its room map as an
 * "aw_levelled" stand-in (a list of one, TOMB-NO-CREATURES-61), which the actor spawner refuses (aw_actors.c SpawnOne:
 * aw_npc or aw_creature only); its template must give way to the record's base in the actor table. The data is the
 * game's own case: the Dremora Lord's template 128108 in Rotheran, Arena (map ri12e32008eb), the only placed
 * dremora_lord in a room the compiler picks (tools/mwscript/codegen.py _place_add), and Todd, an NPC whose room
 * template is his own aw_npc entity. Prints one line per case for the Python side:
 *   CASE <name> class <classname of the text> ref <its last aw_ref> base <base reads> home <home map reads> */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define AWM_NONE 0xFFFF
typedef struct {char *entities;} model_t;
static struct {model_t *worldmodel;} sv;
static void *AW_TryMalloc(unsigned long size){return calloc(1,size);}

/* the compiled file's strings the rows name: the ids and the home room maps */
static const char *const strs[]={"dremora_lord","ri12e32008eb","todd","ric558038e3e","active_shrine_test"};
static int read_string(int index,char *out,int capacity){
    if(index<0 || index>=(int)(sizeof(strs)/sizeof(strs[0])) || (int)strlen(strs[index])>=capacity)return 0;
    strcpy(out,strs[index]);return 1;
}
/* the two home room maps' entity lumps, as the room converter writes them (the dev2 image's, shortened) */
static char rotheran[]="{\n\"classname\" \"worldspawn\"\n\"message\" \"Rotheran, Arena\"\n\"_aw_cell_int\" \"693\"\n}\n"
    "{\n\"classname\" \"aw_levelled\"\n\"aw_ref\" \"128108\"\n\"sounds\" \"297\"\n\"origin\" \"128.9 192.3 -170.6\"\n"
    "\"angles\" \"0 -96.4 0\"\n\"aw_source_id\" \"dremora_lord\"\n}\n"
    "{\n\"classname\" \"func_wall\"\n\"aw_ref\" \"128200\"\n\"model\" \"*3\"\n}\n";
static char todd_room[]="{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"77\"\n}\n"
    "{\n\"classname\" \"aw_npc\"\n\"aw_ref\" \"251181\"\n\"model\" \"progs/a_todd.mdl\"\n\"aw_source_id\" \"todd\"\n}\n";
const char *AW_MwvmEntityBlock(const char *text,unsigned long length,uint32_t ref,unsigned long *block);
static int home_reads,base_reads;
static char *home_text(const char *map,uint32_t ref,unsigned long *length){
    const char *t=!strcmp(map,"ri12e32008eb")?rotheran:!strcmp(map,"ric558038e3e")?todd_room:NULL,*b;char *copy;
    home_reads++;
    if(!t || !(b=AW_MwvmEntityBlock(t,(unsigned long)strlen(t),ref,length)) || !(copy=(char *)malloc(*length+1)))return NULL;
    memcpy(copy,b,*length);copy[*length]=0;
    return copy;
}
static const char *carried_of(uint32_t ref,unsigned long *length){(void)ref;(void)length;return NULL;}
/* the actor table's base of a record (aw_actors.c AW_ActorsBaseText: "{" .. "}", a copy): the Dremora Lord's only */
char *AW_ActorsBaseText(const char *id,unsigned long *length);
char *AW_ActorsBaseText(const char *id,unsigned long *length){
    static const char base[]="{\n\"classname\" \"aw_creature\"\n\"model\" \"progs/c_dremora.mdl\"\n"
                             "\"aw_source_id\" \"dremora_lord\"\n}";
    char *t;
    base_reads++;
    if(strcmp(id,"dremora_lord") || !(t=(char *)malloc(sizeof(base))))return NULL;
    memcpy(t,base,sizeof(base));*length=sizeof(base)-1;
    return t;
}
char *AW_ActorsLevelledText(const char *id,unsigned reference,unsigned long *length,unsigned *hash);
char *AW_ActorsLevelledText(const char *id,unsigned reference,unsigned long *length,unsigned *hash){
    (void)id;(void)reference;(void)length;(void)hash;return NULL;
}

#include "place_slice.c"

/* the first classname value of TEXT and its last aw_ref value */
static void facts(const char *text,char *cls,int ncls,long *ref){
    const char *p=strstr(text,"\"classname\" \""),*q;
    cls[0]=0;*ref=-1;
    if(p){p+=13;q=strchr(p,'"');if(q && q-p<ncls){memcpy(cls,p,(size_t)(q-p));cls[q-p]=0;}}
    for(p=text;(p=strstr(p,"\"aw_ref\" \""))!=NULL;p+=10)*ref=strtol(p+10,NULL,10);
}
static void run(FILE *out,const char *name,const place_row_t *r){
    unsigned long n=0;unsigned picked=0;char cls[32];long ref;char *t;
    home_reads=base_reads=0;
    t=placed_text(r,4026535937u,&n,&picked);
    if(!t){fprintf(out,"CASE %s none base %d home %d\n",name,base_reads,home_reads);return;}
    assert(n==strlen(t) && t[n-1]=='}');
    facts(t,cls,(int)sizeof(cls),&ref);
    fprintf(out,"CASE %s class %s ref %ld base %d home %d\n",name,cls,ref,base_reads,home_reads);
    free(t);
}
int main(int argc,char **argv){
    FILE *out=argc>1?fopen(argv[1],"w"):stdout;place_row_t r;model_t loaded;
    assert(out);
    /* the Dremora Lord of BILL_MarksDaedraSummon: PLAC row of an actor, template 128108 in its home room map */
    memset(&r,0,sizeof(r));r.id=0;r.home=1;r.script=AWM_NONE;r.kind=PLACE_ACTOR;r.carried=1;r.template_ref=128108;
    run(out,"room-creature-home",&r);
    /* the same while the player stands in that room: the template from the loaded map's entities */
    loaded.entities=rotheran;sv.worldmodel=&loaded;
    run(out,"room-creature-loaded",&r);
    sv.worldmodel=NULL;
    /* a record with no placed template (an outdoor one is asked the same way): the base */
    r.template_ref=0;r.home=AWM_NONE;
    run(out,"no-template",&r);
    /* Todd: an NPC whose room template is his own aw_npc entity: the template is kept, the base not asked */
    memset(&r,0,sizeof(r));r.id=2;r.home=3;r.script=AWM_NONE;r.kind=PLACE_ACTOR;r.carried=1;r.template_ref=251181;
    run(out,"room-npc",&r);
    /* an object that is no actor (an activator a script places from its template): its block as it is */
    memset(&r,0,sizeof(r));r.id=4;r.home=1;r.script=AWM_NONE;r.kind=PLACE_OTHER;r.carried=1;r.template_ref=128200;
    run(out,"object",&r);
    if(out!=stdout)fclose(out);
    return 0;
}
