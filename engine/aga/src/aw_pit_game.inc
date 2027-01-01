/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Included once by aw_arena.c. Opt-in, direct serial Pit trial only.
 * Gallery owns campaign capture/restore. No remote strings enter the game.
 * In every game since 29 December 2026 (MULTIPLAYER-ARENA-DUEL-76, the maintainer: built with the game, enabled only by
 * the player): aw_pit host | aw_pit join from the console of an ordinary local game asks first (the cable warning, Cancel
 * selected) and nothing changes the scene, takes memory or opens serial.device before the player chooses Cable connected. */
#include "aw_pit_wire.h"
#include "aw_pit_serial.h"
#include "aw_exec.h"
#include "aw_remote.h"
#include "aw_tryalloc.h"
#include "aw_msgbox.h"
int ChimRoom_Loaded(char *name,int size,unsigned long *serial);
#include "aw_pit_trace.h"
#include "aw_pit_show.h"
#include "aw_inventory.h"
int AW_HandsCastStart(void);                                 /* aw_hands.c: the hands' attack clip */
extern int (*aw_duel_bars)(float current[3],float maximum[3]);   /* aw_ui.c */
extern const char *aw_duel_weapon;                           /* aw_ui.c */
typedef struct {
    aw_pit_link_t link;
    aw_duel_host_t host;
    aw_duel_input_t local;
    unsigned long room_serial;
    double next,finish;
    long baud;                                               /* the cable's speed, taken once at the player's answer */
    int hosting,opened,ready,blocked_buttons,read_failed;
    const char *error;
    /* ARENA-DUEL-NO-ANIMATIONS-78: what is drawn and heard, and the hooks it holds until pit_stop */
    aw_pit_show_t show;
    int dressed,arms_due,weapon;
    char sword[64],shield[64];
    int (*was_weapon)(int *weapon,char model[64]);
    int (*was_shield)(char id[64],char model[64]);
    int (*was_bar)(float *fraction,float *alpha);
} pit_game_t;
static pit_game_t *trial;
static int pit_pending(void){return trial!=NULL;}
static void pit_dress(void);
static void pit_undress(void);
static void pit_stop(void){
    if(trial){
        pit_undress();
        if(trial->opened)AW_PitSerialClose();
        free(trial);trial=NULL;
    }
}
static void pit_error(const char *reason){
    if(!trial || trial->error)return;
    if(trial->opened){AW_PitSerialClose();trial->opened=0;}
    trial->error=reason;
    Con_Printf("Arena cable trial stopped: %s. Esc to leave.\n",reason);
}
int AW_PitOwnsInput(void){return trial!=NULL;}
static int pit_local(void){
    return sv.active && svs.clients && svs.maxclients==1 && cls.state==ca_connected &&
           cls.netcon && !cls.netcon->driver && !cls.demoplayback && !AW_RecorderActive() &&
           !AW_ExecActive() && !AW_RemoteLogging() && !Cvar_VariableValue("aw_serial_debug");
}
/* Every guard a duel needs, asked before the warning and again at the player's answer: a ready local single-player game,
 * no duel or Arena session, the serial debug link switched off AND shut (aw_remote.c AW_RemoteDebugPortOpen: the debug
 * link closes in its next frame, so the port is handed over only once it is closed). NULL when all hold, else the first
 * that does not, in words for the menu's page (aw_arena_menu.h). */
static const char *pit_refusal(void){
    if(trial)return "A cable duel is already open. Leave it first.";
    if(phase!=PHASE_NONE)return "Leave the Arena you are in first.";
    if(AW_RemoteDebugPortOpen() || Cvar_VariableValue("aw_serial_debug"))
        return "The serial debug link is on and uses the same port. Switch it off first (aw_serial_debug 0).";
    if(AW_RecorderActive() || AW_ExecActive() || AW_RemoteLogging())
        return "A recording, a script or a remote log is running. Stop it first.";
    if(cls.signon!=SIGNONS || !pit_local())return "A cable duel starts only from a local single player game.";
    return NULL;
}
static int pit_ready(void){return !pit_refusal();}
/* aw_arena_baud (aw_arena.c). 9600 is only for debugging and only typed: the host's 57 bytes a step take longer on the
 * line at 9600 than the 50 ms between two steps. An open duel keeps the speed it began with (trial->baud). */
