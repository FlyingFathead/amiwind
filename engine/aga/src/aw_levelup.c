/* SPDX-License-Identifier: GPL-2.0-or-later
 * Levelling on the player (aw_levelup.h, docs/CHARACTER_CREATION.md "Levelling", LEVEL-UP-58).
 *
 * The data: levelup/settings.txt (tools/prepare_levelup.py, from the player's own master file):
 *   AWLU1
 *   set NAME VALUE                       the levelling game settings (AW_LevelupSettingName)
 *   skill INDEX ATTRIBUTE SPEC U0 U1 U2 U3   each SKIL record's governing attribute, specialization, use values
 *   sound skillraise PATH                the skill-raise sound (the SOUN record "skillraise", sound/ relative)
 *   text KEY TEXT                        the game's own lines (sNotifyMessage39, sLevelUpMsg, sLevelUpMenu1,
 *                                        sLevelUpMenu2, sNotifyMessage36), read from disk only when shown
 *   level N TEXT                         a level's own sentence (Morrowind.ini [Level Up], when the install has it)
 * levelup/<picture>.awi, levelup/coin.awi: the level-up pictures and the gold coin (AWI1), read when the box opens.
 *
 * Resident: the rules (about 600 bytes) and the sound path. The box's pictures live only while it is open. */
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_story.h"
#include "aw_character.h"
#include "aw_levelup.h"
#include "aw_statswin.h"
#include "aw_clock.h"
#include "aw_tryalloc.h"
#include "aw_rest.h"
#include "aw_inventory.h"
#include "aw_listbox.h"   /* DBG-STATS-COMMANDS-62: the level prompt */
#include "aw_combat.h"    /* DBG-STATS-COMMANDS-62: the fight sheet's fatigue */
#include "aw_mwconsole.h" /* DBG-SET-ATTRIBUTES-73: the original console's SetStrength and the rest */
#include "aw_events.h"    /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the box and its OK to dbg events box */
#include "aw_effects.h"   /* MWSCRIPT-DERIVED-MAXIMA-NOT-FOLLOWED-68: the running Fortify Magicka and Fatigue */
#include "aw_screen.h"    /* DBG-SCREEN-REPORT-73: the box's part of the screen report (AW_LevelupScreen) */

aw_levelup_rules_t aw_levelup_rules;
extern int aw_stats_level_total;        /* aw_statswin.c: the level progress bar's total (0 = no bar) */
extern int aw_worldui_panel_holds_escape;   /* aw_worldui.c: Esc goes to the open panel, which does not close */
int AW_PlayerInCombat(void);            /* aw_combat.c */
int AW_RestEnemiesNear(edict_t *p,char *first,int size);   /* aw_wait.c: the rest's one enemies check (not in a header) */
static int loaded_once,load_ok;
static char raise_sound[64];
static float run_seconds,swim_seconds;

static int read_line(FILE *f,char *line,int size)
{
    if(!fgets(line,size,f))return 0;
    line[strcspn(line,"\r\n")]=0;return 1;
}
int AW_LevelupLoad(void)
{
    FILE *f=NULL;char line[320];
    if(loaded_once)return load_ok;
    loaded_once=1;memset(&aw_levelup_rules,0,sizeof(aw_levelup_rules));raise_sound[0]=0;
    if(COM_FOpenFile("levelup/settings.txt",&f)<0 || !f)return 0;
    if(!read_line(f,line,sizeof(line)) || strcmp(line,"AWLU1")){fclose(f);return 0;}
    while(read_line(f,line,sizeof(line))){
        char name[64];float v,use[4];int sk,attribute,special;
        if(Q_sscanf(line,"set %63s %f",name,&v)==2)AW_LevelupSettingSet(&aw_levelup_rules,name,v);
        else if(Q_sscanf(line,"skill %d %d %d %f %f %f %f",&sk,&attribute,&special,&use[0],&use[1],&use[2],&use[3])==7)
            AW_LevelupSkillRow(&aw_levelup_rules,sk,attribute,special,use);
        else if(Q_sscanf(line,"sound skillraise %63s",name)==1)strcpy(raise_sound,name);
    }
    fclose(f);
    aw_levelup_rules.loaded=load_ok=AW_LevelupRulesComplete(&aw_levelup_rules);
    aw_stats_level_total=load_ok?aw_levelup_rules.total:0;
    if(!load_ok)Con_Printf("Levelling: levelup/settings.txt incomplete; skills do not rise with use.\n");
    return load_ok;
}
/* One of the game's lines from the data file: "text KEY ..." (or "level N ..." with KEY "level N"). */
static int game_text(const char *key,char *out,int size)
{
    FILE *f=NULL;char line[400];size_t n=strlen(key);int found=0;
    out[0]=0;
    if(COM_FOpenFile("levelup/settings.txt",&f)<0 || !f)return 0;
    while(read_line(f,line,sizeof(line))){
        const char *rest=!strncmp(line,"text ",5)?line+5:!strncmp(line,"level ",6)?line:NULL;
        if(!rest || strncmp(rest,key,n) || rest[n]!=' ')continue;
        strncpy(out,rest+n+1,size-1);out[size-1]=0;found=1;break;
    }
    fclose(f);return found;
}
static const aw_class_t *player_class(void)
{
    const aw_character_t *c=&aw_character;
    return c->valid && c->clas>=0 && c->clas<AW_CharacterClassCount()?&aw_classes[c->clas]:NULL;
}
/* "Your %s skill increased to %d." with the skill and its new value (the game's own line, its two fields filled in
 * order; an AmiWind line when the image has none). */
