/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_vanish.c: dbg vanish [on/off] (DBG-VANISH-72; aw_vanish.h has the rules every reader follows). The god command's
 * vanish word (aw_debug.c godmode_command, aw_godmode vanish), no command or setting of its own.
 *
 * The state is this file's one switch, never the player's edict: the flags and the movetype stay what god, noclip,
 * notarget, photo mode and the debug cameras made them, and each of those ends with exactly its own state whatever
 * vanish does (the readers ask aw_vanish.h for the effective values). While it is on:
 *   no damage: the combat layer's player damage, the world's damage (lava, drowning, falls, traps, scripts' HurtStanding
 *     and HurtColliding) and a script's health change take nothing (aw_combat.c, aw_mwhost.c), as god mode;
 *   free flight through walls, as noclip (sv_phys.c, sv_user.c, view.c), no fatigue or burden (aw_move.c);
 *   no actor notices the player: no fight starts on the player and the ones under way end at once (aw_combat.c), no
 *     crime is seen or reported and a guard's pursuit waits (aw_crime.c), no greeting, idle line or turn to face
 *     (pr_cmds.c, aw_mwhost.c, and the game program's aw_player, written to world for the actors' thinks below), no
 *     dialogue starts, the player's body is no obstacle (world.c, sv_phys.c, aw_hinged_door.c) and is not drawn
 *     (aw_view.c), and Quake's monster target check skips it (pr_cmds.c);
 *   the player's blows, shots and spells harm and alert no one (aw_combat.c, aw_cast.c); locked doors and containers
 *     open with no pick, no crime and no permanent unlock, and traps stay set (aw_hinged_door.c);
 *   the HUD shows VANISH (below), the game cannot be saved (aw_save.c), dbg camera die is refused (aw_view.c).
 * Everything else goes on: the actors load, think, walk, talk to each other and fight each other as with no player
 * near (OpenMW 0.51 mechanicsmanagerimp.cpp awarenessCheck: a fully invisible player is never noticed; actorutil.cpp
 * isTargetMagicallyHidden in aicombat.cpp, aipursue.cpp and the greeting; read, not copied).
 * Not saved: a load (aw_save.c) or New Game and dbg restartgame (aw_reset.h) end it with a line; a map change of any
 * kind keeps it. No sound.
 * v0.0.76 (DBG-VANISH-PHOTO-MODE-72): dbg vanish photo [on/off] (aw_godmode vanish photo; the word order of dbg tp id
 * ... vanish photo), one switch for clean shots: vanish and photo mode (aw_photo.c: the whole screen with nothing over
 * it, its free camera, its own fog setting), and while both are on the idle orbit camera does not start (aw_view.c
 * AW_ViewFrame asks AW_VanishPhotoHeld; a running one ends; dbg vanitycamera on still orbits). Each part is switched by
 * its own code: on is vanish's own on, then photo mode's own on; off is photo mode's own off first (its settings back,
 * the player at its start point), then vanish's own off (its refusal inside solid kept). Either one's own off (dbg
 * vanish off, dbg photomode off), a load or New Game ends the hold; the other stays as its own switch left it. */
#include "quakedef.h"
#include "aw_vanish.h"
#include "aw_reset.h"
#include "aw_debuguse.h"

extern void (*aw_hud_vanish_draw)(int view_bottom,int lift,int guard_w);   /* aw_ui.c */
extern int (*aw_fxrow_vanish_reserve)(void);                                /* aw_fxrow.c */
extern void (*aw_save_load_started)(void);                                  /* aw_save.c */
extern int con_notify_quiet;                                                /* console.c */

static int vanish_on;
static int photo_held;   /* dbg vanish photo turned both on: no idle orbit camera while vanish and photo mode last */
/* the game program's global aw_player (world.qc: the actors' greeting, idle line and turn to face read it): its slot in
 * the globals of the program loaded (looked up again when another one is: its address or its checksum), and the value
 * the game gave it (PutClientInServer), -1 unknown */
static dprograms_t *global_progs;
static int global_crc,global_ofs=-1,kept_player=-1;

