/* SPDX-License-Identifier: GPL-2.0-or-later
 * The rules of dbg inventory use, dbg inventory equip and dbg magic select (aw_winkeys.h, DBG-WINDOW-KEYS-75): no engine
 * dependencies, host-tested (tests/aga_winkeys_test.c over stand-in windows; tests/aga_inventory_ui_test.c and
 * tests/aga_statswin_test.c over the real windows' code). A window is worked only by pressing its keys (W->press); what
 * each press did is read back from it (the selection, the list's tab, the count carried, worn or not, the window's
 * notice, the Magic window's selection), never set. The windows' own rules decide everything: the inventory's use key
 * does the selected item's one action (aw_worldui.c inventory_use_selected, as the original's and OpenMW 0.53's
 * mwgui/inventorywindow.cpp useItem: a potion drunk, an ingredient eaten, a scroll cast, a book read, a thing put on), the Magic window's Enter
 * selects the row's spell or item (aw_statswin.c magic_choose, as OpenMW 0.53 mwgui/spellwindow.cpp onSpellSelected and
 * onEnchantedItemSelected). */
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include "aw_winkeys.h"

#define CLOSE_PRESSES 3            /* Esc presses before a window that stays open is a failure (a box over it takes one) */
#define TABS 8                     /* the inventory's category tabs (aw_worldui.c inventory_key: Tab cycles 8) */

static int lower(int c){return c>='A' && c<='Z'?c+32:c;}
static int same(const char *a,const char *b){
    if(!a || !b)return 0;
    for(;*a && *b;a++,b++)if(lower((unsigned char)*a)!=lower((unsigned char)*b))return 0;
    return !*a && !*b;
}
static void lowered(const char *id,char *out,int size){
    int i;
    for(i=0;i<size-1 && id && id[i];i++)out[i]=(char)lower((unsigned char)id[i]);
    out[i]=0;
}
/* one line, its line end added, said through SAY */
static void sayf(void (*say)(void *,const char *),void *ctx,const char *fmt,...){
    char line[AW_WINKEYS_LINE];va_list ap;size_t n;
    va_start(ap,fmt);vsnprintf(line,sizeof(line)-1,fmt,ap);va_end(ap);
    n=strlen(line);line[n]='\n';line[n+1]=0;
    if(say)say(ctx,line);
}
static int count_word(const char *s,int *out){
    long n=0;
    if(!s || !*s)return 0;
    for(;*s;s++){
        if(*s<'0' || *s>'9')return 0;
        n=n*10+(*s-'0');
        if(n>AW_WINKEYS_COUNT_MAX)return 0;
    }
    *out=(int)n;
    return n>0;
}
const char *AW_WinKeysWord(int what){
    return what==AW_WINKEYS_USE?"inventory: use":what==AW_WINKEYS_EQUIP?"inventory: equip":
           what==AW_WINKEYS_SELECT?"magic: select":what==AW_WINKEYS_REPAIR?"inventory: repair":"winkeys";
}
int AW_WinKeysArgs(int argc,char **argv,aw_winkeys_args_t *a,char *why,int capacity){
    memset(a,0,sizeof(*a));
    if(argc<1){snprintf(why,(size_t)capacity,"expected use ITEM [COUNT], equip ITEM, select ITEM or repair");return 0;}
    if(same(argv[0],"use"))a->what=AW_WINKEYS_USE;
    else if(same(argv[0],"equip"))a->what=AW_WINKEYS_EQUIP;
    else if(same(argv[0],"select"))a->what=AW_WINKEYS_SELECT;
    else if(same(argv[0],"repair"))a->what=AW_WINKEYS_REPAIR;
    else{snprintf(why,(size_t)capacity,"%.40s: expected use ITEM [COUNT], equip ITEM, select ITEM or repair",argv[0]);return 0;}
    /* REPAIR-ALL-WORD-75: repair takes no item: every damaged piece, the tools the player carries */
    if(a->what==AW_WINKEYS_REPAIR){
        if(argc>1){snprintf(why,(size_t)capacity,"repair takes no item (every damaged weapon and armour piece carried, with "
                            "the repair tools carried)");return 0;}
        a->count=1;return 1;
    }
    /* from here a refusal keeps WHAT: the word's lines name it */
    if(argc<2 || !argv[1][0]){
        snprintf(why,(size_t)capacity,"expected the item's record id (or its name; a spell's name)");return 0;}
    if(argc>(a->what==AW_WINKEYS_USE?3:2)){
        snprintf(why,(size_t)capacity,"expected ITEM%s (a name of several words in quotes)",
                 a->what==AW_WINKEYS_USE?" [COUNT]":"");return 0;}
    if(strlen(argv[1])>=sizeof(a->item)){
        snprintf(why,(size_t)capacity,"%.40s...: no row has so long an id or name",argv[1]);return 0;}
    strcpy(a->item,argv[1]);
    a->count=1;
    if(argc==3 && !count_word(argv[2],&a->count)){
        snprintf(why,(size_t)capacity,"%.40s: the count is 1 to %d, not %.20s",argv[1],AW_WINKEYS_COUNT_MAX,argv[2]);return 0;}
    return 1;
}