int AW_LevelupGameText(const char *key,char *out,int size){return game_text(key,out,size);}
/* a "gmst NAME VALUE" line (aw_levelup.h AW_LevelupGameValue) */
int AW_LevelupGameValue(const char *name,float *value)
{
    FILE *f=NULL;char line[160],key[64];float v;int found=0;
    if(COM_FOpenFile("levelup/settings.txt",&f)<0 || !f)return 0;
    while(!found && read_line(f,line,sizeof(line)))
        if(Q_sscanf(line,"gmst %63s %f",key,&v)==2 && !Q_strcasecmp(key,(char *)name)){*value=v;found=1;}
    fclose(f);return found;
}
/* BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75 (aw_levelup.h): the lines of game_text and AW_LevelupGameValue, many at once */
int AW_LevelupGameRead(const char *const *text_keys,int ntexts,char *texts,int text_size,
                       const char *const *value_names,int nvalues,float *values,unsigned char *found)
{
    FILE *f=NULL;char line[400],key[64];float v;int i,got=0;size_t n;
    for(i=0;i<ntexts;i++)texts[i*text_size]=0;
    for(i=0;i<nvalues;i++)found[i]=0;
    if(COM_FOpenFile("levelup/settings.txt",&f)<0 || !f)return -1;
    while(read_line(f,line,sizeof(line))){
        const char *rest=!strncmp(line,"text ",5)?line+5:!strncmp(line,"level ",6)?line:NULL;
        if(rest){
            for(i=0;i<ntexts;i++){
                n=strlen(text_keys[i]);
                if(texts[i*text_size] || strncmp(rest,text_keys[i],n) || rest[n]!=' ')continue;
                strncpy(texts+i*text_size,rest+n+1,(size_t)text_size-1);texts[i*text_size+text_size-1]=0;got++;break;
            }
        }else if(nvalues && Q_sscanf(line,"gmst %63s %f",key,&v)==2){
            for(i=0;i<nvalues;i++)if(!found[i] && !Q_strcasecmp(key,(char *)value_names[i])){values[i]=v;found[i]=1;got++;break;}
        }
    }
    fclose(f);return got;
}
static void raised_message(int sk,int due,int book)
{
    char form[160],line[320],rest[160];int i=0,o=0,fields=0;
    if(!game_text("sNotifyMessage39",form,sizeof(form)))strcpy(form,"Your %s skill increased to %d.");
    /* a book's raise starts with the game's own book line (OpenMW playerskillhandlers.lua: sBookSkillMessage) */
    if(book){
        if(!game_text("sBookSkillMessage",rest,sizeof(rest)))strcpy(rest,"You have learned something new.");
        o=snprintf(line,sizeof(line),"%s ",rest);
    }
    while(form[i] && o<(int)sizeof(line)-48){
        if(form[i]=='%' && form[i+1]=='s' && fields==0){o+=snprintf(line+o,sizeof(line)-o,"%s",AW_StatsSkillName(sk));i+=2;fields++;}
        /* the new base value (MAGIC-STAT-EFFECTS-IN-RULES-72: OpenMW's increaseSkill names the base) */
        else if(form[i]=='%' && form[i+1]=='d' && fields==1){o+=snprintf(line+o,sizeof(line)-o,"%ld",(long)AW_CHARACTER_SKILL_BASE(&aw_character,sk));i+=2;fields++;}
        else line[o++]=form[i++];
    }
    line[o]=0;
    if(due){
        if(!game_text("sLevelUpMsg",rest,sizeof(rest)))strcpy(rest,"You should rest and meditate on what you've learned.");
        if(o+2+(int)strlen(rest)<(int)sizeof(line)){strcat(line," ");strcat(line,rest);}
    }
    /* held for 3 s: the hit and voice lines of the same blow no longer replace it at once (SKILL-RAISE-NOT-SEEN-62) */
    AW_UIHeldNotice(line,due?6:4,3);
    if(raise_sound[0])S_LocalSoundBeside(raise_sound);
}
static int raised(int sk,int was_due,int book)
{
    raised_message(sk,!was_due && AW_LevelupDue(&aw_levelup_rules,&aw_character),book);
    return 1;
}
/* STATS-GYM-73 (aw_gym.c sets it; NULL elsewhere: nothing): every skill use the rules counted, for the gym's log apart
 * from the tries: the skill, the use, the scale, the skill and its progress before (the progress after and a raise are
 * read from aw_character by the gym), and the rules' result. One pointer test per use. */
void (*aw_levelup_use_seen)(int skill,int use,float scale,int skill_before,float progress_before,int result);
int AW_LevelupUse(int sk,int use,float scale)
{
    int was_due,r,had=0;float before=0;
    if(!aw_character.valid || !AW_LevelupLoad())return 0;
    was_due=AW_LevelupDue(&aw_levelup_rules,&aw_character);
    if(sk>=0 && sk<27){had=aw_character.skills[sk];before=aw_character.progress[sk];}
    r=AW_LevelupSkillUsed(&aw_levelup_rules,player_class(),&aw_character,sk,use,scale);
    if(aw_levelup_use_seen)aw_levelup_use_seen(sk,use,scale,had,before,r);
    return r>0?raised(sk,was_due,0):0;
}
int AW_LevelupRaise(int sk,int source)
{
    int was_due;
    if(!aw_character.valid || !AW_LevelupLoad())return 0;
    was_due=AW_LevelupDue(&aw_levelup_rules,&aw_character);
    if(!AW_LevelupSkillRaise(&aw_levelup_rules,player_class(),&aw_character,sk,source))return 0;
    return raised(sk,was_due,source==AW_RAISE_BOOK);
}
/* SKILL-BOOKS-MISSING-62: the skill books (levelup/books.txt, tools/prepare_levelup.py): "AWLB1", then one line per
 * book with a skill, "book INDEX SKILL ID" (INDEX its place in the read list, the ID folded, the rest of the line).
 * Read from disk only when a book opens: nothing resident. 1 with *index and *skill when ID is a skill book. */
static int skill_book(const char *id,int *index,int *book_skill)
{
    FILE *f=NULL;char line[96];int i,s,n,found=0;
    if(COM_FOpenFile("levelup/books.txt",&f)<0 || !f)return 0;
    if(!read_line(f,line,sizeof(line)) || strcmp(line,"AWLB1")){fclose(f);return 0;}
    while(!found && read_line(f,line,sizeof(line))){
        n=0;
        if(Q_sscanf(line,"book %d %d %n",&i,&s,&n)!=2 || !n || Q_strcasecmp(line+n,(char *)id))continue;
        if(i>=0 && i<AW_BOOKS_READ_MAX && s>=0 && s<AW_LEVELUP_SKILLS){*index=i;*book_skill=s;found=1;}
    }
    fclose(f);return found;
}
/* A book opened for reading, from any route (aw_reader.c: a placed book read where it lies, a carried one read from
 * the inventory window; OpenMW 0.53 mwworld/actionread.cpp): the first read of a skill book raises its skill through
 * the skill-raise rule with the "book" source (AW_LevelupBookFirstRead; then the book's line, the sound, the level
 * progress); the book is remembered as read (saved, AWS4 feature 1024) whether or not the skill could still rise.
 * 1 when it rose. */
int AW_LevelupBookRead(const char *id)
{
    int index,book_skill,was_due;
    if(!id || !aw_character.valid || !skill_book(id,&index,&book_skill))return 0;
    AW_LevelupLoad();       /* no levelling data: the book is marked read, nothing rises (as a raise refuses then) */
    was_due=AW_LevelupDue(&aw_levelup_rules,&aw_character);
    if(AW_LevelupBookFirstRead(&aw_levelup_rules,player_class(),&aw_character,index,book_skill)<1)return 0;
    return raised(book_skill,was_due,1);
}
/* OpenMW character.cpp: the player running on the ground (not sneaking) or swimming reports one Athletics use per
 * whole second (RunOneSecond / SwimOneSecond). */
void AW_LevelupMoveSeconds(int running,int swimming,float seconds)
{
    if(!(seconds>0) || seconds>1)return;
    if(swimming){swim_seconds+=seconds;while(swim_seconds>=1){swim_seconds-=1;AW_LevelupUse(AW_LU_ATHLETICS,AW_USE_SWIM,1);}}
    else if(running){run_seconds+=seconds;while(run_seconds>=1){run_seconds-=1;AW_LevelupUse(AW_LU_ATHLETICS,AW_USE_RUN,1);}}
}

