/* SPDX-License-Identifier: GPL-2.0-or-later
 * The gym kits' rules (engine/aga/src/aw_gym_kits.c, DBG-GYM-KITS-73), run on the host by tests/test_stats_gym.py.
 *
 * With KITS (the kits file, config/gym-kits.txt): the file read as the engine reads it, and the rules on it and on
 * made-up catalogue rows, each case written out (the kits found and searched, the plain rule, the tools kits' keys, the
 * weapon kits' rows and ammunition, the set slots and words, the set chosen: most slots, then the lowest value, then the
 * word; the cheapest piece a slot; the class; a table past its room; the kits file's reading on made-up texts). With no
 * argument: the same without the file's kits.
 * With parse FILE ROWS LINE: FILE read as the engine reads a kits file must give ROWS kits (-1: refused) and, refused,
 * the line LINE (0: the file as a whole). With same KITS EXPECT: the kits KITS gives, one a line
 * "name|training type|skill|source|class or strip|holds|words" (source and the next as their numbers), must be EXPECT's
 * lines (tools/gym_kits.py's reading of the same file, written by the test); with same KITS EXPECT differ, EXPECT is
 * deliberately wrong and the run fails unless a kit differs from it.
 * With ROWS EXPECT: ROWS holds armour rows "id|name|type|class|value|health|plain" (the masters' records, written by
 * the test), EXPECT the set each class must give "class C key id0 .. id8" ("-" for a slot without a piece); the run
 * fails on any difference. With ROWS EXPECT differ: EXPECT is a deliberately wrong reference's, and the run fails unless
 * at least one class differs from it. Exit 0 when every case passes. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_gym_kits.h"

static int failed;
#define CHECK(cond,what) do{if(!(cond)){printf("FAIL %s (line %d)\n",what,__LINE__);failed++;}}while(0)

static aw_inventory_item_t row(const char *id,const char *name,int category,int subtype,int armour_class,int value){
    aw_inventory_item_t it;
    memset(&it,0,sizeof(it));
    snprintf(it.id,sizeof(it.id),"%s",id);snprintf(it.name,sizeof(it.name),"%s",name);
    it.category=category;it.subtype=subtype;it.shield_class=armour_class;it.value=value;it.health=100;
    it.flags=AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED;
    return it;
}
static void add(aw_gym_sets_t *s,const char *id,const char *name,int type,int armour_class,int value){
    aw_inventory_item_t it=row(id,name,AW_INV_ARMOUR,type,armour_class,value);
    AW_GymKitSetAdd(s,&it,armour_class);
}
/* a set of every slot: helmet, cuirass, pauldrons, greaves, boots, gauntlets, shield, each at VALUE */
static void full_set(aw_gym_sets_t *s,const char *word,int armour_class,int value){
    static const char *const part[9]={"Helm","Cuirass","Left Pauldron","Right Pauldron","Greaves","Boots",
                                      "Left Gauntlet","Right Gauntlet","Shield"};
    char id[64],name[96];int k;
    for(k=0;k<9;k++){
        snprintf(id,sizeof(id),"%s_%d",word,k);snprintf(name,sizeof(name),"%s %s",word,part[k]);
        add(s,id,name,k,armour_class,value);
    }
}

/* the kit named NAME of T (a check fails when it has none) */
static const aw_gym_kit_t *kit_of(const aw_gym_kits_t *t,const char *name){
    static aw_gym_kit_t none;
    int k=AW_GymKitFind(t,name);
    if(k<0){printf("FAIL the kits file has no kit %s\n",name);failed++;return &none;}
    return &t->kit[k];
}

