/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_gym.c: the stats gym (STATS-GYM-73, DBG-GYM-KITS-73; docs/STATS_GYM.md).
 *
 * A measuring instrument of the game's progression first, a way to train test characters second (the maintainer,
 * 10 December 2026). dbg gym takes the player, as the same character, from a real game into a plain test grid
 * (id1/maps/gym.bsp, tools/build_gym.py; reached and left as the other debug rooms are: the game recorded at the
 * door, aw_gallery.c's way) and dbg gym leave takes him back with every gain he made there: nothing is copied, nothing
 * is multiplied, the game's clock runs on. dbg gym reset puts the state he came in with back (logged).
 *
 * The Security room (M1): one box, the gym's own object (its reference AW_GYM_BOX_REF lies above every reference of
 * the masters), locked and trapped as the workout sets it. Every try on it goes through the game's own path: the pick or
 * probe in the right hand, the strike key's work (AW_SecurityStrike, aw_security.c pick and probe: the chance, the
 * roll, the sound, the line, the use spent, the skill use), the box opened with the use key's path (aw_placed container
 * REF open: the locked sound, a trap sprung, then the box's contents), which here is the debug token, a gym copy that
 * never leaves the gym. A workout drives that path a step every frame (every N after dbg gym pace N), sized and timed
 * in its plan before it starts.
 *
 * The log (dbg gym log on|off): one CSV file a session in the game folder's saves (saves/gym-NNN.csv, the first free
 * number), its header (the engine, the image, the seed, the settings, the class, the start state) and one row per try,
 * per skill use (apart: the rules raise Security on a success only) and per event; the end state and its checksum at
 * log off. tools/gym_reference.py reads it and gives the verdicts (mechanical, statistical, persistence). No log, no
 * verdict.
 *
 * Gym copies (dbg gym give KIT, the workouts' tools, the token): "aw_gym_" + the item's id, named "Gym: <name>", value
 * 0, the original's stats (aw_inventory.c through aw_inventory_gym_item). They are taken out when ditched, at dbg gym
 * reset, when the player leaves the gym (dbg gym leave or any other way) and at a load or New Game; the player's own
 * gear is unequipped only by the game's own equip rule, remembered, and put back on.
 *
 * The kits (dbg gym kits, give, ditch): by training type, the builder's file id1/gym-kits.txt (config/gym-kits.txt)
 * read when a kit command runs and freed when it ends, their rules in aw_gym_kits.c (each armour class's set from the
 * catalogue, unarmored and hand to hand as strip kits, the builder's weapon kit rows of each weapon skill and its
 * shields for Block, the security and armorer tools and the alchemy apparatus of every quality); a kit's armour, weapon
 * or shield put on by the game's own equip rule with its sound; cond N sets each piece's condition to N % of its maximum.
 *
 * Spawning (GYM-SPAWN-ANY-ACTOR-73, dbg gym spawn [ID [model]]): any person or creature of the build at the ring, through
 * dbg spawn's own list box and path, its record's script off in the gym (aw_spawn_seen), taken away on dbg gym leave.
 *
 * The spar (GYM-MENU-SPAR-PICKER-75, dbg gym spar [ID] [SECONDS] [rounds R] [death]): a free fight at the ring with one
 * person or creature, both moving and fighting as in play, ended by its time, its rounds, dbg gym stop or dbg gym leave;
 * no ID: dbg spawn's list (its Hostile / Not hostile buttons: the on-sight rule) picks the partner. Its rules (the words,
 * the line a round ends at, the end) are aw_gym_rules.c's.
 *
 * The menu's length box (GYM-MENU-SPAR-PICKER-75): after Enter on a skill in dbg gym menu, how many or how long; Enter
 * runs the station's own console words, printed as they ran; Escape starts nothing.
 *
 * The fall shaft (GYM-FALL-STATION-74, dbg gym fall TIMES [HEIGHT]): Acrobatics by falling, the player put up the shaft
 * at the drop's height and the game's own fall taking him to the floor, each landing logged with what the rule read and
 * gave (aw_move.c aw_move_fall_seen).
 *
 * The shooting line (GYM-MARKSMAN-STATION-74, dbg gym shoot [SHOTS] [bow|crossbow|thrown]): Marksman by the player's own
 * shots at the ring's partner, held in place (the strike ring with shots), each shot logged when it is loosed, when its
 * hit is rolled and when it stops without one (aw_combat.c aw_combat_shot_seen).
 *
 * Cost (DEBUG COSTS NOTHING BY DEFAULT): off, every hook is NULL (arm()): the callers' one pointer test at a try, a skill
 * use, a trap look-up, an item read, the frame, a spawn, a key, a judged landing and a shot's moments, and nothing
 * resident but this file's statics (about 2 KB); no file access until dbg gym log on; the game's lock, open and icon hooks are chained only at the first visit;
 * the entry record (a saved game in memory, as the gallery's) only while in the gym. With the log on: one fputs a row,
 * flushed once a frame that wrote rows (the C library's buffer). Its row: docs/performance/DEBUG_COST.md
 * (DEBUG-ZERO-COST-DEFAULT-73). */
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_gym.h"
#include "aw_save.h"
#include "aw_character.h"
#include "aw_region.h"
#include "aw_mappath.h"
#include "aw_tryalloc.h"
#include "aw_inventory.h"
#include "aw_gym_kits.h"
#include "aw_gym_rules.h"
#include "aw_dbgspawn.h"
#include "aw_security.h"
#include "aw_hinged_door.h"
#include "aw_combat.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */
#include "aw_msgbox.h"
#include "aw_reset.h"
#include "aw_statswin.h"
#include "aw_format.h"
#include "aw_listbox.h"
#include "aw_levelup.h"
#include "aw_move.h"
#include "aw_cast.h"
#include "aw_ambient.h"
#include "aw_inspect.h"
#include "aw_vanish.h"
#include "aw_interact.h"        /* AW_GymThing, AW_GymBoxNow: its box as a target of dbg interact */
#include "aw_rest.h"
#include "amiwind_version.h"
#ifdef AMIGA
#include <proto/dos.h>
#endif

/* the hooks this file sets (each defined, NULL, in the file that calls it) */
extern void (*aw_gym_spawn)(edict_t *p);                              /* aw_scene.c */
extern void (*aw_gym_frame)(void);                                    /* aw_animkit.c */
extern int (*aw_gym_key)(int key);                                    /* keys.c */
extern void (*aw_levelup_use_seen)(int,int,float,int,float,int);      /* aw_levelup.c */
extern const char *(*aw_trap_extra)(unsigned reference);              /* aw_hinged_door.c */
extern void (*aw_trap_extra_gone)(unsigned reference,int sprung);
extern int (*aw_inventory_gym_item)(const char *id,aw_inventory_item_t *out);   /* aw_inventory.c */
extern int (*aw_focus_own_rows)(unsigned char *rows,int max);
extern void (*aw_save_load_started)(void);                            /* aw_save.c */
extern int (*aw_spawn_seen)(const char *id,uint32_t key,edict_t *e,int full);   /* aw_mwhost.c */
extern void (*aw_cast_seen)(int school,int skill,const char *name,int cost,float chance,int roll,int ok,float magicka);
extern int (*aw_combat_ring)(edict_t *e);                              /* aw_combat.c */
extern void (*aw_combat_blow_seen)(edict_t *attacker,edict_t *victim,int attack,const aw_swing_t *out,
                                   const aw_fighter_t *a,const aw_fighter_t *v);
extern void (*aw_move_fall_seen)(float height,float acrobatics,float jump,float fatigue,float fatigue_max,float loss,
                                 int knockdown,float health_before);   /* aw_move.c */
extern void (*aw_combat_shot_seen)(edict_t *p,edict_t *t,int event,float strength,const aw_swing_t *out,
                                   const aw_fighter_t *a,const aw_fighter_t *v);   /* aw_combat.c */
extern void (*aw_combat_encounter_seen)(unsigned long seed,unsigned long encounter,int source);   /* aw_combat.c */
/* the round for the weapon in the right hand (aw_combat.c, set by aw_inventory.c; read here, never set) */
extern int (*aw_combat_player_round)(unsigned char chop[2],int *enchanted,int *count);
void AW_CombatEngageCause(const char *cause);                         /* aw_combat.c, declared by its callers */
int AW_MwscriptStartCombat(edict_t *e,const char *cause);              /* aw_mwhost.c, declared by its callers: */
void AW_MwscriptStopCombat(edict_t *e);                                /* a script's StartCombat and StopCombat */
int AW_CombatCannotFight(const aw_fighter_t *f,int stationary);
float AW_LedgerGameHours(void);                                       /* aw_ledger.c: the game's hours now */

#define PREFIX_LEN (sizeof(AW_GYM_ITEM_PREFIX)-1)
#define ROW_BYTES 96                  /* focus.awf's row (aw_inventory.c FOCUS_ROW2) */
#define BOX_NAME "Gym: Security box"
#define STATION_SLACK 8.0f            /* the position guard: map units from the station */
#define STALLS_MAX 12                 /* frames a workout may wait for its aim or its try before it stops */

/* ---- the session ---- */
static int session,returning,arrive_said;
static aw_save_t *entry;              /* the entry record: the game as it came in (dbg gym reset, dbg gym report) */
static aw_save_t *back;               /* the return: the entry's world with the character and state as they leave */
static char back_map[32];
static vec3_t back_origin,back_angles;
static float back_move,back_hand_goal,back_torch,entry_health,leave_health;
static int back_intro;

/* ---- the box ---- */
static struct {int lock;int armed;char trap[64];unsigned long opens,tokens;} box;

/* ---- the workout ---- */
enum {W_NONE,W_PICK,W_PROBE,W_BOTH};
enum {S_AIM,S_TRY};
static int pace=1;                    /* dbg gym pace N: one try every N frames (1: every frame; the sounds apart at more) */
static struct {
    int on,world,kind,step,level,want,tries,stalls,last_tries,wait;
    char pick[64],probe[64],trap[64];
    unsigned long picked,disarmed,failed,impossible,uses,raises,opens,used_up;
    int skill_start;float progress_start;
} wo;
static const char *const kind_name[]={"none","pick","probe","both"};

/* ---- the movement stations (one way, recalled to the start: no walking back) ---- */
enum {MV_NONE,MV_RUN,MV_JUMP};
static struct {
    int on,kind,want,done,force_run,force_jump;
    float last_x;double started,lap_at,moved_at;
    unsigned long uses,lap_uses;
} mv;

/* ---- the casting station ---- */
enum {CS_READY,CS_TRY,CS_MAGICKA};
static struct {
    int on,want,tries,ok,step,restores,stalls,rest;
    char potion[48];                  /* an item id (the game's are at most 31 characters): its gym copy's id, the
                                       * prefix and this, fits the 64 of an item id and every line that names it */
    double until;unsigned long uses;
} cs;

/* ---- the sparring ring ---- */
enum {RG_NONE,RG_STRIKE,RG_TAKE,RG_BLOCK};
static struct {
    int on,role,want,blows,hits,blocks,misses,stalls,resets,pressed,guard,partner;
    int shoot,flying,strays,lost;     /* the shooting line: the strike role with shots, one in flight, its stops, its losses */
    double until,pressed_at,blow_at,flying_at;unsigned long uses;
    unsigned long marksman;           /* the shooting line: the uses of Marksman among the uses (STATS-GYM-73) */
    /* the spar (GYM-MENU-SPAR-PICKER-75, ON with SPAR): the partner's stance by the on-sight rule, its fight ordered or
     * started this round, between two rounds, the rounds ended, the blows it took from you (BLOWS) and gave you
     * (TAKEN) in all and this round, the length asked, the spar's and the round's start and the order's time (the
     * game's time, sv.time), the partner's health and maximum last seen */
    int spar,stance,ordered,fighting,between,rounds,taken,round_blows,round_taken;
    aw_gym_spar_t length;
    double began,round_at,order_at;
    float it_health,it_max;
} rg;
static char partner_id[40];           /* the last one spawned in the gym (dbg gym spawn): the ring's partner */
static int partner_num;               /* its entity's number (0: none) */
static aw_gym_spar_t spar_asked;      /* dbg gym spar's length without an ID: the one picked from the list spars that long */
static void spar_frame(void);
static void spar_end(const char *why);

/* ---- the fall shaft (dropped from a height, put back up after each landing: no climb) ---- */
enum {FS_SETTLE,FS_READY,FS_AIR,FS_REST};
static struct {
    int on,want,done,step,kind,landed,stalls,restores,hurt,knocked;
    float asked,height,floor_z,health_rest;
    double until;unsigned long uses;
} fl;

/* ---- the player's own gear while gym copies are worn ---- */
static char gear_id[AW_INVENTORY_SLOTS][64];
static int gear_kept;
static unsigned stripped;             /* the slots a strip kit emptied (unarmored, handtohand): nothing is put back there */

/* ---- the log ---- */
static FILE *log_file;
static char log_path[MAX_OSPATH+32];
static unsigned long log_seq,log_rows;
static int log_dirty;
static long seed_set=-1;              /* dbg gym seed N (-1: the boot's seed, the console's "Random: boot seed" line) */

/* the hooks chained (set lazily, after every init has run) */
static int (*object_lock_before)(unsigned,int,int);
static int (*container_lock_before)(unsigned,int);
static int (*container_open_before)(unsigned,const char *,int);
static const char *(*icon_before)(const char *);
static void (*load_before)(void);

static void chain_load(void);
static void arm(void);
static edict_t *player(void){
    return sv.active && svs.maxclients==1 && svs.clients && svs.clients[0].edict?svs.clients[0].edict:NULL;
}
int AW_GymActive(void){return session && !returning && sv.active && !strcmp(sv.name,AW_GYM_MAP);}
static const char *mode(void){return AW_GymActive()?"gym":"world";}
static double hours(void){return (double)AW_LedgerGameHours();}

/* ---- the log ---- */
static void log_line(const char *format,...){
    char line[640];va_list ap;int n;
    if(!log_file)return;
    va_start(ap,format);n=Q_vsnprintf(line,sizeof(line),format,ap);va_end(ap);   /* no C library float code */
    if(n<0)return;
    if(n>=(int)sizeof(line)){line[sizeof(line)-2]='\n';line[sizeof(line)-1]=0;}   /* a cut row still ends its line */
    if(fputs(line,log_file)<0){Con_Printf("Gym: the log could not be written (%s); it is off.\n",log_path);
                                fclose(log_file);log_file=NULL;return;}
    log_rows++;log_dirty=1;
}
static void log_flush(void){if(log_file && log_dirty){fflush(log_file);log_dirty=0;}}
static void log_event(const char *what,const char *detail){
    log_line("event,%lu,%.4f,%s,%s,%s\n",++log_seq,hours(),mode(),what,detail?detail:"");
}
/* the character's state: its numbers and their checksum (level, level progress, attributes, skills, maxima and every
 * skill's progress to 1/10000), the persistence verdict's comparison */
typedef struct {int32_t level,level_progress,attributes[8],skills[27],maximum[3],progress[27];} state_sum_t;
static unsigned long state_checksum(const aw_character_t *c){
    state_sum_t s;int i;
    memset(&s,0,sizeof(s));
    s.level=c->level;s.level_progress=c->level_progress;
    for(i=0;i<8;i++)s.attributes[i]=c->attributes[i];
    for(i=0;i<27;i++){s.skills[i]=c->skills[i];s.progress[i]=(int32_t)floor(c->progress[i]*10000.0+.5);}
    for(i=0;i<3;i++)s.maximum[i]=(int32_t)floor(c->maximum[i]+.5);
    return AW_ResetHash(AW_RESET_SEED,&s,sizeof(s))&0xFFFFFFFFUL;
}
static void state_text(const aw_character_t *c,char *attributes,char *skills,int size){
    int i,o=0;
    for(i=0;i<8 && o<size-8;i++)o+=snprintf(attributes+o,size-o,"%s%d",i?" ":"",c->attributes[i]);
    for(i=0,o=0;i<27 && o<size-8;i++)o+=snprintf(skills+o,size-o,"%s%d",i?" ":"",c->skills[i]);
}
static void state_row(const char *tag){
    char a[64],s[160];edict_t *p=player();
    if(!log_file)return;
    state_text(&aw_character,a,s,sizeof(s));
    log_line("state,%lu,%.4f,%s,%s,%d,%d,%08lx,%s,%s,%.6f,%.1f,%.1f,%.1f\n",++log_seq,hours(),mode(),tag,aw_character.level,
             aw_character.level_progress,state_checksum(&aw_character),a,s,aw_character.progress[18],
             p?p->v.health:aw_character.current[0],aw_character.current[1],aw_character.current[2]);
}
static void make_folder(const char *folder){
#ifdef AMIGA
    BPTR lock=CreateDir((STRPTR)folder);
    if(lock)UnLock(lock);
#else
    (void)folder;
#endif
}
/* the image's build stamp (id1/build-stamp.txt, aw_loadfail.c version): its first line */
static void build_stamp(char *out,int size){
    FILE *f=NULL;
    snprintf(out,size,"not in this image");
    if(COM_FOpenFile("build-stamp.txt",&f)<0 || !f)return;
    if(fgets(out,size,f))out[strcspn(out,"\r\n,")]=0;else snprintf(out,size,"unreadable");
    fclose(f);
}
static void header_settings(void){
    FILE *f=NULL;char line[200],name[64];float v;
    if(COM_FOpenFile("security/settings.txt",&f)<0 || !f){log_line("# setting,none,security/settings.txt not in this image\n");return;}
    while(fgets(line,sizeof(line),f))if(Q_sscanf(line,"set %63s %f",name,&v)==2)log_line("# setting,%s,%.6f\n",name,v);
    fclose(f);
}
static void log_on(const char *tag){
    char folder[MAX_OSPATH+16],stamp[96];FILE *f;int n,i;
    if(log_file){Con_Printf("Gym: the log is already on: %s\n",log_path);return;}
    snprintf(folder,sizeof(folder),"%s/saves",com_gamedir);make_folder(folder);
    for(n=1;n<1000;n++){
        snprintf(log_path,sizeof(log_path),"%s/gym-%03d.csv",folder,n);
        if(!(f=fopen(log_path,"rb")))break;
        fclose(f);
    }
    if(n==1000 || !(log_file=fopen(log_path,"w"))){
        Con_Printf("Gym: no log file could be made in %s: no log, no verdict.\n",folder);log_file=NULL;return;
    }
    log_seq=log_rows=0;build_stamp(stamp,sizeof(stamp));
    log_line("# AWGYM1,stats gym log (docs/STATS_GYM.md; tools/gym_reference.py reads it)\n");
    log_line("# engine,%s\n",AMIWIND_VERSION);
    log_line("# image,%s\n",stamp);
    log_line("# tag,%s\n",tag?tag:"");
    if(seed_set>=0)log_line("# seed,%ld,dbg gym seed\n",seed_set);
    else log_line("# seed,boot,the console's Random: boot seed line\n");
    /* GYM-SEED-NOT-COMBAT-DICE-74: the fights roll on their own generator; its seed as it stands (0: a new one each) */
    log_line("# fight_seed,%ld,aw_combat_seed (dbg gym seed or dbg combat seed; 0: a new seed each fight)\n",
             (long)Cvar_VariableValue("aw_combat_seed"));
    log_line("# fast_ram_note,the session's own setting (the game needs 32 MB Fast)\n");
    header_settings();
    if(aw_character.valid && aw_character.clas>=0 && aw_character.clas<AW_CharacterClassCount()){
        const aw_class_t *k=&aw_classes[aw_character.clas];char s[64];int o=0;
        for(i=0;i<10;i++)o+=snprintf(s+o,sizeof(s)-o,"%s%d",i?" ":"",k->skills[i]);
        log_line("# class,%s,%d,%s\n",k->id,k->special,s);
    }else log_line("# class,none,-1,\n");
    log_line("# columns,try,seq,hours,mode,tool_kind,tool,quality,uses_before,uses,reference,level,trap,cost,agility,luck,"
             "security,fatigue_term,fatigue,fatigue_max,chance,roll,result,copy\n");
    log_line("# columns,skilluse,seq,hours,mode,skill,use,scale,skill_before,progress_before,skill_after,progress_after,"
             "result,level\n");
    log_line("# columns,event,seq,hours,mode,what,detail\n");
    log_line("# columns,state,seq,hours,mode,tag,level,level_progress,checksum,attributes,skills,progress_security,"
             "health,magicka,fatigue\n");
    log_line("# columns,cast,seq,hours,mode,school,skill,spell,cost,chance,roll,result,magicka\n");
    log_line("# columns,blow,seq,hours,mode,attacker,victim,attack,skill,strength,chance,roll,block_chance,blocked_roll,"
             "outcome,damage,critical,knockdown,no_effect,shield,health,fatigue\n");
    log_line("# columns,fall,seq,hours,mode,height,acrobatics,jump,fatigue,fatigue_max,loss,knockdown,health_before,"
             "health_after\n");
    log_line("# columns,shot,seq,hours,mode,event,weapon,skill,strength,target,chance,roll,outcome,damage,critical,"
             "no_effect,health,fatigue\n");
    state_row("log-on");log_flush();arm();
    Con_Printf("Gym: logging to %s\n",log_path);
}
static void log_off(void){
    if(!log_file){Con_Printf("Gym: the log is off.\n");return;}
    state_row("log-off");
    log_line("# end,%08lx,%lu\n",state_checksum(&aw_character),log_rows+1);
    fclose(log_file);log_file=NULL;log_dirty=0;arm();
    Con_Printf("Gym: log closed: %s (%lu rows)\n",log_path,log_rows);
}

/* ---- gym copies ---- */
static void gym_id(const char *base,char *out,int size){snprintf(out,size,"%s%s",AW_GYM_ITEM_PREFIX,base);}
static int gym_item(const char *id,aw_inventory_item_t *out){
    char base[64],name[96];const char *b=id+PREFIX_LEN;
    if(!*b || !strncmp(b,AW_GYM_ITEM_PREFIX,PREFIX_LEN) || strlen(b)>=sizeof(base))return 0;
    strcpy(base,b);
    if(!AW_InventoryRead(base,out))return 0;
    snprintf(name,sizeof(name),"Gym: %.80s",out->name);
    snprintf(out->id,sizeof(out->id),"%s",id);memcpy(out->name,name,sizeof(out->name));
    out->value=0;out->script[0]=0;out->flags&=~AW_INV_SCRIPTED;
    return 1;
}
static const char *gym_icon(const char *id){
    if(id && !strncmp(id,AW_GYM_ITEM_PREFIX,PREFIX_LEN))id+=PREFIX_LEN;
    return icon_before?icon_before(id):id;
}
/* the player's own gear while gym copies are worn: what each slot held that is no gym copy, noted at every give and
 * workout (a slot a gym copy or nothing holds keeps its earlier note) */
static void gear_remember(void){
    int k;
    if(!gear_kept){memset(gear_id,0,sizeof(gear_id));stripped=0;}
    for(k=0;k<AW_INVENTORY_SLOTS;k++)
        if(aw_state.inventory.equipped[k][0] && strncmp(aw_state.inventory.equipped[k],AW_GYM_ITEM_PREFIX,PREFIX_LEN))
            snprintf(gear_id[k],sizeof(gear_id[k]),"%s",aw_state.inventory.equipped[k]);
    gear_kept=1;
}
/* the visit's end (leave, reset, a load): every remembered piece back on, silently (the place changes) */
static void gear_back(void){
    aw_inventory_item_t it;int k,n=0;
    stripped=0;
    if(!gear_kept)return;
    AW_CombatEquipmentStore();
    for(k=0;k<AW_INVENTORY_SLOTS;k++){
        if(!gear_id[k][0] || AW_InventoryEquipped(&aw_state,gear_id[k]))continue;
        if(AW_StateGet(&aw_state,AW_ITEM,gear_id[k])>0 && AW_InventoryRead(gear_id[k],&it) && AW_InventoryEquip(&aw_state,&it))n++;
    }
    AW_CombatEquipmentChanged();gear_kept=0;
    if(n)Con_Printf("Gym: your own gear is back on (%d).\n",n);
}
/* every gym copy out of the inventory, unequipped first: all of them (ONLY NULL), those whose base id starts with ONLY,
 * or (EXACT) those whose base id is ONLY */
static long items_out(const char *only,int exact){
    int i,k;long n=0;char id[64];
    AW_CombatEquipmentStore();
    for(i=0;i<aw_state.items.count;i++){
        const char *x=AW_ITEM_ID(&aw_state,i);int32_t c=AW_ITEM_ROW(&aw_state,i)->value;
        if(c<=0 || strncmp(x,AW_GYM_ITEM_PREFIX,PREFIX_LEN))continue;
        if(only && (exact?strcmp(x+PREFIX_LEN,only):strncmp(x+PREFIX_LEN,only,strlen(only))))continue;
        snprintf(id,sizeof(id),"%s",x);
        for(k=0;k<AW_INVENTORY_SLOTS;k++)if(!strcmp(aw_state.inventory.equipped[k],id))AW_InventoryUnequip(&aw_state,id);
        AW_TX_CAUSE(("dbg gym: its copies taken out"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
        if(AW_ItemAdd(&aw_state,id,-c))n+=c;
        AW_TX_CAUSE_END();
    }
    AW_CombatEquipmentChanged();
    return n;
}
static void clean(const char *why){
    long n=items_out(NULL,0);char d[80];
    gear_back();
    snprintf(d,sizeof(d),"%ld gym copies taken out",n);log_event(why,d);
    if(n)Con_Printf("Gym: %ld gym copies taken out (%s).\n",n,why);
}
/* COUNT gym copies of BASE given; CONDITION (0..1 of its maximum, -1 full) set on a thing that has a condition: a weapon,
 * an armour piece, a tool's uses; never on thrown weapons, arrows and bolts or an apparatus (OpenMW 0.53 mwclass/
 * weapon.cpp hasItemHealth 62-68 reads the weapon type's HasHealth flag, which mwworld/store.cpp 919-922 leaves off for
 * the thrown weapons and both ammunitions; apparatus.cpp has no condition) */
#define KIT_NO_CONDITION(it) ((it).category==AW_INV_WEAPON && (it).weapon>=12 && (it).weapon<=14)
static int give(const char *base,int count,float condition){
    char id[64];aw_inventory_item_t it;int given;
    gym_id(base,id,sizeof(id));
    if(count<1 || !AW_InventoryRead(id,&it))return 0;
    AW_TX_CAUSE(("dbg gym: a kit's copies"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
    given=AW_ItemAdd(&aw_state,id,count);
    AW_TX_CAUSE_END();
    if(!given)return 0;
    if(condition>=0 && it.health>0 && !KIT_NO_CONDITION(it))
        AW_InventorySetCondition(id,condition);
    return 1;
}

/* ---- the kits (DBG-GYM-KITS-73): the rules in aw_gym_kits.c; the kits file, the item catalogue and the builder's
 * weapon kit read when a command asks, nothing resident ---- */
#define KIT_SOUNDS 8
typedef struct {int n;const char *id[KIT_SOUNDS];} sounds_t;
/* SOUND PARITY: a piece put on plays its up sound, one taken off its down sound (OpenMW 0.51 mwscript/
 * containerextensions.cpp OpEquip 344-345: the player's Equip is the inventory's use with force; mwgui/
 * inventorywindow.cpp useItem 641, 655, 679: the action runs with its sound; aw_worldui.c the inventory's own equip and
 * take-off); each sound once a command (a set put on at once plays "Item Armor Light Up" once, not nine times over) */
static void sound_add(sounds_t *s,const char *id){
    int i;
    if(!s || !id)return;
    for(i=0;i<s->n;i++)if(!strcmp(s->id[i],id))return;
    if(s->n<KIT_SOUNDS)s->id[s->n++]=id;
}
static void sounds_play(const sounds_t *s){int i;for(i=0;i<s->n;i++)if(aw_worldui_sound)aw_worldui_sound(s->id[i]);}
static void skill_names(const char **names){int i;for(i=0;i<27;i++)names[i]=AW_StatsSkillName(i);}
static const char *const set_slot_name[AW_GYM_SET_SLOTS]={"helmet","cuirass","left pauldron","right pauldron","greaves",
    "boots","left hand","right hand","shield"};
/* the kits file (AW_GYM_KITS_FILE, aw_gym_kits.h "THE KITS FILE"; the builder's config/gym-kits.txt) read for the
 * command that asks: ONE block, the table and the file's text after it (900 bytes on the Amiga and the file's bytes,
 * about 3.7 KB with today's file), which that command frees (free) before it ends; NULL with the console's line why.
 * Nothing of it is kept between commands (decided 12 December 2026: a table used rarely is read from the disk when it
 * is needed, never kept resident). */
static aw_gym_kits_t *kits_read(void){
    FILE *f=NULL;aw_gym_kits_t *table=NULL;char *text;int size,bad=0;
    size=COM_FOpenFile(AW_GYM_KITS_FILE,&f);
    if(!f){Con_Printf("Gym: the kits file %s is not on this disk.\n",AW_GYM_KITS_FILE);return NULL;}
    if(size<1 || size>AW_GYM_KITS_BYTES || !(table=(aw_gym_kits_t *)AW_TryMalloc(sizeof(*table)+(size_t)size+1))){
        fclose(f);
        Con_Printf("Gym: the kits file %s %s.\n",AW_GYM_KITS_FILE,size<1 || size>AW_GYM_KITS_BYTES?"has the wrong size":
                   "does not fit in the memory free now");
        return NULL;
    }
    text=(char *)(table+1);
    if(fread(text,1,(size_t)size,f)!=(size_t)size){
        fclose(f);free(table);Con_Printf("Gym: the kits file %s could not be read.\n",AW_GYM_KITS_FILE);return NULL;
    }
    fclose(f);
    if(AW_GymKitsParse(text,size,table,&bad)<1){
        free(table);
        if(bad)Con_Printf("Gym: the kits file %s is refused at its line %d.\n",AW_GYM_KITS_FILE,bad);
        else Con_Printf("Gym: the kits file %s holds no kit.\n",AW_GYM_KITS_FILE);
        return NULL;
    }
    return table;
}
/* the kit of TABLE a word means, or a line saying why none; NULL then */
static const aw_gym_kit_t *kit_named(const aw_gym_kits_t *table,const char *word){
    const char *names[27];int kit,matches=0;
    skill_names(names);
    if((kit=AW_GymKitResolve(table,word,names,&matches))>=0)return &table->kit[kit];
    if(kit==-2)Con_Printf("Gym: \"%s\" means %d kits (dbg gym kits %s lists them).\n",word,matches,word);
    else Con_Printf("Gym: no kit \"%s\" (dbg gym kits).\n",word);
    return NULL;
}

/* the tools kits: one of every kind and quality in the catalogue (the lowest id of a kind and quality) */
#define KIT_TOOLS 24
typedef struct {
    const aw_gym_kit_t *kit;int n;char id[KIT_TOOLS][64];int kind[KIT_TOOLS],uses[KIT_TOOLS];float quality[KIT_TOOLS];
} tools_t;
static void each_tool(void *ctx,const aw_inventory_item_t *it){
    tools_t *t=(tools_t *)ctx;int i,kind=AW_GymKitTool(t->kit,it);float q;
    if(kind<0)return;
    q=AW_GymKitToolQuality(it);
    for(i=0;i<t->n;i++)if(t->kind[i]==kind && fabs(t->quality[i]-q)<.001f)break;
    if(i<t->n && strcmp(it->id,t->id[i])>=0)return;
    if(i==t->n){if(t->n>=KIT_TOOLS)return;t->n++;}
    snprintf(t->id[i],64,"%s",it->id);t->kind[i]=kind;t->quality[i]=q;t->uses[i]=(int)(it->health+.5f);
}
static int kit_tools(const aw_gym_kit_t *kit,tools_t *t){
    int r;
    memset(t,0,sizeof(*t));t->kit=kit;r=AW_InventoryScan(each_tool,t);t->kit=NULL;
    return r<0?-1:t->n;
}
/* the security workouts' tools: the security kit's rule (the tools of the Security skill, 18) without the kits file, so
 * a workout reads no more than it did */
static int security_tools(tools_t *t){
    aw_gym_kit_t security;
    memset(&security,0,sizeof(security));security.skill=18;security.source=AW_GK_TOOLS;
    return kit_tools(&security,t);
}
static const char *tool_word(int kind){
    static const char *const apparatus[4]={"mortar","alembic","calcinator","retort"};
    return kind==AW_TOOL_PICK?"pick":kind==AW_TOOL_PROBE?"probe":kind==AW_TOOL_REPAIR?"repair":
           kind>=10 && kind<14?apparatus[kind-10]:"tool";
}

/* the class kits: the set of one class (aw_gym_kits.c AW_GymKitSetAdd and AW_GymKitSetBest over the whole catalogue) */
typedef struct {aw_gym_sets_t *sets;int armour_class;} set_scan_t;
static void each_armour(void *ctx,const aw_inventory_item_t *it){
    set_scan_t *s=(set_scan_t *)ctx;AW_GymKitSetAdd(s->sets,it,s->armour_class);
}
/* the set's pieces (IDS in slot order, "" where it has none) and its word; 1 found, 0 none, -1 unreadable or no memory
 * (the sets table, about 31 KB, only while the command runs) */
static int kit_set(int armour_class,char ids[AW_GYM_SET_SLOTS][64],char *key,int key_size,long *total){
    set_scan_t s;int best,k;
    if(!(s.sets=(aw_gym_sets_t *)AW_TryMalloc(sizeof(*s.sets))))return -1;
    memset(s.sets,0,sizeof(*s.sets));s.armour_class=armour_class;
    if(AW_InventoryScan(each_armour,&s)<0){free(s.sets);return -1;}
    best=AW_GymKitSetBest(s.sets,total);
    if(best>=0){
        for(k=0;k<AW_GYM_SET_SLOTS;k++)snprintf(ids[k],64,"%s",s.sets->set[best].piece[k].id);
        snprintf(key,key_size,"%s",s.sets->set[best].key);
    }
    free(s.sets);
    return best>=0;
}

/* the weapon kits: the builder's weapon kit rows (inventory/weapon-kit.txt, tools/prepare_weapon_kit.py: one plain item
 * of every weapon type and a light and a heavy shield, as dbg give weapons gives them) that the kit takes, in its order */
#define WEAPON_KIT_FILE "inventory/weapon-kit.txt"
#define WEAPON_KIT_BYTES 8192
#define KIT_ROWS 8
typedef struct {char id[64],type[24];int count,weapon;char kind;} kit_row_t;
static int kit_weapons(const aw_gym_kit_t *kit,kit_row_t *out,int max){
    FILE *f=NULL;char *text=NULL;aw_kit_row_t *rows=NULL;aw_inventory_item_t it;int size,n,i,m=0;
    size=COM_FOpenFile(WEAPON_KIT_FILE,&f);
    if(!f)return -1;
    if(size<6 || size>WEAPON_KIT_BYTES || !(text=(char *)AW_TryMalloc(size)) ||
       !(rows=(aw_kit_row_t *)AW_TryMalloc(AW_WEAPON_KIT_ROWS*sizeof(*rows))) || fread(text,1,size,f)!=(size_t)size){
        fclose(f);free(text);free(rows);return -1;
    }
    fclose(f);n=AW_WeaponKitParse(text,size,rows,AW_WEAPON_KIT_ROWS);free(text);
    for(i=0;i<n && m<max;i++){
        if(!AW_InventoryRead(rows[i].id,&it) || !AW_GymKitWeapon(kit,&it))continue;
        snprintf(out[m].id,64,"%s",rows[i].id);snprintf(out[m].type,sizeof(out[m].type),"%s",rows[i].type);
        out[m].count=rows[i].count;out[m].kind=rows[i].kind;out[m].weapon=it.weapon;m++;
    }
    free(rows);
    return n<1?-1:m;
}

/* the strip kits' slots: every armour slot and the shield's hand, or the right hand */
static unsigned strip_slots(const aw_gym_kit_t *kit){
    return kit->arg==AW_GK_STRIP_HAND?1U<<AW_SLOT_RIGHT:
           (1U<<AW_SLOT_HELMET)|(1U<<AW_SLOT_CUIRASS)|(1U<<AW_SLOT_GREAVES)|(1U<<AW_SLOT_LPAULDRON)|(1U<<AW_SLOT_RPAULDRON)|
           (1U<<AW_SLOT_LGAUNTLET)|(1U<<AW_SLOT_RGAUNTLET)|(1U<<AW_SLOT_BOOTS)|(1U<<AW_SLOT_LEFT);
}
/* the gym copy of BASE put on by the game's own equip rule (AW_InventoryCanEquip: a beast race's helmet or boots, a
 * broken piece refused, the original's line key given back); NULL when worn */
static const char *wear(const char *base,sounds_t *snd){
    char id[64];aw_inventory_item_t it;const char *why;
    gym_id(base,id,sizeof(id));
    if(!AW_InventoryRead(id,&it))return "not in the catalogue";
    if(AW_InventoryEquipped(&aw_state,id))return NULL;
    if(!AW_InventoryCanEquip(&it))return (why=AW_InventoryEquipRefusal())?why:"cannot be worn now";
    if(!AW_InventoryEquip(&aw_state,&it) || !AW_InventoryEquipped(&aw_state,id))return "refused";
    sound_add(snd,AW_InventoryItemSound(&it,1));
    return NULL;
}
static void piece_line(const char *what,const char *base,int count,const char *state,const char *why){
    char id[64];aw_inventory_item_t it;
    gym_id(base,id,sizeof(id));
    Con_Printf("  %-16s %s (%s) x%d: %s%s%s\n",what,AW_InventoryRead(id,&it)?it.name:base,base,count,state,why?": ":"",
               why?why:"");
}
/* the player's own gear back on where nothing is worn now: a remembered slot that is empty, not emptied by a strip kit,
 * whose piece would not push a gym copy out of the other hand (the game's two-handed rule, AW_InventoryEquipConflict) */
static int gear_fill(sounds_t *snd){
    aw_inventory_item_t it,right,left;int k,n=0,clear;
    if(!gear_kept)return 0;
    for(k=0;k<AW_INVENTORY_SLOTS;k++){
        if(!gear_id[k][0] || aw_state.inventory.equipped[k][0] || (stripped&(1U<<k)) ||
           AW_InventoryEquipped(&aw_state,gear_id[k]) || AW_StateGet(&aw_state,AW_ITEM,gear_id[k])<1 ||
           !AW_InventoryRead(gear_id[k],&it))continue;
        clear=AW_InventoryEquipConflict(&it,AW_InventoryEquippedItem(AW_SLOT_RIGHT,&right)?&right:NULL,
                                        AW_InventoryEquippedItem(AW_SLOT_LEFT,&left)?&left:NULL);
        if(clear>=0 && !strncmp(aw_state.inventory.equipped[clear],AW_GYM_ITEM_PREFIX,PREFIX_LEN))continue;
        if(AW_InventoryEquip(&aw_state,&it)){n++;sound_add(snd,AW_InventoryItemSound(&it,1));}
    }
    return n;
}

static int give_tools(const aw_gym_kit_t *kit,float condition){
    tools_t t;int i,n=0;
    if(kit_tools(kit,&t)<=0){Con_Printf("Gym: nothing for the %s kit in the item catalogue.\n",kit->name);return 0;}
    for(i=0;i<t.n;i++)if(give(t.id[i],1,condition)){n++;piece_line(tool_word(t.kind[i]),t.id[i],1,"carried",NULL);}
    return n;
}
static int give_set(const aw_gym_kit_t *kit,float condition,sounds_t *snd,int *worn){
    char ids[AW_GYM_SET_SLOTS][64],key[AW_GYM_SET_KEY];long total=0;int k,r,n=0;const char *why;
    if((r=kit_set(kit->arg,ids,key,sizeof(key),&total))<=0){
        Con_Printf("Gym: %s.\n",r<0?"the item catalogue could not be read":"no plain armour of this class in the catalogue");
        return 0;
    }
    Con_Printf("Gym: the \"%s\" set (value %ld together), a piece for every armour slot it has:\n",key,total);
    for(k=0;k<AW_GYM_SET_SLOTS;k++){
        if(!ids[k][0]){Con_Printf("  %-16s (none in this set)\n",set_slot_name[k]);continue;}
        if(!give(ids[k],1,condition))continue;
        n++;
        if(!(why=wear(ids[k],snd)))(*worn)++;
        piece_line(set_slot_name[k],ids[k],1,why?"carried, not worn":"worn",why);
    }
    return n;
}
static int give_weapons(const aw_gym_kit_t *kit,float condition,sounds_t *snd,int *worn){
    kit_row_t rows[KIT_ROWS];int i,n,given=0,first=-1;const char *why;
    if((n=kit_weapons(kit,rows,KIT_ROWS))<0){Con_Printf("Gym: the weapon kit (%s) is unreadable.\n",WEAPON_KIT_FILE);return 0;}
    for(i=0;i<n;i++)if(give(rows[i].id,rows[i].count,condition))given+=rows[i].count;else rows[i].count=0;
    if(!given){Con_Printf("Gym: the weapon kit has nothing for the %s kit.\n",kit->name);return 0;}
    /* the first weapon or shield worn; a bow's arrows or a crossbow's bolts with it */
    for(i=0;i<n && first<0;i++)if(rows[i].count && rows[i].kind!='A')first=i;
    for(i=0;i<n;i++){
        if(!rows[i].count)continue;
        if(i!=first && !(first>=0 && rows[i].weapon==AW_GymKitAmmo(rows[first].weapon))){
            piece_line(rows[i].type,rows[i].id,rows[i].count,"carried",NULL);continue;
        }
        if(!(why=wear(rows[i].id,snd)))(*worn)++;
        piece_line(rows[i].type,rows[i].id,rows[i].count,why?"carried, not worn":"worn",why);
    }
    return given;
}
/* a strip kit: the player's armour (a shield in the left hand too; clothes stay on) or the right hand's thing taken off
 * by the game's own rule, remembered and put back at ditch and on leaving */
static int strip(const aw_gym_kit_t *kit,sounds_t *snd){
    aw_inventory_item_t it;char id[64];int k,n=0;unsigned slots=strip_slots(kit);
    for(k=0;k<AW_INVENTORY_SLOTS;k++){
        if(!(slots&(1U<<k)))continue;
        stripped|=1U<<k;
        if(!aw_state.inventory.equipped[k][0] || !AW_InventoryEquippedItem(k,&it))continue;
        if(kit->arg==AW_GK_STRIP_ARMOUR && it.category!=AW_INV_ARMOUR)continue;   /* gloves are clothes */
        snprintf(id,sizeof(id),"%s",aw_state.inventory.equipped[k]);
        if(!AW_InventoryUnequip(&aw_state,id))continue;
        n++;sound_add(snd,AW_InventoryItemSound(&it,0));
        Con_Printf("  taken off: %s (%s)\n",it.name,id);
    }
    return n;
}
/* dbg gym give KIT [cond N]: the kits file read, the kit given, the file freed before the command ends */
static void give_kit(const char *word,float condition){
    sounds_t snd;aw_gym_kits_t *table;const aw_gym_kit_t *kit;int n=0,worn=0,cond=condition>=0?(int)(condition*100+.5f):-1;
    char d[160],c[16];
    if(!AW_GymActive()){Con_Printf("Gym: kits are given in the gym only (dbg gym first).\n");return;}
    if(!(table=kits_read()))return;
    if(!(kit=kit_named(table,word))){free(table);return;}
    memset(&snd,0,sizeof(snd));
    gear_remember();
    AW_CombatEquipmentStore();
    switch(kit->source){
    case AW_GK_TOOLS:n=give_tools(kit,condition);break;
    case AW_GK_SET:n=give_set(kit,condition,&snd,&worn);break;
    case AW_GK_WEAPONS:n=give_weapons(kit,condition,&snd,&worn);break;
    default:n=strip(kit,&snd);break;
    }
    AW_CombatEquipmentChanged();
    sounds_play(&snd);
    if(kit->source==AW_GK_STRIP){
        snprintf(d,sizeof(d),"kit %s, %d of your own taken off",kit->name,n);log_event("give",d);log_flush();
        Con_Printf("Gym: the %s kit: %d of your own taken off. dbg gym ditch %s puts them back on.\n",kit->name,n,
                   kit->name);
        free(table);
        return;
    }
    if(cond>=0)snprintf(c,sizeof(c),"%d %%",cond);else snprintf(c,sizeof(c),"full");
    snprintf(d,sizeof(d),"kit %s, %d copies, %d worn, condition %s",kit->name,n,worn,c);
    log_event("give",d);log_flush();
    Con_Printf("Gym: the %s kit given (%d gym copies, %d worn, condition %s). dbg gym ditch %s takes it out.\n",
               kit->name,n,worn,c,kit->name);
    free(table);
}
/* the items of one kit, as a give would give them now (nothing is given) */
static void kit_contents(const aw_gym_kit_t *kit){
    tools_t t;kit_row_t rows[KIT_ROWS];char ids[AW_GYM_SET_SLOTS][64],key[AW_GYM_SET_KEY];long total=0;int i,n;
    aw_inventory_item_t it;
    switch(kit->source){
    case AW_GK_TOOLS:
        if(kit_tools(kit,&t)<0){Con_Printf("   (the item catalogue could not be read)\n");return;}
        for(i=0;i<t.n;i++)Con_Printf("   %-10s %-26s quality %.2f, %d uses\n",tool_word(t.kind[i]),t.id[i],t.quality[i],
                                     t.uses[i]);
        return;
    case AW_GK_SET:
        if((n=kit_set(kit->arg,ids,key,sizeof(key),&total))<=0){
            Con_Printf("   (%s)\n",n<0?"the item catalogue could not be read":"no plain armour of this class");return;
        }
        Con_Printf("   the \"%s\" set, value %ld together:\n",key,total);
        for(i=0;i<AW_GYM_SET_SLOTS;i++){
            if(!ids[i][0])Con_Printf("   %-16s (none)\n",set_slot_name[i]);
            else Con_Printf("   %-16s %-30s %s\n",set_slot_name[i],ids[i],AW_InventoryRead(ids[i],&it)?it.name:"");
        }
        return;
    case AW_GK_WEAPONS:
        if((n=kit_weapons(kit,rows,KIT_ROWS))<0){Con_Printf("   (the weapon kit %s is unreadable)\n",WEAPON_KIT_FILE);return;}
        for(i=0;i<n;i++)Con_Printf("   %-16s %-26s x%d\n",rows[i].type,rows[i].id,rows[i].count);
        return;
    }
    Con_Printf("   (nothing given: %s)\n",kit->holds);
}
/* dbg gym kits [WORD]: the kits by training type, those WORD matches; the items of the one kit WORD means (the kits
 * file read for the command and freed at its end) */
static void kits(const char *word){
    const char *names[27],*group=NULL;char upper[32];aw_gym_kits_t *table;const aw_gym_kit_t *kit;
    int k,i,shown=0,one=-1,matches=0,asked=word && *word;
    if(!(table=kits_read()))return;
    skill_names(names);
    if(asked)one=AW_GymKitResolve(table,word,names,&matches);
    Con_Printf("Gym kits%s%s%s, by training type (gym copies only: \"Gym: ...\", value 0, the original's stats; "
               "give KIT [cond N], ditch KIT):\n",asked?" matching \"":"",asked?word:"",asked?"\"":"");
    for(k=0;k<table->n;k++){
        kit=&table->kit[k];
        if(!AW_GymKitMatch(table,k,word,names[kit->skill]))continue;
        if(!group || strcmp(group,kit->group)){
            group=kit->group;
            for(i=0;group[i] && i<(int)sizeof(upper)-1;i++)upper[i]=(char)(group[i]>='a' && group[i]<='z'?group[i]-32:group[i]);
            upper[i]=0;Con_Printf(" %s\n",upper);
        }
        Con_Printf("  %-12s %s (%s)\n",kit->name,kit->holds,names[kit->skill]);
        shown++;
    }
    if(!shown)Con_Printf(" none (dbg gym kits lists them all)\n");
    else if(one>=0)kit_contents(&table->kit[one]);
    else Con_Printf(" (dbg gym kits KIT: what one kit holds)\n");
    free(table);
}
/* dbg gym ditch KIT|all: every gym copy of the kit's items taken out (all: every gym copy, the kits file not read); a
 * strip kit's slots free again; the player's own gear back on where nothing is worn */
static void ditch(char *word){
    sounds_t snd;tools_t t;kit_row_t rows[KIT_ROWS];char ids[AW_GYM_SET_SLOTS][64],key[AW_GYM_SET_KEY],d[96];
    aw_gym_kits_t *table=NULL;const aw_gym_kit_t *kit=NULL;long n=0,total;int i,refilled;
    if(Q_strcasecmp(word,"all")){
        if(!(table=kits_read()))return;
        if(!(kit=kit_named(table,word))){free(table);return;}
    }
    memset(&snd,0,sizeof(snd));
    if(!kit){n=items_out(NULL,0);stripped=0;}
    else switch(kit->source){
    case AW_GK_TOOLS:
        /* security: every gym lockpick and probe (the workouts' too) */
        if(kit->skill==18)n=items_out("pick_",0)+items_out("probe_",0)+items_out("skeleton_key",0);
        else if(kit_tools(kit,&t)>0)for(i=0;i<t.n;i++)n+=items_out(t.id[i],1);
        break;
    case AW_GK_SET:
        if(kit_set(kit->arg,ids,key,sizeof(key),&total)>0)
            for(i=0;i<AW_GYM_SET_SLOTS;i++)if(ids[i][0])n+=items_out(ids[i],1);
        break;
    case AW_GK_WEAPONS:
        for(i=kit_weapons(kit,rows,KIT_ROWS)-1;i>=0;i--)n+=items_out(rows[i].id,1);
        break;
    default:stripped&=~strip_slots(kit);break;
    }
    AW_CombatEquipmentStore();refilled=gear_fill(&snd);AW_CombatEquipmentChanged();
    sounds_play(&snd);
    if(!kit)gear_kept=0;
    snprintf(d,sizeof(d),"%s: %ld gym copies, %d of your own back on",kit?kit->name:"all",n,refilled);
    free(table);
    log_event("ditch",d);log_flush();
    Con_Printf("Gym: %ld gym copies taken out, %d of your own back on.\n",n,refilled);
}

/* ---- the box ---- */
static void box_renew(void){
    box.lock=wo.on && (wo.kind==W_PICK || wo.kind==W_BOTH)?wo.level:box.lock;
    if(wo.on && (wo.kind==W_PROBE || wo.kind==W_BOTH) && wo.trap[0]){snprintf(box.trap,sizeof(box.trap),"%s",wo.trap);box.armed=1;}
}
static int box_object_lock(unsigned reference,int lock,int level){
    if(reference!=AW_GYM_BOX_REF)return object_lock_before?object_lock_before(reference,lock,level):0;
    box.lock=lock?(level>=0?level:box.lock):0;return 1;
}
static int box_container_lock(unsigned reference,int original){
    if(reference!=AW_GYM_BOX_REF)return container_lock_before?container_lock_before(reference,original):original;
    return box.lock;
}
static const char *box_trap(unsigned reference){
    return reference==AW_GYM_BOX_REF && box.armed && box.trap[0]?box.trap:NULL;
}
static void box_trap_gone(unsigned reference,int sprung){
    if(reference!=AW_GYM_BOX_REF)return;
    box.armed=0;log_event(sprung?"trap-sprung":"trap-disarmed",box.trap);
}
/* the box opened (the use key's path, unlocked and untrapped): the debug token taken, the box renewed */
static int box_open(unsigned reference,const char *name,int owned){
    char d[64];
    if(reference!=AW_GYM_BOX_REF)return container_open_before?container_open_before(reference,name,owned):0;
    box.opens++;
    if(give(AW_GYM_TOKEN_BASE,1,-1))box.tokens++;
    if(wo.on)wo.opens++;
    snprintf(d,sizeof(d),"token taken (%lu this session)",box.tokens);log_event("open",d);
    AW_UISubtitle(BOX_NAME,"Debug token taken.",2);
    box_renew();
    return 1;
}
static int own_rows(unsigned char *rows,int max){
    unsigned char *r=rows;int32_t at[3]={AW_GYM_BOX_X,AW_GYM_BOX_Y,AW_GYM_BOX_Z};int i,j;
    if(max<1 || !session || !sv.active || strcmp(sv.name,AW_GYM_MAP))return 0;
    memset(r,0,ROW_BYTES);
    r[0]='C';r[1]=0;r[2]=1;r[3]=0;          /* a container that opens, not owned, no lock of the data's own */
    for(i=0;i<4;i++)r[4+i]=(unsigned char)(AW_GYM_BOX_REF>>(8*i));
    /* the row's point, little-endian, in this map's own units (aw_inventory.c never scales an own row; the gym map has
     * no room shift) */
    for(i=0;i<3;i++)for(j=0;j<4;j++)r[8+4*i+j]=(unsigned char)((uint32_t)at[i]>>(8*j));
    memcpy(r+28,BOX_NAME,strlen(BOX_NAME));
    /* a record id in the id field: no measured box (the brush is aimed) */
    memcpy(r+64,AW_GYM_BOX_ID,strlen(AW_GYM_BOX_ID));
    return 1;
}
/* DBG-INTERACT-FIND-LADDER-75 (aw_interact.h): the gym's own things and its box, for the runs of aw_interact.c */
static int busy(void);
#define OWN_ROWS 4                    /* aw_inventory.c FOCUS_OWN_ROWS */
int AW_GymThing(unsigned long reference,const char *id,aw_gym_thing_t *out){
    unsigned char rows[OWN_ROWS*ROW_BYTES];const unsigned char *r;int i,j;
    memset(out,0,sizeof(*out));
    if(!AW_GymActive()){
        if(reference?reference!=AW_GYM_BOX_REF:!id || Q_strcasecmp((char *)id,(char *)AW_GYM_BOX_ID))
            return AW_GYM_THING_NONE;
        Q_strcpy(out->id,(char *)AW_GYM_BOX_ID);return AW_GYM_THING_AWAY;
    }
    if((i=AW_GymRowOf(rows,own_rows(rows,OWN_ROWS),reference,id))<0)return AW_GYM_THING_NONE;
    r=rows+i*ROW_BYTES;
    out->reference=(unsigned long)r[4]|(unsigned long)r[5]<<8|(unsigned long)r[6]<<16|(unsigned long)r[7]<<24;
    for(j=0;j<3;j++)out->at[j]=(int32_t)((uint32_t)r[8+4*j]|(uint32_t)r[9+4*j]<<8|(uint32_t)r[10+4*j]<<16|
                                         (uint32_t)r[11+4*j]<<24);
    memcpy(out->id,r+64,32);
    return busy()?AW_GYM_THING_HELD:AW_GYM_THING_HERE;
}
int AW_GymBoxNow(aw_gym_box_now_t *out){
    char id[64];
    memset(out,0,sizeof(*out));
    if(!AW_GymActive())return 0;
    gym_id(AW_GYM_TOKEN_BASE,id,sizeof(id));
    out->opens=box.opens;out->tokens=box.tokens;out->carried=(long)AW_StateGet(&aw_state,AW_ITEM,id);
    out->lock=box.lock;out->armed=box.armed && box.trap[0];
    return 1;
}

/* ---- the hooks' observers ---- */
static const char *const result_name[]={"impossible","fail","success"};
static void on_try(const aw_security_try_t *x){
    float fmax=0,fcur=AW_CombatPlayerFatigue(&fmax);
    if(wo.on && (wo.world || x->reference==AW_GYM_BOX_REF)){
        wo.tries++;
        if(x->result==AW_SEC_SUCCESS){if(x->probe)wo.disarmed++;else wo.picked++;}
        else if(x->result==AW_SEC_FAIL)wo.failed++;else wo.impossible++;
        if(x->uses_before<=1)wo.used_up++;
    }
    /* GYM-PICK-COPY-SWITCH-UNCHECKED-74: the last column names the copy in the hand, so the reference follows each copy's
     * uses by its name (a copy put away keeps its uses and may come back after others).
     * GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74: the fatigue term and the chance to 9 decimals, the single precision
     * values themselves (a chance of a step above 0, 0.0000019 at a level 20 lock, rolls; 5 decimals showed it as 0) */
    log_line("try,%lu,%.4f,%s,%s,%s,%.4f,%d,%d,%u,%d,%s,%d,%.3f,%.3f,%.3f,%.9f,%.3f,%.3f,%.9f,%d,%s,%lu\n",++log_seq,hours(),
             mode(),x->probe?"probe":"pick",x->tool,x->quality,x->uses_before,x->uses,x->reference,x->level,
             x->trap?x->trap:"",x->cost,x->agility,x->luck,x->security,x->fatigue_term,fcur,fmax,x->chance,x->roll,
             x->result>=0 && x->result<=2?result_name[x->result]:"?",(unsigned long)x->copy);
}
static void on_use(int sk,int use,float scale,int skill_before,float progress_before,int result){
    if(sk<0 || sk>=27)return;
    if(wo.on){wo.uses++;if(result>0)wo.raises++;}
    /* a movement station counts its own skill's uses: Athletics a second of running, Acrobatics a jump (aw_move.c) */
    if(mv.on && ((mv.kind==MV_RUN && sk==AW_LU_ATHLETICS) || (mv.kind==MV_JUMP && sk==AW_LU_ACROBATICS && use==AW_USE_JUMP))){
        mv.uses++;mv.lap_uses++;
        if(mv.kind==MV_JUMP){mv.done++;mv.lap_at=realtime;}
    }
    if(cs.on && sk>=10 && sk<=15 && use==0)cs.uses++;   /* the magic schools' Spellcast_Success (aw_cast.c) */
    if(fl.on && sk==AW_LU_ACROBATICS && use==AW_USE_FALL)fl.uses++;   /* a landing's Acrobatics_Fall (aw_move.c) */
    /* the ring: a hit's weapon skill, a block's Block, a blow's armour or Unarmored (aw_combat.c), all use 0 */
    if(rg.on && use==0 && (sk==AW_SK_BLOCK || sk==AW_SK_MEDIUM || sk==AW_SK_HEAVY || (sk>=AW_SK_BLUNT && sk<=AW_SK_SPEAR) ||
                           sk==AW_SK_UNARMORED || sk==AW_SK_LIGHT || sk==AW_SK_SHORT || sk==AW_SK_MARKSMAN || sk==AW_SK_H2H)){
        rg.uses++;
        /* the shooting line names its shots' Marksman uses apart from the others (a blow of the partner's that was under
         * way when the line began trains the armour it lands on) */
        if(rg.shoot && sk==AW_SK_MARKSMAN)rg.marksman++;
    }
    log_line("skilluse,%lu,%.4f,%s,%d,%d,%.3f,%d,%.6f,%d,%.6f,%d,%d\n",++log_seq,hours(),mode(),sk,use,scale,skill_before,
             progress_before,aw_character.skills[sk],aw_character.progress[sk],result,aw_character.level);
}

/* ---- the station and the aim ---- */
/* the player put at a gym spot (map units), looking along YAW (degrees, 0 = +x) and PITCH (positive looks down); a
 * teleport within the gym: no move, no fall, no skill use */
static void put_player(edict_t *p,float x,float y,float z,float yaw,float pitch){
    p->v.origin[0]=x;p->v.origin[1]=y;p->v.origin[2]=z;
    VectorCopy(p->v.origin,p->v.oldorigin);VectorCopy(vec3_origin,p->v.velocity);
    p->v.angles[0]=pitch;p->v.angles[1]=yaw;p->v.angles[2]=0;
    VectorCopy(p->v.angles,p->v.v_angle);VectorCopy(p->v.angles,cl.viewangles);
    p->v.fixangle=1;SV_LinkEdict(p,false);
}
static void station(edict_t *p){
    float eye=AW_GYM_STATION_Z+p->v.view_ofs[2];
    float dx=(float)(AW_GYM_BOX_X-13)-AW_GYM_STATION_X,dz=eye-(float)AW_GYM_BOX_Z;   /* the box's near face, its middle */
    put_player(p,AW_GYM_STATION_X,AW_GYM_STATION_Y,AW_GYM_STATION_Z,0,(float)(atan2(dz,dx>1?dx:1)*180.0/M_PI));
}
static int at_station(const edict_t *p){
    float dx=p->v.origin[0]-AW_GYM_STATION_X,dy=p->v.origin[1]-AW_GYM_STATION_Y;
    return dx*dx+dy*dy<=STATION_SLACK*STATION_SLACK;
}
static int box_aimed(void){
    unsigned reference=0;
    return AW_InventoryAimedContainer(&reference,NULL,NULL,0,NULL,NULL,NULL) && reference==AW_GYM_BOX_REF;
}
/* the tool of the step in the right hand: worn already, else the next gym copy put on (the game's equip rule) */
static int tool_ready(const char *base){
    aw_inventory_item_t it;char id[64];
    gym_id(base,id,sizeof(id));
    if(!strcmp(aw_state.inventory.equipped[AW_SLOT_RIGHT],id))return 1;
    if(AW_StateGet(&aw_state,AW_ITEM,id)<1 || !AW_InventoryRead(id,&it))return 0;
    gear_remember();
    AW_CombatEquipmentStore();AW_InventoryEquip(&aw_state,&it);AW_CombatEquipmentChanged();
    return !strcmp(aw_state.inventory.equipped[AW_SLOT_RIGHT],id);
}

/* ---- spawning (GYM-SPAWN-ANY-ACTOR-73): any person or creature of the build at the ring, through dbg spawn's own path
 * (aw_dbgspawn.c's list box or a record id; aw_mwhost.c AW_MwscriptSpawn: the record as the game makes it, its stats,
 * behaviour and carried items), with its script off in the gym (aw_spawn_seen): a script would act on the quests, the
 * globals and the journal the player takes back. dbg spawn typed in the gym goes the same way. The spawned ones go when
 * the player leaves by dbg gym leave (dbg despawn all, while still in the gym); any other way out leaves the gym's map
 * and them with it. ---- */
static unsigned long spawned_here;
/* a number rounded to a whole one for the event lines, held within a billion: printed with %ld, so the line's length
 * is known to the compiler (a %f of any double could be 300 characters) and no float printing is linked for it */
static long whole(double v){return v>=1e9?1000000000L:v<=-1e9?-1000000000L:(long)(v<0?v-.5:v+.5);}
static int spawn_seen(const char *id,uint32_t key,edict_t *e,int full){
    char d[160];
    if(!AW_GymActive())return 1;                         /* outside the gym: dbg spawn as ever */
    spawned_here++;
    if(e){partner_num=NUM_FOR_EDICT(e);snprintf(partner_id,sizeof(partner_id),"%.39s",id);}   /* the ring's partner */
    snprintf(d,sizeof(d),"%s ref %lu, %s, script off, health %ld",id,(unsigned long)key,full?"as the game makes it":
             "its model only",whole(e?AW_ActorHealth(e):0.0f));
    log_event("spawn",d);log_flush();
    return 0;
}
static void spawn_command(int argc){
    edict_t *p=player();
    if(!AW_GymActive() || !p){Con_Printf("Gym: dbg gym spawn works in the gym (dbg gym first).\n");return;}
    put_player(p,AW_GYM_RING_X,AW_GYM_RING_Y,AW_GYM_RING_Z,0,0);
    Con_Printf("Gym: at the ring; the one you spawn stands before you, its script off.\n");
    AW_SpawnCommand(argc>=3?Cmd_Argv(2):NULL,argc>=4?Cmd_Argv(3):NULL);
}
/* the gym's spawned ones out while the player is still in the gym (dbg gym leave) */
static void spawned_out(void){
    if(!spawned_here || !AW_GymActive())return;
    AW_MwscriptDespawnAll();
    log_event("despawn","the spawned ones taken away on leaving");
    spawned_here=0;partner_num=0;partner_id[0]=0;
}

/* one station at a time: a workout, the run or the jumps, the casting, the ring or the falls */
static int busy(void){return wo.on || mv.on || cs.on || rg.on || fl.on;}

/* ---- the movement stations (STATS-GYM-73): the run lane trains Athletics, the jump spot Acrobatics, through the
 * game's own movement (aw_move.c: a use per second of running on the ground, a use per jump). The run holds the forward
 * key (+forward, as the key does) and the game's forced run (aw_move_force_run, a script's ForceRun) to the end line,
 * then recalls the player to the start: a teleport, logged as "return", which trains nothing; nobody walks back. The jump
 * holds the game's forced jump (aw_move_force_jump, a script's ForceJump). Both forced flags are given back as they
 * were at the end. Logged: the start, each lap and return, the end with its uses and time, the state at both ends. ---- */
static void move_end(const char *why){
    char d[160];long t;
    if(!mv.on)return;
    if(mv.kind==MV_RUN){Cbuf_AddText("-forward\n");aw_move_force_run=mv.force_run;}
    else aw_move_force_jump=mv.force_jump;
    t=whole((realtime-mv.started)*10);if(t<0)t=0;              /* tenths of a second */
    snprintf(d,sizeof(d),"%s, %d of %d %s, %lu skill uses, %ld.%ld s (%s)",mv.kind==MV_RUN?"run":"jump",mv.done,mv.want,
             mv.kind==MV_RUN?"laps":"jumps",mv.uses,t/10,t%10,why);
    log_event("move end",d);state_row(mv.kind==MV_RUN?"run end":"jump end");log_flush();
    Con_Printf("Gym: %s.\n",d);
    mv.on=0;arm();
}
static void move_start(int kind,int want){
    edict_t *p=player();char d[64];
    if(!AW_GymActive() || !p){Con_Printf("Gym: the movement stations are in the gym (dbg gym first).\n");return;}
    if(busy()){Con_Printf("Gym: a station runs (dbg gym stop).\n");return;}
    memset(&mv,0,sizeof(mv));
    mv.on=1;mv.kind=kind;mv.want=want<1?1:want>1000?1000:want;mv.started=mv.lap_at=mv.moved_at=realtime;
    if(kind==MV_RUN){
        put_player(p,AW_GYM_RUN_START_X,AW_GYM_RUN_Y,AW_GYM_STATION_Z,0,0);mv.last_x=p->v.origin[0];
        mv.force_run=aw_move_force_run;aw_move_force_run=1;Cbuf_AddText("+forward\n");
    }else{
        put_player(p,AW_GYM_JUMP_X,AW_GYM_JUMP_Y,AW_GYM_STATION_Z,0,0);
        mv.force_jump=aw_move_force_jump;aw_move_force_jump=1;
    }
    snprintf(d,sizeof(d),"%s %d",kind==MV_RUN?"run laps":"jumps",mv.want);
    log_event("move start",d);state_row(kind==MV_RUN?"run start":"jump start");log_flush();
    arm();
    Con_Printf("Gym: %s; dbg gym stop ends it.\n",kind==MV_RUN?"running the lane, recalled to its start at the end line":
               "jumping in place");
}
static void move_frame(void){
    edict_t *p=player();char d[96];long t;
    if(!p || !AW_GymActive()){move_end("out of the gym");return;}
    if(mv.kind==MV_JUMP){
        if(mv.done>=mv.want)move_end("done");
        else if(realtime-mv.lap_at>5)move_end("no jump for 5 s");
        return;
    }
    if(p->v.origin[0]>=AW_GYM_RUN_END_X){
        mv.done++;
        t=whole((realtime-mv.lap_at)*100);if(t<0)t=0;          /* hundredths of a second */
        snprintf(d,sizeof(d),"lap %d: %ld.%02ld s, %lu Athletics uses",mv.done,t/100,t%100,mv.lap_uses);
        log_event("lap",d);
        if(mv.done>=mv.want){move_end("done");return;}
        put_player(p,AW_GYM_RUN_START_X,AW_GYM_RUN_Y,AW_GYM_STATION_Z,0,0);
        log_event("return","recalled to the lane's start: a teleport, no skill use");
        mv.lap_uses=0;mv.lap_at=mv.moved_at=realtime;mv.last_x=p->v.origin[0];
        return;
    }
    if(p->v.origin[0]>mv.last_x+1){mv.last_x=p->v.origin[0];mv.moved_at=realtime;}
    else if(realtime-mv.moved_at>3)move_end("no way forward for 3 s");
}

/* ---- the casting station (STATS-GYM-73): the magic schools trained by casting, through the game's own cast (dbg cast
 * now: the selected spell, its refusals, its roll at the release, its Spellcast_Success skill use; aw_cast.c). Each roll
 * is a cast row of the log (aw_cast_seen, before the skill use). When the magicka runs short it comes back the game's
 * way: dbg rest (sleep, 8 hours) by default, or a gym copy of the named potion drunk through dbg consume (the inventory
 * window's Use). One cast at a time: the next waits until the roll was seen and the cast's own lock is over. ---- */
#define CAST_GAP 1.0f                 /* game seconds from a roll to the next cast: over aw_cast.c CAST_SECONDS (.8) */
#define CAST_WAIT 3.0f                /* game seconds a cast may take to roll before it counts as a stall */
static void cast_end(const char *why){
    char d[160];
    if(!cs.on)return;
    snprintf(d,sizeof(d),"cast, %d of %d tries, %d succeeded, %lu skill uses, %d restores (%s)",cs.tries,cs.want,cs.ok,
             cs.uses,cs.restores,why);
    log_event("cast end",d);state_row("cast end");log_flush();
    Con_Printf("Gym: %s.\n",d);
    cs.on=0;arm();
}
static void on_cast(int school,int school_skill,const char *name,int cost,float chance,int roll,int ok,float magicka){
    char n[32];int i;
    for(i=0;name && name[i] && i<(int)sizeof(n)-1;i++)n[i]=name[i]==',' || (unsigned char)name[i]<32?' ':name[i];
    n[i]=0;
    log_line("cast,%lu,%.4f,%s,%d,%d,%s,%d,%.5f,%d,%s,%.1f\n",++log_seq,hours(),mode(),school,school_skill,n,cost,chance,roll,
             ok?"success":"fail",magicka);
    if(cs.on && cs.step==CS_TRY){cs.tries++;cs.ok+=ok!=0;cs.step=CS_READY;cs.until=sv.time+CAST_GAP;cs.stalls=0;}
}
static void cast_start(int want,char *how,char *potion){
    edict_t *p=player();char d[128];float s;
    if(!AW_GymActive() || !p){Con_Printf("Gym: the casting station is in the gym (dbg gym first).\n");return;}
    if(busy()){Con_Printf("Gym: a station runs (dbg gym stop).\n");return;}
    if((s=AW_CastMagickaShort())<=AW_CAST_NO_SPELL+1){
        Con_Printf("Gym: no spell selected (the magic window, or dbg cast spell N).\n");return;}
    if(how && Q_strcasecmp(how,"rest") && (Q_strcasecmp(how,"potion") || !potion || !*potion)){
        Con_Printf("Usage: dbg gym cast TRIES [rest | potion ID]\n");return;}
    if(how && !Q_strcasecmp(how,"potion") && strlen(potion)>=sizeof(cs.potion)){
        Con_Printf("Gym: no item of the game has an id that long.\n");return;}
    memset(&cs,0,sizeof(cs));
    cs.on=1;cs.want=want<1?1:want>1000?1000:want;cs.rest=!how || !Q_strcasecmp(how,"rest");cs.until=sv.time;
    if(!cs.rest)snprintf(cs.potion,sizeof(cs.potion),"%s",potion);
    put_player(p,AW_GYM_CAST_X,AW_GYM_CAST_Y,AW_GYM_STATION_Z,0,0);
    snprintf(d,sizeof(d),"%d tries, magicka back by %s%s",cs.want,cs.rest?"resting":"the potion ",cs.rest?"":cs.potion);
    log_event("cast start",d);state_row("cast start");log_flush();
    arm();
    Con_Printf("Gym: casting the selected spell, %s; dbg gym stop ends it.\n",d);
}
static void cast_frame(void){
    char line[96];float s;
    if(!player() || !AW_GymActive()){cast_end("out of the gym");return;}
    if(cs.step==CS_TRY){
        if(sv.time>cs.until){if(++cs.stalls>=3)cast_end("no cast went off three times running");else cs.step=CS_READY;}
        return;
    }
    s=AW_CastMagickaShort();
    if(cs.step==CS_MAGICKA){
        if(s<=0){cs.step=CS_READY;cs.until=sv.time+CAST_GAP;}
        else if(sv.time>cs.until)cast_end("the magicka did not come back");
        return;
    }
    if(cs.tries>=cs.want){cast_end("done");return;}
    if(sv.time<cs.until)return;
    if(s<=AW_CAST_NO_SPELL+1){cast_end("no spell selected");return;}
    if(s>0){                                 /* the magicka back the game's way, then the next cast */
        if(cs.restores>=cs.want){cast_end("too many restores");return;}
        if(cs.rest)snprintf(line,sizeof(line),"aw_rest_hours 8\n");
        else{
            if(!give(cs.potion,1,-1)){cast_end("the potion is not an item of this game");return;}
            snprintf(line,sizeof(line),"aw_consume %s%s\n",AW_GYM_ITEM_PREFIX,cs.potion);
        }
        Cbuf_AddText(line);
        line[strlen(line)-1]=0;log_event("restore",line);
        cs.restores++;cs.step=CS_MAGICKA;cs.until=sv.time+(cs.rest?60:20);
        return;
    }
    Cbuf_AddText("aw_magicfx now\n");        /* dbg cast now: the selected spell, as the attack key with magic ready */
    cs.step=CS_TRY;cs.until=sv.time+CAST_WAIT;
}

/* ---- the sparring ring (STATS-GYM-73): the player and the partner spawned at the ring (dbg gym spawn ID) stand in
 * place facing each other, the partner's own choices off (aw_combat.c aw_combat_ring: no chase, flee, spell or shot), each
 * with its role a blow: strike, the player strikes and the partner holds (the weapon's skill or Hand-to-hand; the
 * partner blocks by the game's own roll when it carries a shield); take, the partner strikes and the player holds (the
 * armour skill of the piece struck, Unarmored for an empty slot); block, the partner strikes and the player holds the
 * block with a shield and a one-handed weapon (Block). Everything else is the game's: the hit chance, the damage, the
 * fatigue blows of the fists and the knockdown, the block chance, the armour's share and wear. The player's blows go
 * through the attack key as in play (+attack held to the blow, as dbg npcattack); each blow is a blow row of the log
 * (aw_combat_blow_seen, before its skill use). A partner knocked out or worn under a quarter of its health is put back
 * between blows by a new one of the same id (logged), never healed in the middle of a blow; the station ends when the
 * player's health falls under a third, or the partner stops striking. The partner's fight ends with the station. ---- */
#define GYM_RING_HOLD 1               /* aw_combat.c RING_HOLD */
#define GYM_RING_STRIKE 2             /* aw_combat.c RING_STRIKE */
#define RING_GAP 0.5f                 /* seconds from the player's blow to his next press of the attack key */
#define RING_WAIT 4.0f                /* seconds a press, or the partner's next blow, may take before it is a stall */
#define RING_SAFE 3                   /* the station ends when the player's health falls under a third of its maximum */
#define RING_WORN 4                   /* the partner is put back under a quarter of its health */
static const char *const ring_word[4]={"none","strike","take","block"};
/* the spar (GYM-MENU-SPAR-PICKER-75) holds nobody: 0, the partner's own choices, as in play */
static int ring_role(edict_t *e){
    return rg.on && !rg.spar && rg.partner && e && NUM_FOR_EDICT(e)==rg.partner?
           (rg.role==RG_STRIKE?GYM_RING_HOLD:GYM_RING_STRIKE):0;
}
/* the partner: the last one spawned in the gym, while its entity still holds it */
static edict_t *partner(void){
    edict_t *e;eval_t *v;
    if(partner_num<=0 || partner_num>=sv.num_edicts || !partner_id[0])return NULL;
    e=EDICT_NUM(partner_num);
    if(e->free || !(v=GetEdictFieldValue(e,"aw_source_id")) || !v->string || Q_strcasecmp(pr_strings+v->string,partner_id))
        return NULL;
    return e;
}
/* both at the ring, facing each other: the player at its spot looking along +x, the partner the spawn distance ahead */
static void ring_place(edict_t *p,edict_t *e){
    put_player(p,AW_GYM_RING_X,AW_GYM_RING_Y,AW_GYM_RING_Z,0,0);
    e->v.origin[0]=AW_GYM_RING_X+AW_GYM_RING_AHEAD;e->v.origin[1]=AW_GYM_RING_Y;
    VectorCopy(e->v.origin,e->v.oldorigin);VectorCopy(vec3_origin,e->v.velocity);
    e->v.angles[0]=e->v.angles[2]=0;e->v.angles[1]=180;SV_LinkEdict(e,false);
}
/* GYM-RING-AIM-CENTRE-MASS-74 (the maintainer's rule: aim for the centre of mass by default, the direction AND the tilt;
 * the automated fight does, aw_fight.c aim_point): while the ring runs the view is kept on the partner's chest or body
 * middle every frame by the view follow (aw_aim follow, aw_aimat.c), turned and tilted down to a low creature. Before,
 * the ring left the view level along +x and a mudcrab 30 units ahead was under the crosshair's line. ON 0: the follow
 * off. A record id that could end the command (a ';', a quote, a line end) is not followed. */
static void ring_aim(int on){
    char c[80];
    if(!on){Cbuf_AddText("aw_aim follow off\n");return;}
    if(!partner_id[0] || strpbrk(partner_id,";\"\n\r"))return;
    snprintf(c,sizeof(c),"aw_aim follow %s\n",partner_id);Cbuf_AddText(c);
}
/* the partner in its fight slot, against the player (its sheet as the game's fights read it); 0 with WHY */
static int ring_engage(edict_t *e,char *why,int size){
    aw_fighter_t sheet;const aw_fighter_t *f=AW_CombatFighter(e);
    if(!f){
        if(!AW_CombatActorLoad(partner_id,&sheet)){snprintf(why,size,"no combat sheet for %s",partner_id);return 0;}
        AW_CombatEngageCause("the stats gym's ring");
        if(!AW_CombatEngage(e,&sheet,NULL) || !(f=AW_CombatFighter(e))){snprintf(why,size,"its fight did not start");return 0;}
    }
    if(rg.role!=RG_STRIKE && (AW_CombatCannotFight(f,AW_ActorStationary(e)) || AW_COMBAT_RANGED(f->weapon))){
        snprintf(why,size,"it strikes no blow in reach (no attack, or a bow or a thrown weapon)");return 0;}
    return 1;
}
static void ring_end(const char *why){
    edict_t *e=partner();char d[256];
    if(!rg.on)return;
    if(rg.spar){spar_end(why);return;}                   /* the spar's own end (GYM-MENU-SPAR-PICKER-75) */
    if(rg.pressed)Cbuf_AddText("-attack\n");
    if(rg.guard)Cbuf_AddText("-aw_alt\n");
    rg.on=0;arm();                                       /* its own choices back, then its fight ends */
    ring_aim(0);
    if(e && rg.partner && NUM_FOR_EDICT(e)==rg.partner)AW_CombatActorEnd(e);
    if(rg.shoot)                                         /* the shooting line: shots, their hits, misses and stops */
        snprintf(d,sizeof(d),"shoot, %d of %d shots, %d hits, %d missed, %d stopped short, %d lost, %lu Marksman uses, "
                 "%lu other skill uses, %d partner resets (%s)",rg.blows,rg.want,rg.hits,rg.misses,rg.strays,rg.lost,
                 rg.marksman,rg.uses-rg.marksman,rg.resets,why);
    else snprintf(d,sizeof(d),"%s, %d of %d blows, %d hits, %d blocked, %d missed, %lu skill uses, %d partner resets (%s)",
             ring_word[rg.role&3],rg.blows,rg.want,rg.hits,rg.blocks,rg.misses,rg.uses,rg.resets,why);
    log_event("ring end",d);state_row("ring end");log_flush();
    Con_Printf("Gym: %s.\n",d);
}
/* a new one of the partner's id in the old one's place: the spawned ones taken away, then the spawn ahead of the player
 * at the ring (spawn_seen names it; aw_mwhost.c AW_MwscriptSpawn has placed it, its id field set, when this returns) */
static void partner_anew(void){
    char id[40];
    memcpy(id,partner_id,sizeof(id));
    AW_MwscriptDespawnAll();
    AW_SpawnCommand(id,NULL);
}
/* a partner knocked out or worn out: a new one of the same id in its place, between blows */
static void ring_reset(const char *why,const aw_fighter_t *f){
    edict_t *e=partner();char d[192];
    snprintf(d,sizeof(d),"%s %s at health %ld of %ld, fatigue %ld: a new one in its place",partner_id,why,whole(f->health),
             whole(f->health_max),whole(f->fatigue));
    log_event("partner reset",d);log_flush();
    if(++rg.resets>20){ring_end("twenty partner resets");return;}
    if(e)AW_CombatActorEnd(e);
    rg.partner=0;rg.until=realtime+3;
    partner_anew();
}
static void ring_start(int role,int want,int shoot){
    edict_t *p=player(),*e=partner();aw_fighter_t me;const aw_fighter_t *f;char d[192],why[96];
    if(!AW_GymActive() || !p){Con_Printf("Gym: the ring is in the gym (dbg gym first).\n");return;}
    if(busy()){Con_Printf("Gym: a station runs (dbg gym stop).\n");return;}
    if(!e){Con_Printf("Gym: no partner at the ring: dbg gym spawn ID first (a person or a creature).\n");return;}
    AW_CombatPlayerSheet(&me);
    if(role==RG_BLOCK && (!me.shield || AW_TWO_HANDED(me.weapon))){
        Con_Printf("Gym: the block needs a shield and a one-handed weapon equipped (dbg gym kits).\n");return;}
    /* GYM-RING-DEAD-PARTNER-74: a partner the last station's last blow or shot killed lies dead at the ring (that station
     * ended on its count, before the put-back a kill gets between blows), and a fight never starts with a dead record
     * (aw_combat.c AW_CombatEngage), so the next station refused it ("its fight did not start"). A new one of the same
     * id takes its place first, logged as the put-back between blows is. */
    if(AW_ActorIsDead(e)){
        snprintf(d,sizeof(d),"%s dead at the station's start: a new one in its place",partner_id);
        log_event("partner reset",d);log_flush();
        partner_anew();
        if(!(e=partner()) || AW_ActorIsDead(e)){
            Con_Printf("Gym: the partner %s lies dead and no new one stands in its place (dbg gym spawn %s).\n",partner_id,
                       partner_id);return;}
    }
    memset(&rg,0,sizeof(rg));
    rg.role=role;rg.want=want<1?1:want>1000?1000:want;rg.partner=NUM_FOR_EDICT(e);rg.shoot=shoot!=0;
    if(!ring_engage(e,why,sizeof(why))){Con_Printf("Gym: the partner %s: %s.\n",partner_id,why);memset(&rg,0,sizeof(rg));return;}
    f=AW_CombatFighter(e);
    rg.on=1;rg.until=realtime+1;rg.blow_at=realtime;
    ring_place(p,e);ring_aim(1);
    if(role==RG_STRIKE)Cbuf_AddText(me.weapon?"aw_ready weapon\n":"aw_ready fists\n");   /* dbg ready */
    if(role==RG_BLOCK){
        Cbuf_AddText("aw_ready weapon\n");
        if(Cvar_VariableValue("aw_combat_block")){Cbuf_AddText("+aw_alt\n");rg.guard=1;}   /* the held block, when it is on */
    }
    snprintf(d,sizeof(d),"%s %d, partner %s at health %ld of %ld, fatigue %ld",rg.shoot?"shoot":ring_word[role&3],rg.want,
             partner_id,whole(f->health),whole(f->health_max),whole(f->fatigue));
    log_event("ring start",d);state_row("ring start");log_flush();
    arm();
    Con_Printf("Gym: the ring, %s; dbg gym stop ends it.%s\n",d,role==RG_TAKE && me.shield && !AW_TWO_HANDED(me.weapon)?
               " A shield with a one-handed weapon blocks as ever (Block trains too).":"");
}
static void ring_frame(void){
    edict_t *p=player(),*e=partner();const aw_fighter_t *f=NULL;char why[96];
    if(rg.spar){spar_frame();return;}                    /* the spar's own frame (GYM-MENU-SPAR-PICKER-75) */
    if(!p || !AW_GymActive()){ring_end("out of the gym");return;}
    if(rg.blows>=rg.want){ring_end("done");return;}
    if(aw_character.valid && p->v.health*RING_SAFE<aw_character.maximum[0]){
        ring_end("your health fell under a third: rest (dbg rest), then go on");return;}
    if(!rg.partner){                                     /* a partner put back: the new one, once it stands */
        if(!e){if(realtime>rg.until)ring_end("no partner came back");return;}
        rg.partner=NUM_FOR_EDICT(e);
        if(!ring_engage(e,why,sizeof(why))){ring_end(why);return;}
        ring_place(p,e);ring_aim(1);rg.until=realtime+1;rg.blow_at=realtime;
        return;
    }
    if(!e || NUM_FOR_EDICT(e)!=rg.partner || !(f=AW_CombatFighter(e))){ring_end("the partner is gone");return;}
    /* GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74: a partner the player's blow killed is put back as a worn one is, so the
     * strike count is reached against a partner one blow can kill (a mudcrab under a long blade or the werewolf's claws);
     * in take and block the player strikes no blow, and a death there still ends the station */
    if(f->dead){if(rg.role==RG_STRIKE){ring_reset("killed",f);return;}ring_end("the partner died");return;}
    if(f->knocked==2 || f->health*RING_WORN<f->health_max){ring_reset(f->knocked==2?"knocked out":"worn out",f);return;}
    if(f->knocked){rg.blow_at=realtime;return;}          /* down: its own getting up, no blow meanwhile */
    if(rg.role==RG_STRIKE){
        /* GYM-MARKSMAN-STATION-74: a shot loosed waits for its end (a roll on an actor, or a stop: on_shot); three shots
         * running that ended without a roll on the partner, or never ended, end the station (here, never inside the
         * game's shot) */
        if(rg.shoot && rg.stalls>=3){ring_end("three shots running without a roll on the partner (the aim, or out of rounds)");return;}
        if(rg.flying){
            if(realtime-rg.flying_at>RING_WAIT){
                rg.flying=0;rg.lost++;rg.stalls++;rg.until=realtime+RING_GAP;
                log_event("ring stall","a shot loosed and never ended (cleared in flight)");
            }
            return;
        }
        if(rg.pressed){
            if(realtime-rg.pressed_at>RING_WAIT){
                Cbuf_AddText("-attack\n");rg.pressed=0;rg.until=realtime+RING_GAP;
                log_event("ring stall",rg.shoot?"a press of the attack key and no shot (no round for the weapon in hand, "
                          "or the hands not ready)":"a press of the attack key and no blow (out of reach, or the hands not ready)");
                if(++rg.stalls>=3)ring_end(rg.shoot?"three presses without a shot":"three presses without a blow");
            }
            return;
        }
        if(realtime<rg.until)return;
        {eval_t *v=GetEdictFieldValue(p,"aw_hand_state");
         if(!v || (int)v->_float!=2){if(realtime-rg.blow_at>2*RING_WAIT)ring_end("the hands are not ready (dbg ready)");return;}}
        Cbuf_AddText("+attack\n");rg.pressed=1;rg.pressed_at=realtime;   /* held to the blow: the swing's full strength */
        return;
    }
    if(realtime-rg.blow_at>2*RING_WAIT){
        log_event("ring stall","no blow of the partner");rg.blow_at=realtime;
        if(++rg.stalls>=3)ring_end("the partner struck no blow three times running");
    }
}
/* every melee blow between the player and an actor (aw_combat.c, before its skill use): a blow row of the log; the ring
 * counts its own (the player's on the partner in the strike role, the partner's on the player otherwise) */
static void csv_word(const char *in,char *out,int size){
    int i;
    for(i=0;in && in[i] && i<size-1;i++)out[i]=in[i]==',' || (unsigned char)in[i]<32?' ':in[i];
    out[i]=0;
}
static void on_blow(edict_t *ae,edict_t *ve,int attack,const aw_swing_t *out,const aw_fighter_t *a,const aw_fighter_t *v){
    static const char *const outcome[4]={"miss","blocked","fatigue","health"};
    edict_t *p=player();char an[32],vn[32];int by_you=ae==p,ours;
    csv_word(by_you?"you":a->id,an,sizeof(an));csv_word(ve==p?"you":v->id,vn,sizeof(vn));
    log_line("blow,%lu,%.4f,%s,%s,%s,%d,%d,%.3f,%d,%d,%d,%d,%s,%.3f,%d,%d,%d,%d,%.1f,%.1f\n",++log_seq,hours(),mode(),an,vn,
             attack,a->weapon?a->weapon_skill:a->creature==1?-1:AW_SK_H2H,out->strength,out->chance,out->roll,
             out->block_chance,out->blocked_roll,out->outcome>=0 && out->outcome<=3?outcome[out->outcome]:"?",out->damage,
             out->critical,out->knockdown,out->no_effect,v->shield,v->health,v->fatigue);
    if(!rg.on || !rg.partner)return;
    if(rg.spar){                                         /* the spar's blows each way, the round's and in all */
        if(by_you && NUM_FOR_EDICT(ve)==rg.partner){rg.blows++;rg.round_blows++;}
        else if(ve==p && NUM_FOR_EDICT(ae)==rg.partner){rg.taken++;rg.round_taken++;}
        return;
    }
    ours=rg.role==RG_STRIKE?by_you && NUM_FOR_EDICT(ve)==rg.partner:ve==p && NUM_FOR_EDICT(ae)==rg.partner;
    if(!ours)return;
    rg.blows++;rg.blow_at=realtime;rg.stalls=0;
    if(out->outcome==AW_HIT_MISS)rg.misses++;else if(out->outcome==AW_HIT_BLOCKED)rg.blocks++;else rg.hits++;
    if(by_you){Cbuf_AddText("-attack\n");rg.pressed=0;rg.until=realtime+RING_GAP;}
}
/* GYM-SEED-RANDOM-75: every fight's seed (aw_combat.c aw_combat_encounter_seen, once the encounter's seed is set): a
 * "fight seed" event row of the log, the seed, the game's count of encounters and where the seed came from. A drawn seed
 * (an unseeded run, dbg gym seed random, or no seed command at all) is named on the console too, so the session's own
 * log holds it beside the csv: any one fight of such a run replays with dbg combat seed SEED. */
static void on_encounter(unsigned long seed,unsigned long encounter,int source){
    static const char *const from[3]={"drawn","aw_combat_seed","recorder"};
    const char *f=source>=0 && source<=2?from[source]:"?";
    char d[96];
    snprintf(d,sizeof(d),"%lu; encounter %lu; %s",seed,encounter,f);log_event("fight seed",d);log_flush();
    if(session && source==0)Con_Printf("Gym: fight seed %lu (encounter %lu, drawn; dbg combat seed %lu replays it).\n",
                                       seed,encounter,seed);
}
/* GYM-MARKSMAN-STATION-74: every shot of the player (aw_combat.c aw_combat_shot_seen): a shot row of the log when it is
 * loosed, when its hit is rolled on an actor (before its skill use) and when it stops without a roll; the shooting line
 * lets the attack key go at the release and counts the shot at its end. The weapon's skill as the use names it (aw_combat.c
 * player_shot_hit: the weapon's, Marksman without one). Nothing here ends a station: this runs inside the game's shot. */
static void on_shot(edict_t *p,edict_t *t,int event,float strength,const aw_swing_t *out,const aw_fighter_t *a,
                    const aw_fighter_t *v){
    static const char *const outcome[4]={"miss","blocked","fatigue","health"};
    static const char *const what[3]={"loosed","rolled","stopped"};
    char tn[32];
    (void)p;
    if(event<0 || event>2)return;
    if(event==1)csv_word(v?v->id:"?",tn,sizeof(tn));
    else csv_word(event==0?"-":!t?"none":t==sv.edicts?"world":t->v.classname?pr_strings+t->v.classname:"?",tn,sizeof(tn));
    log_line("shot,%lu,%.4f,%s,%s,%d,%d,%.3f,%s,%d,%d,%s,%.3f,%d,%d,%.1f,%.1f\n",++log_seq,hours(),mode(),what[event],
             a?a->weapon:-1,a?(a->weapon?a->weapon_skill:AW_SK_MARKSMAN):-1,strength,tn,out?out->chance:-1,out?out->roll:-1,
             !out?"-":out->outcome>=0 && out->outcome<=3?outcome[out->outcome]:"?",out?out->damage:0.0f,
             out?out->critical:0,out?out->no_effect:0,v?v->health:-1.0f,v?v->fatigue:-1.0f);
    if(!rg.on || !rg.shoot)return;
    if(event==0){                                        /* loosed: the key let go, as the player lets the draw go */
        if(rg.pressed){Cbuf_AddText("-attack\n");rg.pressed=0;}
        rg.flying=1;rg.flying_at=realtime;return;
    }
    if(!rg.flying)return;                                /* a shot loosed before the station */
    rg.flying=0;rg.until=realtime+RING_GAP;
    /* a roll on an actor is a shot of the line (the partner: the gym holds no other actor); a stop is not */
    if(event!=1){rg.strays++;rg.stalls++;log_event("ring stall","a shot stopped short of the partner");return;}
    rg.blows++;rg.blow_at=realtime;rg.stalls=0;
    if(out->outcome==AW_HIT_MISS)rg.misses++;else if(out->outcome==AW_HIT_BLOCKED)rg.blocks++;else rg.hits++;
}

/* ---- the shooting line (GYM-MARKSMAN-STATION-74, STATS-GYM-73; dbg gym shoot [SHOTS] [bow|crossbow|thrown]): Marksman by
 * the player's own shots at the ring's partner, held in place as in the strike role (it is the strike ring with shots:
 * the partner holds, the player's attack key is pressed and held to the release, as the original draws and lets go).
 * Everything else is the game's (aw_combat.c player_shoot and player_shot_hit; OpenMW 0.53 combat.cpp projectileHit
 * 224-276): the round spent, the flight, the hit chance by Marksman, the weapon's and the round's damage by the draw,
 * armour, the Marksman use on a hit only (one of no effect too), a miss and a shot that strikes no actor training none.
 * BOW, CROSSBOW or THROWN puts the marksman kit's gym copy of that weapon on (dbg gym give marksman gave it) by the
 * game's own equip rule, a bow's arrows or a crossbow's bolts with it; no word: the weapon in hand. ---- */
static char *const shoot_kind[3]={"bow","crossbow","thrown"};
/* the marksman kit's WEAPON (10 bow, 11 crossbow, 12 thrown) and its ammunition worn; NULL, or why not */
static const char *shoot_wear(int weapon,sounds_t *snd){
    aw_gym_kit_t mk;kit_row_t rows[KIT_ROWS];int i,j=0,n,ammo=AW_GymKitAmmo(weapon);char id[64];const char *why;
    memset(&mk,0,sizeof(mk));mk.skill=AW_SK_MARKSMAN;mk.source=AW_GK_WEAPONS;   /* the marksman kit's rule */
    if((n=kit_weapons(&mk,rows,KIT_ROWS))<0)return "the weapon kit is unreadable";
    for(i=0;i<n && rows[i].weapon!=weapon;i++);
    if(ammo)for(j=0;j<n && rows[j].weapon!=ammo;j++);
    if(i==n || (ammo && j==n))return "the weapon kit has none";
    gym_id(rows[i].id,id,sizeof(id));
    if(AW_StateGet(&aw_state,AW_ITEM,id)<1)return "not carried (dbg gym give marksman first)";
    if((why=wear(rows[i].id,snd)))return why;
    if(!ammo)return NULL;
    gym_id(rows[j].id,id,sizeof(id));
    if(AW_StateGet(&aw_state,AW_ITEM,id)<1)return "its rounds are not carried (dbg gym give marksman)";
    return wear(rows[j].id,snd);
}
/* GYM-SHOOT-RANGED-WEAPON-UNSEEN-74: the right hand's bow (10), crossbow (11) or thrown weapon (12) by the game's own
 * test, the one its attack key asks before it shoots (aw_combat.c player_strike: aw_combat_player_ranged, the
 * inventory's right hand), and that item for its kind; 0 when the right hand holds none. Before, the station read the
 * fight's sheet, which held melee weapons only, and refused every ranged weapon in hand. */
static int shoot_hand(void){
    aw_inventory_item_t it;
    if(!aw_combat_player_ranged || !aw_combat_player_ranged() || !AW_InventoryEquippedItem(AW_SLOT_RIGHT,&it) ||
       it.category!=AW_INV_WEAPON || !AW_INV_RANGED(it.weapon))return 0;
    return it.weapon;
}
static void shoot_start(int want,char *kind){
    edict_t *p=player();sounds_t snd;unsigned char chop[2];int k,hand,enchanted=0,count=0;const char *why;
    if(!AW_GymActive() || !p){Con_Printf("Gym: the shooting is at the ring in the gym (dbg gym first).\n");return;}
    if(busy()){Con_Printf("Gym: a station runs (dbg gym stop).\n");return;}
    if(!partner()){Con_Printf("Gym: no target at the ring: dbg gym spawn ID first (a person or a creature).\n");return;}
    if(kind){
        for(k=0;k<3 && Q_strcasecmp(kind,shoot_kind[k]);k++);
        if(k==3){Con_Printf("Usage: dbg gym shoot [SHOTS] [bow|crossbow|thrown]\n");return;}
        memset(&snd,0,sizeof(snd));
        gear_remember();AW_CombatEquipmentStore();
        why=shoot_wear(10+k,&snd);
        AW_CombatEquipmentChanged();sounds_play(&snd);
        if(why){Con_Printf("Gym: the marksman kit's %s: %s.\n",shoot_kind[k],why);return;}
    }
    if(!(hand=shoot_hand())){
        Con_Printf("Gym: no bow, crossbow or thrown weapon in hand (dbg gym give marksman, then dbg gym shoot SHOTS bow).\n");
        return;}
    if(!aw_combat_player_round || !aw_combat_player_round(chop,&enchanted,&count) || count<1){
        Con_Printf("Gym: no round for the %s in hand (dbg gym give marksman).\n",shoot_kind[hand-10]);return;}
    ring_start(RG_STRIKE,want,1);
}

/* ---- the spar (GYM-MENU-SPAR-PICKER-75; dbg gym spar [ID] [SECONDS] [rounds R] [death], docs/STATS_GYM.md "Sparring"):
 * a free fight at the ring between the player and one person or creature, both moving and fighting as in play: nobody
 * held (ring_role gives 0, the partner's own choices), no key pressed for the player, the game's own combat with its
 * rolls on the fight's seed (dbg gym seed). One hostile by the on-sight rule (the one dbg spawn's Hostile button shows,
 * aw_dbgspawn.c AW_SpawnStance over aw_combat_rules.c AW_CombatAttacksOnSight, the test aw_combat.c AW_CombatAggro starts
 * a fight by) is left SPAR_SIGHT seconds to start its own fight; one that is not, or has not, is put in combat with the
 * player as a script's StartCombat puts it (aw_mwhost.c AW_MwscriptStartCombat: the script function's own order and
 * fight). Which of the two started each round's fight is a "spar fight" row: a hostile one that never attacks on sight
 * shows there. A round ends when a side's health falls under a third of its maximum (AW_GYM_SPAR_LINE, the ring's own
 * line), with death at a death only; then the partner's fight is stopped as StopCombat stops it, a new one of the same id
 * stands in its place and the player's health, magicka and fatigue are given back by dbg restorestats' own path
 * (aw_levelup restore, queued). Why a new spawn and not the partner's health given back: an actor's health has one
 * writer (aw_actorhealth.c, tests/test_actor_health_guard.py), and a new one starts from its record whole (health,
 * fatigue, magicka, no effect left over), as the ring puts a worn partner back. Why not a rest: it moves the clock eight
 * hours a round and is refused with an enemy near. Neither side dies in a spar unless death is asked for, save by one
 * blow bigger than the health left over the line (the line is looked at every frame; a blow lands whole): the spar then
 * ends ("you died"), or the round does ("it died"). The spar's time is the game's (sv.time: it stops while a window or
 * the console is open). It ends on its time, its rounds (the first of the two reached), dbg gym stop, dbg gym leave, a
 * reset or leaving the gym (ring_end gives every one of these to spar_end); then the partner's fight stops and it is
 * taken away (a hostile one would fight on). The log: "spar start", "spar fight", a "round" row at each round's end,
 * "spar restore" when the next round stands, "spar end" (the time, the blows each way, both sides' health, why); every
 * blow a blow row, as everywhere. ---- */
#define SPAR_SIGHT 3.0                /* seconds a hostile partner has to start its own fight before it is ordered */
#define SPAR_BETWEEN 3.0              /* seconds the new partner and the health given back may take */
static float spar_you(void){edict_t *p=player();return p?p->v.health:0;}   /* the player's health */
static float spar_you_max(void){return aw_character.valid?aw_character.maximum[0]:0;}
static const char *spar_stance(void){
    return rg.stance==AW_SPAWN_STANCE_UNKNOWN?"stance not known":AW_SpawnStanceWord(rg.stance);
}
/* a round's start: both at the ring face to face, the partner's fight its own on sight or ordered (spar_frame) */
static void spar_round(edict_t *p,edict_t *e){
    rg.partner=NUM_FOR_EDICT(e);rg.between=0;rg.ordered=0;rg.fighting=0;rg.round_blows=rg.round_taken=0;
    rg.round_at=sv.time;rg.order_at=sv.time+(rg.stance==AW_SPAWN_STANCE_HOSTILE?SPAR_SIGHT:0);
    rg.it_health=rg.it_max=AW_ActorHealth(e);
    ring_place(p,e);
}
static void spar_start(const char *id,const aw_gym_spar_t *length){
    edict_t *p=player(),*e;char d[256],len[48],words[AW_GYM_SPAR_WORDS];
    if(!AW_GymActive() || !p){Con_Printf("Gym: the spar is at the ring in the gym (dbg gym first).\n");return;}
    if(busy()){Con_Printf("Gym: a station runs (dbg gym stop).\n");return;}
    put_player(p,AW_GYM_RING_X,AW_GYM_RING_Y,AW_GYM_RING_Z,0,0);
    if(spawned_here)AW_MwscriptDespawnAll();             /* the ring's last partner: the spar's own stands there */
    spawned_here=0;partner_num=0;partner_id[0]=0;
    AW_SpawnCommand(id,NULL);                            /* in front of the player, script off (spawn_seen names it) */
    if(!(e=partner()) || Q_strcasecmp(partner_id,(char *)id)){
        Con_Printf("Gym: no partner %s at the ring (dbg spawn lists who can be).\n",id);return;}
    memset(&rg,0,sizeof(rg));
    rg.spar=1;rg.length=*length;rg.stance=AW_SpawnStanceOf(id);rg.began=sv.time;
    spar_round(p,e);
    if(AW_GymSparLength(length,len,sizeof(len))<0)len[0]=0;
    snprintf(d,sizeof(d),"%s; %s; %s; you %ld of %ld; it %ld of %ld",partner_id,spar_stance(),len,whole(spar_you()),
             whole(spar_you_max()),whole(rg.it_health),whole(rg.it_max));
    rg.on=1;
    log_event("spar start",d);state_row("spar start");log_flush();
    arm();
    if(AW_GymSparWords(partner_id,length,words,sizeof(words))<0)words[0]=0;
    Con_Printf("Gym: the spar, %s; dbg gym stop ends it.%s%s\n",d,words[0]?" Again: ":"",words);
}
static void spar_end(const char *why){
    edict_t *e=partner();char d[256];long t=whole((sv.time-rg.began)*10);
    if(t<0)t=0;
    rg.on=0;arm();                                       /* nobody held, no hook left; then its fight ends */
    if(e)AW_MwscriptStopCombat(e);
    snprintf(d,sizeof(d),"%d rounds; %ld.%ld s; blows %d by you, %d by it; you %ld of %ld; it %ld of %ld; %s",rg.rounds,t/10,
             t%10,rg.blows,rg.taken,whole(spar_you()),whole(spar_you_max()),whole(rg.it_health),whole(rg.it_max),why);
    log_event("spar end",d);state_row("spar end");
    Con_Printf("Gym: the spar ends: %s.\n",d);
    rg.spar=0;
    if(spawned_here && AW_GymActive()){                  /* taken away: a hostile one would fight on */
        AW_MwscriptDespawnAll();log_event("despawn","the partner taken away at the spar's end");
        spawned_here=0;partner_num=0;partner_id[0]=0;
    }
    log_flush();
}
static const char *spar_over_word(int over){
    return over==AW_GYM_SPAR_ROUNDS?"the rounds":over==AW_GYM_SPAR_TIME?"the time":"an hour without its rounds";
}
/* a side fell (DOWN: AW_GYM_SPAR_YOU, AW_GYM_SPAR_IT): the round's row; then the end, or the next round's partner and
 * the health given back */
static void spar_round_end(edict_t *e,int down){
    static const char *const fell[4]={"none","you fell","it fell","both fell"};
    char d[200];long t=whole((sv.time-rg.round_at)*10);int over;
    if(t<0)t=0;
    rg.rounds++;
    snprintf(d,sizeof(d),"%d; %ld.%ld s; blows %d by you, %d by it; you %ld of %ld; it %ld of %ld; %s",rg.rounds,t/10,t%10,
             rg.round_blows,rg.round_taken,whole(spar_you()),whole(spar_you_max()),whole(rg.it_health),whole(rg.it_max),
             spar_you()<=0?"you died":AW_ActorIsDead(e)?"it died":fell[down&3]);
    log_event("round",d);state_row("round");log_flush();
    Con_Printf("Gym: spar round %s.\n",d);
    if(spar_you()<=0){ring_end("you died");return;}
    if((over=AW_GymSparOver(&rg.length,sv.time-rg.began,rg.rounds))!=0){ring_end(spar_over_word(over));return;}
    AW_MwscriptStopCombat(e);                            /* its fight and its order end; a new one takes its place */
    rg.partner=0;rg.between=1;rg.until=sv.time+SPAR_BETWEEN;
    partner_anew();
    Cbuf_AddText("aw_levelup restore\n");                /* dbg restorestats: health, magicka and fatigue to their maximum */
}
static void spar_frame(void){
    edict_t *p=player(),*e=partner();const aw_fighter_t *f;char d[160];int down,over;
    if(!p || !AW_GymActive()){ring_end("out of the gym");return;}
    if((over=AW_GymSparOver(&rg.length,sv.time-rg.began,rg.rounds))!=0){ring_end(spar_over_word(over));return;}
    if(rg.between){                                      /* the next round, once the new one stands and the health is back */
        if(!e){if(sv.time>rg.until)ring_end("no new partner came");return;}
        if(spar_you()<spar_you_max() && sv.time<=rg.until)return;
        spar_round(p,e);
        snprintf(d,sizeof(d),"round %d: you %ld of %ld (dbg restorestats); a new %s at %ld",rg.rounds+1,whole(spar_you()),
                 whole(spar_you_max()),partner_id,whole(rg.it_health));
        log_event("spar restore",d);log_flush();
        return;
    }
    if(!e || NUM_FOR_EDICT(e)!=rg.partner){ring_end("the partner is gone");return;}
    if((f=AW_CombatFighter(e))!=NULL){rg.it_health=f->health;rg.it_max=f->health_max;}
    else rg.it_health=AW_ActorHealth(e);
    if(!rg.fighting){
        if(f){
            rg.fighting=1;
            snprintf(d,sizeof(d),"round %d: %s",rg.rounds+1,rg.ordered?"its fight by the order (StartCombat)":
                     "its own attack on sight");
            log_event("spar fight",d);log_flush();
        }else if(!rg.ordered && sv.time>=rg.order_at){
            rg.ordered=1;
            snprintf(d,sizeof(d),"round %d: %s, put in combat as StartCombat puts it%s",rg.rounds+1,spar_stance(),
                     rg.stance==AW_SPAWN_STANCE_HOSTILE?" (no attack on sight in 3 s)":"");
            if(!AW_MwscriptStartCombat(e,"the stats gym's spar"))
                snprintf(d+strlen(d),sizeof(d)-strlen(d),"; no fight yet (the order waits)");
            log_event("spar order",d);log_flush();
        }
    }
    if((down=AW_GymSparDown(spar_you(),spar_you_max(),rg.it_health,rg.it_max,AW_ActorIsDead(e),rg.length.death))!=0)
        spar_round_end(e,down);
}
/* the partner picked from dbg spawn's list (dbg gym spar with no ID): the spar's own words, printed as they run */
static void spar_picked(const char *id){
    char words[AW_GYM_SPAR_WORDS],line[AW_GYM_SPAR_WORDS+2];
    if(AW_GymSparWords(id,&spar_asked,words,sizeof(words))<0){Con_Printf("Gym: %s cannot be put in a command.\n",id);return;}
    Con_Printf("Gym: %s\n",words);
    snprintf(line,sizeof(line),"%s\n",words);Cbuf_AddText(line);   /* run after the list closes */
}
static void spar_command(int argc){
    char id[64],len[48],*argv[12];int i,n=argc-2;aw_gym_spar_t s;
    if(!AW_GymActive() || !player()){Con_Printf("Gym: the spar is at the ring in the gym (dbg gym first).\n");return;}
    if(n<0)n=0;
    if(n>12){Con_Printf("Gym: too many words.\n");return;}
    for(i=0;i<n;i++)argv[i]=Cmd_Argv(2+i);
    if(!AW_GymSparArgs(n,argv,id,sizeof(id),&s)){
        Con_Printf("Usage: dbg gym spar [ID] [SECONDS (1 to %d)] [rounds R (1 to %d)] [death]\n",AW_GYM_SPAR_MAX_SECONDS,
                   AW_GYM_SPAR_MAX_ROUNDS);
        return;
    }
    if(id[0]){spar_start(id,&s);return;}
    if(busy()){Con_Printf("Gym: a station runs (dbg gym stop).\n");return;}
    spar_asked=s;
    if(AW_GymSparLength(&s,len,sizeof(len))<0)len[0]=0;
    if(AW_SpawnPick("Gym: pick a sparring partner",spar_picked))
        Con_Printf("Gym: pick a sparring partner for %s (Hostile / Not hostile: who attacks on sight).\n",len);
}

/* ---- the fall shaft (GYM-FALL-STATION-74, STATS-GYM-73): Acrobatics by falling, through the game's own fall (aw_move.c
 * player_fall: the height fallen while in the air; the landing's health loss by fFallDamageDistanceMin,
 * fFallDistanceBase, fFallDistanceMult, fFallAcroBase and fFallAcroMult and the fatigue term; a knockdown when the damage
 * is over Acrobatics x the fatigue term; the Health Damage sound; the Acrobatics_Fall use of a landing that costs health
 * and does not knock down; OpenMW 0.53 character.cpp 282-311 and 2243-2277). Each drop puts the player over the fall
 * spot at the drop's height (a teleport up the shaft, logged as "drop": no climb, no skill use) and the game's fall takes
 * him to the floor; each landing is a fall row of the log (aw_move_fall_seen, after the hurt and before the use). Without
 * a height the drops take turns: just over the lowest that costs health, the middle of the band, just under a knockdown,
 * worked out before each drop by the game's own AW_MoveFallLoss from the player's Acrobatics, Jump and fatigue then.
 * A drop that would leave under a third of the health waits for a rest (dbg rest, 8 hours asleep: health 0.1 x
 * Endurance an hour). Refused in god mode and dbg vanish, which hold the landing's damage. ---- */
#define FALL_GAP 0.5f                 /* game seconds on the floor from a landing to the next drop */
#define FALL_SETTLE 3.0f              /* game seconds the player may take to stand at the fall spot */
#define FALL_SAFE 3                   /* a drop that would leave under a third of the health waits for a rest */
static const char *const fall_word[4]={"asked","low","middle","high"};
static int fall_hit(const aw_move_inputs_t *in,float height,int knock){
    int k=0;float loss=AW_MoveFallLoss(height,in->acrobatics,in->jump,in->fatigue,in->fatigue_max,&k);
    return knock?k:loss>0;
}
/* the lowest drop (original units) whose landing costs health (KNOCK 0) or knocks down (KNOCK 1), to a hundredth;
 * AW_GYM_FALL_MAX + 1 when no drop up to the shaft's top does */
static float fall_edge(const aw_move_inputs_t *in,int knock){
    float lo=0,hi=(float)AW_GYM_FALL_MAX;int i;
    if(!fall_hit(in,hi,knock))return (float)AW_GYM_FALL_MAX+1;
    for(i=0;i<24;i++){float m=(lo+hi)*.5f;if(fall_hit(in,m,knock))hi=m;else lo=m;}
    return hi;
}
/* the next drop: the asked height, else low, middle and high in turn; 0 with WHY when no drop can be planned */
static float fall_plan(const aw_move_inputs_t *in,char *why,int size){
    float h0,hk,top,margin;
    if(fl.asked>0){fl.kind=0;return fl.asked;}
    h0=fall_edge(in,0);hk=fall_edge(in,1);
    if(h0>AW_GYM_FALL_MAX){snprintf(why,size,"no drop up to the shaft's top costs health at Acrobatics %ld",
                                    whole(in->acrobatics));return 0;}
    top=hk>AW_GYM_FALL_MAX?(float)AW_GYM_FALL_MAX:hk;
    margin=(top-h0)/20>4?(top-h0)/20:4;
    if(top-h0<3*margin){
        snprintf(why,size,"every drop that costs health knocks down at Acrobatics %ld: no Acrobatics use to train",
                 whole(in->acrobatics));return 0;}
    fl.kind=1+fl.done%3;
    return fl.kind==1?h0+margin:fl.kind==2?(h0+top)*.5f:hk>AW_GYM_FALL_MAX?top:top-margin;
}
static void fall_end(const char *why){
    char d[192];
    if(!fl.on)return;
    snprintf(d,sizeof(d),"fall, %d of %d falls, %d hurt, %d knocked down, %lu skill uses, %d rests (%s)",fl.done,fl.want,
             fl.hurt,fl.knocked,fl.uses,fl.restores,why);
    fl.on=0;arm();
    log_event("fall end",d);state_row("fall end");log_flush();
    Con_Printf("Gym: %s.\n",d);
}
/* every landing the game judges (aw_move.c, after the hurt and its sound, before the Acrobatics use): a fall row of the
 * log; the shaft counts its own drops' landings */
static void on_fall(float height,float acrobatics,float jump,float fatigue,float fatigue_max,float loss,int knockdown,
                    float health_before){
    edict_t *p=player();
    log_line("fall,%lu,%.4f,%s,%.3f,%.3f,%.3f,%.3f,%.3f,%.5f,%d,%.3f,%.3f\n",++log_seq,hours(),mode(),height,acrobatics,jump,
             fatigue,fatigue_max,loss,knockdown,health_before,p?p->v.health:0.0f);
    if(!fl.on || fl.step!=FS_AIR)return;
    fl.landed=1;fl.done++;
    if(loss>0){fl.hurt++;if(knockdown)fl.knocked++;}
}
static void fall_start(int want,char *height){
    edict_t *p=player();aw_move_inputs_t in;char d[192];float h=0,h0,hk;
    if(!AW_GymActive() || !p){Con_Printf("Gym: the fall shaft is in the gym (dbg gym first).\n");return;}
    if(busy()){Con_Printf("Gym: a station runs (dbg gym stop).\n");return;}
    if(AW_VanishFlags(p)&FL_GODMODE){
        Con_Printf("Gym: god mode and dbg vanish hold a fall's damage: switch them off first.\n");return;}
    if(height && *height){
        h=Q_atof(height);
        if(!(h>=1 && h<=AW_GYM_FALL_MAX)){Con_Printf("Gym: a height of 1 to %d original units (4 to a map unit).\n",
                                                     AW_GYM_FALL_MAX);return;}
    }
    memset(&fl,0,sizeof(fl));
    fl.on=1;fl.want=want<1?1:want>1000?1000:want;fl.asked=h;fl.step=FS_SETTLE;fl.until=sv.time+.3;
    put_player(p,AW_GYM_FALL_X,AW_GYM_FALL_Y,AW_GYM_STATION_Z,0,0);
    AW_MovePlayerInputs(&in);h0=fall_edge(&in,0);hk=fall_edge(&in,1);
    if(h>0)snprintf(d,sizeof(d),"falls %d from %ld original units; at Acrobatics %ld health is lost from %ld, a knockdown "
                    "from %ld",fl.want,whole(h),whole(in.acrobatics),whole(h0),whole(hk));
    else snprintf(d,sizeof(d),"falls %d, low, middle and high in turn; at Acrobatics %ld health is lost from %ld, a "
                  "knockdown from %ld",fl.want,whole(in.acrobatics),whole(h0),whole(hk));
    log_event("fall start",d);state_row("fall start");log_flush();
    arm();
    Con_Printf("Gym: the fall shaft, %s original units; dbg gym stop ends it.\n",d);
}
/* the next drop, or a rest first when it would leave under a third of the health */
static void fall_drop(edict_t *p){
    aw_move_inputs_t in;char why[128],d[160];float h,loss,full=aw_character.valid?aw_character.maximum[0]:0;int knock=0;
    AW_MovePlayerInputs(&in);why[0]=0;
    if(!(h=fall_plan(&in,why,sizeof(why)))){fall_end(why);return;}
    loss=AW_MoveFallLoss(h,in.acrobatics,in.jump,in.fatigue,in.fatigue_max,&knock);
    if((p->v.health-loss)*FALL_SAFE<full){
        if(p->v.health<full-.5f){             /* the health back the game's way, then this drop */
            if(fl.restores>=fl.want){fall_end("too many rests");return;}
            Cbuf_AddText("aw_rest_hours 8\n");log_event("restore","aw_rest_hours 8");
            fl.restores++;fl.health_rest=p->v.health;fl.step=FS_REST;fl.until=realtime+60;
            return;
        }
        if(p->v.health-loss<1){fall_end("this drop would cost all of your health");return;}
    }
    put_player(p,AW_GYM_FALL_X,AW_GYM_FALL_Y,fl.floor_z+h*AW_MOVE_UNIT_SCALE,0,0);
    fl.height=h;fl.landed=0;fl.step=FS_AIR;fl.until=sv.time+sqrt(2*h/AW_MOVE_GRAVITY)+3;
    snprintf(d,sizeof(d),"drop %d of %d: %ld original units over the floor (%s): put at the top, a teleport, no climb",
             fl.done+1,fl.want,whole(h),fall_word[fl.kind&3]);
    log_event("drop",d);log_flush();
}
static void fall_frame(void){
    edict_t *p=player();
    if(!p || !AW_GymActive()){fall_end("out of the gym");return;}
    if(p->v.health<=0){fall_end("the player died");return;}
    if(fl.step==FS_SETTLE){                   /* standing at the spot: the floor's height for the drops */
        if(sv.time<fl.until)return;
        if((int)p->v.flags&FL_ONGROUND){fl.floor_z=p->v.origin[2];fl.step=FS_READY;fl.until=sv.time+FALL_GAP;}
        else if(sv.time>fl.until+FALL_SETTLE)fall_end("the player did not stand at the fall spot");
        return;
    }
    if(fl.step==FS_AIR){
        if(fl.landed){fl.stalls=0;fl.step=FS_READY;fl.until=sv.time+FALL_GAP;return;}
        if(sv.time>fl.until){
            log_event("fall stall","no landing seen (a levitation, a slow fall or water holds it)");log_flush();
            if(++fl.stalls>=3){fall_end("three drops without a landing");return;}
            put_player(p,AW_GYM_FALL_X,AW_GYM_FALL_Y,fl.floor_z,0,0);fl.step=FS_SETTLE;fl.until=sv.time+.3;
        }
        return;
    }
    if(fl.step==FS_REST){                     /* the hours of the rest passing (GetPCSleep), then the next drop */
        if(AW_RestSleeping()){fl.until=realtime+5;return;}
        if(p->v.health>fl.health_rest+.05f){fl.step=FS_READY;fl.until=sv.time+FALL_GAP;return;}
        if(realtime>fl.until)fall_end("the health did not come back by resting (dbg rest refused, or no hours passed)");
        return;
    }
    if(fl.done>=fl.want){fall_end("done");return;}
    if(sv.time<fl.until)return;
    fall_drop(p);
}

/* ---- the menu (dbg gym menu, STATS-GYM-73): every skill and attribute, the station that trains it; Enter puts the
 * player at that station and prints its words. The labels are made when the menu opens and freed when it closes. ---- */
/* GYM-MENU-SPAR-PICKER-75: then its length box (menu_next, after the menu): the skill chosen; the stations below in
 * aw_gym_rules.h's order (AW_GYM_AT_*), so a station is the rules' own */
static int length_skill=-1;
static void menu_next(const char *w);
enum {ST_NONE,ST_SECURITY,ST_RUN,ST_JUMP,ST_RING,ST_CAST,ST_SHOOT};
#define MENU_ROWS 35                  /* the 27 skills, then the 8 attributes */
#define MENU_LABEL 40
enum {MC_ALL,MC_COMBAT,MC_MAGIC,MC_STEALTH,MC_ATTRIBUTE,MC_COUNT};
static char *menu_labels;
static char menu_line[96];
static int menu_line_row=-1;
static int skill_station(int sk){
    switch(sk){
    case 18:return ST_SECURITY;
    case AW_LU_ATHLETICS:return ST_RUN;
    case AW_LU_ACROBATICS:return ST_JUMP;
    case 0:case 2:case 3:case 4:case 5:case 6:case 7:case 17:case 21:case 22:case 26:return ST_RING;
    case 23:return ST_SHOOT;
    case 10:case 11:case 12:case 13:case 14:case 15:return ST_CAST;
    }
    return ST_NONE;
}
static const char *station_name(int st){
    return st==ST_SECURITY?"Security room":st==ST_RUN?"run lane":st==ST_JUMP?"jump spot or fall shaft":st==ST_RING?"ring":
           st==ST_CAST?"casting spot":st==ST_SHOOT?"ring, shooting":"no station yet";
}
static const char *station_words(int st){
    return st==ST_SECURITY?"dbg gym security pick LEVEL TRIES / probe TRIES / both LEVEL TRIES":
           st==ST_RUN?"dbg gym run LAPS":st==ST_JUMP?"dbg gym jump TIMES, or dbg gym fall TIMES [HEIGHT] in the shaft":
           st==ST_RING?"dbg gym spawn ID, then dbg gym ring strike|take|block BLOWS; dbg gym kits for the gear":
           st==ST_CAST?"select a spell of the school, then dbg gym cast TRIES [rest | potion ID]":
           st==ST_SHOOT?"dbg gym give marksman, dbg gym spawn ID, then dbg gym shoot SHOTS [bow|crossbow|thrown]":
           "it trains outside the gym (docs/STATS_GYM.md)";
}
static int specialization(int sk){
    return aw_levelup_rules.loaded?aw_levelup_rules.spec[sk]%3:sk/9;   /* the original's order: 9 of each, in turn */
}
static const char *menu_label(void *ctx,int row){(void)ctx;return menu_labels && row>=0 && row<MENU_ROWS?menu_labels+row*MENU_LABEL:"";}
static int menu_category(void *ctx,int row){(void)ctx;return row<27?MC_COMBAT+specialization(row):MC_ATTRIBUTE;}
static const char *menu_detail(void *ctx,int row){
    int i,n;
    (void)ctx;
    if(row==menu_line_row)return menu_line;
    menu_line_row=row;menu_line[0]=0;
    if(row>=0 && row<27){
        snprintf(menu_line,sizeof(menu_line),"%d %% to the next point, by %s\t%s",
                 (int)(aw_character.progress[row]*100),AW_StatsAttributeName(aw_levelup_rules.loaded?
                 aw_levelup_rules.attribute[row]:-1),station_name(skill_station(row)));
    }else if(row>=27 && row<MENU_ROWS){
        n=snprintf(menu_line,sizeof(menu_line),"raised at a level-up; its skills:");
        for(i=0;i<27 && n<(int)sizeof(menu_line)-16;i++)
            if(aw_levelup_rules.loaded && aw_levelup_rules.attribute[i]==row-27)
                n+=snprintf(menu_line+n,sizeof(menu_line)-n," %s",AW_StatsSkillName(i));
    }
    return menu_line;
}
static void menu_chosen(void *ctx,int row){
    edict_t *p=player();int st,kinds[AW_GYM_LEN_KINDS];char d[96];
    (void)ctx;
    if(!p || !AW_GymActive() || row<0 || row>=MENU_ROWS)return;
    if(row>=27){
        Con_Printf("Gym: %s rises at a level-up, by the raises of its skills (dbg gym menu, %s).\n",
                   AW_StatsAttributeName(row-27),menu_detail(NULL,row));return;}
    st=skill_station(row);
    if(st==ST_SECURITY)station(p);
    else if(st==ST_RUN)put_player(p,AW_GYM_RUN_START_X,AW_GYM_RUN_Y,AW_GYM_STATION_Z,0,0);
    else if(st==ST_JUMP)put_player(p,AW_GYM_JUMP_X,AW_GYM_JUMP_Y,AW_GYM_STATION_Z,0,0);
    else if(st==ST_RING)put_player(p,AW_GYM_RING_X,AW_GYM_RING_Y,AW_GYM_RING_Z,0,0);
    else if(st==ST_SHOOT)put_player(p,AW_GYM_RING_X,AW_GYM_RING_Y,AW_GYM_RING_Z,0,0);
    else if(st==ST_CAST)put_player(p,AW_GYM_CAST_X,AW_GYM_CAST_Y,AW_GYM_STATION_Z,0,0);
    snprintf(d,sizeof(d),"%s: the %s",AW_StatsSkillName(row),station_name(st));log_event("menu",d);log_flush();
    Con_Printf("Gym: %s %d at the %s: %s\n",AW_StatsSkillName(row),aw_character.skills[row],station_name(st),
               station_words(st));
    /* GYM-MENU-SPAR-PICKER-75: how many or how long, in its own box once this one has closed (menu_next) */
    if(AW_GymLengthKinds(st,row,kinds)>0){length_skill=row;Cbuf_AddText("aw_gym menu count\n");}
}
static void menu_closed(void *ctx){(void)ctx;free(menu_labels);menu_labels=NULL;menu_line_row=-1;}
static void menu_command(void){
    static const char *const names[MC_COUNT]={"All","Combat","Magic","Stealth","Attributes"};
    aw_listbox_spec_t s;int i;
    if(!AW_GymActive()){Con_Printf("Gym: the menu is in the gym (dbg gym first).\n");return;}
    if(Cmd_Argc()>=3){menu_next(Cmd_Argv(2));return;}   /* the length box's own steps (GYM-MENU-SPAR-PICKER-75) */
    if(AW_ListBoxActive()){Con_Printf("Gym: another list is open.\n");return;}
    AW_LevelupLoad();   /* the skills' governing attributes and specializations (levelup/settings.txt) */
    if(!menu_labels && !(menu_labels=(char *)AW_TryMalloc(MENU_ROWS*MENU_LABEL))){Con_Printf("Gym: no memory for the menu.\n");return;}
    for(i=0;i<MENU_ROWS;i++)
        if(i<27)snprintf(menu_labels+i*MENU_LABEL,MENU_LABEL,"%s %d\t%s",AW_StatsSkillName(i),aw_character.skills[i],
                         station_name(skill_station(i)));
        else snprintf(menu_labels+i*MENU_LABEL,MENU_LABEL,"%s %d\tits skills",AW_StatsAttributeName(i-27),
                      aw_character.attributes[i-27]);
    memset(&s,0,sizeof(s));menu_line_row=-1;
    s.title="Gym: train a skill or attribute";s.count=MENU_ROWS;s.label=menu_label;s.chosen=menu_chosen;
    s.closed=menu_closed;s.category_names=names;s.categories=MC_COUNT;s.category=menu_category;s.detail=menu_detail;
    if(!AW_ListBoxOpen(&s)){Con_Printf("Gym: the menu cannot open now.\n");menu_closed(NULL);}
}

/* ---- the menu's length box (GYM-MENU-SPAR-PICKER-75): after Enter on a skill in the menu, how many or how long, in a
 * box of its own (one box at a time: queued by menu_chosen as aw_gym menu count, so it opens once the menu has closed).
 * Its rows are aw_gym_rules.c's: the kinds the skill's station takes (Security: probe, pick, both; Athletics: laps;
 * Acrobatics: jumps, falls; the ring's skills: blows in their role, and spar seconds; a school: casts; Marksman: shots),
 * 1 to 1000 of each, a count and kind in turn (type the number to find it), a button a kind. Enter runs the station's own
 * console words and prints them as they ran, so a macro repeats them (dbg gym run 20); pick and both ask the lock level
 * in one more box first; the blows and the shots ask for a partner first (dbg spawn's list, then dbg gym spawn ID) when
 * none stands at the ring; spar seconds open the spar's own list. Escape starts nothing: the menu's place and printed
 * words stay as they were. Nothing is held: a label is made into one buffer when the box asks for it. ---- */
static int length_kinds[AW_GYM_LEN_KINDS],length_count,length_kind,length_n;
static const char *length_buttons[AW_GYM_LEN_KINDS+1];
static char length_words[48];
static const char *length_label(void *ctx,int row){
    static char s[40];int k,c;
    (void)ctx;
    if(!AW_GymLengthRow(length_count,row,&k,&c) || AW_GymLengthLabel(length_kinds[k],c,s,sizeof(s))<0)return "";
    return s;
}
static int length_category(void *ctx,int row){
    int k=0;
    (void)ctx;
    return AW_GymLengthRow(length_count,row,&k,NULL)?k+1:0;
}
/* the words run as typed on the console (dbg is a command), printed first */
static void length_run(const char *words){
    char line[56];
    Con_Printf("Gym: %s\n",words);
    snprintf(line,sizeof(line),"%s\n",words);Cbuf_AddText(line);
    {char d[64];snprintf(d,sizeof(d),"%s: %s",length_skill>=0 && length_skill<27?AW_StatsSkillName(length_skill):"?",
                       words);log_event("menu length",d);log_flush();}
}
/* the partner picked for the blows or the shots: at the ring (dbg gym spawn, its own words), then the station */
static void length_partner(const char *id){
    char line[96];
    if(strpbrk(id,";\"\n\r") || strlen(id)>63){Con_Printf("Gym: %s cannot be put in a command.\n",id);return;}
    snprintf(line,sizeof(line),strchr(id,' ')?"dbg gym spawn \"%s\"":"dbg gym spawn %s",id);
    Con_Printf("Gym: %s\n",line);
    strcat(line,"\n");Cbuf_AddText(line);
    length_run(length_words);
}
static void length_chosen(void *ctx,int row){
    int k,c;
    (void)ctx;
    if(!AW_GymLengthRow(length_count,row,&k,&c))return;
    length_kind=length_kinds[k];length_n=c;
    if(AW_GymLengthNeedsLevel(length_kind)){Cbuf_AddText("aw_gym menu level\n");return;}   /* its box, once this one closed */
    if(AW_GymLengthWords(length_skill,length_kind,c,0,length_words,sizeof(length_words))<0)return;
    if(AW_GymLengthNeedsPartner(length_kind) && !partner()){Cbuf_AddText("aw_gym menu partner\n");return;}
    length_run(length_words);
}
static const char *level_label(void *ctx,int row){
    static char s[24];
    (void)ctx;snprintf(s,sizeof(s),"Lock level %d",row+1);return s;
}
static void level_chosen(void *ctx,int row){
    (void)ctx;
    if(AW_GymLengthWords(length_skill,length_kind,length_n,row+1,length_words,sizeof(length_words))>0)length_run(length_words);
}
static void menu_next(const char *w){
    aw_listbox_spec_t s;int i;
    if(length_skill<0 || length_skill>=27){Con_Printf("Gym: pick a skill in dbg gym menu first.\n");return;}
    if(AW_ListBoxActive()){Con_Printf("Gym: another list is open.\n");return;}
    memset(&s,0,sizeof(s));
    if(!Q_strcasecmp((char *)w,"count")){
        if((length_count=AW_GymLengthKinds(skill_station(length_skill),length_skill,length_kinds))<1)return;
        for(i=0;i<length_count;i++)length_buttons[i+1]=AW_GymLengthButton(length_kinds[i]);
        length_buttons[0]="All";
        s.title="Gym: how many, or how long (type the number)";s.count=length_count*AW_GYM_LEN_ROWS;s.label=length_label;
        s.chosen=length_chosen;
        if(length_count>1){s.category_names=length_buttons;s.categories=length_count+1;s.category=length_category;}
    }else if(!Q_strcasecmp((char *)w,"level") && AW_GymLengthNeedsLevel(length_kind)){
        s.title="Gym: the lock's level (type the number)";s.count=AW_GYM_LEVELS;s.label=level_label;s.chosen=level_chosen;
    }else if(!Q_strcasecmp((char *)w,"partner") && length_words[0]){
        if(AW_SpawnPick("Gym: pick a partner for the ring",length_partner))
            Con_Printf("Gym: pick a partner for the ring (%s runs after it).\n",length_words);
        return;
    }else{Con_Printf("Gym: dbg gym menu opens the menu.\n");return;}
    if(!AW_ListBoxOpen(&s))Con_Printf("Gym: the box cannot open now (%s).\n",station_words(skill_station(length_skill)));
}

/* ---- the workout ---- */
static void workout_end(const char *why){
    char d[200];
    if(!wo.on)return;
    wo.on=0;
    snprintf(d,sizeof(d),"%s; %d tries: %lu picked, %lu disarmed, %lu failed, %lu impossible; %lu skill uses, %lu raises; "
             "%lu opened; %lu tools used up",why,wo.tries,wo.picked,wo.disarmed,wo.failed,wo.impossible,wo.uses,wo.raises,
             wo.opens,wo.used_up);
    log_event("workout-end",d);state_row("workout-end");log_flush();arm();
    Con_Printf("Gym: workout ended: %s\nGym: Security %d -> %d (progress %.3f -> %.3f).\n",d,wo.skill_start,
               aw_character.skills[18],wo.progress_start,aw_character.progress[18]);
}
static int tool_base(const char *given,int kind,char *out){
    tools_t t;int i,best=-1;aw_inventory_item_t it;
    if(given && *given){
        if(!AW_InventoryRead(given,&it) || !(it.flags&AW_INV_TOOL) || it.tool_kind!=kind)return 0;
        snprintf(out,64,"%s",given);return 1;
    }
    if(security_tools(&t)<=0)return 0;
    for(i=0;i<t.n;i++)if(t.kind[i]==kind && (best<0 || t.quality[i]<t.quality[best]))best=i;   /* the plainest */
    if(best<0)return 0;
    snprintf(out,64,"%s",t.id[best]);return 1;
}
static int uses_of(const char *base){aw_inventory_item_t it;return AW_InventoryRead(base,&it)?(int)(it.health+.5f):0;}
static void workout_start(int kind,int level,int want,const char *tool,const char *trap){
    edict_t *p=player();int copies_pick=0,copies_probe=0,u;char d[320];
    if(!AW_GymActive() || !p){Con_Printf("Gym: workouts run in the gym (dbg gym first).\n");return;}
    if(wo.on){Con_Printf("Gym: a workout runs (dbg gym security stop).\n");return;}
    if(want<1 || want>AW_GYM_TRIES_MAX){Con_Printf("Gym: tries 1 to %d (a run is sized, never a sweep).\n",AW_GYM_TRIES_MAX);return;}
    if((kind==W_PICK || kind==W_BOTH) && (level<1 || level>100)){Con_Printf("Gym: a lock level 1 to 100.\n");return;}
    memset(&wo,0,sizeof(wo));
    if((kind==W_PICK || kind==W_BOTH) && !tool_base(kind==W_PICK?tool:NULL,AW_TOOL_PICK,wo.pick)){
        Con_Printf("Gym: no such lockpick%s%s.\n",tool?": ":"",tool?tool:"");return;}
    if((kind==W_PROBE || kind==W_BOTH) && !tool_base(kind==W_PROBE?tool:NULL,AW_TOOL_PROBE,wo.probe)){
        Con_Printf("Gym: no such probe%s%s.\n",tool?": ":"",tool?tool:"");return;}
    snprintf(wo.trap,sizeof(wo.trap),"%s",kind==W_PICK?"":trap && *trap?trap:AW_GYM_TRAP_DEFAULT);
    if(wo.pick[0]){u=uses_of(wo.pick);copies_pick=u>0?want/u+2:0;if(copies_pick<1 || !give(wo.pick,copies_pick,-1)){
        Con_Printf("Gym: the picks could not be given.\n");return;}}
    if(wo.probe[0]){u=uses_of(wo.probe);copies_probe=u>0?want/u+2:0;if(copies_probe<1 || !give(wo.probe,copies_probe,-1)){
        Con_Printf("Gym: the probes could not be given.\n");return;}}
    gear_remember();
    wo.kind=kind;wo.level=kind==W_PROBE?0:level;wo.want=want;wo.on=1;wo.step=S_AIM;
    wo.skill_start=aw_character.skills[18];wo.progress_start=aw_character.progress[18];
    box.lock=wo.level;box.armed=wo.trap[0]!=0;snprintf(box.trap,sizeof(box.trap),"%s",wo.trap);arm();
    snprintf(d,sizeof(d),"%s, lock %d, trap %s, tries %d, pick %s x%d, probe %s x%d",kind_name[kind],wo.level,
             wo.trap[0]?wo.trap:"none",want,wo.pick[0]?wo.pick:"-",copies_pick,wo.probe[0]?wo.probe:"-",copies_probe);
    log_event("workout-start",d);state_row("workout-start");log_flush();
    Con_Printf("Gym plan: %s.\nGym plan: one step every %d frames (about %d frames with the opens); the time is the frames "
               "at the session's speed (not measured here). The log: %s\n",d,pace,want*2*pace,
               log_file?log_path:"OFF (no log, no verdict)");
}
/* gym = world (STATS-GYM-73): the same driver once at a real lock, outside the gym. The player's own pick or probe in the
 * right hand (no gym copy leaves the gym), aimed at a real lock or trap (aw_placed container REF aim, aw_view); one try a
 * frame through the strike key's path until the lock or trap is gone, the tool is used up or TRIES are made; logged as
 * mode world. Nothing is given, renewed or reset: what the game does to the lock, the tool and the character stays. */
static int held_tool(aw_inventory_item_t *it){
    return AW_InventoryEquippedItem(AW_SLOT_RIGHT,it) && (it->flags&AW_INV_TOOL) &&
           (it->tool_kind==AW_TOOL_PICK || it->tool_kind==AW_TOOL_PROBE);
}
static void world_start(int want,const char *tool){
    aw_inventory_item_t it;unsigned reference=0;int level=0;char d[256];
    if(AW_GymActive()){Con_Printf("Gym: dbg gym security world runs at a real lock outside the gym.\n");return;}
    if(wo.on){Con_Printf("Gym: a workout runs (dbg gym security stop).\n");return;}
    if(!player()){Con_Printf("Gym: start or load a game first.\n");return;}
    if(want<1 || want>AW_GYM_TRIES_MAX){Con_Printf("Gym: tries 1 to %d (a run is sized, never a sweep).\n",AW_GYM_TRIES_MAX);return;}
    /* TOOL: one of the player's own picks or probes, put in the right hand as the inventory's equip does */
    if(tool && *tool){
        if(!strncmp(tool,AW_GYM_ITEM_PREFIX,PREFIX_LEN) || AW_StateGet(&aw_state,AW_ITEM,tool)<1 ||
           !AW_InventoryRead(tool,&it) || !(it.flags&AW_INV_TOOL) || (it.tool_kind!=AW_TOOL_PICK && it.tool_kind!=AW_TOOL_PROBE)){
            Con_Printf("Gym: %s is no lockpick or probe of yours.\n",tool);return;}
        AW_CombatEquipmentStore();AW_InventoryEquip(&aw_state,&it);AW_CombatEquipmentChanged();
    }
    if(!held_tool(&it)){Con_Printf("Gym: hold a lockpick or a probe of your own in the right hand.\n");return;}
    AW_InventoryAimedContainer(&reference,NULL,NULL,0,&level,NULL,NULL);
    memset(&wo,0,sizeof(wo));
    wo.world=1;wo.on=1;wo.want=want;wo.kind=it.tool_kind==AW_TOOL_PICK?W_PICK:W_PROBE;wo.level=level;
    snprintf(wo.kind==W_PICK?wo.pick:wo.probe,64,"%s",it.id);
    wo.skill_start=aw_character.skills[18];wo.progress_start=aw_character.progress[18];
    chain_load();arm();
    snprintf(d,sizeof(d),"world %s, tool %s, aimed container %u at lock %d, tries %d",kind_name[wo.kind],it.id,reference,
             level,want);
    log_event("workout-start",d);state_row("workout-start");log_flush();
    Con_Printf("Gym plan: %s (or until the lock or trap is gone or the tool is used up).\nGym plan: the log: %s\n",d,
               log_file?log_path:"OFF (no log, no verdict)");
}
static void world_frame(void){
    edict_t *p=player();aw_inventory_item_t it;int before;
    if(!p || AW_GymActive()){workout_end("left the world");return;}
    if(wo.tries>=wo.want){workout_end("done");return;}
    if(++wo.wait<pace)return;
    wo.wait=0;
    if(!held_tool(&it)){
        /* the used-up tool's next copy of the same kind, the game's equip rule (as the player takes the next one) */
        const char *id=wo.kind==W_PICK?wo.pick:wo.probe;
        if(AW_StateGet(&aw_state,AW_ITEM,id)<1 || !AW_InventoryRead(id,&it)){workout_end("no tool left");return;}
        AW_CombatEquipmentStore();AW_InventoryEquip(&aw_state,&it);AW_CombatEquipmentChanged();
        if(!held_tool(&it)){workout_end("no tool left");return;}
    }
    before=wo.tries;AW_SecurityStrike();
    if(wo.tries!=before){wo.stalls=0;return;}
    if(++wo.stalls>STALLS_MAX)workout_end("no lock or trap to try (open, disarmed or not aimed)");
}
static void workout_frame(void){
    edict_t *p=player();int before;
    if(wo.world){world_frame();return;}
    if(!p || !AW_GymActive()){workout_end("left the gym");return;}
    if(wo.step==S_AIM){station(p);wo.step=S_TRY;return;}
    if(!at_station(p)){workout_end("position guard: the player left the station");return;}
    if(wo.tries>=wo.want){workout_end("done");return;}
    if(++wo.wait<pace)return;
    wo.wait=0;
    /* the box opened when its lock and trap are gone (the use key's path), then renewed by box_open */
    if(box.lock<=0 && !box.armed){
        char line[48];snprintf(line,sizeof(line),"aw_placed container %u open",AW_GYM_BOX_REF);
        before=(int)box.opens;Cmd_ExecuteString(line,src_command);
        if((int)box.opens==before){workout_end("the box did not open");}
        return;
    }
    if(!box_aimed()){if(++wo.stalls>STALLS_MAX)workout_end("position guard: the box is not aimed");else station(p);return;}
    if(!tool_ready(box.armed && wo.probe[0]?wo.probe:wo.pick[0]?wo.pick:wo.probe)){workout_end("no tool left");return;}
    before=wo.tries;AW_SecurityStrike();
    if(wo.tries==before && ++wo.stalls>STALLS_MAX)workout_end("the try was refused");
    else if(wo.tries!=before)wo.stalls=0;
    if(box.armed && !wo.probe[0]){workout_end("the box is trapped and this workout has no probe");}
}
/* armed only while a workout runs or the log is on (arm()): off, the frame costs the caller's one pointer test */
static void frame(void){
    if(fl.on)fall_frame();
    if(mv.on)move_frame();
    if(cs.on)cast_frame();
    if(rg.on)ring_frame();
    if(wo.on)workout_frame();
    log_flush();
}

/* ---- the session ---- */
static void free_record(aw_save_t **s){if(*s){AW_SaveRelease(*s);free(*s);*s=NULL;}}
static void session_end(const char *why,int clean_up){
    if(wo.on)workout_end(why);
    if(mv.on)move_end(why);
    if(cs.on)cast_end(why);
    if(rg.on)ring_end(why);
    if(fl.on)fall_end(why);
    if(clean_up)clean(why);
    free_record(&entry);free_record(&back);
    session=returning=0;memset(&box,0,sizeof(box));spawned_here=0;arm();
}
static void chain(void){
    if(aw_object_lock!=box_object_lock){object_lock_before=aw_object_lock;aw_object_lock=box_object_lock;}
    if(aw_container_lock!=box_container_lock){container_lock_before=aw_container_lock;aw_container_lock=box_container_lock;}
    if(aw_container_open!=box_open){container_open_before=aw_container_open;aw_container_open=box_open;}
    if(aw_worldui_icon_id!=gym_icon){icon_before=aw_worldui_icon_id;aw_worldui_icon_id=gym_icon;}
}
static void load_started(void){
    if(load_before)load_before();
    if(session){log_event("load","a saved game loads: the gym visit ends (its record dropped)");session_end("load",0);}
    else log_event("load","a saved game loads");
    gear_kept=0;stripped=0;log_flush();
}
static void chain_load(void){
    extern void (*aw_save_load_started)(void);
    if(aw_save_load_started!=load_started){load_before=aw_save_load_started;aw_save_load_started=load_started;}
}
static void enter(void){
    edict_t *p=player();FILE *f=NULL;char path[AW_MAP_PATH_SIZE];eval_t *v;
    if(session){Con_Printf("Gym: you are in the gym (dbg gym leave to go back).\n");return;}
    if(AW_GalleryActive()){Con_Printf("Gym: leave the gallery or test room first.\n");return;}
    if(!p){Con_Printf("Gym: start or load a game first.\n");return;}
    if(COM_FOpenFile(AW_MapPath(AW_GYM_MAP,path,sizeof(path)),&f)<124 || !f){
        if(f)fclose(f);
        Con_Printf("Gym: this image has no gym map (%s).\n",path);return;
    }
    fclose(f);
    if(strlen(sv.name)>=sizeof(back_map)){Con_Printf("Gym: the place's name is too long to come back to.\n");return;}
    if(!(entry=(aw_save_t *)AW_TryMalloc(sizeof(*entry))) || !AW_SaveSnapshot(entry)){
        if(entry){free(entry);entry=NULL;}
        Con_Printf("Gym: the game cannot be recorded here (a load, a window, a fight or a place that cannot be saved); "
                   "try where you can save.\n");return;
    }
    chain();chain_load();
    memcpy(back_map,sv.name,strlen(sv.name)+1);VectorCopy(p->v.origin,back_origin);   /* its length checked above */VectorCopy(cl.viewangles,back_angles);
    back_intro=AW_MapPathIs(sv.modelname,"intro_docks") || AW_MapPathIs(sv.modelname,"intro_docks-chim");
    back_move=p->v.movetype;entry_health=p->v.health;
    v=GetEdictFieldValue(p,"aw_hand_goal");back_hand_goal=v?v->_float:0;
    v=GetEdictFieldValue(p,"aw_torch");back_torch=v?v->_float:0;
    session=1;returning=0;arrive_said=0;memset(&box,0,sizeof(box));arm();
    {char d[96];snprintf(d,sizeof(d),"from %s at %.0f %.0f %.0f",back_map,back_origin[0],back_origin[1],back_origin[2]);
     log_event("enter",d);}
    state_row("enter");log_flush();
    Con_Printf("Gym: entering the stats gym from %s (the same character: every gain counts).\n",back_map);
    /* SAVE-ANCESTRY-75: the debug-use mark (kept apart from the snapshot, which the visit restores) */
    AW_DebugUse(AW_DEBUG_USE_GYM);
    Cbuf_InsertText("map " AW_GYM_MAP "\n");
}
static void leave(void){
    edict_t *p=player();char go[64];
    if(!session || returning){Con_Printf("Gym: no gym visit to leave.\n");return;}
    if(AW_SceneMapSize(back_map,NULL,0)<124){Con_Printf("Gym: %s cannot be loaded; you stay (the record is kept).\n",back_map);return;}
    if(!AW_RegionSelect(back_map,back_origin,back_intro)){Con_Printf("Gym: the way back is not available; you stay.\n");return;}
    if(wo.on)workout_end("leave");
    if(mv.on)move_end("leave");
    if(cs.on)cast_end("leave");
    if(rg.on)ring_end("leave");                          /* the partner's fight ends before it is taken away */
    if(fl.on)fall_end("leave");
    spawned_out();
    clean("leave");
    /* the return record: the entry's world (its actors, story, place), the character and the state as they leave */
    if(!(back=(aw_save_t *)AW_TryMalloc(sizeof(*back)))){Con_Printf("Gym: no memory for the way back; you stay.\n");return;}
    *back=*entry;back->state=aw_state;memset(&back->state.items,0,sizeof(back->state.items));
    back->character=aw_character;back->actors=NULL;back->actor_count=back->actor_capacity=0;
    if(!AW_ItemsClone(&back->state.items,&aw_state.items) || !AW_SaveActorsCopy(back,entry->actors,entry->actor_count)){
        AW_SaveRelease(back);free(back);back=NULL;Con_Printf("Gym: no memory for the way back; you stay.\n");return;}
    leave_health=p?p->v.health:aw_character.current[0];
    state_row("leave");log_event("leave",back_map);log_flush();
    returning=1;
    AW_SaveSnapshotRestore(back);    /* as the gallery: the record in place before the map loads */
    snprintf(go,sizeof(go),"map %s\n",back_map);Cbuf_InsertText(go);
}
static void gym_spawn(edict_t *p){
    eval_t *v;
    if(!session)return;
    if(returning){
        if(strcmp(sv.name,back_map)){returning=0;Con_Printf("Gym: %s did not load; dbg gym leave again.\n",back_map);return;}
        AW_SaveSnapshotRestore(back);
        VectorCopy(back_origin,p->v.origin);VectorCopy(back_origin,p->v.oldorigin);VectorCopy(vec3_origin,p->v.velocity);
        VectorCopy(back_angles,p->v.angles);VectorCopy(back_angles,p->v.v_angle);VectorCopy(back_angles,cl.viewangles);
        p->v.movetype=back_move;p->v.health=leave_health;
        if((v=GetEdictFieldValue(p,"aw_hand_goal")))v->_float=back_hand_goal;
        if((v=GetEdictFieldValue(p,"aw_torch")))v->_float=back_torch;
        p->v.fixangle=1;SV_LinkEdict(p,false);
        state_row("back");log_event("back",back_map);log_flush();
        Con_Printf("Gym: back in %s; Security %d, level %d (dbg gym state compares).\n",back_map,aw_character.skills[18],
                   aw_character.level);
        session_end("back",0);
        return;
    }
    if(!strcmp(sv.name,AW_GYM_MAP)){
        box.lock=0;box.armed=0;
        /* the arrival keeps the health he came in with (recorded in enter()): the scene's spawn has just set the sheet's
         * health or its maximum (aw_scene.c, a map without a door), and the sheet lags the entity in play (aw_levelup.c:
         * "health lives on the player entity in play"); the sheet follows, so the first gym frame reads the same value */
        if(entry_health>0){p->v.health=entry_health;if(aw_character.valid)aw_character.current[0]=entry_health;}
        state_row("arrive");log_event("arrive",AW_GYM_MAP);log_flush();
        if(!arrive_said++){
            Con_Printf("Gym: in the stats gym. dbg gym or F2: the menu; dbg gym leave: back with every gain.\n");
            AW_UISubtitle("Stats gym","F2: help. dbg gym leave: back with every gain.",4);
        }
        return;
    }
    /* any other way out of the gym (dbg tp, a load of a map): the visit ends there, the gym copies taken out */
    Con_Printf("Gym: the gym was left without dbg gym leave: the visit ends here (gains kept, gym copies taken out).\n");
    session_end("left",1);
}

/* ---- the report ---- */
static void report(void){
    const aw_character_t *a,*b=&aw_character;int i,n=0;
    if(!entry){Con_Printf("Gym: no entry record (dbg gym enters the gym and records it).\n");return;}
    a=&entry->character;
    Con_Printf("Gym report: value: entry -> now (difference)\n");
    if(a->level!=b->level){Con_Printf("  Level: %d -> %d (%+d)\n",a->level,b->level,b->level-a->level);n++;}
    if(a->level_progress!=b->level_progress){Con_Printf("  Level progress: %d -> %d\n",a->level_progress,b->level_progress);n++;}
    for(i=0;i<8;i++)if(a->attributes[i]!=b->attributes[i]){
        Con_Printf("  %s: %d -> %d (%+d)\n",AW_StatsAttributeName(i),a->attributes[i],b->attributes[i],b->attributes[i]-a->attributes[i]);n++;}
    for(i=0;i<27;i++)if(a->skills[i]!=b->skills[i] || fabs(a->progress[i]-b->progress[i])>.00005f){
        Con_Printf("  %s: %d -> %d (%+d), progress %.4f -> %.4f\n",AW_StatsSkillName(i),a->skills[i],b->skills[i],
                   b->skills[i]-a->skills[i],a->progress[i],b->progress[i]);n++;}
    for(i=0;i<3;i++)if(fabs(a->maximum[i]-b->maximum[i])>.05f){
        Con_Printf("  %s maximum: %.0f -> %.0f\n",i==0?"Health":i==1?"Magicka":"Fatigue",a->maximum[i],b->maximum[i]);n++;}
    Con_Printf("  %d values differ; checksum %08lx -> %08lx\n",n,state_checksum(a),state_checksum(b));
    {char d[64];snprintf(d,sizeof(d),"%d values differ",n);log_event("report",d);}
}
static void reset(void){
    edict_t *p=player();
    if(!AW_GymActive() || !entry || !p){Con_Printf("Gym: dbg gym reset works in the gym.\n");return;}
    if(wo.on)workout_end("reset");
    if(mv.on)move_end("reset");
    if(cs.on)cast_end("reset");
    if(rg.on)ring_end("reset");
    if(fl.on)fall_end("reset");
    clean("reset");
    state_row("reset-before");
    AW_CombatEquipmentStore();AW_SaveSnapshotRestore(entry);AW_CombatEquipmentChanged();
    p->v.health=entry_health;box.lock=0;box.armed=0;
    state_row("reset-after");log_event("reset","the entry state put back");log_flush();
    Con_Printf("Gym: reset: the state you entered with is back (checksum %08lx).\n",state_checksum(&aw_character));
}
static void state_command(const char *tag){
    char a[64],s[160];
    state_text(&aw_character,a,s,sizeof(s));
    Con_Printf("Gym state%s%s: level %d, checksum %08lx, Security %d (progress %.4f)\nGym state: attributes %s\n"
               "Gym state: skills %s\n",tag?" ":"",tag?tag:"",aw_character.level,state_checksum(&aw_character),
               aw_character.skills[18],aw_character.progress[18],a,s);
    state_row(tag?tag:"check");log_flush();
}

/* ---- the help and the menu ---- */
static const char help_text[]=
    "Stats gym (docs/STATS_GYM.md): gains go back with you. dbg gym WORD:\n"
    " leave: back where you came from | reset: as you came in\n"
    " report: entry and now | state [TAG]: numbers, checksum\n"
    " log on [TAG] / off: the CSV log, saves/gym-NNN.csv\n"
    " seed NUM|random: the rolls' and fights' seed | pace FRAMES: a step every FRAMES frames\n"
    " security pick LEVEL TRIES [PICK] / probe TRIES [PROBE] [TRAP] / both LEVEL TRIES [TRAP]\n"
    " security world TRIES [TOOL]: your tool at a real lock\n"
    " box LEVEL [TRAP|none]: the box by hand | kits [WORD]: by training type\n"
    " give KIT [cond N] / ditch KIT|all: gym copies\n"
    " spawn [ID [model]]: anyone at the ring, script off; Hostile / Not hostile\n"
    " menu: each skill's station, then how many | stop: ends a station\n"
    " run LAPS / jump TIMES: Athletics, Acrobatics | fall TIMES [HEIGHT]: in the shaft\n"
    " cast TRIES [rest|potion ID]: the selected spell\n"
    " ring strike|take|block [BLOWS] / shoot [SHOTS] [bow|crossbow|thrown]: the spawned one, held\n"
    " spar [ID] [SECONDS] [rounds R] [death]: a free fight\n"
    " F2: this help";
static void help(int box_too){
    Con_Printf("%s\n",help_text);
    if(box_too)AW_MsgBoxShow(help_text,NULL,0);
}
static int gym_key(int key){
    if(key!=K_F2 || !AW_GymActive())return 0;
    help(1);return 1;
}
static void box_command(int argc){
    if(!AW_GymActive()){Con_Printf("Gym: the box is in the gym.\n");return;}
    if(wo.on){Con_Printf("Gym: a workout runs (dbg gym security stop).\n");return;}
    box.lock=argc>=3?Q_atoi(Cmd_Argv(2)):0;if(box.lock<0)box.lock=0;if(box.lock>100)box.lock=100;
    box.armed=0;box.trap[0]=0;
    if(argc>=4 && Q_strcasecmp(Cmd_Argv(3),"none")){snprintf(box.trap,sizeof(box.trap),"%s",Cmd_Argv(3));box.armed=1;}
    {char d[96];snprintf(d,sizeof(d),"lock %d, trap %s",box.lock,box.armed?box.trap:"none");log_event("box",d);
     Con_Printf("Gym: the box: %s.\n",d);}
}
static void security_command(int argc){
    char *w=argc>=3?Cmd_Argv(2):"";
    if(!Q_strcasecmp(w,"stop")){if(wo.on)workout_end("stopped");else Con_Printf("Gym: no workout runs.\n");return;}
    if(!Q_strcasecmp(w,"pick") && argc>=5){workout_start(W_PICK,Q_atoi(Cmd_Argv(3)),Q_atoi(Cmd_Argv(4)),argc>=6?Cmd_Argv(5):NULL,NULL);return;}
    if(!Q_strcasecmp(w,"probe") && argc>=4){
        workout_start(W_PROBE,0,Q_atoi(Cmd_Argv(3)),argc>=5?Cmd_Argv(4):NULL,argc>=6?Cmd_Argv(5):NULL);return;}
    if(!Q_strcasecmp(w,"both") && argc>=5){workout_start(W_BOTH,Q_atoi(Cmd_Argv(3)),Q_atoi(Cmd_Argv(4)),NULL,argc>=6?Cmd_Argv(5):NULL);return;}
    if(!Q_strcasecmp(w,"world") && argc>=4){world_start(Q_atoi(Cmd_Argv(3)),argc>=5?Cmd_Argv(4):NULL);return;}
    Con_Printf("dbg gym security pick LEVEL TRIES [PICK] / probe TRIES [PROBE] [TRAP] / both LEVEL TRIES [TRAP] / "
               "world TRIES [TOOL] / stop\n");
}
static void command(void){
    int argc=Cmd_Argc();char *w=argc>=2?Cmd_Argv(1):"";
    if(!*w){if(session && AW_GymActive())help(0);else enter();return;}
    if(!Q_strcasecmp(w,"help")){help(AW_GymActive());return;}
    if(!Q_strcasecmp(w,"leave") || !Q_strcasecmp(w,"exit")){leave();return;}
    if(!Q_strcasecmp(w,"reset")){reset();return;}
    if(!Q_strcasecmp(w,"report")){report();log_flush();return;}
    if(!Q_strcasecmp(w,"state")){state_command(argc>=3?Cmd_Argv(2):NULL);return;}
    if(!Q_strcasecmp(w,"log")){
        if(argc>=3 && !Q_strcasecmp(Cmd_Argv(2),"on")){chain_load();log_on(argc>=4?Cmd_Argv(3):NULL);return;}
        if(argc>=3 && !Q_strcasecmp(Cmd_Argv(2),"off")){log_off();return;}
        Con_Printf("Gym: the log is %s%s\n",log_file?"on: ":"off",log_file?log_path:"");return;
    }
    if(!Q_strcasecmp(w,"seed") && argc>=3){
        /* GYM-SEED-NOT-COMBAT-DICE-74: the fights' rolls too. A fight rolls on its own generator (xorshift32,
         * aw_combat_rules.c), seeded at each encounter from aw_combat_seed (aw_combat.c; 0: a new seed each fight),
         * never from srand; the arena sets the same cvar for its replays (aw_arena.c). Its low 24 bits, exact in the
         * float cvar (0 as 1: 0 there means a new seed each fight); it stays set after the gym, as dbg combat seed.
         * Without this command the gym's fights draw their seeds as in play.
         * GYM-SEED-RANDOM-75: dbg gym seed random is that unseeded run on purpose, after a seeded one too: the fights'
         * seed back to 0 (each fight draws its own, logged by on_encounter as a "fight seed" row and a console line), the
         * game's rolls left on their generator as it runs (the boot's seed in a session that set none). */
        unsigned long fight_seed;
        int unseeded=!Q_strcasecmp(Cmd_Argv(2),"random");
        if(unseeded){seed_set=-1;fight_seed=0;}
        else{
            seed_set=Q_atoi(Cmd_Argv(2));srand((unsigned)seed_set);
            fight_seed=(unsigned long)seed_set&0xffffffUL;if(!fight_seed)fight_seed=1;
        }
        Cvar_SetValue("aw_combat_seed",(float)fight_seed);
        if(unseeded){
            log_event("seed","random; fights 0: each draws its own, a fight seed row each");log_flush();
            Con_Printf("Gym: random seed random (as aw_seed): unseeded; fight seed 0, each fight draws its own and logs it.\n");
        }else{
            {char d[64];snprintf(d,sizeof(d),"%ld; fights %lu",seed_set,fight_seed);log_event("seed",d);log_flush();}
            Con_Printf("Gym: random seed %ld (as aw_seed); fight seed %lu (as dbg combat seed).\n",seed_set,fight_seed);
        }
        return;
    }
    if(!Q_strcasecmp(w,"pace") && argc>=3){
        int n=Q_atoi(Cmd_Argv(2));pace=n<1?1:n>100?100:n;
        {char d[32];snprintf(d,sizeof(d),"%d frames a try",pace);log_event("pace",d);log_flush();}
        Con_Printf("Gym: one try every %d frames.\n",pace);return;
    }
    if(!Q_strcasecmp(w,"security")){security_command(argc);return;}
    if(!Q_strcasecmp(w,"box")){box_command(argc);return;}
    if(!Q_strcasecmp(w,"kits")){kits(argc>=3?Cmd_Argv(2):NULL);return;}
    if(!Q_strcasecmp(w,"give") && argc>=3){
        float condition=-1;
        if(argc>=5 && !Q_strcasecmp(Cmd_Argv(3),"cond")){int c=Q_atoi(Cmd_Argv(4));condition=(c<0?0:c>100?100:c)/100.0f;}
        give_kit(Cmd_Argv(2),condition);return;
    }
    if(!Q_strcasecmp(w,"ditch") && argc>=3){ditch(Cmd_Argv(2));return;}
    if(!Q_strcasecmp(w,"spawn")){spawn_command(argc);return;}
    if(!Q_strcasecmp(w,"menu")){menu_command();return;}
    if(!Q_strcasecmp(w,"run")){move_start(MV_RUN,argc>=3?Q_atoi(Cmd_Argv(2)):1);return;}
    if(!Q_strcasecmp(w,"jump")){move_start(MV_JUMP,argc>=3?Q_atoi(Cmd_Argv(2)):1);return;}
    if(!Q_strcasecmp(w,"cast") && argc>=3){cast_start(Q_atoi(Cmd_Argv(2)),argc>=4?Cmd_Argv(3):NULL,argc>=5?Cmd_Argv(4):NULL);return;}
    if(!Q_strcasecmp(w,"ring") && argc>=3){
        char *r=Cmd_Argv(2);int role=!Q_strcasecmp(r,"strike")?RG_STRIKE:!Q_strcasecmp(r,"take")?RG_TAKE:
                                     !Q_strcasecmp(r,"block")?RG_BLOCK:RG_NONE;
        if(role==RG_NONE)Con_Printf("Usage: dbg gym ring strike|take|block [BLOWS]\n");
        else ring_start(role,argc>=4?Q_atoi(Cmd_Argv(3)):10,0);
        return;
    }
    if(!Q_strcasecmp(w,"shoot")){                        /* dbg gym shoot [SHOTS] [bow|crossbow|thrown] */
        char *a=argc>=3?Cmd_Argv(2):"";
        if(*a>='0' && *a<='9')shoot_start(Q_atoi(a),argc>=4?Cmd_Argv(3):NULL);
        else shoot_start(10,*a?a:NULL);
        return;
    }
    if(!Q_strcasecmp(w,"spar")){spar_command(argc);return;}   /* GYM-MENU-SPAR-PICKER-75 */
    if(!Q_strcasecmp(w,"fall")){fall_start(argc>=3?Q_atoi(Cmd_Argv(2)):3,argc>=4?Cmd_Argv(3):NULL);return;}
    if(!Q_strcasecmp(w,"stop")){
        if(mv.on)move_end("stopped");else if(cs.on)cast_end("stopped");else if(rg.on)ring_end("stopped");
        else if(fl.on)fall_end("stopped");
        else if(wo.on)workout_end("stopped");
        else Con_Printf("Gym: no station runs.\n");
        return;
    }
    Con_Printf("dbg gym: unknown \"%s\" (dbg gym help).\n",w);
}

/* ---- New Game ---- */
static void gym_reset(int new_game){
    (void)new_game;
    if(session || wo.on)log_event("newgame","a new game: the gym visit ends");
    if(mv.on){if(mv.kind==MV_RUN)aw_move_force_run=mv.force_run;else aw_move_force_jump=mv.force_jump;}
    memset(&mv,0,sizeof(mv));memset(&cs,0,sizeof(cs));memset(&rg,0,sizeof(rg));partner_num=0;partner_id[0]=0;
    memset(&fl,0,sizeof(fl));
    memset(&wo,0,sizeof(wo));free_record(&entry);free_record(&back);session=returning=0;memset(&box,0,sizeof(box));
    gear_kept=0;stripped=0;pace=1;spawned_here=0;
    memset(&spar_asked,0,sizeof(spar_asked));length_skill=-1;length_kind=length_n=length_count=0;length_words[0]=0;
    arm();
}
static unsigned long gym_digest(void){
    int s[14];s[0]=session;s[1]=returning;s[2]=wo.on;s[3]=box.lock+box.armed;s[4]=pace;s[5]=(int)stripped;s[6]=mv.on;
    s[7]=cs.on;s[8]=rg.on;s[9]=fl.on;s[10]=rg.shoot;
    s[11]=rg.spar;s[12]=length_skill;s[13]=spar_asked.seconds+spar_asked.rounds+length_words[0];
    return AW_ResetHash(AW_RESET_SEED,s,sizeof(s));
}
/* DEBUG COSTS NOTHING BY DEFAULT: every hook is set only while it is needed, so a game that never uses the gym pays the
 * callers' pointer tests and nothing else: the arrival, the key, the box, the item reads and the focus rows while a gym
 * visit lasts; the try and skill-use observers and the frame while a workout runs or the log is on. The game's own
 * lock, open and icon hooks are chained at the first visit (chain()), never at start. */
/* GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74: the strike ring plays the attack button as the automated fight does
 * (DBG-NPCATTACK-NO-SWINGS-73); while it runs it is the button's owner, so with the inspect HUD on (dbg hud on, the
 * place rows of a still) its presses reach the hands instead of each being a pin (aw_inspect.h). It takes and lets go of
 * its own name in the inspect HUD's list: the stance request of its own dbg ready (aw_fight.c), which runs after this,
 * no longer writes "no owner" over it (the v0.0.74-dev2 play: three presses, three pins, no blow) */
static const char ring_owner[]="dbg gym ring";
static void arm(void){
    int listen=wo.on || mv.on || cs.on || rg.on || fl.on || log_file;
    AW_InspectAttackOwn(ring_owner,rg.on && rg.role==RG_STRIKE);
    aw_gym_spawn=session?gym_spawn:NULL;aw_gym_key=session?gym_key:NULL;
    aw_trap_extra=session?box_trap:NULL;aw_trap_extra_gone=session?box_trap_gone:NULL;
    aw_inventory_gym_item=session?gym_item:NULL;aw_focus_own_rows=session?own_rows:NULL;aw_spawn_seen=session?spawn_seen:NULL;
    aw_gym_frame=listen?frame:NULL;
    aw_security_try=listen?on_try:NULL;aw_levelup_use_seen=listen?on_use:NULL;aw_cast_seen=listen?on_cast:NULL;
    aw_combat_blow_seen=listen?on_blow:NULL;aw_combat_ring=rg.on?ring_role:NULL;aw_move_fall_seen=listen?on_fall:NULL;
    aw_combat_shot_seen=listen?on_shot:NULL;aw_combat_encounter_seen=listen?on_encounter:NULL;
}
void AW_GymInit(void){
    Cmd_AddCommand("aw_gym",command);
    AW_ResetRegister("gym",gym_reset,gym_digest);
    arm();
}
