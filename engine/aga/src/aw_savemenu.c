/* SPDX-License-Identifier: GPL-2.0-or-later
 * The Save game and Load game lists (aw_save.h AW_SaveMenu*).
 * SAVE-SLOT-TITLES-SHOWN-77 (aw_savelist.h): every row shows its slot and title ("Manual 1: Before the talk"; a save
 * without a typed title: the default, its character, place and game time; "Empty" for an empty slot) and under it the
 * character and level, the place and the game time. The rows are read when the list opens and after every save, from
 * each file's first bytes only (aw_save.c AW_SaveSlotSummary); the selected row's health and day are on the info line.
 * Choosing a manual slot in the save list asks for its title in the row itself, offered as the slot's own title, else
 * the default (the game now): the first typed character replaces it and the first Backspace clears it, Enter saves (an
 * offer left as it was saves no title: the list then shows the default made from the save's own head), Esc goes back.
 * A slot that holds anything asks before it is written over, with the new title shown: a save, a damaged file, or one
 * that could not be read now (no memory for its head, a disk error: it may hold a save, so it is never taken as free).
 * The load list asks about the save that will load: the selected slot is read whole first (aw_save.c
 * AW_SaveSlotCheck, the load's own choice), because the rows come from the heads and a newer generation whose body is
 * damaged has a good head while the load takes the one before it; the question then names that one and says why, and
 * a save that changed between the question and the yes is asked about again (AW_SaveReadChecked), never loaded unasked.
 * OpenMW 0.53 mwgui/savegamedialog.cpp, read, not copied: the list shows each save's description, a slot chosen in save
 * mode fills the name field with its description, the details name the cell, the level, the day and the time.
 * Cost: the rows (21 of slot_row_t, 172 bytes each on the host, static: 3,612 bytes) replace the descriptions (21 of 96
 * bytes); opening reads at most 2,936 bytes of each generation's file (5 slots in the save list, 21 in the load list),
 * never a whole save; Enter on a load row reads that one slot whole once, as its load does.
 * SAVEGAME-ANY-DRIVE-77 (aw_savedisk.h): the drive key (DISK_KEY, named as the window takes it) opens a path field,
 * "DF0:" to start: Backspace edits it, Del clears it, Esc goes back to the slots. In the load list Enter asks first and
 * loads the file as a new character; in the save list (only while aw_save_disk_writes is on) it writes a copy under a
 * new name. A path one character past the field is never cut to a shorter one: Enter waits for Backspace or Del. */
#include "quakedef.h"
#include "aw_save.h"
#include "aw_savedisk.h"
#include "aw_savelist.h"
#include "aw_saveslot.h"
#include "aw_textdef.h"
#include "aw_maps.h"
#include "aw_world.h"
#include "aw_clock.h"
#include "aw_questbook.h"
#include "aw_state.h"
/* PROMPT-KEYS-BOUND-75: the question's own keys; its key line names them by these codes */
#define CONFIRM_YES_KEY 'y'
#define CONFIRM_NO_KEY 'n'
#define DISK_KEY 'f'
/* the path field: open; one key past its room was refused (until Backspace or Del); the path */
static int disk,disk_overflow;
static char disk_name[MAX_OSPATH];
/* the layout at the 320x200 screen, inside the box's frame (2 to 197, its edge 4 pixels): the title in the menu's font
 * (19 rows: the tallest of aw_ui_font 12, 14 and 16), five rows of two lines in the small font (14 rows each, gfx/
 * book12.awf: the title line, then the facts), the info line and the key line */
