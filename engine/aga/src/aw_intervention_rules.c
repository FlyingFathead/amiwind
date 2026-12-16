/* SPDX-License-Identifier: GPL-2.0-or-later
 * Divine and Almsivi Intervention: the effect's choice, the ring search and the reading of the image's table
 * (aw_intervention.h, DIVINE-ALMSIVI-INTERVENTION-74; the table's form: tools/intervention_markers.py). Rules from
 * OpenMW 0.53 apps/openmw/mwmechanics/spelleffects.cpp 476-502 and apps/openmw/mwworld/worldimp.cpp 3176-3337 (read,
 * not copied). No engine dependencies: host-tested (tests/aga_intervention_test.c). */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_format.h"
#include "aw_intervention.h"

static const char letters[]="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";

int AW_InterventionKind(int effect){
    return effect==AW_EFFECT_DIVINE_INTERVENTION?'D':effect==AW_EFFECT_ALMSIVI_INTERVENTION?'T':0;
}
int AW_InterventionAction(int effect,int on_player,int allowed){
    if(!AW_InterventionKind(effect))return AW_INTERVENTION_NOTHING;
    if(!on_player)return AW_INTERVENTION_INVALID;    /* OpenMW: on anyone else, Flag_Invalid */
    if(!allowed)return AW_INTERVENTION_REFUSED;       /* DisableTeleporting */
    return AW_INTERVENTION_GO;
}
long AW_InterventionGrid(float v){return (long)floor((double)v/(double)AW_INTERVENTION_CELL);}
long AW_InterventionRing(long dx,long dy,long *size){
    long ax=dx<0?-dx:dx,ay=dy<0?-dy:dy,s=(ax>ay?ax:ay)*2,column=s/2+dx,row=s/2+dy;
    if(size)*size=s;
    if(row==0)return column;              /* the south edge, its corners too */
    if(column==s)return s+row;            /* the east edge and the north-east corner */
    if(row==s)return s*3-column;          /* the north edge and the north-west corner */
    return s*4-row;                       /* the west edge */
}
void AW_InterventionBestStart(aw_intervention_best_t *best){best->index=-1;best->size=0;best->place=0;}
int AW_InterventionBestOffer(aw_intervention_best_t *best,int index,long from_x,long from_y,float x,float y){
    long size,place;
    if(!(x>=-AW_INTERVENTION_BOUND && x<=AW_INTERVENTION_BOUND && y>=-AW_INTERVENTION_BOUND &&
         y<=AW_INTERVENTION_BOUND))return 0;
    place=AW_InterventionRing(AW_InterventionGrid(x)-from_x,AW_InterventionGrid(y)-from_y,&size);
    if(best->index>=0 && (size>best->size || (size==best->size && place>=best->place)))return 0;
    best->index=index;best->size=size;best->place=place;
    return 1;
}
int AW_InterventionLetterIndex(int letter){
    const char *p;
    if(!letter || letter=='-')return -1;
    p=strchr(letters,letter);
    return p?(int)(p-letters):-1;
}
int AW_InterventionIndexLetter(int index){return index>=0 && index<AW_INTERVENTION_MARKERS?letters[index]:'-';}

