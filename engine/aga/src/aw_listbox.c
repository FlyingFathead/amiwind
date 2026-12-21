/* SPDX-License-Identifier: GPL-2.0-or-later
 * The console-font list box in the game (aw_listbox.h; the rules: aw_listbox_rules.c). One box at a time, on the
 * world windows' modal (aw_worldui.c AW_WorldUIOpenPanel), drawn in the CONSOLE font over the game:
 *   +------------------------------------+
 *   |               title                |
 *   | Find: seyda_                       |
 *   |  Seyda Neen                     |# |
 *   |  ...                            |  |
 *   | 1 of 214    Enter: go   Esc: close |
 *   +------------------------------------+
 * Typing filters (letters and digits; Backspace), Up/Down/PgUp/PgDn/Home/End and the wheel move, Enter or a click
 * on a row chooses (and closes the box, except a box that stays: the repair window, GEAR-DURABILITY-REPAIR-PLAY-73),
 * the scroll bar scrolls, Escape / F10 close. A box with categories (TP-MENU-CATEGORY-FILTER-66) has a
 * row of buttons under the title (Left/Right or a click choose one; the search filters within it). A box with a step
 * (DBG-SET-ATTRIBUTES-73, the attribute menu) draws a triangle at each end of every row: Left/Right or a click on one
 * changes that row's value and the box stays open. A box with filters (GYM-MENU-SPAR-PICKER-75, dbg spawn's Hostile /
 * Not hostile) has a second row of buttons under it, none on at first: a click turns one on (or off again),
 * Shift+Left/Right go through them; it combines with the category and the search. While open it holds only the
 * shown-row list (one
 * int per row, freed on close); the rows themselves stay with the caller.
 */
#include "quakedef.h"
#include "aw_listbox.h"
#include "aw_statswin.h"
#include "aw_format.h"
#include "aw_tryalloc.h"

extern qboolean keydown[256];   /* keys.c: Shift held (the filter row's keys) */

#define BOX_X 24
#define BOX_Y 10
#define BOX_W 272
#define BOX_H 180
#define PAD 6
#define SCROLL_W 10

static aw_listbox_t box;
static aw_listbox_spec_t spec;
static int *shown,active,opened_count;   /* opened_count: the room of the shown list (the count the box opened with) */
/* DBG-FACETRACK-73: where the keys are in a box with a setting row: 0 the list, 1 the switch row, 2 the setting row */
enum {BOTTOM_LIST,BOTTOM_CHECK,BOTTOM_SETTING};
static int bottom;

int AW_ListBoxActive(void){return active;}
/* REPAIR-ALL-WORD-75 (aw_listbox.h): the open box's selected row */
int AW_ListBoxActiveSelected(void){return active?AW_ListBoxSelected(&box):-1;}
/* GEAR-DURABILITY-REPAIR-PLAY-73 (aw_listbox.h): the caller's rows changed while the box is open */
void AW_ListBoxRows(int count){
    if(!active)return;
    if(count>opened_count)count=opened_count;
    box.count=spec.count=count<0?0:count;
    if(box.count)AW_ListBoxFilter(&box);
    else box.shown_count=0;
}
/* The view behind the box (aw_ui.c AW_ModalWorldHidden, screen.c; set at the first box). The world waits while a
 * box is open, so its view does not change: the first frame renders it and the box keeps a copy (one byte per
 * pixel, only while open); every later frame restores the copy instead of rendering the world again
 * (TP-PICKER-OPEN-FRAME-COST-57: the live view behind the box cost 100 ms a frame against 16 closed). Without
 * the memory for the copy the view is rendered every frame, as before. */
extern int (*aw_listbox_over_world)(void);   /* 0 closed, 1 render the view, 2 the copy is kept */
extern int (*aw_listbox_restore)(void);      /* 1 when the kept copy was put back */
static byte *backdrop;
static long backdrop_bytes;
static int backdrop_held,backdrop_w,backdrop_h;
static int over_world(void){
    if(!active)return 0;
    if(backdrop_held && (backdrop_w!=(int)vid.width || backdrop_h!=(int)vid.height))backdrop_held=0;
    return backdrop_held?2:1;
}
static int restore(void){
    int y;
    if(!active || !backdrop_held || backdrop_w!=(int)vid.width || backdrop_h!=(int)vid.height || !vid.buffer)return 0;
    for(y=0;y<backdrop_h;y++)memcpy(vid.buffer+y*vid.rowbytes,backdrop+(long)y*backdrop_w,(size_t)backdrop_w);
    return 1;
}
static void keep(void){
    int y;
    if(backdrop_held || !backdrop || !vid.buffer || (long)vid.width*(long)vid.height>backdrop_bytes)return;
    backdrop_w=(int)vid.width;backdrop_h=(int)vid.height;
    for(y=0;y<backdrop_h;y++)memcpy(backdrop+(long)y*backdrop_w,vid.buffer+y*vid.rowbytes,(size_t)backdrop_w);
    backdrop_held=1;
}

