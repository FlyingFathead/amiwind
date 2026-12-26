/* SPDX-License-Identifier: GPL-2.0-or-later
 * The console-font list box's rules (aw_listbox.h): search, filter, selection and scrolling. No engine
 * dependencies; host-tested by tests/aga_listbox_test.c.
 */
#include <math.h>
#include <string.h>
#include "aw_listbox.h"
#include "aw_look.h"   /* AW_TpPitch: the player's look range (PLAYER-LOOK-RANGE-ORIGINAL-76) */

static int fold(int c) {
    if(c>='A' && c<='Z')return c-'A'+'a';
    if((c>='a' && c<='z') || (c>='0' && c<='9'))return c;
    if(c>=0xC0 && c<=0xFF)return c;          /* Latin-1 letters kept as they are */
    return 0;                                /* spaces and punctuation do not count */
}
int AW_ListBoxMatches(const char *label,const char *search) {
    char want[AW_LISTBOX_SEARCH+1];int n=0,i,j,c;
    if(!search)return 1;
    for(i=0;search[i] && n<AW_LISTBOX_SEARCH;i++)if((c=fold((unsigned char)search[i]))!=0)want[n++]=(char)c;
    if(!n)return 1;
    if(!label)return 0;
    for(i=0;label[i];i++){
        const char *p=label+i;int k=0;
        if(!fold((unsigned char)*p))continue;
        for(j=0;p[j] && k<n;j++){
            c=fold((unsigned char)p[j]);
            if(!c)continue;
            if(c!=(unsigned char)want[k])break;
            k++;
        }
        if(k==n)return 1;
    }
    return 0;
}
int AW_ListBoxNames(const char *label,const char *text) {
    int end,i=0,j=0,a,b,any=0;
    if(!label || !text)return 0;
    end=(int)strlen(label);
    /* the trailing " (...)" parts: "Mournhold, Royal Palace: Reception Area (Tribunal) (interior)" names the room */
    while(end>2 && label[end-1]==')'){
        int k=end-2;
        while(k>0 && label[k]!='(')k--;
        if(k<2 || label[k]!='(' || label[k-1]!=' ')break;
        end=k-1;
    }
    for(;;){
        while(i<end && !fold((unsigned char)label[i]))i++;
        while(text[j] && !fold((unsigned char)text[j]))j++;
        a=i<end?fold((unsigned char)label[i]):0;
        b=text[j]?fold((unsigned char)text[j]):0;
        if(a!=b)return 0;
        if(!a)return any;
        any=1;i++;j++;
    }
}
int AW_ListBoxNamesAfterLand(const char *label,const char *text) {
    const char *comma=label?strchr(label,','):NULL;
    return comma && AW_ListBoxNames(comma+1,text);
}
static void keep_visible(aw_listbox_t *b) {
    int range;
    if(b->visible<1)b->visible=1;
    if(b->selection>=b->shown_count)b->selection=b->shown_count-1;
    if(b->selection<0)b->selection=0;
    if(b->selection<b->top)b->top=b->selection;
    if(b->selection>=b->top+b->visible)b->top=b->selection-b->visible+1;
    range=b->shown_count-b->visible;if(range<0)range=0;
    if(b->top>range)b->top=range;
    if(b->top<0)b->top=0;
}
void AW_ListBoxFilter(aw_listbox_t *b) {
    int i,keep=AW_ListBoxSelected(b);
    b->shown_count=0;
    for(i=0;i<b->count;i++){
        /* a row of no button's category is never shown (dbg tp: a place not in this build yet,
         * DBG-TP-ALL-NAMED-PLACES-68); with a button chosen, only that button's rows */
        if(b->category){
            int c=b->category(b->ctx,i);
            if(c>=b->categories || (b->chosen>0 && c!=b->chosen))continue;
        }
        if(b->filter && b->filtered>0 && b->filter(b->ctx,i)!=b->filtered)continue;
        if(AW_ListBoxMatches(b->label?b->label(b->ctx,i):"",b->search))b->shown[b->shown_count++]=i;
    }
    /* the same row stays selected while it is still shown, else the first match */
    b->selection=0;
    for(i=0;i<b->shown_count;i++)if(b->shown[i]==keep){b->selection=i;break;}
    if(b->search[0] && (keep<0 || b->selection==0))b->top=0;
    keep_visible(b);
}
void AW_ListBoxReset(aw_listbox_t *b,int count,aw_listbox_label_t label,void *ctx,int *shown,int visible) {
    memset(b,0,sizeof(*b));
    b->count=count<0?0:count;b->label=label;b->ctx=ctx;b->shown=shown;b->visible=visible<1?1:visible;
    b->selection=-1;
    if(shown)AW_ListBoxFilter(b);
}
void AW_ListBoxCategories(aw_listbox_t *b,aw_listbox_category_t category,int count) {
    if(count>AW_LISTBOX_CATEGORIES)count=AW_LISTBOX_CATEGORIES;
    b->category=count>1?category:NULL;b->categories=b->category?count:0;b->chosen=0;
    if(b->shown)AW_ListBoxFilter(b);
}
void AW_ListBoxChoose(aw_listbox_t *b,int n) {
    if(!b->category || n<0 || n>=b->categories || n==b->chosen)return;
    b->chosen=n;b->top=0;
    if(b->shown)AW_ListBoxFilter(b);
}
void AW_ListBoxFilters(aw_listbox_t *b,aw_listbox_category_t filter,int count) {
    if(count>AW_LISTBOX_FILTERS)count=AW_LISTBOX_FILTERS;
    b->filter=count>0?filter:NULL;b->filters=b->filter?count:0;b->filtered=0;
    if(b->shown)AW_ListBoxFilter(b);
}
void AW_ListBoxFilterChoose(aw_listbox_t *b,int n) {
    if(!b->filter || n<0 || n>b->filters)return;
    b->filtered=n==b->filtered?0:n;b->top=0;   /* the one on again: off, every row */
    if(b->shown)AW_ListBoxFilter(b);
}
int AW_ListBoxSelected(const aw_listbox_t *b) {
    if(!b->shown || b->selection<0 || b->selection>=b->shown_count)return -1;
    return b->shown[b->selection];
}
int AW_ListBoxType(aw_listbox_t *b,int c) {
    int n=(int)strlen(b->search);
    if(c<32 || c>126)return 0;
    if(n>=AW_LISTBOX_SEARCH || (c==' ' && (!n || b->search[n-1]==' ')))return 1;
    b->search[n]=(char)c;b->search[n+1]=0;
    AW_ListBoxFilter(b);
    return 1;
}
int AW_ListBoxKey(aw_listbox_t *b,int key) {
    int n;
    switch(key){
    case AW_LBKEY_UP:b->selection--;break;
    case AW_LBKEY_DOWN:b->selection++;break;
    case AW_LBKEY_PAGEUP:b->selection-=b->visible;break;
    case AW_LBKEY_PAGEDOWN:b->selection+=b->visible;break;
    case AW_LBKEY_HOME:b->selection=0;break;
    case AW_LBKEY_END:b->selection=b->shown_count-1;break;
    case AW_LBKEY_BACKSPACE:
        n=(int)strlen(b->search);
        if(n){b->search[n-1]=0;AW_ListBoxFilter(b);}
        return AW_LB_NONE;
    case AW_LBKEY_CHOOSE:return AW_ListBoxSelected(b)>=0?AW_LB_CHOSEN:AW_LB_NONE;
    case AW_LBKEY_CLOSE:return AW_LB_CLOSED;
    case AW_LBKEY_LEFT:
        if(b->categories)AW_ListBoxChoose(b,(b->chosen+b->categories-1)%b->categories);
        return AW_LB_NONE;
    case AW_LBKEY_RIGHT:
        if(b->categories)AW_ListBoxChoose(b,(b->chosen+1)%b->categories);
        return AW_LB_NONE;
    /* the filter row: none, the first, ..., the last, none again (and back the other way); none is the one on chosen
     * again */
    case AW_LBKEY_FILTER_PREV:
        if(b->filters)AW_ListBoxFilterChoose(b,(n=(b->filtered+b->filters)%(b->filters+1))!=0?n:b->filtered);
        return AW_LB_NONE;
    case AW_LBKEY_FILTER_NEXT:
        if(b->filters)AW_ListBoxFilterChoose(b,(n=(b->filtered+1)%(b->filters+1))!=0?n:b->filtered);
        return AW_LB_NONE;
    default:return AW_LB_NONE;
    }
    keep_visible(b);
    return AW_LB_NONE;
}
int AW_ListBoxClick(aw_listbox_t *b,int line) {
    if(line<0 || line>=b->visible || b->top+line>=b->shown_count)return AW_LB_NONE;
    b->selection=b->top+line;keep_visible(b);
    return AW_LB_CHOSEN;
}
void AW_ListBoxScroll(aw_listbox_t *b,int top) {
    int range=b->shown_count-b->visible;
    if(range<0)range=0;
    if(top>range)top=range;
    if(top<0)top=0;
    b->top=top;
    if(b->selection<top)b->selection=top;
    if(b->selection>=top+b->visible)b->selection=top+b->visible-1;
    if(b->selection>=b->shown_count)b->selection=b->shown_count-1;
    if(b->selection<0)b->selection=0;
}
void AW_ListBoxSetVisible(aw_listbox_t *b,int visible) {b->visible=visible<1?1:visible;keep_visible(b);}
/* DBG-SCRIPT-MENU-PLAYTHROUGH-76 (aw_listbox.h): the search as typed, the row the box opens on, the box's place */
void AW_ListBoxSearch(aw_listbox_t *b,const char *text) {
    int n=0,c;   /* AW_ListBoxType's rules, the rows filtered once */
    for(;text && *text && n<AW_LISTBOX_SEARCH;text++){
        c=(unsigned char)*text;
        if(c<32 || c>126 || (c==' ' && (!n || b->search[n-1]==' ')))continue;
        b->search[n++]=(char)c;
    }
    b->search[n]=0;
    AW_ListBoxFilter(b);
}
int AW_ListBoxSelectRow(aw_listbox_t *b,int row) {
    int i;
    for(i=0;i<b->shown_count;i++)
        if(b->shown[i]==row){b->selection=i;b->top=i-b->visible/2;keep_visible(b);return 1;}
    return 0;
}
void AW_ListBoxFrame(int wide,int *x,int *w) {
    *x=wide?AW_LISTBOX_WIDE_X:AW_LISTBOX_X;
    *w=wide?AW_LISTBOX_WIDE_W:AW_LISTBOX_W;
}