static void kits_found_and_searched(const aw_gym_kits_t *t){
    static const char *names[27];
    int k,n;
    for(k=0;k<27;k++)names[k]="";
    names[21]="Light Armor";names[5]="Long Blade";names[23]="Marksman";names[0]="Block";names[18]="Security";
    CHECK(t->n==15,"the fifteen kits of the file");
    CHECK(AW_GymKitFind(t,"LightArmor")==0,"a kit by its name, any case");
    CHECK(AW_GymKitFind(t,"light")<0,"a part of a name is no name");
    CHECK(AW_GymKitFind(NULL,"lightarmor")<0 && AW_GymKitFind(t,NULL)<0,"no table, no name: no kit");
    for(k=0;k<t->n;k++)CHECK(AW_GymKitFind(t,t->kit[k].name)==k,"every kit by its own name");
    CHECK(AW_GymKitMatch(t,0,NULL,NULL) && AW_GymKitMatch(t,5,"",NULL),"no word matches every kit");
    CHECK(!AW_GymKitMatch(t,t->n,NULL,NULL) && !AW_GymKitMatch(t,-1,NULL,NULL),"no kit past the table's");
    CHECK(AW_GymKitMatch(t,AW_GymKitFind(t,"longblade"),"SWORD",NULL),"a search word, any case");
    CHECK(AW_GymKitMatch(t,AW_GymKitFind(t,"lightarmor"),"Light Armor","Light Armor"),"the skill's name");
    CHECK(!AW_GymKitMatch(t,AW_GymKitFind(t,"lightarmor"),"zzz","Light Armor"),"a word that is nowhere");
    CHECK(AW_GymKitMatch(t,AW_GymKitFind(t,"armorer"),"craft",NULL),"the training type");
    CHECK(AW_GymKitResolve(t,"light",names,&n)==AW_GymKitFind(t,"lightarmor") && n==1,"one kit's name holds the word");
    CHECK(AW_GymKitResolve(t,"sword",names,&n)==AW_GymKitFind(t,"longblade") && n==1,"else the one kit the word matches");
    CHECK(AW_GymKitResolve(t,"bow",names,&n)==AW_GymKitFind(t,"marksman"),"bow: marksman");
    CHECK(AW_GymKitResolve(t,"armor",names,&n)==-2 && n>1,"more than one kit: none chosen");
    CHECK(AW_GymKitResolve(t,"zzz",names,&n)==-1 && n==0,"no kit");
    CHECK(AW_GymKitResolve(t,"",names,&n)==-1,"no word");
    CHECK(AW_GymKitResolve(t,"Block",names,&n)==AW_GymKitFind(t,"block"),"the exact name first");
    for(k=0;k<t->n;k++)CHECK(t->kit[k].skill>=0 && t->kit[k].skill<27,"every kit serves a skill");
    /* the file's kits as the rules read them: a class kit's class, a strip kit's slots, each source */
    CHECK(kit_of(t,"lightarmor")->source==AW_GK_SET && kit_of(t,"lightarmor")->arg==0 &&
          kit_of(t,"mediumarmor")->arg==1 && kit_of(t,"heavyarmor")->arg==2,"the class kits' classes");
    CHECK(kit_of(t,"unarmored")->source==AW_GK_STRIP && kit_of(t,"unarmored")->arg==AW_GK_STRIP_ARMOUR &&
          kit_of(t,"handtohand")->arg==AW_GK_STRIP_HAND,"the strip kits");
    CHECK(kit_of(t,"security")->source==AW_GK_TOOLS && kit_of(t,"security")->skill==18 &&
          kit_of(t,"block")->source==AW_GK_WEAPONS && kit_of(t,"block")->skill==0,"the tools and weapon kits");
}

static void plain_rule(void){
    aw_inventory_item_t it=row("plain_one","Plain One",AW_INV_ARMOUR,1,0,5);
    CHECK(AW_GymKitPlain(&it),"a plain row");
    it.enchantment[0]='e';CHECK(!AW_GymKitPlain(&it),"an enchanted row is not plain");it.enchantment[0]=0;
    it.script[0]='s';CHECK(!AW_GymKitPlain(&it),"a row with a script is not plain");it.script[0]=0;
    it.flags|=AW_INV_SCRIPTED;CHECK(!AW_GymKitPlain(&it),"a scripted row is not plain");it.flags&=~AW_INV_SCRIPTED;
    it.flags&=~AW_INV_EQUIP_SUPPORTED;CHECK(!AW_GymKitPlain(&it),"a row this engine does not wear");it.flags|=AW_INV_EQUIP_SUPPORTED;
    snprintf(it.id,sizeof(it.id),"aw_debug_torch");CHECK(!AW_GymKitPlain(&it),"an aw_ row is not the game's");
}