/* ---------------------------------------------------------------- the inventory window */

int AW_WinKeysFind(const aw_winkeys_inventory_t *w,const char *item,char *id,char *name){
    int r,n,pass;char i[AW_WINKEYS_ID],nm[AW_WINKEYS_NAME];
    if(!item || !*item || (n=w->rows(w->ctx))<0)return -1;
    for(pass=0;pass<2;pass++)   /* its record id first, then its name */
        for(r=0;r<n;r++){
            i[0]=nm[0]=0;
            if(!w->row(w->ctx,r,i,sizeof(i),nm,sizeof(nm)))continue;
            if(pass?!same(nm,item):!same(i,item))continue;
            if(id){strncpy(id,i,AW_WINKEYS_ID-1);id[AW_WINKEYS_ID-1]=0;}
            if(name){strncpy(name,nm,AW_WINKEYS_NAME-1);name[AW_WINKEYS_NAME-1]=0;}
            return r;
        }
    return -1;
}
/* Home, then the Down arrow to row R, each press checked; 0 with WHY when a key did something else */
static int select_row(const aw_winkeys_inventory_t *w,int r,char *why,int capacity){
    int i,s,n=w->rows(w->ctx);
    if(w->selected(w->ctx)==r)return 1;
    w->press(w->ctx,AW_WINKEYS_KEY_HOME);
    if((s=w->selected(w->ctx))!=0){snprintf(why,(size_t)capacity,"Home left the selection on row %d, not the first",s+1);return 0;}
    for(i=0;i<n && (s=w->selected(w->ctx))<r;i++){
        w->press(w->ctx,AW_WINKEYS_KEY_DOWN);
        if(w->selected(w->ctx)!=s+1){
            snprintf(why,(size_t)capacity,"the Down arrow took the selection from row %d to row %d, not %d",s+1,
                     w->selected(w->ctx)+1,s+2);return 0;}
    }
    if(w->selected(w->ctx)!=r){snprintf(why,(size_t)capacity,"the selection stopped on row %d, not %d",w->selected(w->ctx)+1,r+1);return 0;}
    return 1;
}
/* Esc until the window is shut; 1 when it is */
static int close_inventory(const aw_winkeys_inventory_t *w){
    int i;
    for(i=0;i<CLOSE_PRESSES && w->rows(w->ctx)>=0;i++)w->press(w->ctx,AW_WINKEYS_KEY_CLOSE);
    return w->rows(w->ctx)<0;
}
/* the item's action in words, for a refusal */
static const char *kind_words(int kind){
    switch(kind){
    case AW_WINKEYS_KIND_CONSUME:return "Use (a drink or a meal)";
    case AW_WINKEYS_KIND_USE:return "Use, which opens a window of its own (an apparatus, a repair tool or a soul gem)";
    case AW_WINKEYS_KIND_EQUIP:return "Equip";
    case AW_WINKEYS_KIND_WORN:return "Unequip (it is worn)";
    case AW_WINKEYS_KIND_READ:return "Read";
    case AW_WINKEYS_KIND_CAST:return "Use (a scroll's cast)";
    }
    return "none";
}
/* the end of a word that met a refusal in the window: the window closed, the refusal's line said; FAILED when the
 * window stayed open */
