/* SPDX-License-Identifier: GPL-2.0-or-later
 * SKILL-BOOKS-MISSING-62: a skill book read by every route the book reader has (aw_reader.c), with the real reader,
 * the real levelling (aw_levelup.c, aw_levelup_rules.c) and the image's files written here into the fixture's folder
 * (books.awb as tools/prepare_books.py writes it, levelup/books.txt and levelup/settings.txt as tools/prepare_levelup.py
 * writes them). The rule: OpenMW 0.53 mwworld/actionread.cpp makes no difference between a book read where it lies
 * and one read from the inventory: the first read of a skill book raises its skill by one (the "book" source, with
 * sBookSkillMessage before the skill line and the skill-raise sound, counted toward the level as any raise) and flags
 * the book as used; a book flagged before raises nothing. So here: a placed book read where it lies (E on it, the
 * aw_book_reader hook) and a carried one read from the inventory window (the aw_worldui_read hook, which a book
 * bought, given, taken from a container or picked up is read by) each raise their skill once; a second read of the
 * same book by either route raises nothing; a book without a skill raises nothing; taking the read book raises
 * nothing more. The save of the read marks: tests/aga_character_state_test.c. */
#include "quakedef.h"
#include "aw_character.h"
#include "aw_levelup.h"
#include "aw_inventory.h"
#include "aw_textdef.h"
#include "aw_statswin.h"
#include <assert.h>
#include <stdarg.h>
#include <sys/stat.h>

keydest_t key_dest=key_game;
viddef_t vid;                                  /* the reader's picture view draws on it (tests/aga_bookpictures_test.c) */
aw_character_t aw_character;
aw_class_t aw_classes[32];
int aw_stats_level_total;
int (*aw_book_reader)(unsigned reference);     /* aw_inventory.c defines it; the reader sets it on its first draw */
int (*aw_worldui_read)(const char *id);        /* aw_worldui.c defines it; the reader sets it on its first draw */
int (*aw_worldui_in_combat)(void);             /* BOOK-READ-IN-COMBAT-70: the same, the inventory's fight question */
static int fighting;
int AW_PlayerInCombat(void){return fighting;} /* aw_combat.c: a hostile fighter fights the player */
int AW_CharacterClassCount(void){return 1;}
void IN_AWClearButtons(void){}
int AW_UIColor(int r,int g,int b){return (r+g+b)&255;}
void AW_UIFill(int x,int y,int w,int h,int c){(void)x;(void)y;(void)w;(void)h;(void)c;}
void AW_UITextBox(int x,int y,int w,int h,const char *s,int c){(void)x;(void)y;(void)w;(void)h;(void)s;(void)c;}
void AW_UIBookBegin(void){}
void AW_UIBookEnd(void){}
/* one line of the reader's page: up to the line break */
const char *AW_UILine(const char *p,int width,char *out,int size){
    int n=0;(void)width;
    while(p[n] && p[n]!='\n' && p[n]!='\f' && n<size-1){out[n]=p[n];n++;}
    out[n]=0;p+=n;
    if(*p=='\n')p++;
    return p;
}
/* the placed books of the place: reference 1 to 5; 5 belongs to someone (its Take is Steal) */
static const char *placed[6]={NULL,"bookskill_long_blade1","bookskill_long_blade1","bookskill_restoration2","bk_plain",
                              "bk_plain"};
