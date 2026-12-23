/* SPDX-License-Identifier: GPL-2.0-or-later
 * The levelling rules as pure functions (aw_levelup.h; host tested by tests/aga_levelup_rules_test.c).
 * Rule from OpenMW 0.51 files/data-mw/scripts/omw/playerskillhandlers.lua, apps/openmw/mwgui/levelupdialog.cpp
 * and apps/openmw/mwmechanics/npcstats.cpp; independent code, numbers from the master file's game settings. */
#include <string.h>
#include "aw_levelup.h"

static const char *const setting_names[AW_LEVELUP_SETTING_COUNT]={
    "fMajorSkillBonus","fMinorSkillBonus","fMiscSkillBonus","fSpecialSkillBonus","fLevelUpHealthEndMult",
    "iLevelupTotal","iLevelupMajorMult","iLevelupMinorMult","iLevelupMajorMultAttribute","iLevelupMinorMultAttribute",
    "iLevelupMiscMultAttriubte","iLevelupSpecialization",
    "iLevelUp01Mult","iLevelUp02Mult","iLevelUp03Mult","iLevelUp04Mult","iLevelUp05Mult",
    "iLevelUp06Mult","iLevelUp07Mult","iLevelUp08Mult","iLevelUp09Mult","iLevelUp10Mult"};
