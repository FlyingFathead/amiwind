/* SPDX-License-Identifier: GPL-2.0-or-later
 * The macro recorder's rules (GAME-RECORDER-61): aw_macro_rules.h. Plain C, no engine state; the native fixture
 * tests/aga_macro_test.c runs it on the host. No float formatting (ENGINE-FPU-UNIMPL-31): numbers are written with
 * integers. */
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
#include "aw_macro_rules.h"

const char *(*aw_macro_stat_name)(int kind,int index);

/* ---- the frame stream's records ---- */
unsigned long AW_MacroRecordRead(const unsigned char *p,unsigned long left,aw_macro_record_t *r)
{
    unsigned long need=3;int i;
    if(left<3)return 0;
    r->flags=p[0];r->keys=0;r->mice=0;r->line=0;r->text[0]=0;
    if(r->flags&AW_MACRO_F_STEP){   /* a step: no frame, no length: its text only */
        r->step=1;r->dt=0;
        r->line=p[1]|p[2]<<8;
        if(r->line<1 || r->line>AW_MACRO_STEP_TEXT || left<3+(unsigned long)r->line)return 0;
        memcpy(r->text,p+3,r->line);r->text[r->line]=0;
        if(memchr(r->text,0,r->line))return 0;
        return 3+r->line;
    }
    r->step=0;r->dt=p[1]|p[2]<<8;p+=3;
    if(r->flags&AW_MACRO_F_MOVE){
        if(left<need+12)return 0;
        for(i=0;i<3;i++)r->move[i]=(short)(p[2*i]|p[2*i+1]<<8);
        for(i=0;i<3;i++)r->angle[i]=(short)(p[6+2*i]|p[6+2*i+1]<<8);
        p+=12;need+=12;
    }
    if(r->flags&AW_MACRO_F_KEYS){
        if(left<need+1 || p[0]>AW_MACRO_EVENTS || left<need+1+2*(unsigned long)p[0])return 0;
        r->keys=p[0];
        for(i=0;i<r->keys;i++){r->key[i][0]=p[1+2*i];r->key[i][1]=p[2+2*i];}
        p+=1+2*r->keys;need+=1+2*(unsigned long)r->keys;
    }
    if(r->flags&AW_MACRO_F_MOUSE){   /* the mouse's moves, each after the key events it came after, in their order */
        if(left<need+1 || p[0]<1 || p[0]>AW_MACRO_MICE || left<need+1+5*(unsigned long)p[0])return 0;
        r->mice=p[0];
        for(i=0;i<r->mice;i++){
            r->mouse[i][0]=p[1+5*i];
            r->mouse[i][1]=(short)(p[2+5*i]|p[3+5*i]<<8);
            r->mouse[i][2]=(short)(p[4+5*i]|p[5+5*i]<<8);
            if(r->mouse[i][0]>r->keys || (i && r->mouse[i][0]<r->mouse[i-1][0]))return 0;
        }
        p+=1+5*r->mice;need+=1+5*(unsigned long)r->mice;
    }
    if(r->flags&AW_MACRO_F_LINE){
        if(left<need+2)return 0;
        r->line=p[0]|p[1]<<8;
        if(r->line>AW_MACRO_LINE || left<need+2+(unsigned long)r->line)return 0;
        memcpy(r->text,p+2,r->line);r->text[r->line]=0;need+=2+r->line;
    }
    return need;
}

int AW_MacroStepPut(unsigned char *out,int size,const char *text)
{
    int n=text?(int)strlen(text):0;
    while(n>0 && (text[n-1]=='\n' || text[n-1]=='\r'))n--;
    if(n<1 || n>AW_MACRO_STEP_TEXT || size<3+n)return 0;
    out[0]=AW_MACRO_F_STEP;out[1]=(unsigned char)(n&255);out[2]=(unsigned char)(n>>8);
    memcpy(out+3,text,n);
    return 3+n;
}

int AW_MacroFrameBytes(const aw_macro_record_t *r)
{
    return 3+((r->flags&AW_MACRO_F_MOVE)?12:0)+((r->flags&AW_MACRO_F_KEYS)?1+2*r->keys:0)+
           ((r->flags&AW_MACRO_F_MOUSE)?1+5*r->mice:0)+((r->flags&AW_MACRO_F_LINE)?2+r->line:0);
}
int AW_MacroFramePut(unsigned char *out,int size,const aw_macro_record_t *r)
{
    int n=AW_MacroFrameBytes(r),i,k=0;
    if(size<n || r->keys>AW_MACRO_EVENTS || r->line>AW_MACRO_LINE || (r->flags&AW_MACRO_F_STEP))return 0;
    if((r->flags&AW_MACRO_F_MOUSE) && (r->mice<1 || r->mice>AW_MACRO_MICE))return 0;
    for(i=0;(r->flags&AW_MACRO_F_MOUSE) && i<r->mice;i++)   /* each after the key events before it, in their order */
        if(r->mouse[i][0]<0 || r->mouse[i][0]>r->keys || (i && r->mouse[i][0]<r->mouse[i-1][0]))return 0;
    out[k++]=(unsigned char)r->flags;out[k++]=(unsigned char)(r->dt&255);out[k++]=(unsigned char)((r->dt>>8)&255);
    if(r->flags&AW_MACRO_F_MOVE){
        for(i=0;i<3;i++){out[k++]=(unsigned char)(r->move[i]&255);out[k++]=(unsigned char)((r->move[i]>>8)&255);}
        for(i=0;i<3;i++){out[k++]=(unsigned char)(r->angle[i]&255);out[k++]=(unsigned char)((r->angle[i]>>8)&255);}
    }
    if(r->flags&AW_MACRO_F_KEYS){
        out[k++]=(unsigned char)r->keys;
        for(i=0;i<r->keys;i++){out[k++]=r->key[i][0];out[k++]=r->key[i][1];}
    }
    if(r->flags&AW_MACRO_F_MOUSE){
        out[k++]=(unsigned char)r->mice;
        for(i=0;i<r->mice;i++){
            out[k++]=(unsigned char)r->mouse[i][0];
            out[k++]=(unsigned char)(r->mouse[i][1]&255);out[k++]=(unsigned char)((r->mouse[i][1]>>8)&255);
            out[k++]=(unsigned char)(r->mouse[i][2]&255);out[k++]=(unsigned char)((r->mouse[i][2]>>8)&255);
        }
    }
    if(r->flags&AW_MACRO_F_LINE){
        out[k++]=(unsigned char)(r->line&255);out[k++]=(unsigned char)(r->line>>8);
        memcpy(out+k,r->text,r->line);k+=r->line;
    }
    return k;
}

