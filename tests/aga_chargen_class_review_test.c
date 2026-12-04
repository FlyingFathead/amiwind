/* SPDX-License-Identifier: GPL-2.0-or-later */
/* CHARGEN-CENSUS-57 (a): the class page is a clickable, scrolled list with the class's specialization,
 * favored attributes and major/minor skills; the review sheet shows level, race/class/sign, health, magicka
 * and fatigue, and the skills grouped major, minor and miscellaneous.
 * CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71: the class step opens on the original's choice of the three ways and Back (not the
 * list); the questions one at a time, each read aloud and its reading stopped when answered; the generated class in its
 * own window (Back to the choice, OK takes it); the list and the own class with Back to the choice; the choice's Back
 * opens the race window, whose OK comes back to the choice; the review's class opens the choice. */
#include "quakedef.h"
server_t sv;server_static_t svs;
#include "aw_save.h"
#include <assert.h>
keydest_t key_dest=key_game;
void IN_AWClearButtons(void){}
viddef_t vid;int scr_copyeverything;double host_frametime=.02;
static byte frame[340*207];
int AW_UIMode(void){return 2;}
int AW_ModalBlackBackground(void){return 1;}
void AW_HeadDraw(int x,int y,int w,int h,float angle){}
int AW_UIColor(int r,int g,int b){return r*65536+g*256+b;}   /* distinct colours: gold 223,199,144, dim 84,76,61 */
#define GOLD_COLOUR (223*65536+199*256+144)
#define DIM_COLOUR (84*65536+76*256+61)
/* the scroll triangles (CLASS-LIST-LAYOUT-62): 1-high fills of the list's width in the zones above and below it */
static int up_lines,down_lines,up_colour,down_colour,up_widths[8],down_widths[8];
static int grey_dots;   /* single black dots (a greyed-out button: the choice's questions without the questions file) */
static int rules[8],rule_count,skill_x[16],skill_y[16],skill_n;   /* CLASS-LIST-LAYOUT-62 */
void AW_UIText(int x,int y,const char *s,int color);
int AW_UIWidth(const char *s){return (int)strlen(s)*6;}
void AW_UIFill(int x,int y,int w,int h,int color){
    assert(x>=0 && y>=0 && x+w<=320 && y+h<=200);
    if(x==128 && w==180 && h==1 && rule_count<8)rules[rule_count++]=y;
    if(h==1 && x>=10 && x+w<=122 && w%2==1 && w<=13){   /* a triangle line: above the list (y 25-31) or below it (146-152) */
        if(y>=25 && y<32 && up_lines<8){up_widths[up_lines++]=w;up_colour=color;}
        if(y>=146 && y<156 && down_lines<8){down_widths[down_lines++]=w;down_colour=color;}
    }
    if(w==1 && h==1 && color==0)grey_dots++;
}
static int boxes,box_rect[4];   /* the boxes drawn, the last one's place */
void AW_UIBox(int x,int y,int w,int h){assert(x>=0 && y>=0 && x+w<=320 && y+h<=200);boxes++;box_rect[0]=x;box_rect[1]=y;box_rect[2]=w;box_rect[3]=h;}
int AW_UICursor(int x,int y){(void)x;(void)y;return 0;}   /* aw_ui.c (CURSOR-MW-58): AmiWind's own cursor here */
static char seen[64][96];static int seen_count;
void AW_UITextBox(int x,int y,int w,int h,const char *s,int color){
    assert(x>=0 && y>=0 && x+w<=320 && y+h<=200 && strlen(s)<96);
    if(seen_count<64)strcpy(seen[seen_count++],s);
}
void AW_UIText(int x,int y,const char *s,int color){
    assert(strlen(s)<96);
    if(seen_count<64)strcpy(seen[seen_count++],s);
    if(skill_n<16){skill_x[skill_n]=x;skill_y[skill_n]=y;skill_n++;}
}
/* UI-CHARGEN-CLASS-FONT-67: the own class window's rows in the console font (aw_console_glyphs.c): recorded like any
 * other text, inside the screen */