static int same(const char *a,const char *b)
{
    for(;*a && *b;a++,b++){
        int x=*a>='A' && *a<='Z'?*a+32:*a,y=*b>='A' && *b<='Z'?*b+32:*b;
        if(x!=y)return 0;
    }
    return !*a && !*b;
}
const char *AW_LevelupSettingName(int index){return index>=0 && index<AW_LEVELUP_SETTING_COUNT?setting_names[index]:"";}
int AW_LevelupSettingSet(aw_levelup_rules_t *r,const char *name,float value)
{
    int i;
    for(i=0;i<AW_LEVELUP_SETTING_COUNT;i++)if(same(name,setting_names[i]))break;
    if(i==AW_LEVELUP_SETTING_COUNT)return 0;
    switch(i){
    case 0:r->major=value;break;
    case 1:r->minor=value;break;
    case 2:r->misc=value;break;
    case 3:r->special=value;break;
    case 4:r->health_end=value;break;
    case 5:r->total=(int)value;break;
    case 6:r->major_mult=(int)value;break;
    case 7:r->minor_mult=(int)value;break;
    case 8:r->major_attribute=(int)value;break;
    case 9:r->minor_attribute=(int)value;break;
    case 10:r->misc_attribute=(int)value;break;
    case 11:r->specialization=(int)value;break;
    default:r->mult[i-12]=(int)value;break;
    }
    r->seen_settings|=1UL<<i;
    return 1;
}
int AW_LevelupSkillRow(aw_levelup_rules_t *r,int skill,int attribute,int special,const float *use)
{
    int i;
    if(skill<0 || skill>=AW_LEVELUP_SKILLS || attribute<0 || attribute>7 || special<0 || special>2)return 0;
    for(i=0;i<4;i++)if(!(use[i]>=0 && use[i]<=1000))return 0;
    r->attribute[skill]=(unsigned char)attribute;r->spec[skill]=(unsigned char)special;
    for(i=0;i<4;i++)r->use[skill][i]=use[i];
    r->seen_skills|=1UL<<skill;
    return 1;
}
int AW_LevelupRulesComplete(const aw_levelup_rules_t *r)
{
    return r->seen_settings==(1UL<<AW_LEVELUP_SETTING_COUNT)-1 && r->seen_skills==(1UL<<AW_LEVELUP_SKILLS)-1 &&
        r->major>0 && r->minor>0 && r->misc>0 && r->special>0 && r->total>0;
}
int AW_LevelupSkillClass(const aw_class_t *k,int skill)
{
    int i;
    if(!k)return 0;
    for(i=0;i<10;i++)if(k->skills[i]==skill)return (i&1)?2:1;
    return 0;
}
float AW_LevelupRequirement(const aw_levelup_rules_t *r,const aw_class_t *k,int skill,int base)
{
    int place=AW_LevelupSkillClass(k,skill);
    float factor=place==2?r->major:place==1?r->minor:r->misc;
    if(k && skill>=0 && skill<AW_LEVELUP_SKILLS && r->spec[skill]==k->special)factor*=r->special;
    return (float)(base+1)*factor;
}
int AW_LevelupSkillRaise(const aw_levelup_rules_t *r,const aw_class_t *k,aw_character_t *c,int skill,int source)
{
    int place,attribute,spec;
    /* MAGIC-STAT-EFFECTS-IN-RULES-72: the cap is the base skill's (OpenMW getBase), a Fortify Skill's share left out; the
     * raise moves the base, and the modified value with it */
    if(skill<0 || skill>=AW_LEVELUP_SKILLS || AW_CHARACTER_SKILL_BASE(c,skill)>=100)return 0;
    place=AW_LevelupSkillClass(k,skill);
    c->skills[skill]++;
    if(place==2)c->level_progress=(short)(c->level_progress+r->major_mult);
    else if(place==1)c->level_progress=(short)(c->level_progress+r->minor_mult);
    attribute=r->attribute[skill];spec=r->spec[skill];
    c->raises[attribute]=(short)(c->raises[attribute]+(place==2?r->major_attribute:place==1?r->minor_attribute:r->misc_attribute));
    c->special[spec]=(short)(c->special[spec]+r->specialization);
    if(source==AW_RAISE_USAGE)c->progress[skill]=0;
    return 1;
}
int AW_LevelupBookFirstRead(const aw_levelup_rules_t *r,const aw_class_t *k,aw_character_t *c,int index,int skill)
{
    unsigned long bit;
    if(index<0 || index>=AW_BOOKS_READ_MAX || skill<0 || skill>=AW_LEVELUP_SKILLS)return -1;
    bit=1UL<<(index&31);
    if(c->books_read[index>>5]&bit)return -1;
    c->books_read[index>>5]|=bit;
    return r->loaded && AW_LevelupSkillRaise(r,k,c,skill,AW_RAISE_BOOK)?1:0;
}
int AW_LevelupSkillUsed(const aw_levelup_rules_t *r,const aw_class_t *k,aw_character_t *c,int skill,int use,float scale)
{
    float gain,need;
    /* MAGIC-STAT-EFFECTS-IN-RULES-72: the base skill (OpenMW npcstats.cpp 188 getSkillProgressRequirement: 1 + getBase):
     * a Fortify Acrobatics of 1000 no longer stops the skill's progress while it lasts, nor raises the requirement */
    if(!r->loaded || skill<0 || skill>=AW_LEVELUP_SKILLS || use<0 || use>3 || AW_CHARACTER_SKILL_BASE(c,skill)>=100)return -1;
    gain=r->use[skill][use]*scale;
    if(!(gain>0))return 0;
    need=AW_LevelupRequirement(r,k,skill,AW_CHARACTER_SKILL_BASE(c,skill));
    if(!(need>0))return -1;
    c->progress[skill]+=gain/need;
    if(c->progress[skill]<1)return 0;
    return AW_LevelupSkillRaise(r,k,c,skill,AW_RAISE_USAGE);
}
float AW_LevelupMercantileScale(int buying,int final_price,int merchant_offer)
{
    long p=final_price<0?-(long)final_price:final_price,o=merchant_offer<0?-(long)merchant_offer:merchant_offer;
    if(!buying && p>o && p>0)return (float)((100*(p-o))/p);
    if(buying && p<o && o>0)return (float)((100*(o-p))/o);
    return 0;
}
int AW_LevelupDue(const aw_levelup_rules_t *r,const aw_character_t *c)
{
    return r->total>0 && c->level_progress>=r->total;
}
int AW_LevelupMultiplier(const aw_levelup_rules_t *r,const aw_character_t *c,int attribute)
{
    int n;
    if(attribute<0 || attribute>7 || c->raises[attribute]<=0)return 1;
    n=c->raises[attribute]>10?10:c->raises[attribute];
    return r->mult[n-1]>0?r->mult[n-1]:1;
}
int AW_LevelupApply(const aw_levelup_rules_t *r,aw_character_t *c,const int *picks,int count)
{
    int i,j,value;float gain;
    if(count<0 || count>3)return 0;
    for(i=0;i<count;i++){
        if(picks[i]<0 || picks[i]>7)return 0;
        for(j=0;j<i;j++)if(picks[j]==picks[i])return 0;
    }
    for(i=0;i<count;i++){
        value=c->attributes[picks[i]]+AW_LevelupMultiplier(r,c,picks[i]);
        c->attributes[picks[i]]=(short)(value>100?100:value);
    }
    c->level_progress=(short)(c->level_progress-r->total);
    if(c->level_progress<0)c->level_progress=0;
    memset(c->raises,0,sizeof(c->raises));memset(c->special,0,sizeof(c->special));
    gain=c->attributes[5]*r->health_end;
    c->maximum[0]+=gain;
    c->current[0]+=gain;
    if(c->current[0]<1)c->current[0]=1;
    if(c->current[0]>c->maximum[0])c->current[0]=c->maximum[0];
    return ++c->level;
}
/* DBG-STATS-COMMANDS-62 (aw_levelup.h) */
int AW_LevelupSetLevel(const aw_levelup_rules_t *r,aw_character_t *c,int level)
{
    float gain;
    if(!r || !c || level<1 || level>AW_LEVEL_MAX)return 0;
    gain=(float)(level-c->level)*c->attributes[5]*r->health_end;
    c->maximum[0]+=gain;
    if(c->maximum[0]<1)c->maximum[0]=1;
    if(gain>0)c->current[0]+=gain;
    if(c->current[0]>c->maximum[0])c->current[0]=c->maximum[0];
    if(c->current[0]<1)c->current[0]=1;
    c->level=level;c->level_progress=0;
    memset(c->raises,0,sizeof(c->raises));memset(c->special,0,sizeof(c->special));
    return level;
}
void AW_LevelupRestore(aw_character_t *c)
{
    int i;
    if(!c)return;
    for(i=0;i<3;i++)if(c->current[i]<c->maximum[i])c->current[i]=c->maximum[i];
    c->current[0]=c->maximum[0];   /* PLAYER-HEALTH-OVER-MAX-63: health restores to its maximum, never stays above it */
}
void AW_LevelupMax(const aw_levelup_rules_t *r,aw_character_t *c,float magicka_mult)
{
    int i;
    if(!r || !c)return;
    for(i=0;i<8;i++){c->attributes[i]=100;c->damage[i]=0;}
    /* the base at 100, an active effect's share kept on top (MAGIC-STAT-EFFECTS-IN-RULES-72) */
    for(i=0;i<AW_LEVELUP_SKILLS;i++){c->skills[i]=(short)(100+c->skill_mod[i]);c->progress[i]=0;}
    c->level=AW_LEVEL_MAX;c->level_progress=0;
    memset(c->raises,0,sizeof(c->raises));memset(c->special,0,sizeof(c->special));
    c->maximum[0]=(c->attributes[0]+c->attributes[5])*.5f+(float)(AW_LEVEL_MAX-1)*c->attributes[5]*r->health_end;
    c->maximum[1]=(c->attributes[1]+c->modifiers[1])*(magicka_mult>0?magicka_mult:1);
    c->maximum[2]=0;
    for(i=0;i<6;i++)if(i!=1 && i!=4)c->maximum[2]+=c->attributes[i]+c->modifiers[i];
    for(i=0;i<3;i++)c->current[i]=c->maximum[i];
}
/* MWSCRIPT-DERIVED-MAXIMA-NOT-FOLLOWED-68 (aw_levelup.h); the modified value as OpenMW's getModified reads it, not
 * below 0 */
