/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBG-SAVE-LOAD-CONSOLE-75: a save in a named file (dbg savegame file NAME, dbg loadgame file NAME): the name check
 * (letters, digits, - and _, 1 to 24, never a path), the file in the game folder's saves/files, and the round trip
 * through aw_save.c's own encoder and decoder (AW_SaveWriteFile, AW_SaveFileInfo, AW_SaveReadFile, AW_SaveSpawn): the
 * place, a global and the gold come back; a missing file, a damaged file and a write inside a script step are refused
 * with the current game kept. The stand-ins are tests/aga_chim_save_test.c's legacy disk. No original game data. */
#include <assert.h>
#include <stdarg.h>
#include "aw_save.c"
static int equipment_stores;
void AW_CombatEquipmentStore(void){equipment_stores++;}
#include "aw_region.h"
#include "aw_world.h"
#ifndef VectorSet
#define VectorSet(v,x,y,z) ((v)[0]=(x),(v)[1]=(y),(v)[2]=(z))
#endif
server_t sv;server_static_t svs;client_state_t cl;
double realtime;char com_gamedir[MAX_OSPATH];int pr_edict_size;
char *pr_strings;vec3_t vec3_origin;keydest_t key_dest;
static char strings[64]="\0progs/v_nord.mdl\0aw_npc";
static eval_t field_values[5];
static const char *field_names[]={"aw_hand_goal","aw_hand_state","aw_torch","aw_hand_started","aw_attack_latched"};
static edict_t player;static client_t client;
edict_t *EDICT_NUM(int n){assert(n==1);return &player;}
aw_story_t aw_story;
eval_t *GetEdictFieldValue(edict_t *p,char *name){int i;assert(p==&player);for(i=0;i<5;i++)if(!strcmp(name,field_names[i]))return &field_values[i];return NULL;}
char *ED_NewString(char *s){int i;for(i=0;i<60;i++)if(!strcmp(pr_strings+i,s))return pr_strings+i;assert(0);return NULL;}
void ED_Free(edict_t *e){e->free=true;}
static char said[4096];
void Con_Printf(char *fmt,...)
{
    va_list a;int n=(int)strlen(said);
    va_start(a,fmt);if(n<(int)sizeof(said)-1)vsnprintf(said+n,sizeof(said)-n,fmt,a);va_end(a);
    va_start(a,fmt);vprintf(fmt,a);va_end(a);
}
int AW_BarrierLoad(void){return 1;}void AW_OpeningSpawn(void){}
int AW_NPCFloor(edict_t *p){return 1;}
void SV_LinkEdict(edict_t *p,qboolean b){}int AW_ReaderActive(void){return 0;}
int AW_IntroPromptActive(void){return 0;}
int AW_SectionSelect(const char *name,const float *p){return 0;}
int AW_SectionContains(const char *name,const float *p){return 0;}
void IN_AWClearButtons(void){}
float anglemod(float a){return a;}
static char command[64];
void Cbuf_InsertText(char *text){strncpy(command,text,sizeof(command)-1);}
static int stepping;
static int script_step(void){return stepping;}

