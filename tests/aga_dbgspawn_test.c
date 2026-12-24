/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg spawn's list rules (DBG-SPAWN-MENU-67; engine/aga/src/aw_dbgspawn.c built with AW_DBGSPAWN_RULES_ONLY): a row's
 * label keeps the whole record id (the name gives way), the id comes back from a label, the list is in name order
 * with the tab sorting first ("Rat" before "Rat Queen"), the line of properties for a creature and an NPC, the stance
 * the Hostile / Not hostile buttons show (GYM-MENU-SPAR-PICKER-75, with aw_combat_rules.c), and the second word of dbg
 * spawn ID [model]. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_dbgspawn.h"

static void labels(void){
    char out[AW_SPAWN_LABEL],small[12],id[64];int n;
    n=AW_SpawnLabel("Mudcrab","crab",out,sizeof(out));
    assert(n==12 && !strcmp(out,"Mudcrab\tcrab"));
    assert(AW_SpawnLabelId(out,id,sizeof(id)) && !strcmp(id,"crab"));
    /* no name: the id alone, and it is its own id */
    assert(AW_SpawnLabel("","cliff racer",out,sizeof(out))==11 && !strcmp(out,"cliff racer"));
    assert(AW_SpawnLabel(NULL,"rat",out,sizeof(out))==3 && !strcmp(out,"rat"));
    assert(AW_SpawnLabelId(out,id,sizeof(id)) && !strcmp(id,"rat"));
    /* a long name gives way to the id: "Mudcra" + tab + "crab" in 12 bytes */
    n=AW_SpawnLabel("Mudcrab","crab",small,sizeof(small));
    assert(n==11 && !strcmp(small,"Mudcra\tcrab"));
    assert(AW_SpawnLabelId(small,id,sizeof(id)) && !strcmp(id,"crab"));
    /* an id that does not fit, or none: no row */
    assert(AW_SpawnLabel("Name","a_very_long_record_id",small,sizeof(small))==-1);
    assert(AW_SpawnLabel("Name","",out,sizeof(out))==-1);
    assert(AW_SpawnLabel("Name",NULL,out,sizeof(out))==-1);
    /* a tab or a control in a name never splits the label twice */
    assert(AW_SpawnLabel("A\tB","ab",out,sizeof(out))==6 && !strcmp(out,"A B\tab"));
    /* the id read back needs its room */
    assert(!AW_SpawnLabelId("Mudcrab\tcrab",id,4) && !id[0]);
    assert(!AW_SpawnLabelId("Mudcrab\t",id,sizeof(id)));
    puts("labels passed");
}
static void order(void){
    assert(AW_SpawnCompare("Rat\trat","Rat Queen\trat_queen")<0);     /* the tab sorts before the space */
    assert(AW_SpawnCompare("mudcrab\tcrab","Mudcrab\tcrab")==0);       /* case ignored */
    assert(AW_SpawnCompare("Mudcrab\tcrab","Mudcrab\tcrab_02")<0);     /* the same name: by id */
    assert(AW_SpawnCompare("Ajira\tajira","Fargoth\tfargoth")<0);
    assert(AW_SpawnCompare("fargoth","Fargoth\tfargoth")<0);            /* an id alone sorts as a name, first */
    puts("order passed");
}
static void details(void){
    aw_spawn_facts_t f;char out[AW_SPAWN_DETAIL],tiny[16];
    memset(&f,0,sizeof(f));
    f.kind=1;f.level=3;f.health=13;f.magicka=0;f.fight=90;f.type=0;
    assert(AW_SpawnDetail(&f,out,sizeof(out))>0 && !strcmp(out,"Level 3, health 13, magicka 0, Fight 90\tcreature"));
    f.type=1;AW_SpawnDetail(&f,out,sizeof(out));assert(strstr(out,"\tdaedra"));
    f.type=2;AW_SpawnDetail(&f,out,sizeof(out));assert(strstr(out,"\tundead"));
    f.type=3;AW_SpawnDetail(&f,out,sizeof(out));assert(strstr(out,"\thumanoid"));
    f.type=9;AW_SpawnDetail(&f,out,sizeof(out));assert(strstr(out,"\tcreature"));
    memset(&f,0,sizeof(f));
    f.kind=0;f.level=2;f.health=36;f.magicka=50;f.fight=30;strcpy(f.race,"Wood Elf");strcpy(f.cls,"Pauper");
    AW_SpawnDetail(&f,out,sizeof(out));
    assert(!strcmp(out,"Level 2, health 36, magicka 50, Fight 30\tWood Elf Pauper"));
    f.cls[0]=0;AW_SpawnDetail(&f,out,sizeof(out));assert(!strcmp(out,"Level 2, health 36, magicka 50, Fight 30\tWood Elf"));
    /* cut to the room it has */
    assert(AW_SpawnDetail(&f,tiny,sizeof(tiny))==15 && !strcmp(tiny,"Level 2, health"));
    assert(AW_SpawnDetail(NULL,out,sizeof(out))==0 && !out[0]);
    puts("details passed");
}
/* GYM-MENU-SPAR-PICKER-75: the stance by the engine's on-sight rule (aw_combat_rules.c AW_CombatFightRating judged by
 * AW_CombatAttacksOnSight, the test AW_CombatAggro starts a fight by), the original's settings iFightDistanceBase 20,
 * fFightDistanceMultiplier 0.005, fFightDispMult 0.2, at 120 units: the distance adds (int)19.4, a creature's
 * disposition 50 nothing, an NPC's (50 - disposition) x 0.2. The Fight values are the records' as the repo holds them:
 * the slaughterfish 100, the golden saint 90 and the blighted rat 85 (tests/aga_rest_rules_test.c), the scrib 50
 * (docs/COMBAT.md), the Balmora Hlaalu guard 30 (its record page), Agrob gra-Bogharz 90 (config/arena_fighters.json). */
