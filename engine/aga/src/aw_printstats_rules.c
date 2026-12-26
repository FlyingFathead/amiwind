/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg printstats / dbg printinventory, the pure rules (aw_printstats.h): the key words, the rule lines, and the compare of
 * two prints' key lines with the differences a save and its load make by themselves. No engine headers. */
#include <stdlib.h>
#include <string.h>
#include "aw_format.h"
#include "aw_printstats.h"

void AW_PrintKeyWord(const char *text,char *out,int size){
    int n=0,gap=0;unsigned char c;
    if(size<1)return;
    for(;text && (c=(unsigned char)*text)!=0 && n<size-1;text++){
        if(c>='A' && c<='Z')c=(unsigned char)(c+32);
        if((c>='a' && c<='z') || (c>='0' && c<='9')){
            if(gap && n && n<size-2)out[n++]='_';
            out[n++]=(char)c;gap=0;
        }else gap=1;
    }
    out[n]=0;
    if(!n && size>4)strcpy(out,"none");
}
void AW_PrintRule(char *out,int size,int width,int heavy,const char *heading){
    int n=0,k;char c=heavy?'=':'-';
    if(size<2){if(size>0)out[0]=0;return;}
    if(width<8)width=8;
    if(width>size-1)width=size-1;
    if(heading && heading[0]){
        out[n++]=c;out[n++]=c;out[n++]=' ';
        for(k=0;heading[k] && n<width-3;k++)out[n++]=heading[k];
        out[n++]=' ';
    }
    while(n<width)out[n++]=c;
    out[n]=0;
}
/* the key's length (up to its '=' or its end) */
static int key_bytes(const char *line){const char *e=strchr(line,'=');return e?(int)(e-line):(int)strlen(line);}
/* PATTERN against the KEY of N bytes: '*' stands for one part of the key (no '.') */
static int match(const char *p,const char *k,int n){
    int i=0;
    for(;*p;p++){
        if(*p=='*'){if(i>=n || k[i]=='.')return 0;while(i<n && k[i]!='.')i++;continue;}
        if(i>=n || k[i]!=*p)return 0;
        i++;
    }
    return i==n;
}
/* the first pattern that matches decides; '*' stands for the rest of one part of the key (at least one character) */
static const struct {const char *key;float within;} rules[]={
    {"*.header.hour",AW_PRINT_LEFT_OUT},{"*.header.save",AW_PRINT_LEFT_OUT},
    {"stats.effects.debug*.*",AW_PRINT_LEFT_OUT},   /* dbg levitate's own entry: never saved (aw_effects.h) */
    {"stats.stance.debug*",AW_PRINT_LEFT_OUT},
    {"*.header.x",4},{"*.header.y",4},{"*.header.z",4},
    {"*.header.ox",16},{"*.header.oy",16},{"*.header.oz",16},   /* the original's units, four to the map's */
    {"*.header.facing",2},{"*.header.tilt",2},
    {"stats.vitals.fatigue.current",5},
    {"stats.effects.*.left",5},{"stats.effects.*.run",5},
    {"stats.spells.*.chance",2},{"stats.powers.*.ready_in",.25f},
    {"stats.stance.breath",5},
    {"stats.stance.light_left",10},{"inv.hand.*.light_left",10}   /* a lit light burns on between the two prints */
};
static float tolerance(const char *key,int n){
    int i;
    for(i=0;i<(int)(sizeof(rules)/sizeof(rules[0]));i++)if(match(rules[i].key,key,n))return rules[i].within;
    return 0;
}
float AW_PrintTolerance(const char *key){return tolerance(key,key_bytes(key));}
int AW_PrintMayEnd(const char *key,float left){
    int n=key_bytes(key);
    return n>15 && !strncmp(key,"stats.effects.",14) && left>=0 && left<=5;
}
static int by_key(const void *a,const void *b){
    const char *x=*(const char *const *)a,*y=*(const char *const *)b;
    int nx=key_bytes(x),ny=key_bytes(y),c=strncmp(x,y,(size_t)(nx<ny?nx:ny));
    return c?c:nx-ny;
}
int AW_PrintIndex(char *buf,long bytes,const char **lines,int max){
    long i,start=0;int n=0;
    for(i=0;i<bytes;i++){
        if(buf[i]!='\n')continue;
        buf[i]=0;
        if(i>start){if(n>=max)return -1;lines[n++]=buf+start;}
        start=i+1;
    }
    if(n>1)qsort((void *)lines,(size_t)n,sizeof(*lines),by_key);
    return n;
}
/* the line of the key of N bytes among the sorted LINES, NULL none */
static const char *find(const char **lines,int count,const char *key,int n){
    int lo=0,hi=count-1,mid,k,c;
    while(lo<=hi){
        mid=(lo+hi)/2;k=key_bytes(lines[mid]);
        c=strncmp(lines[mid],key,(size_t)(k<n?k:n));
        if(!c)c=k-n;
        if(!c)return lines[mid];
        if(c<0)lo=mid+1;else hi=mid-1;
    }
    return NULL;
}
const char *AW_PrintFind(const char **lines,int n,const char *key){
    const char *l=find(lines,n,key,(int)strlen(key));
    return l?l+key_bytes(l)+(l[key_bytes(l)]=='='):NULL;
}
static int number(const char *s,double *out){
    char *end;
    if(!s || !*s)return 0;
    *out=Q_strtod(s,&end);
    return end && end!=s && !*end;
}
/* the time left of the record of the effect key line L on its side (LINES): -1 when it has none or is constant */
static float effect_left(const char **lines,int count,const char *l){
    char key[AW_PRINT_LINE];int n=key_bytes(l),cut=n;double v;const char *found;
    while(cut>0 && l[cut-1]!='.')cut--;
    if(cut<=0 || cut+5>=(int)sizeof(key))return -1;
    memcpy(key,l,(size_t)cut);memcpy(key+cut,"left",5);
    found=AW_PrintFind(lines,count,key);
    return found && number(found,&v)?(float)v:-1;
}
static int same_value(const char *key,int n,const char *a,const char *b,float within){
    double x,y,d;
    if(!strcmp(a,b))return 1;
    if(within<=0 || !number(a,&x) || !number(b,&y))return 0;
    d=x>y?x-y:y-x;
    if(n>7 && !strncmp(key+n-7,".facing",7) && d>180)d=360-d;   /* a facing wraps at 360 */
    return d<=within;
}
int AW_PrintCompare(const char **was,int nw,const char **now,int nn,aw_print_diff_fn fn,void *ctx,
                    aw_print_compare_t *out){
    int i=0,j=0,c,n;float within;const char *a,*b;aw_print_compare_t r;
    memset(&r,0,sizeof(r));r.was=nw;r.now=nn;
    while(i<nw || j<nn){
        a=i<nw?was[i]:NULL;b=j<nn?now[j]:NULL;
        if(a && b){c=by_key(&a,&b);}
        else c=a?-1:1;
        if(c){
            /* on one side only: an effect that ran out between the prints, else a difference */
            const char *l=c<0?a:b,**side=c<0?was:now;int count=c<0?nw:nn;
            n=key_bytes(l);
            if(tolerance(l,n)<0)r.left_out++;
            else if(AW_PrintMayEnd(l,effect_left(side,count,l)))r.ended++;
            else{r.differ++;if(fn)fn(ctx,l,n,c<0?l+n+(l[n]=='='):NULL,c<0?NULL:l+n+(l[n]=='='));}
            if(c<0)i++;else j++;
            continue;
        }
        n=key_bytes(a);within=tolerance(a,n);
        if(within<0)r.left_out++;
        else{
            const char *va=a+n+(a[n]=='='),*vb=b+n+(b[n]=='=');
            if(!strcmp(va,vb))r.same++;
            else if(same_value(a,n,va,vb,within))r.tolerated++;
            else{r.differ++;if(fn)fn(ctx,a,n,va,vb);}
        }
        i++;j++;
    }
    if(out)*out=r;
    return r.differ;
}
