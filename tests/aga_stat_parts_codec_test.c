/* SPDX-License-Identifier: GPL-2.0-or-later */
/* PLAYER-FORTIFY-END-AS-DAMAGE-61: the player's skills' parts through a save and its load (AWS4 feature 32768,
 * aw_save_codec.c parts_fields), on the character state fixture's stand-ins and catalogue (its own main renamed). One
 * line per case into the file the first argument names, read by tests/test_magic_stat_end_native.py. Built against an
 * engine before the change, it prints what that engine keeps (no skill damage of its own: -1). */
#define main character_state_main
#include "aga_character_state_test.c"
#undef main
#include "aw_effects.h"
#ifdef AW_EFFECTS_DAMAGE_STATS
#define SKILL_DAMAGE(c,i) ((c)->skill_damage[i])
#define PARTS_SAVED(c) ((c)->skill_parts_saved)
#else
#define SKILL_DAMAGE(c,i) (-1)
#define PARTS_SAVED(c) (-1)
#endif
#define ACROBATICS 20
#define ALCHEMY 16
static aw_save_t source,decoded;static byte raw[AW_SAVE_BYTES];
/* SOURCE saved and loaded again: one line, LABEL first; the save's size */
static int round_trip(FILE *out,const char *label){
    int n=AW_SaveEncode(raw,sizeof(raw),&source),ok;
    memset(&decoded,0,sizeof(decoded));
    ok=n>0 && AW_SaveDecode(raw,n,&decoded);
    if(!ok)fprintf(out,"refused %s %d %s\n",label,n,AW_SaveRefusedField());
    fprintf(out,"%s ok %d acrobatics %d mod %d damage %d alchemy %d mod %d strength-damage %d saved %d\n",label,ok,
            decoded.character.skills[ACROBATICS],decoded.character.skill_mod[ACROBATICS],
            SKILL_DAMAGE(&decoded.character,ACROBATICS),decoded.character.skills[ALCHEMY],
            decoded.character.skill_mod[ALCHEMY],decoded.character.damage[0],PARTS_SAVED(&decoded.character));
    return n;
}
int main(int argc,char **argv){
    FILE *out;int plain,parts;
    if(argc<2 || !(out=fopen(argv[1],"w")))return 1;
    vid.width=333;vid.height=207;vid.rowbytes=340;vid.buffer=frame+1;
    setup();strcpy(aw_races[0].id,"Nord");strcpy(aw_classes[0].id,"Barbarian");strcpy(aw_births[0].id,"Charioteer");
    if(!AW_CharacterHors()){fclose(out);return 2;}
    if(!AW_StateSet(&aw_state,AW_GLOBAL,"CharGenState",-1) || !AW_ClockEnsure()){fclose(out);return 3;}
    memset(&source,0,sizeof(source));source.sequence=3;source.profile=4;source.character=aw_character;
    source.story=aw_story;source.story.stage=AW_STAGE_RELEASED;source.story.captain=-1;source.state=aw_state;
    strcpy(source.scene,"seyda");strcpy(source.label,"Manual 1");
    /* no effect on the player: the save is as before (no feature bit), and its load holds no parts */
    plain=round_trip(out,"plain");
    /* a Damage Skill of 10 on Acrobatics, a Fortify Skill of 20 on Alchemy, Strength damaged by 5 */
    source.character.skills[ACROBATICS]-=10;source.character.skill_mod[ACROBATICS]=-10;
    source.character.skills[ALCHEMY]+=20;source.character.skill_mod[ALCHEMY]=20;
    source.character.damage[0]=5;
#ifdef AW_EFFECTS_DAMAGE_STATS
    source.character.skill_damage[ACROBATICS]=10;
#endif
    parts=round_trip(out,"parts");
    fprintf(out,"bytes plain %d parts %d\n",plain,parts);
    fclose(out);
    return 0;
}
