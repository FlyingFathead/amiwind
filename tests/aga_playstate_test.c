/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg playstate (aw_playstate.c, SERIAL-CONSOLE-PLAIN-TERMINAL-78): the lines of the play readout, each field, "-"
 * for none and "?" for not known; the sample dropped while the PC has not read the one before; the last hit forgotten
 * with its map and at New Game; who fights the player, how many and where the nearest are; the end with the serial link; and nothing at all while it is off. This file is the rest
 * of the engine: a stubbed clock, a player and two actors, the console kept as text. Every reader here that could make
 * a record fails, and the game's own state is compared byte by byte round each sample. The serial link's side (the
 * link closed, what the PC has read) is in aga_serial_cancel_test.c, the hits' in aga_combat_test.c.
 * tests/test_playstate.py also builds it over deliberately broken copies of aw_playstate.c, which must fail here. */
#include "quakedef.h"
#include "aw_character.h"
#include "aw_combat.h"
#include "aw_actorstate.h"
#include "aw_actorhealth.h"
#include "aw_actors.h"
#include "aw_reset.h"
#include <assert.h>
#include <stdarg.h>

static char console[16384];static int prints;
#undef assert
#define assert(c) do{if(!(c)){printf("Assertion %s:%d %s\nconsole: %s\n",__FILE__,__LINE__,#c,console);exit(1);}}while(0)

/* ---- the engine around it ---- */
client_static_t cls;client_state_t cl;server_t sv;server_static_t svs;
double realtime;aw_character_t aw_character;
int con_asked_reply,con_notify_quiet;
void (*aw_playstate_frame)(void);                           /* aw_exec.c's */
void (*aw_serial_playstate_ended)(void);                    /* aw_remote.c's */
void (*aw_combat_hit_seen)(struct edict_s *from,struct edict_s *on,const char *kind,float damage);   /* aw_combat.c's */
void AW_PlayStateInit(void);

static char strings[256]="\0player\0aw_npc\0aw_creature\0aw_corpse\0aw_door\0mudcrab\0cliff racer\0"
    "an_actor_id_of_forty_letters_or_so_01234";
char *pr_strings=strings;
static int string_of(const char *s){int n;for(n=1;strcmp(strings+n,s);n+=(int)strlen(strings+n)+1)assert(strings[n]);return n;}

void Con_Printf(char *fmt,...)
{
    char line[1024];va_list a;
    va_start(a,fmt);vsnprintf(line,sizeof(line),fmt,a);va_end(a);
    assert(con_asked_reply==1 && con_notify_quiet==1);      /* an asked reply, never over the view */
    assert(strlen(console)+strlen(line)<sizeof(console));strcat(console,line);prints++;
}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
float anglemod(float a){return (360.0f/65536)*((int)(a*(65536/360.0f))&65535);}

#define BODIES 11
static edict_t body[BODIES];static client_t clients[1];     /* 0 the world, 1 the player, 4 a door, the others actors */
#define P (&body[1])
static eval_t ref[BODIES],source[BODIES];
eval_t *GetEdictFieldValue(edict_t *e,char *field)
{
    if(!strcmp(field,"aw_source_id"))return &source[e-body];
    assert(!strcmp(field,"aw_ref"));return e==&body[4]?NULL:&ref[e-body];
}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-body);}
static edict_t *aimed,*enemy;static aw_fighter_t sheet[BODIES];static int fights[BODIES];
/* the fight slots: 0 none, 1 it fights, 2 dead, 3 held by one that fights no one; ON_ME: its fight is the player */
static int slot[BODIES],on_me[BODIES];
int AW_CombatFighterEdicts(edict_t **out,int max)
{int i,n=0;assert(max==AW_COMBAT_FIGHTERS_MAX);for(i=2;i<BODIES;i++)if(slot[i])out[n++]=&body[i];return n;}
int AW_CombatSlotState(edict_t *e,float *health){assert(!health);return slot[e-body]==3?0:slot[e-body];}
edict_t *AW_CombatTargetOf(edict_t *e,int *fights_player){*fights_player=on_me[e-body];return on_me[e-body]?NULL:&body[2];}
edict_t *AW_NPCTargetReach(edict_t *player,vec3_t angles,float reach){assert(player==P && angles==P->v.v_angle && reach==4096);return aimed;}
edict_t *AW_CombatEnemyNow(void){return enemy;}
const aw_fighter_t *AW_CombatFighter(struct edict_s *e){return fights[e-body]?&sheet[e-body]:NULL;}
static aw_actor_t record[BODIES];static int recorded[BODIES];
aw_actor_t *AW_ActorHealthRecord(struct edict_s *e,int make){assert(!make);return recorded[e-body]?&record[e-body]:NULL;}
static float fatigue,fatigue_max;
float AW_CombatPlayerFatigue(float *maximum){*maximum=fatigue_max;return fatigue;}
static const char *scene="seyda",*screen="game";static unsigned long ticks,log_end,log_read;static int link_open;
const char *AW_SceneName(void){return scene;}
const char *AW_RemoteScreen(void){return screen;}
unsigned long AW_RemoteTicks(void){return ticks;}
unsigned long AW_RemoteLogEnd(void){if(link_open)log_end+=100;return link_open?log_end:0;}   /* a sample is logged by now */
int AW_RemoteLogRead(unsigned long mark){return !link_open || log_read>=mark;}

