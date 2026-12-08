/* SPDX-License-Identifier: GPL-2.0-or-later
 * ROOM-SHIFT-ACTOR-ANCHOR-72 / FOCUS-REACH-ITEM-ORIGIN-58: the frame a room map is attached in, run with aw_mwhost.c's
 * own attach_map. tests/test_room_frame.py cuts attach_map, its room frame and AW_MwscriptRoomShift out of aw_mwhost.c
 * into room_frame_slice.c (the engine file is too large to link alone); this file is the server and the script file
 * around them.
 *
 * argv[1] the script file the test writes with the builder's own writers: a 20-byte head of this test (u32 big-endian:
 * BIND offset, BIND rows, CELN offset, CELN rows, strings offset), the BIND rows (24 bytes each, as tools/mwscript/
 * awms.py writes them), the CELN rows (awms.cell_sections), then the strings, each NUL-ended.
 * argv[2] the maps, one a line: "name|room number|cell name or -|ref x y z;ref x y z..." (the room map's worldspawn and
 * the edicts its entity text makes, with their references). The slice carries aw_mwhost.c's own FILE_NAME line.
 * Prints, per map: "shift NAME x y z", then "place REF x y z" for every scripted placement of the room without an edict
 * (where attach_map put it, map units). */
#include "quakedef.h"
#include "aw_mwvm.h"
#include "aw_mwcode.h"
#include "aw_mwconsole.h"
#include <assert.h>

server_t sv;char *pr_strings;
#define EDICTS 16
static edict_t edicts[EDICTS];static uint32_t edict_ref[EDICTS];static int edict_count;
static model_t world;static char entity_text[512];
edict_t *EDICT_NUM(int n){assert(n>=0 && n<EDICTS);return &edicts[n];}

/* the script file */
static FILE *data;static unsigned char *blob;static long blob_size;
static uint32_t bind_off,bind_rows,celn_off,celn_rows,strs_off;
static uint32_t be32(const unsigned char *b){
    return ((uint32_t)b[0]<<24)|((uint32_t)b[1]<<16)|((uint32_t)b[2]<<8)|(uint32_t)b[3];}
int COM_FOpenFile(char *filename,FILE **file){
    (void)filename;*file=fopen("room_frame.awm","rb");
    if(!*file)return -1;
    return (int)blob_size;
}
int AW_MwvmSection(const char tag[4],uint32_t *offset,uint32_t *rows,uint32_t *bytes){
    if(!memcmp(tag,"BIND",4)){*offset=bind_off;*rows=bind_rows;*bytes=24*bind_rows;return 1;}
    if(!memcmp(tag,"CELN",4) && celn_rows){*offset=celn_off;*rows=celn_rows;*bytes=24*celn_rows;return 1;}
    return 0;
}
void AW_MwvmBeginMap(void){}
int AW_MwscriptActors(void){return 1;}
static int actor_read(void *context,uint32_t offset,void *out,uint32_t bytes){
    (void)context;
    if((long)offset+(long)bytes>blob_size)return 1;
    memcpy(out,blob+offset,bytes);return 0;
}
static int read_string(int index,char *out,int capacity){
    long at=strs_off;int i,n;
    out[0]=0;
    if(index<0 || capacity<1)return 0;
    for(i=0;i<index && at<blob_size;i++)at+=(long)strlen((char *)blob+at)+1;
    if(at>=blob_size)return 0;
    n=(int)strlen((char *)blob+at);if(n>capacity-1)n=capacity-1;
    memcpy(out,blob+at,(size_t)n);out[n]=0;return n;
}
/* a room map: no outdoor frame knows it */
int AW_SourceToWorld(const char *map,const float *game,float *local){(void)map;(void)game;(void)local;return 0;}
int AW_WorldContains(const char *map,const float *local){(void)map;(void)local;return 0;}
void AW_AreaLoopReset(void){}

