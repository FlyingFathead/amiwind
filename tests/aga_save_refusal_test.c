/* SPDX-License-Identifier: GPL-2.0-or-later
 * SAVE-EXPORT-FAILURE-ACCEPTED-65 (the save contract's rule 4, all or nothing): the real save path (aw_save.c
 * AW_SaveWrite -> encode_world) with every export forced to fail in turn, and with rows the world change list refused
 * while an export reported success. Each time: the save is refused, the previous generation stays byte for byte, no
 * other generation is written, the generation number is as before, the actor records' copy is given back, and the
 * one console line names the part. Then a good save still works. Synthetic state only (tests/test_save_refusal_native.py). */
#include <assert.h>
#include <stdarg.h>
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
/* SAVE-REFUSED-MESSAGE-WRONG-REASON-70: a book open (the reader), and the image's view/settings.txt when SETTINGS names
 * a file (the game's own refusal line); else no file, as an image without them */
static int reader_open;
void SV_LinkEdict(edict_t *p,qboolean b){}int AW_ReaderActive(void){return reader_open;}
static char settings[512];
int COM_FOpenFile(char *name,FILE **f){
    *f=NULL;
    if(settings[0] && !strcmp(name,"view/settings.txt") && (*f=fopen(settings,"rb"))!=NULL)return 1;
    return -1;
}
float anglemod(float a){return a;}
/* AW_SaveTick's game around it (the autosave's rules are not exercised here: no autosave slots) */
client_static_t cls;keydest_t key_dest=key_game;
static char subtitle[256];
#ifdef AW_PIT_LINK
static int linked_duel;
int AW_PitOwnsInput(void){return linked_duel;}
void AW_UIHeldNotice(const char *why,double duration,double hold){
    assert(duration>=hold && hold>0);
    snprintf(subtitle,sizeof(subtitle),"%s",why);
}
int Cmd_Argc(void){assert(!linked_duel);return 1;}
char *Cmd_Argv(int i){(void)i;return "";}
int Q_atoi(char *s){return atoi(s);}
int AW_RegionSelect(const char *s,const float *p,int n){(void)s;(void)p;(void)n;assert(0);return 0;}
void IN_AWClearButtons(void){assert(0);}
void Cbuf_InsertText(char *s){(void)s;assert(0);}
int AW_SceneMapSize(const char *s,char *m,int n){(void)s;(void)m;(void)n;assert(0);return 0;}
#endif
void AW_UISubtitle(const char *a,const char *b,double t){(void)a;(void)t;snprintf(subtitle,sizeof(subtitle),"%s",b?b:"");}
int AW_ModalWorldFrozen(void){return 0;}int AW_LoadingScreen(void){return 0;}int AW_PhotoModeActive(void){return 0;}
int AW_PlayerInCombat(void){return 0;}double AW_SpeechRemaining(void){return 0;}int AW_RecorderActive(void){return 0;}
static void hand(void){memset(field_values,0,sizeof(field_values));field_values[0]._float=1;field_values[1]._float=2;
    field_values[2]._float=1;field_values[3]._float=sv.time-.2;field_values[4]._float=1;player.v.weaponframe=2;player.v.weaponmodel=1;}

/* the exports, each forced to fail when FAIL names it; NAMED: it names its part first (AW_SaveRefusePart) */
enum {NONE,SCRIPT,SCRIPT_NAMED,SCRIPT_ROW,IDENT,CHANGES,CHANGES_ROW,OBJECTS,ACTORS,ACTORS_NAMED,ACTORS_GROWN_ROW,JOURNAL,SEQUENCE,
      FIELD};
