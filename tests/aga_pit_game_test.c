/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Two isolated copies of the actual Arena hooks, with local pipes in place
 * of the two serial ports. The fixture supplies a synthetic Pit and fighters.
 * A normal start (no -awpit, MULTIPLAYER-ARENA-DUEL-76): aw_pit host | join asks first (the cable warning, Cancel the
 * default), and nothing enters the Pit or opens a port before Cable connected: Cancel, a changed game, a still open
 * debug link and a replaced question leave it as it was; a new command asks again.
 * What each player sees and hears (ARENA-DUEL-NO-ANIMATIONS-78): the rival walks, swings, is hit and falls, the own
 * arm swings once per wind-up, the blows sound, the sword, the shield and both health bars are the duel's, and all of
 * it is given back when the duel ends. The old code kept the rival on frame 0 in silence. */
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
#include "aw_inventory.h"
/* the hooks as their owners define them (aw_hand_models.c, aw_ui.c), with the campaign's own behind them */
int (*aw_hand_weapon_item)(int *weapon,char model[64]);
int (*aw_hand_block_item)(char id[64],char model[64]);
int (*aw_combat_enemy_bar)(float *fraction,float *alpha);
int (*aw_duel_bars)(float current[3],float maximum[3]);const char *aw_duel_weapon;
static int own_weapon(int *w,char m[64]){*w=1;strcpy(m,"own dagger");return 1;}
static int own_shield(char id[64],char m[64]){(void)id;(void)m;return 0;}
static int own_bar(float *f,float *a){(void)f;(void)a;return 0;}
static int arm_busy,arm_swings;
int AW_HandsCastStart(void);
int AW_HandsCastStart(void){if(arm_busy)return 0;arm_swings++;arm_busy=20;return 1;}   /* a second of clip */
int AW_InventoryRead(const char *id,aw_inventory_item_t *out){
    memset(out,0,sizeof(*out));
    if(!strcmp(id,"steel longsword")){out->weapon=2;strcpy(out->model,"progs/items/sword.mdl");return 1;}
    if(!strcmp(id,"steel_shield")){strcpy(out->model,"progs/items/shield.mdl");return 1;}
    return 0;
}
static int heard(int key){char k[8];snprintf(k,sizeof(k),"k%d ",key);return strstr(played,k)!=NULL;}
static int opened,armed,recording,debug_open,asks;
static int no_port,tries;static long speed;   /* the serial port cannot be opened; the opens asked for, and the last one's speed */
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
void AW_PitDisconnect(void);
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
int AW_PitSerialOpen(long baud){assert(!opened);tries++;speed=baud;return opened=!no_port;}
void AW_PitSerialClose(void){opened=0;}
int AW_PitSerialRead(unsigned char *dst,int cap){
    int n=rx[0];assert(opened && cap>=n);memcpy(dst,rx+1,n);rx[0]=0;return n;
}
int AW_PitSerialWrite(const unsigned char *b,int n){
    assert(opened && n<96 && !tx[0]);tx[0]=(unsigned char)n;memcpy(tx+1,b,n);return n;
}
/* a local game with its player, as both the duel and the lonely one start from */
static void campaign(void){
    edict_t *p=&edicts[1];static qsocket_t q;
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
    aw_hand_weapon_item=own_weapon;aw_hand_block_item=own_shield;aw_combat_enemy_bar=own_bar;
    AW_ArenaInit();
}
static void endpoint(int host,int input,int output,int visitor){
    edict_t *p=&edicts[1];int i,finished=0,sent=0,received=0;
    float stopped[3],now[3],most[3],fraction,alpha;
    int winner=host!=visitor,swung=0,walked=0,weapon=0,frame,at_death=0;char id[64],model[64];
    aw_character_t before;
    usercmd_t cmd;
    campaign();
    /* refused before any question: the debug console armed, or its link not yet shut, or the recorder on */
    have_pit=1;have_floor=1;armed=1;run("aw_pit host");assert(!asks && !enters);armed=0;
    debug_open=1;run("aw_pit join");assert(!asks && !enters);debug_open=0;
    recording=1;run("aw_pit host");assert(!asks && !enters);recording=0;
    assert(baud_cvar && baud_cvar->archive && baud_cvar->value==38400 && AW_PitBaud()==38400);
    baud_cvar->value=9600;assert(AW_PitBaud()==9600);baud_cvar->value=57600;assert(AW_PitBaud()==38400);   /* never another */
    baud_cvar->value=19200;assert(AW_PitBaud()==19200);baud_cvar->value=38400;
    /* MULTIPLAYER-ARENA-DUEL-76: the same guards in words, for the menu's page; asking opens, enters and asks nothing.
     * A command the page gave and a guard stops (it changed in between) goes back to the page with the reason */
    p->v.health=50;assert(!AW_ArenaRefusal(1) && !AW_ArenaRefusal(0));
    armed=1;assert(refused(1,"serial debug link") && !AW_ArenaRefusal(0));
    menu_asked=1;run("aw_pit host");assert(menu_returns==1 && menu_why && strstr(menu_why,"serial debug link") && !asks);
    armed=0;debug_open=1;assert(refused(1,"serial debug link"));debug_open=0;
    recording=1;assert(refused(1,"recording"));recording=0;
    have_pit=0;assert(refused(1,"no Arena Pit"));have_pit=1;
    p->v.health=0;assert(refused(1,"You are dead"));p->v.health=50;
    assert(!asks && !tries && !enters && menu_returns==1);menu_returns=0;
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
    assert(!menu_returns);                                                             /* typed: no menu opens */
    /* the same from the menu's page: the same warning, Cancel selected; Cancel is the page again with nothing over it;
     * Cable connected where the port does not open is the page with the reason, the game as it was; from the console
     * the reason is a line */
    menu_asked=1;run(host?"aw_pit host":"aw_pit join");assert(asks==2 && ask_valid() && !strcmp(ask_buttons[0],"Cancel"));
    answer(0);assert(menu_returns==1 && !menu_why && !tries && !enters);
    no_port=1;menu_asked=1;run(host?"aw_pit host":"aw_pit join");baud_cvar->value=19200;answer(1);
    assert(tries==1 && speed==19200 && !enters && !opened && !AW_ArenaActive() && menu_returns==2 &&
           menu_why && strstr(menu_why,"serial.device") && strstr(menu_why,"Your game is unchanged"));
    run(host?"aw_pit host":"aw_pit join");answer(1);
    assert(tries==2 && !enters && menu_returns==2 && strstr(printed,"could not be opened"));
    no_port=0;baud_cvar->value=38400;asks=1;tries=0;
    /* the game changes while it is shown: withdrawn, and a late Cable connected does nothing */
    run(host?"aw_pit host":"aw_pit join");assert(asks==2);
    strcpy(sv.name,"other");assert(!ask_valid());answer(1);assert(!enters && !opened);sv.name[0]=0;
    run(host?"aw_pit host":"aw_pit join");assert(asks==3);
    recording=1;answer(1);assert(!enters && !opened);recording=0;
    /* replaced by a new command: the first answered Cancel, the new one stands */
    run("aw_pit join");run(host?"aw_pit host":"aw_pit join");assert(asks==5 && !enters);
    AW_MsgBoxAskClose();assert(!ask_chosen && !enters);                                  /* a disconnect closes it */
    menu_asked=1;menu_leaves=0;run("aw_pit host");AW_PitDisconnect();asks--;
    assert(!ask_chosen && !enters && menu_returns==2 && menu_leaves==1);                 /* and no menu opens then */
    /* the Pit's own files missing: refused at the answer, nothing taken */
    have_pit=0;run(host?"aw_pit host":"aw_pit join");answer(1);assert(!enters && !opened && strstr(printed,"Missing"));
    have_pit=1;
    /* a retry: Cable connected */
    menu_asked=visitor;tries=0;baud_cvar->value=visitor?19200:38400;
    run(host?"aw_pit host":"aw_pit join");assert(asks==7 && !opened);answer(1);
    assert(enters==1 && !strcmp(entered_map,"vai000") && !opened && tries==1 && menu_returns==2);   /* tried, and shut */
    baud_cvar->value=visitor?38400:19200;   /* set in the console now: for the next duel, not this one */
    strcpy(sv.modelname,"maps/vai000.bsp");spawn_scene("vai000");AW_ArenaSpawn(p);
    assert(AW_ArenaActive() && !opened);
    /* one duel of the two starts its map again before the cable opens (the console's restart): the room and its spawn
     * come back without an end between them, and the game's own hooks must still be the ones given back at the end */
    if(!visitor){spawn_scene("vai000");AW_ArenaSpawn(p);assert(AW_ArenaActive() && !opened);}
    voice_slot=host;
    /* dressed for the duel: its sword and shield, and no bars before its first state */
    assert(aw_hand_weapon_item(&weapon,model) && weapon==2 && !strcmp(model,"progs/items/sword.mdl"));
    assert(aw_hand_block_item(id,model) && !strcmp(id,"steel_shield") && !strcmp(model,"progs/items/shield.mdl"));
    assert(!strcmp(aw_duel_weapon,"steel longsword") && !plays);
    before=aw_character;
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
        aw_hud_hidden=i==30;draw();                          /* the hidden HUD: no line of the fight */
        assert(i!=30 || !drawn[0]);if(arm_busy)arm_busy--;
        if(!i)assert(tries==2 && speed==(visitor?19200:38400) && strstr(drawn,visitor?"Serial speed 19200 baud":"Serial speed 38400 baud") &&
                     strstr(drawn,"Both players need the same speed"));   /* waiting: the speed this end opened with */
        assert(refused(1,"already open"));
        /* the rival's frames: walking to the middle, a swing seen by the one who is hit, the fall by the winner */
        frame=(int)edicts[5].v.frame;assert(frame>=0 && frame<31);
        if(frame>=4 && frame<10)walked++;
        if(frame>=10 && frame<18)swung++;
        if(frame>=25)at_death++;
        if(i>=45 && i<100)assert(frame<4 && !plays);          /* both stand in their menus */
        if(i==90){
            assert(aw_duel_bars(now,most) && now[0]==10 && most[0]==10 && most[2]==50);
            assert(aw_combat_enemy_bar(&fraction,&alpha) && fraction==1 && alpha==1);
        }
        if(i>=40 && i<100){
            if(tx[0])sent++;
            assert(!memcmp(p->v.origin,stopped,sizeof(stopped)));
            assert(cl.viewangles[YAW]==(host?90:270) && cl.viewangles[PITCH]==0);
            assert(strstr(drawn,"Esc menu") && strstr(drawn,"Ctrl+X leave"));
        }
        if(i>=40 && i<110)assert(!strstr(drawn,"Rival swinging") && !strstr(drawn,"Rival guarding"));

        assert(write(output,tx,sizeof(tx))==(int)sizeof(tx));tx[0]=0;
        assert(read(input,rx,sizeof(rx))==(int)sizeof(rx));
        assert(!strstr(drawn,"failed") && !strstr(drawn,"Lost peer") && !strstr(drawn,"refused"));
        /* both on the floor; the rival linked and drawn, but no body for the floor probes to stand on
         * (ARENA-DUEL-GUEST-ON-OWN-BODY-78: the old code ends in "Host movement refused" above) */
        if(i==20)assert(fabs(p->v.origin[2]+p->v.mins[2]+116)<.01f && fabs(edicts[5].v.origin[2]+116)<.01f &&
                        linked[5] && edicts[5].v.modelindex>0 && edicts[5].v.solid==SOLID_NOT);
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
    /* one blow ended it: both hear the swing, the hit and the fall; the winner swung his own arm and sees the rival
     * lie, the loser saw the swing and lies himself; the bars tell the same */
    assert(walked && heard(AW_SND_SWISH) && heard(AW_SND_HEALTH) && heard(AW_SND_FALL));
    assert(aw_duel_bars(now,most) && aw_combat_enemy_bar(&fraction,&alpha));
    if(winner)assert(arm_swings>=1 && at_death && edicts[5].v.frame==30 && now[0]==10 && fraction==0 && p->v.view_ofs[2]!=-8);
    else assert(!arm_swings && swung && !at_death && edicts[5].v.frame<4 && now[0]==0 && fraction==1 && p->v.view_ofs[2]==-8);
    assert(!memcmp(&before,&aw_character,sizeof(before)));                /* nothing of it in the character */
    assert(AW_ArenaKey('T',1) && local_lines==1);
    assert(AW_ArenaKey(K_ESCAPE,1) && leaves==1);AW_ArenaEnd();
    assert(!AW_ArenaKey('t',1));
    assert(!AW_PitGameMove(&cmd,0) && !AW_ArenaActive());
    assert(aw_hand_weapon_item==own_weapon && aw_hand_block_item==own_shield && aw_combat_enemy_bar==own_bar);
    assert(!aw_duel_bars && !aw_duel_weapon);
    assert(aw_hand_weapon_item(&weapon,model) && weapon==1 && !strcmp(model,"own dagger"));
    close(input);close(output);
}
/* A duel whose partner never answers, and one whose port fails when it is opened after the map: each says what is wrong,
 * the first with the speed to check at both ends, and Escape goes back to the game. */
