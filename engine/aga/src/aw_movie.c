/* SPDX-License-Identifier: GPL-2.0-or-later
 * AWV1: desktop-decoded indexed video and mono PCM. No Bink decoder on Amiga.
 * 160x100 or 320x200 at 10 fps; one frame and a 4 KiB audio cache.
 */
#include "quakedef.h"
#include "sound.h"
#include "aw_miniwind.h"
#include "aw_testbox.h"
#include "aw_tryalloc.h"
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
#include "aw_remote.h"
#endif
/* CHIM's extra-memory step (chim_world.c sets it; NULL without CHIM): op 0
 * measures and takes the memory, 1 fills the notice's two lines (1: shown),
 * 2 skips it for this start (1: done), 3 ends the notice. */
int (*aw_chim_memory)(int op,char *first,char *second,int size);
/* Fast RAM under the safe minimum (sys_amiga.c Sys_FastRamNote, RAM-REQUIREMENT-32MB-48):
 * the note's rows, '\n' between them, drawn on the startup logo; empty with enough RAM. */
char aw_fast_ram_screen[256];
#define MAX_PIXELS 64000
#define RATE 11025
#define DATA_START 800
extern int soundtime;
extern byte *draw_chars; /* the console font (draw.c) */
typedef struct {byte palette[768],frame[MAX_PIXELS];signed char pcm[4096];} movie_buffers_t;
static movie_buffers_t *buffers;
/* A single optional host-rasterized opening quote. No text/owned pixels in source. */
static byte *opening_card;
static long card_first,card_end;
static cvar_t intro_text_overlay={"aw_intro_text_overlay","1",true};
static void playvid(void);
static void startup_continue(void);
static void title_credits(void);
void AW_MovieInit(void){
    Cvar_RegisterVariable(&intro_text_overlay);Cmd_AddCommand("playvid",playvid);Cmd_AddCommand("aw_startup_continue",startup_continue);
    Cmd_AddCommand("aw_title_credits",title_credits);   /* the title menu's Credits row (aw_menu.c) */
}
static FILE *video,*audio;
static long frames,samples,audio_start,clock_start,shown,pcm_start,pcm_count;
static int broken,branding,width,height,pixels;
static int debug_return_dest,debug_music_paused,debug_pending,debug_drain_until;
/* A partial-area build's startup screen (aw_miniwind.c) holds the logo
 * stream's last frame with a console-font prompt until Enter. */
static int holding;static byte prompt_colour;
static long pictures,dropped;
static double started;
/* MWSCRIPT-PLAYBINK-SKIP-FLAG-68: a script's PlayBink whose second argument is 0 cannot be skipped (OpenMW 0.51
 * WindowManager::playVideo installs no key handler then): no key ends or cancels it, it plays to its end. Every start
 * clears it (start_movie), so the startup logo and the debug video stay skippable. */
static int script_no_skip;
/* CUTSCENES-PLAY-73: the catalogue name of the video a script's PlayBink plays now (empty for the other videos), so
 * its start and its end are each one console line that names it ("PlayBink: video mw_end starts", "... ended"): a
 * playtest waits for that one video, not for any debug video. Every start clears it (start_movie). */
