/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_gym_kits.c: the gym kits' rules (DBG-GYM-KITS-73; aw_gym_kits.h, docs/STATS_GYM.md "Kits"), pure: no file, no
 * game state. The kits file read into a table (the kits by training type, the maintainer's list of 10 December 2026:
 * each armour class, unarmored, a kit per weapon skill, a shield kit for Block, the security tools, the armorer's tools,
 * the alchemy apparatus; the file is the builder's config/gym-kits.txt, held only while a kit command runs), the search
 * over them, which catalogue rows a kit takes and the armour set a class kit gives. */
#include <string.h>
#include "aw_gym_kits.h"

/* the skills by the original's index (the SKIL records' INDX; aw_combat.h AW_SK_* names some of them) */
enum {SK_BLOCK=0,SK_ARMORER=1,SK_ALCHEMY=16,SK_SECURITY=18,SK_SKILLS=27};

/* ---- the kits file (aw_gym_kits.h "THE KITS FILE"; tools/gym_kits.py reads it the same way) ---- */
static const char *const source_word[4]={"tools","set","weapons","strip"};   /* AW_GK_* in order */
static const char *const class_word[3]={"light","medium","heavy"};
static const char *const strip_word[2]={"armour","hand"};                     /* AW_GK_STRIP_* in order */
static int word_index(const char *w,const char *const *words,int n){
    int i;
    for(i=0;i<n;i++)if(!strcmp(w,words[i]))return i;
    return -1;
}
/* one kit line (ended with 0) into K: 1, or 0 when it is refused */
static int kit_line(char *line,aw_gym_kit_t *k){
    char *f[7],*p=line,*bar;int n=0,i,len,skill=0;
    while(p){
        if(n==7)return 0;                              /* more than seven fields */
        f[n++]=p;
        if((bar=strchr(p,'|'))!=NULL){*bar=0;p=bar+1;}else p=NULL;
    }
    if(n!=7)return 0;
    len=(int)strlen(f[0]);
    if(len<1 || len>AW_GYM_KIT_NAME)return 0;
    for(i=0;i<len;i++)if(!((f[0][i]>='a' && f[0][i]<='z') || (f[0][i]>='0' && f[0][i]<='9')))return 0;
    len=(int)strlen(f[1]);
    if(len<1 || len>AW_GYM_KIT_GROUP)return 0;
    len=(int)strlen(f[2]);
    if(len<1 || len>2)return 0;
    for(i=0;i<len;i++){if(f[2][i]<'0' || f[2][i]>'9')return 0;skill=skill*10+f[2][i]-'0';}
    if(skill>=SK_SKILLS || (k->source=word_index(f[3],source_word,4))<0)return 0;
    k->arg=k->source==AW_GK_SET?word_index(f[4],class_word,3):k->source==AW_GK_STRIP?word_index(f[4],strip_word,2):
           strcmp(f[4],"-")?-1:0;
    if(k->arg<0 || !f[5][0])return 0;
    k->name=f[0];k->group=f[1];k->skill=skill;k->holds=f[5];k->words=f[6];
    return 1;
}
int AW_GymKitsParse(char *text,long size,aw_gym_kits_t *kits,int *bad_line){
    char *p=text,*end,*eol;int line=0,len,i,j;
    if(bad_line)*bad_line=0;
    if(!kits)return -1;
    kits->n=0;
    if(!text || size<1 || size>AW_GYM_KITS_BYTES)return -1;
    for(end=text+size;p<end;p=eol<end?eol+1:end){
        line++;
        for(eol=p;eol<end && *eol!='\n';eol++);
        len=(int)(eol-p);
        if(len && p[len-1]=='\r')len--;
        if(len>AW_GYM_KITS_LINE)goto refused;
        for(i=0;i<len;i++)if((unsigned char)p[i]<32 || (unsigned char)p[i]>126)goto refused;
        p[len]=0;                                      /* the line's end (the byte after the file's last line too) */
        if(line==1){if(strcmp(p,AW_GYM_KITS_MAGIC))goto refused;continue;}
        if(!len || p[0]=='#')continue;
        if(kits->n>=AW_GYM_KITS_MAX || !kit_line(p,&kits->kit[kits->n]))goto refused;
        for(j=0;j<kits->n;j++)if(!strcmp(kits->kit[j].name,kits->kit[kits->n].name))goto refused;
        kits->n++;
    }
    if(kits->n>0)return kits->n;
    line=0;                                            /* no kit in the file */
refused:
    if(bad_line)*bad_line=line;
    kits->n=0;
    return -1;
}

static int lower(int c){return c>='A' && c<='Z'?c-'A'+'a':c;}
static int same(const char *a,const char *b){
    for(;*a && *b;a++,b++)if(lower((unsigned char)*a)!=lower((unsigned char)*b))return 0;
    return !*a && !*b;
}
/* 1 when WORD is part of TEXT, any case */
static int part_of(const char *text,const char *word){
    size_t n=strlen(word),i;
    if(!text)return 0;
    for(;*text;text++){
        for(i=0;i<n && text[i] && lower((unsigned char)text[i])==lower((unsigned char)word[i]);i++);
        if(i==n)return 1;
    }
    return 0;
}

int AW_GymKitFind(const aw_gym_kits_t *kits,const char *name){
    int k;
    if(!kits || !name)return -1;
    for(k=0;k<kits->n;k++)if(same(kits->kit[k].name,name))return k;
    return -1;
}
int AW_GymKitMatch(const aw_gym_kits_t *kits,int kit,const char *word,const char *skill_name){
    const aw_gym_kit_t *k;
    if(!kits || kit<0 || kit>=kits->n)return 0;
    if(!word || !*word)return 1;
    k=&kits->kit[kit];
    return part_of(k->name,word) || part_of(k->group,word) || part_of(k->holds,word) || part_of(k->words,word) ||
           part_of(skill_name,word);
}
int AW_GymKitResolve(const aw_gym_kits_t *kits,const char *word,const char *const *skill_names,int *matches){
    int k,found=-1,n=0;
    if(matches)*matches=0;
    if(!kits || !word || !*word)return -1;
    if((found=AW_GymKitFind(kits,word))>=0){if(matches)*matches=1;return found;}
    /* a part of one kit's name first ("light": lightarmor), then of everything a kit is searched by */
    for(k=0;k<kits->n;k++)if(part_of(kits->kit[k].name,word)){found=k;n++;}
    if(n!=1)for(n=0,k=0;k<kits->n;k++)
        if(AW_GymKitMatch(kits,k,word,skill_names?skill_names[kits->kit[k].skill]:NULL)){found=k;n++;}
    if(matches)*matches=n;
    return n==1?found:n?-2:-1;
}

int AW_GymKitPlain(const aw_inventory_item_t *it){
    return it && !it->enchantment[0] && !it->script[0] && !(it->flags&AW_INV_SCRIPTED) &&
           (it->flags&(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED))==(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED) &&
           strncmp(it->id,"aw_",3)!=0;
}
/* a tool or apparatus is used, not worn, so only the record's own plainness counts (no enchantment, no script) */
static int tool_plain(const aw_inventory_item_t *it){
    return !it->enchantment[0] && !it->script[0] && !(it->flags&AW_INV_SCRIPTED) && strncmp(it->id,"aw_",3)!=0;
}
int AW_GymKitTool(const aw_gym_kit_t *kit,const aw_inventory_item_t *it){
    if(!kit || !it || kit->source!=AW_GK_TOOLS || !tool_plain(it))return -1;
    switch(kit->skill){
    case SK_SECURITY:
        return (it->flags&AW_INV_TOOL) && (it->tool_kind==AW_TOOL_PICK || it->tool_kind==AW_TOOL_PROBE)?it->tool_kind:-1;
    case SK_ARMORER:return (it->flags&AW_INV_TOOL) && it->tool_kind==AW_TOOL_REPAIR?AW_TOOL_REPAIR:-1;
    case SK_ALCHEMY:
        return (it->flags&AW_INV_ALCHEMY) && it->alchemy_kind==AW_ALCHEMY_APPARATUS && it->subtype>=0 && it->subtype<=3?
               10+it->subtype:-1;
    }
    return -1;
}
float AW_GymKitToolQuality(const aw_inventory_item_t *it){
    if(!it)return 0;
    return (it->flags&AW_INV_ALCHEMY)?it->apparatus_quality:it->tool_quality;
}
int AW_GymKitWeapon(const aw_gym_kit_t *kit,const aw_inventory_item_t *it){
    if(!kit || !it || kit->source!=AW_GK_WEAPONS)return 0;
    if(kit->skill==SK_BLOCK)return it->category==AW_INV_ARMOUR && it->subtype==8;
    return it->category==AW_INV_WEAPON && it->weapon>=1 && it->weapon_skill==kit->skill;
}
int AW_GymKitAmmo(int weapon){return weapon==10?13:weapon==11?14:0;}

int AW_GymKitSetSlot(int type){
    /* the original's armour types (components/esm3/loadarmo.hpp 80-90): helmet, cuirass, left and right pauldron,
     * greaves, boots, left and right gauntlet, shield, left and right bracer (a bracer in its gauntlet's slot) */
    static const signed char slot[11]={0,1,2,3,4,5,6,7,8,6,7};
    return type>=0 && type<11?slot[type]:-1;
}
/* 1 when the N characters at W are the word SIDE, any case */
static int word_is(const char *w,int n,const char *side){
    int i;
    if((int)strlen(side)!=n)return 0;
    for(i=0;i<n;i++)if(lower((unsigned char)w[i])!=side[i])return 0;
    return 1;
}
int AW_GymKitSetKey(const char *name,char *out,int size){
    const char *p=name,*w;int n,i;
    if(!name || !out || size<2)return 0;
    for(;;){
        while(*p==' ')p++;
        if(!*p)return 0;
        for(w=p;*p && *p!=' ';p++);
        n=(int)(p-w);
        if(word_is(w,n,"left") || word_is(w,n,"right") || word_is(w,n,"l") || word_is(w,n,"r"))continue;
        if(n>=size)return 0;
        for(i=0;i<n;i++)out[i]=(char)lower((unsigned char)w[i]);
        out[n]=0;return 1;
    }
}
int AW_GymKitSetAdd(aw_gym_sets_t *sets,const aw_inventory_item_t *it,int armour_class){
    char key[AW_GYM_SET_KEY];int slot,i;aw_gym_set_t *g;
    if(!sets || !it || it->category!=AW_INV_ARMOUR || it->shield_class!=armour_class || !(it->health>0) ||
       !AW_GymKitPlain(it) || (slot=AW_GymKitSetSlot(it->subtype))<0 || strlen(it->id)>=64 ||
       !AW_GymKitSetKey(it->name,key,sizeof(key)))return 0;
    for(i=0;i<sets->n && strcmp(sets->set[i].key,key);i++);
    if(i==sets->n){
        if(sets->n>=AW_GYM_SETS){sets->dropped++;return 0;}
        memset(&sets->set[i],0,sizeof(sets->set[i]));strcpy(sets->set[i].key,key);sets->n++;
    }
    g=&sets->set[i];
    if(!g->piece[slot].id[0])g->covered++;
    else if(it->value>g->piece[slot].value || (it->value==g->piece[slot].value && strcmp(it->id,g->piece[slot].id)>=0))
        return 1;
    strcpy(g->piece[slot].id,it->id);g->piece[slot].value=it->value;
    return 1;
}
int AW_GymKitSetBest(const aw_gym_sets_t *sets,long *total){
    int i,k,best=-1;long sum,best_sum=0;
    if(total)*total=0;
    if(!sets)return -1;
    for(i=0;i<sets->n;i++){
        const aw_gym_set_t *g=&sets->set[i];
        if(g->covered<1)continue;
        for(sum=0,k=0;k<AW_GYM_SET_SLOTS;k++)if(g->piece[k].id[0])sum+=g->piece[k].value;
        if(best<0 || g->covered>sets->set[best].covered ||
           (g->covered==sets->set[best].covered && (sum<best_sum || (sum==best_sum && strcmp(g->key,sets->set[best].key)<0)))){
            best=i;best_sum=sum;
        }
    }
    if(total && best>=0)*total=best_sum;
    return best;
}