/* --- the settlements table (AWTP1, aw_listbox.h) --- */
static unsigned long be32(const unsigned char *p) {
    return ((unsigned long)p[0]<<24)|((unsigned long)p[1]<<16)|((unsigned long)p[2]<<8)|(unsigned long)p[3];
}
static long signed32(const unsigned char *p) {
    unsigned long v=be32(p);
    return v&0x80000000ul?-(long)((~v&0xFFFFFFFFul)+1ul):(long)v;
}
long AW_TpPlacesRows(const unsigned char *data,long size) {
    unsigned long rows;
    if(!data || size<AW_TP_HEADER || memcmp(data,"AWTP",4))return -1;
    if(data[4]!=0 || data[6]!=0 || !((data[5]==1 && data[7]==AW_TP_ROW) || (data[5]==2 && data[7]==AW_TP_ROW2) ||
                                     (data[5]==3 && data[7]==AW_TP_ROW3)))return -1;
    rows=be32(data+8);
    if(rows>65535ul || (long)(AW_TP_HEADER+rows*data[7])!=size)return -1;
    return (long)rows;
}
void AW_TpPlacesRow(const unsigned char *data,long i,aw_tp_place_t *p) {
    int v2=data[5]>=2,v3=data[5]==3,name=v2?AW_TP_NAME:AW_TP_NAME1;
    const unsigned char *r=data+AW_TP_HEADER+i*(long)data[7];
    memset(p,0,sizeof(*p));
    memcpy(p->name,r,(size_t)name);p->name[name-1]=0;
    r+=name;
    p->x=signed32(r);p->y=signed32(r+4);p->z=signed32(r+8);
    p->flags=r[12];p->cells=r[13];
    if(v2){memcpy(p->map,r+16,AW_TP_MAP);p->map[AW_TP_MAP-1]=0;}
    else p->flags&=~AW_TP_ROOM;
    if(v3){memcpy(p->id,r+16+AW_TP_MAP,AW_TP_ID);p->id[AW_TP_ID-1]=0;}
    else p->flags&=~(AW_TP_BEING|AW_TP_NEAREST);
}
int AW_TpPlacesCategory(int flags) {
    if(flags&AW_TP_ABSENT)return AW_TP_CAT_UNBUILT;
    if(flags&AW_TP_BEING)return AW_TP_CAT_BEING;
    if(flags&AW_TP_ROOM)return AW_TP_CAT_INTERIOR;
    return AW_TP_CAT_EXTERIOR;
}
/* a record id field (NUL-padded, at most AW_TP_ID bytes) against ID, ASCII case ignored, every character counted */
static int same_id(const unsigned char *field,const char *id) {
    int i,a,b;
    for(i=0;i<AW_TP_ID;i++){
        a=field[i];b=(unsigned char)id[i];
        if(a>='A' && a<='Z')a+='a'-'A';
        if(b>='A' && b<='Z')b+='a'-'A';
        if(a!=b)return 0;
        if(!a)return 1;
    }
    return 0;                                /* ID longer than the field holds */
}
long AW_TpPlacesBeingRow(FILE *f,long base,long size,const char *id,aw_tp_place_t *p) {
    unsigned char one[AW_TP_HEADER+AW_TP_ROW3],*r=one+AW_TP_HEADER;long i,rows;
    if(!f || !id || !*id || !p || fseek(f,base,SEEK_SET) || fread(one,1,AW_TP_HEADER,f)!=AW_TP_HEADER)return -1;
    if(memcmp(one,"AWTP",4) || one[4] || one[5]!=3 || one[6] || one[7]!=AW_TP_ROW3)return -1;
    rows=(long)be32(one+8);
    if(rows>65535L || AW_TP_HEADER+rows*(long)AW_TP_ROW3!=size)return -1;
    one[8]=one[9]=one[10]=0;one[11]=1;      /* each row read into a one-row table, read as AW_TpPlacesRow reads it */
    for(i=0;i<rows;i++){
        if(fread(r,1,AW_TP_ROW3,f)!=AW_TP_ROW3)return -1;
        /* the flags after the name and the three points; the id after the map */
        if((r[AW_TP_NAME+12]&(AW_TP_BEING|AW_TP_NEAREST))!=AW_TP_BEING ||
           !same_id(r+AW_TP_NAME+16+AW_TP_MAP,id))continue;
        AW_TpPlacesRow(one,0,p);
        return i;
    }
    return -1;
}
/* --- the names list (aw_listbox.h AW_TpNames*) --- */
#ifndef AW_TP_ALLOC
#include <stdlib.h>
#include "aw_tryalloc.h"
#define AW_TP_ALLOC(n) AW_TryMalloc(n)
#define AW_TP_FREE(p) free(p)
#else
/* a test's own allocator (tests/aga_tpnames_test.c: the heap test) */
void *AW_TP_ALLOC(unsigned long size);
void AW_TP_FREE(void *block);
#endif
static int names_chunk(aw_tp_names_t *n,long at) {
    long want=n->bytes-at;
    if(want>AW_TPN_CHUNK)want=AW_TPN_CHUNK;
    if(want<2 || fseek(n->file,n->base+AW_TPN_HEADER+at,SEEK_SET))return 0;
    if((long)fread(n->chunk,1,(size_t)want,n->file)!=want)return 0;
    n->chunk_at=at;n->chunk_len=want;
    return 1;
}
/* row bytes at offset AT (category, length, label), whole or through the chunk */
static const unsigned char *names_row(aw_tp_names_t *n,long at) {
    const unsigned char *r;
    if(at<0 || at+2>n->bytes)return NULL;
    if(n->names)r=n->names+at;
    else {
        if(at<n->chunk_at || at+2>n->chunk_at+n->chunk_len ||
           at+2+n->chunk[at-n->chunk_at+1]>n->chunk_at+n->chunk_len)
            if(!names_chunk(n,at))return NULL;
        r=n->chunk+(at-n->chunk_at);
    }
    if(r[1]>=AW_TP_NAME || at+2+r[1]>n->bytes)return NULL;
    return r;
}
long AW_TpNamesOpen(aw_tp_names_t *n,FILE *f,long base,long size,int whole) {
    unsigned char head[AW_TPN_HEADER];unsigned long rows,bytes,need;long i,at;const unsigned char *r;
    memset(n,0,sizeof(*n));
    if(!f || fseek(f,base,SEEK_SET) || fread(head,1,AW_TPN_HEADER,f)!=AW_TPN_HEADER)return -1;
    if(memcmp(head,"AWTN",4) || head[4] || head[5]!=1 || head[6] || head[7])return -1;
    rows=be32(head+8);bytes=be32(head+12);
    if(rows<1 || rows>65535ul || bytes<2*rows || (long)(AW_TPN_HEADER+bytes)!=size)return -1;
    need=rows*sizeof(unsigned long)+(whole?bytes:0);
    if(!(n->block=(unsigned char *)AW_TP_ALLOC(need)))return -1;
    n->at=(unsigned long *)n->block;n->rows=(long)rows;n->bytes=(long)bytes;n->base=base;n->file=f;
    if(whole){
        n->names=n->block+rows*sizeof(unsigned long);
        if((long)fread((void *)n->names,1,bytes,f)!=(long)bytes){AW_TpNamesClose(n);return -1;}
    }
    n->chunk_at=-1;
    for(i=0,at=0;i<n->rows;i++){
        if(!(r=names_row(n,at))){AW_TpNamesClose(n);return -1;}
        n->at[i]=(unsigned long)at;at+=2+r[1];
    }
    if(at!=n->bytes){AW_TpNamesClose(n);return -1;}
    return n->rows;
}
int AW_TpNamesGet(aw_tp_names_t *n,long i,char *label,int size,int *category) {
    const unsigned char *r;int len;
    if(!n->block || i<0 || i>=n->rows || size<1 || !(r=names_row(n,(long)n->at[i])))return 0;
    len=r[1]<size-1?r[1]:size-1;
    memcpy(label,r+2,(size_t)len);label[len]=0;
    if(category)*category=r[0];
    return 1;
}
void AW_TpNamesClose(aw_tp_names_t *n) {
    if(n->block)AW_TP_FREE(n->block);
    memset(n,0,sizeof(*n));
}
long AW_TpNamesHeld(const aw_tp_names_t *n) {
    return n->block?(long)(n->rows*sizeof(unsigned long))+(n->names?n->bytes:0):0;
}
long AW_TpNamesFind(FILE *f,long base,long size,const char *text,long *matches,char *list,int list_size) {
    unsigned char head[AW_TPN_HEADER],r[2];char label[AW_TP_NAME];unsigned long rows,bytes;
    long i,at,only=-1,count=0,after_row=-1,after_count=0;int used=0,n,any=0,full=0;const char *t;
    if(matches)*matches=0;
    if(list && list_size>0)list[0]=0;
    for(t=text;t && *t;t++)if(fold((unsigned char)*t))any=1;
    if(!any || !f || fseek(f,base,SEEK_SET) || fread(head,1,AW_TPN_HEADER,f)!=AW_TPN_HEADER)return -1;
    if(memcmp(head,"AWTN",4) || head[4] || head[5]!=1 || head[6] || head[7])return -1;
    rows=be32(head+8);bytes=be32(head+12);
    if(rows<1 || rows>65535ul || (long)(AW_TPN_HEADER+bytes)!=size)return -1;
    for(i=0,at=0;i<(long)rows;i++){
        if(at+2>(long)bytes || fread(r,1,2,f)!=2 || r[1]>=AW_TP_NAME || at+2+r[1]>(long)bytes ||
           fread(label,1,r[1],f)!=(size_t)r[1])return -1;
        label[r[1]]=0;at+=2+r[1];
        if(AW_ListBoxNames(label,text)){if(matches)*matches=1;return i;}
        /* an outdoor place by its name after its land (DBG-TP-ALL-NAMED-PLACES-68): taken after the scan, when no row
         * names TEXT and only one outdoor row does so (a place not in this build yet is an outdoor place too) */
        if((r[0]==AW_TP_CAT_EXTERIOR || r[0]==AW_TP_CAT_UNBUILT) && AW_ListBoxNamesAfterLand(label,text) &&
           !after_count++)after_row=i;
        if(!AW_ListBoxMatches(label,text))continue;
        if(!count++)only=i;
        n=(int)strlen(label);
        if(list && !full && used+n+3<list_size){
            if(used){list[used++]=';';list[used++]=' ';}
            memcpy(list+used,label,(size_t)n+1);used+=n;
        }
        else full=1;                          /* the first labels only, in the list's order */
    }
    if(after_count==1){if(matches)*matches=1;if(list && list_size>0)list[0]=0;return after_row;}
    if(matches)*matches=count;
    return count==1?only:count?-2:-1;
}
long AW_TpKindRows(const unsigned char *data,long size) {
    unsigned long rows;
    if(!data || size<AW_TPK_HEADER || memcmp(data,"AWTK",4) || data[4] || data[5]!=1 || data[6] || data[7]!=AW_TPK_ROW)
        return -1;
    rows=be32(data+8);
    if(rows<1 || rows>65535ul || (long)(AW_TPK_HEADER+rows*AW_TPK_ROW)!=size)return -1;
    return (long)rows;
}
void AW_TpKindRow(const unsigned char *data,long i,aw_tp_place_t *p) {
    const unsigned char *r=data+AW_TPK_HEADER+i*(long)AW_TPK_ROW;
    memset(p,0,sizeof(*p));
    memcpy(p->id,r,AW_TP_ID);p->id[AW_TP_ID-1]=0;
    memcpy(p->map,r+AW_TP_ID,AW_TP_MAP);p->map[AW_TP_MAP-1]=0;
    r+=AW_TP_ID+AW_TP_MAP;
    p->x=signed32(r);p->y=signed32(r+4);p->z=signed32(r+8);
    p->flags=AW_TP_BEING|AW_TP_HAS_Z|(p->map[0]?AW_TP_ROOM:0);
}
/* 16 directions (cos, sin of k * 22.5 degrees) */
static const float dirs[16][2]={{1,0},{.92388f,.38268f},{.70711f,.70711f},{.38268f,.92388f},{0,1},
    {-.38268f,.92388f},{-.70711f,.70711f},{-.92388f,.38268f},{-1,0},{-.92388f,-.38268f},{-.70711f,-.70711f},
    {-.38268f,-.92388f},{0,-1},{.38268f,-.92388f},{.70711f,-.70711f},{.92388f,-.38268f}};