struct edict_s *AW_VanishedEdict(void) {
    return vanish_on && sv.active && svs.clients && svs.maxclients>=1?svs.clients[0].edict:NULL;
}
int AW_VanishOn(void) {return vanish_on;}

static int *player_global(void) {
    ddef_t *d;
    if(!progs || !pr_globals)return NULL;
    if(global_progs!=progs || global_crc!=progs->crc){
        global_progs=progs;global_crc=progs->crc;global_ofs=-1;
        d=ED_FindGlobal("aw_player");
        if(d && (d->type&~DEF_SAVEGLOBAL)==ev_entity)global_ofs=d->ofs;
    }
    return global_ofs>=0?(int *)pr_globals+global_ofs:NULL;
}
/* SV_Physics, every server frame before the entities think: the actors' own code sees no player (aw_player is world
 * there, as before the player is put in the world), the value the game gives it kept for the end */
void AW_VanishFrame(void) {
    int *g;
    if(!AW_VanishedEdict() || !(g=player_global()))return;
    if(*g)kept_player=*g;
    *g=0;
}
static void restore_player(void) {
    int *g;
    if(sv.active && (g=player_global()) && !*g && kept_player>0)*g=kept_player;
    kept_player=-1;
}
/* off: the flight stops where it is, as noclip's own end does (host_cmd.c Host_Noclip_f), when vanish was what flew */
static void leave(edict_t *p) {
    if(p && AW_VanishMovetype(p)==MOVETYPE_NOCLIP && (int)p->v.movetype!=MOVETYPE_NOCLIP){
        VectorCopy(vec3_origin,p->v.velocity);
        VectorCopy(p->v.origin,p->v.oldorigin);
    }
    restore_player();
    vanish_on=photo_held=0;
}
static void enter(void) {
    int *g=player_global(),ended;
    vanish_on=1;kept_player=g?*g:-1;
    AW_DebugUse(AW_DEBUG_USE_VANISH);   /* SAVE-ANCESTRY-75: the debug-use mark */
    ended=AW_CombatVanishEnd();
    Con_Printf("vanish ON: no damage, flight through walls, no one sees, hears or attacks you; your blows, shots and "
               "spells harm and alert no one (not saved)");
    if(ended)Con_Printf("; %d fight%s on you ended",ended,ended==1?"":"s");
    Con_Printf("\n");
}
/* vanish's own off; 0 when refused: inside a wall the flight cannot end there, vanish stays (noclip's own rule,
 * Host_Noclip_f) */
static int off(edict_t *p) {
    if(AW_VanishMovetype(p)==MOVETYPE_NOCLIP && (int)p->v.movetype!=MOVETYPE_NOCLIP && SV_TestEntityPosition(p)){
        Con_Printf("Still inside solid: vanish stays on; fly clear first, or dbg unstuck moves you to the nearest clear "
                   "spot.\n");
        return 0;
    }
    leave(p);
    return 1;
}
/* 1 while dbg vanish photo holds the view (aw_view.c: no idle orbit camera); photo mode's own end ends the hold too */
int AW_VanishPhotoHeld(void) {
    if(photo_held && !AW_PhotoModeActive())photo_held=0;
    return photo_held;
}
/* dbg vanish photo WORD (1 on, 0 off, -1 the toggle): vanish's and photo mode's own switches, in that order on and in
 * the other order off */