static int char_w(void){int w=AW_ConsoleCharWidth();return w<1?8:w;}
static int char_h(void){int h=AW_ConsoleCharHeight();return h<1?8:h;}
static int row_h(void){return char_h()+2;}
/* TP-MENU-CATEGORY-FILTER-66: the category buttons, a row under the title when the box has them */
static int buttons_y(void){return BOX_Y+PAD+char_h()+4;}
/* GYM-MENU-SPAR-PICKER-75: the filter buttons (dbg spawn's Hostile / Not hostile), a row under the category row */
static int filters_y(void){return buttons_y()+(box.categories?char_h()+8:0);}
static int search_y(void){return filters_y()+(box.filters?char_h()+8:0);}
static int list_y(void){return search_y()+char_h()+8;}
static int footer_y(void){return BOX_Y+BOX_H-PAD-char_h();}
/* DBG-SPAWN-MENU-67: the selected row's detail line and the switch row, over the footer when the box has them */
static int line_step(void){return char_h()+3;}
/* DBG-FACETRACK-73: the setting row (spec.setting) the lowest, over the footer; the switch row over it */
static int setting_y(void){return footer_y()-line_step();}
static int check_y(void){return footer_y()-line_step()*(spec.setting?2:1);}
static int detail_y(void){return footer_y()-line_step()*(1+(spec.check?1:0)+(spec.setting?1:0));}
static int extra_h(void){return line_step()*((spec.detail?1:0)+(spec.check?1:0)+(spec.setting?1:0));}
static int list_h(void){int h=footer_y()-4-extra_h()-list_y();return h<row_h()?row_h():h;}
static int list_rows(void){return list_h()/row_h();}
static int scroll_x(void){return BOX_X+BOX_W-PAD-SCROLL_W;}
/* the right edge of the rows: left of the scroll bar when there is one */
static int rows_right(void){return box.shown_count>box.visible?scroll_x()-2:BOX_X+BOX_W-PAD;}
/* DBG-SET-ATTRIBUTES-73: a box with a step (spec.step) draws a triangle at each end of every row, the race page's
 * shape (aw_ui_arrow.h AW_UIArrow: line J from the tip 2J+1 long) at the row's height, at most its 7 lines; its box is
 * DEPTH wide and 2*DEPTH-1 high, top left at (X,Y) */
static int step_depth(void){int d=(row_h()-1)/2;return d<2?2:d>7?7:d;}
static int step_left_end(void){return BOX_X+PAD+step_depth()+3;}             /* a click left of it steps down */
static int step_right_start(int right){return right-step_depth()-3;}          /* a click from it on steps up */
static void step_arrow(int x,int y,int right_way,int colour){
    int j,n=step_depth();
    for(j=0;j<n;j++)AW_UIFill(right_way?x+n-1-j:x+j,y+n-1-j,1,j*2+1,colour);
}

static void text(int x,int y,const char *s,int right){
    int w=char_w();
    for(;s && *s && x+w<=right;s++,x+=w)AW_ConsoleCharacter(x,y,(unsigned char)*s);
}
/* DBG-GIVE-MONEY-62: a row's label up to a tab in the console ink, what follows the tab one space on in the dimmer
 * ink (the item picker's record id beside the name; the large font's coloured half, the small font's muted colour) */
