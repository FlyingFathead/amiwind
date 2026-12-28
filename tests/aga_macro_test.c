/* SPDX-License-Identifier: GPL-2.0-or-later
 * The macro recorder's rules on the host (GAME-RECORDER-61; engine/aga/src/aw_macro_rules.c, docs/GAME_RECORDER.md
 * "Macros: record, save, repeat"): the frame stream's records, the start place and its place row, the checkpoints of
 * both sizes, the recording's text form, the macro file the recorder writes for a stream with console commands (the
 * exact text), the field-by-field compare of a run from the save and of a "here" run with its lines, the repeat's last
 * lines, where a "here" pass starts (near, far, on another map) and the macro's names. Last, the library's sample
 * (tests/macros/mechanics/tooling/recorded_sample.awdbg and its .awr) is written by the same code from the fixture
 * below and compared byte for byte with the files given as the two arguments ("write" first: they are written). */
#include "../src/aw_macro_rules.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int failures;
#define CHECK(c) do{if(!(c)){printf("FAILED line %d: %s\n",__LINE__,#c);failures++;}}while(0)
static void same(const char *got,const char *want,int line)
{
    if(strcmp(got,want)){printf("FAILED line %d:\n--- got\n%s\n--- want\n%s\n---\n",line,got,want);failures++;}
}
#define SAME(g,w) same((g),(w),__LINE__)

static unsigned char stream[8192];static unsigned long used;
static void frame(unsigned dt,int forward,int yaw,int key,int down)
{
    static aw_macro_record_t r;int n;
    memset(&r,0,sizeof(r));
    r.dt=dt;r.flags=AW_MACRO_F_MOVE;r.move[0]=(short)forward;r.angle[1]=(short)yaw;
    if(key){r.flags|=AW_MACRO_F_KEYS;r.keys=1;r.key[0][0]=(unsigned char)key;r.key[0][1]=(unsigned char)down;}
    n=AW_MacroFramePut(stream+used,(int)(sizeof(stream)-used),&r);
    CHECK(n>0 && n==AW_MacroFrameBytes(&r));
    used+=n;
}
static void step(const char *text)
{
    int n=AW_MacroStepPut(stream+used,(int)(sizeof(stream)-used),text);
    CHECK(n==3+(int)strlen(text));
    used+=n;
}

static void records(void)
{
    static aw_macro_record_t r,back;unsigned char buf[2048];char long_text[300];int n,i;
    /* a frame with every part: move, view, keys, command lines */
    memset(&r,0,sizeof(r));
    r.flags=AW_MACRO_F_MOVE|AW_MACRO_F_KEYS|AW_MACRO_F_LINE;r.dt=1234;r.move[0]=200;r.move[1]=-150;r.move[2]=0;
    r.angle[0]=-910;r.angle[1]=16384;r.angle[2]=0;r.keys=2;r.key[0][0]='w';r.key[0][1]=1;r.key[1][0]=32;r.key[1][1]=0;
    strcpy(r.text,"echo one\n");r.line=9;
    n=AW_MacroFramePut(buf,sizeof(buf),&r);
    CHECK(n==3+12+1+4+2+9 && n==AW_MacroFrameBytes(&r));
    CHECK(AW_MacroRecordRead(buf,(unsigned long)n,&back)==(unsigned long)n);
    CHECK(!back.step && back.flags==r.flags && back.dt==1234 && back.move[1]==-150 && back.angle[0]==-910 &&
          back.angle[1]==16384 && back.keys==2 && back.key[0][0]=='w' && back.key[0][1]==1 && back.key[1][0]==32 &&
          back.line==9 && !strcmp(back.text,"echo one\n"));
    for(i=1;i<n;i++)CHECK(AW_MacroRecordRead(buf,(unsigned long)i,&back)==0);   /* cut anywhere: no record */
    CHECK(AW_MacroFramePut(buf,n-1,&r)==0);                                      /* no room */
    r.flags|=AW_MACRO_F_STEP;CHECK(AW_MacroFramePut(buf,sizeof(buf),&r)==0);     /* a step is no frame */
    /* a step: its text without the line end; empty and too long refused */
    n=AW_MacroStepPut(buf,sizeof(buf),"dbg give gold 10\n");
    CHECK(n==3+16 && buf[0]==AW_MACRO_F_STEP);
    CHECK(AW_MacroRecordRead(buf,(unsigned long)n,&back)==(unsigned long)n && back.step && back.dt==0 &&
          !strcmp(back.text,"dbg give gold 10"));
    CHECK(AW_MacroStepPut(buf,sizeof(buf),"")==0 && AW_MacroStepPut(buf,sizeof(buf),"\n")==0);
    memset(long_text,'x',256);long_text[256]=0;
    CHECK(AW_MacroStepPut(buf,sizeof(buf),long_text)==0);
    long_text[255]=0;CHECK(AW_MacroStepPut(buf,sizeof(buf),long_text)==258);
    CHECK(AW_MacroStepPut(buf,10,"dbg give gold 10")==0);
}

static aw_macro_place_t interior(void)
{
    aw_macro_place_t p;
    memset(&p,0,sizeof(p));
    strcpy(p.map,"ri0123456789");p.local[0]=-24;p.local[1]=320;p.local[2]=472.875f;p.yaw=0;p.pitch=12;
    p.kind=2;p.game=1;p.facing=90;p.tilt=-12;strcpy(p.cell,"Census and Excise Office");
    return p;
}
static aw_macro_place_t exterior(void)
{
    aw_macro_place_t p;
    memset(&p,0,sizeof(p));
    strcpy(p.map,"seyda");p.local[0]=1024;p.local[1]=-2048;p.local[2]=96.5f;p.yaw=180;p.pitch=0;
    p.has_ground=1;p.ground[0]=-11264;p.ground[1]=-71680;p.ground[2]=360;
    p.has_global=1;p.global[0]=-11264;p.global[1]=-71680;p.global[2]=384.75f;
    p.kind=1;p.game=1;p.facing=270;p.tilt=0;strcpy(p.cell,"-2,-9");strcpy(p.region,"Bitter Coast Region");
    return p;
}
static void places(void)
{
    aw_macro_place_t p=exterior(),q;unsigned char buf[AW_MACRO_PLACE_BYTES];char row[300];
    AW_MacroPlacePut(buf,&p);
    CHECK(AW_MacroPlaceGet(buf,&q) && !strcmp(q.map,"seyda") && q.local[2]==96.5f && q.has_ground && q.ground[2]==360 &&
          q.has_global && q.global[2]==384.75f && q.kind==1 && q.game==1 && q.facing==270 && q.tilt==0 && q.yaw==180 &&
          !strcmp(q.cell,"-2,-9") && !strcmp(q.region,"Bitter Coast Region"));
    CHECK(AW_MacroPlaceRow(row,sizeof(row),&p)>0);
    SAME(row,"map seyda exterior base cell \"-2,-9\" region \"Bitter Coast Region\" local 1024 -2048 96 global -11264 "
             "-71680 384 facing 270 tilt 0");
    p=interior();
    CHECK(AW_MacroPlaceRow(row,sizeof(row),&p)>0);
    SAME(row,"map ri0123456789 interior base cell \"Census and Excise Office\" local -24 320 472 facing 90 tilt -12");
    p.kind=0;p.game=3;p.cell[0]=0;strcpy(p.region,"say \"hi\"");p.local[0]=-0.5f;
    CHECK(AW_MacroPlaceRow(row,sizeof(row),&p)>0);
    SAME(row,"map ri0123456789 bloodmoon region \"say hi\" local 0 320 472 facing 90 tilt -12");
    p.map[0]=0;CHECK(AW_MacroPlaceRow(row,sizeof(row),&p)==0);
    CHECK(AW_MacroPlaceRow(row,sizeof(row),NULL)==0);
    memset(buf,'x',16);CHECK(!AW_MacroPlaceGet(buf,&q));   /* a map name without its end: damaged */
}