#define TITLE_Y 6
#define TITLE_H 19
#define ROWS_SHOWN 5
#define ROW_Y 25
#define ROW_H 28
#define FACTS_DY 14
#define ROW_X 14
#define ROW_W 292
#define INFO_Y 166
#define KEYS_Y 180
typedef struct {
    unsigned char state;              /* AW_SLOT_* */
    unsigned char other;              /* a save of other game data that loads migrated */
    unsigned char fallback;           /* the load list's check found another generation than the head (the newer one
                                         does not load): the row shows the one that loads */
    char title[AW_SAVE_TITLE_BYTES];  /* its typed title, "" none */
    char name[32];                    /* the character */
    char place[64];                   /* the place's name, "" not known */
    char date[24];                    /* the game time, "18 Last Seed 5 a.m.", "" not known */
    int level,day;                    /* the day: days since the start + 1, 0 not known */
    short health,health_max;
} slot_row_t;
static int active,load_mode,profile_count,profile_at,row,confirm;
/* the load question was asked again: the save changed between the question and the yes */
static int asked_again;
/* the save the load question is about, as the slot's whole read found it (its file, generation, length and checksum):
 * the yes loads that save only (AW_SaveReadChecked) */
static aw_save_head_t asked;
/* the title field: open; its text as offered, not typed in yet; the offer the default (OFFER, "character, place,
 * time", longer than a title may be: left as it is, the save gets no title and the list shows the same default made
 * from its head) or the slot's own title (in TYPED) */
static int typing,fresh,offered;
static uint32_t profiles[32];
static char names[32][32],notice[80],typed[AW_SAVE_TITLE_BYTES],offer[96];
static slot_row_t rows[AW_SAVE_SLOTS];
/* SAVE-INSIDE-SCRIPT-STEP-66: AW_SaveWrite returned 2, the save waits for the settled frame (aw_save.h aw_save_busy) */
#define QUEUED "Save queued: written when the script step ends."
/* PAUSE-MENU-CONTINUE-CONFIRM-68: loading over a running game asks the original's own question (sMessage1, read from
 * view/settings.txt when the confirmation opens; the original's English when the image does not carry it) */
#define LOAD_OVER_GAME "Do you want to Load a save game and lose your current game?"
const char *AW_UIGameText(const char *key,const char *fallback,char *out,int size);   /* aw_ui.c */
static char load_question[96];
/* a key as the keyboard gives it with Shift held (keys.c's shift table, as the console's and the potion name's) */
extern int shift_down,keyshift[256];
static int typed_key(int k){return shift_down && k>=0 && k<256?keyshift[k]:k;}
static int slot_count(void){return load_mode?AW_SAVE_SLOTS:AW_SAVE_AUTOSAVE_FIRST;}
/* the place's name for a save list row: outdoors the original's name of the cell there, else its region's (OpenMW
 * World::getCellName, as the map's title: aw_world.c AW_CellNameAt), else the land; a room, a town or a district by the
 * map's title */
static void place_of(const char *scene,const float *position,char *out,int size)
{
    float source[3];const char *name=NULL;int id=AW_MapId(scene);
    out[0]=0;
    if(id<0)return;
    if(AW_TerrainId(scene)>=0 && AW_WorldToSource(scene,position,source))name=AW_CellNameAt(source);
    if(!name || !*name)name=AW_MapTitle(id);
    if(name && *name && strcmp(name,"Cancel"))snprintf(out,(size_t)size,"%s",name);
}
static void date_of(int32_t days,int32_t ms,char *out,int size)
{
    if(!AW_DateText(AW_DATE_SAVE,days,(int)(ms/3600000L),(int)((ms/60000L)%60),out,size))out[0]=0;
}
/* a health for the info line as a whole number: a value past a short's range at its end, never a cast of one, nor of
 * a NaN (the head's reader refuses those already: aw_savelist_rules.c) */
