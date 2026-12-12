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
 * Cost (DEBUG COSTS NOTHING BY DEFAULT): off, every hook is NULL (arm()): the callers' one pointer test at a try, a skill
 * use, a trap look-up, an item read, the frame, a spawn and a key, and nothing resident but this file's statics (about
 * 2 KB); no file access until dbg gym log on; the game's lock, open and icon hooks are chained only at the first visit;
 * the entry record (a saved game in memory, as the gallery's) only while in the gym. With the log on: one fputs a row,
 * flushed once a frame that wrote rows (the C library's buffer). Its row: docs/performance/DEBUG_COST.md
 * (DEBUG-ZERO-COST-DEFAULT-73). */
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "quakedef.h"
#include "aw_gym.h"
#include "aw_save.h"
#include "aw_character.h"
#include "aw_region.h"
#include "aw_mappath.h"
#include "aw_tryalloc.h"
#include "aw_inventory.h"
#include "aw_security.h"
#include "aw_hinged_door.h"
#include "aw_combat.h"
#include "aw_msgbox.h"
#include "aw_reset.h"
#include "aw_statswin.h"
#include "aw_format.h"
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

/* ---- the player's own gear while gym copies are worn ---- */
static char gear_id[AW_INVENTORY_SLOTS][64];
static int gear_kept;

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
    log_line("# fast_ram_note,the session's own setting (the game needs 32 MB Fast)\n");
    header_settings();
    if(aw_character.valid && aw_character.clas>=0 && aw_character.clas<AW_CharacterClassCount()){
        const aw_class_t *k=&aw_classes[aw_character.clas];char s[64];int o=0;
        for(i=0;i<10;i++)o+=snprintf(s+o,sizeof(s)-o,"%s%d",i?" ":"",k->skills[i]);
        log_line("# class,%s,%d,%s\n",k->id,k->special,s);
    }else log_line("# class,none,-1,\n");
    log_line("# columns,try,seq,hours,mode,tool_kind,tool,quality,uses_before,uses,reference,level,trap,cost,agility,luck,"
             "security,fatigue_term,fatigue,fatigue_max,chance,roll,result\n");
    log_line("# columns,skilluse,seq,hours,mode,skill,use,scale,skill_before,progress_before,skill_after,progress_after,"
             "result,level\n");
    log_line("# columns,event,seq,hours,mode,what,detail\n");
    log_line("# columns,state,seq,hours,mode,tag,level,level_progress,checksum,attributes,skills,progress_security,"
             "health,magicka,fatigue\n");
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
static void gear_remember(void){
    int k;
    if(gear_kept)return;
    for(k=0;k<AW_INVENTORY_SLOTS;k++)
        snprintf(gear_id[k],sizeof(gear_id[k]),"%s",strncmp(aw_state.inventory.equipped[k],AW_GYM_ITEM_PREFIX,PREFIX_LEN)?
                 aw_state.inventory.equipped[k]:"");
    gear_kept=1;
}
static void gear_back(void){
    aw_inventory_item_t it;int k,n=0;
    if(!gear_kept)return;
    AW_CombatEquipmentStore();
    for(k=0;k<AW_INVENTORY_SLOTS;k++){
        if(!gear_id[k][0] || AW_InventoryEquipped(&aw_state,gear_id[k]))continue;
        if(AW_StateGet(&aw_state,AW_ITEM,gear_id[k])>0 && AW_InventoryRead(gear_id[k],&it) && AW_InventoryEquip(&aw_state,&it))n++;
    }
    AW_CombatEquipmentChanged();gear_kept=0;
    if(n)Con_Printf("Gym: your own gear is back on (%d).\n",n);
}
/* every gym copy (only those whose base id starts with ONLY, when given) out of the inventory: unequipped, then taken */
static long items_out(const char *only){
    int i,k;long n=0;char id[64];
    AW_CombatEquipmentStore();
    for(i=0;i<aw_state.items.count;i++){
        const char *x=AW_ITEM_ID(&aw_state,i);int32_t c=AW_ITEM_ROW(&aw_state,i)->value;
        if(c<=0 || strncmp(x,AW_GYM_ITEM_PREFIX,PREFIX_LEN) || (only && strncmp(x+PREFIX_LEN,only,strlen(only))))continue;
        snprintf(id,sizeof(id),"%s",x);
        for(k=0;k<AW_INVENTORY_SLOTS;k++)if(!strcmp(aw_state.inventory.equipped[k],id))AW_InventoryUnequip(&aw_state,id);
        if(AW_ItemAdd(&aw_state,id,-c))n+=c;
    }
    AW_CombatEquipmentChanged();
    return n;
}
static void clean(const char *why){
    long n=items_out(NULL);char d[80];
    gear_back();
    snprintf(d,sizeof(d),"%ld gym copies taken out",n);log_event(why,d);
    if(n)Con_Printf("Gym: %ld gym copies taken out (%s).\n",n,why);
}
static int give(const char *base,int count,float condition){
    char id[64];aw_inventory_item_t it;
    gym_id(base,id,sizeof(id));
    if(count<1 || !AW_InventoryRead(id,&it) || !AW_ItemAdd(&aw_state,id,count))return 0;
    if(condition>=0)AW_InventorySetCondition(id,condition);
    return 1;
}

/* ---- the kits (DBG-GYM-KITS-73): built from the item catalogue when asked, nothing resident ---- */
#define KIT_TOOLS 16
typedef struct {int n;char id[KIT_TOOLS][64];int kind[KIT_TOOLS];float quality[KIT_TOOLS];int uses[KIT_TOOLS];} tools_t;
static void each_tool(void *ctx,const aw_inventory_item_t *it){
    tools_t *t=(tools_t *)ctx;int i;
    if(!(it->flags&AW_INV_TOOL) || (it->tool_kind!=AW_TOOL_PICK && it->tool_kind!=AW_TOOL_PROBE) || t->n>=KIT_TOOLS ||
       !strncmp(it->id,"aw_",3))return;
    for(i=0;i<t->n;i++)if(t->kind[i]==it->tool_kind && fabs(t->quality[i]-it->tool_quality)<.001f)return;   /* one a quality */
    snprintf(t->id[t->n],64,"%s",it->id);t->kind[t->n]=it->tool_kind;t->quality[t->n]=it->tool_quality;
    t->uses[t->n]=(int)(it->health+.5f);t->n++;
}
static int security_tools(tools_t *t){memset(t,0,sizeof(*t));return AW_InventoryScan(each_tool,t)<0?-1:t->n;}
static void kits(const char *word){
    tools_t t;int i;
    if(word && *word && !strstr("security lockpick probe locks traps",word)){
        Con_Printf("Gym kits matching \"%s\": none (M1 has the security kit; the others follow).\n",word);return;
    }
    Con_Printf("Gym kits, by training type (gym copies only: \"Gym: ...\", value 0, the original's stats):\n");
    Con_Printf(" SECURITY (Security: picking and probing)\n  security: a lockpick and a probe of every quality\n");
    if(security_tools(&t)<0){Con_Printf("   (the item catalogue could not be read)\n");return;}
    for(i=0;i<t.n;i++)Con_Printf("   %-6s %-24s quality %.2f, %d uses\n",t.kind[i]==AW_TOOL_PICK?"pick":"probe",t.id[i],
                                 t.quality[i],t.uses[i]);
    Con_Printf(" (more training types after M1: STATS-GYM-73 M2)\n");
}
static void give_kit(char *kit,float condition){
    tools_t t;int i,n=0;char d[80];
    if(!AW_GymActive()){Con_Printf("Gym: kits are given in the gym only (dbg gym first).\n");return;}
    if(Q_strcasecmp(kit,"security")){Con_Printf("Gym: no kit \"%s\" (dbg gym kits).\n",kit);return;}
    if(security_tools(&t)<=0){Con_Printf("Gym: no lockpick or probe in the item catalogue.\n");return;}
    gear_remember();
    for(i=0;i<t.n;i++)n+=give(t.id[i],1,condition);
    snprintf(d,sizeof(d),"kit security, %d copies, condition %s",n,condition>=0?"set":"full");log_event("give",d);
    Con_Printf("Gym: the security kit given (%d gym copies%s). dbg gym ditch security takes it out.\n",n,
               condition>=0?", condition set":"");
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
    memcpy(r+64,"aw_gym_box",10);           /* a record id in the id field: no measured box (the brush is aimed) */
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
    log_line("try,%lu,%.4f,%s,%s,%s,%.4f,%d,%d,%u,%d,%s,%d,%.3f,%.3f,%.3f,%.6f,%.3f,%.3f,%.5f,%d,%s\n",++log_seq,hours(),
             mode(),x->probe?"probe":"pick",x->tool,x->quality,x->uses_before,x->uses,x->reference,x->level,
             x->trap?x->trap:"",x->cost,x->agility,x->luck,x->security,x->fatigue_term,fcur,fmax,x->chance,x->roll,
             x->result>=0 && x->result<=2?result_name[x->result]:"?");
}
static void on_use(int sk,int use,float scale,int skill_before,float progress_before,int result){
    if(sk<0 || sk>=27)return;
    if(wo.on){wo.uses++;if(result>0)wo.raises++;}
    log_line("skilluse,%lu,%.4f,%s,%d,%d,%.3f,%d,%.6f,%d,%.6f,%d,%d\n",++log_seq,hours(),mode(),sk,use,scale,skill_before,
             progress_before,aw_character.skills[sk],aw_character.progress[sk],result,aw_character.level);
}

/* ---- the station and the aim ---- */
static void station(edict_t *p){
    float eye,dx,dz;
    p->v.origin[0]=AW_GYM_STATION_X;p->v.origin[1]=AW_GYM_STATION_Y;p->v.origin[2]=AW_GYM_STATION_Z;
    VectorCopy(p->v.origin,p->v.oldorigin);VectorCopy(vec3_origin,p->v.velocity);
    eye=p->v.origin[2]+p->v.view_ofs[2];
    dx=(float)(AW_GYM_BOX_X-13)-p->v.origin[0];dz=eye-(float)AW_GYM_BOX_Z;   /* the box's near face, its middle */
    p->v.angles[0]=(float)(atan2(dz,dx>1?dx:1)*180.0/M_PI);p->v.angles[1]=0;p->v.angles[2]=0;
    VectorCopy(p->v.angles,p->v.v_angle);VectorCopy(p->v.angles,cl.viewangles);
    p->v.fixangle=1;SV_LinkEdict(p,false);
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
    if(wo.on)workout_frame();
    log_flush();
}

/* ---- the session ---- */
static void free_record(aw_save_t **s){if(*s){AW_SaveRelease(*s);free(*s);*s=NULL;}}
static void session_end(const char *why,int clean_up){
    if(wo.on)workout_end(why);
    if(clean_up)clean(why);
    free_record(&entry);free_record(&back);
    session=returning=0;memset(&box,0,sizeof(box));arm();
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
    gear_kept=0;log_flush();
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
    Cbuf_InsertText("map " AW_GYM_MAP "\n");
}
static void leave(void){
    edict_t *p=player();char go[64];
    if(!session || returning){Con_Printf("Gym: no gym visit to leave.\n");return;}
    if(AW_SceneMapSize(back_map,NULL,0)<124){Con_Printf("Gym: %s cannot be loaded; you stay (the record is kept).\n",back_map);return;}
    if(!AW_RegionSelect(back_map,back_origin,back_intro)){Con_Printf("Gym: the way back is not available; you stay.\n");return;}
    if(wo.on)workout_end("leave");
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
    "Stats gym (docs/STATS_GYM.md): you are here as yourself; every gain counts and goes back with you.\n"
    " dbg gym leave: back where you came from, with every gain\n"
    " dbg gym reset: the state you came in with, back (logged)\n"
    " dbg gym report: entry, now and the difference of every value\n"
    " dbg gym log on [TAG] / off: the CSV log, saves/gym-NNN.csv (no log, no verdict)\n"
    " dbg gym seed SEED: the rolls' seed (as aw_seed), written in the log\n"
    " dbg gym state [TAG]: the character's numbers and checksum\n"
    " dbg gym security pick LEVEL TRIES [PICK] / probe TRIES [PROBE] [TRAP] / both LEVEL TRIES [TRAP] / stop\n"
    " dbg gym security world TRIES [TOOL]: outside the gym, your own tool, at the real lock you aim at\n"
    " dbg gym pace FRAMES: one try every FRAMES frames (1: every frame)\n"
    " dbg gym box LEVEL [TRAP|none]: the box set by hand (E opens it, the attack key picks or probes)\n"
    " dbg gym kits [WORD] / give KIT [cond N] / ditch KIT|all: gym copies only\n"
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
        seed_set=Q_atoi(Cmd_Argv(2));srand((unsigned)seed_set);
        {char d[32];snprintf(d,sizeof(d),"%ld",seed_set);log_event("seed",d);log_flush();}
        Con_Printf("Gym: random seed %ld (as aw_seed).\n",seed_set);return;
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
    if(!Q_strcasecmp(w,"ditch") && argc>=3){
        long n;char *k=Cmd_Argv(2);
        if(!Q_strcasecmp(k,"all"))n=items_out(NULL);
        else if(!Q_strcasecmp(k,"security"))n=items_out("pick_")+items_out("probe_")+items_out("skeleton_key");
        else{Con_Printf("Gym: no kit \"%s\" (dbg gym kits).\n",k);return;}
        {char d[64];snprintf(d,sizeof(d),"%s: %ld gym copies",k,n);log_event("ditch",d);log_flush();}
        if(!strcmp(k,"all"))gear_back();
        Con_Printf("Gym: %ld gym copies taken out.\n",n);return;
    }
    Con_Printf("dbg gym: unknown \"%s\" (dbg gym help).\n",w);
}

/* ---- New Game ---- */
static void gym_reset(int new_game){
    (void)new_game;
    if(session || wo.on)log_event("newgame","a new game: the gym visit ends");
    memset(&wo,0,sizeof(wo));free_record(&entry);free_record(&back);session=returning=0;memset(&box,0,sizeof(box));
    gear_kept=0;pace=1;arm();
}
static unsigned long gym_digest(void){
    int s[5];s[0]=session;s[1]=returning;s[2]=wo.on;s[3]=box.lock+box.armed;s[4]=pace;
    return AW_ResetHash(AW_RESET_SEED,s,sizeof(s));
}
/* DEBUG COSTS NOTHING BY DEFAULT: every hook is set only while it is needed, so a game that never uses the gym pays the
 * callers' pointer tests and nothing else: the arrival, the key, the box, the item reads and the focus rows while a gym
 * visit lasts; the try and skill-use observers and the frame while a workout runs or the log is on. The game's own
 * lock, open and icon hooks are chained at the first visit (chain()), never at start. */
static void arm(void){
    int listen=wo.on || log_file;
    aw_gym_spawn=session?gym_spawn:NULL;aw_gym_key=session?gym_key:NULL;
    aw_trap_extra=session?box_trap:NULL;aw_trap_extra_gone=session?box_trap_gone:NULL;
    aw_inventory_gym_item=session?gym_item:NULL;aw_focus_own_rows=session?own_rows:NULL;
    aw_gym_frame=listen?frame:NULL;
    aw_security_try=listen?on_try:NULL;aw_levelup_use_seen=listen?on_use:NULL;
}
void AW_GymInit(void){
    Cmd_AddCommand("aw_gym",command);
    AW_ResetRegister("gym",gym_reset,gym_digest);
    arm();
}