static char script_name[32];
/* The title menu's Credits (branding 3, TITLE-MENU-CREDITS-MISSING-76): where the keys go back to at its end. */
static int credits_return_dest;
/* The Fast RAM warning box before the startup logo (draw_ram_warning): up, shown once, its time to go on. */
static int ram_warning,ram_warning_shown;
static double ram_warning_until;
static void draw_ram_warning(void);
static void ram_warning_done(void);
static unsigned long be32(byte *p){return ((unsigned long)p[0]<<24)|((unsigned long)p[1]<<16)|((unsigned long)p[2]<<8)|p[3];}
static void close_movie(void){
    debug_pending=holding=0;
    if(video)fclose(video);
    if(audio)fclose(audio);
    video=audio=NULL;
    if(buffers)free(buffers);
    buffers=NULL;
    if(opening_card)free(opening_card);
    opening_card=NULL;
}
int AW_MovieActive(void){return buffers!=NULL || ram_warning;}
int AW_MovieDebugActive(void){return debug_pending || (buffers!=NULL && branding==2);}
int AW_MovieDebugPending(void){return debug_pending;}
static int card_visible(void){return buffers && !debug_pending && opening_card && intro_text_overlay.value && shown>=card_first && shown<card_end;}
byte *AW_MoviePalette(void){return card_visible()?opening_card:(buffers && !debug_pending?buffers->palette:NULL);}
static void load_opening_card(void){
    FILE *f=NULL;byte h[16];long n;
    n=COM_FOpenFile("intro/opening.awt",&f);if(!f)return;
    if(n!=16+768+MAX_PIXELS || fread(h,1,16,f)!=16 || memcmp(h,"AWT1",4))goto done;
    card_first=be32(h+4);card_end=be32(h+8);
    if(card_first<0 || card_end<=card_first || card_end>frames || be32(h+12))goto done;
    opening_card=AW_TryMalloc(768+MAX_PIXELS);
    if(opening_card && fread(opening_card,1,768+MAX_PIXELS,f)!=768+MAX_PIXELS){free(opening_card);opening_card=NULL;}
done:
    fclose(f);
}
static void finish(const char *why){
    Con_Printf("Movie profile: %ld ms, %ld pictures, %ld skipped pictures.\n",
        (long)((Sys_FloatTime()-started)*1000),pictures,dropped);
    close_movie();
    if(branding==2){
        IN_AWClearButtons();Key_ClearStates();
        key_dest=debug_return_dest;
        S_MovieAudioEnd();
        if(debug_music_paused)CDAudio_Pause();else CDAudio_Resume();
        V_UpdatePalette();
        Con_Printf("Debug video ended (%s); returned to the current scene.\n",why);
        if(script_name[0])Con_Printf("PlayBink: video %s ended (%s); the game goes on.\n",script_name,why);
        script_name[0]=0;
        return;
    }
    if(branding==3){
        /* the Credits: the title menu again, its music still on (title_credits) */
        IN_AWClearButtons();Key_ClearStates();
        key_dest=credits_return_dest;
        V_UpdatePalette();
        Con_Printf("Credits: video mw_credits ended (%s); back to the title menu.\n",why);
        return;
    }
    if(!branding)S_StopAllSounds(true);
    if(branding==1 && aw_chim_memory)aw_chim_memory(3,NULL,NULL,0);
    IN_AWClearButtons();
    /* After the logo: the main menu, or a partial-area build's quick start (aw_miniwind.c). */
    /* A map started while the logo played (from the console, or a test drive's remote command)
     * stays in play: the title menu or a quick start would cover or replace it
     * (SMOKE-PASSES-WITHOUT-MAP-36). */
    if(branding==1){if(!sv.active)Cbuf_AddText((char *)AW_MiniwindAfterLogo());}else AW_IntroBegin();
    /* Con_Printf may refresh a disconnected client's screen. Select the
     * intro loading style before that refresh can request normal artwork. */
    Con_Printf("Intro movie: %s.\n",why);
}
/* The startup logo of a partial-area build waits for Enter: its stream ends
 * on the fully visible screen (tools/prepare_logo.py prompt_top), which stays
 * up with AW_MINIWIND_PROMPT under the game-font lines; Enter starts the game
 * (the quick start, aw_scene.c). Esc and Space only skip to that screen. */
