/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_winkeys_rules.c alone (DBG-WINDOW-KEYS-75): dbg inventory use, dbg inventory equip and dbg magic select over
 * stand-ins for the inventory window and the Magic window that keep the windows' own rules (aw_worldui.c inventory_key:
 * Tab steps the category tabs, Home and the Down arrow move the selection, the use key does the selected row's one
 * action, Esc closes, a box over the list answers first; aw_statswin.c magic_key: the Up and Down arrows move the cursor,
 * Enter selects the row to cast). The words work them only by their keys: every change below comes from a key the
 * stand-in was given. Checked: a potion drunk COUNT times, a scroll cast, a book read and a ring put on, by id and by name; every refusal by kind
 * (not carried, none left, not usable, not equippable, already worn, the window's own refusal, not listed, no casting)
 * with the window closed after it; a key that does not do what it should, a box over the list and a window that will
 * not close fail the word; the Magic window's selection of a scroll and of a spell; the words' arguments. */
#include <stdio.h>
#include <string.h>
#include "aw_winkeys.h"

static int failures;
#define CHECK(c) do{if(!(c)){printf("FAIL %s:%d %s\n",__FILE__,__LINE__,#c);failures++;}}while(0)

/* ---------------------------------------------------------------- the inventory window's stand-in */
#define ITEMS 6
typedef struct {const char *id,*name;long count;int kind;} fake_item_t;
typedef struct {
    int open,selected,category,box,refuse_use,stuck,close_stuck,keys[256],nkeys;
    const char *cast_refusal,*answer;int script_takes,no_cast;   /* a scroll's use (aw_cast.c inventory_cast) */
    const char *reading,*other;int in_fight,no_read;              /* a book's use (aw_worldui.c inventory_action) */
    fake_item_t item[ITEMS];char notice[80];
    char said[4096];
} fake_inv_t;

/* the list: All shows every carried row in order; another tab only every other one (a part of the list) */
static int listed(const fake_inv_t *f,int *rows){
    int n=0,i;
    for(i=0;i<ITEMS;i++)
        if(f->item[i].id && f->item[i].count>0 && (!f->category || !(i&1)))rows[n++]=i;
    return n;
}
static int inv_rows(void *c){fake_inv_t *f=(fake_inv_t *)c;int rows[ITEMS];return f->open?listed(f,rows):-1;}
static int inv_row(void *c,int r,char *id,int is,char *name,int ns){
    fake_inv_t *f=(fake_inv_t *)c;int rows[ITEMS],n=listed(f,rows);
    if(!f->open || r<0 || r>=n)return 0;
    snprintf(id,(size_t)is,"%s",f->item[rows[r]].id);snprintf(name,(size_t)ns,"%s",f->item[rows[r]].name);
    return 1;
}
static int inv_selected(void *c){return ((fake_inv_t *)c)->selected;}
static int inv_category(void *c){return ((fake_inv_t *)c)->category;}
static fake_item_t *inv_sel(fake_inv_t *f){int rows[ITEMS],n=listed(f,rows);return f->selected<n?&f->item[rows[f->selected]]:NULL;}
static int inv_kind(void *c){fake_item_t *it=inv_sel((fake_inv_t *)c);return it?it->kind:AW_WINKEYS_KIND_NONE;}
static const char *inv_box(void *c){return ((fake_inv_t *)c)->box?"count box":NULL;}
static long inv_carried(void *c,const char *id){
    fake_inv_t *f=(fake_inv_t *)c;int i;
    for(i=0;i<ITEMS;i++)if(f->item[i].id && !strcmp(f->item[i].id,id))return f->item[i].count;
    return 0;
}
static int inv_worn(void *c,const char *id){
    fake_inv_t *f=(fake_inv_t *)c;int i;
    for(i=0;i<ITEMS;i++)if(f->item[i].id && !strcmp(f->item[i].id,id))return f->item[i].kind==AW_WINKEYS_KIND_WORN;
    return 0;
}
static const char *inv_notice(void *c){return ((fake_inv_t *)c)->notice;}
static const char *inv_answer(void *c){fake_inv_t *f=(fake_inv_t *)c;const char *a=f->answer;f->answer=NULL;return a;}
static const char *inv_use_key(void *c){(void)c;return "E";}
static const char *inv_reading(void *c){return ((fake_inv_t *)c)->reading;}
static const char *no_use_key(void *c){(void)c;return "";}
static void inv_press(void *c,int key){
    fake_inv_t *f=(fake_inv_t *)c;int rows[ITEMS],n;fake_item_t *it;
    if(f->nkeys<256)f->keys[f->nkeys++]=key;
    if(!f->open || key==f->stuck)return;
    if(f->box){if(key==AW_WINKEYS_KEY_CLOSE)f->box=0;return;}   /* the box answers first; Esc is its Cancel */
    n=listed(f,rows);
    switch(key){
    case AW_WINKEYS_KEY_TAB:f->category=(f->category+1)%8;f->selected=0;break;
    case AW_WINKEYS_KEY_HOME:f->selected=0;break;
    case AW_WINKEYS_KEY_DOWN:if(f->selected<n-1)f->selected++;break;
    case AW_WINKEYS_KEY_UP:if(f->selected>0)f->selected--;break;
    case AW_WINKEYS_KEY_CLOSE:if(!f->close_stuck)f->open=0;break;
    case AW_WINKEYS_KEY_USE:
        if(!(it=inv_sel(f)))break;
        if(it->kind==AW_WINKEYS_KIND_CONSUME){
            if(f->refuse_use){strcpy(f->notice,"Cannot use this item now.");break;}
            it->count--;snprintf(f->notice,sizeof(f->notice),"Drank %s",it->name);
            if(f->selected>=listed(f,rows) && f->selected)f->selected--;
        }else if(it->kind==AW_WINKEYS_KIND_EQUIP){
            if(f->refuse_use){strcpy(f->notice,"This item cannot be equipped now.");break;}
            it->kind=AW_WINKEYS_KIND_WORN;snprintf(f->notice,sizeof(f->notice),"Equipped %s",it->name);
        }else if(it->kind==AW_WINKEYS_KIND_CAST){   /* the window closes, then the cast casts it or says why not */
            if(f->script_takes)break;
            f->open=0;
            if(f->no_cast)break;
            f->answer=f->cast_refusal?f->cast_refusal:"";
            if(!f->cast_refusal)it->count--;
        }else if(it->kind==AW_WINKEYS_KIND_READ){   /* its script first, no reading in a fight, else the window closes
                                                       and the reader opens it */
            if(f->script_takes)break;
            if(f->in_fight){strcpy(f->notice,"You cannot read during battle.");break;}
            f->open=0;
            if(!f->no_read)f->reading=f->other?f->other:it->id;
        }else if(it->kind==AW_WINKEYS_KIND_WORN){it->kind=AW_WINKEYS_KIND_EQUIP;snprintf(f->notice,sizeof(f->notice),"Unequipped %s",it->name);}
        break;
    }
}
static void inv_say(void *c,const char *line){
    fake_inv_t *f=(fake_inv_t *)c;
    if(strlen(f->said)+strlen(line)<sizeof(f->said))strcat(f->said,line);
}
static void inv_fill(fake_inv_t *f,aw_winkeys_inventory_t *w){
    static const fake_item_t start[ITEMS]={
        {"a_ring","A Ring",1,AW_WINKEYS_KIND_EQUIP},
        {"P_Restore_Agility_S","Potion of Restore Agility",3,AW_WINKEYS_KIND_CONSUME},
        {"sc_ondusisunhinging","Ondusi's Unhinging",1,AW_WINKEYS_KIND_CAST},
        {"bk_progressoftruth","Progress of Truth",1,AW_WINKEYS_KIND_READ},
        {"apparatus_a_mortar_01","Apprentice's Mortar and Pestle",1,AW_WINKEYS_KIND_USE},
        {"ingred_bread_01","Bread",2,AW_WINKEYS_KIND_CONSUME}};
    memset(f,0,sizeof(*f));memcpy(f->item,start,sizeof(start));
    f->open=1;f->category=3;f->selected=0;
    memset(w,0,sizeof(*w));
    w->ctx=f;w->rows=inv_rows;w->row=inv_row;w->selected=inv_selected;w->category=inv_category;w->kind=inv_kind;
    w->box=inv_box;w->carried=inv_carried;w->worn=inv_worn;w->notice=inv_notice;w->use_key=inv_use_key;
    w->press=inv_press;w->say=inv_say;w->cast_answer=inv_answer;w->reading=inv_reading;
}
static int count_keys(const fake_inv_t *f,int key){int i,n=0;for(i=0;i<f->nkeys;i++)n+=f->keys[i]==key;return n;}

static void inventory_tests(void){
    fake_inv_t f;aw_winkeys_inventory_t w;char id[AW_WINKEYS_ID],name[AW_WINKEYS_NAME];
    /* a potion drunk twice, by its id in any case, from another tab: Tab to All, Home, Down to its row, E twice, Esc */
    inv_fill(&f,&w);
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"p_restore_agility_s",2)==AW_WINKEYS_DONE);
    CHECK(f.item[1].count==1 && !f.open && f.category==0);
    CHECK(!strcmp(f.said,"inventory: use: done: 2 p_restore_agility_s (\"Potion of Restore Agility\") with the inventory "
                         "window's own keys (row 2 of 6, All; E), carried 3 -> 1; the window said \"Drank Potion of Restore "
                         "Agility\"; the inventory window closed\n"));
    CHECK(count_keys(&f,AW_WINKEYS_KEY_TAB)==5 && count_keys(&f,AW_WINKEYS_KEY_DOWN)==1 && count_keys(&f,AW_WINKEYS_KEY_USE)==2);
    CHECK(count_keys(&f,AW_WINKEYS_KEY_CLOSE)==1);
    /* by its name; an ingredient eaten */
    inv_fill(&f,&w);
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"bread",1)==AW_WINKEYS_DONE && f.item[5].count==1);
    CHECK(strstr(f.said,"inventory: use: done: 1 ingred_bread_01 (\"Bread\")") && strstr(f.said,"carried 2 -> 1"));
    /* more than carried: the last one used, then none left */
    inv_fill(&f,&w);
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"bread",3)==AW_WINKEYS_REFUSED && f.item[5].count==0 && !f.open);
    CHECK(strstr(f.said,"inventory: use: REFUSED: not carried: none of bread left after 2 of 3 used, carried 2 -> 0; the "
                        "inventory window closed\n"));
    /* the window's own refusal: nothing used, its line said */
    inv_fill(&f,&w);f.refuse_use=1;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"p_restore_agility_s",1)==AW_WINKEYS_REFUSED && f.item[1].count==3 && !f.open);
    CHECK(strstr(f.said,"REFUSED: the window refused: p_restore_agility_s (\"Potion of Restore Agility\"): \"Cannot use this "
                        "item now.\" (the use key E); 0 of 1 used, carried 3 -> 3; the inventory window closed\n"));
    /* not usable: a ring (Equip), an apparatus (a window of its own); no use key pressed */
    inv_fill(&f,&w);
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"a_ring",1)==AW_WINKEYS_REFUSED && !f.open && !count_keys(&f,AW_WINKEYS_KEY_USE));
    CHECK(strstr(f.said,"inventory: use: REFUSED: not usable: a_ring (\"A Ring\")'s action is Equip, not a drink, a meal, a "
                        "scroll's cast or a read"));
    /* BOOK-PICTURE-MARKER-SHOWN-67: a book: E once, the window closed by its use, the reader showing it; in a fight the
     * window's line and nothing opened; its script keeping the window; a key that opened nothing, or another book; one a
     * word; no reader to ask. Before, every book was refused as not usable. */
    inv_fill(&f,&w);
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"Progress of Truth",1)==AW_WINKEYS_DONE && !f.open && f.item[3].count==1);
    CHECK(!strcmp(f.said,"inventory: use: done: 1 bk_progressoftruth (\"Progress of Truth\") with the inventory window's own "
                         "keys (row 4 of 6, All; E), carried 1 -> 1; the reader opened it; the inventory window closed\n"));
    CHECK(count_keys(&f,AW_WINKEYS_KEY_USE)==1 && !count_keys(&f,AW_WINKEYS_KEY_CLOSE) && f.reading==f.item[3].id);
    inv_fill(&f,&w);f.in_fight=1;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"bk_progressoftruth",1)==AW_WINKEYS_REFUSED && !f.open && !f.reading);
    CHECK(!strcmp(f.said,"inventory: use: REFUSED: the window refused: bk_progressoftruth (\"Progress of Truth\"): \"You "
                         "cannot read during battle.\" (the use key E): the inventory window stayed open, nothing was opened "
                         "in the reader; the inventory window closed\n"));
    inv_fill(&f,&w);f.script_takes=1;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"bk_progressoftruth",1)==AW_WINKEYS_REFUSED && !f.reading);
    CHECK(strstr(f.said,"\"no line\" (the use key E): the inventory window stayed open, nothing was opened in the reader"));
    inv_fill(&f,&w);f.no_read=1;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"bk_progressoftruth",1)==AW_WINKEYS_FAILED);
    CHECK(!strcmp(f.said,"inventory: use: FAILED: the use key E closed the window and the reader opened nothing: "
                         "bk_progressoftruth (\"Progress of Truth\"), carried 1 -> 1\n"));
    inv_fill(&f,&w);f.other="bk_firmament";
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"bk_progressoftruth",1)==AW_WINKEYS_FAILED);
    CHECK(strstr(f.said,"closed the window and the reader shows bk_firmament, not it: bk_progressoftruth"));
    inv_fill(&f,&w);
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"bk_progressoftruth",2)==AW_WINKEYS_REFUSED && !count_keys(&f,AW_WINKEYS_KEY_USE));
    CHECK(strstr(f.said,"not usable: bk_progressoftruth (\"Progress of Truth\") is read: one a word (its reading closes the "
                        "window), not 2"));
    inv_fill(&f,&w);w.reading=NULL;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"bk_progressoftruth",1)==AW_WINKEYS_FAILED && !count_keys(&f,AW_WINKEYS_KEY_USE));
    CHECK(strstr(f.said,"FAILED: the reader cannot be asked what it shows; the inventory window closed"));
    inv_fill(&f,&w);
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_EQUIP,"bk_progressoftruth",1)==AW_WINKEYS_REFUSED);
    CHECK(strstr(f.said,"'s action is Read, not Equip"));
    /* DBG-INVENTORY-USE-SCROLL-75: a scroll: E once, the window closed by its use, the cast's own answer: cast; each
     * refusal in its words, nothing used up; its script keeping the window; a key that cast nothing; one a word. An older
     * use's answer is not taken for this key's. Before, every scroll was refused as not usable. */
    inv_fill(&f,&w);f.answer="the player is paralysed";
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"sc_ondusisunhinging",1)==AW_WINKEYS_DONE && !f.item[2].count && !f.open);
    CHECK(!strcmp(f.said,"inventory: use: done: 1 sc_ondusisunhinging (\"Ondusi's Unhinging\") with the inventory window's own "
                         "keys (row 3 of 6, All; E), carried 1 -> 0; the scroll was cast; the inventory window closed\n"));
    CHECK(count_keys(&f,AW_WINKEYS_KEY_USE)==1 && !count_keys(&f,AW_WINKEYS_KEY_CLOSE) && !f.answer);
    {
        static const char *const no[3]={"magic is off (\"You cannot use magic now.\")","the player is paralysed",
                                        "a cast is still under way"};
        int i;char want[200];
        for(i=0;i<3;i++){
            inv_fill(&f,&w);f.cast_refusal=no[i];
            CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"Ondusi's Unhinging",1)==AW_WINKEYS_REFUSED && f.item[2].count==1);
            snprintf(want,sizeof(want),"inventory: use: REFUSED: not cast: sc_ondusisunhinging (\"Ondusi's Unhinging\"): %s (the "
                     "use key E), carried 1 -> 1; the inventory window closed\n",no[i]);
            CHECK(!strcmp(f.said,want));
        }
    }
    inv_fill(&f,&w);f.script_takes=1;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"sc_ondusisunhinging",1)==AW_WINKEYS_REFUSED && f.item[2].count==1 && !f.open);
    CHECK(strstr(f.said,"the window refused: sc_ondusisunhinging") && strstr(f.said,"stayed open, the scroll was not cast"));
    inv_fill(&f,&w);f.no_cast=1;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"sc_ondusisunhinging",1)==AW_WINKEYS_FAILED && strstr(f.said,"cast nothing"));
    inv_fill(&f,&w);f.item[2].count=3;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"sc_ondusisunhinging",2)==AW_WINKEYS_REFUSED && f.item[2].count==3 && !f.open);
    CHECK(strstr(f.said,"is a scroll: one a word") && !count_keys(&f,AW_WINKEYS_KEY_USE));
    inv_fill(&f,&w);
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_EQUIP,"sc_ondusisunhinging",1)==AW_WINKEYS_REFUSED);
    CHECK(strstr(f.said,"'s action is Use (a scroll's cast), not Equip"));
    inv_fill(&f,&w);
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"apparatus_a_mortar_01",1)==AW_WINKEYS_REFUSED && strstr(f.said,"a window of its own"));
    /* not carried */
    inv_fill(&f,&w);
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"misc_skooma",1)==AW_WINKEYS_REFUSED && !f.open);
    CHECK(strstr(f.said,"inventory: use: REFUSED: not carried: misc_skooma is not in the inventory window's list (6 rows, All); "
                        "the inventory window closed\n"));
    /* a ring put on by its name, then again: already worn; a potion is not equippable */
    inv_fill(&f,&w);
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_EQUIP,"A RING",5)==AW_WINKEYS_DONE && f.item[0].kind==AW_WINKEYS_KIND_WORN);
    CHECK(!strcmp(f.said,"inventory: equip: done: 1 a_ring (\"A Ring\") with the inventory window's own keys (row 1 of 6, All; "
                         "E), worn 0 -> 1; the window said \"Equipped A Ring\"; the inventory window closed\n"));
    CHECK(count_keys(&f,AW_WINKEYS_KEY_USE)==1);   /* equip presses the use key once, whatever the count */
    f.said[0]=0;f.open=1;f.nkeys=0;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_EQUIP,"a_ring",1)==AW_WINKEYS_REFUSED && f.item[0].kind==AW_WINKEYS_KIND_WORN);
    CHECK(strstr(f.said,"REFUSED: already worn: a_ring (\"A Ring\") is worn") && !count_keys(&f,AW_WINKEYS_KEY_USE));
    inv_fill(&f,&w);
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_EQUIP,"bread",1)==AW_WINKEYS_REFUSED);
    CHECK(strstr(f.said,"REFUSED: not equippable: ingred_bread_01 (\"Bread\")'s action is Use (a drink or a meal), not Equip"));
    inv_fill(&f,&w);f.refuse_use=1;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_EQUIP,"a_ring",1)==AW_WINKEYS_REFUSED);
    CHECK(strstr(f.said,"the window refused: a_ring (\"A Ring\"): \"This item cannot be equipped now.\" (the use key E); worn 0 -> 0"));
    /* the window not worked as its keys say: a Down arrow that does not move, a box over the list, no use key, a
     * window that will not close, a window not open */
    inv_fill(&f,&w);f.stuck=AW_WINKEYS_KEY_DOWN;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"bread",1)==AW_WINKEYS_FAILED && f.item[5].count==2 && !f.open);
    CHECK(strstr(f.said,"inventory: use: FAILED: the Down arrow took the selection from row 1 to row 1, not 2"));
    inv_fill(&f,&w);f.box=1;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"bread",1)==AW_WINKEYS_FAILED && f.item[5].count==2);
    CHECK(strstr(f.said,"FAILED: the count box is over the list (it takes the keys)"));
    inv_fill(&f,&w);w.use_key=no_use_key;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"bread",1)==AW_WINKEYS_FAILED && strstr(f.said,"has no use key"));
    inv_fill(&f,&w);f.close_stuck=1;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"bread",1)==AW_WINKEYS_FAILED && f.item[5].count==1);
    CHECK(strstr(f.said,"inventory: use: FAILED: the inventory window did not close after 3 presses of Esc"));
    inv_fill(&f,&w);f.open=0;
    CHECK(AW_WinKeysInventory(&w,AW_WINKEYS_USE,"bread",1)==AW_WINKEYS_FAILED && strstr(f.said,"is not open") && !f.nkeys);
    /* the find: id first, then name; a row's id in lower case */
    inv_fill(&f,&w);f.category=0;
    CHECK(AW_WinKeysFind(&w,"P_RESTORE_AGILITY_S",id,name)==1 && !strcmp(id,"P_Restore_Agility_S"));   /* the window's */
    CHECK(AW_WinKeysFind(&w,"progress of truth",id,name)==3 && !strcmp(name,"Progress of Truth"));
    CHECK(AW_WinKeysFind(&w,"",id,name)==-1 && AW_WinKeysFind(&w,"nothing",id,name)==-1);
    puts("inventory: a potion drunk twice and a ring put on with the window's own keys; every refusal and failure by kind");
}

