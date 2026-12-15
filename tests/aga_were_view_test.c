/* SPDX-License-Identifier: GPL-3.0-only
 * The werewolf's first-person view (aw_were_view.c, WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69): when it is the werewolf's
 * first person, the field of view drawn, the overlay's frame rule, the eye height of the form and its one-time move,
 * the overlay file and its drawing over a view through the light table. Synthetic numbers only. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_were_view.h"

static unsigned char colormap[AW_WERE_OVERLAY_LEVELS*256];
static unsigned char view[200][320];

static int near(float a,float b){return fabsf(a-b)<.0005f;}

/* an AWO1 file of W x H cells, each cell's row from LEVEL(cx,cy) */
static int awo(unsigned char *out,int w,int h,int (*level)(int cx,int cy)){
    int cx,cy;
    memcpy(out,"AWO1",4);out[4]=(unsigned char)w;out[5]=(unsigned char)(w>>8);out[6]=(unsigned char)h;out[7]=(unsigned char)(h>>8);
    out[8]=23;out[9]=12;out[10]=12;out[11]=0;
    for(cy=0;cy<h;cy++)for(cx=0;cx<w;cx++)out[AW_WERE_OVERLAY_HEAD+cy*w+cx]=(unsigned char)level(cx,cy);
    return AW_WERE_OVERLAY_HEAD+w*h;
}
static int by_cell(int cx,int cy){return (cx+cy)%AW_WERE_OVERLAY_LEVELS;}
static int centre_clear(int cx,int cy){return cx>=24 && cx<40 && cy>=24 && cy<40?0:1+(cx*7+cy)%62;}

/* every pixel of the X, Y, W x H view: the row of the cell over it, by the spans the drawing uses */
static void check_view(int x,int y,int w,int h,const aw_were_overlay_t *m,int before){
    int px,py,cx,cy,x0,x1;
    for(py=0;py<200;py++)for(px=0;px<320;px++){
        int want=before;
        if(px>=x && px<x+w && py>=y && py<y+h){
            cy=(py-y)*m->h/h;
            for(cx=0,x0=0;cx<m->w;cx++,x0=x1){x1=(cx+1)*w/m->w;if(px-x>=x0 && px-x<x1)break;}
            assert(cx<m->w);
            if(m->level[cy*m->w+cx])want=(before+m->level[cy*m->w+cx])&255;
        }
        if(view[py][px]!=want){printf("pixel %d,%d: %d, want %d\n",px,py,view[py][px],want);assert(0);}
    }
}

