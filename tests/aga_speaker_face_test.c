/* SPDX-License-Identifier: GPL-2.0-or-later
 * NPC-CONVERSATION-FACING-23: a speaker of the opening turns toward the player for as long as its line plays, at the
 * original's turning speed (OpenMW actors.cpp turnActorToFacePlayer, steering.cpp zTurn: 900 degrees a second), not
 * only at the line's start; a speaker that walks keeps the walk's facing, and the dock guard after the race form keeps
 * his own (his walk, then the slow turn at his post). The real intro adapter and the real turn (aw_nav.c), its lines
 * from a synthetic intro/ folder. */
#include "aw_intro.c"
#include <assert.h>

server_t sv;server_static_t svs;client_static_t cls;client_state_t cl;
keydest_t key_dest=key_game;double host_frametime=.05,realtime;
char *pr_strings="";int pr_edict_size=sizeof(edict_t);
static client_t client;static edict_t entities[5];static eval_t moving[5],none;
static double speech;static int sounds;static sfx_t voice;
int AW_CharacterActive(void){return 0;}
int AW_CharacterOpen(int kind){(void)kind;return 0;}
int AW_OpeningTick(void){return 0;}
int AW_MusicStartTrack(int track){(void)track;return 1;}
/* the walks (aw_nav.c) are linked for the real turn; nobody walks here */
trace_t SV_Move(vec3_t a,vec3_t mi,vec3_t ma,vec3_t b,int type,edict_t *e){
    trace_t t;(void)a;(void)mi;(void)ma;(void)b;(void)type;(void)e;assert(0);memset(&t,0,sizeof(t));return t;}
qboolean AW_ActorStep(edict_t *e,vec3_t delta,double dt){(void)e;(void)delta;(void)dt;assert(0);return false;}
void IN_AWClearButtons(void){}
void Con_Printf(char *s,...){(void)s;}
void AW_UISubtitle(const char *who,const char *text,double duration){(void)who;(void)text;(void)duration;}
void AW_UIVoiceSubtitle(const char *who,const char *text,double duration){(void)who;(void)text;(void)duration;}
/* every line of the folder: its text, ending in the terminating zero say() asks for */
int COM_FOpenFile(char *path,FILE **f){
    static const char text[]="A line.";
    assert(!strncmp(path,"intro/",6));
    *f=tmpfile();assert(*f);fwrite(text,1,sizeof(text),*f);rewind(*f);
    return (int)sizeof(text);
}
sfx_t *S_PrecacheSound(char *name){assert(!strncmp(name,"intro/",6));return &voice;}
void S_StartSound(int e,int channel,sfx_t *s,vec3_t p,float volume,float attenuation){
    (void)e;(void)p;(void)volume;(void)attenuation;assert(channel==2 && s==&voice);sounds++;speech=3;}
double AW_SpeechRemaining(void){return speech;}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-entities);}
edict_t *EDICT_NUM(int n){return &entities[n];}
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    if(!strcmp(name,"aw_moving"))return &moving[e-entities];
    none._float=0;return &none;
}
/* the actor's facing: converted actors face local +Y, so the yaw toward a point is its bearing - 90 */
static float yaw_off(edict_t *actor,float x,float y){
    float want=(float)(atan2(y-actor->v.origin[1],x-actor->v.origin[0])*180/M_PI-90),diff=want-actor->v.angles[1];
    while(diff>180)diff-=360;
    while(diff<-180)diff+=360;
    return (float)fabs(diff);
}
static void put(edict_t *e,float x,float y){e->v.origin[0]=x;e->v.origin[1]=y;e->v.origin[2]=0;}
static void ticks(int n){while(n--)AW_IntroTick();}
int main(void){
    edict_t *me=&entities[1],*deck=&entities[2],*hold=&entities[3],*dock=&entities[4];
    svs.maxclients=1;svs.clients=&client;client.edict=me;
    sv.active=1;sv.edicts=entities;sv.num_edicts=5;strcpy(sv.name,"seyda");
    AW_StoryReset(1);
    roles[4]=deck;roles[2]=hold;roles[5]=dock;
    put(deck,0,0);put(hold,200,0);put(dock,-200,0);
    /* the ship's deck guard (CharGenBoatNPC) says his first line when the player comes within 45: he faces him */
    put(me,30,0);AW_IntroTick();
    assert(sounds==1 && deck_state==10 && yaw_off(deck,30,0)<.01f);
    /* the player walks round him while he speaks: he turns after him, at the original's speed (45 degrees a 1/20 s),
     * not at once; before, he went on facing the place the player had left */
    put(me,0,30);ticks(1);
    assert(yaw_off(deck,0,30)>44 && yaw_off(deck,0,30)<46);
    ticks(1);assert(yaw_off(deck,0,30)<.01f);
    put(me,-30,0);ticks(2);assert(yaw_off(deck,-30,0)<.01f);
    /* the line done: no more turning (the next line every 6 s turns him again at its start) */
    speech=0;put(me,0,-30);ticks(3);assert(yaw_off(deck,-30,0)<.01f && yaw_off(deck,0,-30)>89);
    /* a speaker that walks keeps the walk's facing (the hold guard's route sets it), and turns once he stands */
    strcpy(sv.name,"prison");
    put(me,200,30);moving[3]._float=1;assert(AW_IntroSpeak(2,"chargenwalk1") && yaw_off(hold,200,30)<.01f);
    hold->v.angles[1]=0;put(me,230,0);ticks(3);assert(hold->v.angles[1]==0);
    moving[3]._float=0;ticks(3);assert(yaw_off(hold,230,0)<.01f);
    speech=0;ticks(1);
    /* the dock guard before the race form (he stands, the player held): turned like every speaker */
    strcpy(sv.name,"seyda");aw_story.dock=20;
    put(me,-170,0);assert(AW_IntroSpeak(5,"chargendock1") && yaw_off(dock,-170,0)<.01f);
    put(me,-200,30);ticks(3);assert(yaw_off(dock,-200,30)<.01f);
    speech=0;ticks(1);
    /* ... and after it (dock -1) his walk and his slow turn at his post (aw_opening.c) keep him: no turn here */
    aw_story.dock=-1;
    put(me,-170,0);assert(AW_IntroSpeak(5,"chargendock3"));
    dock->v.angles[1]=45;put(me,-200,-30);ticks(4);assert(dock->v.angles[1]==45);
    speech=0;ticks(1);
    return 0;
}
