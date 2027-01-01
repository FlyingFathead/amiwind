/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBG-VANISH-PHOTO-MODE-72: dbg vanish photo [on/off] natively. The real aw_vanish.c, aw_vanish_rules.c, aw_photo.c and
 * aw_view_rules.c with the game around them as a table (the player's edict, the console's words, the settings photo
 * mode keeps, the local scene):
 *   on: vanish and photo mode both on, each by its own code (vanish's state of its own, photo mode's hidden settings, its
 *     free camera and start point); the idle orbit camera held off while both last: 40 s of the idle clock with the view
 *     held and no orbit, a running orbit ending, while without the hold the orbit starts after fVanityDelay; one
 *     started by hand still runs;
 *   off: photo mode's settings back exactly and the player at its start point, standing, then vanish off; the orbit
 *     starts again after its delay;
 *   the toggle, the usage lines, no game, no local scene (nothing changed), on again, off again, either part's own off
 *     ending the hold (the other stays on, and the hold does not come back with it), vanish or photo mode already on,
 *     the start point inside a wall (vanish stays, said), a load, New Game (the digest the boot's) and a disconnect.
 * The idle step is aw_view.c AW_ViewFrame's own call (tests/test_third_person.py checks the engine's line). */
#include "quakedef.h"
#include "aw_vanish.h"
#include "aw_view.h"
#include "aw_reset.h"
#include "aw_world.h"
#include <assert.h>
#include <stdarg.h>

/* --- the game around it --- */
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;viddef_t vid;
keydest_t key_dest;qboolean noclip_anglehack;int scr_copyeverything;vec3_t vec3_origin;
int aw_hud_hidden;int aw_crosshair_owned_cue;double realtime=100;
dprograms_t *progs;float *pr_globals;
static dprograms_t program;static float globals[64];static ddef_t global_def;
static client_t client;static edict_t ents[4];static edict_t *player=&ents[1];
ddef_t *ED_FindGlobal(char *name){return !strcmp(name,"aw_player")?&global_def:NULL;}
static char printed[8192];
void Con_Printf(char *format,...){
    va_list a;size_t n=strlen(printed);
    va_start(a,format);vsnprintf(printed+n,sizeof(printed)-n,format,a);va_end(a);
}
/* the settings (Quake's cvars), as photo mode reads and writes them */
static cvar_t *vars[32];static char strings[32][64];static int nvars;
void Cvar_RegisterVariable(cvar_t *v){
    assert(nvars<32);vars[nvars]=v;strcpy(strings[nvars],v->string);v->string=strings[nvars];v->value=atof(v->string);
    nvars++;
}
cvar_t *Cvar_FindVar(char *name){int i;for(i=0;i<nvars;i++)if(!strcmp(vars[i]->name,name))return vars[i];return NULL;}
void Cvar_Set(char *name,char *value){cvar_t *v=Cvar_FindVar(name);assert(v);strcpy(v->string,value);v->value=atof(value);}
void Cvar_SetValue(char *name,float value){char s[32];sprintf(s,"%g",value);Cvar_Set(name,s);}
float Cvar_VariableValue(char *name){cvar_t *v=Cvar_FindVar(name);return v?v->value:0;}
static const char *str(const char *name){return Cvar_FindVar((char *)name)->string;}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
int Q_strncasecmp(char *a,char *b,int n){return strncasecmp(a,b,n);}
float Q_atof(char *s){return (float)atof(s);}
static void (*photo_cmd)(void);
void Cmd_AddCommand(char *name,void (*fn)(void)){if(!strcmp(name,"aw_photomode"))photo_cmd=fn;}
static char *words[8];static int word_count;
int Cmd_Argc(void){return word_count;}
char *Cmd_Argv(int i){return i>=0 && i<word_count?words[i]:(char *)"";}
void Cbuf_AddText(char *text){(void)text;assert(0);}   /* nothing here queues a command */
int AW_DebugOverlaysEnabled(void){return Cvar_VariableValue("_aw_debug_all")!=0;}
static char center[256];
void AW_UISubtitle(const char *name,const char *text,double seconds){(void)name;(void)seconds;strcpy(center,text);}
int AW_UISubtitleIs(const char *text){return !strcmp(center,text);}
void V_StopPitchDrift(void){}
void SV_LinkEdict(edict_t *e,qboolean touch){(void)e;(void)touch;}
static int in_solid;
edict_t *SV_TestEntityPosition(edict_t *e){return in_solid?e:NULL;}
int AW_WorldToSource(const char *name,const float *p,float *out){int i;if(strcmp(name,"seyda"))return 0;for(i=0;i<3;i++)out[i]=p[i]*4;return 1;}
int AW_MapTeleport(const float *p){(void)p;return 1;}
/* vanish's neighbours */
static int fights_on_player;
int AW_CombatVanishEnd(void){int n=fights_on_player;fights_on_player=0;return n;}
static aw_reset_fn reset_fn;static aw_reset_digest_fn digest_fn;
int AW_ResetRegister(const char *name,aw_reset_fn reset,aw_reset_digest_fn digest){
    assert(!strcmp(name,"vanish"));reset_fn=reset;digest_fn=digest;return 1;
}
unsigned long AW_ResetHash(unsigned long seed,const void *bytes,unsigned long size){
    const unsigned char *p=(const unsigned char *)bytes;
    while(size--){seed^=*p++;seed*=16777619UL;}
    return seed;
}
int AW_DebugCoordsEnabled(void){return 0;}
void AW_SmallString(int x,int y,const char *text){(void)x;(void)y;(void)text;}
int AW_UIWidth(const char *text){return 5*(int)strlen(text);}
int (*aw_combat_guard_marker)(void);
void (*aw_hud_vanish_draw)(int view_bottom,int lift,int guard_w);
int (*aw_fxrow_vanish_reserve)(void);
void (*aw_save_load_started)(void);

