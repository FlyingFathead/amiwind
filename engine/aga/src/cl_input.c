/*
Copyright (C) 1996-1997 Id Software, Inc.

This program is free software; you can redistribute it and/or
modify it under the terms of the GNU General Public License
as published by the Free Software Foundation; either version 2
of the License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.

See the GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program; if not, write to the Free Software
Foundation, Inc., 59 Temple Place - Suite 330, Boston, MA  02111-1307, USA.

*/
// cl.input.c  -- builds an intended movement command to send to the server

// Quake is a trademark of Id Software, Inc., (c) 1996 Id Software, Inc. All
// rights reserved.

#include "quakedef.h"
#include "aw_story.h"
#include "aw_look.h"   /* the player's look range (PLAYER-LOOK-RANGE-ORIGINAL-76) */

/*
===============================================================================

KEY BUTTONS

Continuous button event tracking is complicated by the fact that two different
input sources (say, mouse button 1 and the control key) can both press the
same button, but the button should only be released when both of the
pressing key have been released.

When a key event issues a button command (+forward, +attack, etc), it appends
its key number as a parameter to the command so it can be matched up with
the release.

state bit 0 is the current state of the key
state bit 1 is edge triggered on the up to down transition
state bit 2 is edge triggered on the down to up transition

===============================================================================
*/


kbutton_t	in_mlook, in_klook;
kbutton_t	in_left, in_right, in_forward, in_back;
kbutton_t	in_lookup, in_lookdown, in_moveleft, in_moveright;
kbutton_t	in_strafe, in_speed, in_fastflight, in_sneak, in_use, in_jump, in_attack;
kbutton_t	in_up, in_down;
int (*aw_companion_buttons)(int bits);	/* aw_companion.c */
int (*aw_combat_buttons)(int bits);	/* aw_combat.c: no swing while guarding */
int (*aw_inspect_buttons)(int bits);  /* explicit HUD inspection consumes attack */

int			in_impulse;


void KeyDown (kbutton_t *b)
{
	int		k;
	char	*c;

	c = Cmd_Argv(1);
	if (c[0])
		k = atoi(c);
	else
		k = -1;		// typed manually at the console for continuous down

	if (k == b->down[0] || k == b->down[1])
		return;		// repeating key

	if (!b->down[0])
		b->down[0] = k;
	else if (!b->down[1])
		b->down[1] = k;
	else
	{
		Con_Printf ("Three keys down for a button!\n");
		return;
	}

	if (b->state & 1)
		return;		// still down
	b->state |= 1 + 2;	// down + impulse down
}

void KeyUp (kbutton_t *b)
{
	int		k;
	char	*c;

	c = Cmd_Argv(1);
	if (c[0])
		k = atoi(c);
	else
	{ // typed manually at the console, assume for unsticking, so clear all
		b->down[0] = b->down[1] = 0;
		b->state = 4;	// impulse up
		return;
	}

	if (b->down[0] == k)
		b->down[0] = 0;
	else if (b->down[1] == k)
		b->down[1] = 0;
	else
		return;		// key up without coresponding down (menu pass through)
	if (b->down[0] || b->down[1])
		return;		// some other key is still holding it down

	if (!(b->state & 1))
		return;		// still up (this should not happen)
	b->state &= ~1;		// now up
	b->state |= 4; 		// impulse up
}

void IN_KLookDown (void) {KeyDown(&in_klook);}
void IN_KLookUp (void) {KeyUp(&in_klook);}
void IN_MLookDown (void) {KeyDown(&in_mlook);}
void IN_MLookUp (void) {
KeyUp(&in_mlook);
if ( !(in_mlook.state&1) &&  lookspring.value)
	V_StartPitchDrift();
}
void IN_UpDown(void) {KeyDown(&in_up);}
void IN_UpUp(void) {KeyUp(&in_up);}
/* DBG-INTERACT-FIND-LADDER-75, the send check (aw_interact.c use_gate): set only between dbg interact's face putting
 * the use key's command in the buffer and that command running, a frame later; NULL otherwise, and in fixtures */
int (*aw_use_gate)(void);
/* One paired button: never append an impulse to a +command binding. Quake
 * replays the minus form on key release, including releases in the console. */