static aw_reset_fn reset_fn;static aw_reset_digest_fn digest_fn;
int AW_ResetRegister(const char *name,aw_reset_fn reset,aw_reset_digest_fn digest){assert(name && reset && digest);reset_fn=reset;digest_fn=digest;return 1;}
unsigned long AW_ResetHash(unsigned long seed,const void *bytes,unsigned long size)
{
    const unsigned char *p=bytes;while(size--)seed=((seed^*p++)*16777619UL)&0xffffffffUL;return seed;
}
static void (*run)(void);static char *words[4];static int nwords;
void Cmd_AddCommand(char *name,void (*fn)(void)){assert(!strcmp(name,"aw_playstate") && !run);run=fn;}
int Cmd_Argc(void){return nwords;}
char *Cmd_Argv(int n){return n<nwords?words[n]:"";}
static void dbg(char *word){words[0]="aw_playstate";words[1]=word;nwords=word?2:1;run();}

/* ---- the scene ---- */
static void being(int i,const char *kind,float number)
{
    memset(&body[i],0,sizeof(body[i]));body[i].v.classname=string_of(kind);ref[i]._float=number;
    source[i].string=0;fights[i]=recorded[i]=slot[i]=on_me[i]=0;memset(&sheet[i],0,sizeof(sheet[i]));memset(&record[i],0,sizeof(record[i]));
}
/* actor I fights the player, X Y Z away from him */
static void foe(int i,float x,float y,float z,const char *id)
{
    being(i,"aw_creature",100+i);slot[i]=on_me[i]=fights[i]=1;sheet[i].health=30+i;sheet[i].health_max=55;
    source[i].string=string_of(id);
    body[i].v.origin[0]=P->v.origin[0]+x;body[i].v.origin[1]=P->v.origin[1]+y;body[i].v.origin[2]=P->v.origin[2]+z;
}
static int hooks(void){return !!aw_playstate_frame+!!aw_combat_hit_seen+!!aw_serial_playstate_ended;}
static void fresh(void)
{
    int i;
    if(hooks())dbg("off");
    assert(!hooks());
    memset(&cl,0,sizeof(cl));sv.active=true;cls.signon=SIGNONS;svs.clients=clients;clients[0].edict=P;
    being(1,"player",0);being(2,"aw_npc",17);being(3,"aw_creature",18);being(4,"aw_door",0);
    for(i=5;i<BODIES;i++)being(i,"aw_creature",100+i);
    P->v.origin[0]=.9f;P->v.origin[1]=-48.3f;P->v.origin[2]=72.5f;P->v.view_ofs[2]=22;P->v.health=41.6f;
    cl.viewangles[PITCH]=-8.4f;cl.viewangles[YAW]=0;
    memset(&aw_character,0,sizeof(aw_character));aw_character.valid=1;
    aw_character.maximum[0]=60;aw_character.current[1]=23;aw_character.maximum[1]=50;aw_character.current[0]=5;
    fatigue=89;fatigue_max=120;aimed=enemy=NULL;scene="seyda";screen="game";ticks=812;link_open=0;log_end=log_read=0;
    realtime=floor(realtime)+100.2;reset_fn(1);   /* a fifth into a second */
    console[0]=0;prints=0;
}
static void clear(void){console[0]=0;prints=0;}
/* one frame of the game, S seconds after the last: the hook as aw_exec.c calls it; nothing of the game's own changes */
static void frame(double s)
{
    static edict_t bodies[BODIES];static aw_fighter_t sheets[BODIES];static aw_actor_t records[BODIES];static aw_character_t you;
    memcpy(bodies,body,sizeof(body));memcpy(sheets,sheet,sizeof(sheet));memcpy(records,record,sizeof(record));you=aw_character;
    realtime+=s;
    if(aw_playstate_frame)aw_playstate_frame();
    assert(!memcmp(bodies,body,sizeof(body)) && !memcmp(sheets,sheet,sizeof(sheet)));
    assert(!memcmp(records,record,sizeof(record)) && !memcmp(&you,&aw_character,sizeof(you)));
    assert(!con_asked_reply && !con_notify_quiet);
}
/* the value of FIELD (" hp=") in the last line that starts with LINE ("P1"), into a static buffer */
static const char *field(const char *line,const char *name)
{
    static char out[64];char *at=console,*l=NULL,key[24];int n;
    for(;at && *at;at=strchr(at,'\n')?strchr(at,'\n')+1:NULL)if(!strncmp(at,line,2))l=at;
    assert(l);snprintf(key,sizeof(key)," %s=",name);at=strstr(l,key);assert(at && at<strchr(l,'\n'));
    at+=strlen(key);n=(int)strcspn(at," \n");assert(n>0 && n<(int)sizeof(out));memcpy(out,at,n);out[n]=0;
    return out;
}
#define is(line,name,value) assert(!strcmp(field(line,name),value))