static void stances(void){
    aw_combat_ai_t ai;aw_spawn_facts_t f;char out[AW_SPAWN_DETAIL];
    memset(&ai,0,sizeof(ai));
    ai.iFightDistanceBase=20;ai.fFightDistanceMultiplier=.005f;ai.fFightDispMult=.2f;
    assert(AW_SpawnStance(&ai,1,100,0,0)==AW_SPAWN_STANCE_HOSTILE);          /* slaughterfish: 119 */
    assert(AW_SpawnStance(&ai,1,90,0,0)==AW_SPAWN_STANCE_HOSTILE);           /* golden saint: 109 */
    assert(AW_SpawnStance(&ai,1,85,0,0)==AW_SPAWN_STANCE_HOSTILE);           /* blighted rat: 104 */
    assert(AW_SpawnStance(&ai,1,50,0,0)==AW_SPAWN_STANCE_PEACEFUL);          /* scrib: 69 */
    /* the line: a creature at 81 is 100, at 80 is 99 */
    assert(AW_SpawnStance(&ai,1,81,0,0)==AW_SPAWN_STANCE_HOSTILE);
    assert(AW_SpawnStance(&ai,1,80,0,0)==AW_SPAWN_STANCE_PEACEFUL);
    /* a creature has no disposition: 50 whatever its record says (0 or 100 here changes nothing) */
    assert(AW_SpawnStance(&ai,1,80,0,0)==AW_SpawnStance(&ai,1,80,100,0));
    assert(AW_SpawnStance(&ai,1,81,100,0)==AW_SPAWN_STANCE_HOSTILE);
    /* an NPC by its own disposition: the Hlaalu guard (30) never, even at 0 (30 + 19 + 10 = 59) */
    assert(AW_SpawnStance(&ai,0,30,0,0)==AW_SPAWN_STANCE_PEACEFUL);
    assert(AW_SpawnStance(&ai,0,90,50,0)==AW_SPAWN_STANCE_HOSTILE);          /* Agrob gra-Bogharz: 109 */
    assert(AW_SpawnStance(&ai,0,90,100,0)==AW_SPAWN_STANCE_PEACEFUL);        /* liked: 90 + (int)(19.4 - 10) = 99 */
    assert(AW_SpawnStance(&ai,0,71,0,0)==AW_SPAWN_STANCE_HOSTILE);           /* disliked: 71 + 29 = 100 */
    /* the werewolf's Fight a person adds; a creature adds none */
    assert(AW_SpawnStance(&ai,0,70,50,0)==AW_SPAWN_STANCE_PEACEFUL);         /* 89 */
    assert(AW_SpawnStance(&ai,0,70,50,11)==AW_SPAWN_STANCE_HOSTILE);         /* 100 */
    assert(AW_SpawnStance(&ai,1,70,50,30)==AW_SPAWN_STANCE_PEACEFUL);
    /* no aggro settings: not known */
    assert(AW_SpawnStance(NULL,1,100,0,0)==AW_SPAWN_STANCE_UNKNOWN);
    assert(!strcmp(AW_SpawnStanceWord(AW_SPAWN_STANCE_HOSTILE),"hostile"));
    assert(!strcmp(AW_SpawnStanceWord(AW_SPAWN_STANCE_PEACEFUL),"not hostile"));
    assert(!strcmp(AW_SpawnStanceWord(AW_SPAWN_STANCE_UNKNOWN),""));
    /* the line of properties names it after the Fight */
    memset(&f,0,sizeof(f));
    f.kind=1;f.level=3;f.health=13;f.fight=90;f.stance=AW_SPAWN_STANCE_HOSTILE;
    AW_SpawnDetail(&f,out,sizeof(out));
    assert(!strcmp(out,"Level 3, health 13, magicka 0, Fight 90 (hostile)\tcreature"));
    f.kind=0;f.fight=30;f.stance=AW_SPAWN_STANCE_PEACEFUL;strcpy(f.race,"Dark Elf");strcpy(f.cls,"Guard");
    AW_SpawnDetail(&f,out,sizeof(out));
    assert(!strcmp(out,"Level 3, health 13, magicka 0, Fight 30 (not hostile)\tDark Elf Guard"));
    puts("stances passed");
}
static void how(void){
    assert(AW_SpawnHow(NULL)==1 && AW_SpawnHow("")==1 && AW_SpawnHow("full")==1 && AW_SpawnHow("attributes")==1);
    assert(AW_SpawnHow("model")==0 && AW_SpawnHow("placeholder")==0);
    assert(AW_SpawnHow("maybe")==-1);
    puts("how passed");
}
/* DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74: on the v0.0.74-dev9 image dbg gym spawn estirdalin was refused as having no
 * model in the build, while the room map of the Balmora Mages Guild (bmmages) carries her with her parts: the actor
 * table holds no person who lives only in rooms. The refusal says where the id table puts the record. */