static void row_text(int x,int y,const char *s,int right){
    int w=char_w(),dim=AW_UIColor(150,135,104);
    for(;s && *s && *s!='\t' && x+w<=right;s++,x+=w)AW_ConsoleCharacter(x,y,(unsigned char)*s);
    if(!s || *s!='\t')return;
    for(s++,x+=w;*s && x+w<=right;s++,x+=w)AW_ConsoleCharacterRed(x,y,(unsigned char)*s,dim);
}
static void centred(int y,const char *s){
    int w=(int)strlen(s)*char_w(),x=BOX_X+(BOX_W-w)/2;
    if(x<BOX_X+PAD)x=BOX_X+PAD;
    text(x,y,s,BOX_X+BOX_W-PAD);
}
static void release(void){
    free(shown);shown=NULL;active=0;
    free(backdrop);backdrop=NULL;backdrop_bytes=0;backdrop_held=0;
    memset(&box,0,sizeof(box));
}
static void closed(void){
    aw_listbox_spec_t was=spec;
    release();memset(&spec,0,sizeof(spec));
    if(was.closed)was.closed(was.ctx);
}
static void draw(void){
    char line[80];int i,y,rows,right,bar,dark=AW_UIColor(29,23,17),pick=AW_UIColor(62,53,36);
    keep();                                    /* the first frame's rendered view, before the box covers it */
    AW_ListBoxSetVisible(&box,rows=list_rows());
    AW_UIBox(BOX_X,BOX_Y,BOX_W,BOX_H);
    centred(BOX_Y+PAD,spec.title?spec.title:"");
    if(box.categories){
        int n=box.categories,w=(BOX_W-2*PAD)/n,k,x;const char *name;
        for(k=0;k<n;k++){
            x=BOX_X+PAD+k*w;name=spec.category_names && spec.category_names[k]?spec.category_names[k]:"";
            AW_UIFill(x+1,buttons_y()-2,w-2,char_h()+4,k==box.chosen?pick:dark);
            text(x+(w-(int)strlen(name)*char_w())/2,buttons_y(),name,x+w-1);
        }
    }
    if(box.filters){   /* the filter row: the button on marked, none marked while every row is shown */
        int n=box.filters,w=(BOX_W-2*PAD)/n,k,x;const char *name;
        for(k=0;k<n;k++){
            x=BOX_X+PAD+k*w;name=spec.filter_names && spec.filter_names[k]?spec.filter_names[k]:"";
            AW_UIFill(x+1,filters_y()-2,w-2,char_h()+4,k+1==box.filtered?pick:dark);
            text(x+(w-(int)strlen(name)*char_w())/2,filters_y(),name,x+w-1);
        }
    }
    AW_UIFill(BOX_X+PAD,search_y()-2,BOX_W-2*PAD,char_h()+4,dark);
    Q_snprintf(line,sizeof(line),"Find: %s_",box.search);
    text(BOX_X+PAD+2,search_y(),line,BOX_X+BOX_W-PAD-2);
    bar=box.shown_count>rows;
    right=bar?scroll_x()-2:BOX_X+BOX_W-PAD;
    for(i=0;i<rows && box.top+i<box.shown_count;i++){
        y=list_y()+i*row_h();
        if(box.top+i==box.selection)AW_UIFill(BOX_X+PAD,y-1,right-(BOX_X+PAD),row_h(),pick);
        if(spec.step){   /* the row's triangles, its text between them */
            int gold=AW_UIColor(223,199,144),ay=y-1+(row_h()-(2*step_depth()-1))/2;
            step_arrow(BOX_X+PAD+1,ay,0,gold);
            step_arrow(right-2-step_depth(),ay,1,gold);
            row_text(step_left_end()+1,y,spec.label(spec.ctx,box.shown[box.top+i]),step_right_start(right)-1);
        }else row_text(BOX_X+PAD+char_w(),y,spec.label(spec.ctx,box.shown[box.top+i]),right-2);
    }
    if(!box.shown_count)centred(list_y(),"No match");
    if(bar)AW_UIScrollbar(scroll_x(),list_y()-1,rows*row_h(),box.shown_count,rows,box.top);
    if(spec.detail && box.shown_count)
        row_text(BOX_X+PAD,detail_y(),spec.detail(spec.ctx,AW_ListBoxSelected(&box)),BOX_X+BOX_W-PAD);
    if(spec.check){   /* a box drawn in the font's cell, an x in it when on, then the words */
        if(bottom==BOTTOM_CHECK)AW_UIFill(BOX_X+PAD,check_y()-1,BOX_W-2*PAD,char_h()+2,pick);
        AW_UIFill(BOX_X+PAD,check_y()-1,char_w()+1,char_h()+2,dark);
        if(spec.checked && *spec.checked)AW_ConsoleCharacter(BOX_X+PAD,check_y(),'x');
        text(BOX_X+PAD+char_w()+4,check_y(),spec.check,BOX_X+BOX_W-PAD);
    }
    if(spec.setting){   /* DBG-FACETRACK-73: the setting row, marked while the keys are on it */
        if(bottom==BOTTOM_SETTING)AW_UIFill(BOX_X+PAD,setting_y()-1,BOX_W-2*PAD,char_h()+2,pick);
        text(BOX_X+PAD,setting_y(),spec.setting(spec.ctx),BOX_X+BOX_W-PAD);
    }
    if(spec.setting && bottom!=BOTTOM_LIST && spec.help)Q_snprintf(line,sizeof(line),"%s",spec.help);
    else if(spec.setting)
        Q_snprintf(line,sizeof(line),"%d of %d  Tab: options  Enter: go",box.shown_count?box.selection+1:0,box.shown_count);
    else Q_snprintf(line,sizeof(line),"%d of %d  Enter: go  Esc: close",box.shown_count?box.selection+1:0,box.shown_count);
    text(BOX_X+PAD,footer_y(),line,BOX_X+BOX_W-PAD);
}
static int choose(void){
    int row=AW_ListBoxSelected(&box);
    if(row>=0 && spec.chosen)spec.chosen(spec.ctx,row);
    /* a box that stays is open for the next choice while it has rows; else the modal closes it (closed() runs) */
    return spec.stays && active && box.count>0;
}
/* DBG-SET-ATTRIBUTES-73: the selected row's value one step (spec.step); the box stays open */
static int step_row(int delta){
    int row=AW_ListBoxSelected(&box);
    if(row>=0)spec.step(spec.ctx,row,delta);
    return 1;
}
/* DBG-FACETRACK-73: the keys of a box with a setting row while they reach its bottom rows (Tab, Down past the last row,
 * Up back, Left/Right the setting); 1 = the key was theirs */
