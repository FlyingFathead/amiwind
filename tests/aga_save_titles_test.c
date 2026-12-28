/* SPDX-License-Identifier: GPL-2.0-or-later
 * SAVE-SLOT-TITLES-SHOWN-77: the save list's rules (aw_savelist_rules.c): a save file's head read from its first
 * bytes, against the codec's own encoding (aw_save_codec.c) of every format the reader takes; the title in the label
 * and its default; the row's facts; the title field's keys. */
#include "quakedef.h"
#include "aw_save.h"
#include "aw_state.h"
#include "aw_savelist.h"
#include "aw_saveslot.h"
#include <assert.h>

aw_story_t aw_story;
aw_character_t aw_character;
aw_race_t aw_races[16];
aw_class_t aw_classes[32];
aw_birth_t aw_births[16];
aw_part_t aw_parts[384];
int aw_race_count,aw_class_count,aw_birth_count,aw_part_count;
int AW_ItemIndex(const aw_state_t *s,const char *id){(void)s;(void)id;return -1;}
int AW_ItemAppend(aw_state_t *s,const char *id,int32_t value){(void)s;(void)id;(void)value;return 0;}
void AW_ItemsFree(aw_state_t *s){memset(&s->items,0,sizeof(s->items));}
int AW_ItemsClone(aw_items_t *out,const aw_items_t *in){(void)in;memset(out,0,sizeof(*out));return 1;}
int AW_ItemInstFind(const aw_state_t *s,uint32_t serial){(void)s;(void)serial;return -1;}
int AW_ItemPlain(const aw_state_t *s,int row){(void)s;(void)row;return 0;}
int AW_ItemInstAppend(aw_state_t *s,const aw_item_inst_t *x){(void)s;(void)x;return 0;}
const aw_item_inst_t *AW_ItemInst(const aw_state_t *s,int i){(void)s;(void)i;return NULL;}
void Con_Printf(char *s,...){(void)s;}
int32_t AW_StateGet(const aw_state_t *s,int kind,const char *id){(void)s;(void)kind;(void)id;return -1;}