static void alone(void){
    edict_t *p=&edicts[1];int i,round;usercmd_t cmd;
    campaign();p->v.health=50;have_pit=have_floor=1;memset(&cmd,0,sizeof(cmd));baud_cvar->value=19200;
    for(round=0;round<2;round++){
        menu_asked=1;run("aw_pit join");answer(1);assert(enters==round+1 && !menu_returns);
        strcpy(sv.modelname,"maps/vai000.bsp");spawn_scene("vai000");AW_ArenaSpawn(p);
        no_port=round;
        for(i=0;i<700 && !strstr(drawn,"Esc to return");i++){
            realtime+=.05;assert(AW_PitGameMove(&cmd,0));draw();tx[0]=0;
        }
        if(round)assert(i==1 && !opened && strstr(drawn,"Cannot open serial.device unit 0") && !strstr(drawn,"Serial speed"));
        else assert(i>=600 && strstr(drawn,"Lost peer") && strstr(drawn,"Serial speed 19200 baud") &&
                    strstr(drawn,"Both players need the same speed"));
        assert(AW_ArenaKey(K_ESCAPE,1) && leaves==round+1);AW_ArenaEnd();assert(!opened && !AW_ArenaActive());no_port=0;
        sv.name[0]=0;drawn[0]=0;
    }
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
    {
        pid_t pid=fork();assert(pid>=0);
        if(!pid){alone();_exit(0);}
        assert(waitpid(pid,&status,0)==pid && WIFEXITED(status) && WEXITSTATUS(status)==0);
    }
    puts("PASS two local Arena clients, live menus for either player, melee, matching result, closed ports, return");return 0;
}