int AW_PlacedBook(unsigned reference,char *id,int *owned){
    if(reference<1 || reference>5)return 0;
    strcpy(id,placed[reference]);*owned=reference==5;return 1;
}
static int taken,take_answer=1;
int AW_PlacedTake(unsigned reference){(void)reference;taken++;return take_answer;}
void AW_ReaderInit(void);
void AW_TextDefinesPlayer(aw_textdef_values_t *v){memset(v,0,sizeof(*v));}
int AW_TextDefines(char *out,int capacity,const char *source,const aw_textdef_values_t *v){
    (void)v;snprintf(out,capacity,"%s",source);return 1;
}
int COM_FOpenFile(char *name,FILE **file){
    FILE *f=fopen(name,"rb");long n;
    *file=NULL;
    if(!f)return -1;
    fseek(f,0,SEEK_END);n=ftell(f);fseek(f,0,SEEK_SET);
    *file=f;return (int)n;
}
/* the console: every line kept (the last one), and dbg reader's handler as the engine registers it, with its words */
static char said[512];
void Con_Printf(char *fmt,...){
    va_list a;va_start(a,fmt);vsnprintf(said,sizeof(said),fmt,a);va_end(a);fputs(said,stderr);
}
static xcommand_t reader_handler;static char *words[3];static int word_count;
void Cmd_AddCommand(char *name,xcommand_t function){if(!strcmp(name,"aw_reader"))reader_handler=function;}
int Cmd_Argc(void){return word_count;}
char *Cmd_Argv(int arg){return arg<word_count?words[arg]:"";}
static void dbg_reader(char *word){
    words[0]="aw_reader";words[1]=word;word_count=word?2:1;said[0]=0;
    assert(reader_handler);reader_handler();
}
/* the Inventory window allowed or not (PRISON-SHIP-ITEMS-TAKEABLE-65: no Take before it) */
static int inventory_allowed=1;
static int inventory_now(void){return inventory_allowed;}
const char *AW_StatsSkillName(int i){return i==5?"Long Blade":i==15?"Restoration":"Other";}
/* the raise line and the sound */
static int notices,sounds;static char notice[400],sound[64];
void AW_UIHeldNotice(const char *text,double duration,double hold){
    (void)duration;assert(hold>0);notices++;snprintf(notice,sizeof(notice),"%s",text);
}
void S_LocalSoundBeside(char *s){sounds++;snprintf(sound,sizeof(sound),"%s",s);}

static void write_file(const char *name,const void *data,size_t size){
    FILE *f=fopen(name,"wb");
    assert(f && fwrite(data,1,size,f)==size);fclose(f);
}
static void put32(unsigned char *p,unsigned long v){p[0]=v&255;p[1]=(v>>8)&255;p[2]=(v>>16)&255;p[3]=(v>>24)&255;}
/* books.awb: "AWB1", the count, the Take and Close words (16 bytes each), the index sorted by id (32-byte id, offset,
 * size), then each book's "title\ntext" */
static void write_books(void){
    static const char *ids[3]={"bk_plain","bookskill_long_blade1","bookskill_restoration2"};
    static const char *texts[3]={"A Plain Book\nNothing to learn here.","The Art of the Blade\nKeep the edge true.",
                                 "Notes on Healing\nMend the body, mend the mind."};
    unsigned char out[1024];size_t at=8+32+3*40;int i;
    memset(out,0,sizeof(out));
    memcpy(out,"AWB1",4);put32(out+4,3);memcpy(out+8,"Take",4);memcpy(out+24,"Close",5);
    for(i=0;i<3;i++){
        unsigned char *row=out+40+i*40;size_t n=strlen(texts[i]);
        strcpy((char *)row,ids[i]);put32(row+32,(unsigned long)at);put32(row+36,(unsigned long)n);
        memcpy(out+at,texts[i],n);at+=n;
    }
    write_file("books.awb",out,at);
}
/* levelup/settings.txt with the shipped game settings' values and the game's lines */
static void write_levelling(void){
    static const char *const sets[22]={"fMajorSkillBonus 0.75","fMinorSkillBonus 1","fMiscSkillBonus 1.25",
        "fSpecialSkillBonus 0.8","fLevelUpHealthEndMult 0.1","iLevelupTotal 10","iLevelupMajorMult 1",
        "iLevelupMinorMult 1","iLevelupMajorMultAttribute 1","iLevelupMinorMultAttribute 1",
        "iLevelupMiscMultAttriubte 1","iLevelupSpecialization 1","iLevelUp01Mult 2","iLevelUp02Mult 2",
        "iLevelUp03Mult 2","iLevelUp04Mult 2","iLevelUp05Mult 3","iLevelUp06Mult 3","iLevelUp07Mult 3",
        "iLevelUp08Mult 4","iLevelUp09Mult 4","iLevelUp10Mult 5"};
    static const int attribute[27]={5,5,5,0,0,0,0,5,4,1,2,2,6,1,2,2,1,4,1,3,0,3,4,3,6,6,4};
    static const int special[27]={0,0,0,0,0,0,0,0,2,1,1,1,1,1,1,1,1,1,2,2,2,2,2,2,2,2,2};
    char text[4096];int o,i;
    o=snprintf(text,sizeof(text),"AWLU1\n");
    for(i=0;i<22;i++)o+=snprintf(text+o,sizeof(text)-o,"set %s\n",sets[i]);
    for(i=0;i<27;i++)o+=snprintf(text+o,sizeof(text)-o,"skill %d %d %d 1 1 1 1\n",i,attribute[i],special[i]);
    o+=snprintf(text+o,sizeof(text)-o,"sound skillraise fx/skillraise.wav\n"
                "text sNotifyMessage39 Your %%s skill increased to %%d.\n"
                "text sBookSkillMessage Test: the book taught you.\n"
                "text sInventoryMessage4 Test: no reading in a fight.\n"
                "gmst fMagicSunBlockedMult 0.5\n");
    write_file("levelup/settings.txt",text,(size_t)o);
    /* the read list: one row per book with a skill (Long Blade 5, Restoration 15), the folded id */
    o=snprintf(text,sizeof(text),"AWLB1\nbook 0 5 bookskill_long_blade1\nbook 1 15 bookskill_restoration2\n");
    write_file("levelup/books.txt",text,(size_t)o);
}
static void close_book(void){assert(AW_ReaderActive());assert(AW_ReaderKey(K_ESCAPE));assert(!AW_ReaderActive());}

