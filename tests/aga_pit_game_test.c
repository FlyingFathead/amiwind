/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Two isolated copies of the actual Arena hooks, with local pipes in place
 * of the two serial ports. The fixture supplies a synthetic Pit and fighters.
 * A normal start (no -awpit, MULTIPLAYER-ARENA-DUEL-76): aw_pit host | join asks first (the cable warning, Cancel the
 * default), and nothing enters the Pit or opens a port before Cable connected: Cancel, a changed game, a still open
 * debug link and a replaced question leave it as it was; a new command asks again. */
#include <unistd.h>
#include <sys/wait.h>
#define main solo_main
#define COM_FOpenFile fixture_file
#define Cvar_VariableValue fixture_cvar
#define AW_CombatLoadout fixture_loadout
#include "aga_arena_test.c"
#undef AW_CombatLoadout
#undef Cvar_VariableValue
#undef COM_FOpenFile
#undef main
#include "aw_pit_serial.h"
#include "aw_pit_wire.h"
static int opened,armed,recording,debug_open,asks;
static unsigned long serial=1;
/* the engine's question (aw_msgbox.c AW_MsgBoxAsk), as it behaves: a new one or a close answers the shown one 0 */
static const char *ask_text;static const char *const *ask_buttons;static int ask_count;
static void (*ask_chosen)(int);static int (*ask_valid)(void);
static void ask_drop(void){void (*c)(int)=ask_chosen;ask_chosen=NULL;ask_valid=NULL;if(c)c(0);}
void AW_MsgBoxAsk(const char *t,const char *const *b,int n,void (*c)(int),int (*v)(void)){
    ask_drop();asks++;ask_text=t;ask_buttons=b;ask_count=n;ask_chosen=c;ask_valid=v;
}
void AW_MsgBoxAskClose(void){ask_drop();}
static void answer(int button){void (*c)(int)=ask_chosen;assert(c);ask_chosen=NULL;ask_valid=NULL;c(button);}
int AW_RemoteDebugPortOpen(void){return debug_open;}
static const char *room="vai000";
static unsigned char tx[96],rx[96];
cmd_source_t cmd_source=src_command;
aw_combat_settings_t aw_combat_settings;
int AW_PitGameMove(usercmd_t *cmd,int attack);
int AW_ExecActive(void){return 0;}
int AW_RecorderActive(void){return recording;}
int AW_RemoteLogging(void){return 0;}
static int window,frozen,guard;
int AW_WorldUIActive(void){return window;}
int AW_ModalWorldFrozen(void){return frozen;}
int AW_CombatGuarding(void){return guard;}
double Sys_FloatTime(void){return realtime;}
int COM_CheckParm(char *s){(void)s;return 0;}   /* a normal start: no -awpit, no other switch */
float Cvar_VariableValue(char *s){return !strcmp(s,"aw_serial_debug")?armed:fixture_cvar(s);}
int ChimRoom_Loaded(char *name,int n,unsigned long *s){
    if(!room)return 0;
    if(name)snprintf(name,n,"%s",room);
    if(s)*s=serial;
    return 1;
}
int COM_FOpenFile(char *name,FILE **fp){
    static char content[256];
    if((!strcmp(name,"maps/vai000.bsp") && have_pit) || !strcmp(name,"combat/settings.txt") ||
       !strcmp(name,"arena/player.txt")){
        *fp=fmemopen(content,sizeof(content),"r");return sizeof(content);
    }
    return fixture_file(name,fp);
}
int AW_CombatLoadout(const char *n,aw_fighter_t *f,char *s){
    if(!fixture_loadout(n,f,s))return 0;
    f->weapon=2;f->weapon_skill=AW_SK_LONG;f->reach=1;f->speed=1;
    f->attributes[AW_AGI]=10;f->skills[AW_SK_LONG]=100;
    f->health=f->health_max=10;f->fatigue=f->fatigue_max=50;
    memset(f->damage,10,sizeof(f->damage));return 1;
}
int AW_PitSerialOpen(void){assert(!opened);return opened=1;}
void AW_PitSerialClose(void){opened=0;}
int AW_PitSerialRead(unsigned char *dst,int cap){
    int n=rx[0];assert(opened && cap>=n);memcpy(dst,rx+1,n);rx[0]=0;return n;
}
int AW_PitSerialWrite(const unsigned char *b,int n){
    assert(opened && n<96 && !tx[0]);tx[0]=(unsigned char)n;memcpy(tx+1,b,n);return n;
}
static void endpoint(int host,int input,int output,int visitor){
    edict_t *p=&edicts[1];int i,finished=0,sent=0,received=0;
    float stopped[3];
    static qsocket_t q;
    usercmd_t cmd;
    cls.signon=SIGNONS;cls.state=ca_connected;cls.netcon=&q;
    pr_strings=strings;vid.width=320;vid.height=200;key_dest=key_game;
    sv.active=1;sv.edicts=edicts;svs.maxclients=1;svs.clients=&client;client.edict=p;
    fighter_model.numframes=31;gallery_model.numframes=1;
    p->v.mins[0]=p->v.mins[1]=-7.32f;p->v.maxs[0]=p->v.maxs[1]=7.32f;
    p->v.mins[2]=-16.625f;p->v.maxs[2]=16.625f;
    aw_character.valid=1;aw_character.maximum[0]=80;
    aw_combat_settings.fCombatDistance=128;aw_combat_settings.fHandToHandReach=1;
    aw_combat_settings.fCombatAngleXY=45;aw_combat_settings.fCombatAngleZ=45;
    aw_combat_settings.fFatigueBase=1;aw_combat_settings.fDamageStrengthBase=1;
    aw_combat_settings.fFatigueAttackBase=2;aw_combat_settings.fKnockDownMult=100;
    AW_ArenaInit();
    /* refused before any question: the debug console armed, or its link not yet shut, or the recorder on */
    have_pit=1;have_floor=1;armed=1;run("aw_pit host");assert(!asks && !enters);armed=0;
    debug_open=1;run("aw_pit join");assert(!asks && !enters);debug_open=0;
    recording=1;run("aw_pit host");assert(!asks && !enters);recording=0;
    /* the warning, word for word, Cancel first (the default) */
    run(host?"aw_pit host":"aw_pit join");
    assert(asks==1 && ask_count==2 && !enters && !opened && !strcmp(ask_buttons[0],"Cancel") &&
           !strcmp(ask_buttons[1],"Cable connected"));
    assert(!strcmp(ask_text,"WARNING - Serial cable\n"
        "If you are using a real Amiga, NEVER connect or disconnect the serial cable while either computer is on.\n"
        "If the cable is not connected, quit the game and turn off both computers. Connect the cable, then turn both "
        "computers back on and restart the game."));
    assert(ask_valid && ask_valid());
    answer(0);assert(!enters && !opened && strstr(printed,"cancelled"));               /* Cancel or Esc */
    /* the game changes while it is shown: withdrawn, and a late Cable connected does nothing */
    run(host?"aw_pit host":"aw_pit join");assert(asks==2);
    strcpy(sv.name,"other");assert(!ask_valid());answer(1);assert(!enters && !opened);sv.name[0]=0;
    run(host?"aw_pit host":"aw_pit join");assert(asks==3);
    recording=1;answer(1);assert(!enters && !opened);recording=0;
    /* replaced by a new command: the first answered Cancel, the new one stands */
    run("aw_pit join");run(host?"aw_pit host":"aw_pit join");assert(asks==5 && !enters);
    AW_MsgBoxAskClose();assert(!ask_chosen && !enters);                                  /* a disconnect closes it */
    /* the Pit's own files missing: refused at the answer, nothing taken */
    have_pit=0;run(host?"aw_pit host":"aw_pit join");answer(1);assert(!enters && !opened && strstr(printed,"Missing"));
    have_pit=1;
    /* a retry: Cable connected */
    run(host?"aw_pit host":"aw_pit join");assert(asks==7 && !opened);answer(1);
    assert(enters==1 && !strcmp(entered_map,"vai000") && !opened);
    strcpy(sv.modelname,"maps/vai000.bsp");spawn_scene("vai000");AW_ArenaSpawn(p);
    assert(AW_ArenaActive() && !opened);
    voice_slot=host;
    assert(AW_ArenaKey('T',1) && !local_lines && !opened);
    memset(&cmd,0,sizeof(cmd));cmd.forwardmove=200;
    for(i=0;i<210;i++){
        realtime=i/20.0;
        if(i==12 || i==14)assert(AW_ArenaKey('t',1) && AW_ArenaKey('t',0));
        /* Both players spend three seconds in windows, beyond the two-second
         * timeout. Then one returns to fight while the other stays in a menu.
         * Simulate a window that still has key_game and a held menu click. */
        if(i==37)cmd.forwardmove=0;  /* settle the last in-flight move */
        if(i==40){
            VectorCopy(p->v.origin,stopped);
            assert(!AW_ArenaKey(K_ESCAPE,1) && !leaves);
        }
        if(i>=40 && i<100){
            key_dest=i<60?key_menu:key_game;
            window=i>=60 && i<80;frozen=i>=80;
            guard=1;cmd.forwardmove=-200;cmd.sidemove=350;
            cl.viewangles[YAW]=45;cl.viewangles[PITCH]=60;
            if(rx[0])received++;
        }else if(i>=100){
            window=frozen=0;
            key_dest=host==visitor && i<136?key_menu:key_game;
            guard=i<103;cmd.forwardmove=cmd.sidemove=0;
        }
        assert(AW_PitGameMove(&cmd,(i>=40 && i<103) || (host!=visitor && i>=110)));
        draw();
        if(i>=40 && i<100){
            if(tx[0])sent++;
            assert(!memcmp(p->v.origin,stopped,sizeof(stopped)));
            assert(cl.viewangles[YAW]==(host?90:270) && cl.viewangles[PITCH]==0);
            assert(strstr(drawn,"Esc menu") && strstr(drawn,"Ctrl+X leave"));
        }
        if(i>=40 && i<110)assert(!strstr(drawn,"Rival swinging") && !strstr(drawn,"Rival guarding"));

        assert(write(output,tx,sizeof(tx))==(int)sizeof(tx));tx[0]=0;
        assert(read(input,rx,sizeof(rx))==(int)sizeof(rx));
        assert(!strstr(drawn,"failed") && !strstr(drawn,"Lost peer"));
        if(strstr(drawn,host!=visitor?"You won":"You lost"))finished=1;
        if(i==135){
            if(!finished || sent<55 || received<55)
                fprintf(stderr,"host=%d visitor=%d sent=%d received=%d drawn=%s coords=%f %f\n",host,visitor,sent,received,drawn,p->v.origin[0],p->v.origin[1]);
            assert(finished && sent>=55 && received>=55);
        }
    }
    if(!finished)fprintf(stderr,"role=%d shown=%s log=%s\n",host,drawn,printed);
    assert(finished && !opened && !engages);
    assert(local_lines==1 && remote_lines==1);
    assert(AW_ArenaKey('T',1) && local_lines==1);
    assert(AW_ArenaKey(K_ESCAPE,1) && leaves==1);AW_ArenaEnd();
    assert(!AW_ArenaKey('t',1));
    assert(!AW_PitGameMove(&cmd,0) && !AW_ArenaActive());
    close(input);close(output);
}
static void duel(int visitor){
    int a[2],b[2],status;pid_t pid;
    assert(!pipe(a) && !pipe(b));pid=fork();assert(pid>=0);
    if(!pid){close(a[0]);close(b[1]);endpoint(0,b[0],a[1],visitor);_exit(0);}
    close(a[1]);close(b[0]);endpoint(1,a[0],b[1],visitor);
    assert(waitpid(pid,&status,0)==pid && WIFEXITED(status) && WEXITSTATUS(status)==0);
}
int main(void){
    int visitor,status;
    for(visitor=0;visitor<2;visitor++){
        pid_t pid=fork();assert(pid>=0);
        if(!pid){duel(visitor);_exit(0);}
        assert(waitpid(pid,&status,0)==pid && WIFEXITED(status) && WEXITSTATUS(status)==0);
    }
    puts("PASS two local Arena clients, live menus for either player, melee, matching result, closed ports, return");return 0;
}
