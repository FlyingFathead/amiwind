/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBG-VANISH-72: dbg vanish (aw_vanish.h) natively. The real aw_vanish.c and aw_vanish_rules.c with the game around them
 * as a table (the player's edict, the console's words, the game program's aw_player global):
 *   the switch word; the command: on, off, the toggle, the usage line, no game, the refusal to land inside a wall, the
 *   load's end, the New Game reset (its digest the boot's), a map change keeps it;
 *   the effective values every reader asks (god, unnoticed, noclip) for every flag and movetype, and that vanish never
 *   writes the player's own flags, movetype or noclip_anglehack;
 *   the actors' aw_player: world for their thinks while vanished, the game's value again at the end (a map change's new
 *   value kept);
 *   the HUD mark: where it goes at every screen size, HUD lift and guard mark, never left of the key hint, over the view
 *   or the guard mark, the effect icons ending left of it, none with the debug coordinates strip (its own mark there);
 *   the modes that write the player's state (dbg god, notarget, noclip, photo mode / killhud, the debug cameras' orbit,
 *   pan and track) in every order with vanish: each ends with exactly its own state, and the three camera orders the
 *   brief names. The modes are the engine's own code lines (tests/test_vanish.py checks the copies against aw_view.c,
 *   aw_photo.c and host_cmd.c). */
#include "quakedef.h"
#include "aw_vanish.h"
#include "aw_reset.h"
#include <assert.h>
#include <stdarg.h>

/* --- the game around it --- */
server_t sv;server_static_t svs;viddef_t vid;vec3_t vec3_origin;qboolean noclip_anglehack;
dprograms_t *progs;float *pr_globals;
static dprograms_t program,program2,program3;static float globals[64];
static client_t client;static edict_t ents[4];static edict_t *player=&ents[1];
static ddef_t global_def;static int global_present=1;
ddef_t *ED_FindGlobal(char *name){return global_present && !strcmp(name,"aw_player")?&global_def:NULL;}
static char printed[4096];
void Con_Printf(char *format,...){
    va_list a;size_t n=strlen(printed);
    va_start(a,format);vsnprintf(printed+n,sizeof(printed)-n,format,a);va_end(a);
}
static const char *words[4];static int word_count;
int Cmd_Argc(void){return word_count;}
char *Cmd_Argv(int i){return i>=0 && i<word_count?(char *)words[i]:(char *)"";}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
static int in_solid;
edict_t *SV_TestEntityPosition(edict_t *e){(void)e;return in_solid?sv.edicts:NULL;}
static int fights_on_player;
int AW_CombatVanishEnd(void){int n=fights_on_player;fights_on_player=0;return n;}
static aw_reset_fn reset_fn;static aw_reset_digest_fn digest_fn;static char reset_name[32];
int AW_ResetRegister(const char *name,aw_reset_fn reset,aw_reset_digest_fn digest){
    snprintf(reset_name,sizeof(reset_name),"%s",name);reset_fn=reset;digest_fn=digest;return 1;
}
unsigned long AW_ResetHash(unsigned long seed,const void *bytes,unsigned long size){
    const unsigned char *p=(const unsigned char *)bytes;
    while(size--){seed^=*p++;seed*=16777619UL;}
    return seed;
}
static int coords;
int AW_DebugCoordsEnabled(void){return coords;}
static int marks,mark_x,mark_y;static char mark_text[16];
void AW_SmallString(int x,int y,const char *text){marks++;mark_x=x;mark_y=y;snprintf(mark_text,sizeof(mark_text),"%s",text);}
int AW_UIWidth(const char *text){return 5*(int)strlen(text);}
static int guarding;static int guard_marker(void){return guarding;}
int (*aw_combat_guard_marker)(void);
void (*aw_hud_vanish_draw)(int view_bottom,int lift,int guard_w);
int (*aw_fxrow_vanish_reserve)(void);
void (*aw_save_load_started)(void);
/* photo mode for dbg vanish photo (DBG-VANISH-PHOTO-MODE-72): a stand-in here; tests/aga_vanish_photo_test.c links the
 * real aw_photo.c with vanish */
static int photo_mode;
int AW_PhotoModeActive(void){return photo_mode;}
int AW_PhotoModeAvailable(void){return 1;}
int AW_PhotoModeSet(int on){photo_mode=on;return 1;}

