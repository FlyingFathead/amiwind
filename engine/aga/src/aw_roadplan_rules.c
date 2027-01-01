/* aw_roadplan_rules.c: the roads table's reader and the plan over it (aw_roadplan.h; WALK-STUCK-NEAREST-ROAD-77). Pure
 * apart from the FILE reads it is given: no engine state, natively tested (tests/aga_roadplan_test.c). */
#include <math.h>
#include <string.h>
#include "aw_roadplan.h"

static unsigned long be32(const unsigned char *p){
    return (unsigned long)p[0]<<24|(unsigned long)p[1]<<16|(unsigned long)p[2]<<8|(unsigned long)p[3];
}
static long be16(const unsigned char *p){return (long)p[0]<<8|(long)p[1];}
static long sbe16(const unsigned char *p){long v=be16(p);return v>=0x8000L?v-0x10000L:v;}

const char *AW_VRWhy(int why){
    switch(why){
    case AW_VR_MORE:return "not read to its end yet";
    case AW_VR_OK:return "read";
    case AW_VR_MISSING:return "not on this disk";
    case AW_VR_SHORT:return "shorter than its header";
    case AW_VR_NOT_A_TABLE:return "not a roads table";
    case AW_VR_OLD:return "an older version of the table";
    case AW_VR_NEWER:return "a newer version of the table";
    case AW_VR_COUNTS:return "its counts are not those of a table";
    case AW_VR_SIZE:return "its size is not its parts' sum";
    case AW_VR_BIG:return "a plan over it takes more memory than a plan may";
    case AW_VR_PAIR:return "made from another validated stretches table";
    case AW_VR_HASH:return "its rows do not hash to the header's";
    case AW_VR_JUNCTION_BAD:return "a row that is not a junction's";
    case AW_VR_JOIN_BAD:return "a row that is not a join's";
    case AW_VR_PLACE_BAD:return "a row that is not a place's";
    case AW_VR_READ:return "it could not be read";
    }
    return "unknown";
}

long AW_VRRowBytes(const aw_vr_file_t *t){return t->junctions*AW_VR_JUNCTION+t->joins*AW_VR_JOIN;}
long AW_VRPlanBytes(const aw_vr_file_t *t){return AW_VRRowBytes(t)+t->junctions*AW_VR_SEARCH+AW_VR_BUFFER;}

int AW_VRHeader(const unsigned char *h,long size,const aw_vs_file_t *pair,aw_vr_file_t *t){
    unsigned long places,junctions,joins,chains,stretches;long version,join;
    memset(t,0,sizeof(*t));
    if(size<AW_VR_HEADER)return AW_VR_SHORT;
    if(memcmp(h,AW_VR_MAGIC,4))return AW_VR_NOT_A_TABLE;
    version=be16(h+4);
    if(version<AW_VR_VERSION)return AW_VR_OLD;
    if(version>AW_VR_VERSION)return AW_VR_NEWER;
    join=be16(h+6);
    places=be32(h+8);junctions=be32(h+12);joins=be32(h+16);chains=be32(h+20);stretches=be32(h+24);
    /* a chain is two junctions at least, a join two rows; the counts before the size */
    if(!join || places<2 || places>AW_VR_MAX_PLACES || junctions<2 || junctions>places || joins>AW_VR_MAX_JOINS ||
       (joins&1) || !chains || chains>junctions/2 || !stretches || stretches>AW_VS_MAX_STRETCHES)
        return AW_VR_COUNTS;
    if((unsigned long)size!=AW_VR_HEADER+junctions*AW_VR_JUNCTION+joins*AW_VR_JOIN+places*AW_VR_PLACE)return AW_VR_SIZE;
    t->places=(long)places;t->junctions=(long)junctions;t->joins=(long)joins;t->chains=(long)chains;
    t->stretches=(long)stretches;t->size=size;t->join=(int)join;
    t->pair=be32(h+28);t->held=be32(h+32);t->rows=be32(h+36);
    if(AW_VRPlanBlock(t)>AW_VR_PLAN_MOST)return AW_VR_BIG;
    if(!pair || t->stretches!=(long)pair->stretches || t->pair!=pair->index_hash)return AW_VR_PAIR;
    return AW_VR_OK;
}

int AW_VRLoadBegin(FILE *f,long base,long size,const aw_vs_file_t *pair,aw_vr_load_t *l){
    unsigned char h[AW_VR_HEADER];
    memset(l,0,sizeof(*l));l->hash=AW_VS_HASH0;l->junction=-1;
    if(!f)return AW_VR_MISSING;
    if(size<AW_VR_HEADER)return AW_VR_SHORT;
    if(fseek(f,base,SEEK_SET) || fread(h,1,AW_VR_HEADER,f)!=AW_VR_HEADER)return AW_VR_READ;
    return AW_VRHeader(h,size,pair,&l->t);
}

long AW_VRJunction(const unsigned char *rows,const aw_vr_file_t *t,long k,aw_vr_junction_t *j){
    const unsigned char *r=rows+k*AW_VR_JUNCTION;
    j->place=be16(r);j->units=be16(r+2);j->first=be16(r+4);j->marks=(int)be16(r+6);
    return (k+1<t->junctions?be16(r+AW_VR_JUNCTION+4):t->joins)-j->first;
}
long AW_VRJoined(const unsigned char *rows,const aw_vr_file_t *t,long r,long *cost){
    const unsigned char *p=rows+t->junctions*AW_VR_JUNCTION+r*AW_VR_JOIN;
    *cost=be16(p+2);
    return be16(p);
}

/* junction row K, every row before it checked: its chain goes on from the last or begins right after it */
static int junction_good(const aw_vr_load_t *l,long k,aw_vr_junction_t *j){
    aw_vr_junction_t p;long count=AW_VRJunction(l->rows,&l->t,k,j);
    if(j->place>=l->t.places || count<0 || j->first>l->t.joins || (j->marks&~(AW_VR_ALONG|AW_VR_AGAINST)) ||
       j->marks==(AW_VR_ALONG|AW_VR_AGAINST) || (!j->units && j->marks) || (k==l->t.junctions-1 && j->units))
        return 0;
    if(!k)return !j->place && !j->first && j->units;
    AW_VRJunction(l->rows,&l->t,k-1,&p);
    return p.units?j->place>p.place:j->place==p.place+1 && j->units;
}
/* join row R of junction A, whose joins begin at FIRST: to another junction, after the row before it, and there again
 * from its other end at the same cost */