static const char *names[]={"crosshair","aw_fog","_aw_debug_all","_aw_debug_coords","aw_ui_hud","aw_compass","aw_ui_frame",
                            "r_drawviewmodel","aw_noclipwobble"};
static const char *before[]={"1","0.75","1","0","1","1","1","1","1"};
#define NAMES 9
static void assert_restored(void){int i;for(i=0;i<NAMES;i++)assert(!strcmp(str(names[i]),before[i]));}
static void assert_hidden(void){int i;for(i=0;i<NAMES;i++)if(i!=1)assert(!strcmp(str(names[i]),"0"));
    assert(!strcmp(str("aw_fog"),"0.75"));}                    /* the fog stays as in play (nofog 0, from v0.0.79) */

/* the local scene: Seyda Neen, the player standing at 10 20 30 facing 90, pitch 12 */
static void scene(void){
    int i;
    memset(&sv,0,sizeof(sv));memset(&svs,0,sizeof(svs));memset(ents,0,sizeof(ents));memset(&client,0,sizeof(client));
    memset(globals,0,sizeof(globals));
    sv.active=1;sv.edicts=ents;sv.num_edicts=2;svs.maxclients=1;svs.clients=&client;client.edict=player;
    strcpy(sv.name,"seyda");sv.time=10;sv.worldmodel=(model_t *)&client;
    cls.state=ca_connected;cls.signon=SIGNONS;key_dest=key_game;
    progs=&program;pr_globals=globals;global_def.type=ev_entity|DEF_SAVEGLOBAL;global_def.ofs=28;
    ((int *)globals)[28]=44;
    player->v.origin[0]=10;player->v.origin[1]=20;player->v.origin[2]=30;player->v.movetype=MOVETYPE_WALK;
    player->v.velocity[0]=5;player->v.health=100;cl.viewangles[0]=12;cl.viewangles[1]=90;noclip_anglehack=false;
    in_solid=0;
    for(i=0;i<NAMES;i++)Cvar_Set((char *)names[i],(char *)before[i]);
    printed[0]=0;
}
/* the free camera flown away from the start point */
static void fly(void){
    player->v.origin[0]=500;player->v.origin[1]=600;player->v.origin[2]=700;player->v.velocity[2]=40;
    cl.viewangles[0]=-30;cl.viewangles[1]=200;sv.time=25;
}
static char line_buf[128];
static void words_of(const char *line){
    char *w;
    snprintf(line_buf,sizeof(line_buf),"%s",line);word_count=0;
    for(w=strtok(line_buf," ");w && word_count<8;w=strtok(NULL," "))words[word_count++]=w;
    printed[0]=0;
}
/* the console: aw_godmode WORDS, what dbg vanish photo [on/off] sends (aw_console.c's route); 1 when vanish took it */
static int god(const char *line){words_of(line);return AW_VanishCommand();}
/* the console: aw_photomode WORDS (dbg photomode) */
static void photo(const char *line){words_of(line);photo_cmd();}
static int vanished(void){return AW_VanishedEdict()==player && AW_VanishOn();}
static int both_off(void){return !AW_VanishOn() && !AW_VanishedEdict() && !AW_PhotoModeActive() && !AW_VanishPhotoHeld();}