static void tools_kits(const aw_gym_kits_t *t){
    const aw_gym_kit_t *security=kit_of(t,"security"),*armorer=kit_of(t,"armorer"),*alchemy=kit_of(t,"alchemy");
    aw_gym_kit_t made;
    aw_inventory_item_t pick=row("pick_apprentice_01","Apprentice's Lockpick",AW_INV_MISC,0,0,10);
    aw_inventory_item_t probe=pick,hammer=pick,retort=pick,potion=pick;
    pick.flags=AW_INV_TOOL;pick.tool_kind=AW_TOOL_PICK;pick.tool_quality=1.0f;
    probe.flags=AW_INV_TOOL;probe.tool_kind=AW_TOOL_PROBE;
    hammer.flags=AW_INV_TOOL;hammer.tool_kind=AW_TOOL_REPAIR;hammer.tool_quality=1.3f;
    retort.flags=AW_INV_ALCHEMY;retort.alchemy_kind=AW_ALCHEMY_APPARATUS;retort.subtype=3;retort.apparatus_quality=1.2f;
    potion.flags=AW_INV_ALCHEMY;potion.alchemy_kind=AW_ALCHEMY_POTION;
    CHECK(AW_GymKitTool(security,&pick)==AW_TOOL_PICK && AW_GymKitTool(security,&probe)==AW_TOOL_PROBE,"security: picks and probes");
    CHECK(AW_GymKitTool(security,&hammer)<0 && AW_GymKitTool(security,&retort)<0,"security: nothing else");
    CHECK(AW_GymKitTool(armorer,&hammer)==AW_TOOL_REPAIR && AW_GymKitTool(armorer,&pick)<0,"armorer: repair tools only");
    CHECK(AW_GymKitTool(alchemy,&retort)==13 && AW_GymKitTool(alchemy,&potion)<0 && AW_GymKitTool(alchemy,&hammer)<0,
          "alchemy: the apparatus by its type");
    CHECK(AW_GymKitToolQuality(&hammer)>1.29f && AW_GymKitToolQuality(&retort)>1.19f && AW_GymKitToolQuality(&retort)<1.21f,
          "a tool's quality, an apparatus' quality");
    CHECK(AW_GymKitTool(kit_of(t,"lightarmor"),&pick)<0,"a kit of another source takes no tool");
    CHECK(AW_GymKitTool(NULL,&pick)<0,"no kit takes no tool");
    /* the security workouts' row, made without the file (aw_gym.c security_tools): the security kit's rule */
    memset(&made,0,sizeof(made));made.skill=18;made.source=AW_GK_TOOLS;
    CHECK(AW_GymKitTool(&made,&pick)==AW_TOOL_PICK && AW_GymKitTool(&made,&probe)==AW_TOOL_PROBE &&
          AW_GymKitTool(&made,&hammer)<0,"the workouts' security row takes what the security kit takes");
    hammer.script[0]='s';CHECK(AW_GymKitTool(armorer,&hammer)<0,"a tool with a script is not given");
}

static void weapon_kits(const aw_gym_kits_t *t){
    aw_inventory_item_t sword=row("iron longsword","Iron Longsword",AW_INV_WEAPON,1,0,10),arrows=sword,shield=sword;
    sword.weapon=2;sword.weapon_skill=5;
    arrows.weapon=13;arrows.weapon_skill=23;
    shield=row("iron_shield","Iron Shield",AW_INV_ARMOUR,8,2,34);
    CHECK(AW_GymKitWeapon(kit_of(t,"longblade"),&sword) && !AW_GymKitWeapon(kit_of(t,"axe"),&sword),
          "a weapon by its skill");
    CHECK(AW_GymKitWeapon(kit_of(t,"marksman"),&arrows),"marksman takes the ammunition");
    CHECK(AW_GymKitWeapon(kit_of(t,"block"),&shield) && !AW_GymKitWeapon(kit_of(t,"block"),&sword),
          "block takes the shields only");
    CHECK(!AW_GymKitWeapon(kit_of(t,"longblade"),&shield),"a shield is no weapon");
    CHECK(!AW_GymKitWeapon(kit_of(t,"handtohand"),&sword),"a strip kit takes no row");
    CHECK(!AW_GymKitWeapon(NULL,&sword),"no kit takes no row");
    CHECK(AW_GymKitAmmo(10)==13 && AW_GymKitAmmo(11)==14 && AW_GymKitAmmo(2)==0 && AW_GymKitAmmo(12)==0,
          "a bow shoots arrows, a crossbow bolts, nothing else needs any");
}

