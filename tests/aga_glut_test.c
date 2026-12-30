/* SPDX-License-Identifier: GPL-2.0-or-later
 * The voice table (engine/aga/src/aw_glut.c, NPC-GREETINGS-LIBRARY-MUTE-48), compiled natively.
 * With AW_GLUT_HOST_TEST: the pure part on a real AWGL2 file the builder made (tests/test_greeting_lut.py):
 *   aga_glut_test pure TABLE EXPECTATIONS   (tab-separated lines: find / pick / sound / expand / damaged)
 * Without it: the engine glue with the real aw_anim.c and small Quake stubs: the greet trigger's spawn step
 * (hello distance for an NPC without its own greeting, a town resident's own fields kept), the hello said with
 * its voice or quiet when the build lacks the file, the conversation greeting with the speaker's defines filled,
 * the barks through the table and the previous method with aw_npc_voice_lut 0:
 *   aga_glut_test glue TABLE PRESENT_HEX16[,..] */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef AW_GLUT_HOST_TEST
#include "aw_glut.h"

static unsigned char *slurp(const char *path,long *size) {
    FILE *f=fopen(path,"rb");unsigned char *d;
    assert(f);fseek(f,0,SEEK_END);*size=ftell(f);fseek(f,0,SEEK_SET);
    d=(unsigned char *)malloc((size_t)*size);assert(d);
    assert((long)fread(d,1,(size_t)*size,f)==*size);fclose(f);
    return d;
}
static int topic_of(const char *name) {
    static const char *const names[]={"hello","idle","intruder","thief","hit","attack","flee","alarm","greeting"};
    int i;for(i=0;i<AW_GLUT_TOPICS;i++)if(!strcmp(names[i],name))return i;
    assert(0);return -1;
}
int main(int argc,char **argv) {
    long size,resident;unsigned char *data;aw_glut_t g;char line[2048];FILE *x;int checks=0;
    assert(argc==4 && !strcmp(argv[1],"pure"));
    data=slurp(argv[2],&size);
    resident=AW_GlutResidentSize(data,size);
    assert(resident>AW_GLUT_HEADER && resident<size);
    assert(AW_GlutOpen(&g,data,resident,size));
    /* a truncated resident part, or one past the file, is refused */
    {aw_glut_t bad;assert(!AW_GlutOpen(&bad,data,resident-4,size));assert(!AW_GlutOpen(&bad,data,resident,size+4));}
    /* the sound events (VOICE-COVERAGE-58): every one resolves inside its table part, names are unique, found
     * case-insensitively; the argument picks the class, size or school and is clamped */
    {int i,j,kind,index;
     for(i=0;i<AW_SOUND_EVENTS;i++){
         assert(AW_SoundEventFind(aw_sound_events[i].name)==i);
         for(j=0;j<i;j++)assert(strcmp(aw_sound_events[i].name,aw_sound_events[j].name));
         for(j=-1;j<=aw_sound_events[i].args;j++){
             assert(AW_SoundEventResolve(i,j,&kind,&index));
             if(kind==AW_SEK_SLOT)assert(index>=0 && index<AW_SLOTS);
             else if(kind==AW_SEK_CREATURE)assert(index>=0 && index<AW_SNDG_MOMENTS);
             else assert(index>=0 && index<AW_GLUT_GREETING);
         }
     }
     assert(AW_SoundEventFind("BowShoot")==AW_SE_BOW_SHOOT && AW_SoundEventFind("bow")==-1 && AW_SoundEventFind(NULL)==-1);
     assert(!AW_SoundEventResolve(AW_SOUND_EVENTS,0,&kind,&index) && !AW_SoundEventResolve(-1,0,&kind,&index));
     AW_SoundEventResolve(AW_SE_CAST,-1,&kind,&index);assert(kind==AW_SEK_SLOT && index==AW_SLOT_DESTRUCTION_CAST);
     AW_SoundEventResolve(AW_SE_SPELL_HIT,5,&kind,&index);assert(index==AW_SLOT_RESTORATION_HIT);
     AW_SoundEventResolve(AW_SE_SPELL_FAIL,0,&kind,&index);assert(index==AW_SLOT_ALTERATION_FAIL);
     AW_SoundEventResolve(AW_SE_BLOCK,2,&kind,&index);assert(index==AW_SLOT_HEAVY_ARMOR_HIT);
     AW_SoundEventResolve(AW_SE_ARMOR_HIT,9,&kind,&index);assert(index==AW_SLOT_HEAVY_ARMOR_HIT);
     AW_SoundEventResolve(AW_SE_DEATH,-1,&kind,&index);assert(index==AW_SLOT_BODY_FALL_MEDIUM);
     AW_SoundEventResolve(AW_SE_PAIN,-1,&kind,&index);assert(kind==AW_SEK_PLAYER_VOICE && index==AW_GLUT_HIT);
     AW_SoundEventResolve(AW_SE_CREATURE_ATTACK,-1,&kind,&index);assert(kind==AW_SEK_CREATURE && index==AW_SNDG_ROAR);
     /* this table's swish slot resolves to a sound when the fixture has it */
     AW_SoundEventResolve(AW_SE_SWISH,-1,&kind,&index);assert(AW_GlutSlotSound(&g,index)>=-1);}
    x=fopen(argv[3],"r");assert(x);
    while(fgets(line,sizeof(line),x)){
        char *f[8];int n=0;char *p=strtok(line,"\t\n");
        while(p && n<8){f[n++]=p;p=strtok(NULL,"\t\n");}
        if(!n)continue;
        if(!strcmp(f[0],"find")){
            assert(n==3);
            if(AW_GlutFind(&g,f[1])!=atoi(f[2])){fprintf(stderr,"find %s: %d, want %s\n",f[1],AW_GlutFind(&g,f[1]),f[2]);return 1;}
        }else if(!strcmp(f[0],"hello")){
            assert(n==3 && AW_GlutHelloDistance(&g,AW_GlutFind(&g,f[1]))==atoi(f[2]));
        }else if(!strcmp(f[0],"mult")){         /* mult M: the header's iGreetDistanceMultiplier; a Hello in Quake units */
            int m=atoi(f[1]);
            assert(n==2);
            if(AW_GlutGreetMultiplier(&g)!=m){fprintf(stderr,"mult: %d, want %d\n",AW_GlutGreetMultiplier(&g),m);return 1;}
            assert(AW_GlutHelloUnits(&g,30)==30*m*0.25f && AW_GlutHelloUnits(&g,0)==0 && AW_GlutHelloUnits(&g,-1)<0);
        }else if(!strcmp(f[0],"pick")){
            aw_glut_state_t s;int got;
            assert(n==8);
            s.talked=atoi(f[3]);s.random100=atoi(f[4]);s.speaker_health_percent=atoi(f[5]);
            s.player_health_percent=atoi(f[6]);s.player_health=s.player_health_percent;
            got=AW_GlutPick(&g,AW_GlutFind(&g,f[1]),topic_of(f[2]),&s,0,0);
            if(got!=atoi(f[7])){fprintf(stderr,"pick %s %s talked %s r %s hp %s: %d, want %s\n",f[1],f[2],f[3],f[4],f[5],got,f[7]);return 1;}
            /* the picked entry is one of the topic's candidates, which come in the original's (entry) order */
            if(got>=0){int all[256],m=AW_GlutCandidates(&g,AW_GlutFind(&g,f[1]),topic_of(f[2]),all,256),k,in=0;
                for(k=0;k<m;k++){if(all[k]==got)in=1;assert(!k || all[k]>all[k-1]);}
                assert(in);}
            /* the random-pick option returns one of the entries that hold, never one that does not */
            if(got>=0){int k;for(k=0;k<8;k++){int r=AW_GlutPick(&g,AW_GlutFind(&g,f[1]),topic_of(f[2]),&s,1,k);assert(r>=0);}}
        }else if(!strcmp(f[0],"sound")){
            unsigned char h[8];char hex[17];int k;
            assert(n==3);
            if(!strcmp(f[2],"-"))assert(!AW_GlutSound(&g,atoi(f[1]),h));
            else{assert(AW_GlutSound(&g,atoi(f[1]),h));for(k=0;k<8;k++)sprintf(hex+2*k,"%02x",h[k]);assert(!strcmp(hex,f[2]));}
        }else if(!strcmp(f[0],"creature")){     /* creature ID ROW [S0,..,S7] (Sounds index, -1 none) */
            int row=AW_GlutCreatureFind(&g,f[1]),k;
            assert(n==3 || n==4);
            if(row!=atoi(f[2])){fprintf(stderr,"creature %s: %d, want %s\n",f[1],row,f[2]);return 1;}
            if(n==4){char *s=f[3];for(k=0;k<AW_SNDG_MOMENTS;k++){int want=(int)strtol(s,&s,10);
                if(AW_GlutCreatureSound(&g,row,k)!=want){fprintf(stderr,"creature %s moment %d: %d, want %d\n",f[1],k,AW_GlutCreatureSound(&g,row,k),want);return 1;}
                if(*s==',')s++;}}
            assert(AW_GlutCreatureSound(&g,row,AW_SNDG_MOMENTS)==-1 && AW_GlutCreatureSound(&g,-1,0)==-1);
        }else if(!strcmp(f[0],"slot")){         /* slot N INDEX PATH|- */
            char path[AW_GLUT_POOL_PATH];int got=AW_GlutSlotSound(&g,atoi(f[1]));
            assert(n==4);
            if(got!=atoi(f[2])){fprintf(stderr,"slot %s: %d, want %s\n",f[1],got,f[2]);return 1;}
            if(got>=0){assert(AW_GlutPoolPath(&g,got,path,sizeof(path)));assert(!strcmp(path,f[3]));}
            assert(!AW_GlutPoolPath(&g,got>=0?got:0,path,AW_GLUT_POOL_PATH-1));
        }else if(!strcmp(f[0],"slen")){         /* slen SOUND CENTIS MAPPED */
            assert(n==4);
            if(AW_GlutSoundLength(&g,atoi(f[1]))!=atoi(f[2]) || AW_GlutSoundMapped(&g,atoi(f[1]))!=atoi(f[3])){
                fprintf(stderr,"slen %s: %d %d\n",f[1],AW_GlutSoundLength(&g,atoi(f[1])),AW_GlutSoundMapped(&g,atoi(f[1])));return 1;}
        }else if(!strcmp(f[0],"soun")){         /* soun INDEX HEX CENTIS VOLUME MAPPED NEAR FAR */
            aw_glut_soun_t s;char hex[17];int k;
            assert(n==8 && AW_GlutSoun(&g,atoi(f[1]),&s));
            for(k=0;k<8;k++)sprintf(hex+2*k,"%02x",s.hash[k]);
            {char got[96];
             sprintf(got,"%s %u %u %u",hex,(unsigned)s.centis,(unsigned)s.volume,(unsigned)s.mapped);
             if(strcmp(hex,f[2]) || s.centis!=atoi(f[3]) || s.volume!=atoi(f[4]) || s.mapped!=atoi(f[5]) ||
                s.near_units!=atoi(f[6]) || s.far_units!=atoi(f[7])){fprintf(stderr,"soun %s: %s %u %u\n",f[1],got,s.near_units,s.far_units);return 1;}}
            assert(!AW_GlutSoun(&g,(int)g.souns,&s) && !AW_GlutSoun(&g,-1,&s));
        }else if(!strcmp(f[0],"expand")){
            char out[512];
            assert(n==5);
            AW_GlutExpand(&g,AW_GlutFind(&g,f[1]),f[2],f[3],out,sizeof(out));
            if(strcmp(out,f[4])){fprintf(stderr,"expand: '%s', want '%s'\n",out,f[4]);return 1;}
            AW_GlutExpand(&g,AW_GlutFind(&g,f[1]),f[2],f[3],out,8);assert(strlen(out)==7);   /* capacity kept */
        }else assert(0);
        checks++;
    }
    fclose(x);
    /* a table of an older build (its u16 at 66 was 0, MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68): it opens, has no
     * multiplier and so no Hello in units: the engine keeps the distances it baked */
    {unsigned char *old=(unsigned char *)malloc((size_t)size);aw_glut_t o;
     assert(old);memcpy(old,data,(size_t)size);old[66]=old[67]=0;
     assert(AW_GlutOpen(&o,old,resident,size) && AW_GlutGreetMultiplier(&o)==0 && AW_GlutHelloUnits(&o,30)<0);
     assert(o.npcs==g.npcs && AW_GlutHelloDistance(&o,0)==AW_GlutHelloDistance(&g,0));
     free(old);}
    assert(AW_GlutFind(&g,"nobody")==-1 && AW_GlutFind(&g,"")==-1 && AW_GlutFind(&g,NULL)==-1);
    /* the shown greeting and the voice table's line of the same INFO (VOICE-COVERAGE-58): the link marks,
       pseudo-asterisks, spacing and letter case do not count; another line or an empty one never matches */
    assert(AW_GlutSameLine("I am %Name, a %Class of the @Mages Guild#.","I am %Name, a %Class of the Mages Guild."));
    assert(AW_GlutSameLine("What do you want, %PCRace?","what do  you want %pcrace"));
    assert(AW_GlutSameLine("Ask about @Vivec*#.","Ask about Vivec."));
    assert(!AW_GlutSameLine("What do you want?","What do you want, %PCRace?"));
    assert(!AW_GlutSameLine("","") && !AW_GlutSameLine("...","!") && !AW_GlutSameLine(NULL,"x"));
    assert(AW_GlutSameLine("Ser\xe9na.","ser\xe9na") && !AW_GlutSameLine("Ser\xe9na.","Ser\xc9na."));
    {int none[4];assert(AW_GlutCandidates(&g,-1,AW_GLUT_GREETING,none,4)==0 && AW_GlutCandidates(&g,0,AW_GLUT_TOPICS,none,4)==0);}
    printf("%d checks\n",checks);
    free(data);
    return 0;
}
#else
#include "quakedef.h"
#include "aw_anim.h"
#include "aw_combat.h"
#include "aw_glut.h"