void IN_AWUseDown(void) {
    /* DBG-INTERACT-FIND-LADDER-75: first, before any lock: the run reads the scene, the keys and the focus again at the
     * instant its key's command runs, and a refusal drops the key (a person stepped in front, a load, the Debug Gym
     * visit ended); a player's own key meets it only in that one frame, and only the run's reading is refused */
    if (aw_use_gate && !aw_use_gate()) return;
#ifdef AW_PIT_LINK
    /* MULTIPLAYER-ARENA-DUEL-76: in a cable duel the use key is the duel's */
    {
        extern int AW_PitOwnsInput(void);
        if (AW_PitOwnsInput()) return;
    }
#endif
    if (key_dest != key_game) return;
    if (AW_IntroUse()) return;
    /* MAGIC-PARALYZE-DOES-NOT-HOLD-72: knocked down or out, or paralysed: no activation (OpenMW 0.53 player.cpp 195:
     * isParalyzed, getKnockedDown, isDead), by the lock the impulses meet (aw_intro.c AW_IntroImpulse) */
    if (AW_IntroImpulse(201) != 201) return;
    /* a script's DisablePlayerControls: no activation (OpenMW ActionManager::activate) */
    if (!AW_ControlAllowed(AW_CONTROL_PLAYER)) return;
    if (AW_OpeningUse()) return;
    /* OPENING-REGRESSION-64, census type amiwind: during the census office's registration (before the papers' stage)
     * the use key reaches people only; every other route (a placed item, a container, a book, a dropped item and the
     * game code's own use, impulse 201) is refused here in one place */
    if (aw_census_take_refused && aw_census_take_refused() && !AW_SceneNpcAimed()) {
        AW_UISubtitle("","Finish your registration with the clerk first.",3);return;
    }
    if (!(in_up.state & 1) && AW_SceneUse()) return;
    if (!(in_up.state & 1)) in_impulse = 201;
    KeyDown(&in_up);
}
void IN_AWUseUp(void) {KeyUp(&in_up);}
/* Clear held movement/attack at menu boundaries; keep mouse-look enabled. */
void IN_AWClearButtons(void) {
    kbutton_t *buttons[]={&in_left,&in_right,&in_forward,&in_back,&in_lookup,
      &in_lookdown,&in_moveleft,&in_moveright,&in_strafe,&in_speed,&in_use,
      &in_jump,&in_attack,&in_up,&in_down,&in_klook,&in_fastflight,&in_sneak};
    int i;for(i=0;i<sizeof(buttons)/sizeof(buttons[0]);i++)memset(buttons[i],0,sizeof(kbutton_t));
    in_impulse=0;IN_AWMouseReset();
}

void IN_DownDown(void) {KeyDown(&in_down);}
void IN_DownUp(void) {KeyUp(&in_down);}
void IN_LeftDown(void) {KeyDown(&in_left);}
void IN_LeftUp(void) {KeyUp(&in_left);}
void IN_RightDown(void) {KeyDown(&in_right);}
void IN_RightUp(void) {KeyUp(&in_right);}
void IN_ForwardDown(void) {KeyDown(&in_forward);}
void IN_ForwardUp(void) {KeyUp(&in_forward);}
void IN_BackDown(void) {KeyDown(&in_back);}
void IN_BackUp(void) {KeyUp(&in_back);}
void IN_LookupDown(void) {KeyDown(&in_lookup);}
void IN_LookupUp(void) {KeyUp(&in_lookup);}
void IN_LookdownDown(void) {KeyDown(&in_lookdown);}
void IN_LookdownUp(void) {KeyUp(&in_lookdown);}
void IN_MoveleftDown(void) {KeyDown(&in_moveleft);}
void IN_MoveleftUp(void) {KeyUp(&in_moveleft);}
void IN_MoverightDown(void) {KeyDown(&in_moveright);}
void IN_MoverightUp(void) {KeyUp(&in_moveright);}

void IN_SpeedDown(void) {KeyDown(&in_speed);}
void IN_SpeedUp(void) {KeyUp(&in_speed);}
/* SNEAK-58: +aw_sneak, the sneak key (the original's default Left Ctrl); in debug noclip it is the fast-flight key,
 * so both buttons follow it. PLAYER-SNEAK-NOT-HELD-69: a fresh press (the button was up), in play with the player's
 * controls allowed (OpenMW 0.53 playercontrols.lua: the toggle only while movement is allowed), toggles the sneak
 * (aw_move.c AW_MoveSneakPress; aw_sneak_toggle 0 = held, as before). */
