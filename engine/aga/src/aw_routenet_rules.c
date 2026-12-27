/* aw_routenet_rules.c: the validated stretches table's reader (aw_routenet.h; GOTO-VALIDATED-ROUTE-RECOVERY-77). Pure
 * apart from the FILE reads it is given: no engine state, natively tested (tests/aga_routenet_test.c). */
#include <math.h>
#include <string.h>
#include "aw_routenet.h"

static unsigned long be32(const unsigned char *p){
    return (unsigned long)p[0]<<24|(unsigned long)p[1]<<16|(unsigned long)p[2]<<8|(unsigned long)p[3];
}
static unsigned be16(const unsigned char *p){return (unsigned)p[0]<<8|p[1];}
static int sbe16(const unsigned char *p){unsigned v=be16(p);return v>=0x8000u?(int)v-0x10000:(int)v;}

const char *AW_VSWhy(int why){
    switch(why){
    case AW_VS_OK:return "read";
    case AW_VS_MISSING:return "not on this disk";
    case AW_VS_SHORT:return "shorter than its header";
    case AW_VS_NOT_A_TABLE:return "not a validated stretches table";
    case AW_VS_OLD:return "an older version of the table";
    case AW_VS_NEWER:return "a newer version of the table";
    case AW_VS_COUNTS:return "its counts are not those of a table";
    case AW_VS_SIZE:return "its size is not its parts' sum";
    case AW_VS_INDEX:return "its rows do not hash to the header's, or a route row is not one";
    case AW_VS_ORDER:return "its cell rows are out of order or do not follow each other";
    case AW_VS_CELL_BAD:return "a cell's bytes do not hash to its row";
    case AW_VS_PIECE_BAD:return "a cell holds a piece that is not a stretch's";
    case AW_VS_READ:return "it could not be read";
    }
    return "unknown";
}

unsigned long AW_VSHash(unsigned long h,const unsigned char *p,long n){
    long k;
    for(k=0;k<n;k++){h^=p[k];h=(h*16777619UL)&0xffffffffUL;}
    return h;
}
/* V in decimal at O, a minus sign when negative: its length */
static int put_long(char *o,long v){
    char d[24];int n=0,k=0;unsigned long u;
    if(v<0){o[k++]='-';u=(unsigned long)(-(v+1))+1UL;}
    else u=(unsigned long)v;
    do{d[n++]=(char)('0'+(int)(u%10UL));u/=10UL;}while(u);
    while(n)o[k++]=d[--n];
    return k;
}
unsigned long AW_VSPointLine(unsigned long h,const long at[3],long *bytes){
    char line[80];int n=0,k;
    for(k=0;k<3;k++){n+=put_long(line+n,at[k]);line[n++]=(char)(k<2?' ':'\n');}
    *bytes+=n;
    return AW_VSHash(h,(const unsigned char *)line,n);
}

int AW_VSHeader(const unsigned char *h,long size,aw_vs_file_t *t){
    unsigned long cells,routes,stretches,pieces,samples,want;unsigned version,spacing;
    if(size<AW_VS_HEADER)return AW_VS_SHORT;
    if(memcmp(h,AW_VS_MAGIC,4))return AW_VS_NOT_A_TABLE;
    version=be16(h+4);
    if(version<AW_VS_VERSION)return AW_VS_OLD;
    if(version>AW_VS_VERSION)return AW_VS_NEWER;
    spacing=be16(h+6);
    cells=be32(h+8);routes=be32(h+12);stretches=be32(h+16);pieces=be32(h+20);samples=be32(h+24);
    /* a cell, a route and a stretch at least (an empty table is none), each within its most; a piece in each cell,
     * a sample in each piece, a piece of each stretch; the counts before the size */
    if(!spacing || !cells || !routes || !stretches || cells>AW_VS_MAX_CELLS || routes>AW_VS_MAX_ROUTES ||
       stretches>AW_VS_MAX_STRETCHES || pieces>AW_VS_MAX_SAMPLES || samples>AW_VS_MAX_SAMPLES || pieces<cells ||
       samples<pieces || stretches>pieces)
        return AW_VS_COUNTS;
    want=AW_VS_HEADER+cells*AW_VS_CELL+routes*AW_VS_ROUTE+pieces*AW_VS_PIECE+samples*AW_VS_SAMPLE;
    if((unsigned long)size!=want)return AW_VS_SIZE;
    t->cells=(long)cells;t->routes=(long)routes;t->stretches=(long)stretches;t->pieces=(long)pieces;
    t->samples=(long)samples;t->spacing=(long)spacing;t->size=size;
    t->cells_at=AW_VS_HEADER;
    t->routes_at=t->cells_at+t->cells*AW_VS_CELL;
    t->pieces_at=t->routes_at+t->routes*AW_VS_ROUTE;
    t->index_hash=be32(h+28);
    return AW_VS_OK;
}