static short whole(float v){return v>32767?32767:v<-32767?-32767:v==v?(short)v:0;}
/* SLOT's row from the head H: its title only when the label is not the slot's own name (aw_savelist.h) */
static void fill_row(slot_row_t *r,const aw_save_head_t *h,int slot)
{
    r->other=(unsigned char)(h->other!=0);
    if(!AW_SaveTitleIsDefault(h->label,slot))AW_SaveTitleClean(h->label,r->title,sizeof(r->title));
    snprintf(r->name,sizeof(r->name),"%s",h->name);
    r->level=h->level;
    place_of(h->scene,h->position,r->place,sizeof(r->place));
    /* a time only on a day the clock keeps (AW_SaveHeadClock): the date's sums never overflow */
    if(h->has_time){date_of(h->days,h->ms,r->date,sizeof(r->date));r->day=(int)h->days+1;}
    r->health=whole(h->health);r->health_max=whole(h->health_max);
}
/* DEATH-BOX-SAVE-MAP-ID-79 (aw_save.h): the save a load would take, not only the newest head */
int AW_SaveSlotName(uint32_t profile,int slot,int (*fits)(const char *name),char *out,int size,aw_save_head_t *head)
{
    aw_save_head_t h;slot_row_t r;
    if(size>0)out[0]=0;
    if(head)head->generation=-1;
    if(AW_SaveSlotCheck(profile,slot,&h)!=AW_SLOT_OK)return 0;
    if(head)*head=h;
    AW_DateNamesEnsure();
    memset(&r,0,sizeof(r));fill_row(&r,&h,slot);
    return AW_SaveNamePick(out,size,r.title,r.name,r.place,r.date,fits);
}
/* the game as it is now, as a save written now holds it (the title field's default and the new save's facts) */
static void live_row(slot_row_t *r)
{
    int32_t ms=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");
    memset(r,0,sizeof(*r));
    r->state=AW_SLOT_OK;
    snprintf(r->name,sizeof(r->name),"%s",aw_story.name);
    r->level=aw_character.level;
    if(sv.active && svs.clients && svs.clients[0].edict)place_of(sv.name,svs.clients[0].edict->v.origin,r->place,sizeof(r->place));
    if(AW_ClockReady() && ms>=0 && ms<86400000L)date_of(AW_ClockDays(),ms,r->date,sizeof(r->date));
}
static void refresh(void)
{
    aw_save_head_t h;int i;
    AW_DateNamesEnsure();
    for(i=0;i<AW_SAVE_SLOTS;i++){
        memset(&rows[i],0,sizeof(rows[i]));rows[i].state=AW_SLOT_EMPTY;
        if(!profile_count || i>=slot_count())continue;
        /* AW25-06: a slot without a loadable save says why; read here, when the list opens, never per frame */
        rows[i].state=(unsigned char)AW_SaveSlotSummary(profiles[profile_at],i,&h);
        if(rows[i].state==AW_SLOT_OK || rows[i].state==AW_SLOT_OTHER_DATA)fill_row(&rows[i],&h,i);
    }
}
/* AW25-06: a slot without a loadable save says why, not "(empty)" for every case. */
static const char *slot_reason(int i)
{
    switch(rows[i].state){
    case AW_SLOT_UNREADABLE:return " (unreadable)";
    case AW_SLOT_UNKNOWN:return " (could not be read)";
    case AW_SLOT_OTHER_DATA:return " (other game data or build)";
    default:return " (empty)";
    }
}
/* a row with a save's facts */
static int used(int i){return rows[i].state==AW_SLOT_OK || rows[i].state==AW_SLOT_OTHER_DATA;}
/* SAVE-SLOT-TITLES-SHOWN-77: a slot the save list asks about before writing: anything but no file. A damaged file, or
 * one that could not be read now, may be all that is left of a save; before, both were written over unasked. */