static aw_macro_status_t status(unsigned long frame)
{
    aw_macro_status_t s;int i;
    memset(&s,0,sizeof(s));
    s.frame=frame;s.origin[0]=1024;s.origin[1]=-2048;s.origin[2]=96;s.health=100;s.magicka=50;s.fatigue=200;
    s.changes=0x1234;s.bounty=0;s.items=3;strcpy(s.cell,"Seyda Neen");
    for(i=0;i<8;i++)s.attributes[i]=(short)(40+i);
    for(i=0;i<27;i++)s.skills[i]=(short)(5+i);
    return s;
}
static void checkpoints(void)
{
    aw_macro_status_t s=status(77),b;unsigned char buf[AW_MACRO_CHECK2_BYTES];
    s.phase=1;s.bounty=-5;s.fatigue=87.5f;
    AW_MacroCheckPut(buf,&s,1);
    AW_MacroCheckGet(buf,&b,1);
    CHECK(b.frame==77 && b.phase==1 && b.origin[1]==-2048 && b.health==100 && b.magicka==50 && b.fatigue==87.5f &&
          b.changes==0x1234 && b.bounty==-5 && b.items==3 && b.attributes[7]==47 && b.skills[26]==31 &&
          !strcmp(b.cell,"Seyda Neen") && buf[134]==1);
    /* a plain recording's 48 bytes: the first fields only */
    memset(buf,0xAA,sizeof(buf));
    AW_MacroCheckPut(buf,&s,0);
    CHECK(buf[AW_MACRO_CHECK1_BYTES]==0xAA);   /* nothing written past them */
    AW_MacroCheckGet(buf,&b,0);
    CHECK(b.frame==77 && b.health==100 && b.changes==0x1234 && !strcmp(b.cell,"Seyda Neen") && b.items==0 &&
          b.phase==0 && b.fatigue==0);
}

static void text_form(void)
{
    unsigned char bytes[200],text[400];char line[80];int i,n,k=0;long got;
    for(i=0;i<130;i++)bytes[i]=(unsigned char)(i*37+11);
    k=AW_MacroTextHead((char *)text,sizeof(text),130);
    CHECK(k==9 && !memcmp(text,"AWR2 130\n",9));
    for(i=0;i<130;i+=AW_MACRO_TEXT_BYTES){
        n=AW_MacroTextLine(line,bytes+i,130-i<AW_MACRO_TEXT_BYTES?130-i:AW_MACRO_TEXT_BYTES);
        memcpy(text+k,line,n);k+=n;
    }
    CHECK(k==9+77+77+25);   /* 57 + 57 + 16 bytes: 76, 76 and 24 characters, each with its line end */
    got=AW_MacroTextRead(text,(unsigned long)k);
    CHECK(got==130 && !memcmp(text,bytes,130));
    n=AW_MacroTextLine(line,(const unsigned char *)"Ma",2);SAME(line,"TWE=\n");CHECK(n==5);
    n=AW_MacroTextLine(line,(const unsigned char *)"M",1);SAME(line,"TQ==\n");
    memcpy(text,"AWR1 3\nTWFu\n",12);CHECK(AW_MacroTextRead(text,12)==-1);
    memcpy(text,"AWR2 3\nTWFu\n",12);CHECK(AW_MacroTextRead(text,12)==3 && !memcmp(text,"Man",3));
    memcpy(text,"AWR2 4\nTWFu\n",12);CHECK(AW_MacroTextRead(text,12)==-2);   /* fewer bytes than its line says */
    memcpy(text,"AWR2 3\nTW*u\n",12);CHECK(AW_MacroTextRead(text,12)==-2);   /* not base64 */
    memcpy(text,"AWR2 3\nTWF\nu\n",13);CHECK(AW_MacroTextRead(text,13)==-2);  /* a group across a line end */
    memcpy(text,"AWR2 1\nTQ==TQ==\n",16);CHECK(AW_MacroTextRead(text,16)==-2);   /* more after the padding */
    memcpy(text,"AWR2 x\nTWFu\n",12);CHECK(AW_MacroTextRead(text,12)==-2);
}

