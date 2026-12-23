/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_CHARACTER_H
#define AW_CHARACTER_H
typedef struct {
    char id[64],name[48];
    unsigned char attributes[16],skills[27];
    short modifiers[8];
    unsigned short magicka;
    int power_count;
    char powers[16][64];
} aw_race_t;
typedef struct {char id[64],name[48];unsigned char attributes[2],special,skills[10];} aw_class_t;
typedef struct {
    char id[64],name[48];short modifiers[8];unsigned short magicka;
    int power_count;char powers[16][64];
} aw_birth_t;
typedef struct {char id[64];unsigned char race,female,kind;} aw_part_t;
#define AW_BOOKS_READ_MAX 512    /* skill books a save remembers as read (tools/prepare_levelup.py BOOKS_MAX) */
typedef struct {
    int valid,race,female,head,hair,clas,birth,level;
    short attributes[8],modifiers[8],damage[8],skills[27];
    float current[3],maximum[3];
    /* LEVEL-UP-58 (aw_levelup.h): each skill's progress toward its next point (0..1 of the requirement), the level
     * progress (raises of major and minor skills), the raises per governing attribute and per specialization since
     * the last level. Saved (AWS4 feature 64); a new character starts at 0. */
    float progress[27];
    short level_progress,raises[8],special[3];
    /* SKILL-BOOKS-MISSING-62: the skill books read (one bit per row of levelup/books.txt); saved (AWS4 feature 1024) */
    unsigned long books_read[AW_BOOKS_READ_MAX/32];
    /* MAGIC-STAT-EFFECTS-IN-RULES-72: SKILLS hold each skill's MODIFIED value (as the saved game has them, and as most
     * rules read it: OpenMW getModified); SKILL_MOD is the active effects' share of it (Fortify less Drain and Damage
     * Skill, OpenMW SkillValue's modifier and damage), so the skill's own BASE is SKILLS - SKILL_MOD
     * (AW_CHARACTER_SKILL_BASE: progress, raises, training and the faction ranks read it, as OpenMW getBase). The
     * script host keeps it with the player's record (aw_mwhost.c player_record, player_store). Before v0.0.76 the share
     * was folded into the base: a Fortify Skill made a raise past 100 impossible while it lasted, the training price and
     * checks counted it, and a Restore Skill restored nothing.
     * PLAYER-FORTIFY-END-AS-DAMAGE-61: SKILL_DAMAGE is each skill's damage (Drain, Absorb and Damage Skill; a Restore
     * Skill gives it back), so its modifier is SKILL_MOD + SKILL_DAMAGE, as the attributes' MODIFIERS and DAMAGE. Both
     * saved (AWS4 feature 32768, written while any is not 0; SKILL_PARTS_SAVED 1 when the loaded save held them). After
     * the load of a save without them (an older one, or one with no skill effect) or a New Game (SKILL_MOD_GENERATION is
     * not AW_EffectsGeneration) they are worked out again from the saved effects (AW_EffectsSkillMods, the Drain entries
     * as the damage), as before: there a Damage Skill that acted each second stays in the base. */
    short skill_mod[27];
    unsigned long skill_mod_generation;
    short skill_damage[27];
    int skill_parts_saved;
} aw_character_t;
/* the base of skill I on sheet C (OpenMW SkillValue::getBase); its modified value is C->skills[I] */
#define AW_CHARACTER_SKILL_BASE(c,i) ((c)->skills[i]-(c)->skill_mod[i])
extern aw_character_t aw_character;
extern aw_race_t aw_races[16];
extern aw_class_t aw_classes[32];
extern aw_birth_t aw_births[16];
extern aw_part_t aw_parts[384];
extern int aw_race_count,aw_class_count,aw_birth_count,aw_part_count;
extern unsigned char aw_character_source[32];
int AW_CharacterDecode(const unsigned char *data,int size);
int AW_CharacterLoad(void);
float AW_CharacterEyeHeight(void);
int AW_CharacterRebuild(aw_character_t *c);
void AW_CharacterReset(void);
int AW_CharacterHors(void);
/* Hors without Sellus Gravius's duties (DBG-HORS-AFTER-CENSUS-67: the generated AW_AfterCensus runs his results) */
int AW_CharacterHorsCensus(void);
/* A ready-made character by catalogue IDs (race, class, birthsign; case-insensitive) and
 * name: the quick start of a direct-start build (tools/direct_start.py). 0 when an ID is
 * not in the catalogue. AW_CharacterHors is the Nord Barbarian preset. */
int AW_CharacterPreset(const char *race,const char *clas,const char *birth,int female,const char *name);
/* CHARGEN-CENSUS-57 (c): the player's own class, in the slot after the catalogue's (its ID holds its definition);
 * the class count with that slot; the class the ten questions give for the combat/magic/stealth answer counts. */
int AW_CharacterClassCount(void);
int AW_CharacterCustomDefine(const aw_class_t *k);
int AW_CharacterQuizClass(int combat,int magic,int stealth);
int AW_CharacterOpen(int kind);
/* The same menu; confirm 0 accepts with Enter, without the "Really choose" box
 * (the quick character screen's pages before its last, aw_quickchar.c). */
int AW_CharacterOpenQuick(int kind,int confirm);
/* One field of a scripted character: race/class/birthsign/sex VALUE (rebuilds the stats),
 * attribute NAME N, skill NAME N, level N (overrides). 1 when set; c unchanged otherwise. */
int AW_CharacterSet(aw_character_t *c,const char *field,const char *value,const char *number);
int AW_CharacterActive(void);
/* CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71: the class step's window now open: 0 the class list, 1 a question, 2 the own
 * class, 3 the choice of the three ways (what EnableClassMenu opens), 4 the class the questions gave; -1 when the class
 * step is not open. The engine glue the step calls (NULL: none): the officer reads a question aloud and stops (aw_intro.c),
 * the generated class's picture (aw_levelup.c; ID NULL frees it). */
int AW_CharacterClassWindow(void);
/* OPENING-PLAYED-FROM-RESTART-75: what the open character window shows, for dbg charactermenu (aw_charmenu.c), which
 * works the windows with their own keys: the window (0 none, 1 race, 2 class, 3 birthsign, 4 review), its row, the
 * race, class and sign rows chosen in it so far, the "Really choose" box and its Yes lit, the race's stats box, and the
 * class choice's row (0 the questions, 1 the class list, 2 the own class, 3 Back). Read only. */
typedef struct {int menu,row,race,clas,birth,female,confirming,confirm_yes,stats_open,way_row;} aw_charview_t;
void AW_CharacterView(aw_charview_t *v);
extern int (*aw_chargen_voice)(const char *stem);
extern void (*aw_chargen_voice_stop)(void);
extern int (*aw_chargen_class_art)(const char *id,int x,int y);
/* Closes an open menu without accepting it (the quick character screen's cancel). */
void AW_CharacterClose(void);
int AW_CharacterDone(void);
int AW_CharacterKey(int key);
void AW_CharacterMouse(int dx,int dy);
void AW_CharacterDraw(void);
int AW_HeadDecode(int slot,const unsigned char *raw,int size);
int AW_HeadLoad(int head,int hair);
void AW_HeadDraw(int x,int y,int width,int height,float angle);
void AW_HeadClear(void);
#endif