static void set_rules(void){
    static aw_gym_sets_t s;char key[AW_GYM_SET_KEY];long total;int k,b;
    static const int slot[11]={0,1,2,3,4,5,6,7,8,6,7};
    for(k=0;k<11;k++)CHECK(AW_GymKitSetSlot(k)==slot[k],"the armour types' set slots (a bracer in its gauntlet's)");
    CHECK(AW_GymKitSetSlot(-1)<0 && AW_GymKitSetSlot(11)<0,"no slot outside the types");
    CHECK(AW_GymKitSetKey("Netch Leather Left Pauldron",key,sizeof(key)) && !strcmp(key,"netch"),"the name's first word");
    CHECK(AW_GymKitSetKey("Left Glass Bracer",key,sizeof(key)) && !strcmp(key,"glass"),"Left is no set's word");
    CHECK(AW_GymKitSetKey("RIGHT  Leather Bracer",key,sizeof(key)) && !strcmp(key,"leather"),"any case, any spaces");
    CHECK(AW_GymKitSetKey("Bonemold L Pauldron",key,sizeof(key)) && !strcmp(key,"bonemold"),"a word after it is kept");
    CHECK(AW_GymKitSetKey("L Bonemold Pauldron",key,sizeof(key)) && !strcmp(key,"bonemold"),"L alone is no word");
    CHECK(!AW_GymKitSetKey("Left Right",key,sizeof(key)) && !AW_GymKitSetKey("",key,sizeof(key)),"no word");
    CHECK(!AW_GymKitSetKey("Averyveryveryverylongmaterialname Helm",key,sizeof(key)),"a word too long for the table");

    /* most slots first, whatever they cost */
    memset(&s,0,sizeof(s));full_set(&s,"Dear",0,1000);full_set(&s,"Cheap",0,1);
    add(&s,"cheap_x","Cheap Helm",0,0,0);   /* a cheaper helmet of the cheap set */
    s.set[1].piece[8].id[0]=0;s.set[1].covered--;   /* the cheap set has no shield */
    b=AW_GymKitSetBest(&s,&total);
    CHECK(b>=0 && !strcmp(s.set[b].key,"dear") && total==9000,"most slots before the lowest value");
    /* the same slots: the lowest value */
    memset(&s,0,sizeof(s));full_set(&s,"Dear",0,1000);full_set(&s,"Cheap",0,7);
    b=AW_GymKitSetBest(&s,&total);
    CHECK(b>=0 && !strcmp(s.set[b].key,"cheap") && total==63,"the lowest value of the same slots");
    /* the same slots and value: the word */
    memset(&s,0,sizeof(s));full_set(&s,"Zinc",0,5);full_set(&s,"Iron",0,5);
    b=AW_GymKitSetBest(&s,NULL);
    CHECK(b>=0 && !strcmp(s.set[b].key,"iron"),"the word breaks a tie");
    /* the cheapest piece a slot, the id breaking a tie; bracers and gauntlets share their slot */
    memset(&s,0,sizeof(s));
    add(&s,"iron_helm_b","Iron Helmet",0,2,30);add(&s,"iron_helm_a","Iron Helmet",0,2,30);add(&s,"iron_helm_c","Iron Helmet",0,2,40);
    add(&s,"iron_gauntlet_left","Iron Left Gauntlet",6,2,14);add(&s,"iron_bracer_left","Iron Left Bracer",9,2,10);
    CHECK(s.n==1 && s.set[0].covered==2,"one set, two slots");
    CHECK(!strcmp(s.set[0].piece[0].id,"iron_helm_a") && s.set[0].piece[0].value==30,"the cheapest helmet, the lower id");
    CHECK(!strcmp(s.set[0].piece[6].id,"iron_bracer_left"),"the cheaper of a bracer and a gauntlet");
    /* only plain armour of the class */
    memset(&s,0,sizeof(s));
    {
        aw_inventory_item_t it=row("steel_helm","Steel Helm",AW_INV_ARMOUR,0,2,60);
        CHECK(!AW_GymKitSetAdd(&s,&it,0),"another class is not taken");
        CHECK(AW_GymKitSetAdd(&s,&it,2),"its own class is");
        it.health=0;snprintf(it.id,sizeof(it.id),"steel_helm_broken");
        CHECK(!AW_GymKitSetAdd(&s,&it,2),"a piece without a condition is not taken");
        it=row("steel_magic","Steel Helm",AW_INV_ARMOUR,0,2,1);it.enchantment[0]='e';
        CHECK(!AW_GymKitSetAdd(&s,&it,2) && !strcmp(s.set[0].piece[0].id,"steel_helm"),"an enchanted piece is not taken");
        it=row("steel_sword","Steel Sword",AW_INV_WEAPON,1,2,1);
        CHECK(!AW_GymKitSetAdd(&s,&it,2),"a weapon is no armour");
        it=row("steel_odd","Steel Odd",AW_INV_ARMOUR,11,2,1);
        CHECK(!AW_GymKitSetAdd(&s,&it,2),"no slot, not taken");
    }
    /* a table past its room counts what it drops */
    memset(&s,0,sizeof(s));
    for(k=0;k<AW_GYM_SETS+3;k++){char id[32],name[32];snprintf(id,sizeof(id),"x%d",k);snprintf(name,sizeof(name),"M%d Helm",k);
        add(&s,id,name,0,1,k);}
    CHECK(s.n==AW_GYM_SETS && s.dropped==3,"the sets past the table are counted");
    memset(&s,0,sizeof(s));
    CHECK(AW_GymKitSetBest(&s,&total)==-1 && total==0,"no set");
}

