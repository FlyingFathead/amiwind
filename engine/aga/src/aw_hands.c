/* SPDX-License-Identifier: GPL-2.0-or-later
 * The first-person hands (FIRST-PERSON-HANDS-IN-C-54; was world.qc aw_hands_update): the clips table the image carries
 * (gfx/hand-anims.txt, tools/hand_metadata.py hand_table) and the hands' state machine. The clips are no longer
 * stamped into every map's worldspawn nor written into the QuakeC, so a change to the hands rebuilds the image only,
 * never the world. Declarations: aw_hand_models.h. The pure part (the table, the frame) is host-tested
 * (tests/aga_hand_table_test.c, -DAW_HANDS_HOST_TEST); the state machine with the compiled QuakeC and the torch
 * (tests/aga_torch_qc_test.c).
 */
#include <string.h>
#include "aw_hand_models.h"

/* ---- the hand clips table, pure ---- */
static const char *hand_word(const char *p,char *out,int size) {
    int n=0;
    while(*p==' ' || *p=='\t')p++;
    while(*p && *p!=' ' && *p!='\t' && *p!='\n' && *p!='\r'){if(n<size-1)out[n++]=*p;p++;}
    out[n]=0;
    return p;
}
/* digits and one point only (no strtod: it reaches 68040-unimplemented FPU code) */
static int hand_number(const char *s,float *out) {
    long whole=0;float frac=0,scale=.1f;int digits=0;
    while(*s>='0' && *s<='9'){if(whole<100000)whole=whole*10+(*s-'0');s++;digits++;}
    if(*s=='.'){s++;while(*s>='0' && *s<='9'){frac+=(float)(*s-'0')*scale;scale*=.1f;s++;digits++;}}
    if(!digits || *s)return 0;
    *out=(float)whole+frac;return 1;
}
int AW_HandTableParse(const char *text,aw_hand_table_t *out) {
    static const char *const names[AW_HAND_CLIPS]={"idle","draw","lower","punch"};
    char word[16],name[16],a[16],b[16],c[16];int seen=0,i;const char *p=text;float first,count,duration;
    memset(out,0,sizeof(*out));
    if(!p)return 0;
    p=hand_word(p,word,sizeof(word));
    if(strcmp(word,"AWHA1"))return 0;
    while(*p){
        while(*p=='\n' || *p=='\r' || *p==' ' || *p=='\t')p++;
        if(!*p)break;
        p=hand_word(p,word,sizeof(word));
        if(strcmp(word,"clip")){while(*p && *p!='\n')p++;continue;}       /* later lines (stances) are skipped */
        p=hand_word(p,name,sizeof(name));p=hand_word(p,a,sizeof(a));p=hand_word(p,b,sizeof(b));p=hand_word(p,c,sizeof(c));
        for(i=0;i<AW_HAND_CLIPS && strcmp(name,names[i]);i++);
        if(i==AW_HAND_CLIPS || (seen>>i&1) || !hand_number(a,&first) || !hand_number(b,&count) || !hand_number(c,&duration))return 0;
        if(first>255 || count<1 || count>64 || !(duration>0 && duration<=60))return 0;
        {int f=(int)first,n=(int)count;out->first[i]=f;out->count[i]=n;out->duration[i]=duration;}
        seen|=1<<i;
    }
    return seen==(1<<AW_HAND_CLIPS)-1;
}
int AW_HandClipFrame(const aw_hand_table_t *t,int clip,float elapsed) {
    int f;
    if(clip<0 || clip>=AW_HAND_CLIPS)return 0;
    if(!(elapsed>0))elapsed=0;
    f=(int)(elapsed*(float)t->count[clip]/t->duration[clip]);
    if(f>=t->count[clip])f=t->count[clip]-1;
    return t->first[clip]+f;
}
float AW_HandCastRelease(const aw_hand_table_t *t) {
    int n=t->count[AW_HAND_PUNCH];
    if(n<=AW_HAND_CAST_RELEASE_FRAME)return t->duration[AW_HAND_PUNCH];
    return t->duration[AW_HAND_PUNCH]*(float)AW_HAND_CAST_RELEASE_FRAME/(float)n;
}
int aw_magic_cast_range=2;
/* ---- READY-MAGIC-SHOWS-WEAPON-65: weapon ready (F) and magic ready (R), exclusive, pure ----
 * As in the original (OpenMW 0.51 mwinput actionmanager.cpp toggleWeapon / toggleSpell and the draw state of
 * mechanics/drawstate.hpp, read not copied): the player's draw state is one of nothing, weapon or spell. Readying the
 * weapon from the spell stance puts the magic away and brings the weapon up; readying magic from the weapon stance
 * puts the weapon away and raises the empty hands (the spell stance); the same key again lowers its own stance. The
 * hands are up (GOAL 1) in both stances; the weapon is drawn only in the weapon stance. */