static void example(void)   /* the lines as docs/EXPERIMENTAL-SERIAL.md shows them */
{
    int k;
    fresh();dbg("on");assert(!strcmp(console,"playstate: on, a sample a second\n"));
    aimed=&body[2];recorded[2]=1;record[2].dyn_cur[0]=19;record[2].dyn_base[0]=45;enemy=&body[3];
    foe(3,90.5f,-90.5f,-6,"mudcrab");ref[3]._float=18;sheet[3].health=31;
    aw_combat_hit_seen(&body[3],P,"blow",3.98f);
    clear();frame(.16);
    assert(!strncmp(console,"P1 n=",5));
    is("P1","tick","812");is("P1","scene","seyda");is("P1","local","0,-48,72");is("P1","hdg","90");is("P1","pitch","-8");
    is("P1","win","game");is("P1","hp","42/60");is("P1","mp","23/50");is("P1","ft","89/120");
    is("C1","aim","17");is("C1","hp","19/45");is("C1","enemy","18");is("C1","hit","1");is("C1","src","18");
    is("C1","dst","me");is("C1","kind","blow");is("C1","dmg","4");is("C1","age_ms","160");
    {char expect[500];unsigned long n;assert(sscanf(console,"P1 n=%lu",&n)==1);
     snprintf(expect,sizeof(expect),"P1 n=%lu tick=812 scene=seyda local=0,-48,72 hdg=90 pitch=-8 win=game hp=42/60 mp=23/50 ft=89/120\n"
              "C1 n=%lu aim=17 hp=19/45 enemy=18 hit=1 src=18 dst=me kind=blow dmg=4 age_ms=160 foes=1\n"
              "E1 n=%lu ref=18 hp=31/55 dist=128 brg=45 dz=-6 id=mudcrab\n",n,n,n);
     assert(!strcmp(console,expect));}
    assert(prints==3 && strlen(console)<=260);
    for(k=0;console[k];k++)assert(console[k]=='\n' || (console[k]>=' ' && console[k]<127));
}
static void fields(void)
{
    static const struct {float yaw;const char *heading;} turn[]={{0,"90"},{90,"0"},{-90,"180"},{180,"270"},{-45,"135"}};
    int k;
    fresh();dbg("on");
    for(k=0;k<5;k++){cl.viewangles[YAW]=turn[k].yaw;frame(1);is("P1","hdg",turn[k].heading);}
    /* an actor's health: its fight sheet before its record, a body's too; never below 0 */
    aimed=&body[2];recorded[2]=1;record[2].dyn_cur[0]=30;record[2].dyn_base[0]=45;frame(1);is("C1","hp","30/45");
    fights[2]=1;sheet[2].health=12.4f;sheet[2].health_max=45;frame(1);is("C1","hp","12/45");
    body[2].v.classname=string_of("aw_corpse");sheet[2].health=-3;frame(1);is("C1","aim","17");is("C1","hp","0/45");
    aimed=&body[3];recorded[3]=1;record[3].dyn_cur[0]=record[3].dyn_base[0]=7;frame(1);is("C1","aim","18");is("C1","hp","7/7");
    /* the aimed actor is not the enemy of the fight, nor the other way round */
    enemy=&body[2];frame(1);is("C1","aim","18");is("C1","enemy","17");
    aimed=NULL;frame(1);is("C1","aim","-");is("C1","hp","-");is("C1","enemy","17");
    /* a blow given, a shot, the fatigue alone, tenths, nothing done, and its age; each with the next number */
    aw_combat_hit_seen(P,&body[2],"shot",12.34f);frame(1.5);
    is("C1","hit","1");is("C1","src","me");is("C1","dst","17");is("C1","kind","shot");is("C1","dmg","12.3");is("C1","age_ms","1500");
    frame(1);is("C1","hit","1");is("C1","age_ms","2500");
    aw_combat_hit_seen(P,&body[3],"fatigue",.96f);aw_combat_hit_seen(&body[3],P,"blow",0);frame(1);
    is("C1","hit","3");is("C1","src","18");is("C1","dst","me");is("C1","kind","blow");is("C1","dmg","0");
    aw_combat_hit_seen(P,&body[3],"fatigue",.96f);frame(1);is("C1","hit","4");is("C1","kind","fatigue");is("C1","dmg","1");
    screen="inventory";scene="_i1234";ticks=4294967295UL;frame(1);
    is("P1","win","inventory");is("P1","scene","_i1234");is("P1","tick","4294967295");
}
/* who fights him: how many, the nearest four told, the nearest first, each where it is from where he looks */
static void who_fights(void)
{
    static const struct {float x,y,yaw;const char *way;} at[]={{100,0,0,"0"},{0,-100,0,"90"},{-100,0,0,"180"},{0,100,0,"270"},
        {0,100,90,"0"},{100,0,90,"90"},{100,0,-90,"270"},{-100,-100,-135,"0"},{100,1,0,"359"},{100,.1f,0,"0"},{100,-1,0,"1"},
        {100,0,-179,"181"},{0,0,0,"0"}};
    char *line;int k;
    fresh();dbg("on");clear();frame(1);is("C1","foes","0");assert(prints==2);
    for(k=0;k<(int)(sizeof(at)/sizeof(at[0]));k++){
        cl.viewangles[YAW]=at[k].yaw;foe(5,at[k].x,at[k].y,12,"mudcrab");clear();frame(1);
        is("C1","foes","1");is("E1","brg",at[k].way);is("E1","dz","12");assert(prints==3);
    }
    is("E1","dist","0");is("E1","ref","105");is("E1","hp","35/55");is("E1","n",field("P1","n"));
    /* a dead one, one that holds a slot and fights no one, one whose fight is another actor: none of his */
    fresh();dbg("on");foe(5,10,0,0,"mudcrab");slot[5]=2;foe(6,20,0,0,"mudcrab");slot[6]=3;foe(7,30,0,0,"mudcrab");on_me[7]=0;
    clear();frame(1);is("C1","foes","0");assert(prints==2);
    /* seven: all counted, the nearest four told in their order; the height counts for nothing */
    fresh();dbg("on");
    foe(5,300,0,0,"mudcrab");foe(6,0,50,900,"cliff racer");foe(7,200,0,0,"mudcrab");foe(8,-400,0,0,"mudcrab");
    foe(9,0,-100,0,"mudcrab");foe(10,250,0,0,"mudcrab");foe(2,60,0,0,"mudcrab");
    clear();frame(1);is("C1","foes","7");assert(prints==6);
    line=strstr(console,"\nE1 ");
    assert(line && strstr(line," ref=106 hp=36/55 dist=50 brg=270 dz=900 id=cliff racer\nE1 "));
    line=strstr(line+1,"\nE1 ");assert(line && strstr(line," ref=102 hp=32/55 dist=60 ")==strstr(line," ref="));
    line=strstr(line+1,"\nE1 ");assert(line && strstr(line," ref=109 hp=39/55 dist=100 ")==strstr(line," ref="));
    line=strstr(line+1,"\nE1 ");assert(line && strstr(line," ref=107 hp=37/55 dist=200 ")==strstr(line," ref="));
    assert(!strstr(line+1,"\nE1 "));
    /* no number, no name, no health the game holds */
    fresh();dbg("on");foe(5,10,0,0,"mudcrab");ref[5]._float=0;source[5].string=0;fights[5]=0;clear();frame(1);
    is("E1","ref","e5");is("E1","hp","?");is("E1","id","?");
    /* no game: none counted, nothing told */
    sv.active=false;cls.signon=0;clear();frame(1);is("C1","foes","-");assert(prints==2);
}
static void none(void)
{
    static const char *const c1[]={"aim","hp","enemy","hit","src","dst","kind","dmg","age_ms"};
    static const char *const p1[]={"local","hdg","pitch","hp","mp","ft"};int k;
    fresh();dbg("on");frame(1);
    for(k=0;k<9;k++)is("C1",c1[k],"-");
    aimed=&body[4];frame(1);is("C1","aim","-");is("C1","hp","-");   /* a door is no actor */
    /* no game: the title menu */
    aimed=&body[2];enemy=&body[3];aw_combat_hit_seen(&body[3],P,"blow",4);
    sv.active=false;cls.signon=0;scene="none";screen="menu";clear();frame(1);
    for(k=0;k<9;k++)is("C1",c1[k],"-");
    for(k=0;k<6;k++)is("P1",p1[k],"-");
    is("P1","win","menu");is("P1","scene","none");
}
static void unknown(void)
{
    static const char *const hit[]={"hit","src","dst","kind","dmg","age_ms"};int k;
    fresh();dbg("on");
    aimed=&body[2];enemy=&body[3];frame(1);is("C1","aim","17");is("C1","hp","?");   /* unchanged since the game data */
    ref[2]._float=ref[3]._float=0;aw_combat_hit_seen(&body[3],P,"blow",4);frame(1);
    is("C1","aim","e2");is("C1","enemy","e3");is("C1","src","e3");is("C1","dst","me");   /* no reference: the entity */
    aw_character.valid=0;frame(1);is("P1","hp","?");is("P1","mp","?");is("P1","ft","?");is("P1","local","0,-48,72");
    dbg("off");clear();dbg("once");for(k=0;k<6;k++)is("C1",hit[k],"?");   /* off: no hit is told */
}
static void longest(void)   /* the longest values the fields can hold: no line is cut, both end with their newline */
{
    fresh();dbg("on");
    P->v.origin[0]=P->v.origin[1]=P->v.origin[2]=-1000000;cl.viewangles[YAW]=91;cl.viewangles[PITCH]=-89;
    P->v.health=aw_character.maximum[0]=aw_character.current[1]=aw_character.maximum[1]=fatigue=fatigue_max=100000;
    ticks=4294967295UL;scene="a scene name of far over thirty-one letters";screen="a window name of over twenty letters";
    ref[2]._float=ref[3]._float=16777215;aimed=&body[2];enemy=&body[3];fights[2]=1;sheet[2].health=sheet[2].health_max=100000;
    foe(5,2000000,2000000,-2000000,"an_actor_id_of_forty_letters_or_so_01234");ref[5]._float=16777215;
    sheet[5].health=sheet[5].health_max=100000;
    aw_combat_hit_seen(&body[2],&body[3],"fatigue",100000.5f);realtime+=2000000;clear();frame(1);
    assert(prints==3 && strchr(console,'\n')[1]=='C' && console[strlen(console)-1]=='\n');
    is("E1","id","an_actor_id_of_forty_letters_or");is("E1","hp","100000/100000");is("E1","dist","2828427");
    is("C1","dmg","100000.5");is("C1","age_ms","2000001000");is("C1","aim","16777215");
}
static void once_a_second(void)
{
    int k;unsigned long n0,n1;
    fresh();dbg("on");clear();
    for(k=0;k<100;k++)frame(.05);                              /* 5 s in frames of 50 ms */
    assert(prints==2*5 || prints==2*6);
    clear();frame(1);n0=strtoul(field("P1","n"),NULL,10);
    clear();frame(7);assert(prints==2);                       /* a long frame: one sample, the missed not made up for */
    n1=strtoul(field("P1","n"),NULL,10);assert(n1==n0+1);
    realtime=floor(realtime)+.2;clear();frame(.5);assert(!prints);frame(.5);assert(prints==2);is("C1","n",field("P1","n"));
    /* a map loading: nothing until its first frame in the game */
    cls.signon=1;clear();for(k=0;k<100;k++)frame(.05);
    assert(!prints);cls.signon=SIGNONS;frame(.05);assert(prints==2);
}
static void dropped(void)   /* the PC has not read the sample before: the new one is not printed, its number counts */
{
    unsigned long n0;int k;
    fresh();link_open=1;dbg("on");clear();
    frame(1);assert(prints==2);n0=strtoul(field("P1","n"),NULL,10);
    clear();for(k=0;k<5;k++)frame(1);
    assert(!prints);
    log_read=log_end;frame(1);assert(prints==2);              /* one sample, the newest: none waited */
    assert(strtoul(field("P1","n"),NULL,10)==n0+6);
    clear();frame(1);assert(!prints);dbg("once");assert(prints==2);   /* asked for: it goes out */
    /* turned on again: the first sample waits for nothing */
    clear();frame(1);assert(!prints);dbg("off");dbg("on");clear();frame(1);assert(prints==2);
}
static void forgotten(void)
{
    unsigned long boot;
    fresh();boot=digest_fn();dbg("on");
    aw_combat_hit_seen(&body[3],P,"blow",4);frame(1);is("C1","hit","1");assert(digest_fn()!=boot);
    aw_combat_hit_seen(NULL,NULL,NULL,0);clear();frame(1);is("C1","hit","-");is("C1","src","-");is("C1","age_ms","-");   /* a new map */
    assert(hooks()==3);                                        /* the readout goes on there */
    aw_combat_hit_seen(P,&body[3],"blow",4);frame(1);is("C1","hit","2");   /* the count goes on: a new hit shows */
    reset_fn(1);assert(digest_fn()==boot && hooks()==3);        /* New Game: as a fresh boot has it, the readout goes on */
    clear();frame(1);is("C1","hit","-");
    aw_combat_hit_seen(P,&body[3],"blow",4);frame(1);is("C1","hit","1");
    dbg("off");dbg("on");frame(1);is("C1","hit","-");           /* nothing was told while it was off */
}
static void off(void)
{
    int k;
    fresh();assert(!hooks());
    for(k=0;k<200;k++)frame(.05);
    assert(!prints);
    dbg("once");assert(prints==2 && !hooks());clear();         /* one sample, and nothing runs after it */
    for(k=0;k<200;k++)frame(.05);
    assert(!prints);
    dbg("on");assert(hooks()==3);frame(1);aw_combat_hit_seen(P,&body[3],"blow",4);
    dbg("on");frame(1);is("C1","hit","1");                      /* on again: nothing starts anew */
    dbg("off");assert(!hooks());assert(strstr(console,"playstate: off\n"));clear();
    for(k=0;k<200;k++)frame(.05);
    assert(!prints);
    /* the serial link closes: off, said once */
    dbg("on");clear();aw_serial_playstate_ended();
    assert(!hooks() && !strcmp(console,"playstate: off (serial link closed)\n"));
    clear();for(k=0;k<200;k++)frame(.05);
    assert(!prints);
    /* any other word, or none: how it stands and the words, nothing changed */
    dbg(NULL);assert(!strcmp(console,"playstate: off (once / on / off)\n") && !hooks());clear();
    dbg("ON");assert(hooks()==3);clear();dbg("fast");
    assert(!strcmp(console,"playstate: on (once / on / off)\n") && hooks()==3);
}

int main(void)
{
    AW_PlayStateInit();assert(run && reset_fn && digest_fn);
    example();fields();who_fights();none();unknown();longest();once_a_second();dropped();forgotten();off();
    printf("play readout ok\n");
    return 0;
}