/* ---- the kits file ---- */
/* TEXT read as a kits file (a copy with the byte after it, as the engine reads it): the kits, or -1 and the line */
static int parse_text(const char *text,long size,aw_gym_kits_t *t,int *line){
    static char buf[AW_GYM_KITS_BYTES*2+2];
    if(size<0 || size>(long)sizeof(buf)-1)return -2;
    memcpy(buf,text,(size_t)size);buf[size]='x';      /* the byte after the file: the reading may end a line there */
    return AW_GymKitsParse(buf,size,t,line);
}
static void parse_case(const char *text,int rows,int line,const char *what){
    static aw_gym_kits_t t;int got,bad=-9;
    got=parse_text(text,(long)strlen(text),&t,&bad);
    if(got!=rows || (rows<0 && bad!=line) || (rows<0 && t.n!=0)){
        printf("FAIL %s: %d kits, line %d (want %d, line %d)\n",what,got,bad,rows,line);failed++;
    }
}
/* "AWGK1\n" and a kit line of LENGTH characters (its holds filled up), then "\r\n" */
static void long_line(char *out,int length){
    int holds=length-(int)strlen("abc|g|18|tools|-|")-(int)strlen("|w"),i;char *p=out;
    strcpy(p,"AWGK1\nabc|g|18|tools|-|");p+=strlen(p);
    for(i=0;i<holds;i++)*p++='h';
    strcpy(p,"|w\r\n");
}
static void kits_file_rules(void){
    static aw_gym_kits_t t;static char big[AW_GYM_KITS_BYTES+64];char line[400];int bad=-9,k;
    const char *good="AWGK1\r\n# a comment | with bars\n\nabc|craft|18|tools|-|what it holds|more words\r\n"
                     "xyz9|armour|21|set|heavy|a set|\nhands|weapons|26|strip|hand|nothing|fists";
    CHECK(parse_text(good,(long)strlen(good),&t,&bad)==3 && bad==0,"three kits, comments, an empty line and \\r\\n skipped");
    CHECK(t.n==3 && !strcmp(t.kit[0].name,"abc") && !strcmp(t.kit[0].group,"craft") && t.kit[0].skill==18 &&
          t.kit[0].source==AW_GK_TOOLS && t.kit[0].arg==0 && !strcmp(t.kit[0].holds,"what it holds") &&
          !strcmp(t.kit[0].words,"more words"),"a tools kit's fields, its line end taken off");
    CHECK(t.kit[1].source==AW_GK_SET && t.kit[1].arg==2 && !strcmp(t.kit[1].words,""),"a heavy set, no search words");
    CHECK(t.kit[2].source==AW_GK_STRIP && t.kit[2].arg==AW_GK_STRIP_HAND && !strcmp(t.kit[2].words,"fists"),
          "the last line without its line end");
    parse_case("AWGK1\nabc|g|0|weapons|-|h|w\n",1,0,"a weapons kit");
    parse_case("AWGK1\nabc|g|07|strip|armour|h|w\n",1,0,"two digits of a skill, a leading 0");
    parse_case("AWGK2\nabc|g|18|tools|-|h|w\n",-1,1,"another format");
    parse_case(" AWGK1\nabc|g|18|tools|-|h|w\n",-1,1,"the format word with a space");
    parse_case("abc|g|18|tools|-|h|w\n",-1,1,"no format line");
    parse_case("AWGK1\n",-1,0,"no kit");
    parse_case("AWGK1\n# only a comment\n\n",-1,0,"no kit, a comment only");
    parse_case("",-1,0,"an empty file");
    parse_case("AWGK1\nabc|g|18|tools|-|h\n",-1,2,"six fields");
    parse_case("AWGK1\nabc|g|18|tools|-|h|w|x\n",-1,2,"eight fields");
    parse_case("AWGK1\nAbc|g|18|tools|-|h|w\n",-1,2,"a capital in a name");
    parse_case("AWGK1\nab_c|g|18|tools|-|h|w\n",-1,2,"a name of other characters");
    parse_case("AWGK1\n|g|18|tools|-|h|w\n",-1,2,"no name");
    parse_case("AWGK1\nabcdefghijklmnop|g|18|tools|-|h|w\n",-1,2,"a name of 16");
    parse_case("AWGK1\nabcdefghijklmno|g|18|tools|-|h|w\n",1,0,"a name of 15");
    parse_case("AWGK1\nabc||18|tools|-|h|w\n",-1,2,"no training type");
    parse_case("AWGK1\nabc|abcdefghijklmnopqrstuvwxyz012345|18|tools|-|h|w\n",-1,2,"a training type of 32");
    parse_case("AWGK1\nabc|abcdefghijklmnopqrstuvwxyz01234|18|tools|-|h|w\n",1,0,"a training type of 31");
    parse_case("AWGK1\nabc|g|27|tools|-|h|w\n",-1,2,"skill 27");
    parse_case("AWGK1\nabc|g|26|tools|-|h|w\n",1,0,"skill 26");
    parse_case("AWGK1\nabc|g||tools|-|h|w\n",-1,2,"no skill");
    parse_case("AWGK1\nabc|g|1a|tools|-|h|w\n",-1,2,"a skill not a number");
    parse_case("AWGK1\nabc|g|-1|tools|-|h|w\n",-1,2,"a skill below 0");
    parse_case("AWGK1\nabc|g|100|tools|-|h|w\n",-1,2,"a skill of three digits");
    parse_case("AWGK1\nabc|g|18|tool|-|h|w\n",-1,2,"another source");
    parse_case("AWGK1\nabc|g|18|Tools|-|h|w\n",-1,2,"a source in capitals");
    parse_case("AWGK1\nabc|g|21|set|-|h|w\n",-1,2,"a set without its class");
    parse_case("AWGK1\nabc|g|21|set|hand|h|w\n",-1,2,"a set with a strip's word");
    parse_case("AWGK1\nabc|g|17|strip|light|h|w\n",-1,2,"a strip with a class");
    parse_case("AWGK1\nabc|g|18|tools|light|h|w\n",-1,2,"a tools kit with a class");
    parse_case("AWGK1\nabc|g|5|weapons||h|w\n",-1,2,"a weapons kit without its -");
    parse_case("AWGK1\nabc|g|18|tools|-||w\n",-1,2,"nothing it holds");
    parse_case("AWGK1\nabc|g|18|tools|-|h|w\n\nabc|g|1|tools|-|h|w\n",-1,4,"the same name twice");
    parse_case("AWGK1\nabc|g|18|tools|-|h|w\n# a\ttab\n",-1,3,"a tab in a comment");
    parse_case("AWGK1\nabc|g|18|tools|-|h\r|w\n",-1,2,"a \\r inside a line");
    parse_case("AWGK1\nabc|g|18|tools|-|h|w\177\n",-1,2,"a byte past 126");
    parse_case("AWGK1\nabc|g|18|tools|-|h|w\303\251\n",-1,2,"a byte past 127");
    /* the line's length: AW_GYM_KITS_LINE characters kept, one more refused (its \r not counted) */
    long_line(line,AW_GYM_KITS_LINE);
    parse_case(line,1,0,"a line of the most characters");
    long_line(line,AW_GYM_KITS_LINE+1);
    parse_case(line,-1,2,"a line one character longer");
    /* the most kits: AW_GYM_KITS_MAX kept, one more refused at its line */
    strcpy(big,"AWGK1\n");
    for(k=0;k<AW_GYM_KITS_MAX+1;k++){
        snprintf(line,sizeof(line),"k%d|g|1|tools|-|h|w\n",k);strcat(big,line);
        if(k==AW_GYM_KITS_MAX-1)parse_case(big,AW_GYM_KITS_MAX,0,"the most kits");
    }
    parse_case(big,-1,AW_GYM_KITS_MAX+2,"a kit past the most");
    /* the file's size: AW_GYM_KITS_BYTES kept, one more byte refused */
    memset(big,'#',sizeof(big));memcpy(big,"AWGK1\nabc|g|1|tools|-|h|w\n",26);
    for(k=26;k<AW_GYM_KITS_BYTES;k+=200)big[k]='\n';
    CHECK(parse_text(big,AW_GYM_KITS_BYTES,&t,&bad)==1,"a file of the most bytes");
    CHECK(parse_text(big,AW_GYM_KITS_BYTES+1,&t,&bad)==-1 && bad==0 && t.n==0,"a file one byte over");
    CHECK(AW_GymKitsParse(NULL,10,&t,&bad)==-1 && AW_GymKitsParse(big,10,NULL,&bad)==-1,"no text, no table");
}
/* FILE read whole, ended with a 0 (the byte after the file) */
static char *read_file(const char *path,long *size){
    FILE *f=fopen(path,"rb");char *text;long n;
    if(!f)return NULL;
    fseek(f,0,SEEK_END);n=ftell(f);fseek(f,0,SEEK_SET);
    if(n<0 || !(text=(char *)malloc((size_t)n+1)) || fread(text,1,(size_t)n,f)!=(size_t)n){fclose(f);return NULL;}
    fclose(f);text[n]=0;*size=n;
    return text;
}
static int parse_file(const char *path,int rows,int line){
    static aw_gym_kits_t t;long size=0;int got,bad=-9;char *text=read_file(path,&size);
    if(!text){printf("FAIL %s unreadable\n",path);return 1;}
    got=AW_GymKitsParse(text,size,&t,&bad);free(text);
    printf("%s: %d kits, line %d (want %d, line %d)\n",path,got,bad,rows,line);
    return got==rows && (rows>=0 || bad==line)?0:1;
}
/* KITS read as the engine reads it against EXPECT's lines; WRONG: EXPECT is deliberately wrong, and the run fails
 * unless a kit differs from it */