static void vanish_photo(edict_t *p,int word) {
    int photo;
    if(word<0)word=!AW_VanishPhotoHeld();
    if(word){
        if(AW_VanishPhotoHeld()){Con_Printf("vanish photo ON\n");return;}
        if(!AW_PhotoModeAvailable()){Con_Printf("vanish photo: photo mode needs the local scene; nothing changed.\n");return;}
        if(!vanish_on)enter();
        if(!AW_PhotoModeActive())AW_PhotoModeSet(1);
        photo_held=AW_PhotoModeActive();
        if(photo_held)Con_Printf("vanish photo ON: vanish and photo mode, no idle orbit camera (dbg vanish photo off "
                                 "ends both)\n");
        return;
    }
    photo=AW_PhotoModeActive();
    if(!vanish_on && !photo){Con_Printf("vanish photo OFF\n");return;}
    photo_held=0;
    if(photo)AW_PhotoModeSet(0);       /* its settings back, the player at its start point */
    if(vanish_on && !off(p))return;    /* there inside a wall: vanish stays, said */
    Con_Printf("vanish photo OFF\n");
}
int AW_VanishCommand(void) {
    int word,photo;edict_t *p;
    if(Cmd_Argc()<2 || Q_strcasecmp(Cmd_Argv(1),(char *)"vanish"))return 0;
    photo=Cmd_Argc()>2 && !Q_strcasecmp(Cmd_Argv(2),(char *)"photo");
    word=AW_VanishWord(Cmd_Argc()-2-photo,Cmd_Argc()>2+photo?Cmd_Argv(2+photo):NULL);
    if(word==-2){
        if(photo)Con_Printf("Usage: dbg vanish photo [on/off, true/false or 1/0]; no argument toggles: vanish and photo "
                            "mode together, no idle orbit camera (not saved).\n");
        else Con_Printf("Usage: dbg vanish [on/off, true/false or 1/0]; no argument toggles (not saved).\n");
        return 1;
    }
    if(!sv.active || !svs.clients || svs.maxclients<1 || !(p=svs.clients[0].edict)){
        Con_Printf("Vanish needs a running game.\n");return 1;
    }
    if(photo){vanish_photo(p,word);return 1;}
    if(word<0)word=!vanish_on;
    if(word==vanish_on){Con_Printf("vanish %s\n",word?"ON":"OFF");return 1;}
    if(word){enter();return 1;}
    if(off(p))Con_Printf("vanish OFF\n");
    return 1;
}
void AW_VanishEnd(const char *why) {
    if(!vanish_on)return;
    leave(AW_VanishedEdict());
    Con_Printf("vanish OFF (%s)\n",why?why:"ended");
}
/* DBG-FACETRACK-73: dbg facetrack's ghost (aw_facetrack.c): vanish set ON (1) or OFF (0) for a camera's owner, its line
 * kept off the picture (the console only); off puts it back to what the owner found. The previous state returned. */
int AW_VanishSet(int on) {
    int was=vanish_on;
    if(!sv.active || !svs.clients || svs.maxclients<1 || !svs.clients[0].edict)return was;
    if(on && !vanish_on){con_notify_quiet=1;enter();con_notify_quiet=0;}
    else if(!on && vanish_on)leave(svs.clients[0].edict);
    return was;
}
static void load_started(void) {AW_VanishEnd("a saved game loads");}
static void vanish_reset(int new_game) {
    AW_VanishEnd(new_game?"New Game":"the game restarts");
    kept_player=-1;
}
static unsigned long vanish_digest(void) {
    return AW_ResetHash(AW_ResetHash(AW_RESET_SEED,&vanish_on,sizeof(vanish_on)),&photo_held,sizeof(photo_held));
}

/* The HUD's VANISH mark (aw_ui.c AW_UIHud, so hidden with the HUD: photo mode, dbg killhud, Ctrl+Alt+H, the vanity
 * camera's full view, the dialogue backdrop). With the debug coordinates strip on, the strip's own cheat marks show it
 * beside GOD and NOCLIP (aw_hud.c cheat_text) and this mark is left out. */
static void hud_draw(int view_bottom,int lift,int guard_w) {
    int x,y;
    if(!AW_VanishedEdict() || AW_DebugCoordsEnabled())return;
    if(AW_VanishMarkPlace((int)vid.width,(int)vid.height,view_bottom,lift,guard_w,&x,&y))AW_SmallString(x,y,"VANISH");
}
/* aw_fxrow.c: the effect icons end left of the mark */
static int fx_reserve(void) {
    return AW_VanishMarkReserve(AW_VanishedEdict() && !AW_DebugCoordsEnabled(),
                                aw_combat_guard_marker && aw_combat_guard_marker()?AW_UIWidth("Guard"):0);
}
void AW_VanishInit(void) {
    aw_hud_vanish_draw=hud_draw;
    aw_fxrow_vanish_reserve=fx_reserve;
    aw_save_load_started=load_started;
    AW_ResetRegister("vanish",vanish_reset,vanish_digest);
}
