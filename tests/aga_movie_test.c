/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include "sound.h"
#include "aw_miniwind.h"
#include <assert.h>
#include <stdarg.h>
viddef_t vid;byte *draw_chars;int soundtime,paintedtime,sound_started,snd_blocked;keydest_t key_dest;server_t sv;   /* aw_movie.c: a map started during the logo stays in play (SMOKE-PASSES-WITHOUT-MAP-36) */
static int titles,music_samples,paused,begins,ends,flushes;static cvar_t *overlay;
static void (*playvid_command)(void),(*credits_command)(void);
static char *cmdargs[2];static int cmdargc;
static int pumps,catalogue_credits=1;
/* the console as printed (CUTSCENES-PLAY-73: the lines a playtest waits for) */
static char printed[8192];
static void forget(void){printed[0]=0;}
static int said(const char *text){return strstr(printed,text)!=NULL;}
void AW_MusicTitle(void){titles++;}
void AW_MusicLoadPump(void){pumps++;}
int Q_strcasecmp(char *a,char *b){unsigned char x,y;do{x=(unsigned char)*a++;y=(unsigned char)*b++;if(tolower(x)!=tolower(y))return (int)tolower(x)-(int)tolower(y);}while(x&&y);return 0;}
void AW_MusicPaint(portable_samplepair_t *dst,int n){int i;music_samples+=n;for(i=0;i<n;i++)dst[i].left=1234;}
void Cvar_RegisterVariable(cvar_t *c){overlay=c;c->value=atof(c->string);}
static byte card[16+768+64000];static int card_length;
static int menus,quick_starts,miniwind_file;
void Cbuf_AddText(char *s){
    if(!strcmp(s,"aw_quick_start\n")){assert(miniwind_file);quick_starts++;return;}
    assert(!strcmp(s,"aw_main_menu\n"));menus++;
}
volatile dma_t *shm;static dma_t device;
cvar_t volume={"volume","1",false,false,1};
static byte file[800+128000+2205];static int length,starts,clears,pauses;static FILE *last_media_file;
double Sys_FloatTime(void){return soundtime/11025.0;}
void Con_Printf(char *s,...){
    static int finished;va_list a;size_t n=strlen(printed);
    /* Production console printing can redraw immediately after the movie
     * closes. The destination must already have selected its loading style. */
    if(!strcmp(s,"Intro movie: %s.\n")){
        assert(starts+menus+quick_starts>finished);finished=starts+menus+quick_starts;
    }
    va_start(a,s);
    if(n<sizeof(printed)-1)vsnprintf(printed+n,sizeof(printed)-n,s,a);
    va_end(a);
}
void S_StopAllSounds(qboolean clear){clears++;}
void IN_AWClearButtons(void){}
void AW_IntroBegin(void){starts++;}
void CDAudio_Pause(void){pauses++;paused=1;}
void CDAudio_Resume(void){paused=0;}
int CDAudio_IsPaused(void){return paused;}
void S_MovieAudioBegin(void){begins++;}
void S_MovieAudioEnd(void){ends++;}
void S_ClearBuffer(void){flushes++;}
int Cmd_Argc(void){return cmdargc;}
char *Cmd_Argv(int n){return n<cmdargc?cmdargs[n]:"";}
void Cmd_AddCommand(char *name,void(*fn)(void)){if(!strcmp(name,"playvid"))playvid_command=fn;if(!strcmp(name,"aw_title_credits"))credits_command=fn;}
void Key_ClearStates(void){}
/* the Fast RAM warning box's drawing (aw_ui.c; RAM-WARNING-BOX-52) */
int AW_UIHeight(void){return 8;}
const char *AW_UILine(const char *p,int width,char *line,int size){int n=0;(void)width;while(*p && n<size-1 && n<30)line[n++]=*p++;line[n]=0;return p;}
int AW_UIColor(int r,int g,int b){return (r+g+b)&255;}
void AW_UIBox(int x,int y,int w,int h){(void)x;(void)y;(void)w;(void)h;}
void AW_UITextBox(int x,int y,int w,int h,const char *text,int colour){(void)x;(void)y;(void)w;(void)h;(void)text;(void)colour;}
void V_UpdatePalette(void){}
int COM_FOpenFile(char *path,FILE **out){
    if(!strcmp(path,AW_MINIWIND_FILE)){
        /* A partial-area build's notice file (tools/miniwind.py data_file). */
        const char *text="AWMW1\ntown balmora\ntitle ATTENTION: THIS IS A MINIWIND PLAYTEST BUILD\n"
            "features FEATURES ONLY: Balmora exterior (CHIM)\n";int n=(int)strlen(text);
        if(!miniwind_file){*out=NULL;return -1;}
        *out=tmpfile();assert(*out);fwrite(text,1,n,*out);rewind(*out);return n;
    }
    if(!strcmp(path,"intro/videos.awl")){
        const char *list=catalogue_credits?"AWVC1\n1 mw_logo intro/video/01.awv\n13 mw_credits intro/video/13.awv\n":
            "AWVC1\n1 mw_logo intro/video/01.awv\n";int n=(int)strlen(list);
        *out=tmpfile();assert(*out);fwrite(list,1,n,*out);rewind(*out);return n;
    }
    if(!strcmp(path,"intro/opening.awt")){
        if(!card_length){*out=NULL;return -1;}
        *out=tmpfile();assert(*out);fwrite(card,1,card_length,*out);rewind(*out);return card_length;
    }
    if(!length){*out=NULL;return -1;}
    *out=tmpfile();assert(*out);assert(fwrite(file,1,length,*out)==length);rewind(*out);last_media_file=*out;return length;
}
static void fixture(void){
    memset(file,0,sizeof(file));memcpy(file,"AWV1",4);file[5]=160;file[7]=100;file[9]=10;
    file[10]=43;file[11]=17;file[15]=2;file[18]=8;file[19]=157;
    file[32]=42;memset(file+800,3,16000);memset(file+16800,7,16000);
    memset(file+32800,64,2205);length=800+32000+2205;
}
int main(void){
    byte pixels[64002];portable_samplepair_t paint[16];int i;
    AW_MovieInit();assert(overlay && overlay->value==1 && playvid_command && credits_command);
    device.speed=11025;shm=&device;soundtime=paintedtime=100;
    forget();assert(!AW_MovieStart() && !AW_MovieActive());
    fixture();length--;assert(!AW_MovieStart());fixture();file[20]=1;assert(!AW_MovieStart());
    fixture();device.speed=8000;assert(!AW_MovieStart());device.speed=11025;
    assert(!said("video mw_intro starts"));   /* CUTSCENES-PLAY-73: no start line for an intro that never starts */
    fixture();assert(AW_MovieStart());assert(pauses==1 && AW_MoviePalette()[0]==42);
    assert(said("Intro movie: video mw_intro starts (intro/mw_intro.awv; Esc skips).\n"));
    memset(pixels,0xa5,sizeof(pixels));vid.buffer=pixels+1;vid.width=320;vid.height=200;vid.rowbytes=320;
    AW_MovieDraw();assert(pixels[0]==0xa5 && pixels[64001]==0xa5);
    for(i=1;i<64001;i++)assert(pixels[i]==3);
    memset(paint,0,sizeof(paint));AW_MoviePaint(paint,16,100);
    assert(paint[0].left==16384 && paint[15].right==16384);
    soundtime=1203;AW_MovieUpdate();AW_MovieDraw();assert(pixels[1]==7 && pixels[64000]==7);
    assert(AW_MovieKey('x',1) && AW_MovieActive());
    assert(AW_MovieKey(K_ESCAPE,0) && AW_MovieActive());
    assert(AW_MovieKey(K_ESCAPE,1) && !AW_MovieActive() && starts==1);
    assert(AW_MoviePalette()==NULL && !AW_MovieKey('x',1));
    soundtime=paintedtime=5000;assert(AW_MovieStart());soundtime=7205;AW_MovieUpdate();
    assert(starts==2 && !AW_MovieActive());
    for(i=0;i<3;i++){
        int before=clears,paused_before=pauses;
        AW_MovieStartup();assert(AW_MovieActive() && titles==0 && pauses==paused_before);
        memset(paint,0,sizeof(paint));AW_MoviePaint(paint,16,paintedtime);
        assert(paint[0].left==1234 && music_samples==(i+1)*16);
        AW_MovieKey(i==0?K_SPACE:i==1?K_ENTER:K_ESCAPE,1);
        assert(!AW_MovieActive() && clears==before+1); /* no DMA clear on menu handoff */
    }
    assert(menus==3 && starts==2);
    fixture();file[4]=1;file[5]=64;file[7]=200;
    memset(file+800,11,64000);memset(file+64800,15,64000);memset(file+128800,64,2205);length=sizeof(file);
    soundtime=paintedtime=100;assert(AW_MovieStart());AW_MovieDraw();
    assert(pixels[1]==11 && pixels[64000]==11 && pixels[0]==0xa5 && pixels[64001]==0xa5);
    soundtime=1203;AW_MovieUpdate();AW_MovieDraw();assert(pixels[1]==15 && pixels[64000]==15);
    AW_MovieKey(K_ESCAPE,1);
    memset(card,0,sizeof(card));memcpy(card,"AWT1",4);card[11]=1;card[16]=99;
    memset(card+784,23,64000);card_length=sizeof(card);
    soundtime=paintedtime=100;assert(AW_MovieStart());AW_MovieDraw();
    assert(AW_MoviePalette()[0]==99 && pixels[1]==23 && pixels[64000]==23);
    overlay->value=0;AW_MovieDraw();assert(AW_MoviePalette()[0]==42 && pixels[1]==11);
    overlay->value=1;soundtime=1203;AW_MovieUpdate();AW_MovieDraw();
    assert(AW_MoviePalette()[0]==42 && pixels[1]==15);
    AW_MovieKey(K_ESCAPE,1);card[11]=3;
    assert(AW_MovieStart());assert(AW_MoviePalette()[0]==42);AW_MovieKey(K_ESCAPE,1);
    fixture();file[4]=2;assert(!AW_MovieStart());
    /* Pending debug playback waits for queued DMA audio, then owns the mixer. */
    fixture();sound_started=1;snd_blocked=0;paused=0;soundtime=200;paintedtime=300;
    cmdargc=2;cmdargs[0]="playvid";cmdargs[1]="1";playvid_command();
    assert(AW_MovieActive() && AW_MovieDebugActive() && AW_MovieDebugPending());
    assert(!paused && begins==0 && ends==0 && AW_MoviePalette()==NULL);
    memset(pixels,0x5a,sizeof(pixels));AW_MovieDraw();assert(pixels[1]==0x5a);
    soundtime=250;AW_MovieUpdate();assert(AW_MovieDebugPending() && begins==0 && !paused);
    soundtime=paintedtime=300;AW_MovieUpdate();assert(!AW_MovieDebugPending() && begins==1 && paused && flushes==1);
    soundtime=paintedtime=500;assert(AW_MovieKey(K_ESCAPE,1) && !AW_MovieActive());
    assert(ends==1 && !paused);
    paused=1;soundtime=paintedtime=600;playvid_command();AW_MovieUpdate();
    assert(AW_MovieDebugActive() && !AW_MovieDebugPending() && paused);
    AW_MovieKey(K_ESCAPE,1);assert(!AW_MovieActive() && paused && ends==2);
    paused=0;key_dest=key_console;soundtime=paintedtime=800;playvid_command();AW_MovieUpdate();
    assert(AW_MovieDebugActive() && paused);
    soundtime=3005;AW_MovieUpdate();assert(!AW_MovieActive() && !paused && key_dest==key_console && ends==3);
    key_dest=key_console;soundtime=paintedtime=4000;playvid_command();AW_MovieUpdate();
    assert(AW_MovieDebugActive() && paused && last_media_file);
#ifndef _WIN32
    assert(freopen("/dev/null","rb",last_media_file)==last_media_file);
    AW_MoviePaint(paint,1,4000);assert(AW_MovieActive());
    AW_MovieUpdate();assert(!AW_MovieActive() && !paused && key_dest==key_console && ends==4);
#endif
    /* PlayBink (MWSCRIPT-UNPLACED-ATTACH-62): a script's "MW_Logo.bik" plays that catalogue video over the scene,
     * one at a time, and the scene's input comes back after it; a name the catalogue lacks does nothing */
    if(AW_MovieActive())AW_MovieKey(K_ESCAPE,1);
    key_dest=key_console;sound_started=0;fixture();soundtime=paintedtime=5000;
    assert(!AW_MovieScript("mw_end.bik",1) && !AW_MovieActive());
    assert(!AW_MovieScript(NULL,1));
    forget();
    assert(AW_MovieScript("MW_Logo.bik",1) && AW_MovieDebugActive() && key_dest==key_game);
    /* CUTSCENES-PLAY-73: its start names it, its file and its skip rule; the end names it after the debug line */
    assert(said("PlayBink: video mw_logo starts (intro/video/01.awv; Esc skips).\n") && !said("ended"));
    assert(!AW_MovieScript("MW_Logo.bik",1));
    AW_MovieUpdate();assert(AW_MovieKey(K_ESCAPE,1) && !AW_MovieActive() && key_dest==key_console);
    assert(said("Debug video ended (skipped); returned to the current scene.\n"
                "PlayBink: video mw_logo ended (skipped); the game goes on.\n"));
    /* Esc before it starts (the queued sound still draining): it ends there, said so with its name */
    forget();sound_started=1;snd_blocked=0;soundtime=5000;paintedtime=5100;
    assert(AW_MovieScript("mw_logo.bik",1) && AW_MovieDebugPending());
    assert(AW_MovieKey(K_ESCAPE,1) && !AW_MovieActive() && key_dest==key_console);
    assert(said("Debug video cancelled before playback.\n"
                "PlayBink: video mw_logo ended (cancelled before playback); the game goes on.\n"));
    sound_started=0;
    /* MWSCRIPT-PLAYBINK-SKIP-FLAG-68: PlayBink "MW_Logo.bik" 0 cannot be skipped (OpenMW 0.51 playVideo with
     * allowSkipping false): Esc neither cancels it before it starts nor ends it while it plays; it ends on its own,
     * and the next video (here the debug one) is skippable again */
    key_dest=key_console;fixture();soundtime=paintedtime=6000;forget();
    assert(AW_MovieScript("MW_Logo.bik",0) && AW_MovieDebugActive());
    assert(said("PlayBink: video mw_logo starts (intro/video/01.awv; plays to its end).\n"));
    assert(AW_MovieKey(K_ESCAPE,1) && AW_MovieActive());
    AW_MovieUpdate();assert(AW_MovieKey(K_ESCAPE,1) && AW_MovieKey(K_SPACE,1) && AW_MovieActive());
    soundtime=paintedtime=9000;AW_MovieUpdate();assert(!AW_MovieActive() && key_dest==key_console);
    assert(said("PlayBink: video mw_logo ended (complete); the game goes on.\n"));
    forget();
    soundtime=paintedtime=9500;playvid_command();AW_MovieUpdate();
    assert(AW_MovieDebugActive());AW_MovieKey(K_ESCAPE,1);assert(!AW_MovieActive());
    /* the debug video (dbg playvid) is no script's: its end line only, no PlayBink line */
    assert(said("Debug video ended (skipped)") && !said("PlayBink"));
    /* TITLE-MENU-CREDITS-MISSING-76: the title menu's Credits (aw_menu.c queues aw_title_credits) plays mw_credits
     * from the title menu: not the debug route (the world's frame is not held, the music is not paused and goes on,
     * painted in place of the video's silent sound, its reads kept going), Esc ends it and only Esc (OpenMW 0.51:
     * Escape), and the keys go back to the title menu, no intro and no second title menu queued. Fails on the code
     * before: no aw_title_credits command */
    {
        int before_pauses=pauses,before_menus=menus,before_starts=starts,before_pumps=pumps,before_music=music_samples;
        fixture();paused=0;key_dest=key_menu;soundtime=paintedtime=10000;forget();
        credits_command();
        assert(AW_MovieActive() && !AW_MovieDebugActive() && pauses==before_pauses && !paused);
        assert(said("Credits: video mw_credits starts (intro/video/13.awv; Esc skips).\n"));
        memset(paint,0,sizeof(paint));AW_MoviePaint(paint,16,paintedtime);
        assert(paint[0].left==1234 && music_samples==before_music+16);
        AW_MovieUpdate();assert(pumps==before_pumps+1);
        credits_command();assert(AW_MovieActive());   /* a second press while it plays starts nothing */
        assert(AW_MovieKey(K_SPACE,1) && AW_MovieKey(K_ENTER,1) && AW_MovieKey(K_MOUSE1,1) && AW_MovieActive());
        assert(AW_MovieKey(K_ESCAPE,1) && !AW_MovieActive() && key_dest==key_menu);
        assert(said("Credits: video mw_credits ended (skipped); back to the title menu.\n"));
        assert(menus==before_menus && starts==before_starts && !paused);
        /* to its end on its own */
        forget();soundtime=paintedtime=20000;credits_command();assert(AW_MovieActive());
        soundtime=22205;AW_MovieUpdate();assert(!AW_MovieActive() && key_dest==key_menu);
        assert(said("Credits: video mw_credits ended (complete); back to the title menu.\n") && !said("Intro movie"));
        assert(menus==before_menus && starts==before_starts);
        /* a catalogue without it: said, and the title menu stays */
        forget();catalogue_credits=0;credits_command();
        assert(!AW_MovieActive() && key_dest==key_menu && said("Credits: video mw_credits is absent; the title menu stays.\n"));
        catalogue_credits=1;key_dest=key_console;
    }
    /* A partial-area build (aw_miniwind.c): the startup logo's last frame stays up
     * with "Press ENTER to start" in the console font; only Enter starts the game. */
    {
        static byte font[128*128];int y,left=(320-(int)strlen(AW_MINIWIND_PROMPT)*8)/2,before=clears;
        paused=0;sound_started=0;key_dest=key_game;
        miniwind_file=1;AW_MiniwindInit();assert(AW_MiniwindActive());
        for(y=0;y<8;y++)font[('P'>>4)*1024+('P'&15)*8+y*128]=1; /* the left column of 'P' */
        draw_chars=font;
        fixture();file[32+9*3]=file[32+9*3+1]=file[32+9*3+2]=250; /* the stream palette's brightest entry */
        vid.buffer=pixels+1;vid.width=320;vid.height=200;vid.rowbytes=320;
        soundtime=paintedtime=100;AW_MovieStartup();assert(AW_MovieActive());
        /* Space (and Esc) skip only to the held screen: the last frame and the prompt */
        assert(AW_MovieKey(K_SPACE,1) && AW_MovieActive() && quick_starts==0);
        memset(pixels,0xa5,sizeof(pixels));AW_MovieDraw();
        assert(pixels[1]==7 && pixels[64000]==7 && pixels[0]==0xa5 && pixels[64001]==0xa5);
        for(y=0;y<8;y++){
            assert(pixels[1+(AW_MINIWIND_PROMPT_Y+y)*320+left]==9);
            assert(pixels[1+(AW_MINIWIND_PROMPT_Y+y)*320+left+1]==7);
        }
        assert(pixels[1+(AW_MINIWIND_PROMPT_Y-1)*320+left]==7 && pixels[1+(AW_MINIWIND_PROMPT_Y+8)*320+left]==7);
        /* it waits: time passing, Esc, Space and other keys keep it up */
        soundtime=99999;AW_MovieUpdate();assert(AW_MovieActive());
        assert(AW_MovieKey(K_ESCAPE,1) && AW_MovieKey(K_SPACE,1) && AW_MovieKey('x',1) && AW_MovieActive());
        assert(AW_MovieKey(K_ENTER,0) && AW_MovieActive() && quick_starts==0);
        /* Enter: the quick start, no main menu */
        assert(AW_MovieKey(K_ENTER,1) && !AW_MovieActive() && quick_starts==1 && menus==3 && clears==before+1);
        /* the stream completing holds the screen too */
        soundtime=paintedtime=5000;AW_MovieStartup();soundtime=7205;AW_MovieUpdate();
        assert(AW_MovieActive() && quick_starts==1);
        memset(pixels,0xa5,sizeof(pixels));AW_MovieDraw();
        assert(pixels[1]==7 && pixels[1+AW_MINIWIND_PROMPT_Y*320+left]==9);
        assert(AW_MovieKey(K_ENTER,1) && !AW_MovieActive() && quick_starts==2);
        /* Enter during the fade starts at once */
        soundtime=paintedtime=9000;AW_MovieStartup();
        assert(AW_MovieKey(K_ENTER,1) && !AW_MovieActive() && quick_starts==3);
        /* the ship-opening movie (branding 0) is unchanged: Esc still skips it */
        fixture();soundtime=paintedtime=100;assert(AW_MovieStart());
        assert(AW_MovieKey(K_ESCAPE,1) && !AW_MovieActive() && quick_starts==3);
        /* no console font: the held screen still works, without the prompt */
        draw_chars=NULL;soundtime=paintedtime=100;AW_MovieStartup();AW_MovieKey(K_ESCAPE,1);
        memset(pixels,0xa5,sizeof(pixels));AW_MovieDraw();assert(pixels[1+AW_MINIWIND_PROMPT_Y*320+left]==7);
        assert(AW_MovieKey(K_ENTER,1) && quick_starts==4);
    }
    puts("movie headers, PCM, frame clock, bounds, EOF, Esc, debug command, drained start, completion/error return, music pause restore and the MiniWind Enter screen passed");return 0;
}