/* ---------------------------------------------------------------- the Magic window's stand-in */
typedef struct {int open,cursor,selected,castable,stuck,enter_stuck,close_stuck,keys[64],nkeys;char said[2048];} fake_magic_t;
static const struct {int power;const char *id,*name;} spells[4]={
    {AW_WINKEYS_MAGIC_POWER,"","Ancestor Guardian"},{AW_WINKEYS_MAGIC_SPELL,"","Fire Bite"},
    {AW_WINKEYS_MAGIC_SPELL,"","My Spell"},{AW_WINKEYS_MAGIC_ITEM,"sc_ondusisunhinging","Ondusi's Unhinging"}};
static int mg_rows(void *c){return ((fake_magic_t *)c)->open?4:-1;}
static int mg_row(void *c,int r,char *id,int is,char *name,int ns){
    (void)c;if(r<0 || r>=4)return -1;
    snprintf(id,(size_t)is,"%s",spells[r].id);snprintf(name,(size_t)ns,"%s",spells[r].name);return spells[r].power;
}
static int mg_cursor(void *c){return ((fake_magic_t *)c)->cursor;}
static int mg_selected(void *c){return ((fake_magic_t *)c)->selected;}
static int mg_castable(void *c){return ((fake_magic_t *)c)->castable;}
static int mg_status(void *c,char *out,int size){
    fake_magic_t *f=(fake_magic_t *)c;
    if(f->selected<0)return 0;
    snprintf(out,(size_t)size,"%s: %s",spells[f->selected].name,f->selected==3?"cast once, 1 carried":"cost 6, chance 16 %");
    return 1;
}
static void mg_press(void *c,int key){
    fake_magic_t *f=(fake_magic_t *)c;
    if(f->nkeys<64)f->keys[f->nkeys++]=key;
    if(!f->open || key==f->stuck)return;
    if(key==AW_WINKEYS_KEY_CLOSE){if(!f->close_stuck)f->open=0;return;}
    if(!f->castable)return;
    if(key==AW_WINKEYS_KEY_UP && f->cursor>0)f->cursor--;
    if(key==AW_WINKEYS_KEY_DOWN && f->cursor<3)f->cursor++;
    if(key==AW_WINKEYS_KEY_ENTER && !f->enter_stuck)f->selected=f->cursor;
}
static void mg_say(void *c,const char *line){
    fake_magic_t *f=(fake_magic_t *)c;
    if(strlen(f->said)+strlen(line)<sizeof(f->said))strcat(f->said,line);
}
static void mg_fill(fake_magic_t *f,aw_winkeys_magic_t *m){
    memset(f,0,sizeof(*f));f->open=1;f->castable=1;f->selected=-1;f->cursor=1;
    memset(m,0,sizeof(*m));
    m->ctx=f;m->rows=mg_rows;m->row=mg_row;m->cursor=mg_cursor;m->selected=mg_selected;m->castable=mg_castable;
    m->status=mg_status;m->press=mg_press;m->say=mg_say;
}
static void magic_tests(void){
    fake_magic_t f;aw_winkeys_magic_t m;
    /* a scroll under Magic Items by its record id (any case): two Down arrows, Enter, Esc */
    mg_fill(&f,&m);
    CHECK(AW_WinKeysMagic(&m,"SC_OndusiSunhinging")==AW_WINKEYS_DONE && f.selected==3 && !f.open);
    CHECK(!strcmp(f.said,"magic: select: done: sc_ondusisunhinging (\"Ondusi's Unhinging\"), a magic item, with the Magic "
                         "window's own keys (row 4 of 4; Enter); the window says \"Ondusi's Unhinging: cast once, 1 carried\"; "
                         "the Magic window closed\n"));
    CHECK(f.nkeys==4 && f.keys[0]==AW_WINKEYS_KEY_DOWN && f.keys[1]==AW_WINKEYS_KEY_DOWN && f.keys[2]==AW_WINKEYS_KEY_ENTER &&
          f.keys[3]==AW_WINKEYS_KEY_CLOSE);
    /* a power by its name: the Up arrow */
    mg_fill(&f,&m);
    CHECK(AW_WinKeysMagic(&m,"ancestor guardian")==AW_WINKEYS_DONE && f.selected==0);
    CHECK(strstr(f.said,"magic: select: done: - (\"Ancestor Guardian\"), a power,") && f.keys[0]==AW_WINKEYS_KEY_UP);
    /* not listed; no casting; a stuck arrow; an Enter that selects nothing; a window that will not close */
    mg_fill(&f,&m);
    CHECK(AW_WinKeysMagic(&m,"sc_paper")==AW_WINKEYS_REFUSED && !f.open && f.selected==-1);
    CHECK(!strcmp(f.said,"magic: select: REFUSED: not listed: sc_paper is not in the Magic window (4 rows: Powers, Spells, "
                         "Magic Items); the Magic window closed\n"));
    mg_fill(&f,&m);f.castable=0;
    CHECK(AW_WinKeysMagic(&m,"fire bite")==AW_WINKEYS_REFUSED && strstr(f.said,"REFUSED: no casting:") && !f.open);
    mg_fill(&f,&m);f.stuck=AW_WINKEYS_KEY_DOWN;
    CHECK(AW_WinKeysMagic(&m,"my spell")==AW_WINKEYS_FAILED && strstr(f.said,"the Down arrow took the cursor from row 2 to row 2, not 3"));
    mg_fill(&f,&m);f.enter_stuck=1;
    CHECK(AW_WinKeysMagic(&m,"fire bite")==AW_WINKEYS_FAILED && strstr(f.said,"Enter did not select row 2") && !f.open);
    mg_fill(&f,&m);f.close_stuck=1;
    CHECK(AW_WinKeysMagic(&m,"fire bite")==AW_WINKEYS_FAILED && f.selected==1);
    CHECK(strstr(f.said,"magic: select: FAILED: the Magic window did not close after 3 presses of Esc"));
    mg_fill(&f,&m);f.open=0;
    CHECK(AW_WinKeysMagic(&m,"fire bite")==AW_WINKEYS_FAILED && strstr(f.said,"the Magic window is not open"));
    puts("magic: a scroll and a power selected with the window's own keys; not listed, no casting and the failures");
}