/* the writer: a stream with frames and console lines -> the exact macro text */
static void writer(void)
{
    static char out[8192];aw_macro_place_t p=interior();aw_macro_info_t in;char why[120];int n,left=-1;
    used=0;
    frame(1000,0,0,0,0);
    step("dbg give gold 10; sleep 2");
    frame(1000,200,0,'w',1);
    frame(1000,200,0,0,0);
    step("echo a | b");
    step("dbg script run x");
    memset(&in,0,sizeof(in));
    in.name="mechanics/doors-travel/door";in.recording="door.awr";in.what="";in.feature="";in.version="0.0.73-dev4";
    in.note="";in.place=&p;
    n=AW_MacroWrite(&in,stream,used,out,sizeof(out),&left,why,sizeof(why));
    CHECK(n==(int)strlen(out) && left==3);
    SAME(out,
         "#% macro 1\n"
         "#% what: Recorded play from Census and Excise Office: 1 console command, 0:00 of game time\n"
         "#% register: none\n"
         "#% kind: recorded\n"
         "#% recording: door.awr\n"
         "#% level: B\n"
         "#% shortcuts: none\n"
         "#% start: in-play\n"
         "#% place: map ri0123456789 interior base cell \"Census and Excise Office\" local -24 320 472 facing 90 tilt -12\n"
         "#% expect: in-play\n"
         "#% budget: 121\n"
         "#% last-pass: unrecorded\n"
         "#% end\n"
         "# Written by the gameplay recorder with AmiWind v0.0.73-dev4:\n"
         "# 3 frames, 0:00 of game time, 1 console command, 3 left out. The stretches of play replay the frames of\n"
         "# door.awr beside it; each console command runs where it was typed (docs/GAME_RECORDER.md, macros).\n"
         "dbg recorder begin mechanics/doors-travel/door\n"
         "waitfor line Recorder: mechanics/doors-travel/door begins timeout 300\n"
         "dbg recorder frames mechanics/doors-travel/door 0 1\n"
         "waitfor line Recorder: mechanics/doors-travel/door frames 0-1 done timeout 61\n"
         "dbg give gold 10\n"
         "# left out (its first word is one of the step language's own): sleep 2\n"
         "dbg recorder frames mechanics/doors-travel/door 1 3\n"
         "waitfor line Recorder: mechanics/doors-travel/door frames 1-3 done timeout 61\n"
         "# left out ('|', the step language's separator): echo a | b\n"
         "# left out (a script inside the macro's own script (one runs at a time)): dbg script run x\n"
         "dbg recorder end mechanics/doors-travel/door\n"
         "waitfor line Recorder: mechanics/doors-travel/door end: match timeout 60\n");
    /* a long play: the budget (x 1.5 + 2 minutes) and a stretch's wait (x 3 + 1 minute, at most an hour); a feature,
     * a what and a note given; a quoted ';' stays in its command; a batch inside refused */
    used=0;
    {int i;for(i=0;i<20;i++)frame(60000,0,0,0,0);}   /* 20 frames of 6 s: 2:00 */
    step("say \"a; b\"; awbatch begin x");
    in.what="Walks into the office and back";in.feature="doors-travel";in.note="game day 16.8.427 09:00";
    in.place=NULL;
    n=AW_MacroWrite(&in,stream,used,out,sizeof(out),&left,why,sizeof(why));
    CHECK(n>0 && left==1);
    CHECK(strstr(out,"#% what: Walks into the office and back\n#% feature: doors-travel\n#% register: none\n")!=NULL);
    CHECK(strstr(out,"#% place: anywhere\n")!=NULL && strstr(out,"#% budget: 300\n")!=NULL);
    CHECK(strstr(out,"# Written by the gameplay recorder with AmiWind v0.0.73-dev4 (game day 16.8.427 09:00):\n"
                     "# 20 frames, 2:00 of game time, 1 console command, 1 left out.")!=NULL);
    CHECK(strstr(out,"dbg recorder frames mechanics/doors-travel/door 0 20\nwaitfor line Recorder: "
                     "mechanics/doors-travel/door frames 0-20 done timeout 420\nsay \"a; b\"\n# left out (a batch "
                     "inside the macro's own script (one runs at a time)): awbatch begin x\n")!=NULL);
    /* the default what for an exterior: its region and cell */
    {aw_macro_place_t e=exterior();in.what="";in.place=&e;
     n=AW_MacroWrite(&in,stream,used,out,sizeof(out),&left,why,sizeof(why));
     CHECK(n>0 && strstr(out,"#% what: Recorded play from Bitter Coast Region (cell -2,-9): 1 console command, 2:00 of "
                              "game time\n")!=NULL);}
    /* names too long for one header line: the region left out, then the cell; never the map or the position */
    {aw_macro_place_t e=exterior();char want[300];
     memset(e.cell,'c',95);e.cell[95]=0;memset(e.region,'r',63);e.region[63]=0;in.place=&e;
     n=AW_MacroWrite(&in,stream,used,out,sizeof(out),&left,why,sizeof(why));
     snprintf(want,sizeof(want),"#%% place: map seyda exterior base cell \"%s\" local 1024 -2048 96 global -11264 -71680 "
              "384 facing 270 tilt 0\n",e.cell);
     CHECK(n>0 && strstr(out,want)!=NULL && strstr(out,"region \"")==NULL);
     strcpy(e.map,"ri0123456789abc");e.has_global=1;e.global[0]=-123456789;e.global[1]=-123456789;e.global[2]=-123456789;
     e.local[0]=-123456789;e.local[1]=-123456789;e.local[2]=-123456789;
     n=AW_MacroWrite(&in,stream,used,out,sizeof(out),&left,why,sizeof(why));   /* the longest numbers: 243 characters */
     snprintf(want,sizeof(want),"#%% place: map ri0123456789abc exterior base cell \"%s\" local -123456792 -123456792 "
              "-123456792 global -123456792 -123456792 -123456792 facing 270 tilt 0\n",e.cell);
     CHECK(n>0 && strstr(out,want)!=NULL && strlen(want)==10+233+1);}
    /* damaged: a stream cut inside a record; too small: the file does not fit */
    n=AW_MacroWrite(&in,stream,used-1,out,sizeof(out),&left,why,sizeof(why));
    CHECK(n==-1);SAME(why,"the recording's frames are damaged at byte 300");
    n=AW_MacroWrite(&in,stream,used,out,200,&left,why,sizeof(why));
    CHECK(n==-2);SAME(why,"the macro is longer than 199 bytes");
}