static int refuse(const aw_winkeys_inventory_t *w,const char *word,const char *line){
    if(!close_inventory(w)){
        sayf(w->say,w->ctx,"%s: FAILED: the inventory window did not close after %d presses of Esc (%s)",word,
             CLOSE_PRESSES,line);
        return AW_WINKEYS_FAILED;
    }
    sayf(w->say,w->ctx,"%s: REFUSED: %s; the inventory window closed",word,line);
    return AW_WINKEYS_REFUSED;
}
static int fail(const aw_winkeys_inventory_t *w,const char *word,const char *line){
    int closed=close_inventory(w);
    sayf(w->say,w->ctx,"%s: FAILED: %s; the inventory window %s",word,line,closed?"closed":"did not close");
    return AW_WINKEYS_FAILED;
}
/* DBG-INVENTORY-USE-SCROLL-75: the selected row R of N is a scroll: the use key, once, as the player casts it: the window
 * closes and the cast's own function casts it or refuses (aw_worldui.c inventory_action, aw_cast.c inventory_cast, whose
 * answer is read after the key). Before, the word refused every scroll. */
static int use_scroll(const aw_winkeys_inventory_t *w,const char *word,const char *raw,const char *id,const char *name,
                      const char *key,int r,int n,int count){
    char line[AW_WINKEYS_LINE],was[160];const char *box,*note,*answer;long c0,c1;
    if(count>1){
        snprintf(line,sizeof(line),"not usable: %s (\"%s\") is a scroll: one a word (its cast closes the window), not %d",id,
                 name,count);
        return refuse(w,word,line);
    }
    if((box=w->box(w->ctx))!=NULL){snprintf(line,sizeof(line),"the %s is over the list (it takes the keys)",box);return fail(w,word,line);}
    c0=w->carried(w->ctx,raw);
    note=w->notice?w->notice(w->ctx):NULL;
    snprintf(was,sizeof(was),"%s",note?note:"");
    if(w->cast_answer)(void)w->cast_answer(w->ctx);   /* an older use's answer is not this key's */
    w->press(w->ctx,AW_WINKEYS_KEY_USE);
    answer=w->cast_answer?w->cast_answer(w->ctx):NULL;
    if(w->rows(w->ctx)>=0){   /* its use closes the window: still open, the item's script took it */
        note=w->notice?w->notice(w->ctx):NULL;
        snprintf(line,sizeof(line),"the window refused: %s (\"%s\"): \"%.150s\" (the use key %s): the inventory window "
                 "stayed open, the scroll was not cast",id,name,note && note[0] && strcmp(note,was)?note:"no line",key);
        return refuse(w,word,line);
    }
    c1=w->carried(w->ctx,raw);
    if(!answer){
        sayf(w->say,w->ctx,"%s: FAILED: the use key %s closed the window and cast nothing: %s (\"%s\"), carried %ld -> %ld",
             word,key,id,name,c0,c1);
        return AW_WINKEYS_FAILED;
    }
    if(answer[0]){
        sayf(w->say,w->ctx,"%s: REFUSED: not cast: %s (\"%s\"): %s (the use key %s), carried %ld -> %ld; the inventory window "
             "closed",word,id,name,answer,key,c0,c1);
        return AW_WINKEYS_REFUSED;
    }
    sayf(w->say,w->ctx,"%s: done: 1 %s (\"%s\") with the inventory window's own keys (row %d of %d, All; %s), carried "
         "%ld -> %ld; the scroll was cast; the inventory window closed",word,id,name,r+1,n,key,c0,c1);
    return AW_WINKEYS_DONE;
}
/* BOOK-PICTURE-MARKER-SHOWN-67: the selected row R of N is a book, a note or a scroll to read: the use key, once, as the
 * player reads it: the window closes and the reader opens it (aw_worldui.c inventory_action: the book's script first,
 * no reading in a fight, then aw_worldui_read; OpenMW 0.53 mwgui/inventorywindow.cpp useItem, mwworld/actionread.cpp).
 * The reader's open book is read back after the key (W->reading). Before, the word refused every book as not usable,
 * so a script could open a carried book in no played way. */
