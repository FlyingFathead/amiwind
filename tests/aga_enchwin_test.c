/* SPDX-License-Identifier: GPL-2.0-or-later
 * ENCHANT-WINDOW-73: the Enchanting window's choices (engine/aga/src/aw_enchwin.c, docs/ENCHANTING_WINDOW.md), host
 * tested without the engine. The drawing calls are stand-ins here (what is drawn, and that nothing touches, overlaps or
 * is cut, is measured by tests/aga_ui_layout_test.c); this test asks every key and click what it gives the caller:
 * typing names the item ('w' and 's' too), Tab walks the stops and passes over the ones that cannot act, Enter acts on
 * the stop, Esc closes the topmost screen (a picker goes back, the editor cancels, the main screen closes), the list keys
 * (aw_listnav.h) move the effects and the pickers' rows, a picker keeps its rows by name and filters them as the list
 * boxes do (AW_ListBoxMatches), the editor steps a value within its limits and a choice only when there is more than one,
 * a bar follows the pointer, Delete only on an effect already on the item, Create is shown refused while the points
 * used are above the capacity, and every target of the screen report is the place the click test uses. */
#include "quakedef.h"
#include <assert.h>
#include "aw_layout.h"
#include "aw_enchwin.h"

/* ---- the drawing: stand-ins (counted, so a screen is seen to draw) ---- */
static int fills,boxes,texts;
int AW_UIColor(int r,int g,int b){return (r+g+b)&255;}
void AW_UIFill(int x,int y,int w,int h,int c){(void)x;(void)y;(void)w;(void)h;(void)c;fills++;}
void AW_UIBox(int x,int y,int w,int h){(void)x;(void)y;(void)w;(void)h;boxes++;}
void AW_UIThinBox(int x,int y,int w,int h,int lit){(void)x;(void)y;(void)w;(void)h;(void)lit;boxes++;}
void AW_UIButtonFocus(int x,int y,int w,int h,const char *t,int f,int c){(void)x;(void)y;(void)w;(void)h;(void)t;(void)f;(void)c;boxes++;}
void AW_UIButtonInner(int x,int y,int w,int h,int *ix,int *iy,int *iw,int *ih){*ix=x+4;*iy=y+4;*iw=w-8;*ih=h-8;}
void AW_UIScrollbar(int x,int y,int height,int total,int visible,int top){(void)x;(void)y;(void)height;(void)total;(void)visible;(void)top;}
/* the bar's rule as aw_ui.c's (scroll_metrics, AW_UIScrollHit): the arrows' 10 rows at each end, the thumb's share of
 * the rail between them, the top row for the thumb's place */
int AW_UIScrollHit(int mx,int my,int x,int y,int height,int total,int visible,int top){
    int rail=height-20,range=total-visible,thumb,travel,position;
    if(mx<x || mx>=x+10 || my<y || my>=y+height || range<=0 || visible<1 || height<32)return -1;
    if(my<y+10)return top>0?top-1:0;
    if(my>=y+height-10)return top<range?top+1:range;
    thumb=rail*visible/total;if(thumb<8)thumb=8;if(thumb>rail)thumb=rail;
    travel=rail-thumb;position=my-y-10-thumb/2;if(position<0)position=0;if(position>travel)position=travel;
    return travel?(position*range+travel/2)/travel:0;
}
void AW_UISmallBegin(void){}
void AW_UISmallEnd(void){}
void AW_UITextCentred(int x,int y,int w,int h,const char *t,int c){(void)x;(void)y;(void)w;(void)h;(void)t;(void)c;texts++;}
void AW_SmallStringColor(int x,int y,int w,const char *t,int c){(void)x;(void)y;(void)w;(void)t;(void)c;texts++;}