static const char *names(int kind,int index)
{
    static const char *const attributes[8]={"Strength","Intelligence","Willpower","Agility","Speed","Endurance",
                                            "Personality","Luck"};
    return kind?(index==21?"Light Armor":index==8?"Athletics":NULL):attributes[index];
}
static void compare(void)
{
    aw_macro_status_t rec=status(100),now=status(100),rs=status(0),ns=status(0);aw_macro_diff_t d;char line[400];
    /* from the save: equal within the tolerances */
    CHECK(AW_MacroCompare(&now,&rec,NULL,NULL,0,&d) && d.field==AW_MACRO_FIELD_NONE);
    now.origin[0]+=0.4f;CHECK(AW_MacroCompare(&now,&rec,NULL,NULL,0,&d));
    now.origin[0]+=0.2f;
    CHECK(!AW_MacroCompare(&now,&rec,NULL,NULL,0,&d) && d.field==AW_MACRO_FIELD_POSITION);
    SAME(d.text,"position is 0.6 units from the recorded (tolerance 0.5)");
    now=status(100);strcpy(now.cell,"Census and Excise");
    CHECK(!AW_MacroCompare(&now,&rec,NULL,NULL,0,&d) && d.field==AW_MACRO_FIELD_CELL);
    SAME(d.text,"place Census and Excise, recorded Seyda Neen");
    now=status(100);now.fatigue=199.995f;CHECK(AW_MacroCompare(&now,&rec,NULL,NULL,0,&d));
    now.fatigue=187.5f;rec.fatigue=192;
    CHECK(!AW_MacroCompare(&now,&rec,NULL,NULL,0,&d) && d.field==AW_MACRO_FIELD_FATIGUE);
    SAME(d.text,"fatigue 187.50, recorded 192.00 (tolerance 0.01)");
    rec=status(100);now=status(100);now.skills[21]=27;
    aw_macro_stat_name=NULL;
    CHECK(!AW_MacroCompare(&now,&rec,NULL,NULL,0,&d) && d.field==AW_MACRO_FIELD_SKILL && d.index==21);
    SAME(d.text,"skill 21 27, recorded 26");
    aw_macro_stat_name=names;
    CHECK(!AW_MacroCompare(&now,&rec,NULL,NULL,0,&d));SAME(d.text,"Light Armor 27, recorded 26");
    now=status(100);now.attributes[0]=39;
    CHECK(!AW_MacroCompare(&now,&rec,NULL,NULL,0,&d) && d.field==AW_MACRO_FIELD_ATTRIBUTE && d.index==0);
    SAME(d.text,"Strength 39, recorded 40");
    now=status(100);now.items=4;
    CHECK(!AW_MacroCompare(&now,&rec,NULL,NULL,0,&d) && d.field==AW_MACRO_FIELD_ITEMS);
    SAME(d.text,"carried items 4, recorded 3");
    now=status(100);now.bounty=40;
    CHECK(!AW_MacroCompare(&now,&rec,NULL,NULL,0,&d) && d.field==AW_MACRO_FIELD_BOUNTY);
    SAME(d.text,"bounty 40, recorded 0");
    now=status(100);now.changes=0x1235;
    CHECK(!AW_MacroCompare(&now,&rec,NULL,NULL,0,&d) && d.field==AW_MACRO_FIELD_CHANGES);
    SAME(d.text,"the world change list differs (00001235, recorded 00001234)");
    /* the first difference is the one named: position before the bars */
    now.origin[2]+=3;now.health=10;
    CHECK(!AW_MacroCompare(&now,&rec,NULL,NULL,0,&d) && d.field==AW_MACRO_FIELD_POSITION);
    SAME(d.text,"position is 3.0 units from the recorded (tolerance 0.5)");
    /* HERE: the player started 5000 units away with other numbers; each field's change is compared */
    ns.origin[0]+=5000;ns.health=60;ns.fatigue=120;ns.skills[8]=30;ns.items=10;ns.bounty=100;ns.changes=0x9999;
    now=ns;now.frame=100;
    rec=rs;rec.frame=100;rec.origin[1]+=64;rec.fatigue=rs.fatigue-20;rec.skills[8]=rs.skills[8]+1;rec.changes=0x4321;
    now.origin[1]+=64+7.5f;now.fatigue=ns.fatigue-23;now.skills[8]=30;
    CHECK(AW_MacroCompare(&now,&rec,&ns,&rs,1,&d));   /* moved 7.5 off, fatigue 3 off, the skill held: within */
    now.origin[1]+=1;
    CHECK(!AW_MacroCompare(&now,&rec,&ns,&rs,1,&d) && d.field==AW_MACRO_FIELD_POSITION);
    SAME(d.text,"position moved 8.5 units from the recorded (tolerance 8.0)");
    now.origin[1]-=1;now.fatigue=ns.fatigue-26;
    CHECK(!AW_MacroCompare(&now,&rec,&ns,&rs,1,&d) && d.field==AW_MACRO_FIELD_FATIGUE);
    SAME(d.text,"fatigue changed by -26.00, recorded changed by -20.00 (tolerance 5.00)");
    now.fatigue=ns.fatigue-20;now.skills[8]=29;
    CHECK(!AW_MacroCompare(&now,&rec,&ns,&rs,1,&d) && d.field==AW_MACRO_FIELD_SKILL && d.index==8);
    SAME(d.text,"Athletics 29, 30 at the pass's start (a gain is kept; a loss is a difference)");
    now.skills[8]=34;CHECK(AW_MacroCompare(&now,&rec,&ns,&rs,1,&d));   /* a gain is kept */
    now.items=ns.items+1;
    CHECK(!AW_MacroCompare(&now,&rec,&ns,&rs,1,&d) && d.field==AW_MACRO_FIELD_ITEMS);
    SAME(d.text,"carried items changed by 1, recorded changed by 0");
    now.items=ns.items;now.bounty=ns.bounty+5;
    CHECK(!AW_MacroCompare(&now,&rec,&ns,&rs,1,&d) && d.field==AW_MACRO_FIELD_BOUNTY);
    SAME(d.text,"bounty changed by 5, recorded changed by 0");
    now.bounty=ns.bounty;CHECK(AW_MacroCompare(&now,&rec,&ns,&rs,1,&d));   /* the change list: not in a "here" run */
    strcpy(now.cell,"Balmora");
    CHECK(!AW_MacroCompare(&now,&rec,&ns,&rs,1,&d) && d.field==AW_MACRO_FIELD_CELL);
    /* the stop line: the field, the pass, the checkpoint */
    AW_MacroResultDiff(line,sizeof(line),"gym/athletics-lap",2,5,4,7,91.4,914,"Balmora",&d);
    SAME(line,"RECORDER RESULT pass 2/5 differs at checkpoint 4/7 (1:31, frame 914, in Balmora): place Balmora, recorded "
              "Seyda Neen; macro gym/athletics-lap");
    AW_MacroResultDiff(line,sizeof(line),"gym/athletics-lap",0,0,1,3,0,0,"",&d);
    SAME(line,"RECORDER RESULT differs at checkpoint 1/3 (0:00, frame 0, in -): place Balmora, recorded Seyda Neen; "
              "macro gym/athletics-lap");
    AW_MacroResultMatch(line,sizeof(line),"mechanics/doors-travel/door",3,3,7,7,1830);
    SAME(line,"RECORDER RESULT pass 3/3 match 7/7 checkpoints, 1830 frames, macro mechanics/doors-travel/door");
    AW_MacroResultMatch(line,sizeof(line),"mechanics/doors-travel/door",0,0,7,7,1830);
    SAME(line,"RECORDER RESULT match 7/7 checkpoints, 1830 frames, macro mechanics/doors-travel/door");
    aw_macro_stat_name=NULL;
}

static void repeat_lines(void)
{
    char line[400];
    AW_MacroResultRepeat(line,sizeof(line),"m/x",AW_MACRO_REPEAT_DONE,3,3,3,NULL);
    SAME(line,"RECORDER RESULT repeat m/x: 3 of 3 passes match");
    AW_MacroResultRepeat(line,sizeof(line),"gym/lap",AW_MACRO_REPEAT_TARGET,4,100,4,"Athletics 31");
    SAME(line,"RECORDER RESULT repeat gym/lap: target reached after pass 4 (4 of 4 passes match): Athletics 31");
    AW_MacroResultRepeat(line,sizeof(line),"gym/lap",AW_MACRO_REPEAT_NO_TARGET,100,100,100,"Athletics 30");
    SAME(line,"RECORDER RESULT repeat gym/lap: no target after 100 passes (100 match): Athletics 30");
    AW_MacroResultRepeat(line,sizeof(line),"m/x",AW_MACRO_REPEAT_DIFFERS,2,3,1,"pass 2/3 differs at checkpoint 4/7");
    SAME(line,"RECORDER RESULT repeat m/x: stopped at pass 2 of 3: pass 2/3 differs at checkpoint 4/7");
    AW_MacroResultRepeat(line,sizeof(line),"m/x",AW_MACRO_REPEAT_STOPPED,2,3,1,"F7");   /* the recorder's key's name */
    SAME(line,"RECORDER RESULT repeat m/x: stopped by F7 at pass 2 of 3 (1 passes matched)");
    AW_MacroResultRepeat(line,sizeof(line),"m/x",AW_MACRO_REPEAT_ENDED,1,3,0,"");
    SAME(line,"RECORDER RESULT repeat m/x: the macro ended without its end step at pass 1 of 3: -");
    AW_MacroResultRepeat(line,sizeof(line),"m/x",AW_MACRO_REPEAT_UNREADABLE,1,100,1,"no character yet");
    SAME(line,"RECORDER RESULT repeat m/x: the target cannot be read at pass 1: no character yet");
}