/* The legacy disk of tests/aga_chim_save_test.c: every town map exists. */
int COM_FOpenFile(char *name,FILE **f){
    const char *table="AWBR1 4 96 540 50 50 30 90 -500 12 20 66\n"
        "bm000 -512 -512 1024 1024 -512 -512 2048 2048\n"
        "bm001 1024 0 2048 1024 0 0 2048 2048\n"
        "bm002 0 1024 1024 2048 0 0 2048 2048\n"
        "bm003 1024 1024 2048 2048 0 0 2048 2048\n";
    int i;
    *f=NULL;
    if(!strcmp(name,"world/regions-sl.awr") || !strcmp(name,"world/regions-mh.awr"))return -1;
    if(!strcmp(name,"world/regions.awr")){
        static const float slots[2][7]={{0,0,0,-2000,-2000,2000,2000},{10000,0,0,-2000,-2000,2000,2000}};
        static const float region[11]={20000,0,0,-1000,-1000,1000,1000,-1900,-1900,1900,1900};
        unsigned char b[4];int k;
        *f=tmpfile();assert(*f);
        fwrite("AWR2",1,4,*f);b[0]=1;b[1]=b[2]=b[3]=0;fwrite(b,1,4,*f);
        for(i=0;i<2;i++)fwrite(slots[i],4,7,*f);
        fwrite("vf0000\0\0",1,8,*f);fwrite(region,4,11,*f);
        k=(int)ftell(*f);assert(k==64+52);rewind(*f);return k;
    }
    if(!strcmp(name,"balmora-regions.txt") || !strcmp(name,"seyda-regions.txt") || !strcmp(name,"vivec_arena-regions.txt")){
        const char *prefix=name[0]=='s'?"sn":name[0]=='v'?"va":"bm";
        *f=tmpfile();assert(*f);
        for(i=0;table[i];i++)fputc(table[i]=='b' && table[i+1]=='m'?prefix[0]:table[i]=='m' && i && table[i-1]=='b'?prefix[1]:table[i],*f);
        rewind(*f);return (int)strlen(table);
    }
    if(!strncmp(name,"maps/",5)){*f=tmpfile();assert(*f);for(i=0;i<200;i++)fputc(0,*f);rewind(*f);return 200;}
    return -1;
}

static void setup(void)
{
    aw_race_count=aw_class_count=aw_birth_count=1;aw_part_count=2;
    strcpy(aw_races[0].id,"test_race");strcpy(aw_classes[0].id,"test_class");
    strcpy(aw_births[0].id,"test_sign");strcpy(aw_parts[0].id,"test_head");
    strcpy(aw_parts[1].id,"test_hair");aw_parts[1].kind=1;
    memset(&world,0,sizeof(world));world.profile=2;
    aw_story.stage=AW_STAGE_RELEASED;aw_story.ship_disabled=1;aw_story.captain=-1;strcpy(aw_story.name,"Synthetic");
    memset(&aw_character,0,sizeof(aw_character));aw_character.level=1;aw_character.hair=1;aw_character.valid=1;
    aw_character.current[0]=aw_character.maximum[0]=50;
    AW_StateReset();
    assert(AW_StateSet(&aw_state,AW_GLOBAL,"chargenstate",-1));
    assert(AW_StateSet(&aw_state,AW_GLOBAL,"savefiletest",7));
    assert(AW_ItemAdd(&aw_state,"gold_001",87));
    pr_strings=strings;sv.active=1;sv.num_edicts=1;sv.time=10;sv.model_precache[1]="progs/v_nord.mdl";
    svs.maxclients=1;svs.clients=&client;client.edict=&player;
    memset(&player,0,sizeof(player));player.v.health=50;player.v.movetype=MOVETYPE_WALK;
    memset(field_values,0,sizeof(field_values));
    content_ready=1;memset(content_id,7,32);loading=0;key_dest=key_game;
    strcpy(sv.name,"balmora");strcpy(sv.modelname,"maps/bm000.bsp");
}
static int ends_with(const char *text,const char *end)
{
    size_t a=strlen(text),b=strlen(end);
    return a>=b && !strcmp(text+a-b,end);
}
static long file_size(const char *path)
{
    FILE *f=fopen(path,"rb");long n;
    if(!f)return -1;
    fseek(f,0,SEEK_END);n=ftell(f);fclose(f);return n;
}

