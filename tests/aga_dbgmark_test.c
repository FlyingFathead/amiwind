/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_dbgmark_rules.c alone: the debug marks line (dbg mark / dbg recall, DBG-MARK-RECALL-73, docs/CAMERA_MARKS.md
 * "Debug marks"). Marks round-trip through the writer, names and numbers are told apart, the command words are no
 * names, and bad lines are refused. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_dbgmark.h"

static int near(float a,float b){return fabsf(a-b)<.001f;}
static int parse(const char *line){aw_dbgmark_t m;return AW_DbgMarkParse(line,&m);}

static void fields(void) {
    aw_dbgmark_t m,back;char out[AW_DBGMARK_LINE];
    const char *outdoors="1|-|seyda|1234.5 -2.5 40|90 0|-9876.5 -71234 152|CELL -2,-9 Bitter Coast Region|AmiWind v0.0.73-dev2, game day 16.8.427 09:12";
    const char *room="2|vault|ric5e9a38a4d|-68.6 -1.5 38.8|266.7 -12.5|-|INT Seyda Neen, Census and Excise Office|AmiWind v0.0.73-dev2";
    assert(AW_DbgMarkParse(outdoors,&m)==1);
    assert(m.number==1 && !m.name[0] && !strcmp(m.map,"seyda") && m.global);
    assert(near(m.point[0],1234.5f) && near(m.point[1],-2.5f) && near(m.point[2],40));
    assert(near(m.yaw,90) && near(m.pitch,0));
    assert(near(m.ground[0],-9876.5f) && near(m.ground[1],-71234) && near(m.ground[2],152));
    assert(!strcmp(m.place,"CELL -2,-9 Bitter Coast Region"));
    assert(AW_DbgMarkFormat(&m,out,sizeof(out))>0 && !strcmp(out,outdoors));   /* the writer's own form */
    assert(AW_DbgMarkParse(out,&back)==1 && !memcmp(&back,&m,sizeof(m)));
    assert(AW_DbgMarkParse(room,&m)==1);
    assert(m.number==2 && !strcmp(m.name,"vault") && !strcmp(m.map,"ric5e9a38a4d") && !m.global);
    assert(near(m.pitch,-12.5f) && !strcmp(m.place,"INT Seyda Neen, Census and Excise Office"));
    assert(AW_DbgMarkFormat(&m,out,sizeof(out))>0 && !strcmp(out,room));
    /* the writer: one decimal, a trailing ".0" dropped, "-0" as "0" */
    m.point[0]=-0.01f;m.point[1]=12.345f;m.point[2]=-83.96f;m.yaw=359.94f;m.pitch=0;
    assert(AW_DbgMarkFormat(&m,out,sizeof(out))>0);
    assert(!strcmp(out,"2|vault|ric5e9a38a4d|0 12.3 -84|359.9 0|-|INT Seyda Neen, Census and Excise Office|AmiWind v0.0.73-dev2"));
    assert(AW_DbgMarkFormat(&m,out,10)==0);                                 /* does not fit */
    m.yaw=360;assert(AW_DbgMarkFormat(&m,out,sizeof(out))==0);            /* yaw 0..<360 */
    m.yaw=0;m.pitch=89.5f;assert(AW_DbgMarkFormat(&m,out,sizeof(out))==0);   /* pitch -89..89, the look range */
}
static void names_and_numbers(void) {
    aw_dbgmark_t m;
    assert(AW_DbgMarkNumber("1")==1 && AW_DbgMarkNumber("9999")==9999);
    assert(!AW_DbgMarkNumber("0") && !AW_DbgMarkNumber("01") && !AW_DbgMarkNumber("10000") && !AW_DbgMarkNumber("-1"));
    assert(!AW_DbgMarkNumber("1a") && !AW_DbgMarkNumber("") && !AW_DbgMarkNumber(NULL));
    assert(AW_DbgMarkValidName("vault") && AW_DbgMarkValidName("Seyda_Neen-2.b"));
    assert(AW_DbgMarkValidName("abcdefghijklmnopqrstuvwxyz01234"));          /* 31 */
    assert(!AW_DbgMarkValidName("abcdefghijklmnopqrstuvwxyz012345"));        /* 32 */
    assert(!AW_DbgMarkValidName("1st") && !AW_DbgMarkValidName("_a") && !AW_DbgMarkValidName("") && !AW_DbgMarkValidName("a b"));
    assert(!AW_DbgMarkValidName("a|b") && !AW_DbgMarkValidName(NULL));
    /* the commands' own words are no names, in any case */
    assert(!AW_DbgMarkValidName("list") && !AW_DbgMarkValidName("DEL") && !AW_DbgMarkValidName("Clear"));
    assert(!AW_DbgMarkValidName("spell") && !AW_DbgMarkValidName("yes") && AW_DbgMarkValidName("lists"));
    assert(AW_DbgMarkParse("7|Vault|seyda|0 0 0|0 0|-|-|-",&m)==1);
    assert(AW_DbgMarkMatches(&m,"7") && AW_DbgMarkMatches(&m,"vault") && AW_DbgMarkMatches(&m,"VAULT"));
    assert(!AW_DbgMarkMatches(&m,"8") && !AW_DbgMarkMatches(&m,"vaults") && !AW_DbgMarkMatches(&m,"07"));
    assert(AW_DbgMarkParse("8|-|seyda|0 0 0|0 0|-|-|-",&m)==1 && !AW_DbgMarkMatches(&m,"x") && AW_DbgMarkMatches(&m,"8"));
}
static void refused(void) {
    const char *good="3|a|seyda|1 2 3|0 0|-|p|n";
    assert(parse(good)==1);
    assert(parse("")==0 && parse("# a comment")==0);
    assert(parse("0|a|seyda|1 2 3|0 0|-|p|n")<0);                 /* number 1..9999 */
    assert(parse("10000|a|seyda|1 2 3|0 0|-|p|n")<0);
    assert(parse("3|list|seyda|1 2 3|0 0|-|p|n")<0);              /* a command word as a name */
    assert(parse("3||seyda|1 2 3|0 0|-|p|n")<0);                  /* no name is "-" */
    assert(parse("3|a|Seyda|1 2 3|0 0|-|p|n")<0);                 /* map names are lower case */
    assert(parse("3|a|abcdefghijklmnop|1 2 3|0 0|-|p|n")<0);      /* 16 */
    assert(parse("3|a|seyda|1 2|0 0|-|p|n")<0);                   /* X Y Z */
    assert(parse("3|a|seyda|1 2 3 4|0 0|-|p|n")<0);
    assert(parse("3|a|seyda|1 2 40000|0 0|-|p|n")<0);             /* the map's range */
    assert(parse("3|a|seyda|1  2 3|0 0|-|p|n")<0);                /* single spaces */
    assert(parse("3|a|seyda|1 2 3 |0 0|-|p|n")<0);
    assert(parse("3|a|seyda|1 2 x|0 0|-|p|n")<0);
    assert(parse("3|a|seyda|1 2 3|360 0|-|p|n")<0);               /* yaw 0..<360 */
    assert(parse("3|a|seyda|1 2 3|0 -89.5|-|p|n")<0);             /* pitch -89..89, the look range */
    assert(parse("3|a|seyda|1 2 3|0|-|p|n")<0);
    assert(parse("3|a|seyda|1 2 3|0 0|1 2|p|n")<0);               /* the feet: X Y Z or - */
    assert(parse("3|a|seyda|1 2 3|0 0|1 2 3000000|p|n")<0);       /* as dbg tp's range */
    assert(parse("3|a|seyda|1 2 3|0 0|-||n")<0);                  /* the place is never empty */
    assert(parse("3|a|seyda|1 2 3|0 0|-|p|")<0);                  /* nor the note */
    assert(parse("3|a|seyda|1 2 3|0 0|-|p|n|x")<0);               /* nine fields */
    assert(parse("3|a|seyda|1 2 3|0 0|-|p")<0);                   /* seven */
    assert(parse("3|a|seyda|1 2 3|0 0|-|p|n\t")<0);               /* printable ASCII only */
    {
        char line[AW_DBGMARK_LINE+8];
        memset(line,'x',sizeof(line));memcpy(line,good,strlen(good));line[AW_DBGMARK_LINE]=0;
        assert(parse(line)<0);                                    /* 384 characters */
    }
}
static void clean_text(void) {
    char out[12];
    AW_DbgMarkCleanText("a|b\tc  ",out,sizeof(out));assert(!strcmp(out,"a b c"));
    AW_DbgMarkCleanText("",out,sizeof(out));assert(!strcmp(out,"-"));
    AW_DbgMarkCleanText(NULL,out,sizeof(out));assert(!strcmp(out,"-"));
    AW_DbgMarkCleanText("0123456789abcdef",out,sizeof(out));assert(!strcmp(out,"0123456789a"));
    AW_DbgMarkCleanText("\xe4x",out,sizeof(out));assert(!strcmp(out," x"));
}
int main(void) {
    fields();names_and_numbers();refused();clean_text();
    puts("aga_dbgmark_test: ok");
    return 0;
}