static aw_ew_view_t v;static aw_enchwin_t w;static aw_ew_target_t tg[48];
static aw_ew_action_t key(int k){return AW_EnchWinKey(&w,k,0,0);}
static int targets(void){return AW_EnchWinTargets(&w,tg,48);}
static const aw_ew_target_t *target(const char *id){
    int n=targets(),i;
    for(i=0;i<n;i++)if(!strcmp(tg[i].id,id))return &tg[i];
    return NULL;
}
static int cx(const aw_ew_target_t *t){return t->rect[0]+t->rect[2]/2;}
static int cy(const aw_ew_target_t *t){return t->rect[1]+t->rect[3]/2;}
/* a click on the middle of the target ID */
static aw_ew_action_t click(const char *id){
    const aw_ew_target_t *t=target(id);int x,y;
    assert(t);x=cx(t);y=cy(t);
    return AW_EnchWinKey(&w,K_MOUSE1,x,y);
}
static int holds(const int *r,int x,int y){return x>=r[0] && x<r[0]+r[2] && y>=r[1] && y<r[1]+r[3];}
/* THE CLICK TEST IS THE TARGETS: at the middle of every target the pointer is on exactly one, the last one listed that
 * holds the point (an arrow or a bar over its row), and nowhere outside them is any */
static void hover_is_targets(const char *screen){
    static aw_ew_target_t copy[48];int n=targets(),i,j,last,on;
    memcpy(copy,tg,sizeof(copy));
    for(i=0;i<n;i++){
        int x=cx(&copy[i]),y=cy(&copy[i]);
        AW_EnchWinPointer(&w,x,y);targets();
        for(last=-1,j=0;j<n;j++)if(holds(copy[j].rect,x,y))last=j;
        for(on=0,j=0;j<n;j++)if(tg[j].hover){on++;assert(j==last);}
        assert(on==1);
    }
    AW_EnchWinPointer(&w,1,1);targets();
    for(j=0;j<n;j++)assert(!tg[j].hover);
    printf("%s: %d targets, the pointer on each is on that place ok\n",screen,n);
}
/* the caller's description of an effect: the one the window asked for last */
static int described;
static const char *say_effect(void *ctx,int effect){(void)ctx;described=effect;return "The effect's description.";}
static void effects(int n){
    int k;
    for(k=0;k<n;k++){v.effect[k].effect=(short)(10+k);v.effect[k].cost=10;sprintf(v.effect[k].name,"Effect %d",k);
        sprintf(v.effect[k].line,"Effect %d 5 pts for 10 secs on Touch",k);}
    v.effects=n;
}
static void rows(const char **names,int n){
    int k;
    memset(v.row,0,sizeof(v.row));
    for(k=0;k<n;k++){sprintf(v.row[k].id,"id%d",k);strcpy(v.row[k].name,names[k]);strcpy(v.row[k].right,"1");v.row[k].effect=(short)k;}
    v.rows=n;
}