#define GLOBAL_OFS 28
static void game(void){
    memset(&sv,0,sizeof(sv));memset(&svs,0,sizeof(svs));memset(ents,0,sizeof(ents));memset(globals,0,sizeof(globals));
    sv.active=1;sv.edicts=ents;sv.num_edicts=2;svs.maxclients=1;svs.clients=&client;client.edict=player;
    progs=&program;pr_globals=globals;global_def.type=ev_entity|DEF_SAVEGLOBAL;global_def.ofs=GLOBAL_OFS;
    player->v.movetype=MOVETYPE_WALK;player->v.health=100;noclip_anglehack=false;
    ((int *)globals)[GLOBAL_OFS]=44;   /* PutClientInServer: aw_player = self */
    vid.width=320;vid.height=200;
    /* each part starts with vanish off (aw_vanish.c keeps its switch across them, as across maps) */
    AW_VanishInit();
    if(AW_VanishOn())reset_fn(1);
    printed[0]=0;
}
/* the console: aw_godmode W1 W2 W3 (what dbg vanish [on/off] and dbg god send); 1 when the vanish word took it */
static int command(const char *w1,const char *w2,const char *w3){
    words[0]="aw_godmode";word_count=1;
    if(w1){words[word_count++]=w1;if(w2){words[word_count++]=w2;if(w3)words[word_count++]=w3;}}
    printed[0]=0;
    return AW_VanishCommand();
}
static int vanished(void){return AW_VanishedEdict()==player;}

/* --- the modes that write the player's own state, as the engine's own lines (tests/test_vanish.py compares) --- */
/* host_cmd.c Host_God_f, Host_Notarget_f, Host_Noclip_f (its "inside solid" refusal never met here) */
static void god(void){player->v.flags=(float)((int)player->v.flags^FL_GODMODE);}
static void notarget(void){player->v.flags=(float)((int)player->v.flags^FL_NOTARGET);}
static void noclip(void){
    if(player->v.movetype!=MOVETYPE_NOCLIP){noclip_anglehack=true;player->v.movetype=MOVETYPE_NOCLIP;}
    else{noclip_anglehack=false;player->v.movetype=MOVETYPE_WALK;}
}
/* aw_photo.c: photo mode and dbg killhud with its free camera (enter, then return_player) */
static float start_movetype;static qboolean start_anglehack;static int photo_on;
static void photo_start(void){
    edict_t *p=player;
    start_movetype=p->v.movetype;start_anglehack=noclip_anglehack;
    p->v.movetype=MOVETYPE_NOCLIP;noclip_anglehack=true;photo_on=1;
}
static void photo_end(void){
    edict_t *p=player;
    if(!photo_on)return;
    photo_on=0;
    if(!p || p->v.movetype!=MOVETYPE_NOCLIP)return;
    p->v.movetype=start_movetype;noclip_anglehack=start_anglehack;
}
/* aw_view.c camera_detach and AW_ViewOrbitEnd: dbg cam orbit, pan and track (and photo orbit) alike */
static struct {int active;float movetype,flags;qboolean anglehack;} orbit;
static void cam_start(void){
    edict_t *p=player;
    if(!orbit.active){orbit.movetype=p->v.movetype;orbit.flags=p->v.flags;orbit.anglehack=noclip_anglehack;}
    p->v.movetype=MOVETYPE_NOCLIP;noclip_anglehack=true;
    p->v.flags=(float)((int)p->v.flags|FL_GODMODE|FL_NOTARGET);
    orbit.active=1;
}
static void cam_end(void){
    edict_t *p=player;
    if(!orbit.active)return;
    orbit.active=0;
    p->v.movetype=orbit.movetype;p->v.flags=orbit.flags;noclip_anglehack=orbit.anglehack;
}
typedef struct {const char *name;void (*start)(void);void (*end)(void);} mode_t_;
static const mode_t_ modes[]={{"god",god,god},{"notarget",notarget,notarget},{"noclip",noclip,noclip},
                              {"photo mode",photo_start,photo_end},{"camera orbit/pan/track",cam_start,cam_end}};
