/* SPDX-License-Identifier: GPL-2.0-or-later
 * The console's save and load commands (aw_savecmd.c, aw_savecmd_rules.c, aw_saveslot.h; DBG-SAVE-LOAD-CONSOLE-75),
 * natively: the slot files are the ones the save writer used before (the old path formula, every slot and generation);
 * a slot from its number or label; the manual slot dbg savegame takes; the fixed lines; and the four commands against
 * a stand-in of the save layer (aw_save.c's own writer and reader are tested by the save tests): dbg quicksave says
 * the slot and file, or the refusal and its cause; dbg savegame takes the first free manual slot, writes over one only
 * when it is named, and with all four used lists them and writes nothing; dbg quickload and dbg loadgame SLOT load this
 * character's slot or say why not; dbg loadgame alone lists the saves and opens the list box, whose choice loads. */
#include "quakedef.h"
#include "aw_save.h"
#include "aw_savecmd.h"
#include "aw_listbox.h"
#include "aw_clock.h"
#include "aw_questbook.h"
#include "aw_ledger.h"
#include "aw_placemark.h"
#include "aw_jhist.h"
#include "aw_actorstate.h"
#include "aw_effects.h"
#include "aw_pcstanding.h"
#include <assert.h>
#include <strings.h>
#include <limits.h>
server_t sv;server_static_t svs;
aw_story_t aw_story;aw_character_t aw_character;aw_state_t aw_state;
static char printed[65536];
static edict_t player_edict;static client_t client;
typedef void (*command_t)(void);
static struct {const char *name;command_t fn;} commands[8];static int command_count;
static const char *argv_now[6];static int argc_now;
void Cmd_AddCommand(char *name,xcommand_t fn){commands[command_count].name=name;commands[command_count++].fn=fn;}
int Cmd_Argc(void){return argc_now;}
char *Cmd_Argv(int i){return (char *)(i<argc_now?argv_now[i]:"");}
void Con_Printf(char *fmt,...){
    char msg[4096];va_list ap;
    va_start(ap,fmt);vsnprintf(msg,sizeof msg,fmt,ap);va_end(ap);
    strncat(printed,msg,sizeof(printed)-strlen(printed)-1);
}
/* ---- a stand-in of the save layer: per slot its newest generation (-1 none), its state when empty, its facts */
static uint32_t profile;static int gen[AW_SAVE_SLOTS],empty_state[AW_SAVE_SLOTS],written_slot=-1,written_gen=-1;
static aw_save_t facts[AW_SAVE_SLOTS];static const char *not_allowed;static int busy,writes,write_fails,reads,read_slot,read_refuse;
static char outcome[112];
const char *AW_SaveNotAllowed(void){return not_allowed;}
const char *AW_SaveLastOutcome(void){return outcome;}
int AW_SaveLastWritten(int *generation){if(generation)*generation=written_gen;return written_slot;}
uint32_t AW_SaveProfile(void){return profile;}
int AW_SaveSlotNewest(uint32_t p,int slot,aw_save_t *info){
    assert(p==profile && slot>=0 && slot<AW_SAVE_SLOTS);
    if(gen[slot]<0)return -1;
    *info=facts[slot];return gen[slot];
}
int AW_SaveSlotState(uint32_t p,int slot){
    assert(p==profile && slot>=0 && slot<AW_SAVE_SLOTS);
    return gen[slot]>=0?AW_SLOT_OK:empty_state[slot];
}
int AW_SaveWrite(int slot){
    char label[16];
    writes++;
    AW_SaveSlotLabel(slot,label,sizeof(label));
    if(not_allowed){Con_Printf("You cannot save your game right now: %s.\n",not_allowed);snprintf(outcome,sizeof outcome,"unavailable: %s",not_allowed);return 0;}
    if(write_fails){Con_Printf("Save write/readback failed; previous generation retained.\n");snprintf(outcome,sizeof outcome,"%s: the write or its read-back failed",label);return 0;}
    if(busy){Con_Printf("Save queued: %s is written when the running script step ends.\n",label);return 2;}
    gen[slot]=gen[slot]==0?1:0;written_slot=slot;written_gen=gen[slot];
    facts[slot]=facts[0];
    Con_Printf("Saved %s (1000 bytes, generation 9).\n",label);snprintf(outcome,sizeof outcome,"%s written",label);
    return 1;
}
int AW_SaveRead(uint32_t p,int slot){
    assert(p==profile);reads++;read_slot=slot;
    if(read_refuse){Con_Printf("Saved scene unavailable; current game retained.\n");return 0;}
    return 1;
}
/* the named files (aw_save.c's own writer and reader of them: tests/aga_save_file_test.c): one file, "run-7" */
static int file_writes,file_reads,file_there;static char file_read[32];
int AW_SaveFilePath(const char *name,char *out,int capacity){
    char file[48];
    if(!AW_SaveFileName(file,sizeof file,name))return 0;
    return snprintf(out,(size_t)capacity,"DH0:AmiWind/id1/%s",file)<capacity;
}
int AW_SaveWriteFile(const char *name){
    file_writes++;
    if(not_allowed){Con_Printf("You cannot save your game right now: %s.\n",not_allowed);snprintf(outcome,sizeof outcome,"unavailable: %s",not_allowed);return 0;}
    if(busy){Con_Printf("Save refused: the game is inside a script step; a save file is written from a settled frame.\n");snprintf(outcome,sizeof outcome,"unavailable: inside a script step");return 0;}
    if(!strcmp(name,"run-7"))file_there=1;
    Con_Printf("Saved File %s (1000 bytes, generation 9) to DH0:AmiWind/id1/saves/files/%s.aws.\n",name,name);
    return 1;
}
int AW_SaveFileInfo(const char *name,aw_save_t *info){
    if(strcmp(name,"run-7") || !file_there)return 0;
    *info=facts[0];info->profile=0x5555;return 1;
}
int AW_SaveReadFile(const char *name){file_reads++;snprintf(file_read,sizeof file_read,"%s",name);return read_refuse?0:1;}
static aw_saved_actor_t saved_rows[2];static int saved_row_count;
const aw_saved_actor_t *AW_SaveActorRows(int *count){*count=saved_row_count;return saved_rows;}
/* the levelled creature points that give a creature here (aw_actors.c AW_ActorsLevelledHere): (reference, record)
 * pairs, LEVELLED_WAITING of them still queued (LOAD-JOINS-READ-OLD-LIST-REROLL-75) */
static uint32_t levelled_pairs[6];static int levelled_count,levelled_waiting;
int AW_ActorsLevelledHere(uint32_t **pairs,int *queued,int *standing){
    *pairs=NULL;*queued=levelled_waiting;*standing=levelled_count-levelled_waiting;
    if(levelled_count){
        *pairs=(uint32_t *)malloc(sizeof(uint32_t)*2*(size_t)levelled_count);assert(*pairs);
        memcpy(*pairs,levelled_pairs,sizeof(uint32_t)*2*(size_t)levelled_count);
    }
    return levelled_count;
}
/* the AI packages a save keeps (aw_ambient.c AW_AmbientPackagesHere): (reference, kind, other reference) triples as
 * set, how many in the window, and the last save's left out (AW_AmbientPackagesLast) */
static uint32_t package_list[9];static int package_count,package_waiting,package_left;
int AW_AmbientPackagesHere(uint32_t **list,int *window,int *waiting){
    *list=NULL;*waiting=package_waiting;*window=package_count-package_waiting;
    if(package_count){
        *list=(uint32_t *)malloc(sizeof(uint32_t)*3*(size_t)package_count);assert(*list);
        memcpy(*list,package_list,sizeof(uint32_t)*3*(size_t)package_count);
    }
    return package_count;
}
int AW_AmbientPackagesLast(int *left){*left=package_left;return package_count;}
/* ---- the game's clock, date, place and list box */
static int clock_ready,cell_kind,box_open_ok=1,box_active;static long room;static aw_listbox_spec_t box;
static int32_t clock_ms=(9*60+12)*60000;
int32_t AW_StateGet(const aw_state_t *state,int kind,const char *id){
    assert(state==&aw_state);
    if(kind==AW_ITEM){assert(!strcmp(id,"gold_001"));return 87;}
    assert(kind==AW_GLOBAL && !strcmp(id,"amiwind:clock:ms"));
    return clock_ms;
}
/* ---- dbg savecheck's sources (aw_savecmd.c check_take): the view, the world change list, the dated journal, the
 * player's spells and effects, the standing */