int main(int argc,char **argv)
{
    static const char *bad[]={"","a.b","../up","a/b","a\\b","a b","x:y","dh0:x","name.aws","\xe4","1234567890123456789012345"};
    char path[512],other[512];aw_save_t info;size_t i;FILE *f;
    setvbuf(stdout,NULL,_IONBF,0);
    assert(argc==2);strcpy(com_gamedir,argv[1]);
    setup();
    /* the name: letters, digits, - and _, 1 to 24 of them, in the game folder's saves/files */
    assert(AW_SaveFilePath("run-1_A",path,sizeof path));
    snprintf(other,sizeof other,"%s/saves/files/run-1_A.aws",com_gamedir);assert(!strcmp(path,other));
    assert(AW_SaveFilePath("123456789012345678901234",path,sizeof path) && ends_with(path,"/saves/files/123456789012345678901234.aws"));
    assert(!AW_SaveFilePath("run",path,8));   /* no room: refused, never cut */
    for(i=0;i<sizeof(bad)/sizeof(bad[0]);i++){
        said[0]=0;
        assert(!AW_SaveFilePath(bad[i],path,sizeof path));
        assert(!AW_SaveWriteFile(bad[i]) && strstr(said,"Save refused: a save file's name is 1 to 24 letters, digits, - and _."));
        said[0]=0;
        assert(!AW_SaveReadFile(bad[i]) && strstr(said,"Load refused: a save file's name") && !loading);
        assert(!AW_SaveFileInfo(bad[i],&info));
    }
    assert(file_size(other)<0);
    /* the round trip: saved here, the game changed, the file loaded, the saved game back */
    VectorSet(player.v.origin,123,-45,60);
    said[0]=0;
    assert(AW_SaveWriteFile("round-trip"));
    assert(AW_SaveFilePath("round-trip",path,sizeof path) && file_size(path)>12);
    snprintf(other,sizeof other,"Saved File round-trip (%ld bytes, generation 1) to %s.\n",file_size(path),path);
    assert(strstr(said,other));
    assert(!strncmp(last_save,"File round-trip written",23));
    memset(&info,0,sizeof info);
    assert(AW_SaveFileInfo("round-trip",&info) && info.profile==2 && !strcmp(info.scene,"balmora"));
    assert(info.position[0]==123 && info.position[1]==-45 && info.position[2]==60 && !strcmp(info.story.name,"Synthetic"));
    assert(!strcmp(info.label,"File round-trip"));
    /* written again: the same file, a newer generation */
    assert(AW_SaveWriteFile("round-trip") && world.sequence==2);
    assert(AW_SaveFileInfo("round-trip",&info) && info.sequence==2);
    VectorSet(player.v.origin,0,0,0);
    assert(AW_StateSet(&aw_state,AW_GLOBAL,"savefiletest",9));
    assert(AW_ItemAdd(&aw_state,"gold_001",-80));
    command[0]=0;
    assert(AW_SaveReadFile("round-trip")==1 && !strcmp(command,"map balmora\n") && loading);
    AW_SaveSpawn();
    assert(!loading && player.v.origin[0]==123 && player.v.origin[1]==-45 && player.v.origin[2]==60);
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"savefiletest")==7);
    assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87);
    /* a slot's save and the file's hold the same game: the slot reads back as the file does */
    assert(AW_SaveWrite(1));
    {
        aw_save_t slot;memset(&slot,0,sizeof slot);
        assert(AW_SaveSlotNewest(2,1,&slot)>=0 && AW_SaveFileInfo("round-trip",&info));
        assert(!strcmp(slot.scene,info.scene) && slot.position[0]==info.position[0] && slot.character.level==info.character.level);
    }
    /* refused, the current game kept: no such file, a damaged file, a write inside a script step (never queued) */
    said[0]=0;command[0]=0;
    assert(!AW_SaveReadFile("nothere") && !loading && !command[0] && strstr(said,"there is no save file"));
    assert(!AW_SaveFileInfo("nothere",&info));
    assert(AW_SaveFilePath("damaged",path,sizeof path));
    f=fopen(path,"wb");assert(f);fputs("AWS4 not a save at all",f);fclose(f);
    said[0]=0;
    assert(!AW_SaveReadFile("damaged") && !loading && !command[0] && !AW_SaveFileInfo("damaged",&info));
    stepping=1;aw_save_busy=script_step;said[0]=0;
    assert(!AW_SaveWriteFile("in-a-step") && queued_slot<0 && strstr(said,"inside a script step"));
    assert(AW_SaveFilePath("in-a-step",path,sizeof path) && file_size(path)<0);
    stepping=0;aw_save_busy=NULL;
    /* the save's own rule first: no save while flying through walls (noclip), named */
    player.v.movetype=MOVETYPE_NOCLIP;said[0]=0;
    assert(!AW_SaveWriteFile("noclip"));
    player.v.movetype=MOVETYPE_WALK;
    printf("save file ok\n");
    return 0;
}
