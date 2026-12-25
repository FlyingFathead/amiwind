/* SPDX-License-Identifier: GPL-3.0-only
 * The debug-use mark (SAVE-ANCESTRY-75, aw_debuguse.h; tests/test_debug_use_mark.py): the session's word and the mark
 * in the save, through this tree's own codec.
 *   rules        the word (set per kind, New Game, a load of a marked, a clean and an unmarked save, the names); the
 *                codec: a clean save of this build differs from a save without the mark in the label's two last bytes
 *                and the checksum only; a mark with a kind adds feature 65536 and nothing else; both read back; a
 *                save without the mark reads as unknown, never as clean; the refusals (the feature without a kind, a
 *                kind without the feature, a feature bit past 65536, a label with no room for the mark)
 *   console      the original's console (aw_mwconsole.c): a line that ran sets its command's kind (the player's or
 *                another target's), a read, a sound or a target not found sets nothing
 *   write FILE MARKS   a save of one small game with the mark MARKS (hex; "none": the label's bytes as an older build
 *                writes them) into FILE, for the host tool's tests (tools/save_ancestry.py inspect, write, check)
 * Synthetic data only (no game data). */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "aw_story.h"
#include "aw_save.h"
#include "aw_debuguse.h"
#include "aw_mwconsole.h"
aw_race_t aw_races[16];aw_class_t aw_classes[32];aw_birth_t aw_births[16];aw_part_t aw_parts[384];
int aw_race_count=1,aw_class_count=1,aw_birth_count=1,aw_part_count=2;
static aw_save_t save,loaded;
static unsigned char a[AW_SAVE_MAX_BYTES],b[AW_SAVE_MAX_BYTES];

static uint32_t crc32(const unsigned char *p,int n)
{
    uint32_t crc=0xffffffffU;int i;
    while(n--){crc^=*p++;for(i=0;i<8;i++)crc=(crc>>1)^((crc&1)?0xedb88320U:0);}
    return crc^0xffffffffU;
}
static void recrc(unsigned char *d,int n){uint32_t c=crc32(d+12,n-12);d[8]=(unsigned char)c;d[9]=(unsigned char)(c>>8);
                                         d[10]=(unsigned char)(c>>16);d[11]=(unsigned char)(c>>24);}