/* ---- the level-up box (LevelupDialog), on the inventory's modal panel ---- */
#define BOX_X 34
#define BOX_Y 4
#define BOX_W 252
#define BOX_H 192
#define PIC_W 128
#define PIC_H 64
#define ROW_Y 150
#define ROW_H 9
#define COL_X(c) ((c)?178:58)
#define OK_X 248
#define OK_Y 182
typedef struct {
    aw_levelup_box_t box;
    int level,w,h,coin_w,coin_h,focus;
    char text[400],title[64];
    unsigned char picture[PIC_W*PIC_H],coin[16*16];
} box_state_t;
static box_state_t *open_box;
static int awi_load(const char *path,unsigned char *pixels,int max_w,int max_h,int *w,int *h)
{
    FILE *f=NULL;unsigned char head[8];int size;
    *w=*h=0;
    size=COM_FOpenFile((char *)path,&f);
    if(size<8 || !f){if(f)fclose(f);return 0;}
    if(fread(head,1,8,f)!=8 || memcmp(head,"AWI1",4)){fclose(f);return 0;}
    *w=head[4]|(head[5]<<8);*h=head[6]|(head[7]<<8);
    if(*w<1 || *h<1 || *w>max_w || *h>max_h || size!=8+*w**h || fread(pixels,1,*w**h,f)!=(size_t)(*w**h)){
        fclose(f);*w=*h=0;return 0;}
    fclose(f);return 1;
}
static void blit(const unsigned char *pixels,int w,int h,int x,int y)
{
    int j;
    if(!w || x<0 || y<0 || x+w>(int)vid.width || y+h>(int)vid.height)return;
    for(j=0;j<h;j++)memcpy(vid.buffer+(y+j)*vid.rowbytes+x,pixels+j*w,w);
}
static void small(int x,int y,const char *s,int colour){AW_SmallStringColor(x,y,(int)strlen(s)*4,s,colour);}
static void coin(int x,int y)
{
    if(open_box->coin_w)blit(open_box->coin,open_box->coin_w,open_box->coin_h,x,y);
    else{AW_UIFill(x+1,y,6,8,AW_UIColor(200,160,40));AW_UIFill(x,y+1,8,6,AW_UIColor(200,160,40));}
}
/* The description wrapped to whole words, 58 small characters a line, at most 6 lines. */
static void wrapped(int x,int y,const char *text,int colour)
{
    char line[64];int lines=0;
    while(*text && lines<6){
        int n=(int)strlen(text),cut=n<58?n:58;
        if(n>58){while(cut>0 && text[cut]!=' ')cut--;if(!cut)cut=58;}
        memcpy(line,text,cut);line[cut]=0;
        AW_SmallStringColor(x+(232-cut*4)/2,y+lines*7,cut*4,line,colour);
        text+=cut;while(*text==' ')text++;lines++;
    }
}
static void box_draw(void)
{
    box_state_t *s=open_box;int gold=AW_UIColor(223,199,144),muted=AW_UIColor(150,135,104),i,placed=0,x,y;char value[16];
    if(!s)return;
    AW_UIFill(BOX_X,BOX_Y,BOX_W,BOX_H,AW_UIColor(0,0,0));AW_UIBox(BOX_X,BOX_Y,BOX_W,BOX_H);
    if(s->w){x=BOX_X+(BOX_W-s->w)/2;AW_UIBox(x-1,BOX_Y+5,s->w+2,s->h+2);blit(s->picture,s->w,s->h,x,BOX_Y+6);}
    AW_UISmallBegin();AW_UITextCentred(BOX_X+4,BOX_Y+74,BOX_W-8,12,s->title,gold);AW_UISmallEnd();
    wrapped(BOX_X+10,BOX_Y+90,s->text,gold);
    /* the coins not placed yet, in a row */
    for(i=0;i<s->box.coins-s->box.count;i++)placed++;
    for(i=0;i<placed;i++)coin(BOX_X+(BOX_W-placed*20)/2+i*20+6,ROW_Y-14);
    for(i=0;i<8;i++){
        int c=i/4,mult=AW_LevelupMultiplier(&aw_levelup_rules,&aw_character,i),open=aw_character.attributes[i]<100;
        x=COL_X(c);y=ROW_Y+(i%4)*ROW_H;
        if(mult>100-aw_character.attributes[i])mult=100-aw_character.attributes[i];
        if(open && mult>1){sprintf(value,"x%ld",(long)mult);small(x,y,value,gold);}
        if(AW_LevelupBoxPicked(&s->box,i))coin(x-12,y-1);
        small(x+14,y,AW_StatsAttributeName(i),open?(s->focus==i?AW_UIColor(255,255,255):gold):muted);
        sprintf(value,"%ld",(long)AW_LevelupBoxValue(&aw_levelup_rules,&aw_character,&s->box,i));
        small(x+104-(int)strlen(value)*4,y,value,open?gold:muted);
    }
    AW_UIBox(OK_X-4,OK_Y-2,28,10);small(OK_X+4,OK_Y,"OK",s->focus==8?AW_UIColor(255,255,255):gold);
}
/* closed without OK (only the console key can do that): the level-up stays due and the next rest opens the box again */
static void box_closed(void){
    if(AW_LevelupDue(&aw_levelup_rules,&aw_character))Con_Printf("Level up: still due; the next rest opens the box again.\n");
    free(open_box);open_box=NULL;
}
static int box_ok(void)
{
    box_state_t *s=open_box;char line[160];edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;int level;
    float before[8],extra[2];
    if(!AW_LevelupBoxReady(&s->box)){
        if(!game_text("sNotifyMessage36",line,sizeof(line)))strcpy(line,"You have to distribute all your points.");
        AW_UISubtitle("",line,4);return 1;
    }
    if(p)aw_character.current[0]=p->v.health;      /* health lives on the player entity in play */
    AW_LevelupModified(&aw_character,before);
    level=AW_LevelupApply(&aw_levelup_rules,&aw_character,s->box.picks,s->box.count);
    /* MWSCRIPT-DERIVED-MAXIMA-NOT-FOLLOWED-68: the raised attributes move the magicka and fatigue maxima (OpenMW 0.51
     * levelupdialog.cpp 258 raises each through CreatureStats::setAttribute) */
    extra[0]=AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_LEVELUP_FORTIFY_MAGICKA,AW_EFFECT_NO_ARG);
    extra[1]=AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_LEVELUP_FORTIFY_FATIGUE,AW_EFFECT_NO_ARG);
    AW_LevelupMaximaFollow(&aw_character,before,AW_LevelupMagickaMult(),extra);
    if(p)p->v.health=aw_character.current[0];
    Con_Printf("Level up: level %ld, health %ld/%ld.\n",(long)level,(long)aw_character.current[0],(long)aw_character.maximum[0]);
    if(aw_event_box_pressed)aw_event_box_pressed("the engine's level-up box",0,"OK",1);   /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 */
    return 0;
}
static int box_key(int key,int mouse_x,int mouse_y)
{
    box_state_t *s=open_box;int i;
    if(!s)return 0;
    if(key==K_ESCAPE)return 1;           /* the box stays until OK */
    if(key>='1' && key<='8'){AW_LevelupBoxClick(&aw_character,&s->box,key-'1');s->focus=key-'1';return 1;}
    if(key==K_UPARROW && s->focus<8)s->focus=(s->focus/4)*4+(s->focus%4+3)%4;
    else if(key==K_DOWNARROW && s->focus<8)s->focus=(s->focus/4)*4+(s->focus%4+1)%4;
    else if(key==K_LEFTARROW || key==K_RIGHTARROW)s->focus=s->focus<8?(s->focus+4)%8:0;
    else if(key==K_TAB)s->focus=s->focus==8?0:8;
    else if(key==K_SPACE && s->focus<8)AW_LevelupBoxClick(&aw_character,&s->box,s->focus);
    else if(key==K_ENTER || (key==K_SPACE && s->focus==8))return box_ok();
    else if(key==K_MOUSE1){
        if(mouse_x>=OK_X-4 && mouse_x<OK_X+24 && mouse_y>=OK_Y-2 && mouse_y<OK_Y+8)return box_ok();
        for(i=0;i<8;i++){
            int x=COL_X(i/4),y=ROW_Y+(i%4)*ROW_H;
            if(mouse_x>=x-12 && mouse_x<x+106 && mouse_y>=y-2 && mouse_y<y+ROW_H-2){AW_LevelupBoxClick(&aw_character,&s->box,i);s->focus=i;}
        }
    }
    return 1;
}
int AW_LevelupBoxActive(void){return open_box!=NULL;}
/* DBG-SCREEN-REPORT-73 (aw_screen.h, docs/DEBUG_SCREEN_REPORT.md): the box's part of the screen report: its frame and
 * title, the pointer, and its targets from the rectangles box_key() tests: the eight attributes (attribute:NAME, the
 * keys 1 to 8; on false for one at 100) and OK (button:ok, Enter; on false until every point is placed: then OK only
 * says so). Its texts are the frame's own (the small letters and the title are recorded as drawn). PX PY: the world
 * windows' pointer, the one box_key() is given (aw_worldui.c AW_WorldUIPointer, read by the report). */