static int join_good(const aw_vr_load_t *l,long a,long first,long r){
    long b,cost,back,other,lo,hi,mid;aw_vr_junction_t j;
    b=AW_VRJoined(l->rows,&l->t,r,&cost);
    if(b>=l->t.junctions || b==a || cost<l->t.join || cost>2L*l->t.join)return 0;
    if(r>first && AW_VRJoined(l->rows,&l->t,r-1,&other)>=b)return 0;
    lo=0;hi=other=AW_VRJunction(l->rows,&l->t,b,&j);
    while(lo<hi){
        mid=lo+(hi-lo)/2;
        if(AW_VRJoined(l->rows,&l->t,j.first+mid,&back)<a)lo=mid+1;else hi=mid;
    }
    return lo<other && AW_VRJoined(l->rows,&l->t,j.first+lo,&back)==a && back==cost;
}
static void place_row(const unsigned char *r,aw_vr_place_t *p){
    long spot=be16(r+10);
    p->at[0]=(float)(sbe16(r)*AW_VR_UNIT);p->at[1]=(float)(sbe16(r+2)*AW_VR_UNIT);p->at[2]=(float)sbe16(r+4);
    p->units=be16(r+6);p->stretch=(int)be16(r+8);
    p->sample=(int)(spot&AW_VR_SAMPLE);p->flags=(int)(spot&~(long)AW_VR_SAMPLE);
}
/* the next place P of the table: at the next junction, or on the way to it, as far from the last as the rows say */
static int place_good(aw_vr_load_t *l,const aw_vr_place_t *p){
    aw_vr_junction_t j;int marks,end=(p->flags&AW_VR_END)!=0,good=1;
    if(l->junction+1<l->t.junctions)AW_VRJunction(l->rows,&l->t,l->junction+1,&j);else j.place=-1;
    if(j.place==l->place){
        if(l->junction>=0){
            AW_VRJunction(l->rows,&l->t,l->junction,&j);
            good=j.units==l->along+l->last.units;                    /* 0 at a chain's end, and nothing walked since */
        }
        l->junction++;l->along=0;
    }else{good=!end && l->junction>=0;l->along+=l->last.units;}      /* a chain ends at a junction */
    if(!good)return 0;
    AW_VRJunction(l->rows,&l->t,l->junction,&j);
    marks=p->flags&AW_VR_ONE_WAY?(p->flags&AW_VR_BACK?AW_VR_AGAINST:AW_VR_ALONG):0;
    if((p->flags&0x8000) || p->stretch>=l->t.stretches || end!=(p->units==0) || end!=(j.units==0) || marks!=j.marks)return 0;
    if(!l->place || (l->last.flags&AW_VR_END) || l->last.stretch!=p->stretch)return 1;
    /* on along the same stretch: its samples up, or down where the chain runs against it */
    if((l->last.flags&AW_VR_BACK)!=(p->flags&AW_VR_BACK))return 0;
    return p->flags&AW_VR_BACK?p->sample<l->last.sample:p->sample>l->last.sample;
}

/* the rows a plan holds checked, ROWS of them: every junction, then every junction's joins */
static int check_rows(aw_vr_load_t *l,long rows){
    aw_vr_junction_t j;long n,k,i,count;
    for(n=0;n<rows && l->checked<l->t.junctions;n++,l->checked++){
        if(!junction_good(l,l->checked,&j))return AW_VR_JUNCTION_BAD;
        if(!j.units)l->ends++;
    }
    if(l->checked<l->t.junctions)return AW_VR_MORE;
    if(l->ends!=l->t.chains)return AW_VR_JUNCTION_BAD;
    for(;n<rows && l->checked<2*l->t.junctions;n+=count+1,l->checked++){
        k=l->checked-l->t.junctions;count=AW_VRJunction(l->rows,&l->t,k,&j);
        for(i=0;i<count;i++)if(!join_good(l,k,j.first,j.first+i))return AW_VR_JOIN_BAD;
    }
    return AW_VR_MORE;
}

int AW_VRLoadStep(FILE *f,long base,aw_vr_load_t *l,long bytes,long rows,aw_vr_seen_t seen,void *ctx){
    long all=AW_VRRowBytes(&l->t),n,i;aw_vr_place_t p;
    if(!f || !l->rows || !l->buffer || bytes<AW_VR_PLACE || bytes>AW_VR_BUFFER)return AW_VR_READ;
    if(l->got<all){
        n=all-l->got<bytes?all-l->got:bytes;
        if(fseek(f,base+AW_VR_HEADER+l->got,SEEK_SET) || fread(l->rows+l->got,1,(size_t)n,f)!=(size_t)n)return AW_VR_READ;
        l->hash=AW_VSHash(l->hash,l->rows+l->got,n);l->got+=n;
        if(l->got<all)return AW_VR_MORE;
        n=l->hash==l->t.held;l->hash=AW_VS_HASH0;
        return n?AW_VR_MORE:AW_VR_HASH;
    }
    if(l->checked<2*l->t.junctions)return check_rows(l,rows);
    n=bytes/AW_VR_PLACE;
    if(n>l->t.places-l->place)n=l->t.places-l->place;
    if(fseek(f,base+AW_VR_HEADER+all+l->place*AW_VR_PLACE,SEEK_SET) ||
       fread(l->buffer,AW_VR_PLACE,(size_t)n,f)!=(size_t)n)return AW_VR_READ;
    l->hash=AW_VSHash(l->hash,l->buffer,n*AW_VR_PLACE);
    for(i=0;i<n;i++,l->place++){
        place_row(l->buffer+i*AW_VR_PLACE,&p);
        if(!place_good(l,&p))return AW_VR_PLACE_BAD;
        if(seen)seen(ctx,l->place,&p,l->junction,l->along);
        l->last=p;
    }
    if(l->place<l->t.places)return AW_VR_MORE;
    return l->hash==l->t.rows?AW_VR_OK:AW_VR_HASH;
}

/* ---- the plan ---- */
#define DONE 0xFFFFu                   /* aw_vr_plan_t where: searched, or never reached; before: none */
#define ENTRY 0xFF00u                  /* before: the way began at the place IN[before - ENTRY] */
typedef char junctions_below_entry[(AW_VR_PLAN_MOST-AW_VR_BUFFER)/(AW_VR_JUNCTION+AW_VR_SEARCH)<ENTRY?1:-1];
typedef char ends_fit_entry[ENTRY+AW_VR_ENDS<=DONE?1:-1];
typedef char plan_own_is_what_it_says[sizeof(void *)>4 || sizeof(aw_vr_plan_t)<=AW_VR_PLAN_OWN?1:-1];