static int held_screen(void){return branding==1 && AW_MiniwindActive();}
static void hold(const char *why){
    long last=frames-1,luma,top=-1;int i;
    if(shown!=last){
        if(fseek(video,DATA_START+last*pixels,SEEK_SET) || fread(buffers->frame,1,pixels,video)!=(size_t)pixels){
            finish("video read error");return;
        }
        shown=last;pictures++;
    }
    /* The prompt's colour: the brightest entry of the stream's own palette. */
    for(i=0;i<256;i++){
        luma=buffers->palette[i*3]*299L+buffers->palette[i*3+1]*587L+buffers->palette[i*3+2]*114L;
        if(luma>top){top=luma;prompt_colour=(byte)i;}
    }
    if(video)fclose(video);
    if(audio)fclose(audio);
    video=audio=NULL;holding=1;
    Con_Printf("Startup screen (%s): %s.\n",why,AW_MINIWIND_PROMPT);
}
/* One centred line in the console font at row top (at most 40 characters). */
static void draw_line(const char *s,int top,byte colour){
    int n=(int)strlen(s),left,c,x,y;byte *glyph,*row;
    if(!draw_chars || top<0 || top+8>(int)vid.height)return;
    if(n>40)n=40;
    left=(320-n*8)/2;
    for(c=0;c<n;c++){
        glyph=draw_chars+(((unsigned char)s[c]>>4)<<10)+(((unsigned char)s[c]&15)<<3);
        for(y=0;y<8;y++){
            row=vid.buffer+(top+y)*vid.rowbytes+left+c*8;
            for(x=0;x<8;x++)if(glyph[y*128+x])row[x]=colour;
        }
    }
}
static void draw_prompt(void){draw_line(AW_MINIWIND_PROMPT,AW_MINIWIND_PROMPT_Y,prompt_colour);}
/* The extra-memory notice (chim_world.c Chim_MemoryNotice) over the top rows of
 * the startup logo, in the brightest colour of the stream's palette; M skips
 * the extra memory for this start (AW_MovieKey). It never waits for a key. */
static void draw_memory_notice(void){
    char first[48],second[48],row[48];long luma,top=-1;int i,n,extra,y=4;byte colour=0;const char *p;
    if(branding!=1)return;
    extra=aw_chim_memory && aw_chim_memory(1,first,second,sizeof(first));
    /* after the Fast RAM warning box the same news is not said again over the logo (RAM-WARNING-BOX-52: at 16 MB
     * it ran across the logo's top rows) */
    if(!extra && (!aw_fast_ram_screen[0] || ram_warning_shown))return;
    for(i=0;i<256;i++){
        luma=buffers->palette[i*3]*299L+buffers->palette[i*3+1]*587L+buffers->palette[i*3+2]*114L;
        if(luma>top){top=luma;colour=(byte)i;}
    }
    if(extra){draw_line(first,4,colour);draw_line(second,14,colour);y=26;}
    /* The Fast RAM note under it, one row per '\n' (never waits for a key). */
    for(p=ram_warning_shown?"":aw_fast_ram_screen;*p;y+=10){
        for(n=0;p[n] && p[n]!='\n' && n<(int)sizeof(row)-1;n++)row[n]=p[n];
        row[n]=0;draw_line(row,y,colour);
        p+=n;while(*p && *p!='\n')p++;
        if(*p)p++;
    }
}
static int start_movie(char *path,int brand){
    byte h[32];long size,audio_size,expected;int i;
    close_movie();
    script_no_skip=0;script_name[0]=0;
    branding=brand;size=COM_FOpenFile(path,&video);
    if(!video){
        /* A quick test build without videos says so instead (aw_excluded.c). */
        if(brand==1 || !AW_ContentExcludedSay("video",brand==2))Con_Printf("Video not found; skipping optional movie.\n");
        return 0;
    }
    if(fread(h,1,32,video)!=32 || memcmp(h,"AWV1",4) ||
       h[8] || h[9]!=10 || h[10]!=43 || h[11]!=17)goto invalid;
    width=h[4]*256+h[5];height=h[6]*256+h[7];
    if(!((width==160 && height==100) || (width==320 && height==200)))goto invalid;
    pixels=width*height;
    for(i=20;i<32;i++)if(h[i])goto invalid;
    frames=be32(h+12);samples=be32(h+16);
    if(frames<1 || frames>18000 || samples!=(frames*RATE+9)/10)goto invalid;
    expected=DATA_START+frames*pixels+samples;
    if(size!=expected || !shm || shm->speed!=RATE)goto invalid;
    buffers=AW_TryMalloc(sizeof(*buffers));if(!buffers)goto invalid;
    if(fread(buffers->palette,1,768,video)!=768 || fread(buffers->frame,1,pixels,video)!=(size_t)pixels)goto invalid;
    audio_size=COM_FOpenFile(path,&audio);
    audio_start=DATA_START+frames*pixels;
    if(!audio || audio_size!=expected || fseek(audio,audio_start,SEEK_SET))goto invalid;
    if(branding!=2)S_StopAllSounds(true);
    /* No title music under the streaming startup logo: both read the disk and
     * the music crackled. The main menu starts it once the logo is done. */
    if(branding==0){CDAudio_Pause();load_opening_card();}
    else if(branding==2){debug_pending=1;debug_drain_until=paintedtime;}
    clock_start=paintedtime;
    shown=0;pcm_start=pcm_count=0;broken=0;pictures=1;dropped=0;started=Sys_FloatTime();
    if(branding!=2)Con_Printf("Video: %ld frames; %s.\n",frames,held_screen()?"Enter starts":
        branding==1?"Space/Enter/Esc skips":"Esc skips");
    return 1;
invalid:
    close_movie();Con_Printf("Video invalid or unavailable; skipping optional movie.\n");return 0;
}
/* New Game's intro; its start line names the video as the script videos' and the Credits' do (CUTSCENES-PLAY-73), and
 * "Intro movie: complete." or "skipped." ends it (finish above). */