server_t sv;server_static_t svs;client_static_t cls;client_state_t cl;
char *pr_strings;double realtime;
void (*aw_combat_voice)(edict_t *,int);
int (*aw_combat_sound_warm)(const char *path);
int (*aw_combat_sound_event)(int event,edict_t *e,int arg,char *what);   /* aw_combat.c's; AW_GlutInit sets it */
static char strings[4096];static int string_at=1;
static edict_t edicts[6];
static struct {eval_t source,voice,hello,reset,duration,manual,netname;} fields[6];
static const char *table_path,*present;
static int played,precached_ok;static char last_sound[64];
static sfx_t sample;static sfxcache_t cache={11025,0,11025,1,0,{0}};
static cvar_t *lut_cvar,*steps_cvar;
void Cmd_AddCommand(char *name,xcommand_t f){(void)name;(void)f;}
float Cvar_VariableValue(char *name){(void)name;return 0;}
void Cvar_SetValue(char *name,float v){(void)name;(void)v;}
int Cmd_Argc(void){return 1;}
char *Cmd_Argv(int i){(void)i;return "";}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
const aw_fighter_t *AW_CombatPlayer(void){return NULL;}
/* the player's race and sex (aw_character.c) and the player voice file the builder writes */
#include "aw_character.h"
aw_character_t aw_character;aw_race_t aw_races[16];int aw_race_count;
static const char *player_file;
static int pit_subtitles;
void AW_UIArenaSubtitle(const char *who,const char *line,double duration){
    assert(!strcmp(who,pit_subtitles?"Rival":"You") && !strcmp(line,"Die!") && duration>0);
    pit_subtitles++;
}

