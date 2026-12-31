/* SPDX-License-Identifier: GPL-2.0-or-later
 * Named routes kept from walks: the rules (aw_route_rules.h; DBG-INTERACT-ROUTES-73 part 2). No engine here; host-tested
 * by tests/aga_route_test.c. Numbers are written and read by hand, one decimal, never by the C library's float
 * formatting (the engine's printf family is its own: ENGINE-FPSP-MISSING-31). */
#include <stdio.h>
#include <string.h>
#include "aw_route_rules.h"

int AW_DbgRouteNameOk(const char *name)
{
    int n;
    if(!name || !name[0])return 0;
    for(n=0;name[n];n++){
        char c=name[n];
        if(n>=AW_ROUTE_NAME-1)return 0;
        if(!((c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9') || c=='-' || c=='_'))return 0;
    }
    return 1;
}
void AW_DbgRouteClear(aw_route_t *r){memset(r,0,sizeof(*r));}

static void copy_text(char *out,int size,const char *s)
{
    int n=0;
    if(size<1)return;
    if(s)for(;s[n] && n<size-1;n++)out[n]=s[n];
    out[n]=0;
}
static float sq(float x){return x*x;}
static float flat2(const float a[3],const float b[3]){return sq(a[0]-b[0])+sq(a[1]-b[1]);}
static float far2(const float a[3],const float b[3]){return flat2(a,b)+sq(a[2]-b[2]);}
static int keep(aw_route_t *r,const float at[3],int facing)
{
    aw_route_seg_t *s;
    if(r->points>=AW_ROUTE_POINTS || !r->segs){r->full=1;return 0;}
    s=&r->seg[r->segs-1];
    memcpy(r->at[r->points],at,sizeof(r->at[0]));r->facing[r->points]=(short)facing;
    r->points++;s->count++;
    return 1;
}
static int facing_of(int degrees){degrees%=360;return degrees<0?degrees+360:degrees;}
int AW_DbgRouteBegin(aw_route_t *r,int world,const char *map,const char *at_words,const float at[3],int facing)
{
    aw_route_seg_t *s;
    if(r->segs>=AW_ROUTE_SEGS || r->points>=AW_ROUTE_POINTS){r->full=1;return 0;}
    s=&r->seg[r->segs++];
    memset(s,0,sizeof(*s));
    s->world=world?1:0;
    copy_text(s->map,sizeof(s->map),world?"":map);
    copy_text(s->at,sizeof(s->at),at_words);
    s->first=r->points;
    r->pending=0;
    memcpy(r->sample,at,sizeof(r->sample));r->sample_facing=(short)facing_of(facing);r->have_sample=1;
    memcpy(r->here,at,sizeof(r->here));r->here_facing=r->sample_facing;
    return keep(r,at,facing_of(facing));
}
/* how far P lies beside the level line A to B (squared), and above or below the line's height there (DZ) */
static float beside2(const float a[3],const float b[3],const float p[3],float *dz)
{
    float dx=b[0]-a[0],dy=b[1]-a[1],l2=dx*dx+dy*dy,t=0,x,y,z;
    if(l2>0){t=((p[0]-a[0])*dx+(p[1]-a[1])*dy)/l2;if(t<0)t=0;if(t>1)t=1;}
    x=a[0]+t*dx;y=a[1]+t*dy;z=a[2]+t*(b[2]-a[2]);
    *dz=p[2]>z?p[2]-z:z-p[2];
    return sq(p[0]-x)+sq(p[1]-y);
}
int AW_DbgRouteSample(aw_route_t *r,const float at[3],int facing)
{
    const float *last;int i,bad=0,kept=0;float dz;
    if(!r->segs || r->full)return 0;
    facing=facing_of(facing);
    memcpy(r->here,at,sizeof(r->here));r->here_facing=(short)facing;
    if(r->have_sample && far2(at,r->sample)<AW_ROUTE_SAMPLE*AW_ROUTE_SAMPLE)return 0;
    last=r->at[r->points-1];
    for(i=0;i<r->pending && !bad;i++)
        if(beside2(last,at,r->pend[i],&dz)>AW_ROUTE_SIDE*AW_ROUTE_SIDE || dz>AW_ROUTE_RISE)bad=1;
    if(!bad && flat2(last,at)>AW_ROUTE_SPAN*AW_ROUTE_SPAN)bad=1;
    memcpy(r->sample,at,sizeof(r->sample));r->sample_facing=(short)facing;r->have_sample=1;
    if(bad && !r->pending)return keep(r,at,facing);   /* the first sample after the point is already past the span */
    if(bad){
        /* the sample before this one is the corner: kept, and the line starts again from it */
        kept=keep(r,r->pend[r->pending-1],r->pend_facing[r->pending-1]);
        r->pending=0;
    }
    if(r->pending>=AW_ROUTE_PENDING){kept|=keep(r,r->pend[r->pending-1],r->pend_facing[r->pending-1]);r->pending=0;}
    memcpy(r->pend[r->pending],at,sizeof(r->pend[0]));r->pend_facing[r->pending]=(short)facing;r->pending++;
    return kept;
}
void AW_DbgRouteEndSegment(aw_route_t *r)
{
    const float *last;
    if(!r->segs || !r->have_sample)return;
    last=r->at[r->points-1];
    if(r->seg[r->segs-1].count && far2(last,r->here)<1.0f){r->pending=0;return;}
    keep(r,r->here,r->here_facing);
    r->pending=0;
}
int AW_DbgRouteLeave(aw_route_t *r,int left,unsigned long reference,int world,const char *map,const char *at_words,
                  const float at[3],int facing)
{
    aw_route_seg_t *s;
    if(!r->segs)return 0;
    AW_DbgRouteEndSegment(r);
    /* no room for the place after it: this one stays the last and leads nowhere, so that the file of a full route
     * reads back (AW_DbgRouteParse refuses one whose last segment has an exit) */
    if(r->segs>=AW_ROUTE_SEGS || r->points>=AW_ROUTE_POINTS){r->full=1;return 0;}
    s=&r->seg[r->segs-1];
    s->left=left==1?1:2;s->door=left==1?reference:0;
    return AW_DbgRouteBegin(r,world,map,at_words,at,facing);
}
int AW_DbgRouteDoors(const aw_route_t *r)
{
    int i,n=0;
    for(i=0;i<r->segs;i++)n+=r->seg[i].left==1;
    return n;
}

int AW_DbgRouteNumber(char *out,int size,float x)
{
    long tenths;int neg=x<0;
    if(neg)x=-x;
    tenths=(long)(x*10.0f+0.5f);
    if(!tenths)neg=0;
    return snprintf(out,size,"%s%ld.%ld",neg?"-":"",tenths/10,tenths%10);
}
/* one line onto OUT at *N (SIZE bytes): 0 when it does not fit */
static int put(char *out,int size,int *n,const char *line)
{
    int k=(int)strlen(line);
    if(*n+k+1>=size)return 0;
    memcpy(out+*n,line,(size_t)k);*n+=k;out[(*n)++]='\n';out[*n]=0;
    return 1;
}
static long floor_div(float v,float d){long q=(long)(v/d);if(v<0 && (float)q*d!=v)q--;return q;}
int AW_DbgRouteText(const aw_route_t *r,const char *name,const char *build,char *out,int size)
{
    char line[AW_ROUTE_LINE],x[24],y[24],z[24];int n=0,i,k,ok=1;
    if(size<1 || !r->points || !AW_DbgRouteNameOk(name))return -1;
    out[0]=0;
    ok&=put(out,size,&n,AW_ROUTE_SCHEMA);
    snprintf(line,sizeof(line),"name %s",name);ok&=put(out,size,&n,line);
    snprintf(line,sizeof(line),"build %s",build && build[0]?build:"unknown");ok&=put(out,size,&n,line);
    ok&=put(out,size,&n,"units world: the original's global units (the debug HUD's global); room: the room's own "
                        "(its local)");
    for(i=0;i<r->segs && ok;i++){
        const aw_route_seg_t *s=&r->seg[i];
        if(s->world)snprintf(line,sizeof(line),"seg world");
        else snprintf(line,sizeof(line),"seg room %s",s->map);
        ok&=put(out,size,&n,line);
        if(s->at[0]){snprintf(line,sizeof(line),"at %s",s->at);ok&=put(out,size,&n,line);}
        for(k=s->first;k<s->first+s->count && ok;k++){
            AW_DbgRouteNumber(x,sizeof(x),r->at[k][0]);AW_DbgRouteNumber(y,sizeof(y),r->at[k][1]);
            AW_DbgRouteNumber(z,sizeof(z),r->at[k][2]);
            if(s->world)snprintf(line,sizeof(line),"p %s %s %s f %d cell %ld,%ld",x,y,z,r->facing[k],
                                 floor_div(r->at[k][0],8192.0f),floor_div(r->at[k][1],8192.0f));
            else snprintf(line,sizeof(line),"p %s %s %s f %d",x,y,z,r->facing[k]);
            ok&=put(out,size,&n,line);
        }
        if(s->left==1){snprintf(line,sizeof(line),"door %lu",s->door);ok&=put(out,size,&n,line);}
        else if(s->left==2)ok&=put(out,size,&n,"gap");
    }
    snprintf(line,sizeof(line),"end %d points %d segments %d doors",r->points,r->segs,AW_DbgRouteDoors(r));
    ok&=put(out,size,&n,line);
    return ok?n:-1;
}

/* a plain number with at most one sign and one decimal point (no exponent) at *P, moved past it: 1 read */
static int number(const char **p,float *out)
{
    const char *s=*p;int neg=0,digits=0;double v=0,scale=1;
    if(*s=='-' || *s=='+'){neg=*s=='-';s++;}
    while(*s>='0' && *s<='9'){if(digits<9)v=v*10+(*s-'0');else return 0;s++;digits++;}
    if(*s=='.'){s++;while(*s>='0' && *s<='9'){scale/=10;v+=(*s-'0')*scale;s++;digits++;}}
    if(!digits || (*s && *s!=' ' && *s!=','))return 0;
    *out=(float)(neg?-v:v);*p=s;
    return 1;
}
static const char *word_after(const char *line,const char *word)
{
    size_t n=strlen(word);
    if(strncmp(line,word,n))return NULL;
    if(line[n]==0)return line+n;
    return line[n]==' '?line+n+1:NULL;
}
static int whole(const char **p,long *out)
{
    float v;
    if(!number(p,&v) || v!=(float)(long)v)return 0;
    *out=(long)v;return 1;
}
#define REFUSE(text) do{snprintf(why,size,"line %d: %s",number_of_line,text);return 0;}while(0)
int AW_DbgRouteParse(const char *text,aw_route_t *r,char *name,char *build,char *why,int size)
{
    char line[AW_ROUTE_LINE+2];const char *p,*a;int number_of_line=0,n,ended=0,named=0;
    long points,segs,doors,f;
    AW_DbgRouteClear(r);name[0]=0;build[0]=0;
    if(size>0)why[0]=0;
    p=text?text:"";
    while(*p){
        for(n=0;p[n] && p[n]!='\n';n++);
        number_of_line++;
        if(n>AW_ROUTE_LINE)REFUSE("longer than a route line");
        memcpy(line,p,(size_t)n);line[n]=0;
        p+=n;if(*p=='\n')p++;                    /* past the whole line before its \r is taken off */
        if(n && line[n-1]=='\r')line[--n]=0;
        if(ended){if(n)REFUSE("text after the end line");continue;}
        if(number_of_line==1){if(strcmp(line,AW_ROUTE_SCHEMA))REFUSE("not a route (its first line is not " AW_ROUTE_SCHEMA ")");
                              continue;}
        if(!n)continue;
        if((a=word_after(line,"name"))!=NULL){
            if(named || !AW_DbgRouteNameOk(a))REFUSE("a name of 1 to 31 of A-Z a-z 0-9 - _, once");
            copy_text(name,AW_ROUTE_NAME,a);named=1;
        }else if((a=word_after(line,"build"))!=NULL)copy_text(build,AW_ROUTE_BUILD,a);
        else if(word_after(line,"units"))continue;
        else if((a=word_after(line,"seg"))!=NULL){
            const char *m=word_after(a,"room");
            if(r->segs && !r->seg[r->segs-1].left)REFUSE("a segment that does not say how the one before it was left");
            if(r->segs>=AW_ROUTE_SEGS)REFUSE("more segments than a route holds");
            if(!strcmp(a,"world")){r->seg[r->segs].world=1;}
            else if(m && m[0] && !strchr(m,' ') && strlen(m)<AW_ROUTE_MAP)copy_text(r->seg[r->segs].map,AW_ROUTE_MAP,m);
            else REFUSE("seg world, or seg room MAP");
            r->seg[r->segs].first=r->points;r->segs++;
        }else if((a=word_after(line,"at"))!=NULL){
            if(!r->segs)REFUSE("at before a segment");
            copy_text(r->seg[r->segs-1].at,sizeof(r->seg[0].at),a);
        }else if((a=word_after(line,"p"))!=NULL){
            aw_route_seg_t *s;float v[3];int k;
            if(!r->segs || r->seg[r->segs-1].left)REFUSE("a point outside a segment");
            if(r->points>=AW_ROUTE_POINTS)REFUSE("more points than a route holds");
            s=&r->seg[r->segs-1];
            for(k=0;k<3;k++){if(!number(&a,&v[k]))REFUSE("a point is p X Y Z f FACING");while(*a==' ')a++;}
            if(!(a=word_after(a,"f")) || !whole(&a,&f) || f<0 || f>359)REFUSE("a point is p X Y Z f FACING");
            while(*a==' ')a++;
            if(*a){
                long cx,cy;const char *c=word_after(a,"cell");
                if(!s->world || !c || !whole(&c,&cx) || *c!=',' || (c++,!whole(&c,&cy)) || *c)
                    REFUSE("only a world point names its cell, as cell X,Y");
            }
            memcpy(r->at[r->points],v,sizeof(v));r->facing[r->points]=(short)f;r->points++;s->count++;
        }else if((a=word_after(line,"door"))!=NULL){
            long ref;
            if(!r->segs || r->seg[r->segs-1].left || !r->seg[r->segs-1].count)REFUSE("a door after a segment's points");
            if(!whole(&a,&ref) || *a || ref<=0)REFUSE("door REFERENCE (a whole number)");
            r->seg[r->segs-1].left=1;r->seg[r->segs-1].door=(unsigned long)ref;
        }else if(!strcmp(line,"gap")){
            if(!r->segs || r->seg[r->segs-1].left || !r->seg[r->segs-1].count)REFUSE("a gap after a segment's points");
            r->seg[r->segs-1].left=2;
        }else if((a=word_after(line,"end"))!=NULL){
            /* read by hand (whole, word_after), never sscanf: any sscanf links the C library's float scanner, whose
             * strtod reaches 68040-unimplemented instructions (gate 18217; ENGINE-FPU-UNIMPL-31) */
            const char *e=a;
            if(!whole(&e,&points) || *e!=' ' || !(e=word_after(e+1,"points")) || !whole(&e,&segs) || *e!=' ' ||
               !(e=word_after(e+1,"segments")) || !whole(&e,&doors) || *e!=' ' || strcmp(e+1,"doors"))
                REFUSE("end N points N segments N doors");
            if(!r->segs || r->seg[r->segs-1].left || !r->seg[r->segs-1].count)
                REFUSE("the last segment must hold points and lead nowhere");
            if(points!=r->points || segs!=r->segs || doors!=AW_DbgRouteDoors(r))REFUSE("its counts are not the file's");
            ended=1;
        }else REFUSE("not a line of a route");
    }
    if(!ended){snprintf(why,size,"no end line (the file is cut)");return 0;}
    if(!named){snprintf(why,size,"no name line");return 0;}
    return 1;
}

int AW_DbgRouteLegs(const aw_route_t *r,int seg)
{
    if(seg<0 || seg>=r->segs)return 0;
    return (r->seg[seg].count+AW_ROUTE_LEG-1)/AW_ROUTE_LEG;
}
int AW_DbgRouteLegLine(const aw_route_t *r,int seg,int leg,int run,int path,char *out,int size)
{
    const aw_route_seg_t *s;int k,from,to,n;char x[24],y[24],z[24];
    if(leg<0 || leg>=AW_DbgRouteLegs(r,seg) || size<1)return 0;
    s=&r->seg[seg];
    from=s->first+leg*AW_ROUTE_LEG;to=from+AW_ROUTE_LEG;
    if(to>s->first+s->count)to=s->first+s->count;
    n=snprintf(out,size,"aw_goto route %s%s",run?"run":"walk",path?" path":"");
    for(k=from;k<to && n<size;k++){
        AW_DbgRouteNumber(x,sizeof(x),r->at[k][0]);AW_DbgRouteNumber(y,sizeof(y),r->at[k][1]);
        AW_DbgRouteNumber(z,sizeof(z),r->at[k][2]);
        n+=snprintf(out+n,size-n," %s %s %s",x,y,z);
    }
    return n<size;
}

/* ---- waypoint files (aw_route_rules.h WAYPOINT FILES) ---- */
int AW_WaypointNameOk(const char *name)
{
    int n;
    if(!name || !name[0])return 0;
    for(n=0;name[n];n++){
        char c=name[n];
        if(n>=AW_WAYPOINT_NAME-1)return 0;
        if(!((c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9') || c=='-' || c=='_'))return 0;
    }
    return 1;
}
static int lower(int c){return c>='A' && c<='Z'?c+32:c;}
int AW_WaypointStem(const char *word,char *stem,int size)
{
    int n,e=(int)(sizeof(AW_WAYPOINT_EXT)-1),k,ext=1;
    if(!word || !stem || size<1)return 0;
    stem[0]=0;
    n=(int)strlen(word);
    if(n<=e)ext=0;
    for(k=0;ext && k<e;k++)if(lower((unsigned char)word[n-e+k])!=AW_WAYPOINT_EXT[k])ext=0;
    if(ext)n-=e;
    if(n<1 || n>=size || n>=AW_WAYPOINT_NAME)return 0;
    memcpy(stem,word,(size_t)n);stem[n]=0;
    if(!AW_WaypointNameOk(stem)){stem[0]=0;return 0;}
    return 1;
}
void AW_WaypointReadBegin(aw_waypoint_read_t *w){memset(w,0,sizeof(*w));}
/* a signed whole number of 1 to AW_WAYPOINT_DIGITS digits at *P, P past it: 1 read */
static int signed_whole(const char **p,long *out)
{
    const char *s=*p;long v=0;int neg=0,d=0;
    if(*s=='-' || *s=='+'){neg=*s=='-';s++;}
    while(*s>='0' && *s<='9'){if(++d>AW_WAYPOINT_DIGITS)return 0;v=v*10+(*s-'0');s++;}
    if(!d)return 0;
    *out=neg?-v:v;*p=s;return 1;
}
#define WREFUSE(text) do{snprintf(why,size,"line %d: %s",w->line,text);return -1;}while(0)
/* P is WORD alone or WORD, blanks and a text: the text without its outer blanks at *TEXT, its length; -1 another word */
static int word_text(const char *p,const char *word,const char **text)
{
    int n=(int)strlen(word),len;const char *t=p+n;
    if(strncmp(p,word,(size_t)n) || (t[0] && t[0]!=' ' && t[0]!='\t'))return -1;
    while(*t==' ' || *t=='\t')t++;
    len=(int)strlen(t);
    while(len && (t[len-1]==' ' || t[len-1]=='\t'))len--;
    *text=t;return len;
}
static int printable(const char *t,int len){int k;for(k=0;k<len;k++)if((unsigned char)t[k]<32 || (unsigned char)t[k]>126)return 0;return 1;}
const char *AW_WaypointFindWord(int kind){return kind==AW_WAYPOINT_FIND_NPC?"npc":kind==AW_WAYPOINT_FIND_DOOR?"door":"";}
/* FIND KIND TARGET's words after FIND (T, LEN): the kind, the reference or the record id into W; 1 read, 0 or -1
 * refused (WHY "line N: ...") */
static int find_words(aw_waypoint_read_t *w,const char *t,int len,char *why,int size)
{
    char text[AW_WAYPOINT_LINE+1];const char *p,*q,*kind;int k,n,ok;unsigned long ref=0,d;
    memcpy(text,t,(size_t)len);text[len]=0;p=text;
    if(!strncmp(p,"npc",3) && (p[3]==' ' || p[3]=='\t' || !p[3])){w->find=AW_WAYPOINT_FIND_NPC;p+=3;}
    else if(!strncmp(p,"door",4) && (p[4]==' ' || p[4]=='\t' || !p[4])){w->find=AW_WAYPOINT_FIND_DOOR;p+=4;}
    else{w->find=0;WREFUSE("FIND npc TARGET or FIND door TARGET: the kind first");}
    kind=AW_WaypointFindWord(w->find);
    while(*p==' ' || *p=='\t')p++;
    if(!*p){w->find=0;snprintf(why,size,"line %d: FIND %s without its target (a record id, an id in quotes, or ref N)",
                              w->line,kind);return 0;}
    if(!strncmp(p,"ref",3) && (p[3]==' ' || p[3]=='\t' || !p[3])){
        for(p+=3;*p==' ' || *p=='\t';p++);
        for(ok=1,n=0;p[n]>='0' && p[n]<='9';n++){   /* 32 bits at most, no overflow on the 68k's 32-bit long */
            d=(unsigned long)(p[n]-'0');
            if(ref>(0xffffffffUL-d)/10UL)ok=0;else ref=ref*10UL+d;
        }
        if(!ok || !n || n>AW_WAYPOINT_REF_DIGITS || p[n] || !ref){
            w->find=0;snprintf(why,size,"line %d: FIND %s ref N, a reference of 1 to 10 digits, above 0",w->line,kind);
            return 0;
        }
        w->find_ref=ref;w->find_id[0]=0;return 1;
    }
    if(*p=='"'){
        q=strchr(p+1,'"');
        n=q?(int)(q-p-1):0;
        for(ok=1,k=1;k<=n;k++)if((unsigned char)p[k]<32 || (unsigned char)p[k]>126)ok=0;
        if(!q || !ok || !n || n>=AW_WAYPOINT_FIND_ID || q[1]){
            w->find=0;snprintf(why,size,"line %d: FIND %s \"ID\": a record id of 1 to 63 characters in quotes, "
                                       "nothing after it",w->line,kind);return 0;
        }
        memcpy(w->find_id,p+1,(size_t)n);w->find_id[n]=0;w->find_ref=0;return 1;
    }
    for(ok=1,n=0;p[n] && p[n]!=' ' && p[n]!='\t';n++)if((unsigned char)p[n]<33 || (unsigned char)p[n]>126 || p[n]=='"')ok=0;
    if(!ok || n<1 || n>=AW_WAYPOINT_FIND_ID){
        w->find=0;snprintf(why,size,"line %d: FIND %s ID: a record id of 1 to 63 printable characters, in quotes when "
                                   "it holds a blank",w->line,kind);return 0;
    }
    if(p[n]){w->find=0;snprintf(why,size,"line %d: FIND %s ID: nothing after its target",w->line,kind);return 0;}
    memcpy(w->find_id,p,(size_t)n);w->find_id[n]=0;w->find_ref=0;return 1;
}
/* ROUTE-SWITCH-PRESS-77: USE ref N, USE activator ref N, USE activator ID or USE activator "ID", its words after USE
 * (T, LEN): the reference or the record id into W; 1 read, -1 refused (WHY "line N: ...") */
static int is_word(const char *p,const char *word,int n){return !strncmp(p,word,(size_t)n) && (p[n]==' ' || p[n]=='\t' || !p[n]);}
static int use_words(aw_waypoint_read_t *w,const char *t,int len,char *why,int size)
{
    char text[AW_WAYPOINT_LINE+1];const char *p,*q;int k,n,ok;unsigned long ref=0,d;
    memcpy(text,t,(size_t)len);text[len]=0;p=text;
    w->use_ref=0;w->use_id[0]=0;
    if(is_word(p,"activator",9)){
        for(p+=9;*p==' ' || *p=='\t';p++);
        if(!*p)WREFUSE("USE activator without its target (a record id, an id in quotes, or ref N)");
        if(!is_word(p,"ref",3))goto id;
    }else if(!is_word(p,"ref",3))WREFUSE("USE ref N or USE activator TARGET: what is used first");
    for(p+=3;*p==' ' || *p=='\t';p++);
    for(ok=1,n=0;p[n]>='0' && p[n]<='9';n++){   /* 32 bits at most, as a FIND's reference */
        d=(unsigned long)(p[n]-'0');
        if(ref>(0xffffffffUL-d)/10UL)ok=0;else ref=ref*10UL+d;
    }
    if(!ok || !n || n>AW_WAYPOINT_REF_DIGITS || p[n] || !ref)WREFUSE("USE ref N, a reference of 1 to 10 digits, above 0");
    w->use_ref=ref;return 1;
id:
    if(*p=='"'){
        q=strchr(p+1,'"');
        n=q?(int)(q-p-1):0;
        for(ok=1,k=1;k<=n;k++)if((unsigned char)p[k]<32 || (unsigned char)p[k]>126)ok=0;
        if(!q || !ok || !n || n>=AW_WAYPOINT_FIND_ID || q[1])
            WREFUSE("USE activator \"ID\": a record id of 1 to 63 characters in quotes, nothing after it");
        memcpy(w->use_id,p+1,(size_t)n);w->use_id[n]=0;return 1;
    }
    for(ok=1,n=0;p[n] && p[n]!=' ' && p[n]!='\t';n++)if((unsigned char)p[n]<33 || (unsigned char)p[n]>126 || p[n]=='"')ok=0;
    if(!ok || n<1 || n>=AW_WAYPOINT_FIND_ID)
        WREFUSE("USE activator ID: a record id of 1 to 63 printable characters, in quotes when it holds a blank");
    if(p[n])WREFUSE("USE activator ID: nothing after its target");
    memcpy(w->use_id,p,(size_t)n);w->use_id[n]=0;return 1;
}
int AW_WaypointReadLine(aw_waypoint_read_t *w,const char *text,long at[3],char *note,char *why,int size)
{
    char line[AW_WAYPOINT_LINE+1];int n,k;const char *p;
    if(size>0)why[0]=0;
    w->line++;
    if(!text)text="";
    for(n=0;text[n] && text[n]!='\n';n++);
    if(n && text[n-1]=='\r')n--;
    if(n>AW_WAYPOINT_LINE)WREFUSE("longer than a waypoint line (128 bytes)");
    memcpy(line,text,(size_t)n);line[n]=0;
    for(k=0;k<n;k++)if((unsigned char)line[k]<32 && line[k]!='\t')WREFUSE("a control character");
    if(w->stage==0){
        if(strcmp(line,AW_WAYPOINT_SCHEMA))WREFUSE("not a waypoint file (its first line is not " AW_WAYPOINT_SCHEMA ")");
        w->stage=1;return 0;
    }
    for(p=line;*p==' ' || *p=='\t';p++);
    if(!*p || *p=='#')return 0;
    if(w->stage==3){   /* after the FIND: comments only */
        const char *t;
        if(word_text(p,"FIND",&t)>=0)WREFUSE("a second FIND (a file has one at most)");
        WREFUSE("a line after the FIND (it comes after the last point; comments only after it)");
    }
    {
        const char *t;int len=word_text(p,"TITLE",&t);
        if(len>=0){
            if(w->points)WREFUSE("a TITLE after a point (the title comes before the first point)");
            if(w->title[0])WREFUSE("a second TITLE (a file has one at most)");
            if(!len)WREFUSE("a TITLE without its text");
            if(len>AW_WAYPOINT_TITLE)WREFUSE("a TITLE longer than 80 characters");
            if(!printable(t,len))WREFUSE("a TITLE of printable ASCII only (the console font's characters)");
            memcpy(w->title,t,(size_t)len);w->title[len]=0;
            return 0;
        }
    }
    if(w->stage==1){
        if(!strcmp(p,"EXTERIOR")){w->interior=0;w->stage=2;return 0;}
        if(!strncmp(p,"INTERIOR \"",10)){
            const char *m=p+10,*q=strchr(m,'"');
            if(!q || q==m || q[1] || q-m>=AW_ROUTE_MAP)WREFUSE("INTERIOR \"MAP\": the room's map in quotes, at most 39 bytes");
            memcpy(w->map,m,(size_t)(q-m));w->map[q-m]=0;
            w->interior=1;w->stage=2;return 0;
        }
        WREFUSE("the place first: EXTERIOR or INTERIOR \"MAP\"");
    }
    {   /* AWPOINT-FOLLOWGROUND-77 */
        const char *t;int len=word_text(p,"FOLLOWGROUND",&t);
        if(len>=0){
            if(w->points)WREFUSE("a FOLLOWGROUND after a point (it comes before the first point)");
            if(w->ground)WREFUSE("a second FOLLOWGROUND (a file has one at most)");
            if(len==3 && !strncmp(t,"off",3))WREFUSE("FOLLOWGROUND off: not yet: fly legs come later");
            if(len!=2 || strncmp(t,"on",2))WREFUSE("FOLLOWGROUND on: the one value it takes (off: not yet: fly legs "
                                                "come later)");
            w->ground=w->line;return 0;
        }
    }
    {
        const char *t;int len=word_text(p,"FIND",&t);
        if(len>=0){
            if(!w->points)WREFUSE("a FIND before the first point (it comes after the last point)");
            if(w->uses){
                snprintf(why,size,"line %d: a USE after the last point (it is used on the way to the point after it)",
                         w->use_line);return -1;
            }
            if(find_words(w,t,len,why,size)<1)return -1;   /* 0 or -1: refused, WHY said */
            w->find_line=w->line;w->stage=3;return 0;
        }
    }
    {   /* ROUTE-SWITCH-PRESS-77 */
        const char *t;int len=word_text(p,"USE",&t);
        if(len>=0){
            if(w->uses>=AW_WAYPOINT_USES)WREFUSE("more than 4 USE lines before one point");
            if(use_words(w,t,len,why,size)<0)return -1;
            w->uses++;w->uses_all++;w->use_line=w->line;
            return 3;
        }
    }
    {
        const char *t;int len=word_text(p,"NOTE",&t);
        if(len<0)goto point;
        if(!w->points)WREFUSE("a NOTE before the first point (a note belongs to the point before it)");
        if(w->uses)WREFUSE("a NOTE after a USE (a note belongs to the point before it: put it before the USE)");
        if(!len)WREFUSE("a NOTE without its text");
        if(len>AW_WAYPOINT_NOTE)WREFUSE("a NOTE longer than 120 characters");
        if(!printable(t,len))WREFUSE("a NOTE of printable ASCII only (the console font's characters)");
        if(w->notes>=AW_WAYPOINT_NOTES)WREFUSE("more than 4 NOTE lines for one point");
        w->notes++;w->notes_all++;
        if(note){memcpy(note,t,(size_t)len);note[len]=0;}
        return 2;
    }
point:
    if(w->points>=AW_WAYPOINT_POINTS)WREFUSE("more points than a waypoint file holds (4096)");
    for(k=0;k<3;k++){
        if(!signed_whole(&p,&at[k]))WREFUSE("a point is X Y Z, three signed whole numbers of up to 7 digits");
        if(k<2 && *p!=' ' && *p!='\t')WREFUSE("a point is X Y Z, three signed whole numbers of up to 7 digits");
        while(*p==' ' || *p=='\t')p++;
    }
    if(*p)WREFUSE("a point is X Y Z, three signed whole numbers of up to 7 digits");
    w->points++;w->notes=0;w->uses=0;
    return 1;
}
unsigned long AW_WaypointHash(unsigned long h,const char *bytes,int n)
{
    int k;
    for(k=0;k<n;k++){h^=(unsigned char)bytes[k];h=(h*16777619UL)&0xffffffffUL;}
    return h;
}
int AW_WaypointIndexId(const char *word,unsigned long *n)
{
    unsigned long v=0;int k;
    if(!word || word[0]!='r')return 0;
    for(k=1;word[k]>='0' && word[k]<='9';k++){if(k>6)return 0;v=v*10+(unsigned long)(word[k]-'0');}
    if(k<4 || word[k])return 0;
    if(n)*n=v;
    return 1;
}
int AW_WaypointIndexFields(char *line,char **field)
{
    int n=0,k;char *p;
    for(k=0;k<AW_WAYPOINT_INDEX_FIELDS;k++)field[k]=(char *)"";
    if(!line)return 0;
    p=strchr(line,'\n');if(p)*p=0;
    k=(int)strlen(line);if(k && line[k-1]=='\r')line[k-1]=0;
    if(!line[0] || line[0]=='#')return 0;
    for(p=line;p;){
        if(n==AW_WAYPOINT_INDEX_FIELDS)return n+1;   /* a TAB past the last field: more fields than the format has */
        field[n++]=p;
        p=strchr(p,'\t');
        if(p)*p++=0;
    }
    return n;
}
/* WAYPOINT-LIST-CONSOLE-OVERFLOW-77, the list a page at a time (aw_route_rules.h THE LIST) */
int AW_WaypointListArgs(int n,char **words,char *filter,int *page,char *why,int size)
{
    int i,k,v,used=0,len;const char *w;
    if(size>0)why[0]=0;
    filter[0]=0;*page=1;
    if(n>0 && words[n-1] && words[n-1][0]){   /* a whole number last: the page */
        w=words[n-1];
        for(k=0,v=0;w[k]>='0' && w[k]<='9';k++)if(k<5)v=v*10+(w[k]-'0');
        if(!w[k]){
            if(k>5){snprintf(why,size,"page %.16s: a page is a number of 1 to 5 digits",w);return 0;}
            if(v<1){snprintf(why,size,"page %s: the first page is 1",w);return 0;}
            *page=v;n--;
        }
    }
    for(i=0;i<n;i++){   /* the words before it, one space between them: the filter */
        if(!words[i] || !words[i][0])continue;
        len=(int)strlen(words[i]);
        if(used+(used?1:0)+len>AW_WAYPOINT_LIST_FILTER){
            snprintf(why,size,"the words to look for are longer than %d characters",AW_WAYPOINT_LIST_FILTER);
            filter[0]=0;return 0;
        }
        if(used)filter[used++]=' ';
        memcpy(filter+used,words[i],(size_t)len);used+=len;filter[used]=0;
    }
    return 1;
}
/* 1 when TEXT holds WORD, case not counted (lower above) */
static int wp_holds(const char *text,const char *word)
{
    int i,k;
    if(!text)return 0;
    for(i=0;text[i];i++){
        for(k=0;word[k] && text[i+k] && lower((unsigned char)text[i+k])==lower((unsigned char)word[k]);k++);
        if(!word[k])return 1;
    }
    return 0;
}
/* the list's filter: its title, from, to, file's name, or the places it passes (the description after "through ") */
static int wp_list_match(char **field,const char *filter)
{
    const char *through;
    if(!filter || !filter[0])return 1;
    if(wp_holds(field[AW_WPI_TITLE],filter) || wp_holds(field[AW_WPI_FROM],filter) ||
       wp_holds(field[AW_WPI_TO],filter) || wp_holds(field[AW_WPI_FILE],filter))return 1;
    through=strstr(field[AW_WPI_DESCRIPTION],"through ");
    return through && wp_holds(through+8,filter);
}
int AW_WaypointListRoute(char **field,int cut,const char *filter,int page,int *matched,char *out,int size)
{
    if(size>0)out[0]=0;
    if(!wp_list_match(field,filter))return 0;
    ++*matched;
    if(*matched<=(page-1)*AW_WAYPOINT_LIST_PAGE || *matched>page*AW_WAYPOINT_LIST_PAGE || size<1)return 0;
    /* each field cut at the length the index allows it (THE ROUTE INDEX), so the line is bounded whatever the file
     * holds: 302 characters with its "goto: waypoint list: " */
    snprintf(out,size,"%.7s %.30s \"%.80s%s\"%s%.64s%s%.64s%s%.7s",field[AW_WPI_ID],field[AW_WPI_FILE],
             field[AW_WPI_TITLE],cut || strlen(field[AW_WPI_TITLE])>80?"...":"",field[AW_WPI_FROM][0]?", from ":"",
             field[AW_WPI_FROM],field[AW_WPI_TO][0]?" to ":"",field[AW_WPI_TO],
             field[AW_WPI_REPLACES][0]?", replaces ":"",field[AW_WPI_REPLACES]);
    return 1;
}
void AW_WaypointListEnd(int routes,int matched,int page,const char *filter,char *out,int size)
{
    char held[AW_WAYPOINT_LIST_FILTER+48],again[AW_WAYPOINT_LIST_FILTER+4];
    int pages=(matched+AW_WAYPOINT_LIST_PAGE-1)/AW_WAYPOINT_LIST_PAGE,first,last,n,spaced;
    if(size<1)return;
    if(!filter)filter="";
    spaced=strchr(filter,' ')!=NULL;
    /* the filter as the command takes it again: quoted when it holds a space (one word, its last never a page) */
    snprintf(again,sizeof(again),"%s%s%s%s",filter[0]?" ":"",spaced?"\"":"",filter,spaced?"\"":"");
    held[0]=0;
    if(filter[0])snprintf(held,sizeof(held)," holding \"%s\" (of %d in the index)",filter,routes);
    if(!routes){snprintf(out,size,"the index holds no route");return;}
    if(!matched){
        snprintf(out,size,"no route holds \"%s\" in its title, its ends, its file's name or the places it passes (of %d "
                 "in the index); dbg goto waypoint list: every route, %d a page",filter,routes,AW_WAYPOINT_LIST_PAGE);
        return;
    }
    if(page>pages){
        snprintf(out,size,"page %d is past the last: %d route%s%s, %d page%s of %d; the last: dbg goto waypoint list%s %d",
                 page,matched,matched==1?"":"s",held,pages,pages==1?"":"s",AW_WAYPOINT_LIST_PAGE,again,pages);
        return;
    }
    first=(page-1)*AW_WAYPOINT_LIST_PAGE+1;last=page*AW_WAYPOINT_LIST_PAGE;
    if(last>matched)last=matched;
    if(first==last)n=snprintf(out,size,"route %d of %d%s, page %d of %d (%d a page)",first,matched,held,page,pages,
                              AW_WAYPOINT_LIST_PAGE);
    else n=snprintf(out,size,"routes %d to %d of %d%s, page %d of %d (%d a page)",first,last,matched,held,page,pages,
                    AW_WAYPOINT_LIST_PAGE);
    if(n<0 || n>=size)return;
    if(page<pages)n+=snprintf(out+n,size-n,"; the next: dbg goto waypoint list%s %d",again,page+1);
    else n+=snprintf(out+n,size-n,"; the last page");
    if(n<size && !filter[0])snprintf(out+n,size-n,"; only the routes that hold a word: dbg goto waypoint list WORD [N]");
}
int AW_WaypointReadEnd(const aw_waypoint_read_t *w,char *why,int size)
{
    if(size>0)why[0]=0;
    if(w->stage<1){snprintf(why,size,"empty (no " AW_WAYPOINT_SCHEMA " line)");return 0;}
    if(w->stage<2){snprintf(why,size,"no place line (EXTERIOR or INTERIOR \"MAP\")");return 0;}
    if(!w->points){snprintf(why,size,"no point");return 0;}
    if(w->uses){
        snprintf(why,size,"line %d: a USE after the last point (it is used on the way to the point after it)",
                 w->use_line);return 0;
    }
    return 1;
}