static int box_pointer_in(const int r[4],int px,int py){return px>=r[0] && px<r[0]+r[2] && py>=r[1] && py<r[1]+r[3];}
void AW_LevelupScreen(const aw_screen_sink_t *k,int px,int py)
{
    static const int frame[4]={BOX_X,BOX_Y,BOX_W,BOX_H};
    box_state_t *s=open_box;int i,x,y,r[4];char digit[2];const char *name;
    if(!s || k->window(k->report,"levelup",s->title[0]?s->title:NULL,1,frame)<0)return;
    k->pointer(k->report,"levelup",px,py,0);
    for(i=0;i<8;i++){
        x=COL_X(i/4);y=ROW_Y+(i%4)*ROW_H;
        r[0]=x-12;r[1]=y-2;r[2]=118;r[3]=ROW_H;   /* box_key(): x-12 to x+106, y-2 to y+ROW_H-2 */
        name=AW_StatsAttributeName(i);digit[0]=(char)('1'+i);digit[1]=0;
        k->target(k->report,"levelup","row","attribute",name,r,name,NULL,aw_character.attributes[i]<100,
                  box_pointer_in(r,px,py),s->focus==i,digit);
    }
    r[0]=OK_X-4;r[1]=OK_Y-2;r[2]=28;r[3]=10;   /* box_key(): OK_X-4 to OK_X+24, OK_Y-2 to OK_Y+8 */
    k->target(k->report,"levelup","button","button","ok",r,"OK",NULL,AW_LevelupBoxReady(&s->box),
              box_pointer_in(r,px,py),s->focus==8,"Enter");
}
/* its change mark for the push: the points placed and the focus */
unsigned long AW_LevelupScreenMark(void)
{
    unsigned long m=2166136261UL;int i;
    if(!open_box)return 0;
    m=(m^(unsigned long)open_box->focus)*16777619UL;m=(m^(unsigned long)open_box->box.count)*16777619UL;
    for(i=0;i<8;i++)m=(m^(unsigned long)AW_LevelupBoxPicked(&open_box->box,i))*16777619UL;
    return m|1UL;
}
static int box_open(void)
{
    box_state_t *s;char path[64],key[16];const aw_character_t *c=&aw_character;
    if(open_box)return 1;
    if(!c->valid || !AW_LevelupLoad() || !AW_LevelupDue(&aw_levelup_rules,c))return 0;
    if(!(s=(box_state_t *)AW_TryCalloc(1,sizeof(*s)))){Con_Printf("Level up: not enough memory for the box.\n");return 0;}
    open_box=s;
    s->level=c->level+1;
    AW_LevelupBoxOpen(c,&s->box);
    snprintf(path,sizeof(path),"levelup/%s.awi",AW_LevelupClassImage(c->special[0],c->special[1],c->special[2]));
    awi_load(path,s->picture,PIC_W,PIC_H,&s->w,&s->h);
    awi_load("levelup/coin.awi",s->coin,16,16,&s->coin_w,&s->coin_h);
    if(!game_text("sLevelUpMenu1",s->title,sizeof(s->title)-8))strcpy(s->title,"You have ascended to Level ");
    /* the game's line ends in a space the data file's trimmed line has lost: "... Level 2", never "Level2" */
    if(s->title[0] && s->title[strlen(s->title)-1]!=' ')strcat(s->title," ");
    sprintf(s->title+strlen(s->title),"%ld",(long)s->level);
    sprintf(key,"level %ld",(long)s->level);
    if(!game_text(key,s->text,sizeof(s->text)))game_text("sLevelUpMenu2",s->text,sizeof(s->text));
    if(key_dest==key_console)Con_ToggleConsole_f();
    if(!AW_WorldUIOpenPanel(box_draw,box_key,box_closed)){box_closed();Con_Printf("Level up: the box cannot open now.\n");return 0;}
    aw_worldui_panel_holds_escape=1;   /* no cancel in the original: Esc stays in the box */
    if(raise_sound[0])S_LocalSoundBeside(raise_sound);
    AW_MusicTriumph();
    if(aw_event_box){   /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the box once, its title and text, its one button */
        static const char *const ok[1]={"OK"};char shown[sizeof(s->title)+sizeof(s->text)+4];
        snprintf(shown,sizeof(shown),"%s. %s",s->title,s->text);
        aw_event_box("the engine's level-up box",shown,ok,1);
    }
    return 1;
}
int AW_LevelupRested(void){return box_open();}

