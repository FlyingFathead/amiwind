/* SPDX-License-Identifier: GPL-2.0-or-later
 * Include the actual intro adapter to select its two internal prompt states.
 * SHIP-PROMPTS-WORLD-NOT-HELD-72: the ship's name entry (CharGenNameNPC's EnableNameMenu) and the guard's movement box
 * (CharGenWalkNPC's MessageBox with its "Ok" button) hold the world like every window (aw_ui.c's one rule), drawn over
 * the frozen view, never over black; their keys go on working; once closed the world runs again. */
#include "aw_intro.c"
#include <assert.h>

server_t sv;server_static_t svs;client_static_t cls;client_state_t cl;
keydest_t key_dest=key_game;viddef_t vid;refdef_t r_refdef;aw_story_t aw_story;
double host_frametime=.02,realtime;int scr_fullupdate,scr_copyeverything;
static byte palette[768],glyphs[16384],frame[64000];
byte *host_basepal=palette,*draw_chars=glyphs;
static cvar_t *freeze,*black;
int AW_CharacterActive(void){return 0;}int AW_ReaderActive(void){return 0;}
int AW_GalleryModal(void){return 0;}int AW_MovieActive(void){return 0;}
int AW_ReaderKey(int key){return 0;}int AW_CharacterKey(int key){return 0;}
void AW_CharacterDraw(void){}void AW_ReaderDraw(void){}
int AW_NavStart(edict_t *e,float *p){return 1;}
static double speech;double AW_SpeechRemaining(void){return speech;}
void IN_AWClearButtons(void){}
int COM_FOpenFile(char *s,FILE **f){*f=NULL;return -1;}
void Con_Printf(char *s,...){}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
void Cvar_RegisterVariable(cvar_t *c){c->value=atof(c->string);if(!strcmp(c->name,"aw_modal_freeze"))freeze=c;else if(!strcmp(c->name,"aw_modal_black"))black=c;}
void Cvar_SetValue(char *s,float v){}
void Cmd_AddCommand(char *s,void(*fn)(void)){}
char *Cmd_Argv(int n){return "";}int Cmd_Argc(void){return 0;}

/* the world is held exactly when the saved switch aw_modal_freeze is on (1, the default) */
static void held(const char *window){
    int f,b,i;
    for(f=0;f<=1;f++)for(b=0;b<=1;b++){
        freeze->value=f;black->value=b;
        if(AW_ModalWorldFrozen()!=f){fprintf(stderr,"the ship's %s: held %d with aw_modal_freeze %d\n",window,
            AW_ModalWorldFrozen(),f);assert(0);}
        /* never blacked out: the frozen ship stays drawn behind the window, which covers only the strip under it */
        assert(!AW_ModalWorldHidden());
        memset(frame,0x5a,sizeof(frame));AW_IntroDraw();
        for(i=0;i<320*152;i++)assert(frame[i]==0x5a);
    }
    freeze->value=1;black->value=1;
}

/* NAME-ENTRY-KEYS-SLOW-LOW-FPS-79: what screen.c does with the view behind the window, one frame at a time: rendered
 * (the picture PAINT, a new one each time) or put back. Returns 1 when the world was rendered. */