/* the host's own state and helpers attach_map uses, outside this check */
static long map_room;static float room_shift[3];
static int attaching,held_attached_now,area_settle_pending;
#define LOOPS 4
static struct {int used;} loops[LOOPS];
static void loop_stop(int i){loops[i].used=0;}
static int says[4];
static unsigned long attach_edicts,attach_places,attach_rooms,attach_refused,bindings_read;
#define ROOM_ROWS 256
static unsigned char room_rows[ROOM_ROWS][24];
static void water_room_attach(void){}
static int entity_of_reference(uint32_t ref){
    int i;for(i=1;i<edict_count;i++)if(edict_ref[i]==ref)return i;
    return -1;
}
static int attach_script(uint32_t ref,int script,int flags,int entity,const float origin[3]){
    (void)script;(void)flags;
    if(entity<0)printf("place %lu %.4f %.4f %.4f\n",(unsigned long)ref,(double)origin[0],(double)origin[1],(double)origin[2]);
    return 0;
}
static int held_attach(uint32_t ref,int script,int flags,int entity,const float origin[3]){
    (void)ref;(void)script;(void)flags;(void)entity;(void)origin;return 0;
}
static void attach_light_sounds(FILE *f,long base,int outdoors,long room,const vec3_t shift){
    (void)f;(void)base;(void)outdoors;(void)room;(void)shift;}
static void attach_object_sounds(FILE *f,long base,int outdoors,long room,const vec3_t shift){
    (void)f;(void)base;(void)outdoors;(void)room;(void)shift;}
#include "room_frame_slice.c"

int main(int argc,char **argv){
    FILE *maps;char line[1024];float shift[3];
    assert(argc==3);
    data=fopen(argv[1],"rb");assert(data);
    fseek(data,0,SEEK_END);blob_size=ftell(data);fseek(data,0,SEEK_SET);
    blob=malloc((size_t)blob_size);assert(blob && fread(blob,1,(size_t)blob_size,data)==(size_t)blob_size);fclose(data);
    bind_off=be32(blob);bind_rows=be32(blob+4);celn_off=be32(blob+8);celn_rows=be32(blob+12);strs_off=be32(blob+16);
    /* attach_map opens the file by its own name in the working folder */
    {FILE *copy=fopen("room_frame.awm","wb");assert(copy && fwrite(blob,1,(size_t)blob_size,copy)==(size_t)blob_size);fclose(copy);}
    maps=fopen(argv[2],"r");assert(maps);
    while(fgets(line,sizeof(line),maps)){
        char *name,*number,*cell,*list,*item,*next;
        line[strcspn(line,"\r\n")]=0;
        if(!line[0])continue;
        name=strtok(line,"|");number=strtok(NULL,"|");cell=strtok(NULL,"|");list=strtok(NULL,"|");
        assert(name && number && cell);
        memset(&sv,0,sizeof(sv));memset(edicts,0,sizeof(edicts));memset(edict_ref,0,sizeof(edict_ref));
        snprintf(sv.name,sizeof(sv.name),"maps/%s.chim",name);
        if(strcmp(cell,"-"))
            snprintf(entity_text,sizeof(entity_text),"{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"%s\"\n"
                     "\"_aw_cell_id\" \"%s\"\n}\n{\n\"classname\" \"info_player_start\"\n}\n",number,cell);
        else
            snprintf(entity_text,sizeof(entity_text),"{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"%s\"\n}\n",number);
        world.entities=entity_text;sv.worldmodel=&world;
        edict_count=1;                       /* edict 0 the world */
        for(item=list;item && *item;item=next){
            unsigned long ref;float x,y,z;char *semi=strchr(item,';');
            next=semi?semi+1:NULL;
            if(semi)*semi=0;
            assert(edict_count<EDICTS && sscanf(item,"%lu %f %f %f",&ref,&x,&y,&z)==4);
            edict_ref[edict_count]=(uint32_t)ref;
            edicts[edict_count].v.origin[0]=x;edicts[edict_count].v.origin[1]=y;edicts[edict_count].v.origin[2]=z;
            edict_count++;
        }
        sv.num_edicts=edict_count;
        printf("map %s\n",name);
        attach_map();
        AW_MwscriptRoomShift(shift);
        printf("shift %s %.4f %.4f %.4f\n",name,(double)shift[0],(double)shift[1],(double)shift[2]);
    }
    fclose(maps);
    free(blob);
    return 0;
}