void AW_TpSpotCandidate(const float *centre,const float *from,float radius,int i,float *out) {
    float dx=from[0]-centre[0],dy=from[1]-centre[1],best=-2,d;int k,first=0,ring,step,dir;
    for(k=0;k<16 && (dx || dy);k++){d=dirs[k][0]*dx+dirs[k][1]*dy;if(d>best){best=d;first=k;}}
    if(i<0)i=0;
    ring=(i/16)%3;step=i%16;
    /* the side towards FROM first, then alternating either way round */
    dir=(first+((step&1)?(step+1)/2:16-step/2))%16;
    out[0]=centre[0]+dirs[dir][0]*(radius+24*ring);
    out[1]=centre[1]+dirs[dir][1]*(radius+24*ring);
    out[2]=centre[2];
}
int AW_TpPickSpot(const float *centre,const float *from,float radius,
                  int (*free_at)(void *ctx,const float *point,float *out),void *ctx,float *out) {
    float cand[3];int i;
    for(i=0;i<AW_TP_SPOTS;i++){
        AW_TpSpotCandidate(centre,from,radius,i,cand);
        if(free_at(ctx,cand,out))return i+1;
    }
    return 0;
}
float AW_TpFacingYaw(const float *from,const float *to) {
    float y=(float)(atan2(to[1]-from[1],to[0]-from[0])*180.0/3.14159265358979);
    while(y<0)y+=360;
    while(y>=360)y-=360;
    return y;
}
/* TP-BEING-TRIBUNAL-FALLS-THROUGH-67: the being's feet lifted to a door arrival's height. The arrival search
 * (aw_scene.c standing_spot) looks for a floor from 8 units over the arrival down to 88 under it; handed the feet,
 * its first standing box stood in the floor and it took the next floor under the room (a teleport to 'Ten-Tongues'
 * Weerhat landed 64 units under the pawnbroker's floor). */