static int occupied(int i){return rows[i].state!=AW_SLOT_EMPTY;}
/* a row's title line ("Manual 1: Before the talk", "Manual 2: Empty") and its facts line into OUT */
static void title_line(int i,const slot_row_t *r,const char *title,char *out,int size)
{
    char label[16],shown[160];
    AW_SaveSlotLabel(i,label,sizeof(label));
    if(r->state==AW_SLOT_EMPTY){snprintf(out,(size_t)size,"%s: Empty",label);return;}
    if(r->state==AW_SLOT_UNREADABLE || r->state==AW_SLOT_UNKNOWN){snprintf(out,(size_t)size,"%s%s",label,slot_reason(i));return;}
    if(title && *title)snprintf(shown,sizeof(shown),"%s",title);
    else if(!AW_SaveTitleDefault(shown,sizeof(shown),r->name,r->place,r->date))snprintf(shown,sizeof(shown),"%s",r->name);
    /* at most 100 characters of it: a row holds 73 even in the console's letters (text_fit) */
    snprintf(out,(size_t)size,"%s: %.100s%s",label,shown,r->state==AW_SLOT_OTHER_DATA?slot_reason(i):"");
}
static void facts_line(const slot_row_t *r,char *out,int size)
{
    out[0]=0;
    if(r->state==AW_SLOT_OK || r->state==AW_SLOT_OTHER_DATA)AW_SaveFactsLine(out,size,r->name,r->level,r->place,r->date);
}
/* the selected row's details for the info line */
static void info_line(int i,char *out,int size)
{
    const slot_row_t *r=&rows[i];char label[16],day[24];
    AW_SaveSlotLabel(i,label,sizeof(label));
    switch(r->state){
    case AW_SLOT_EMPTY:snprintf(out,(size_t)size,"%s: no save in this slot.",label);return;
    case AW_SLOT_UNREADABLE:snprintf(out,(size_t)size,"%s: this save cannot be read (damaged or another format).",label);return;
    case AW_SLOT_UNKNOWN:snprintf(out,(size_t)size,"%s: could not be read now; it may hold a save.",label);return;
    case AW_SLOT_OTHER_DATA:snprintf(out,(size_t)size,"%s: this save belongs to other game data or another build.",label);return;
    }
    day[0]=0;
    if(r->day>0)snprintf(day,sizeof(day),", day %d",r->day);
    snprintf(out,(size_t)size,"%s: %s, level %d, health %d of %d%s%s",label,r->name,r->level,(int)r->health,
             (int)r->health_max,day,r->other?" (other game data)":"");
}
int AW_SaveMenuOpen(int loading)
{
    int i;
    if(!loading && !AW_SaveAllowed())return 0;
    if(!loading){
        /* SAVE-SLOT-TITLES-SHOWN-77: the save list writes the running game's character (AW_SaveWrite: its own
         * profile), so its slots are read from that folder, never from the folder listing: the listing may fail (no
         * memory, a disk error) or leave it out (it holds 32), and the rows then read "Empty" and a save went in
         * unasked. No profile yet: a first save makes one, its folder empty. */
        profiles[0]=AW_SaveProfile();profile_count=profiles[0]?1:0;profile_at=0;names[0][0]=0;
    }else{
        profile_count=AW_SaveProfiles(profiles,names,32);profile_at=0;
        for(i=0;i<profile_count;i++)if(profiles[i]==AW_SaveProfile())profile_at=i;
        if(!AW_SaveProfile())for(i=0;i<profile_count;i++)if(profiles[i]>profiles[profile_at])profile_at=i;
    }
    disk=disk_overflow=0;active=1;load_mode=loading;row=confirm=typing=0;notice[0]=0;refresh();IN_AWClearButtons();return 1;
}
int AW_SaveMenuActive(void){return active;}
/* The notice line under the slots, set after the menu opened (a failed load names its error there when there is no
 * place to stay, SCENE-LOAD-FAIL-FALLBACK-67); it stays until a key sets another. */
void AW_SaveMenuNotice(const char *text){Q_strcpy_bounded(notice,text?text:"",sizeof(notice));}
/* the one write of the save list: ROW with TITLE ("" or NULL none), the list read again with the row kept */
static void save_row(const char *title)
{
    int ok,kept=row;char label[16];
    AW_SaveSlotLabel(row,label,sizeof(label));
    ok=AW_SaveWriteTitled(row,title);
    confirm=typing=0;
    if(ok==2){strcpy(notice,QUEUED);active=0;}   /* SAVE-INSIDE-SCRIPT-STEP-66: written at the settled frame */
    else if(ok){AW_SaveMenuOpen(0);row=kept;snprintf(notice,sizeof(notice),"Saved in %s.",label);}
    else strcpy(notice,"Unable to complete. Previous saves retained.");
}
/* the typed title is the slot's own name ("Manual 2" typed in Manual 2): it cannot be told from no title, so it is
 * kept as none (aw_savelist.h AW_SaveTitleReserved), and the field says so */
static int title_reserved(void){return typing && !(fresh && offered) && AW_SaveTitleReserved(typed,row);}
/* the title the field gives: "" when the offer of the default was left as it was (the list then shows the default
 * made from the save's own head), or when it is the slot's own name */