int main(void)
{
    aw_character_t before;int i;
    mkdir("levelup",0777);write_books();write_levelling();
    /* a combat class: majors Long Blade (5), Block, Heavy Armor, Athletics, Armorer; minors Axe, Spear, Blunt, Medium,
     * Hand-to-hand (CLDT pairs: even minor, odd major); Restoration (15) is a misc skill */
    {static const unsigned char pairs[10]={6,5,7,0,4,3,2,8,26,1};memcpy(aw_classes[0].skills,pairs,10);}
    aw_character.valid=1;aw_character.level=1;aw_character.clas=0;
    for(i=0;i<27;i++)aw_character.skills[i]=20;
    aw_character.progress[5]=.25f;
    /* the reader's first draw switches its hooks on (Read in the inventory, E on a placed book) */
    AW_ReaderDraw();
    assert(aw_book_reader && aw_worldui_read && !AW_ReaderActive());
    /* BOOK-READ-IN-COMBAT-70: and the inventory's question whether the player fights (the window refuses a carried book
     * then, with the game's own line from this file: OpenMW 0.53 mwworld/actionread.cpp 30-38) */
    assert(aw_worldui_in_combat==AW_PlayerInCombat);
    {char line[128];float v=0;
     assert(AW_LevelupGameText("sInventoryMessage4",line,sizeof(line)) && !strcmp(line,"Test: no reading in a fight."));
     /* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: a game setting another rule reads ("gmst" lines), and one the image has not */
     assert(AW_LevelupGameValue("fMagicSunBlockedMult",&v) && v==0.5f);
     v=7;assert(!AW_LevelupGameValue("fNotInTheFile",&v) && v==7);}

    /* 1. a placed skill book read where it lies: Long Blade 20 -> 21, the book's line, the skill line, the sound, one
     *    point of level progress (a major skill); the skill's own progress is kept (only a raise by use clears it) */
    assert(aw_book_reader(1));
    assert(aw_character.skills[5]==21 && notices==1 && sounds==1 && !strcmp(sound,"fx/skillraise.wav"));
    assert(!strcmp(notice,"Test: the book taught you. Your Long Blade skill increased to 21."));
    assert(aw_character.level_progress==1 && aw_character.raises[0]==1 && aw_character.special[0]==1);
    assert(aw_character.progress[5]==.25f && (aw_character.books_read[0]&1UL));
    close_book();assert(!taken);
    /* 2. the same book again: read from the inventory (picked up, or another copy bought) and where another copy lies:
     *    the reader opens, nothing rises */
    before=aw_character;
    assert(aw_worldui_read("bookskill_long_blade1"));
    assert(aw_character.skills[5]==21 && notices==1 && sounds==1);close_book();
    assert(aw_book_reader(2));
    assert(aw_character.skills[5]==21 && notices==1 && sounds==1);close_book();
    assert(!memcmp(&aw_character,&before,sizeof(before)));

    /* 3. a skill book read first from the inventory (bought, given, taken from a container): Restoration 20 -> 21, the
     *    same lines and sound; a misc skill adds no level progress but counts for its attribute (Willpower) */
    assert(aw_worldui_read("bookskill_restoration2"));
    assert(aw_character.skills[15]==21 && notices==2 && sounds==2);
    assert(!strcmp(notice,"Test: the book taught you. Your Restoration skill increased to 21."));
    assert(aw_character.level_progress==1 && aw_character.raises[2]==1 && aw_character.special[1]==1);
    assert(aw_character.books_read[0]==3UL);
    close_book();
    /* ... and again from the inventory, and where a copy lies: nothing */
    before=aw_character;
    assert(aw_worldui_read("bookskill_restoration2"));close_book();
    assert(aw_book_reader(3));close_book();
    assert(notices==2 && sounds==2 && !memcmp(&aw_character,&before,sizeof(before)));

    /* 4. a book without a skill, by both routes: read, nothing rises, nothing marked */
    assert(aw_book_reader(4));close_book();
    assert(aw_worldui_read("bk_plain"));close_book();
    assert(notices==2 && !memcmp(&aw_character,&before,sizeof(before)));

    /* 5. a read placed book taken (E in the reader): taken into the pack, nothing more rises */
    assert(aw_book_reader(1));assert(AW_ReaderKey('e'));assert(!AW_ReaderActive() && taken==1);
    assert(notices==2 && !memcmp(&aw_character,&before,sizeof(before)));

    /* 6. no book of that id in the image: the inventory's Read refuses, nothing changes */
    assert(!aw_worldui_read("bookskill_missing") && !AW_ReaderActive() && !memcmp(&aw_character,&before,sizeof(before)));

    /* 7. BOOK-READ-IN-COMBAT-70: in a fight a book that lies in the world is still read where it lies (the original
     *    allows it, so it can be picked up: actionread.cpp 32-34); the carried one is the inventory window's refusal */
    fighting=1;assert(aw_worldui_in_combat());
    assert(aw_book_reader(4));close_book();
    fighting=0;

    /* 8. DBGSCRIPT-READER-CLOSE-TAKE-75: dbg reader, the reader's own Take and Close for a script, which presses no
     *    key (a quest note read where it lies held the scripted run: no save while a book is open) */
    AW_ReaderInit();aw_inventory_allowed=inventory_now;
    dbg_reader(NULL);assert(!strcmp(said,"reader: closed\n"));
    dbg_reader("take");assert(!strcmp(said,"reader: take: FAILED: no book or scroll is open\n"));
    /* a placed book: status names it and its buttons; close is its Close, nothing taken */
    i=taken;assert(aw_book_reader(4));
    dbg_reader("status");
    assert(!strcmp(said,"reader: open: \"A Plain Book\" (bk_plain, reference 4), page 1 of 1; Take or Close\n"));
    dbg_reader("close");assert(!AW_ReaderActive() && taken==i);
    assert(!strcmp(said,"reader: close: done: \"A Plain Book\" (bk_plain)\n"));
    /* take is its Take: into the pack, the reader closed */
    assert(aw_book_reader(4));dbg_reader("take");assert(!AW_ReaderActive() && taken==i+1);
    assert(!strcmp(said,"reader: take: done: \"A Plain Book\" (bk_plain, reference 4) taken\n"));
    /* an owned one: its Take is Steal */
    assert(aw_book_reader(5));dbg_reader("status");assert(strstr(said,"(bk_plain, reference 5)") && strstr(said,"; Steal or Close\n"));
    dbg_reader("take");assert(!AW_ReaderActive() && taken==i+2);
    assert(!strcmp(said,"reader: take: done: \"A Plain Book\" (bk_plain, reference 5) stolen\n"));
    /* before the Inventory window is allowed the reader has no Take: refused, the reader left open; close still closes */
    inventory_allowed=0;assert(aw_book_reader(4));
    dbg_reader("status");assert(strstr(said,"; Close only (no Take before the Inventory window)\n"));
    dbg_reader("take");assert(AW_ReaderActive() && taken==i+2);
    assert(!strcmp(said,"reader: take: FAILED: no Take before the Inventory window is allowed\n"));
    dbg_reader("close");assert(!AW_ReaderActive());inventory_allowed=1;
    /* the pack refuses the take: the reader closes as its button does, and the line says it was not taken */
    take_answer=0;assert(aw_book_reader(4));dbg_reader("take");take_answer=1;
    assert(!AW_ReaderActive() && !strcmp(said,"reader: take: FAILED: \"A Plain Book\" (bk_plain, reference 4) was not taken\n"));
    /* a carried book read from the inventory: Close only */
    assert(aw_worldui_read("bk_plain"));dbg_reader("take");
    assert(AW_ReaderActive() && !strcmp(said,"reader: take: FAILED: \"A Plain Book\" has Close only\n"));
    dbg_reader("close");assert(!AW_ReaderActive());
    assert(!strcmp(said,"reader: close: done: \"A Plain Book\" (bk_plain)\n"));
    dbg_reader("open");assert(!strcmp(said,"reader: usage: dbg reader [status / take / close / view N / original / back]\n"));
    assert(!memcmp(&aw_character,&before,sizeof(before)));
    puts("skill books ok: placed and carried reads raise once each, second reads by either route raise nothing; "
         "dbg reader takes and closes as the reader's buttons do");
    return 0;
}