const char *AW_VRWayWords(int way){
    switch(way){
    case AW_VR_WAY_NONE:return "no road near enough to both";
    case AW_VR_WAY_CUT:return "no road leads there";
    case AW_VR_WAY_LONG:return "the way over the roads changes road too often";
    case AW_VR_WAY_TODAY:return "the way without them is the cheaper";
    case AW_VR_WAY_ROAD:return "over the roads";
    }
    return "unknown";
}
int AW_VRFar(const float from[3],const float to[3]){
    float dx=to[0]-from[0],dy=to[1]-from[1];
    return dx*dx+dy*dy>AW_VR_FAR*AW_VR_FAR;
}
long AW_VRPlanBlock(const aw_vr_file_t *t){return (long)sizeof(aw_vr_plan_t)+AW_VRPlanBytes(t);}

aw_vr_plan_t *AW_VRPlanBegin(void *block,const aw_vr_load_t *l,const float from[3],const float to[3],
                             const aw_vr_refused_t *refused,int nrefused){
    aw_vr_plan_t *p=(aw_vr_plan_t *)block;unsigned char *at=(unsigned char *)block+sizeof(*p);long n=l->t.junctions;
    memset(p,0,sizeof(*p));
    p->l=*l;
    p->cost=(unsigned int *)at;at+=n*4;
    p->before=(unsigned short *)at;at+=n*2;
    p->heap=(unsigned short *)at;at+=n*2;
    p->where=(unsigned short *)at;at+=n*2;
    p->l.rows=at;at+=AW_VRRowBytes(&l->t);
    p->l.buffer=at;
    memcpy(p->from,from,sizeof(p->from));memcpy(p->to,to,sizeof(p->to));
    p->refused=refused;p->nrefused=nrefused;
    p->piece=-1;p->every=1;p->best=AW_VR_NONE;
    return p;
}

/* ---- what the walk found shut ---- */
static int is_refused(const aw_vr_plan_t *p,int kind,long from,long to){
    int i;
    for(i=0;i<p->nrefused;i++)
        if(p->refused[i].kind==kind && (kind==AW_VR_NO_ENTRY || p->refused[i].from==from) &&
           (kind==AW_VR_NO_EXIT || p->refused[i].to==to))return 1;
    return 0;
}
/* 1 when the road from the place row A to B, both on one chain, was shut nowhere in that direction */
static int road_open(const aw_vr_plan_t *p,long a,long b){
    const aw_vr_refused_t *r;int i;
    for(i=0;i<p->nrefused;i++){
        r=p->refused+i;
        if(r->kind!=AW_VR_NO_ROAD)continue;
        if(a<b?r->to>r->from && r->from>=a && r->to<=b:r->to<r->from && r->from<=a && r->to>=b)return 0;
    }
    return 1;
}

/* ---- today's way ---- */
static void today_put(aw_vr_plan_t *p,const float at[3]){
    float *q=p->today[p->ntoday],dx,dy;
    q[0]=at[0];q[1]=at[1];q[2]=at[2];q[3]=0;
    if(p->ntoday){dx=q[0]-q[-4];dy=q[1]-q[-3];q[3]=q[-1]+(float)sqrt(dx*dx+dy*dy);}
    p->ntoday++;
}
void AW_VRPlanToday(aw_vr_plan_t *p,const float at[3]){
    int i,n;float dx,dy;
    if(p->ntoday){dx=at[0]-p->pending[0];dy=at[1]-p->pending[1];p->today_length+=(float)sqrt(dx*dx+dy*dy);}
    memcpy(p->pending,at,sizeof(p->pending));
    if(p->ntoday && ++p->skipped<p->every)return;
    p->skipped=0;
    if(p->ntoday==AW_VR_TODAY_POINTS-1){        /* one row is kept for the last point */
        n=p->ntoday;p->ntoday=0;
        for(i=0;i<n;i+=2)today_put(p,p->today[i]);
        p->every*=2;
    }
    today_put(p,at);
}
static void box_with(float box[4],const float *at){
    int j;
    for(j=0;j<2;j++){if(at[j]<box[j])box[j]=at[j];if(at[j]>box[2+j])box[2+j]=at[j];}
}
static int box_off(const float box[4],const float near[4]){
    return near[0]>box[2] || near[1]>box[3] || near[2]<box[0] || near[3]<box[1];
}
static void today_closed(aw_vr_plan_t *p){
    float along,*box;int i,j;
    if(p->ntoday && p->skipped)today_put(p,p->pending);
    along=p->ntoday?p->today[p->ntoday-1][3]:0;
    p->step=along/AW_VR_TODAY_STEPS;
    if(p->step<AW_VR_TODAY_STEP)p->step=AW_VR_TODAY_STEP;
    p->nsteps=(int)(along/p->step+.5f);
    if(p->nsteps>AW_VR_TODAY_STEPS)p->nsteps=AW_VR_TODAY_STEPS;
    p->skipped=0;
    if(p->ntoday<2){p->nsteps=0;return;}
    for(j=0;j<4;j++)p->box[j]=p->today[0][j&1];
    for(i=1;i<p->ntoday;i++){
        box=p->group[(i-1)/AW_VR_TODAY_GROUP];
        if(!((i-1)%AW_VR_TODAY_GROUP))for(j=0;j<4;j++)box[j]=p->today[i-1][j&1];
        box_with(box,p->today[i]);box_with(p->box,p->today[i]);
    }
}
/* the spots of today's way beside the straight from A to B, UNITS walked between them. OPEN: the walk may go from A to
 * B (1), from B to A (2); a leg of today's way counts only the way it may go */