int main(void){
    aw_ew_action_t a;const aw_ew_target_t *t;int one,two,i,n;
    static const char *items[4]={"Silver Staff","common shirt","Exquisite Robe","Iron Dagger"};
    static const char *names[20];static char many[20][16];
    aw_ew_draw_t d;

    memset(&v,0,sizeof(v));v.chance=-1;strcpy(v.cast,"Cast When Used");v.cast_steps=1;
    AW_EnchWinOpen(&w,&v);
    assert(w.screen==AW_EW_MAIN && !strcmp(AW_EnchWinName(&w),"enchanting") && w.focus==AW_EW_FOCUS_NAME);
    memset(&d,0,sizeof(d));AW_EnchWinDraw(&w,&d,0);assert(boxes && texts);

    /* 1. TYPING NAMES THE ITEM, every printable key ('w' and 's' too, the list keys elsewhere); Backspace takes one off */
    a=key('w');assert(a.kind==AW_EW_NAME && a.value=='w' && !a.click);
    a=key('S');assert(a.kind==AW_EW_NAME && a.value=='S');
    a=key(K_BACKSPACE);assert(a.kind==AW_EW_NONE);            /* the caller's name is still empty */
    strcpy(v.name,"ab");a=key(K_BACKSPACE);assert(a.kind==AW_EW_NAME && a.value==-1);
    strcpy(v.name,"A Name Typed To Its Last Letter");a=key('x');assert(a.kind==AW_EW_NONE);   /* full: 31 of 31 */
    v.name[0]=0;

    /* 2. TAB walks the stops, passing over the list (no effects) and the cast type (one only); ENTER acts on each */
    w.focus=AW_EW_FOCUS_NAME;
    key(K_TAB);assert(w.focus==AW_EW_FOCUS_ITEM);
    key(K_TAB);assert(w.focus==AW_EW_FOCUS_SOUL);
    key(K_TAB);assert(w.focus==AW_EW_FOCUS_ADD);
    key(K_TAB);assert(w.focus==AW_EW_FOCUS_CREATE);
    key(K_TAB);assert(w.focus==AW_EW_FOCUS_CANCEL);
    key(K_TAB);assert(w.focus==AW_EW_FOCUS_NAME);
    a=key(K_ENTER);assert(a.kind==AW_EW_NONE && w.focus==AW_EW_FOCUS_ITEM);
    a=key(K_ENTER);assert(a.kind==AW_EW_OPEN_ITEMS && a.click);
    w.focus=AW_EW_FOCUS_SOUL;a=key(K_ENTER);assert(a.kind==AW_EW_OPEN_SOULS && a.click);
    w.focus=AW_EW_FOCUS_ADD;a=key(K_ENTER);assert(a.kind==AW_EW_OPEN_EFFECTS && a.click);
    w.focus=AW_EW_FOCUS_CREATE;a=key(K_ENTER);assert(a.kind==AW_EW_CREATE && a.click);
    w.focus=AW_EW_FOCUS_CANCEL;a=key(K_ENTER);assert(a.kind==AW_EW_CLOSE && a.click);
    /* Left and Right walk the button row (the cast type passed over while it has one choice) */
    w.focus=AW_EW_FOCUS_CANCEL;key(K_RIGHTARROW);assert(w.focus==AW_EW_FOCUS_ADD);
    key(K_LEFTARROW);assert(w.focus==AW_EW_FOCUS_CANCEL);
    v.cast_steps=3;key(K_RIGHTARROW);assert(w.focus==AW_EW_FOCUS_CAST);
    a=key(K_ENTER);assert(a.kind==AW_EW_STYLE && a.click);
    v.cast_steps=1;a=key(K_ENTER);assert(a.kind==AW_EW_NONE);
    /* ESC on the main screen closes the window (the caller: back to the conversation, or the window closes) */
    a=key(K_ESCAPE);assert(a.kind==AW_EW_CLOSE && !a.click);

    /* 3. THE EFFECTS LIST: the list keys (four rows shown), Enter edits the one selected; Tab stops on the list now */
    effects(6);AW_EnchWinRefresh(&w);w.focus=AW_EW_FOCUS_NAME;
    key(K_DOWNARROW);assert(w.sel==1 && w.focus==AW_EW_FOCUS_LIST);
    key(K_END);assert(w.sel==5 && w.top==2);
    key(K_HOME);assert(w.sel==0 && w.top==0);
    key(K_PGDN);assert(w.sel==4 && w.top==1);
    w.focus=AW_EW_FOCUS_SOUL;key(K_MWHEELUP);assert(w.sel==3 && w.focus==AW_EW_FOCUS_SOUL);   /* the wheel moves, keeps the stop */
    key(K_TAB);assert(w.focus==AW_EW_FOCUS_LIST);
    a=key(K_ENTER);assert(a.kind==AW_EW_EDIT && a.index==3 && a.click);

    /* 4. CREATE: shown refused (greyed) until an effect, an item and a soul are there and the points used are not above
     * the capacity (OpenMW onBuyButtonClicked refuses above it, equal is allowed); pressed it always asks the caller,
     * whose refusals are the game's lines */
    t=target("button:create");assert(t && !t->on && !strcmp(t->label,"Create"));
    strcpy(v.item_id,"exquisite_robe_01");strcpy(v.item_name,"Exquisite Robe");strcpy(v.gem_id,"misc_soulgem_grand");
    strcpy(v.gem_label,"Grand Soul Gem: Golden Saint");v.capacity=450;v.used=450;
    t=target("button:create");assert(t && t->on);
    v.used=451;t=target("button:create");assert(t && !t->on);
    a=click("button:create");assert(a.kind==AW_EW_CREATE && a.click);
    v.service=1;assert((t=target("button:buy")) && !strcmp(t->label,"Buy") && !target("button:create"));v.service=0;
    /* the caller's words where it gives them, the window's own where not */
    v.word[AW_EW_W_CREATE]="Erschaffen";assert(!strcmp(AW_EnchWinWord(&w,AW_EW_W_CREATE),"Erschaffen"));
    v.word[AW_EW_W_CREATE]="";assert(!strcmp(AW_EnchWinWord(&w,AW_EW_W_CREATE),"Create"));v.word[AW_EW_W_CREATE]=NULL;

    /* 5. THE CLICKS of the main screen: the slots open their pickers, a row edits its effect, the buttons */
    a=click("slot:item");assert(a.kind==AW_EW_OPEN_ITEMS && a.click && w.focus==AW_EW_FOCUS_ITEM);
    a=click("slot:soul");assert(a.kind==AW_EW_OPEN_SOULS && w.focus==AW_EW_FOCUS_SOUL);
    a=click("field:name");assert(a.kind==AW_EW_NONE && w.focus==AW_EW_FOCUS_NAME);
    a=click("button:add effect");assert(a.kind==AW_EW_OPEN_EFFECTS && a.click);
    a=click("button:cancel");assert(a.kind==AW_EW_CLOSE && a.click);
    assert(target("button:cancel") && !strcmp(target("button:cancel")->key,"Esc"));
    a=click("button:cast");assert(a.kind==AW_EW_NONE);v.cast_steps=3;a=click("button:cast");assert(a.kind==AW_EW_STYLE);
    w.top=1;n=targets();
    for(i=0;i<n && strcmp(tg[i].kind,"effect");i++);
    assert(i+1<n);a=AW_EnchWinKey(&w,K_MOUSE1,cx(&tg[i+1]),cy(&tg[i+1]));assert(a.kind==AW_EW_EDIT && a.index==2 && w.sel==2);
    assert((t=target("bar:list")));   /* six effects, four rows: the scroll bar, its bottom end shows the last ones */
    AW_EnchWinKey(&w,K_MOUSE1,t->rect[0]+2,t->rect[1]+t->rect[3]-1);assert(w.top==2 && w.drag==1);
    hover_is_targets("the main screen");

    /* 6. A PICKER: its rows by name, Enter picks the row under the selection (the caller's index), typing filters as the
     * list boxes do, 'w' and 's' type, Esc goes back to the main screen with its selection */
    w.sel=2;rows(items,4);AW_EnchWinShow(&w,AW_EW_ITEMS);
    assert(!strcmp(AW_EnchWinName(&w),"enchant-item") && w.shown_count==4 && w.sel==0 && w.main_sel==2);
    assert(w.shown[0]==1 && w.shown[1]==2 && w.shown[2]==3 && w.shown[3]==0);   /* common, Exquisite, Iron, Silver */
    a=key(K_ENTER);assert(a.kind==AW_EW_PICK_ITEM && a.index==1 && a.click);
    key(K_DOWNARROW);a=key(K_ENTER);assert(a.kind==AW_EW_PICK_ITEM && a.index==2);
    key('i');key('R');assert(w.shown_count==2 && w.shown[0]==1 && w.shown[1]==3 && w.sel==0 && !strcmp(w.filter,"iR"));
    key(K_BACKSPACE);assert(w.shown_count==4 && !strcmp(w.filter,"i"));   /* an i in every name */
    key('w');key('s');assert(w.shown_count==0 && !strcmp(w.filter,"iws"));
    a=key(K_ENTER);assert(a.kind==AW_EW_NONE);                             /* nothing shown: nothing picked */
    key(K_BACKSPACE);key(K_BACKSPACE);key(K_BACKSPACE);assert(w.shown_count==4);
    n=targets();for(i=0;i<n && strcmp(tg[i].kind,"item");i++);
    assert(i+3<n && !strcmp(tg[i+3].id,"item:silver staff") && !strcmp(tg[i+3].rec,"id0"));
    a=AW_EnchWinKey(&w,K_MOUSE1,cx(&tg[i+3]),cy(&tg[i+3]));assert(a.kind==AW_EW_PICK_ITEM && a.index==0 && a.click);
    assert((t=target("field:filter")) && t->sel);
    hover_is_targets("the item picker");
    a=key(K_ESCAPE);assert(a.kind==AW_EW_NONE && w.screen==AW_EW_MAIN && w.sel==2);
    /* its Cancel button does the same */
    AW_EnchWinShow(&w,AW_EW_SOULS);assert(!strcmp(AW_EnchWinName(&w),"enchant-soul"));
    a=click("button:cancel");assert(a.kind==AW_EW_NONE && a.click && w.screen==AW_EW_MAIN);
    /* twenty known effects: the scroll bar, a page is the rows shown, Enter adds the effect (the caller's row) */
    for(i=0;i<20;i++){sprintf(many[i],"Effect %02d",19-i);names[i]=many[i];}
    rows(names,20);AW_EnchWinShow(&w,AW_EW_EFFECTS);assert(!strcmp(AW_EnchWinName(&w),"enchant-effect"));
    assert(w.shown[0]==19 && target("bar:list"));
    key(K_PGDN);assert(w.sel==8 && w.top==1);
    a=key(K_ENTER);assert(a.kind==AW_EW_ADD_EFFECT && a.index==11 && a.click);
    n=targets();for(i=0;i<n && strcmp(tg[i].kind,"effect");i++);
    assert(i<n && !strcmp(tg[i].id,"effect:effect 01"));   /* the top row shown is the second by name */
    hover_is_targets("the effect picker");
    /* THE DESCRIPTION FOLLOWS THE LAST INPUT: the row under the pointer; after a key the row the keys are on, not the
     * row under the resting pointer (the box described the pointer's row while the keys walked the list) */
    d.describe=say_effect;
    n=targets();for(i=0;i<n && strcmp(tg[i].kind,"effect");i++);
    assert(i+2<n && w.top+2<w.shown_count);
    AW_EnchWinPointer(&w,cx(&tg[i+2]),cy(&tg[i+2]));assert(!w.keys);
    described=-1;AW_EnchWinDraw(&w,&d,0);assert(described==v.row[w.shown[w.top+2]].effect);
    one=w.top+2;key(K_DOWNARROW);assert(w.keys && w.sel!=one);
    described=-1;AW_EnchWinDraw(&w,&d,0);assert(described==v.row[w.shown[w.sel]].effect);
    AW_EnchWinPointer(&w,cx(&tg[i+2])+1,cy(&tg[i+2]));assert(!w.keys);       /* the pointer moves: the row under it */
    described=-1;AW_EnchWinDraw(&w,&d,0);assert(described==v.row[w.shown[w.top+2]].effect);
    d.describe=NULL;

    /* 7. THE EFFECT EDITOR: the rows the caller shows; Up/Down between them, Left/Right a value within its limits and a
     * choice only when there is more than one; Enter OK, Esc Cancel, Del Delete (only on an effect already on the item) */
    memset(&v.custom,0,sizeof(v.custom));v.custom.effect=79;v.custom.editing=0;
    strcpy(v.custom.name,"Fortify Attribute");strcpy(v.custom.school,"Restoration");
    v.custom.shown[AW_EW_F_RANGE]=1;v.custom.steps[AW_EW_F_RANGE]=1;strcpy(v.custom.text[AW_EW_F_RANGE],"Self");
    v.custom.shown[AW_EW_F_ARG]=1;v.custom.steps[AW_EW_F_ARG]=8;strcpy(v.custom.text[AW_EW_F_ARG],"Strength");
    for(i=AW_EW_F_MIN;i<=AW_EW_F_DURATION;i++){v.custom.shown[i]=1;v.custom.low[i]=1;v.custom.high[i]=i==AW_EW_F_DURATION?1440:100;v.custom.value[i]=1;}
    AW_EnchWinShow(&w,AW_EW_CUSTOM);
    assert(!strcmp(AW_EnchWinName(&w),"enchant-customize") && w.row==0);
    a=key(K_LEFTARROW);assert(a.kind==AW_EW_NONE);                          /* Self alone: no choice */
    v.custom.steps[AW_EW_F_RANGE]=2;a=key(K_RIGHTARROW);assert(a.kind==AW_EW_STEP && a.field==AW_EW_F_RANGE && a.value==1 && !a.click);
    key(K_DOWNARROW);assert(w.row==1);
    a=key(K_LEFTARROW);assert(a.kind==AW_EW_STEP && a.field==AW_EW_F_ARG && a.value==-1);
    assert((t=target("field:attribute")) && !strcmp(t->label,"Strength"));
    v.custom.arg_is_skill=1;assert(target("field:skill"));v.custom.arg_is_skill=0;
    key(K_DOWNARROW);a=key(K_RIGHTARROW);assert(a.kind==AW_EW_SET && a.field==AW_EW_F_MIN && a.value==2);
    a=key(K_LEFTARROW);assert(a.kind==AW_EW_NONE);                          /* at its lowest */
    v.custom.value[AW_EW_F_MIN]=100;a=key(K_RIGHTARROW);assert(a.kind==AW_EW_NONE);   /* at its highest */
    key(K_END);assert(w.row==4);key(K_DOWNARROW);assert(w.row==4);           /* Duration, the last row shown */
    key(K_HOME);assert(w.row==0);
    a=key(K_ENTER);assert(a.kind==AW_EW_OK && a.click);
    a=key(K_ESCAPE);assert(a.kind==AW_EW_CANCEL && !a.click);
    a=key(K_DEL);assert(a.kind==AW_EW_NONE && !target("button:delete"));    /* a new effect: no Delete */
    v.custom.editing=1;a=key(K_DEL);assert(a.kind==AW_EW_DELETE);
    a=click("button:delete");assert(a.kind==AW_EW_DELETE && a.click);
    a=click("button:ok");assert(a.kind==AW_EW_OK);
    a=click("button:cancel");assert(a.kind==AW_EW_CANCEL && a.click);
    /* the arrows and the bars with the pointer: a step, then the bar's ends; held, the bar follows the pointer */
    v.custom.value[AW_EW_F_MIN]=50;
    a=click("arrow:magnitude min more");assert(a.kind==AW_EW_SET && a.field==AW_EW_F_MIN && a.value==51 && a.click && w.row==2);
    a=click("arrow:magnitude min less");assert(a.kind==AW_EW_SET && a.value==49);
    t=target("bar:duration");assert(t);
    a=AW_EnchWinKey(&w,K_MOUSE1,t->rect[0],cy(t));assert(a.kind==AW_EW_NONE && w.drag==2+AW_EW_F_DURATION);   /* at 1 */
    a=AW_EnchWinDrag(&w,t->rect[0]+t->rect[2]+20,cy(t));assert(a.kind==AW_EW_SET && a.field==AW_EW_F_DURATION && a.value==1440);
    v.custom.value[AW_EW_F_DURATION]=1440;
    a=AW_EnchWinDrag(&w,t->rect[0]+t->rect[2]/2,cy(t)+30);assert(a.kind==AW_EW_SET && a.value>600 && a.value<840);
    assert((t=target("arrow:duration more")) && !t->on);                   /* at its highest: the arrow greyed */
    assert(!target("bar:range") && !target("bar:attribute"));               /* choices have no bar */
    hover_is_targets("the effect editor");
    /* back from a new effect's editor: the new effect, the last, is selected */
    v.custom.editing=0;effects(7);AW_EnchWinShow(&w,AW_EW_MAIN);assert(w.sel==6 && w.focus==AW_EW_FOCUS_LIST && w.top==3);

    /* 8. A LINE FOR THE PLAYER stays until its time or the next key */
    AW_EnchWinStatus(&w,"You cannot put more than eight effects on one item.",10.0);assert(w.status_until==10.0);
    key(K_DOWNARROW);assert(w.status_until==0);

    /* 9. THE ORIGINAL'S TWO PANES against the one list: a line's characters */
    AW_EnchWinPaneChars(&one,&two);assert(one==62 && two==31);
    printf("enchanting window choices: keys, Esc stack, pickers by name and filter, editor limits, Create's limit, "
           "targets = click test ok (a line: %d characters, %d on two panes)\n",one,two);
    return 0;
}
