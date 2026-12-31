/* SPDX-License-Identifier: GPL-2.0-or-later
 * The blow of tests/sessions/keys_walk_run_sneak.txt (SERIAL-CONSOLE-PLAIN-TERMINAL-78): its batch, run by the real step
 * executor on the simulated frames of tests/aga_exec_test.c against a small model of what the game prints for a held W, a
 * held left button and dbg camera's body motion line. tests/test_keycombo.py gives the batch as the session's own file
 * makes it, reads the trace this writes and lets the session tool's own judge decide: right in the one case where he walks
 * and strikes, wrong in every other. Arguments: the batch file, the trace to write, the case, the frame's length. */
static void game_frame(void);
#define AGA_CLIENT_HOOK() game_frame()
#define main exec_test_main
#include "aga_exec_test.c"
#undef main

static const char *what;                       /* the case */
static double w_up,m_up,swing_end;             /* when each ends; 0: not down, no swing */
static int snapshot;static const char *attack;
static int is(const char *s){return !strcmp(what,s);}
static void combo_command(void)
{
    double ms=Cmd_Argc()>3?atof(Cmd_Argv(3))*.001:0;
    if(Cmd_Argc()<3 || strcmp(Cmd_Argv(1),"sendkeycombo")){Con_Printf("dbg: no such thing here\n");return;}
    if(!strcmp(Cmd_Argv(2),"W"))w_up=realtime+(is("walk-over-before-the-click")?.5:ms);
    else if(!strcmp(Cmd_Argv(2),"MOUSE1")){
        m_up=realtime+ms;
        if(is("inspect-takes-the-click"))snapshot=1;
        else if(!is("no-swing")){swing_end=realtime+.93;attack=w_up && !is("standing-blow")?"thrust":"chop";}
        if(is("walk-over-during-the-click"))w_up=realtime+ms*.5;
        if(is("walk-over-with-the-click"))w_up=m_up;
    }else{Con_Printf("sendkeycombo: REFUSED: no such key\n");return;}
    Con_Printf("sendkeycombo: pressed %s for %s ms\n",Cmd_Argv(2),Cmd_Argv(3));
}
static void camera_command(void)
{
    Con_Printf("View: third person\n");
    if(is("no-speed-printed"))return;
    Con_Printf("Body motion: speed %s, on ground 1, air no, group changes 0 in the last second\n",
               w_up && !is("wall-in-his-way")?"40.6":"0.0");
}
static void game_frame(void)
{
    if(snapshot){snapshot=0;Con_Printf("Inspect snapshot (fixed at click; not live):\n");}
    if(w_up && realtime>=w_up){w_up=0;Con_Printf("sendkeycombo: let go W (time)\n");}
    if(m_up && realtime>=m_up){m_up=0;if(!is("button-stays-down"))Con_Printf("sendkeycombo: let go MOUSE1 (time)\n");}
    if(swing_end && realtime>=swing_end){
        swing_end=0;
        Con_Printf("Swing: %s; arms not drawn; body 1 %s start follows the attack; frames: arms -1..-1 (drawn 0 times), body "
                   "10..20 (drawn 9 times); chosen by the movement at its start: forward %s, side 0.00\n",attack,attack,
                   attack[0]=='t'?"0.50":"0.00");
    }
}
int main(int argc,char **argv)
{
    double dt,end;FILE *f;
    assert(argc==5);what=argv[3];dt=atof(argv[4]);assert(dt>0);
    mkdir("aw-exec",0777);
    AW_RemoteInit();AW_ExecInit();AW_ScriptInit();Cvar_RegisterVariable(&consolestream);
    Cvar_Set("aw_remote","1");Cvar_Set("aw_remote_dir",DIR);
    Cmd_AddCommand("dbg",combo_command);Cmd_AddCommand("aw_camera",camera_command);
    sv.active=1;strcpy(sv.name,"seyda");cls.signon=SIGNONS;world.numleafs=5;cl.worldmodel=&world;key_dest=key_game;
    frame(dt);
    send_file(read_file(argv[1]));
    for(end=realtime+120;realtime<end && !ended("blow");)frame(dt);
    assert(ended("blow") && !contains(console," refused: "));
    f=fopen(argv[2],"wb");assert(f);fputs(read_file(DIR "exec-trace.txt"),f);fclose(f);
    remove(DIR "exec-trace.txt");
    return 0;
}
