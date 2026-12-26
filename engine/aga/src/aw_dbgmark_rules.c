/* SPDX-License-Identifier: GPL-2.0-or-later
 * The debug marks file line (aw_dbgmark.h, docs/CAMERA_MARKS.md "Debug marks"; DBG-MARK-RECALL-73):
 *
 *   NUMBER|NAME|MAP|X Y Z|YAW PITCH|GROUND|PLACE|NOTE
 *
 * NUMBER 1..9999; NAME a mark's name or "-"; MAP the map the player stood in and X Y Z the player's origin in its own
 * units; YAW PITCH the view; GROUND "-" (a room) or the original coordinates of the feet "X Y Z" (outdoors: the recall
 * travels as dbg tp X Y Z does); PLACE the cell in words and NOTE the version and the game's date, free printable text
 * without "|". The file starts with the line AWDM1; lines starting with "#" and empty lines are comments. No engine
 * dependencies: host-tested (tests/aga_dbgmark_test.c). */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_format.h"
#include "aw_dbgmark.h"
#include "aw_look.h"   /* a mark's pitch: the player's look range (PLAYER-LOOK-RANGE-ORIGINAL-76) */

static int lower(int c){return c>='A' && c<='Z'?c-'A'+'a':c;}
static int same_name(const char *a,const char *b) {
    while(*a && *b && lower((unsigned char)*a)==lower((unsigned char)*b)){a++;b++;}
    return !*a && !*b;
}
int AW_DbgMarkValidName(const char *name) {
    static const char *const words[]={"list","del","clear","spell","yes"};
    int n=0,i;const char *p;
    if(!name || !((name[0]>='a' && name[0]<='z') || (name[0]>='A' && name[0]<='Z')))return 0;
    for(p=name;*p;p++,n++){
        char c=*p;
        if(n>=AW_DBGMARK_NAME-1 || !((c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9') ||
                                     c=='_' || c=='-' || c=='.'))return 0;
    }
    for(i=0;i<(int)(sizeof(words)/sizeof(words[0]));i++)if(same_name(name,words[i]))return 0;
    return 1;
}
int AW_DbgMarkNumber(const char *text) {
    int n=0;
    if(!text || text[0]<'1' || text[0]>'9')return 0;
    for(;*text;text++){
        if(*text<'0' || *text>'9')return 0;
        n=n*10+(*text-'0');
        if(n>AW_DBGMARK_MAX)return 0;
    }
    return n;
}
int AW_DbgMarkMatches(const aw_dbgmark_t *m,const char *key) {
    int n=AW_DbgMarkNumber(key);
    if(n)return m->number==n;
    return m->name[0] && key && same_name(m->name,key);
}
static int valid_map(const char *map) {
    int n=0;
    if(!*map)return 0;
    for(;*map;map++,n++)if(n>=AW_DBGMARK_MAP-1 || !((*map>='a' && *map<='z') || (*map>='0' && *map<='9') || *map=='_'))return 0;
    return 1;
}
/* One number of a space-separated list: digits, sign and point only (aw_cam_rules.c's rule). */
static int number(const char **text,double low,double high,float *out) {
    char token[24],*end;int n=0;double value;const char *p=*text;
    while(*p && *p!=' '){
        if(n>=(int)sizeof(token)-1 || !((*p>='0' && *p<='9') || *p=='-' || *p=='+' || *p=='.'))return 0;
        token[n++]=*p++;
    }
    token[n]=0;if(!n)return 0;
    value=Q_strtod(token,&end);
    if(end==token || *end || !(value>=low && value<=high))return 0;
    *out=(float)value;
    if(*p==' '){p++;if(!*p || *p==' ')return 0;}
    *text=p;return 1;
}
static int numbers(const char *text,float *out,int most,double bound) {
    int n=0;
    while(*text){if(n>=most || !number(&text,-bound,bound,&out[n]))return -1;n++;}
    return n;
}
static int split(char *line,char **field) {
    int i;char *p;
    field[0]=line;
    for(i=1;i<8;i++){p=strchr(field[i-1],'|');if(!p)return 0;*p=0;field[i]=p+1;}
    return !strchr(field[7],'|');
}
static int text_field(const char *in,char *out,int size) {
    int n=(int)strlen(in);
    if(!n || n>=size)return 0;
    strcpy(out,in);return 1;
}
int AW_DbgMarkParse(const char *text,aw_dbgmark_t *m) {
    char line[AW_DBGMARK_LINE],*field[8];const char *p;int n;float view[2];
    memset(m,0,sizeof(*m));
    n=(int)strlen(text);
    if(!n || text[0]=='#')return 0;
    if(n>=AW_DBGMARK_LINE)return -1;
    for(p=text;*p;p++)if((unsigned char)*p<32 || (unsigned char)*p>126)return -1;
    strcpy(line,text);
    if(!split(line,field) || !(m->number=AW_DbgMarkNumber(field[0])))return -1;
    if(strcmp(field[1],"-")){if(!AW_DbgMarkValidName(field[1]))return -1;strcpy(m->name,field[1]);}
    if(!valid_map(field[2]))return -1;
    strcpy(m->map,field[2]);
    if(numbers(field[3],m->point,3,AW_DBGMARK_LOCAL_BOUND)!=3)return -1;
    /* the pitch: the player's look range (aw_look.h, PLAYER-LOOK-RANGE-ORIGINAL-76; -80..80 before, still read) */
    if(numbers(field[4],view,2,360)!=2 || !(view[0]>=0 && view[0]<360) || !AW_LOOK_WITHIN(view[1]))return -1;
    m->yaw=view[0];m->pitch=view[1];
    if(strcmp(field[5],"-")){
        if(numbers(field[5],m->ground,3,AW_DBGMARK_GLOBAL_BOUND)!=3)return -1;
        m->global=1;
    }
    if(!text_field(field[6],m->place,sizeof(m->place)) || !text_field(field[7],m->note,sizeof(m->note)))return -1;
    return 1;
}
/* One decimal, a trailing zero dropped ("-20088", "-64.7", "0"). */
static int put_number(char *out,int size,float value) {
    char text[32];int n;
    if(!(fabs(value)<AW_DBGMARK_GLOBAL_BOUND+1))return 0;
    n=snprintf(text,sizeof(text),"%.1f",(double)value);
    if(n<1 || n>=(int)sizeof(text))return 0;
    if(n>2 && text[n-1]=='0' && text[n-2]=='.'){n-=2;text[n]=0;}
    if(!strcmp(text,"-0")){strcpy(text,"0");n=1;}
    if(n>=size)return 0;
    strcpy(out,text);return n;
}
void AW_DbgMarkCleanText(const char *in,char *out,int size) {
    int n=0;
    if(size<2){if(size==1)out[0]=0;return;}
    for(;in && *in && n<size-1;in++)out[n++]=((unsigned char)*in<32 || (unsigned char)*in>126 || *in=='|')?' ':*in;
    while(n>0 && out[n-1]==' ')n--;
    out[n]=0;
    if(!n){out[0]='-';out[1]=0;}
}
int AW_DbgMarkFormat(const aw_dbgmark_t *m,char *out,int size) {
    char p[3][32],v[2][32],g[3][32],ground[100],line[AW_DBGMARK_LINE+8];int i,n;aw_dbgmark_t check;
    for(i=0;i<3;i++)if(!put_number(p[i],sizeof(p[i]),m->point[i]))return 0;
    if(!put_number(v[0],sizeof(v[0]),m->yaw) || !put_number(v[1],sizeof(v[1]),m->pitch))return 0;
    if(m->global){
        for(i=0;i<3;i++)if(!put_number(g[i],sizeof(g[i]),m->ground[i]))return 0;
        snprintf(ground,sizeof(ground),"%s %s %s",g[0],g[1],g[2]);
    }else strcpy(ground,"-");
    n=snprintf(line,sizeof(line),"%d|%s|%s|%s %s %s|%s %s|%s|%s|%s",m->number,m->name[0]?m->name:"-",m->map,p[0],p[1],
               p[2],v[0],v[1],ground,m->place,m->note);
    if(n<1 || n>=AW_DBGMARK_LINE || n>=size || AW_DbgMarkParse(line,&check)!=1)return 0;
    strcpy(out,line);return n;
}
