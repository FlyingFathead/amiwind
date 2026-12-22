/* SPDX-License-Identifier: GPL-2.0-or-later
 * The stats gym's spar and length-box rules (engine/aga/src/aw_gym_rules.c, GYM-MENU-SPAR-PICKER-75), run on the host
 * by tests/test_stats_gym.py: dbg gym spar's words (the id with its spaces, the seconds, the rounds, death; the refused
 * forms), the length as the log says it and the words given back, the line a round ends at (a third of the maximum, at,
 * just under and just over it; a death only with death), the spar's end by its rounds, its time and the hour's limit;
 * the menu's length box: the kinds each station takes, the ring's role by the skill, the rows and their labels, and the
 * console words each choice runs. Exit 0 when every case passes. */
#include <stdio.h>
#include <string.h>
#include "aw_gym_rules.h"

static int failed;
#define CHECK(cond,what) do{if(!(cond)){printf("FAIL %s (line %d)\n",what,__LINE__);failed++;}}while(0)

/* the words after "spar" in TEXT, split at blanks (a quoted run one word, as the console's parser gives it) */
static int words(char *text,char **argv,int max){
    int n=0;char *p=text;
    while(*p && n<max){
        while(*p==' ')p++;
        if(!*p)break;
        if(*p=='"'){argv[n++]=++p;while(*p && *p!='"')p++;}
        else{argv[n++]=p;while(*p && *p!=' ')p++;}
        if(*p)*p++=0;
    }
    return n;
}
static int args(const char *line,char *id,aw_gym_spar_t *s){
    char text[160],*argv[12];
    snprintf(text,sizeof(text),"%s",line);
    return AW_GymSparArgs(words(text,argv,12),argv,id,64,s);
}
static void spar_words(void){
    char id[64],out[96];aw_gym_spar_t s;
    CHECK(args("mudcrab",id,&s) && !strcmp(id,"mudcrab") && s.seconds==AW_GYM_SPAR_SECONDS && !s.rounds && !s.death,
          "an id alone: the default length");
    CHECK(args("",id,&s) && !id[0] && s.seconds==60,"nothing: the list, at the default length");
    CHECK(args("45",id,&s) && !id[0] && s.seconds==45 && !s.rounds,"a length without an id: the list, at that length");
    CHECK(args("mudcrab 90",id,&s) && !strcmp(id,"mudcrab") && s.seconds==90,"an id and seconds");
    CHECK(args("mudcrab rounds 3",id,&s) && s.rounds==3 && !s.seconds,"rounds alone: no time");
    CHECK(args("mudcrab 120 rounds 3",id,&s) && s.rounds==3 && s.seconds==120,"both: the first reached ends it");
    CHECK(args("mudcrab rounds 2 death",id,&s) && s.rounds==2 && s.death,"to the death");
    CHECK(args("hlaalu guard 30",id,&s) && !strcmp(id,"hlaalu guard") && s.seconds==30,"an id of two words");
    CHECK(args("\"hlaalu guard\" rounds 1",id,&s) && !strcmp(id,"hlaalu guard") && s.rounds==1,"a quoted id");
    CHECK(args("Mudcrab ROUNDS 4 Death",id,&s) && !strcmp(id,"Mudcrab") && s.rounds==4 && s.death,"the words' case");
    CHECK(args("mudcrab 3600",id,&s) && s.seconds==3600,"the longest");
    CHECK(!args("mudcrab 3601",id,&s),"past the hour: refused");
    CHECK(!args("mudcrab 0",id,&s),"no seconds: refused");
    CHECK(!args("mudcrab rounds",id,&s),"rounds without a number: refused");
    CHECK(!args("mudcrab rounds 0",id,&s),"no rounds: refused");
    CHECK(!args("mudcrab rounds 101",id,&s),"past a hundred rounds: refused");
    CHECK(!args("mudcrab 30 40",id,&s),"two lengths in seconds: refused");
    CHECK(!args("mudcrab rounds 2 rounds 3",id,&s),"rounds twice: refused");
    CHECK(!args("mudcrab 30 fast",id,&s),"a word after the length: refused");
    CHECK(!args("mudcrab death death",id,&s),"death twice: refused");
    CHECK(!args("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa 30",id,&s),"an id past its room");
    /* the length as the log says it, and the words given back */
    s.seconds=60;s.rounds=0;s.death=0;
    CHECK(AW_GymSparLength(&s,out,sizeof(out))>0 && !strcmp(out,"60 s"),"60 s");
    s.seconds=0;s.rounds=1;
    CHECK(AW_GymSparLength(&s,out,sizeof(out))>0 && !strcmp(out,"1 round"),"1 round");
    s.seconds=120;s.rounds=3;s.death=1;
    CHECK(AW_GymSparLength(&s,out,sizeof(out))>0 && !strcmp(out,"120 s or 3 rounds to the death"),"both, to the death");
    CHECK(AW_GymSparLength(&s,out,10)==-1,"a length past its room");
    CHECK(AW_GymSparWords("mudcrab",&s,out,sizeof(out))>0 && !strcmp(out,"dbg gym spar mudcrab 120 rounds 3 death"),
          "the words of a spar");
    CHECK(AW_GymSparWords("hlaalu guard",&s,out,sizeof(out))>0 &&
          !strcmp(out,"dbg gym spar \"hlaalu guard\" 120 rounds 3 death"),"an id with a space in quotes");
    s.seconds=45;s.rounds=0;s.death=0;
    CHECK(AW_GymSparWords(NULL,&s,out,sizeof(out))>0 && !strcmp(out,"dbg gym spar 45"),"no id: the list's words");
    CHECK(AW_GymSparWords("a;b",&s,out,sizeof(out))==-1,"an id that would end the command");
    CHECK(AW_GymSparWords("mudcrab",&s,out,12)==-1,"words past their room");
    /* the words read back give the same spar */
    {
        aw_gym_spar_t t,u;char line[96];
        t.seconds=200;t.rounds=5;t.death=1;
        CHECK(AW_GymSparWords("hlaalu guard",&t,out,sizeof(out))>0,"words made");
        snprintf(line,sizeof(line),"%s",out+13);                       /* after "dbg gym spar " */
        CHECK(args(line,id,&u) && !strcmp(id,"hlaalu guard") && u.seconds==200 && u.rounds==5 && u.death==1,
              "the words read back");
    }
}
static void spar_line(void){
    aw_gym_spar_t s;
    /* the line: health x 3 under the maximum (as the ring's own, a third) */
    CHECK(AW_GymSparDown(100,100,30,30,0,0)==0,"both whole: none down");
    CHECK(AW_GymSparDown(34,100,30,30,0,0)==0,"you at 34 of 100: up");
    CHECK(AW_GymSparDown(33.4f,100,30,30,0,0)==0,"you just over a third: up");
    CHECK(AW_GymSparDown(33.3f,100,30,30,0,0)==AW_GYM_SPAR_YOU,"you just under a third: down");
    CHECK(AW_GymSparDown(10,30,10,30,0,0)==0,"exactly a third (10 of 30): up (the line is under it)");
    CHECK(AW_GymSparDown(100,100,9.9f,30,0,0)==AW_GYM_SPAR_IT,"it under a third: down");
    CHECK(AW_GymSparDown(20,100,5,30,0,0)==(AW_GYM_SPAR_YOU|AW_GYM_SPAR_IT),"both under: both down");
    CHECK(AW_GymSparDown(100,100,0,30,1,0)==AW_GYM_SPAR_IT,"it dead: down");
    CHECK(AW_GymSparDown(0,100,30,30,0,0)==AW_GYM_SPAR_YOU,"you at 0: down");
    CHECK(AW_GymSparDown(100,0,30,0,0,0)==0,"no maximum known: no line");
    /* to the death: the line does not count */
    CHECK(AW_GymSparDown(5,100,1,30,0,1)==0,"to the death: low is not down");
    CHECK(AW_GymSparDown(5,100,0,30,1,1)==AW_GYM_SPAR_IT,"to the death: its death");
    CHECK(AW_GymSparDown(0,100,1,30,0,1)==AW_GYM_SPAR_YOU,"to the death: yours");
    /* the end: rounds first, then the time; rounds alone end at the hour */
    s.seconds=60;s.rounds=0;s.death=0;
    CHECK(AW_GymSparOver(&s,59.9,40)==0,"time: just under");
    CHECK(AW_GymSparOver(&s,60.0,0)==AW_GYM_SPAR_TIME,"time: reached");
    s.seconds=0;s.rounds=3;
    CHECK(AW_GymSparOver(&s,5000.0,2)==AW_GYM_SPAR_LIMIT,"rounds alone: the hour's limit");
    CHECK(AW_GymSparOver(&s,3599.0,2)==0,"rounds alone: under the hour, two of three");
    CHECK(AW_GymSparOver(&s,10.0,3)==AW_GYM_SPAR_ROUNDS,"rounds: reached");
    s.seconds=60;s.rounds=3;
    CHECK(AW_GymSparOver(&s,61.0,1)==AW_GYM_SPAR_TIME,"both: the time first");
    CHECK(AW_GymSparOver(&s,20.0,3)==AW_GYM_SPAR_ROUNDS,"both: the rounds first");
    CHECK(AW_GymSparOver(&s,80.0,3)==AW_GYM_SPAR_ROUNDS,"both reached: the rounds named");
    CHECK(AW_GymSparOver(NULL,80.0,3)==0,"no spar");
}
static void length_box(void){
    int kinds[AW_GYM_LEN_KINDS],k,c,i;char out[64];
    /* the ring's role by the skill: Block, the armours and Unarmored, the weapons and Hand-to-hand */
    CHECK(AW_GymRingRoleOf(0)==3,"Block: block");
    for(i=0;i<4;i++)CHECK(AW_GymRingRoleOf((int[]){2,3,17,21}[i])==2,"an armour skill: take");
    for(i=0;i<6;i++)CHECK(AW_GymRingRoleOf((int[]){4,5,6,7,22,26}[i])==1,"a weapon skill: strike");
    CHECK(AW_GymRingRoleOf(23)==0 && AW_GymRingRoleOf(18)==0 && AW_GymRingRoleOf(-1)==0,"no role");
    /* the kinds each station offers */
    CHECK(AW_GymLengthKinds(AW_GYM_AT_SECURITY,18,kinds)==3 && kinds[0]==AW_GYM_LEN_PROBE && kinds[1]==AW_GYM_LEN_PICK &&
          kinds[2]==AW_GYM_LEN_BOTH,"Security: probe, pick, both");
    CHECK(AW_GymLengthKinds(AW_GYM_AT_RUN,8,kinds)==1 && kinds[0]==AW_GYM_LEN_LAPS,"Athletics: laps");
    CHECK(AW_GymLengthKinds(AW_GYM_AT_JUMP,20,kinds)==2 && kinds[0]==AW_GYM_LEN_JUMPS && kinds[1]==AW_GYM_LEN_FALLS,
          "Acrobatics: jumps, falls");
    CHECK(AW_GymLengthKinds(AW_GYM_AT_RING,5,kinds)==2 && kinds[0]==AW_GYM_LEN_BLOWS && kinds[1]==AW_GYM_LEN_SECONDS,
          "a weapon: blows, spar seconds");
    CHECK(AW_GymLengthKinds(AW_GYM_AT_CAST,11,kinds)==1 && kinds[0]==AW_GYM_LEN_CASTS,"a school: casts");
    CHECK(AW_GymLengthKinds(AW_GYM_AT_SHOOT,23,kinds)==1 && kinds[0]==AW_GYM_LEN_SHOTS,"Marksman: shots");
    CHECK(AW_GymLengthKinds(AW_GYM_AT_NONE,1,kinds)==0,"no station: no box");
    CHECK(AW_GymLengthKinds(AW_GYM_AT_RUN,8,NULL)==0,"no room");
    /* the rows: a count and kind in turn */
    CHECK(AW_GymLengthRow(2,0,&k,&c) && k==0 && c==1,"row 0: the first kind, 1");
    CHECK(AW_GymLengthRow(2,1,&k,&c) && k==1 && c==1,"row 1: the second kind, 1");
    CHECK(AW_GymLengthRow(2,39,&k,&c) && k==1 && c==20,"row 39: the second kind, 20");
    CHECK(AW_GymLengthRow(1,999,&k,&c) && k==0 && c==1000,"the last row of one kind");
    CHECK(!AW_GymLengthRow(1,1000,&k,&c) && !AW_GymLengthRow(3,3000,&k,&c) && !AW_GymLengthRow(2,-1,&k,&c),"no row");
    CHECK(!AW_GymLengthRow(0,0,&k,&c) && !AW_GymLengthRow(4,0,&k,&c),"no kinds, or too many");
    /* labels and buttons */
    CHECK(AW_GymLengthLabel(AW_GYM_LEN_LAPS,1,out,sizeof(out))>0 && !strcmp(out,"1 lap"),"1 lap");
    CHECK(AW_GymLengthLabel(AW_GYM_LEN_LAPS,20,out,sizeof(out))>0 && !strcmp(out,"20 laps"),"20 laps");
    CHECK(AW_GymLengthLabel(AW_GYM_LEN_SECONDS,45,out,sizeof(out))>0 && !strcmp(out,"45 seconds of sparring"),"seconds");
    CHECK(AW_GymLengthLabel(AW_GYM_LEN_PICK,1,out,sizeof(out))>0 && !strcmp(out,"1 pick try"),"1 pick try");
    CHECK(AW_GymLengthLabel(AW_GYM_LEN_BOTH,7,out,sizeof(out))>0 && !strcmp(out,"7 tries of both"),"tries of both");
    CHECK(AW_GymLengthLabel(AW_GYM_LEN_NONE,7,out,sizeof(out))==-1 && !out[0],"no kind: no label");
    CHECK(AW_GymLengthLabel(AW_GYM_LEN_LAPS,0,out,sizeof(out))==-1,"no count: no label");
    CHECK(AW_GymLengthLabel(AW_GYM_LEN_SECONDS,1000,out,8)==-1,"a label past its room");
    CHECK(!strcmp(AW_GymLengthButton(AW_GYM_LEN_SECONDS),"Spar seconds") && !strcmp(AW_GymLengthButton(99),""),"buttons");
    CHECK(AW_GymLengthNeedsLevel(AW_GYM_LEN_PICK) && AW_GymLengthNeedsLevel(AW_GYM_LEN_BOTH) &&
          !AW_GymLengthNeedsLevel(AW_GYM_LEN_PROBE),"the level box: pick and both");
    CHECK(AW_GymLengthNeedsPartner(AW_GYM_LEN_BLOWS) && AW_GymLengthNeedsPartner(AW_GYM_LEN_SHOTS) &&
          !AW_GymLengthNeedsPartner(AW_GYM_LEN_SECONDS),"a partner first: blows and shots");
    /* the console words each choice runs (the stations' own commands) */
    CHECK(AW_GymLengthWords(8,AW_GYM_LEN_LAPS,20,0,out,sizeof(out))>0 && !strcmp(out,"dbg gym run 20"),"run");
    CHECK(AW_GymLengthWords(20,AW_GYM_LEN_JUMPS,5,0,out,sizeof(out))>0 && !strcmp(out,"dbg gym jump 5"),"jump");
    CHECK(AW_GymLengthWords(20,AW_GYM_LEN_FALLS,3,0,out,sizeof(out))>0 && !strcmp(out,"dbg gym fall 3"),"fall");
    CHECK(AW_GymLengthWords(11,AW_GYM_LEN_CASTS,30,0,out,sizeof(out))>0 && !strcmp(out,"dbg gym cast 30"),"cast");
    CHECK(AW_GymLengthWords(23,AW_GYM_LEN_SHOTS,10,0,out,sizeof(out))>0 && !strcmp(out,"dbg gym shoot 10"),"shoot");
    CHECK(AW_GymLengthWords(5,AW_GYM_LEN_BLOWS,25,0,out,sizeof(out))>0 && !strcmp(out,"dbg gym ring strike 25"),"strike");
    CHECK(AW_GymLengthWords(21,AW_GYM_LEN_BLOWS,25,0,out,sizeof(out))>0 && !strcmp(out,"dbg gym ring take 25"),"take");
    CHECK(AW_GymLengthWords(0,AW_GYM_LEN_BLOWS,25,0,out,sizeof(out))>0 && !strcmp(out,"dbg gym ring block 25"),"block");
    CHECK(AW_GymLengthWords(23,AW_GYM_LEN_BLOWS,25,0,out,sizeof(out))==-1,"blows of a skill without a role");
    CHECK(AW_GymLengthWords(5,AW_GYM_LEN_SECONDS,45,0,out,sizeof(out))>0 && !strcmp(out,"dbg gym spar 45"),"spar");
    CHECK(AW_GymLengthWords(18,AW_GYM_LEN_PROBE,40,0,out,sizeof(out))>0 && !strcmp(out,"dbg gym security probe 40"),
          "probe");
    CHECK(AW_GymLengthWords(18,AW_GYM_LEN_PICK,40,25,out,sizeof(out))>0 && !strcmp(out,"dbg gym security pick 25 40"),
          "pick at a level");
    CHECK(AW_GymLengthWords(18,AW_GYM_LEN_BOTH,40,100,out,sizeof(out))>0 && !strcmp(out,"dbg gym security both 100 40"),
          "both at a level");
    CHECK(AW_GymLengthWords(18,AW_GYM_LEN_PICK,40,0,out,sizeof(out))==-1 && !out[0],"pick without a level");
    CHECK(AW_GymLengthWords(18,AW_GYM_LEN_PICK,40,101,out,sizeof(out))==-1,"a level past 100");
    CHECK(AW_GymLengthWords(8,AW_GYM_LEN_LAPS,0,0,out,sizeof(out))==-1,"no count");
    CHECK(AW_GymLengthWords(8,AW_GYM_LEN_LAPS,AW_GYM_LEN_ROWS+1,0,out,sizeof(out))==-1,"past the rows");
    CHECK(AW_GymLengthWords(8,AW_GYM_LEN_LAPS,20,0,out,10)==-1 && !out[0],"words past their room");
    /* every row of every kind has a label and words that fit the box's buffers */
    for(k=AW_GYM_LEN_LAPS;k<AW_GYM_LENS;k++)
        for(c=1;c<=AW_GYM_LEN_ROWS;c+=111){
            CHECK(AW_GymLengthLabel(k,c,out,40)>0,"a label fits 40");
            CHECK(AW_GymLengthWords(k==AW_GYM_LEN_BLOWS?5:18,k,c,AW_GYM_LEVELS,out,48)>0,"words fit 48");
        }
}
/* DBG-INTERACT-FIND-LADDER-75: the gym's own rows read by reference or by id (aw_gym.c own_rows' 96 bytes each) */
static void own_things(void){
    unsigned char rows[2*AW_GYM_ROW_BYTES];
    memset(rows,0,sizeof(rows));
    rows[4]=0;rows[5]=0xff;rows[6]=0xff;rows[7]=0;memcpy(rows+64,"aw_gym_box",10);             /* 16776960 */
    rows[96+4]=1;rows[96+5]=0xff;rows[96+6]=0xff;rows[96+7]=0;
    memcpy(rows+96+64,"aw_gym_a_name_of_all_32_bytes__x",32);                                  /* no end mark */
    CHECK(AW_GymRowOf(rows,2,16776960ul,NULL)==0 && AW_GymRowOf(rows,2,16776961ul,NULL)==1,"by reference");
    CHECK(AW_GymRowOf(rows,2,16776962ul,NULL)==-1 && AW_GymRowOf(rows,1,16776961ul,NULL)==-1,"no such row");
    CHECK(AW_GymRowOf(rows,2,16776961ul,"aw_gym_box")==1,"a reference before an id");
    CHECK(AW_GymRowOf(rows,2,0,"aw_gym_box")==0 && AW_GymRowOf(rows,2,0,"AW_Gym_Box")==0,"by id, A-Z folded");
    CHECK(AW_GymRowOf(rows,2,0,"aw_gym_bo")==-1 && AW_GymRowOf(rows,2,0,"aw_gym_boxes")==-1,"a part is no id");
    CHECK(AW_GymRowOf(rows,2,0,"aw_gym_a_name_of_all_32_bytes__x")==1,"an id of the field's whole width");
    CHECK(AW_GymRowOf(rows,2,0,"aw_gym_a_name_of_all_32_bytes__xy")==-1,"one longer than the field");
    CHECK(AW_GymRowOf(rows,2,0,"")==-1 && AW_GymRowOf(rows,2,0,NULL)==-1 && AW_GymRowOf(rows,0,0,"aw_gym_box")==-1 &&
          AW_GymRowOf(NULL,2,16776960ul,NULL)==-1,"nothing named, no rows");
}
int main(void){
    own_things();
    spar_words();
    spar_line();
    length_box();
    if(failed){printf("%d failed\n",failed);return 1;}
    printf("aga_gym_rules_test: all passed\n");
    return 0;
}
