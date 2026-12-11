/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_soulgem_rules.c: the soul gem rules, pure (aw_soulgem.h; native tests tests/aga_soulgem_test.c). */
#include <string.h>
#include "aw_soulgem.h"

void AW_SoulGemDefaults(aw_soulgem_settings_t *s){
    if(!s)return;
    s->soulgem_mult=3.0f;s->fatigue_base=1.25f;s->fatigue_mult=0.5f;   /* the masters' GMSTs */
}
static int same(const char *a,const char *b){
    for(;*a && *b;a++,b++){
        int x=(unsigned char)*a,y=(unsigned char)*b;
        if(x>='A' && x<='Z')x+=32;
        if(y>='A' && y<='Z')y+=32;
        if(x!=y)return 0;
    }
    return !*a && !*b;
}
int AW_SoulGemSetting(aw_soulgem_settings_t *s,const char *name,float value){
    if(!s || !name || !(value==value) || value>1e9f || value<-1e9f)return 0;
    if(same(name,"fSoulgemMult")){s->soulgem_mult=value;return 1;}
    if(same(name,"fFatigueBase")){s->fatigue_base=value;return 1;}
    if(same(name,"fFatigueMult")){s->fatigue_mult=value;return 1;}
    return 0;
}
int AW_SoulGemIs(const char *id){
    static const char prefix[]="misc_soulgem";int i;
    if(!id)return 0;
    for(i=0;prefix[i];i++){
        int c=(unsigned char)id[i];
        if(c>='A' && c<='Z')c+=32;
        if(c!=prefix[i])return 0;
    }
    return 1;
}
int AW_SoulGemPick(const aw_soulgem_slot_t *gems,int n,int soul,float mult){
    int i,best=-1;float best_capacity=0;
    if(!gems || soul<=0)return -1;
    for(i=0;i<n;i++){
        float capacity=(float)gems[i].value*mult;
        if(gems[i].empty<1 || !(capacity>=(float)soul))continue;
        if(best<0 || capacity<best_capacity){best=i;best_capacity=capacity;}
    }
    return best;
}
long AW_SoulGemValue(int value,int soul){
    double v;
    if(soul<=0)return value;
    v=(double)value*(double)soul;
    if(v>2147483647.0)return 2147483647L;
    if(v<-2147483647.0)return -2147483647L;
    return (long)v;
}
float AW_SoulGemFatigueTerm(const aw_soulgem_settings_t *s,float current,float maximum){
    float share=1.0f;
    if(!s)return 1.0f;
    if((long)maximum!=0)share=current/maximum;   /* std::floor(max) == 0: the share 1 */
    if(share<0)share=0;
    return s->fatigue_base-s->fatigue_mult*(1.0f-share);
}
float AW_SoulGemRechargeChance(float enchant,float intelligence,float luck,float fatigue_term){
    float luck_term=0.1f*luck,int_term=0.2f*intelligence;
    if(luck_term<1 || luck_term>10)luck_term=1;     /* the original's own clamp: outside 1..10 it counts 1 */
    if(int_term>20)int_term=20;
    if(int_term<1)int_term=1;
    return (enchant+int_term+luck_term)*fatigue_term;
}
float AW_SoulGemRecharged(float charge,float maximum,int soul,int roll,float chance){
    float c;
    if(!((float)roll<chance))return -1;
    c=charge+(float)soul*((float)roll/chance);
    return c>maximum?maximum:c;
}
int AW_SoulGemSelfSucceeds(int chance,int roll){return roll<chance;}