typedef struct {float flags,movetype;qboolean anglehack;} raw_t;
static raw_t raw_now(void){raw_t r;r.flags=player->v.flags;r.movetype=player->v.movetype;r.anglehack=noclip_anglehack;return r;}
static int raw_same(raw_t a,raw_t b){return a.flags==b.flags && a.movetype==b.movetype && a.anglehack==b.anglehack;}
/* the effective values as every reader asks them, checked against the player's own state at every step */
static void effective_check(const char *where){
    int f=(int)player->v.flags,m=(int)player->v.movetype,v=vanished();
    int flags=f|(v?FL_GODMODE|FL_NOTARGET:0),move=v && (m==MOVETYPE_WALK || m==MOVETYPE_FLY)?MOVETYPE_NOCLIP:m;
    if(AW_VanishFlags(player)!=flags || AW_VanishMovetype(player)!=move){
        fprintf(stderr,"%s: flags %d movetype %d vanish %d: effective flags %d (expected %d), movetype %d (expected %d)\n",
                where,f,m,v,AW_VanishFlags(player),flags,AW_VanishMovetype(player),move);
        assert(0);
    }
}

static void rules(void){
    int w,h,b,l,g,x,y,checked=0;
    static const int widths[]={240,320,360,640,800},heights[]={200,240,256,480,600},strips[]={0,12,23,24,32,48};
    static const int lifts[]={0,8,24},guards[]={0,20,25,30,40};
    /* the switch word */
    assert(AW_VanishWord(0,NULL)==-1);
    assert(AW_VanishWord(1,"on")==1 && AW_VanishWord(1,"ON")==1 && AW_VanishWord(1,"true")==1 && AW_VanishWord(1,"1")==1);
    assert(AW_VanishWord(1,"off")==0 && AW_VanishWord(1,"False")==0 && AW_VanishWord(1,"0")==0);
    assert(AW_VanishWord(1,"maybe")==-2 && AW_VanishWord(1,"onn")==-2 && AW_VanishWord(1,"")==-2);
    assert(AW_VanishWord(2,"on")==-2 && AW_VanishWord(1,NULL)==-2);
    /* the mark: every screen size, strip, HUD lift (the inspect lines) and guard mark width */
    for(w=0;w<5;w++)for(h=0;h<5;h++)for(b=0;b<6;b++)for(l=0;l<3;l++)for(g=0;g<5;g++){
        int width=widths[w],height=heights[h],strip=strips[b]+lifts[l],bottom=height-strip,lift=lifts[l],guard=guards[g];
        int placed=AW_VanishMarkPlace(width,height,bottom,lift,guard,&x,&y),reserve=AW_VanishMarkReserve(1,guard);
        if(strip<24){assert(!placed);continue;}                     /* no strip of 24 lines under the view: no mark */
        if(strips[b]<24)continue;                                   /* the inspect lines over no strip: not drawn */
        if(width-6-AW_VANISH_MARK_W-(guard?guard+AW_VANISH_MARK_GAP:0)<AW_VANISH_MARK_LEFT){assert(!placed);continue;}
        assert(placed);checked++;
        assert(x>=AW_VANISH_MARK_LEFT);                             /* right of the bars, the boxes and the key hint */
        assert(y>=bottom && y+AW_VANISH_MARK_H<=height-lift);      /* in the strip, over the inspect lines */
        assert(x+AW_VANISH_MARK_W<=width-6);                        /* inside the screen's right margin */
        if(guard)assert(x+AW_VANISH_MARK_W+AW_VANISH_MARK_GAP<=width-6-guard);   /* left of the guard mark */
        /* the effect icons (aw_fxrow.c: from x 152, width-6-152 wide) end left of the mark */
        assert(152+(width-6-152-reserve)<=x-AW_VANISH_MARK_GAP);
    }
    assert(checked>100);
    assert(AW_VanishMarkPlace(320,200,176,0,0,&x,&y) && x==290 && y==193);
    assert(AW_VanishMarkPlace(320,200,176,0,25,&x,&y) && x==261 && y==193);
    assert(!AW_VanishMarkPlace(320,200,200,0,0,&x,&y));            /* a full-screen view: no strip, no mark */
    assert(AW_VanishMarkReserve(0,25)==0 && AW_VanishMarkReserve(1,0)==28 && AW_VanishMarkReserve(1,25)==57);
    printf("rules ok: the switch word; the mark at %d screen sizes, strips, lifts and guard widths\n",checked);
}

