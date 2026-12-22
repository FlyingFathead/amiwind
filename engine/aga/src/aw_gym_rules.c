/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_gym_rules.c: the stats gym's rules that need no engine (GYM-MENU-SPAR-PICKER-75; aw_gym_rules.h, docs/STATS_GYM.md
 * "Sparring" and "The menu"), pure: no file, no game state. The spar's words, its line and its end; the menu's length
 * box: the lengths each skill's station takes, its rows and the console words a choice runs (the same words the console
 * prints, so a macro repeats them). Host-tested by tests/aga_gym_rules_test.c. */
#include <stdio.h>
#include <string.h>
#include "aw_gym_rules.h"

/* ---- the spar ---- */
static int same(const char *a,const char *b){
    int x,y;
    for(;;a++,b++){
        x=(unsigned char)*a;y=(unsigned char)*b;
        if(x>='A' && x<='Z')x+=32;
        if(y>='A' && y<='Z')y+=32;
        if(x!=y)return 0;
        if(!x)return 1;
    }
}
/* a whole number of up to six digits: 1 with *N */
static int number(const char *w,int *n){
    int v=0,i;
    if(!w || !w[0])return 0;
    for(i=0;w[i];i++){
        if(w[i]<'0' || w[i]>'9' || i>=6)return 0;
        v=v*10+(w[i]-'0');
    }
    *n=v;return 1;
}
static int keyword(const char *w){return w && (same(w,"rounds") || same(w,"death"));}
int AW_GymSparArgs(int argc,char **argv,char *id,int size,aw_gym_spar_t *out){
    int i=0,used=0,n,seconds=0,rounds=0,death=0;
    if(!id || size<2 || !out)return 0;
    id[0]=0;memset(out,0,sizeof(*out));
    /* the id: its words up to the first number or word of the length (Morrowind ids hold spaces: hlaalu guard) */
    for(;i<argc && argv[i] && !number(argv[i],&n) && !keyword(argv[i]);i++){
        int len=(int)strlen(argv[i]);
        if(!len)continue;
        if(used+(used?1:0)+len>=size)return 0;
        if(used)id[used++]=' ';
        memcpy(id+used,argv[i],(size_t)len);used+=len;id[used]=0;
    }
    for(;i<argc;i++){
        if(!argv[i])return 0;
        if(number(argv[i],&n)){
            if(seconds || n<1 || n>AW_GYM_SPAR_MAX_SECONDS)return 0;
            seconds=n;
        }else if(same(argv[i],"rounds")){
            if(rounds || i+1>=argc || !number(argv[i+1],&n) || n<1 || n>AW_GYM_SPAR_MAX_ROUNDS)return 0;
            rounds=n;i++;
        }else if(same(argv[i],"death")){
            if(death)return 0;
            death=1;
        }else return 0;                                  /* a word after the length that is none of its words */
    }
    if(!seconds && !rounds)seconds=AW_GYM_SPAR_SECONDS;
    out->seconds=seconds;out->rounds=rounds;out->death=death;
    return 1;
}
int AW_GymSparLength(const aw_gym_spar_t *s,char *out,int size){
    char a[24],b[24];int n;
    if(!s || !out || size<1)return -1;
    a[0]=b[0]=0;
    if(s->seconds)sprintf(a,"%d s",s->seconds);
    if(s->rounds)sprintf(b,"%d round%s",s->rounds,s->rounds==1?"":"s");
    n=snprintf(out,(size_t)size,"%s%s%s%s",a,a[0] && b[0]?" or ":"",b,s->death?" to the death":"");
    if(n<0 || n>=size){out[0]=0;return -1;}
    return n;
}
int AW_GymSparWords(const char *id,const aw_gym_spar_t *s,char *out,int size){
    char seconds[16],rounds[24];int n,quote;
    if(!s || !out || size<1)return -1;
    out[0]=0;
    if(id && (strchr(id,'"') || strchr(id,';') || strchr(id,'\n')))return -1;   /* it would end the command */
    seconds[0]=rounds[0]=0;
    if(s->seconds)sprintf(seconds," %d",s->seconds);
    if(s->rounds)sprintf(rounds," rounds %d",s->rounds);
    quote=id && strchr(id,' ')!=NULL;
    n=snprintf(out,(size_t)size,"dbg gym spar%s%s%s%s%s%s%s",id && *id?" ":"",quote?"\"":"",id?id:"",quote?"\"":"",
               seconds,rounds,s->death?" death":"");
    if(n<0 || n>=size){out[0]=0;return -1;}
    return n;
}
static int under(float health,float maximum){return maximum>0 && health*AW_GYM_SPAR_LINE<maximum;}
int AW_GymSparDown(float you,float you_max,float it,float it_max,int it_dead,int death){
    int down=0;
    if(you<=0 || (!death && under(you,you_max)))down|=AW_GYM_SPAR_YOU;
    if(it_dead || (!death && (it<=0 || under(it,it_max))))down|=AW_GYM_SPAR_IT;
    return down;
}
int AW_GymSparOver(const aw_gym_spar_t *s,double seconds,int rounds){
    if(!s)return 0;
    if(s->rounds && rounds>=s->rounds)return AW_GYM_SPAR_ROUNDS;
    if(s->seconds && seconds>=s->seconds)return AW_GYM_SPAR_TIME;
    if(!s->seconds && seconds>=AW_GYM_SPAR_MAX_SECONDS)return AW_GYM_SPAR_LIMIT;
    return 0;
}