static const char *chosen_title(void){return (fresh && offered) || title_reserved()?"":typed;}
static void title_open(void)
{
    slot_row_t now;
    typing=1;fresh=1;notice[0]=0;typed[0]=offer[0]=0;
    if(used(row) && rows[row].title[0]){snprintf(typed,sizeof(typed),"%s",rows[row].title);offered=0;return;}
    live_row(&now);offered=1;
    if(!AW_SaveTitleDefault(offer,sizeof(offer),now.name,now.place,now.date))snprintf(offer,sizeof(offer),"%s",now.name);
}
/* the field's text as drawn */
static const char *field_text(void){return fresh && offered?offer:typed;}
static int title_key(int key)
{
    if(key==K_ESCAPE){typing=0;return 1;}
    if(key==K_ENTER){
        /* what is there is asked about first, the title kept: a save, a damaged file or one not read now */
        if(occupied(row)){confirm=1;return 1;}
        save_row(chosen_title());return 1;
    }
    /* the first key on the offer replaces it (AW_SaveTitleType's FRESH); TYPED holds no offer of the default */
    if(key==K_BACKSPACE || key==K_DEL){AW_SaveTitleType(typed,&fresh,0,1);offered=0;return 1;}
    if(key>=32 && key<127){AW_SaveTitleType(typed,&fresh,typed_key(key),0);offered=0;return 1;}
    return 1;   /* every other key is the field's while it is open */
}
/* SAVE-SLOT-TITLES-SHOWN-77: the load question is about the save that will load: the selected slot read whole first
 * (AW_SaveSlotCheck, the load's own choice), its row then that save's; its heads read again beside it, so the row says
 * when the newest of them is not the one that loads (its body is damaged: the load takes the one before it); a slot
 * where none loads says why and asks nothing. AGAIN: asked anew, the save having changed since the last question. */