/* aw_view.c AW_ViewFrame's idle step with no input, as the engine calls it (the automatic orbit on, a body, no Arena) */
static aw_view_rules_t rules;
static void idle(aw_view_t *v,float seconds,int forced){
    int i,n=(int)(seconds*10+.5f);
    for(i=0;i<n;i++)
        AW_ViewIdle(v,&rules,0,AW_ViewVanityAllowed(AW_ViewVanityEnabled(1,forced,AW_VANISH_PHOTO_HELD()),1,0),.1f);
}

static void on_and_off(void){
    aw_view_t v;unsigned long boot;
    scene();boot=digest_fn();
    AW_ViewRulesDefault(&rules);assert(rules.vanity_delay==30);
    /* the control: without the hold the idle orbit starts after fVanityDelay */
    AW_ViewReset(&v,&rules);idle(&v,31,0);assert(v.mode==AW_VIEW_VANITY);
    /* on: vanish's own on, then photo mode's own on; one line says what holds and how it ends */
    fights_on_player=1;
    assert(god("aw_godmode vanish photo on")==1);
    assert(vanished() && AW_PhotoModeActive() && AW_VanishPhotoHeld());
    assert(strstr(printed,"vanish ON: ") && strstr(printed,"1 fight on you ended") && strstr(printed,"You are in photo mode."));
    assert(strstr(printed,"vanish photo ON: vanish and photo mode, no idle orbit camera (dbg vanish photo off ends both)\n"));
    assert_hidden();                                           /* the whole screen, nothing over it, the fog kept */
    assert(player->v.movetype==MOVETYPE_NOCLIP && noclip_anglehack && !player->v.velocity[0]);   /* its free camera */
    assert(player->v.flags==0);                                /* vanish's own state: the player's flags untouched */
    assert(digest_fn()!=boot);
    /* the running orbit ends at once; then 40 s held, the clock past the delay, and no orbit */
    idle(&v,.1f,0);assert(v.mode==AW_VIEW_FIRST);
    AW_ViewReset(&v,&rules);idle(&v,40,0);
    assert(v.mode==AW_VIEW_FIRST && v.idle>rules.vanity_delay+9);
    /* an orbit started by hand (dbg vanitycamera on) runs while held, until any input */
    v.mode=AW_VIEW_VANITY;idle(&v,1,1);assert(v.mode==AW_VIEW_VANITY);
    AW_ViewIdle(&v,&rules,1,AW_ViewVanityAllowed(AW_ViewVanityEnabled(1,1,AW_VANISH_PHOTO_HELD()),1,0),.1f);
    assert(v.mode==AW_VIEW_FIRST);
    idle(&v,40,0);assert(v.mode==AW_VIEW_FIRST);               /* and the automatic one stays held */
    /* on again: said, nothing changes */
    assert(god("aw_godmode vanish photo true")==1 && !strcmp(printed,"vanish photo ON\n") && AW_VanishPhotoHeld());
    /* off: photo mode's own off first (its settings, its start point), then vanish's own off */
    fly();
    assert(god("aw_godmode vanish photo off")==1 && both_off());
    assert(strstr(printed,"Photo mode off.\n") && strstr(printed,"vanish photo OFF\n"));
    assert(strstr(printed,"Photo mode off.\n")<strstr(printed,"vanish photo OFF\n"));
    assert_restored();
    assert(player->v.origin[0]==10 && player->v.origin[1]==20 && player->v.origin[2]==30);
    assert(!player->v.velocity[0] && !player->v.velocity[1] && !player->v.velocity[2]);
    assert(player->v.movetype==MOVETYPE_WALK && !noclip_anglehack && player->v.flags==0);
    assert(cl.viewangles[0]==12 && cl.viewangles[1]==90);
    assert(((int *)globals)[28]==44);                          /* the actors' aw_player back */
    assert(digest_fn()==boot);
    /* the hold is gone: the orbit starts after its delay again */
    AW_ViewReset(&v,&rules);idle(&v,29.5f,0);assert(v.mode==AW_VIEW_FIRST);idle(&v,1,0);assert(v.mode==AW_VIEW_VANITY);
    /* off again: said */
    assert(god("aw_godmode vanish photo 0")==1 && !strcmp(printed,"vanish photo OFF\n") && both_off());
    /* the toggle: on, then off */
    assert(god("aw_godmode vanish photo")==1 && vanished() && AW_PhotoModeActive() && AW_VanishPhotoHeld());
    assert(god("aw_godmode vanish photo")==1 && both_off());assert_restored();
    printf("on and off ok: both on by their own code, no idle orbit while held (a hand-started one runs), off restores "
           "both exactly, the orbit back after its delay\n");
}