void AW_TpBeingArrival(const float *feet,float box_bottom,float *out) {
    out[0]=feet[0];out[1]=feet[1];out[2]=feet[2]-box_bottom+.25f;
}
static int put_number(char *out,int at,int size,long v) {
    char digits[12];int n=0;unsigned long u=v<0?(unsigned long)(-(v+1))+1ul:(unsigned long)v;
    do{digits[n++]=(char)('0'+u%10);u/=10;}while(u && n<11);
    if(v<0){if(at+1>=size)return -1;out[at++]='-';}
    if(at+n>=size)return -1;
    while(n)out[at++]=digits[--n];
    return at;
}
int AW_TpPlacesCommand(const aw_tp_place_t *p,char *out,int size) {
    static const char head[]="aw_teleport ",room[]="dbg tp ";int at=(int)sizeof(head)-1;
    if(p && out && (p->flags&AW_TP_ROOM)){
        int n=0;at=(int)sizeof(room)-1;
        for(;p->map[n];n++){
            char c=p->map[n];
            if(!((c>='a' && c<='z') || (c>='0' && c<='9') || c=='_'))return -1;
        }
        if(!n || at+n+2>size)return -1;
        memcpy(out,room,(size_t)at);memcpy(out+at,p->map,(size_t)n);at+=n;
        out[at++]='\n';out[at]=0;
        return at;
    }
    if(!p || !out || size<=at+8)return -1;
    memcpy(out,head,(size_t)at);
    if((at=put_number(out,at,size,p->x))<0 || at+1>=size)return -1;
    out[at++]=' ';
    if((at=put_number(out,at,size,p->y))<0)return -1;
    if(p->flags&AW_TP_HAS_Z){
        if(at+1>=size)return -1;
        out[at++]=' ';
        if((at=put_number(out,at,size,p->z))<0)return -1;
    }
    if(at+2>size)return -1;
    out[at++]='\n';out[at]=0;
    return at;
}
/* --- dbg tp id (aw_listbox.h, DBG-TP-TARGET-SCRIPT-73): the id table, the command's words, the view's tilt --- */
int AW_TpIdsOpen(FILE *f,long base,long size,long *ids,long *places,long *maps) {
    unsigned char head[AW_TPI_HEADER];unsigned long n,p,m;
    if(!f || size<AW_TPI_HEADER || fseek(f,base,SEEK_SET) || fread(head,1,AW_TPI_HEADER,f)!=AW_TPI_HEADER)return 0;
    if(memcmp(head,"AWTI",4) || head[4] || head[5]!=1 || head[6] || head[7] || be32(head+20))return 0;
    n=be32(head+8);p=be32(head+12);m=be32(head+16);
    /* bounds before the sum, so it cannot wrap: 16 M placements and ids, 64 K maps */
    if(n>0xFFFFFFul/AW_TPI_ID_ROW || p>0xFFFFFFul || m<1 || m>65535ul ||
       (long)(AW_TPI_HEADER+n*AW_TPI_ID_ROW+m*AW_TPI_MAP_ROW+p*AW_TPI_PLACE_ROW)!=size)return 0;
    if(ids)*ids=(long)n;
    if(places)*places=(long)p;
    if(maps)*maps=(long)m;
    return 1;
}
/* the table's order (tools/tp_places_lut.py id_key): A-Z folded, every other byte as it is, at most AW_TP_ID-1 of
 * them; FIELD the row's NUL-padded id */