int AW_PitBaud(void){int v=(int)arena_baud.value;return v==19200 || v==9600?v:38400;}
static const char pit_no_port[]=
    "The serial port could not be opened (serial.device, unit 0). The duel needs it. Your game is unchanged.";
/* The cable warning (the maintainer's request, the copy agreed with the reviewer, 29 December 2026). The engine's own
 * question (aw_msgbox.h AW_MsgBoxAsk): its answer goes to pit_answer only, never to a script's GetButtonPressed. */
static const char pit_warning[]=
    "WARNING - Serial cable\n"
    "If you are using a real Amiga, NEVER connect or disconnect the serial cable while either computer is on.\n"
    "If the cable is not connected, quit the game and turn off both computers. Connect the cable, then turn both "
    "computers back on and restart the game.";
static const char *const pit_buttons[2]={"Cancel","Cable connected"};
static int pit_ask_host=-1;                  /* the role asked for while the warning is shown: 1 host, 0 join; -1 none */
static int pit_ask_menu;                     /* asked for on the menu's page: Cancel and a refusal go back to it */
static const void *pit_ask_session;          /* the local session it was asked in (cls.netcon) */
static char pit_ask_map[sizeof(sv.name)];    /* and its map: a change of either withdraws the question */
static int pit_ask_valid(void){
    return pit_ask_host>=0 && pit_ready() && (const void *)cls.netcon==pit_ask_session && !strcmp(sv.name,pit_ask_map);
}
static void pit_begin(int host){
    char path[AW_MAP_PATH_SIZE];
    AW_MapPath(MAP_PIT,path,sizeof(path));
    if(file_size(path)<124 || !choose_fighter(0)){
        Con_Printf("Missing Arena Pit or arena fighter. No fallback for a duel.\n");return;}
    trial=AW_TryCalloc(1,sizeof(*trial));if(!trial){Con_Printf("Arena: no link memory.\n");return;}
    trial->hosting=host;trial->baud=AW_PitBaud();mode=MODE_DUEL;cast_count=1;
    if(!AW_GalleryArenaEnter(MAP_PIT))pit_stop();
}
/* The player's answer: button 1 (Cable connected) only, with every guard checked again; anything else (Cancel, Esc, the
 * question replaced or withdrawn) leaves the game as it was. The port is tried here, before anything of the game changes:
 * a machine that cannot open it is told so and keeps its game. It is shut again at once (the Pit's map loads first) and
 * opened for the duel in AW_PitGameMove, at the same speed. */
static void pit_answer(int button){
    int host=pit_ask_host,still=pit_ask_valid();
    int menu=pit_ask_menu;
    pit_ask_host=-1;pit_ask_menu=0;pit_ask_session=NULL;pit_ask_map[0]=0;
    if(host<0)return;
    if(button!=1){Con_Printf("Arena cable duel cancelled.\n");if(menu && still)AW_MenuArenaReturn(NULL);return;}
    if(!still){Con_Printf("Arena cable duel cancelled: the game changed while the warning was shown.\n");return;}
    if(!AW_PitSerialOpen(AW_PitBaud())){
        Con_Printf("%s\n",pit_no_port);if(menu)AW_MenuArenaReturn(pit_no_port);
        return;
    }
    AW_PitSerialClose();
    pit_begin(host);
    if(menu && !trial)AW_MenuArenaReturn("The duel could not start. The console says why.");
}
void AW_PitDisconnect(void){
    /* the game ends (a map command, New Game, a restart, disconnect, an error): the Duel page's picture goes first */
    AW_MenuArenaLeave(0);
    /* The initial gallery transition also disconnects before the first spawn. */
    pit_ask_menu=0;
    if(pit_ask_host>=0)AW_MsgBoxAskClose();
    if(trial && trial->opened)pit_error("Local session ended");
}
static void pit_command(void){
    int host,menu=AW_MenuArenaAsked();
    if(cmd_source!=src_command)return;
    if(Cmd_Argc()!=2 || (strcmp(Cmd_Argv(1),"host") && strcmp(Cmd_Argv(1),"join"))){
        Con_Printf("aw_pit host | aw_pit join   (Esc to leave)\n");return;}
    if(!pit_ready()){
        Con_Printf("Arena needs a ready local game with serial debug, remote and recorder off.\n");
        if(menu)AW_MenuArenaReturn(pit_refusal());
        return;}
    host=!strcmp(Cmd_Argv(1),"host");
    /* a question already shown is answered Cancel first (inside AW_MsgBoxAsk), then this one keeps the new role */
    pit_ask_menu=0;
    AW_MsgBoxAsk(pit_warning,pit_buttons,2,pit_answer,pit_ask_valid);
    pit_ask_menu=menu;pit_ask_host=host;pit_ask_session=cls.netcon;snprintf(pit_ask_map,sizeof(pit_ask_map),"%s",sv.name);
}
/* One-time check of the local files. Also bind the resolved room and its variant.
 * Does not prove a byte match of all external CHIM stores. Use identical images. */