static void words_and_refusals(void){
    scene();
    /* not the photo word: plain vanish as before; dbg god's own words are not vanish's */
    assert(god("aw_godmode on")==0);
    assert(god("aw_godmode vanish photox")==1 && strstr(printed,"Usage: dbg vanish [") && both_off());
    /* a bad word, a word too many: the usage line, nothing changes */
    assert(god("aw_godmode vanish photo maybe")==1 && strstr(printed,"Usage: dbg vanish photo [on/off") && both_off());
    assert(god("aw_godmode vanish photo on more")==1 && strstr(printed,"Usage: dbg vanish photo") && both_off());
    assert(god("aw_godmode VANISH PHOTO ON")==1 && vanished() && AW_VanishPhotoHeld());   /* any case */
    assert(god("aw_godmode vanish photo off")==1 && both_off());
    /* no game */
    sv.active=0;assert(god("aw_godmode vanish photo on")==1 && strstr(printed,"Vanish needs a running game.") && both_off());
    sv.active=1;
    /* a game but no local scene yet (photo mode not available): nothing changed, said */
    cls.signon=0;
    assert(god("aw_godmode vanish photo on")==1 && strstr(printed,"photo mode needs the local scene; nothing changed"));
    assert(both_off() && player->v.movetype==MOVETYPE_WALK);assert_restored();
    cls.signon=SIGNONS;
    printf("words ok: the usage lines, any case, no game, no local scene (nothing changed)\n");
}