void AW_SmallStringColor(int x,int y,int width,const char *s,int color){
    (void)color;assert(x>=0 && y>=0 && x+width<=320 && y+5<=200 && strlen(s)<96);
    if(seen_count<64)strcpy(seen[seen_count++],s);
}
/* the house button (aw_ui.c AW_UIButton): the fixture records its text box like any other text; the focused one's label
 * and the buttons' places (the choice window's four, a question's three answers) */
static char focused[96];static int buttons,button_rect[8][4];
static void button_seen(int x,int y,int w,int h){if(buttons<8){button_rect[buttons][0]=x;button_rect[buttons][1]=y;button_rect[buttons][2]=w;button_rect[buttons][3]=h;}buttons++;}
void AW_UIButton(int x,int y,int w,int h,const char *s,int lit,int colour){(void)lit;button_seen(x,y,w,h);if(*s)AW_UITextBox(x,y,w,h,s,colour);}
void AW_UIButtonFocus(int x,int y,int w,int h,const char *s,int on,int colour){
    button_seen(x,y,w,h);if(on){strncpy(focused,s,95);focused[95]=0;}if(*s)AW_UITextBox(x,y,w,h,s,colour);}
/* the box pipeline's centred lines (aw_ui.c): a class question's text, recorded whole */
int AW_UIHeight(void){return 14;}
int AW_UICenteredLinesInk(int w,const char *text,int most){int n=((int)strlen(text)*6+w-17)/(w-16);if(n>most)n=most;return n?(n-1)*14+12:0;}
void AW_UICenteredLinesUpTo(int x,int y,int w,int h,const char *text,int most){
    (void)most;assert(x>=0 && y>=0 && x+w<=320 && y+h<=200 && strlen(text)<96);if(seen_count<64)strcpy(seen[seen_count++],text);}
static int shown(const char *s){int i;for(i=0;i<seen_count;i++)if(!strcmp(seen[i],s))return 1;return 0;}
/* the officer's reading of a question (aw_intro.c through aw_chargen_voice): the stems asked, the stops */
static int voices,voice_stops;static char voice_stem[32];
static int voice(const char *stem){voices++;strncpy(voice_stem,stem,31);voice_stem[31]=0;return 1;}
static void voice_stop(void){voice_stops++;}
/* the generated class's picture (aw_levelup.c through aw_chargen_class_art): the id asked, freed */
static int arts_drawn;static char art_id[64];
static int class_art(const char *id,int x,int y){if(!id){art_id[0]=0;return 0;}strcpy(art_id,id);if(x>=0)arts_drawn++;return x>=0;}
/* the hint rows drawn: texts that name keys ("Enter:") */
static int hint_rows(void){int i,n=0;for(i=0;i<seen_count;i++)if(strstr(seen[i],"Enter:"))n++;return n;}
static void draw(void){seen_count=rule_count=skill_n=up_lines=down_lines=buttons=boxes=0;focused[0]=0;AW_CharacterDraw();}
/* both triangles drawn as a quarter-turned race arrow (7 lines, widths 1,3,..13 up; 13,11,..1 down); colours given */
static void check_arrows(int up_colour_want,int down_colour_want){
    int j;
    assert(up_lines==7 && down_lines==7 && up_colour==up_colour_want && down_colour==down_colour_want);
    for(j=0;j<7;j++){assert(up_widths[j]==2*j+1 && down_widths[j]==13-2*j);}
}
void AW_UISmallBegin(void){}void AW_UISmallEnd(void){}
void AW_BirthArt(int index,int x,int y){}
void AW_HeadClear(void){}
int AW_HeadLoad(int a,int b){return 1;}
void Con_Printf(char *s,...){}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
/* character/spells.aws for step (b): two named spells (an ability and a power); "unnamed" is not in it */
static int opens,have_questions;
/* character/questions.awq for step (c): ten questions "Qn", answers "An-1".."An-3"; AWQ2 (have_questions 1) with each
 * question's voice stem "chargenqaN" (question 5 without one) and the windows' texts, AWQ1 (have_questions 2) without */