int aw_magic_readied;
unsigned long aw_hand_presses;   /* DBG-READY-STANCE-73 (aw_hand_models.h) */
void AW_HandReadyPress(int key,int *goal,int *magic) {
    aw_hand_presses++;
    if(key==AW_READY_MAGIC_KEY){
        if(*magic){*magic=0;*goal=0;}
        else{*magic=1;*goal=1;}
        return;
    }
    if(*magic){*magic=0;*goal=1;}
    else *goal=!*goal;
}
int AW_HandShowsWeapon(int goal,int magic) {return goal && !magic;}
/* PICKPROBE-HELD-MODEL-70 (aw_hand_models.h): a press that takes the weapon stance brings the right hand's item up, one
 * that leaves it puts the item away, and the hook plays that item's up or down sound, as the original does for a weapon
 * or a tool (OpenMW 0.51 mwmechanics/character.cpp updateWeaponState 1305-1311, 1414-1417, 1473-1479: isWeaponOrToolType;
 * read, not copied). Before v0.0.73 neither sound was played. */
void (*aw_hands_item_sound)(int up);
void AW_HandReadyKey(int key,int *goal,int *magic) {
    int was=AW_HandShowsWeapon(*goal,*magic);
    AW_HandReadyPress(key,goal,magic);
    if(AW_HandShowsWeapon(*goal,*magic)!=was && aw_hands_item_sound)aw_hands_item_sound(!was);
}
/* ---- WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74: the werewolf's sneak paws, pure (aw_hand_models.h) ----
 * As the original plays the werewolf's first-person sneak (OpenMW 0.51 mwmechanics/character.cpp, read not copied): the
 * movement by the side rule of a first-person player (2088: sideways when the side movement is over twice the forward
 * one; 2300-2321); a gait from its 'start', its lead-in once and then its loop (refreshMovementAnims 752-753), at the
 * speed over the sneak's own (2403-2408, the rate given); the same gait goes on where it is, another starts at its start
 * (705-708); standing, idlesneak from its start (a movement that ends starts the idle again, 641-646), looped
 * (refreshIdleAnims 816-825). */
int AW_HandWereSneakMove(float fwd,float side,float speed) {
    if(!(speed>=1))return AW_WERE_SNEAK_STILL;
    if(side*side>4*fwd*fwd)return side>0?AW_WERE_SNEAK_RIGHT:AW_WERE_SNEAK_LEFT;
    return fwd>=0?AW_WERE_SNEAK_FORWARD:AW_WERE_SNEAK_BACK;
}
int AW_HandWereSneakStep(aw_were_sneak_t *c,int move,float dt,float rate) {
    const float lead=AW_HAND_WERE_SNEAK_GAIT_SECONDS,loop=AW_HAND_WERE_SNEAK_GAIT_SECONDS;
    int f,base;
    if(move<AW_WERE_SNEAK_STILL || move>AW_WERE_SNEAK_RIGHT)move=AW_WERE_SNEAK_STILL;
    if(!(dt>0))dt=0;
    if(dt>.25f)dt=.25f;
    if(!(rate>0))rate=0;
    if(rate>10)rate=10;
    if(move!=c->move){c->move=move;c->idle=c->gait=0;}   /* a group starts at its start */
    else if(move==AW_WERE_SNEAK_STILL)c->idle+=dt;
    else c->gait+=dt*rate;
    /* the loops wrap by subtraction: a step is at most 2.5 s (no fmod: the 68040 has no FPU remainder) */
    while(c->idle>=AW_HAND_WERE_SNEAK_IDLE_SECONDS)c->idle-=AW_HAND_WERE_SNEAK_IDLE_SECONDS;
    while(c->gait>=lead+loop)c->gait-=loop;
    if(move==AW_WERE_SNEAK_STILL){
        f=(int)(c->idle*(float)AW_HAND_WERE_SNEAK_IDLE_FRAMES/AW_HAND_WERE_SNEAK_IDLE_SECONDS);
        if(f>=AW_HAND_WERE_SNEAK_IDLE_FRAMES)f=AW_HAND_WERE_SNEAK_IDLE_FRAMES-1;
        if(f<0)f=0;
        return f;
    }
    base=AW_HAND_WERE_SNEAK_IDLE_FRAMES+(move-AW_WERE_SNEAK_FORWARD)*(AW_HAND_WERE_SNEAK_LEAD_FRAMES+
                                                                       AW_HAND_WERE_SNEAK_LOOP_FRAMES);
    if(c->gait<lead){
        f=(int)(c->gait*(float)AW_HAND_WERE_SNEAK_LEAD_FRAMES/lead);
        if(f>=AW_HAND_WERE_SNEAK_LEAD_FRAMES)f=AW_HAND_WERE_SNEAK_LEAD_FRAMES-1;
        if(f<0)f=0;
        return base+f;
    }
    f=(int)((c->gait-lead)*(float)AW_HAND_WERE_SNEAK_LOOP_FRAMES/loop);
    if(f>=AW_HAND_WERE_SNEAK_LOOP_FRAMES)f=AW_HAND_WERE_SNEAK_LOOP_FRAMES-1;
    if(f<0)f=0;
    return base+AW_HAND_WERE_SNEAK_LEAD_FRAMES+f;
}

