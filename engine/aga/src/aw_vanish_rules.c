/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_vanish_rules.c: the pure rules of dbg vanish (aw_vanish.h, DBG-VANISH-72): its switch word and where the HUD's
 * VANISH mark goes. No engine dependencies; host-tested by tests/aga_vanish_test.c. */
#include <string.h>
#include "aw_vanish.h"

static int same_word(const char *a,const char *b) {
    for(;*a && *b;a++,b++){
        char x=*a>='A' && *a<='Z'?(char)(*a-'A'+'a'):*a,y=*b>='A' && *b<='Z'?(char)(*b-'A'+'a'):*b;
        if(x!=y)return 0;
    }
    return !*a && !*b;
}
/* ARGC words after "vanish" (0 or 1), WORD the first: on/true/1, off/false/0, none toggles */
int AW_VanishWord(int argc,const char *word) {
    if(argc==0)return -1;
    if(argc!=1 || !word)return -2;
    if(same_word(word,"on") || same_word(word,"true") || !strcmp(word,"1"))return 1;
    if(same_word(word,"off") || same_word(word,"false") || !strcmp(word,"0"))return 0;
    return -2;
}
int AW_VanishMarkPlace(int width,int height,int view_bottom,int lift,int guard_w,int *x,int *y) {
    int mx,my;
    if(height-view_bottom<24)return 0;      /* no strip under the view (a full-screen view size): no room */
    mx=width-6-AW_VANISH_MARK_W-(guard_w>0?guard_w+AW_VANISH_MARK_GAP:0);
    my=height-(lift>0?lift:0)-AW_VANISH_MARK_H-1;
    if(mx<AW_VANISH_MARK_LEFT || my<view_bottom)return 0;
    if(x)*x=mx;
    if(y)*y=my;
    return 1;
}
int AW_VanishMarkReserve(int vanished,int guard_w) {
    if(!vanished)return 0;
    return AW_VANISH_MARK_W+AW_VANISH_MARK_GAP+(guard_w>0?guard_w+AW_VANISH_MARK_GAP:0);
}