static const char *const texts[7]={"Way one: questions","Way two: the list","Way three: own","Go back","Reflect line",
                                   "Accept it","Another one"};
static void text_put(byte *raw,int *n,const char *text){int len=(int)strlen(text);raw[*n]=len;raw[*n+1]=0;memcpy(raw+*n+2,text,len);*n+=2+len;}
static int questions_file(FILE **f)
{
    static byte raw[4096];int n=5,q,s,v2=have_questions==1;
    memcpy(raw,v2?"AWQ2":"AWQ1",4);raw[4]=10;
    for(q=0;q<10;q++)for(s=0;s<(v2?5:4);s++){
        char text[128];
        if(!s)sprintf(text,"Q%d is a question long enough to need more than one line of text in the box",q+1);
        else if(s<4)sprintf(text,"A%d-%d",q+1,s);
        else if(q==4)text[0]=0;
        else sprintf(text,"chargenqa%d",q+1);
        text_put(raw,&n,text);
    }
    if(v2){raw[n++]=7;for(s=0;s<7;s++)text_put(raw,&n,texts[s]);}
    *f=fmemopen(raw,n,"rb");return n;
}
int COM_FOpenFile(char *s,FILE **f){
    static byte raw[6+2*113];long n=sizeof(raw);
    *f=NULL;
    if(!strcmp(s,"character/questions.awq"))return have_questions?questions_file(f):-1;
    if(strcmp(s,"character/spells.aws"))return -1;
    opens++;memset(raw,0,sizeof(raw));memcpy(raw,"AWS1",4);raw[4]=2;
    strcpy((char *)raw+6,"steed_power");strcpy((char *)raw+6+64,"Speed of the Steed");raw[6+112]=1;
    strcpy((char *)raw+119,"lady_power");strcpy((char *)raw+119+64,"Lady's Grace");raw[119+112]=5;
    *f=fmemopen(raw,n,"rb");return (int)n;
}
int main(void)
{
    int i;
    vid.width=320;vid.height=200;vid.rowbytes=340;vid.buffer=frame;
    aw_race_count=1;aw_birth_count=1;aw_part_count=4;aw_class_count=12;
    strcpy(aw_races[0].id,"nord");strcpy(aw_races[0].name,"Nord");
    strcpy(aw_births[0].id,"charioteer");strcpy(aw_births[0].name,"The Steed");
    for(i=0;i<16;i++)aw_races[0].attributes[i]=40;
    for(i=0;i<aw_class_count;i++){
        int j;sprintf(aw_classes[i].id,"class%d",i);sprintf(aw_classes[i].name,"Class %d",i);
        aw_classes[i].attributes[0]=0;aw_classes[i].attributes[1]=5;aw_classes[i].special=i%3;
        for(j=0;j<10;j++)aw_classes[i].skills[j]=(byte)((i+j)%27);
    }
    for(i=0;i<4;i++){sprintf(aw_parts[i].id,"part%d",i);aw_parts[i].race=0;aw_parts[i].female=i/2;aw_parts[i].kind=i%2;}
    assert(AW_CharacterPreset("nord","class0","charioteer",0,"Hors"));
    /* CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71: the class step (EnableClassMenu) opens on the choice of the three ways and
     * Back, in a box of its own: not the class list (the old page opened the list at once, "Choose your class") */
    assert(AW_CharacterOpen(2));draw();
    assert(!shown("Choose your class") && !shown("Class 0") && !shown("Specialization: Combat"));
    assert(AW_CharacterClassWindow()==3 && buttons==4 && boxes==1 && box_rect[2]<316);
    /* without the questions file: AmiWind's own words, the questions greyed out and the focus on the list */
    assert(shown("Questions") && shown("Class list") && shown("Own class") && shown("Back") && !strcmp(focused,"Class list"));
    for(i=1;i<4;i++)assert(button_rect[i][1]>button_rect[i-1][1]+button_rect[i-1][3] && button_rect[i][0]==button_rect[0][0]);
    /* class page: list rows, details of the chosen class */
    AW_CharacterKey(K_ENTER);draw();
    assert(AW_CharacterClassWindow()==0 && shown("Choose your class") && shown("Back") && shown("OK"));
    assert(shown("Class 0") && shown("Class 6") && !shown("Class 7"));
    assert(!shown("Questions (Q)") && !shown("Make own (M)"));   /* the other ways are the choice's, not the list's */
    /* CLASS-LIST-LAYOUT-62: no "more" text; the race page's triangles turned up and down: at the top the one above is
     * dim and the one below is bright (more below) */
    assert(!shown("(more...)") && !shown("more below") && !shown("more above"));check_arrows(DIM_COLOUR,GOLD_COLOUR);
    assert(shown("Specialization: Combat") && shown("Favored: Strength, Endurance"));
    assert(shown("Major skills") && shown("Minor skills") && shown("Armorer") && shown("Block"));
    /* CLASS-LIST-LAYOUT-62: a rule above the skill headers (header text at y 60), one under them and one under the
     * lists; the five rows of the major and minor columns on the same fixed lines, between the rules */
    assert(rule_count==3 && rules[0]==58 && rules[1]==71 && rules[2]>rules[1]);
    assert(skill_n==10);
    for(i=0;i<5;i++){
        assert(skill_y[i*2]==skill_y[i*2+1]);                 /* the two columns share each row's line */
        assert(skill_x[i*2]<216 && skill_x[i*2+1]>=220);      /* the major column left, the minor right */
        assert(skill_y[i*2]>rules[1] && skill_y[i*2]+11<=rules[2]+1);
        if(i)assert(skill_y[i*2]-skill_y[i*2-2]==11);
    }
    /* a click on the fourth row picks Class 3 (mouse starts at 100,176) */
    AW_CharacterMouse(-50,-176+34+3*16+4);AW_CharacterKey(K_MOUSE1);draw();
    assert(shown("Specialization: Combat") && shown("Favored: Strength, Endurance"));
    for(i=0;i<8;i++)AW_CharacterKey(K_DOWNARROW);
    draw();assert(shown("Class 11") && !shown("Class 0") && !shown("(more...)") && !shown("more above") && shown("Specialization: Stealth"));
    check_arrows(GOLD_COLOUR,DIM_COLOUR);   /* at the end: more above, nothing below */
    AW_CharacterKey(K_ENTER);AW_CharacterKey(K_ENTER);
    assert(!AW_CharacterActive() && AW_CharacterDone()==2 && aw_character.clas==11);
    /* review sheet: level, names, derived stats, then grouped skills */
    assert(AW_CharacterOpen(4));draw();
    assert(shown("Hors, level 1") && shown("Nord  Class 11  The Steed"));
    {char want[96];sprintf(want,"Health %ld  Magicka %ld  Fatigue %ld",(long)aw_character.maximum[0],
        (long)aw_character.maximum[1],(long)aw_character.maximum[2]);assert(shown(want));}
    /* favored Strength and Endurance +10: health (50+50)/2, magicka Intelligence x1, fatigue Str+Wil+Agi+End */
    assert(aw_character.maximum[0]==50 && aw_character.maximum[1]==40 && aw_character.maximum[2]==180);
    AW_CharacterKey(K_RIGHTARROW);draw();assert(shown("Major skills"));
    /* class 11's majors are skills 12,14,16,18,20 (5 + 25), its minors 11,13,15,17,19 (5 + 10) */
    assert(shown("Illusion: 30") && aw_character.skills[12]==30);
    AW_CharacterKey(K_RIGHTARROW);draw();assert(shown("Minor skills"));
    assert(shown("Alteration: 15") && aw_character.skills[11]==15);
    AW_CharacterKey(K_RIGHTARROW);draw();assert(shown("Miscellaneous skills") && shown("Block: 5"));
    AW_CharacterKey(K_RIGHTARROW);draw();assert(shown("Miscellaneous skills"));
    for(i=0;i<5;i++){AW_CharacterKey(K_RIGHTARROW);draw();}
    AW_CharacterClose();
    /* (b) birthsign page: a list of the signs, the chosen sign's spells by name and kind, read once per sign */
    aw_birth_count=10;
    for(i=1;i<10;i++){aw_births[i]=aw_births[0];sprintf(aw_births[i].id,"sign%d",i);sprintf(aw_births[i].name,"Sign %d",i);}
    aw_births[0].power_count=1;strcpy(aw_births[0].powers[0],"steed_power");
    aw_births[2].power_count=2;strcpy(aw_births[2].powers[0],"lady_power");strcpy(aw_births[2].powers[1],"unnamed");
    opens=0;assert(AW_CharacterOpen(3) && opens==1);draw();draw();assert(opens==1);
    assert(shown("The Steed") && shown("Sign 6") && !shown("Sign 7") && !shown("(more...)"));check_arrows(DIM_COLOUR,GOLD_COLOUR);   /* the birthsign list too */
    assert(shown("Ability") && shown("Speed of the Steed"));
    AW_CharacterMouse(-50,-176+34+2*16+4);AW_CharacterKey(K_MOUSE1);draw();
    assert(opens==2 && shown("Power") && shown("Lady's Grace") && shown("unnamed") && !shown("Speed of the Steed"));
    for(i=0;i<7;i++)AW_CharacterKey(K_DOWNARROW);
    draw();assert(shown("Sign 9") && !shown("(more...)") && shown("none"));check_arrows(GOLD_COLOUR,DIM_COLOUR);
    AW_CharacterKey(K_ENTER);AW_CharacterKey(K_ENTER);
    assert(!AW_CharacterActive() && AW_CharacterDone()==3 && aw_character.birth==9);
    /* review's B goes to the signs and back to review */
    assert(AW_CharacterOpen(4));AW_CharacterKey('b');AW_CharacterKey(K_UPARROW);draw();assert(shown("Sign 8"));
    AW_CharacterKey(K_ENTER);assert(AW_CharacterActive());draw();assert(shown("Hors, level 1"));
    AW_CharacterClose();
    {
    /* (c) the answer-to-class rule (OpenMW 0.51 behaviour) on the real class IDs */
    static const char *ids[]={"acrobat","agent","archer","assassin","barbarian","bard","battlemage","crusader","healer",
        "knight","mage","monk","nightblade","pilgrim","rogue","scout","sorcerer","spellsword","thief","warrior","witchhunter"};
    static const struct {int c,m,s;const char *want;} rule[]={
        {8,1,1,"warrior"},{1,8,1,"mage"},{1,1,8,"thief"},{4,3,3,"rogue"},{5,2,3,"scout"},{5,3,2,"archer"},
        {6,3,1,"barbarian"},{6,1,3,"crusader"},{6,2,2,"knight"},{7,2,1,"warrior"},{3,4,3,"spellsword"},
        {2,5,3,"witchhunter"},{2,6,2,"sorcerer"},{3,6,1,"healer"},{1,6,3,"battlemage"},{2,7,1,"mage"},
        {3,2,5,"pilgrim"},{2,3,5,"monk"},{3,1,6,"agent"},{1,3,6,"assassin"},{2,2,6,"acrobat"},{2,1,7,"thief"},
        {0,0,10,"thief"},{3,3,4,"warrior"}};
    aw_class_t saved[32];int saved_count=aw_class_count,k;
    memcpy(saved,aw_classes,sizeof(saved));
    aw_class_count=21;
    for(i=0;i<21;i++){strcpy(aw_classes[i].id,ids[i]);strcpy(aw_classes[i].name,ids[i]);}
    for(k=0;k<(int)(sizeof(rule)/sizeof(rule[0]));k++){
        int got=AW_CharacterQuizClass(rule[k].c,rule[k].m,rule[k].s);
        assert(got>=0 && !strcmp(aw_classes[got].id,rule[k].want));
    }
    memcpy(aw_classes,saved,sizeof(saved));aw_class_count=saved_count;
    }
    /* (c) without questions in the build: the choice's first way is greyed out and cannot be taken, by keys or a click */
    have_questions=0;assert(AW_CharacterOpen(2));grey_dots=0;draw();assert(shown("Questions") && shown("Own class"));
    assert(grey_dots>100);   /* CHARGEN-BIRTHSIGN-REVIEW-58: greyed out, not only a colour its glyphs barely show */
    for(i=0;i<8;i++){AW_CharacterKey(K_UPARROW);draw();assert(strcmp(focused,"Questions"));}
    AW_CharacterMouse(-400,-400);AW_CharacterMouse(button_rect[0][0]+5,button_rect[0][1]+5);AW_CharacterKey(K_MOUSE1);
    draw();assert(AW_CharacterClassWindow()==3 && !shown("A1-1"));
    /* the old list keys of the other ways do nothing now */
    AW_CharacterKey('q');AW_CharacterKey('m');assert(AW_CharacterClassWindow()==3);
    AW_CharacterClose();
    /* the questions file of the format before (AWQ1): the questions, no voices, AmiWind's own words */
    have_questions=2;voices=0;aw_chargen_voice=voice;aw_chargen_voice_stop=voice_stop;
    assert(AW_CharacterOpen(2));grey_dots=0;draw();assert(!strcmp(focused,"Questions") && !grey_dots);
    AW_CharacterKey(K_ENTER);draw();assert(AW_CharacterClassWindow()==1 && shown("A1-2") && !voices);
    AW_CharacterClose();
    /* the review sheet before any name: no bare ", level 1" */
    {char kept[32];strcpy(kept,aw_story.name);aw_story.name[0]=0;
     assert(AW_CharacterOpen(4));draw();assert(shown("Level 1") && !shown(", level 1"));AW_CharacterClose();
     strcpy(aw_story.name,kept);}
    /* (c) the questions (AWQ2: the game's window texts, each question's voice line): one at a time in a box of their
     * own, the question over its three answers, no footer; each read aloud as it opens and its reading stopped when it
     * is answered or left; Escape goes back to the choice (no answer). Ten answers, all the first (combat): the Warrior
     * rule; here only class 4 is "Warrior" */
    {
    strcpy(aw_classes[4].id,"Warrior");
    have_questions=1;voices=voice_stops=0;aw_chargen_class_art=class_art;
    AW_CharacterOpen(2);draw();
    assert(shown(texts[0]) && shown(texts[1]) && shown(texts[2]) && shown(texts[3]) && !strcmp(focused,texts[0]));
    AW_CharacterKey(K_ENTER);draw();
    assert(AW_CharacterClassWindow()==1 && shown("A1-1") && shown("A1-3") && boxes==1 && buttons==3 && hint_rows()==0);
    {int found=0;for(i=0;i<seen_count;i++)if(!strncmp(seen[i],"Q1 is a",7))found=1;assert(found);}
    assert(!shown("Choose your class") && !shown(texts[3]) && !shown("OK"));
    assert(voices==1 && !strcmp(voice_stem,"chargenqa1") && !voice_stops);
    /* the answers stacked under the question, inside the screen */
    for(i=1;i<3;i++)assert(button_rect[i][1]>=button_rect[i-1][1]+button_rect[i-1][3] && button_rect[i][0]==button_rect[0][0]);
    AW_CharacterKey(K_ESCAPE);draw();
    assert(AW_CharacterClassWindow()==3 && voice_stops==1 && !shown("A1-1"));
    AW_CharacterKey(K_ENTER);draw();assert(AW_CharacterClassWindow()==1 && shown("A1-1") && voices==2);
    /* a click on the second answer answers it; the mouse picks the answer under it */
    AW_CharacterMouse(-400,-400);AW_CharacterMouse(button_rect[1][0]+4,button_rect[1][1]+4);draw();assert(!strcmp(focused,""));
    AW_CharacterKey(K_MOUSE1);draw();assert(shown("A2-1") && voices==3 && !strcmp(voice_stem,"chargenqa2") && voice_stops==2);
    for(i=0;i<3;i++){AW_CharacterKey('1');}                          /* questions 2-4: the first answers */
    draw();assert(shown("A5-1") && voices==5);                       /* question 5 has no voice line: none asked */
    for(i=0;i<5;i++)AW_CharacterKey(K_ENTER);
    draw();assert(shown("A10-1") && voices==10 && !strcmp(voice_stem,"chargenqa10"));
    /* the tenth answer: nine combat and one magic is the Warrior: its own window, its picture, the game's line and its two
     * buttons (Back: another class, OK: accept), the focus on OK */
    AW_CharacterKey(K_ENTER);draw();
    assert(AW_CharacterClassWindow()==4 && voice_stops==11 && shown("Class 4") && shown(texts[4]));
    assert(shown(texts[5]) && shown(texts[6]) && !strcmp(focused,texts[5]) && buttons==2 && boxes==1);
    assert(!strcmp(art_id,"Warrior") && arts_drawn==1);
    /* Back keeps the class chosen and goes to the choice; the list shows it */
    AW_CharacterKey(K_LEFTARROW);draw();assert(!strcmp(focused,texts[6]));
    AW_CharacterKey(K_ENTER);draw();assert(AW_CharacterClassWindow()==3 && !art_id[0] && !AW_CharacterDone());
    AW_CharacterKey(K_DOWNARROW);AW_CharacterKey(K_ENTER);draw();assert(AW_CharacterClassWindow()==0 && shown("Specialization: Magic"));
    {int k;for(k=0;k<seen_count && strcmp(seen[k],"Class 4");k++);assert(k<seen_count);}
    AW_CharacterClose();assert(!AW_CharacterDone());
    /* answered again, OK takes the class at once (the window is its own confirmation) */
    aw_character.clas=0;
    AW_CharacterOpen(2);AW_CharacterKey(K_ENTER);for(i=0;i<10;i++)AW_CharacterKey(K_ENTER);
    assert(AW_CharacterClassWindow()==4);AW_CharacterKey(K_ENTER);
    assert(!AW_CharacterActive() && AW_CharacterDone()==2 && aw_character.clas==4 && !art_id[0]);
    /* closed while a question is read: the reading stops */
    voice_stops=0;AW_CharacterOpen(2);AW_CharacterKey(K_ENTER);AW_CharacterClose();assert(voice_stops==1);
    /* the list: its Back button and Escape go back to the choice */
    AW_CharacterOpen(2);AW_CharacterKey(K_DOWNARROW);AW_CharacterKey(K_ENTER);draw();assert(AW_CharacterClassWindow()==0 && shown(texts[3]));
    AW_CharacterMouse(-400,-400);AW_CharacterMouse(190,176);AW_CharacterKey(K_MOUSE1);assert(AW_CharacterClassWindow()==3);
    AW_CharacterKey(K_ENTER);assert(AW_CharacterClassWindow()==0);   /* the focus stays on the list's way */
    AW_CharacterKey(K_ESCAPE);assert(AW_CharacterClassWindow()==3 && AW_CharacterActive());
    /* the choice's Back: the race window, whose OK comes back to the choice (not the end of the class step) */
    AW_CharacterKey(K_UPARROW);AW_CharacterKey(K_UPARROW);AW_CharacterKey(K_ENTER);draw();
    assert(AW_CharacterClassWindow()==-1 && shown("Choose your appearance"));
    for(i=0;i<5;i++)AW_CharacterKey(K_ENTER);
    assert(AW_CharacterActive() && !AW_CharacterDone() && AW_CharacterClassWindow()==3);
    /* Escape on the choice is the pause menu's (passed on) */
    assert(!AW_CharacterKey(K_ESCAPE) && AW_CharacterClassWindow()==3);
    AW_CharacterClose();
    /* the review's class opens the choice; a class taken there goes back to the review */
    assert(AW_CharacterOpen(4));AW_CharacterKey('c');assert(AW_CharacterClassWindow()==3);
    AW_CharacterKey(K_DOWNARROW);AW_CharacterKey(K_ENTER);AW_CharacterKey(K_ENTER);draw();
    assert(AW_CharacterActive() && shown("Hors, level 1") && !AW_CharacterDone());
    AW_CharacterClose();
    }
    /* (c) the own class: Long blade cannot be taken twice; OK makes "Custom class", and it rebuilds and saves */
    {
    aw_save_t source,decoded;static byte raw[AW_SAVE_BYTES];int n,slot;
    assert(AW_CharacterOpen(2));AW_CharacterKey(K_DOWNARROW);AW_CharacterKey(K_DOWNARROW);AW_CharacterKey(K_ENTER);
    draw();assert(AW_CharacterClassWindow()==2 && shown("Make your own class") && shown("Specialization"));
    /* one hint row (the footer's, lower left; the in-page one is gone), the Back button (the game's word), and Back is Esc */
    assert(hint_rows()==1 && shown("Arrows: change  Enter: next") && shown(texts[3]) && !shown("Arrows: choose  Enter: OK"));
    AW_CharacterMouse(-400,-400);AW_CharacterMouse(190,176);AW_CharacterKey(K_MOUSE1);
    draw();assert(AW_CharacterClassWindow()==3 && !shown("Make your own class"));
    AW_CharacterKey(K_ENTER);draw();assert(shown("Make your own class"));   /* the focus stays on the own class */
    AW_CharacterKey(K_ESCAPE);draw();assert(AW_CharacterClassWindow()==3 && !shown("Make your own class"));
    AW_CharacterKey(K_ENTER);draw();assert(shown("Make your own class"));
    AW_CharacterKey(K_RIGHTARROW);                                  /* from Class 4's Magic to Stealth */
    AW_CharacterKey(K_DOWNARROW);AW_CharacterKey(K_RIGHTARROW);     /* first favored: next attribute */
    for(i=0;i<12;i++)AW_CharacterKey(K_ENTER);                      /* to OK */
    /* OK makes the class and asks "Really choose" as the list does; Choose takes it */
    AW_CharacterKey(K_ENTER);draw();assert(shown("Really choose this character?") && shown("Custom class"));
    slot=aw_class_count;
    AW_CharacterKey(K_ENTER);assert(AW_CharacterDone()==2 && aw_character.clas==slot);
    assert(AW_CharacterClassCount()==aw_class_count+1 && aw_classes[slot].id[0]=='~' && strlen(aw_classes[slot].id)==24);
    {aw_class_t k=aw_classes[slot];int a,b;for(a=0;a<10;a++)for(b=0;b<a;b++)assert(k.skills[a]!=k.skills[b]);
     assert(k.special==2 && k.attributes[0]==1 && k.attributes[1]==5);}
    assert(AW_CharacterRebuild(&aw_character));
    memset(&source,0,sizeof(source));source.sequence=1;source.profile=1;source.character=aw_character;
    source.story=aw_story;source.story.stage=AW_STAGE_RELEASED;strcpy(source.scene,"seyda");strcpy(source.label,"x");
    source.story.hall=1;source.story.ship_disabled=1;source.story.captain=-1;source.state=aw_state;
    n=AW_SaveEncode(raw,sizeof(raw),&source);assert(n>0);
    memset(aw_classes[slot].id,0,64);assert(AW_CharacterClassCount()==aw_class_count);
    assert(AW_SaveDecode(raw,n,&decoded) && decoded.character.clas==slot && AW_CharacterClassCount()==aw_class_count+1);
    assert(aw_classes[slot].special==2 && !strcmp(aw_classes[slot].name,"Custom class"));
    /* a broken own-class ID is no class */
    strcpy(aw_classes[slot].id,"~911000102030405060708");assert(AW_CharacterClassCount()==aw_class_count);
    }
    return 0;
}