int AW_MovieStart(void){
    if(!start_movie("intro/mw_intro.awv",0))return 0;
    Con_Printf("Intro movie: video mw_intro starts (intro/mw_intro.awv; Esc skips).\n");
    return 1;
}
void AW_MovieStartup(void){
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
    /* the start-up configuration has run: a serial debug level it set is not used (aw_serial_amiga.h START-UP) */
    AW_SerialStartupDone();
#endif
    /* Extra Fast RAM: measured once, after config.cfg (chim_world.c); one console line. */
    if(aw_chim_memory)aw_chim_memory(0,NULL,NULL,0);
    /* A quick test build names what it left out, once, at startup (aw_excluded.c). */
    AW_ContentExcludedStartup();
    IN_AWClearButtons();key_dest=key_game;
    /* A test drive's AWTEST:test.cfg runs first, then aw_startup_continue (aw_testbox.c). */
    if(AW_TestBootExec())return;
    startup_continue();
}
/* Under the 32 MB Fast RAM minimum (RAM-WARNING-BOX-52; the maintainer, 26 October 2026, word for word): a
 * message box before the startup logo, the text centered; ENTER, Space or Esc goes on, or it goes on by itself
 * after RAM_WARNING_SECONDS (never a block). Only where the logo is shown: a test start skips both. */
#define RAM_WARNING_TITLE "WARNING"
#define RAM_WARNING_TEXT "AmiWind requires at least 32MB of Fast RAM to run properly. Less than 32MB of Fast RAM " \
    "was detected. This will mean that parts of the game will run incorrectly or not at all."
#define RAM_WARNING_SECONDS 5
static void startup_logo(void){
    if(!start_movie("intro/amiwind.awv",1))Cbuf_AddText((char *)AW_MiniwindAfterLogo());
}
/* dbg completegamerestart skipintro (aw_loadfail.c, OPENING-PLAYED-FROM-RESTART-75): a movie that plays now (the
 * startup logo, the intro, a debug or script video) or the Fast RAM box closes without its end's action (the logo's
 * main menu, the intro's New Game, the debug video's return), since the restart starts the new game itself */