static int add_string(const char *s){int at=string_at;strcpy(strings+at,s);string_at+=(int)strlen(s)+1;return at;}
void Cvar_RegisterVariable(cvar_t *c){c->value=(float)atof(c->string);if(!strcmp(c->name,"aw_npc_voice_lut"))lut_cvar=c;if(!strcmp(c->name,"aw_player_footsteps"))steps_cvar=c;}
int Hunk_LowMark(void){return 0;}
void Hunk_FreeToLowMark(int m){(void)m;}
byte *COM_LoadHunkFile(char *p){(void)p;return NULL;}
model_t *Mod_FindName(char *n){(void)n;return NULL;}
model_t *Mod_ForName(char *n,qboolean crash){(void)n;(void)crash;return NULL;}
void *Cache_Check(cache_user_t *c){(void)c;return NULL;}
void Cache_Free(cache_user_t *c){(void)c;}
void Con_Printf(char *f,...){(void)f;}
void Con_DPrintf(char *f,...){(void)f;}
void Sys_Error(char *f,...){(void)f;abort();}
int AW_CombatHealthPercent(edict_t *e){(void)e;return -1;}
/* since v0.0.74 the speaker's own (aw_actorhealth.c: its fight's, else its record's): none here, whole */
int AW_ActorHealthPercent(edict_t *e);
int AW_ActorHealthPercent(edict_t *e){(void)e;return -1;}
int AW_MwscriptActorFaction(const char *record,char *out,int capacity){(void)record;(void)capacity;out[0]=0;return 0;}
int AW_MwscriptNpcRank(edict_t *e){(void)e;return -1;}
void AW_ExpandDialogue(char *out,int capacity,const char *source){
    /* the player's defines: only %PCName here */
    const char *p=strstr(source,"%PCName");
    if(!p){strncpy(out,source,(size_t)capacity-1);out[capacity-1]=0;return;}
    snprintf(out,(size_t)capacity,"%.*sNerevar%s",(int)(p-source),source,p+7);
}
/* the one-pass fill (aw_textdef.c, linked with AW_TEXTDEF_HOST_TEST): the player's values, only the name here */
void AW_TextDefinesPlayer(aw_textdef_values_t *v){memset(v,0,sizeof(*v));v->pc_name="Nerevar";v->pc_race="Dark Elf";}
int COM_FOpenFile(char *p,FILE **f){
    char hex[17];
    *f=NULL;
    if(!strcmp(p,"npc-voice-player.txt") && player_file){long n;*f=fopen(player_file,"rb");if(!*f)return -1;fseek(*f,0,SEEK_END);n=ftell(*f);fseek(*f,0,SEEK_SET);return (int)n;}
    if(!strcmp(p,"npc-voices.lut")){long n;*f=fopen(table_path,"rb");if(!*f)return -1;fseek(*f,0,SEEK_END);n=ftell(*f);fseek(*f,0,SEEK_SET);return (int)n;}
    if(!strncmp(p,"sound/pool/a",12) && strlen(p)==32){
        memcpy(hex,p+12,16);hex[16]=0;
        if(strstr(present,hex)){*f=tmpfile();return 2048;}
    }
    return -1;
}
int SV_PointContents(vec3_t p){(void)p;return CONTENTS_EMPTY;}
trace_t SV_Move(vec3_t a,vec3_t mi,vec3_t ma,vec3_t b,int t,edict_t *e){trace_t x;(void)a;(void)mi;(void)ma;(void)b;(void)t;(void)e;memset(&x,0,sizeof(x));x.fraction=1;return x;}
void SV_StartSound(edict_t *e,int c,char *s,int v,float a){(void)e;(void)c;(void)s;(void)v;(void)a;}
static int last_channel;
void S_StartSound(int e,int c,sfx_t *s,vec3_t o,float v,float a){(void)o;(void)v;(void)a;assert((c==2 || c==4) && s==&sample && e>=1);last_channel=c;played++;}
edict_t *AW_NPCTargetReach(edict_t *p,vec3_t angles,float reach){(void)p;(void)angles;(void)reach;return NULL;}
int Q_atoi(char *s){return atoi(s);}
sfx_t *S_PrecacheSound(char *s){strcpy(last_sound,s);precached_ok++;return &sample;}
sfxcache_t *S_LoadSound(sfx_t *s){(void)s;return &cache;}
edict_t *EDICT_NUM(int n){assert(n>=0 && n<6);return &edicts[n];}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-edicts);}
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    int n=NUM_FOR_EDICT(e);
    if(!strcmp(name,"aw_source_id"))return &fields[n].source;
    if(!strcmp(name,"aw_voice"))return &fields[n].voice;
    if(!strcmp(name,"aw_hello_distance"))return &fields[n].hello;
    if(!strcmp(name,"aw_hello_reset"))return &fields[n].reset;
    if(!strcmp(name,"aw_greet_duration"))return &fields[n].duration;
    if(!strcmp(name,"aw_manual_count"))return &fields[n].manual;
    return NULL;
}
static void actor(int n,const char *id,const char *name,const char *voice,float hello){
    memset(&edicts[n],0,sizeof(edicts[n]));memset(&fields[n],0,sizeof(fields[n]));
    fields[n].source.string=id?add_string(id):0;
    fields[n].voice.string=voice?add_string(voice):0;
    fields[n].hello._float=hello;
    edicts[n].v.netname=add_string(name);
    edicts[n].v.health=100;
}
/* the script host's hook (aw_mwhost.c spawn_hello): the Hello of the record a script changed, -1 none */
static int live_edict=-1,live_value=-1;
static int live_hello(edict_t *e){return NUM_FOR_EDICT(e)==live_edict?live_value:-1;}
int main(int argc,char **argv){
    char text[512];int before;
    assert(argc==6 && !strcmp(argv[1],"glue"));
    player_file=argv[5];
    table_path=argv[2];present=argv[3];
    pr_strings=strings;cls.state=ca_connected;svs.maxclients=1;
    edicts[1].v.health=100;edicts[1].v.max_health=100;
    AW_AnimInit();AW_GlutInit();assert(lut_cvar && lut_cvar->value==1);
    actor(2,"Dunmer_M","Dral",NULL,0);                 /* a library actor: no greeting fields of its own */
    actor(3,"dunmer_f","Dralasa",NULL,0);              /* its hello voice is not in this build's voice pool */
    actor(4,"mage","Edwinna","npc/a_town.wav",30);     /* a town resident with its own hello */
    actor(5,"nobody","Ghost",NULL,0);
    /* spawn (QC aw_npc -> aw_glut_prep): the hello distance from the table; a resident keeps its own */
    assert(AW_GlutPrep(&edicts[2]) && fields[2].hello._float==45 && fields[2].reset._float==128 && fields[2].duration._float==4);
    assert(AW_GlutPrep(&edicts[4]) && fields[4].hello._float==30 && fields[4].reset._float==0);
    assert(!AW_GlutPrep(&edicts[5]) && fields[5].hello._float==0);
    assert(AW_GlutNpcOf(&edicts[2])>=0 && AW_GlutNpcOf(&edicts[2])==AW_GlutNpcOf(&edicts[2]));   /* cached */
    /* the greet trigger's hello (QC aw_greet -> aw_glut_say): the line, its voice */
    before=played;
    assert(AW_GlutSay(&edicts[2],AW_GLUT_HELLO,0) && !strcmp(AW_GlutText(),"Outlander.") && played==before+1);
    /* the voice file is missing from the pool: the line is shown, nothing plays (base disposition 50 < 60) */
    before=played;
    assert(AW_GlutSay(&edicts[3],AW_GLUT_HELLO,0) && !strcmp(AW_GlutText(),"Hmph.") && played==before);
    assert(!AW_GlutSay(&edicts[5],AW_GLUT_HELLO,0) && !strcmp(AW_GlutText(),""));
    /* the conversation greeting: the journal line is closed at the start; the speaker's and player's defines */
    assert(AW_GlutConverse(&edicts[4],0,text,sizeof(text)) && !strcmp(text,"I am Edwinna, a Mage of the Mages Guild."));
    assert(AW_GlutConverse(&edicts[2],0,text,sizeof(text)) && !strcmp(text,"What do you want, Dark Elf?"));
    /* barks through the table (a town resident too): Attack always said, its file present */
    realtime=10;before=played;
    assert(AW_VoiceSay(&edicts[4],AW_VOICE_ATTACK_LINE,10000) && played==before+1);
    assert(!strncmp(last_sound,"pool/a",6));
    realtime=20;
    /* the conversation greeting's voice follows the shown greeting (VOICE-COVERAGE-58): the mage's shown line (with
       the dialogue table's link marks) is its voiced Greeting 1 INFO; the Dunmer's shown line is an INFO with no
       voice: silent, as in the original; a line the voice table lacks: the table's own pick (the previous method) */
    before=played;
    assert(AW_GlutGreetVoice(&edicts[4],"I am \001\015, a \001\011 of the @\001\004#.") && played==before+1);
    realtime=30;before=played;
    assert(!AW_GlutGreetVoice(&edicts[2],"What do you want, \001\007?") && played==before);
    assert(AW_GlutGreetVoice(&edicts[4],"A line of another table.") && played==before+1);
    realtime=40;before=played;
    assert(!AW_GlutGreetVoice(&edicts[5],"Hello.") && !AW_GlutGreetVoice(&edicts[4],NULL) && played==before);
    /* aw_npc_voice_lut 0: the previous method (the model's own lines; these models have none) */
    lut_cvar->value=0;before=played;
    assert(AW_GlutNpcOf(&edicts[2])<0 && !AW_VoiceSay(&edicts[2],AW_VOICE_ATTACK_LINE,10000) && played==before);
    assert(!AW_GlutSay(&edicts[2],AW_GLUT_HELLO,0));
    lut_cvar->value=1;
    /* a new level reuses the edict number for another record: the cache follows the record id */
    actor(2,"breton_m","Jean",NULL,0);
    assert(AW_GlutPrep(&edicts[2]) && AW_GlutSay(&edicts[2],AW_GLUT_HELLO,0) && !strcmp(AW_GlutText(),"Hello."));
    /* an Orc whose record id has accented letters (NPC-VOICE-NONASCII-IDS-48): the entity text carries the id in
       Windows-1252 bytes, the table holds the same bytes, so the spawn step finds its row */
    actor(3,"at\xfalg gro-larg\xfam","Atulg gro-Largum",NULL,0);
    assert(AW_GlutNpcOf(&edicts[3])>=0 && AW_GlutPrep(&edicts[3]));
    actor(3,"yat\xfar gro-shak","Yatur gro-Shak",NULL,0);
    assert(AW_GlutNpcOf(&edicts[3])>=0 && AW_GlutPrep(&edicts[3]));
    /* a creature's sound generator moment through the animation hook (CREATURE-ANIM-SOUND-54): the rat's moan as
       the pool name the mixer takes (argv[4], "-" when the build lacks the file); a record not in the table has none */
    {char path[40];
     actor(3,"RAT","Rat",NULL,0);
     assert(aw_creature_sound);
     if(!strcmp(argv[4],"-"))assert(!aw_creature_sound(&edicts[3],AW_SNDG_MOAN,path,sizeof(path)));
     else{assert(aw_creature_sound(&edicts[3],AW_SNDG_MOAN,path,sizeof(path)));
          if(strcmp(path,argv[4])){fprintf(stderr,"creature moan %s, want %s\n",path,argv[4]);return 1;}}
     actor(3,"no_such_creature","Ghost",NULL,0);
     assert(!aw_creature_sound(&edicts[3],AW_SNDG_MOAN,path,sizeof(path)));}
    /* the player's step sound by boots class and water (PLAYER-FOOTSTEPS-NONE-58), off by default and saved */
    assert(AW_GlutPlayerStepSlot(0,AW_ANIM_DRY,0)==AW_SLOT_FOOT_BARE_LEFT && AW_GlutPlayerStepSlot(3,AW_ANIM_DRY,1)==AW_SLOT_FOOT_HEAVY_RIGHT);
    assert(AW_GlutPlayerStepSlot(1,AW_ANIM_DRY,0)==AW_SLOT_FOOT_LIGHT_LEFT && AW_GlutPlayerStepSlot(2,AW_ANIM_DRY,1)==AW_SLOT_FOOT_MED_RIGHT);
    assert(AW_GlutPlayerStepSlot(2,AW_ANIM_WADE,0)==AW_SLOT_FOOT_WATER_LEFT && AW_GlutPlayerStepSlot(1,AW_ANIM_SWIMMING,1)==AW_SLOT_SWIM_RIGHT);
    assert(AW_GlutPlayerStepSlot(9,AW_ANIM_DRY,0)==AW_SLOT_FOOT_BARE_LEFT);
    assert(steps_cvar && steps_cvar->value==0 && steps_cvar->archive);
    /* the player's pain line (COMBAT-VOICES-SILENT-33): a Breton man says a Breton man's Hit line, a race without a
       line in the file has none */
    strcpy(aw_races[0].id,"Breton");strcpy(aw_races[1].id,"Khajiit");aw_race_count=2;
    aw_character.race=0;aw_character.female=0;
    actor(2,"breton_m","Jean",NULL,0);
    assert(AW_GlutNpcOf(&edicts[1])>=0 && AW_GlutNpcOf(&edicts[1])==AW_GlutNpcOf(&edicts[2]));
    aw_character.race=1;assert(AW_GlutNpcOf(&edicts[1])<0);
    /* THE SOUND EVENT HOOK (VOICE-COVERAGE-58): a voice event speaks the NPC's line on the voice channel; pain is the
       player's own line; a slot event sounds on the body channel when the build has its file; a creature event plays
       its generator moment; the wrong speaker or a bad event cannot run */
    {char what[96];
     actor(4,"mage","Edwinna","npc/a_town.wav",30);
     realtime=100;before=played;
     assert(AW_SoundEvent(AW_SE_ATTACK,&edicts[4],-1,what)==1 && played==before+1 && last_channel==2);
     assert(!strncmp(what,"pool/a",6));
     realtime=200;
     assert(AW_SoundEvent(AW_SE_ATTACK,&edicts[5],-1,what)==-1 && !strcmp(what,"not an NPC of the voice table"));
     aw_character.race=0;realtime=300;before=played;
     assert(AW_SoundEvent(AW_SE_PAIN,&edicts[4],-1,what)>=0);          /* the player's line, whoever is aimed at */
     assert(AW_SoundEvent(-1,&edicts[4],-1,what)==-1 && AW_SoundEvent(AW_SOUND_EVENTS,NULL,0,what)==-1);
     before=played;
     {int r=AW_SoundEvent(AW_SE_SWISH,&edicts[4],-1,what);
      /* the fixture's swish is converted only when its file is in this build's pool */
      assert(r==1?played==before+1 && last_channel==4:r==0 && played==before);}
     before=played;
     assert(AW_SoundEvent(AW_SE_MISS,&edicts[4],-1,what)==0 && !strcmp(what,"no sound mapped for it") && played==before);
     actor(3,"RAT","Rat",NULL,0);before=played;
     {int r=AW_SoundEvent(AW_SE_MOAN,&edicts[3],-1,what);
      assert(strcmp(argv[4],"-")?r==1 && played==before+1 && last_channel==2 && !strcmp(what,argv[4]):r==0);}
     assert(AW_SoundEvent(AW_SE_ROAR,&edicts[4],-1,what)==-1);         /* an NPC is not a creature */
     cls.state=ca_disconnected;assert(AW_SoundEvent(AW_SE_SWISH,&edicts[4],-1,what)==-1);cls.state=ca_connected;}
    /* THE LIVE HELLO (MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68, aw_glut.h). An idle line needs a Hello as it is now (OpenMW
     * 0.53 actors.cpp playIdleDialogue 432): imperial_m's record has Hello 0, its greeting distance is 0 and it says no
     * idle line; breton_m (Hello 30, 45 Quake units) says its own (the same unconditional line). Before v0.0.76 both
     * spoke. A SetHello 30 (AW_GlutHelloSet, as the script host calls it) makes imperial_m greet from 45 (30 x the
     * header's multiplier 6 x 0.25: world.qc aw_npc_idle greets inside aw_hello_distance) and speak; a SetHello 0
     * leaves it no greeting (aw_npc_idle greets only above 0) and no idle line; a raised Hello greets from farther. The
     * other barks keep their own rules: a Hello-0 actor still shouts in a fight. */
    actor(2,"breton_m","Jean",NULL,0);actor(3,"imperial_m","Marcus",NULL,0);
    assert(AW_GlutPrep(&edicts[2]) && fields[2].hello._float==45 && AW_GlutPrep(&edicts[3]) && fields[3].hello._float==0);
    realtime=500;before=played;
    assert(AW_VoiceSay(&edicts[2],AW_VOICE_IDLE_LINE,10000) && played==before+1);
    assert(!AW_VoiceSay(&edicts[3],AW_VOICE_IDLE_LINE,10000) && played==before+1);
    assert(AW_GlutHelloSet(&edicts[3],30) && fields[3].hello._float==45);
    realtime=510;assert(AW_VoiceSay(&edicts[3],AW_VOICE_IDLE_LINE,10000) && played==before+2);
    assert(AW_GlutHelloSet(&edicts[3],0) && fields[3].hello._float==0);
    realtime=520;assert(!AW_VoiceSay(&edicts[3],AW_VOICE_IDLE_LINE,10000) && played==before+2);
    realtime=530;assert(AW_VoiceSay(&edicts[3],AW_VOICE_ATTACK_LINE,10000) && played==before+3);
    assert(AW_GlutHelloSet(&edicts[2],100) && fields[2].hello._float==150);
    /* an actor the table does not know keeps what it has */
    fields[5].hello._float=7;assert(!AW_GlutHelloSet(&edicts[5],30) && fields[5].hello._float==7);
    /* at spawn (QC aw_npc -> aw_glut_prep) an actor whose record a script changed takes that record's Hello: 60 ->
     * 90; a town resident's own greeting too (its record's Hello is the one the engine reads, as in the original);
     * without a changed record (-1) the table's or its own as before */
    aw_glut_live_hello=live_hello;
    live_edict=3;live_value=60;actor(3,"imperial_m","Marcus",NULL,0);
    assert(AW_GlutPrep(&edicts[3]) && fields[3].hello._float==90 && fields[3].reset._float==128);
    live_value=-1;actor(3,"imperial_m","Marcus",NULL,0);assert(AW_GlutPrep(&edicts[3]) && fields[3].hello._float==0);
    live_edict=4;live_value=0;actor(4,"mage","Edwinna","npc/a_town.wav",30);
    assert(AW_GlutPrep(&edicts[4]) && fields[4].hello._float==0);
    live_edict=-1;actor(4,"mage","Edwinna","npc/a_town.wav",30);assert(AW_GlutPrep(&edicts[4]) && fields[4].hello._float==30);
    aw_glut_live_hello=NULL;
    /* Pit voice and matching subtitle on both ends. The remote actor has a different
     * NPC record and the receiving player has a different race. Neither chooses the line. */
    {unsigned short v[2],bad[2];char heard[64];int next;
     aw_character.race=0;aw_character.female=0;
     realtime=700;before=played;
     srand(17);next=rand();srand(17);
     assert(AW_GlutPitPick(7,v) && v[0]==0 && AW_GlutPitPlay(&edicts[1],v));
     strcpy(heard,last_sound);
     assert(played==before+1 && pit_subtitles==1 && last_channel==2);
     assert(!AW_GlutPitPlay(&edicts[1],v));    /* already speaking */
     aw_character.female=1;
     assert(!AW_GlutPitPick(8,bad) && !AW_GlutPitPlay(&edicts[1],v));
     aw_character.race=1;realtime=720;
     assert(!AW_GlutPitPick(8,bad) && AW_GlutPitPlay(&edicts[3],v));
     assert(!strcmp(heard,last_sound) && last_channel==2 && rand()==next);
     realtime=740;bad[0]=0;bad[1]=65535;
     assert(!AW_GlutPitPlay(&edicts[3],bad));
     bad[0]=65535;bad[1]=v[1];assert(!AW_GlutPitPlay(&edicts[3],bad));
     bad[0]=1;assert(!AW_GlutPitPlay(&edicts[3],bad));
     lut_cvar->value=0;assert(!AW_GlutPitPlay(&edicts[3],v));
     assert(played==before+2 && pit_subtitles==2);}
    printf("glue ok\n");
    return 0;
}
#endif