static void cell_of(const unsigned char *b,aw_vs_cell_t *c){
    c->cx=sbe16(b);c->cy=sbe16(b+2);c->at=(long)be32(b+4);c->bytes=(long)be32(b+8);c->hash=be32(b+12);
}
static int route_of(const unsigned char *b,aw_vs_route_t *r){
    int k,end=-1;
    for(k=0;k<AW_VS_NAME;k++)if(!b[k]){end=k;break;}
    if(end<1)return 0;   /* no name, or none ended within its AW_VS_NAME bytes */
    for(k=end;k<AW_VS_NAME;k++)if(b[k])return 0;   /* NUL-padded */
    memcpy(r->name,b,AW_VS_NAME);
    r->hash=be32(b+AW_VS_NAME);r->bytes=(long)be32(b+AW_VS_NAME+4);r->points=(int)be16(b+AW_VS_NAME+8);
    return r->points>=2 && be16(b+AW_VS_NAME+10)==0;
}
static int cell_order(int ax,int ay,int bx,int by){
    if(ax!=bx)return ax<bx?-1:1;
    if(ay!=by)return ay<by?-1:1;
    return 0;
}

int AW_VSOpen(FILE *f,long base,long size,aw_vs_file_t *t){
    unsigned char h[AW_VS_HEADER],b[AW_VS_ROUTE];unsigned long hash=2166136261UL;long k,next;int why;
    aw_vs_cell_t c,last;aw_vs_route_t r;
    memset(t,0,sizeof(*t));memset(&last,0,sizeof(last));
    if(!f)return AW_VS_MISSING;
    if(size<AW_VS_HEADER)return AW_VS_SHORT;
    if(fseek(f,base,SEEK_SET) || fread(h,1,AW_VS_HEADER,f)!=AW_VS_HEADER)return AW_VS_READ;
    if((why=AW_VSHeader(h,size,t))!=AW_VS_OK){memset(t,0,sizeof(*t));return why;}
    /* the cell rows: their hash, their order, their blocks following each other to the file's end */
    next=t->pieces_at;
    for(k=0;k<t->cells;k++){
        if(fread(b,1,AW_VS_CELL,f)!=AW_VS_CELL){memset(t,0,sizeof(*t));return AW_VS_READ;}
        hash=AW_VSHash(hash,b,AW_VS_CELL);
        cell_of(b,&c);
        if((k && cell_order(last.cx,last.cy,c.cx,c.cy)>=0) || c.at!=next ||
           c.bytes<AW_VS_PIECE+AW_VS_SAMPLE || c.bytes>size-next){
            memset(t,0,sizeof(*t));return AW_VS_ORDER;
        }
        next+=c.bytes;last=c;
    }
    if(next!=size){memset(t,0,sizeof(*t));return AW_VS_ORDER;}
    for(k=0;k<t->routes;k++){
        if(fread(b,1,AW_VS_ROUTE,f)!=AW_VS_ROUTE){memset(t,0,sizeof(*t));return AW_VS_READ;}
        hash=AW_VSHash(hash,b,AW_VS_ROUTE);
        if(!route_of(b,&r)){memset(t,0,sizeof(*t));return AW_VS_INDEX;}
    }
    if(hash!=t->index_hash){memset(t,0,sizeof(*t));return AW_VS_INDEX;}
    return AW_VS_OK;
}