/* ---- dbg levelup (aw_levelup): status, uses, raises, the check, a rest ---- */
static int skill_of(const char *word)
{
    int i,n;char name[32];
    if(*word>='0' && *word<='9'){i=atoi(word);return i>=0 && i<AW_LEVELUP_SKILLS?i:-1;}
    for(i=0;i<AW_LEVELUP_SKILLS;i++){
        const char *s=AW_StatsSkillName(i);
        for(n=0;s[n] && n<31;n++)name[n]=s[n]==' ' || s[n]=='-'?'_':s[n];
        name[n]=0;
        if(!Q_strncasecmp(name,(char *)word,(int)strlen(word)) || !Q_strcasecmp(name,(char *)word))return i;
    }
    return -1;
}
static void status(void)
{
    const aw_character_t *c=&aw_character;const aw_class_t *k=player_class();int i;
    Con_Printf("Level %ld, level progress %ld/%ld%s\n",(long)c->level,(long)c->level_progress,(long)aw_levelup_rules.total,
        AW_LevelupDue(&aw_levelup_rules,c)?" (level-up due: rest)":"");
    Con_Printf("Attribute raises (multiplier):");
    for(i=0;i<8;i++)Con_Printf(" %.3s %ld (x%ld)",AW_StatsAttributeName(i),(long)c->raises[i],(long)AW_LevelupMultiplier(&aw_levelup_rules,c,i));
    Con_Printf("\nSpecialization raises: combat %ld, magic %ld, stealth %ld\n",(long)c->special[0],(long)c->special[1],(long)c->special[2]);
    /* PLAYER-FORTIFY-END-AS-DAMAGE-61: each attribute's base, its modifier (the race's and birthsign's share, a running
     * Fortify) and its damage (a Drain, a Damage: what a Restore gives back), kept apart */
    Con_Printf("Attributes (base +modifier -damage):");
    for(i=0;i<8;i++)Con_Printf(" %.3s %ld+%ld-%ld",AW_StatsAttributeName(i),(long)c->attributes[i],(long)c->modifiers[i],
                               (long)c->damage[i]);
    Con_Printf("\n");
    /* MAGIC-STAT-EFFECTS-IN-RULES-72: each skill's base, its progress toward the requirement of the base, and its modified
     * value after it while an effect moves it */
    for(i=0;i<AW_LEVELUP_SKILLS;i++){
        int place=AW_LevelupSkillClass(k,i),base=AW_CHARACTER_SKILL_BASE(c,i);
        Con_Printf("%-13s %3ld %3ld%% of %ld.%ld %s",AW_StatsSkillName(i),(long)base,(long)(c->progress[i]*100),
            (long)AW_LevelupRequirement(&aw_levelup_rules,k,i,base),
            (long)(AW_LevelupRequirement(&aw_levelup_rules,k,i,base)*10)%10,place==2?"major":place==1?"minor":"misc");
        if(c->skill_mod[i])Con_Printf(" (modified %ld)",(long)c->skills[i]);
        if(c->skill_damage[i])Con_Printf(" (damage %ld)",(long)c->skill_damage[i]);   /* PLAYER-FORTIFY-END-AS-DAMAGE-61 */
        Con_Printf("\n");
    }
}
/* ---- dbg setlvl / restorestats / maxstats (DBG-STATS-COMMANDS-62), routed here by aw_console.c ----
 * The sheet before and after on the console; health lives on the player entity in play and fatigue on the fight sheet,
 * so both follow the sheet. */
static void sheet_line(const char *when)
{
    const aw_character_t *c=&aw_character;int i;
    Con_Printf("%s: level %ld, health %ld/%ld, magicka %ld/%ld, fatigue %ld/%ld; attributes",when,(long)c->level,
        (long)c->current[0],(long)c->maximum[0],(long)c->current[1],(long)c->maximum[1],(long)c->current[2],(long)c->maximum[2]);
    for(i=0;i<8;i++)Con_Printf(" %.3s %ld",AW_StatsAttributeName(i),(long)(c->attributes[i]+c->modifiers[i]-c->damage[i]));
    Con_Printf("\n");
}
static void sheet_follow(void)
{
    edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;
    if(p)p->v.health=aw_character.current[0];
    AW_CombatPlayerFatigueFill();      /* the fight sheet takes the fatigue (at most its maximum) */
    if(aw_character.current[2]<aw_character.maximum[2])aw_character.current[2]=aw_character.maximum[2];
}
static void stats_before(void)
{
    edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;
    AW_DebugUse(AW_DEBUG_USE_STATS);   /* SAVE-ANCESTRY-75: the debug-use mark: dbg setlvl, restorestats, maxstats */
    if(p)aw_character.current[0]=p->v.health;
    sheet_line("Before");
}
static void set_level(int level)
{
    edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;
    stats_before();
    if(!AW_LevelupSetLevel(&aw_levelup_rules,&aw_character,level)){Con_Printf("dbg setlvl: a level from 1 to %d.\n",AW_LEVEL_MAX);return;}
    if(p)p->v.health=aw_character.current[0];
    sheet_line("After");
}
static const char *level_label(void *ctx,int row){static char s[16];(void)ctx;Q_snprintf(s,sizeof(s),"%d",row+1);return s;}
static void level_chosen(void *ctx,int row){(void)ctx;set_level(row+1);}
static void stats_command(const char *w)
{
    if(!Q_strcasecmp((char *)w,"setlevel")){
        if(Cmd_Argc()==2){
            aw_listbox_spec_t s;memset(&s,0,sizeof(s));
            s.title="Set the level: type it, Enter sets it";s.count=AW_LEVEL_MAX;s.label=level_label;s.chosen=level_chosen;
            if(!AW_ListBoxOpen(&s))Con_Printf("Usage: dbg setlvl N (1 to %d)\n",AW_LEVEL_MAX);
            return;
        }
        {const char *n=Cmd_Argv(2);int v=0;
         for(;*n;n++){if(*n<'0' || *n>'9' || v>AW_LEVEL_MAX){v=-1;break;}v=v*10+*n-'0';}
         if(Cmd_Argc()!=3 || v<1 || v>AW_LEVEL_MAX){Con_Printf("Usage: dbg setlvl N (1 to %d, the highest level the game's levelling reaches)\n",AW_LEVEL_MAX);return;}
         set_level(v);}
        return;
    }
    stats_before();
    if(!Q_strcasecmp((char *)w,"restore"))AW_LevelupRestore(&aw_character);
    else{
        const aw_race_t *r=aw_character.race>=0 && aw_character.race<aw_race_count?&aw_races[aw_character.race]:NULL;
        const aw_birth_t *b=aw_character.birth>=0 && aw_character.birth<aw_birth_count?&aw_births[aw_character.birth]:NULL;
        AW_LevelupMax(&aw_levelup_rules,&aw_character,1+((r?r->magicka:0)+(b?b->magicka:0))*.1f);
    }
    sheet_follow();
    sheet_line("After");
    AW_UISubtitle("",!Q_strcasecmp((char *)w,"restore")?"Health, magicka and fatigue restored.":"Every stat at the game's maximum.",3);
}
/* DBG-AW-ENDGAME-START-72 ('dbg aw nerevarine', aw_scene.c): the sheet of a strong endgame character on the new Hors,
 * by the three debug commands' own rules in their order: dbg maxstats (every attribute and skill at the game's maximum,
 * the magicka of the race's and the birthsign's bonus), dbg setlvl LEVEL (the level, the health of the level-ups
 * between taken off again) and dbg restorestats (health, magicka and fatigue full). 0: the character is not made, the
 * level is outside 1..AW_LEVEL_MAX or this disk has no levelling settings (the sheet is left as it was). */