/* ---- the menu's length box ---- */
/* per kind (AW_GYM_LEN_*): the button, the noun of one and of more, the words before the count */
static const struct {const char *button,*one,*more,*words;} lengths[AW_GYM_LENS]={
    {"","","",""},
    {"Laps","lap","laps","dbg gym run"},
    {"Jumps","jump","jumps","dbg gym jump"},
    {"Falls","fall","falls","dbg gym fall"},
    {"Casts","cast","casts","dbg gym cast"},
    {"Shots","shot","shots","dbg gym shoot"},
    {"Blows","blow","blows","dbg gym ring"},
    {"Spar seconds","second of sparring","seconds of sparring","dbg gym spar"},
    {"Probe","probe try","probe tries","dbg gym security probe"},
    {"Pick","pick try","pick tries","dbg gym security pick"},
    {"Both","try of both","tries of both","dbg gym security both"},
};
static int kind_ok(int kind){return kind>AW_GYM_LEN_NONE && kind<AW_GYM_LENS;}
int AW_GymRingRoleOf(int skill){
    switch(skill){
    case 0:return 3;                                     /* Block: the held block */
    case 2:case 3:case 17:case 21:return 2;              /* Medium, Heavy, Light Armor, Unarmored: blows taken */
    case 4:case 5:case 6:case 7:case 22:case 26:return 1;   /* Blunt, Long Blade, Axe, Spear, Short Blade, Hand-to-hand */
    }
    return 0;
}
int AW_GymLengthKinds(int station,int skill,int *kinds){
    int n=0;
    if(!kinds)return 0;
    switch(station){
    case AW_GYM_AT_SECURITY:kinds[n++]=AW_GYM_LEN_PROBE;kinds[n++]=AW_GYM_LEN_PICK;kinds[n++]=AW_GYM_LEN_BOTH;break;
    case AW_GYM_AT_RUN:kinds[n++]=AW_GYM_LEN_LAPS;break;
    case AW_GYM_AT_JUMP:kinds[n++]=AW_GYM_LEN_JUMPS;kinds[n++]=AW_GYM_LEN_FALLS;break;
    case AW_GYM_AT_RING:
        if(AW_GymRingRoleOf(skill))kinds[n++]=AW_GYM_LEN_BLOWS;
        kinds[n++]=AW_GYM_LEN_SECONDS;
        break;
    case AW_GYM_AT_CAST:kinds[n++]=AW_GYM_LEN_CASTS;break;
    case AW_GYM_AT_SHOOT:kinds[n++]=AW_GYM_LEN_SHOTS;break;
    }
    return n;
}
const char *AW_GymLengthButton(int kind){return kind_ok(kind)?lengths[kind].button:"";}
int AW_GymLengthNeedsLevel(int kind){return kind==AW_GYM_LEN_PICK || kind==AW_GYM_LEN_BOTH;}
int AW_GymLengthNeedsPartner(int kind){return kind==AW_GYM_LEN_BLOWS || kind==AW_GYM_LEN_SHOTS;}
int AW_GymLengthLabel(int kind,int count,char *out,int size){
    int n;
    if(!out || size<1)return -1;
    out[0]=0;
    if(!kind_ok(kind) || count<1)return -1;
    n=snprintf(out,(size_t)size,"%d %s",count,count==1?lengths[kind].one:lengths[kind].more);
    if(n<0 || n>=size){out[0]=0;return -1;}
    return n;
}
int AW_GymRowOf(const unsigned char *rows,int count,unsigned long reference,const char *id){
    const unsigned char *r;int i,k,a,b;
    if(!rows || (!reference && (!id || !*id)))return -1;
    for(i=0;i<count;i++){
        r=rows+i*AW_GYM_ROW_BYTES;
        if(reference){
            if(((unsigned long)r[4]|(unsigned long)r[5]<<8|(unsigned long)r[6]<<16|(unsigned long)r[7]<<24)==reference)
                return i;
            continue;
        }
        for(k=0;k<32;k++){
            a=r[64+k];b=(unsigned char)id[k];
            if(a>='A' && a<='Z')a+=32;
            if(b>='A' && b<='Z')b+=32;
            if(a!=b || !a)break;
        }
        if(k==32?!id[32]:!r[64+k] && !id[k])return i;
    }
    return -1;
}
int AW_GymLengthRow(int kinds,int row,int *kind_index,int *count){
    if(kinds<1 || kinds>AW_GYM_LEN_KINDS || row<0 || row>=kinds*AW_GYM_LEN_ROWS)return 0;
    if(kind_index)*kind_index=row%kinds;
    if(count)*count=row/kinds+1;
    return 1;
}
int AW_GymLengthWords(int skill,int kind,int count,int level,char *out,int size){
    static const char *const role[4]={"","strike","take","block"};
    int n,r;
    if(!out || size<1)return -1;
    out[0]=0;
    if(!kind_ok(kind) || count<1 || count>AW_GYM_LEN_ROWS)return -1;
    if(AW_GymLengthNeedsLevel(kind)){
        if(level<1 || level>AW_GYM_LEVELS)return -1;
        n=snprintf(out,(size_t)size,"%s %d %d",lengths[kind].words,level,count);
    }else if(kind==AW_GYM_LEN_BLOWS){
        if(!(r=AW_GymRingRoleOf(skill)))return -1;
        n=snprintf(out,(size_t)size,"%s %s %d",lengths[kind].words,role[r],count);
    }else n=snprintf(out,(size_t)size,"%s %d",lengths[kind].words,count);
    if(n<0 || n>=size){out[0]=0;return -1;}
    return n;
}