static void effective_values(void){
    static const int flags[]={0,FL_GODMODE,FL_NOTARGET,FL_GODMODE|FL_NOTARGET,FL_CLIENT,FL_CLIENT|FL_ONGROUND};
    static const int moves[]={MOVETYPE_NONE,MOVETYPE_WALK,MOVETYPE_STEP,MOVETYPE_FLY,MOVETYPE_NOCLIP};
    int f,m,v;edict_t *other=&ents[2];
    game();AW_VanishInit();
    for(v=0;v<2;v++){
        assert(command("vanish",v?"on":"off",NULL)==1 && vanished()==v);
        for(f=0;f<6;f++)for(m=0;m<5;m++){
            player->v.flags=(float)flags[f];player->v.movetype=(float)moves[m];
            effective_check("matrix");
            /* another edict is never the vanished one */
            other->v.flags=(float)flags[f];other->v.movetype=(float)moves[m];
            assert(!AW_Vanished(other) && AW_VanishFlags(other)==flags[f] && AW_VanishMovetype(other)==moves[m]);
        }
    }
    assert(!AW_Vanished((edict_t *)NULL));
    printf("effective values ok: god, unnoticed and noclip for every flag and movetype, on and off\n");
}

static void the_command(void){
    unsigned long boot;
    game();
    AW_VanishInit();
    assert(!strcmp(reset_name,"vanish") && reset_fn && digest_fn && aw_save_load_started && aw_hud_vanish_draw &&
           aw_fxrow_vanish_reserve);
    boot=digest_fn();
    /* not the vanish word: the god command's own (dbg god on) */
    assert(command("on",NULL,NULL)==0 && command(NULL,NULL,NULL)==0 && !vanished());
    /* no game */
    sv.active=0;assert(command("vanish",NULL,NULL)==1 && strstr(printed,"needs a running game") && !AW_VanishOn());
    sv.active=1;
    /* a bad word: the usage line, nothing changes */
    assert(command("vanish","maybe",NULL)==1 && strstr(printed,"Usage: dbg vanish") && !vanished());
    assert(command("vanish","on","more")==1 && strstr(printed,"Usage") && !vanished());
    /* on (the toggle): one line, the fights on the player ended, the player's own state untouched */
    fights_on_player=2;player->v.velocity[0]=50;
    assert(command("vanish",NULL,NULL)==1 && vanished() && AW_VanishOn());
    assert(!strncmp(printed,"vanish ON: ",11) && strstr(printed,"harm and alert no one") &&
           strstr(printed,"2 fights on you ended") && !strchr(printed,'\n')[1]);
    assert(player->v.flags==0 && player->v.movetype==MOVETYPE_WALK && !noclip_anglehack && player->v.velocity[0]==50);
    assert(AW_VanishFlags(player)==(FL_GODMODE|FL_NOTARGET) && AW_VanishMovetype(player)==MOVETYPE_NOCLIP);
    /* on again: said, no change */
    assert(command("vanish","on",NULL)==1 && !strcmp(printed,"vanish ON\n") && vanished());
    /* off inside a wall while vanish is what flies: refused, vanish stays */
    in_solid=1;
    assert(command("vanish","off",NULL)==1 && strstr(printed,"Still inside solid") && vanished());
    /* ... but with noclip on of its own the flight goes on: off at once */
    noclip();
    assert(command("vanish","false",NULL)==1 && !strcmp(printed,"vanish OFF\n") && !vanished());
    assert(player->v.movetype==MOVETYPE_NOCLIP && noclip_anglehack && player->v.velocity[0]==50);   /* noclip's own */
    noclip();in_solid=0;
    /* off in the clear: the flight stops where it is (velocity 0, the spot kept for the stuck check), as noclip's end */
    player->v.origin[0]=123;
    assert(command("vanish","1",NULL)==1 && vanished());
    assert(command("vanish",NULL,NULL)==1 && !strcmp(printed,"vanish OFF\n") && !vanished());
    assert(player->v.velocity[0]==0 && player->v.oldorigin[0]==123 && player->v.movetype==MOVETYPE_WALK);
    /* a map change keeps it (the server goes down and comes back: nothing ends it) */
    assert(command("vanish","on",NULL)==1 && vanished());
    sv.active=0;assert(!AW_VanishedEdict() && AW_VanishOn());
    sv.active=1;assert(vanished());
    /* a load ends it, with a line */
    printed[0]=0;aw_save_load_started();
    assert(!vanished() && !AW_VanishOn() && !strcmp(printed,"vanish OFF (a saved game loads)\n"));
    printed[0]=0;aw_save_load_started();assert(!printed[0]);   /* off already: nothing said */
    /* New Game and dbg restartgame end it, with a line; the state is the boot's again */
    assert(command("vanish","on",NULL)==1 && vanished() && digest_fn()!=boot);
    printed[0]=0;reset_fn(1);
    assert(!vanished() && !strcmp(printed,"vanish OFF (New Game)\n") && digest_fn()==boot);
    assert(command("vanish","on",NULL)==1);printed[0]=0;reset_fn(0);
    assert(!vanished() && strstr(printed,"restarts") && digest_fn()==boot);
    printed[0]=0;reset_fn(1);assert(!printed[0]);
    printf("command ok: on, off, toggle, usage, no game, inside a wall, a load, New Game, a map change\n");
}

