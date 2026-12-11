/* SPDX-License-Identifier: GPL-2.0-or-later
 * The scripts' MessageBox rules (aw_msgbox.h): no engine dependencies, host-tested (tests/aga_msgbox_test.c).
 *
 * Sources (OpenMW 0.51, the original game as OpenMW reproduces it):
 * - interpreter/miscopcodes.hpp formatMessage: '%' then an optional width and ".precision", then the conversion:
 *   S s a string, d D a whole number, f F g G e E a number with a fraction; "%%" is a percent sign.
 * - windowmanagerimp.cpp messageBox: a box without buttons is a timed message (messageboxmanager: its length times
 *   fMessageTimePerChar); with buttons it is interactive: createInteractiveMessageBox replaces a shown one, and
 *   readPressedButton returns the button once, then -1.
 * Numbers are formatted by Q_snprintf (aw_format.c), not the C library's floating-point code.
 */
#include <string.h>
#include "aw_msgbox.h"
#include "aw_format.h"
#include "aw_layout.h"
/* UI-NO-SHARED-LAYOUT-67: the rows a box's button row moved up so its foot stands the shared bottom margin above the
 * frame's inner edge (the last row's foot stood 4 rows above the frame's bottom, on that edge) */
#define MSGBOX_FOOT (aw_layout_metrics.edge+aw_layout_metrics.bottom_margin-4)
/* between two buttons side by side: the shared layout's gap (OpenMW: 10, on its larger screen) */
#define GAP (aw_layout_metrics.button_gap)

static void put(char *out,int capacity,int *n,const char *text,int length) {
    while(length-- > 0 && *n < capacity-1)out[(*n)++]=*text++;
}
int AW_MsgBoxFormat(char *out,int capacity,const char *format,const float *numbers,int number) {
    int n=0,next=0;const char *p=format;
    if(capacity<=0)return 0;
    if(!format){out[0]=0;return 0;}
    while(*p && n<capacity-1){
        const char *start=p;char spec[16],piece[64];int width=-1,precision=-1,k;
        if(*p!='%'){out[n++]=*p++;continue;}
        p++;
        if(*p=='%'){out[n++]='%';p++;continue;}
        if(*p>='0' && *p<='9'){width=0;while(*p>='0' && *p<='9'){if(width<99)width=width*10+(*p-'0');p++;}}
        if(*p=='.'){p++;precision=0;while(*p>='0' && *p<='9'){if(precision<20)precision=precision*10+(*p-'0');p++;}}
        if(width>40)width=40;
        if(*p=='d' || *p=='D' || *p=='f' || *p=='F' || *p=='g' || *p=='G' || *p=='e' || *p=='E'){
            float v=next<number && numbers?numbers[next]:0.0f;char c=*p;
            next++;p++;
            if(c=='d' || c=='D'){
                long whole=v>=2147483647.0f?2147483647L:v<=-2147483647.0f?-2147483647L:(long)v;
                if(width>=0)Q_snprintf(spec,sizeof(spec),"%%%dld",width);else strcpy(spec,"%ld");
                k=Q_snprintf(piece,sizeof(piece),spec,whole);
            }else{
                char conversion=c=='F'?'f':c=='G'?'g':c=='E'?'e':c;
                if(width>=0 && precision>=0)Q_snprintf(spec,sizeof(spec),"%%%d.%d%c",width,precision,conversion);
                else if(precision>=0)Q_snprintf(spec,sizeof(spec),"%%.%d%c",precision,conversion);
                else if(width>=0)Q_snprintf(spec,sizeof(spec),"%%%d%c",width,conversion);
                else Q_snprintf(spec,sizeof(spec),"%%%c",conversion);
                k=Q_snprintf(piece,sizeof(piece),spec,(double)v);
            }
            if(k>(int)sizeof(piece)-1)k=(int)sizeof(piece)-1;
            if(k>0)put(out,capacity,&n,piece,k);
            continue;
        }
        /* %s, %S and anything else: kept as written */
        if(*p)p++;
        put(out,capacity,&n,start,(int)(p-start));
    }
    out[n]=0;
    return n;
}
double AW_MsgBoxSeconds(const char *text) {
    double s=text?strlen(text)*0.1:0;
    return s<3?3:s>10?10:s;
}
void AW_MsgBoxReset(aw_msgbox_t *m) {memset(m,0,sizeof(*m));m->pressed=-1;}
static void copy(char *out,int capacity,const char *text) {
    strncpy(out,text?text:"",capacity-1);out[capacity-1]=0;
}
void AW_MsgBoxOpen(aw_msgbox_t *m,const char *text,const char *const *buttons,int count) {
    int i;
    if(count<1)return;
    if(count>AW_MSGBOX_BUTTONS)count=AW_MSGBOX_BUTTONS;
    copy(m->text,sizeof(m->text),text);
    for(i=0;i<count;i++)copy(m->button[i],sizeof(m->button[i]),buttons?buttons[i]:"");
    m->count=count;m->selection=0;m->open=1;m->pressed=-1;
}
/* the text lines a box shows with a button block BLOCK rows high (no buttons: -AW_MSGBOX_ROW_GAP): all of them while the
 * box fits the screen, else as many as fit, at least one */