static unsigned long pit_content(const char *room){
    char *paths[4]={sv.modelname,"arena/fighters.txt","arena/player.txt","combat/settings.txt"};
    unsigned long h=2166136261UL;int i,n,k,j;byte data[512];FILE *f;
    while(*room)h=((h^(byte)*room++)*16777619UL)&0xffffffffUL;
    for(i=0;i<4;i++){
        f=NULL;n=COM_FOpenFile(paths[i],&f);
        if(n<1 || !f){if(f)fclose(f);return 0;}
        h=((h^(unsigned long)n)*16777619UL)&0xffffffffUL;
        while(n){
            k=n>512?512:n;
            if(fread(data,1,(size_t)k,f)!=(size_t)k){fclose(f);return 0;}
            for(j=0;j<k;j++)h=((h^data[j])*16777619UL)&0xffffffffUL;
            n-=k;
        }
        fclose(f);
    }
    return h;
}
static void pit_spawn(edict_t *p,int placed){
    char room[64];unsigned long id,nonce;
    aw_fighter_t sheets[2];float spawn[2][3];unsigned short yaw[2]={16384,49152};
    float speed[2]={120,120};int i;
    set_phase(PHASE_FIGHT);
    if(!placed || strcmp(sv.name,MAP_PIT) || !ChimRoom_Loaded(room,sizeof(room),&trial->room_serial) ||
       !*room || !opponent || opponent->free){pit_error("Pit room or spawns unavailable");return;}
    /* The rival's body is only drawn in a duel: the host's own step keeps the two fighters apart (aw_pit_trace.c contact).
     * AW_ArenaSpawn linked it solid at the guest's spot, so the guest's floor was found on top of its own body, one body
     * height up, and the first step began inside it: "Host movement refused" (ARENA-DUEL-GUEST-ON-OWN-BODY-78). Not solid
     * before the spots are measured, and still so when pit_place moves it; the model stays linked for drawing. */
    opponent->v.solid=SOLID_NOT;SV_LinkEdict(opponent,false);
    if(!AW_PitSpawns(p,spawn,yaw) || !AW_CombatLoadout("sword_shield",&sheets[0],NULL) || !(id=pit_content(room))){
        pit_error("Missing Pit rules, scene or sword_shield");return;}
    sheets[1]=sheets[0];player_preset=sheets[0];aw_combat_player_preset=&player_preset;
    for(i=0;i<2;i++){
        edict_t *e=i?opponent:p;
        e->v.movetype=MOVETYPE_NONE;VectorCopy(vec3_origin,e->v.velocity);
    }
    p->v.angles[YAW]=p->v.v_angle[YAW]=cl.viewangles[YAW]=trial->hosting?90:270;
    p->v.fixangle=1;
    nonce=(((unsigned long)(Sys_FloatTime()*1000.0))^trial->room_serial^id)&0xffffffffUL;
    if(!nonce)nonce=1;
    if(!AW_PitStart(&trial->link,trial->hosting,sv.name,nonce,id,realtime) ||
       (trial->hosting && !AW_DuelHostStart(&trial->host,sv.name,&aw_combat_settings,sheets,
                     spawn,yaw,speed,nonce,AW_PitTrace,p))){
        pit_error("Pit collision or character check failed");return;}
    trial->local.yaw=yaw[trial->hosting?0:1];
    pit_dress();
    trial->ready=1;
}
static const aw_duel_state_t *pit_state(void){
    return trial->hosting?&trial->host.state:&trial->link.view;
}
/* ---- what a player sees and hears (ARENA-DUEL-NO-ANIMATIONS-78) ----
 * All of it is read from the duel's state (aw_pit_show.c); nothing here changes a duel, and nothing of the campaign is
 * written: the loadout's sword and shield are shown through the arms' own hooks and the bars through theirs, and the
 * game's hooks come back when the duel ends. */
