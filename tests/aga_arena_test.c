/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_arena.c (the Vivec Arena debug minigame) with the gallery session and
 * the combat layer stubbed: the commands and aliases (dbgmode, testarena),
 * the opponent choice (default fighter, by name, record ID, gallery number,
 * stand-in, refusals, list, next/prev), the map choice (pit, gallery floor,
 * here), spectators leaving and the opponent arriving with the residents'
 * box, both fighters placed on the pit floor facing each other at full
 * health, the title card -> fight -> result flow, the result keys (rematch,
 * same seed, next, pick, leave) and the setup hook. */
#include "quakedef.h"
#include "aw_combat.h"
#include "aw_character.h"
#include "aw_arena_menu.h"
#include <assert.h>

server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;static int loading;int AW_LoadingScreen(void){return loading;}
keydest_t key_dest;viddef_t vid;
char *pr_strings;double realtime;aw_character_t aw_character;
static char strings[2048];static int string_at=1;
static edict_t edicts[16];static client_t client;static model_t fighter_model,gallery_model;
static eval_t source_id[16];
static int have_pit,have_floor,enters,reloads,leaves,engages,clears,toggles,box_sets,frees,model_loads;
static char entered_map[32],queued[128],last_layout[160],printed[4096];
static float box_low[3],box_high[3],seed_cvar,seed_at_engage;
static aw_combat_stats_t stats;static aw_fighter_t engaged;

char *ED_NewString(char *s){int at=string_at;strcpy(strings+at,s);string_at+=strlen(s)+1;return strings+at;}
edict_t *EDICT_NUM(int n){return &edicts[n];}
edict_t *ED_Alloc(void){edict_t *e=&edicts[sv.num_edicts++];memset(e,0,sizeof(*e));return e;}
void ED_Free(edict_t *e){e->free=1;frees++;}
eval_t *GetEdictFieldValue(edict_t *e,char *name){return strcmp(name,"aw_source_id")?NULL:&source_id[e-edicts];}
void SetMinMaxSize(edict_t *e,float *lo,float *hi,qboolean rotate){(void)rotate;VectorCopy(lo,e->v.mins);VectorCopy(hi,e->v.maxs);
    VectorCopy(lo,box_low);VectorCopy(hi,box_high);box_sets++;}
static int linked[16];
void SV_LinkEdict(edict_t *e,qboolean touch){(void)touch;linked[e-edicts]=1;}
/* A linked body as world.c SV_ClipToLinks takes it: none for MOVE_NOMONSTERS, the sliding boxes left out for
 * MOVE_NOBODIES, a standing person's SOLID_BBOX always hit; the mover stops 1/32 before it (ARENA-DUEL-GUEST-ON-OWN-BODY-78:
 * without bodies here the duel's guest standing on its own body was never seen). */
static void against(trace_t *t,vec3_t a,vec3_t mi,vec3_t ma,vec3_t b,edict_t *o){
    float enter=-1,leave=1,d,x,y,s,lo,hi;int i,axis=-1,inside=1;
    for(i=0;i<3;i++){
        lo=o->v.origin[i]+o->v.mins[i]-ma[i];hi=o->v.origin[i]+o->v.maxs[i]-mi[i];d=b[i]-a[i];
        if(a[i]<=lo || a[i]>=hi)inside=0;
        if(d==0){if(a[i]<=lo || a[i]>=hi)return;continue;}
        x=(lo-a[i])/d;y=(hi-a[i])/d;if(x>y){s=x;x=y;y=s;}
        if(x>enter){enter=x;axis=i;}
        if(y<leave)leave=y;
    }
    if(inside){t->startsolid=1;return;}
    if(axis<0 || enter<0 || enter>=leave)return;
    d=b[axis]-a[axis];enter-=.03125f/(d<0?-d:d);if(enter<0)enter=0;
    if(enter>=t->fraction)return;
    t->fraction=enter;for(i=0;i<3;i++)t->endpos[i]=a[i]+(b[i]-a[i])*enter;
    VectorCopy(vec3_origin,t->plane.normal);t->plane.normal[axis]=d<0?1:-1;
}
/* The pit floor: z -116 (original -464 x 0.25). */
trace_t SV_Move(vec3_t a,vec3_t mi,vec3_t ma,vec3_t b,int type,edict_t *e){
    trace_t t;float floor_z=-116-mi[2];int i;
    memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(b,t.endpos);
    if(b[2]<floor_z && a[2]>=floor_z){t.fraction=(a[2]-floor_z)/(a[2]-b[2]);t.endpos[2]=floor_z;t.plane.normal[2]=1;}
    if(type!=MOVE_NOMONSTERS)for(i=2;i<sv.num_edicts;i++){
        edict_t *o=&edicts[i];
        if(o!=e && !o->free && linked[i] && o->v.solid!=SOLID_NOT && !(type==MOVE_NOBODIES && o->v.solid==SOLID_SLIDEBOX))
            against(&t,a,mi,ma,b,o);
    }
    return t;
}
model_t *Mod_ForName(char *name,qboolean crash){(void)crash;model_loads++;return !strncmp(name,"gallery/",8)?&gallery_model:&fighter_model;}
static const char *fighters="AWAF1 2\n"
    "mevil molor\tarena/f1.mdl\tMevil Molor\tidle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 knock:21:4:0.6667 death:25:6:0.3333\n"
    "ultis salam\tarena/f2.mdl\tUltis Salam\tidle:0:4:0.6667 run:4:6:0.1556 attack:10:8:0.1500:0.667 hit:18:3:0.3333 knock:21:4:0.6667 death:25:6:0.3333\n";