static void game(const char *label)
{
    strcpy(aw_races[0].id,"race");strcpy(aw_classes[0].id,"class");strcpy(aw_births[0].id,"birth");
    strcpy(aw_parts[0].id,"head");strcpy(aw_parts[1].id,"hair");aw_parts[1].kind=1;
    AW_ItemsFree(&save.state);memset(&save,0,sizeof(save));
    save.sequence=3;save.profile=0x4321;strcpy(save.scene,"seyda");strcpy(save.story.name,"Player");
    save.story.stage=AW_STAGE_RELEASED;save.story.ship_disabled=1;save.story.captain=-1;
    save.character.valid=1;save.character.level=2;save.character.hair=1;
    save.position[0]=10;save.position[1]=-20;save.position[2]=30;save.angles[1]=45;
    strcpy(save.label,label);
    assert(AW_StateSet(&save.state,AW_GLOBAL,"CharGenState",-1));
    assert(AW_ItemAdd(&save.state,"gold_001",25));save.state.inventory.initialized=1;
}
static int encode(unsigned marks,int set,unsigned char *out)
{
    game("Quicksave");
    if(set)AW_SaveSetDebugMarks(&save,marks);
    return AW_SaveEncode(out,AW_SAVE_MAX_BYTES,&save);
}
/* the bytes A and B of N differ at, written into AT (the count) */
static int differ(const unsigned char *x,const unsigned char *y,int n,int *at,int most)
{
    int i,k=0;
    for(i=0;i<n;i++)if(x[i]!=y[i]){if(k<most)at[k]=i;k++;}
    return k;
}
static int decodes(const unsigned char *d,int n){
    int ok=AW_SaveDecode(d,n,&loaded);
    if(ok)AW_SaveRelease(&loaded);
    return ok;
}
static void rules(void)
{
    char text[200];int n,m,k,at[8],feature;unsigned marked;
    /* the word: one bit per kind, kept until New Game; a load is the loaded save's */
    AW_DebugUseReset();assert(AW_DebugUseWord()==0);
    AW_DebugUse(AW_DEBUG_USE_TELEPORT);AW_DebugUse(AW_DEBUG_USE_TELEPORT);AW_DebugUse(AW_DEBUG_USE_GOD);
    assert(AW_DebugUseWord()==((1U<<AW_DEBUG_USE_TELEPORT)|(1U<<AW_DEBUG_USE_GOD)));
    AW_DebugUse(-1);AW_DebugUse(14);AW_DebugUse(15);AW_DebugUse(99);
    assert(AW_DebugUseWord()==((1U<<AW_DEBUG_USE_TELEPORT)|(1U<<AW_DEBUG_USE_GOD)));
    AW_DebugUseReset();assert(AW_DebugUseWord()==0);
    AW_DebugUseLoaded(AW_DEBUG_USE_KEPT|(1U<<AW_DEBUG_USE_GYM));assert(AW_DebugUseWord()==(1U<<AW_DEBUG_USE_GYM));
    AW_DebugUseLoaded(AW_DEBUG_USE_KEPT);assert(AW_DebugUseWord()==0);                 /* a clean save: clean */
    AW_DebugUseLoaded(0);assert(AW_DebugUseWord()==AW_DEBUG_USE_UNKNOWN);              /* no mark kept: unknown */
    AW_DebugUseLoaded(1U<<AW_DEBUG_USE_GOD);assert(AW_DebugUseWord()==AW_DEBUG_USE_UNKNOWN);   /* no kept bit */
    AW_DebugUse(AW_DEBUG_USE_ITEMS);assert(AW_DebugUseWord()==(AW_DEBUG_USE_UNKNOWN|(1U<<AW_DEBUG_USE_ITEMS)));
    AW_DebugUseLoaded(AW_DEBUG_USE_KEPT|AW_DEBUG_USE_UNKNOWN);assert(AW_DebugUseWord()==AW_DEBUG_USE_UNKNOWN);
    AW_DebugUseReset();
    /* the names, every bit; the text */
    assert(!strcmp(AW_DebugUseName(0),"gym visit") && !strcmp(AW_DebugUseName(1),"teleport") &&
           !strcmp(AW_DebugUseName(2),"items given") && !strcmp(AW_DebugUseName(3),"god mode") &&
           !strcmp(AW_DebugUseName(4),"no-clip") && !strcmp(AW_DebugUseName(5),"stats set") &&
           !strcmp(AW_DebugUseName(6),"quest set") && !strcmp(AW_DebugUseName(7),"world changed") &&
           !strcmp(AW_DebugUseName(8),"time set") && !strcmp(AW_DebugUseName(9),"vanish") &&
           !strcmp(AW_DebugUseName(12),"kind 12") && !strcmp(AW_DebugUseName(14),"unknown history") &&
           !strcmp(AW_DebugUseName(15),"kept") && !strcmp(AW_DebugUseName(16),""));
    for(k=0;k<AW_DEBUG_USE_NAMED;k++)assert(AW_DebugUseFamily(k)[0]);
    assert(!AW_DebugUseFamily(14)[0] && !AW_DebugUseFamily(15)[0]);
    assert(AW_DebugUseText(0,text,sizeof(text))==-1 && !strncmp(text,"unknown",7));
    assert(AW_DebugUseText(AW_DEBUG_USE_KEPT,text,sizeof(text))==0 && !strcmp(text,"clean"));
    assert(AW_DebugUseText(AW_DEBUG_USE_KEPT|2U|8U,text,sizeof(text))==2 && !strcmp(text,"teleport, god mode"));
    assert(AW_DebugUseText(AW_DEBUG_USE_KEPT|AW_DEBUG_USE_UNKNOWN,text,sizeof(text))==0 && strstr(text,"unknown"));
    assert(AW_DebugUseText(AW_DEBUG_USE_KEPT|AW_DEBUG_USE_UNKNOWN|1U,text,sizeof(text))==1 &&
           !strncmp(text,"gym visit; before that unknown",30));
    AW_DebugUseText(AW_DEBUG_USE_KEPT|0x3fffU,text,12);assert(strlen(text)==11);   /* cut, never past its room */
    /* the codec: a save with no mark (an older build's bytes) and a clean save of this build differ in the label's two
     * last bytes (file bytes 98, 99) and the checksum only: the same form, the same length */
    n=encode(0,0,a);m=encode(AW_DEBUG_USE_KEPT,1,b);
    assert(n>100 && n==m);
    k=differ(a,b,n,at,8);
    assert(k==3 || k==4 || k==5);   /* byte 99 (0x80), and 1 to 4 bytes of the checksum (8..11) */
    {int i;for(i=0;i<(k<8?k:8);i++)assert((at[i]>=8 && at[i]<=11) || at[i]==99);}
    assert(a[98]==0 && a[99]==0 && b[98]==0 && b[99]==0x80);
    /* both read back: the older form as unknown (no mark kept: 0), the clean one as clean (kept, no kind) */
    assert(AW_SaveDecode(a,n,&loaded) && AW_SaveDebugMarks(&loaded)==0 && !strcmp(loaded.label,"Quicksave"));
    AW_DebugUseLoaded(AW_SaveDebugMarks(&loaded));assert(AW_DebugUseWord()==AW_DEBUG_USE_UNKNOWN);AW_SaveRelease(&loaded);
    assert(AW_SaveDecode(b,m,&loaded) && AW_SaveDebugMarks(&loaded)==AW_DEBUG_USE_KEPT && !strcmp(loaded.label,"Quicksave"));
    AW_DebugUseLoaded(AW_SaveDebugMarks(&loaded));assert(AW_DebugUseWord()==0);AW_SaveRelease(&loaded);
    /* a mark with kinds: feature 65536 (one more bit in the features word, the third byte's lowest) and the mark, nothing
     * else; it reads back whole; saved again, the same bytes */
    marked=AW_DEBUG_USE_KEPT|(1U<<AW_DEBUG_USE_TELEPORT)|(1U<<AW_DEBUG_USE_GOD)|(1U<<AW_DEBUG_USE_WORLD);
    n=encode(marked,1,a);
    assert(n==m);
    k=differ(a,b,n,at,8);
    feature=-1;
    {int i;for(i=0;i<(k<8?k:8);i++){
        if(at[i]==98 || at[i]==99 || (at[i]>=8 && at[i]<=11))continue;
        assert(feature<0);feature=at[i];}}
    assert(feature>99 && a[feature]==(b[feature]|1) && (b[feature]&1)==0);   /* bit 16 = the third byte's bit 0 */
    assert(a[98]==(unsigned char)(marked&255) && a[99]==(unsigned char)(marked>>8));
    assert(AW_SaveDecode(a,n,&loaded) && AW_SaveDebugMarks(&loaded)==marked);
    AW_DebugUseLoaded(AW_SaveDebugMarks(&loaded));
    assert(AW_DebugUseWord()==((1U<<AW_DEBUG_USE_TELEPORT)|(1U<<AW_DEBUG_USE_GOD)|(1U<<AW_DEBUG_USE_WORLD)));
    {int again=AW_SaveEncode(b,AW_SAVE_MAX_BYTES,&loaded);assert(again==n && !memcmp(a,b,(size_t)n));}
    AW_SaveRelease(&loaded);
    /* the unknown bit alone needs no feature (an older build that re-saves loses nothing: it reads unknown too) */
    n=encode(AW_DEBUG_USE_KEPT|AW_DEBUG_USE_UNKNOWN,1,b);
    k=differ(a,b,n,at,8);
    assert(n==m && b[99]==0xc0 && b[feature]==(a[feature]&0xfe));
    assert(AW_SaveDecode(b,n,&loaded) && AW_SaveDebugMarks(&loaded)==(AW_DEBUG_USE_KEPT|AW_DEBUG_USE_UNKNOWN));
    AW_SaveRelease(&loaded);
    /* kinds without the kept bit are no mark: written as they are, read back, no feature, unknown */
    n=encode(1U<<AW_DEBUG_USE_GOD,1,b);
    assert(n==m && b[feature]==(a[feature]&0xfe) && decodes(b,n));
    /* the refusals, each named */
    n=encode(marked,1,a);
    memcpy(b,a,(size_t)n);b[feature]&=0xfe;recrc(b,n);   /* a kind, the feature gone */
    assert(!decodes(b,n) && strstr(AW_SaveRefusedField(),"debug-use mark") &&
           strstr(AW_SaveRefusedField(),"without its feature bit"));
    n=encode(AW_DEBUG_USE_KEPT,1,b);
    b[feature]|=1;recrc(b,n);                            /* the feature, no kind */
    assert(!decodes(b,n) && strstr(AW_SaveRefusedField(),"feature bits") && strstr(AW_SaveRefusedField(),"no kind"));
    n=encode(marked,1,a);
    memcpy(b,a,(size_t)n);b[feature]|=2;recrc(b,n);      /* feature bit 131072: no build knows it */
    assert(!decodes(b,n) && strstr(AW_SaveRefusedField(),"feature bits") && strstr(AW_SaveRefusedField(),"0..131071"));
    game("Quicksave");strcpy(save.label,"File abcdefghijklmnopqrstuvwxy");   /* 30 characters: no room for the mark */
    assert(strlen(save.label)==30);
    AW_SaveSetDebugMarks(&save,AW_DEBUG_USE_KEPT);
    assert(!AW_SaveEncode(a,AW_SAVE_MAX_BYTES,&save) && strstr(AW_SaveRefusedField(),"label") &&
           strstr(AW_SaveRefusedField(),"29 characters"));
    game("Quicksave");strcpy(save.label,"File abcdefghijklmnopqrstuvwx");    /* 29: room, the longest label the game makes */
    AW_SaveSetDebugMarks(&save,marked);
    n=AW_SaveEncode(a,AW_SAVE_MAX_BYTES,&save);
    assert(n>0 && AW_SaveDecode(a,n,&loaded) && AW_SaveDebugMarks(&loaded)==marked &&
           !strcmp(loaded.label,"File abcdefghijklmnopqrstuvwx"));
    AW_SaveRelease(&loaded);
    AW_ItemsFree(&save.state);
    printf("debug-use mark: the word, the names, a clean save (2 bytes), a marked save (2 bytes and feature 65536), "
           "the unknown history and 4 refusals as expected\n");
}
/* the original's console (aw_mwconsole.c) through a host that finds every target but "nobody" */
static int con_commands,con_stats;
static void con_exec(const char *text){(void)text;}
static int con_command(const char *target,int command,const aw_mwcon_line_t *line,char *answer,int capacity){
    (void)command;(void)line;if(capacity)answer[0]=0;con_commands++;return strcmp(target,"nobody")!=0;}