static void today_beside(aw_vr_plan_t *p,const float a[3],const float b[3],float units,int open){
    const float *q,*r;float near[4],d[2],x,y,z,s,t,u,far,leg,run,t0,t1,v;int i,j,k,last;
    for(j=0;j<2;j++){near[j]=(a[j]<b[j]?a[j]:b[j])-AW_VR_BESIDE;near[2+j]=(a[j]<b[j]?b[j]:a[j])+AW_VR_BESIDE;}
    if(box_off(p->box,near))return;
    d[0]=b[0]-a[0];d[1]=b[1]-a[1];run=d[0]*d[0]+d[1]*d[1];
    /* a way of UNITS between two spots leaves their straight by half the root of what it is longer, squared, at most */
    if(units*units-run>4*AW_VR_BESIDE*AW_VR_BESIDE)return;
    for(i=1;i<p->ntoday;i++){
        if(!((i-1)%AW_VR_TODAY_GROUP) && box_off(p->group[(i-1)/AW_VR_TODAY_GROUP],near)){i+=AW_VR_TODAY_GROUP-1;continue;}
        q=p->today[i-1];r=p->today[i];leg=r[3]-q[3];
        if(leg<=0 || !(open&((r[0]-q[0])*d[0]+(r[1]-q[1])*d[1]>=0?1:2)))continue;
        t0=0;t1=1;                              /* the part of this leg inside that box */
        for(j=0;j<2;j++){
            v=r[j]-q[j];
            if(v>-1e-3f && v<1e-3f){if(q[j]<near[j] || q[j]>near[2+j])t1=-1;continue;}
            s=(near[j]-q[j])/v;t=(near[2+j]-q[j])/v;
            if(s>t){u=s;s=t;t=u;}
            if(s>t0)t0=s;
            if(t<t1)t1=t;
        }
        if(t0>t1)continue;
        k=(int)ceil((q[3]+t0*leg)/p->step-.5f);last=(int)floor((q[3]+t1*leg)/p->step-.5f);
        if(k<0)k=0;
        if(last>=p->nsteps)last=p->nsteps-1;
        for(;k<=last;k++){
            if(p->walked[k>>3]>>(k&7)&1)continue;
            far=(k+.5f)*p->step-q[3];           /* the units from the leg's first point */
            if(far<0 || far>=leg)continue;
            t=far/leg;x=q[0]+t*(r[0]-q[0]);y=q[1]+t*(r[1]-q[1]);z=q[2]+t*(r[2]-q[2]);
            u=run>0?((x-a[0])*d[0]+(y-a[1])*d[1])/run:0;
            u=u<0?0:u>1?1:u;
            s=a[0]+u*d[0]-x;t=a[1]+u*d[1]-y;
            if(s*s+t*t>AW_VR_BESIDE*AW_VR_BESIDE)continue;
            /* on its floor: by how far this spot is from the road, never by how far from a point of today's way */
            z-=a[2]+u*(b[2]-a[2]);
            z=(z<0?-z:z)-AW_VS_FLOOR_DZ;
            if(z>0 && z*z>AW_VS_FLOOR_SLOPE*AW_VS_FLOOR_SLOPE*(s*s+t*t))continue;
            p->walked[k>>3]|=(unsigned char)(1<<(k&7));
        }
    }
}

/* ---- the places near the two spots ---- */
/* the place row K and the spot AT: kept in LIST when the road came nearer to the spot with it than the place before (LAST,
 * squared) and is no nearer within AW_VR_PASS before it: the nearest place each time a road comes past, MOST from the spot at
 * most */
static void near_seen(const aw_vr_plan_t *p,aw_vr_end_t *list,int *n,float *last,const float at[3],float most,int kind,
                      long k,const aw_vr_place_t *q,long junction,long along){
    float dx=q->at[0]-at[0],dy=q->at[1]-at[1],dz=q->at[2]-at[2],flat=dx*dx+dy*dy;int i,put=-1,far=0,nearer;aw_vr_end_t *e;
    nearer=!p->at || flat<*last;
    *last=flat;
    if(!nearer || !(most>0) || flat>most*most)return;
    flat=(float)sqrt(flat);
    if(dz<0)dz=-dz;
    /* on another floor than the spot, or shut: the next place counts as if this one were none */
    if(dz>AW_VS_FLOOR_DZ+AW_VS_FLOOR_SLOPE*flat || is_refused(p,kind,k,k)){*last=1e30f;return;}
    for(i=0;i<*n;i++){
        e=list+i;
        if(e->piece==p->piece && p->at-e->at<=AW_VR_PASS){if(flat>=e->flat)return;put=i;}
        if(e->flat>list[far].flat)far=i;
    }
    if(put<0){
        if(*n<AW_VR_ENDS)put=(*n)++;
        else if(flat<list[far].flat)put=far;
        else return;
    }
    e=list+put;
    e->place=k;e->junction=junction;e->along=along;e->at=p->at;e->piece=p->piece;e->flat=flat;
    e->cost=(unsigned int)(AW_VR_UNKNOWN*flat+.5f);
}
/* no way of today's to weigh: from the nearest place that leads there */
static int nearest_first(const aw_vr_plan_t *p){return p->ntoday<2;}
/* how far from the target the roads may be left */
static float out_most(const aw_vr_plan_t *p){
    float dx=p->to[0]-p->from[0],dy=p->to[1]-p->from[1],left=(float)sqrt(dx*dx+dy*dy)-AW_VR_BESIDE;
    return !nearest_first(p) || left>AW_VR_OFF_MOST?AW_VR_OFF_MOST:left;
}
static void plan_seen(void *ctx,long k,const aw_vr_place_t *q,long junction,long along){
    aw_vr_plan_t *p=(aw_vr_plan_t *)ctx;const aw_vr_place_t *last=&p->l.last;int open;
    if(!k || (last->flags&AW_VR_END)){p->piece++;p->at=0;}
    else{
        open=!(last->flags&AW_VR_ONE_WAY)?3:last->flags&AW_VR_BACK?2:1;
        if(p->nrefused){
            if(!road_open(p,k-1,k))open&=~1;
            if(!road_open(p,k,k-1))open&=~2;
        }
        if(open==3)p->at+=last->units;
        else{p->piece++;p->at=0;}               /* what lies past it is not reached by what lies before it */
        if(open && p->nsteps)today_beside(p,last->at,q->at,(float)last->units,open);
    }
    near_seen(p,p->in,&p->nin,&p->in_last,p->from,AW_VR_OFF_MOST,AW_VR_NO_ENTRY,k,q,junction,along);
    near_seen(p,p->out,&p->nout,&p->out_last,p->to,out_most(p),AW_VR_NO_EXIT,k,q,junction,along);
}

/* ---- the search: the junctions by their price from the start, the cheapest first ---- */
static void heap_put(aw_vr_plan_t *p,long i,unsigned k){p->heap[i]=(unsigned short)k;p->where[k]=(unsigned short)i;}
static void heap_up(aw_vr_plan_t *p,long i){
    unsigned k=p->heap[i];long up;
    for(;i>0 && p->cost[p->heap[up=(i-1)/2]]>p->cost[k];i=up)heap_put(p,i,p->heap[up]);
    heap_put(p,i,k);
}
static void heap_down(aw_vr_plan_t *p,long i){
    unsigned k=p->heap[i];long down;
    for(;(down=2*i+1)<p->heaped;i=down){
        if(down+1<p->heaped && p->cost[p->heap[down+1]]<p->cost[p->heap[down]])down++;
        if(p->cost[p->heap[down]]>=p->cost[k])break;
        heap_put(p,i,p->heap[down]);
    }
    heap_put(p,i,k);
}
static void reach(aw_vr_plan_t *p,long k,unsigned int cost,unsigned before){
    if(cost>=p->cost[k])return;
    p->cost[k]=cost;p->before[k]=(unsigned short)before;
    if(p->where[k]==DONE)heap_put(p,p->heaped++,(unsigned)k);
    heap_up(p,p->where[k]);
}
static void ending(aw_vr_plan_t *p,unsigned int cost,int in,long at,int out){
    cost+=p->out[out].cost;
    if(cost>=p->best)return;
    p->best=cost;p->best_in=in;p->best_at=at;p->best_out=out;
}
/* a way in: with no way of today's, a junction a nearer place led to is known to lead nowhere */
static void enter(aw_vr_plan_t *p,long k,unsigned int cost,int i){
    if(!nearest_first(p) || p->cost[k]==AW_VR_NONE)reach(p,k,cost,ENTRY+i);
}
/* the way place I of those round the player leads: to the junctions either side of it, or right to a place of the target's on
 * the same piece of road */