void AW_StillViewKeep(void);int AW_StillViewRestore(void);
static int painted;
/* the copy's own memory, counted: 320 by 152, or the smaller views below */
void *__real_malloc(size_t n);void __real_free(void *p);
static void *copy;static int copies,no_memory;
void *__wrap_malloc(size_t n){
    void *p;
    if(n!=(size_t)r_refdef.vrect.width*r_refdef.vrect.height)return __real_malloc(n);
    if(no_memory)return NULL;
    assert(!copy);p=copy=__real_malloc(n);copies++;return p;
}
void __wrap_free(void *p){if(p && p==copy)copy=NULL;__real_free(p);}
static int view_frame(void){
    int x,y,drawn=0;
    AW_ModalFrame();
    if(!AW_ModalWorldHidden()){
        drawn=1;painted++;
        for(y=r_refdef.vrect.y;y<r_refdef.vrect.y+r_refdef.vrect.height;y++)
            for(x=r_refdef.vrect.x;x<r_refdef.vrect.x+r_refdef.vrect.width;x++)frame[y*320+x]=(byte)(x*7+y*13+painted);
        AW_StillViewKeep();
    }else assert(AW_StillViewRestore());
    AW_IntroDraw();
    return drawn;
}
static void same_view(int picture){
    int x,y;
    for(y=r_refdef.vrect.y;y<r_refdef.vrect.y+r_refdef.vrect.height;y++)
        for(x=r_refdef.vrect.x;x<r_refdef.vrect.x+r_refdef.vrect.width;x++)
            assert(frame[y*320+x]==(byte)(x*7+y*13+picture));
}
static void kept_view(int window){
    int i,picture;
    prompt=window;prompt_opened++;r_refdef.vrect.width=320;
    assert(!copy && view_frame()==1 && copy);picture=painted;
    /* every later frame, letters typed and the screen overwritten between them: the same view, nothing rendered */
    for(i=0;i<5;i++){
        if(window==1)AW_IntroKey('a'+i);
        memset(frame,0x11,sizeof(frame));
        assert(view_frame()==0);same_view(picture);
    }
    /* a smaller view, then another field of view: rendered once each, then kept again */
    r_refdef.vrect.x=16;r_refdef.vrect.width=288;r_refdef.vrect.height=136;
    assert(view_frame()==1);picture=painted;assert(view_frame()==0);same_view(picture);
    r_refdef.fov_x=90;assert(view_frame()==1);assert(view_frame()==0);
    r_refdef.vrect.x=0;r_refdef.vrect.width=320;r_refdef.vrect.height=152;r_refdef.fov_x=0;
    assert(view_frame()==1);assert(view_frame()==0);
    /* the console over the window: live, and rendered anew once it is gone; the same with the world running on */
    key_dest=key_console;assert(view_frame()==1 && view_frame()==1);key_dest=key_game;
    assert(view_frame()==1);assert(view_frame()==0);
    freeze->value=0;assert(view_frame()==1 && view_frame()==1);freeze->value=1;
    assert(view_frame()==1);picture=painted;assert(view_frame()==0);same_view(picture);
    /* a menu over it is black as ever, never the kept view; held for a frame it gives the copy back */
    key_dest=key_menu;assert(AW_ModalWorldHidden() && !AW_StillViewRestore());AW_ModalFrame();assert(!copy);key_dest=key_game;
    assert(view_frame()==1 && copy);assert(view_frame()==0);
    /* a voice line: its speaker's mouth moves in the held world, so the view is live until the line has ended */
    speech=2;assert(view_frame()==1 && !copy && view_frame()==1 && !copy);speech=0;
    assert(view_frame()==1 && copy);assert(view_frame()==0);
    /* closed and opened again between two frames, same size and place: never the older picture */
    prompt=0;prompt=window;prompt_opened++;memset(frame,0x22,sizeof(frame));
    assert(!AW_ModalWorldHidden() && !AW_StillViewRestore());
    assert(view_frame()==1);picture=painted;assert(view_frame()==0);same_view(picture);
    /* no memory for the copy: every frame rendered, and kept again once there is some */
    prompt_opened++;no_memory=1;assert(view_frame()==1 && view_frame()==1 && !copy);no_memory=0;
    assert(view_frame()==1 && copy);assert(view_frame()==0);
    /* closed: the world is rendered every frame again, and the copy is given back in the first */
    AW_IntroKey(K_ENTER);assert(!AW_IntroPromptActive() && copy);
    assert(view_frame()==1 && !copy && view_frame()==1 && !copy);assert(!AW_StillViewRestore());
}

int main(void){
    int i;
    for(i=0;i<256;i++)palette[i*3]=palette[i*3+1]=palette[i*3+2]=i;
    vid.width=320;vid.height=200;vid.rowbytes=320;vid.buffer=frame;
    r_refdef.vrect.height=152;AW_UIInit();
    sv.active=true;svs.maxclients=1;cls.state=ca_connected;cls.signon=SIGNONS;
    active=1;assert(!AW_IntroPromptActive() && !AW_ModalWorldFrozen());
    /* the name entry: held while it is open, its keys typed as before */
    prompt=1;assert(AW_IntroPromptActive());
    held("name entry");
    AW_IntroKey('A');assert(!strcmp(aw_story.name,"A") && AW_ModalWorldFrozen());AW_IntroKey(K_ENTER);
    assert(!AW_IntroPromptActive() && !AW_ModalWorldFrozen() && jiub_state==20);
    /* the script's own name window (EnableNameMenu) is the same window */
    name_scripted=0;assert(AW_IntroNamePrompt() && AW_IntroNamePromptOpen() && AW_ModalWorldFrozen());
    AW_IntroKey('B');AW_IntroKey(K_ENTER);assert(!AW_ModalWorldFrozen());
    /* the guard's movement box: held until its Ok (Enter) */
    prompt=2;assert(AW_IntroPromptActive());
    held("movement box");
    AW_IntroKey('W');assert(prompt==2 && AW_ModalWorldFrozen());   /* only Ok closes the box */
    AW_IntroKey(K_ENTER);assert(!AW_IntroPromptActive() && !AW_ModalWorldFrozen() && unlocked);
    /* the view behind both windows is rendered once; without the intro's hook nothing is kept */
    prompt=1;prompt_opened++;assert(!aw_ui_still_opening && view_frame()==1 && view_frame()==1 && !copy);prompt=0;
    aw_ui_still_opening=still_opening;   /* as AW_IntroInit does */
    kept_view(1);kept_view(2);assert(copies>10);
    /* both ways the ship's steps and the script open a window give it a number of its own */
    i=prompt_opened;name_scripted=0;assert(AW_IntroNamePrompt() && prompt_opened==i+1);prompt=0;
    /* the title screen and a demo are never held */
    prompt=1;sv.active=false;assert(!AW_ModalWorldFrozen());sv.active=true;
    cls.demoplayback=true;assert(!AW_ModalWorldFrozen());cls.demoplayback=false;
    return 0;
}
int AW_PhotoModeActive(void){return 0;}