static int lines_fit(int lines,int block,int screen,int line) {
    int room;
    if(lines<1)lines=1;
    if(line<1)line=1;
    room=(screen-8-16-(block+AW_MSGBOX_ROW_GAP)-MSGBOX_FOOT)/line;
    if(room<1)room=1;
    if(lines>room)lines=room;
    return lines>AW_MSGBOX_LINES?AW_MSGBOX_LINES:lines;
}
/* a box of LINES text lines over a button block BLOCK rows high stands whole on the screen (lines_fit's room) */
static int fits(int lines,int block,int screen,int line) {
    return 8+lines*line+8+block+AW_MSGBOX_ROW_GAP+MSGBOX_FOOT<=screen-8;
}
int AW_MsgBoxLinesShown(int lines,int rows,int screen,int line) {
    return lines_fit(lines,rows*(AW_MSGBOX_BUTTON_H+AW_MSGBOX_ROW_GAP)-AW_MSGBOX_ROW_GAP,screen,line);
}
int AW_MsgBoxKey(aw_msgbox_t *m,int key) {
    int chosen=-1;
    if(!m->open || m->count<1)return -1;
    if(key==AW_MSGKEY_PREVIOUS)m->selection=(m->selection+m->count-1)%m->count;
    else if(key==AW_MSGKEY_NEXT)m->selection=(m->selection+1)%m->count;
    else if(key==AW_MSGKEY_CHOOSE)chosen=m->selection;
    else if(key>AW_MSGKEY_DIGIT && key<=AW_MSGKEY_DIGIT+9 && key-AW_MSGKEY_DIGIT<=m->count)chosen=key-AW_MSGKEY_DIGIT-1;
    if(chosen>=0){m->open=0;m->pressed=chosen;}
    return chosen;
}
int AW_MsgBoxTake(aw_msgbox_t *m) {int b=m->pressed;m->pressed=-1;return b;}

/* Where a box and its buttons are on the screen (MSGBOX-NO-CURSOR-62): the pointer's hit test and the drawing use
 * the same rectangles. THE FIXED LAYOUT, in the game until SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72 (the boxes now use
 * AW_MsgBoxPlan, below): at most 300 wide, centred, TEXT_PX of text, its buttons in rows of AW_MSGBOX_PER_ROW, 22 high;
 * kept as the reference its tests measure the plan against (tests/aga_msgbox_fit_test.c). FRAME and RECT: x, y, w, h.
 * UI-NO-SHARED-LAYOUT-67: the button rows stand the shared layout's bottom margin above the frame's inner edge
 * (aw_layout.c aw_layout_metrics), never against it: the box is that much taller than before (MSGBOX_FOOT, above). */
