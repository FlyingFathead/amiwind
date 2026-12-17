/* SPDX-License-Identifier: GPL-3.0-only
 * ALCHEMY-NAME-AND-REPEAT-74: the alchemy window (aw_alchemy.c) driven by its own keys over the item catalogue and
 * alchemy/settings.txt that tools/prepare_inventory.py writes from a synthetic master (tests/test_alchemy.py
 * AlchemyWindowTests; folder in argv[1]): two ingredients sharing Restore Fatigue (Test Root, 3 carried; Test Leaf, 5),
 * a mortar. The checks, by OpenMW 0.53 mwgui/alchemywindow.cpp and mwmechanics/alchemy.cpp:
 * - the ingredient list draws each row's picture through the inventory's row-picture code (AW_WorldUIRowPicture);
 * - the name box is filled with the suggestion (the first effect, suggestPotionName) when it changes, typed over (Tab,
 *   Shift for capitals, the first key replacing the suggestion), kept while the suggestion stays (update 412-419);
 * - Create with an empty name is refused with the game's sNotifyMessage37 from the image's settings, nothing used up;
 * - more than one potion possible: the inventory's count box (AW_WorldUICountBox) asks, 1 to the fewest carried
 *   (countPotionsToBrew); its OK makes that many, each its own roll, one line ("You created a potion Tonic (2)") and
 *   one sound (createPotions), the ingredients used up per potion, a skill use each;
 * - one possible: made at once, no box, the game's line alone;
 * - the made potion keeps the typed name as a made item and so in the inventory's row (AW_InventoryRead aw_made_N);
 *   two names for the same effects make two kinds (getRecord), the same name the same kind again;
 * - failed rolls use up their ingredients, one failure line and sound, nothing made;
 * - the test words: aw_inventory alchemy name "TEXT", create N.
 * On the engine before v0.0.74-dev8 the name is always the suggestion, Create makes one potion and the list has no
 * pictures: this does not build there. */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_actorstate.h"
#include "aw_alchemy.h"
#include "aw_cast.h"
#include "aw_character.h"
#include "aw_statswin.h"
#include "aw_ledger.h"
#include "aw_spelllist.h"
#include <assert.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
static edict_t entities[8];
char *pr_strings;
edict_t *sv_player;
aw_character_t aw_character;
cmd_source_t cmd_source;
static const char *folder;
int Chim_Active(void){return 0;}
int AW_SceneryCount(void){return 0;}
int AW_StoryRestricted(void){return 0;}
/* the console: the last lines kept */
static char console[16384];
void Con_Printf(char *format,...){
    va_list a;char line[1024];
    va_start(a,format);vsnprintf(line,sizeof(line),format,a);va_end(a);
    if(strlen(console)+strlen(line)>=sizeof(console))console[0]=0;
    strcat(console,line);
}
int COM_FOpenFile(char *name,FILE **file){
    char path[512];long size;
    *file=NULL;
    if(strcmp(name,"inventory/items.awi") && strcmp(name,"alchemy/settings.txt"))return -1;
    snprintf(path,sizeof(path),"%s/%s",folder,name);
    if(!(*file=fopen(path,"rb")))return -1;
    fseek(*file,0,SEEK_END);size=ftell(*file);rewind(*file);
    return (int)size;
}
void CDAudio_Update(void){}
void S_ExtraUpdate(void){}
edict_t *EDICT_NUM(int i){assert(i>=0 && i<8);return &entities[i];}
/* the fighters' potions live in aw_alchemy.c since NPC-DRINK-POTIONS-74 (aw_combat.c calls them through these two hooks);
   the window never reaches them: a fighter's drink is not one of its keys */
int (*aw_combat_potion_effects)(int item,aw_spell_effect_t *e,aw_mgef_t *m,int max);
int (*aw_combat_potion_drink)(struct edict_s *e,const aw_spell_effect_t *fx,const aw_mgef_t *m,int n);
int AW_ActorItemId(int item,char *out,int capacity){(void)item;(void)out;(void)capacity;assert(0);return 0;}
int NUM_FOR_EDICT(edict_t *e){assert(e>=entities && e<entities+8);return (int)(e-entities);}
sfx_t *S_PrecacheSound(char *sample){(void)sample;assert(0);return NULL;}
void S_StartSound(int entnum,int entchannel,sfx_t *sfx,vec3_t origin,float fvol,float attenuation){
    (void)entnum;(void)entchannel;(void)sfx;(void)origin;(void)fvol;(void)attenuation;assert(0);}