static int use_read(const aw_winkeys_inventory_t *w,const char *word,const char *raw,const char *id,const char *name,
                    const char *key,int r,int n,int count){
    char line[AW_WINKEYS_LINE],was[160];const char *box,*note,*open;long c0,c1;
    if(count>1){
        snprintf(line,sizeof(line),"not usable: %s (\"%s\") is read: one a word (its reading closes the window), not %d",id,
                 name,count);
        return refuse(w,word,line);
    }
    if(!w->reading)return fail(w,word,"the reader cannot be asked what it shows");
    if((box=w->box(w->ctx))!=NULL){snprintf(line,sizeof(line),"the %s is over the list (it takes the keys)",box);return fail(w,word,line);}
    c0=w->carried(w->ctx,raw);
    note=w->notice?w->notice(w->ctx):NULL;
    snprintf(was,sizeof(was),"%s",note?note:"");
    w->press(w->ctx,AW_WINKEYS_KEY_USE);
    if(w->rows(w->ctx)>=0){   /* its reading closes the window: still open, its script or the fight kept it */
        note=w->notice?w->notice(w->ctx):NULL;
        snprintf(line,sizeof(line),"the window refused: %s (\"%s\"): \"%.150s\" (the use key %s): the inventory window "
                 "stayed open, nothing was opened in the reader",id,name,note && note[0] && strcmp(note,was)?note:"no line",
                 key);
        return refuse(w,word,line);
    }
    c1=w->carried(w->ctx,raw);
    open=w->reading(w->ctx);
    if(!open || !same(open,raw)){
        sayf(w->say,w->ctx,"%s: FAILED: the use key %s closed the window and the reader %s%s%s: %s (\"%s\"), carried %ld -> "
             "%ld",word,key,open?"shows ":"opened nothing",open?open:"",open?", not it":"",id,name,c0,c1);
        return AW_WINKEYS_FAILED;
    }
    sayf(w->say,w->ctx,"%s: done: 1 %s (\"%s\") with the inventory window's own keys (row %d of %d, All; %s), carried "
         "%ld -> %ld; the reader opened it; the inventory window closed",word,id,name,r+1,n,key,c0,c1);
    return AW_WINKEYS_DONE;
}
int AW_WinKeysInventory(const aw_winkeys_inventory_t *w,int what,const char *item,int count){
    const char *word=AW_WinKeysWord(what),*box,*note;
    char raw[AW_WINKEYS_ID],id[AW_WINKEYS_ID],name[AW_WINKEYS_NAME],why[200],line[AW_WINKEYS_LINE],key[16],said[160],was[160];
    int i,r=-1,n,kind,used=0;long c0=0,c1=0,first=0;
    if(what!=AW_WINKEYS_USE && what!=AW_WINKEYS_EQUIP && what!=AW_WINKEYS_REPAIR){
        sayf(w->say,w->ctx,"%s: FAILED: not an inventory word",word);return AW_WINKEYS_FAILED;}
    if(what!=AW_WINKEYS_USE)count=1;
    if(count<1 || count>AW_WINKEYS_COUNT_MAX){
        sayf(w->say,w->ctx,"%s: FAILED: the count is 1 to %d, not %d",word,AW_WINKEYS_COUNT_MAX,count);return AW_WINKEYS_FAILED;}
    if(w->rows(w->ctx)<0){sayf(w->say,w->ctx,"%s: FAILED: the inventory window is not open",word);return AW_WINKEYS_FAILED;}
    if((box=w->box(w->ctx))!=NULL){snprintf(line,sizeof(line),"the %s is over the list (it takes the keys)",box);return fail(w,word,line);}
    snprintf(key,sizeof(key),"%s",w->use_key?w->use_key(w->ctx):"");
    if(!key[0])return fail(w,word,"the window has no use key (aw_key_inv_use names none)");
    /* the whole list: the All tab (Tab steps the tabs, as the window's own key) */
    for(i=0;i<TABS && w->category(w->ctx)!=0;i++)w->press(w->ctx,AW_WINKEYS_KEY_TAB);
    if(w->category(w->ctx)!=0){snprintf(line,sizeof(line),"Tab did not bring the All list in %d presses",TABS);return fail(w,word,line);}
    said[0]=0;
    for(i=0;i<count;i++){
        n=w->rows(w->ctx);
        if((r=AW_WinKeysFind(w,item,raw,name))>=0)lowered(raw,id,sizeof(id));   /* the lines' id; RAW the window's */
        else{
            if(!i)snprintf(line,sizeof(line),"not carried: %.60s is not in the inventory window's list (%d rows, All)",item,n);
            else snprintf(line,sizeof(line),"not carried: none of %.60s left after %d of %d used, carried %ld -> %ld",item,i,
                          count,first,c1);
            return refuse(w,word,line);
        }
        if(!select_row(w,r,why,sizeof(why))){
            snprintf(line,sizeof(line),"%s (%s \"%s\", row %d of %d)",why,id,name,r+1,n);return fail(w,word,line);}
        kind=w->kind(w->ctx);
        /* REPAIR-ALL-WORD-75: a repair tool's action is the Use that opens its own window (the repair list) */
        if(what==AW_WINKEYS_REPAIR){
            /* the tool's row by its record id only, never a row whose name happens to read as the id */
            if(!same(raw,item)){
                snprintf(line,sizeof(line),"not a repair tool's record id: %.60s matched row %d by its name \"%s\" (%s)",
                         item,r+1,name,id);
                return refuse(w,word,line);
            }
            if(kind!=AW_WINKEYS_KIND_USE){
                snprintf(line,sizeof(line),"not usable: %s (\"%s\")'s action is %s, not the Use that opens a repair list",id,
                         name,kind_words(kind));
                return refuse(w,word,line);
            }
            if((box=w->box(w->ctx))!=NULL){snprintf(line,sizeof(line),"the %s is over the list (it takes the keys)",box);return fail(w,word,line);}
            c0=w->carried(w->ctx,raw);
            note=w->notice?w->notice(w->ctx):NULL;
            snprintf(was,sizeof(was),"%s",note?note:"");
            w->press(w->ctx,AW_WINKEYS_KEY_USE);
            if(w->rows(w->ctx)>=0){   /* its use closes the window and opens the list: still open is the window's no */
                note=w->notice?w->notice(w->ctx):NULL;
                snprintf(said,sizeof(said),"%s",note && strcmp(note,was)?note:"");
                snprintf(line,sizeof(line),"the window refused: %s (\"%s\"): \"%s\" (the use key %s): the inventory window "
                         "stayed open",id,name,said[0]?said:"no line",key);
                return refuse(w,word,line);
            }
            c1=w->carried(w->ctx,raw);
            if(c1!=c0){
                snprintf(line,sizeof(line),"the use of %s changed its count %ld -> %ld before any repair",id,c0,c1);
                sayf(w->say,w->ctx,"%s: FAILED: %s; the inventory window closed",word,line);
                return AW_WINKEYS_FAILED;
            }
            sayf(w->say,w->ctx,"%s: tool: %s (\"%s\") used with the inventory window's own keys (row %d of %d, All; %s), "
                 "carried %ld; the inventory window closed",word,id,name,r+1,n,key,c0);
            return AW_WINKEYS_DONE;
        }
        if(what==AW_WINKEYS_USE && kind==AW_WINKEYS_KIND_CAST)return use_scroll(w,word,raw,id,name,key,r,n,count);
        if(what==AW_WINKEYS_USE && kind==AW_WINKEYS_KIND_READ)return use_read(w,word,raw,id,name,key,r,n,count);
        if(what==AW_WINKEYS_USE && kind!=AW_WINKEYS_KIND_CONSUME){
            snprintf(line,sizeof(line),"not usable: %s (\"%s\")'s action is %s, not a drink, a meal, a scroll's cast or a "
                     "read",id,name,kind_words(kind));
            return refuse(w,word,line);
        }
        if(what==AW_WINKEYS_EQUIP && kind==AW_WINKEYS_KIND_WORN){
            snprintf(line,sizeof(line),"already worn: %s (\"%s\") is worn (its action is Unequip)",id,name);
            return refuse(w,word,line);
        }
        if(what==AW_WINKEYS_EQUIP && kind!=AW_WINKEYS_KIND_EQUIP){
            snprintf(line,sizeof(line),"not equippable: %s (\"%s\")'s action is %s, not Equip",id,name,kind_words(kind));
            return refuse(w,word,line);
        }
        if((box=w->box(w->ctx))!=NULL){snprintf(line,sizeof(line),"the %s is over the list (it takes the keys)",box);return fail(w,word,line);}
        c0=what==AW_WINKEYS_USE?w->carried(w->ctx,raw):w->worn(w->ctx,raw);
        if(!i)first=c0;
        note=w->notice?w->notice(w->ctx):NULL;
        snprintf(was,sizeof(was),"%s",note?note:"");   /* the line shown before the key: not this key's when unchanged */
        w->press(w->ctx,AW_WINKEYS_KEY_USE);
        c1=what==AW_WINKEYS_USE?w->carried(w->ctx,raw):w->worn(w->ctx,raw);
        note=w->notice?w->notice(w->ctx):NULL;
        snprintf(said,sizeof(said),"%s",note?note:"");
        if(what==AW_WINKEYS_USE?c1!=c0-1:!c1){
            if(!strcmp(said,was))said[0]=0;   /* a refusal with no line of its own (an item's script took the use) */
            if(what==AW_WINKEYS_USE)
                snprintf(line,sizeof(line),"the window refused: %s (\"%s\"): \"%s\" (the use key %s); %d of %d used, carried %ld -> %ld",
                         id,name,said[0]?said:"no line",key,i,count,first,c1);
            else snprintf(line,sizeof(line),"the window refused: %s (\"%s\"): \"%s\" (the use key %s); worn %ld -> %ld",id,name,
                          said[0]?said:"no line",key,c0,c1);
            return refuse(w,word,line);
        }
        used++;
    }
    if(!close_inventory(w)){
        sayf(w->say,w->ctx,"%s: FAILED: the inventory window did not close after %d presses of Esc (%d %s used)",word,
             CLOSE_PRESSES,used,id);
        return AW_WINKEYS_FAILED;
    }
    if(what==AW_WINKEYS_USE)
        sayf(w->say,w->ctx,"%s: done: %d %s (\"%s\") with the inventory window's own keys (row %d of %d, All; %s), carried "
             "%ld -> %ld; the window said \"%s\"; the inventory window closed",word,used,id,name,r+1,n,key,first,c1,said);
    else
        sayf(w->say,w->ctx,"%s: done: 1 %s (\"%s\") with the inventory window's own keys (row %d of %d, All; %s), worn "
             "%ld -> %ld; the window said \"%s\"; the inventory window closed",word,id,name,r+1,n,key,first,c1,said);
    return AW_WINKEYS_DONE;
}