static float modified_attribute(const aw_character_t *c,int i)
{
    int v=c->attributes[i]+c->modifiers[i]-c->damage[i];
    return v<0?0.f:(float)v;
}
void AW_LevelupModified(const aw_character_t *c,float out[8])
{
    int i;
    for(i=0;i<8;i++)out[i]=c?modified_attribute(c,i):0.f;
}
/* the current toward VALUE as OpenMW 0.51 stat.cpp DynamicStat::setCurrent takes it with allowDecreaseBelowZero false
 * and allowIncreaseAboveModified true (creaturestats.cpp 151 and 415): a rise is taken whole, a fall to above 0 too; a
 * fall to 0 or below stops at 0, and a current already at 0 or below stays */
static float follow_current(float current,float value)
{
    if(value>current || value>0)return value;
    return current>0?0.f:current;
}
/* a maximum worked out again as VALUE, its current kept at its share of the maximum before (0 when that was not above
 * 0: creaturestats.cpp 149 and 413) */
static void follow(float *maximum,float *current,float value)
{
    float share=*maximum>0?*current / *maximum:0.f;
    *maximum=value;
    *current=follow_current(*current,value*share);
}
int AW_LevelupMaximaFollow(aw_character_t *c,const float before[8],float magicka_mult,const float extra[2])
{
    float now[8],sum;int moved=0;
    if(!c || !before)return 0;
    AW_LevelupModified(c,now);
    if(now[1]!=before[1]){
        follow(&c->maximum[1],&c->current[1],now[1]*(magicka_mult>0?magicka_mult:1.f)+(extra?extra[0]:0.f));
        moved|=1;
    }
    if(now[0]!=before[0] || now[2]!=before[2] || now[3]!=before[3] || now[5]!=before[5]){
        sum=now[0]+now[2]+now[3]+now[5];
        follow(&c->maximum[2],&c->current[2],(sum<0?0.f:sum)+(extra?extra[1]:0.f));
        moved|=2;
    }
    return moved;
}
int AW_LevelupSheetStore(aw_character_t *c,const short base[8],const short mod[8],float maximum[3],float current[3],
                         float magicka_mult,const float extra[2],const short damage[8])
{
    float before[8];int i,moved;
    if(!c || !base || !mod || !maximum || !current)return 0;
    AW_LevelupModified(c,before);
    for(i=0;i<8;i++){
        int m=mod[i];
        c->attributes[i]=base[i];
        if(damage){
            /* PLAYER-FORTIFY-END-AS-DAMAGE-61: the record's damage as it is (aw_effects.h AW_EffectsPlayerDamage), the
             * modifier the rest: OpenMW keeps the two apart (stat.cpp 119-189) */
            int d=damage[i]>0?damage[i]:0;
            if(m+d<0)d=-m;   /* a modifier below 0 is damage (setModifier) */
            c->damage[i]=(short)d;c->modifiers[i]=(short)(m+d);
            continue;
        }
        /* a record without its damage apart: the sheet keeps its fortify (race, birthsign) and its damage apart by guess
         * (the rule before PLAYER-FORTIFY-END-AS-DAMAGE-61: an ended fortify becomes damage) */
        if(m>=c->modifiers[i])c->damage[i]=0;
        if(m>c->modifiers[i])c->modifiers[i]=(short)m;
        else c->damage[i]=(short)(c->modifiers[i]-m);
    }
    for(i=0;i<3;i++){c->maximum[i]=maximum[i];c->current[i]=current[i];}
    moved=AW_LevelupMaximaFollow(c,before,magicka_mult,extra);
    for(i=1;i<3;i++){maximum[i]=c->maximum[i];current[i]=c->current[i];}   /* the record in step with the sheet */
    return moved;
}
const char *AW_LevelupClassImage(int combat,int magic,int stealth)
{
    const char *name="acrobat";
    int total=combat+magic+stealth,cf,mf,sf;
    if(total<=0)return name;
    cf=(int)((float)combat/total*10.f);mf=(int)((float)magic/total*10.f);sf=(int)((float)stealth/total*10.f);
    if(cf>7)name="warrior";else if(mf>7)name="mage";else if(sf>7)name="thief";
    switch(cf){
    case 7:name="warrior";break;
    case 6:name=sf==1?"barbarian":sf==3?"crusader":"knight";break;
    case 5:name=sf==3?"scout":"archer";break;
    case 4:name="rogue";break;
    default:break;
    }
    switch(mf){
    case 7:name="mage";break;
    case 6:name=cf==2?"sorcerer":combat==3?"healer":"battlemage";break;
    case 5:name="witchhunter";break;
    case 4:name="spellsword";break;
    default:break;
    }
    switch(sf){
    case 7:name="thief";break;
    case 6:name=mf==1?"agent":magic==3?"assassin":"acrobat";break;
    case 5:name=magic==3?"monk":"pilgrim";break;
    case 3:if(mf==3)name="bard";break;
    default:break;
    }
    return name;
}
void AW_LevelupBoxOpen(const aw_character_t *c,aw_levelup_box_t *b)
{
    int i,open=0;
    for(i=0;i<8;i++)if(c->attributes[i]<100)open++;
    b->coins=open<3?open:3;b->count=0;b->picks[0]=b->picks[1]=b->picks[2]=-1;
}
int AW_LevelupBoxPicked(const aw_levelup_box_t *b,int attribute)
{
    int i;
    for(i=0;i<b->count;i++)if(b->picks[i]==attribute)return 1;
    return 0;
}
int AW_LevelupBoxClick(const aw_character_t *c,aw_levelup_box_t *b,int attribute)
{
    int i;
    if(attribute<0 || attribute>7 || b->coins<=0)return 0;
    for(i=0;i<b->count;i++)if(b->picks[i]==attribute){
        for(;i<b->count-1;i++)b->picks[i]=b->picks[i+1];
        b->picks[--b->count]=-1;return 1;
    }
    if(c->attributes[attribute]>=100)return 0;
    if(b->count==b->coins)b->picks[b->coins-1]=attribute;
    else b->picks[b->count++]=attribute;
    return 1;
}
int AW_LevelupBoxValue(const aw_levelup_rules_t *r,const aw_character_t *c,const aw_levelup_box_t *b,int attribute)
{
    int v;
    if(attribute<0 || attribute>7)return 0;
    v=c->attributes[attribute];
    if(AW_LevelupBoxPicked(b,attribute))v+=AW_LevelupMultiplier(r,c,attribute);
    return v>100?100:v;
}
int AW_LevelupBoxReady(const aw_levelup_box_t *b){return b->count>=b->coins;}