static void search_in(aw_vr_plan_t *p,int i){
    const aw_vr_end_t *e=p->in+i,*x;aw_vr_junction_t j,n;int o,on,back;
    AW_VRJunction(p->l.rows,&p->l.t,e->junction,&j);
    on=j.units && j.marks!=AW_VR_AGAINST;back=j.units && j.marks!=AW_VR_ALONG;
    for(o=0;o<p->nout;o++){
        x=p->out+o;
        if(x->junction!=e->junction)continue;
        if(x->place!=e->place && (!(x->place>e->place?on:back) || !road_open(p,e->place,x->place)))continue;
        ending(p,e->cost+(unsigned int)(x->along>e->along?x->along-e->along:e->along-x->along),i,-1,o);
    }
    if(!e->along){enter(p,e->junction,e->cost,i);return;}
    if(back && road_open(p,e->place,j.place))enter(p,e->junction,e->cost+(unsigned int)e->along,i);
    AW_VRJunction(p->l.rows,&p->l.t,e->junction+1,&n);
    if(on && road_open(p,e->place,n.place))enter(p,e->junction+1,e->cost+(unsigned int)(j.units-e->along),i);
}
/* how near the place E counts for it: first those a local route reaches, of them first those not beside one that was shut */
static float nearness(const aw_vr_plan_t *p,const aw_vr_end_t *e){
    float near=e->flat>AW_VR_FAR?e->flat+2*AW_VR_OFF_MOST:e->flat;long far;int i;
    for(i=0;i<p->nrefused;i++){
        far=e->place-(long)p->refused[i].to;
        if(p->refused[i].kind==AW_VR_NO_ENTRY && far<=AW_VR_NEAR_ROWS && far>=-AW_VR_NEAR_ROWS)return near+AW_VR_OFF_MOST;
    }
    return near;
}
static void search_begin(aw_vr_plan_t *p){
    aw_vr_end_t e;float near;long k;int i,o;
    for(k=0;k<p->l.t.junctions;k++){p->cost[k]=AW_VR_NONE;p->where[k]=p->before[k]=DONE;}
    p->heaped=0;p->searching=1;p->run=0;
    if(!nearest_first(p)){for(i=0;i<p->nin;i++)search_in(p,i);return;}
    for(i=1;i<p->nin;i++){                      /* by how near they are; one at a time (AW_VRPlanStep) */
        e=p->in[i];near=nearness(p,&e);
        for(o=i;o>0 && nearness(p,p->in+o-1)>near;o--)p->in[o]=p->in[o-1];
        p->in[o]=e;
    }
}
/* the junction K at its price: on from it, and to the places of the target's on the road either side */
static void search_from(aw_vr_plan_t *p,long k){
    const aw_vr_file_t *t=&p->l.t;const unsigned char *rows=p->l.rows;const aw_vr_end_t *x;
    aw_vr_junction_t j,b,n;unsigned int c=p->cost[k];long joins,r,to,cost;int o,on,back;
    joins=AW_VRJunction(rows,t,k,&j);
    on=j.units && j.marks!=AW_VR_AGAINST;
    back=0;
    if(k){AW_VRJunction(rows,t,k-1,&b);back=b.units && b.marks!=AW_VR_ALONG;}
    for(o=0;o<p->nout;o++){
        x=p->out+o;
        if(x->junction==k && (!x->along || (on && road_open(p,j.place,x->place))))ending(p,c+(unsigned int)x->along,-1,k,o);
        else if(x->junction+1==k && x->along && back && road_open(p,j.place,x->place))
            ending(p,c+(unsigned int)(b.units-x->along),-1,k,o);
    }
    if(on){
        AW_VRJunction(rows,t,k+1,&n);
        if(road_open(p,j.place,n.place))reach(p,k+1,c+(unsigned int)j.units,(unsigned)k);
    }
    if(back && road_open(p,j.place,b.place))reach(p,k-1,c+(unsigned int)b.units,(unsigned)k);
    for(r=0;r<joins;r++){
        to=AW_VRJoined(rows,t,j.first+r,&cost);
        AW_VRJunction(rows,t,to,&n);
        if(!p->nrefused || !is_refused(p,AW_VR_NO_JOIN,j.place,n.place))reach(p,to,c+(unsigned int)cost,(unsigned)k);
    }
}
/* 1 when the junctions A and B, each reached from the other, lie on one road */
static int one_road(const aw_vr_plan_t *p,long a,long b){
    aw_vr_junction_t j;
    if(a-b!=1 && b-a!=1)return 0;
    AW_VRJunction(p->l.rows,&p->l.t,a<b?a:b,&j);
    return j.units!=0;
}
/* the best way found walked back from its end into the runs, then turned round; 0 when it has more than they hold */
static int way_kept(aw_vr_plan_t *p){
    aw_vr_run_t *r=p->runs,turned;aw_vr_junction_t j;long k=p->best_at,b;int in=p->best_in,i;float joined=0;
    r->to=r->from=(unsigned short)p->out[p->best_out].place;p->nruns=1;p->joins=0;
    while(k>=0){
        AW_VRJunction(p->l.rows,&p->l.t,k,&j);r->from=(unsigned short)j.place;
        b=p->before[k];
        if(b>=(long)ENTRY){in=(int)(b-ENTRY);break;}
        if(!one_road(p,b,k)){
            if(p->nruns==AW_VR_RUNS)return 0;
            joined+=(float)(p->cost[k]-p->cost[b])-p->l.t.join;p->joins++;
            r++;p->nruns++;AW_VRJunction(p->l.rows,&p->l.t,b,&j);r->to=r->from=(unsigned short)j.place;
        }
        k=b;
    }
    r->from=(unsigned short)p->in[in].place;
    for(i=0;i<p->nruns/2;i++){turned=p->runs[i];p->runs[i]=p->runs[p->nruns-1-i];p->runs[p->nruns-1-i]=turned;}
    p->entry=p->in[in].flat;p->exit=p->out[p->best_out].flat;
    p->unknown=p->entry+p->exit+joined;
    p->length=(float)(p->best-p->in[in].cost-p->out[p->best_out].cost)-(float)p->joins*p->l.t.join+p->entry+p->exit;
    return 1;
}
static void decided(aw_vr_plan_t *p){
    int k,walked=0;
    p->way=!p->nin || !p->nout?AW_VR_WAY_NONE:p->best==AW_VR_NONE?AW_VR_WAY_CUT:!way_kept(p)?AW_VR_WAY_LONG:AW_VR_WAY_ROAD;
    for(k=0;k<p->nsteps;k++)walked+=p->walked[k>>3]>>(k&7)&1;
    p->today_unknown=p->nsteps?p->today_length*(float)(p->nsteps-walked)/(float)p->nsteps:p->today_length;
    p->today_price=p->today_length+(AW_VR_UNKNOWN-1)*p->today_unknown;
    p->price=p->best==AW_VR_NONE?0:(float)p->best;
    if(p->way==AW_VR_WAY_ROAD && p->ntoday>1 && p->price>=p->today_price)p->way=AW_VR_WAY_TODAY;
}