int AW_LevelupEndgame(int level)
{
    const aw_race_t *r;const aw_birth_t *b;
    if(!aw_character.valid || level<1 || level>AW_LEVEL_MAX || !AW_LevelupLoad())return 0;
    r=aw_character.race>=0 && aw_character.race<aw_race_count?&aw_races[aw_character.race]:NULL;
    b=aw_character.birth>=0 && aw_character.birth<aw_birth_count?&aw_births[aw_character.birth]:NULL;
    AW_LevelupMax(&aw_levelup_rules,&aw_character,1+((r?r->magicka:0)+(b?b->magicka:0))*.1f);
    AW_LevelupSetLevel(&aw_levelup_rules,&aw_character,level);
    AW_LevelupRestore(&aw_character);
    sheet_follow();
    sheet_line("dbg aw nerevarine");
    return 1;
}
/* ---- dbg setattr / setattribute / settattr NAME VALUE [NAME VALUE ...] [uncapped] (DBG-SET-ATTRIBUTES-73) ----
 * Each attribute's BASE value set by the original console's own line on the player, player->SetStrength VALUE and the
 * rest (aw_mwconsole.c: the MWScript host's call a compiled SetStrength makes; OpenMW 0.51 statsextensions.cpp
 * OpSetAttribute: the base set, its modifier and damage cleared), then what the original derives from it, worked out by
 * the same Set on its way back to the sheet (aw_mwhost.c player_store, AW_LevelupSheetStore: the magicka maximum from
 * Intelligence, the fatigue maximum from Strength, Willpower, Agility and Endurance, MWSCRIPT-DERIVED-MAXIMA-NOT-
 * FOLLOWED-68; the carrying capacity, the jump and the rest read the attribute live). NAME: the full name, the
 * short name (str int wil agi spd end per lck) or the record's id 0..7, any case. VALUE a whole number 0..100; above
 * 100 only with the word uncapped, up to 255: OpenMW's OpSetAttribute clamps nothing, and 255 is the most the fight
 * sheet keeps (aw_combat.c you_refresh); the original's own console was not checked. Every pair is checked before any is
 * set: a refusal sets nothing. Refused in a fight (the fight sheet keeps its own fatigue). One line per attribute, then
 * OK or REFUSED as the last line (a scripted run stops on REFUSED). The menu without arguments is the next slice. ---- */
static const char *const attribute_short[8]={"str","int","wil","agi","spd","end","per","lck"};
static int attribute_of(const char *word)
{
    int i;
    if(word[0]>='0' && word[0]<='7' && !word[1])return word[0]-'0';
    for(i=0;i<8;i++)if(!Q_strcasecmp((char *)word,(char *)attribute_short[i]) ||
                       !Q_strcasecmp((char *)word,(char *)AW_StatsAttributeName(i)))return i;
    return -1;
}
static int attribute_modified(int i){return aw_character.attributes[i]+aw_character.modifiers[i]-aw_character.damage[i];}
float AW_LevelupMagickaMult(void)
{   /* the character builder's factor, as dbg maxstats counts it (aw_character.c, AW_LevelupMax) */
    const aw_race_t *r=aw_character.race>=0 && aw_character.race<aw_race_count?&aw_races[aw_character.race]:NULL;
    const aw_birth_t *b=aw_character.birth>=0 && aw_character.birth<aw_birth_count?&aw_births[aw_character.birth]:NULL;
    return 1+((r?r->magicka:0)+(b?b->magicka:0))*.1f;
}
/* attribute I to VALUE by the console's Set line, then what follows; LINE its result; 1 set */
static int attribute_set(int i,int value,char *line,int size)
{
    char text[48],name[24];const char *full=AW_StatsAttributeName(i);int j,old=aw_character.attributes[i],
    old_mod=attribute_modified(i);float m=aw_character.maximum[1],mc=aw_character.current[1],f=aw_character.maximum[2],
    fc=aw_character.current[2];
    for(j=0;full[j] && j<(int)sizeof(name)-1;j++)name[j]=(char)(full[j]>='A' && full[j]<='Z'?full[j]+32:full[j]);
    name[j]=0;
    Q_snprintf(text,sizeof(text),"player->set%s %d",name,value);
    if(!AW_MwConsoleLine(text) || aw_character.attributes[i]!=value){
        Q_snprintf(line,size,"%s not set: the console's Set%s did not take (the game's scripts are not running)",full,full);
        return 0;
    }
    /* the maxima followed already: the Set came back to the sheet through player_store (a second pass here would take
     * a running Fortify Magicka or Fatigue off the maximum) */
    j=Q_snprintf(line,size,"%s base %d -> %d, modified %d -> %d",full,old,value,old_mod,attribute_modified(i));
    if(j<0 || j>=size)return 1;
    if(i==1)Q_snprintf(line+j,size-j,"; magicka %.0f/%.0f -> %.0f/%.0f",mc,m,aw_character.current[1],aw_character.maximum[1]);
    else if(i==0 || i==2 || i==3 || i==5)
        Q_snprintf(line+j,size-j,"; fatigue %.0f/%.0f -> %.0f/%.0f",fc,f,aw_character.current[2],aw_character.maximum[2]);
    return 1;
}
/* ---- the menu form (DBG-SET-ATTRIBUTES-73): dbg setattr alone opens DEBUG MODE ATTRIBUTE SETTING MENU, the console-font
 * list box (aw_listbox.c) with the eight attributes in the stats window's order, each row between two triangles (as the
 * race page's rows): Left/Right or a click on a triangle sets that attribute one lower or higher, 0 to 100, by the same
 * attribute_set as the typed form, the box staying open; the Find field filters by the full name, the short name or the
 * number; Enter opens the value box (as dbg setlvl's: type the value, Enter sets it), and the menu comes back after it.
 * Every change prints the typed form's own lines (the attribute's line, then OK or REFUSED); refused in a fight. ---- */