static void miss(void){
    char out[400];
    AW_SpawnMissWords("estirdalin",1,1,1,1,"bmmages",out,sizeof(out));
    assert(!strcmp(out,"dbg spawn: estirdalin is not in the spawnable table: a person that lives only in rooms (map "
                       "bmmages, 1 placement), its model and parts in the room's own map, which dbg spawn does not read "
                       "yet; dbg tp id estirdalin goes to it.\n"));
    assert(!strstr(out,"no model"));
    AW_SpawnMissWords("imperial guard",1,1,3,1,"bmcaius",out,sizeof(out));
    assert(!strcmp(out,"dbg spawn: imperial guard is not in the spawnable table: a person with 3 placements (1 in rooms, "
                       "the first bmcaius); dbg tp id imperial guard goes to it.\n"));
    AW_SpawnMissWords("ghost_x",1,2,2,2,"ri39b6e74785",out,sizeof(out));
    assert(strstr(out,"a creature that lives only in rooms (map ri39b6e74785 and others, 2 placements)"));
    AW_SpawnMissWords("barrel_01",1,3,1,0,"",out,sizeof(out));
    assert(!strcmp(out,"dbg spawn: barrel_01 is a container by the id table, not a person or creature.\n"));
    AW_SpawnMissWords("nobody_here",0,0,0,0,"",out,sizeof(out));
    assert(!strcmp(out,"dbg spawn: nobody_here is no person or creature of the selected games: neither the spawnable "
                       "table nor the id table holds it.\n"));
    AW_SpawnMissWords("estirdalin",-1,0,0,0,"",out,sizeof(out));
    assert(strstr(out,"the id table could not be read"));
    assert(AW_SpawnMissWords("estirdalin",1,1,1,1,"bmmages",out,20)==19 && strlen(out)==19);   /* cut to its room */
    puts("miss passed");
}
int main(void){
    labels();order();details();stances();how();miss();
    puts("dbg spawn rules passed");
    return 0;
}