/* ---- the file's blocks (little-endian, IEEE floats) ---- */
static void le32(unsigned char *p,uint32_t v){p[0]=v&255;p[1]=(v>>8)&255;p[2]=(v>>16)&255;p[3]=(v>>24)&255;}
static uint32_t get32(const unsigned char *p){return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;}
static void le16(unsigned char *p,int v){p[0]=(unsigned char)(v&255);p[1]=(unsigned char)((v>>8)&255);}
static short get16(const unsigned char *p){return (short)(p[0]|p[1]<<8);}
static void putf(unsigned char *p,float f){uint32_t v;memcpy(&v,&f,4);le32(p,v);}
static float getf(const unsigned char *p){uint32_t v=get32(p);float f;memcpy(&f,&v,4);return f;}
static void put_text(unsigned char *p,const char *s,int n){int i;memset(p,0,n);for(i=0;s && i<n-1 && s[i];i++)p[i]=(unsigned char)s[i];}
static int get_text(char *out,const unsigned char *p,int n)
{
    if(!memchr(p,0,n))return 0;
    memcpy(out,p,n);return 1;
}

void AW_MacroHeadPut(unsigned char *out,int macro,const char *version,uint32_t seed,uint32_t profile,
                     uint32_t sequence,uint32_t frames,uint32_t checks,uint32_t save,uint32_t stream)
{
    memset(out,0,AW_MACRO_HEAD_BYTES);memcpy(out,macro?"AWR2":"AWR1",4);
    put_text(out+4,version,32);
    le32(out+36,seed);le32(out+40,profile);le32(out+44,sequence);le32(out+48,frames);
    le32(out+52,checks);le32(out+56,save);le32(out+60,stream);
}

void AW_MacroPlacePut(unsigned char *out,const aw_macro_place_t *p)
{
    int i;
    memset(out,0,AW_MACRO_PLACE_BYTES);
    put_text(out,p->map,16);
    for(i=0;i<3;i++){putf(out+16+4*i,p->local[i]);putf(out+36+4*i,p->ground[i]);putf(out+48+4*i,p->global[i]);}
    putf(out+28,p->yaw);putf(out+32,p->pitch);
    out[60]=(unsigned char)p->kind;out[61]=(unsigned char)p->game;
    out[62]=(unsigned char)(p->has_ground!=0);out[63]=(unsigned char)(p->has_global!=0);
    le16(out+64,p->facing);le16(out+66,p->tilt);
    put_text(out+68,p->cell,96);put_text(out+164,p->region,64);
}

int AW_MacroPlaceGet(const unsigned char *in,aw_macro_place_t *p)
{
    int i;
    memset(p,0,sizeof(*p));
    if(!get_text(p->map,in,16) || !get_text(p->cell,in+68,96) || !get_text(p->region,in+164,64))return 0;
    for(i=0;i<3;i++){p->local[i]=getf(in+16+4*i);p->ground[i]=getf(in+36+4*i);p->global[i]=getf(in+48+4*i);}
    p->yaw=getf(in+28);p->pitch=getf(in+32);
    p->kind=in[60];p->game=in[61];p->has_ground=in[62];p->has_global=in[63];
    p->facing=get16(in+64);p->tilt=get16(in+66);
    return p->kind<=2 && p->game<=3;
}

void AW_MacroCheckPut(unsigned char *out,const aw_macro_status_t *s,int macro)
{
    int i;
    memset(out,0,macro?AW_MACRO_CHECK2_BYTES:AW_MACRO_CHECK1_BYTES);
    le32(out,(uint32_t)s->frame);
    for(i=0;i<3;i++)putf(out+4+4*i,s->origin[i]);
    putf(out+16,s->health);le32(out+20,(uint32_t)s->changes);put_text(out+24,s->cell,AW_MACRO_CELL);
    if(!macro)return;
    putf(out+48,s->magicka);putf(out+52,s->fatigue);le32(out+56,(uint32_t)s->bounty);le32(out+60,(uint32_t)s->items);
    for(i=0;i<8;i++)le16(out+64+2*i,s->attributes[i]);
    for(i=0;i<27;i++)le16(out+80+2*i,s->skills[i]);
    out[134]=(unsigned char)(s->phase!=0);
}