static void the_actors_player(void){
    int *g=(int *)globals+GLOBAL_OFS;
    game();AW_VanishInit();
    /* off: the frame leaves the game's value */
    AW_VanishFrame();assert(*g==44);
    /* on: world for the actors' thinks every frame */
    assert(command("vanish","on",NULL)==1);
    AW_VanishFrame();assert(*g==0);
    AW_VanishFrame();assert(*g==0);
    /* a map change: a new program's globals, PutClientInServer sets it again; the next frame takes it away again */
    progs=&program2;memset(globals,0,sizeof(globals));*g=48;
    AW_VanishFrame();assert(*g==0);
    /* off: the game's value back (the new map's) */
    assert(command("vanish","off",NULL)==1 && *g==48);
    AW_VanishFrame();assert(*g==48);
    /* a program without the global: nothing written, nothing breaks */
    global_present=0;progs=&program3;
    assert(command("vanish","on",NULL)==1);AW_VanishFrame();assert(*g==48);
    assert(command("vanish","off",NULL)==1 && *g==48);
    global_present=1;
    /* the global was world when vanish began (no player put in yet): world it stays */
    progs=&program2;*g=0;assert(command("vanish","on",NULL)==1);AW_VanishFrame();
    assert(command("vanish","off",NULL)==1 && *g==0);
    printf("actors' player ok: world while vanished, the game's value (a new map's too) back at the end\n");
}

static void the_mark(void){
    game();AW_VanishInit();aw_combat_guard_marker=guard_marker;
    /* off: no mark, nothing kept free */
    marks=0;aw_hud_vanish_draw(176,0,0);assert(!marks && aw_fxrow_vanish_reserve()==0);
    assert(command("vanish","on",NULL)==1);
    aw_hud_vanish_draw(176,0,0);assert(marks==1 && mark_x==290 && mark_y==193 && !strcmp(mark_text,"VANISH"));
    assert(aw_fxrow_vanish_reserve()==28);
    /* beside the guard mark (AW_UIWidth("Guard") here 25) */
    guarding=1;aw_hud_vanish_draw(176,0,AW_UIWidth("Guard"));assert(marks==2 && mark_x==261);
    assert(aw_fxrow_vanish_reserve()==57);guarding=0;
    /* the inspect lines lift it with the HUD */
    aw_hud_vanish_draw(168,8,0);assert(marks==3 && mark_y==185);
    /* a full-screen view: no strip, no mark */
    aw_hud_vanish_draw(200,0,0);assert(marks==3);
    /* the debug coordinates strip shows it among its cheat marks: this one is left out, nothing kept free */
    coords=1;aw_hud_vanish_draw(176,0,0);assert(marks==3 && aw_fxrow_vanish_reserve()==0);coords=0;
    /* every screen size the game draws */
    vid.width=640;vid.height=480;aw_hud_vanish_draw(456,0,0);assert(marks==4 && mark_x==610 && mark_y==473);
    assert(command("vanish","off",NULL)==1);aw_hud_vanish_draw(456,0,0);assert(marks==4);
    printf("mark ok: bottom right of the strip, beside the guard mark, lifted, none without a strip or with the coordinates\n");
}

/* every mode that writes the player's state, in every order with vanish on and off: the player's own state at every
 * step is exactly what it is without vanish, the effective values follow the rule, and at the end nothing is left */