int main(void){
    static unsigned char raw[AW_WERE_OVERLAY_HEAD+AW_WERE_OVERLAY_MAX*AW_WERE_OVERLAY_MAX+4];
    static aw_were_overlay_t map;
    int n,i,L,p;float out;
    const float own=124.7052f*.25f,ratio=.918787f,mins=-24;

    /* player.cpp 469-482: the werewolf's first person only */
    assert(AW_WereViewFirstPerson(1,0,0,0));
    assert(!AW_WereViewFirstPerson(0,0,0,0));      /* not in the form */
    assert(!AW_WereViewFirstPerson(1,1,0,0));      /* third person, an orbit, the death camera */
    assert(!AW_WereViewFirstPerson(1,0,1,0));      /* dbg vanish */
    assert(!AW_WereViewFirstPerson(1,0,0,1));      /* a debug camera or photo mode */

    /* the field of view: Morrowind.ini's in the werewolf's first person, the setting's otherwise; 0 = no change */
    assert(near(AW_WereViewFov(90,1,100),100));
    assert(near(AW_WereViewFov(90,0,100),90));
    assert(near(AW_WereViewFov(75,1,0),75));
    assert(near(AW_WereViewFov(90,1,200),AW_WERE_VIEW_FOV_MAX) && near(AW_WereViewFov(90,1,5),AW_WERE_VIEW_FOV_MIN));
    assert(near(AW_WereViewFov(90,1,NAN),90));
    assert(near(AW_WERE_VIEW_FOV_SHIPPED,100));

    /* the overlay: drawn once per world frame, in the werewolf's first person, with the setting, a map and the light
     * table the view's pixels are in */
    assert(AW_WereViewOverlayOn(1,1,1,0,7,6));
    assert(!AW_WereViewOverlayOn(1,1,1,0,7,7));    /* the world was not drawn again: never twice over one frame */
    assert(!AW_WereViewOverlayOn(0,1,1,0,7,6) && !AW_WereViewOverlayOn(1,0,1,0,7,6) && !AW_WereViewOverlayOn(1,1,0,0,7,6));
    assert(!AW_WereViewOverlayOn(1,1,1,1,7,6));    /* a palette set showing a palette of its own */

    /* the eye: the werewolf's first-person Camera over the player's, in the form, in either view */
    assert(near(AW_WereViewEye(own,1,ratio),own*ratio) && near(AW_WereViewEye(own,0,ratio),own));
    assert(near(AW_WereViewEye(own,1,0),own));                   /* an image without the ratio: the own eye */
    printf("eye: own %.3f, the werewolf's %.3f (%.3f lower)\n",own,own*ratio,own-own*ratio);
    /* into the form: the view offset at the own eye moves once to the werewolf's; then it stays */
    out=0;assert(AW_WereViewEyeFix(own+mins,own,mins,1,ratio,&out) && near(out,own*ratio+mins));
    assert(!AW_WereViewEyeFix(out,own,mins,1,ratio,&out));
    /* back: from the werewolf's eye to the own */
    assert(AW_WereViewEyeFix(own*ratio+mins,own,mins,0,ratio,&out) && near(out,own+mins));
    assert(!AW_WereViewEyeFix(own+mins,own,mins,0,ratio,&out));
    /* a knockdown's fall, dbg eyeheight's offset: left as they are */
    assert(!AW_WereViewEyeFix(mins+4,own,mins,1,ratio,&out) && !AW_WereViewEyeFix(10,own,mins,1,ratio,&out));
    /* no ratio, the same eye, no eye known: nothing */
    assert(!AW_WereViewEyeFix(own+mins,own,mins,1,0,&out) && !AW_WereViewEyeFix(own+mins,own,mins,1,1,&out));
    assert(!AW_WereViewEyeFix(mins,0,mins,1,ratio,&out));

    /* the file */
    n=awo(raw,64,64,by_cell);
    assert(AW_WereOverlayParse(raw,n,&map) && map.w==64 && map.h==64 && map.rgb[0]==23 && map.level[65]==2);
    assert(!AW_WereOverlayParse(raw,n-1,&map) && !AW_WereOverlayParse(raw,n+1,&map));
    raw[0]='X';assert(!AW_WereOverlayParse(raw,n,&map));raw[0]='A';
    raw[AW_WERE_OVERLAY_HEAD+5]=AW_WERE_OVERLAY_LEVELS;assert(!AW_WereOverlayParse(raw,n,&map));   /* no such row */
    n=awo(raw,65,1,by_cell);assert(!AW_WereOverlayParse(raw,n,&map));                         /* over 64 cells */
    n=awo(raw,0,4,by_cell);assert(!AW_WereOverlayParse(raw,n,&map));
    assert(!AW_WereOverlayParse(NULL,0,&map));

    /* the drawing: a light table whose row L turns pixel P into P + L, so each pixel shows the row it went through */
    for(L=0;L<AW_WERE_OVERLAY_LEVELS;L++)for(p=0;p<256;p++)colormap[L*256+p]=(unsigned char)((p+L)&255);
    n=awo(raw,64,64,by_cell);assert(AW_WereOverlayParse(raw,n,&map));
    memset(view,9,sizeof(view));
    /* the view of a 320 x 200 screen above a 48-line status area: 320 x 152; the count is the pixels under the cells
     * of a row other than 0 (row 0 changes nothing) */
    {long changed=AW_WereOverlayDraw(&view[0][0],320,0,0,320,152,&map,colormap),want=0;int px,py;
     for(py=0;py<152;py++)for(px=0;px<320;px++)if(map.level[(py*64/152)*64+px*64/320])want++;
     assert(changed==want && want<320L*152);check_view(0,0,320,152,&map,9);}
    n=awo(raw,64,64,centre_clear);assert(AW_WereOverlayParse(raw,n,&map));
    memset(view,9,sizeof(view));
    {long changed=AW_WereOverlayDraw(&view[0][0],320,0,0,320,152,&map,colormap),want=0;int px,py;
     for(py=0;py<152;py++)for(px=0;px<320;px++)if(map.level[(py*64/152)*64+px*64/320])want++;
     assert(changed==want);check_view(0,0,320,152,&map,9);
     printf("changed %ld of %d pixels\n",changed,320*152);}
    /* a view at an offset and of an odd size, the map smaller than 64: every pixel through its own cell, once */
    n=awo(raw,13,7,by_cell);assert(AW_WereOverlayParse(raw,n,&map));
    memset(view,9,sizeof(view));
    AW_WereOverlayDraw(&view[0][0],320,17,11,301,97,&map,colormap);
    check_view(17,11,301,97,&map,9);
    /* nothing to draw on */
    assert(AW_WereOverlayDraw(NULL,320,0,0,320,152,&map,colormap)==0 && AW_WereOverlayDraw(&view[0][0],320,0,0,320,152,&map,NULL)==0);
    assert(AW_WereOverlayDraw(&view[0][0],320,0,0,0,152,&map,colormap)==0);

    (void)i;
    printf("were view: ok\n");
    return 0;
}