void AW_MacroCheckGet(const unsigned char *in,aw_macro_status_t *s,int macro)
{
    int i;
    memset(s,0,sizeof(*s));
    s->frame=get32(in);
    for(i=0;i<3;i++)s->origin[i]=getf(in+4+4*i);
    s->health=getf(in+16);s->changes=get32(in+20);
    memcpy(s->cell,in+24,AW_MACRO_CELL);s->cell[AW_MACRO_CELL-1]=0;
    if(!macro)return;
    s->magicka=getf(in+48);s->fatigue=getf(in+52);s->bounty=(long)(int32_t)get32(in+56);s->items=(long)(int32_t)get32(in+60);
    for(i=0;i<8;i++)s->attributes[i]=get16(in+64+2*i);
    for(i=0;i<27;i++)s->skills[i]=get16(in+80+2*i);
    s->phase=in[134];
}

/* ---- a macro's recording as text (base64) ---- */
static const char b64[]="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
int AW_MacroTextHead(char *out,int size,unsigned long bytes){return snprintf(out,size,"AWR2 %lu\n",bytes);}
int AW_MacroTextLine(char *out,const unsigned char *in,int n)
{
    int i,k=0;uint32_t v;
    for(i=0;i<n;i+=3){
        v=(uint32_t)in[i]<<16|(i+1<n?(uint32_t)in[i+1]<<8:0)|(i+2<n?in[i+2]:0);
        out[k++]=b64[v>>18&63];out[k++]=b64[v>>12&63];
        out[k++]=i+1<n?b64[v>>6&63]:'=';out[k++]=i+2<n?b64[v&63]:'=';
    }
    out[k++]='\n';out[k]=0;
    return k;
}
static int b64_value(int c)
{
    return c>='A' && c<='Z'?c-'A':c>='a' && c<='z'?c-'a'+26:c>='0' && c<='9'?c-'0'+52:c=='+'?62:c=='/'?63:-1;
}
long AW_MacroTextRead(unsigned char *text,unsigned long size)
{
    unsigned long i=5,want=0,out=0;int c,v,n=0,pad=0,line=0;uint32_t acc=0;
    if(size<6 || memcmp(text,"AWR2 ",5))return -1;
    for(;i<size && text[i]>='0' && text[i]<='9';i++){
        if(want>100000000UL)return -2;
        want=want*10+(unsigned long)(text[i]-'0');
    }
    if(i==5 || i>=size || text[i]!='\n')return -2;
    for(i++;i<size;i++){   /* each 4 characters 3 bytes, written behind the reading: in place */
        c=text[i];
        if(c=='\n'){if(n)return -2;line=0;continue;}   /* a line holds whole groups of 4 */
        if(c=='\r')continue;
        if(++line>76)return -2;
        if(c=='='){if(n<2)return -2;pad++;v=0;}
        else{if(pad || (v=b64_value(c))<0)return -2;}
        acc=acc<<6|(uint32_t)v;
        if(++n==4){
            if(out+3-pad>want)return -2;
            text[out++]=(unsigned char)(acc>>16);
            if(pad<2)text[out++]=(unsigned char)(acc>>8);
            if(pad<1)text[out++]=(unsigned char)acc;
            n=0;acc=0;
            if(pad)pad=3;   /* nothing but line ends after the padding */
        }
    }
    return n || out!=want?-2:(long)out;
}

/* ---- numbers as text, with integers ---- */
static double absd(double v){return v<0?-v:v;}
/* V with DECIMALS (0..2) decimals: "87.50", "-3.2", "12" */
static const char *number_text(char *out,int size,double v,int decimals)
{
    long scale=decimals==2?100:decimals==1?10:1,n=(long)(absd(v)*scale+0.5);
    if(!decimals)snprintf(out,size,"%s%ld",v<0 && n?"-":"",n);
    /* fixed widths: the Amiga C library prints a star field width literally (REMOTE-STATE-WIDTH-31) */
    else if(decimals==2)snprintf(out,size,"%s%ld.%02ld",v<0 && n?"-":"",n/scale,n%scale);
    else snprintf(out,size,"%s%ld.%ld",v<0 && n?"-":"",n/scale,n%scale);
    return out;
}
const char *AW_MacroClock(char *out,int size,double seconds)
{
    long n=seconds>0?(long)seconds:0;
    snprintf(out,size,"%ld:%02ld",n/60,n%60);
    return out;
}

/* ---- the compare ---- */
static const char *stat_name(char *out,int size,int kind,int index)
{
    const char *n=aw_macro_stat_name?aw_macro_stat_name(kind,index):NULL;
    if(n && *n)snprintf(out,size,"%s",n);
    else snprintf(out,size,"%s %d",kind?"skill":"attribute",index);
    return out;
}
static int differs(aw_macro_diff_t *d,int field,int index,const char *what,double now,double rec,double tolerance,
                   int decimals,int here)
{
    char a[32],b[32],t[32];
    d->field=field;d->index=index;
    snprintf(d->text,sizeof(d->text),"%s %s%s, recorded %s%s (tolerance %s)",what,here?"changed by ":"",
             number_text(a,sizeof(a),now,decimals),here?"changed by ":"",number_text(b,sizeof(b),rec,decimals),
             number_text(t,sizeof(t),tolerance,decimals));
    return 0;
}