client_state_t cl;aw_ledger_t aw_ledger;aw_jhist_t aw_jhist;
float anglemod(float a){while(a<0)a+=360;while(a>=360)a-=360;return a;}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
uint32_t AW_LedgerNameHash(const char *id){uint32_t h=7;for(;*id;id++)h=h*31+(uint32_t)(*id>='A' && *id<='Z'?*id+32:*id);return h;}
int AW_LedgerFact(const aw_ledger_t *l,const char *id,int32_t *value){
    int i;
    for(i=0;i<l->fact_count;i++)if(!strcmp(l->fact[i].id,id)){if(value)*value=l->fact[i].value;return 1;}
    return 0;
}
/* aw_ledger.c's rule (SAVE-LOAD-ACTOR-ROWS-GROW-75): a row the list's form writes, a field kept, not a load's scene row */
int AW_LedgerActorSaved(const aw_ledger_actor_t *a){
    return a && (a->dead || a->moved || a->fight || a->follow || a->pick) && !(a->unused&AW_LEDGER_ACTOR_SCENE);
}
static aw_actor_t player_record;static int spell_list[4]={3,7},spell_count=2,bounty;
static aw_effect_info_t effects[2];static int effect_count;
aw_actor_t *AW_ActorPlayer(void){return &player_record;}
int AW_ActorSpells(const aw_actor_t *a,int *out,int max){
    int i;assert(a==&player_record);for(i=0;i<spell_count && i<max;i++)out[i]=spell_list[i];return i;}
int AW_ActorSpellId(int spell,char *out,int capacity){return snprintf(out,(size_t)capacity,"spell%d",spell)<capacity;}
int AW_ActorPlayerSpellsExport(unsigned char *out,int capacity){assert(capacity>=8);memcpy(out,"AWPL\1\0\0\0",8);return 8;}
int AW_EffectsList(uint32_t owner,aw_effect_info_t *out,int max){
    int i;assert(owner==AW_ACTOR_PLAYER_REF);for(i=0;i<effect_count && i<max;i++)out[i]=effects[i];return i;}
int AW_StandingExport(unsigned char *out,int capacity){
    assert(capacity>=12);memcpy(out,"AWPS\2\0",6);out[6]=out[7]=out[8]=0;out[9]=(unsigned char)bounty;out[10]=out[11]=0;
    return 12;}
int AW_StandingCrime(void){return bounty;}
/* the inventory: two kinds in one block of the item table */
static aw_item_row_t item_rows[AW_ITEM_BLOCK];static aw_item_row_t *item_blocks[1]={item_rows};
static char item_names[]="gold_001\0iron dagger";
int AW_ClockReady(void){return clock_ready;}
int AW_ClockDays(void){return 2;}
int AW_DateText(int form,int32_t days,int hour,int minute,char *out,int capacity){
    (void)minute;assert(form==AW_DATE_SAVE);
    return snprintf(out,(size_t)capacity,"%ld Last Seed %d %s",(long)days+16,hour%12?hour%12:12,hour<12?"a.m.":"p.m.");
}
int AW_HudPlayerCell(long *x,long *y,char *id,int size,const char **region){
    *region=NULL;if(size>0)id[0]=0;
    if(cell_kind==1){*x=-2;*y=-9;*region="Bitter Coast Region";}
    if(cell_kind==2)snprintf(id,(size_t)size,"Seyda Neen, Census and Excise Office");
    return cell_kind;
}
long AW_HudRoomNumber(void){return room;}
int AW_ListBoxActive(void){return box_active;}
int AW_ListBoxOpen(const aw_listbox_spec_t *spec){if(!box_open_ok)return 0;box=*spec;box_active=1;return 1;}

/* ---- dbg savecheck list's sources (SAVE-LOAD-EQUIVALENCE-REGRESSION-76): the scripts' live state (aw_mwhost.c), the
 * place's actors (aw_actors.c), the live records, every owner's effects, the factions */