static int id_order(const char *id,const unsigned char *field) {
    int i,a,b;
    for(i=0;i<AW_TP_ID-1;i++){
        a=(unsigned char)id[i];b=field[i];
        if(a>='A' && a<='Z')a+='a'-'A';
        if(b>='A' && b<='Z')b+='a'-'A';
        if(a!=b)return a<b?-1:1;
        if(!a)return 0;
    }
    return 0;                                /* the first AW_TP_ID-1 bytes agree: the row's id, cut as the table cuts */
}
long AW_TpIdsFind(FILE *f,long base,long size,const char *id,long *count,char *found) {
    unsigned char r[AW_TPI_ID_ROW];long ids,places,lo=0,hi,mid;int c;
    if(count)*count=0;
    if(found)found[0]=0;
    if(!id || !*id || !AW_TpIdsOpen(f,base,size,&ids,&places,NULL))return -1;
    hi=ids-1;
    while(lo<=hi){
        mid=lo+(hi-lo)/2;
        if(fseek(f,base+AW_TPI_HEADER+mid*(long)AW_TPI_ID_ROW,SEEK_SET) || fread(r,1,AW_TPI_ID_ROW,f)!=AW_TPI_ID_ROW)return -1;
        c=id_order(id,r);
        if(c<0)hi=mid-1;
        else if(c>0)lo=mid+1;
        else {
            unsigned long first=be32(r+AW_TP_ID),n=be32(r+AW_TP_ID+4);
            if(!n || first>(unsigned long)places || n>(unsigned long)places-first)return -1;
            if(count)*count=(long)n;
            if(found){memcpy(found,r,AW_TP_ID-1);found[AW_TP_ID-1]=0;}
            return (long)first;
        }
    }
    return -1;
}
int AW_TpIdsPlace(FILE *f,long base,long size,long n,const char *id,aw_tp_place_t *p) {
    unsigned char r[AW_TPI_PLACE_ROW],m[AW_TPI_MAP_ROW];long ids,places,maps,names,map;
    if(!p || !id || !AW_TpIdsOpen(f,base,size,&ids,&places,&maps) || n<0 || n>=places)return 0;
    names=base+AW_TPI_HEADER+ids*(long)AW_TPI_ID_ROW;
    if(fseek(f,names+maps*(long)AW_TPI_MAP_ROW+n*(long)AW_TPI_PLACE_ROW,SEEK_SET) ||
       fread(r,1,AW_TPI_PLACE_ROW,f)!=AW_TPI_PLACE_ROW)return 0;
    map=((long)r[0]<<8)|r[1];
    if(map>=maps || fseek(f,names+map*(long)AW_TPI_MAP_ROW,SEEK_SET) || fread(m,1,AW_TPI_MAP_ROW,f)!=AW_TPI_MAP_ROW)return 0;
    memset(p,0,sizeof(*p));
    strncpy(p->id,id,AW_TP_ID-1);
    strncpy(p->name,id,AW_TP_NAME-1);
    memcpy(p->map,m,AW_TP_MAP-1);
    p->kind=r[2];p->layer=r[3];
    p->x=signed32(r+4);p->y=signed32(r+8);p->z=signed32(r+12);p->reference=be32(r+16);
    p->flags=AW_TP_HAS_Z|(p->map[0]?AW_TP_ROOM:0)|(p->kind==AW_TPI_PERSON || p->kind==AW_TPI_CREATURE?AW_TP_BEING:0);
    return 1;
}
/* DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74 (aw_listbox.h) */
int AW_TpIdsWhere(FILE *f,long base,long size,const char *id,int *kind,long *places,long *rooms,char *map) {
    long first,count,k;aw_tp_place_t r;char named[AW_TP_ID];
    *kind=AW_TPI_NONE;*places=0;*rooms=0;map[0]=0;
    if((first=AW_TpIdsFind(f,base,size,id,&count,named))<0 || count<1)return 0;
    *places=count;
    for(k=0;k<count && k<AW_TPI_WHERE_ROWS;k++){
        if(!AW_TpIdsPlace(f,base,size,first+k,named,&r))return k>0;
        if(!k)*kind=r.kind;
        if(r.map[0]){
            if(!*rooms){memcpy(map,r.map,AW_TP_MAP);map[AW_TP_MAP-1]=0;}
            (*rooms)++;
        }
    }
    return 1;
}
static int same_word(const char *a,const char *b) {
    for(;*a && *b;a++,b++){
        int x=(unsigned char)*a,y=(unsigned char)*b;
        if(x>='A' && x<='Z')x+='a'-'A';
        if(x!=y)return 0;
    }
    return !*a && !*b;
}
static int option_word(const char *w) {
    static const char *const words[4]={"god","vanish","photo","use"};int i;
    for(i=0;i<4;i++)if(same_word(w,words[i]))return 1<<i;
    return 0;
}
static int number_word(const char *w,long *n) {
    long v=0;int i;
    if(!w[0])return 0;
    for(i=0;w[i];i++){
        if(w[i]<'0' || w[i]>'9' || i>=6)return 0;
        v=v*10+(w[i]-'0');
    }
    *n=v;return 1;
}
int AW_TpIdArgs(int argc,char **argv,char *id,int size,long *copy,int *options) {
    int i=0,used=0,o;long n;
    if(!id || size<2 || !copy || !options)return 0;
    id[0]=0;*copy=0;*options=0;
    /* the id: its words up to the first number or option word (Morrowind ids hold spaces: caius cosades) */
    for(;i<argc && argv[i] && !number_word(argv[i],&n) && !option_word(argv[i]);i++){
        int len=(int)strlen(argv[i]);
        if(!len)continue;
        if(used+(used?1:0)+len>=size)return 0;
        if(used)id[used++]=' ';
        memcpy(id+used,argv[i],(size_t)len);used+=len;id[used]=0;
    }
    if(!used)return 0;
    if(i<argc && argv[i] && number_word(argv[i],&n)){
        if(n<1)return 0;
        *copy=n;i++;
    }
    for(;i<argc;i++){
        if(!argv[i] || !(o=option_word(argv[i])))return 0;   /* a second number, or a word that is no option */
        *options|=o;
    }
    return 1;
}
/* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76 (aw_listbox.h) */
int AW_TpIdRefArgs(int argc,char **argv,unsigned long *reference,int *options) {
    unsigned long v=0;int i,o;
    if(!reference || !options)return 0;
    *reference=0;*options=0;
    if(argc<2 || !argv[0] || !argv[1] || !same_word(argv[0],"ref"))return 0;
    for(i=0;argv[1][i];i++){
        if(argv[1][i]<'0' || argv[1][i]>'9' || i>=8)return 0;
        v=v*10+(unsigned long)(argv[1][i]-'0');
    }
    if(!v || v>0xFFFFFFul)return 0;
    for(i=2;i<argc;i++){
        if(!argv[i] || !(o=option_word(argv[i])))return 0;
        *options|=o;
    }
    *reference=v;
    return 1;
}
void AW_TpModelStem(const char *name,char *out,int size) {
    const char *s,*p;int n;
    if(!out || size<1)return;
    out[0]=0;
    if(!name)return;
    for(s=p=name;*p;p++)if(*p=='/' || *p=='\\')s=p+1;
    for(n=0;s[n] && s[n]!='@' && s[n]!='#' && s[n]!='.' && n<size-1;n++)out[n]=s[n];
    out[n]=0;
}
int AW_TpRefLayer(unsigned long reference) {
    unsigned long n=reference&0xFFFFFFul,stable=n>=(1ul<<22)?((n>>22)<<20)|(n&0x3FFFFFul):n;
    return stable>>20>2?3:(int)(stable>>20);
}
float AW_TpPitch(const float *eye,const float *at) {
    float dx=at[0]-eye[0],dy=at[1]-eye[1],dz=at[2]-eye[2];
    float pitch=(float)(-atan2(dz,sqrt(dx*dx+dy*dy))*180.0/3.14159265358979);
    return AW_LOOK_CLAMP(pitch);   /* the player's look range (aw_look.h, PLAYER-LOOK-RANGE-ORIGINAL-76; -70..80 before) */
}
float AW_TpReach(const float *eye,const float *centre,float half_width) {
    float dx=centre[0]-eye[0],dy=centre[1]-eye[1],dz=centre[2]-eye[2],flat=(float)sqrt(dx*dx+dy*dy)-half_width;
    if(flat<0)flat=0;
    return (float)sqrt(flat*flat+dz*dz);
}
/* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74 (aw_listbox.h) */
float AW_BoxAim(const float *eye,const float *centre,const float axis[3][3],float *aim){
    float d[3],u[3][3],len[3],seg[3],s,lim,o,v,t0,t1,tmp,lo=0,hi=1,length;int k,a;
    for(a=0;a<3;a++){d[a]=eye[a]-centre[a];aim[a]=centre[a];}
    for(k=0;k<3;k++){
        len[k]=(float)sqrt(axis[k][0]*axis[k][0]+axis[k][1]*axis[k][1]+axis[k][2]*axis[k][2]);
        if(!(len[k]>1e-6f))continue;                    /* a flat side: its middle */
        for(a=0;a<3;a++)u[k][a]=axis[k][a]/len[k];
        s=d[0]*u[k][0]+d[1]*u[k][1]+d[2]*u[k][2];
        lim=len[k]-AW_BOX_AIM_DEPTH;
        if(lim<0)lim=0;
        if(s>lim)s=lim;
        else if(s<-lim)s=-lim;
        for(a=0;a<3;a++)aim[a]+=u[k][a]*s;
    }
    for(a=0;a<3;a++)seg[a]=aim[a]-eye[a];
    length=(float)sqrt(seg[0]*seg[0]+seg[1]*seg[1]+seg[2]*seg[2]);
    if(!(length>1e-6f))return 0;
    /* where the line enters the box: the slabs of its own axes */
    for(k=0;k<3;k++){
        if(!(len[k]>1e-6f))continue;
        o=d[0]*u[k][0]+d[1]*u[k][1]+d[2]*u[k][2];
        v=seg[0]*u[k][0]+seg[1]*u[k][1]+seg[2]*u[k][2];
        if(fabs(v)<1e-9f){if(o<-len[k] || o>len[k])return length;continue;}
        t0=(-len[k]-o)/v;t1=(len[k]-o)/v;
        if(t0>t1){tmp=t0;t0=t1;t1=tmp;}
        if(t0>lo)lo=t0;
        if(t1<hi)hi=t1;
    }
    return lo>hi?length:lo*length;
}
void AW_BoxExtent(const float axis[3][3],float *half_width,float *half_height){
    float e[3];int k,a;
    for(a=0;a<3;a++)for(e[a]=0,k=0;k<3;k++)e[a]+=(float)fabs(axis[k][a]);
    if(half_width)*half_width=e[0]>e[1]?e[0]:e[1];
    if(half_height)*half_height=e[2];
}
void AW_BoxFromBounds(const float *lo,const float *hi,float *centre,float axis[3][3]){
    int k,a;
    for(k=0;k<3;k++){
        centre[k]=(lo[k]+hi[k])*.5f;
        for(a=0;a<3;a++)axis[k][a]=a==k?(hi[k]-lo[k])*.5f:0;
    }
}
void AW_BoxBounds(const float *centre,const float axis[3][3],float *lo,float *hi){
    float e;int k,a;
    for(a=0;a<3;a++){
        for(e=0,k=0;k<3;k++)e+=(float)fabs(axis[k][a]);
        lo[a]=centre[a]-e;hi[a]=centre[a]+e;
    }
}