int AW_MacroCompare(const aw_macro_status_t *now,const aw_macro_status_t *rec,const aw_macro_status_t *now_start,
                    const aw_macro_status_t *rec_start,int here,aw_macro_diff_t *d)
{
    static const char *const bar[3]={"health","magicka","fatigue"};
    double dn[3],dr[3],dist=0,v,w,tol;int i;char name[48],a[32],b[32];
    float nb[3],rb[3],nsb[3],rsb[3];
    memset(d,0,sizeof(*d));
    here=here && now_start && rec_start;
    for(i=0;i<3;i++){
        dn[i]=now->origin[i]-(here?now_start->origin[i]:0);
        dr[i]=rec->origin[i]-(here?rec_start->origin[i]:0);
        dist+=(dn[i]-dr[i])*(dn[i]-dr[i]);
    }
    tol=here?AW_MACRO_POSITION_HERE:AW_MACRO_POSITION_SAVE;
    if(dist>tol*tol){
        /* the distance without a square root: the integer part found by steps, then one decimal */
        double r=0,step;
        for(step=65536;step>=0.05;step/=2)if((r+step)*(r+step)<=dist)r+=step;
        d->field=AW_MACRO_FIELD_POSITION;
        snprintf(d->text,sizeof(d->text),"position %s %s units from the recorded (tolerance %s)",
                 here?"moved":"is",number_text(a,sizeof(a),r,1),number_text(b,sizeof(b),tol,1));
        return 0;
    }
    if(strncmp(now->cell,rec->cell,AW_MACRO_CELL)){
        d->field=AW_MACRO_FIELD_CELL;
        snprintf(d->text,sizeof(d->text),"place %s, recorded %s",now->cell[0]?now->cell:"-",rec->cell[0]?rec->cell:"-");
        return 0;
    }
    nb[0]=now->health;nb[1]=now->magicka;nb[2]=now->fatigue;rb[0]=rec->health;rb[1]=rec->magicka;rb[2]=rec->fatigue;
    if(here){nsb[0]=now_start->health;nsb[1]=now_start->magicka;nsb[2]=now_start->fatigue;
             rsb[0]=rec_start->health;rsb[1]=rec_start->magicka;rsb[2]=rec_start->fatigue;}
    tol=here?AW_MACRO_BAR_HERE:AW_MACRO_BAR_SAVE;
    for(i=0;i<3;i++){
        v=nb[i]-(here?nsb[i]:0);w=rb[i]-(here?rsb[i]:0);
        /* a plain playback's rule for the bars: equal within 0.01 (aw_recorder.c compare) */
        if(here?absd(v-w)>tol:absd(v-w)>=tol)
            return differs(d,AW_MACRO_FIELD_HEALTH+i,0,bar[i],v,w,tol,2,here);
    }
    for(i=0;i<8+27;i++){
        int kind=i>=8,k=kind?i-8:i;
        long n=kind?now->skills[k]:now->attributes[k],r=kind?rec->skills[k]:rec->attributes[k];
        if(here){
            long s=kind?now_start->skills[k]:now_start->attributes[k];
            if(n<s){
                d->field=kind?AW_MACRO_FIELD_SKILL:AW_MACRO_FIELD_ATTRIBUTE;d->index=k;
                snprintf(d->text,sizeof(d->text),"%s %ld, %ld at the pass's start (a gain is kept; a loss is a "
                         "difference)",stat_name(name,sizeof(name),kind,k),n,s);
                return 0;
            }
        }
        else if(n!=r){
            d->field=kind?AW_MACRO_FIELD_SKILL:AW_MACRO_FIELD_ATTRIBUTE;d->index=k;
            snprintf(d->text,sizeof(d->text),"%s %ld, recorded %ld",stat_name(name,sizeof(name),kind,k),n,r);
            return 0;
        }
    }
    v=(double)(now->items-(here?now_start->items:0));w=(double)(rec->items-(here?rec_start->items:0));
    if(v!=w){
        d->field=AW_MACRO_FIELD_ITEMS;
        snprintf(d->text,sizeof(d->text),"carried items %s%ld, recorded %s%ld",here?"changed by ":"",(long)v,
                 here?"changed by ":"",(long)w);
        return 0;
    }
    v=(double)(now->bounty-(here?now_start->bounty:0));w=(double)(rec->bounty-(here?rec_start->bounty:0));
    if(v!=w){
        d->field=AW_MACRO_FIELD_BOUNTY;
        snprintf(d->text,sizeof(d->text),"bounty %s%ld, recorded %s%ld",here?"changed by ":"",(long)v,
                 here?"changed by ":"",(long)w);
        return 0;
    }
    if(!here && now->changes!=rec->changes){
        d->field=AW_MACRO_FIELD_CHANGES;
        snprintf(d->text,sizeof(d->text),"the world change list differs (%08lx, recorded %08lx)",
                 now->changes&0xFFFFFFFFUL,rec->changes&0xFFFFFFFFUL);
        return 0;
    }
    return 1;
}