/* ---------------------------------------------------------------- the Magic window */

static int close_magic(const aw_winkeys_magic_t *m){
    int i;
    for(i=0;i<CLOSE_PRESSES && m->rows(m->ctx)>=0;i++)m->press(m->ctx,AW_WINKEYS_KEY_CLOSE);
    return m->rows(m->ctx)<0;
}
static int magic_end(const aw_winkeys_magic_t *m,int how,const char *line){
    const char *word=AW_WinKeysWord(AW_WINKEYS_SELECT);
    if(!close_magic(m)){
        sayf(m->say,m->ctx,"%s: FAILED: the Magic window did not close after %d presses of Esc (%s)",word,CLOSE_PRESSES,line);
        return AW_WINKEYS_FAILED;
    }
    sayf(m->say,m->ctx,"%s: %s: %s; the Magic window closed",word,how==AW_WINKEYS_REFUSED?"REFUSED":"FAILED",line);
    return how;
}
static const char *magic_kind(int kind){
    return kind==AW_WINKEYS_MAGIC_ITEM?"a magic item":kind==AW_WINKEYS_MAGIC_POWER?"a power":"a spell";
}
int AW_WinKeysMagic(const aw_winkeys_magic_t *m,const char *item){
    const char *word=AW_WinKeysWord(AW_WINKEYS_SELECT);
    char id[AW_WINKEYS_ID],name[AW_WINKEYS_NAME],i_id[AW_WINKEYS_ID],i_name[AW_WINKEYS_NAME],line[AW_WINKEYS_LINE],footer[160];
    int n,r=-1,k,pass,kind=-1,c,s;
    if((n=m->rows(m->ctx))<0){sayf(m->say,m->ctx,"%s: FAILED: the Magic window is not open",word);return AW_WINKEYS_FAILED;}
    if(!m->castable(m->ctx))
        return magic_end(m,AW_WINKEYS_REFUSED,"no casting: the Magic window lists names only (no casting in this build)");
    id[0]=name[0]=0;
    for(pass=0;pass<2 && r<0;pass++)   /* a magic item's record id first, then a row's name */
        for(k=0;k<n;k++){
            int t;i_id[0]=i_name[0]=0;
            if((t=m->row(m->ctx,k,i_id,sizeof(i_id),i_name,sizeof(i_name)))<0)continue;
            if(pass?!same(i_name,item):(!i_id[0] || !same(i_id,item)))continue;
            r=k;kind=t;lowered(i_id,id,sizeof(id));strcpy(name,i_name);break;
        }
    if(r<0){
        snprintf(line,sizeof(line),"not listed: %.60s is not in the Magic window (%d rows: Powers, Spells, Magic Items)",item,n);
        return magic_end(m,AW_WINKEYS_REFUSED,line);
    }
    /* the cursor to the row with the arrows, each press checked */
    for(k=0;k<n+1 && (c=m->cursor(m->ctx))!=r;k++){
        m->press(m->ctx,c>r?AW_WINKEYS_KEY_UP:AW_WINKEYS_KEY_DOWN);
        if(m->cursor(m->ctx)!=(c>r?c-1:c+1)){
            snprintf(line,sizeof(line),"the %s arrow took the cursor from row %d to row %d, not %d",c>r?"Up":"Down",c+1,
                     m->cursor(m->ctx)+1,c>r?c:c+2);
            return magic_end(m,AW_WINKEYS_FAILED,line);
        }
    }
    if(m->cursor(m->ctx)!=r){
        snprintf(line,sizeof(line),"the cursor stopped on row %d, not %d",m->cursor(m->ctx)+1,r+1);
        return magic_end(m,AW_WINKEYS_FAILED,line);
    }
    m->press(m->ctx,AW_WINKEYS_KEY_ENTER);
    if((s=m->selected(m->ctx))!=r){
        snprintf(line,sizeof(line),"Enter did not select row %d (%s \"%s\"): the selection is row %d",r+1,id[0]?id:"-",name,s+1);
        return magic_end(m,AW_WINKEYS_FAILED,line);
    }
    footer[0]=0;
    if(!m->status || !m->status(m->ctx,footer,sizeof(footer)))footer[0]=0;
    if(!close_magic(m)){
        sayf(m->say,m->ctx,"%s: FAILED: the Magic window did not close after %d presses of Esc (%s \"%s\" selected)",word,
             CLOSE_PRESSES,id[0]?id:"-",name);
        return AW_WINKEYS_FAILED;
    }
    sayf(m->say,m->ctx,"%s: done: %s (\"%s\"), %s, with the Magic window's own keys (row %d of %d; Enter); the window says "
         "\"%s\"; the Magic window closed",word,id[0]?id:"-",name,magic_kind(kind),r+1,n,footer);
    return AW_WINKEYS_DONE;
}