static int fail,block_tries;
static int step_busy;static int busy_hook(void){return step_busy;}   /* SAVE-INSIDE-SCRIPT-STEP-66: the host's script step */
static int script_export(struct aw_ledger_s *l){
    aw_ledger_t *x=(aw_ledger_t *)l;
    /* a kept value, and the actor records' copy the real export makes (given back by a refused save) */
    assert(AW_LedgerLocalSet(x,0,5,AW_LedgerNameHash("guardScript"),1,0,3));
    assert(AW_LedgerRecordsSet(x,(const unsigned char *)"AWAR\1\0\0\0\0\0\0\0",12));
    if(fail==SCRIPT)return 0;
    if(fail==SCRIPT_NAMED){AW_SaveRefusePart("the quest stages");return 0;}
    /* a row the list refuses (a drop's key for an object's local) while the export says all went well */
    if(fail==SCRIPT_ROW)assert(!AW_LedgerLocalSet(x,0,AW_LEDGER_PLAYER|5,AW_LedgerNameHash("guardScript"),1,0,3));
    return 1;
}
static int ident_refresh(struct aw_ledger_s *l){(void)l;return fail!=IDENT;}
static int changes_export(aw_changes_t *c){
    if(fail==CHANGES)return -1;
    if(fail==CHANGES_ROW)assert(!AW_LedgerItemLocalSet(&aw_ledger,0,0,0,1,0,0,0,1));   /* no item: refused */
    return c->count;
}
static int objects_export(aw_changes_t *c){return fail==OBJECTS?-1:c->count;}
static int actors_export(unsigned char *out,int capacity){
    (void)out;(void)capacity;
    if(fail==ACTORS)return -1;
    /* a part of the block names itself (aw_mwhost.c actors_export's ACTOR_PART): the line says which part */
    if(fail==ACTORS_NAMED){AW_SaveRefusePart("the filled soul gems");return -1;}
    /* a part short of room names itself, the block is grown and the part fits: its name must not outlive the retry;
     * the save is then refused for a row the list refused, and the line must name the row, not the gems */
    if(fail==ACTORS_GROWN_ROW){
        if(++block_tries==1){AW_SaveRefusePart("the filled soul gems");return -1;}
        assert(!AW_LedgerLocalSet(&aw_ledger,0,AW_LEDGER_PLAYER|5,AW_LedgerNameHash("guardScript"),1,0,3));
    }
    return 0;
}