/* ---- the lines ---- */
static const char *pass_text(char *out,int size,int pass,int passes)
{
    if(passes>0)snprintf(out,size,"pass %d/%d ",pass,passes);
    else out[0]=0;
    return out;
}
void AW_MacroResultMatch(char *out,int size,const char *name,int pass,int passes,int matched,int checks,
                         unsigned long frames)
{
    char p[32];
    snprintf(out,size,"RECORDER RESULT %smatch %d/%d checkpoints, %lu frames, macro %s",pass_text(p,sizeof(p),pass,passes),
             matched,checks,frames,name);
}
void AW_MacroResultDiff(char *out,int size,const char *name,int pass,int passes,int check,int checks,double seconds,
                        unsigned long frame,const char *cell,const aw_macro_diff_t *d)
{
    char p[32],c[16];
    snprintf(out,size,"RECORDER RESULT %sdiffers at checkpoint %d/%d (%s, frame %lu, in %s): %s; macro %s",
             pass_text(p,sizeof(p),pass,passes),check,checks,AW_MacroClock(c,sizeof(c),seconds),frame,
             cell && *cell?cell:"-",d->text,name);
}
void AW_MacroResultRepeat(char *out,int size,const char *name,int how,int pass,int passes,int matched,
                          const char *detail)
{
    const char *x=detail && *detail?detail:"-";
    switch(how){
    case AW_MACRO_REPEAT_DONE:
        snprintf(out,size,"RECORDER RESULT repeat %s: %d of %d passes match",name,matched,passes);break;
    case AW_MACRO_REPEAT_TARGET:
        snprintf(out,size,"RECORDER RESULT repeat %s: target reached after pass %d (%d of %d passes match): %s",name,pass,
                 matched,pass,x);break;
    case AW_MACRO_REPEAT_NO_TARGET:
        snprintf(out,size,"RECORDER RESULT repeat %s: no target after %d passes (%d match): %s",name,pass,matched,x);break;
    case AW_MACRO_REPEAT_DIFFERS:
        snprintf(out,size,"RECORDER RESULT repeat %s: stopped at pass %d of %d: %s",name,pass,passes,x);break;
    case AW_MACRO_REPEAT_STOPPED:
        snprintf(out,size,"RECORDER RESULT repeat %s: stopped by %s at pass %d of %d (%d passes matched)",name,x,pass,
                 passes,matched);break;
    case AW_MACRO_REPEAT_ENDED:
        snprintf(out,size,"RECORDER RESULT repeat %s: the macro ended without its end step at pass %d of %d: %s",name,
                 pass,passes,x);break;
    default:
        snprintf(out,size,"RECORDER RESULT repeat %s: the target cannot be read at pass %d: %s",name,pass,x);break;
    }
}

int AW_MacroHereStart(const char *map_now,const float *now,const char *map_start,const float *start,float reach,
                      float *distance)
{
    double d=0,r=0,step;int i;
    if(!map_now || !map_start || strcmp(map_now,map_start)){if(distance)*distance=-1;return 0;}
    for(i=0;i<3;i++)d+=((double)now[i]-start[i])*((double)now[i]-start[i]);
    for(step=65536;step>=0.05;step/=2)if((r+step)*(r+step)<=d)r+=step;
    if(distance)*distance=(float)r;
    return d<=(double)reach*reach;
}

int AW_MacroName(const char *name,char *out,int size)
{
    const char *p;int n,first=1,len=0,ok;
    if(!name || !*name || size<1)return 0;
    n=snprintf(out,size,"%s%s",strchr(name,'/')?"":"routes/",name);
    if(n<1 || n>=size || n>AW_MACRO_NAME-1){out[0]=0;return 0;}
    /* the first folder: lower-case letters; then the folders and the name: A-Z a-z 0-9 _ -, none of them empty */
    for(p=out;;p++){
        if(*p=='/' || !*p){
            if(!len)return 0;
            if(!*p)break;
            first=0;len=0;continue;
        }
        ok=(*p>='a' && *p<='z') || (!first && ((*p>='A' && *p<='Z') || (*p>='0' && *p<='9') || *p=='_' || *p=='-'));
        if(!ok)return 0;
        len++;
    }
    return !first;
}

/* ---- the macro file ---- */
typedef struct {char *out;int size,len,full;} writer_t;
static void put(writer_t *w,const char *fmt,...)
{
    va_list a;int n;
    if(w->full)return;
    va_start(a,fmt);n=vsnprintf(w->out+w->len,w->size-w->len,fmt,a);va_end(a);
    if(n<0 || n>=w->size-w->len){w->full=1;w->out[w->len]=0;return;}
    w->len+=n;
}
/* the step language's own first words (aw_exec_rules.c, aw_script.c): a console line beginning with one is no command */
static int step_word(const char *t)
{
    static const char *const words[]={"sleep","waitfor","assert","if","else","end","endif","until","retry","call","on",
                                      "cmd",NULL};
    int i,n;
    for(n=0;t[n] && t[n]!=' ';n++);
    for(i=0;words[i];i++)if((int)strlen(words[i])==n && !strncmp(t,words[i],n))return 1;
    return 0;
}
/* T begins with the word W, letters in either case (the console's own reading of a command's name) */
static int word_is(const char *t,const char *w)
{
    for(;*w;t++,w++){
        int a=*t>='A' && *t<='Z'?*t+32:*t;
        if(a!=*w)return 0;
    }
    return !*t || *t==' ';
}
/* why the step text T cannot be a step ("" when it can) */
static const char *refusal(const char *t)
{
    int i;
    if(!*t)return "empty";
    if(t[0]=='#' || (t[0]=='/' && t[1]=='/'))return "a script's comment mark";
    for(i=0;t[i];i++){
        unsigned char c=(unsigned char)t[i];
        if(c<32 || c==127)return "a control character";
        if(c=='|')return "'|', the step language's separator";
        if(c=='>' && t[i+1]=='>')return "'>>', the step language's separator";
    }
    if(step_word(t))return "its first word is one of the step language's own";
    /* a script or a batch started inside the macro's own script: the executor runs one at a time */
    if(word_is(t,"dbgscript") || (word_is(t,"dbg") && word_is(t+3+strspn(t+3," "),"script")))
        return "a script inside the macro's own script (one runs at a time)";
    if(word_is(t,"awbatch"))return "a batch inside the macro's own script (one runs at a time)";
    return "";
}
/* the console commands of one step record: the line split at ';' outside quotes (the console runs them so), each
 * piece trimmed; EACH(piece, ctx) for every piece; their count */