int AW_VSCellRow(FILE *f,long base,const aw_vs_file_t *t,long k,aw_vs_cell_t *c){
    unsigned char b[AW_VS_CELL];
    if(!f || k<0 || k>=t->cells || fseek(f,base+t->cells_at+k*AW_VS_CELL,SEEK_SET) || fread(b,1,AW_VS_CELL,f)!=AW_VS_CELL)
        return 0;
    cell_of(b,c);
    return c->at>=t->pieces_at && c->bytes>0 && c->at+c->bytes<=t->size;
}
int AW_VSRouteRow(FILE *f,long base,const aw_vs_file_t *t,long k,aw_vs_route_t *r){
    unsigned char b[AW_VS_ROUTE];
    if(!f || k<0 || k>=t->routes || fseek(f,base+t->routes_at+k*AW_VS_ROUTE,SEEK_SET) ||
       fread(b,1,AW_VS_ROUTE,f)!=AW_VS_ROUTE)
        return 0;
    return route_of(b,r);
}
long AW_VSFindCell(FILE *f,long base,const aw_vs_file_t *t,int cx,int cy,aw_vs_cell_t *c){
    long lo=0,hi=t->cells-1,mid;int o;
    while(lo<=hi){
        mid=lo+(hi-lo)/2;
        if(!AW_VSCellRow(f,base,t,mid,c))return -1;
        o=cell_order(c->cx,c->cy,cx,cy);
        if(!o)return mid;
        if(o<0)lo=mid+1;else hi=mid-1;
    }
    return -1;
}