/* where a "here" pass starts: here when near on the same map; otherwise it goes to the start place first */
static void here(void)
{
    float start[3]={1024,-2048,96},now[3];float d=0;
    memcpy(now,start,sizeof(now));now[0]+=10;
    CHECK(AW_MacroHereStart("seyda",now,"seyda",start,AW_MACRO_HERE_REACH,&d)==1 && d>9.9f && d<10.1f);
    now[0]=start[0]+32;CHECK(AW_MacroHereStart("seyda",now,"seyda",start,AW_MACRO_HERE_REACH,&d)==1);   /* the line */
    now[0]=start[0]+32.5f;CHECK(AW_MacroHereStart("seyda",now,"seyda",start,AW_MACRO_HERE_REACH,&d)==0 && d>32.4f);
    now[0]=start[0]+3000;now[1]=start[1]+4000;                                                         /* far: 5000 */
    CHECK(AW_MacroHereStart("seyda",now,"seyda",start,AW_MACRO_HERE_REACH,&d)==0 && d>4999.9f && d<5000.1f);
    CHECK(AW_MacroHereStart("ri0123456789",start,"seyda",start,AW_MACRO_HERE_REACH,&d)==0 && d==-1);   /* another map */
    CHECK(AW_MacroHereStart(NULL,start,"seyda",start,AW_MACRO_HERE_REACH,NULL)==0);
}

static void macro_names(void)
{
    char out[AW_MACRO_NAME];char long_name[80];
    CHECK(AW_MacroName("census-door",out,sizeof(out)));SAME(out,"routes/census-door");
    CHECK(AW_MacroName("mechanics/census-door",out,sizeof(out)));SAME(out,"mechanics/census-door");
    CHECK(AW_MacroName("gym/Light_Armor-1",out,sizeof(out)));
    CHECK(AW_MacroName("mechanics/doors-travel/census_door",out,sizeof(out)));
    CHECK(!AW_MacroName("Mechanics/x",out,sizeof(out)));     /* the type folder: lower-case letters */
    CHECK(!AW_MacroName("mechanics/",out,sizeof(out)) && !AW_MacroName("a//b",out,sizeof(out)));
    CHECK(!AW_MacroName("mechanics/../x",out,sizeof(out)) && !AW_MacroName("/x",out,sizeof(out)));
    CHECK(!AW_MacroName("gym/a b",out,sizeof(out)) && !AW_MacroName("",out,sizeof(out)));
    memset(long_name,'a',57);long_name[57]=0;memcpy(long_name,"gym/",4);
    CHECK(AW_MacroName(long_name,out,sizeof(out)));
    long_name[57]='a';long_name[58]=0;CHECK(!AW_MacroName(long_name,out,sizeof(out)));
}

/* RECORDER-CTRL-R-TOGGLES-SNEAK-77: the recorder's keys (aw_macro_rules.h AW_MacroKeyAction). keys.h's numbers */
#define K_TAB 9
#define K_ENTER 13
#define K_ESCAPE 27
#define K_BACKSPACE 127
#define K_ALT 132
#define K_CTRL 133
#define K_SHIFT 134
#define K_F3 137
#define K_F7 141
#define K_F9 143
#define K_F10 144
#define K_F12 146
static void keys(void)
{
    int t=0,s;
    /* armed: F7 starts; its repeats while held and its release are taken, never acted on */
    CHECK(AW_MacroKeyAction(K_F7,1,K_F7,K_F3,AW_MACRO_KEYS_ARMED,&t)==AW_MACRO_KEY_TOGGLE && t==1);
    CHECK(AW_MacroKeyAction(K_F7,1,K_F7,K_F3,AW_MACRO_KEYS_RECORDING,&t)==AW_MACRO_KEY_TAKE);   /* a repeat */
    CHECK(AW_MacroKeyAction(K_F7,0,K_F7,K_F3,AW_MACRO_KEYS_RECORDING,&t)==AW_MACRO_KEY_TAKE && t==0);
    CHECK(AW_MacroKeyAction(K_F7,1,K_F7,K_F3,AW_MACRO_KEYS_RECORDING,&t)==AW_MACRO_KEY_TOGGLE);  /* stops */
    CHECK(AW_MacroKeyAction(K_F7,0,K_F7,K_F3,AW_MACRO_KEYS_ARMED,&t)==AW_MACRO_KEY_TAKE && t==0);
    CHECK(AW_MacroKeyAction(K_F7,0,K_F7,K_F3,AW_MACRO_KEYS_ARMED,&t)==AW_MACRO_KEY_PASS);  /* a release it did not take */
    /* the old chords are the game's: Ctrl (sneak) and Alt pass in every state but a playback, and so do R and B
     * with them held (the rule reads no modifier); Ctrl reaches the game while a recording runs */
    for(s=AW_MACRO_KEYS_ARMED;s<=AW_MACRO_KEYS_RECORDING;s++){
        CHECK(AW_MacroKeyAction(K_CTRL,1,K_F7,K_F3,s,&t)==AW_MACRO_KEY_PASS);
        CHECK(AW_MacroKeyAction('r',1,K_F7,K_F3,s,&t)==AW_MACRO_KEY_PASS);
        CHECK(AW_MacroKeyAction('r',0,K_F7,K_F3,s,&t)==AW_MACRO_KEY_PASS);
        CHECK(AW_MacroKeyAction(K_CTRL,0,K_F7,K_F3,s,&t)==AW_MACRO_KEY_PASS);
        CHECK(AW_MacroKeyAction(K_ALT,1,K_F7,K_F3,s,&t)==AW_MACRO_KEY_PASS);
        CHECK(AW_MacroKeyAction('r',1,K_F7,K_F3,s,&t)==AW_MACRO_KEY_PASS);
        CHECK(AW_MacroKeyAction('b',1,K_F7,K_F3,s,&t)==AW_MACRO_KEY_PASS);
        CHECK(AW_MacroKeyAction(K_ALT,0,K_F7,K_F3,s,&t)==AW_MACRO_KEY_PASS && t==0);
    }
    /* F3 marks a segment while a recording runs; armed it is the game's */
    CHECK(AW_MacroKeyAction(K_F3,1,K_F7,K_F3,AW_MACRO_KEYS_ARMED,&t)==AW_MACRO_KEY_PASS && t==0);
    CHECK(AW_MacroKeyAction(K_F3,1,K_F7,K_F3,AW_MACRO_KEYS_RECORDING,&t)==AW_MACRO_KEY_MARK && t==2);
    CHECK(AW_MacroKeyAction(K_F3,1,K_F7,K_F3,AW_MACRO_KEYS_RECORDING,&t)==AW_MACRO_KEY_TAKE);    /* a repeat */
    CHECK(AW_MacroKeyAction(K_F3,0,K_F7,K_F3,AW_MACRO_KEYS_ARMED,&t)==AW_MACRO_KEY_TAKE && t==0);
    /* a playback or a run: every live key is taken, Ctrl included; F7 stops it */
    CHECK(AW_MacroKeyAction('w',1,K_F7,K_F3,AW_MACRO_KEYS_PLAYING,&t)==AW_MACRO_KEY_TAKE);
    CHECK(AW_MacroKeyAction(K_CTRL,1,K_F7,K_F3,AW_MACRO_KEYS_PLAYING,&t)==AW_MACRO_KEY_TAKE);
    CHECK(AW_MacroKeyAction(K_F3,1,K_F7,K_F3,AW_MACRO_KEYS_PLAYING,&t)==AW_MACRO_KEY_TAKE && t==0);
    CHECK(AW_MacroKeyAction(K_F7,1,K_F7,K_F3,AW_MACRO_KEYS_PLAYING,&t)==AW_MACRO_KEY_TOGGLE);
    CHECK(AW_MacroKeyAction(K_F7,0,K_F7,K_F3,AW_MACRO_KEYS_ARMED,&t)==AW_MACRO_KEY_TAKE && t==0);
    /* a changed setting moves the key: F9 starts and stops, F7 is the game's again */
    CHECK(AW_MacroKeyAction(K_F7,1,K_F9,K_F3,AW_MACRO_KEYS_ARMED,&t)==AW_MACRO_KEY_PASS && t==0);
    CHECK(AW_MacroKeyAction(K_F9,1,K_F9,K_F3,AW_MACRO_KEYS_ARMED,&t)==AW_MACRO_KEY_TOGGLE);
    CHECK(AW_MacroKeyAction(K_F9,0,K_F9,K_F3,AW_MACRO_KEYS_RECORDING,&t)==AW_MACRO_KEY_TAKE && t==0);
    CHECK(AW_MacroKeyAction(K_F12,1,K_F9,K_F12,AW_MACRO_KEYS_RECORDING,&t)==AW_MACRO_KEY_MARK);
    CHECK(AW_MacroKeyAction(K_F12,0,K_F9,K_F12,AW_MACRO_KEYS_RECORDING,&t)==AW_MACRO_KEY_TAKE && t==0);
    /* the keys a setting may name: one that types no character and is no modifier */
    CHECK(AW_MacroKeyUsable(K_F7) && AW_MacroKeyUsable(K_F3) && AW_MacroKeyUsable(K_F9) && AW_MacroKeyUsable(K_F12));
    CHECK(!AW_MacroKeyUsable('r') && !AW_MacroKeyUsable('R') && !AW_MacroKeyUsable(' ') && !AW_MacroKeyUsable('~'));
    CHECK(!AW_MacroKeyUsable(K_ENTER) && !AW_MacroKeyUsable(K_TAB) && !AW_MacroKeyUsable(K_ESCAPE) &&
          !AW_MacroKeyUsable(K_BACKSPACE));
    CHECK(!AW_MacroKeyUsable(K_CTRL) && !AW_MacroKeyUsable(K_ALT) && !AW_MacroKeyUsable(K_SHIFT));
    CHECK(!AW_MacroKeyUsable(0) && !AW_MacroKeyUsable(-1) && !AW_MacroKeyUsable(256));
    /* F10 is the console's key (keys.c Key_Event asks the recorder first): never one of the recorder's */
    CHECK(!AW_MacroKeyUsable(K_F10) && AW_MACRO_KEY_CONSOLE==K_F10);
    CHECK(AW_MACRO_RECORD_KEY_DEFAULT==K_F7 && AW_MACRO_MARK_KEY_DEFAULT==K_F3);
    /* the two keys from their settings: as set; one refused gives way to its default; one key never both */
    {int r,m;
     CHECK(AW_MacroKeysPick(K_F7,K_F3,&r,&m)==0 && r==K_F7 && m==K_F3);
     CHECK(AW_MacroKeysPick(K_F9,K_F12,&r,&m)==0 && r==K_F9 && m==K_F12);   /* F9 may be named (a warning, aw_recorder.c) */
     CHECK(AW_MacroKeysPick(K_F10,K_F3,&r,&m)==AW_MACRO_KEYS_RECORD_REFUSED && r==K_F7 && m==K_F3);
     CHECK(AW_MacroKeysPick(K_F7,K_F10,&r,&m)==AW_MACRO_KEYS_MARK_REFUSED && r==K_F7 && m==K_F3);
     CHECK(AW_MacroKeysPick('r',-1,&r,&m)==(AW_MACRO_KEYS_RECORD_REFUSED|AW_MACRO_KEYS_MARK_REFUSED) && r==K_F7 && m==K_F3);
     CHECK(AW_MacroKeysPick(K_F7,K_F7,&r,&m)==AW_MACRO_KEYS_SAME && r==K_F7 && m==K_F3);
     CHECK(AW_MacroKeysPick(K_F9,K_F9,&r,&m)==AW_MACRO_KEYS_SAME && r==K_F9 && m==K_F3);
     CHECK(AW_MacroKeysPick(K_F3,K_F3,&r,&m)==AW_MACRO_KEYS_SAME && r==K_F3 && m==K_F7);
     CHECK(AW_MacroKeysPick(K_F3,K_F10,&r,&m)==AW_MACRO_KEYS_MARK_REFUSED && r==K_F3 && m==K_F7);
     CHECK(AW_MacroKeysPick(K_F10,K_F7,&r,&m)==(AW_MACRO_KEYS_RECORD_REFUSED|AW_MACRO_KEYS_SAME) && r==K_F7 && m==K_F3);
     CHECK(r!=m);}
}