static int bottom_key(int k){
    int last=spec.check?BOTTOM_CHECK:BOTTOM_SETTING;
    if(k==K_TAB){bottom=bottom==BOTTOM_LIST?last:bottom==BOTTOM_CHECK?BOTTOM_SETTING:BOTTOM_LIST;return 1;}
    if(bottom==BOTTOM_LIST){
        if((k==K_DOWNARROW) && box.shown_count && box.selection>=box.shown_count-1){bottom=last;return 1;}
        return 0;
    }
    if(k==K_DOWNARROW){if(bottom==BOTTOM_CHECK)bottom=BOTTOM_SETTING;return 1;}
    if(k==K_UPARROW){bottom=bottom==BOTTOM_SETTING && spec.check?BOTTOM_CHECK:BOTTOM_LIST;return 1;}
    if(k==K_LEFTARROW || k==K_RIGHTARROW){if(spec.setting_step)spec.setting_step(spec.ctx,k==K_RIGHTARROW?1:-1);return 1;}
    return 0;
}
static int key(int k,int mouse_x,int mouse_y){
    int r=AW_LB_NONE,top;
    /* GYM-MENU-SPAR-PICKER-75: Shift+Left/Right the filter row (Left/Right alone stay the category row's) */
    if(box.filters && keydown[K_SHIFT] && (k==K_LEFTARROW || k==K_RIGHTARROW)){
        AW_ListBoxKey(&box,k==K_RIGHTARROW?AW_LBKEY_FILTER_NEXT:AW_LBKEY_FILTER_PREV);return 1;}
    if(spec.setting && bottom_key(k))return 1;
    if(spec.setting && k==K_MOUSE1 && mouse_x>=BOX_X+PAD && mouse_x<BOX_X+BOX_W-PAD && mouse_y>=setting_y()-1 &&
       mouse_y<setting_y()+char_h()+2){   /* a click on the setting row: its left half a step down, the right one up */
        bottom=BOTTOM_SETTING;
        if(spec.setting_step)spec.setting_step(spec.ctx,mouse_x<BOX_X+BOX_W/2?-1:1);
        return 1;
    }
    if(spec.step && (k==K_LEFTARROW || k==K_RIGHTARROW))return step_row(k==K_RIGHTARROW?1:-1);
    if(spec.step && k==K_MOUSE1 && mouse_y>=list_y()-1 && mouse_y<list_y()-1+box.visible*row_h() &&
       box.top+(mouse_y-(list_y()-1))/row_h()<box.shown_count &&
       mouse_x>=BOX_X+PAD && mouse_x<rows_right() && (mouse_x<step_left_end() || mouse_x>=step_right_start(rows_right()))){
        AW_ListBoxClick(&box,(mouse_y-(list_y()-1))/row_h());   /* the click selects the row; its triangle steps it */
        return step_row(mouse_x<step_left_end()?-1:1);
    }
    switch(k){
    case K_UPARROW:case K_MWHEELUP:r=AW_ListBoxKey(&box,AW_LBKEY_UP);break;
    case K_DOWNARROW:case K_MWHEELDOWN:case K_TAB:r=AW_ListBoxKey(&box,AW_LBKEY_DOWN);break;
    case K_PGUP:r=AW_ListBoxKey(&box,AW_LBKEY_PAGEUP);break;
    case K_PGDN:r=AW_ListBoxKey(&box,AW_LBKEY_PAGEDOWN);break;
    case K_HOME:r=AW_ListBoxKey(&box,AW_LBKEY_HOME);break;
    case K_END:r=AW_ListBoxKey(&box,AW_LBKEY_END);break;
    case K_LEFTARROW:r=AW_ListBoxKey(&box,AW_LBKEY_LEFT);break;
    case K_RIGHTARROW:r=AW_ListBoxKey(&box,AW_LBKEY_RIGHT);break;
    case K_BACKSPACE:case K_DEL:r=AW_ListBoxKey(&box,AW_LBKEY_BACKSPACE);break;
    case K_ENTER:r=AW_ListBoxKey(&box,AW_LBKEY_CHOOSE);break;
    case K_MOUSE1:
        if(box.shown_count>box.visible){
            top=AW_UIScrollHit(mouse_x,mouse_y,scroll_x(),list_y()-1,box.visible*row_h(),box.shown_count,box.visible,box.top);
            if(top>=0){AW_ListBoxScroll(&box,top);return 1;}
        }
        if(box.categories && mouse_x>=BOX_X+PAD && mouse_x<BOX_X+BOX_W-PAD && mouse_y>=buttons_y()-2 &&
           mouse_y<buttons_y()+char_h()+2){
            AW_ListBoxChoose(&box,(mouse_x-(BOX_X+PAD))/((BOX_W-2*PAD)/box.categories));return 1;
        }
        if(box.filters && mouse_x>=BOX_X+PAD && mouse_x<BOX_X+BOX_W-PAD && mouse_y>=filters_y()-2 &&
           mouse_y<filters_y()+char_h()+2){
            AW_ListBoxFilterChoose(&box,1+(mouse_x-(BOX_X+PAD))/((BOX_W-2*PAD)/box.filters));return 1;
        }
        if(spec.check && spec.checked && mouse_x>=BOX_X+PAD && mouse_x<BOX_X+BOX_W-PAD && mouse_y>=check_y()-1 &&
           mouse_y<check_y()+char_h()+2){*spec.checked=!*spec.checked;return 1;}
        if(mouse_x>=BOX_X+PAD && mouse_x<BOX_X+BOX_W-PAD && mouse_y>=list_y()-1 &&
           mouse_y<list_y()-1+box.visible*row_h())
            r=AW_ListBoxClick(&box,(mouse_y-(list_y()-1))/row_h());
        else if(mouse_x>=BOX_X+PAD && mouse_x<BOX_X+BOX_W-PAD && mouse_y>=list_y()-1 && !extra_h())
            r=AW_ListBoxClick(&box,(mouse_y-(list_y()-1))/row_h());
        else if(mouse_x<BOX_X || mouse_x>=BOX_X+BOX_W || mouse_y<BOX_Y || mouse_y>=BOX_Y+BOX_H)r=AW_LB_CLOSED;
        break;
    default:
        if(k==' ' && spec.check && spec.checked)*spec.checked=!*spec.checked;
        else if(k>=32 && k<127)AW_ListBoxType(&box,k);
        break;
    }
    if(r==AW_LB_CHOSEN)return choose();
    return r!=AW_LB_CLOSED;
}
int AW_ListBoxOpen(const aw_listbox_spec_t *s){
    keydest_t was=key_dest;
    if(active || !s || !s->label || s->count<1)return 0;
    if(!(shown=(int *)AW_TryCalloc((size_t)s->count,sizeof(int)))){Con_Printf("List: not enough memory.\n");return 0;}
    spec=*s;active=1;opened_count=s->count;aw_listbox_over_world=over_world;aw_listbox_restore=restore;bottom=BOTTOM_LIST;
    backdrop_bytes=(long)vid.width*(long)vid.height;backdrop_held=0;
    if(!(backdrop=(byte *)AW_TryMalloc((unsigned long)backdrop_bytes)))backdrop_bytes=0;
    AW_ListBoxReset(&box,s->count,s->label,s->ctx,shown,list_rows());
    if(s->category && s->categories>1)AW_ListBoxCategories(&box,s->category,s->categories);
    if(s->filter && s->filters>0)AW_ListBoxFilters(&box,s->filter,s->filters);
    AW_ListBoxSetVisible(&box,list_rows());
    /* typed in the console: the box replaces it (as the scene picker does) */
    if(key_dest==key_console)key_dest=key_game;
    if(!AW_WorldUIOpenPanel(draw,key,closed)){
        key_dest=was;release();memset(&spec,0,sizeof(spec));
        return 0;
    }
    return 1;
}