void AW_MoveSneakPress(void);
void IN_SneakDown(void) {
    int was=in_sneak.state&1;
    KeyDown(&in_sneak);KeyDown(&in_fastflight);
    if(!was && (in_sneak.state&1) && key_dest==key_game && AW_ControlAllowed(AW_CONTROL_PLAYER))AW_MoveSneakPress();
}
void IN_SneakUp(void) {KeyUp(&in_sneak);KeyUp(&in_fastflight);}
void IN_StrafeDown(void) {KeyDown(&in_strafe);}
void IN_StrafeUp(void) {KeyUp(&in_strafe);}

void IN_AttackDown(void) {KeyDown(&in_attack);}
void IN_AttackUp(void) {KeyUp(&in_attack);}

void IN_UseDown (void) {KeyDown(&in_use);}
void IN_UseUp (void) {KeyUp(&in_use);}
void IN_JumpDown (void) {KeyDown(&in_jump);}
void IN_JumpUp (void) {KeyUp(&in_jump);}

void IN_Impulse (void) {in_impulse=Q_atoi(Cmd_Argv(1));}

/*
===============
CL_KeyState

Returns 0.25 if a key was pressed and released during the frame,
0.5 if it was pressed and held
0 if held then released, and
1.0 if held for the entire time
===============
*/
float CL_KeyState (kbutton_t *key)
{
	float		val;
	qboolean	impulsedown, impulseup, down;

	impulsedown = key->state & 2;
	impulseup = key->state & 4;
	down = key->state & 1;
	val = 0;

	if (impulsedown && !impulseup)
	{
		if (down)
			val = 0.5;	// pressed and held this frame
		else
			val = 0;	//	I_Error ();
	}
	if (impulseup && !impulsedown)
	{
		if (down)
			val = 0;	//	I_Error ();
		else
			val = 0;	// released this frame
	}
	if (!impulsedown && !impulseup)
	{
		if (down)
			val = 1.0;	// held the entire frame
		else
			val = 0;	// up the entire frame
	}
	if (impulsedown && impulseup)
	{
		if (down)
			val = 0.75;	// released and re-pressed this frame
		else
			val = 0.25;	// pressed and released this frame
	}

	key->state &= 1;		// clear impulses

	return val;
}




//==========================================================================

cvar_t	cl_upspeed = {"cl_upspeed","200"};
cvar_t	cl_forwardspeed = {"cl_forwardspeed","200", true};
cvar_t	cl_backspeed = {"cl_backspeed","200", true};
cvar_t	cl_sidespeed = {"cl_sidespeed","350"};

cvar_t	cl_movespeedkey = {"cl_movespeedkey","2.0"};

cvar_t	cl_yawspeed = {"cl_yawspeed","140"};
cvar_t	cl_pitchspeed = {"cl_pitchspeed","150"};

cvar_t	cl_anglespeedkey = {"cl_anglespeedkey","1.5"};


/*
================
CL_AdjustAngles

Moves the local angle positions
================
*/
void CL_AdjustAngles (void)
{
	float	speed;
	float	up, down;

	if (in_speed.state & 1)
		speed = host_frametime * cl_anglespeedkey.value;
	else
		speed = host_frametime;

	if (!(in_strafe.state & 1))
	{
		cl.viewangles[YAW] -= speed*cl_yawspeed.value*CL_KeyState (&in_right);
		cl.viewangles[YAW] += speed*cl_yawspeed.value*CL_KeyState (&in_left);
		cl.viewangles[YAW] = anglemod(cl.viewangles[YAW]);
	}
	if (in_klook.state & 1)
	{
		V_StopPitchDrift ();
		cl.viewangles[PITCH] -= speed*cl_pitchspeed.value * CL_KeyState (&in_forward);
		cl.viewangles[PITCH] += speed*cl_pitchspeed.value * CL_KeyState (&in_back);
	}

	up = CL_KeyState (&in_lookup);
	down = CL_KeyState(&in_lookdown);

	cl.viewangles[PITCH] -= speed*cl_pitchspeed.value * up;
	cl.viewangles[PITCH] += speed*cl_pitchspeed.value * down;

	if (up || down)
		V_StopPitchDrift ();

	/* PLAYER-LOOK-RANGE-ORIGINAL-76: the original's range, almost straight up and down (aw_look.h; Quake's was 80
	 * down and 70 up) */
	cl.viewangles[PITCH] = AW_LOOK_CLAMP(cl.viewangles[PITCH]);

	if (cl.viewangles[ROLL] > 50)
		cl.viewangles[ROLL] = 50;
	if (cl.viewangles[ROLL] < -50)
		cl.viewangles[ROLL] = -50;

}