static int script_lists[5],here_count;
int AW_MwhostCheckList(int what,void (*out)(void *user,const char *key,const char *fields),void *user){
    assert(what>=1 && what<=4);script_lists[what]++;
    if(what==1){out(user,"global:fargothwalk","v=2");out(user,"global:timer","f=1.500");return 2;}
    if(what==2){out(user,"index:A1_1_FindSpymaster","v=18");return 1;}
    if(what==3){out(user,"topic:Report to Caius Cosades","known=1");return 1;}
    out(user,"481184:ring|script:0","b=00000001 var=1a2b3c4d");out(user,"running:Main","v=0");return 2;
}
int AW_ActorsHereEach(void (*fn)(void *user,uint32_t reference,const float *origin,float yaw,int health,int state),
                      void *user){
    static const float at[3]={10.4f,-20.6f,30.0f};
    if(!here_count)return 0;
    fn(user,129176,at,90.4f,50,2);fn(user,129180,at,0.0f,-1,1);
    return 2;
}
static aw_actor_t records[3];static struct aw_actor_item_s record_items[1];static struct aw_actor_spell_s record_spells[1];
int AW_ActorRecordSlots(void){return 4;}
aw_actor_t *AW_ActorRecordAt(int i){return i>=0 && i<3 && (records[i].flags&AWL_USED)?&records[i]:NULL;}
int AW_ActorItemId(int item,char *out,int capacity){return snprintf(out,(size_t)capacity,"item%d",item)<capacity;}
int AW_EffectsNext(int *at,aw_effect_info_t *out){if(*at<0 || *at>=effect_count)return 0;*out=effects[(*at)++];return 1;}
int AW_StandingReputation(void){return 3;}
int AW_StandingCount(void){return 1;}
const char *AW_StandingAt(int i){return i==0?"Blades":NULL;}
int AW_StandingRank(const char *faction){assert(!strcmp(faction,"Blades"));return 0;}
int AW_StandingExpelled(const char *faction){(void)faction;return 0;}
int AW_StandingFactionReputation(const char *faction){(void)faction;return 7;}
int AW_StandingCrimeLast(void){return -1;}
static void run(const char *a0,const char *a1,const char *a2,const char *a3){
    int i;
    argv_now[0]=a0;argv_now[1]=a1;argv_now[2]=a2;argv_now[3]=a3;argc_now=a3?4:a2?3:a1?2:1;printed[0]=0;
    for(i=0;i<command_count;i++)if(!strcmp(commands[i].name,a0)){commands[i].fn();return;}
    printf("not registered: %s\n",a0);assert(!"command registered");
}
static int has(const char *part){
    if(!strstr(printed,part)){printf("missing \"%s\" in:\n%s",part,printed);fflush(stdout);}   /* before an assert's abort */
    return strstr(printed,part)!=NULL;
}
static int count(const char *part){int n=0;const char *s=printed;while((s=strstr(s,part))!=NULL){n++;s++;}return n;}
static void saved_clock(aw_save_t *s,int32_t days,int32_t ms){
    int n=0;
    memset(&s->state,0,sizeof(s->state));
    strcpy(s->state.values[AW_GLOBAL][n].id,"amiwind:clock:ready");s->state.values[AW_GLOBAL][n++].value=1;
    strcpy(s->state.values[AW_GLOBAL][n].id,"amiwind:clock:days");s->state.values[AW_GLOBAL][n++].value=days;
    strcpy(s->state.values[AW_GLOBAL][n].id,"amiwind:clock:ms");s->state.values[AW_GLOBAL][n++].value=ms;
    s->state.count[AW_GLOBAL]=n;
}
static void rules(void){
    char file[40],old[40],label[16],line[512],small[24];int slot,g;
    const char *w1[1],*w2[2];unsigned char used[AW_SAVE_SLOTS];aw_slot_info_t o;
    /* the one slot mapping: exactly the file the save writer named before it (aw_save.c path, v0.0.75-dev3) */
    for(slot=0;slot<AW_SAVE_SLOTS;slot++)for(g=0;g<2;g++){
        snprintf(old,sizeof old,"saves/p%08lx/%c%02ld%c.aws",0x1234abcdUL,slot<5?'m':'a',(long)(slot<5?slot:slot-4),g?'b':'a');
        assert(AW_SaveSlotFile(file,sizeof file,0x1234abcdU,slot,g) && !strcmp(file,old));
    }
    assert(AW_SaveSlotFile(file,sizeof file,1,0,0) && !strcmp(file,"saves/p00000001/m00a.aws"));
    assert(AW_SaveSlotFile(file,sizeof file,1,20,1) && !strcmp(file,"saves/p00000001/a16b.aws"));
    assert(!AW_SaveSlotFile(file,sizeof file,0,0,0) && !file[0]);
    assert(!AW_SaveSlotFile(file,sizeof file,1,21,0) && !AW_SaveSlotFile(file,sizeof file,1,-1,0));
    assert(!AW_SaveSlotFile(file,sizeof file,1,0,2) && !AW_SaveSlotFile(small,10,1,0,0));
    /* dbg savecheck's rules: the hashes, the rounding, the verdict */
    {
        aw_savecheck_t a,b;char v[400];float nan=0.0f;nan=nan/nan;
        assert(AW_SaveCheckText(AW_SaveCheckText(AW_SAVECHECK_START,"ab"),"c")!=
               AW_SaveCheckText(AW_SaveCheckText(AW_SAVECHECK_START,"a"),"bc"));
        assert(AW_SaveCheckText(AW_SAVECHECK_START,NULL)==AW_SaveCheckText(AW_SAVECHECK_START,""));
        assert(AW_SaveCheckInt(AW_SAVECHECK_START,1)!=AW_SaveCheckInt(AW_SAVECHECK_START,256));
        assert(AW_SaveCheckBytes(AW_SAVECHECK_START,"a",1)==0xe40c292cU);   /* FNV-1a of "a" */
        assert(AW_SaveCheckRound(1.49f,1.0f)==1 && AW_SaveCheckRound(1.5f,1.0f)==2 && AW_SaveCheckRound(-1.5f,1.0f)==-2);
        assert(AW_SaveCheckRound(89.0f,4.0f)==22 && AW_SaveCheckRound(97.0f,4.0f)==24 && AW_SaveCheckRound(nan,1.0f)==LONG_MIN);
        assert(AW_SaveCheckRound(1.0e12f,1.0f)==LONG_MIN && AW_SaveCheckRound(1.0f,0.0f)==LONG_MIN);
        assert(!strcmp(AW_SaveCheckPartName(0),"place") && !strcmp(AW_SaveCheckPartName(AW_SAVECHECK_CLOCK),"clock") &&
               !AW_SaveCheckPartName(AW_SAVECHECK_PARTS)[0] && !AW_SaveCheckPartName(-1)[0]);
        memset(&a,0,sizeof a);memset(&b,0,sizeof b);
        assert(AW_SaveCheckVerdict(v,sizeof v,NULL,&b)==-1 && !strncmp(v,"no mark to compare with",23));
        assert(AW_SaveCheckVerdict(v,sizeof v,&a,&b)==-1);   /* neither taken */
        a.valid=b.valid=1;a.minutes=100;b.minutes=110;strcpy(a.what,"the save of slot 1 (Manual 1)");
        assert(AW_SaveCheckVerdict(v,sizeof v,&a,&b)==0 &&
               !strcmp(v,"all 14 parts equal to the save of slot 1 (Manual 1); the clock 10 game minutes on"));
        b.hash[AW_SAVECHECK_JOURNAL]=1;b.hash[AW_SAVECHECK_PLACE]=2;
        assert(AW_SaveCheckVerdict(v,sizeof v,&a,&b)==2 &&
               !strcmp(v,"2 of 14 parts differ from the save of slot 1 (Manual 1): place, journal; the clock 10 game "
                         "minutes on"));
        b.minutes=100+AW_SAVECHECK_CLOCK_MINUTES;assert(AW_SaveCheckVerdict(v,sizeof v,&a,&b)==2);   /* the line itself */
        b.minutes=101+AW_SAVECHECK_CLOCK_MINUTES;assert(AW_SaveCheckVerdict(v,sizeof v,&a,&b)==3 && strstr(v,"journal, clock;"));
        b.minutes=-1;assert(AW_SaveCheckVerdict(v,sizeof v,&a,&b)==3 && strstr(v,"the clock known on one side only"));
        a.minutes=-1;assert(AW_SaveCheckVerdict(v,sizeof v,&a,&b)==2 && strstr(v,"the clock not started on either"));
        assert(AW_SaveCheckVerdict(v,10,&a,&b)==2 && strlen(v)==9);   /* cut, never past SIZE */
    }
    /* the labels the save menu and the save's own label field show */
    AW_SaveSlotLabel(0,label,sizeof label);assert(!strcmp(label,"Quicksave"));
    AW_SaveSlotLabel(1,label,sizeof label);assert(!strcmp(label,"Manual 1"));
    AW_SaveSlotLabel(4,label,sizeof label);assert(!strcmp(label,"Manual 4"));
    AW_SaveSlotLabel(5,label,sizeof label);assert(!strcmp(label,"Autosave 1"));
    AW_SaveSlotLabel(20,label,sizeof label);assert(!strcmp(label,"Autosave 16"));
    AW_SaveSlotLabel(21,label,sizeof label);assert(!label[0]);
    /* a slot from its number or label, one word or two, any case */
    w1[0]="0";assert(AW_SaveCmdSlot(w1,1)==0);
    w1[0]="20";assert(AW_SaveCmdSlot(w1,1)==20);
    w1[0]="21";assert(AW_SaveCmdSlot(w1,1)==-1);
    w1[0]="007";assert(AW_SaveCmdSlot(w1,1)==-1);
    w1[0]="-1";assert(AW_SaveCmdSlot(w1,1)==-1);
    w1[0]="";assert(AW_SaveCmdSlot(w1,1)==-1);
    w1[0]="Quicksave";assert(AW_SaveCmdSlot(w1,1)==0);
    w1[0]="QUICKSAVE";assert(AW_SaveCmdSlot(w1,1)==0);
    w1[0]="Manual 2";assert(AW_SaveCmdSlot(w1,1)==2);
    w1[0]="manual2";assert(AW_SaveCmdSlot(w1,1)==2);
    w1[0]="Manual 5";assert(AW_SaveCmdSlot(w1,1)==-1);
    w1[0]="Manual";assert(AW_SaveCmdSlot(w1,1)==-1);
    w1[0]="Autosave 1";assert(AW_SaveCmdSlot(w1,1)==5);
    w1[0]="autosave16";assert(AW_SaveCmdSlot(w1,1)==20);
    w1[0]="Autosave 0";assert(AW_SaveCmdSlot(w1,1)==-1);
    w1[0]="Autosave 17";assert(AW_SaveCmdSlot(w1,1)==-1);
    w1[0]="bogus";assert(AW_SaveCmdSlot(w1,1)==-1);
    w2[0]="Manual";w2[1]="3";assert(AW_SaveCmdSlot(w2,2)==3);
    w2[0]="autosave";w2[1]="2";assert(AW_SaveCmdSlot(w2,2)==6);
    w2[0]="1";w2[1]="2";assert(AW_SaveCmdSlot(w2,2)==-1);   /* two numbers name no slot (not 12) */
    assert(AW_SaveCmdSlot(NULL,1)==-1 && AW_SaveCmdSlot(w2,0)==-1 && AW_SaveCmdSlot(w2,3)==-1);
    /* the manual slot dbg savegame writes: the named one, else the first free; none when all four are used */
    memset(used,0,sizeof used);
    assert(AW_SaveCmdManualSlot(-1,used)==1 && AW_SaveCmdManualLeft(used)==4);
    used[1]=used[2]=1;assert(AW_SaveCmdManualSlot(-1,used)==3 && AW_SaveCmdManualLeft(used)==2);
    assert(AW_SaveCmdManualSlot(2,used)==2);            /* named: written over (told so) */
    used[3]=used[4]=1;assert(AW_SaveCmdManualSlot(-1,used)==-1 && AW_SaveCmdManualLeft(used)==0);
    assert(AW_SaveCmdManualSlot(0,used)==-2 && AW_SaveCmdManualSlot(5,used)==-2 && AW_SaveCmdManualSlot(20,used)==-2);
    used[0]=0;used[5]=0;assert(AW_SaveCmdManualSlot(-1,used)==-1);   /* the quicksave and autosaves are never taken */
    /* the line: every part known, then the parts left out that are not */
    memset(&o,0,sizeof o);
    o.slot=2;o.generation=0;o.profile=0xabcd;strcpy(o.character,"Hors");o.level=3;
    o.has_time=1;o.days=2;o.hour=9;o.minute=12;strcpy(o.date,"18 Last Seed 9 a.m.");
    strcpy(o.map,"seyda");strcpy(o.title,"Seyda Neen");strcpy(o.cell,"CELL -2,-9");strcpy(o.region,"Bitter Coast Region");
    o.position[0]=1234.6f;o.position[1]=-567;o.position[2]=89;
    assert(AW_SaveCmdLine(line,sizeof line,"savegame","saved",&o,"; manual slots left 1"));
    assert(!strcmp(line,"dbg savegame: saved slot 2 (Manual 2) file saves/p0000abcd/m02a.aws; character Hors, level 3; "
                        "game 18 Last Seed 9 a.m. (09:12, day 3); map seyda (Seyda Neen); cell CELL -2,-9; region Bitter "
                        "Coast Region; local XYZ 1234 -567 89; manual slots left 1"));
    o.generation=-1;o.level=0;o.has_time=0;o.title[0]=o.cell[0]=o.region[0]=0;
    assert(AW_SaveCmdLine(line,sizeof line,"quicksave","queued",&o,NULL));
    assert(!strcmp(line,"dbg quicksave: queued slot 2 (Manual 2); character Hors; game time unknown; map seyda; "
                        "local XYZ 1234 -567 89"));
    o.map[0]=o.character[0]=0;
    assert(AW_SaveCmdLine(line,sizeof line,"loadgame",NULL,&o,NULL) && !strcmp(line,"dbg loadgame: slot 2 (Manual 2); game time unknown"));
    assert(!AW_SaveCmdLine(line,30,"loadgame","has",&o,NULL) && !line[0]);   /* never a cut line */
    o.slot=21;assert(!AW_SaveCmdDescribe(line,sizeof line,&o) && !line[0]);
    /* a named file's save: its file first, no slot; a name the game folder's saves/files takes, never a path */
    o.slot=-1;assert(!AW_SaveCmdDescribe(line,sizeof line,&o));   /* no file named: nothing */
    strcpy(o.file,"saves/files/run-7.aws");strcpy(o.character,"Hors");
    assert(AW_SaveCmdLine(line,sizeof line,"savegame","saved",&o,"; path DH0:x/saves/files/run-7.aws"));
    assert(!strcmp(line,"dbg savegame: saved file saves/files/run-7.aws; character Hors; game time unknown; path "
                        "DH0:x/saves/files/run-7.aws"));
    assert(AW_SaveFileName(file,sizeof file,"run-7") && !strcmp(file,"saves/files/run-7.aws"));
    assert(AW_SaveFileName(file,sizeof file,"A_z-09") && !strcmp(file,"saves/files/A_z-09.aws"));
    assert(AW_SaveFileName(line,sizeof line,"123456789012345678901234"));
    {
        static const char *bad[]={"","a.b","..","../x","a/b","a\\b","a b","x:y","dh0:x","n.aws","\xe4","1234567890123456789012345"};
        size_t k;
        for(k=0;k<sizeof(bad)/sizeof(bad[0]);k++)assert(!AW_SaveFileName(file,sizeof file,bad[k]) && !file[0]);
        assert(!AW_SaveFileName(file,sizeof file,NULL) && !AW_SaveFileName(small,20,"run-7"));
    }
    assert(AW_SaveCmdFileWord("file") && AW_SaveCmdFileWord("FILE") && !AW_SaveCmdFileWord("files"));
    assert(!AW_SaveCmdFileWord("") && !AW_SaveCmdFileWord(NULL));
    w1[0]="file";assert(AW_SaveCmdSlot(w1,1)==-1);   /* no slot is called file */
}
/* dbg savecheck: each part's line, the mark a console save takes, the verdict after that save's load; what must not
 * count (the clock's own globals, the time left on an effect, an actor's facing, the order of the item table) and what
 * must (one change in each part) */