static int pieces(const char *text,void (*each)(void *ctx,const char *piece),void *ctx)
{
    char one[AW_MACRO_STEP_TEXT+1];int i=0,from=0,quotes=0,n=0,a,b;
    for(;;i++){
        if(text[i]=='"')quotes^=1;
        if(text[i] && (text[i]!=';' || quotes))continue;
        for(a=from;a<i && text[a]==' ';a++);
        for(b=i;b>a && (text[b-1]==' ' || text[b-1]=='\r' || text[b-1]=='\n');b--);
        if(b>a && b-a<=AW_MACRO_STEP_TEXT){memcpy(one,text+a,b-a);one[b-a]=0;each(ctx,one);n++;}
        if(!text[i])break;
        from=i+1;
    }
    return n;
}
typedef struct {writer_t *w;int kept,left;} steps_t;
static void count_piece(void *ctx,const char *piece)
{
    steps_t *s=(steps_t *)ctx;
    if(*refusal(piece))s->left++;else s->kept++;
}
static void write_piece(void *ctx,const char *piece)
{
    steps_t *s=(steps_t *)ctx;const char *why=refusal(piece);
    if(*why){put(s->w,"# left out (%s): %.150s\n",why,piece);s->left++;return;}
    put(s->w,"%s\n",piece);s->kept++;
}
static long ceil_long(double v){long n=(long)v;return (double)n<v?n+1:n;}
/* the stretch's step pair: frames A to B (S seconds) */
static void stretch(writer_t *w,const char *name,unsigned long a,unsigned long b,double s)
{
    long timeout=ceil_long(s*3.0)+60;
    if(timeout>3600)timeout=3600;
    put(w,"dbg recorder frames %s %lu %lu\nwaitfor line Recorder: %s frames %lu-%lu done timeout %ld\n",name,a,b,name,a,
        b,timeout);
}
int AW_MacroPlaceRow(char *out,int size,const aw_macro_place_t *p)
{
    static const char *const games[]={"","base","tribunal","bloodmoon"};
    char cell[100],region[68];int n,i,j;
    if(!p || !p->map[0])return 0;
    /* the texts in double quotes: a double quote of their own left out */
    for(i=j=0;p->cell[i] && j<(int)sizeof(cell)-1;i++)if(p->cell[i]!='"')cell[j++]=p->cell[i];
    cell[j]=0;
    for(i=j=0;p->region[i] && j<(int)sizeof(region)-1;i++)if(p->region[i]!='"')region[j++]=p->region[i];
    region[j]=0;
    n=snprintf(out,size,"map %s",p->map);
    if(p->kind==1 || p->kind==2)n+=snprintf(out+n,size>n?size-n:0," %s",p->kind==1?"exterior":"interior");
    if(p->game>=1 && p->game<=3)n+=snprintf(out+n,size>n?size-n:0," %s",games[p->game]);
    if(cell[0])n+=snprintf(out+n,size>n?size-n:0," cell \"%s\"",cell);
    if(region[0])n+=snprintf(out+n,size>n?size-n:0," region \"%s\"",region);
    /* the HUD's whole units (it prints them as long: toward zero) */
    n+=snprintf(out+n,size>n?size-n:0," local %ld %ld %ld",(long)p->local[0],(long)p->local[1],(long)p->local[2]);
    if(p->has_global)
        n+=snprintf(out+n,size>n?size-n:0," global %ld %ld %ld",(long)p->global[0],(long)p->global[1],(long)p->global[2]);
    n+=snprintf(out+n,size>n?size-n:0," facing %d tilt %d",p->facing,p->tilt);
    return n<size?n:0;
}