static void value(aw_save_t *s,const char *id,int32_t v)
{
    int i=s->state.count[AW_GLOBAL]++;
    assert(i<AW_STATE_VALUES);strcpy(s->state.values[AW_GLOBAL][i].id,id);s->state.values[AW_GLOBAL][i].value=v;
}
static aw_save_t a_save(void)
{
    aw_save_t s;int i;
    memset(&s,0,sizeof(s));s.sequence=7;s.profile=0x1234;memset(s.content,0x42,32);
    strcpy(s.scene,"vf0123");strcpy(s.label,"Before the talk with Caius");strcpy(s.story.name,"Hors");
    s.story.stage=AW_STAGE_RELEASED;s.story.ship_disabled=1;s.story.captain=-1;
    s.character.valid=1;s.character.level=4;s.character.maximum[0]=61;s.character.current[0]=17.5f;
    s.character.head=0;s.character.hair=1;memset(s.state.harvest.catalogue,0x42,32);
    s.position[0]=-1234.5f;s.position[1]=77;s.position[2]=300.25f;
    s.state.harvest.slots=AW_HARVEST_SLOTS;
    /* the named values the head holds, all 32 used: the clock is among them, the file goes on past the head */
    for(i=0;i<29;i++){char id[64];snprintf(id,sizeof(id),"global %d",i);value(&s,id,i);}
    value(&s,"amiwind:clock:ready",1);value(&s,"amiwind:clock:days",30);value(&s,"amiwind:clock:ms",17*3600000+5*60000);
    return s;
}
static unsigned char raw[AW_SAVE_BYTES];
int main(void)
{
    aw_save_t s,back;aw_save_head_t h;int n,i;char out[128],title[AW_SAVE_TITLE_BYTES];int fresh;
    /* the character catalogue the codec writes the IDs from (as aga_save_frontmenu_test.c) */
    strcpy(aw_races[0].id,"race");strcpy(aw_classes[0].id,"class");strcpy(aw_births[0].id,"birth");
    strcpy(aw_parts[0].id,"head");aw_parts[0].kind=0;strcpy(aw_parts[1].id,"hair");aw_parts[1].kind=1;
    aw_race_count=aw_class_count=aw_birth_count=1;aw_part_count=2;
    s=a_save();
    /* the list reads as much as the save's AW_SAVE_HEAD_FILE_MAX allows (aw_save.h keeps the same largest save) */
    assert(AW_SAVE_HEAD_FILE_MAX==AW_SAVE_MAX_BYTES && AW_SAVE_HEAD_BYTES==2936);
    n=AW_SaveEncode(raw,sizeof(raw),&s);
    if(n<=AW_SAVE_HEAD_BYTES)fprintf(stderr,"encoded %d bytes: %s\n",n,AW_SaveRefusedField());
    assert(n>AW_SAVE_HEAD_BYTES && !memcmp(raw,"AWS4",4));
    /* the head of the codec's own bytes: the first 2,936 of a longer file */
    assert(AW_SaveHeadRead(raw,AW_SAVE_HEAD_BYTES,0,&h));
    assert(h.sequence==7 && h.profile==0x1234 && !memcmp(h.content,s.content,32));
    assert(!strcmp(h.scene,"vf0123") && !strcmp(h.label,"Before the talk with Caius") && !strcmp(h.name,"Hors"));
    assert(h.level==4 && h.health==17.5f && h.health_max==61);
    for(i=0;i<3;i++)assert(h.position[i]==s.position[i]);
    assert(h.has_time && h.days==30 && h.ms==17*3600000+5*60000 && h.bytes==n);
    /* the whole file as well; and as the decoder reads it */
    assert(AW_SaveHeadRead(raw,n,1,&h) && h.level==4);
    assert(AW_SaveDecode(raw,n,&back) && !strcmp(back.label,"Before the talk with Caius"));AW_SaveRelease(&back);
    /* a head that is not a save's, or not whole */
    assert(!AW_SaveHeadRead(raw,AW_SAVE_HEAD_BYTES,1,&h));   /* a file said to end before its length */
    assert(!AW_SaveHeadRead(raw,700,0,&h));                   /* shorter than the fixed fields */
    raw[0]='X';assert(!AW_SaveHeadRead(raw,AW_SAVE_HEAD_BYTES,0,&h));raw[0]='A';
    raw[3]='9';assert(!AW_SaveHeadRead(raw,AW_SAVE_HEAD_BYTES,0,&h));raw[3]='4';
    raw[100+4]=7;assert(!AW_SaveHeadRead(raw,AW_SAVE_HEAD_BYTES,0,&h));raw[100+4]=0;   /* a control character */
    memset(raw+68,'x',32);assert(!AW_SaveHeadRead(raw,AW_SAVE_HEAD_BYTES,0,&h));       /* a label not ended */
    n=AW_SaveEncode(raw,sizeof(raw),&s);assert(AW_SaveHeadRead(raw,AW_SAVE_HEAD_BYTES,0,&h));
    /* a save whose named values do not hold the clock (it went to the change list, aw_state.c AW_StateSet): no time,
     * never a wrong one */
    s=a_save();s.state.count[AW_GLOBAL]=0;
    for(i=0;i<AW_STATE_VALUES;i++){char id[64];snprintf(id,sizeof(id),"g%d",i);value(&s,id,i);}
    n=AW_SaveEncode(raw,sizeof(raw),&s);assert(AW_SaveHeadRead(raw,AW_SAVE_HEAD_BYTES,0,&h) && !h.has_time);
    /* a clock that has not started gives no time */
    s=a_save();assert(!strcmp(s.state.values[AW_GLOBAL][29].id,"amiwind:clock:ready"));s.state.values[AW_GLOBAL][29].value=0;
    n=AW_SaveEncode(raw,sizeof(raw),&s);assert(AW_SaveHeadRead(raw,AW_SAVE_HEAD_BYTES,0,&h) && !h.has_time);
    /* every save format the reader takes has the same head (aw_save_codec.c fields() reads these fields in every
     * version alike): a head marked AWS1, the oldest, is read the same way */
    s=a_save();n=AW_SaveEncode(raw,sizeof(raw),&s);raw[3]='1';
    assert(AW_SaveHeadRead(raw,AW_SAVE_HEAD_BYTES,0,&h) && h.level==4 && !strcmp(h.name,"Hors"));

    /* the slot names are no title: every save before the titles */
    for(i=0;i<AW_SAVE_SLOTS;i++){AW_SaveSlotLabel(i,out,sizeof(out));assert(AW_SaveTitleIsDefault(out));}
    assert(AW_SaveTitleIsDefault("") && AW_SaveTitleIsDefault(NULL));
    assert(!AW_SaveTitleIsDefault("Manual 5") && !AW_SaveTitleIsDefault("Autosave 17") && !AW_SaveTitleIsDefault("Hors"));
    /* a title: printable, the spaces at its ends taken off, at most 29 characters */
    assert(AW_SaveTitleClean("  Before \x01the talk  ",title,sizeof(title))==15 && !strcmp(title,"Before the talk"));
    assert(AW_SaveTitleClean("123456789012345678901234567890123",title,sizeof(title))==29 &&
           !strcmp(title,"12345678901234567890123456789"));
    assert(!AW_SaveTitleClean("    ",title,sizeof(title)) && !title[0]);
    /* the default title and the facts line: the parts that are known */
    assert(AW_SaveTitleDefault(out,sizeof(out),"Hors","Molag Amur Region","18 Last Seed 5 a.m.") &&
           !strcmp(out,"Hors, Molag Amur Region, 18 Last Seed 5 a.m."));
    assert(AW_SaveTitleDefault(out,sizeof(out),"Hors","","") && !strcmp(out,"Hors"));
    assert(!AW_SaveTitleDefault(out,10,"Hors","Molag Amur Region",NULL) && !out[0]);
    assert(AW_SaveFactsLine(out,sizeof(out),"Hors",1,"Molag Amur Region","18 Last Seed 5 a.m.") &&
           !strcmp(out,"Hors, level 1, Molag Amur Region, 18 Last Seed 5 a.m."));
    assert(AW_SaveFactsLine(out,sizeof(out),"Hors",2,"",NULL) && !strcmp(out,"Hors, level 2"));
    /* the field: the first key replaces the offer, the first erase clears it; then one character at a time */
    strcpy(title,"Old title");fresh=1;
    assert(AW_SaveTitleType(title,&fresh,'N',0) && !strcmp(title,"N") && !fresh);
    assert(AW_SaveTitleType(title,&fresh,'o',0) && !strcmp(title,"No"));
    assert(AW_SaveTitleType(title,&fresh,0,1) && !strcmp(title,"N"));
    assert(!AW_SaveTitleType(title,&fresh,'\n',0) && !strcmp(title,"N"));
    strcpy(title,"Old title");fresh=1;assert(AW_SaveTitleType(title,&fresh,0,1) && !title[0] && !fresh);
    assert(!AW_SaveTitleType(title,&fresh,0,1));
    for(i=0;i<40;i++)AW_SaveTitleType(title,&fresh,'a'+i%26,0);
    assert((int)strlen(title)==AW_SAVE_TITLE_MAX);
    puts("a save's head is read from its first bytes; titles, defaults, facts and the title field's keys");
    return 0;
}