/* the piece at AT of BLOCK: its head read and checked against the table and the cell; 0 when it is not a piece */
static int piece_at(const unsigned char *block,long bytes,long at,const aw_vs_file_t *t,int cx,int cy,
                    aw_vs_piece_t *p){
    const unsigned char *h=block+at;int k,x,y;
    if(at<0 || bytes-at<AW_VS_PIECE)return 0;
    p->route=(int)be16(h);p->from=(int)be16(h+2);p->to=(int)be16(h+4);p->stretch=(int)be16(h+6);
    p->first=(int)be16(h+8);p->count=(int)be16(h+10);p->total=(int)be16(h+12);p->flags=h[14];
    p->cx=cx;p->cy=cy;p->samples=h+AW_VS_PIECE;
    if(p->route>=t->routes || p->stretch>=t->stretches || p->from<1 || p->to<1 || h[15] ||
       (p->flags&~AW_VS_FLAGS) || p->count<1 || p->first+p->count>p->total)
        return 0;
    /* one point a step: forward, or back when the walk ran the route reversed (the flag says which) */
    if((p->flags&AW_VS_REVERSE)?p->to!=p->from-1:p->to!=p->from+1)return 0;
    if((long)p->count*AW_VS_SAMPLE>bytes-at-AW_VS_PIECE)return 0;
    for(k=0;k<p->count;k++){
        x=sbe16(p->samples+k*AW_VS_SAMPLE);y=sbe16(p->samples+k*AW_VS_SAMPLE+2);
        if(x<0 || x>=AW_VS_CELL_SIDE || y<0 || y>=AW_VS_CELL_SIDE)return 0;
    }
    return 1;
}
int AW_VSBlockCheck(const unsigned char *block,long bytes,const aw_vs_file_t *t,int cx,int cy){
    long at=0;aw_vs_piece_t p;
    if(bytes<AW_VS_PIECE+AW_VS_SAMPLE)return AW_VS_PIECE_BAD;
    while(at<bytes){
        if(!piece_at(block,bytes,at,t,cx,cy,&p))return AW_VS_PIECE_BAD;
        at+=AW_VS_PIECE+(long)p.count*AW_VS_SAMPLE;
    }
    return at==bytes?AW_VS_OK:AW_VS_PIECE_BAD;
}
int AW_VSCellRead(FILE *f,long base,const aw_vs_file_t *t,const aw_vs_cell_t *c,unsigned char *out){
    long at=0;aw_vs_piece_t p;aw_vs_route_t r;int why;
    if(!f || c->at<t->pieces_at || c->bytes<=0 || c->at+c->bytes>t->size)return AW_VS_READ;
    if(fseek(f,base+c->at,SEEK_SET) || fread(out,1,(size_t)c->bytes,f)!=(size_t)c->bytes)return AW_VS_READ;
    if(AW_VSHash(AW_VS_HASH0,out,c->bytes)!=c->hash)return AW_VS_CELL_BAD;
    if((why=AW_VSBlockCheck(out,c->bytes,t,c->cx,c->cy))!=AW_VS_OK)return why;
    /* every piece's two points are its route's (the route rows were checked at the opening) */
    while(AW_VSPieceNext(out,c->bytes,&at,t,c->cx,c->cy,&p)){
        if(!AW_VSRouteRow(f,base,t,p.route,&r))return AW_VS_READ;
        if(!AW_VSPieceFits(&p,&r))return AW_VS_PIECE_BAD;
    }
    return AW_VS_OK;
}
int AW_VSPieceNext(const unsigned char *block,long bytes,long *at,const aw_vs_file_t *t,int cx,int cy,aw_vs_piece_t *p){
    if(*at>=bytes || !piece_at(block,bytes,*at,t,cx,cy,p))return 0;
    *at+=AW_VS_PIECE+(long)p->count*AW_VS_SAMPLE;
    return 1;
}
int AW_VSPieceFits(const aw_vs_piece_t *p,const aw_vs_route_t *r){
    return p->from<=r->points && p->to<=r->points;
}
void AW_VSSample(const aw_vs_piece_t *p,int i,float out[3]){
    const unsigned char *s=p->samples+(long)i*AW_VS_SAMPLE;
    out[0]=(float)((long)p->cx*AW_VS_CELL_SIDE+sbe16(s));
    out[1]=(float)((long)p->cy*AW_VS_CELL_SIDE+sbe16(s+2));
    out[2]=(float)sbe16(s+4);
}

/* ---- the recovery's rules ---- */
float AW_VSRung(int k){
    static const float rung[AW_VS_RUNGS]={256,512,1024,2048,8192};
    return rung[k<0?0:k>=AW_VS_RUNGS?AW_VS_RUNGS-1:k];
}
const char *AW_VSLostWords(int lost){
    switch(lost){
    case AW_VS_LOST_NONE:return "ranked";
    case AW_VS_LOST_FLOOR:return "another floor";
    case AW_VS_LOST_NO_EXIT:return "leads no nearer to the point owed";
    case AW_VS_LOST_TRIED:return "its stretch tried already for this point";
    case AW_VS_LOST_FIGHT:return "near a fighter";
    case AW_VS_LOST_RANK:return "dearer than the ones ranked";
    case AW_VS_LOST_LONG:return "a stretch longer than a follow walks";
    }
    return "unknown";
}
static float flat_d(const float *a,const float *b){
    float dx=a[0]-b[0],dy=a[1]-b[1];
    return (float)sqrt(dx*dx+dy*dy);
}
static float dist_d(const float *a,const float *b){
    float dx=a[0]-b[0],dy=a[1]-b[1],dz=a[2]-b[2];
    return (float)sqrt(dx*dx+dy*dy+dz*dz);
}
/* 1 when stretch S has a piece in the cells read before the one at HERE of cell C (it is weighed there) */
static int weighed_before(const aw_vs_loaded_t *cells,int c,long here,const aw_vs_file_t *t,int s){
    int k;long at;aw_vs_piece_t p;
    for(k=0;k<=c;k++){
        at=0;
        while((k<c || at<here) && AW_VSPieceNext(cells[k].block,cells[k].bytes,&at,t,cells[k].cx,cells[k].cy,&p))
            if(p.stretch==s)return 1;
    }
    return 0;
}
/* the samples of stretch S in the cells read into G by their index along it (on: read), HEAD its first piece: 1; 0
 * none; -1 a stretch of more than AW_VS_FOLLOW_MAX samples (not weighed). A piece that names another route, points,
 * flags or total than the stretch's first is not its (left out) */