int AW_MacroWrite(const aw_macro_info_t *in,const unsigned char *stream,unsigned long bytes,char *out,int size,
                  int *left,char *why,int wsize)
{
    aw_macro_record_t r;   /* (1.1 KB on the stack while the macro is written, at the stop; never resident) */
    writer_t w;steps_t s;unsigned long at,n,frames=0,cut=0,played=0;double seconds=0,cut_seconds=0;
    char clock[16],what[AW_MACRO_WHAT],row[260],where[180];const aw_macro_place_t *p=in->place;
    long budget;int kept=0;
    if(left)*left=0;
    if(why && wsize>0)why[0]=0;
    if(size<1)return -2;
    out[0]=0;
    /* the counts first: the frames, the game time, the console commands kept and left out */
    memset(&s,0,sizeof(s));
    for(at=0;at<bytes;at+=n){
        if(!(n=AW_MacroRecordRead(stream+at,bytes-at,&r))){
            if(why)snprintf(why,wsize,"the recording's frames are damaged at byte %lu",at);
            return -1;
        }
        if(r.step)pieces(r.text,count_piece,&s);
        else{frames++;seconds+=r.dt/AW_MACRO_FRAME_UNIT;}
    }
    kept=s.kept;
    /* the place in words: an interior's cell, an exterior's region and cell */
    if(p && p->kind==2 && p->cell[0])snprintf(where,sizeof(where),"%s",p->cell);
    else if(p && p->kind==1 && p->cell[0])snprintf(where,sizeof(where),"%s%scell %s%s",p->region[0]?p->region:"",
                                                   p->region[0]?" (":"",p->cell,p->region[0]?")":"");
    else if(p && p->map[0])snprintf(where,sizeof(where),"map %s",p->map);
    else snprintf(where,sizeof(where),"the start place");
    if(in->what && *in->what)snprintf(what,sizeof(what),"%s",in->what);
    else snprintf(what,sizeof(what),"Recorded play from %.120s: %d console command%s, %s of game time",where,kept,
                  kept==1?"":"s",AW_MacroClock(clock,sizeof(clock),seconds));
    budget=ceil_long(seconds*1.5)+120;
    w.out=out;w.size=size;w.len=0;w.full=0;
    put(&w,"#%% macro 1\n#%% what: %s\n",what);
    if(in->feature && *in->feature)put(&w,"#%% feature: %s\n",in->feature);
    put(&w,"#%% register: none\n#%% kind: recorded\n#%% recording: %s\n#%% level: B\n#%% shortcuts: none\n"
        "#%% start: in-play\n",in->recording);
    /* the start place in one header line (within the executor's 255 characters): the region, then the cell left out
     * when the names are too long; never the map, the position or the view */
    if(p){
        aw_macro_place_t short_place;
        short_place=*p;
        n=AW_MacroPlaceRow(row,sizeof(row),&short_place);   /* 0: no map, or longer than ROW */
        if(!n || n+10>AW_MACRO_STEP_TEXT){short_place.region[0]=0;n=AW_MacroPlaceRow(row,sizeof(row),&short_place);}
        if(!n || n+10>AW_MACRO_STEP_TEXT){short_place.cell[0]=0;n=AW_MacroPlaceRow(row,sizeof(row),&short_place);}
    }else n=0;
    if(n && n+10<=AW_MACRO_STEP_TEXT)put(&w,"#%% place: %s\n",row);
    else put(&w,"#%% place: anywhere\n");
    put(&w,"#%% expect: in-play\n#%% budget: %ld\n#%% last-pass: unrecorded\n#%% end\n",budget);
    put(&w,"# Written by the gameplay recorder with AmiWind v%s%s%s%s:\n",in->version,in->note && *in->note?" (":"",
        in->note && *in->note?in->note:"",in->note && *in->note?")":"");
    put(&w,"# %lu frames, %s of game time, %d console command%s",frames,AW_MacroClock(clock,sizeof(clock),seconds),kept,
        kept==1?"":"s");
    if(s.left)put(&w,", %d left out",s.left);
    put(&w,". The stretches of play replay the frames of\n# %s beside it; each console command runs where it was typed "
        "(docs/GAME_RECORDER.md, macros).\n",in->recording);
    if(in->part>0){   /* a long recording's part (RECORDER-150-COMMAND-PARTS-77) */
        if(in->next && *in->next)put(&w,"# Part %d of the recording %s; it goes on in %s.\n",in->part,
                                     in->first?in->first:in->name,in->next);
        else put(&w,"# Part %d of the recording %s, its last.\n",in->part,in->first?in->first:in->name);
    }
    put(&w,"dbg recorder begin %s\nwaitfor line Recorder: %s begins timeout 300\n",in->name,in->name);
    s.w=&w;s.kept=s.left=0;
    for(at=0;at<bytes;at+=n){   /* each command: the stretch of frames played before it, then the command */
        n=AW_MacroRecordRead(stream+at,bytes-at,&r);
        if(!r.step){cut++;cut_seconds+=r.dt/AW_MACRO_FRAME_UNIT;continue;}
        if(cut){stretch(&w,in->name,played,played+cut,cut_seconds);played+=cut;cut=0;cut_seconds=0;}
        pieces(r.text,write_piece,&s);
    }
    if(cut)stretch(&w,in->name,played,played+cut,cut_seconds);
    put(&w,"dbg recorder end %s\nwaitfor line Recorder: %s end: match timeout 60\n",in->name,in->name);
    if(in->part>0 && in->next && *in->next)put(&w,"dbg recorder next %s %s\n",in->name,in->next);   /* the next part */
    if(left)*left=s.left;
    if(w.full){if(why)snprintf(why,wsize,"the macro is longer than %d bytes",size-1);return -2;}
    return w.len;
}