static void the_modes(void){
    static const raw_t starts[]={{0,MOVETYPE_WALK,false},{FL_GODMODE,MOVETYPE_WALK,false},{FL_NOTARGET,MOVETYPE_FLY,false},
                                 {0,MOVETYPE_NOCLIP,true},{FL_GODMODE|FL_NOTARGET,MOVETYPE_NONE,false}};
    /* the six orders of the mode's start (S) and end (E) with vanish on (V) and off (O) */
    static const char *const orders[]={"SEVO","SVEO","SVOE","VSEO","VSOE","VOSE"};
    int m,s,o,step,runs=0;
    game();AW_VanishInit();
    for(m=0;m<5;m++)for(s=0;s<5;s++)for(o=0;o<6;o++){
        raw_t with[5],without[5];int pass;
        for(pass=0;pass<2;pass++){
            raw_t *track=pass?with:without;
            if(AW_VanishOn())assert(command("vanish","off",NULL)==1);
            player->v.flags=starts[s].flags;player->v.movetype=starts[s].movetype;noclip_anglehack=starts[s].anglehack;
            orbit.active=photo_on=0;
            track[0]=raw_now();
            for(step=0;step<4;step++){
                char e=orders[o][step];char where[96];
                if(e=='S')modes[m].start();
                else if(e=='E')modes[m].end();
                else if(pass)assert(command("vanish",e=='V'?"on":"off",NULL)==1 && vanished()==(e=='V'));
                track[step+1]=raw_now();
                snprintf(where,sizeof(where),"%s, %s, from start %d, step %d",modes[m].name,orders[o],s,step);
                effective_check(where);
            }
        }
        for(step=0;step<5;step++)if(!raw_same(with[step],without[step])){
            fprintf(stderr,"%s, order %s, start %d: after step %d the player's own state differs with vanish "
                    "(flags %g/%g, movetype %g/%g, anglehack %d/%d)\n",modes[m].name,orders[o],s,step,
                    (double)with[step].flags,(double)without[step].flags,(double)with[step].movetype,
                    (double)without[step].movetype,with[step].anglehack,without[step].anglehack);
            assert(0);
        }
        /* vanish has ended; each mode's start and end (or its toggle twice) leave exactly the state it found (noclip's
         * own end is a walk, Host_Noclip_f: from a flight or a hold it ends walking, with vanish or without) */
        assert(!vanished());
        if(m!=2)assert(raw_same(with[4],starts[s]));
        runs++;
    }
    /* the three camera orders of the brief, with the debug camera's pan (camera_detach / AW_ViewOrbitEnd) */
    player->v.flags=0;player->v.movetype=MOVETYPE_WALK;noclip_anglehack=false;orbit.active=0;
    /* 1. vanish, pan, pan end: still vanished */
    assert(command("vanish","on",NULL)==1);cam_start();cam_end();
    assert(vanished() && player->v.flags==0 && player->v.movetype==MOVETYPE_WALK && !noclip_anglehack);
    assert(AW_VanishFlags(player)==(FL_GODMODE|FL_NOTARGET) && AW_VanishMovetype(player)==MOVETYPE_NOCLIP);
    assert(command("vanish","off",NULL)==1);
    /* 2. pan, vanish, pan end: still vanished */
    cam_start();assert(command("vanish","on",NULL)==1);cam_end();
    assert(vanished() && player->v.flags==0 && player->v.movetype==MOVETYPE_WALK && !noclip_anglehack);
    assert(AW_VanishMovetype(player)==MOVETYPE_NOCLIP);
    assert(command("vanish","off",NULL)==1);
    /* 3. vanish, pan, vanish off (inside a wall: the camera flies on its own noclip), pan end: not vanished, the
     *    player's state as before */
    assert(command("vanish","on",NULL)==1);cam_start();
    in_solid=1;assert(command("vanish","off",NULL)==1 && !vanished());in_solid=0;
    assert(player->v.movetype==MOVETYPE_NOCLIP && ((int)player->v.flags&FL_NOTARGET));   /* the camera's own, still on */
    cam_end();
    assert(!vanished() && player->v.flags==0 && player->v.movetype==MOVETYPE_WALK && !noclip_anglehack);
    assert(AW_VanishFlags(player)==0 && AW_VanishMovetype(player)==MOVETYPE_WALK);
    printf("modes ok: %d runs of god, notarget, noclip, photo mode and the cameras in every order with vanish; the "
           "three camera orders\n",runs);
}

int main(void){
    rules();
    effective_values();
    the_command();
    the_actors_player();
    the_mark();
    the_modes();
    return 0;
}
