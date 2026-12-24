/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_interact_rules.c alone (DBG-USE-WHEN-FOCUS-75): the word usable of dbg goto and dbg interact, and when the walk
 * asks the use key's focus on the way (AW_InteractUsableAsk: within the use key's reach only, at most once in
 * AW_IX_USABLE_FRAMES frames). The engine's half (the ask in the three walks, its line and the done line's words) is
 * checked by tests/test_use_when_focus.py. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_listbox.h"
#include "aw_interact.h"

static int parse(const char *line,aw_ix_args_t *a){
    static char text[256];char *words[16];int n=0;char *w;
    snprintf(text,sizeof(text),"%s",line);
    for(w=strtok(text," ");w && n<16;w=strtok(NULL," "))words[n++]=w;
    return AW_InteractArgs(n,words,a);
}

static void words_checks(void){
    aw_ix_args_t a;
    /* off unless asked; beside the way, path, noorbit, jump and magic, in any order, once */
    assert(parse("bk_notetoamaya",&a) && !a.usable);
    assert(parse("bk_notetoamaya usable",&a) && a.usable && !strcmp(a.id,"bk_notetoamaya") && a.how==AW_IX_WALK);
    assert(parse("ref 470785 path run USABLE",&a) && a.usable && a.path && a.how==AW_IX_RUN && a.reference==470785ul);
    assert(parse("caius cosades usable auto",&a) && a.usable && a.how==AW_IX_AUTO && !strcmp(a.id,"caius cosades"));
    assert(parse("misc_com_bucket_01 2 usable noorbit jump",&a) && a.usable && a.noorbit && a.jump && a.copy==2 &&
           !strcmp(a.id,"misc_com_bucket_01"));
    assert(parse("ref 117172 fly usable",&a) && a.usable && a.how==AW_IX_FLY);
    /* the word ends the id's words, as the other words do */
    assert(parse("fargoth usable",&a) && !strcmp(a.id,"fargoth"));
    /* refused: twice, alone, at a point (nothing to focus), with tp (a teleport walks nothing on the way) */
    assert(!parse("fargoth usable usable",&a));
    assert(!parse("usable",&a));
    assert(!parse("point 1 2 3 usable",&a) && !parse("point 1 2 3 run usable",&a));
    assert(!parse("fargoth tp usable",&a) && !parse("ref 470785 usable tp",&a));
}

static void ask_checks(void){
    const float reach=150;
    /* beyond the reach, or unmeasured: never asked, whatever the frame */
    assert(!AW_InteractUsableAsk(151,reach,100,0));
    assert(!AW_InteractUsableAsk(-1,reach,100,0));
    assert(!AW_InteractUsableAsk((float)NAN,reach,100,0));
    /* within it: the first ask at once, at the reach itself too */
    assert(AW_InteractUsableAsk(150,reach,100,0));
    assert(AW_InteractUsableAsk(0,reach,100,0));
    assert(AW_InteractUsableAsk(40,reach,1,0));
    /* then at most once in AW_IX_USABLE_FRAMES frames */
    assert(AW_IX_USABLE_FRAMES==4);
    assert(!AW_InteractUsableAsk(40,reach,101,100) && !AW_InteractUsableAsk(40,reach,103,100));
    assert(AW_InteractUsableAsk(40,reach,104,100) && AW_InteractUsableAsk(40,reach,200,100));
    /* a frame counter that went back (a new map's count): asked again at once */
    assert(AW_InteractUsableAsk(40,reach,5,100));
    /* within the frames but beyond the reach: no */
    assert(!AW_InteractUsableAsk(400,reach,104,100));
}

int main(void){
    words_checks();
    ask_checks();
    puts("aga_usable_test: ok");
    return 0;
}