edict_t *ED_Alloc(void){assert(0);return NULL;}
void ED_Free(edict_t *e){(void)e;assert(0);}
char *ED_NewString(char *name){(void)name;assert(0);return NULL;}
void SV_LinkEdict(edict_t *e,qboolean triggers){(void)e;(void)triggers;}
model_t *Mod_ForName(char *name,qboolean crash){(void)name;(void)crash;assert(0);return NULL;}
void *Cache_Check(cache_user_t *cache){(void)cache;assert(0);return NULL;}
void AW_UIPickupNotice(const char *name,double duration){(void)name;(void)duration;}
void AW_CombatEquipmentStore(void){}
void AW_CombatEquipmentChanged(void){}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *pass){
    trace_t tr;(void)start;(void)mins;(void)maxs;(void)type;(void)pass;
    memset(&tr,0,sizeof(tr));tr.fraction=1;VectorCopy(end,tr.endpos);return tr;
}
int SV_PointContents(vec3_t p){(void)p;return CONTENTS_EMPTY;}
double Sys_FloatTime(void){return 0;}
void Q_strncpy(char *dest,char *src,int count){strncpy(dest,src,(size_t)count);}
int Q_atoi(char *str){return atoi(str);}

/* the rolls (aw_roll.h AW_Roll draws rand()): ROLL is what AW_Roll(100) gives next */
static int roll=0;
int rand(void){return (int)(((unsigned long long)roll*((unsigned long long)RAND_MAX+1ULL)+99ULL)/100ULL);}
/* the keyboard's Shift (keys.c) */
int shift_down,keyshift[256];

/* the player: Alchemy from the sheet (no actor record) */
static int alchemy_skill=100,skill_uses,lands;
aw_actor_t *AW_MwscriptPlayerRecord(void){return NULL;}
float AW_ActorStat(const aw_actor_t *a,int stat){(void)a;(void)stat;return 0;}
int AW_StatsSheet(aw_stats_sheet_t *out){
    memset(out,0,sizeof(*out));out->skills[16]=(short)alchemy_skill;out->attributes[1]=50;out->attributes[7]=50;return 1;
}
const char *AW_StatsAttributeName(int i){static const char *const n[8]={"Strength","Intelligence","Willpower",
    "Agility","Speed","Endurance","Personality","Luck"};return i>=0 && i<8?n[i]:"?";}
const char *AW_StatsSkillName(int i){return i==16?"Alchemy":"Skill";}
float AW_CombatPlayerFatigue(float *maximum){*maximum=100;return 100;}
float AW_CastFatigueTerm(float base,float mult,float current,float maximum){(void)base;(void)mult;(void)current;(void)maximum;return 1;}
int AW_EffectHarmful(int effect){(void)effect;return 0;}
void AW_LevelupUse(int skill,int use,float times){assert(skill==16);(void)use;(void)times;skill_uses++;}
int AW_MwscriptLand(struct edict_s *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,int range,int source){
    (void)target;(void)e;(void)m;(void)range;(void)source;lands++;return n;
}
/* the magic effects: Restore Fatigue (77), Drain Attribute (17), Water Walking (1), each of cost 1 */
int AW_ActorMagicEffect(int index,aw_mgef_t *out){
    memset(out,0,sizeof(*out));out->base_cost=1;
    if(index==77)strcpy(out->name,"Restore Fatigue");
    else if(index==17)strcpy(out->name,"Drain Attribute");
    else if(index==1)strcpy(out->name,"Water Walking");
    else return 0;
    return 1;
}
int AW_SpellEffectText(const aw_sl_effect_t *e,int flags,char *out,int size){(void)e;(void)flags;snprintf(out,size,"effect");return 1;}

/* the made items (aw_actorstate.c's list, as it keeps them; the save of them: tests/test_actorstate.py) */
static aw_made_item_t made[8];static int made_count;
int AW_MadeItemCount(void){return made_count;}
const aw_made_item_t *AW_MadeItemAt(int i){return i>=0 && i<made_count?&made[i]:NULL;}
int AW_MadeItemAdd(const aw_made_item_t *m){
    if(made_count>=8)return -1;
    made[made_count]=*m;made[made_count].name[sizeof(m->name)-1]=0;
    return made_count++;
}