static int menu_attribute=-1;
static char menu_row[64],menu_line[96],value_title[64];
static int setattr_ready(void)
{
    if(!aw_character.valid || !sv.active || !svs.clients || !svs.clients[0].edict){
        Con_Printf("dbg setattr: REFUSED: no character yet (start or load a game)\n");return 0;}
    if(AW_PlayerInCombat()){Con_Printf("dbg setattr: REFUSED: in a fight (the fight keeps its own fatigue); nothing set\n");return 0;}
    return 1;
}
static void menu_set(int i,int value)
{
    char line[192];
    if(i<0 || i>7 || !setattr_ready())return;
    if(value<0 || value>100){
        Con_Printf("dbg setattr: REFUSED: %s stays %d: the menu sets 0..100 (above 100: dbg setattr NAME VALUE uncapped)\n",
                   AW_StatsAttributeName(i),aw_character.attributes[i]);
        return;
    }
    if(!attribute_set(i,value,line,sizeof(line))){Con_Printf("dbg setattr: %s\ndbg setattr: REFUSED: 0 of 1 set\n",line);return;}
    AW_DebugUse(AW_DEBUG_USE_STATS);   /* SAVE-ANCESTRY-75: the debug-use mark */
    Con_Printf("dbg setattr: %s\n",line);
    Con_Printf("dbg setattr: OK, 1 set (kind: debug intervention: the original console's Set<Attribute> on the player, "
               "from the menu)\n");
}
static const char *menu_label(void *ctx,int row)
{
    (void)ctx;
    if(row<0 || row>7)return "";
    Q_snprintf(menu_row,sizeof(menu_row),"%-12s %3d\t%s %d, modified %d",AW_StatsAttributeName(row),
               aw_character.attributes[row],attribute_short[row],row,attribute_modified(row));
    return menu_row;
}
static const char *menu_detail(void *ctx,int row)
{
    (void)ctx;(void)row;
    Q_snprintf(menu_line,sizeof(menu_line),"Magicka %.0f/%.0f  Fatigue %.0f/%.0f\tLeft/Right: 1 step, Enter: type it",
               aw_character.current[1],aw_character.maximum[1],aw_character.current[2],aw_character.maximum[2]);
    return menu_line;
}
static void menu_step(void *ctx,int row,int delta){(void)ctx;if(row>=0 && row<8)menu_set(row,aw_character.attributes[row]+delta);}
/* the value box opens once the menu has closed (one box at a time), as dbg give's count box */
static void menu_chosen(void *ctx,int row)
{
    (void)ctx;
    if(row<0 || row>7)return;
    menu_attribute=row;Cbuf_AddText("aw_setattr_value\n");
}
static void setattr_menu(void)
{
    aw_listbox_spec_t s;
    if(!setattr_ready())return;
    memset(&s,0,sizeof(s));
    s.title="DEBUG MODE ATTRIBUTE SETTING MENU";s.count=8;s.label=menu_label;s.detail=menu_detail;s.step=menu_step;
    s.chosen=menu_chosen;
    if(!AW_ListBoxOpen(&s))Con_Printf("dbg setattr: REFUSED: the menu cannot open now (dbg setattr NAME VALUE)\n");
}
static const char *value_label(void *ctx,int row){static char s[8];(void)ctx;Q_snprintf(s,sizeof(s),"%d",row);return s;}
static void value_chosen(void *ctx,int row){(void)ctx;menu_set(menu_attribute,row);Cbuf_AddText("aw_setattr\n");}
static void setattr_value_command(void)
{
    aw_listbox_spec_t s;
    if(menu_attribute<0 || menu_attribute>7 || AW_ListBoxActive() || !setattr_ready())return;
    Q_snprintf(value_title,sizeof(value_title),"%s (now %d): type it, Enter sets it",
               AW_StatsAttributeName(menu_attribute),aw_character.attributes[menu_attribute]);
    memset(&s,0,sizeof(s));
    s.title=value_title;s.count=101;s.label=value_label;s.chosen=value_chosen;
    if(!AW_ListBoxOpen(&s))Con_Printf("dbg setattr: REFUSED: the value box cannot open now (dbg setattr NAME VALUE)\n");
}
static void setattr_command(void)
{
    int n=Cmd_Argc(),i,k,pairs,top=100,which[8],value[8],seen=0;char line[192];
    if(n==1){setattr_menu();return;}
    if(n>1 && !Q_strcasecmp(Cmd_Argv(n-1),"uncapped")){top=255;n--;}
    if(n<3 || (n-1)%2){
        Con_Printf("dbg setattr: REFUSED: usage: dbg setattr NAME VALUE [NAME VALUE ...] [uncapped] (NAME: Strength/str/0, "
                   "Intelligence/int/1, Willpower/wil/2, Agility/agi/3, Speed/spd/4, Endurance/end/5, Personality/per/6, "
                   "Luck/lck/7; VALUE 0..100, up to 255 with uncapped); alone: the attribute menu\n");
        return;
    }
    if(!setattr_ready())return;
    pairs=(n-1)/2;
    for(k=0;k<pairs;k++){
        const char *w=Cmd_Argv(1+2*k),*v=Cmd_Argv(2+2*k);int x=0;
        if((i=attribute_of(w))<0){
            Con_Printf("dbg setattr: REFUSED: %s is not an attribute (Strength/str/0 .. Luck/lck/7); nothing set\n",w);return;}
        if(seen&(1<<i)){Con_Printf("dbg setattr: REFUSED: %s named twice; nothing set\n",AW_StatsAttributeName(i));return;}
        if(!*v){x=-1;}
        for(;*v;v++){if(*v<'0' || *v>'9' || x>top){x=-1;break;}x=x*10+*v-'0';}
        if(x<0 || x>top){
            Con_Printf("dbg setattr: REFUSED: %s %s: a whole number 0..%d%s; nothing set\n",AW_StatsAttributeName(i),
                       Cmd_Argv(2+2*k),top,top==100?" (above 100 with the word uncapped, up to 255)":"");
            return;
        }
        seen|=1<<i;which[k]=i;value[k]=x;
    }
    AW_DebugUse(AW_DEBUG_USE_STATS);   /* SAVE-ANCESTRY-75: the debug-use mark */
    for(k=0;k<pairs;k++){
        int ok=attribute_set(which[k],value[k],line,sizeof(line));
        Con_Printf("dbg setattr: %s\n",line);
        if(!ok){Con_Printf("dbg setattr: REFUSED: %d of %d set\n",k,pairs);return;}
    }
    Con_Printf("dbg setattr: OK, %d set (kind: debug intervention: the original console's Set<Attribute> on the player)\n",pairs);
}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (v0.0.76-dev1): whether the player stands within the use key's reach of a placed bed
 * or book, the line's words (aw_interact.c, aw_interact.h AW_InteractUseRange). Declared here and by its maker */