/* what of the way over the roads goes against their walks: a run's rows a frame, at most what the buffer holds */
static int against_counted(FILE *f,long base,aw_vr_plan_t *p){
    const aw_vr_run_t *r=p->runs+p->run;long first=(r->to<r->from?r->to:r->from)+p->row,end=r->to<r->from?r->from:r->to,n,i;
    aw_vr_place_t q;
    n=end-first<AW_VR_BUFFER/AW_VR_PLACE?end-first:AW_VR_BUFFER/AW_VR_PLACE;
    if(n>0 && (fseek(f,base+AW_VR_HEADER+AW_VRRowBytes(&p->l.t)+first*AW_VR_PLACE,SEEK_SET) ||
               fread(p->l.buffer,AW_VR_PLACE,(size_t)n,f)!=(size_t)n))return AW_VR_READ;
    for(i=0;i<n;i++){
        place_row(p->l.buffer+i*AW_VR_PLACE,&q);
        if(((q.flags&AW_VR_BACK)!=0)!=(r->to<r->from))p->against+=(float)q.units;
    }
    p->row+=n;
    if(first+n>=end){p->run++;p->row=0;}
    return p->run<p->nruns?AW_VR_MORE:AW_VR_OK;
}

int AW_VRPlanStep(FILE *f,long base,aw_vr_plan_t *p){
    int why,n;long k;
    p->frames++;
    if(p->searching==2)return against_counted(f,base,p);
    if(!p->searching){
        if(p->frames==1)today_closed(p);
        why=AW_VRLoadStep(f,base,&p->l,AW_VR_BUFFER,AW_VR_ROWS_FRAME,plan_seen,p);
        if(why!=AW_VR_OK)return why;
        search_begin(p);
        return AW_VR_MORE;
    }
    for(n=0;n<AW_VR_NODES_FRAME && p->heaped;n++){
        k=p->heap[0];
        if(p->cost[k]>=p->best){p->heaped=0;break;}      /* nothing left can be cheaper */
        p->where[k]=DONE;p->popped++;
        if(--p->heaped){p->heap[0]=p->heap[p->heaped];heap_down(p,0);}
        search_from(p,k);
    }
    if(p->heaped)return AW_VR_MORE;
    if(nearest_first(p) && p->best==AW_VR_NONE && p->run<p->nin){search_in(p,p->run++);return AW_VR_MORE;}
    p->run=0;
    decided(p);
    if(p->way!=AW_VR_WAY_ROAD)return AW_VR_OK;
    p->searching=2;
    return AW_VR_MORE;
}

/* ---- the walk's legs ---- */
int AW_VRPlaceRead(FILE *f,long base,const aw_vr_file_t *t,long k,aw_vr_place_t *p){
    unsigned char r[AW_VR_PLACE];
    if(!f || k<0 || k>=t->places || fseek(f,base+AW_VR_HEADER+AW_VRRowBytes(t)+k*AW_VR_PLACE,SEEK_SET) ||
       fread(r,1,AW_VR_PLACE,f)!=AW_VR_PLACE)return 0;
    place_row(r,p);
    return 1;
}
/* ---- the way's pieces ---- */
int AW_VRPieceNext(FILE *f,long base,const aw_vr_file_t *t,const aw_vr_run_t *runs,int nruns,aw_vr_piece_t *p){
    aw_vr_place_t q;long k,end;int dir,kind,n;
    if(p->kind==AW_VR_GO_START){
        if(nruns<1){p->kind=AW_VR_GO_END;return AW_VR_OK;}
        p->kind=AW_VR_GO_ENTRY;p->run=0;p->from=-1;p->to=runs[0].from;
        return AW_VR_OK;
    }
    if(p->kind>=AW_VR_GO_EXIT){p->kind=AW_VR_GO_END;return AW_VR_OK;}
    k=p->from=p->to;end=runs[p->run].to;
    if(k==end){
        if(p->run+1<nruns){p->kind=AW_VR_GO_JOIN;p->run++;p->to=runs[p->run].from;}
        else{p->kind=AW_VR_GO_EXIT;p->to=-1;}
        return AW_VR_OK;
    }
    dir=end>k?1:-1;
    for(n=0;k!=end && n<AW_VR_LEGS;k+=dir,n++){
        if(!AW_VRPlaceRead(f,base,t,dir>0?k:k-1,&q))return AW_VR_READ;
        kind=((q.flags&AW_VR_BACK)!=0)!=(dir<0)?AW_VR_GO_BACK:AW_VR_GO_ALONG;
        if(n && kind!=p->kind)break;
        p->kind=kind;
    }
    p->to=k;
    return AW_VR_OK;
}
float AW_VRPieceMost(int kind,float flat,int join){
    float a=flat+(float)join,b=flat*AW_VR_UNKNOWN;
    return (kind==AW_VR_GO_ENTRY || kind==AW_VR_GO_EXIT) && b>a?b:a;
}
void AW_VRPieceRefused(const aw_vr_piece_t *p,long at,aw_vr_refused_t *r){
    long from=p->from,to=p->to;
    memset(r,0,sizeof(*r));
    switch(p->kind){
    case AW_VR_GO_ENTRY:r->kind=AW_VR_NO_ENTRY;from=0;break;
    case AW_VR_GO_EXIT:r->kind=AW_VR_NO_EXIT;to=0;break;
    case AW_VR_GO_JOIN:r->kind=AW_VR_NO_JOIN;break;
    default:r->kind=AW_VR_NO_ROAD;from=at;to=at+(p->to>p->from?1:-1);break;
    }
    r->from=(unsigned short)from;r->to=(unsigned short)to;
}

/* the cell of the stretches table read last, and what all of them took */
typedef struct {FILE *s;long base;const aw_vs_file_t *pair;unsigned char *cells;aw_vs_cell_t c;int held;long read;} cells_t;
/* the samples LO to HI of STRETCH (HI -1: to its last) that the cell held has, each to its place in OUT (sample LO first,
 * or last when DOWN); how many. *HI is known once a piece was seen */