static const char pit_sword[]="steel longsword",pit_shield[]="steel_shield";   /* config/arena_player.json sword_shield */
static int pit_weapon_item(int *weapon,char model[64]){
    if(!trial || !trial->sword[0])return 0;
    *weapon=trial->weapon;strcpy(model,trial->sword);return 1;
}
static int pit_shield_item(char id[64],char model[64]){
    if(!trial || !trial->shield[0])return 0;
    strcpy(id,pit_shield);strcpy(model,trial->shield);return 1;
}
static float pit_health(int i){float h=pit_state()->player[i].health;return h>0?h:0;}
static int pit_bars(float current[3],float maximum[3]){
    int me;
    if(!trial || !trial->dressed || !pit_state()->phase)return 0;
    me=trial->hosting?0:1;
    current[0]=pit_health(me);maximum[0]=player_preset.health_max;
    current[1]=maximum[1]=player_preset.magicka;
    current[2]=pit_state()->player[me].fatigue;if(!(current[2]>0))current[2]=0;
    maximum[2]=player_preset.fatigue_max;
    return 1;
}
static int pit_rival_bar(float *fraction,float *alpha){
    if(!trial || !trial->dressed || !pit_state()->phase || !(player_preset.health_max>0))return 0;
    *fraction=pit_health(trial->hosting?1:0)/player_preset.health_max;*alpha=1;return 1;
}
static void pit_dress(void){
    aw_inventory_item_t item;model_t *m=sv.models[(int)opponent->v.modelindex];
    if(!AW_PitShowStart(&trial->show,foe.layout,m?m->numframes:0))
        Con_Printf("Arena: the rival's model has no fight frames; it stands still.\n");
    if(AW_InventoryRead(pit_sword,&item) && item.weapon>0){
        trial->weapon=item.weapon;Q_strcpy_bounded(trial->sword,item.model,sizeof(trial->sword));}
    if(AW_InventoryRead(pit_shield,&item))Q_strcpy_bounded(trial->shield,item.model,sizeof(trial->shield));
    if(!trial->dressed){          /* the map started again inside one duel: these are the duel's own by then */
        trial->was_weapon=aw_hand_weapon_item;trial->was_shield=aw_hand_block_item;trial->was_bar=aw_combat_enemy_bar;}
    aw_hand_weapon_item=pit_weapon_item;aw_hand_block_item=pit_shield_item;aw_combat_enemy_bar=pit_rival_bar;
    aw_duel_bars=pit_bars;aw_duel_weapon=pit_sword;trial->dressed=1;
}
static void pit_undress(void){
    if(!trial->dressed)return;
    aw_hand_weapon_item=trial->was_weapon;aw_hand_block_item=trial->was_shield;aw_combat_enemy_bar=trial->was_bar;
    aw_duel_bars=NULL;aw_duel_weapon=NULL;trial->dressed=0;
}
/* One frame. The state cannot tell a block from a miss, so neither is given a sound of its own: only the swing. */
static void pit_show(edict_t *p){
    const aw_duel_state_t *s=pit_state();int me=trial->hosting?0:1,event[2],i,k,n,sound[4];eval_t *v;
    aw_swing_t hit;
    AW_PitShowStep(&trial->show,s,realtime,event);
    opponent->v.frame=(float)AW_PitShowFrame(&trial->show,1-me,realtime);
    for(i=0;i<2;i++){
        if(event[i]&AW_PIT_SWUNG)AW_CombatSoundPlay(AW_SND_SWISH);
        if(event[i]&AW_PIT_HURT){
            memset(&hit,0,sizeof(hit));hit.outcome=AW_HIT_HEALTH;
            n=AW_CombatSwingSounds(&hit,&player_preset,0,s->tick*37UL+(unsigned long)i,sound);
            for(k=1;k<n;k++)AW_CombatSoundPlay(sound[k]);          /* the first is the swing, played above */
        }
        if(event[i]&(AW_PIT_FELL|AW_PIT_DIED))AW_CombatSoundPlay(AW_SND_FALL);
    }
    /* the player's own arm, kept due while the last swing's clip still runs */
    if(event[me]&AW_PIT_DRAWS)trial->arms_due=1;
    if(trial->arms_due){
        k=trial->show.actor[me].act;
        if((k!=AW_PIT_WINDS && k!=AW_PIT_BLOW) || AW_HandsCastStart())trial->arms_due=0;
    }
    if(event[me]&AW_PIT_DIED){                                     /* the loser's own view: on the ground, hands down */
        p->v.view_ofs[2]=-8;
        if((v=GetEdictFieldValue(p,"aw_hand_goal"))!=NULL)v->_float=0;
    }
}
int AW_PitPlaying(void){
    return trial && trial->ready && trial->opened && !trial->error &&
           trial->link.status==AW_PIT_PLAY && pit_state()->phase==AW_DUEL_PLAY;
}
static int pit_controls(void){
    return key_dest==key_game && !AW_WorldUIActive() && !AW_ModalWorldFrozen() && !AW_MsgBoxActive();
}
static int pit_taunt_ready(void){
    return AW_PitPlaying() && pit_controls() && realtime-trial->link.last<0.16;
}
static void pit_taunt_send(const unsigned short voice[2]){
    (void)AW_PitTaunt(&trial->link,voice,realtime);
}
static void pit_place(edict_t *p){
    const aw_duel_state_t *s=pit_state();int me=trial->hosting?0:1,i;
    if(!s->phase)return;
    for(i=0;i<2;i++){
        edict_t *e=i==me?p:opponent;
        const aw_duel_player_t *f=s->player+i;
        VectorCopy(f->pos,e->v.origin);e->v.origin[2]-=e->v.mins[2];
        VectorCopy(vec3_origin,e->v.velocity);e->v.movetype=MOVETYPE_NONE;
        if(i!=me)e->v.angles[YAW]=f->yaw*(360.0f/65536)-90;
        SV_LinkEdict(e,false);
    }
}
static signed char pit_axis(float value,float full){
    if(value>=full)return 127;
    if(value<=-full)return -127;
    return (signed char)(127*value/full);
}
int AW_PitGameMove(usercmd_t *cmd,int attack){
    unsigned long loaded_id;int n,k,controls,buttons;float pitch;
    edict_t *p;aw_pit_link_t *link;
    unsigned char in[384],out[AW_PIT_FRAME];aw_duel_input_t input[2];
    if(!trial)return 0;
    if(!trial->ready)return 1;
    if(trial->error)return 1;
    if(!pit_local() || strcmp(sv.name,MAP_PIT) || !ChimRoom_Loaded(NULL,0,&loaded_id) || loaded_id!=trial->room_serial ||
       !(p=svs.clients[0].edict) || p->free || !opponent || opponent->free){
        pit_error("Local mode or room changed");return 1;}
    link=&trial->link;
    if(link->status==AW_PIT_RESULT){
        if(!trial->finish)trial->finish=realtime+2.0;
        if(realtime>=trial->finish || link->confirmed){
            if(trial->opened){AW_PitSerialClose();trial->opened=0;}
            pit_show(p);                   /* the loser goes on falling after the cable's last word */
            return 1;
        }
    }
    if(!trial->opened){
        if(!AW_PitSerialOpen(trial->baud)){pit_error("Cannot open serial.device unit 0");return 1;}
        trial->opened=1;link->last=trial->next=realtime;
    }
    n=AW_PitSerialRead(in,sizeof(in));
    if(n<0){trial->read_failed=1;pit_error("Cable read failed");return 1;}
    AW_PitFeed(link,in,n,realtime);
    if(link->status==AW_PIT_LOST){pit_error("Lost peer");return 1;}
    if(link->status==AW_PIT_MISMATCH){pit_error("Different Pit or rules");return 1;}
    /* CL_SendMove still runs while a local window holds the solo world.
     * Only suppress local controls. Keep polling, stepping and sending on
     * realtime. Clear pending taps even between ticks and on a busy write.
     * A menu click held through close must be released before it can attack. */
    controls=link->status==AW_PIT_PLAY && pit_controls();
    buttons=(attack?AW_DUEL_ATTACK:0)|(AW_CombatGuarding()?AW_DUEL_BLOCK:0);
    if(controls){
        trial->blocked_buttons&=buttons;
        trial->local.held|=buttons & ~trial->blocked_buttons;
    }else{
        trial->blocked_buttons=buttons;
        trial->local.held=0;trial->local.forward=trial->local.side=0;
        cl.viewangles[YAW]=trial->local.yaw*(360.0f/65536);
        cl.viewangles[PITCH]=trial->local.pitch*(360.0f/65536);
    }
    if(realtime>=trial->next){
        double period=1.0/AW_DUEL_HZ;
        trial->next+=period;
        if(trial->next<=realtime)trial->next=realtime+period;
        if(controls){
            trial->local.forward=pit_axis(cmd->forwardmove,200);
            trial->local.side=pit_axis(cmd->sidemove,350);
            trial->local.yaw=(unsigned short)(anglemod(cl.viewangles[YAW])*(65536.0f/360));
            pitch=cl.viewangles[PITCH];if(pitch>90)pitch=90;if(pitch< -90)pitch=-90;
            trial->local.pitch=(short)(pitch*(65536.0f/360));
        }
        /* Pause both players when the peer falls behind. Never release a
         * charged swing on the peer's behalf or advance a backlog of ticks. */
        if(trial->hosting && link->status==AW_PIT_PLAY && link->have_input && realtime-link->last<0.16){
            input[0]=trial->local;(void)AW_PitTakeInput(link,&input[1]);
            if(!AW_DuelHostStep(&trial->host,input)){pit_error("Host movement refused");return 1;}
        }else if(trial->hosting)link->remote_press=0;   /* a press older than the pause is not applied late */
        n=AW_PitSend(link,&trial->local,&trial->host.state,out);
        if(n<0){pit_error("Invalid Pit state");return 1;}
        k=n?AW_PitSerialWrite(out,n):0;
        if(k<0){pit_error("Cable write failed");return 1;}
        if(k || trial->hosting)trial->local.held=0;
    }
    if(link->status==AW_PIT_PLAY || link->status==AW_PIT_RESULT){pit_place(p);pit_show(p);}
    {unsigned short voice[2];
     if(AW_PitTakeTaunt(link,voice) && pit_taunt_ready())
         (void)AW_GlutPitPlay(opponent,voice);}

    return 1;
}
static void pit_speed_lines(int y){
    char text[48];
    snprintf(text,sizeof(text),"Serial speed %ld baud",trial->baud);
    centred(y,text);centred(y+AW_ConsoleCharHeight()+2,"Both players need the same speed");
}
static void pit_draw(void){
    const aw_duel_state_t *s=pit_state();char text[80];int me=trial->hosting?0:1;
    if(trial->error){
        centred(40,trial->error);centred(57,"Esc to return");
        /* the likeliest cause of a silent or a broken line is two different speeds: this end's, and what to check */
        if(trial->link.status==AW_PIT_LOST || trial->read_failed)pit_speed_lines(74);
        return;
    }
    if(trial->link.status==AW_PIT_WAIT || !s->phase){
        centred(40,me?"Joining Pit host":"Waiting for challenger");centred(57,"Esc to leave");pit_speed_lines(74);return;}
    if(aw_hud_hidden && s->phase==AW_DUEL_PLAY)return;   /* the hidden HUD: the result stays, the fight's lines go */
    snprintf(text,sizeof(text),"You %ld HP  Rival %ld HP",
             (long)s->player[me].health,(long)s->player[1-me].health);
    text_at(4,4,text);
    text_at(4,4+AW_ConsoleCharHeight(),s->phase==AW_DUEL_PLAY?"T taunt  Esc menu  Ctrl+X leave":"Esc to leave");
    if(s->phase!=AW_DUEL_PLAY){
        centred(40,s->phase==AW_DUEL_DRAW?"Draw":s->phase==AW_DUEL_P0+me?"You won":"You lost");
        if(trial->hosting && !trial->link.confirmed)centred(57,trial->opened?"Awaiting peer receipt":"Peer receipt absent");
    }else if(realtime-trial->link.last>=0.16)centred(40,"Waiting for cable");
    else if(s->player[1-me].attacking)centred(40,"Rival swinging");
    else if(s->player[1-me].blocking)centred(40,"Rival guarding");
}