static int same_rows(const char *kits_path,const char *expect_path,int wrong){
    static aw_gym_kits_t t;long size=0;int k,bad=0,differ=0;char *text=read_file(kits_path,&size),got[600],want[600];
    FILE *f;
    if(!text || AW_GymKitsParse(text,size,&t,&bad)<1){printf("FAIL %s refused at line %d\n",kits_path,bad);return 1;}
    if(!(f=fopen(expect_path,"r"))){printf("FAIL %s unreadable\n",expect_path);return 1;}
    for(k=0;k<t.n;k++){
        const aw_gym_kit_t *g=&t.kit[k];
        snprintf(got,sizeof(got),"%s|%s|%d|%d|%d|%s|%s",g->name,g->group,g->skill,g->source,g->arg,g->holds,g->words);
        if(!fgets(want,sizeof(want),f)){printf("%s no expected line for kit %d\n",wrong?"":"FAIL",k);differ++;break;}
        want[strcspn(want,"\r\n")]=0;
        if(strcmp(want,got)){printf("%s kit %d\n  want %s\n  got  %s\n",wrong?"differs:":"FAIL",k,want,got);differ++;}
    }
    if(k==t.n && fgets(want,sizeof(want),f)){printf("the reference has more kits than %d\n",t.n);differ++;}
    fclose(f);free(text);
    printf("%d kits, %d differ\n",t.n,differ);
    return wrong?!differ:differ!=0;
}