static int gather(const aw_vs_loaded_t *cells,int ncells,const aw_vs_file_t *t,int s,aw_vs_gather_t *g,
                  aw_vs_piece_t *head){
    int c,k,any=0;long at;aw_vs_piece_t p;
    for(c=0;c<ncells;c++){
        at=0;
        while(AW_VSPieceNext(cells[c].block,cells[c].bytes,&at,t,cells[c].cx,cells[c].cy,&p)){
            if(p.stretch!=s)continue;
            if(!any){
                *head=p;any=1;
                if(p.total>AW_VS_FOLLOW_MAX)return -1;
                for(k=0;k<p.total;k++)g[k].on=0;
            }
            if(p.route!=head->route || p.from!=head->from || p.to!=head->to || p.total!=head->total ||
               (p.flags&AW_VS_REVERSE)!=(head->flags&AW_VS_REVERSE))
                continue;
            for(k=0;k<p.count;k++){AW_VSSample(&p,k,g[p.first+k].at);g[p.first+k].on=1;}
        }
    }
    return any;
}
static int near_fighter(const aw_vs_ask_t *a,const float *at){
    int k;
    for(k=0;k<a->nfighters;k++)if(flat_d(at,a->fighters[k])<AW_VS_FIGHT_NEAR)return 1;
    return 0;
}
static int tried(const aw_vs_ask_t *a,int s){
    int k;
    for(k=0;k<a->ntried;k++)if(a->tried[k]==s)return 1;
    return 0;
}
/* A before B: the cheaper, then the lower stretch, then the earlier entry */
static int before(const aw_vs_entry_t *a,const aw_vs_entry_t *b){
    if(a->cost!=b->cost)return a->cost<b->cost;
    if(a->stretch!=b->stretch)return a->stretch<b->stretch;
    return a->entry<b->entry;
}
/* E kept among the N of LIST (MAX at most) in order by BEFORE (by nearness when NEAR): 1 when kept */
static int keep(aw_vs_entry_t *list,int *n,int max,const aw_vs_entry_t *e,int by_near){
    int k=*n;
    while(k>0 && (by_near?e->to_entry<list[k-1].to_entry:before(e,&list[k-1])))k--;
    if(k>=max)return 0;
    if(*n<max)(*n)++;
    memmove(list+k+1,list+k,(size_t)(*n-1-k)*sizeof(*list));
    list[k]=*e;
    return 1;
}
int AW_VSConsult(const aw_vs_loaded_t *cells,int ncells,const aw_vs_file_t *t,const aw_vs_ask_t *ask,
                 aw_vs_gather_t *g,aw_vs_entry_t *out,aw_vs_entry_t *lost,int *nlost){
    int c,k,h,n=0,got,lose,why;long at,here;aw_vs_piece_t p,head;aw_vs_entry_t e,best,miss,dropped;
    float left=dist_d(ask->player,ask->owed),flat,along,d;
    *nlost=0;memset(&dropped,0,sizeof(dropped));
    for(c=0;c<ncells;c++){
        at=0;
        for(;;){
            here=at;
            if(!AW_VSPieceNext(cells[c].block,cells[c].bytes,&at,t,cells[c].cx,cells[c].cy,&p))break;
            if(weighed_before(cells,c,here,t,p.stretch))continue;
            memset(&best,0,sizeof(best));best.lost=-1;
            memset(&miss,0,sizeof(miss));miss.lost=-1;
            if((got=gather(cells,ncells,t,p.stretch,g,&head))<0){
                /* too long to weigh: said at its piece's first sample, when that is within the radius */
                memset(&e,0,sizeof(e));
                e.stretch=p.stretch;e.route=p.route;e.from=p.from;e.to=p.to;e.flags=p.flags;e.total=p.total;
                AW_VSSample(&p,0,e.at);e.to_entry=dist_d(ask->player,e.at);e.lost=AW_VS_LOST_LONG;
                if(flat_d(ask->player,e.at)<=ask->radius)keep(lost,nlost,AW_VS_LOST_KEPT,&e,1);
                continue;
            }
            if(!got)continue;
            for(k=0;k+1<head.total;k++){
                if(!g[k].on || !g[k+1].on)continue;   /* an entry leads on along its stretch */
                flat=flat_d(ask->player,g[k].at);
                if(flat>ask->radius)continue;
                memset(&e,0,sizeof(e));
                e.stretch=head.stretch;e.route=head.route;e.from=head.from;e.to=head.to;e.flags=head.flags;
                e.total=head.total;e.entry=k;
                memcpy(e.at,g[k].at,sizeof(e.at));
                e.to_entry=dist_d(ask->player,g[k].at);
                /* the exit: the sample after it, along the same run of samples read, nearest the point owed */
                along=0;e.exit=-1;
                for(h=k+1;h<head.total && g[h].on;h++){
                    along+=dist_d(g[h-1].at,g[h].at);d=dist_d(g[h].at,ask->owed);
                    if(e.exit<0 || d<e.from_exit){e.exit=h;e.from_exit=d;e.along=along;}
                }
                memcpy(e.out,g[e.exit].at,sizeof(e.out));
                e.cost=e.to_entry+e.along+e.from_exit;
                why=AW_VS_LOST_NONE;
                if(tried(ask,e.stretch))why=AW_VS_LOST_TRIED;
                else if(fabs(g[k].at[2]-ask->player[2])>AW_VS_FLOOR_DZ+AW_VS_FLOOR_SLOPE*flat)why=AW_VS_LOST_FLOOR;
                else if(!(e.from_exit<=AW_VS_EXIT_NEAR || e.from_exit<left))why=AW_VS_LOST_NO_EXIT;
                else if(near_fighter(ask,e.at) || near_fighter(ask,e.out))why=AW_VS_LOST_FIGHT;
                e.lost=why;
                if(why==AW_VS_LOST_NONE){if(best.lost<0 || before(&e,&best))best=e;}
                else if(miss.lost<0 || e.to_entry<miss.to_entry)miss=e;
            }
            if(best.lost<0){if(miss.lost>0)keep(lost,nlost,AW_VS_LOST_KEPT,&miss,1);continue;}
            /* ranked, or dearer than the AW_VS_RANKED ranked (then the one it pushes out is said lost) */
            lose=n==AW_VS_RANKED;
            if(lose)dropped=out[n-1];
            if(!keep(out,&n,AW_VS_RANKED,&best,0)){best.lost=AW_VS_LOST_RANK;keep(lost,nlost,AW_VS_LOST_KEPT,&best,1);}
            else if(lose){dropped.lost=AW_VS_LOST_RANK;keep(lost,nlost,AW_VS_LOST_KEPT,&dropped,1);}
        }
    }
    return n;
}
int AW_VSFollowSamples(const aw_vs_loaded_t *cells,int ncells,const aw_vs_file_t *t,const aw_vs_entry_t *e,
                       aw_vs_gather_t *g,float (*out)[3]){
    aw_vs_piece_t head;int k;
    if(e->entry<0 || e->exit<=e->entry || e->exit-e->entry+1>AW_VS_FOLLOW_MAX)return 0;
    if(gather(cells,ncells,t,e->stretch,g,&head)<=0 || e->exit>=head.total)return 0;
    for(k=e->entry;k<=e->exit;k++)if(!g[k].on)return 0;
    /* in order, each moved down: OUT[i] ends before G[i + 1] starts, so OUT may lie over G (aw_vs_work_t) */
    for(k=e->entry;k<=e->exit;k++)memmove(out[k-e->entry],g[k].at,sizeof(out[0]));
    return e->exit-e->entry+1;
}
int AW_VSCellsRound(const float p[3],int *cx,int *cy){
    int x=(int)floor(p[0]/AW_VS_CELL_SIDE),y=(int)floor(p[1]/AW_VS_CELL_SIDE),n=0,dx,dy,k,j,tx,ty;float d[AW_VS_ROUND],
        here,ex,ey,td;
    for(dx=-1;dx<=1;dx++)for(dy=-1;dy<=1;dy++){
        /* his distance on the level to the cell's square (0 inside it) */
        float lo_x=(float)(x+dx)*AW_VS_CELL_SIDE,lo_y=(float)(y+dy)*AW_VS_CELL_SIDE;
        ex=p[0]<lo_x?lo_x-p[0]:p[0]>lo_x+AW_VS_CELL_SIDE?p[0]-lo_x-AW_VS_CELL_SIDE:0;
        ey=p[1]<lo_y?lo_y-p[1]:p[1]>lo_y+AW_VS_CELL_SIDE?p[1]-lo_y-AW_VS_CELL_SIDE:0;
        here=(dx||dy)?(float)sqrt(ex*ex+ey*ey):-1;   /* his own cell first */
        cx[n]=x+dx;cy[n]=y+dy;d[n]=here;n++;
    }
    for(k=1;k<n;k++)for(j=k;j>0 && (d[j]<d[j-1] || (d[j]==d[j-1] && (cx[j]<cx[j-1] ||
                                                                      (cx[j]==cx[j-1] && cy[j]<cy[j-1]))));j--){
        tx=cx[j];cx[j]=cx[j-1];cx[j-1]=tx;ty=cy[j];cy[j]=cy[j-1];cy[j-1]=ty;td=d[j];d[j]=d[j-1];d[j-1]=td;
    }
    return n;
}
int AW_VSJoin(float flat,float dz,float reach,float dz_most,int standing,int swimming,int swim_ok,int next_open){
    if(!(flat<=reach))return AW_VS_JOIN_FAR;
    if(!(fabs(dz)<=dz_most))return AW_VS_JOIN_FLOOR;
    if(swimming && !swim_ok)return AW_VS_JOIN_SWIMMING;
    if(!standing && !(swimming && swim_ok))return AW_VS_JOIN_NOT_STANDING;
    if(!next_open)return AW_VS_JOIN_SHUT;
    return AW_VS_JOIN_OK;
}
const char *AW_VSJoinWords(int why){
    switch(why){
    case AW_VS_JOIN_OK:return "joined";
    case AW_VS_JOIN_FAR:return "not within a route point's reach of the entry on the level";
    case AW_VS_JOIN_FLOOR:return "not on the stretch's floor";
    case AW_VS_JOIN_NOT_STANDING:return "not standing on the ground";
    case AW_VS_JOIN_SWIMMING:return "in the water where the stretch was walked";
    case AW_VS_JOIN_SHUT:return "the first step on along the stretch is shut";
    }
    return "unknown";
}
int AW_VSFightHold(int fighting,int down,double held,float nearest){
    if(!fighting && !down)return AW_VS_HOLD_GO;
    if(held<AW_VS_FIGHT_WAIT)return AW_VS_HOLD_WAIT;
    if(!down && (nearest<0 || nearest>=AW_VS_FIGHT_CLEAR))return AW_VS_HOLD_AVOID;
    return AW_VS_HOLD_STOP;
}