/*
================
CL_BaseMove

Send the intended movement message to the server
================
*/
void CL_BaseMove (usercmd_t *cmd)
{
	if (cls.signon != SIGNONS)
		return;

	CL_AdjustAngles ();

	Q_memset (cmd, 0, sizeof(*cmd));

	if (in_strafe.state & 1)
	{
		cmd->sidemove += cl_sidespeed.value * CL_KeyState (&in_right);
		cmd->sidemove -= cl_sidespeed.value * CL_KeyState (&in_left);
	}

	cmd->sidemove += cl_sidespeed.value * CL_KeyState (&in_moveright);
	cmd->sidemove -= cl_sidespeed.value * CL_KeyState (&in_moveleft);

	cmd->upmove += cl_upspeed.value * CL_KeyState (&in_up);
	cmd->upmove -= cl_upspeed.value * CL_KeyState (&in_down);

	if (! (in_klook.state & 1) )
	{
		cmd->forwardmove += cl_forwardspeed.value * CL_KeyState (&in_forward);
		cmd->forwardmove -= cl_backspeed.value * CL_KeyState (&in_back);
	}

//
// adjust for speed key
//
	if (in_speed.state & 1)
	{
		cmd->forwardmove *= cl_movespeedkey.value;
		cmd->sidemove *= cl_movespeedkey.value;
		cmd->upmove *= cl_movespeedkey.value;
	}

#ifdef QUAKE2
	cmd->lightlevel = cl.light_level;
#endif
}



/*
==============
CL_SendMove
==============
*/
void (*aw_walkto_move)(usercmd_t *);	/* the aw_walkto test aid (aw_debug.c) */
/* DBG-STUCK-TEST-75: dbg stucktest (aw_stucktest.c). TAKE, while its test runs: the frame is the test's, its keys the
 * player's own, so the move hook above (the walk, aw_aim follow, dbg view walk, dbg watchpace's pace) waits, its
 * clocks held, and nothing else presses a key under it; NULL while no test runs (here, not in aw_debug.c walkto_move,
 * whose first test stays aw_aim follow's one flag test). SENT: the move as sent, after the game's locks: whether held
 * keys reached the move (its auto watch, its test's keys); NULL while it is off and no test runs. NULL in fixtures */
int (*aw_stucktest_take)(usercmd_t *);
void (*aw_stucktest_sent)(const usercmd_t *);
#ifdef AW_PIT_LINK
extern int AW_PitGameMove(usercmd_t *cmd,int attack);
#endif
void CL_SendMove (usercmd_t *cmd)
{
#ifdef AW_PIT_LINK
    int pit_owns=0;
#endif
	int		i;
	int		bits;
	sizebuf_t	buf;
	byte	data[128];

	memset (&buf, 0, sizeof(buf));
	buf.maxsize = 128;
	buf.cursize = 0;
	buf.data = data;
	buf.allowoverflow = true;	/* every message buffer says it; an overflowed one is not sent (NET-VIVEC-ENTITY-PACKET-OVERFLOW-66) */

	/* dbg stucktest's test, while it runs, has the frame (aw_stucktest.c); else the move hook */
	if (!(aw_stucktest_take && aw_stucktest_take(cmd)) && aw_walkto_move)
		aw_walkto_move(cmd);	/* aw_walkto test aid (aw_debug.c); NULL in fixtures */
	AW_IntroMove(cmd);
	if (aw_stucktest_sent)
		aw_stucktest_sent(cmd);	/* dbg stucktest: the move as sent (aw_stucktest.c) */
#ifdef AW_PIT_LINK
    pit_owns=AW_PitGameMove(cmd,in_attack.state & 3);
    if(pit_owns){cmd->forwardmove=cmd->sidemove=cmd->upmove=0;in_impulse=0;}
#endif
	cl.cmd = *cmd;

//
// send the movement message
//
    MSG_WriteByte (&buf, clc_move);

	MSG_WriteFloat (&buf, cl.mtime[0]);	// so server can get ping times

	for (i=0 ; i<3 ; i++)
		MSG_WriteAngle (&buf, cl.viewangles[i]);

    MSG_WriteShort (&buf, cmd->forwardmove);
    MSG_WriteShort (&buf, cmd->sidemove);
    MSG_WriteShort (&buf, cmd->upmove);

//
// send button bits
//
	bits = 0;

	if ( in_attack.state & 3 )
		bits |= 1;
	in_attack.state &= ~2;

	if (in_jump.state & 3)
		bits |= 2;
	in_jump.state &= ~2;

#ifdef AW_PIT_LINK
    if(pit_owns)bits=0;
#endif
    if (aw_inspect_buttons)
        bits = aw_inspect_buttons (bits);
    if (aw_companion_buttons)
        bits = aw_companion_buttons (bits);	/* pick mode takes the attack */
    if (aw_combat_buttons)
        bits = aw_combat_buttons (bits);
    MSG_WriteByte (&buf, AW_IntroButtons(bits));

    MSG_WriteByte (&buf, AW_IntroImpulse(in_impulse));
	in_impulse = 0;

#ifdef QUAKE2
//
// light level
//
	MSG_WriteByte (&buf, cmd->lightlevel);
#endif

//
// deliver the message
//
	if (cls.demoplayback)
		return;

//
// allways dump the first two message, because it may contain leftover inputs
// from the last level
//
	if (++cl.movemessages <= 2)
		return;

	if (buf.overflowed)
		return;		/* a move message is far below its 128 bytes; never one that starts in its middle */
	if (NET_SendUnreliableMessage (cls.netcon, &buf) == -1)
	{
		Con_Printf ("CL_SendMove: lost server connection\n");
		CL_Disconnect ();
	}
}