void AW_MsgBoxLayout(int count,int vw,int vh,int text_px,int frame[4]) {
    int rows=(count+AW_MSGBOX_PER_ROW-1)/AW_MSGBOX_PER_ROW;
    frame[2]=vw-16<300?vw-16:300;
    frame[3]=8+text_px+8+rows*24+MSGBOX_FOOT;
    if(frame[3]>vh-8)frame[3]=vh-8;
    frame[0]=(vw-frame[2])/2;frame[1]=(vh-frame[3])/2;
}
void AW_MsgBoxButtonRect(int count,int i,const int frame[4],int rect[4]) {
    int rows=(count+AW_MSGBOX_PER_ROW-1)/AW_MSGBOX_PER_ROW,row=i/AW_MSGBOX_PER_ROW,col=i%AW_MSGBOX_PER_ROW;
    int in_row=row==rows-1?count-row*AW_MSGBOX_PER_ROW:AW_MSGBOX_PER_ROW;
    rect[2]=(frame[2]-16-(in_row-1)*8)/in_row;rect[3]=22;
    rect[0]=frame[0]+8+col*(rect[2]+8);rect[1]=frame[1]+frame[3]-rows*24+row*24-2-MSGBOX_FOOT;
}
/* SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72: the box's layout (aw_msgbox.h, before AW_MsgBoxPlan). Until then a button was at
 * most its share of a row of three (UI-TEXT-BOX-CLEARANCE-64) and a longer label was drawn over the frames beside it:
 * the shrine's Soul of Sotha Sil and Vivec's Mystery, the soul gem's Recharge Enchanted Item and Make an Enchanted Item.
 * FIRST: the label's first line (the bytes before the space at SPLIT-1) in OUT */
static const char *first_line(const char *label,int split,char *out,int capacity) {
    int n=split-1;
    if(capacity<1)return "";
    if(n<0)n=0;
    if(n>capacity-1)n=capacity-1;
    memcpy(out,label,(size_t)n);out[n]=0;
    return out;
}
int AW_MsgBoxLabelSplit(const char *label,int room,aw_msgbox_measure_t measure) {
    char first[AW_MSGBOX_LABEL];int i,n,best=0,best_w=0,w,second;
    if(!label || !measure || measure(label)<=room)return 0;
    n=(int)strlen(label);
    for(i=1;i<n-1 && i<(int)sizeof(first);i++){
        if(label[i]!=' ' || label[i-1]==' ' || label[i+1]==' ')continue;
        w=measure(first_line(label,i+1,first,sizeof(first)));
        second=measure(label+i+1);
        if(second>w)w=second;
        if(!best || w<best_w){best=i+1;best_w=w;}
    }
    return best;
}
const char *AW_MsgBoxPlanLabelLine(const aw_msgbox_plan_t *p,int i,const char *label,int line,char *out,int capacity) {
    int split=p && i>=0 && i<p->count?p->split[i]:0;
    if(capacity<1)return "";
    out[0]=0;
    if(!label)return out;
    if(!split){if(!line){strncpy(out,label,capacity-1);out[capacity-1]=0;}return out;}
    if(!line)return first_line(label,split,out,capacity);
    strncpy(out,label+split,capacity-1);out[capacity-1]=0;
    return out;
}
/* rows of PER buttons (the last one the rest): the block's height (rows apart by AW_MSGBOX_ROW_GAP) and its widest row */
static void arrange(int count,int per,const int *bw,const int *bh,int *block,int *widest) {
    int r,i,rows=(count+per-1)/per,w,h;
    *block=-AW_MSGBOX_ROW_GAP;*widest=0;
    for(r=0;r<rows;r++){
        for(w=0,h=0,i=r*per;i<count && i<(r+1)*per;i++){w+=bw[i]+(i>r*per?GAP:0);if(bh[i]>h)h=bh[i];}
        if(w>*widest)*widest=w;
        *block+=h+AW_MSGBOX_ROW_GAP;
    }
}
/* UI-TEXT-FIT-ALL-BOXES-73 (3): the console font's small letters, AW_MSGBOX_SMALL_W pixels a character (aw_console_glyphs.c
 * AW_SmallStringColor draws them) */