void AW_MovieCancel(void){
    int debug=buffers!=NULL && branding==2 && !debug_pending;   /* its sound began (AW_MovieUpdate) */
    if(!AW_MovieActive())return;
    close_movie();ram_warning=0;holding=0;script_no_skip=0;
    if(debug)S_MovieAudioEnd();
    IN_AWClearButtons();Key_ClearStates();
    Con_Printf("Movie: closed for a complete restart.\n");
    if(script_name[0])Con_Printf("PlayBink: video %s closed for a complete restart.\n",script_name);
    script_name[0]=0;
}
/* dbg restartgame (aw_scene.c): the logo again, then the main menu, as at boot (no Fast RAM box a second time). */
void AW_MovieRestartLogo(void){
    close_movie();ram_warning=0;holding=0;IN_AWClearButtons();Key_ClearStates();key_dest=key_game;
    startup_logo();
}
static void ram_warning_done(void){
    ram_warning=0;IN_AWClearButtons();Key_ClearStates();
    Con_Printf("Fast RAM warning: continued.\n");
    startup_logo();
}
static void draw_ram_warning(void){
    char line[128];const char *p;int lines=0,lh,w,h,x,y,i,gold,text;
    if(!vid.buffer)return;
    /* black around the box: index 0 of the game palette is not black (the 16 MB still showed parchment) */
    i=AW_UIColor(0,0,0);
    for(y=0;y<(int)vid.height;y++)memset(vid.buffer+y*vid.rowbytes,i,vid.width);
    lh=AW_UIHeight();if(lh<8)lh=8;
    w=vid.width-16<300?vid.width-16:300;
    for(p=RAM_WARNING_TEXT;*p && lines<12;lines++)p=AW_UILine(p,w-16,line,sizeof(line));
    h=8+lh+6+lines*lh+8;
    x=(vid.width-w)/2;y=(vid.height-h)/2;
    gold=AW_UIColor(223,199,144);text=AW_UIColor(200,184,150);
    AW_UIBox(x,y,w,h);
    AW_UITextBox(x,y+8,w,lh,RAM_WARNING_TITLE,gold);
    for(i=0,p=RAM_WARNING_TEXT;*p && i<lines;i++){
        p=AW_UILine(p,w-16,line,sizeof(line));
        AW_UITextBox(x+8,y+8+lh+6+i*lh,w-16,lh,line,text);
    }
}
/* The startup logo, unless a test start-up option or test.cfg already chose (aw_testbox.c). */
static void startup_continue(void){
    if(AW_TestBootSkipLogo()){if(aw_chim_memory)aw_chim_memory(3,NULL,NULL,0);return;}
    if(aw_fast_ram_screen[0] && !ram_warning_shown){
        ram_warning=ram_warning_shown=1;ram_warning_until=Sys_FloatTime()+RAM_WARNING_SECONDS;
        Con_Printf("Fast RAM warning: under 32 MB; ENTER goes on (or %d s).\n",RAM_WARNING_SECONDS);
        return;
    }
    startup_logo();
}
static int catalogue_path(char *request,char *out,int capacity){
    FILE *f=NULL;char line[128],name[32],file[64],expected[64];int size,id,n,previous=0,wanted=-1,i,numeric=1;
    if(!request || !*request)return 0;
    for(i=0;request[i];i++)if(request[i]<'0'||request[i]>'9'){numeric=0;break;}
    if(numeric){wanted=0;for(i=0;request[i];i++){wanted=wanted*10+request[i]-'0';if(wanted>17)return 0;}if(wanted<1)return 0;}
    size=COM_FOpenFile("intro/videos.awl",&f);
    if(!f || size<6 || size>4096){if(f)fclose(f);return 0;}
    if(!fgets(line,sizeof(line),f) || strcmp(line,"AWVC1\n")){fclose(f);return 0;}
    while(fgets(line,sizeof(line),f)){
        n=-1;
        if(Q_sscanf(line,"%d %31s %63s%n",&id,name,file,&n)!=3 || n<0 || line[n]!='\n' || line[n+1])goto bad;
        if(id<1 || id>17 || id<=previous)goto bad;
        for(i=0;name[i];i++)if(!((name[i]>='a'&&name[i]<='z')||(name[i]>='0'&&name[i]<='9')||name[i]=='_'))goto bad;
        if(id==15)strcpy(expected,"intro/mw_intro.awv");
        else {strcpy(expected,"intro/video/00.awv");expected[12]='0'+id/10;expected[13]='0'+id%10;}
        if(strcmp(file,expected))goto bad;
        if((numeric && id==wanted) || (!numeric && !Q_strcasecmp(request,name))){
            if(strlen(file)+1>(size_t)capacity)goto bad;
            strcpy(out,file);
        }
        previous=id;
    }
    if(ferror(f))goto bad;
    fclose(f);return out[0]!=0;
bad:
    fclose(f);out[0]=0;return 0;
}
static void playvid(void){
    char path[64];
    if(Cmd_Argc()!=2){Con_Printf("Usage: debug playvid <1..17 / 01..17 / catalogue name>\n");return;}
    path[0]=0;
    if(!catalogue_path(Cmd_Argv(1),path,sizeof(path))){
        if(!AW_ContentExcludedSay("video",1))Con_Printf("Video is absent or the optional catalogue is invalid.\n");
        return;
    }
    debug_return_dest=key_dest;
    if(!start_movie(path,2))return;
    IN_AWClearButtons();Key_ClearStates();key_dest=key_game;
}
/* The title menu's Credits row (TITLE-MENU-CREDITS-MISSING-76; aw_menu.c queues aw_title_credits): the original's
 * Credits button plays mw_credits from the title menu, with no game behind it (OpenMW 0.51 mainmenu.cpp: playVideo
 * "mw_credits.bik" with skipping allowed, the button shown only with no game). The title music goes on under it: the
 * video has no sound of its own (docs/MEDIA_MISSING_REFERENCES.md), and OpenMW pauses the other sounds only for a video
 * with an audio stream. Esc ends it (OpenMW: Escape); at its end, or when it is absent, the title menu is there. */
