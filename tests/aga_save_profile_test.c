/* SPDX-License-Identifier: GPL-2.0-or-later
 * RECORDER-PLAYBACK-SAVE-NO-FOLDER-61: the real save path (aw_save.c AW_SaveWrite -> make_profile) for a character
 * whose profile folder is not there, as after a recording's or a macro's playback made on another machine (the
 * recorder loads the character's profile as it was where the recording was made, aw_save.c AW_SaveLoadBytes): the
 * folder is made, labelled, and the save is written and reads back; a folder already there keeps its label; a save
 * whose file cannot be opened is refused with a line that says so, never silently. Synthetic state only
 * (tests/test_save_profile_native.py). */
#include <assert.h>
#include <stdarg.h>
#include <sys/stat.h>
#include "aw_save.c"
void AW_CombatEquipmentStore(void){}
server_t sv;server_static_t svs;client_state_t cl;
double realtime;char com_gamedir[MAX_OSPATH];int pr_edict_size;
char *pr_strings;vec3_t vec3_origin;
static char strings_a[128]="\0progs/v_nord.mdl\0progs/future_weapon.mdl\0aw_npc";
static eval_t field_values[5];
static const char *field_names[]={"aw_hand_goal","aw_hand_state","aw_torch","aw_hand_started","aw_attack_latched"};
static edict_t player;static client_t client;
edict_t *EDICT_NUM(int n){assert(n==1);return &player;}
aw_story_t aw_story;
eval_t *GetEdictFieldValue(edict_t *p,char *name){int i;assert(p==&player);for(i=0;i<5;i++)if(!strcmp(name,field_names[i]))return &field_values[i];return NULL;}
char *ED_NewString(char *s){int i;for(i=0;i<120;i++)if(!strcmp(pr_strings+i,s))return pr_strings+i;assert(0);return NULL;}
static char line[512];
void Con_Printf(char *fmt,...){va_list a;va_start(a,fmt);vsnprintf(line,sizeof(line),fmt,a);va_end(a);}
int AW_BarrierLoad(void){return 1;}void AW_OpeningSpawn(void){}
int AW_NPCFloor(edict_t *p){return 1;}int AW_RegionContains(const float *p){return 1;}
void SV_LinkEdict(edict_t *p,qboolean b){}int AW_ReaderActive(void){return 0;}
int COM_FOpenFile(char *name,FILE **f){(void)name;*f=NULL;return -1;}
float anglemod(float a){return a;}
client_static_t cls;keydest_t key_dest=key_game;
void AW_UISubtitle(const char *a,const char *b,double t){(void)a;(void)b;(void)t;}
int AW_ModalWorldFrozen(void){return 0;}int AW_LoadingScreen(void){return 0;}int AW_PhotoModeActive(void){return 0;}
int AW_PlayerInCombat(void){return 0;}double AW_SpeechRemaining(void){return 0;}int AW_RecorderActive(void){return 0;}
static int script_export(struct aw_ledger_s *l){(void)l;return 1;}
static int ident_refresh(struct aw_ledger_s *l){(void)l;return 1;}
static int changes_export(aw_changes_t *c){return c->count;}
static int objects_export(aw_changes_t *c){return c->count;}
static int actors_export(unsigned char *out,int capacity){(void)out;(void)capacity;return 0;}