static void each_own_off(void){
    aw_view_t v;
    AW_ViewRulesDefault(&rules);
    /* photo mode's own off (dbg photomode off) ends the hold; vanish stays; photo mode on again alone holds nothing */
    scene();assert(god("aw_godmode vanish photo on")==1);
    photo("aw_photomode off");
    assert(!AW_PhotoModeActive() && vanished() && !AW_VanishPhotoHeld());assert_restored();
    photo("aw_photomode on");assert(AW_PhotoModeActive() && !AW_VanishPhotoHeld());
    AW_ViewReset(&v,&rules);idle(&v,31,0);assert(v.mode==AW_VIEW_VANITY);   /* photo mode alone: as before */
    assert(god("aw_godmode vanish photo off")==1 && both_off());assert_restored();
    /* vanish's own off (dbg vanish off) ends the hold; photo mode stays, its own off later restores it */
    scene();assert(god("aw_godmode vanish photo on")==1);
    assert(god("aw_godmode vanish off")==1 && !strcmp(printed,"vanish OFF\n"));
    assert(!AW_VanishOn() && AW_PhotoModeActive() && !AW_VanishPhotoHeld());
    fly();photo("aw_photomode off");
    assert(both_off() && player->v.origin[0]==10 && player->v.movetype==MOVETYPE_WALK);assert_restored();
    /* vanish already on: kept (no second on), held; off ends both */
    scene();assert(god("aw_godmode vanish on")==1 && vanished());
    assert(god("aw_godmode vanish photo on")==1 && !strstr(printed,"vanish ON: ") && AW_VanishPhotoHeld());
    assert(god("aw_godmode vanish photo off")==1 && both_off());
    /* photo mode already on: kept (its start point the first one), held; off ends both, back at its start */
    scene();photo("aw_photomode on");player->v.origin[0]=77;
    assert(god("aw_godmode vanish photo on")==1 && !strstr(printed,"Photo mode is already on") && AW_VanishPhotoHeld());
    fly();assert(god("aw_godmode vanish photo off")==1 && both_off() && player->v.origin[0]==10);assert_restored();
    /* the start point inside a wall (vanish on before, flown into it): photo mode off puts the player back there,
     * then vanish's own off refuses, said; the hold is gone, photo mode off; vanish ends once clear */
    scene();assert(god("aw_godmode vanish on")==1);player->v.origin[0]=300;in_solid=1;
    assert(god("aw_godmode vanish photo on")==1 && AW_VanishPhotoHeld());
    fly();assert(god("aw_godmode vanish photo off")==1);
    assert(strstr(printed,"Still inside solid: vanish stays on") && !strstr(printed,"vanish photo OFF"));
    assert(vanished() && !AW_PhotoModeActive() && !AW_VanishPhotoHeld() && player->v.origin[0]==300);assert_restored();
    in_solid=0;assert(god("aw_godmode vanish photo off")==1 && both_off());
    printf("own offs ok: photo mode's or vanish's own off ends the hold, the other stays; either already on; a start "
           "point inside a wall\n");
}

static void ends(void){
    unsigned long boot;
    /* a load ends vanish and the hold (photo mode's own end is the disconnect's) */
    scene();boot=digest_fn();
    assert(god("aw_godmode vanish photo on")==1);
    printed[0]=0;aw_save_load_started();
    assert(!AW_VanishOn() && !AW_VanishPhotoHeld() && strstr(printed,"vanish OFF (a saved game loads)"));
    cls.state=ca_disconnected;assert(!AW_PhotoModeActive());assert_restored();
    /* New Game: both end, the digest the boot's */
    scene();assert(god("aw_godmode vanish photo on")==1 && digest_fn()!=boot);
    printed[0]=0;reset_fn(1);
    assert(!AW_VanishOn() && !AW_VanishPhotoHeld() && strstr(printed,"vanish OFF (New Game)") && digest_fn()==boot);
    AW_PhotoConfigRestore();assert(!AW_PhotoModeActive());assert_restored();
    /* a disconnect ends photo mode and so the hold; vanish stays as its own switch left it */
    scene();assert(god("aw_godmode vanish photo on")==1);
    cls.state=ca_disconnected;assert(!AW_VanishPhotoHeld() && AW_VanishOn());
    cls.state=ca_connected;reset_fn(1);assert(both_off());
    printf("ends ok: a load, New Game (the boot's digest), a disconnect\n");
}

int main(void){
    cvar_t settings[]={{"crosshair","0",true},{"aw_fog","1",true},{"_aw_debug_all","0",true},{"_aw_debug_coords","0",true},
                       {"aw_ui_hud","1",true},{"aw_compass","0",true},{"aw_ui_frame","0",true},{"r_drawviewmodel","1"},
                       {"aw_noclipwobble","0",true},{"sensitivity","3",true}};
    int i;
    for(i=0;i<NAMES+1;i++)Cvar_RegisterVariable(&settings[i]);
    AW_PhotoInit();assert(photo_cmd);
    AW_VanishInit();assert(reset_fn && digest_fn && aw_save_load_started);
    on_and_off();
    words_and_refusals();
    each_own_off();
    ends();
    return 0;
}