static void load_ask(int again)
{
    aw_save_head_t listed,h;
    int head=AW_SaveSlotSummary(profiles[profile_at],row,&listed),state=AW_SaveSlotCheck(profiles[profile_at],row,&h);
    memset(&rows[row],0,sizeof(rows[row]));rows[row].state=(unsigned char)state;
    confirm=asked_again=0;
    if(state!=AW_SLOT_OK){info_line(row,notice,sizeof(notice));return;}
    fill_row(&rows[row],&h,row);
    rows[row].fallback=(unsigned char)(head==AW_SLOT_OK && (listed.generation!=h.generation || listed.sequence!=h.sequence));
    asked=h;confirm=1;asked_again=again;notice[0]=0;
    AW_UIGameText("sMessage1",LOAD_OVER_GAME,load_question,sizeof(load_question));
}
/* SAVEGAME-ANY-DRIVE-77: the list offers a drive: always to load, to save only while writing there is on */
static int disk_offered(void){return load_mode || aw_save_disk_writes;}
static int disk_key(int key)
{
    int n=(int)strlen(disk_name);
    if(key==K_ESCAPE || (confirm && key==CONFIRM_NO_KEY)){
        if(confirm)confirm=0;else disk=0;
        notice[0]=0;return 1;
    }
    /* never act on a valid but cut prefix of the longer path that was typed */
    if(disk_overflow && key!=K_BACKSPACE && key!=K_DEL)return 1;
    if(key==K_ENTER || (confirm && key==CONFIRM_YES_KEY)){
        if(load_mode && !confirm){
            confirm=1;notice[0]=0;
            AW_UIGameText("sMessage1",LOAD_OVER_GAME,load_question,sizeof(load_question));
            return 1;
        }
        confirm=0;
        if(AW_SaveDisk(disk_name,load_mode,notice,sizeof(notice))){disk=0;if(load_mode)active=0;}
        return 1;
    }
    if(confirm)return 1;
    if(key==K_BACKSPACE && n)disk_name[n-1]=0;
    else if(key==K_DEL)disk_name[0]=0;
    else if((key=typed_key(key))>=32 && key<127){
        if(n>=MAX_OSPATH-1){disk_overflow=1;strcpy(notice,"Too long. Backspace or Del");return 1;}
        disk_name[n]=(char)key;disk_name[n+1]=0;
    }else return 1;
    disk_overflow=0;notice[0]=0;return 1;
}
int AW_SaveMenuKey(int key)
{
    int slots=slot_count(),r;
    if(!active)return 0;
    if(typing && !confirm)return title_key(key);
    if(disk)return disk_key(key);
    if(!confirm && disk_offered() && (key==DISK_KEY || key==DISK_KEY-'a'+'A')){
        disk=1;disk_overflow=0;strcpy(disk_name,"DF0:");notice[0]=0;return 1;
    }
    if(key=='a' || key=='A')key=K_LEFTARROW;
    if(key=='d' || key=='D')key=K_RIGHTARROW;
    if(key=='w' || key=='W')key=K_UPARROW;
    if(key=='s' || key=='S')key=K_DOWNARROW;
    if(key==K_ESCAPE){if(confirm)confirm=0;else active=0;return 1;}   /* from the overwrite question: the title again */
    if(confirm){
        if(key==CONFIRM_YES_KEY || key==K_ENTER){
            confirm=0;
            if(!load_mode){save_row(typing?chosen_title():NULL);return 1;}
            /* only the save the question named: another (a file changed since) is asked about again */
            r=AW_SaveReadChecked(profiles[profile_at],row,&asked);
            if(r<0)load_ask(1);
            else if(r)active=0;
            else strcpy(notice,"Unable to complete. Previous saves retained.");
        }else if(key==CONFIRM_NO_KEY)confirm=0;
        return 1;
    }
    if(key==K_LEFTARROW || key==K_RIGHTARROW){
        if(load_mode && profile_count){profile_at=(profile_at+(key==K_LEFTARROW?profile_count-1:1))%profile_count;row=0;refresh();}
    }
    if(key==K_UPARROW || key==K_DOWNARROW || key==K_TAB){row=(row+(key==K_UPARROW?slots-1:1))%slots;notice[0]=0;}
    if(key==K_ENTER){
        /* a row whose head was not read now is read whole, as its load would */
        if(load_mode){if(profile_count && (rows[row].state==AW_SLOT_OK || rows[row].state==AW_SLOT_UNKNOWN))load_ask(0);
            else info_line(row,notice,sizeof(notice));}
        else if(row>=AW_SAVE_MANUAL_FIRST && row<=AW_SAVE_MANUAL_LAST)title_open();   /* a manual save asks for its title */
        else if(profile_count && occupied(row))confirm=1;
        else save_row(NULL);
    }
    return 1;
}
/* TEXT at X Y, at most W pixels wide, in the font in use; wider: the console's glyphs (4 pixels a character, UI-TEXT-
 * FIT-ALL-BOXES-73), cut with "..." only when even they do not fit (as the map's title, aw_layout.c AW_LayoutTitle).
 * CENTRED: in the middle of W. */