static int con_stat(const char *target,int verb,int stat,float *value){
    (void)verb;(void)stat;*value=40;con_stats++;return strcmp(target,"nobody")!=0;}
static void con_print(const char *text){(void)text;}
static int con_table(const char *target,const aw_mwcon_line_t *line,char *answer,int capacity){
    (void)target;(void)line;(void)answer;(void)capacity;return -1;}
static const aw_mwcon_host_t con_host={con_exec,con_command,con_stat,con_print,con_table};
/* LINE run on a fresh word: the word after it */
static unsigned con_word(const char *line){
    AW_DebugUseReset();assert(AW_MwConsoleRun(line,&con_host)==1);return AW_DebugUseWord();}
#define BIT(k) (1U<<AW_DEBUG_USE_##k)
static void console(void)
{
    int c,k,effects=0,reads=0;
    /* the reads and the sounds set nothing */
    assert(con_word("player->GetItemCount gold_001")==0 && con_word("GetStrength")==0 && con_word("GetPos x")==0);
    assert(con_word("fargoth->GetDisabled")==0 && con_word("PlaySound \"Item Gold Up\"")==0);
    assert(con_word("ScriptRunning MainScript")==0 && con_word("SetAngle z 90")==0);
    /* the effects: the kind by the target */
    assert(con_word("player->AddItem gold_001 100")==BIT(ITEMS) && con_word("Equip iron_dagger")==BIT(ITEMS));
    assert(con_word("AddSpell fireball")==BIT(ITEMS));
    assert(con_word("SetStrength 100")==BIT(STATS) && con_word("player->ModAcrobatics 10")==BIT(STATS));
    assert(con_word("fargoth->SetStrength 100")==BIT(WORLD) && con_word("fargoth->Disable")==BIT(WORLD));
    assert(con_word("Position 0 0 0 0")==BIT(TELEPORT) && con_word("fargoth->Position 0 0 0 0")==BIT(WORLD));
    assert(con_word("fargoth->SetAngle z 90")==BIT(WORLD) && con_word("AddTopic \"latest rumors\"")==BIT(QUEST));
    assert(con_word("BecomeWerewolf")==BIT(STATS) && con_word("PlaceAtPC gold_001 1 0 0")==BIT(WORLD));
    /* a target that is not here: nothing ran, nothing set */
    assert(con_word("nobody->AddItem gold_001 1")==0 && con_word("nobody->SetStrength 1")==0);
    /* every command has a kind or is a read (the table above it), none other */
    for(c=0;c<AW_MWCON_COMMANDS;c++){
        k=AW_MwConsoleDebugKind(c,1);
        assert(k==-1 || (k>=0 && k<AW_DEBUG_USE_NAMED));
        if(k<0)reads++;else effects++;
        assert(AW_MwConsoleDebugKind(c,0)==-1 || AW_MwConsoleDebugKind(c,0)<AW_DEBUG_USE_NAMED);
    }
    assert(con_commands>0 && con_stats>0);
    printf("debug-use mark: the original's console, %d commands that set a kind, %d reads and sounds\n",effects,reads);
}
int main(int argc,char **argv)
{
    if(argc==2 && !strcmp(argv[1],"rules")){rules();return 0;}
    if(argc==2 && !strcmp(argv[1],"console")){console();return 0;}
    if(argc==4 && !strcmp(argv[1],"write")){
        FILE *f;int n;unsigned marks=(unsigned)strtoul(argv[3],NULL,16);
        n=encode(marks,strcmp(argv[3],"none")!=0,a);
        assert(n>0);
        assert((f=fopen(argv[2],"wb")) && fwrite(a,1,(size_t)n,f)==(size_t)n && !fclose(f));
        printf("written %d bytes, mark 0x%04x\n",n,AW_SaveDebugMarks(&save));
        AW_ItemsFree(&save.state);
        return 0;
    }
    fprintf(stderr,"usage: rules | console | write FILE MARKS\n");
    return 2;
}