static int leg_take(cells_t *r,int stretch,int lo,int *hi,int down,float (*out)[3],int most,int *route){
    aw_vs_piece_t p;long at=0;int i,k,n=0;
    while(AW_VSPieceNext(r->cells,r->c.bytes,&at,r->pair,r->c.cx,r->c.cy,&p)){
        if(p.stretch!=stretch)continue;
        if(*hi<0)*hi=p.total-1;
        *route=p.route;
        if(*hi<lo || *hi>=p.total || *hi-lo+1>most)return -1;
        for(i=0;i<p.count;i++){
            k=p.first+i;
            if(k<lo || k>*hi)continue;
            AW_VSSample(&p,i,out[down?*hi-k:k-lo]);
            n++;
        }
    }
    return n;
}
/* one leg's samples into OUT (MOST at most): from the cells round AT, the one held first. Their count, 0 when it does not
 * fit, negative when the table has not all of them */
static int leg_read(cells_t *r,const float at[3],int stretch,int lo,int hi,int down,float (*out)[3],int most,int *route){
    int cx[AW_VS_ROUND],cy[AW_VS_ROUND],k,n,got=0,was=r->held,wx=r->c.cx,wy=r->c.cy;aw_vs_cell_t c;
    if(r->held){
        if((n=leg_take(r,stretch,lo,&hi,down,out,most,route))<0)return hi-lo+1>most?0:-1;
        got=n;
        if(hi>=0 && got==hi-lo+1)return got;
    }
    n=AW_VSCellsRound(at,cx,cy);
    for(k=0;k<n;k++){
        if((was && cx[k]==wx && cy[k]==wy) || AW_VSFindCell(r->s,r->base,r->pair,cx[k],cy[k],&c)<0)continue;
        if(c.bytes>AW_VS_READ_MAX)continue;
        r->held=0;
        if(AW_VSCellRead(r->s,r->base,r->pair,&c,r->cells)!=AW_VS_OK)return -1;
        r->held=1;r->c=c;r->read+=c.bytes;
        {   int m=leg_take(r,stretch,lo,&hi,down,out,most,route);
            if(m<0)return hi-lo+1>most?0:-1;
            got+=m;
        }
        if(hi>=0 && got==hi-lo+1)return got;
    }
    return -1;
}
/* what L says of all its legs, from each of them */
static void legs_sum(aw_vr_legs_t *l){
    int i;
    l->stretch=l->on[0];l->swim=l->against=0;
    for(i=0;i<l->legs;i++){
        if(l->how[i]&AW_VR_LEG_SWIM)l->swim=1;
        if(l->how[i]&AW_VR_LEG_AGAINST)l->against++;
    }
}
/* the sample the place row P stands at */
static int spot_read(cells_t *r,const aw_vr_place_t *p,float (*out)[3]){
    int route;
    return leg_read(r,p->at,p->stretch,p->sample,p->sample,0,out,1,&route)==1;
}
int AW_VRPlaceSpot(FILE *f,long base,const aw_vr_file_t *t,FILE *s,long sbase,const aw_vs_file_t *pair,long k,
                   unsigned char *cells,float at[3],aw_vr_place_t *p){
    cells_t r;float one[1][3];
    memset(&r,0,sizeof(r));
    r.s=s;r.base=sbase;r.pair=pair;r.cells=cells;
    if(!s || !AW_VRPlaceRead(f,base,t,k,p))return AW_VR_READ;
    if(!spot_read(&r,p,one))return AW_VR_PLACE_BAD;
    memcpy(at,one[0],sizeof(one[0]));
    return AW_VR_OK;
}
int AW_VRLegs(FILE *f,long base,const aw_vr_file_t *t,FILE *s,long sbase,const aw_vs_file_t *pair,long from,long to,
              unsigned char *cells,float (*out)[3],aw_vr_legs_t *l){
    aw_vr_place_t a,b,here;cells_t r;long k;int dir=to>from?1:-1,lo,hi,down,n,route,other=0;
    memset(l,0,sizeof(*l));memset(&r,0,sizeof(r));
    r.s=s;r.base=sbase;r.pair=pair;r.cells=cells;
    l->from=(int)from;l->dir=dir;l->stretch=l->route=-1;
    if(!f || !s || from==to || !AW_VRPlaceRead(f,base,t,from,&here))return AW_VR_READ;
    for(k=from;k!=to && l->legs<AW_VR_LEGS && (!l->legs || r.read<AW_VS_READ_MAX);k+=dir){
        /* the rows of the leg as the table has it: A, then B; the samples from A's to B's, or to the stretch's end that
         * way when B stands on another */
        if(dir>0){a=here;if(!AW_VRPlaceRead(f,base,t,k+1,&b))return AW_VR_READ;}
        else{b=here;if(!AW_VRPlaceRead(f,base,t,k-1,&a))return AW_VR_READ;}
        if(a.flags&AW_VR_END)return AW_VR_PLACE_BAD;
        if(a.flags&AW_VR_BACK){hi=a.sample;lo=b.stretch==a.stretch?b.sample:0;}
        else{lo=a.sample;hi=b.stretch==a.stretch?b.sample:-1;}
        down=((a.flags&AW_VR_BACK)!=0)!=(dir<0);
        if(!l->legs && dir<0 && a.stretch!=b.stretch){   /* it stands on another walk's place than the leg begins at */
            if(!spot_read(&r,&here,out))return AW_VR_PLACE_BAD;
            l->n=1;
        }
        n=leg_read(&r,a.at,a.stretch,lo,hi,down,out+l->n,AW_VS_FOLLOW_MAX-1-l->n,&route);
        if(!n && l->legs)break;
        if(n<=0)return AW_VR_PLACE_BAD;
        if(!l->legs)l->route=route;
        l->on[l->legs]=(unsigned short)a.stretch;
        l->how[l->legs]=(unsigned char)((a.flags&AW_VR_SWIM?AW_VR_LEG_SWIM:0)|(down?AW_VR_LEG_AGAINST:0));
        /* where the last leg ended: there once */
        if(l->n && !memcmp(out[l->n],out[l->n-1],sizeof(*out))){
            memmove(out+l->n,out+l->n+1,(size_t)(n-1)*sizeof(*out));n--;
            l->begins[l->legs]=(unsigned short)(l->n-1);
        }else{
            if(l->n)l->how[l->legs]|=AW_VR_LEG_OFFSET;
            l->begins[l->legs]=(unsigned short)l->n;
        }
        l->n+=n;l->legs++;
        here=dir>0?b:a;other=dir>0 && a.stretch!=b.stretch;
    }
    if(other){   /* the last place stands on a walk's leg of its own: on to it where this one did not end there */
        if(!spot_read(&r,&here,out+l->n))return AW_VR_PLACE_BAD;
        if(memcmp(out[l->n],out[l->n-1],sizeof(*out))){
            l->how[l->legs]=(unsigned char)(AW_VR_LEG_OFFSET|(here.flags&AW_VR_SWIM?AW_VR_LEG_SWIM:0));
            l->n++;
        }
    }
    l->begins[l->legs]=(unsigned short)(l->n-1);
    legs_sum(l);
    return l->n>1?AW_VR_OK:AW_VR_PLACE_BAD;
}
int AW_VRLegOf(const aw_vr_legs_t *l,int k){
    int j;
    for(j=0;j+1<l->legs && k>=l->begins[j+1];j++);
    return j;
}
int AW_VRLegsGone(const aw_vr_legs_t *l,int k,int *leg){
    int j=AW_VRLegOf(l,k),how=l->how[j]&~AW_VR_LEG_OFFSET,m;
    *leg=j;
    for(m=j;m<=j+1;m++)
        if((l->how[m]&AW_VR_LEG_OFFSET) && l->begins[m]==k+1){
            how=AW_VR_LEG_OFFSET|((how|l->how[m])&AW_VR_LEG_SWIM);
            if(l->dir<0 && m<l->legs)*leg=m;   /* a leg's way goes from its row's sample to the next row's: backwards the
                                                * few units between two walks come first in it */
            break;
        }
    return how;
}
void AW_VRLegsCut(aw_vr_legs_t *l,float (*out)[3],int k){
    int j=AW_VRLegOf(l,k),i;
    if(k<=0 || k>=l->n-1)return;
    memmove(out,out+k,(size_t)(l->n-k)*sizeof(*out));
    l->n-=k;l->from+=j*l->dir;l->legs-=j;
    for(i=0;i<=l->legs;i++)l->begins[i]=(unsigned short)(l->begins[i+j]>k?l->begins[i+j]-k:0);
    for(i=0;i<l->legs;i++){l->on[i]=l->on[i+j];l->how[i]=l->how[i+j];}
    l->how[i]=l->how[i+j];
    legs_sum(l);
}