int AW_MsgBoxSmallWidth(const char *text) {return text?AW_MSGBOX_SMALL_W*(int)strlen(text):0;}
const char *AW_MsgBoxSmallLine(const char *text,int width,char *out,int capacity) {
    const char *p=text,*space=NULL;int used=0,word_used=0,most=width/AW_MSGBOX_SMALL_W;
    if(capacity<2){if(capacity==1)out[0]=0;return text;}
    if(!text){out[0]=0;return NULL;}
    if(most<1)most=1;
    while(*p && *p!='\n' && used<capacity-1 && used<most){
        if(*p==' '){space=p;word_used=used;}
        out[used++]=*p++;
    }
    /* the line ends inside a word: back to the space before it (a word longer than the line is split) */
    if(*p && *p!='\n' && *p!=' ' && space && word_used>0){used=word_used;p=space+1;}
    out[used]=0;
    if(*p=='\n')p++;else while(*p==' ')p++;
    return p;
}
int AW_MsgBoxSmallText(const char *text,int width,int *widest) {
    char line[160];const char *rest;int n=0,w;
    if(widest)*widest=0;
    for(rest=text;rest && *rest && n<AW_MSGBOX_LINES;n++){
        rest=AW_MsgBoxSmallLine(rest,width,line,sizeof(line));
        if(widest && (w=AW_MsgBoxSmallWidth(line))>*widest)*widest=w;
    }
    return n;
}
/* THE PLAN (aw_msgbox.h): LABEL_H the buttons' font's line, TEXT_H the text's */
static void plan(aw_msgbox_plan_t *p,int count,const char *const *labels,aw_msgbox_measure_t measure,int label_h,
                 int text_h,int text_w,int text_lines,int vw,int vh) {
    int i,r,k,base,most,room,total=0,per,block,widest,best=0,fb_per=0,fb_block=0,fb_most,all,y,x,row_h,
        bw[AW_MSGBOX_BUTTONS],bh[AW_MSGBOX_BUTTONS],widths[2];
    char first[AW_MSGBOX_LABEL];
    memset(p,0,sizeof(*p));
    if(count<0)count=0;
    if(count>AW_MSGBOX_BUTTONS)count=AW_MSGBOX_BUTTONS;
    if(label_h<8)label_h=8;
    if(text_h<8)text_h=8;
    p->count=count;p->line_h=text_h;
    base=vw-16<300?vw-16:300;                     /* the box as wide as before, at least */
    most=vw-16;                                   /* the widest box the screen allows before it grows to the last 8 */
    room=vw-8-16-2*aw_layout_metrics.button_pad;  /* a label's room in the widest button of the widest box */
    all=text_lines<1?1:text_lines>AW_MSGBOX_LINES?AW_MSGBOX_LINES:text_lines;
    for(i=0;i<count;i++){
        const char *l=labels && labels[i]?labels[i]:"";int w=0,s;
        if(measure && (w=measure(l))>room){
            /* UI-TEXT-FIT-ALL-BOXES-73: (1) the button widens (above: up to the widest box's widest button); (2) the
             * label wraps at the word that leaves its lines most even and the button grows a line; (3) neither fits:
             * one line in the console font */
            if((s=AW_MsgBoxLabelSplit(l,room,measure))>0){
                w=measure(first_line(l,s,first,sizeof(first)));
                if(measure(l+s)>w)w=measure(l+s);
            }
            if(s>0 && w<=room)p->split[i]=s;
            else{p->small[i]=1;w=AW_MsgBoxSmallWidth(l);}
        }
        bw[i]=AW_LayoutButtonWidth(w);           /* the shared layout's one rule (aw_layout.c), as AW_LayoutBox's */
        if(bw[i]>vw-8-16)bw[i]=vw-8-16;
        bh[i]=aw_layout_metrics.button_h+(p->split[i]?label_h:0);
        total+=bw[i]+(i?GAP:0);
    }
    /* OpenMW: one row when it is narrower than the text; else one under another, else the fewest columns that keep
     * every text line on the screen. When no arrangement does in a box of the screen less 16, the box may grow to the
     * screen less 8 (Bloodmoon's wolf riddle at Hrothmund's barrow: seven lines and five answers, the last "Say
     * nothing, and walk away.", whose two rows need 294 pixels: in rows of two its last line was dropped). When none
     * does even then, the lowest block (the text shows what fits, as before). */
    widths[0]=vw-16;widths[1]=vw-8;fb_most=most;
    if(count && total<text_w && total<=most-16)best=count;
    for(k=0;count && !best && k<2;k++){
        for(per=1;per<=count;per++){
            arrange(count,per,bw,bh,&block,&widest);
            if(widest>widths[k]-16)continue;
            if(fits(all,block,vh,text_h)){best=per;most=widths[k];break;}
            if(!fb_per || block<fb_block){fb_per=per;fb_block=block;fb_most=widths[k];}
        }
    }
    if(count && !best){best=fb_per?fb_per:count;most=fb_most;}
    p->per_row=best;
    if(count)arrange(count,best,bw,bh,&block,&widest);else{block=-AW_MSGBOX_ROW_GAP;widest=0;}
    p->rows=count?(count+best-1)/best:0;
    p->lines=lines_fit(text_lines,block,vh,text_h);
    p->frame[2]=base;
    if(widest+16>p->frame[2])p->frame[2]=widest+16>most?most:widest+16;
    p->frame[3]=8+p->lines*text_h+8+block+AW_MSGBOX_ROW_GAP+MSGBOX_FOOT;
    if(p->frame[3]>vh-8)p->frame[3]=vh-8;
    p->frame[0]=(vw-p->frame[2])/2;p->frame[1]=(vh-p->frame[3])/2;
    /* the block's last row stands the shared bottom margin above the frame's inner edge (UI-NO-SHARED-LAYOUT-67) */
    y=p->frame[1]+p->frame[3]-4-MSGBOX_FOOT-block;
    for(r=0;r<p->rows;r++){
        int start=r*best,end=start+best<count?start+best:count,w=0;
        for(row_h=0,i=start;i<end;i++){w+=bw[i]+(i>start?GAP:0);if(bh[i]>row_h)row_h=bh[i];}
        x=p->frame[0]+(p->frame[2]-w)/2;
        for(i=start;i<end;i++){
            p->rect[i][0]=x;p->rect[i][1]=y;p->rect[i][2]=bw[i];p->rect[i][3]=row_h;
            x+=bw[i]+GAP;
        }
        y+=row_h+AW_MSGBOX_ROW_GAP;
    }
}
void AW_MsgBoxPlan(aw_msgbox_plan_t *p,int count,const char *const *labels,aw_msgbox_measure_t measure,int line_h,
                   int text_w,int text_lines,int vw,int vh) {
    plan(p,count,labels,measure,line_h,line_h,text_w,text_lines,vw,vh);
}
/* UI-TEXT-FIT-ALL-BOXES-73 (3): the text's last resort, the console font, when its lines in the UI font do not all fit */
void AW_MsgBoxPlanSmallText(aw_msgbox_plan_t *p,int count,const char *const *labels,aw_msgbox_measure_t measure,
                            int line_h,int small_w,int small_lines,int vw,int vh) {
    plan(p,count,labels,measure,line_h,AW_MSGBOX_SMALL_LINE,small_w,small_lines,vw,vh);
    p->text_small=1;
}
int AW_MsgBoxPlanButtonAt(const aw_msgbox_plan_t *p,int px,int py) {
    int i;
    for(i=0;p && i<p->count;i++){
        const int *r=p->rect[i];
        if(px>=r[0] && px<r[0]+r[2] && py>=r[1] && py<r[1]+r[3])return i;
    }
    return -1;
}
int AW_MsgBoxButtonAt(int count,const int frame[4],int px,int py) {
    int i,r[4];
    for(i=0;i<count && i<AW_MSGBOX_BUTTONS;i++){
        AW_MsgBoxButtonRect(count,i,frame,r);
        if(px>=r[0] && px<r[0]+r[2] && py>=r[1] && py<r[1]+r[3])return i;
    }
    return -1;
}
/* The death box (aw_view.c AW_ViewDraw): 280 x 96, centred, COUNT buttons in one row, 24 high, their foot the shared
 * bottom margin above the frame's inner edge (UI-NO-SHARED-LAYOUT-67: it stood 4 rows above the foot, on that edge). */
void AW_DeathBoxButtonRect(int count,int i,int vw,int vh,int rect[4]) {
    int x=(vw-AW_DEATHBOX_W)/2,y=(vh-AW_DEATHBOX_H)/2;
    rect[2]=(AW_DEATHBOX_W-16-(count-1)*8)/count;rect[3]=24;
    rect[0]=x+8+i*(rect[2]+8);rect[1]=y+AW_DEATHBOX_H-aw_layout_metrics.edge-aw_layout_metrics.bottom_margin-24;
}
int AW_DeathBoxButtonAt(int count,int vw,int vh,int px,int py) {
    int i,r[4];
    for(i=0;i<count;i++){
        AW_DeathBoxButtonRect(count,i,vw,vh,r);
        if(px>=r[0] && px<r[0]+r[2] && py>=r[1] && py<r[1]+r[3])return i;
    }
    return -1;
}