/* the screen: the window's texts, its row pictures, the notices and sounds */
typedef struct {int x,y,width;char value[160];} text_t;
static text_t texts[96];static int ntexts;
static char pictures[8][64];static int npictures;
static char notice_line[160],sound_last[64];static int sounds;
void AW_SmallStringColor(int x,int y,int width,const char *s,int c){
    (void)c;assert((int)strlen(s)*4<=width);
    if(ntexts<96){texts[ntexts].x=x;texts[ntexts].y=y;texts[ntexts].width=width;
                  snprintf(texts[ntexts].value,sizeof(texts[0].value),"%s",s);ntexts++;}
}
static const text_t *shown(const char *value){
    int i;for(i=0;i<ntexts;i++)if(!strcmp(texts[i].value,value))return &texts[i];
    return NULL;
}
void AW_UIFill(int x,int y,int w,int h,int c){(void)x;(void)y;(void)w;(void)h;(void)c;}
void AW_UIBox(int x,int y,int w,int h){(void)x;(void)y;(void)w;(void)h;}
int AW_UIColor(int r,int g,int b){return (r+g+b)&255;}
void AW_UISmallBegin(void){}
void AW_UISmallEnd(void){}
void AW_UITextCentred(int x,int y,int w,int h,const char *s,int c){(void)x;(void)y;(void)w;(void)h;(void)s;(void)c;}
void AW_UIScrollbar(int x,int y,int h,int total,int visible,int top){(void)x;(void)y;(void)h;(void)total;(void)visible;(void)top;}
int AW_UIScrollHit(int mx,int my,int x,int y,int h,int total,int visible,int top){
    (void)mx;(void)my;(void)x;(void)y;(void)h;(void)total;(void)visible;(void)top;return -1;
}
void AW_UISubtitle(const char *who,const char *line,double seconds){(void)who;(void)seconds;snprintf(notice_line,sizeof(notice_line),"%s",line);}
void S_LocalSound(char *name){snprintf(sound_last,sizeof(sound_last),"%s",name);sounds++;}
int (*aw_title_bar)(int x,int y,int w,const char *title);
int AW_WorldUIRowPicture(int slot,const char *id,int x,int y){
    assert(slot>=0 && slot<6 && x==164 && y==30+16*slot);
    if(npictures<8)snprintf(pictures[npictures++],64,"%s",id);
    return 1;
}

/* the panel and the count box (aw_worldui.c) */
static void (*panel_draw)(void);static int (*panel_key)(int key,int mouse_x,int mouse_y);static void (*panel_closed)(void);
static char box_question[96];static int box_max;static void (*box_ok)(int count);
int AW_WorldUIOpenPanel(void (*draw)(void),int (*key)(int key,int mouse_x,int mouse_y),void (*closed)(void)){
    panel_draw=draw;panel_key=key;panel_closed=closed;return 1;
}
void AW_WorldUIClose(void){void (*c)(void)=panel_closed;panel_draw=NULL;panel_key=NULL;panel_closed=NULL;box_ok=NULL;if(c)c();}
int AW_WorldUICountBox(const char *question,int max,void (*ok)(int count)){
    if(!panel_draw || max<2 || !ok)return 0;
    snprintf(box_question,sizeof(box_question),"%s",question);box_max=max;box_ok=ok;return 1;
}
int AW_WorldUICountBoxOpen(void){return box_ok!=NULL;}
static void box_answer(int count){void (*ok)(int count)=box_ok;assert(ok);box_ok=NULL;ok(count);}

