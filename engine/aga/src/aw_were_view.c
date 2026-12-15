/* SPDX-License-Identifier: GPL-2.0-or-later
 * The werewolf's first-person view, on numbers alone: aw_were_view.h. */
#include <string.h>
#include "aw_were_view.h"

int AW_WereViewFirstPerson(int form,int third_person,int vanished,int camera_held){
    return form && !third_person && !vanished && !camera_held;
}

float AW_WereViewFov(float fov,int were_first,float were_fov){
    /* player.cpp 471-473: the fallback's value replaces the setting's unless it is 0 */
    if(!were_first || !(were_fov>0 || were_fov<0))return fov;
    if(were_fov<AW_WERE_VIEW_FOV_MIN)return AW_WERE_VIEW_FOV_MIN;
    if(were_fov>AW_WERE_VIEW_FOV_MAX)return AW_WERE_VIEW_FOV_MAX;
    return were_fov;
}

int AW_WereViewOverlayOn(int were_first,int setting,int loaded,int texel_differs,int frame,int last){
    return were_first && setting && loaded && !texel_differs && frame!=last;
}

float AW_WereViewEye(float own,int form,float ratio){
    return form && ratio>0?own*ratio:own;
}

int AW_WereViewEyeFix(float current,float own,float mins_z,int form,float ratio,float *out){
    float want,other,d;
    if(!(own>0) || !(ratio>0) || ratio==1)return 0;
    want=AW_WereViewEye(own,form,ratio)+mins_z;
    other=AW_WereViewEye(own,!form,ratio)+mins_z;
    d=current-other;if(d<0)d=-d;
    if(d>=.01f)return 0;
    d=current-want;if(d<0)d=-d;
    if(d<.01f)return 0;
    if(out)*out=want;
    return 1;
}

int AW_WereOverlayParse(const unsigned char *raw,int size,aw_were_overlay_t *out){
    int w,h,i;
    if(!raw || !out || size<AW_WERE_OVERLAY_HEAD || memcmp(raw,"AWO1",4))return 0;
    w=raw[4]|(raw[5]<<8);h=raw[6]|(raw[7]<<8);
    if(w<1 || h<1 || w>AW_WERE_OVERLAY_MAX || h>AW_WERE_OVERLAY_MAX || size!=AW_WERE_OVERLAY_HEAD+w*h)return 0;
    for(i=0;i<w*h;i++)if(raw[AW_WERE_OVERLAY_HEAD+i]>=AW_WERE_OVERLAY_LEVELS)return 0;
    out->w=w;out->h=h;memcpy(out->rgb,raw+8,3);
    memcpy(out->level,raw+AW_WERE_OVERLAY_HEAD,(size_t)(w*h));
    return 1;
}

long AW_WereOverlayDraw(unsigned char *buffer,int rowbytes,int x,int y,int w,int h,const aw_were_overlay_t *map,
                        const unsigned char *colormap){
    int sy,cx,x0,x1,px;long changed=0;
    if(!buffer || !map || !colormap || w<1 || h<1 || x<0 || y<0 || map->w<1 || map->h<1)return 0;
    for(sy=0;sy<h;sy++){
        unsigned char *line=buffer+(long)(y+sy)*rowbytes+x;
        const unsigned char *cells=map->level+(long)(sy*map->h/h)*map->w;
        /* the cells across: each one's span of pixels, through its light-table row (none for row 0) */
        for(cx=0,x0=0;cx<map->w;cx++,x0=x1){
            const unsigned char *row;
            x1=(int)((long)(cx+1)*w/map->w);
            if(!cells[cx] || x1<=x0)continue;
            row=colormap+((int)cells[cx]<<8);
            for(px=x0;px<x1;px++)line[px]=row[line[px]];
            changed+=x1-x0;
        }
    }
    return changed;
}