/* RECORDER-150-COMMAND-PARTS-77: a long recording's parts. The script of the longest fields stays within the fixed
 * bound, a part kept by the recorder's rule always fits a script file, and a recording past 150 commands keeps every
 * command across its parts, each part but the last ending with the step that names the next */
static unsigned char big[1<<20];static unsigned long big_used;
static void big_frame(void)
{
    aw_macro_record_t r;int n;
    memset(&r,0,sizeof(r));r.dt=1000;r.flags=AW_MACRO_F_MOVE;
    n=AW_MacroFramePut(big+big_used,(int)(sizeof(big)-big_used),&r);CHECK(n>0);big_used+=n;
}
static int big_step(const char *text)
{
    int n=AW_MacroStepPut(big+big_used,(int)(sizeof(big)-big_used),text);CHECK(n>0);big_used+=n;return n>0;
}
static void parts(void)
{
    static char out[AW_MACRO_TEXT_MAX];char name[AW_MACRO_NAME],first[AW_MACRO_NAME],next[AW_MACRO_NAME],
         norm[AW_MACRO_NAME],what[AW_MACRO_WHAT],feature[AW_MACRO_FEATURE],note[64],why[120],cmd[AW_MACRO_STEP_TEXT+1];
    aw_macro_place_t p=exterior();aw_macro_info_t in;int n,left,part,i,k,commands,seen,kept_all;long cost,c;
    const char *full;char *at,*e;
    /* the names: the first part the recording's own, then -002 .. -999, each a macro name; one past 57 characters
     * or past the 999th: none */
    CHECK(AW_MacroPartName("routes/walk",1,name,sizeof(name)));SAME(name,"routes/walk");
    CHECK(AW_MacroPartName("routes/walk",2,name,sizeof(name)));SAME(name,"routes/walk-002");
    CHECK(AW_MacroName(name,norm,sizeof(norm)));SAME(norm,"routes/walk-002");
    CHECK(AW_MacroPartName("routes/walk",999,name,sizeof(name)));SAME(name,"routes/walk-999");
    CHECK(!AW_MacroPartName("routes/walk",1000,name,sizeof(name)) && !AW_MacroPartName("routes/walk",0,name,sizeof(name)));
    memset(first,'a',53);first[53]=0;memcpy(first,"gym/",4);          /* 53 characters: its parts have 57 */
    CHECK(AW_MacroPartName(first,2,name,sizeof(name)) && strlen(name)==57 && AW_MacroName(name,norm,sizeof(norm)));
    first[53]='a';first[54]=0;                                         /* 54: its second part would have 58 */
    CHECK(AW_MacroPartName(first,1,name,sizeof(name)) && !AW_MacroPartName(first,2,name,sizeof(name)));
    /* when a part is full */
    SAME(AW_MacroPartFull(149,0,0,0),"");
    SAME(AW_MacroPartFull(150,0,0,0),"its 150 console commands are kept");
    SAME(AW_MacroPartFull(10,AW_MACRO_SCRIPT_FULL,0,0),"");
    SAME(AW_MacroPartFull(10,AW_MACRO_SCRIPT_FULL+1,0,0),"its script is near the 64 KiB a script file holds");
    SAME(AW_MacroPartFull(10,0,AW_MACRO_SECONDS_MAX-0.01,0),"");
    SAME(AW_MacroPartFull(10,0,AW_MACRO_SECONDS_MAX,0),"its 40 minutes are up");
    /* the recording's text: full 128 KiB before the library's 1 MB (the bytes whose text is the last one under it) */
    {unsigned long b=0,step;
     for(step=1UL<<20;step;step>>=1)if(AW_MacroTextSize(b+step)<=AW_MACRO_AWR_TEXT_FULL)b+=step;
     SAME(AW_MacroPartFull(10,0,0,b),"");
     SAME(AW_MacroPartFull(10,0,0,b+1),"its recording nears the 1 MB of text the macro library takes");
     CHECK(AW_MacroTextSize(b)<=AW_MACRO_AWR_TEXT_FULL && AW_MacroTextSize(b+1)>AW_MACRO_AWR_TEXT_FULL);
     printf("macro rules: a part is full past %lu bytes of recording (%lu of text; the library takes %lu)\n",b,
            AW_MacroTextSize(b),AW_MACRO_AWR_TEXT_MAX);
     /* A PART'S ROOM: the largest save a part can start from is the full line less the fixed bytes, its first and
      * last checkpoints and the least frames; one byte more, and it begins no part; 700 KiB and 4 MiB never */
     {unsigned long fixed=AW_MACRO_HEAD_BYTES+AW_MACRO_PLACE_BYTES+2UL*AW_MACRO_CHECK2_BYTES+AW_MACRO_PART_ROOM;
      char why[300];
      CHECK(b>fixed);
      why[0]=0;CHECK(AW_MacroPartRoom(b-fixed,AW_MACRO_CHECK2_BYTES,why,sizeof(why)) && !why[0]);
      CHECK(!AW_MacroPartRoom(b-fixed+1,AW_MACRO_CHECK2_BYTES,why,sizeof(why)) && why[0]);
      CHECK(AW_MacroPartRoom(0,AW_MACRO_CHECK2_BYTES,NULL,0) && AW_MacroPartRoom(2000,AW_MACRO_CHECK2_BYTES,NULL,0));
      CHECK(!AW_MacroPartRoom(716800,AW_MACRO_CHECK2_BYTES,why,sizeof(why)));
      CHECK(b-fixed==645822);   /* (aw_recorder.c's header: about 630 KiB) */
      SAME(why,"the game's save is 716800 bytes: a part from it holds 969122 bytes of text before its frames (1013389 "
               "with the least frames a part keeps), and a part is full at 917504 (the macro library takes 1 MB of text "
               "for a recording)");
      CHECK(!AW_MacroPartRoom(4194304UL,AW_MACRO_CHECK2_BYTES,why,sizeof(why)));
      printf("macro rules: a part begins from a save of at most %lu bytes\n",b-fixed);}}
    CHECK(AW_MacroTextSize(0)==7 && AW_MacroTextSize(1)==7+5 && AW_MacroTextSize(57)==8+77 && AW_MacroTextSize(58)==8+77+5);
    /* a command's cost: its lines (or notes) and the stretch before it */
    CHECK(AW_MacroStepCost("echo x",11)==2*11+114+7);
    CHECK(AW_MacroStepCost("echo a; echo b",11)==2*11+114+7+7);
    CHECK(AW_MacroStepCost("sleep 2",11)==2*11+114+12+(long)strlen("its first word is one of the step language's own")+3+7+1);
    /* the longest fields: a 57-character name and next part, a 200-character what, the longest place row, part 999 */
    memset(name,'n',57);name[57]=0;memcpy(name,"routes/",7);
    memset(next,'x',57);next[57]=0;memcpy(next,"routes/",7);
    memset(what,'w',200);what[200]=0;memset(feature,'f',48);feature[48]=0;memset(note,'o',63);note[63]=0;
    strcpy(p.map,"ri0123456789abc");p.has_global=1;memset(p.cell,'c',95);p.cell[95]=0;memset(p.region,'r',63);
    p.region[63]=0;
    for(i=0;i<3;i++){p.global[i]=-123456789;p.local[i]=-123456789;}
    memset(&in,0,sizeof(in));
    in.name=name;in.recording="nnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnn.awr";in.what=what;in.feature=feature;
    in.version="0.0.77-dev4-a-long-version-text";in.note=note;in.place=&p;in.part=999;in.first=name;in.next=next;
    n=AW_MacroWrite(&in,big,0,out,sizeof(out),&left,why,sizeof(why));
    /* the counts in the notes as long as a part's can be (frames, game time, commands, left out: 64 characters) and
     * the last stretch: within the bound */
    CHECK(n>0 && n+(2*57+114)+64<=AW_MACRO_SCRIPT_FIXED);
    printf("macro rules: the longest fixed part of a part's script: %d bytes, bound %d\n",n+(2*57+114)+64,
           AW_MACRO_SCRIPT_FIXED);
    CHECK(strstr(out,"# Part 999 of the recording routes/nnnn")!=NULL && strstr(out,"; it goes on in routes/xxxx")!=NULL);
    CHECK((e=strstr(out,"\ndbg recorder next "))!=NULL && !strchr(e+1,'\n')[1]);   /* its last line */
    /* the worst commands, kept by the recorder's rule (aw_recorder.c keep_step and the part's end), always fit a
     * script file: 255 characters each, refused with the longest note, or kept whole */
    for(k=0;k<2;k++){
        memset(cmd,'c',255);cmd[255]=0;memcpy(cmd,k?"echo ":"dbgscript ",k?5:10);
        big_used=0;cost=0;commands=0;
        for(;;){
            big_frame();
            if(*AW_MacroPartFull(commands,cost,commands,0))break;
            c=AW_MacroStepCost(cmd,57);
            if(cost+c>AW_MACRO_TEXT_MAX-AW_MACRO_SCRIPT_FIXED)break;
            big_step(cmd);cost+=c;commands++;
        }
        n=AW_MacroWrite(&in,big,big_used,out,sizeof(out),&left,why,sizeof(why));
        CHECK(n>0 && n<AW_MACRO_TEXT_MAX && commands<150 && n<=AW_MACRO_SCRIPT_FIXED+cost);
        printf("macro rules: %d commands of 255 characters (%s) in one part: %d bytes of script\n",commands,
               k?"kept":"left out",n);
    }
    /* 400 commands, one a frame: three parts (150, 150, 100) and every command once, in order, across them */
    in.what="";in.feature="";in.note="";in.version="0.0.77";in.place=NULL;in.first="routes/walk";
    seen=0;kept_all=1;i=0;
    for(part=1;i<400;part++){
        CHECK(AW_MacroPartName("routes/walk",part,name,sizeof(name)));
        big_used=0;cost=0;commands=0;
        while(i<400){
            big_frame();
            if(*(full=AW_MacroPartFull(commands,cost,commands,big_used)))break;
            snprintf(cmd,sizeof(cmd),"echo walk %d",i);
            c=AW_MacroStepCost(cmd,(int)strlen(name));
            big_step(cmd);cost+=c;commands++;i++;
        }
        CHECK(AW_MacroPartName("routes/walk",part+1,next,sizeof(next)));
        in.name=name;in.recording="walk.awr";in.part=part;in.next=i<400?next:NULL;
        n=AW_MacroWrite(&in,big,big_used,out,sizeof(out),&left,why,sizeof(why));
        CHECK(n>0 && !left);
        for(at=out;(e=strstr(at,"\necho walk "))!=NULL;at=e+1){   /* the commands of this part */
            if(atoi(e+11)!=seen)kept_all=0;
            seen++;
        }
        if(i<400){
            char last[400];
            snprintf(last,sizeof(last),"\ndbg recorder end %s\nwaitfor line Recorder: %s end: match timeout 60\n"
                     "dbg recorder next %s %s\n",name,name,name,next);
            CHECK((e=strstr(out,last))!=NULL && !e[strlen(last)]);
            CHECK(commands==150);
        }else{
            CHECK(!strstr(out,"dbg recorder next ") && strstr(out,"# Part 3 of the recording routes/walk, its last.\n"));
            CHECK(commands==100);
        }
    }
    CHECK(part==4 && seen==400 && kept_all);
    /* a recording in one part: no note and no next step (what it always wrote) */
    in.part=0;in.next=NULL;in.name="routes/walk";
    n=AW_MacroWrite(&in,big,big_used,out,sizeof(out),&left,why,sizeof(why));
    CHECK(n>0 && !strstr(out,"# Part ") && !strstr(out,"dbg recorder next"));
}