static aw_ledger_value_t ledger_globals[2];static aw_ledger_actor_t ledger_actors[3];static aw_ledger_row_t ledger_rows[1];
static void savecheck_world(int changed){
    /* CHANGED 0: the game as it was saved; 1: one change in every part but the clock; the clock is set apart */
    aw_state.items.block=item_blocks;aw_state.items.names=item_names;aw_state.items.count=2;
    memset(item_rows,0,sizeof(item_rows));
    item_rows[0].hash=1;item_rows[0].value=87;item_rows[0].name=0;
    item_rows[1].hash=2;item_rows[1].value=changed?2:1;item_rows[1].condition=250;item_rows[1].name=9;
    strcpy(aw_state.inventory.equipped[3],"iron dagger");
    player_edict.v.origin[0]=changed?1334:1234;player_edict.v.origin[1]=-567;player_edict.v.origin[2]=89;
    player_edict.v.health=50;aw_character.skills[5]=10;strcpy(sv.name,"seyda");
    aw_character.attributes[0]=changed?41:40;aw_character.current[1]=changed?20:30;aw_character.maximum[1]=60;
    aw_character.maximum[0]=50;aw_character.current[2]=aw_character.maximum[2]=200;
    aw_jhist.count=changed?4:3;
    strcpy(aw_state.values[AW_GLOBAL][0].id,"amiwind:clock:ms");aw_state.values[AW_GLOBAL][0].value=1;
    strcpy(aw_state.values[AW_GLOBAL][1].id,"somevar");aw_state.values[AW_GLOBAL][1].value=changed?6:5;
    aw_state.count[AW_GLOBAL]=2;
    ledger_globals[0].key=AW_LedgerNameHash("gamehour");ledger_globals[0].value=9;
    ledger_globals[1].key=AW_LedgerNameHash("random100");ledger_globals[1].value=40;
    aw_ledger.value[AW_LEDGER_GLOBALS]=ledger_globals;aw_ledger.value_count[AW_LEDGER_GLOBALS]=2;
    ledger_rows[0].key=4242;ledger_rows[0].fields=1;
    aw_ledger.row=ledger_rows;aw_ledger.count=changed?1:0;
    memset(ledger_actors,0,sizeof(ledger_actors));
    ledger_actors[0].key=77;ledger_actors[0].health=30;ledger_actors[0].origin[0]=100;ledger_actors[0].dead=changed!=0;
    ledger_actors[0].moved=1;   /* a row the save writes: a field kept (its place) */
    /* SAVE-LOAD-ACTOR-ROWS-GROW-75: rows no save writes are not counted: one with no field left (a respawn), and a
     * load's scene row (an actor alive at the save, its place then) */
    ledger_actors[1].key=78;ledger_actors[1].health=12;ledger_actors[1].origin[0]=200;
    ledger_actors[2].key=79;ledger_actors[2].moved=1;ledger_actors[2].origin[0]=300;ledger_actors[2].unused=AW_LEDGER_ACTOR_SCENE;
    aw_ledger.actor=ledger_actors;aw_ledger.actor_count=3;
    memset(saved_rows,0,sizeof(saved_rows));saved_row_count=2;
    saved_rows[0].reference=129176;saved_rows[0].scene=12;saved_rows[0].fields=3;saved_rows[0].position[0]=10;
    saved_rows[0].health=changed?20.0f:30.0f;saved_rows[0].hello_count=1;
    saved_rows[1].reference=129180;saved_rows[1].scene=12;saved_rows[1].fields=1;saved_rows[1].angles[1]=90;
    levelled_count=2;levelled_waiting=0;
    levelled_pairs[0]=501;levelled_pairs[1]=0xaaaa;levelled_pairs[2]=502;levelled_pairs[3]=changed?0xcccc:0xbbbb;
    /* two packages: a travel in the window and a follow of the player waiting for its actor */
    package_count=2;package_waiting=1;package_left=0;
    package_list[0]=601;package_list[1]=1;package_list[2]=0;
    package_list[3]=602;package_list[4]=changed?5:3;package_list[5]=0xffffffffU;
    spell_count=changed?1:2;
    effect_count=1;memset(effects,0,sizeof(effects));
    effects[0].owner=AW_ACTOR_PLAYER_REF;effects[0].effect=79;effects[0].magnitude=changed?12.0f:10.0f;effects[0].left=30;
    bounty=changed?40:0;
    cl.viewangles[1]=90;
}
static void savecheck(void){
    savecheck_world(0);clock_ms=(9*60+12)*60000;cell_kind=1;
    run("aw_savegame","2",NULL,NULL);assert(has("dbg savegame: saved slot 2 (Manual 2) file "));
    run("aw_savecheck",NULL,NULL,NULL);
    assert(has("dbg savecheck: place ") && has(" (map seyda; local XYZ 1234 -567 89; facing 90)\n"));
    assert(has("dbg savecheck: bars ") && has(" (health 50/50, magicka 30/60, fatigue 200/200)\n"));
    assert(has("dbg savecheck: character ") && has("dbg savecheck: inventory ") && has("(2 kinds, 88 copies, 0 instances, "
           "1 slots worn, gold 87)\n") && has("dbg savecheck: journal ") && has("dbg savecheck: globals ") &&
           has("dbg savecheck: objects ") && has("dbg savecheck: actors ") && has(" (1 kept, 0 of them dead; 2 saved rows)\n") &&
           has("dbg savecheck: levelled ") && has(" (2 creatures of levelled points here: 2 standing, 0 waiting)\n") &&
           has("dbg savecheck: packages ") &&
           has(" (2 AI packages: 1 in the window, 1 waiting for their actor; 0 left out of the last save)\n") &&
           has("dbg savecheck: spells ") && has(" (2 spells)\n") && has("dbg savecheck: effects ") &&
           has("dbg savecheck: standing ") && has(" (bounty 0)\n") && has("dbg savecheck: clock (day 2, 09:12; "));
    assert(has("dbg savecheck: all 14 parts equal to the save of slot 2 (Manual 2); the clock 0 game minutes on\n"));
    /* what moves on by itself is not a difference: the clock's globals, a time global of the scripts, the time left
     * on an effect, an actor's facing and hours, the item table's order; the clock 30 minutes on */
    aw_state.values[AW_GLOBAL][0].value=999;ledger_globals[0].value=13;effects[0].left=2;
    ledger_actors[0].angles[1]=45;ledger_actors[0].hours=99;
    ledger_actors[1].origin[0]=260;ledger_actors[2].origin[0]=390;   /* not saved rows: no difference */
    {aw_item_row_t t=item_rows[0];item_rows[0]=item_rows[1];item_rows[1]=t;}
    levelled_waiting=2;   /* a load's creatures still waiting for their spawn: the same points, no difference */
    package_waiting=2;    /* a load's packages still waiting for their actor: the same packages, no difference */
    clock_ms=(9*60+42)*60000;
    run("aw_savecheck",NULL,NULL,NULL);
    assert(has(" (2 creatures of levelled points here: 0 standing, 2 waiting)\n"));
    assert(has(" (2 AI packages: 0 in the window, 2 waiting for their actor; 0 left out of the last save)\n"));
    assert(has("dbg savecheck: all 14 parts equal to the save of slot 2 (Manual 2); the clock 30 game minutes on\n"));
    /* one change in every part but the clock: each named */
    savecheck_world(1);
    run("aw_savecheck",NULL,NULL,NULL);
    assert(has("dbg savecheck: 13 of 14 parts differ from the save of slot 2 (Manual 2): place, bars, character, "
               "inventory, journal, globals, objects, actors, levelled, packages, spells, effects, standing; the clock 30 "
               "game minutes on\n"));
    /* the fact the game's first save adds (aw_placemark.h) is no difference from the mark taken before it, is not counted
     * and not listed; another fact is the game's own */
    {
        static aw_ledger_fact_t fact[2];
        savecheck_world(0);
        strcpy(fact[0].id,AW_PLACES_FACT);fact[0].value=1;strcpy(fact[1].id,"opened");fact[1].value=1;
        aw_ledger.fact=fact;aw_ledger.fact_count=1;
        run("aw_savecheck",NULL,NULL,NULL);
        assert(has("dbg savecheck: all 14 parts equal to the save of slot 2 (Manual 2); ") && has(" 2 script globals, 0 facts, "));
        run("aw_savecheck","list","places","globals");assert(has("dbg savecheck list places: begin\n") && !has(AW_PLACES_FACT));
        aw_ledger.fact_count=2;
        run("aw_savecheck",NULL,NULL,NULL);
        assert(has("dbg savecheck: 1 of 14 parts differ from the save of slot 2 (Manual 2): globals; ") && has(" 1 facts, "));
        run("aw_savecheck","list","places","globals");assert(has("\nsc|globals|fact:opened|v=1\n") && !has(AW_PLACES_FACT));
        aw_ledger.fact=NULL;aw_ledger.fact_count=0;
    }
    /* each alone */
    {
        static const char *const one[]={"place","bars","character","inventory","journal","globals","objects","actors",
                                        "levelled","levelled","levelled","spells","effects","standing","packages",
                                        "packages","packages","packages"};
        int k;char want[160];
        for(k=0;k<18;k++){
            savecheck_world(0);
            switch(k){
            case 0:player_edict.v.origin[2]+=8;break;
            case 1:aw_character.current[1]-=1;break;
            case 2:aw_character.skills[5]++;break;
            case 3:strcpy(aw_state.inventory.equipped[3],"");break;
            case 4:aw_jhist.count++;break;
            case 5:ledger_globals[1].value++;break;
            case 6:aw_ledger.count=1;break;
            case 7:ledger_actors[0].origin[0]+=8;break;
            /* LOAD-JOINS-READ-OLD-LIST-REROLL-75: a point that gave another creature, one more, one fewer */
            case 8:levelled_pairs[3]=0xcccc;break;
            case 9:levelled_count=3;levelled_pairs[4]=503;levelled_pairs[5]=0xdddd;break;
            case 10:levelled_count=1;break;
            case 11:spell_list[1]=8;break;
            case 12:effects[0].effect=80;break;
            case 13:bounty=1;break;
            /* SAVE-PACKAGES-LOAD-READS-64-75: a package of another kind, one more, one fewer (a load that kept none of
             * them: the 64 a load read before), one following another actor */
            case 14:package_list[1]=6;break;
            case 15:package_count=3;package_list[6]=603;package_list[7]=5;package_list[8]=0xffffffffU;break;
            case 16:package_count=0;package_waiting=0;break;
            default:package_list[5]=601;break;
            }
            run("aw_savecheck",NULL,NULL,NULL);
            snprintf(want,sizeof want,"dbg savecheck: 1 of 14 parts differ from the save of slot 2 (Manual 2): %s; ",one[k]);
            assert(has(want));
            spell_list[1]=7;
        }
    }
    /* the saved actor rows: a greeting, a row lost, a facing are named as actors; their order is not */
    savecheck_world(0);saved_rows[1].hello_done=1;
    run("aw_savecheck",NULL,NULL,NULL);assert(has("dbg savecheck: 1 of 14 parts differ from the save of slot 2 (Manual 2): actors; "));
    savecheck_world(0);saved_row_count=1;
    run("aw_savecheck",NULL,NULL,NULL);assert(has("dbg savecheck: 1 of 14 parts differ from the save of slot 2 (Manual 2): actors; "));
    savecheck_world(0);saved_rows[1].angles[1]=180;
    run("aw_savecheck",NULL,NULL,NULL);assert(has("dbg savecheck: 1 of 14 parts differ from the save of slot 2 (Manual 2): actors; "));
    savecheck_world(0);{aw_saved_actor_t t=saved_rows[0];saved_rows[0]=saved_rows[1];saved_rows[1]=t;}
    run("aw_savecheck",NULL,NULL,NULL);assert(has("dbg savecheck: all 14 parts equal"));
    /* small moves under the rounding are no difference (a load settles the player on the ground) */
    savecheck_world(0);player_edict.v.origin[2]+=0.5f;
    run("aw_savecheck",NULL,NULL,NULL);assert(has("dbg savecheck: all 14 parts equal"));
    /* the clock: back before the mark, or past the most a check may run after it, is a difference */
    savecheck_world(0);clock_ms=(8*60+42)*60000;
    run("aw_savecheck",NULL,NULL,NULL);
    assert(has("dbg savecheck: 1 of 14 parts differ from the save of slot 2 (Manual 2): clock; the clock 30 game minutes "
               "BEFORE the mark\n"));
    clock_ms=(12*60+12)*60000;
    run("aw_savecheck",NULL,NULL,NULL);
    assert(has(": clock; the clock 180 game minutes on (more than 120)\n"));
    clock_ms=(9*60+12)*60000;
    /* the load of that slot compares with its mark; a load of a slot this session did not mark, or written since by
     * another save (its other generation), has none */
    run("aw_loadgame","2",NULL,NULL);assert(has("dbg loadgame: loading slot 2 (Manual 2)"));
    run("aw_savecheck",NULL,NULL,NULL);assert(has("dbg savecheck: all 14 parts equal to the save of slot 2 (Manual 2); "));
    gen[7]=0;facts[7]=facts[0];   /* an autosave: no console command writes one */
    run("aw_loadgame","7",NULL,NULL);assert(has("dbg loadgame: loading slot 7 (Autosave 3)"));
    run("aw_savecheck",NULL,NULL,NULL);assert(has("dbg savecheck: no mark to compare with ("));
    gen[2]=!gen[2];
    run("aw_loadgame","2",NULL,NULL);run("aw_savecheck",NULL,NULL,NULL);assert(has("dbg savecheck: no mark to compare with"));
    gen[2]=!gen[2];
    run("aw_loadgame","2",NULL,NULL);run("aw_savecheck",NULL,NULL,NULL);assert(has("dbg savecheck: all 14 parts equal"));
    /* a save file's mark and its load */
    run("aw_savegame","file","run-7",NULL);assert(has("dbg savegame: saved file saves/files/run-7.aws"));
    bounty=5;run("aw_savecheck",NULL,NULL,NULL);assert(has("differ from the save file run-7: standing; "));
    bounty=0;run("aw_loadgame","file","run-7",NULL);run("aw_savecheck",NULL,NULL,NULL);
    assert(has("dbg savecheck: all 14 parts equal to the save file run-7; "));
    /* a mark of now */
    run("aw_savecheck","mark",NULL,NULL);assert(has("dbg savecheck: marked 14 parts now\n"));
    run("aw_savecheck",NULL,NULL,NULL);assert(has("dbg savecheck: all 14 parts equal to the mark of dbg savecheck mark; "));
    run("aw_savecheck","bogus",NULL,NULL);assert(has("dbg savecheck: refused: dbg savecheck prints the parts"));
    sv.active=false;run("aw_savecheck",NULL,NULL,NULL);assert(has("dbg savecheck: refused: no game in play\n"));
    sv.active=true;
    aw_state.items.block=NULL;aw_state.items.count=0;aw_state.count[AW_GLOBAL]=0;
    memset(&aw_ledger,0,sizeof(aw_ledger));
}
/* dbg savecheck list (SAVE-LOAD-EQUIVALENCE-REGRESSION-76): every part's entries between the begin and the end line,
 * the end line's count the lines printed, the parts named only, the refusals; and nothing kept or changed (the mark's
 * verdict after it is the same) */