/* a whole number at *P (an optional "-" and digits), the spaces after it skipped; 0 when there is none */
static int whole(const char **p,long *out){
    const char *s=*p;long n=0;int minus=0,digits=0;
    if(*s=='-'){minus=1;s++;}
    while(*s>='0' && *s<='9' && digits<10){n=n*10+(*s-'0');s++;digits++;}
    if(!digits || (*s>='0' && *s<='9'))return 0;
    while(*s==' ')s++;
    *out=minus?-n:n;*p=s;return 1;
}
/* a number at *P within BOUND, the spaces after it skipped */
static int real(const char **p,float bound,float *out){
    char *end;double v=Q_strtod(*p,&end);
    if(end==*p || !(v>=-bound && v<=bound))return 0;
    *p=end;while(**p==' ')(*p)++;
    *out=(float)v;return 1;
}
/* the text up to "|" (or the end when LAST) into OUT, at most SIZE-1 bytes, never empty */
static int field(const char **p,char *out,int size,int last){
    const char *s=*p;int n=0;
    while(*s && *s!='|'){if(n>=size-1)return 0;out[n++]=*s++;}
    out[n]=0;
    if(!n || (last?*s!=0:*s!='|'))return 0;
    *p=last?s:s+1;return 1;
}
int AW_InterventionParseMarker(const char *line,aw_intervention_marker_t *m){
    const char *p=line;long ref,outdoors;int i;float bound;
    memset(m,0,sizeof(*m));
    if(!line || (line[0]!='D' && line[0]!='T') || line[1]!=' ')return -1;
    m->kind=line[0];p=line+2;
    if(!whole(&p,&ref) || ref<=0 || !whole(&p,&outdoors) || (outdoors!=0 && outdoors!=1))goto bad;
    m->reference=(unsigned long)ref;m->outdoors=(int)outdoors;
    if(!real(&p,AW_INTERVENTION_BOUND,&m->at[0]) || !real(&p,AW_INTERVENTION_BOUND,&m->at[1]) || *p!='|')goto bad;
    p++;
    if(!field(&p,m->map,sizeof(m->map),0))goto bad;
    for(i=0;m->map[i];i++){
        char c=m->map[i];
        if(!((c>='a' && c<='z') || (c>='0' && c<='9') || c=='_' || c=='-'))goto bad;
    }
    bound=!strcmp(m->map,"global")?AW_INTERVENTION_BOUND:32768.0f;
    for(i=0;i<3;i++)if(!real(&p,bound,&m->point[i]))goto bad;
    if(*p!='|')goto bad;
    p++;
    if(!real(&p,360.0f,&m->yaw) || *p!='|')goto bad;
    p++;
    if(!field(&p,m->cell,sizeof(m->cell),1))goto bad;
    return 1;
bad:
    memset(m,0,sizeof(*m));return -1;
}
int AW_InterventionParseDistrict(const char *line,long box[4],long *number){
    const char *p;int i;
    if(!line || line[0]!='P' || line[1]!=' ')return 0;
    p=line+2;
    for(i=0;i<4;i++)if(!whole(&p,&box[i]))return -1;
    if(box[2]<1 || box[3]<1 || !whole(&p,number) || *number<1 || *p)return -1;
    return 1;
}
/* one line of F without its end into LINE; 0 at the end, -1 a line too long */
static int line_read(FILE *f,char *line,int size){
    int n;
    if(!fgets(line,size,f))return 0;
    n=(int)strlen(line);
    if(n && line[n-1]=='\n')line[--n]=0;
    else if(!feof(f))return -1;
    if(n && line[n-1]=='\r')line[--n]=0;
    return 1;
}
int AW_InterventionFind(FILE *f,long base,int kind,int outdoors,long gx,long gy,long room,
                        aw_intervention_marker_t *out,int *how,long *room_used){
    char line[AW_INTERVENTION_LINE+1],pair[2];aw_intervention_marker_t m;aw_intervention_best_t best;
    long box[4],number,rooms=-1,start,cells=(long)(AW_INTERVENTION_BOUND/AW_INTERVENTION_CELL)+1;int count=0,want,r,by;
    if(how)*how=0;
    if(room_used)*room_used=0;
    if(out)memset(out,0,sizeof(*out));
    if(!f || fseek(f,base,SEEK_SET) || line_read(f,line,sizeof(line))!=1 || strcmp(line,AW_INTERVENTION_MAGIC))return -2;
    if(kind!='D' && kind!='T')return -1;
    by=outdoors?AW_INTERVENTION_BY_RING:AW_INTERVENTION_BY_ROOM;
    if(outdoors && (gx<-cells || gx>cells || gy<-cells || gy>cells))return -1;
    AW_InterventionBestStart(&best);
    while((r=line_read(f,line,sizeof(line)))==1){
        if(!strncmp(line,"ROOMS ",6)){
            const char *p=line+6;
            if(!whole(&p,&rooms) || rooms<0 || *p)return -2;
            break;
        }
        if((r=AW_InterventionParseDistrict(line,box,&number))!=0){
            if(r<0)return -2;
            /* a presented district (tools/presented_exterior.py): its block is outdoors to the engine, an interior
             * cell to the original; the search starts from that cell, as OpenMW's does */
            if(by==AW_INTERVENTION_BY_RING && gx>=box[0] && gx<box[0]+box[2] && gy>=box[1] && gy<box[1]+box[3]){
                by=AW_INTERVENTION_BY_DISTRICT;room=number;
            }
            continue;
        }
        if(AW_InterventionParseMarker(line,&m)!=1 || count>=AW_INTERVENTION_MARKERS)return -2;
        if(m.kind==kind && m.outdoors)AW_InterventionBestOffer(&best,count,gx,gy,m.at[0],m.at[1]);
        count++;
    }
    if(r<0 || rooms<0)return -2;
    if(how)*how=by;
    if(by==AW_INTERVENTION_BY_RING)want=best.index;
    else{
        if(room_used)*room_used=room;
        if(room<1 || room>rooms)return -1;
        start=ftell(f);
        if(start<0 || fseek(f,start+(room-1)*AW_INTERVENTION_ROOM_BYTES,SEEK_SET) || fread(pair,1,2,f)!=2)return -2;
        if(AW_InterventionLetterIndex(pair[0])<0 && pair[0]!='-')return -2;
        if(AW_InterventionLetterIndex(pair[1])<0 && pair[1]!='-')return -2;
        want=AW_InterventionLetterIndex(pair[kind=='D'?0:1]);
    }
    if(want<0)return -1;
    if(want>=count)return -2;
    /* the chosen marker's own line, read again: nothing of the others kept */
    if(fseek(f,base,SEEK_SET) || line_read(f,line,sizeof(line))!=1)return -2;
    count=0;
    while(line_read(f,line,sizeof(line))==1 && strncmp(line,"ROOMS ",6)){
        if(line[0]=='P')continue;
        if(count++!=want)continue;
        if(AW_InterventionParseMarker(line,&m)!=1 || m.kind!=kind)return -2;
        if(out)*out=m;
        return want;
    }
    return -2;
}