static void title_credits(void){
    char name[]="mw_credits",path[64];
    if(buffers || ram_warning)return;
    path[0]=0;
    if(!catalogue_path(name,path,sizeof(path))){
        if(!AW_ContentExcludedSay("video",1))Con_Printf("Credits: video mw_credits is absent; the title menu stays.\n");
        return;
    }
    credits_return_dest=key_dest;
    if(!start_movie(path,3))return;
    IN_AWClearButtons();Key_ClearStates();
    Con_Printf("Credits: video mw_credits starts (%s; Esc skips).\n",path);
}
/* PlayBink FILE (MWSCRIPT-UNPLACED-ATTACH-62; OpenMW 0.51 miscextensions.cpp OpPlayBink): the video of that catalogue
 * name (the file name less its extension, "mw_end.bik" -> mw_end) plays over the scene as the debug video does, and
 * the scene goes on after it; absent (a build without videos, a name the catalogue lacks): said once, 0. SKIP is the
 * script's second argument: 0 = it plays to its end, no key skips it (MWSCRIPT-PLAYBINK-SKIP-FLAG-68). Its start and
 * its end are each one line that names the video (CUTSCENES-PLAY-73: "PlayBink: video NAME starts (PATH; Esc
 * skips)" here, "PlayBink: video NAME ended (WHY); the game goes on." after the debug video's own end line). */