static int entries_said(void){
    const char *at=strstr(printed,": end, ");int n=-1;
    if(at && sscanf(at,": end, %d entries",&n)!=1)n=-1;
    return n;
}
static void savecheck_list(void){
    static aw_jhist_entry_t dated[3];char line[40];
    savecheck_world(0);clock_ms=(9*60+12)*60000;cell_kind=1;here_count=1;
    memset(dated,0,sizeof(dated));dated[0].quest=0x1234;dated[0].stage=10;dated[0].days=2;dated[0].milliseconds=500;
    aw_jhist.entry=dated;
    memset(records,0,sizeof(records));
    records[0].reference=129176;records[0].flags=AWL_USED|AWL_CHANGED|AWL_DEAD;records[0].level=5;
    records[0].dyn_base[0]=40;records[0].fight=30;records[0].disposition=55;
    records[0].nitems=1;records[0].items=record_items;records[0].nspells=1;records[0].spells=record_spells;
    record_items[0].item=7;record_items[0].change=-1;record_spells[0].spell=3;record_spells[0].change=1;
    records[1].reference=129180;records[1].flags=AWL_USED;   /* unchanged: no save keeps it, not listed */
    records[2].reference=AW_ACTOR_PLAYER_REF;records[2].flags=AWL_USED|AWL_CHANGED;   /* the player's: the character part */
    effect_count=2;effects[1].owner=129176;effects[1].effect=17;effects[1].magnitude=5.0f;effects[1].left=12.34f;
    run("aw_savecheck","mark",NULL,NULL);
    memset(script_lists,0,sizeof(script_lists));
    run("aw_savecheck","list","before",NULL);
    assert(has("dbg savecheck list before: begin\n") && has("dbg savecheck list before: end, "));
    assert(entries_said()==count("\nsc|") && entries_said()>60);
    assert(has("\nsc|place|player|map=seyda x=1234 y=-567 z=89 yaw=90\n"));
    assert(has("\nsc|bars|health|cur=50 max=50\n") && has("\nsc|bars|magicka|cur=30 max=60\n"));
    assert(has("\nsc|character|attribute:0|v=40 mod=0 damage=0 raises=0\n") && has("\nsc|character|skill:5|v=10 progress=0\n"));
    assert(has("\nsc|inventory|item:gold_001|count=87 ") && has("\nsc|inventory|item:iron dagger|count=1 ") &&
           has("\nsc|inventory|slot:3|item=iron_dagger serial=0\n"));
    assert(has("\nsc|journal|dated:00001234:10|days=2 ms=500\n") && has("\nsc|journal|index:A1_1_FindSpymaster|v=18\n"));
    assert(has("\nsc|globals|state:somevar|v=5\n") && !strstr(printed,"amiwind:clock") &&
           has("\nsc|globals|global:fargothwalk|v=2\n") && has("\nsc|globals|global:timer|f=1.500\n") &&
           has("\nsc|globals|topic:Report to Caius Cosades|known=1\n"));
    assert(has("\nsc|objects|harvest|slots=0 fnv="));
    assert(has("\nsc|locals|481184:ring_script:0|b=00000001 var=1a2b3c4d\n") && has("\nsc|locals|running:Main|v=0\n"));
    assert(has("\nsc|actors|row:77|dead=0 moved=1 fight=0 follow=0 pick=0 cleared=0 room=0 x=100 y=0 z=0 health=30 died=0\n"));
    assert(!strstr(printed,"row:78|") && !strstr(printed,"row:79|"));   /* no save writes them (the part's rule) */
    assert(has("\nsc|actors|saved:12:129176|fields=3 x=10 y=0 z=0 yaw=0 health=30 hello=1 manual=0 done=0\n"));
    assert(has("\nsc|actors|here:129176|x=10 y=-21 z=30 yaw=90 health=50 dead=0 fight=1 follow=0\n") &&
           has("\nsc|actors|here:129180|x=10 y=-21 z=30 yaw=0 health=-1 dead=1 fight=0 follow=0\n"));
    assert(has("\nsc|actors|record:129176|flags=4 level=5 health=0/40 magicka=0/0 fatigue=0/0 ai=0,30,0,0 disposition=55 "
               "fight=0 stats=") && has("\nsc|actors|recitem:129176:item7|change=-1\n") &&
           has("\nsc|actors|recspell:129176:spell3|change=1\n"));
    assert(!strstr(printed,"record:129180|") && !strstr(printed,"record:4294967295|"));
    assert(has("\nsc|levelled|point:501|record=0000aaaa\n") && has("\nsc|packages|package:602:3|other=4294967295\n"));
    assert(has("\nsc|spells|spell:spell3|have=1\n") && has("\nsc|spells|spell:spell7|have=1\n") &&
           has("\nsc|spells|changes|bytes=8 fnv="));
    assert(has("\nsc|effects|fx:player:79:0:0|mag=100 left=300 kind=0\n") &&
           has("\nsc|effects|fx:129176:17:0:0|mag=50 left=123 kind=0\n"));
    assert(has("\nsc|standing|bounty|v=0\n") && has("\nsc|standing|reputation|v=3\n") &&
           has("\nsc|standing|faction:Blades|rank=0 expelled=0 reputation=7\n") && has("\nsc|standing|crime|last=-1\n"));
    assert(has("\nsc|clock|now|minutes=3432\n"));
    assert(script_lists[1]==1 && script_lists[2]==1 && script_lists[3]==1 && script_lists[4]==1);
    /* read only: the mark taken before it still holds */
    run("aw_savecheck",NULL,NULL,NULL);assert(has("dbg savecheck: all 14 parts equal to the mark of dbg savecheck mark; "));
    /* the parts named: only those */
    memset(script_lists,0,sizeof(script_lists));
    run("aw_savecheck","list","at","JOURNAL");
    assert(has("dbg savecheck list at: begin\n") && has("\nsc|journal|") && !strstr(printed,"sc|place|") &&
           !strstr(printed,"sc|locals|") && entries_said()==count("\nsc|"));
    assert(script_lists[2]==1 && !script_lists[1] && !script_lists[4]);
    run("aw_savecheck","list","later","locals");
    assert(entries_said()==2 && has("\nsc|locals|running:Main|v=0\n"));
    /* the refusals */
    run("aw_savecheck","list",NULL,NULL);assert(has("dbg savecheck: refused: name the list: dbg savecheck list LABEL"));
    run("aw_savecheck","list","no/slash",NULL);assert(has("dbg savecheck: refused: name the list"));
    run("aw_savecheck","list","abcdefghijklmnopqrstuvwxy",NULL);assert(has("dbg savecheck: refused: name the list"));
    run("aw_savecheck","list","abcdefghijklmnopqrstuvwx",NULL);assert(has(": begin\n"));   /* 24: the most */
    run("aw_savecheck","list","x","bogus");assert(has("dbg savecheck: refused: bogus is no part (place, ") && !strstr(printed,"begin"));
    sv.active=false;run("aw_savecheck","list","x",NULL);assert(has("dbg savecheck: refused: no game in play\n"));
    sv.active=true;
    /* the line's rule: a '|' or a line end in a key or its fields as '_', the line cut at its size */
    assert(AW_SaveCheckListLine(line,sizeof line,"objects","ref:1|2","a=1\nb=2")==1 && !strcmp(line,"sc|objects|ref:1_2|a=1_b=2"));
    assert(AW_SaveCheckListLine(line,12,"objects","ref:12","a=1")==0 && strlen(line)==11);
    assert(AW_SaveCheckListPart("Locals")==AW_SAVECHECK_LIST_LOCALS && AW_SaveCheckListPart("clock")==AW_SAVECHECK_CLOCK &&
           AW_SaveCheckListPart("")==-1 && AW_SaveCheckListPart("list")==-1 && !AW_SaveCheckListPartName(16)[0]);
    assert(AW_SaveCheckListLabel("r83-at_2") && !AW_SaveCheckListLabel("") && !AW_SaveCheckListLabel(NULL));
    here_count=0;effect_count=1;aw_jhist.entry=NULL;
    aw_state.items.block=NULL;aw_state.items.count=0;aw_state.count[AW_GLOBAL]=0;
    memset(&aw_ledger,0,sizeof(aw_ledger));
}
int main(void){
    int slot,i;void (*chosen)(void *,int);
    rules();
    for(slot=0;slot<AW_SAVE_SLOTS;slot++){gen[slot]=-1;empty_state[slot]=AW_SLOT_EMPTY;}
    AW_SaveCmdInit();
    assert(command_count==5);
    /* the game as it is: Hors outdoors at Seyda Neen, the clock running */
    strcpy(aw_story.name,"Hors");aw_character.level=3;
    sv.active=true;strcpy(sv.name,"seyda");svs.maxclients=1;svs.clients=&client;client.edict=&player_edict;
    player_edict.v.origin[0]=1234;player_edict.v.origin[1]=-567;player_edict.v.origin[2]=89;
    clock_ready=1;cell_kind=1;
    strcpy(facts[0].story.name,"Hors");facts[0].character.level=3;strcpy(facts[0].scene,"seyda");
    facts[0].position[0]=1234;facts[0].position[1]=-567;facts[0].position[2]=89;saved_clock(&facts[0],2,(9*60+12)*60000);

    /* no character folder yet: the quick save key's rule, nothing written; nothing to load */
    run("aw_dbg_quicksave",NULL,NULL,NULL);
    assert(has("dbg quicksave: refused: no character yet") && !writes);
    run("aw_dbg_quickload",NULL,NULL,NULL);assert(has("dbg quickload: refused: no character yet") && !reads);
    run("aw_loadgame",NULL,NULL,NULL);assert(has("dbg loadgame: refused: no character yet") && !box_active);
    profile=0xabcd;

    /* dbg quicksave: the game's line, then the fixed one naming the slot and the file the save went to */
    run("aw_dbg_quicksave",NULL,NULL,NULL);
    assert(writes==1 && gen[0]==0 && has("Saved Quicksave (1000 bytes, generation 9).\n"));
    assert(has("dbg quicksave: saved slot 0 (Quicksave) file saves/p0000abcd/m00a.aws; character Hors, level 3; game 18 "
               "Last Seed 9 a.m. (09:12, day 3); map seyda (Seyda Neen); cell CELL -2,-9; region Bitter Coast Region; "
               "local XYZ 1234 -567 89\n"));
    run("aw_dbg_quicksave",NULL,NULL,NULL);assert(has(" file saves/p0000abcd/m00b.aws; "));   /* the other generation */
    run("aw_dbg_quicksave","1",NULL,NULL);assert(has("dbg quicksave: refused: the quicksave is slot 0") && writes==2);
    /* indoors: the room's number and cell id as the debug HUD shows them */
    cell_kind=2;room=412;
    run("aw_dbg_quicksave",NULL,NULL,NULL);assert(has("; cell INT 412 Seyda Neen, Census and Excise Office; local XYZ"));
    room=0;run("aw_dbg_quicksave",NULL,NULL,NULL);assert(has("; cell Seyda Neen, Census and Excise Office; local XYZ"));
    cell_kind=1;
    /* refused: the game's own line and cause, then the fixed refusal with the same cause */
    not_allowed="noclip is on";i=writes;
    run("aw_dbg_quicksave",NULL,NULL,NULL);
    assert(has("You cannot save your game right now: noclip is on.\n") && has("dbg quicksave: refused: noclip is on\n"));
    not_allowed=NULL;write_fails=1;
    run("aw_dbg_quicksave",NULL,NULL,NULL);assert(has("dbg quicksave: refused: Quicksave: the write or its read-back failed\n"));
    write_fails=0;busy=1;
    run("aw_dbg_quicksave",NULL,NULL,NULL);
    assert(has("dbg quicksave: queued slot 0 (Quicksave); character Hors, level 3; ") &&
           has("; written when the running script step ends\n") && !strstr(printed," file saves/"));
    busy=0;
    /* the clock not started: the time is said unknown, never made up */
    clock_ready=0;run("aw_dbg_quicksave",NULL,NULL,NULL);assert(has("; character Hors, level 3; game time unknown; map seyda"));
    clock_ready=1;

    /* dbg savegame: the first free manual slot, the slots left after it */
    i=writes;
    run("aw_savegame",NULL,NULL,NULL);
    assert(writes==i+1 && gen[1]==0 && has("Saved Manual 1 ") &&
           has("dbg savegame: saved slot 1 (Manual 1) file saves/p0000abcd/m01a.aws; character Hors, level 3; game 18 "
               "Last Seed 9 a.m. (09:12, day 3); map seyda (Seyda Neen); cell CELL -2,-9; region Bitter Coast Region; "
               "local XYZ 1234 -567 89; manual slots left 3\n"));
    empty_state[2]=AW_SLOT_UNREADABLE;gen[2]=-1;   /* a damaged file is never taken as free */
    run("aw_savegame",NULL,NULL,NULL);assert(gen[3]==0 && has("dbg savegame: saved slot 3 (Manual 3) ") && has("; manual slots left 1\n"));
    run("aw_savegame","Manual","4",NULL);assert(gen[4]==0 && has("saved slot 4 (Manual 4) ") && has("; manual slots left 0\n"));
    empty_state[2]=AW_SLOT_EMPTY;gen[2]=0;facts[2]=facts[0];
    /* all four used, none named: listed, nothing written */
    i=writes;
    run("aw_savegame",NULL,NULL,NULL);
    assert(writes==i && count("dbg savegame: used slot ")==4 && has("dbg savegame: used slot 2 (Manual 2) file saves/p0000abcd/m02a.aws; ") &&
           has("dbg savegame: refused: all 4 manual slots are used; name the one to write over (dbg savegame 1-4)\n"));
    /* named: written over */
    run("aw_savegame","2",NULL,NULL);assert(writes==i+1 && gen[2]==1 && has("dbg savegame: saved slot 2 (Manual 2) file saves/p0000abcd/m02b.aws; "));
    run("aw_savegame","Manual 3",NULL,NULL);assert(writes==i+2 && has("dbg savegame: saved slot 3 (Manual 3) file saves/p0000abcd/m03b.aws; "));
    /* not a manual slot, no slot, too many words: refused, nothing written */
    run("aw_savegame","0",NULL,NULL);assert(has("dbg savegame: refused: slot 0 (Quicksave) is not a manual slot") && has("dbg quicksave writes the quicksave"));
    run("aw_savegame","Autosave","1",NULL);assert(has("dbg savegame: refused: slot 5 (Autosave 1) is not a manual slot"));
    run("aw_savegame","bogus",NULL,NULL);assert(has("dbg savegame: refused: bogus names no save slot"));
    run("aw_savegame","Manual","1","x");assert(has("dbg savegame: refused: too many words"));
    assert(writes==i+2);
    not_allowed="a book or a scroll is open";run("aw_savegame","1",NULL,NULL);
    assert(has("dbg savegame: refused: a book or a scroll is open\n") && writes==i+3);
    not_allowed=NULL;

    /* dbg quickload: this character's quicksave, its file and facts from the save itself (no cell: a save's is known
     * once loaded) */
    strcpy(sv.name,"balmora");   /* the game is elsewhere now: the line says the save's place */
    run("aw_dbg_quickload",NULL,NULL,NULL);
    assert(reads==1 && read_slot==0);
    assert(has("dbg quickload: loading slot 0 (Quicksave) file saves/p0000abcd/m00"));
    assert(has("; character Hors, level 3; game 18 Last Seed 9 a.m. (09:12, day 3); map seyda (Seyda Neen); local XYZ "
               "1234 -567 89\n"));
    /* a slot by number or label */
    gen[6]=0;facts[6]=facts[0];strcpy(facts[6].scene,"nowhere-map");saved_clock(&facts[6],40,(13*60+5)*60000);
    run("aw_dbg_quickload","Autosave","2",NULL);
    assert(read_slot==6 && has("dbg quickload: loading slot 6 (Autosave 2) file saves/p0000abcd/a02a.aws; ") &&
           has("; game 56 Last Seed 1 p.m. (13:05, day 41); map nowhere-map; local XYZ"));
    /* a save of a game before the clock, and globals past the save's own table: time unknown, never the current game's */
    gen[7]=1;facts[7]=facts[0];memset(&facts[7].state,0,sizeof(facts[7].state));
    run("aw_dbg_quickload","7",NULL,NULL);assert(has("dbg quickload: loading slot 7 (Autosave 3) file saves/p0000abcd/a03b.aws; character Hors, level 3; game time unknown; "));
    /* nothing to load: why, nothing loaded */
    i=reads;
    run("aw_dbg_quickload","8",NULL,NULL);assert(reads==i && has("dbg quickload: refused: slot 8 (Autosave 4) holds no save of this character\n"));
    empty_state[9]=AW_SLOT_OTHER_DATA;
    run("aw_dbg_quickload","9",NULL,NULL);assert(has("dbg quickload: refused: slot 9 (Autosave 5) holds a save of other game data"));
    empty_state[10]=AW_SLOT_UNREADABLE;
    run("aw_dbg_quickload","10",NULL,NULL);assert(has("dbg quickload: refused: slot 10 (Autosave 6) holds no save this build can read"));
    run("aw_dbg_quickload","p0000abcd","0",NULL);assert(has("dbg quickload: refused: p0000abcd 0 names no save slot"));
    assert(reads==i);
    read_refuse=1;run("aw_loadgame","0",NULL,NULL);
    assert(reads==i+1 && has("dbg loadgame: refused: the load was refused (the line above says why)") && !strstr(printed,"loading slot"));
    read_refuse=0;

    /* dbg loadgame alone: the character's saves on the console, a line each, and in the list box */
    run("aw_loadgame",NULL,NULL,NULL);
    assert(box_active && box.count==7);   /* slots 0, 1, 2, 3, 4, 6, 7 */
    assert(count("dbg loadgame: has slot ")==7 && has("dbg loadgame: has slot 6 (Autosave 2) file saves/p0000abcd/a02a.aws; "));
    assert(has("dbg loadgame: listed 7 saves of Hors; choose one in the list, or dbg loadgame SLOT\n"));
    assert(!strcmp(box.title,"Load game: Hors"));
    assert(!strncmp(box.label(box.ctx,0)," 0 Quicksave   18 Last Seed 9 a.m.  Seyda Neen",46));
    assert(strstr(box.label(box.ctx,5),"Autosave 2") && strstr(box.label(box.ctx,5),"56 Last Seed 1 p.m.  nowhere-map"));
    assert(strstr(box.label(box.ctx,6),"time unknown"));
    assert(box.detail && strstr(box.detail(box.ctx,5),"saves/p0000abcd/a02a.aws; Hors, level 3; map nowhere-map; local XYZ 1234 -567 89"));
    assert(!box.label(box.ctx,7)[0] && !box.label(box.ctx,-1)[0]);
    /* a choice loads that save, with the fixed line; the close gives the rows back */
    printed[0]=0;chosen=box.chosen;chosen(box.ctx,5);
    assert(read_slot==6 && has("dbg loadgame: loading slot 6 (Autosave 2) file saves/p0000abcd/a02a.aws; "));
    box.closed(box.ctx);box_active=0;
    assert(!box.label(box.ctx,0)[0]);
    /* another list open, or the box not allowed now: said, the slot form named */
    box_active=1;run("aw_loadgame",NULL,NULL,NULL);assert(has("dbg loadgame: refused: another list is open"));
    box_active=0;box_open_ok=0;run("aw_loadgame",NULL,NULL,NULL);
    assert(has("dbg loadgame: listed 7 saves") && has("dbg loadgame: the list cannot open now; name the slot (dbg loadgame SLOT)\n"));
    box_open_ok=1;
    /* a named file: dbg savegame file NAME writes it (no slot touched) and names its full path; dbg loadgame file NAME
     * loads it, the character the file holds */
    i=writes;
    run("aw_savegame","file","run-7",NULL);
    assert(file_writes==1 && writes==i && has("Saved File run-7 (1000 bytes, generation 9) to DH0:AmiWind/id1/saves/files/run-7.aws.\n"));
    assert(has("dbg savegame: saved file saves/files/run-7.aws; character Hors, level 3; game 18 Last Seed 9 a.m. (09:12, "
               "day 3); map balmora") && has("; cell CELL -2,-9; region Bitter Coast Region; local XYZ 1234 -567 89; path "
               "DH0:AmiWind/id1/saves/files/run-7.aws\n"));
    run("aw_savegame","FILE","bad.name",NULL);
    assert(file_writes==1 && has("dbg savegame: refused: bad.name is no save file name (1 to 24 letters, digits, - and _"));
    run("aw_savegame","file",NULL,NULL);assert(has("dbg savegame: refused: name one file: dbg savegame file NAME"));
    run("aw_savegame","file","a","b");assert(has("dbg savegame: refused: name one file: ") && has("saves/files)"));
    not_allowed="noclip is on";run("aw_savegame","file","run-8",NULL);
    assert(has("dbg savegame: refused: noclip is on\n") && !strstr(printed,"saved file"));
    not_allowed=NULL;busy=1;run("aw_savegame","file","run-8",NULL);
    assert(has("dbg savegame: refused: inside a script step\n"));
    busy=0;
    i=reads;
    run("aw_loadgame","file","run-7",NULL);
    assert(file_reads==1 && reads==i && !strcmp(file_read,"run-7"));
    assert(has("dbg loadgame: loading file saves/files/run-7.aws; character Hors, level 3; game 18 Last Seed 9 a.m. "
               "(09:12, day 3); map seyda (Seyda Neen); local XYZ 1234 -567 89; path DH0:AmiWind/id1/saves/files/run-7.aws\n"));
    run("aw_loadgame","file","run-9",NULL);
    assert(file_reads==1 && has("dbg loadgame: refused: saves/files/run-9.aws is no save this build loads"));
    run("aw_loadgame","file","../run-7",NULL);assert(file_reads==1 && has("dbg loadgame: refused: ../run-7 is no save file name"));
    read_refuse=1;run("aw_loadgame","file","run-7",NULL);
    assert(file_reads==2 && has("dbg loadgame: refused: the load was refused") && !strstr(printed,"loading file"));
    read_refuse=0;
    savecheck();
    savecheck_list();
    /* a character with no save */
    for(slot=0;slot<AW_SAVE_SLOTS;slot++)gen[slot]=-1;
    run("aw_loadgame",NULL,NULL,NULL);assert(has("dbg loadgame: refused: this character has no save to load yet\n") && !box_active);
    puts("savecmd ok");
    return 0;
}
