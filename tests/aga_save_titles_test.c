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
/* a field of the head written as the codec writes it (little-endian), for the header-only fixtures below */
static void put_u32(unsigned char *p,uint32_t n){p[0]=(unsigned char)n;p[1]=(unsigned char)(n>>8);p[2]=(unsigned char)(n>>16);p[3]=(unsigned char)(n>>24);}
static void put_f32(unsigned char *p,float v){uint32_t n;memcpy(&n,&v,4);put_u32(p,n);}
/* the 4 value bytes of the named value ID among the head's rows (the count at byte 756, rows of 64 + 4 bytes) */
static unsigned char *named(unsigned char *data,const char *id)
{
    int i,count=(int)(data[756]|(data[757]<<8));
    for(i=0;i<count;i++)if(!strcmp((const char *)data+760+68*i,id))return data+760+68*i+64;
    assert(0);return NULL;
}
/* SAVE-SLOT-TITLES-SHOWN-77: the head of a_save() with the field at AT set to the float V: read (1) or refused (0) */
static int head_with_float(int at,float v,aw_save_head_t *h)
{
    aw_save_t s=a_save();int n=AW_SaveEncode(raw,sizeof(raw),&s);
    assert(n>AW_SAVE_HEAD_BYTES);put_f32(raw+at,v);
    return AW_SaveHeadRead(raw,AW_SAVE_HEAD_BYTES,0,h);
}
/* ... with the named value ID set to V: read, its time in H */
static int head_with_value(const char *id,int32_t v,aw_save_head_t *h)
{
    aw_save_t s=a_save();int n=AW_SaveEncode(raw,sizeof(raw),&s);
    assert(n>AW_SAVE_HEAD_BYTES);put_u32(named(raw,id),(uint32_t)v);
    return AW_SaveHeadRead(raw,AW_SAVE_HEAD_BYTES,0,h);
}
static int room;
static int name_fits(const char *name){return (int)strlen(name)<=room;}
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

    /* SAVE-SLOT-TITLES-SHOWN-77: a head's values are the codec's own ranges before anything draws them (header-only
     * fixtures: the head's bytes changed after the encoding, which the head alone cannot tell). The place: within
     * AW_SAVE_PLACE_MAX, the bound the codec refuses past (an encode of it is refused too); before, only finite. */
    assert(AW_SAVE_HEAD_PLACE_MAX==AW_SAVE_PLACE_MAX);
    s=a_save();s.position[0]=2000000.0f;assert(AW_SaveEncode(raw,sizeof(raw),&s)<=0);
    assert(!head_with_float(132,2000000.0f,&h) && !head_with_float(132+8,-1000001.0f,&h));
    assert(head_with_float(132,1000000.0f,&h) && h.position[0]==1000000.0f);
    assert(head_with_float(132+16,-1000000.0f,&h) && h.position[2]==-1000000.0f);
    { float nan_value=0.0f/0.0f,inf_value=1.0f/0.0f;
      assert(!head_with_float(132,nan_value,&h) && !head_with_float(132,inf_value,&h));
      /* the view angles within -360..360 */
      assert(!head_with_float(136,400.0f,&h) && !head_with_float(136+8,nan_value,&h) && head_with_float(136,360.0f,&h));
      /* health: any finite number (the codec's AW_SAVE_FLOAT_ANY), never a NaN or an infinity; before, a NaN was read
       * and the row turned it into a whole number */
      assert(!head_with_float(692,nan_value,&h) && !head_with_float(692,inf_value,&h) && !head_with_float(692,-inf_value,&h));
      assert(!head_with_float(688,nan_value,&h));
      assert(head_with_float(692,3.0e38f,&h) && h.health==3.0e38f);
      assert(head_with_float(692,-5.0f,&h) && h.health==-5.0f);
    }
    /* the game time only on a day the clock keeps (aw_clock.c MAX_DAYS, AW_SAVE_HEAD_DAYS_MAX) and a time within the
     * day: the head is read, without a time; before, day 2147483647 was shown (and the day after it overflowed) */
    assert(head_with_value("amiwind:clock:days",2147483647,&h) && !h.has_time && !h.days);
    assert(head_with_value("amiwind:clock:days",AW_SAVE_HEAD_DAYS_MAX+1,&h) && !h.has_time);
    assert(head_with_value("amiwind:clock:days",-1,&h) && !h.has_time);
    assert(head_with_value("amiwind:clock:days",AW_SAVE_HEAD_DAYS_MAX,&h) && h.has_time && h.days==AW_SAVE_HEAD_DAYS_MAX);
    assert(head_with_value("amiwind:clock:ms",86400000,&h) && !h.has_time);
    assert(head_with_value("amiwind:clock:ms",86399999,&h) && h.has_time && h.ms==86399999);
    assert(head_with_value("amiwind:clock:ms",-1,&h) && !h.has_time);
    /* the same rule for a save read whole (aw_save.c's check of the slot a load takes) */
    assert(AW_SaveHeadClock(&h,1,1,30,1,5) && h.has_time && h.days==30 && h.ms==5);
    assert(!AW_SaveHeadClock(&h,1,1,2147483647,1,5) && !h.has_time && !h.days && !h.ms);
    assert(!AW_SaveHeadClock(&h,0,1,30,1,5) && !AW_SaveHeadClock(&h,1,0,30,1,5) && !AW_SaveHeadClock(&h,1,1,30,0,5));

    /* the slot's own name is no title: every save before the titles; another slot's name is a title like any other
     * (SAVE-SLOT-TITLES-SHOWN-77: "Quicksave" typed as Manual 2's title is shown as typed, after the save too) */
    for(i=0;i<AW_SAVE_SLOTS;i++){
        AW_SaveSlotLabel(i,out,sizeof(out));
        assert(AW_SaveTitleIsDefault(out,i) && !AW_SaveTitleIsDefault(out,(i+1)%AW_SAVE_SLOTS));
    }
    assert(AW_SaveTitleIsDefault("",2) && AW_SaveTitleIsDefault(NULL,2));
    assert(!AW_SaveTitleIsDefault("Quicksave",2) && !AW_SaveTitleIsDefault("Manual 1",2) && AW_SaveTitleIsDefault("Manual 2",2));
    assert(!AW_SaveTitleIsDefault("Manual 5",4) && !AW_SaveTitleIsDefault("Autosave 17",3) && !AW_SaveTitleIsDefault("Hors",0));
    assert(!AW_SaveTitleIsDefault("Manual 1",-1) && !AW_SaveTitleIsDefault("Manual 1",AW_SAVE_SLOTS));
    /* the slot's own name typed as its title cannot be told from none: it is kept as none (the field says so) */
    assert(AW_SaveTitleReserved("Manual 2",2) && AW_SaveTitleReserved("  Manual 2 ",2) && AW_SaveTitleReserved("Quicksave",0));
    assert(!AW_SaveTitleReserved("Manual 2",3) && !AW_SaveTitleReserved("Quicksave",2) && !AW_SaveTitleReserved("Manual 22",2));
    assert(!AW_SaveTitleReserved("",2) && !AW_SaveTitleReserved("   ",2) && !AW_SaveTitleReserved(NULL,2));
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
    /* DEATH-BOX-SAVE-MAP-ID-79: a save's name for a short text: its title, else the longest default that fits */
    room=99;
    assert(AW_SaveNamePick(out,sizeof(out),"Before the talk","Hors","Balmora","16 Last Seed 5 a.m.",name_fits)==15 &&
           !strcmp(out,"Before the talk"));
    assert(AW_SaveNamePick(out,sizeof(out),"","Hors","Balmora","16 Last Seed 5 a.m.",name_fits) &&
           !strcmp(out,"Hors, Balmora, 16 Last Seed 5 a.m."));
    room=20;
    assert(AW_SaveNamePick(out,sizeof(out),NULL,"Hors","Balmora","16 Last Seed 5 a.m.",name_fits)==13 &&
           !strcmp(out,"Hors, Balmora"));
    room=12;
    assert(AW_SaveNamePick(out,sizeof(out),"","Hors","Balmora","16 Last Seed 5 a.m.",name_fits)==4 && !strcmp(out,"Hors"));
    assert(AW_SaveNamePick(out,sizeof(out),"Before the talk","Hors","Balmora","",name_fits)==4 && !strcmp(out,"Hors"));
    room=3;assert(!AW_SaveNamePick(out,sizeof(out),"","Hors","Balmora","",name_fits) && !out[0]);
    room=99;assert(AW_SaveNamePick(out,14,"","Hors","Balmora","16 Last Seed 5 a.m.",name_fits)==13 && !strcmp(out,"Hors, Balmora"));
    assert(AW_SaveNamePick(out,sizeof(out),"","Hors","","",NULL)==4 && !AW_SaveNamePick(out,sizeof(out),"","","","",NULL));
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