/* the hooks aw_alchemy.c sets (aw_worldui.c and aw_inventory.c in the engine) */
int (*aw_worldui_use)(const aw_inventory_item_t *it);
void (*aw_worldui_alchemy_open)(void);
const char *(*aw_worldui_icon_id)(const char *id);
static xcommand_t commands[4];static int ncommands;
void Cmd_AddCommand(char *name,xcommand_t f){(void)name;if(ncommands<4)commands[ncommands++]=f;}
static char *args[8];static int nargs;
int Cmd_Argc(void){return nargs;}
char *Cmd_Argv(int i){return i>=0 && i<nargs?args[i]:"";}
static void run(const char *a1,const char *a2,const char *a3){
    static char w0[]="aw_inventory",w1[64],w2[64],w3[64];
    args[0]=w0;nargs=1;
    if(a1){snprintf(w1,64,"%s",a1);args[nargs++]=w1;}
    if(a2){snprintf(w2,64,"%s",a2);args[nargs++]=w2;}
    if(a3){snprintf(w3,64,"%s",a3);args[nargs++]=w3;}
    console[0]=0;assert(aw_inventory_command && aw_inventory_command());
}

static void draw(void){ntexts=0;npictures=0;assert(panel_draw);panel_draw();}
static void key(int k){assert(panel_key);panel_key(k,0,0);}
static void type(const char *s){
    for(;*s;s++){
        int c=(unsigned char)*s;
        shift_down=c>='A' && c<='Z';
        key(shift_down?c-'A'+'a':c);
    }
    shift_down=0;
}
static int carried(const char *id){return AW_StateGet(&aw_state,AW_ITEM,id);}
static const char *status_name(void){
    static char name[64];const char *p;
    run("alchemy","status",NULL);p=strstr(console,"  name ");assert(p);
    sscanf(p+7,"%63[^,]",name);return name;
}
static unsigned long open_bytes;
int main(int argc,char **argv){
    aw_inventory_item_t it;int i;
    assert(argc==2);folder=argv[1];aw_ledger_on=0;
    for(i=0;i<256;i++)keyshift[i]=i>='a' && i<='z'?i-'a'+'A':i;
    sv.active=1;svs.maxclients=1;cmd_source=src_command;
    memset(&aw_state,0,sizeof(aw_state));
    aw_inventory_made_item=AW_MadeItemAt;
    AW_AlchemyInit();
    assert(aw_worldui_alchemy_open && aw_inventory_command && ncommands==1);
    assert(AW_ItemAdd(&aw_state,"ingred_test_01",3) && AW_ItemAdd(&aw_state,"ingred_test_02",5));
    assert(AW_ItemAdd(&aw_state,"apparatus_test_mortar",1));

    /* the window from the mortar: the two ingredients listed by name, each with its picture */
    assert(AW_InventoryRead("apparatus_test_mortar",&it) && aw_worldui_use(&it)==2);
    aw_worldui_alchemy_open();assert(panel_draw && AW_AlchemyActive());
    {const char *b=strstr(console,"apparatus carried; ");assert(b && sscanf(b+19,"%lu",&open_bytes)==1 && open_bytes>0);}
    draw();
    assert(npictures==2 && !strcmp(pictures[0],"ingred_test_02") && !strcmp(pictures[1],"ingred_test_01"));
    assert(shown("Test Leaf (5)") && shown("Test Leaf (5)")->x==164+18 && shown("Test Root (3)"));
    assert(shown("Name:") && shown("Enter add  1-4 out  C create  Tab name  Esc close"));
    assert(!strcmp(status_name(),"-"));

    /* both ingredients in: the box takes the suggested name, Restore Fatigue */
    key(K_ENTER);key('s');key('e');
    assert(!strcmp(status_name(),"Restore Fatigue") && strstr(console,"name box: not typing, as suggested; most 3"));
    /* Tab: the keys type into the box; the first replaces the suggestion; Shift gives capitals */
    key(K_TAB);type("Tonic");draw();
    assert(shown("Tonic_") && shown("Type the name  Enter create  Tab list  Esc close"));
    assert(!strcmp(status_name(),"Tonic") && strstr(console,"name box: typing, typed; most 3"));
    /* Backspace erases; the list's keys (e add, c create) type while the box has them */
    key(K_BACKSPACE);type("ce");assert(!strcmp(status_name(),"Tonice") && !made_count);
    key(K_BACKSPACE);key(K_BACKSPACE);type("c");assert(!strcmp(status_name(),"Tonic"));

    /* Create (Enter in the box): three possible, the count box asks; nothing made yet */
    roll=0;sounds=0;
    key(K_ENTER);
    assert(AW_WorldUICountBoxOpen() && box_max==3 && !strcmp(box_question,"Create Tonic?") && !made_count && !sounds);
    /* OK with 2: two potions, each its own roll; one record, carried twice; ingredients used per potion */
    box_answer(2);
    assert(made_count==1 && !strcmp(made[0].name,"Tonic") && made[0].cast_type==AW_MADE_POTION && made[0].effects==1);
    assert(made[0].effect[0].effect==77 && carried("aw_made_0")==2);
    assert(carried("ingred_test_01")==1 && carried("ingred_test_02")==3 && skill_uses==2);
    assert(!strcmp(notice_line,"You created a potion Tonic (2)") && sounds==1 && !strcmp(sound_last,"alchemy/success.wav"));
    /* the made potion's row: the typed name (the inventory list, the information box, the drink notice read it) */
    assert(AW_InventoryRead("aw_made_0",&it) && !strcmp(it.name,"Tonic") && it.category==AW_INV_POTION);
    /* the typed name stays while the suggestion does */
    assert(!strcmp(status_name(),"Tonic"));

    /* an empty name: refused with the game's line from the image (sNotifyMessage37; the synthetic master's words),
     * nothing used, no sound, no box */
    for(i=0;i<5;i++)key(K_BACKSPACE);
    assert(!strcmp(status_name(),"-"));
    sounds=0;key(K_ENTER);
    assert(!strcmp(notice_line,"Name the potion first.") && !sounds && !AW_WorldUICountBoxOpen());
    assert(made_count==1 && carried("ingred_test_01")==1 && carried("ingred_test_02")==3);

    /* another name for the same potion: one possible (one Root left), made at once without the box: a second kind */
    type("Morning Draught");assert(!strcmp(status_name(),"Morning Draught"));
    sounds=0;key(K_ENTER);
    assert(!AW_WorldUICountBoxOpen() && made_count==2 && !strcmp(made[1].name,"Morning Draught"));
    assert(made[1].effects==made[0].effects && !memcmp(made[1].effect,made[0].effect,sizeof(made[0].effect[0])));
    assert(carried("aw_made_1")==1 && carried("aw_made_0")==2 && carried("ingred_test_01")==0);
    assert(!strcmp(notice_line,"You created a potion") && sounds==1);
    assert(AW_InventoryRead("aw_made_1",&it) && !strcmp(it.name,"Morning Draught"));
    /* the Root ran out: its slot emptied, the suggestion changed (none), the box with it */
    assert(!strcmp(status_name(),"-"));

    /* the same name again, in the window opened anew: the same kind (OpenMW getRecord) */
    assert(AW_ItemAdd(&aw_state,"ingred_test_01",2));
    AW_WorldUIClose();assert(!AW_AlchemyActive());
    aw_worldui_alchemy_open();assert(AW_AlchemyActive());
    run("alchemy","add","ingred_test_01");run("alchemy","add","ingred_test_02");
    assert(!strcmp(status_name(),"Restore Fatigue"));
    run("alchemy","name","Tonic");assert(!strcmp(status_name(),"Tonic"));
    run("alchemy","create","1");
    assert(strstr(console,"DIAGNOSTIC alchemy made 1.") && made_count==2 && carried("aw_made_0")==3);

    /* failed rolls: a weak alchemist, the count box's 1 made of none: the ingredients used up, one failure line */
    alchemy_skill=5;roll=99;sounds=0;
    assert(carried("ingred_test_01")==1 && carried("ingred_test_02")==1);
    assert(AW_ItemAdd(&aw_state,"ingred_test_01",1) && AW_ItemAdd(&aw_state,"ingred_test_02",1));
    run("alchemy","name","Weak");
    key('c');assert(AW_WorldUICountBoxOpen() && box_max==2 && !strcmp(box_question,"Create Weak?"));
    box_answer(2);
    assert(made_count==2 && carried("ingred_test_01")==0 && carried("ingred_test_02")==0);
    assert(!strcmp(notice_line,"Your potion failed.") && sounds==1 && !strcmp(sound_last,"alchemy/fail.wav"));

    /* closed: its state freed (the sanitizer's leak check) */
    AW_WorldUIClose();assert(!AW_AlchemyActive());
    printf("aga_alchemy_window_test: name box, count box, pictures, %d kinds made; %lu bytes while open (this host)\n",
           made_count,open_bytes);
    return 0;
}
