/* SPDX-License-Identifier: GPL-3.0-only
 * ALCHEMY-WINDOW-V2-ICONS-74: linked beside an alchemy window fixture (tests/test_alchemy.py), it switches the window to
 * its picture layout before the fixture's main runs (the saved setting aw_alchemy_layout 1) and gives it the engine's two
 * picture parts as checks: every box's frame is 34 x 34 in the window's left box, every picture a 32 x 32 place one
 * pixel inside a frame, in a slot of the window's own, for an id the catalogue knows. The fixture's own checks then run
 * unchanged in the picture layout: every rule and key of the window holds in both layouts. */
#include "quakedef.h"
#include "aw_alchemy.h"
#include <assert.h>
extern cvar_t aw_alchemy_layout;
static int frame_x=-1,frame_y=-1;
static void frame(int x,int y,int w,int h,int lit){
    assert(w==34 && h==34 && !lit && x>=8 && x+w<=156 && y>=22 && y+h<=166);
    frame_x=x;frame_y=y;
}
static int picture(aw_icon_t *slot,const char *id,int x,int y,int w,int h){
    aw_inventory_item_t it;
    assert(slot && id && id[0] && w==32 && h==32 && x==frame_x+1 && y==frame_y+1);
    assert(AW_InventoryRead(id,&it) && (it.flags&AW_INV_ALCHEMY));
    if(strcmp(slot->key,id)){strncpy(slot->key,id,sizeof(slot->key)-1);slot->ok=1;slot->w=slot->h=32;}
    return 1;
}
__attribute__((constructor)) static void pictures_on(void){
    aw_alchemy_layout.value=1;aw_alchemy_item_picture=picture;aw_alchemy_frame=frame;
}