/* ---- the way's names ---- */
/* a piece of STRETCH in the cell held, whichever: each names its route and its walk's two points */
static int piece_of(const cells_t *r,int stretch,aw_vs_piece_t *p){
    long at=0;
    while(AW_VSPieceNext(r->cells,r->c.bytes,&at,r->pair,r->c.cx,r->c.cy,p))if(p->stretch==stretch)return 1;
    return 0;
}
/* the stretch of the place row Q in the cells round it, the one held first: into N, 0 when it is in none of them */
static int stretch_known(cells_t *r,const aw_vr_place_t *q,aw_vr_names_t *n){
    int cx[AW_VS_ROUND],cy[AW_VS_ROUND],k,m;aw_vs_piece_t p;aw_vs_cell_t c;
    if(n->known && n->stretch==q->stretch)return 1;
    r->c=n->c;r->held=n->held;n->known=0;
    if(!(r->held && piece_of(r,q->stretch,&p))){
        m=AW_VSCellsRound(q->at,cx,cy);
        for(k=0;k<m;k++){
            if((n->held && cx[k]==n->c.cx && cy[k]==n->c.cy) ||
               AW_VSFindCell(r->s,r->base,r->pair,cx[k],cy[k],&c)<0 || c.bytes>AW_VS_READ_MAX)continue;
            if(AW_VSCellRead(r->s,r->base,r->pair,&c,r->cells)!=AW_VS_OK)return 0;
            r->c=c;
            if(piece_of(r,q->stretch,&p))break;
        }
        if(k==m)return 0;
    }
    n->c=r->c;n->held=n->known=1;n->stretch=q->stretch;n->route=p.route;n->from=p.from;n->to=p.to;
    return 1;
}
int AW_VRNamesNext(FILE *f,long base,const aw_vr_file_t *t,FILE *s,long sbase,const aw_vs_file_t *pair,
                   const aw_vr_run_t *runs,int nruns,unsigned char *cells,aw_vr_names_t *n,aw_vr_part_t *p){
    cells_t r;aw_vr_place_t a,b;aw_vr_part_t *g=&n->part;long end,low;int back,against,rows;
    memset(p,0,sizeof(*p));memset(&r,0,sizeof(r));
    r.s=s;r.base=sbase;r.pair=pair;r.cells=cells;
    if(!f || !s)return AW_VR_READ;
    for(rows=0;rows<AW_VR_LEGS;rows++){
        if(n->ends){                            /* where its last leg ends */
            if(!AW_VRPlaceRead(f,base,t,n->last,&a))return AW_VR_READ;
            if(!stretch_known(&r,&a,n))return AW_VR_PLACE_BAD;
            g->to=g->against?n->from:n->to;
            *p=*g;n->ends=n->gathered=0;
            return AW_VR_OK;
        }
        if(n->run>=nruns)return AW_VR_OK;
        end=runs[n->run].to;
        if(!n->begun){n->begun=1;n->k=runs[n->run].from;}
        if(n->k==end){
            if(n->gathered){n->ends=1;return AW_VR_MORE;}
            n->begun=0;
            if(++n->run>=nruns)return AW_VR_OK;
            if(!AW_VRPlaceRead(f,base,t,end,&a) || !AW_VRPlaceRead(f,base,t,runs[n->run].from,&b))return AW_VR_READ;
            p->kind=AW_VR_PART_JOIN;
            p->units=(float)sqrt((b.at[0]-a.at[0])*(b.at[0]-a.at[0])+(b.at[1]-a.at[1])*(b.at[1]-a.at[1]));
            return AW_VR_OK;
        }
        back=end<n->k;low=n->k-back;            /* the way from a row to the next is the lower's */
        if(!AW_VRPlaceRead(f,base,t,low,&a))return AW_VR_READ;
        against=((a.flags&AW_VR_BACK)!=0)!=back;
        if(n->gathered && g->against!=against){n->ends=1;return AW_VR_MORE;}
        if(!n->gathered){                       /* its first leg names the route: a run is on one (THE TABLE, a chain) */
            if(!stretch_known(&r,&a,n))return AW_VR_PLACE_BAD;
            memset(g,0,sizeof(*g));
            n->gathered=1;g->kind=AW_VR_PART_ROAD;g->route=n->route;g->from=against?n->to:n->from;g->against=against;
            rows=AW_VR_LEGS;                    /* a look a frame */
        }
        g->units+=(float)a.units;n->last=low;n->k+=back?-1:1;
    }
    return AW_VR_MORE;
}
