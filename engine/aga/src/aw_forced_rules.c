/* SPDX-License-Identifier: GPL-2.0-or-later
 * The saved block of a script's ForceSneak and screen fade (aw_forced_rules.h). */
#include <string.h>
#include "aw_forced_rules.h"

int AW_ForcedPack(unsigned char *out,int capacity,int player,const uint32_t *refs,int count,float fade){
    int i,k;unsigned char *p;unsigned int v;
    if(count<0 || count>255 || 11+4*count>capacity)return -1;
    memcpy(out,"AWFS",4);out[4]=1;out[5]=(unsigned char)(player!=0);out[6]=(unsigned char)count;p=out+7;
    for(i=0;i<count;i++)for(k=3;k>=0;k--)*p++=(unsigned char)(refs[i]>>(8*k));
    memcpy(&v,&fade,4);
    for(k=3;k>=0;k--)*p++=(unsigned char)(v>>(8*k));
    return 11+4*count;
}
int AW_ForcedUnpack(const unsigned char *p,int bytes,int *player,uint32_t *refs,int max,int *count,float *fade){
    int i,k,n;unsigned int v=0;float f;
    if(bytes<11 || memcmp(p,"AWFS",4) || p[4]!=1 || (n=p[6])>max || bytes<11+4*n)return -1;
    for(k=0;k<4;k++)v=(v<<8)|p[7+4*n+k];
    memcpy(&f,&v,4);
    if(!(f>=0 && f<=1))return -1;
    for(i=0;i<n;i++){
        uint32_t r=0;
        for(k=0;k<4;k++)r=(r<<8)|p[7+4*i+k];
        refs[i]=r;
    }
    *player=p[5]!=0;*count=n;*fade=f;
    return 11+4*n;
}
int AW_WerePack(unsigned char *out,int capacity,const aw_were_t *w,const uint32_t *refs,int count){
    int i,k;unsigned char *p;
    if(count<0 || count>255 || 95+4*count>capacity)return -1;
    memcpy(out,"AWWF",4);out[4]=2;out[5]=(unsigned char)((w->player?1:0)|(w->kept?2:0)|(w->mods_kept?4:0));
    out[6]=(unsigned char)((w->kills>>8)&255);out[7]=(unsigned char)(w->kills&255);p=out+8;
    for(i=0;i<8;i++){*p++=(unsigned char)((w->attr[i]>>8)&255);*p++=(unsigned char)(w->attr[i]&255);}
    for(i=0;i<27;i++){*p++=(unsigned char)((w->skill[i]>>8)&255);*p++=(unsigned char)(w->skill[i]&255);}
    *p++=(unsigned char)count;
    for(i=0;i<count;i++)for(k=3;k>=0;k--)*p++=(unsigned char)(refs[i]>>(8*k));
    /* version 2 (WEREWOLF-TRANSFORM-RULES-PARTIAL-68): the kept attribute modifiers */
    for(i=0;i<8;i++){*p++=(unsigned char)((w->attr_mod[i]>>8)&255);*p++=(unsigned char)(w->attr_mod[i]&255);}
    return 95+4*count;
}
int AW_WereUnpack(const unsigned char *p,int bytes,aw_were_t *w,uint32_t *refs,int max,int *count){
    int i,k,n,size;const unsigned char *q;
    if(bytes<79 || memcmp(p,"AWWF",4) || (p[4]!=1 && p[4]!=2) || (n=p[78])>max)return -1;
    size=(p[4]==2?95:79)+4*n;
    if(bytes<size)return -1;
    w->player=(p[5]&1)!=0;w->kept=(p[5]&2)!=0;w->kills=(p[6]<<8)|p[7];q=p+8;
    for(i=0;i<8;i++,q+=2)w->attr[i]=(short)((q[0]<<8)|q[1]);
    for(i=0;i<27;i++,q+=2)w->skill[i]=(short)((q[0]<<8)|q[1]);
    for(i=0;i<n;i++){
        uint32_t r=0;
        for(k=0;k<4;k++)r=(r<<8)|p[79+4*i+k];
        refs[i]=r;
    }
    /* version 1 kept no modifiers: the change back leaves them as they are (the form was made by an older engine,
     * which never cleared them) */
    w->mods_kept=p[4]==2 && (p[5]&4)!=0;
    for(i=0;i<8;i++)w->attr_mod[i]=0;
    if(p[4]==2)for(i=0,q=p+79+4*n;i<8;i++,q+=2)w->attr_mod[i]=(short)((q[0]<<8)|q[1]);
    *count=n;
    return size;
}
int AW_ForcedRunPack(unsigned char *out,int capacity,int player,const uint32_t *refs,int count){
    int i,k;unsigned char *p;
    if(count<0 || count>255 || 7+4*count>capacity)return -1;
    memcpy(out,"AWRN",4);out[4]=1;out[5]=(unsigned char)(player!=0);out[6]=(unsigned char)count;p=out+7;
    for(i=0;i<count;i++)for(k=3;k>=0;k--)*p++=(unsigned char)(refs[i]>>(8*k));
    return 7+4*count;
}
int AW_ForcedRunUnpack(const unsigned char *p,int bytes,int *player,uint32_t *refs,int max,int *count){
    int i,k,n;
    if(bytes<7 || memcmp(p,"AWRN",4) || p[4]!=1 || (n=p[6])>max || bytes<7+4*n)return -1;
    for(i=0;i<n;i++){
        uint32_t r=0;
        for(k=0;k<4;k++)r=(r<<8)|p[7+4*i+k];
        refs[i]=r;
    }
    *player=p[5]!=0;*count=n;
    return 7+4*n;
}