static void args_tests(void){
    aw_winkeys_args_t a;char why[160];
    char *use2[]={"use","p_restore_agility_s","2"},*equip[]={"EQUIP","Silver War Axe"},*select1[]={"select","sc_x"};
    char *bad_count[]={"use","x","21"},*zero[]={"use","x","0"},*equip_count[]={"equip","x","2"},*none[]={"drink","x"};
    char *bare[]={"use"};
    CHECK(AW_WinKeysArgs(3,use2,&a,why,sizeof(why)) && a.what==AW_WINKEYS_USE && a.count==2 && !strcmp(a.item,"p_restore_agility_s"));
    CHECK(AW_WinKeysArgs(2,equip,&a,why,sizeof(why)) && a.what==AW_WINKEYS_EQUIP && a.count==1);
    CHECK(AW_WinKeysArgs(2,select1,&a,why,sizeof(why)) && a.what==AW_WINKEYS_SELECT);
    CHECK(!AW_WinKeysArgs(3,bad_count,&a,why,sizeof(why)) && a.what==AW_WINKEYS_USE && strstr(why,"the count is 1 to 20"));
    CHECK(!AW_WinKeysArgs(3,zero,&a,why,sizeof(why)));
    CHECK(!AW_WinKeysArgs(3,equip_count,&a,why,sizeof(why)) && a.what==AW_WINKEYS_EQUIP);
    CHECK(!AW_WinKeysArgs(2,none,&a,why,sizeof(why)) && !a.what && strstr(why,"drink: expected use ITEM"));
    CHECK(!AW_WinKeysArgs(1,bare,&a,why,sizeof(why)) && strstr(why,"expected the item's record id"));
    CHECK(!AW_WinKeysArgs(0,bare,&a,why,sizeof(why)));
    CHECK(!strcmp(AW_WinKeysWord(AW_WINKEYS_USE),"inventory: use") && !strcmp(AW_WinKeysWord(AW_WINKEYS_SELECT),"magic: select"));
    puts("arguments: use ITEM [COUNT 1-20], equip ITEM, select ITEM; the rest refused, naming the form");
}

int main(void){
    inventory_tests();
    magic_tests();
    args_tests();
    if(failures){printf("%d failure(s)\n",failures);return 1;}
    puts("aw_winkeys rules: ok");
    return 0;
}
