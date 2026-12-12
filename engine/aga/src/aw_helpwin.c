/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBG-HELP-WINDOW-73 (aw_helpwin.h): the console help window. dbg help opens it by default (aw_console_help_displaystyle
 * 2; 1 keeps the console listing), dbg help win always: drawn like the inventory window, in the console's place while
 * the console is down. The title "AmiWind Console Help" in the original title bar (the game's font, as every window
 * title); everything else in the console font (aw_console_glyphs.c): the group titles, two columns (the command words
 * in one colour, what they do in another, wrapped at the words) and, under the list box, the grey line saying what the
 * keys do. The list keys of every list window scroll it (aw_listnav.h, INVENTORY-ARROWS-SCROLL-62: Up/Down, W/S, the
 * wheel, Page Up/Down, Home/End).
 * HELPWIN-SEARCH-TOPICS-73: everything is listed by default, and the grey line reads "Esc to exit, I for index, F to
 * find". F opens the find line at the top of the list: what is typed narrows the list to the commands whose words or
 * text hold it, by the list box's rule (aw_listbox_rules.c AW_ListBoxMatches, as dbg tp's place search narrows its list:
 * letters and digits, any case, spaces and punctuation not counted), each under its group's title; Backspace widens it
 * again; Enter or a click on a row keeps it (the keys scroll again); an empty result says so in the list. Esc first
 * clears the find (the full list at the clicked command, else at the first one shown), a second Esc leaves the window.
 * I shows the topic index: the groups as a list box (aw_listbox.h, the dialogue window's topic list: the picked row on
 * its band, the list keys, the pointer); Enter or a click opens the full list at that group's title, Esc or I goes back
 * to the list. The console has no pointer of its own: in_amiga.c hands the window the mouse's moves and keys.c its
 * left button while it is open (aw_console.c sets the hooks); a click on a row, a topic or a part of the grey line plays
 * Menu Click, as the game's windows (aw_inventory.h aw_worldui_sound, OpenMW 0.51 mwinput/mousemanager.cpp).
 * dbg help find WORDS opens it with the find filled, dbg help index at the index (aw_console.c).
 * ONE SOURCE: the rows are those of the command table as aw_console.c walks it (AW_ConsoleHelpWalk), the same walk the
 * console listing prints; nothing of a command's text is kept here.
 * DEBUG COSTS NOTHING BY DEFAULT: nothing is held or done while it is closed (one pointer, tested when the console is
 * drawn, when it takes a key and when the mouse moves). Opening reads the table once and keeps its text (at most the
 * table's cap and the marks), one 12-byte entry per row and a few bytes per group until it closes; the open line on the
 * console says how much. A find is matched over the kept text on each typed letter, never on a frame. */
#include "quakedef.h"
#include "aw_tryalloc.h"
#include "aw_listnav.h"
#include "aw_listbox.h"
#include "aw_helpwin.h"

#define HW_TITLE "AmiWind Console Help"
#define HW_TOP 22                       /* the first row's letters (the list box from y 18, as the active effects list) */
#define HW_ROW 8
#define HW_VISIBLE 19
#define HW_X 10
#define HW_CMD 19                       /* the command column in letters (4 pixels each): the longest words today, 18 */
#define HW_TEXT_X (HW_X+(HW_CMD+1)*4)   /* the explanation column, one letter after the commands */
#define HW_TEXT 52                      /* its letters: to x 298, before the scroll bar */
#define HW_WIDE 72                      /* a group title, a note or words too long for their column: the whole row */
#define HW_SCROLL_X 304
#define HW_SCROLL_W 10
#define HW_BAND_X (HW_X-2)              /* a row's band (a group title's background, a row's place in the report) */
#define HW_BAND_W (HW_SCROLL_X-4-HW_BAND_X)
#define HW_BAR_Y 181                    /* the footer's band under the list box (its parts are the click targets);
                                         * the list box's own frame is the only rule above it, no line of its own */
#define HW_FOOTER_Y 183
#define HW_POOL (AW_DEBUG_CATALOGUE_BYTES+8192L)  /* the table's text (aw_helpwin.h's cap at most) and the marks */

/* the grey line's parts: each says a key and is a click target that does what the key does (KEY_NAME in the report) */
typedef struct {const char *text,*key_name;int key;} hw_part_t;
static const hw_part_t foot_list[]={{"Esc to exit","Esc",K_ESCAPE},{"I for index","I",'i'},{"F to find","F",'f'}};
static const hw_part_t foot_kept[]={{"Esc clears the find","Esc",K_ESCAPE},{"I for index","I",'i'},{"F to find","F",'f'}};
static const hw_part_t foot_typing[]={{"Enter keeps the find","Enter",K_ENTER},{"Esc clears it","Esc",K_ESCAPE}};
static const hw_part_t foot_index[]={{"Enter opens a topic","Enter",K_ENTER},{"Esc back to the list","Esc",K_ESCAPE}};
#define HW_PARTS(a) ((int)(sizeof(a)/sizeof((a)[0])))
#define HW_FOOT 64                      /* the longest grey line's letters and its end */

typedef struct {unsigned char kind,len,space,unused;long words,text;} hw_row_t;
typedef struct {
    char *pool;long used;int cut;       /* the walked text: tag byte, string, NUL (G/g group, C words + A text, N note) */
    hw_row_t *row;int rows,cap,last;    /* the rows shown (CAP: the full list's, the most a find can show) */
    int top,start,mode,found,entries,groups,shown;
    char word[32],group[32];
    unsigned long filter;
    /* HELPWIN-SEARCH-TOPICS-73: the view (0 the list, 1 the topic index), the find line taking the keys, the find
     * (its text in the list box's search: no rows of its own, the match is the list box's), the clicked command (its
     * words in the pool, -1 none), the pointer (shown after the first move or click), the groups (the title's place in
     * the pool, its commands) and the index's list box */
    int view,typing,mx,my,pointer;
    long keep;
    aw_listbox_t find,index;
    long *gat;int *gnum,*gshown;
    int c_group,c_band,c_cmd,c_text,c_note,c_grey,c_gold,c_black,c_dark,c_pick;
} hw_t;
static hw_t *hw;

int AW_HelpWinActive(void){return hw!=NULL;}
void AW_HelpWinClose(void){
    if(!hw)return;
    if(hw->row)free(hw->row);
    if(hw->gat)free(hw->gat);
    if(hw->pool)free(hw->pool);
    free(hw);hw=NULL;
}
/* the walk's rows into the pool: mode 0 every row and the notes, 1 the rows whose words start with the word, 2 every
 * row and the notes, the first group the word names marked (its title is where the view opens) */
static void put(hw_t *w,char tag,const char *a,const char *b){
    long n=(long)strlen(a),m=(long)strlen(b);
    if(w->cut || w->used+n+m+2>HW_POOL){w->cut=1;return;}
    w->pool[w->used++]=tag;memcpy(w->pool+w->used,a,n);memcpy(w->pool+w->used+n,b,m);
    w->used+=n+m;w->pool[w->used++]=0;
}
static void collect(void *ctx,const char *group,const char *words,const char *arguments,const char *mark){
    hw_t *w=(hw_t *)ctx;int named;
    if(!group){if(w->mode!=1)put(w,'N',arguments,"");return;}
    if(w->mode==1 && !AW_ConsoleHelpPrefix(words,w->word))return;
    if(w->cut || w->used+(long)strlen(words)+(long)strlen(arguments)+(long)strlen(mark)+(long)strlen(group)+8>HW_POOL){
        w->cut=1;return;
    }
    if(strcmp(w->group,group)){
        named=w->mode==2 && !w->found && AW_ConsoleHelpGroup(group,w->word);
        strncpy(w->group,group,sizeof(w->group)-1);w->group[sizeof(w->group)-1]=0;
        put(w,named?'g':'G',group,"");w->groups++;
        if(named)w->found=1;
    }
    put(w,'C',words,"");put(w,'A',arguments,mark);w->entries++;
}
/* the rows: counted (FILL 0), then written */
static int add(hw_t *w,int fill,int n,int kind,long words,long text,int len,int space){
    if(fill && n<w->cap){
        hw_row_t *r=&w->row[n];
        r->kind=(unsigned char)kind;r->len=(unsigned char)len;r->space=(unsigned char)space;r->unused=0;
        r->words=words;r->text=text;
    }
    w->last=kind;return n+1;
}
/* TEXT wrapped at the words into rows of at most WIDTH letters (a word longer than a row is cut); the first row is
 * FIRST (with WORDS), the others NEXT. A space at a wrap is left out and the next row says so (its SPACE); a space
 * that ends the text is kept as a row of its own, so the rows give the text back exactly. */
static int wrap(hw_t *w,int fill,int n,int first,int next,long words,long text,int width){
    const char *t=w->pool+text;int len,rest,space=0,kind=first;
    do{
        rest=(int)strlen(t);
        if(rest<=width)len=rest;
        else{
            for(len=width;len>0 && t[len]!=' ';len--);
            if(!len)len=width;
        }
        n=add(w,fill,n,kind,kind==first?words:-1L,(long)(t-w->pool),len,space);
        t+=len;space=0;kind=next;
        if(*t==' ' && t[1]){t++;space=1;}
    }while(*t);
    return n;
}
static int group_rows(hw_t *w,int fill,int n,long s,int named){
    int len=(int)strlen(w->pool+s);
    if(n)n=add(w,fill,n,AW_HELP_BLANK,-1L,s,0,0);
    if(named)w->start=n;
    return add(w,fill,n,AW_HELP_GROUP,-1L,s,len<HW_WIDE?len:HW_WIDE,0);
}
/* the find's rule: the command's words or its text hold what was typed (the list box's match, as dbg tp's places) */
static int held(const hw_t *w,long words,long text){
    return AW_ListBoxMatches(w->pool+words,w->find.search) || AW_ListBoxMatches(w->pool+text,w->find.search);
}
/* every row, or with a find the commands it holds, each group's title before its first one shown (no notes) */
static int layout(hw_t *w,int fill){
    long at=0,words=-1,s,pending=-1;int n=0,finding=w->find.search[0]!=0;char tag;
    w->last=0;w->shown=0;
    while(at<w->used){
        tag=w->pool[at++];s=at;at+=(long)strlen(w->pool+s)+1;
        if(tag=='G' || tag=='g'){
            if(finding)pending=s;
            else n=group_rows(w,fill,n,s,tag=='g');
        }else if(tag=='N'){
            if(finding)continue;
            if(n && w->last!=AW_HELP_NOTE)n=add(w,fill,n,AW_HELP_BLANK,-1L,s,0,0);
            n=wrap(w,fill,n,AW_HELP_NOTE,AW_HELP_NOTE,-1L,s,HW_WIDE);
        }else if(tag=='C')words=s;
        else if(tag=='A' && words>=0){
            if(finding && !held(w,words,s)){words=-1;continue;}
            if(pending>=0){n=group_rows(w,fill,n,pending,0);pending=-1;}
            /* words longer than their column take the row alone; what they do starts on the next */
            if((int)strlen(w->pool+words)>HW_CMD){
                n=add(w,fill,n,AW_HELP_COMMAND,words,s,0,0);
                if(w->pool[s])n=wrap(w,fill,n,AW_HELP_MORE,AW_HELP_MORE,-1L,s,HW_TEXT);
            }else n=wrap(w,fill,n,AW_HELP_COMMAND,AW_HELP_MORE,words,s,HW_TEXT);
            w->shown++;words=-1;
        }
    }
    return n;
}
static int walk(hw_t *w,int mode){
    w->used=0;w->cut=w->found=w->entries=w->groups=0;w->group[0]=0;w->mode=mode;
    return AW_ConsoleHelpWalk(collect,w,mode!=1);
}
/* the find line is shown while it takes the keys and while a find is kept: the rows start one row lower */
static int find_shown(const hw_t *w){return w->typing || w->find.search[0];}
static int list_visible(const hw_t *w){return find_shown(w)?HW_VISIBLE-1:HW_VISIBLE;}
static int list_y(const hw_t *w){return HW_TOP+(find_shown(w)?HW_ROW:0);}
static int last_top(const hw_t *w){int last=w->rows-list_visible(w);return last<0?0:last;}
static void clamp_top(hw_t *w){int last=last_top(w);if(w->top>last)w->top=last;if(w->top<0)w->top=0;}
static void relayout(hw_t *w){w->rows=layout(w,1);if(w->rows>w->cap)w->rows=w->cap;clamp_top(w);}
/* the command row I belongs to (its words in the pool), -1 for a title, a note or a blank row */
static long row_command(const hw_t *w,int i){
    for(;i>=0 && i<w->rows;i--){
        if(w->row[i].kind==AW_HELP_COMMAND)return w->row[i].words;
        if(w->row[i].kind!=AW_HELP_MORE)return -1;
    }
    return -1;
}
static int command_row(const hw_t *w,long words){
    int i;for(i=0;i<w->rows;i++)if(w->row[i].kind==AW_HELP_COMMAND && w->row[i].words==words)return i;return -1;
}
/* the topics: each group's title in the pool and its commands, in the walk's order */
static void groups_fill(hw_t *w){
    long at=0,s;int g=-1;char tag;
    while(at<w->used){
        tag=w->pool[at++];s=at;at+=(long)strlen(w->pool+s)+1;
        if(tag=='G' || tag=='g'){if(++g<w->groups){w->gat[g]=s;w->gnum[g]=0;}}
        else if(tag=='C' && g>=0 && g<w->groups)w->gnum[g]++;
    }
}
static const char *topic_label(void *ctx,int i){hw_t *w=(hw_t *)ctx;return w->pool+w->gat[i];}
/* the group of row I: the title at or above it (the first group above the first title) */
static int row_group(const hw_t *w,int i){
    int g;
    for(;i>=0;i--)if(i<w->rows && w->row[i].kind==AW_HELP_GROUP)
        for(g=0;g<w->groups;g++)if(w->gat[g]==w->row[i].text)return g;
    return 0;
}
static void click_sound(void){
    extern int (*aw_worldui_sound)(const char *id);   /* aw_worldui.c (aw_inventory.h): a window's sound by SOUN id */
    extern int AW_UIClickSound(void);   /* aw_ui.c: the menus' click sound on (UI-CLICK-SOUND-TOGGLE-73) */
    if(aw_worldui_sound && AW_UIClickSound())aw_worldui_sound("Menu Click");
}
int AW_HelpWinOpen(const char *word){
    hw_t *w;int rows,i;unsigned long extra;
    AW_HelpWinClose();
    if(!(w=(hw_t *)AW_TryCalloc(1,sizeof(*w))))return -1;
    if(!(w->pool=(char *)AW_TryMalloc((unsigned long)HW_POOL))){free(w);return -1;}
    w->filter=2166136261UL;w->keep=-1;w->mx=160;w->my=100;
    if(word && *word){
        for(i=0;word[i] && i<(int)sizeof(w->word)-1;i++)w->word[i]=word[i];
        w->word[i]=0;
        for(i=0;w->word[i];i++)w->filter=(w->filter^(unsigned char)w->word[i])*16777619UL;
        if(!walk(w,1)){free(w->pool);free(w);return -1;}
        if(!w->entries){
            if(!walk(w,2)){free(w->pool);free(w);return -1;}
            if(!w->found){free(w->pool);free(w);return 0;}
        }
    }else if(!walk(w,0)){free(w->pool);free(w);return -1;}
    rows=layout(w,0);
    extra=(unsigned long)w->groups*(sizeof(long)+2*sizeof(int));
    if(rows<1 || !(w->row=(hw_row_t *)AW_TryMalloc((unsigned long)rows*sizeof(hw_row_t)))){free(w->pool);free(w);return -1;}
    if(w->groups && !(w->gat=(long *)AW_TryMalloc(extra))){free(w->row);free(w->pool);free(w);return -1;}
    if(w->gat){w->gnum=(int *)(w->gat+w->groups);w->gshown=w->gnum+w->groups;groups_fill(w);}
    w->cap=rows;w->rows=layout(w,1);
    AW_ListBoxReset(&w->find,0,NULL,NULL,NULL,1);   /* the find's text only: the rows are the window's */
    w->top=w->mode==2?w->start:0;
    clamp_top(w);
    w->c_group=AW_UIColor(255,224,128);w->c_band=AW_UIColor(48,39,22);w->c_cmd=AW_UIColor(223,199,144);
    w->c_text=AW_UIColor(196,196,196);w->c_note=AW_UIColor(150,135,104);w->c_grey=AW_UIColor(144,144,144);
    w->c_gold=AW_UIColor(223,199,144);w->c_black=AW_UIColor(0,0,0);
    w->c_dark=AW_UIColor(29,23,17);w->c_pick=AW_UIColor(62,53,36);   /* the dialogue window's find band and picked row */
    hw=w;
    Con_Printf("Help window: %d commands in %d groups, %d rows (%ld bytes while open); Esc closes it\n",w->entries,
               w->groups,w->rows,(long)(sizeof(*w)+HW_POOL+(long)w->rows*(long)sizeof(hw_row_t)+(long)extra));
    if(w->cut)Con_Printf("Help window: not every command fitted; dbg help here lists them all\n");
    return 1;
}
/* the find's text changed: the list from its top */
static void find_changed(hw_t *w){w->top=0;w->keep=-1;relayout(w);}
static void find_set(hw_t *w,const char *text){
    int i;
    w->find.search[0]=0;
    for(i=0;text && text[i];i++)AW_ListBoxType(&w->find,(unsigned char)text[i]);
    find_changed(w);
}
/* the find goes: the full list at the clicked command, else at the first command the find showed at the top */
static void find_clear(hw_t *w){
    long keep=w->keep;int i;
    for(i=w->top;keep<0 && i<w->rows;i++)keep=row_command(w,i);
    w->find.search[0]=0;w->typing=0;relayout(w);
    i=keep>=0?command_row(w,keep):-1;
    w->top=i>=0?i:0;clamp_top(w);
}
static void index_open(hw_t *w){
    int g=row_group(w,w->top);
    w->view=1;w->typing=0;
    AW_ListBoxReset(&w->index,w->groups,topic_label,w,w->gshown,HW_VISIBLE);
    w->index.selection=g;AW_ListBoxSetVisible(&w->index,HW_VISIBLE);
}
/* a topic chosen: the full list (no find) with that group's title at the top */
static void index_choose(hw_t *w){
    int g=AW_ListBoxSelected(&w->index),i;
    if(g<0)return;
    w->view=0;w->typing=0;w->keep=-1;w->find.search[0]=0;relayout(w);
    for(i=0;i<w->rows;i++)if(w->row[i].kind==AW_HELP_GROUP && w->row[i].text==w->gat[g]){w->top=i;break;}
    clamp_top(w);
}
int AW_HelpWinOpenFind(const char *text){
    int r=AW_HelpWinOpen(NULL);
    if(r<=0)return r;
    find_set(hw,text);
    if(!hw->find.search[0])hw->typing=1;   /* dbg help find alone: the find line takes the keys */
    else Con_Printf("Help window: %d of %d commands hold \"%s\"; Esc clears the find\n",hw->shown,hw->entries,
                    hw->find.search);
    return r;
}
int AW_HelpWinOpenIndex(void){
    int r=AW_HelpWinOpen(NULL);
    if(r>0)index_open(hw);
    return r;
}
static const hw_part_t *footer(const hw_t *w,int *count){
    if(w->view){*count=HW_PARTS(foot_index);return foot_index;}
    if(w->typing){*count=HW_PARTS(foot_typing);return foot_typing;}
    if(w->find.search[0]){*count=HW_PARTS(foot_kept);return foot_kept;}
    *count=HW_PARTS(foot_list);return foot_list;
}
/* the grey line (its parts joined by ", ") and where part I starts in it; returns its letters */
static int footer_text(const hw_t *w,char *out,int *starts){
    int n,i,len=0;const hw_part_t *p=footer(w,&n);
    out[0]=0;
    for(i=0;i<n;i++){
        if(i){strcat(out,", ");len+=2;}
        if(starts)starts[i]=len;
        strcat(out,p[i].text);len+=(int)strlen(p[i].text);
    }
    return len;
}
/* the line of the list (the index's or the rows') under the pointer, -1 off it */
static int pointer_line(const hw_t *w,int top_y,int visible){
    int line;
    if(w->mx<HW_BAND_X || w->mx>=HW_BAND_X+HW_BAND_W || w->my<top_y-1)return -1;
    line=(w->my-(top_y-1))/HW_ROW;
    return line<visible?line:-1;
}
/* a left click: the key it stands for (a part of the grey line), else 0 when it was dealt with here */
static int click(hw_t *w){
    int i,n,len,line,x0,vis,y0,starts[4];long c;char text[HW_FOOT+1];const hw_part_t *p;
    w->pointer=1;
    if(w->my>=HW_BAR_Y && w->my<HW_BAR_Y+HW_ROW){
        p=footer(w,&n);len=footer_text(w,text,starts);x0=(320-len*4)/2;
        for(i=0;i<n;i++)if(w->mx>=x0+starts[i]*4 && w->mx<x0+(starts[i]+(int)strlen(p[i].text))*4){
            click_sound();return p[i].key;
        }
        return 0;
    }
    if(w->view){
        if((line=pointer_line(w,HW_TOP,HW_VISIBLE))>=0 && AW_ListBoxClick(&w->index,line)==AW_LB_CHOSEN){
            click_sound();index_choose(w);
        }
        return 0;
    }
    vis=list_visible(w);y0=list_y(w);
    /* the scroll bar: the view goes to where it was clicked */
    if(w->rows>vis && w->mx>=HW_SCROLL_X && w->mx<HW_SCROLL_X+HW_SCROLL_W && w->my>=y0 && w->my<y0+vis*HW_ROW){
        w->top=(int)((long)(w->my-y0)*(last_top(w)+1)/(vis*HW_ROW));clamp_top(w);return 0;
    }
    /* a command's row: it is picked, and a find being typed is kept */
    if((line=pointer_line(w,y0,vis))>=0 && (c=row_command(w,w->top+line))>=0){
        w->keep=c;w->typing=0;clamp_top(w);click_sound();
    }
    return 0;
}
static int index_key(hw_t *w,int key){
    if(key==K_ESCAPE || key=='i' || key=='I'){w->view=0;return 1;}
    if(key==K_ENTER){if(AW_ListBoxKey(&w->index,AW_LBKEY_CHOOSE)==AW_LB_CHOSEN)index_choose(w);return 1;}
    AW_ListNavKey(key,&w->index.selection,&w->index.top,w->index.shown_count,HW_VISIBLE);
    return 1;
}
static int typing_key(hw_t *w,int key){
    int n=(int)strlen(w->find.search);
    if(key==K_ESCAPE){find_clear(w);return 1;}   /* the first Esc clears the find; the next leaves the window */
    if(key==K_ENTER){w->typing=0;clamp_top(w);return 1;}
    if(key==K_BACKSPACE){AW_ListBoxKey(&w->find,AW_LBKEY_BACKSPACE);if((int)strlen(w->find.search)!=n)find_changed(w);return 1;}
    /* the list keys that type nothing scroll while the line takes the letters (W and S are letters here) */
    if(key==K_UPARROW || key==K_DOWNARROW || key==K_PGUP || key==K_PGDN || key==K_HOME || key==K_END ||
       key==K_MWHEELUP || key==K_MWHEELDOWN){
        AW_ListNavKey(key,&w->top,NULL,last_top(w)+1,list_visible(w));return 1;
    }
    if(AW_ListBoxType(&w->find,key) && (int)strlen(w->find.search)!=n)find_changed(w);
    return 1;
}
int AW_HelpWinKey(int key){
    hw_t *w=hw;
    if(!w)return 0;
    if(key==K_MOUSE1){key=click(w);if(!key)return 1;}
    if(w->view)return index_key(w,key);
    if(w->typing)return typing_key(w,key);
    if(key==K_ESCAPE){if(w->find.search[0])find_clear(w);else AW_HelpWinClose();return 1;}
    if(key=='f' || key=='F'){w->typing=1;clamp_top(w);return 1;}
    if(key=='i' || key=='I'){index_open(w);return 1;}
    /* the view scrolls a row at a time: the list rule's selection is the first row shown, over every place it can take */
    AW_ListNavKey(key,&w->top,NULL,last_top(w)+1,list_visible(w));
    return 1;   /* every other key is the window's while it is open: the input line under it stays as it was */
}
/* in_amiga.c through aw_console_help_mouse: the pointer moves over the window (the index's row under it is picked) */
int AW_HelpWinMouse(int dx,int dy){
    hw_t *w=hw;int line;
    if(!w)return 0;
    w->mx+=dx;w->my+=dy;
    if(w->mx<0)w->mx=0;
    if(w->mx>319)w->mx=319;
    if(w->my<0)w->my=0;
    if(w->my>199)w->my=199;
    if(dx || dy)w->pointer=1;
    if(w->view && (dx || dy) && (line=pointer_line(w,HW_TOP,HW_VISIBLE))>=0 && w->index.top+line<w->index.shown_count)
        w->index.selection=w->index.top+line;
    return 1;
}
void AW_HelpWinPointer(int *x,int *y){*x=hw?hw->mx:160;*y=hw?hw->my:100;}
int AW_HelpWinRows(void){return hw?hw->rows:0;}
int AW_HelpWinTop(void){return hw?hw->top:0;}
int AW_HelpWinVisible(void){return hw?list_visible(hw):HW_VISIBLE;}
int AW_HelpWinState(void){return !hw?AW_HELPWIN_CLOSED:hw->view?AW_HELPWIN_INDEX:hw->typing?AW_HELPWIN_FIND:AW_HELPWIN_LIST;}
const char *AW_HelpWinFind(void){return hw?hw->find.search:"";}
int AW_HelpWinShown(void){return hw?hw->shown:0;}
const char *AW_HelpWinPicked(void){return hw && hw->keep>=0?hw->pool+hw->keep:NULL;}
int AW_HelpWinTopics(void){return hw?hw->groups:0;}
int AW_HelpWinTopic(int i,const char **name,int *commands){
    if(!hw || i<0 || i>=hw->groups)return 0;
    if(name)*name=hw->pool+hw->gat[i];
    if(commands)*commands=hw->gnum[i];
    return 1;
}
int AW_HelpWinTopicPicked(void){return hw && hw->view?AW_ListBoxSelected(&hw->index):-1;}
static void row_text(const hw_row_t *r,char *out,int capacity){
    int n=r->len<capacity-1?r->len:capacity-1;
    memcpy(out,hw->pool+r->text,(size_t)n);out[n]=0;
}
int AW_HelpWinRow(int i,int *kind,const char **words,char *text,int capacity,int *space){
    const hw_row_t *r;
    if(!hw || i<0 || i>=hw->rows || capacity<1)return 0;
    r=&hw->row[i];
    if(kind)*kind=r->kind;
    if(words)*words=r->kind==AW_HELP_COMMAND?hw->pool+r->words:NULL;
    row_text(r,text,capacity);
    if(space)*space=r->space;
    return 1;
}
unsigned long AW_HelpWinScreenMark(void){
    unsigned long m;int i;
    if(!hw)return 0;
    m=((unsigned long)hw->top*2654435761UL)^((unsigned long)hw->rows<<11)^hw->filter^(unsigned long)hw->mode;
    m^=((unsigned long)hw->view<<3)^((unsigned long)hw->typing<<4)^((unsigned long)(hw->keep+1)<<5);
    m^=(unsigned long)(hw->index.selection+1)*40503UL^((unsigned long)hw->index.top<<21);
    for(i=0;hw->find.search[i];i++)m=(m^(unsigned char)hw->find.search[i])*16777619UL;
    return m?m:1;
}
/* the find line and its count, the rows (the picked command on its band, the one under the pointer brighter), or
 * what an empty find says */
static void draw_list(hw_t *w){
    int i,n,y,len,vis=list_visible(w),y0=list_y(w),line;long cmd,hover=-1;const hw_row_t *r;const char *words;
    char piece[HW_WIDE+1],text[48];
    if(find_shown(w)){
        AW_UIFill(HW_BAND_X,HW_TOP-1,HW_BAND_W,HW_ROW-1,w->c_dark);
        sprintf(text,"Find: %s%s",w->find.search,w->typing?"_":"");len=(int)strlen(text);
        AW_SmallStringColor(HW_X,HW_TOP,len*4,text,w->c_gold);
        sprintf(text,"%d of %d commands",w->shown,w->entries);len=(int)strlen(text);
        AW_SmallStringColor(HW_SCROLL_X-6-len*4,HW_TOP,len*4,text,w->c_note);
        if(!w->rows && w->find.search[0]){
            sprintf(text,"No command holds \"%s\"",w->find.search);len=(int)strlen(text);
            AW_SmallStringColor(HW_X,y0,len*4,text,w->c_note);
        }
    }
    if(w->pointer && (line=pointer_line(w,y0,vis))>=0)hover=row_command(w,w->top+line);
    cmd=row_command(w,w->top);
    for(i=0;i<vis && (n=w->top+i)<w->rows;i++){
        r=&w->row[n];y=y0+i*HW_ROW;row_text(r,piece,sizeof(piece));
        if(r->kind==AW_HELP_COMMAND)cmd=r->words;
        else if(r->kind!=AW_HELP_MORE)cmd=-1;
        if(cmd>=0 && cmd==w->keep)AW_UIFill(HW_BAND_X,y-1,HW_BAND_W,HW_ROW-1,w->c_pick);
        if(r->kind==AW_HELP_GROUP){
            AW_UIFill(HW_BAND_X,y-1,HW_BAND_W,HW_ROW-1,w->c_band);
            AW_SmallStringColor(HW_X,y,HW_WIDE*4,piece,w->c_group);
        }else if(r->kind==AW_HELP_COMMAND){
            words=w->pool+r->words;len=(int)strlen(words);
            AW_SmallStringColor(HW_X,y,(len>HW_CMD?HW_WIDE:HW_CMD)*4,words,cmd==hover?w->c_group:w->c_cmd);
            if(r->len)AW_SmallStringColor(HW_TEXT_X,y,HW_TEXT*4,piece,w->c_text);
        }else if(r->kind==AW_HELP_MORE)AW_SmallStringColor(HW_TEXT_X,y,HW_TEXT*4,piece,w->c_text);
        else if(r->kind==AW_HELP_NOTE && r->len)AW_SmallStringColor(HW_X,y,HW_WIDE*4,piece,w->c_note);
    }
    if(w->rows>vis)AW_UIScrollbar(HW_SCROLL_X,y0,vis*HW_ROW,w->rows,vis,w->top);
}
/* the topics: each group's title and its commands; the picked one on the dialogue list's band */
static void draw_index(hw_t *w){
    int i,g,y,len;char text[24];
    for(i=0;i<HW_VISIBLE && (g=w->index.top+i)<w->index.shown_count;i++){
        y=HW_TOP+i*HW_ROW;
        if(g==w->index.selection)AW_UIFill(HW_BAND_X,y-1,HW_BAND_W,HW_ROW-1,w->c_pick);
        AW_SmallStringColor(HW_X,y,HW_WIDE*4,w->pool+w->gat[w->index.shown[g]],w->c_group);
        sprintf(text,"%d commands",w->gnum[w->index.shown[g]]);len=(int)strlen(text);
        AW_SmallStringColor(HW_SCROLL_X-6-len*4,y,len*4,text,w->c_text);
    }
    if(w->index.shown_count>HW_VISIBLE)
        AW_UIScrollbar(HW_SCROLL_X,HW_TOP,HW_VISIBLE*HW_ROW,w->index.shown_count,HW_VISIBLE,w->index.top);
}
int AW_HelpWinDraw(void){
    hw_t *w=hw;int len;char text[HW_FOOT+1];
    if(!w)return 0;
    if(key_dest!=key_console){AW_HelpWinClose();return 0;}   /* the console went up (toggled, a menu, a window) */
    AW_UIFill(0,0,320,200,w->c_black);AW_UIBox(2,2,316,196);
    AW_UISmallBegin();
    if(!aw_title_bar || !aw_title_bar(6,6,308,HW_TITLE))AW_UITextCentred(6,6,308,12,HW_TITLE,w->c_gold);
    AW_UISmallEnd();
    AW_UIBox(4,18,312,160);
    if(w->view)draw_index(w);else draw_list(w);
    len=footer_text(w,text,NULL)*4;
    AW_SmallStringColor((320-len)/2,HW_FOOTER_Y,len,text,w->c_grey);
    if(w->pointer && !AW_UICursor(w->mx,w->my)){AW_UIFill(w->mx,w->my,2,6,w->c_gold);AW_UIFill(w->mx,w->my,6,2,w->c_gold);}
    scr_copyeverything=1;
    return 1;
}

/* DBG-SCREEN-REPORT-73 (aw_screen.h, docs/DEBUG_SCREEN_REPORT.md, schema aw-screen 1): the window in the screen report,
 * called only while a report is made; it reads the window, never changes it. The window "dbghelp" (modal: it takes the
 * keys), its frame and title; each row shown as drawn (the same rectangles the console letters cover, so the frame's
 * own record of them is the same text): a group's title "heading", a command's words "label", what it does "line", a
 * note, the find line, an empty find's line, a topic and the grey line at the bottom "text"; then the targets: each
 * command row shown (id row:WORDS, its band; clicked, it is picked: "sel"), or in the index each topic (id topic:NAME),
 * the scroll bar while the list scrolls (its key Page Down) and each part of the grey line (its key: Esc, I, F, Enter);
 * the pointer once it has moved (HELPWIN-SEARCH-TOPICS-73).
 * Compiled once the screen report is in the tree (aw_screen.h); aw_screen.c calls it. */
#if defined(__has_include)
#if __has_include("aw_screen.h")
#include "aw_screen.h"
#endif
#endif
#ifdef AW_SCREEN_H
void AW_HelpWinScreen(const aw_screen_sink_t *k);
static void hw_rect(int r[4],int x,int y,int w,int h){r[0]=x;r[1]=y;r[2]=w;r[3]=h;}
static void screen_text(const aw_screen_sink_t *k,const char *kind,int x,int y,const char *text){
    int r[4],len=(int)strlen(text);
    if(len){hw_rect(r,x,y,4*len-1,5);k->text(k->report,"dbghelp",kind,r,text);}
}
void AW_HelpWinScreen(const aw_screen_sink_t *k){
    extern qboolean keydown[256];
    static const int frame[4]={2,2,316,196};
    int i,n,y,len,r[4],vis,y0,line,parts,starts[4],x0;long cmd,hover=-1;const hw_row_t *row;const char *words;
    char piece[HW_WIDE+1],text[HW_FOOT+1];const hw_part_t *p;
    if(!hw || key_dest!=key_console || k->window(k->report,"dbghelp",HW_TITLE,1,frame)<0)return;
    vis=list_visible(hw);y0=list_y(hw);
    if(hw->view){
        for(i=0;i<HW_VISIBLE && (n=hw->index.top+i)<hw->index.shown_count;i++)
            screen_text(k,"text",HW_X,HW_TOP+i*HW_ROW,hw->pool+hw->gat[hw->index.shown[n]]);
    }else{
        if(find_shown(hw)){
            sprintf(text,"Find: %s%s",hw->find.search,hw->typing?"_":"");screen_text(k,"text",HW_X,HW_TOP,text);
            if(!hw->rows && hw->find.search[0]){
                sprintf(text,"No command holds \"%s\"",hw->find.search);screen_text(k,"text",HW_X,y0,text);
            }
        }
        for(i=0;i<vis && (n=hw->top+i)<hw->rows;i++){
            row=&hw->row[n];y=y0+i*HW_ROW;row_text(row,piece,sizeof(piece));len=(int)strlen(piece);
            if(row->kind==AW_HELP_GROUP)screen_text(k,"heading",HW_X,y,piece);
            else if(row->kind==AW_HELP_COMMAND){
                int wl;words=hw->pool+row->words;wl=(int)strlen(words);
                if(wl>HW_WIDE)wl=HW_WIDE;
                hw_rect(r,HW_X,y,4*wl-1,5);k->text(k->report,"dbghelp","label",r,words);
                if(len)screen_text(k,"line",HW_TEXT_X,y,piece);
            }else if(row->kind==AW_HELP_MORE)screen_text(k,"line",HW_TEXT_X,y,piece);
            else if(row->kind==AW_HELP_NOTE)screen_text(k,"text",HW_X,y,piece);
        }
    }
    p=footer(hw,&parts);len=footer_text(hw,text,starts);x0=(320-4*len)/2;
    screen_text(k,"text",x0,HW_FOOTER_Y,text);
    if(hw->view){
        for(i=0;i<HW_VISIBLE && (n=hw->index.top+i)<hw->index.shown_count;i++){
            words=hw->pool+hw->gat[hw->index.shown[n]];hw_rect(r,HW_BAND_X,HW_TOP+i*HW_ROW-1,HW_BAND_W,HW_ROW-1);
            k->target(k->report,"dbghelp","row","topic",words,r,words,NULL,1,0,n==hw->index.selection,NULL);
        }
    }else{
        if(hw->pointer && (line=pointer_line(hw,y0,vis))>=0)hover=row_command(hw,hw->top+line);
        for(i=0;i<vis && (n=hw->top+i)<hw->rows;i++){
            row=&hw->row[n];if(row->kind!=AW_HELP_COMMAND)continue;
            cmd=row->words;words=hw->pool+cmd;hw_rect(r,HW_BAND_X,y0+i*HW_ROW-1,HW_BAND_W,HW_ROW-1);
            k->target(k->report,"dbghelp","row","row",words,r,words,NULL,1,cmd==hover,cmd==hw->keep,NULL);
        }
        if(hw->rows>vis){
            hw_rect(r,HW_SCROLL_X,y0,HW_SCROLL_W,vis*HW_ROW);
            k->target(k->report,"dbghelp","bar","bar","list",r,"",NULL,1,0,0,"PgDn");
        }
    }
    for(i=0;i<parts;i++){
        hw_rect(r,x0+4*starts[i],HW_BAR_Y,4*(int)strlen(p[i].text),HW_ROW);
        k->target(k->report,"dbghelp","button","button",p[i].key==K_ESCAPE && !hw->view && !hw->typing &&
                  !hw->find.search[0]?"close":p[i].key_name,r,p[i].text,NULL,1,0,0,p[i].key_name);
    }
    if(hw->pointer)k->pointer(k->report,"dbghelp",hw->mx,hw->my,keydown[K_MOUSE1]!=0);
}
#endif