#ifndef AW_HANDS_HOST_TEST
#include "quakedef.h"
#include "aw_torch.h"

/* ---- the hands' state machine ----
 * States: 0 down, 1 drawing, 2 ready (idle), 3 punching, 4 lowering. impulse 202 raises or lowers the hands; the
 * attack button punches from the ready state, once per press; a carried torch takes the place of the punch. The
 * player's QuakeC fields as before (aw_hand_state, aw_hand_goal, aw_hand_started, aw_torch, aw_attack_latched), so
 * the torch, combat, the view, the gallery and the saves read them unchanged. */
static aw_hand_table_t hand_table;
static int hand_table_state;          /* 0 not read yet, 1 ready, -1 none in this image */
void AW_HandTableReset(void) {hand_table_state=0;}
static void hand_table_load(void) {
    FILE *f=NULL;int size;char text[1024];
    if(hand_table_state)return;
    hand_table_state=-1;
    size=COM_FOpenFile(AW_HAND_TABLE_PATH,&f);
    if(!f)return;
    if(size>0 && size<(int)sizeof(text) && fread(text,1,(size_t)size,f)==(size_t)size){
        text[size]=0;
        if(AW_HandTableParse(text,&hand_table))hand_table_state=1;
    }
    fclose(f);
}
int AW_HandTableReady(void) {hand_table_load();return hand_table_state>0;}
float AW_HandDuration(int clip,float fallback) {
    return AW_HandTableReady() && clip>=0 && clip<AW_HAND_CLIPS?hand_table.duration[clip]:fallback;
}
float AW_HandCastReleaseNow(float fallback) {return AW_HandTableReady()?AW_HandCastRelease(&hand_table):fallback;}
/* DBG-READY-STANCE-73 (aw_hand_models.h): the stance lines' hook and the last stance handed on */
void (*aw_hand_stance_note)(int settled);
static int hand_settled;
static float hand_get(edict_t *p,const char *name) {eval_t *v=GetEdictFieldValue(p,(char *)name);return v?v->_float:0;}
static void hand_set(edict_t *p,const char *name,float value) {eval_t *v=GetEdictFieldValue(p,(char *)name);if(v)v->_float=value;}
static void hand_begin(edict_t *p,int state) {hand_set(p,"aw_hand_state",(float)state);hand_set(p,"aw_hand_started",(float)sv.time);}
static void hand_show(edict_t *p,int on) {
    int i;
    p->v.weaponmodel=0;
    if(!on)return;
    for(i=1;i<MAX_MODELS && sv.model_precache[i];i++)
        if(!strcmp(sv.model_precache[i],"progs/v_nord.mdl")){p->v.weaponmodel=sv.model_precache[i]-pr_strings;return;}
}
/* HELD-LIGHT-NOT-IN-HAND-65: the hands all the way down: no arms, unless an equipped light is held in the left hand (the
 * original holds a carried light whenever nothing two-handed is readied, nothing readied included: OpenMW 0.51, read not
 * copied, mwmechanics/character.cpp updateWeaponState, the "torch" group on the left arm while the carried-left light is
 * visible); then the arms at the draw's first frame (the hands down, where F starts from), on which the first-person
 * view draws the light stance alone, the left arm holding the light (aw_hand_models.c). Before (v0.0.72-dev1) the arms
 * were never shown with the hands down, so a light held with nothing readied could not be drawn in first person. */
/* WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74 (v0.0.74): and while the werewolf sneaks with its claws put away, the arms
 * too, on which the first-person view draws its sneak paws at their own frame (aw_hand_models.c, aw_view.c
 * hand_were_sneak), as the original's werewolf holds its paws in the view while sneaking; before, the hands down sent no
 * arms in werewolf form, so the sneak showed nothing. */