/*
============
CL_InitInput
============
*/
void CL_InitInput (void)
{
	Cmd_AddCommand ("+aw_use",IN_AWUseDown);
	Cmd_AddCommand ("-aw_use",IN_AWUseUp);
	Cmd_AddCommand ("+moveup",IN_UpDown);
	Cmd_AddCommand ("-moveup",IN_UpUp);
	Cmd_AddCommand ("+movedown",IN_DownDown);
	Cmd_AddCommand ("-movedown",IN_DownUp);
	Cmd_AddCommand ("+left",IN_LeftDown);
	Cmd_AddCommand ("-left",IN_LeftUp);
	Cmd_AddCommand ("+right",IN_RightDown);
	Cmd_AddCommand ("-right",IN_RightUp);
	Cmd_AddCommand ("+forward",IN_ForwardDown);
	Cmd_AddCommand ("-forward",IN_ForwardUp);
	Cmd_AddCommand ("+back",IN_BackDown);
	Cmd_AddCommand ("-back",IN_BackUp);
	Cmd_AddCommand ("+lookup", IN_LookupDown);
	Cmd_AddCommand ("-lookup", IN_LookupUp);
	Cmd_AddCommand ("+lookdown", IN_LookdownDown);
	Cmd_AddCommand ("-lookdown", IN_LookdownUp);
	Cmd_AddCommand ("+strafe", IN_StrafeDown);
	Cmd_AddCommand ("-strafe", IN_StrafeUp);
	Cmd_AddCommand ("+moveleft", IN_MoveleftDown);
	Cmd_AddCommand ("-moveleft", IN_MoveleftUp);
	Cmd_AddCommand ("+moveright", IN_MoverightDown);
	Cmd_AddCommand ("-moveright", IN_MoverightUp);
	Cmd_AddCommand ("+speed", IN_SpeedDown);
	Cmd_AddCommand ("-speed", IN_SpeedUp);
    /* SNEAK-58: +aw_sneak replaces +aw_fastflight (the same key, Ctrl; fast flight reads it in debug noclip),
     * so the command count stays; AW_ControlsMigrate rebinds saved +aw_fastflight keys */
    Cmd_AddCommand("+aw_sneak",IN_SneakDown);
    Cmd_AddCommand("-aw_sneak",IN_SneakUp);
	Cmd_AddCommand ("+attack", IN_AttackDown);
	Cmd_AddCommand ("-attack", IN_AttackUp);
	Cmd_AddCommand ("+use", IN_UseDown);
	Cmd_AddCommand ("-use", IN_UseUp);
	Cmd_AddCommand ("+jump", IN_JumpDown);
	Cmd_AddCommand ("-jump", IN_JumpUp);
	Cmd_AddCommand ("impulse", IN_Impulse);
	Cmd_AddCommand ("+klook", IN_KLookDown);
	Cmd_AddCommand ("-klook", IN_KLookUp);
	Cmd_AddCommand ("+mlook", IN_MLookDown);
	Cmd_AddCommand ("-mlook", IN_MLookUp);

}