/* ROWS: id|name|type|class|value|health|plain; EXPECT: class C key id0 .. id8 */
static int split(char *line,char **field,int max){
    int n=0;char *p=line;
    field[n++]=p;
    for(;*p && *p!='\n' && *p!='\r';p++)if(*p=='|'){*p=0;if(n>=max)return -1;field[n++]=p+1;}
    *p=0;return n;
}
static int masters(const char *rows_path,const char *expect_path,int differ){
    static aw_gym_sets_t s[3];FILE *f;char line[512],*field[8],want[512],got[1024];int c,k,b,n=0,differs=0;
    memset(s,0,sizeof(s));
    if(!(f=fopen(rows_path,"r"))){printf("FAIL %s unreadable\n",rows_path);return 1;}
    while(fgets(line,sizeof(line),f)){
        aw_inventory_item_t it;
        if(split(line,field,8)!=7)continue;
        it=row(field[0],field[1],AW_INV_ARMOUR,atoi(field[2]),atoi(field[3]),atoi(field[4]));
        it.health=(float)atoi(field[5]);
        if(field[6][0]!='1')it.script[0]='s';
        for(c=0;c<3;c++)AW_GymKitSetAdd(&s[c],&it,c);
        n++;
    }
    fclose(f);
    if(!(f=fopen(expect_path,"r"))){printf("FAIL %s unreadable\n",expect_path);return 1;}
    for(c=0;c<3;c++){
        b=AW_GymKitSetBest(&s[c],NULL);
        snprintf(got,sizeof(got),"class %d %s",c,b>=0?s[c].set[b].key:"-");
        for(k=0;k<AW_GYM_SET_SLOTS;k++){
            strcat(got," ");strcat(got,b>=0 && s[c].set[b].piece[k].id[0]?s[c].set[b].piece[k].id:"-");
        }
        if(!fgets(want,sizeof(want),f)){printf("FAIL no expected line for class %d\n",c);failed++;continue;}
        want[strcspn(want,"\r\n")]=0;
        if(strcmp(want,got)){
            differs++;
            if(!differ){printf("FAIL class %d\n  want %s\n  got  %s\n",c,want,got);failed++;}
        }
        else printf("class %d: %s (%d sets, %d dropped)\n",c,got,s[c].n,s[c].dropped);
    }
    fclose(f);
    printf("%d rows; %d classes differ from the expected sets\n",n,differs);
    if(differ)return differs?0:1;      /* a wrong expectation must be told apart */
    return failed?1:0;
}

int main(int argc,char **argv){
    if(argc==5 && !strcmp(argv[1],"parse"))return parse_file(argv[2],atoi(argv[3]),atoi(argv[4]));
    if((argc==4 || (argc==5 && !strcmp(argv[4],"differ"))) && !strcmp(argv[1],"same"))
        return same_rows(argv[2],argv[3],argc==5);
    if(argc==3 || (argc==4 && !strcmp(argv[3],"differ")))return masters(argv[1],argv[2],argc==4);
    if(argc==2){
        static aw_gym_kits_t t;long size=0;int bad=0;char *text=read_file(argv[1],&size);
        if(!text || AW_GymKitsParse(text,size,&t,&bad)<1){printf("FAIL the kits file %s refused at line %d\n",argv[1],bad);return 1;}
        kits_found_and_searched(&t);
        tools_kits(&t);
        weapon_kits(&t);
        free(text);
    }
    kits_file_rules();
    plain_rule();
    set_rules();
    printf("gym kits: %d failed\n",failed);
    return failed?1:0;
}
