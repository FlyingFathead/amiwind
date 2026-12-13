/* SPDX-License-Identifier: GPL-2.0-or-later
 * The stats gym's formula check (STATS-GYM-73; tests/test_stats_gym.py FormulaCheck): the engine's own skill-gain and
 * level-progress functions (aw_levelup_rules.c: AW_LevelupSkillUsed, AW_LevelupSkillRaise, AW_LevelupDue) against
 * the counts tools/gym_reference.py formula_table works out from the original's rules and the masters' values. The
 * input file (argv[1]) holds the settings and skill rows, then one line a case:
 *   point SKILL USE CLASS_SPEC PLACE BASE LO HI LP AR SR: from BASE, the uses of USE until the skill rises are LO to
 *         HI; then the skill is BASE + 1, its progress 0, the level progress LP, the governing attribute's count AR,
 *         the specialization's count SR (PLACE 2 major, 1 minor, 0 misc; CLASS_SPEC the class's specialization)
 *   level SKILL USE CLASS_SPEC PLACE BASE POINTS LO HI: from BASE, the uses until a level is due are LO to HI, and
 *         the skill has risen POINTS times
 *   cap SKILL USE: at 100 a use gains nothing (-1)
 *   nolevel SKILL CLASS_SPEC: a miscellaneous skill raised from 0 to 100 never makes a level due
 * With "mismatch N" after the file the run passes only when at least N cases disagree (a deliberately wrong reference:
 * the check decides). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_levelup.h"

static aw_levelup_rules_t rules;
static int cases,mismatches;

static void klass(aw_class_t *k,int skill,int place,int special)
{
    memset(k,0,sizeof(*k));
    memset(k->skills,AW_LEVELUP_SKILLS,sizeof(k->skills));   /* no skill: an index past the last */
    k->special=(unsigned char)special;
    if(place==2)k->skills[1]=(unsigned char)skill;           /* the CLDT pairs: odd places major, even minor */
    else if(place==1)k->skills[0]=(unsigned char)skill;
}
static void fresh(aw_character_t *c,int skill,int base)
{
    memset(c,0,sizeof(*c));
    c->valid=1;c->skills[skill]=(short)base;
}
static void miss(const char *line,const char *why,long got)
{
    if(++mismatches<=20)printf("MISMATCH %s: %s %ld\n",line,why,got);
}
static void point(const char *line)
{
    int skill,use,spec,place,base,lo,hi,lp,ar,sr,r=0;long n;aw_class_t k;aw_character_t c;
    if(sscanf(line,"point %d %d %d %d %d %d %d %d %d %d",&skill,&use,&spec,&place,&base,&lo,&hi,&lp,&ar,&sr)!=10){
        printf("BAD LINE %s\n",line);exit(2);}
    klass(&k,skill,place,spec);fresh(&c,skill,base);
    for(n=1;n<=hi+2;n++)if((r=AW_LevelupSkillUsed(&rules,&k,&c,skill,use,1))!=0)break;
    cases++;
    if(r!=1){miss(line,"no raise within HI + 2 uses, the last result",r);return;}
    if(n<lo || n>hi){miss(line,"uses to the point",n);return;}
    if(c.skills[skill]!=base+1 || c.progress[skill]!=0){miss(line,"the skill after the raise",c.skills[skill]);return;}
    if(c.level_progress!=lp){miss(line,"level progress",c.level_progress);return;}
    if(c.raises[rules.attribute[skill]]!=ar){miss(line,"attribute count",c.raises[rules.attribute[skill]]);return;}
    if(c.special[rules.spec[skill]]!=sr){miss(line,"specialization count",c.special[rules.spec[skill]]);return;}
}
static void level(const char *line)
{
    int skill,use,spec,place,base,points,lo,hi,r;long n;aw_class_t k;aw_character_t c;
    if(sscanf(line,"level %d %d %d %d %d %d %d %d",&skill,&use,&spec,&place,&base,&points,&lo,&hi)!=8){
        printf("BAD LINE %s\n",line);exit(2);}
    klass(&k,skill,place,spec);fresh(&c,skill,base);
    for(n=1;n<=hi+2 && !AW_LevelupDue(&rules,&c);n++)
        if((r=AW_LevelupSkillUsed(&rules,&k,&c,skill,use,1))<0)break;
    n--;
    cases++;
    if(!AW_LevelupDue(&rules,&c)){miss(line,"no level due within HI + 2 uses, uses",n);return;}
    if(n<lo || n>hi){miss(line,"uses to the level",n);return;}
    if(c.skills[skill]!=base+points){miss(line,"the skill at the level",c.skills[skill]);return;}
}
static void cap(const char *line)
{
    int skill,use,r;aw_class_t k;aw_character_t c;
    if(sscanf(line,"cap %d %d",&skill,&use)!=2){printf("BAD LINE %s\n",line);exit(2);}
    klass(&k,skill,2,0);fresh(&c,skill,100);
    r=AW_LevelupSkillUsed(&rules,&k,&c,skill,use,1);
    cases++;
    if(r!=-1 || c.skills[skill]!=100 || c.progress[skill]!=0 || c.level_progress)miss(line,"a use at 100",r);
}
static void nolevel(const char *line)
{
    int skill,spec,i;aw_class_t k;aw_character_t c;
    if(sscanf(line,"nolevel %d %d",&skill,&spec)!=2){printf("BAD LINE %s\n",line);exit(2);}
    klass(&k,skill,0,spec);fresh(&c,skill,0);
    for(i=0;i<100;i++)AW_LevelupSkillRaise(&rules,&k,&c,skill,AW_RAISE_USAGE);
    cases++;
    if(c.skills[skill]!=100 || c.level_progress || AW_LevelupDue(&rules,&c))miss(line,"misc raises to 100, level progress",
                                                                              c.level_progress);
}
int main(int argc,char **argv)
{
    FILE *f;char line[256],name[64];float use[4];double value;int skill,attribute,special,want=-1;size_t len;
    if(argc<2 || !(f=fopen(argv[1],"r"))){printf("no input file\n");return 2;}
    if(argc>3 && !strcmp(argv[2],"mismatch"))want=atoi(argv[3]);
    memset(&rules,0,sizeof(rules));
    while(fgets(line,sizeof(line),f)){
        len=strlen(line);
        while(len && (line[len-1]=='\n' || line[len-1]=='\r'))line[--len]=0;
        if(sscanf(line,"set %63s %lf",name,&value)==2){
            if(!AW_LevelupSettingSet(&rules,name,(float)value)){printf("UNKNOWN SETTING %s\n",name);return 2;}
        }else if(sscanf(line,"skill %d %d %d %f %f %f %f",&skill,&attribute,&special,use,use+1,use+2,use+3)==7){
            if(!AW_LevelupSkillRow(&rules,skill,attribute,special,use)){printf("BAD SKILL ROW %s\n",line);return 2;}
            rules.loaded=1;                                   /* the rows a case needs; the others stay empty */
        }else if(!strncmp(line,"point ",6))point(line);
        else if(!strncmp(line,"level ",6))level(line);
        else if(!strncmp(line,"cap ",4))cap(line);
        else if(!strncmp(line,"nolevel ",8))nolevel(line);
        else if(*line){printf("BAD LINE %s\n",line);return 2;}
    }
    fclose(f);
    printf("formula: %d cases, %d mismatches%s\n",cases,mismatches,want>=0?" (a wrong reference)":"");
    if(!cases)return 1;
    if(want>=0)return mismatches>=want && want>0?0:1;
    return mismatches?1:0;
}