static unsigned char before[AW_SAVE_MAX_BYTES],now[AW_SAVE_MAX_BYTES];
static int file_bytes(int generation,unsigned char *out){
    char filename[512];FILE *f;int n;
    assert(path(filename,sizeof(filename),world.profile,1,generation));
    if(!(f=fopen(filename,"rb")))return -1;
    n=(int)fread(out,1,AW_SAVE_MAX_BYTES,f);fclose(f);return n;
}
/* the game's 1,024 named facts as facts_kept wants them: amiwind:fact:N is N+7, from 0 to COUNT-1 */
static void facts_kept(const aw_ledger_t *l,int count){
    char id[32];int i;int32_t v;
    for(i=0;i<count;i++){sprintf(id,"amiwind:fact:%d",i);assert(AW_LedgerFact(l,id,&v) && v==i+7);}
}
static void refused_with(int how,const char *part){
    int n,m;uint32_t sequence=world.sequence;
    fail=how;line[0]=0;
    n=file_bytes(0,before);assert(n>0);
    assert(!AW_SaveWrite(1));
    m=file_bytes(0,now);
    assert(m==n && !memcmp(before,now,(size_t)n));          /* the previous generation stays, byte for byte */
    assert(file_bytes(1,now)<0);                             /* and no other generation is written */
    assert(world.sequence==sequence);                        /* the generation number as before */
    assert(!aw_ledger.records_bytes && !aw_ledger.records);  /* the actor records' copy given back */
    assert(!world.state.items.block);                        /* the game's item table is the game's alone */
    if(!strstr(line,part) || !strstr(line,"previous saves retained")){fprintf(stderr,"%d: %s\n",how,line);assert(0);}
    printf("refused %d: %s",how,line);
    fail=NONE;
}
int main(int argc,char **argv){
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
    player.v.health=50;player.v.movetype=MOVETYPE_WALK;content_ready=1;hand();
    aw_save_script_export=script_export;aw_save_ident_refresh=ident_refresh;aw_save_changes_export=changes_export;
    aw_save_objects_export=objects_export;aw_save_actors_export=actors_export;
    aw_save_ledger_rows=AW_LedgerRows;aw_save_ledger_encode=AW_LedgerEncode;aw_save_ledger_decode=AW_LedgerDecode;
    aw_save_journal_encode=AW_JHistEncode;aw_save_journal_decode=AW_JHistDecode;
#ifdef AW_PIT_LINK
    linked_duel=1;
    assert(!AW_SaveAllowed());
    quicksave();assert(!strcmp(subtitle,"Saving is disabled in the Vivec Arena mode."));
    quickload();assert(!strcmp(subtitle,"Loading is disabled in the Vivec Arena mode."));
    assert(!AW_SaveRead(2,0) && !AW_SaveLoadBytes(NULL,0,0,0));
    assert(!AW_SaveReadFile("alternate") && !loading);
    linked_duel=0;
    assert(AW_SaveAllowed());
#endif
    /* the previous generation: a good save (generation a) */
    assert(AW_SaveWrite(1) && world.sequence==2);
    refused_with(SCRIPT,"the scripts' state");
    refused_with(SCRIPT_NAMED,"the quest stages");
    refused_with(SCRIPT_ROW,"a row of the world change list");
    refused_with(IDENT,"the references' identities");
    refused_with(CHANGES,"the actors' changes");
    refused_with(CHANGES_ROW,"a row of the world change list");
    refused_with(OBJECTS,"the objects' changes");
    refused_with(ACTORS,"the actor block");
    refused_with(ACTORS_NAMED,"the filled soul gems");
    block_tries=0;refused_with(ACTORS_GROWN_ROW,"a row of the world change list");
    assert(block_tries==2 && !strstr(line,"soul gems"));   /* grown once; the stale name gone */
    /* the dated journal with entries it cannot write (past its bound) is refused, never left out */
    {int keep=aw_jhist.count;aw_jhist.count=AW_JHIST_MAX+1;refused_with(JOURNAL,"the dated journal");aw_jhist.count=keep;}
    /* every generation number used */
    {uint32_t keep=world.sequence;world.sequence=0xffffffffU;refused_with(SEQUENCE,"the generation number");world.sequence=keep;}
    /* SAVE-REFUSED-VALUE-RANGE-NIBANI-75: a value the save's codec refuses names its field, its value and its range */
    {int keep=aw_character.level;aw_character.level=0;
     refused_with(FIELD,"Save refused: the character's level 0 is out of its range 1..2147483647; previous saves retained.");
     aw_character.level=keep;}
    /* after them all, a good save writes the other generation with the next number; a health above its maximum (a drain's
     * end, a fortify's end, a script) is written, never refused (it was: "a value out of its range") */
    aw_character.current[0]=60;
    assert(AW_SaveWrite(1) && world.sequence==3 && file_bytes(1,now)>0 && strstr(line,"Saved Manual 1"));
    aw_character.current[0]=50;
    /* SAVE-INSIDE-SCRIPT-STEP-66 (the save contract, rule 6): a save asked for inside a script step is queued, not
     * taken: nothing is written and the generation number stays; the step's second half (a second ingredient, the other
     * half of a scripted transfer) happens; the settled frame's tick writes it, and the save holds the item once, with
     * the count the whole step left (2), under the next generation */
    {int n_before=file_bytes(0,before),m_before=file_bytes(1,now),n;uint32_t sequence=world.sequence;aw_save_t got;
     step_busy=1;aw_save_busy=busy_hook;line[0]=0;
     assert(AW_SaveWrite(1)==2 && AW_SaveQueued()==1 && strstr(line,"Save queued: Manual 1"));
     assert(world.sequence==sequence && file_bytes(0,now)==n_before && file_bytes(1,now)==m_before);
     AW_SaveTick();assert(AW_SaveQueued()==1 && world.sequence==sequence);          /* still busy: still waiting */
     assert(AW_ItemAdd(&aw_state,"ingredient_test",1) && AW_StateGet(&aw_state,AW_ITEM,"ingredient_test")==2);
     step_busy=0;line[0]=0;AW_SaveTick();
     assert(AW_SaveQueued()==-1 && world.sequence==sequence+1 && strstr(line,"Saved Manual 1"));
     n=file_bytes(0,now);assert(n>0 && AW_SaveDecodeChanges(now,n,&got,NULL) && got.sequence==sequence+1 &&
                                AW_StateGet(&got.state,AW_ITEM,"ingredient_test")==2);
     AW_SaveRelease(&got);
     /* the recorder's starting save and the debug snapshot refuse while busy */
     step_busy=1;{int size;uint32_t pr,sq;assert(!AW_SaveEncodeNow(&size,&pr,&sq) && strstr(line,"inside a script step"));}
     step_busy=0;aw_save_busy=NULL;}
    /* SAVE-REFUSED-MESSAGE-WRONG-REASON-70: a save the game may not take now names its own cause after the game's own
     * line (GMST sSaveGameDenied; without the image's line Morrowind.esm's words): the opening, death, noclip, the fly
     * mode, a scene's hold, a book, a load under way; never the opening's registration or a save folder to check for
     * another cause; nothing written; the quick save key shows the same line on screen (quicksave) */
    {static const struct {int how;const char *cause;} cases[]={{1,"finish the registration in the Census and Excise Office first"},
        {2,"the player is dead"},{3,"noclip is on"},{4,"fly mode is on"},{5,"a scene holds the player in place"},
        {6,"a book or a scroll is open"},{7,"a saved game is still loading"},
        /* reopened in v0.0.71: a load under way is the cause whatever else the game looks like until its spawn: the
         * quickload's fresh player edict (health 0, said "the player is dead" before), and a load from the menu
         * before any game (no server yet, the opening and the character not the loaded game's) */
        {8,"a saved game is still loading"},{9,"a saved game is still loading"}};
     int i,n_before=file_bytes(0,before),m_before=file_bytes(1,now);uint32_t sequence=world.sequence;char want[256];
     for(i=0;i<(int)(sizeof(cases)/sizeof(cases[0]));i++){
         switch(cases[i].how){
         case 1:aw_story.stage=AW_STAGE_RELEASED-1;break;
         case 2:player.v.health=0;break;
         case 3:player.v.movetype=MOVETYPE_NOCLIP;break;
         case 4:player.v.movetype=MOVETYPE_FLY;break;
         case 5:player.v.movetype=MOVETYPE_NONE;break;
         case 6:reader_open=1;break;
         case 7:loading=1;break;
         case 8:loading=1;player.v.health=0;break;
         case 9:loading=1;sv.active=0;aw_story.stage=AW_STAGE_RELEASED-1;aw_character.valid=0;player.v.health=0;break;
         }
         /* the autosave's hold and dbg save status read the same cause first (autosave_hold) */
         if(cases[i].how>=7){const char *hold=autosave_hold();
             if(!hold || strcmp(hold,cases[i].cause)){fprintf(stderr,"hold %d: %s\n",cases[i].how,hold?hold:"none");assert(0);}
             printf("hold %d: %s\n",cases[i].how,hold);}
         line[0]=subtitle[0]=0;
         assert(!AW_SaveAllowed() && !AW_SaveWrite(1));
         snprintf(want,sizeof(want),"You cannot save your game right now: %s.",cases[i].cause);
         if(!strstr(line,want)){fprintf(stderr,"denied %d: %s\n",cases[i].how,line);assert(0);}
         assert(cases[i].how==1 || !strstr(line,"registration"));
         assert(!strstr(line,"save folder") && !strstr(line,"Save unavailable"));
         printf("denied %d: %s",cases[i].how,line);
         /* the quick save key: the same line on screen */
         line[0]=subtitle[0]=0;quicksave();
         if(strcmp(subtitle,want)){fprintf(stderr,"quick %d: %s\n",cases[i].how,subtitle);assert(0);}
         aw_story.stage=AW_STAGE_RELEASED;player.v.health=50;player.v.movetype=MOVETYPE_WALK;reader_open=0;loading=0;
         sv.active=1;aw_character.valid=1;
     }
     assert(world.sequence==sequence && file_bytes(0,now)==n_before && file_bytes(1,now)==m_before);   /* nothing written */
     /* a slot out of range names itself; the game's line read from the image's view/settings.txt when it has one */
     line[0]=0;assert(!AW_SaveWrite(21) && strstr(line,"no save slot 21") && !strstr(line,"registration"));
     printf("slot: %s",line);
     {FILE *s;snprintf(settings,sizeof(settings),"%s/settings.txt",argv[1]);s=fopen(settings,"wb");assert(s);
      fputs("AWVS1\nfVanityDelay 30\nsSaveGameDenied Test: no saving now.\n",s);fclose(s);}
     denied_loaded=0;player.v.movetype=MOVETYPE_NOCLIP;line[0]=0;
     assert(!AW_SaveWrite(1) && strstr(line,"Test: no saving now: noclip is on."));
     printf("image line: %s",line);
     player.v.movetype=MOVETYPE_WALK;settings[0]=0;denied_loaded=0;
     /* and with the conditions met the save is written again */
     line[0]=0;assert(AW_SaveWrite(1)==1 && strstr(line,"Saved Manual 1"));}
    /* OUTDOOR-CREATURES-REGRESSION-66 (v0.0.79): a game whose 1,024 named facts are all in use, none of them the mark of the
     * outdoor actors' places (an earlier version's), cannot take that one: refused, every time; both generations on the disk
     * stay byte for byte and every fact it had is there with its value. One fact fewer, and the save puts the mark in the
     * last place; the save after it finds it there. Both are written and hold all 1,024 */
    {static const char *const why="the mark of the outdoor actors' places (all 1024 named facts are in use) could not be kept";
     static unsigned char other[AW_SAVE_MAX_BYTES];char id[32];int i,step,n0,n1,g;int32_t v;uint32_t first=world.sequence;
     while(aw_ledger.fact_count)assert(AW_LedgerFactDrop(&aw_ledger,aw_ledger.fact[0].id));
     for(i=0;i<AW_LEDGER_FACTS_MAX;i++){sprintf(id,"amiwind:fact:%d",i);assert(AW_LedgerFactSet(&aw_ledger,id,i+7));}
     n0=file_bytes(0,before);n1=file_bytes(1,other);assert(n0>0 && n1>0);
     for(step=0;step<3;step++){
         line[0]=subtitle[0]=0;
         if(step<2)assert(!AW_SaveWrite(1));
         else{quicksave();printf("full, the quick save key shows: %s\n",subtitle[0]?subtitle:"nothing");}
         assert(strstr(line,why) && !strncmp(last_save,"refused: ",9) && !strcmp(last_save+9,why) && world.sequence==first);
         printf("full: %s",line);
         assert(file_bytes(0,now)==n0 && !memcmp(before,now,(size_t)n0));
         assert(file_bytes(1,now)==n1 && !memcmp(other,now,(size_t)n1));
         assert(aw_ledger.fact_count==AW_LEDGER_FACTS_MAX && !AW_LedgerFact(&aw_ledger,"amiwind:places",NULL));
         facts_kept(&aw_ledger,AW_LEDGER_FACTS_MAX);
     }
     {aw_save_t got;assert(AW_SaveDecodeChanges(before,n0,&got,NULL));AW_SaveRelease(&got);
      assert(AW_SaveDecodeChanges(other,n1,&got,NULL));AW_SaveRelease(&got);}     /* and both still load */
     assert(AW_LedgerFactDrop(&aw_ledger,"amiwind:fact:1023") && aw_ledger.fact_count==AW_LEDGER_FACTS_MAX-1);
     for(step=0;step<2;step++){
         aw_save_t got;aw_changes_t back;aw_ledger_t read;
         memset(&back,0,sizeof(back));memset(&read,0,sizeof(read));back.ledger=&read;
         line[0]=0;assert(AW_SaveWrite(1)==1 && world.sequence==first+1+(uint32_t)step && strstr(line,"Saved Manual 1"));
         assert(aw_ledger.fact_count==AW_LEDGER_FACTS_MAX && AW_SaveLastWritten(&g)==1);
         i=file_bytes(g,now);assert(i>0 && AW_SaveDecodeChanges(now,i,&got,&back) && got.sequence==world.sequence);
         assert(read.fact_count==AW_LEDGER_FACTS_MAX && AW_LedgerFact(&read,"amiwind:places",&v) && v==1);
         facts_kept(&read,AW_LEDGER_FACTS_MAX-1);
         AW_SaveRelease(&got);back.ledger=NULL;AW_SaveChangesFree(&back);AW_LedgerClear(&read);
         printf("facts %d saved, save %d\n",aw_ledger.fact_count,step+1);
     }}
    puts("Every export refused in turn: no generation written, the previous kept, the part named; then saved; a save inside a script step waits for the settled frame.");
    return 0;
}