/* THE LIBRARY'S SAMPLE: five frames (a step forward with W held, then still) and one console command between them,
 * the start place and two checkpoints of the fixture; no save (a format sample: the gate reads it, a session does not
 * run it from its save) */
static int sample(int argc,char **argv)
{
    static char text[8192];static unsigned char rec[8192],file[16384];aw_macro_place_t p=exterior();aw_macro_info_t in;
    aw_macro_status_t c0=status(0),c1=status(5);char why[120],line[80];int n,left,i,k=0;unsigned long bytes=0;
    FILE *f;
    used=0;
    frame(500,0,-16384,0,0);
    frame(500,200,-16384,'w',1);
    frame(500,200,-16384,0,0);
    step("echo recorded sample");
    frame(500,0,-16384,'w',0);
    frame(500,0,-16384,0,0);
    memset(&in,0,sizeof(in));
    in.name="mechanics/tooling/recorded_sample";in.recording="recorded_sample.awr";
    in.what="A format sample of a recorded macro, written by the recorder's own code from a test fixture";
    in.feature="tooling";in.version="0.0.73";in.note="a test fixture";in.place=&p;
    n=AW_MacroWrite(&in,stream,used,text,sizeof(text),&left,why,sizeof(why));
    CHECK(n>0 && !left);
    /* the library's own rows for this entry, which the macro library adds and the recorder does not write (df1b4ec0a8,
     * DBG-SCRIPT-MENU-PLAYTHROUGH-76): its title in the script browser, and "menu: no" that keeps it out of the list */
    {static const char rows[]="#% title: Recorded macro sample\n#% menu: no\n";
     char *what=strstr(text,"#% what: "),*after=what?strchr(what,'\n'):NULL;size_t tail,add=sizeof(rows)-1;
     CHECK(after!=NULL && strlen(text)+add<sizeof(text));
     if(after && strlen(text)+add<sizeof(text)){
         after++;tail=strlen(after);memmove(after+add,after,tail+1);memcpy(after,rows,add);
     }}
    /* the recording: its head, the place, no save, the frames, two checkpoints */
    AW_MacroHeadPut(rec,1,"0.0.73",12345,0,0,5,2,0,(uint32_t)used);bytes=AW_MACRO_HEAD_BYTES;
    AW_MacroPlacePut(rec+bytes,&p);bytes+=AW_MACRO_PLACE_BYTES;
    memcpy(rec+bytes,stream,used);bytes+=used;
    c1.origin[0]+=10;
    AW_MacroCheckPut(rec+bytes,&c0,1);bytes+=AW_MACRO_CHECK2_BYTES;
    AW_MacroCheckPut(rec+bytes,&c1,1);bytes+=AW_MACRO_CHECK2_BYTES;
    k=AW_MacroTextHead((char *)file,sizeof(file),bytes);
    for(i=0;i<(int)bytes;i+=AW_MACRO_TEXT_BYTES){
        n=AW_MacroTextLine(line,rec+i,(int)bytes-i<AW_MACRO_TEXT_BYTES?(int)bytes-i:AW_MACRO_TEXT_BYTES);
        memcpy(file+k,line,n);k+=n;
    }
    {static unsigned char back[16384];memcpy(back,file,k);
     CHECK(AW_MacroTextRead(back,(unsigned long)k)==(long)bytes && !memcmp(back,rec,bytes));}
    CHECK(AW_MacroTextSize(bytes)==(unsigned long)k);   /* the part rule's length is the written text's */
    if(argc>=4 && !strcmp(argv[1],"write")){
        if(!(f=fopen(argv[2],"wb")) || fwrite(text,1,strlen(text),f)!=strlen(text) || fclose(f)){
            printf("FAILED: %s not written\n",argv[2]);return 1;}
        if(!(f=fopen(argv[3],"wb")) || fwrite(file,1,(size_t)k,f)!=(size_t)k || fclose(f)){
            printf("FAILED: %s not written\n",argv[3]);return 1;}
        printf("wrote %s and %s\n",argv[2],argv[3]);
        return 0;
    }
    if(argc>=3){   /* the library's files: the same bytes */
        static char got[16384];size_t m;
        for(i=0;i<2;i++){
            const char *want=i?(const char *)file:text;size_t wn=i?(size_t)k:strlen(text);
            if(!(f=fopen(argv[1+i],"rb"))){printf("FAILED: no %s\n",argv[1+i]);failures++;continue;}
            m=fread(got,1,sizeof(got),f);fclose(f);
            if(m!=wn || memcmp(got,want,wn)){
                printf("FAILED: %s is not what the recorder's code writes for the fixture (%lu bytes, %lu written): "
                       "regenerate it (python3 tests/test_game_recorder.py --write-sample)\n",argv[1+i],(unsigned long)m,
                       (unsigned long)wn);
                failures++;
            }
        }
    }
    return 0;
}

int main(int argc,char **argv)
{
    if(argc>=2 && !strcmp(argv[1],"write"))return sample(argc,argv);
    records();places();checkpoints();text_form();writer();compare();repeat_lines();here();macro_names();keys();parts();
    if(sample(argc,argv))return 1;
    if(failures){printf("%d checks failed\n",failures);return 1;}
    printf("macro rules: every check passed\n");
    return 0;
}