int AW_InteractUseRange(unsigned long reference,const char *what,char *words,int size);
static void levelup_command(void)
{
    const char *w=Cmd_Argc()>1?Cmd_Argv(1):"";int sk,count,i,raised_n=0;char reach[224];
    if(!aw_character.valid){Con_Printf("Levelling: no character yet.\n");return;}
    if(!AW_LevelupLoad()){Con_Printf("Levelling: this image has no levelup/settings.txt.\n");return;}
    if(!*w || !Q_strcasecmp((char *)w,"show")){status();return;}
    /* DBG-STATS-COMMANDS-62: dbg setlvl [N], dbg restorestats, dbg maxstats */
    if((!Q_strcasecmp((char *)w,"setlevel") && Cmd_Argc()<=3) || ((!Q_strcasecmp((char *)w,"restore") ||
       !Q_strcasecmp((char *)w,"max")) && Cmd_Argc()==2)){stats_command(w);return;}
    if(!Q_strcasecmp((char *)w,"use") || !Q_strcasecmp((char *)w,"raise")){
        int use=Cmd_Argc()>4?atoi(Cmd_Argv(4)):0;
        sk=Cmd_Argc()>2?skill_of(Cmd_Argv(2)):-1;count=Cmd_Argc()>3?atoi(Cmd_Argv(3)):1;
        if(sk<0 || count<1 || count>1000 || use<0 || use>3){Con_Printf("Usage: dbg levelup %s SKILL [N%s]\n",w,*w=='u'?" [use type 0..3]":"");return;}
        AW_DebugUse(AW_DEBUG_USE_STATS);   /* SAVE-ANCESTRY-75: the debug-use mark */
        for(i=0;i<count;i++)raised_n+=*w=='u' || *w=='U'?AW_LevelupUse(sk,use,1)>0:AW_LevelupRaise(sk,AW_RAISE_USAGE);
        /* the base, which the progress and the raises count on (MAGIC-STAT-EFFECTS-IN-RULES-72), and the value with the
         * effects while an effect moves it, as the status rows show it */
        Con_Printf("%s: %ld, progress %ld%%; %ld raise%s; level progress %ld/%ld",AW_StatsSkillName(sk),
            (long)AW_CHARACTER_SKILL_BASE(&aw_character,sk),(long)(aw_character.progress[sk]*100),(long)raised_n,
            raised_n==1?"":"s",(long)aw_character.level_progress,(long)aw_levelup_rules.total);
        if(aw_character.skill_mod[sk])Con_Printf(" (modified %ld)",(long)aw_character.skills[sk]);
        Con_Printf("\n");
        return;
    }
    if(!Q_strcasecmp((char *)w,"book")){
        /* the first read of a skill book, as opening it in the reader does (no reader shown) */
        int index,book_skill;
        if(Cmd_Argc()<3){Con_Printf("Usage: dbg levelup book BOOK_ID\n");return;}
        if(!skill_book(Cmd_Argv(2),&index,&book_skill)){Con_Printf("%s is not a skill book of this image.\n",Cmd_Argv(2));return;}
        AW_DebugUse(AW_DEBUG_USE_STATS);   /* SAVE-ANCESTRY-75: the debug-use mark */
        if(!AW_LevelupBookRead(Cmd_Argv(2)))Con_Printf("%s: read before (read list bit %ld); no raise.\n",Cmd_Argv(2),(long)index);
        else Con_Printf("%s: %s %ld\n",Cmd_Argv(2),AW_StatsSkillName(book_skill),(long)aw_character.skills[book_skill]);
        return;
    }
    if(!Q_strcasecmp((char *)w,"read")){
        /* the reader on a placed book of this map by its reference, as E on it opens it (the raise comes from there) */
        unsigned long ref=Cmd_Argc()>2?(unsigned long)atol(Cmd_Argv(2)):0;
        if(!ref){Con_Printf("Usage: dbg levelup read REFERENCE\n");return;}
        /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: from within the use key's reach of the book, as E on it (the assisted lane:
         * no check, said); before, from anywhere on the map */
        if(!AW_InteractUseRange(ref,"book",reach,sizeof(reach))){Con_Printf("dbg levelup read: REFUSED: %s\n",reach);return;}
        Con_Printf("dbg levelup read reach: %s\n",reach);
        if(!aw_book_reader || !aw_book_reader((unsigned)ref))Con_Printf("No readable book %lu on this map.\n",ref);
        else if(key_dest==key_console)Con_ToggleConsole_f();
        return;
    }
    if(!Q_strcasecmp((char *)w,"check")){
        if(box_open())return;
        Con_Printf("No level-up yet: level progress %ld/%ld.\n",(long)aw_character.level_progress,(long)aw_levelup_rules.total);return;
    }
    if(!Q_strcasecmp((char *)w,"rest")){
        int hours=Cmd_Argc()>2?atoi(Cmd_Argv(2)):8;
        if(hours<1 || hours>24){Con_Printf("Usage: dbg levelup rest [hours 1..24, default 8]\n");return;}
        /* REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: the one enemies check of every rest and wait (aw_wait.c) */
        if(AW_RestEnemiesNear(svs.clients?svs.clients[0].edict:NULL,NULL,0)>0){Con_Printf("You cannot rest with enemies nearby.\n");return;}
        if(!AW_ClockAdvance(hours*3600000)){Con_Printf("Clock state unavailable.\n");return;}
        Con_Printf("Rested %ld hour%s.\n",(long)hours,hours==1?"":"s");
        if(!box_open())Con_Printf("No level-up yet: level progress %ld/%ld.\n",(long)aw_character.level_progress,(long)aw_levelup_rules.total);
        return;
    }
    if(!Q_strcasecmp((char *)w,"bed")){
        /* the rest window as the bed with reference REF would open it (its ownership, rest even in a no-sleep cell) */
        unsigned long ref=Cmd_Argc()>2?(unsigned long)atol(Cmd_Argv(2)):0;
        if(!ref){Con_Printf("Usage: dbg levelup bed REFERENCE\n");return;}
        /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: from within the use key's reach of the bed (dbg rest N bed REF's check) */
        if(!AW_InteractUseRange(ref,"bed",reach,sizeof(reach))){Con_Printf("dbg levelup bed: REFUSED: %s\n",reach);return;}
        Con_Printf("dbg levelup bed reach: %s\n",reach);
        if(!AW_RestOpen(ref))Con_Printf("The bed %lu did not open the rest window.\n",ref);
        return;
    }
    Con_Printf("Usage: dbg levelup [show / use SKILL [N [TYPE]] / raise SKILL [N] / book ID / read REF / check / rest [HOURS] / bed REF]\n");
}
/* CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71: the class the registration's questions gave is shown with its picture (OpenMW 0.51
 * mwgui/class.cpp setClassImage: textures/levelup/<class id>.dds, the level-up box's own pictures): levelup/<id>.awi at X Y,
 * read when the class changes (aw_character.c asks it off the screen first, so no frame reads the disk) and held only
 * while that window shows it (8 KB); ID NULL frees it. 1 drawn. */
static unsigned char *class_art;
static int class_art_w,class_art_h;
static char class_art_id[64];
static int class_art_draw(const char *id,int x,int y)
{
    char path[96];int i;
    if(!id){if(class_art)free(class_art);class_art=NULL;class_art_id[0]=0;class_art_w=class_art_h=0;return 0;}
    if(!*id || strlen(id)>=sizeof(class_art_id))return 0;
    if(!class_art || strcmp(class_art_id,id)){
        if(!class_art && !(class_art=AW_TryMalloc(PIC_W*PIC_H)))return 0;
        snprintf(path,sizeof(path),"levelup/%s.awi",id);
        for(i=0;path[i];i++)if(path[i]>='A' && path[i]<='Z')path[i]+=32;
        if(!awi_load(path,class_art,PIC_W,PIC_H,&class_art_w,&class_art_h))class_art_w=class_art_h=0;
        strcpy(class_art_id,id);
    }
    if(!class_art_w || x<0 || y<0)return 0;
    blit(class_art,class_art_w,class_art_h,x,y);return 1;
}
extern int (*aw_worldui_game_text)(const char *key,char *out,int size);   /* aw_worldui.c: the inventory's refusals */
void AW_LevelupInit(void){Cmd_AddCommand("aw_levelup",levelup_command);aw_worldui_game_text=game_text;aw_chargen_class_art=class_art_draw;
                          Cmd_AddCommand("aw_setattr",setattr_command);
    Cmd_AddCommand("aw_setattr_value",setattr_value_command);   /* the menu's value box (its Enter), no catalogue row */}   /* dbg setattr (DBG-SET-ATTRIBUTES-73) */