int COM_FOpenFile(char *name,FILE **file){
    *file=NULL;
    if(!strcmp(name,"arena/fighters.txt")){*file=fmemopen((void *)fighters,strlen(fighters),"r");return (int)strlen(fighters);}
    if(!strcmp(name,"arena/casts.txt")){static const char *casts="AWAC1\ngroupie\tnobody\naggro\tfargoth, mevil molor\n";
        *file=fmemopen((void *)casts,strlen(casts),"r");return (int)strlen(casts);}
    if(!strcmp(name,"maps/vai000.bsp"))return have_pit?1000:-1;
    if(!strcmp(name,"maps/charplane.bsp"))return have_floor?1000:-1;
    if(!strcmp(name,"combat/sndg.txt")){static const char *sndg="AWSG1 2\n"
            "cliff racer\tcrfoot\tcrfoot\t-\t-\tcrmoan\tcrroar\tcrscream\tfall\n"
            "daedroth\tfootl\tfootr\tswiml\tswimr\tdmoan\tdroar1,droar2\tdscream\tfall\n";
        *file=fmemopen((void *)sndg,strlen(sndg),"r");return (int)strlen(sndg);}
    if(!strncmp(name,"arena/f",7) || !strncmp(name,"gallery/",8) || !strncmp(name,"progs/c_",8))return 5000;
    return -1;
}
/* COMBAT-PLAYGROUND-CREATURE-HUMANOID-61: the actor table's model of a record (aw_actors.c); the cliff racer has one */
int AW_ActorsBaseModel(const char *id,char *model,int size){
    model[0]=0;
    if(strcmp(id,"cliff racer") || size<18)return 0;
    strcpy(model,"progs/c_racer.mdl");return 1;
}
int AW_CombatSettingsLoad(void){return 1;}
int AW_CombatActorLoad(const char *id,aw_fighter_t *out){
    memset(out,0,sizeof(*out));
    if(strcmp(id,"mevil molor") && strcmp(id,"ultis salam") && strcmp(id,"fargoth") && strcmp(id,"caius cosades") &&
       strcmp(id,"cliff racer"))return 0;
    strcpy(out->id,id);strcpy(out->name,!strcmp(id,"fargoth")?"Fargoth":"Someone");out->level=9;out->health=out->health_max=94;
    out->fight=(unsigned char)(!strcmp(id,"fargoth")?90:30);return 1;
}
void (*aw_combat_result)(int won);
int AW_CombatEngage(struct edict_s *e,const aw_fighter_t *f,const char *layout){
    (void)e;engages++;engaged=*f;strcpy(last_layout,layout?layout:"(own frames)");seed_at_engage=seed_cvar;return 1;
}
void AW_CombatClear(void){clears++;}
const aw_fighter_t *aw_combat_player_preset;static int preset_file=1;
static char asked_loadout[32];
int AW_CombatLoadout(const char *name,aw_fighter_t *out,char *chosen){
    strcpy(asked_loadout,name?name:"");
    if(!preset_file || (name && *name && strcmp(name,"fists") && strcmp(name,"sword_shield")))return 0;
    if(chosen)strcpy(chosen,name && *name?name:"fists");
    memset(out,0,sizeof(*out));strcpy(out->name,"Arena Challenger");out->level=9;
    out->health=out->health_max=93;out->fatigue=out->fatigue_max=241;return 1;
}
/* the loadout the hands were given last (ARENA-LOADOUT-WEAPON-LOST-78); "" none */
static char held_loadout[32];
void AW_InventoryLoadout(const char *name){strcpy(held_loadout,name?name:"");}
/* aw_combat.c: the practice loadout of the open world ("" off), given back when the Arena ends */
static char world_loadout[32];static aw_fighter_t world_sheet;static int world_backs;
void AW_CombatWorldLoadout(void){
    world_backs++;aw_combat_player_preset=world_loadout[0]?&world_sheet:NULL;
    AW_InventoryLoadout(world_loadout[0]?world_loadout:NULL);
}
static cvar_t *arena_cvar,*taunt_cvar,*baud_cvar;
void Cvar_RegisterVariable(cvar_t *v){
    v->value=(float)atof(v->string);
    if(!strcmp(v->name,"aw_arena_taunt_seconds"))taunt_cvar=v;else if(!strcmp(v->name,"aw_arena_baud"))baud_cvar=v;else arena_cvar=v;
}
const aw_combat_stats_t *AW_CombatStats(void){return &stats;}
const aw_fighter_t *AW_CombatFighter(struct edict_s *e){(void)e;return &engaged;}
int AW_GalleryArenaEnter(const char *map){enters++;strcpy(entered_map,map);return 1;}
void AW_GalleryArenaReload(void){reloads++;}
void AW_GalleryArenaLeave(void){leaves++;}
int AW_ActorIsDead(edict_t *e){return e && !e->free && e->v.health<=0;}   /* aw_actorhealth.c, for the player */
/* Extras > Vivec Arena (aw_arena_menu.h): a command the menu's page gave, and what came back to the page */
static int menu_asked,menu_returns,menu_leaves,no_session,gallery_on,no_hands;static const char *menu_why;
int AW_MenuArenaAsked(void){int a=menu_asked;menu_asked=0;return a;}
void AW_MenuArenaReturn(const char *why){menu_returns++;menu_why=why;}
void AW_MenuArenaLeave(int loading){assert(!loading);menu_leaves++;}
int AW_GalleryActive(void){return gallery_on;}
int AW_HandTableReady(void){return !no_hands;}
int AW_GalleryArenaBack(vec3_t o,vec3_t a){if(no_session)return 0;o[0]=500;o[1]=0;o[2]=40;a[0]=a[1]=a[2]=0;return 1;}
void AW_GalleryHandsDrawn(edict_t *p){(void)p;}
/* Gallery: #5 is "Caius Cosades" (an NPC), #6 a creature (refused). */
int AW_GalleryFind(const char *search,int index,char *id,char *name,char *model,int *total){
    *total=3;
    if(search && strcmp(search,"5") && strcasecmp(search,"caius cosades"))return 0;
    if(!search && index!=0)return 0;
    strcpy(id,"caius cosades");strcpy(name,"Caius Cosades");strcpy(model,"gallery/m0123456789abcdef.mdl");return 1;
}
void Con_Printf(char *f,...){va_list ap;int n=strlen(printed);va_start(ap,f);if(n<3800)vsnprintf(printed+n,sizeof(printed)-n,f,ap);va_end(ap);}
void Con_ToggleConsole_f(void){toggles++;}
void Sys_Error(char *f,...){(void)f;abort();}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
float Q_atof(char *s){return (float)atof(s);}
static int flee_cvar=0,sounds_rule_on=0;
float Cvar_VariableValue(char *name){assert(!strcmp(name,"aw_combat_seed"));return seed_cvar;}
void Cvar_SetValue(char *name,float v){assert(!strcmp(name,"aw_combat_seed"));seed_cvar=v;}
int AW_CombatRule(int rule,int on){int *r=rule==AW_RULE_FLEE?&flee_cvar:&sounds_rule_on,was=*r;if(on>=0)*r=on;return was;}
/* the sounds mode: the combat sounds (all but critical present) and a creature's generators */
static char played[512];static int plays;
int AW_CombatSoundPlay(int key){char k[8];if(key==AW_SND_CRITICAL)return 0;snprintf(k,sizeof(k),"k%d ",key);strcat(played,k);plays++;return 1;}
void S_LocalSound(char *name){if(strlen(played)+strlen(name)<500){strcat(played,name);strcat(played," ");}plays++;}
/* the combat playground's helpers (aw_animkit.c, aw_anim.c, aw_combat.c): model 4 is a skeletal resident's */
static int cycles,cycle_on,stops,preps,aggro_calls,aggro_hostile;static edict_t *cycled;
int AW_AnimKitSkeletal(int modelindex){return modelindex==4;}
int AW_AnimKitCombatCycle(struct edict_s *e){cycles++;cycled=e;cycle_on=1;return 1;}
int AW_AnimKitLabel(char *out,int size){if(!cycle_on)return 0;snprintf(out,size,"weapononehand: slash");return 1;}
void AW_AnimKitStop(void){stops++;cycle_on=0;}
void AW_AnimPrep(struct edict_s *e){(void)e;preps++;}
static int item_preps;
void AW_ItemsPrep(struct edict_s *e){(void)e;item_preps++;}
int AW_CombatAggro(struct edict_s *e,const aw_fighter_t *f,const char *layout,int disposition,int *rating,float *distance){
    (void)layout;assert(disposition==50);aggro_calls++;
    *distance=(e->v.origin[0]+240)/.25f;*rating=f->fight+(int)(20-.005f*(*distance));
    if(*rating>=100){aggro_hostile++;return 1;}
    return 0;
}
int AW_CombatActorFleeing(struct edict_s *e){(void)e;return 0;}
void AW_CombatCost(float *per,float *mean,float *longest,int *fighting){*per=40;*mean=1.25f;*longest=3.5f;*fighting=2;}
void Cbuf_InsertText(char *s){strcpy(queued,s);}
int AW_ConsoleCharWidth(void){return 8;}
int AW_ConsoleCharHeight(void){return 8;}
static char drawn[4096];
void AW_ConsoleCharacter(int x,int y,int c){int n=strlen(drawn);(void)x;(void)y;if(n<4000){drawn[n]=(char)c;drawn[n+1]=0;}}
void AW_UIBox(int x,int y,int w,int h){(void)x;(void)y;(void)w;(void)h;}
int scr_copyeverything;
int aw_hud_hidden;   /* Ctrl+Alt+H (view.c) */
static double held;double AW_WorldClock(void){return realtime-held;}   /* aw_ui.c: it stands while a window is open */
static int falling;int AW_DeathFalling(void){return falling;}      /* aw_view.c: the dead player's body has not lain yet */
static struct {char *name;xcommand_t f;} commands[8];static int command_count;
void Cmd_AddCommand(char *name,xcommand_t f){commands[command_count].name=name;commands[command_count++].f=f;}
static char *argv[8];static int argc;
int Cmd_Argc(void){return argc;}
char *Cmd_Argv(int i){return i<argc?argv[i]:"";}
static void run(const char *line){
    static char buffer[160];char *p;int i;
    strcpy(buffer,line);argc=0;printed[0]=0;
    for(p=strtok(buffer," ");p && argc<8;p=strtok(NULL," "))argv[argc++]=p;
    for(i=0;i<command_count;i++)if(!strcmp(commands[i].name,argv[0])){commands[i].f();return;}
    assert(!"command not registered");
}
extern void AW_ArenaInit(void);extern void AW_ArenaEnd(void);
extern int (*aw_arena_setup)(void (*done)(void));
static void (*setup_continue)(void);static int setup_calls;
static int setup(void (*done)(void)){setup_calls++;setup_continue=done;return 1;}
static int box_active,local_lines,remote_lines,voice_slot,voice_missing;
int AW_MsgBoxActive(void){return box_active;}
int AW_GlutPitPick(unsigned sequence,unsigned short voice[2]){
    voice[0]=(unsigned short)voice_slot;voice[1]=(unsigned short)(7+sequence);return !voice_missing;
}
int AW_GlutPitPlay(edict_t *e,const unsigned short voice[2]){
    assert(voice[1]>=7);
    if(e==client.edict){assert(voice[0]==voice_slot);local_lines++;}
    else {assert(e && !e->free && voice[0]==1-voice_slot);remote_lines++;}
    return 1;
}
static void draw(void){drawn[0]=0;AW_ArenaDraw();}
/* a reason for the menu's page: plain words that fit its box (aw_menu.c: five lines of 252 pixels, 31 letters of 8) */
static int refused(int duel,const char *part){
    const char *why=AW_ArenaRefusal(duel);char line[32];int n=0;
    if(!why || !strstr(why,part))return 0;
    while(*why){
        int used=0,space=0;
        while(why[used] && used<31){if(why[used]==' ')space=used;used++;}
        if(why[used] && why[used]!=' ')used=space;
        assert(used);memcpy(line,why,used);line[used]=0;why+=used;while(*why==' ')why++;n++;
    }
    return n<=5;
}
static void spawn_scene(const char *map){
    edict_t *e;int i;
    strcpy(sv.name,map);sv.num_edicts=2;memset(edicts+2,0,sizeof(edict_t)*14);memset(linked,0,sizeof(linked));
    for(i=0;i<3;i++){
        e=ED_Alloc();e->v.classname=ED_NewString(i==2?"aw_corpse":"aw_npc")-pr_strings;e->v.modelindex=3+i;
    }
    sv.model_precache[1]="maps/x.bsp";sv.model_precache[2]=NULL;
    AW_ArenaEntities();
}
int main(void){
    edict_t *p=&edicts[1],*foe;int i;
    cls.signon=SIGNONS;pr_strings=strings;vid.width=320;vid.height=200;key_dest=key_game;
    sv.active=1;sv.edicts=edicts;svs.maxclients=1;svs.clients=&client;client.edict=p;
    fighter_model.numframes=31;gallery_model.numframes=1;
    p->v.mins[2]=-16.625f;p->v.maxs[2]=16.625f;
    aw_character.valid=1;aw_character.maximum[0]=80;aw_character.current[0]=10;aw_character.maximum[2]=300;aw_character.current[2]=5;
    AW_ArenaInit();assert(command_count==3 && aw_combat_result);
    assert(!AW_ArenaActive() && !AW_ArenaKey('t',1));

    /* MULTIPLAYER-ARENA-DUEL-76: why the practice fight cannot start, asked by the menu's page: nothing is entered,
     * loaded or changed by asking; and nothing against it in a game with its hands */
    sv.active=0;assert(refused(0,"needs a game in progress") && refused(1,"needs a game in progress"));sv.active=1;
    cls.signon=0;assert(refused(0,"needs a game in progress"));cls.signon=SIGNONS;
    svs.maxclients=2;assert(refused(0,"single player"));svs.maxclients=1;
    p->v.health=0;assert(refused(0,"You are dead"));p->v.health=50;
    no_hands=1;assert(refused(0,"your hands"));no_hands=0;
    gallery_on=1;assert(refused(0,"test room"));gallery_on=0;
    assert(!AW_ArenaRefusal(0) && !enters && !frees && p->v.health==50);

    /* list: the fighters, the gallery and any record */
    run("aw_arenapit list");assert(strstr(printed,"Mevil Molor (mevil molor)") && strstr(printed,"Ultis Salam") && strstr(printed,"3 humanoid NPCs"));

    /* the map: the pit when built, else the gallery floor, else here */
    have_pit=0;have_floor=0;run("aw_arenapit");assert(enters==1 && !strcmp(entered_map,"") && engaged.id[0]==0);
    have_floor=1;run("aw_arenapit");assert(enters==2 && !strcmp(entered_map,"charplane"));
    have_pit=1;run("aw_arenapit");assert(enters==3 && !strcmp(entered_map,"vai000"));
    run("aw_arenapit floor");assert(enters==4 && !strcmp(entered_map,"charplane"));
    run("aw_arenapit pit");assert(enters==5 && !strcmp(entered_map,"vai000"));

    /* opponents: by name, gallery number, record ID; refusals enter nothing */
    run("aw_arenapit Ultis Salam");assert(enters==6);
    run("aw_arenapit #5");assert(enters==7);
    run("aw_arenapit fargoth");assert(enters==8);                     /* record only: stand-in */
    run("aw_arenapit nobody at all");assert(enters==8 && strstr(printed,"No fighter"));
    /* given by the menu's page: the same command; one that did not start goes back to the page, one that did does not,
     * and one typed in the console never does */
    assert(!menu_returns);menu_asked=1;run("aw_arenapit fargoth");assert(enters==9 && !menu_returns && !menu_asked);
    no_session=1;run("aw_arenapit nobody at all");assert(!menu_returns);
    menu_asked=1;run("aw_arenapit nobody at all");assert(menu_returns==1 && menu_why && strstr(menu_why,"could not start"));
    no_session=0;enters=8;
    run("aw_arenapit seed 4242");assert(seed_cvar==4242);
    run("aw_arenapit setup");assert(strstr(printed,"quick character"));

    /* back to the default fighter; the arena map spawns */
    run("aw_arenapit mevil molor");assert(enters==9);
    have_pit=1;spawn_scene("vai000");
    assert(frees==3 && sv.num_edicts==6);                             /* spectators gone, the opponent in */
    foe=&edicts[5];
    assert(!strcmp(pr_strings+foe->v.classname,"aw_npc") && !strcmp(sv.model_precache[(int)foe->v.modelindex],"arena/f1.mdl"));
    assert(box_sets==1 && box_low[0]==-7.32f && box_high[2]==33.25f && foe->v.solid==SOLID_BBOX);
    assert(!strcmp(pr_strings+source_id[5].string,"mevil molor"));
    realtime=10;AW_ArenaSpawn(p);
    assert(AW_ArenaActive());
    assert(AW_ArenaKey('T',1) && AW_ArenaKey('T',0) && !local_lines);
    assert(p->v.origin[0]==0 && p->v.origin[1]==-150 && fabs(p->v.origin[2]-(-116+16.625f))<.01f);
    assert(foe->v.origin[1]==150 && fabs(foe->v.origin[2]-(-116))<.01f);
    assert(fabs(p->v.angles[1]-90)<.01f && fabs(foe->v.angles[1]-(-90-90))<.01f);   /* face each other */
    /* the set fighter (config/arena_player.json): its health and fatigue, the game's sheet comes back on exit */
    assert(aw_combat_player_preset && aw_combat_player_preset->level==9 && arena_cvar && !strcmp(arena_cvar->name,"aw_arena_player"));
    assert(p->v.health==93 && aw_character.maximum[0]==93 && aw_character.current[0]==93 && aw_character.current[2]==241);
    assert(!strcmp(held_loadout,"fists"));                             /* the loadout in use goes to the hands */

    /* title card, then the fight with the fighter's frames */
    loading=1;draw();realtime+=30;draw();loading=0;                    /* a slow load: the card still shows */
    draw();assert(strstr(drawn,"VIVEC ARENA") && strstr(drawn,"Mevil Molor, level 9") && !engages);
    realtime+=2.5;draw();assert(strstr(drawn,"FIGHT!") && !engages);
    realtime+=1;draw();assert(engages==1 && strstr(last_layout,"attack:10:8") && seed_at_engage==4242);
    draw();assert(strstr(drawn,"Vivec Arena: Mevil Molor"));
    aw_hud_hidden=1;draw();assert(!drawn[0]);aw_hud_hidden=0;          /* the hidden HUD: no line in the fight */
    box_active=1;assert(AW_ArenaKey('t',1) && !local_lines);box_active=0;
    assert(AW_ArenaKey('t',1) && AW_ArenaKey('t',0) && local_lines==1);
    assert(AW_ArenaKey('T',1) && local_lines==1 && !remote_lines);
    /* the wait between two taunts: aw_arena_taunt_seconds, 5 by default and at least, 60 at most */
    assert(taunt_cvar && taunt_cvar->value==5);
    realtime+=4.9;assert(AW_ArenaKey('t',1) && local_lines==1);
    taunt_cvar->value=10;realtime+=.2;assert(AW_ArenaKey('t',1) && local_lines==2);
    realtime+=9.9;assert(AW_ArenaKey('t',1) && local_lines==2);
    taunt_cvar->value=0;realtime+=.2;assert(AW_ArenaKey('t',1) && local_lines==3);
    realtime+=4.9;assert(AW_ArenaKey('t',1) && local_lines==3);
    taunt_cvar->value=1000;realtime+=.2;assert(AW_ArenaKey('t',1) && local_lines==4);
    realtime+=59.9;assert(AW_ArenaKey('t',1) && local_lines==4);
    taunt_cvar->value=7;realtime+=.2;assert(AW_ArenaKey('t',1) && local_lines==5);
    assert(!AW_ArenaKey('n',1));                                       /* the fight: keys are the game's */
    assert(AW_ArenaKey(K_F1,1));draw();assert(strstr(drawn,"dbgmode arenapit list") && strstr(drawn,"T: taunt (every 7 seconds)"));AW_ArenaKey(K_ESCAPE,1);

    /* the result: totals, keys */
    stats.started=20;stats.ended=31.5;stats.seed=4242;stats.player_hits=7;stats.player_misses=3;stats.dealt_health=94;
    aw_combat_result(1);draw();realtime+=70;
    assert(AW_ArenaKey('t',1) && local_lines==5);
    assert(strstr(drawn,"VICTORY") && strstr(drawn,"11.5 s") && strstr(drawn,"7 hits, 3 misses") && strstr(drawn,"Enter: rematch"));
    assert(AW_ArenaKey(K_ENTER,1) && reloads==1);
    assert(AW_ArenaKey('s',1) && reloads==2);                          /* same seed: replayed at the next engage */
    /* DEATH-VIEW-FULL-SCREEN-79: a rematch with the HUD hidden gets its card and starts, and its result shows */
    aw_hud_hidden=1;
    seed_cvar=0;spawn_scene("vai000");AW_ArenaSpawn(p);draw();assert(strstr(drawn,"VIVEC ARENA"));realtime+=4;draw();draw();
    assert(engages==2 && seed_at_engage==4242 && seed_cvar==0);
    aw_combat_result(0);
    assert(p->v.movetype==MOVETYPE_NONE);                              /* the fallen stay down */
    /* the body falls and lies before the result covers it, its keys work at once; it never waits for good */
    falling=1;draw();assert(!drawn[0]);realtime+=3;draw();assert(!drawn[0]);falling=0;draw();assert(strstr(drawn,"DEFEAT"));
    falling=1;draw();assert(!drawn[0]);realtime+=60;held+=60;draw();assert(!drawn[0]);      /* a minute in the console */
    realtime+=12.5;draw();assert(strstr(drawn,"DEFEAT"));falling=0;
    draw();assert(strstr(drawn,"DEFEAT"));aw_hud_hidden=0;
    assert(AW_ArenaKey('n',1) && reloads==3);                          /* next: Ultis Salam */
    spawn_scene("vai000");foe=&edicts[5];assert(!strcmp(sv.model_precache[(int)foe->v.modelindex],"arena/f2.mdl"));
    AW_ArenaSpawn(p);draw();realtime+=4;draw();draw();assert(engages==3);aw_combat_result(1);
    assert(AW_ArenaKey('p',1) && toggles==1);
    assert(AW_ArenaKey(K_ESCAPE,1) && leaves==1);
    AW_ArenaEnd();assert(!AW_ArenaActive() && clears>=1 && !aw_combat_player_preset && !held_loadout[0]);
    run("aw_arenapit loadout sword_shield");run("aw_arenapit mevil molor");spawn_scene("vai000");AW_ArenaSpawn(p);
    assert(aw_combat_player_preset && !strcmp(held_loadout,"sword_shield"));
    AW_ArenaEnd();assert(!aw_combat_player_preset && !held_loadout[0]);
    /* a practice loadout on before he came (ARENA-LOADOUT-WEAPON-LOST-78): the Arena fights with its own, a rematch too,
     * and gives the sheet and the hands back; until v0.0.78 both were gone after the visit without a word */
    {int fights=engages,loads=reloads;   /* the counts the checks below go on with */
    strcpy(world_loadout,"fists");AW_CombatWorldLoadout();world_backs=0;
    run("aw_arenapit loadout sword_shield");run("aw_arenapit mevil molor");spawn_scene("vai000");AW_ArenaSpawn(p);
    assert(aw_combat_player_preset && aw_combat_player_preset!=&world_sheet && !strcmp(held_loadout,"sword_shield") && !world_backs);
    draw();realtime+=4;draw();draw();aw_combat_result(1);
    {int was=reloads;assert(AW_ArenaKey('r',1) && reloads==was+1);}
    spawn_scene("vai000");AW_ArenaSpawn(p);
    assert(aw_combat_player_preset!=&world_sheet && !strcmp(held_loadout,"sword_shield") && !world_backs);
    AW_ArenaEnd();assert(aw_combat_player_preset==&world_sheet && !strcmp(held_loadout,"fists") && world_backs==1);
    /* as his own character in the Arena, the practice loadout is off there and back after it */
    arena_cvar->value=0;run("aw_arenapit mevil molor");spawn_scene("vai000");AW_ArenaSpawn(p);
    assert(!aw_combat_player_preset && !held_loadout[0]);
    AW_ArenaEnd();assert(aw_combat_player_preset==&world_sheet && !strcmp(held_loadout,"fists") && world_backs==2);
    arena_cvar->value=1;world_loadout[0]=0;AW_CombatWorldLoadout();
    assert(engages==fights+1);engages=fights;reloads=loads;}
    /* aw_arena_player 0: your own character */
    arena_cvar->value=0;aw_character.maximum[0]=80;aw_character.maximum[2]=300;
    run("aw_arenapit mevil molor");spawn_scene("vai000");AW_ArenaSpawn(p);
    assert(!aw_combat_player_preset && p->v.health==80 && !held_loadout[0]);   /* his own hands, whatever the loadout */
    AW_ArenaEnd();arena_cvar->value=1;run("aw_arenapit loadout fists");

    /* a gallery opponent (one pose: its own frames) */
    run("aw_arenapit caius cosades");
    {int was=preps,items=item_preps;   /* its layout and worn gear prepared in the duel, as a placed actor's spawn
                                        * (CREATURE-BIPED-ANIMS-62: Zennammu fought on idle frames, no shield) */
     spawn_scene("vai000");foe=&edicts[5];assert(!strncmp(sv.model_precache[(int)foe->v.modelindex],"gallery/",8));
     assert(preps==was+1 && item_preps==items+1);}
    AW_ArenaSpawn(p);draw();realtime+=4;draw();draw();assert(!strcmp(last_layout,"(own frames)"));
    AW_ArenaEnd();
    /* the stand-in: a resident's model of the scene */
    run("aw_arenapit fargoth");
    spawn_scene("vai000");foe=&edicts[5];assert(foe->v.modelindex==3 && !strcmp(pr_strings+foe->v.netname,"Fargoth"));
    /* here: the captured spot, the opponent ahead */
    spawn_scene("balmora");AW_ArenaSpawn(p);foe=&edicts[5];
    assert(p->v.origin[0]==500 && foe->v.origin[0]>600);
    AW_ArenaEnd();
    /* a creature record: drawn with the model its actor table base names, not the stand-in
     * (COMBAT-PLAYGROUND-CREATURE-HUMANOID-61) */
    printed[0]=0;run("aw_arenapit cliff racer");
    assert(strstr(printed,"cliff racer drawn with its own model progs/c_racer.mdl"));
    {int was=preps;   /* its layout (standing model naming the mover) is prepared even in the duel */
     spawn_scene("vai000");foe=&edicts[5];
     assert(foe->v.modelindex!=3 && !strcmp(pr_strings+foe->v.model,"progs/c_racer.mdl") && preps==was+1);
     preps=was;}
    AW_ArenaEnd();

    /* the setup hook runs before the title card */
    aw_arena_setup=setup;run("aw_arenapit mevil molor");spawn_scene("vai000");AW_ArenaSpawn(p);
    realtime+=10;draw();assert(setup_calls==1 && strstr(drawn,"Set up your fighter") && engages==4-0);
    setup_continue();realtime+=.01;draw();assert(strstr(drawn,"VIVEC ARENA"));
    aw_arena_setup=NULL;AW_ArenaEnd();

    /* the combat playground's modes (docs/COMBAT.md "Combat playground") */
    run("aw_arenapit modes");assert(strstr(printed,"aggro") && strstr(printed,"group [N]"));
    run("aw_arenapit creatures");assert(strstr(printed,"Creature fights: a creature's sheet comes from the actor record"));
    {   /* group: the baked fighters at once, side by side on the pit, all engaged; the Flee rule on for the session */
        int before=engages,prepped=preps;
        run("aw_arenapit group");assert(strstr(printed,"group mode, 2 actors"));
        spawn_scene("vai000");assert(sv.num_edicts==7 && preps==prepped+2);
        AW_ArenaSpawn(p);
        assert(edicts[5].v.origin[1]==150 && edicts[6].v.origin[1]==150 && edicts[5].v.origin[0]<edicts[6].v.origin[0]);
        draw();realtime+=4;draw();assert(engages==before+2 && flee_cvar==1);
        draw();assert(strstr(drawn,"Combat playground: group") && strstr(drawn,"2 fighting 40/s 1.25 ms max 3.50"));
        AW_ArenaEnd();assert(flee_cvar==0);
    }
    {   /* aggro: nobody is engaged by the mode; each actor's Fight rule decides on its engage timer */
        int before=engages;
        run("aw_arenapit aggro");                                           /* the default cast (arena/casts.txt) */
        assert(strstr(printed,"default aggro cast: fargoth, mevil molor") && strstr(printed,"aggro mode, 2 actors"));
        spawn_scene("vai000");AW_ArenaSpawn(p);
        assert(p->v.origin[0]==-240 && edicts[5].v.origin[0]==-90 && edicts[6].v.origin[0]==20);
        draw();realtime+=4;draw();assert(engages==before && !aggro_calls && flee_cvar==1);
        realtime+=1.3;draw();assert(aggro_calls==2 && aggro_hostile==1);
        assert(strstr(drawn,"Fargoth F90 at 600: 107") && strstr(drawn,"Mevil Molor F30 at 1040: 44"));
        realtime+=1.3;draw();assert(aggro_calls==3);                      /* only the calm one is asked again */
        AW_ArenaEnd();assert(flee_cvar==0);
    }
    {   /* anim: a baked fighter's animations play on a skeletal resident's model, labelled */
        run("aw_arenapit anim mevil molor");spawn_scene("vai000");
        assert(edicts[5].v.modelindex==4);
        AW_ArenaSpawn(p);draw();realtime+=4;draw();assert(cycles==1 && cycled==&edicts[5]);
        draw();assert(strstr(drawn,"weapononehand: slash"));
        AW_ArenaEnd();assert(stops==1 && !cycle_on);
        run("aw_arenapit mevil molor");                                     /* a name: back to the duel */
        spawn_scene("vai000");assert(sv.num_edicts==6);AW_ArenaEnd();
    }
    {   /* sounds: every combat sound in turn (the missing one skipped), then the creature's generators, labelled; the
         * sounds rule on for the session; the foe only stands by */
        int before=engages,k;
        run("aw_arenapit sounds");assert(strstr(printed,"sounds mode, 1 actor"));
        spawn_scene("vai000");AW_ArenaSpawn(p);
        draw();realtime+=4;draw();assert(engages==before && sounds_rule_on==1 && flee_cvar==0);
        draw();assert(strstr(played,"k0 ") && strstr(drawn,"Health Damage: a blow takes health"));
        for(k=0;k<AW_SND_COUNT+8;k++){realtime+=1.7;draw();}
        assert(strstr(played,"k6 ") && strstr(played,"k9 ") && !strstr(played,"k7 "));
        assert(strstr(played,"combat/g/dmoan.wav") && strstr(played,"combat/g/dscream.wav") &&
               (strstr(played,"combat/g/droar1.wav") || strstr(played,"combat/g/droar2.wav")) && strstr(played,"combat/g/fall.wav"));
        AW_ArenaEnd();assert(sounds_rule_on==0);
        played[0]=0;run("aw_arenapit sounds Cliff Racer");spawn_scene("vai000");AW_ArenaSpawn(p);
        draw();realtime+=4;draw();
        for(k=0;k<AW_SND_COUNT+8;k++){realtime+=1.7;draw();if(strstr(drawn,"cliff racer: roar"))break;}
        assert(k<AW_SND_COUNT+8 && strstr(played,"combat/g/crroar.wav") && !strstr(played,"swim"));
        AW_ArenaEnd();
        played[0]=0;run("aw_arenapit sounds nobody");spawn_scene("vai000");AW_ArenaSpawn(p);
        draw();realtime+=4;draw();assert(strstr(printed,"no sound generators for nobody"));
        AW_ArenaEnd();
    }

    /* dbgmode and testarena */
    run("dbgmode combat");assert(!strcmp(queued,"aw_arenapit modes\n"));
    run("dbgmode combat aggro fargoth");assert(!strcmp(queued,"aw_arenapit aggro fargoth\n"));
    run("dbgmode");assert(strstr(printed,"dbgmode arenapit") && strstr(printed,"dbg combattest gallery"));
    run("dbgmode arenapit ultis salam");assert(!strcmp(queued,"aw_arenapit ultis salam\n"));
    run("dbgmode combattest");assert(!strcmp(queued,"aw_combattest gallery\n"));
    run("dbgmode nonsense");assert(strstr(printed,"Unknown debug mode"));
    {int before=enters;run("testarena");assert(enters==before+1);}
    for(i=0;i<3;i++)assert(strcmp(commands[i].name,""));
    printf("arena ok\n");
    return 0;
}