int AW_MovieScript(const char *file,int skip){
    char name[32],path[64];int i;
    if(!file)return 0;
    for(i=0;file[i] && file[i]!='.' && i<31;i++)name[i]=(char)(file[i]>='A' && file[i]<='Z'?file[i]+32:file[i]);
    name[i]=0;path[0]=0;
    if(!name[0] || buffers || !catalogue_path(name,path,sizeof(path))){
        if(!AW_ContentExcludedSay("video",1))Con_Printf("PlayBink: video %s is absent; the script goes on.\n",name);
        return 0;
    }
    debug_return_dest=key_dest;
    if(!start_movie(path,2))return 0;
    script_no_skip=!skip;
    strcpy(script_name,name);
    IN_AWClearButtons();Key_ClearStates();key_dest=key_game;
    Con_Printf("PlayBink: video %s starts (%s; %s).\n",name,path,skip?"Esc skips":"plays to its end");
    return 1;
}
void AW_MovieUpdate(void){
    long position,frame;
    if(ram_warning){if(Sys_FloatTime()>=ram_warning_until)ram_warning_done();return;}
    if(!buffers)return;
    if(debug_pending){
        if(sound_started && shm && snd_blocked<=0 && soundtime<debug_drain_until)return;
        if(sound_started && shm && snd_blocked<=0){if(soundtime>paintedtime)paintedtime=soundtime;S_ClearBuffer();clock_start=soundtime;}
        else clock_start=paintedtime;
        S_MovieAudioBegin();debug_music_paused=CDAudio_IsPaused();CDAudio_Pause();
        shown=0;pcm_start=pcm_count=0;broken=0;pictures=1;dropped=0;started=Sys_FloatTime();
        debug_pending=0;Con_Printf(script_no_skip?"Video: %ld frames; plays to its end.\n":"Video: %ld frames; Esc skips.\n",frames);return;
    }
    if(holding)return;
    if(branding==3)AW_MusicLoadPump();   /* the title music's reads go on (the frame's own CDAudio_Update waits) */
    if(broken){finish("read error");return;}
    position=soundtime-clock_start;if(position<0)position=0;
    if(position>=samples){if(held_screen())hold("complete");else finish("complete");return;}
    frame=position*10/RATE;
    if(frame==shown)return;
    if(frame>=frames)frame=frames-1;
    /* Drop late pictures without delaying the narration. Seek only on skips. */
    if((frame!=shown+1 && fseek(video,DATA_START+frame*pixels,SEEK_SET)) ||
       fread(buffers->frame,1,pixels,video)!=(size_t)pixels){finish("video read error");return;}
    if(frame>shown+1)dropped+=frame-shown-1;
    pictures++;shown=frame;
}
void AW_MoviePaint(portable_samplepair_t *dst,int count,int first_sample){
    long position=first_sample-clock_start,take;int i,gain=(int)(volume.value*256);
    if(!buffers || broken || debug_pending)return;
    if(branding==1 || branding==3){AW_MusicPaint(dst,count);return;}   /* the logo, the Credits: the music */
    while(count>0 && position<samples){
        if(position<0){dst++;position++;count--;continue;}
        if(position<pcm_start || position>=pcm_start+pcm_count){
            pcm_start=position;pcm_count=samples-position;if(pcm_count>4096)pcm_count=4096;
            if(fseek(audio,audio_start+position,SEEK_SET) || fread(buffers->pcm,1,pcm_count,audio)!=(size_t)pcm_count){broken=1;return;}
        }
        take=pcm_start+pcm_count-position;if(take>count)take=count;
        for(i=0;i<take;i++){int value=buffers->pcm[position-pcm_start+i]*gain;dst[i].left+=value;dst[i].right+=value;}
        position+=take;dst+=take;count-=take;
    }
}
void AW_MovieDraw(void){
    int x,y;byte *row,*src;
    if(ram_warning){draw_ram_warning();return;}
    if(!buffers || debug_pending || !vid.buffer || vid.width!=320 || vid.height!=200)return;
    for(y=0;y<200;y++){
        row=vid.buffer+y*vid.rowbytes;
        if(card_visible()){memcpy(row,opening_card+768+y*320,320);continue;}
        src=buffers->frame+(y*height/200)*width;
        if(width==320)memcpy(row,src,320);
        else for(x=0;x<160;x++)row[x*2]=row[x*2+1]=src[x];
    }
    if(holding)draw_prompt();
    draw_memory_notice();
}
int AW_MovieKey(int key,int down){
    if(ram_warning){
        if(down && (key==K_ENTER || key==K_SPACE || key==K_ESCAPE || key==K_MOUSE1))ram_warning_done();
        return 1;
    }
    if(!buffers)return 0;
    if(script_no_skip)return 1;   /* a script's PlayBink with 0: no key ends it (MWSCRIPT-PLAYBINK-SKIP-FLAG-68) */
    if(debug_pending && down && key==K_ESCAPE){
        close_movie();IN_AWClearButtons();Key_ClearStates();key_dest=debug_return_dest;V_UpdatePalette();
        Con_Printf("Debug video cancelled before playback.\n");
        if(script_name[0])Con_Printf("PlayBink: video %s ended (cancelled before playback); the game goes on.\n",script_name);
        script_name[0]=0;return 1;
    }
    /* M on the startup logo: no extra memory for this start (the notice's key). */
    if(down && branding==1 && (key=='m' || key=='M') && aw_chim_memory && aw_chim_memory(2,NULL,NULL,0))return 1;
    if(held_screen()){
        /* A test build: the console key leaves the startup screen for the main menu
         * with the console open (the harness types at once). */
        if(down && (key=='`' || key==K_F10)){
            close_movie();IN_AWClearButtons();Key_ClearStates();
            Cbuf_AddText("aw_main_menu\naw_console_fullscreen\n");Con_Printf("Startup screen: console.\n");
            return 1;
        }
        if(down && key==K_ENTER)finish("started");
        else if(down && !holding && (key==K_ESCAPE || key==K_SPACE))hold("skipped");
        return 1;
    }
    if(down && (key==K_ESCAPE || (branding==1 && (key==K_ENTER || key==K_SPACE))))finish("skipped");
    return 1;
}