/* ---- the parts of a long recording (RECORDER-150-COMMAND-PARTS-77) ---- */
int AW_MacroPartName(const char *base,int part,char *out,int size)
{
    int n;
    if(!base || !*base || part<1 || part>AW_MACRO_PARTS_MAX || size<1)return 0;
    n=part==1?snprintf(out,size,"%s",base):snprintf(out,size,"%s-%03d",base,part);
    if(n<1 || n>=size || n>AW_MACRO_NAME-1){out[0]=0;return 0;}
    return 1;
}
typedef struct {long cost;} cost_t;
static void cost_piece(void *ctx,const char *piece)
{
    cost_t *c=(cost_t *)ctx;const char *why=refusal(piece);long n=(long)strlen(piece);
    if(*why)c->cost+=12+(long)strlen(why)+3+(n<150?n:150)+1;   /* "# left out (WHY): PIECE\n", the piece cut at 150 */
    else c->cost+=n+1;
}
long AW_MacroStepCost(const char *text,int name_len)
{
    cost_t c;
    /* the stretch before it (stretch(): two lines, frame numbers of at most 10 digits, a wait of at most 3600 s) */
    c.cost=2L*name_len+114;
    if(text)pieces(text,cost_piece,&c);
    return c.cost;
}
unsigned long AW_MacroTextSize(unsigned long bytes)
{
    unsigned long head=6,n=bytes,r=bytes%AW_MACRO_TEXT_BYTES;   /* "AWR2 " and '\n', then the digits */
    do{head++;n/=10;}while(n);
    return head+bytes/AW_MACRO_TEXT_BYTES*(AW_MACRO_TEXT_BYTES/3*4+1)+(r?(r+2)/3*4+1:0);
}
const char *AW_MacroPartFull(int commands,long cost,double seconds,unsigned long bytes)
{
    if(commands>=AW_MACRO_STEPS_MAX)return "its 150 console commands are kept";
    if(cost>AW_MACRO_SCRIPT_FULL)return "its script is near the 64 KiB a script file holds";
    if(AW_MacroTextSize(bytes)>AW_MACRO_AWR_TEXT_FULL)return "its recording nears the 1 MB of text the macro library takes";
    if(seconds>=AW_MACRO_SECONDS_MAX)return "its 40 minutes are up";
    return "";
}
int AW_MacroPartRoom(unsigned long save_bytes,int check_bytes,char *why,int size)
{
    unsigned long fixed=AW_MACRO_HEAD_BYTES+AW_MACRO_PLACE_BYTES+save_bytes+2UL*(unsigned long)check_bytes,
                  text=AW_MacroTextSize(fixed+AW_MACRO_PART_ROOM);
    if(!*AW_MacroPartFull(0,0,0,fixed+AW_MACRO_PART_ROOM))return 1;   /* (the bytes' own line: TEXT within the full) */
    if(why && size>0)
        snprintf(why,size,"the game's save is %lu bytes: a part from it holds %lu bytes of text before its frames (%lu "
                 "with the least frames a part keeps), and a part is full at %lu (the macro library takes 1 MB of text "
                 "for a recording)",save_bytes,AW_MacroTextSize(fixed),text,AW_MACRO_AWR_TEXT_FULL);
    return 0;
}

/* ---- the recorder's keys (RECORDER-CTRL-R-TOGGLES-SNEAK-77) ---- */
int AW_MacroKeyAction(int key,int down,int record_key,int mark_key,int state,int *taken)
{
    if(key==record_key){
        if(down){
            if(*taken&1)return AW_MACRO_KEY_TAKE;   /* a repeat while it is held */
            *taken|=1;return AW_MACRO_KEY_TOGGLE;
        }
        if(*taken&1){*taken&=~1;return AW_MACRO_KEY_TAKE;}
    }else if(key==mark_key){
        if(down && state==AW_MACRO_KEYS_RECORDING){
            if(*taken&2)return AW_MACRO_KEY_TAKE;
            *taken|=2;return AW_MACRO_KEY_MARK;
        }
        if(!down && (*taken&2)){*taken&=~2;return AW_MACRO_KEY_TAKE;}
    }
    return state==AW_MACRO_KEYS_PLAYING?AW_MACRO_KEY_TAKE:AW_MACRO_KEY_PASS;
}
int AW_MacroKeyUsable(int key)
{
    if(key<=0 || key>255 || (key>=32 && key<=126))return 0;
    return key!=13 && key!=9 && key!=27 && key!=127 && key!=132 && key!=133 && key!=134 && key!=AW_MACRO_KEY_CONSOLE;
}
int AW_MacroKeysPick(int record_wanted,int mark_wanted,int *record,int *mark)
{
    int gave=0;
    *record=record_wanted;*mark=mark_wanted;
    if(!AW_MacroKeyUsable(record_wanted)){*record=AW_MACRO_RECORD_KEY_DEFAULT;gave|=AW_MACRO_KEYS_RECORD_REFUSED;}
    if(!AW_MacroKeyUsable(mark_wanted)){*mark=AW_MACRO_MARK_KEY_DEFAULT;gave|=AW_MACRO_KEYS_MARK_REFUSED;}
    if(*mark==*record){   /* one key is never both: the record key keeps it */
        if(!(gave&AW_MACRO_KEYS_MARK_REFUSED))gave|=AW_MACRO_KEYS_SAME;
        *mark=*record==AW_MACRO_MARK_KEY_DEFAULT?AW_MACRO_RECORD_KEY_DEFAULT:AW_MACRO_MARK_KEY_DEFAULT;
    }
    return gave;
}