static void text_fit(int x,int y,int w,const char *text,int color,int centred)
{
    char cut[96];int n=(int)strlen(text),room=w/4;
    if(AW_UIWidth(text)<=w){
        if(centred)AW_UITextBox(x,y,w,14,text,color);else AW_UIText(x,y,text,color);
        return;
    }
    if(n>room){
        if(room>(int)sizeof(cut)-1)room=(int)sizeof(cut)-1;
        if(room<4)return;
        memcpy(cut,text,(size_t)(room-3));memcpy(cut+room-3,"...",4);text=cut;n=room;
    }
    AW_SmallStringColor(centred?x+(w-4*n)/2:x,y+4,4*n,text,color);
}
/* TEXT centred in the box X Y W H in the menu's font; wider than W: in the small font, else as text_fit */
static void menu_fit(int x,int y,int w,int h,const char *text,int color)
{
    if(AW_UIWidth(text)<=w){AW_UITextBox(x,y,w,h,text,color);return;}
    AW_UISmallBegin();text_fit(x,y+(h-14)/2,w,text,color,1);AW_UISmallEnd();
}
void AW_SaveMenuDraw(void)
{
    int i,start,y,count=slot_count(),gold=AW_UIColor(223,199,144),muted=AW_UIColor(150,135,104),
        bright=AW_UIColor(255,244,214),band=AW_UIColor(54,47,32);
    char line[160],title[64];slot_row_t now;
    if(!active || key_dest!=key_menu)return;
    AW_UIBox(2,2,316,196);
    if(disk){   /* SAVEGAME-ANY-DRIVE-77: the path field, its end shown with the cursor */
        int n=(int)strlen(disk_name),k;
        menu_fit(10,TITLE_Y,300,TITLE_H,load_mode?"Load from disk":"Save a copy to disk",gold);
        if(confirm){
            if(sv.active)AW_UICenteredLinesUpTo(12,40,296,58,load_question[0]?load_question:LOAD_OVER_GAME,3);
            else menu_fit(12,58,296,22,"Load this save?",gold);
            AW_UISmallBegin();
            text_fit(12,100,296,disk_name,bright,1);
            text_fit(12,114,296,"It loads as a new character. The disk is only read.",muted,1);
            AW_UISmallEnd();
        }else{
            AW_UISmallBegin();
            text_fit(10,ROW_Y+2,300,"DF0:name  DF1:name  DH1:folder/name",gold,1);
            text_fit(10,ROW_Y+18,300,load_mode?"Loads as a new character":"Use a new name. Adds .aws",muted,1);
            AW_UIFill(10,ROW_Y+40,300,ROW_H,band);
            for(k=n>73?73:n;k>0;k--){snprintf(line,sizeof(line),"%s_",disk_name+n-k);if(AW_UIWidth(line)<=ROW_W)break;}
            if(!k)strcpy(line,"_");
            text_fit(ROW_X,ROW_Y+47,ROW_W,line,disk_overflow?gold:bright,0);
            if(notice[0])text_fit(10,INFO_Y,300,notice,gold,1);
            text_fit(10,KEYS_Y,300,"Backspace edits  Del clears  Enter: accept  Esc: back",gold,1);
            AW_UISmallEnd();
            return;
        }
        {   char yes[16],no[16];
            Q_snprintf(line,sizeof(line),"Enter / %s: yes   Esc / %s: cancel",AW_TextKeyName(CONFIRM_YES_KEY,yes,sizeof(yes)),
                       AW_TextKeyName(CONFIRM_NO_KEY,no,sizeof(no)));
            menu_fit(12,140,296,22,line,gold);
        }
        return;
    }
    if(load_mode && profile_count)snprintf(title,sizeof(title),"Load game: %s",names[profile_at]);
    else snprintf(title,sizeof(title),load_mode?(profile_count?"Load game":"Load game: no saved characters"):"Save game");
    menu_fit(10,TITLE_Y,300,TITLE_H,title,gold);
    if(confirm){
        if(load_mode && sv.active)AW_UICenteredLinesUpTo(12,40,296,58,load_question[0]?load_question:LOAD_OVER_GAME,3);
        else{
            char label[16],question[64];AW_SaveSlotLabel(row,label,sizeof(label));
            /* the question says what is there (SAVE-SLOT-TITLES-SHOWN-77): a damaged file, or one not read now */
            if(load_mode)snprintf(question,sizeof(question),"Load the save in %s?",label);
            else if(rows[row].state==AW_SLOT_UNREADABLE)snprintf(question,sizeof(question),"Write over the damaged save in %s?",label);
            else if(rows[row].state==AW_SLOT_UNKNOWN)snprintf(question,sizeof(question),"%s could not be read. Write over it?",label);
            else snprintf(question,sizeof(question),"Write over the save in %s?",label);
            menu_fit(12,58,296,22,question,gold);
        }
        /* the save it concerns: the one that will load (load), the one that will be written (save) */
        AW_UISmallBegin();
        if(load_mode){title_line(row,&rows[row],rows[row].title,line,sizeof(line));text_fit(12,100,296,line,bright,1);
                      facts_line(&rows[row],line,sizeof(line));text_fit(12,114,296,line,muted,1);}
        else{live_row(&now);title_line(row,&now,typing?chosen_title():NULL,line,sizeof(line));text_fit(12,100,296,line,bright,1);
             facts_line(&now,line,sizeof(line));text_fit(12,114,296,line,muted,1);}
        /* why it is that save, or why the title is none */
        line[0]=0;
        if(load_mode && asked_again)snprintf(line,sizeof(line),"The save here changed since; this is the one that loads now.");
        else if(load_mode && rows[row].fallback)snprintf(line,sizeof(line),"The newest save here cannot be read; this is the one that loads.");
        else if(title_reserved()){
            char label[16];AW_SaveSlotLabel(row,label,sizeof(label));
            snprintf(line,sizeof(line),"\"%s\" is this slot's own name: kept as no title.",label);
        }
        if(line[0])text_fit(12,126,296,line,gold,1);
        AW_UISmallEnd();
        {   char yes[16],no[16];   /* PROMPT-KEYS-BOUND-75: the question's own keys by the codes it takes */
            Q_snprintf(line,sizeof(line),"Enter / %s: yes   Esc / %s: cancel",AW_TextKeyName(CONFIRM_YES_KEY,yes,sizeof(yes)),
                       AW_TextKeyName(CONFIRM_NO_KEY,no,sizeof(no)));
            menu_fit(12,140,296,22,line,gold);
        }
        return;
    }
    start=(row/ROWS_SHOWN)*ROWS_SHOWN;
    AW_UISmallBegin();
    for(i=start;i<start+ROWS_SHOWN && i<count;i++){
        const slot_row_t *r=&rows[i];
        y=ROW_Y+(i-start)*ROW_H;
        if(i==row)AW_UIFill(10,y,300,ROW_H,band);
        if(i==row && typing){   /* the title field, in its row: the game as it will be saved under it */
            char label[16];AW_SaveSlotLabel(i,label,sizeof(label));
            live_row(&now);
            snprintf(line,sizeof(line),"%s: %s_",label,field_text());
            text_fit(ROW_X,y,ROW_W,line,fresh?gold:bright,0);
            facts_line(&now,line,sizeof(line));text_fit(ROW_X,y+FACTS_DY,ROW_W,line,muted,0);
            continue;
        }
        title_line(i,r,r->title,line,sizeof(line));text_fit(ROW_X,y,ROW_W,line,i==row?bright:gold,0);
        facts_line(r,line,sizeof(line));
        if(line[0])text_fit(ROW_X,y+FACTS_DY,ROW_W,line,muted,0);
    }
    if(notice[0])snprintf(line,sizeof(line),"%s",notice);
    else if(title_reserved()){
        char label[16];AW_SaveSlotLabel(row,label,sizeof(label));
        snprintf(line,sizeof(line),"\"%s\" is this slot's own name: kept as no title.",label);
    }
    else if(typing)snprintf(line,sizeof(line),"A title for this save, up to %d characters.",AW_SAVE_TITLE_MAX);
    else if(profile_count)info_line(row,line,sizeof(line));
    else line[0]=0;
    if(line[0])text_fit(10,INFO_Y,300,line,gold,1);
    if(typing)snprintf(line,sizeof(line),"Type a title  Enter: save  Esc: back");
    else{
        char f[16];int wide=load_mode && profile_count>1;
        snprintf(line,sizeof(line),"%s",load_mode?(wide?"Up/Down: choose  Left/Right: character  Enter: load":
                 "Up/Down: choose  Enter: load"):"Up/Down: choose  Enter: save");
        /* SAVEGAME-ANY-DRIVE-77: the drive's key by the code it takes (PROMPT-KEYS-BOUND-75) */
        if(disk_offered())Q_snprintf(line+strlen(line),sizeof(line)-strlen(line),"  %s: disk",
                                     AW_TextKeyName(DISK_KEY,f,sizeof(f)));
        Q_snprintf(line+strlen(line),sizeof(line)-strlen(line),"%s",wide?"  Esc":"  Esc: back");
    }
    text_fit(10,KEYS_Y,300,line,gold,1);
    AW_UISmallEnd();
}