static int is_folder(const char *name)
{
    char where[512];struct stat s;
    snprintf(where,sizeof(where),"%s/saves/%s",com_gamedir,name);
    return stat(where,&s)==0 && S_ISDIR(s.st_mode);
}
static void label_of(const char *name,char *out,int capacity)
{
    char where[512];FILE *f;int n=0;
    snprintf(where,sizeof(where),"%s/saves/%s/name.txt",com_gamedir,name);
    out[0]=0;
    if((f=fopen(where,"rb"))){n=(int)fread(out,1,(size_t)capacity-1,f);fclose(f);}
    out[n>0?n:0]=0;
}
static int written(uint32_t profile,int slot)
{
    aw_save_t info;
    return newest_info(profile,slot,&info)>=0;   /* (its item table given back by newest_info) */
}
int main(int argc,char **argv){
    char text[64];uint32_t sequence;
    assert(argc==2);
    aw_race_count=aw_class_count=aw_birth_count=1;aw_part_count=2;
    strcpy(aw_races[0].id,"test_race");strcpy(aw_classes[0].id,"test_class");
    strcpy(aw_births[0].id,"test_sign");strcpy(aw_parts[0].id,"test_head");
    strcpy(aw_parts[1].id,"test_hair");aw_parts[1].kind=1;
    world.sequence=1;world.profile=2;strcpy(world.scene,"seyda");
    strcpy(aw_story.name,"Synthetic");aw_story.stage=AW_STAGE_RELEASED;aw_story.ship_disabled=1;aw_story.captain=-1;
    aw_character.level=1;aw_character.hair=1;aw_character.valid=1;aw_character.current[0]=aw_character.maximum[0]=50;
    assert(AW_StateSet(&aw_state,AW_GLOBAL,"chargenstate",-1));
    assert(AW_ItemAdd(&aw_state,"ingredient_test",1));
    strcpy(com_gamedir,argv[1]);pr_strings=strings_a;sv.active=1;sv.num_edicts=1;sv.time=10;strcpy(sv.name,"seyda");
    sv.model_precache[1]="progs/v_nord.mdl";svs.maxclients=1;svs.clients=&client;client.edict=&player;
    player.v.health=50;player.v.movetype=MOVETYPE_WALK;content_ready=1;
    aw_save_script_export=script_export;aw_save_ident_refresh=ident_refresh;aw_save_changes_export=changes_export;
    aw_save_objects_export=objects_export;aw_save_actors_export=actors_export;
    aw_save_ledger_rows=AW_LedgerRows;aw_save_ledger_encode=AW_LedgerEncode;aw_save_ledger_decode=AW_LedgerDecode;
    aw_save_journal_encode=AW_JHistEncode;aw_save_journal_decode=AW_JHistDecode;

    /* 1. a character whose folder is there (made by the test with its own label): saved, the label kept */
    assert(is_folder("p00000002"));
    assert(AW_SaveWrite(1)==1 && strstr(line,"Saved Manual 1") && written(2,1));
    label_of("p00000002",text,sizeof(text));assert(!strcmp(text,"Kept label"));
    printf("kept: %s",line);

    /* 2. a recording's character: the profile of another machine, no folder here (the recorder's load sets it so) */
    world.profile=0x00abcdefU;assert(!is_folder("p00abcdef"));
    sequence=world.sequence;line[0]=0;
    if(AW_SaveWrite(1)!=1){fprintf(stderr,"the save of a profile without its folder was not written: '%s'\n",line);return 1;}
    assert(strstr(line,"Saved Manual 1") && world.sequence==sequence+1);
    assert(is_folder("p00abcdef") && written(0x00abcdefU,1));
    label_of("p00abcdef",text,sizeof(text));assert(!strcmp(text,"Synthetic"));
    assert(strstr(AW_SaveLastOutcome(),"Manual 1 written"));
    printf("made: %s",line);
    /* and again: the folder there now, saved into the other generation */
    assert(AW_SaveWrite(1)==1 && world.sequence==sequence+2);

    /* 3. a save file that cannot be opened (the profile's place taken by a file): refused, and said */
    world.profile=9;line[0]=0;
    assert(!is_folder("p00000009"));
    assert(AW_SaveWrite(1)==0);
    if(!strstr(line,"could not be opened for writing") || !strstr(line,"previous saves retained")){
        fprintf(stderr,"the refusal was not said: '%s'\n",line);return 1;
    }
    assert(strstr(AW_SaveLastOutcome(),"could not be opened"));
    printf("refused: %s",line);
    printf("save profile folders: ok\n");
    return 0;
}