static void hands_down(edict_t *p) {
    int held=AW_HeldLightDown() && AW_HandTableReady();
    int paws=!held && aw_hand_were_sneak && aw_hand_were_sneak(0)>=0;
    hand_show(p,held || paws);
    if(held)p->v.weaponframe=(float)AW_HandClipFrame(&hand_table,AW_HAND_DRAW,0);
    else if(paws)p->v.weaponframe=0;
}
/* PLAYER-CASTING-59: magic ready takes the attack button before the hands (aw_cast.c); a cast that goes plays the
 * attack clip here, the spell stance's cast (the arms show it at the spell stance, aw_hand_models.c) */
int AW_HandsCastStart(void) {
    edict_t *p;
    if(!sv.active || svs.maxclients<1 || !svs.clients || !(p=svs.clients[0].edict) || p->free ||
       !GetEdictFieldValue(p,"aw_hand_state") || (int)hand_get(p,"aw_hand_state")!=2)return 0;
    hand_begin(p,3);return 1;
}
void AW_HandsTick(void) {
    edict_t *p;int state,goal,clip;float elapsed;
    /* runs when the server's physics run (host.c: not paused, not frozen by a modal screen, the game has the keys) */
    if(!sv.active || sv.paused || AW_ModalWorldFrozen() || (svs.maxclients==1 && key_dest!=key_game))return;
    if(svs.maxclients<1 || !svs.clients || !(p=svs.clients[0].edict) || p->free)return;
    if(!GetEdictFieldValue(p,"aw_hand_state"))return;      /* progs without hands */
    if(p->v.impulse==202){   /* F: the weapon stance (from the spell stance: the magic goes away, the hands stay up) */
        int g=hand_get(p,"aw_hand_goal")!=0;
        p->v.impulse=0;AW_HandReadyKey(AW_READY_WEAPON_KEY,&g,&aw_magic_readied);hand_set(p,"aw_hand_goal",(float)g);
    }
    goal=hand_get(p,"aw_hand_goal")!=0;state=(int)hand_get(p,"aw_hand_state");
    /* DBG-READY-STANCE-73: the stance once the hands are still, handed on when it changes (one compare a frame) */
    {int settled=state==0 && !goal?AW_HAND_SETTLED_DOWN:state==2 && goal?(aw_magic_readied?AW_HAND_SETTLED_MAGIC:
                 AW_HAND_SETTLED_READY):0;
     if(settled && settled!=hand_settled){hand_settled=settled;if(aw_hand_stance_note)aw_hand_stance_note(settled);}}
    /* no valid table in the image: never an invisible raising state that takes V forever */
    if((goal || state) && !AW_HandTableReady()){
        hand_set(p,"aw_hand_goal",0);hand_set(p,"aw_torch",0);hand_begin(p,0);hand_show(p,0);
        Con_Printf("Hands unavailable: this image has no valid hand clip table (gfx/hand-anims.txt); rebuild it.\n");
        return;
    }
    if(!goal || p->v.health<=0)hand_set(p,"aw_torch",0);
    if(state==0 && goal){hand_begin(p,1);state=1;}
    if(state==2 && !goal){hand_begin(p,4);state=4;}
    if(!p->v.button0)hand_set(p,"aw_attack_latched",0);
    if(p->v.button0 && !hand_get(p,"aw_attack_latched")){
        /* a press held while raising is still pending when the hands are ready; a held attack never repeats */
        if(state!=1)hand_set(p,"aw_attack_latched",1);
        /* TORCH-HAND-TO-HAND-64: a torch in the left hand does not stop the fists (the original fights hand to hand with
         * a torch lit); before, a lit torch took the place of the punch */
        if(state==2){hand_begin(p,3);state=3;}
    }
    if(state==0){hands_down(p);return;}
    hand_show(p,1);
    clip=state==1?AW_HAND_DRAW:state==3?AW_HAND_PUNCH:state==4?AW_HAND_LOWER:AW_HAND_IDLE;
    elapsed=(float)sv.time-hand_get(p,"aw_hand_started");
    if(elapsed>=hand_table.duration[clip]){
        if(state==4){hand_begin(p,0);hands_down(p);return;}
        hand_begin(p,2);clip=AW_HAND_IDLE;elapsed=0;
    }
    /* FP-WEAPON-SWAY-61: Morrowind stiff (aw_fp_sway 2) holds the hands on the idle's first frame; only drawing,
     * putting away and the attack move them */
    if(clip==AW_HAND_IDLE && aw_fp_stiff)elapsed=0;
    p->v.weaponframe=(float)AW_HandClipFrame(&hand_table,clip,elapsed);
}
#endif
/* view.c sets it from aw_fp_sway every frame (FP-WEAPON-SWAY-61) */
int aw_fp_stiff;
