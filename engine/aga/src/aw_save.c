/* SPDX-License-Identifier: GPL-2.0-or-later
 * Character folders, bounded slots and two validated generations per slot.
 * Writing the inactive generation never renames or truncates the active one. */
#include "quakedef.h"
#include "aw_save.h"
#include "aw_savedisk.h"	/* a save on a drive the player names (SAVEGAME-ANY-DRIVE-77) */
#include "aw_scriptpath.h"	/* its path rules and disk errors, and aw_editdisk.h's volume binding */
#include "aw_combat.h"
#include "aw_saved_equipment.h"
#include "aw_region.h"
#include "aw_maps.h"
#include "aw_tryalloc.h"	/* the 256 KB save buffers: malloc would trap on a full machine (SDK-MALLOC-TRAPS-52) */
#include "aw_ledger.h"
#include "aw_jhist.h"	/* the dated journal history, feature 128 (JOURNAL-ORIGINAL-VIEW-59) */
#include "aw_vanish.h"	/* dbg vanish is never saved (DBG-VANISH-72) */
#include "aw_saveslot.h"	/* a slot's file and label (DBG-SAVE-LOAD-CONSOLE-75) */
#include "aw_debuguse.h"	/* the debug-use mark every save carries (SAVE-ANCESTRY-75) */
#include "aw_placemark.h"	/* the fact that a save's rows say what their places are (OUTDOOR-CREATURES-REGRESSION-66) */
#include "aw_savelist.h"	/* a slot's head for the save list, a manual save's title (SAVE-SLOT-TITLES-SHOWN-77) */
/* CELL-CHANGES-59 slice 7: 1 while a save of other game data is loaded (aw_mwhost.c leaves out what names another
 * build's table rows: the known-topic bits by row); the hooks (aw_mwhost.c binds them; NULL: a save of other game
 * data is refused as before, nothing is migrated) */
int aw_save_migrating;
int (*aw_save_other_ok)(void);
int (*aw_save_ident_refresh)(struct aw_ledger_s *ledger);
long (*aw_save_migrate)(struct aw_ledger_s *ledger,void *dropped);
int (*aw_save_drop_actor_records)(void);
int (*aw_save_actor_ids)(const unsigned char *actors,int bytes,int other);   /* SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76 */
void (*aw_save_notice)(const char *line);
void (*aw_save_new_game)(void);
void (*aw_save_load_started)(void);   /* DBG-VANISH-72 (aw_vanish.c): a load ends dbg vanish */
void (*aw_save_actor_loaded)(struct edict_s *e);   /* MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68 (aw_mwhost.c) */
static int pending_other;
#ifdef AMIGA
#include <proto/dos.h>
#else
#include <dirent.h>
#endif
#include <sys/stat.h>
#include <time.h>
#include <errno.h>
static aw_save_t world,pending;
/* The world-state change list of a save (feature 8): written from aw_actors.c's export, read back at a load and
 * handed to its import before the window spawns (static: off the Amiga task stack). */
static aw_changes_t save_changes,pending_changes;
/* a loaded save's world change list (feature 32, CELL-CHANGES-59), handed to the session's list at the load */
static aw_ledger_t pending_ledger;
static aw_jhist_t pending_jhist;
/* the actor record's block (feature 16): MAP-EXPLORED-SAVE-BLOCK-66, a buffer of aw_save_block_kb taken only while a
 * save is written (encode_world) and one of the loaded block's own size while a load waits for its spawn (the decoder
 * takes it, AW_SaveSpawn gives it back); before, two fixed 32 KB buffers lived for the whole game */
static int loading,scheduled,content_ready;
/* SAVE-LOAD-TURNS-VIEW-ONE-STEP-79: the server tells the client where to look in whole degrees and then in steps of 360/256
 * (common.c MSG_WriteAngle), so a loaded game looked up to 2.4 degrees beside its save, and a save of it lost as much
 * again. The save holds the view exactly: a message read while the server's own player still looks exactly as the
 * save says gives the client the save's numbers. The messages themselves stay as they are. A turn by a script gives the
 * server's player other numbers, however near, so it is read as sent and ends this. The first frames of play end it too,
 * and so do the next place's spawn and the end of the session: a demo's messages come with no player here. */
extern void (*aw_view_restored)(float *angles);   /* cl_parse.c svc_setangle */
#define VIEW_SAID_FRAMES 3
static float view_saved[2];                       /* pitch, yaw */
static int view_due;                              /* 0 none, else 1 and the frames of play since the load */
static edict_t *view_player(void){return sv.active && !cls.demoplayback && svs.clients?svs.clients[0].edict:NULL;}
static void view_restored(float *angles){
    edict_t *e;
    if(!view_due)return;
    e=view_player();
    if(!e || e->v.angles[0]!=view_saved[0] || e->v.angles[1]!=view_saved[1]){view_due=0;return;}
    angles[0]=view_saved[0];angles[1]=view_saved[1];
}
static void view_restored_tick(void){
    if(view_due && (!view_player() || (cls.signon==SIGNONS && ++view_due>VIEW_SAID_FRAMES)))view_due=0;
}
static int pending_list_in;   /* 1 once the waiting load's world change list is the session's (AW_SaveSpawn) */
static double last_auto,settle;
static byte content_id[32];
static cvar_t autosaves={"aw_autosaves","5",true};
static cvar_t save_block={"aw_save_block_kb","64",true};
/* SAVE-ACTOR-ROWS-256-66: the saved actor rows grow with the game (aw_save.h); what a capture could not keep */
AW_RESIDENT_GROWS("saved actor rows (SAVE-ACTOR-ROWS-256-66)",AW_SAVE_ACTOR_ROWS_MAX,AW_SAVE_ACTOR_ROW_BYTES);
static int rows_refused;
/* SAVE-INSIDE-SCRIPT-STEP-66 (aw_save.h): inside a script step a save is queued, not taken */
int (*aw_save_busy)(void);
void (*aw_save_busy_clear)(void);   /* SAVE-AUTOSAVE-REGRESSED-67 (aw_save.h) */
static int queued_slot=-1;
/* SAVE-SLOT-TITLES-SHOWN-77: the title the next AW_SaveWrite writes as the save's label (AW_SaveWriteTitled; "" the
 * slot's own name), and the one a queued save was asked with */
static char write_title[AW_SAVE_TITLE_BYTES],queued_title[AW_SAVE_TITLE_BYTES];
static int busy(void){return aw_save_busy && aw_save_busy();}
/* SAVE-AUTOSAVE-REGRESSED-67: the last save's outcome this session (written, or why not), for dbg save status */
static char last_save[112];
static int last_entries;   /* the change entries the last encoded save held (dbg save status) */
/* DBG-SAVE-LOAD-CONSOLE-75: the last save written this session (its slot and generation, -1 none), for the file the
 * console's save line names (aw_savecmd.c) */
static int last_written_slot=-1,last_written_generation=-1;
int AW_SaveQueued(void){return queued_slot;}
static const char *actor_fields[]={"aw_hello_count","aw_manual_count","aw_hello_done"};
static int make_directory(const char *directory)
{
#ifdef AMIGA
    BPTR lock=CreateDir((char *)directory);
    if(lock){UnLock(lock);return 0;}
    errno=IoErr()==ERROR_OBJECT_EXISTS?EEXIST:EIO;return -1;
#else
    return mkdir(directory,0777);
#endif
}

static int content(void)
{
    FILE *f=NULL;int n,ok;
    if(content_ready)return 1;
    n=COM_FOpenFile("save-content.bin",&f);if(!f)return 0;
    ok=n==32 && fread(content_id,1,32,f)==32;fclose(f);
    content_ready=ok;return ok;
}
/* a slot's file: the game folder and the one slot mapping (aw_saveslot.h AW_SaveSlotFile, which the console's save lines
 * name too, DBG-SAVE-LOAD-CONSOLE-75) */
static int path(char *out,int capacity,uint32_t profile,int slot,int generation)
{
    char file[40];int n;
    if(!AW_SaveSlotFile(file,sizeof(file),profile,slot,generation))return 0;
    n=snprintf(out,capacity,"%s/%s",com_gamedir,file);
    return n>0 && n<capacity;
}
/* SAVE-SLOT-TITLES-SHOWN-77: after an fopen of FILENAME failed, 1 when the file is not there (nor its folder), 0 when
 * it may be (locked, a disk error): a slot with such a file may hold a save and is never taken as free. Before, every
 * failed open was "no file", so the save list wrote over a slot it could not open without asking. */
static int file_missing(const char *filename)
{
#ifdef AMIGA
    BPTR lock=Lock((char *)filename,ACCESS_READ);LONG why;
    if(lock){UnLock(lock);return 0;}
    why=IoErr();
    return why==ERROR_OBJECT_NOT_FOUND || why==ERROR_DIR_NOT_FOUND;
#else
    return errno==ENOENT || errno==ENOTDIR;
#endif
}
static int read_file_changes(uint32_t profile,int slot,int generation,aw_save_t *state,aw_changes_t *changes);
static int read_file(uint32_t profile,int slot,int generation,aw_save_t *state)
{
    return read_file_changes(profile,slot,generation,state,NULL);
}
/* SAVE-SLOT-TITLES-SHOWN-77: 1 when the last read_whole's NULL was memory or a read error (the file may hold a save),
 * 0 when it was the file (larger than any save, or too short to be one) */
static int whole_doubt;
/* A save file's bytes in a buffer of its own size (CELL-CHANGES-59: a save with the world change list may be larger
 * than AW_SAVE_BYTES, up to AW_SAVE_MAX_BYTES); NULL when it is larger, unreadable or memory says no. The caller
 * frees it. */
static byte *read_whole(FILE *f,int *size)
{
    /* the same reads as before the list for a save of up to AW_SAVE_BYTES (one fread, one fgetc; no seek: the
     * emulator's disk handler is where CHIM-SEYDA-BALMORA-LOAD-HANG-43 stalls); a larger save grows the buffer */
    unsigned long n=AW_SAVE_BYTES;byte *raw=(byte *)AW_TryMalloc(n),*grown;int extra;
    whole_doubt=1;
    if(!raw)return NULL;
    *size=(int)fread(raw,1,n,f);
    while(*size==(int)n && !ferror(f) && (extra=fgetc(f))!=EOF){
        if(n*2>AW_SAVE_MAX_BYTES){free(raw);whole_doubt=0;return NULL;}
        if(!(grown=(byte *)AW_TryRealloc(raw,n*2))){free(raw);return NULL;}
        raw=grown;raw[n]=(byte)extra;
        *size=(int)n+1+(int)fread(raw+n+1,1,n-1,f);n*=2;
    }
    if(ferror(f)){free(raw);return NULL;}
    whole_doubt=0;
    if(*size<12){free(raw);return NULL;}
    return raw;
}
/* CELL-CHANGES-59 slice 7: a save of other game data or another build's tables (its content fingerprint is not this
 * build's) loads, migrated (AW_SaveSpawn), when this build has the reference identity table to check it against
 * (aw_inventory.c AW_PlacedRefs); without the table it is refused as before. */
static int other_content_ok(const aw_save_t *state)
{
    return content() && (!memcmp(state->content,content_id,32) || (aw_save_other_ok && aw_save_other_ok()));
}
/* SAVE-SLOT-TITLES-SHOWN-77: what the last read_file_changes found in its file: a save that loads; no file; a file
 * read whole that is no save that loads here (damaged, another character's, other game data); a file there that was
 * not read (no memory for it, a disk error: it may hold a save) */
enum {READ_LOADS,READ_MISSING,READ_NOT_SAVE,READ_DOUBT};
static int read_found;
/* ... and a save that loads: its file's length and checksum field (bytes 8 to 11: the codec's CRC over the bytes from
 * byte 12 to the end, checked by the decode), the save's fingerprint (AW_SaveReadChecked) */
static long read_bytes;static uint32_t read_sum;
static int read_file_changes(uint32_t profile,int slot,int generation,aw_save_t *state,aw_changes_t *changes)
{
    char filename[384];byte *raw;FILE *f;int n=0,ok;
    read_found=READ_MISSING;read_bytes=0;read_sum=0;
    if(!path(filename,sizeof(filename),profile,slot,generation))return 0;
    f=fopen(filename,"rb");if(!f){if(!file_missing(filename))read_found=READ_DOUBT;return 0;}
    raw=read_whole(f,&n);ok=raw!=NULL;
    fclose(f);if(!raw){read_found=whole_doubt?READ_DOUBT:READ_NOT_SAVE;return 0;}
    ok=ok && AW_SaveDecodeChanges(raw,n,state,changes);
    /* a decode refused for memory (the bytes it needed: every allocation of the decode says so, the item table's
     * included) is a file not read, not a damaged one */
    if(!ok)read_found=AW_SaveDecodeShort()?READ_DOUBT:READ_NOT_SAVE;
    else if(state->profile!=profile || !other_content_ok(state)){AW_SaveRelease(state);ok=0;read_found=READ_NOT_SAVE;}
    else{
        read_found=READ_LOADS;read_bytes=n;
        read_sum=(uint32_t)raw[8]|((uint32_t)raw[9]<<8)|((uint32_t)raw[10]<<16)|((uint32_t)raw[11]<<24);
    }
    free(raw);return ok;
}
/* SAVE-SLOT-TITLES-SHOWN-77: what the last newest() found in each generation's file (READ_*), and each save's
 * fingerprint (read_bytes, read_sum) */
static int newest_found[2];static long newest_bytes[2];static uint32_t newest_sum[2];
static int newest(uint32_t profile,int slot,aw_save_t *state)
{
    /* both generations' item tables are their own (aw_state.h OWNERSHIP): the one not kept is given back */
    static aw_save_t other;int a,b;
    a=read_file(profile,slot,0,state);newest_found[0]=read_found;newest_bytes[0]=read_bytes;newest_sum[0]=read_sum;
    b=read_file(profile,slot,1,&other);newest_found[1]=read_found;newest_bytes[1]=read_bytes;newest_sum[1]=read_sum;
    if(b && (!a || other.sequence>state->sequence)){if(a)AW_SaveRelease(state);*state=other;return 1;}
    if(b)AW_SaveRelease(&other);
    return a?0:-1;
}
/* newest() for its facts only (sequence, label, scene): its item table given back at once */
static int newest_info(uint32_t profile,int slot,aw_save_t *state)
{
    int r=newest(profile,slot,state);
    if(r>=0)AW_SaveRelease(state);
    return r;
}
static uint32_t head_u32(const unsigned char *p)
{return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
/* SAVE-SLOT-TITLES-SHOWN-77 round 4: the generation number of GENERATION's file of SLOT, into *AT, for a file that could
 * not be read whole now (no memory for its decode, a disk error); 1 returned, or 0 when it could not be read now even
 * so (a disk error). Round 5: the number is taken only from a file whose bytes check whole, as the decode checks them
 * first: "AWS1" to "AWS4", a length field that is the file's length, the codec's checksum over the bytes from byte 12
 * (AW_SaveCrcStep), and in its head PROFILE and a place of this game. The bytes are read in pieces of 256 on the stack:
 * nothing is asked of the heap, so a shortage of memory never leaves the number unknown. A file that is not there, or
 * whose bytes do not check, holds no save that loads: *AT 0 (before: the number was taken from its first bytes alone,
 * so a damaged number, the last ones included, became the game's and every later save was refused). */
static int head_sequence(uint32_t profile,int slot,int generation,uint32_t *at)
{
    char filename[384],scene[17];unsigned char b[256];FILE *f;int n,failed,whole=0;
    uint32_t length,sum,sequence,left,crc;
    *at=0;
    if(!path(filename,sizeof(filename),profile,slot,generation))return 1;
    if(!(f=fopen(filename,"rb")))return file_missing(filename);
    n=(int)fread(b,1,68,f);
    if(n==68 && !memcmp(b,"AWS",3) && b[3]>='1' && b[3]<='4'){
        length=head_u32(b+4);sum=head_u32(b+8);sequence=head_u32(b+12);memcpy(scene,b+52,16);scene[16]=0;
        if(length>=68 && length<=AW_SAVE_MAX_BYTES && head_u32(b+16)==profile && AW_MapId(scene)>=0){
            crc=AW_SaveCrcStep(0xffffffffU,b+12,56);
            for(left=length-68;left>0;left-=(uint32_t)n){
                if((n=(int)fread(b,1,left<sizeof(b)?(size_t)left:sizeof(b),f))<=0)break;
                crc=AW_SaveCrcStep(crc,b,n);
            }
            whole=!left && fgetc(f)==EOF && (crc^0xffffffffU)==sum;
        }
    }
    failed=ferror(f);fclose(f);
    if(failed)return 0;
    if(whole)*at=sequence;
    return 1;
}
/* SAVE-SLOT-TITLES-SHOWN-77 round 4: the highest generation number of PROFILE's saves into *TOP (raised, never lowered):
 * of each slot's newest save that loads, as before, and of each file that could not be read whole now (no memory for
 * its decode, a disk error) the number in its bytes, checked whole first (head_sequence); 0 when such a file could not
 * be read even so, and a save there may be newer than *TOP. Before, a file not read now was left out unsaid: a load at
 * such a moment kept a number below that file's save, the next save into its slot went to the other file with a lower
 * number and read back fine, and the slot still loaded the older save; the save after it wrote over the new one.
 * OTHER is the caller's room for each slot's facts (a save's record is 30 KB, so none more is taken off the task stack
 * here). */
static int profile_top(uint32_t profile,uint32_t *top,aw_save_t *other)
{
    int i,g,sure=1;uint32_t at;
    for(i=0;i<=20;i++){
        if(newest_info(profile,i,other)>=0 && other->sequence>*top)*top=other->sequence;
        for(g=0;g<2;g++)if(newest_found[g]==READ_DOUBT){
            if(!head_sequence(profile,i,g,&at))sure=0;
            else if(at>*top)*top=at;
        }
    }
    return sure;
}
/* 1 when a load's profile_top could not read every file: the next save reads them again before it is numbered, and is
 * refused while they still cannot all be read (set by a load, cleared by a save written after a look that read them
 * all, or by a new game) */
static int top_unsure;
/* SAVE-SLOT-TITLES-SHOWN-77: the file a save of SLOT is written to (0 the a file, 1 the b file; CHECK the caller's, for
 * the read), -1 none. The one that does not hold the newest save this build loads, as before, unless that one could
 * not be read; when no save there loads: a file that is not there, then one read whole that is no save that loads here
 * (damaged, another character's, other game data); never a file that could not be read (no memory for it, a disk
 * error), which may hold the newest save. Before, a slot whose saves did not load wrote its a file whatever it held:
 * the one save of a slot, unread for want of memory, was written over.
 * Round 4: into *TOP the highest generation number the other file may hold (its save that loads; of a file not read
 * whole now, the number of its bytes checked whole, head_sequence), which the save written must be above to be the
 * slot's newest; -2 when the other file could not be read whole now and could not be read even so. */
static int write_side(uint32_t profile,int slot,aw_save_t *check,uint32_t *top)
{
    int r=newest_info(profile,slot,check),g,side=-1;
    *top=0;
    if(r>=0){
        if(newest_found[!r]==READ_DOUBT)return -1;
        *top=check->sequence;return !r;
    }
    for(g=0;g<2 && side<0;g++)if(newest_found[g]==READ_MISSING)side=g;
    if(side<0){
        /* neither loads and neither is missing: when one file could not be read now, the other's refusal may be the
         * same shortage, and either may be the slot's only save, so neither is written over */
        if(newest_found[0]==READ_DOUBT || newest_found[1]==READ_DOUBT)return -1;
        for(g=0;g<2;g++)if(newest_found[g]==READ_NOT_SAVE)return g;
        return -1;
    }
    /* the file not there is written; the other, not read now, may hold a save: the new one is numbered above its own */
    if(newest_found[!side]==READ_DOUBT && !head_sequence(profile,slot,!side,top))return -2;
    return side;
}
static int scene_id(void){return AW_MapLogicalId(sv.name);}
static uint32_t actor_id(edict_t *e)
{
    eval_t *v=GetEdictFieldValue(e,"aw_ref");
    if(v && v->_float>0)return (uint32_t)v->_float;
    v=GetEdictFieldValue(e,"aw_intro_role");
    return v && v->_float>0?0x800000U+(uint32_t)v->_float:0;
}
/* CELL-CHANGES-59 slice 7: the loaded list of a save of other game data, migrated; and what the load says. */
static void migrate_loaded(void)
{
    aw_ledger_dropped_t d;long n;
    memset(&d,0,sizeof(d));
    n=aw_save_migrate?aw_save_migrate(&aw_ledger,&d):-1;
    aw_ledger_events.migrations++;aw_ledger_events.migrated=d;aw_ledger_events.migrated_all=n>0?(unsigned long)n:0;
}
static void migrate_report(void)
{
    const aw_ledger_events_t *v=&aw_ledger_events;char line[160];
    Con_Printf("This save was made with other game data or another build: %lu changes of things this game no longer has, "
               "or that are now other things, were left out (objects %lu, containers %lu, ranks %lu, dispositions %lu, "
               "script locals %lu, actors %lu, levelled rolls %lu, drops %lu, stolen marks %lu; content files missing %lu); "
               "%lu actor records, dead counts and changes of the other actor table could not be matched by reference "
               "and record id and were left out.\n",v->migrated_all,
               v->migrated.objects,v->migrated.containers,v->migrated.ranks,v->migrated.dispositions,v->migrated.locals,
               v->migrated.actors,v->migrated.picks,v->migrated.drops,v->migrated.stolen,v->migrated.files,v->records);
    snprintf(line,sizeof(line),"Save of other game data: %lu changes left out (things no longer in the game).",
             v->migrated_all+v->records);
    if(aw_save_notice)aw_save_notice(line);
}
int (*aw_companion_home)(edict_t *,vec3_t,vec3_t);   /* aw_companion.c */
int (*aw_save_entry_refuse)(const char *scene,const float *position);   /* aw_scene.c, bound in aw_debug.c */
/* SAVE-ACTOR-ROWS-256-66: the actors the rows are for, NPCs and creatures alike (aw_actors.c IsActor) */
static int row_actor(edict_t *e){
    const char *c=pr_strings+e->v.classname;
    return !strcmp(c,"aw_npc") || !strcmp(c,"aw_creature");
}
/* E's row as it is now into A (REFERENCE and SCENE set); A->FIELDS 0: nothing a row must hold. An actor of the game
 * data (aw_ref) has its place, facing, health and death in the change list and the actor records (aw_actors.c
 * SaveExport and Release, aw_actorstate.c): its row holds its greetings, only when one is set (they start at 0 in the
 * game data). A role the builder made (aw_intro_role, no game reference) has its place, health and greetings here. */
static void row_of(edict_t *e,aw_saved_actor_t *a){
    eval_t *v=GetEdictFieldValue(e,"aw_ref");int k,builder=!(v && v->_float>0);
    for(k=0;k<3;k++){
        eval_t *f=GetEdictFieldValue(e,(char *)actor_fields[k]);
        int n=f && f->_float>0 && f->_float<=10000000.0f?(int)f->_float:0;
        if(k==0)a->hello_count=n;else if(k==1)a->manual_count=n;else a->hello_done=n?1:0;
    }
    a->fields=a->hello_count || a->manual_count || a->hello_done?AW_ROW_GREET:0;
    if(builder){
        VectorCopy(e->v.origin,a->position);VectorCopy(e->v.angles,a->angles);
        if(aw_companion_home)aw_companion_home(e,a->position,a->angles);  /* a picked companion saves at home */
        a->angles[1]=anglemod(a->angles[1]);a->health=e->v.health;
        a->fields=AW_ROW_ALL;
    }
}
static int reference_order(const void *a,const void *b){
    uint32_t x=((const aw_saved_actor_t *)a)->reference,y=((const aw_saved_actor_t *)b)->reference;
    return x<y?-1:x>y;
}
/* The loaded place's actors into the rows (a save, a snapshot, and every time the place is left: aw_scene.c
 * load_scene, so a place unloaded long ago keeps its actors as left). Each actor keeps one row, its latest; a row that
 * holds nothing any more goes; the rows of the place's actors not loaded now stay as they were. The place's rows are
 * made in a list taken for the capture only and put back in one move (no search of every row per actor). */
int AW_SaveCapture(void)
{
    int i,k,scene,lo,hi,live=0,fresh_n=0,kept=0,want;uint32_t ref;edict_t *e;aw_saved_actor_t *fresh;
    if(!sv.active || (scene=scene_id())<0)return 1;
    AW_CombatEquipmentStore();
    lo=-1-AW_SaveActorFind(&world,0,scene);      /* reference 0 is never a row: the place's first row */
    hi=-1-AW_SaveActorFind(&world,0,scene+1);
    for(i=1;i<sv.num_edicts;i++){e=EDICT_NUM(i);if(!e->free && row_actor(e) && actor_id(e))live++;}
    if(!live && lo==hi)return 1;
    fresh=(aw_saved_actor_t *)AW_TryMalloc((unsigned long)sizeof(aw_saved_actor_t)*(unsigned long)(live+(hi-lo)));
    if(!fresh){
        rows_refused++;
        Con_Printf("Saved actor rows: not enough free memory to keep the %d actors of %s now; their earlier rows stay.\n",
                   live,sv.name);
        return 0;
    }
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e->free || !row_actor(e) || !(ref=actor_id(e)))continue;
        for(k=0;k<fresh_n && fresh[k].reference!=ref;k++){}
        if(k==fresh_n)fresh_n++;                     /* a second edict of a reference: the last one's state */
        memset(&fresh[k],0,sizeof(fresh[k]));fresh[k].reference=ref;fresh[k].scene=(unsigned short)scene;
        row_of(e,&fresh[k]);
    }
    qsort(fresh,(size_t)fresh_n,sizeof(*fresh),reference_order);
    live=fresh_n;
    for(i=lo;i<hi;i++)   /* the place's rows of actors not loaded now: as they were */
        if(!bsearch(&world.actors[i],fresh,(size_t)live,sizeof(*fresh),reference_order))fresh[fresh_n++]=world.actors[i];
    for(i=0;i<fresh_n;i++)if(fresh[i].fields)fresh[kept++]=fresh[i];
    qsort(fresh,(size_t)kept,sizeof(*fresh),reference_order);
    want=world.actor_count-(hi-lo)+kept;
    if(!AW_SaveActorsReserve(&world,want)){
        free(fresh);rows_refused++;
        Con_Printf("Saved actor rows: %d rows are more than free memory or a save holds (%d at most): the actors of %s keep "
                   "their earlier rows.\n",want,AW_SAVE_ACTOR_ROWS_MAX,sv.name);
        return 0;
    }
    if(world.actor_count>hi)memmove(&world.actors[lo+kept],&world.actors[hi],sizeof(aw_saved_actor_t)*(size_t)(world.actor_count-hi));
    if(kept)memcpy(&world.actors[lo],fresh,sizeof(aw_saved_actor_t)*(size_t)kept);
    world.actor_count=want;
    free(fresh);
    if(!world.actor_count)AW_SaveActorsFree(&world);   /* no row: no block held */
    return 1;
}
void (*aw_save_actor_leave)(edict_t *e);   /* aw_actors.c AW_ActorsCapture */
void AW_CombatSheetsStore(void);   /* aw_combat.c; declared here: aw_combat.h is keyed by the CHIM world stage */
int AW_AmbientPackagesLast(int *left);   /* aw_ambient.c: the last save's AI packages, written (*LEFT left out) */
int AW_SaveLeave(void)
{
    int i,ok;edict_t *e;
    /* ACTOR-HEALTH-STATES-74 H2: the fights' last values onto their records before anything is captured (a blow of
     * this frame, which no frame's sync has carried yet); the slots are emptied after the unload with no release */
    if(sv.active)AW_CombatSheetsStore();
    ok=AW_SaveCapture();
    if(sv.active && aw_save_actor_leave)
        for(i=1;i<sv.num_edicts;i++){e=EDICT_NUM(i);if(!e->free && row_actor(e))aw_save_actor_leave(e);}
    return ok;
}
/* aw_actors.c Release: an actor the actor window lets go keeps its row first, as leaving the place does */
void AW_SaveCaptureActor(edict_t *e)
{
    aw_saved_actor_t now;int scene,i;uint32_t ref;
    if(!e || e->free || !sv.active || !row_actor(e) || (scene=scene_id())<0 || !(ref=actor_id(e)))return;
    memset(&now,0,sizeof(now));now.reference=ref;now.scene=(unsigned short)scene;row_of(e,&now);
    if((i=AW_SaveActorFind(&world,ref,scene))>=0){
        if(now.fields)world.actors[i]=now;
        else{
            memmove(&world.actors[i],&world.actors[i+1],sizeof(aw_saved_actor_t)*(size_t)(world.actor_count-i-1));
            if(!--world.actor_count)AW_SaveActorsFree(&world);
        }
        return;
    }
    if(!now.fields)return;
    i=-1-i;
    if(!AW_SaveActorsReserve(&world,world.actor_count+1)){
        rows_refused++;
        Con_Printf("Saved actor rows: no room to keep %s's row (not enough free memory or %d rows).\n",
                   e->v.netname?pr_strings+e->v.netname:"an actor",AW_SAVE_ACTOR_ROWS_MAX);
        return;
    }
    if(world.actor_count>i)memmove(&world.actors[i+1],&world.actors[i],sizeof(aw_saved_actor_t)*(size_t)(world.actor_count-i));
    world.actors[i]=now;world.actor_count++;
}
/* dbg savecheck (aw_savecmd.c): the saved actor rows as the game holds them now, the actor block a save writes and a
 * load reads back (read only) */
const aw_saved_actor_t *AW_SaveActorRows(int *count)
{
    *count=world.actor_count;
    return world.actors;
}
/* Temporary debug excursions use the same persistent state as normal saves,
 * without touching a profile, manual slot or autosave generation. */
int AW_SaveSnapshot(aw_save_t *snapshot)
{
    edict_t *p;uint32_t equipment;
    if(!snapshot || !sv.active || scene_id()<0 || loading || busy() || svs.maxclients!=1 ||
       !svs.clients || !(p=svs.clients[0].edict))return 0;
    if(!AW_SavedEquipmentCapture(&equipment,p,sv.time) || !AW_SaveCapture())return 0;
    *snapshot=world;snapshot->equipment=equipment;
    snapshot->story=aw_story;snapshot->state=aw_state;snapshot->character=aw_character;
    /* the snapshot's own copies of the item table (aw_state.h OWNERSHIP) and of the actor rows (aw_save.h OWNERSHIP);
     * the caller gives them back (AW_SaveRelease) */
    snapshot->actors=NULL;snapshot->actor_count=snapshot->actor_capacity=0;
    if(!AW_ItemsClone(&snapshot->state.items,&aw_state.items))return 0;
    if(!AW_SaveActorsCopy(snapshot,world.actors,world.actor_count)){AW_ItemsFree(&snapshot->state);return 0;}
    VectorCopy(p->v.origin,snapshot->position);VectorCopy(cl.viewangles,snapshot->angles);
    strcpy(snapshot->scene,sv.name);return 1;
}
void AW_SaveSnapshotRestore(const aw_save_t *snapshot)
{
    aw_items_t items;aw_saved_actor_t *rows=world.actors;int count=world.actor_count,capacity=world.actor_capacity;
    if(!snapshot)return;
    /* the snapshot keeps its table (it may be restored again); the game takes a copy, or keeps its own when memory
     * says no (said so) */
    if(!AW_ItemsClone(&items,&snapshot->state.items)){
        Con_Printf("Snapshot restore: not enough memory for the item table; the items stay as they are.\n");
        items=aw_state.items;
    }else AW_ItemsFree(&aw_state);
    world=*snapshot;
    /* and its actor rows the same way (SAVE-ACTOR-ROWS-256-66) */
    if(!AW_SaveActorsCopy(&world,snapshot->actors,snapshot->actor_count)){
        world.actors=rows;world.actor_count=count;world.actor_capacity=capacity;
        Con_Printf("Snapshot restore: not enough memory for the saved actor rows; they stay as they are.\n");
    }else free(rows);
    aw_story=world.story;aw_state=world.state;aw_character=world.character;
    aw_state.items=items;memset(&world.state.items,0,sizeof(world.state.items));
    loading=scheduled=0;last_auto=realtime;
}
void AW_SaveSpawn(void)
{
    int i,j,k,scene=scene_id(),npc,remapped=0;edict_t *e;eval_t *v;uint32_t ref;aw_saved_actor_t *a;
    view_due=0;
    if(loading){
        if(strcmp(sv.name,pending.scene)){loading=0;AW_SaveChangesFree(&pending_changes);Con_Printf("Saved scene could not be loaded.\n");return;}
        /* the loaded save's item table becomes the game's (the old one given back; aw_state.h OWNERSHIP) */
        if(pending.state.items.block!=aw_state.items.block)AW_ItemsFree(&aw_state);
        /* and its actor rows (aw_save.h OWNERSHIP): every place's, so a place left long ago is as it was left */
        if(world.actors!=pending.actors)AW_SaveActorsFree(&world);
        world=pending;aw_story=world.story;aw_character=world.character;aw_state=world.state;
        /* SAVE-ANCESTRY-75: the loaded save's debug-use mark is the session's (a save that kept none: unknown) */
        AW_DebugUseLoaded(AW_SaveDebugMarks(&world));
        memset(&pending.state.items,0,sizeof(pending.state.items));memset(&world.state.items,0,sizeof(world.state.items));
        pending.actors=NULL;pending.actor_count=pending.actor_capacity=0;
        /* its rows weighed now, at the load (aw_inventory.c: one pass over the item file for many kinds;
         * ENCUMBRANCE-INCOMPLETE-61): the place's area load may already have run for this map */
        if(aw_save_items_loaded)aw_save_items_loaded();
        /* the change list: an old save's actor rows read as "moved + health" entries; aw_actors.c takes the
         * entries it can place (cells) before the window spawns its actors */
        if(!pending_changes.count)AW_SaveFoldActors(&world,&pending_changes);
        if(aw_save_changes_import)aw_save_changes_import(&pending_changes);
        /* the world change list of the save (empty for an older save): the session's from now on; then an older
         * save's object entries and dropped items join it (aw_mwhost.c, aw_inventory.c) */
        AW_LedgerMove(&aw_ledger,&pending_ledger);pending_list_in=1;   /* AW_SaveLoadLedger: the session's now */
        if(aw_save_objects_import)aw_save_objects_import(&pending_changes);
        /* slice 7: a save of other game data: every change of a reference this game no longer has, or that now names
         * another record, is dropped and counted (aw_ledger.h AW_LedgerMigrate), before anything reads the list */
        aw_save_migrating=pending_other;
        /* SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76: the actor records, dead counts and levelled picks of another actor
         * table read by record id (the block's ids, opened before the migration maps the picks), not dropped */
        remapped=aw_save_actor_ids?aw_save_actor_ids(pending_changes.actors,pending_changes.actor_bytes,pending_other):0;
        if(pending_other)migrate_loaded();
        if(aw_save_actors_import)aw_save_actors_import(pending_changes.actors,pending_changes.actor_bytes);
        /* MAP-EXPLORED-SAVE-BLOCK-66: the explored map's own section (a v0.0.66-dev save has it in the actor block
         * instead, read just now); then the load's section buffers go */
        if(pending_changes.explored_data && aw_save_explored_import)
            aw_save_explored_import(pending_changes.explored_data,pending_changes.explored_bytes);
        AW_SaveChangesFree(&pending_changes);
        /* slice 4: the scripts' globals, quest stages and known topics as saved (an older save: the data's start,
         * its 32-slot journal folded in), after the actor block's topic bits */
        if(aw_save_script_import)aw_save_script_import(&aw_ledger);
        /* the dated journal history as saved; an older save's 32-slot history taken over (JOURNAL-ORIGINAL-VIEW-59) */
        AW_JHistMove(&aw_jhist,&pending_jhist);
        if(!aw_jhist.count)AW_JHistTakeOver(&aw_jhist,&aw_state);
        if(aw_save_markers_loaded)aw_save_markers_loaded();   /* the map markers as saved (MAP-MULTI-MARKERS-66) */
        /* SAVE-STATE-PARITY-73: the selected spell, the used powers and the breath left, from the list's facts */
        if(aw_save_cast_loaded)aw_save_cast_loaded();
        if(aw_save_breath_loaded)aw_save_breath_loaded();
        if(pending_other || remapped){
            /* the actor records and dead counts name another build's actor table rows: read by record id where the
             * save has its ids (the remap closed now, what could not be matched counted), else they go, counted */
            unsigned long left=aw_save_drop_actor_records?(unsigned long)aw_save_drop_actor_records():0;
            if(pending_other){aw_ledger_events.records=left;migrate_report();}
        }
        aw_save_migrating=pending_other=0;
        AW_BarrierLoad();AW_OpeningSpawn();
    }
    /* SAVE-ACTOR-ROWS-256-66: every NPC and creature of the place takes what its row holds (found by its scene and
     * reference, sorted rows: no search of every row) */
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);if(e->free || !row_actor(e))continue;
        npc=!strcmp(pr_strings+e->v.classname,"aw_npc");
        ref=actor_id(e);if(!ref)continue;
        /* MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68: a loaded save's actor records are in now (the place's actors spawned
         * before them): each actor takes what its record holds for its greeting (aw_save.h aw_save_actor_loaded) */
        if(loading && aw_save_actor_loaded)aw_save_actor_loaded(e);
        if(scene>=0 && (j=AW_SaveActorFind(&world,ref,scene))>=0){
            a=&world.actors[j];
            if(a->fields&AW_ROW_PLACE){VectorCopy(a->position,e->v.origin);VectorCopy(a->angles,e->v.angles);}
            if(a->fields&AW_ROW_HEALTH)e->v.health=a->health;
            if(a->fields&AW_ROW_GREET)for(k=0;k<3;k++){
                v=GetEdictFieldValue(e,(char *)actor_fields[k]);
                if(v)v->_float=k==0?a->hello_count:k==1?a->manual_count:a->hello_done;
            }
            /* Restore identity/state, then revalidate feet in the current
             * sub-cell. Persisted source-height errors must not undo settling. */
            if(a->fields&AW_ROW_PLACE){AW_NPCFloor(e);SV_LinkEdict(e,false);}
        }
        if(npc && !AW_RegionContains(e->v.origin))ED_Free(e);
    }
    if(loading){
        e=svs.clients[0].edict;
        VectorCopy(world.position,e->v.origin);VectorCopy(world.position,e->v.oldorigin);
        VectorCopy(world.angles,e->v.angles);VectorCopy(world.angles,cl.viewangles);e->v.fixangle=1;
        view_saved[0]=world.angles[0];view_saved[1]=world.angles[1];view_due=1;
        VectorCopy(vec3_origin,e->v.velocity);e->v.health=aw_character.current[0];SV_LinkEdict(e,false);
        if(!AW_SavedEquipmentRestore(world.equipment,e,sv.time))
            Con_Printf("Saved equipment unavailable in this scene; hands remain hidden.\n");
        loading=0;scheduled=0;last_auto=realtime;Con_Printf("Game restored: %s.\n",aw_story.name);
    }else AW_SaveSchedule();
}
/* A new game: no saved state, and the world as in the game data (the world change list emptied, CELL-CHANGES-59). */
void AW_SaveReset(void){
    /* the rows and a waiting load's sections given back first (SAVE-ACTOR-ROWS-256-66, MAP-EXPLORED-SAVE-BLOCK-66) */
    AW_SaveActorsFree(&world);AW_SaveActorsFree(&pending);AW_SaveChangesFree(&pending_changes);
    memset(&world,0,sizeof(world));loading=scheduled=0;last_auto=realtime;AW_LedgerClear(&aw_ledger);AW_JHistClear(&aw_jhist);
    view_due=0;
    /* SAVE-AUTOSAVE-REGRESSED-67: a save the last game queued is not written into this one; the status starts empty */
    queued_slot=-1;queued_title[0]=0;last_save[0]=0;last_entries=0;top_unsure=0;
    AW_DebugUseReset();   /* SAVE-ANCESTRY-75: a new game starts with no debug-use mark */
    if(aw_save_markers_reset)aw_save_markers_reset();   /* MAP-MULTI-MARKERS-66: no marker in a new game */
    if(aw_save_new_game)aw_save_new_game();}
/* DBG-PRINT-INVENTORY-STATS-77: the name of the save this game was last loaded from or written to, into OUT (SIZE
 * bytes); 0 with none (a new game since the reset). dbg printstats and dbg printinventory name it in their header
 * (aw_printstats.c, declared there, so no shared header changes). The label's last two bytes are the debug-use mark,
 * never its text. */
int AW_SaveGameLabel(char *out,int size);
int AW_SaveGameLabel(char *out,int size){
    int n=0;
    if(!out || size<1)return 0;
    while(n<size-1 && n<(int)sizeof(world.label)-2 && world.label[n]){out[n]=world.label[n];n++;}
    out[n]=0;
    return n>0;
}
/* The linked duel has no campaign save slot. The quick keys are separate
 * from the pause menu and may be rebound. Leave all normal saves alone. */
#ifdef AW_PIT_LINK
extern int AW_PitOwnsInput(void);
static int pit_refuses(int load){
    const char *why;
    if(!AW_PitOwnsInput())return 0;
    why=load?"Loading is disabled in the Vivec Arena mode.":"Saving is disabled in the Vivec Arena mode.";
    AW_UIHeldNotice(why,3,3);
    Con_Printf("%s\n",why);
    return 1;
}
#else
#define pit_refuses(load) 0
#endif
/* SAVE-AUTOSAVE-REGRESSED-67: why no save may be taken now, NULL when one may (AW_SaveAllowed's conditions in its
 * order), so dbg save status names what holds a save instead of leaving it a guess.
 * SAVE-REFUSED-MESSAGE-WRONG-REASON-70: the same words are the cause the player reads after the game's own line when a
 * save is refused (AW_SaveWrite, denied_say): each condition its own plain cause; before, every refusal printed the
 * opening's "complete registration and release first" and a save folder to check, whatever held it (noclip, a book,
 * a load under way). The player's move type says which hold it is: noclip, the fly mode, or a scene's own.
 * A LOAD UNDER WAY IS ASKED FIRST (SAVE-REFUSED-MESSAGE-WRONG-REASON-70, reopened in v0.0.71): from the load's queue
 * (load_queue) to its spawn (AW_SaveSpawn) the map, the player's edict and the game's facts are the old game's or a
 * fresh spawn's (a new edict's health is 0, the opening and the character may be the menu's), so every other condition
 * would name a cause that is not the one: during a quickload dbg save status said the player is dead. */
static const char *save_not_allowed(void)
{
    edict_t *p;
    if(loading)return "a saved game is still loading";
#ifdef AW_PIT_LINK
    if(AW_PitOwnsInput())return "saving is disabled in the Vivec Arena mode";
#endif
    if(!sv.active || svs.maxclients!=1)return "no single-player game is running";
    if(aw_story.stage!=AW_STAGE_RELEASED)return "finish the registration in the Census and Excise Office first";
    if(!aw_character.valid)return "no character has been made yet";
    if(!svs.clients || !(p=svs.clients[0].edict) || !(p->v.health>0))return "the player is dead";
    if(p->v.movetype==MOVETYPE_NOCLIP)return "noclip is on";
    if(p->v.movetype==MOVETYPE_FLY)return "fly mode is on";
    if(p->v.movetype!=MOVETYPE_WALK)return "a scene holds the player in place";
    if(AW_Vanished(p))return "vanish is on";   /* DBG-VANISH-72: never saved in a game */
    if(AW_CharacterActive())return "the character window is open";
    if(AW_ReaderActive())return "a book or a scroll is open";
    if(scene_id()<0)return "this place cannot be saved";
    return NULL;
}
/* SAVE-REFUSED-MESSAGE-WRONG-REASON-70: the game's own line for a save that may not be taken now (GMST
 * sSaveGameDenied, OpenMW 0.53 mwstate/statemanagerimp.cpp quickSave 369-378 shows it in a message box), from
 * view/settings.txt as the builder writes it (tools/prepare_player_view.py OPTIONAL_STRINGS), read once, at the first
 * refusal (never a frame); an image built before it: Morrowind.esm's own words */
#define SAVE_DENIED_FALLBACK "You cannot save your game right now."
static char denied_game[160];static int denied_loaded;
static const char *denied_line(void)
{
    FILE *f=NULL;char line[320];
    if(!denied_loaded){
        denied_loaded=1;denied_game[0]=0;
        if(COM_FOpenFile("view/settings.txt",&f)>=0 && f){
            while(fgets(line,sizeof(line),f)){
                line[strcspn(line,"\r\n")]=0;
                if(!strncmp(line,"sSaveGameDenied ",16) && line[16]){
                    int k;   /* cut at the line's room (a copy, not a format: no truncation to warn of) */
                    for(k=0;k<(int)sizeof(denied_game)-1 && line[16+k];k++)denied_game[k]=line[16+k];
                    denied_game[k]=0;break;
                }
            }
            fclose(f);
        }
    }
    return denied_game[0]?denied_game:SAVE_DENIED_FALLBACK;
}
/* the refusal the player reads: the game's line, then WHY (save_not_allowed's cause): one console line, kept for the
 * quick save key's subtitle (quicksave) and for dbg save status */
static char denied_text[224];
static void denied_say(const char *why)
{
    const char *game=denied_line();int n=(int)strlen(game);
    if(n>0 && game[n-1]=='.')n--;   /* "... right now." + the cause: "... right now: noclip is on." */
    snprintf(denied_text,sizeof(denied_text),"%.*s: %s.",n,game,why);
    Con_Printf("%s\n",denied_text);
    snprintf(last_save,sizeof(last_save),"unavailable: %s",why);
}
int AW_SaveAllowed(void){return !save_not_allowed();}
uint32_t AW_SaveProfile(void){return world.profile;}
int AW_AutosaveCount(void)
{
    int n=(int)autosaves.value;if(n<0)n=0;if(n>16)n=16;return n;
}
void AW_SetAutosaveCount(int n)
{
    if(n<0)n=0;
    if(n>16)n=16;
    Cvar_SetValue(autosaves.name,n);
}
/* Advisory browser label only. It is never trusted as saved gameplay data. */
static void profile_label(const char *directory)
{
    char info[400];FILE *f;
    snprintf(info,sizeof(info),"%s/name.txt",directory);f=fopen(info,"wb");
    if(f){fwrite(aw_story.name,1,strlen(aw_story.name),f);fclose(f);}
}
static int make_profile(void)
{
    char directory[384];uint32_t id;int i,n;
    n=snprintf(directory,sizeof(directory),"%s/saves",com_gamedir);
    if(n<1 || n>=(int)sizeof(directory))return 0;
    if(make_directory(directory)<0 && errno!=EEXIST)return 0;
    if(world.profile){
        /* RECORDER-PLAYBACK-SAVE-NO-FOLDER-61: the character's own folder, made when it is not there: a recording's or
         * a macro's playback loads the profile of the machine it was made on, which this one may not have (the save
         * went to a folder that did not exist and was not written); a folder removed by hand the same */
        snprintf(directory,sizeof(directory),"%s/saves/p%08lx",com_gamedir,(unsigned long)world.profile);
        if(make_directory(directory)==0)profile_label(directory);
        else if(errno!=EEXIST)return 0;
        return 1;
    }
#ifdef AMIGA
    {
        struct DateStamp stamp;
        DateStamp(&stamp);
        id=(uint32_t)stamp.ds_Days*86400U+(uint32_t)stamp.ds_Minute*60U+(uint32_t)stamp.ds_Tick/50U;
    }
#else
    id=(uint32_t)time(NULL);
#endif
    if(!id)id=1;
    for(i=0;i<100;i++,id++){
        snprintf(directory,sizeof(directory),"%s/saves/p%08lx",com_gamedir,(unsigned long)id);
        if(make_directory(directory)==0)break;
        if(errno!=EEXIST)return 0;
    }
    if(i==100)return 0;
    world.profile=id;
    profile_label(directory);
    return 1;
}
/* SAVE-EXPORT-FAILURE-ACCEPTED-65 (the save contract's rule 4, all or nothing): the part an export named when it could
 * not keep it (aw_save.h AW_SaveRefusePart); cleared when a save begins */
static const char *refused_part;
void AW_SaveRefusePart(const char *part){if(part && part[0])refused_part=part;}
/* a save refused or skipped: nothing is written and the previous generations stay; the game goes on as it was: the
 * generation number back when BUMPED, the item table no longer shared with the save's copy, the actor records' copy
 * given back, the actor block's buffer too */
static void save_undo(int bumped)
{
    if(bumped)world.sequence--;
    memset(&world.state.items,0,sizeof(world.state.items));   /* the game's table stays the game's (aw_state.h) */
    AW_LedgerRecordsSet(&aw_ledger,NULL,0);
    free(save_changes.actors);save_changes.actors=NULL;save_changes.actor_capacity=save_changes.actor_bytes=0;
    AW_SaveChangesClear(&save_changes);   /* the change entries were for this write only (SAVE-CHANGE-ENTRIES-FIXED-TABLES-72) */
}
/* the line of a refused save: the part an export named, else PART */
static byte *refused(int bumped,const char *part)
{
    save_undo(bumped);
    Con_Printf("Save refused: %s could not be kept; previous saves retained.\n",refused_part?refused_part:part);
    snprintf(last_save,sizeof(last_save),"refused: %s could not be kept",refused_part?refused_part:part);
    refused_part=NULL;
    return NULL;
}
/* SAVE-REFUSED-VALUE-RANGE-NIBANI-75: an encode refused by one of its checks: one line with the field, its value and its
 * range (aw_save_codec.c AW_SaveRefusedField), e.g. "Save refused: the character's level 0 is out of its range
 * 1..2147483647; previous saves retained." */
static byte *refused_field(int bumped)
{
    const char *field=AW_SaveRefusedField();
    if(!field[0])return refused(bumped,"the game state (a check without a name)");
    save_undo(bumped);
    Con_Printf("Save refused: %s; previous saves retained.\n",field);
    snprintf(last_save,sizeof(last_save),"refused: %s",field);
    refused_part=NULL;
    return NULL;
}
/* The game as it is now, encoded (AW_SaveWrite's and the recorder's part, GAME-RECORDER-61): the bytes (the caller
 * frees them) and their count in *SIZE; NULL when it cannot be (said why). BUMP: the next generation (a save file);
 * 0 keeps the sequence (the recorder's starting save is no generation of the character's).
 * SAVE-EXPORT-FAILURE-ACCEPTED-65: every export's failure, and every row the world change list refused while they ran,
 * refuses the save with one line naming the part (refused); nothing of it is written. */
static byte *encode_world(const char *label,int bump,int *size)
{
    byte *raw;int n,capacity,block,jneed=0,entries;edict_t *p;uint32_t equipment;unsigned long ledger_refused=aw_ledger.refused;
    refused_part=NULL;
    p=svs.clients[0].edict;
    if(!AW_SavedEquipmentCapture(&equipment,p,sv.time)){
        Con_Printf("Save equipment validation failed; previous saves retained.\n");return NULL;
    }
    /* SAVE-ACTOR-ROWS-256-66: the place's actors into the rows; a row that cannot be kept refuses the save, never a
     * row left out unsaid (was: a full 256-row table skipped the rest of the place's actors) */
    if(!AW_SaveCapture()){
        Con_Printf("Save refused: the actors' saved rows could not be kept (not enough free memory); previous saves retained.\n");
        return NULL;
    }
    world.equipment=equipment;
    world.story=aw_story;world.state=aw_state;world.character=aw_character;world.character.current[0]=p->v.health;
    VectorCopy(p->v.origin,world.position);VectorCopy(cl.viewangles,world.angles);world.angles[1]=anglemod(world.angles[1]);strcpy(world.scene,sv.name);
    memcpy(world.content,content_id,32);
    if(bump){
        if(world.sequence==0xffffffffU)return refused(0,"the generation number (all are used)");
        world.sequence++;
    }
    memset(world.label,0,sizeof(world.label));strcpy(world.label,label);
    /* SAVE-ANCESTRY-75: the session's debug-use mark, kept (every save of this build says it keeps one) */
    AW_SaveSetDebugMarks(&world,AW_DebugUseWord()|AW_DEBUG_USE_KEPT);
    /* Keep larger serialized storage off the fixed Amiga task stack. The world change list (CELL-CHANGES-59) adds
     * its own bytes to the buffer: a save is never refused because the list is long. */
    capacity=AW_SAVE_BYTES;
    save_changes.count=0;save_changes.ledger=&aw_ledger;save_changes.journal=&aw_jhist;save_changes.markers=1;
    save_changes.explored=1;save_changes.take=0;save_changes.actors=NULL;save_changes.actor_bytes=save_changes.actor_capacity=0;
    /* slice 4: the scripts' globals, quest stages and known topics join the list as they are now (aw_mwhost.c) */
    /* SAVE-EXPORT-FAILURE-ACCEPTED-65: a part that could not be kept refuses this generation; the previous save and
     * the game as it is stay */
    if(aw_save_script_export && !aw_save_script_export(&aw_ledger))return refused(bump,"the scripts' state");
    /* OUTDOOR-CREATURES-REGRESSION-66 (v0.0.79): every save of this engine says that its moved actors' rows carry the mark
     * of their places (aw_placemark.h); before the list's size is counted below. A list with all its named facts in use
     * and not this one (an earlier version's game) is refused: no other fact is dropped for it */
    if(!AW_LedgerFactSet(&aw_ledger,AW_PLACES_FACT,1))
        return refused(bump,aw_ledger.fact_count>=AW_LEDGER_FACTS_MAX?
            "the mark of the outdoor actors' places (all 1024 named facts are in use)":
            "the mark of the outdoor actors' places (not enough free memory)");
    /* slice 7: the record hash of every reference the list names and the content files, so a later build of other
     * game data can tell what still names the same thing (only when there is a list to save) */
    if(AW_LedgerRows(&aw_ledger)>0 && aw_save_ident_refresh && !aw_save_ident_refresh(&aw_ledger))
        return refused(bump,"the references' identities");
    if(aw_ledger.refused!=ledger_refused)return refused(bump,"a row of the world change list");
    if(AW_LedgerRows(&aw_ledger)>0){      /* its rows, or its stolen pairs alone (slice 2) */
        int need=AW_LedgerEncode(&aw_ledger,NULL,0);
        if(need<=0 || need>AW_SAVE_MAX_BYTES-AW_SAVE_BYTES-8)return refused(bump,"the world change list");
        capacity+=need+8;
    }
    /* the dated journal history (feature 128): entries that do not encode are refused, never left out */
    if(aw_jhist.count && (jneed=AW_JHistEncode(&aw_jhist,NULL,0))<=0)return refused(bump,"the dated journal");
    if(jneed)capacity+=jneed+8;
    if(aw_save_markers_encode)capacity+=aw_save_markers_encode(NULL,0)+8;   /* the map markers (feature 2048) */
    if(aw_save_changes_export && aw_save_changes_export(&save_changes)<0)return refused(bump,"the actors' changes");
    if(aw_save_objects_export && aw_save_objects_export(&save_changes)<0)return refused(bump,"the objects' changes");
    /* MAP-EXPLORED-SAVE-BLOCK-66: the actor block in a buffer of the setting's size (aw_save_block_kb, 64 KB by
     * default), taken for this write only; the buffer below holds the block's bytes past the 32 KB it always held,
     * the explored map's own section and the packed actor rows */
    block=AW_SaveBlockBytes(save_block.value);
    if(aw_save_actors_export){
        if(!(save_changes.actors=(byte *)AW_TryMalloc((unsigned long)block))){
            save_undo(bump);
            Con_Printf("Save skipped: not enough free memory for its %d KB actor block; previous saves retained.\n",block/1024);
            return NULL;
        }
        save_changes.actor_capacity=block;
        /* the save contract, rule 3 (2026-11-14): the setting is the block's starting size, never a cap that refuses a
         * save the game could write: a block too small is doubled, up to the most a load reads
         * (AW_SAVE_ACTOR_MAX_BYTES), before the save is refused */
        while((save_changes.actor_bytes=aw_save_actors_export(save_changes.actors,block))<0){
            int grown=block<AW_SAVE_ACTOR_MAX_BYTES?(block*2>AW_SAVE_ACTOR_MAX_BYTES?AW_SAVE_ACTOR_MAX_BYTES:block*2):0;
            byte *bigger=grown?(byte *)AW_TryMalloc((unsigned long)grown):NULL;
            free(save_changes.actors);save_changes.actors=bigger;save_changes.actor_capacity=bigger?grown:0;
            if(!bigger){
                save_changes.actor_bytes=0;
                if(grown){
                    save_undo(bump);
                    Con_Printf("Save skipped: not enough free memory for a %d KB actor block; previous saves retained.\n",grown/1024);
                    return NULL;
                }
                Con_Printf("The actor block needs more than %d KB, the most a save holds.\n",block/1024);
                return refused(bump,"the actor block");
            }
            Con_Printf("Save: the actor block grew from %d to %d KB (aw_save_block_kb %d KB was too small).\n",block/1024,grown/1024,(int)save_block.value);
            block=grown;
        }
        refused_part=NULL;   /* a part that only wanted the bigger block named itself on the short try: not refused */
    }
    if(save_changes.actor_bytes>AW_SAVE_ACTOR_BYTES)capacity+=save_changes.actor_bytes-AW_SAVE_ACTOR_BYTES;
    if(aw_save_explored_encode)capacity+=aw_save_explored_encode(NULL,0)+8;   /* the explored map (feature 4096) */
    capacity+=AW_SaveActorRowsBytes(&world);                                   /* the actor rows (feature 8192) */
    /* SAVE-REFUSED-VALUE-RANGE-NIBANI-75: the open tables' own bytes too, so their growth never meets the fixed part's
     * room: each item kind (64-byte ID, count, a condition and a charge, two mark bits), each item instance (24 bytes)
     * and each change entry (AW_CHANGE_ENTRY_BYTES) */
    capacity+=world.state.items.count*76+8*((world.state.items.count+31)/32)+world.state.items.inst_count*24+
              save_changes.count*AW_CHANGE_ENTRY_BYTES;
    if(aw_ledger.refused!=ledger_refused)return refused(bump,"a row of the world change list");
    raw=capacity<=AW_SAVE_MAX_BYTES?(byte *)AW_TryMalloc((unsigned long)capacity):NULL;
    if(!raw){
        if(capacity>AW_SAVE_MAX_BYTES){
            Con_Printf("%d bytes are more than a save holds (%d).\n",capacity,AW_SAVE_MAX_BYTES);
            return refused(bump,"the whole save (too large)");
        }
        save_undo(bump);
        Con_Printf("Save skipped: not enough free memory for its buffer; previous saves retained.\n");
        return NULL;
    }
    entries=save_changes.count;
    n=AW_SaveEncodeChanges(raw,capacity,&world,&save_changes);
    /* world shared the game's item table for the write only (aw_state.h OWNERSHIP); the actor records' copy and the
     * block's buffer were for this write only (slice 6); a refusal's line names the check that refused, its field,
     * value and range (SAVE-REFUSED-VALUE-RANGE-NIBANI-75) */
    save_undo(0);
    if(!n){free(raw);if(AW_SaveEncodeShort())return refused(bump,"the change entries (not enough free memory to sort them)");
           return refused_field(bump);}
    last_entries=entries;
    *size=n;return raw;
}
/* SAVE-SLOT-TITLES-SHOWN-77 (aw_save.h): a manual slot's save with its TITLE as the label; another slot, or no title
 * left after AW_SaveTitleClean, writes the slot's own name as before */
int AW_SaveWriteTitled(int slot,const char *title)
{
    int r;
    if(slot<AW_SAVE_MANUAL_FIRST || slot>AW_SAVE_MANUAL_LAST || !AW_SaveTitleClean(title,write_title,sizeof(write_title)))
        write_title[0]=0;
    r=AW_SaveWrite(slot);write_title[0]=0;
    return r;
}
int AW_SaveWrite(int slot)
{
    byte *raw;aw_save_t check;char filename[384],label[32],name[32];
    FILE *f;int n,side,ok,i;const char *why;uint32_t top,kept,next;
    /* SAVE-REFUSED-MESSAGE-WRONG-REASON-70: each refusal names its own cause, in this order (the conditions first,
     * then the slot, the image's save content and the save folder); the folder is named only when it is the cause */
    denied_text[0]=0;
    if((why=save_not_allowed())!=NULL){denied_say(why);return 0;}
    if(slot<0 || slot>20){
        Con_Printf("Save refused: there is no save slot %d (the slots are 0 to 20).\n",slot);
        snprintf(last_save,sizeof(last_save),"unavailable: no save slot %d",slot);return 0;
    }
    if(!content()){
        Con_Printf("Save refused: this image holds no save content (save-content.bin), so no save can be written.\n");
        snprintf(last_save,sizeof(last_save),"unavailable: no save-content.bin in this image");return 0;
    }
    if(!make_profile()){
        Con_Printf("Save refused: the save folder could not be made; check that the saves folder can be written to.\n");
        snprintf(last_save,sizeof(last_save),"unavailable: the save folder could not be made");return 0;
    }
    AW_SaveSlotLabel(slot,label,sizeof(label));   /* "Quicksave", "Manual N", "Autosave N" (aw_saveslot.h) */
    /* SAVE-INSIDE-SCRIPT-STEP-66: asked for inside a script step, the save waits for the settled frame (AW_SaveTick) */
    if(busy()){
        queued_slot=slot;strcpy(queued_title,write_title);
        Con_Printf("Save queued: %s is written when the running script step ends.\n",label);return 2;
    }
    /* SAVE-SLOT-TITLES-SHOWN-77: the file's label is the title (aw_savelist.h); every line below names the slot */
    strcpy(name,label);
    if(write_title[0])strcpy(label,write_title);
    /* SAVE-SLOT-TITLES-SHOWN-77: never over a file that could not be read (write_side) */
    if((side=write_side(world.profile,slot,&check,&top))==-1){
        Con_Printf("Save refused: a save file of %s could not be read now (not enough free memory or a disk error), so "
                   "it is not written over; previous saves retained.\n",name);
        snprintf(last_save,sizeof(last_save),"%s: a save file there could not be read, not written over",name);return 0;
    }
    if(side<0){
        Con_Printf("Save refused: a save file of %s could not be read now (not enough free memory or a disk error), so "
                   "a new save there might not be the one that loads; previous saves retained.\n",name);
        snprintf(last_save,sizeof(last_save),"%s: a save file there could not be read, its number not known",name);return 0;
    }
    /* round 4: the save is numbered before it is encoded: above the slot's other file, so the save written is the one
     * the slot loads (before: a number below it was written and read back, and the slot loaded the older save); and
     * after a load whose look could not read every file, above every save of the character, its files read again first
     * (profile_top). Round 5: while they still cannot all be read, the save is refused before anything is opened
     * (before: it went on, numbered under the file not read, and the character's latest save was another one). The
     * number is worked out in NEXT, apart from the game's: world.sequence changes only when a file is written, and a
     * refusal on the way leaves it as it was (before: raised for a save that was then refused, it stayed raised, so a
     * damaged number refused every later save). At the last number the encode refuses (all are used). */
    kept=next=world.sequence;
    if(top_unsure && !profile_top(world.profile,&next,&check)){
        Con_Printf("Save refused: a save file of this character could not be read now (not enough free memory or a disk "
                   "error), so a new save might not be its latest; previous saves retained.\n");
        snprintf(last_save,sizeof(last_save),"%s: a save file of this character could not be read, not numbered",name);
        return 0;
    }
    if(top>next)next=top;
    world.sequence=next;
    if(!(raw=encode_world(label,1,&n))){world.sequence=kept;return 0;}
    /* the last check before the file is opened: a save numbered at or below the other file's would not load */
    if(world.sequence<=top){
        free(raw);Con_Printf("Save refused: %s holds a save numbered %lu, above this one's %lu, so it would not load; "
                             "previous saves retained.\n",name,(unsigned long)top,(unsigned long)world.sequence);
        world.sequence=kept;
        snprintf(last_save,sizeof(last_save),"%s: a save there is numbered above this one",name);return 0;
    }
    if(!path(filename,sizeof(filename),world.profile,slot,side)){free(raw);world.sequence=kept;return 0;}
    f=fopen(filename,"wb");
    if(!f){   /* RECORDER-PLAYBACK-SAVE-NO-FOLDER-61: said, never a silent refusal */
        free(raw);world.sequence=kept;
        Con_Printf("Save refused: the save file %s could not be opened for writing; previous saves retained.\n",filename);
        snprintf(last_save,sizeof(last_save),"%s: the save file could not be opened for writing",name);return 0;
    }
    /* from here the file may hold the save, so its number stays the game's whatever follows */
    ok=fwrite(raw,1,n,f)==(size_t)n;free(raw);
    if(fflush(f))ok=0;
    if(fclose(f))ok=0;
    if(ok && read_file(world.profile,slot,side,&check)){ok=check.sequence==world.sequence;AW_SaveRelease(&check);}
    else ok=0;
    if(!ok){
        Con_Printf("Save write/readback failed; previous generation retained.\n");
        snprintf(last_save,sizeof(last_save),"%s: the write or its read-back failed",name);return 0;
    }
    /* Retention reduction only follows a successful new autosave. Manual and
     * other character files are never pruned by the autosave quota. */
    if(slot>=5)for(i=AW_AutosaveCount()+5;i<=20;i++){
        if(path(filename,sizeof(filename),world.profile,i,0))remove(filename);
        if(path(filename,sizeof(filename),world.profile,i,1))remove(filename);
    }
    Con_Printf("Saved %s (%ld bytes, generation %lu).\n",name,(long)n,(unsigned long)world.sequence);
    snprintf(last_save,sizeof(last_save),"%s written (%ld bytes, generation %lu)",name,(long)n,(unsigned long)world.sequence);
    last_written_slot=slot;last_written_generation=side;   /* the file the console's save line names */
    top_unsure=0;   /* written after a look that read every file of the character, or with none owed */
    if(rows_refused){   /* said when it happened; said again with the save it concerns */
        Con_Printf("Saved actor rows: %d captures since the last save could not keep their actors' rows (not enough free memory).\n",
                   rows_refused);
        rows_refused=0;
    }
    return 1;
}
/* a load's decode targets: the actor block, the world change list and the journal history of the pending load */
static void pending_targets(void)
{
    /* MAP-EXPLORED-SAVE-BLOCK-66: the decoder takes the actor block and the explored map in buffers of their own sizes
     * (a load still waiting gives its own back first); the spawn gives them back */
    AW_SaveChangesFree(&pending_changes);
    pending_changes.take=1;pending_changes.explored=1;
    pending_changes.actors=NULL;pending_changes.actor_capacity=pending_changes.actor_bytes=0;
    AW_LedgerClear(&pending_ledger);pending_changes.ledger=&pending_ledger;
    AW_JHistClear(&pending_jhist);pending_changes.journal=&pending_jhist;pending_changes.markers=1;
}
/* a load refused after its decode: the sections it took go back now (MAP-EXPLORED-SAVE-BLOCK-66) */
static void pending_drop(void){AW_SaveChangesFree(&pending_changes);AW_LedgerClear(&pending_ledger);AW_JHistClear(&pending_jhist);}
/* why a decode of a slot that read before did not: memory (the bytes it needed) or the save itself */
static void decode_refused(void)
{
    if(AW_SaveDecodeShort())Con_Printf("Load refused: not enough free memory for %d bytes of the save's tables (its "
                                      "actors, map or items); current game retained.\n",AW_SaveDecodeShort());
    else if(AW_SaveRefusedField()[0])Con_Printf("No valid compatible save generation (%s); current game retained.\n",AW_SaveRefusedField());
    else Con_Printf("No valid compatible save generation; current game retained.\n");
}
/* the end of a load (AW_SaveRead, AW_SaveLoadBytes): the decoded CANDIDATE (its item table owned; given back on a
 * refusal) becomes the pending load and its scene's map is queued. 1 queued, 2 refused with the refusal screen up, 0
 * refused. */
static int load_queue(aw_save_t *candidate);
static int load_decoded(aw_save_t *candidate)
{
    /* a refused load gives back the sections its decode took at once (MAP-EXPLORED-SAVE-BLOCK-66) */
    int queued=load_queue(candidate);
    if(queued!=1)pending_drop();
    return queued;
}
static int load_queue(aw_save_t *candidate)
{
    char map[40];
    /* A save in a room or frame marked for more Fast RAM than this start has: nothing is left or loaded, the
     * refusal screen is up and ENTER goes to the main menu (CHIM-32MB-SAVE-ENTRY-48). 2: refused, handled. */
    if(aw_save_entry_refuse && aw_save_entry_refuse(candidate->scene,candidate->position)){AW_SaveRelease(candidate);return 2;}
    if(!AW_RegionSelect(candidate->scene,candidate->position,0)){AW_SaveRelease(candidate);return 0;}
    /* a load still pending (its spawn never came) gives its table and its actor rows back first */
    if(pending.state.items.block!=aw_state.items.block)AW_SaveRelease(&pending);
    if(pending.actors!=world.actors)AW_SaveActorsFree(&pending);
    pending=*candidate;loading=1;scheduled=0;pending_list_in=0;
    if(aw_save_load_started)aw_save_load_started();
    pending_other=memcmp(candidate->content,content_id,32)!=0;    /* slice 7: migrated at the spawn */
    IN_AWClearButtons();key_dest=key_game;
    /* Restore before later console commands can replace the pending scene. */
    snprintf(map,sizeof(map),"map %s\n",candidate->scene);Cbuf_InsertText(map);return 1;
}
/* GAME-RECORDER-61: the recorder's starting save, encoded from the game as it is now (no file, no generation); the
 * character's own profile and sequence in *PROFILE and *SEQUENCE (0 when it has none yet: the bytes then carry 1,
 * which the codec needs, and the load puts the real values back). The caller frees the bytes. */
unsigned char *AW_SaveEncodeNow(int *size,uint32_t *profile,uint32_t *sequence)
{
    byte *raw;uint32_t keep_profile=world.profile,keep_sequence=world.sequence;const char *why=save_not_allowed();
    /* SAVE-REFUSED-MESSAGE-WRONG-REASON-70: the recorder's refusal names its cause too */
    if(why){Con_Printf("Recorder: the game cannot be saved here: %s.\n",why);return NULL;}
    if(!content()){Con_Printf("Recorder: this image holds no save content (save-content.bin).\n");return NULL;}
    if(busy()){Con_Printf("Recorder: the game is inside a script step; start the recording from a settled frame.\n");return NULL;}
    *profile=keep_profile;*sequence=keep_sequence;
    if(!world.profile)world.profile=1;
    if(!world.sequence)world.sequence=1;
    raw=encode_world("Recording",0,size);
    world.profile=keep_profile;world.sequence=keep_sequence;
    return raw;
}
/* GAME-RECORDER-61: load a save from bytes in memory (the recorder's starting save), as a load from a slot does, with
 * the character's PROFILE and SEQUENCE as they were when the bytes were taken. Returns as load_decoded. */
int AW_SaveLoadBytes(const unsigned char *raw,int size,uint32_t profile,uint32_t sequence)
{
    static aw_save_t candidate;char map[40];
    if(pit_refuses(1))return 0;
    pending_targets();
    if(!AW_CharacterLoad() || !content() || !AW_SaveDecodeChanges(raw,size,&candidate,&pending_changes)){
        pending_drop();Con_Printf("Recorder: the recording's save does not decode; current game retained.\n");return 0;
    }
    if(!other_content_ok(&candidate)){
        AW_SaveRelease(&candidate);pending_drop();
        Con_Printf("Recorder: the recording's save is of other game data; current game retained.\n");return 0;
    }
    if(AW_SceneMapSize(candidate.scene,map,sizeof(map))<124){
        AW_SaveRelease(&candidate);pending_drop();
        Con_Printf("Recorder: the recording's scene is not in this build; current game retained.\n");return 0;
    }
    candidate.profile=profile;candidate.sequence=sequence;
    return load_decoded(&candidate);
}
/* The preset is an immutable image payload, never a live profile or slot.
 * Supergear takes only the sheet values, carried items, worn slots and spellbook.
 * The player's identity, dropped items, world lists and position stay in place. */
int (*aw_preset_spells)(const unsigned char *,int);
static int hors_gear(const byte *raw,int size)
{
    aw_changes_t parts;
    aw_save_t *s;
    aw_class_t keep;
    int custom,ok;
    edict_t *e;
    if(!sv.active || !svs.clients || !(e=svs.clients[0].edict) || !aw_character.valid ||
       e->v.health<=0 || !aw_preset_spells || busy() || !AW_CharacterLoad())return 0;
    s=AW_TryMalloc(sizeof(*s));if(!s)return 0;
    memset(&parts,0,sizeof(parts));parts.take=1;
    /* Decoding the imported custom class may use the live custom slot. */
    custom=aw_class_count>=0 && aw_class_count<32;
    if(custom)keep=aw_classes[aw_class_count];
    ok=AW_SaveDecodeChanges(raw,size,s,&parts);
    if(custom)aw_classes[aw_class_count]=keep;
    if(ok){
        aw_character_t *c=&s->character;
        ok=!strcmp(s->story.name,"Hors") && c->valid && c->level==40 &&
           aw_preset_spells(parts.actors,parts.actor_bytes);
        if(ok){
            aw_character.level=c->level;aw_character.level_progress=c->level_progress;
            memcpy(aw_character.raises,c->raises,sizeof(c->raises));
            memcpy(aw_character.special,c->special,sizeof(c->special));
            memcpy(aw_character.progress,c->progress,sizeof(c->progress));
            memcpy(aw_character.attributes,c->attributes,sizeof(c->attributes));
            memcpy(aw_character.modifiers,c->modifiers,sizeof(c->modifiers));
            memcpy(aw_character.damage,c->damage,sizeof(c->damage));
            memcpy(aw_character.skills,c->skills,sizeof(c->skills));
            memcpy(aw_character.skill_mod,c->skill_mod,sizeof(c->skill_mod));
            memcpy(aw_character.skill_damage,c->skill_damage,sizeof(c->skill_damage));
            memcpy(aw_character.current,c->current,sizeof(c->current));
            memcpy(aw_character.maximum,c->maximum,sizeof(c->maximum));
            e->v.health=aw_character.current[0];
            AW_ItemsFree(&aw_state);aw_state.items=s->state.items;
            memset(&s->state.items,0,sizeof(s->state.items));
            memcpy(aw_state.inventory.equipped,s->state.inventory.equipped,sizeof(aw_state.inventory.equipped));
            memcpy(aw_state.inventory.equipped_serial,s->state.inventory.equipped_serial,sizeof(aw_state.inventory.equipped_serial));
            aw_state.inventory.initialized=1;aw_state.magic=s->state.magic;
            if(aw_save_items_loaded)aw_save_items_loaded();
            AW_DebugUse(AW_DEBUG_USE_STATS);AW_DebugUse(AW_DEBUG_USE_ITEMS);
        }
        AW_SaveRelease(s);
    }
    AW_SaveChangesFree(&parts);free(s);return ok;
}
/* HORS-SUPER-OVER-ENCUMBERED-78: a named global set in the inline table of a waiting load's state, never anywhere else.
 * AW_StateSet would hand a name to the running game's own facts (aw_state_fact_set, bound to the session's list) when the
 * table is full or the running game already has that fact; the spawn then replaces that list with the load's and the
 * mark would be lost behind an apparent success. ID is already folded (lower case). Refused (0, nothing written
 * anywhere) when the table is full or the name does not fit. */
static int pending_global_mark(aw_state_t *s,const char *id,int32_t value)
{
    int i,n=s->count[AW_GLOBAL];
    if(n<0 || n>AW_STATE_VALUES || strlen(id)>=sizeof(s->values[AW_GLOBAL][0].id))return 0;
    for(i=0;i<n;i++)if(!strcmp(s->values[AW_GLOBAL][i].id,id)){s->values[AW_GLOBAL][i].value=value;return 1;}
    if(n==AW_STATE_VALUES)return 0;
    memset(&s->values[AW_GLOBAL][n],0,sizeof(aw_value_t));strcpy(s->values[AW_GLOBAL][n].id,id);
    s->values[AW_GLOBAL][n].value=value;s->count[AW_GLOBAL]=n+1;return 1;
}
int AW_SaveHorsPreset(int gear)
{
    FILE *f=NULL;int n,ok=0,size;byte *raw;
    if(loading)return 0;
    size=COM_FOpenFile("hors-super.aws",&f);
    if(!f)return 0;
    if(size<12 || size>AW_SAVE_MAX_BYTES){fclose(f);return 0;}
    raw=AW_TryMalloc(size);
    n=raw?(int)fread(raw,1,size,f):0;
    if(fclose(f)==0 && n==size){
        if(gear)ok=hors_gear(raw,n);
        else{
            ok=AW_SaveLoadBytes(raw,n,0,0);
            if(ok==1)AW_SaveSetDebugMarks(&pending,AW_SaveDebugMarks(&pending)|AW_DEBUG_USE_KEPT|
                (1U<<AW_DEBUG_USE_STATS)|(1U<<AW_DEBUG_USE_ITEMS)|(1U<<AW_DEBUG_USE_TELEPORT)|(1U<<AW_DEBUG_USE_QUEST));
            /* HORS-SUPER-OVER-ENCUMBERED-78: the imported character is already dressed (its carried and worn items are
             * the original save's), so the starting-outfit grant (AW_InventoryBootstrap, run by the spawn right after
             * AW_SaveSpawn) is marked done in the waiting load: it gave a second shirt, pants and shoes on top and put
             * him over his carry limit. Only this full preset; supergear keeps the running game's own mark, and an
             * ordinary new game or save is unchanged. The mark goes into the waiting load's own table only
             * (pending_global_mark), never the running game's facts. A refused mark (no room in that table) writes
             * nothing anywhere and says so: the outfit is then granted, which only adds weight. */
            if(ok==1 && !pending_global_mark(&pending.state,"amiwind:inventory:outfit",1))
                Con_Printf("Hors preset: the starting outfit could not be marked as worn already; it will be added.\n");
        }
    }
    free(raw);return ok;
}
/* 1 while a load waits for its map's spawn */
int AW_SaveLoadPending(void){return loading;}
/* the list a waiting load brings (aw_save.h; LOAD-JOINS-READ-OLD-LIST-REROLL-75) */
struct aw_ledger_s *AW_SaveLoadLedger(void){return loading && !pending_other && !pending_list_in?&pending_ledger:NULL;}
/* SAVE-SLOT-TITLES-SHOWN-77: the one save the next AW_SaveRead may load (AW_SaveReadChecked), NULL any */
static const aw_save_head_t *read_asked;
/* 1 when a save decoded from GENERATION's file (CANDIDATE, its file BYTES long with checksum SUM) is not the one asked
 * about (said): the file changed since the question, or between the reads of the load */
static int not_asked(int generation,const aw_save_t *candidate,long bytes,uint32_t sum)
{
    if(!read_asked || (generation==read_asked->generation && candidate->sequence==read_asked->sequence &&
                       bytes==read_asked->bytes && sum==read_asked->checksum))return 0;
    Con_Printf("Load not started: the save in this slot is not the one asked about (a file changed); current game "
               "retained.\n");
    return 1;
}
int AW_SaveRead(uint32_t profile,int slot)
{
    aw_save_t candidate,other;char map[40];int n,generation;
    if(pit_refuses(1))return 0;
    pending_targets();
    /* every decoded generation owns its item table (aw_state.h OWNERSHIP): all but the one loaded are given back */
    if(!AW_CharacterLoad() || !content() || (generation=newest(profile,slot,&candidate))<0){
        Con_Printf("No valid compatible save generation; current game retained.\n");return 0;
    }
    /* the load list asked about one save: another that would load now (a file changed since) is asked about again */
    if(not_asked(generation,&candidate,newest_bytes[generation],newest_sum[generation])){
        AW_SaveRelease(&candidate);return -1;
    }
    AW_SaveRelease(&candidate);
    if(!read_file_changes(profile,slot,generation,&candidate,&pending_changes)){pending_drop();decode_refused();return 0;}
    /* ... and the read that loads is that save too, compared before anything is changed (the sequence below, the
     * pending load): a file written between the two reads is asked about again, no map queued */
    if(not_asked(generation,&candidate,read_bytes,read_sum)){AW_SaveRelease(&candidate);pending_drop();return -1;}
    /* The scene's own map, or its CHIM frame map in a pure-CHIM image. */
    n=AW_SceneMapSize(candidate.scene,map,sizeof(map));
    if(n<124){AW_SaveRelease(&candidate);pending_drop();Con_Printf("Saved scene unavailable; current game retained.\n");return 0;}
    /* Loading an older manual save must still produce newer generations than every existing save of this character
     * (SAVE-SLOT-TITLES-SHOWN-77 round 4: of a file not read whole now, the number its head holds; when one could not
     * be read at all, the next save reads them again before it is numbered) */
    if(!profile_top(profile,&candidate.sequence,&other)){
        top_unsure=1;
        Con_Printf("Load: a save file of this character could not be read now (not enough free memory or a disk error); "
                   "the next save reads them again first.\n");
    }
    return load_decoded(&candidate);
}
int AW_SaveReadChecked(uint32_t profile,int slot,const aw_save_head_t *asked)
{
    int r;
    if(!asked || asked->generation<0 || asked->generation>1)return -1;
    read_asked=asked;
    r=AW_SaveRead(profile,slot);
    read_asked=NULL;
    return r;
}
void AW_SaveSchedule(void){if(aw_story.stage==AW_STAGE_RELEASED){scheduled=1;settle=realtime+3;}}
int AW_PlayerInCombat(void);
/* what holds an autosave back now, NULL when nothing does (SAVE-AUTOSAVE-REGRESSED-67: the tick and dbg save status
 * read the same conditions, in this order); while dbg save status asks, the console it is typed in does not count */
static int status_asked;
static const char *autosave_hold(void)
{
    const char *why=save_not_allowed();edict_t *p;
    if(why)return why;
    if(cls.state!=ca_connected || cls.signon!=SIGNONS)return "the map is still connecting";
    if(key_dest!=key_game && !(status_asked && key_dest==key_console))return "a menu or the console is open";
    if(sv.paused)return "the game is paused";
    if(AW_ModalWorldFrozen())return "a window holds the world";
    if(AW_LoadingScreen())return "the loading screen is up";
    if(AW_PhotoModeActive())return "photo mode is on";
    if(AW_PlayerInCombat())return "a fight is on";
    p=svs.clients[0].edict;
    /* Use the same ground/liquid state maintained by Quake's player physics.
     * Being alive is insufficient: a falling or burning save can be lethal
     * on every reload. Keep the previous safe generation in those states. */
    if(!((int)p->v.flags&FL_ONGROUND))return "the player is not on the ground";
    if(p->v.waterlevel>=2)return "the player is under water";
    if(p->v.waterlevel!=0 && p->v.watertype!=CONTENTS_WATER)return "the player stands in lava or slime";
    if(!(fabs(p->v.velocity[2])<1))return "the player is falling or rising";
    return NULL;
}
static int autosave_safe(void){return !autosave_hold();}
void AW_SaveTick(void)
{
    int n,slot;aw_save_t info;uint32_t oldest=0xffffffffU;
    view_restored_tick();
    /* SAVE-AUTOSAVE-REGRESSED-67: this tick runs at the frame level (host.c), never inside a script step, so a step
     * still counted as running here was ended by an error (Host_Error's longjmp out of it skipped the count down):
     * every later save, the autosaves too, would wait for it for good without a word. Set back, said once. */
    if(busy()){
        if(aw_save_busy_clear)aw_save_busy_clear();
        Con_Printf("Saves: a script step an error ended had left every save waiting; saves are taken again.\n");
        snprintf(last_save,sizeof(last_save),"waited for a script step an error had ended; taken again");
    }
    /* GAME-RECORDER-61: no save while the recorder records or plays back: a save changes the change list's
     * tables (the scripts' export) and would happen in one run and not the other; and no disk write during play */
    if(AW_RecorderActive())return;
    /* SAVE-INSIDE-SCRIPT-STEP-66: a save asked for inside a script step is written now, the step over and no load
     * waiting; it is the player's own save, so the autosave's ground rules below do not hold it */
    if(queued_slot>=0 && !busy() && !loading){
        slot=queued_slot;queued_slot=-1;
        strcpy(write_title,queued_title);queued_title[0]=0;   /* SAVE-SLOT-TITLES-SHOWN-77: the title it was asked with */
        n=AW_SaveWrite(slot);write_title[0]=0;
        if(n!=1)AW_UISubtitle("","Queued save failed. Previous saves retained.",6);
    }
    if(!AW_AutosaveCount())return;
    if(!scheduled && realtime-last_auto<300)return;
    if(!autosave_safe()){
        /* Loading/menu time and time spent falling into danger do not count
         * towards the three seconds of settled arrival needed for a save. */
        if(scheduled)settle=realtime+3;
        return;
    }
    if(!scheduled && realtime-last_auto>=300)AW_SaveSchedule();
    if(!scheduled || realtime<settle || AW_SpeechRemaining()>0)return;
    slot=5;
    for(n=5;n<5+AW_AutosaveCount();n++){
        if(!world.profile || newest_info(world.profile,n,&info)<0){slot=n;break;}
        if(info.sequence<oldest){oldest=info.sequence;slot=n;}
    }
    scheduled=0;last_auto=realtime;
    if(!AW_SaveWrite(slot))AW_UISubtitle("","Autosave failed. Previous saves retained.",6);
}
int AW_SaveDescription(uint32_t profile,int slot,char *out,int capacity)
{
    aw_save_t info;
    if(capacity<1)return 0;
    /* Load stable character IDs before AWS1/2/3/4 decoding resolves save IDs. */
    if(!AW_CharacterLoad() || newest_info(profile,slot,&info)<0){out[0]=0;return 0;}
    snprintf(out,capacity,"%s / %s / L%ld%s",info.story.name,info.scene,(long)info.character.level,
             memcmp(info.content,content_id,32)?" / other game data":"");return 1;
}
/* The best state of a slot's two generations: no file, a file that does not decode (damaged, or a format this build
 * cannot read), one that could not be read now (SAVE-SLOT-TITLES-SHOWN-77: no memory for it or for this check, a disk
 * error; before, no memory for the check said "no file"), a save of other game data or another build's content, or a
 * loadable save. */
int AW_SaveSlotState(uint32_t profile,int slot)
{
    char filename[384];byte *raw;FILE *f;int n=0,generation,best=AW_SLOT_EMPTY,state;aw_save_t *info;
    info=(aw_save_t *)AW_TryMalloc(sizeof(aw_save_t));
    if(!info)return AW_SLOT_UNKNOWN;
    for(generation=0;generation<2;generation++){
        if(!path(filename,sizeof(filename),profile,slot,generation))continue;
        if(!(f=fopen(filename,"rb"))){if(!file_missing(filename) && best<AW_SLOT_UNKNOWN)best=AW_SLOT_UNKNOWN;continue;}
        raw=read_whole(f,&n);fclose(f);
        if(!raw)state=whole_doubt?AW_SLOT_UNKNOWN:AW_SLOT_UNREADABLE;
        else if(!AW_SaveDecodeChanges(raw,n,info,NULL))state=AW_SaveDecodeShort()?AW_SLOT_UNKNOWN:AW_SLOT_UNREADABLE;
        else{
            AW_SaveRelease(info);   /* only its facts are read here */
            if(info->profile!=profile)state=AW_SLOT_UNREADABLE;
            else state=other_content_ok(info)?AW_SLOT_OK:AW_SLOT_OTHER_DATA;   /* slice 7: migrated when it can be */
        }
        free(raw);
        if(state>best)best=state;
    }
    free(info);return best;
}
/* SAVE-SLOT-TITLES-SHOWN-77: the head of a slot's GENERATION into H from its first AW_SAVE_HEAD_BYTES (BUFFER, that
 * size) only: -1 no file, -2 a file there that was not read (it would not open, a read error: it may hold a save), 0
 * not a save's head of this character's folder or of a place of this game (the decoder's refusals of these fields, so
 * AW_SaveSlotState's unreadable), 1 read */
static int read_head(uint32_t profile,int slot,int generation,unsigned char *buffer,aw_save_head_t *h)
{
    char filename[384];FILE *f;int n,ended,failed;
    if(!path(filename,sizeof(filename),profile,slot,generation))return -1;
    if(!(f=fopen(filename,"rb")))return file_missing(filename)?-1:-2;
    n=(int)fread(buffer,1,AW_SAVE_HEAD_BYTES,f);
    ended=n<AW_SAVE_HEAD_BYTES || fgetc(f)==EOF;   /* one byte more says whether the file goes on (no seek) */
    failed=ferror(f);fclose(f);
    if(failed)return -2;
    return AW_SaveHeadRead(buffer,n,ended,h) && h->profile==profile && AW_MapId(h->scene)>=0;
}
/* The slot's newest save as the save list shows it (aw_save.h): its head and its state, from each generation's first
 * bytes only; the newer generation of the best state. Before, the list decoded both generations of all 21 slots whole
 * (every item, the world change list, the actor block) each time it opened, to show "name / map / level". */
int AW_SaveSlotSummary(uint32_t profile,int slot,aw_save_head_t *out)
{
    unsigned char *buffer;aw_save_head_t h;int generation,r,state,best=AW_SLOT_EMPTY;
    memset(out,0,sizeof(*out));
    if(!profile || slot<0 || slot>=AW_SAVE_SLOTS)return AW_SLOT_EMPTY;
    /* no memory for the head: the slot was not looked at, so it is not known to be free */
    if(!(buffer=(unsigned char *)AW_TryMalloc(AW_SAVE_HEAD_BYTES)))return AW_SLOT_UNKNOWN;
    for(generation=0;generation<2;generation++){
        if((r=read_head(profile,slot,generation,buffer,&h))==-1)continue;
        if(r==-2)state=AW_SLOT_UNKNOWN;
        else if(!r)state=AW_SLOT_UNREADABLE;
        else{
            /* as other_content_ok: this build's content, or another's that loads migrated (slice 7) */
            h.other=!content() || memcmp(h.content,content_id,32);
            h.generation=generation;
            state=content() && (!h.other || (aw_save_other_ok && aw_save_other_ok()))?AW_SLOT_OK:AW_SLOT_OTHER_DATA;
        }
        if(state>best || (state==best && r>0 && h.sequence>out->sequence)){
            if(r>0)*out=h;else memset(out,0,sizeof(*out));
            best=state;
        }
    }
    free(buffer);return best;
}
/* TEXT (a field of SIZE bytes, ended within them) into OUT, SIZE bytes, nothing past its end */
static void copy_text(char *out,const char *text,int size)
{
    int i;
    for(i=0;i<size-1 && text[i];i++)out[i]=text[i];
    memset(out+i,0,(size_t)(size-i));
}
/* SAVE-SLOT-TITLES-SHOWN-77: the head of a decoded save S (in GENERATION's file), as AW_SaveHeadRead gives it from the
 * file's first bytes, the game time by the same rule (aw_savelist.h AW_SaveHeadClock) */
static void head_of(const aw_save_t *s,int generation,aw_save_head_t *h)
{
    int i,have_days=0,have_ms=0;int32_t ready=0,days=-1,ms=-1;
    memset(h,0,sizeof(*h));
    h->sequence=s->sequence;h->profile=s->profile;memcpy(h->content,s->content,32);
    copy_text(h->scene,s->scene,(int)sizeof(h->scene));copy_text(h->label,s->label,(int)sizeof(h->label));
    copy_text(h->name,s->story.name,(int)sizeof(h->name));
    for(i=0;i<3;i++)h->position[i]=s->position[i];
    h->level=s->character.level;h->health=s->character.current[0];h->health_max=s->character.maximum[0];
    for(i=0;i<s->state.count[AW_GLOBAL] && i<AW_STATE_VALUES;i++){
        const aw_value_t *v=&s->state.values[AW_GLOBAL][i];
        if(!strcmp(v->id,"amiwind:clock:ready"))ready=v->value;
        else if(!strcmp(v->id,"amiwind:clock:days")){days=v->value;have_days=1;}
        else if(!strcmp(v->id,"amiwind:clock:ms")){ms=v->value;have_ms=1;}
    }
    AW_SaveHeadClock(h,ready,have_days,days,have_ms,ms);
    h->other=!content() || memcmp(h->content,content_id,32);
    h->generation=generation;
}
/* The save a load of the slot would load now (aw_save.h): newest(), AW_SaveRead's own choice, on both generations read
 * whole. The list's rows come from the heads, and a newer generation whose body is damaged has a good head: the load
 * then takes the generation before it, which the question must name. */
int AW_SaveSlotCheck(uint32_t profile,int slot,aw_save_head_t *out)
{
    aw_save_t *info;int generation,state;
    memset(out,0,sizeof(*out));
    if(!profile || slot<0 || slot>=AW_SAVE_SLOTS)return AW_SLOT_EMPTY;
    /* a whole save's facts, off the task stack (as AW_SaveSlotState) */
    if(!(info=(aw_save_t *)AW_TryMalloc(sizeof(aw_save_t))))return AW_SLOT_UNKNOWN;
    generation=AW_CharacterLoad() && content()?newest(profile,slot,info):-1;
    if(generation>=0){
        head_of(info,generation,out);out->bytes=newest_bytes[generation];out->checksum=newest_sum[generation];
        AW_SaveRelease(info);free(info);return AW_SLOT_OK;
    }
    free(info);
    /* none loads: why, as the console and the list name it (read again, on this path only) */
    state=AW_SaveSlotState(profile,slot);
    return state==AW_SLOT_OK?AW_SLOT_UNKNOWN:state;
}
static int profile_entry(const char *directory,const char *entry,uint32_t *id,char name[32])
{
    char filename[420],*endp;FILE *f;int n,i;unsigned long value;
    if(strlen(entry)!=9 || entry[0]!='p')return 0;
    for(i=1;i<9;i++)if(!((entry[i]>='0' && entry[i]<='9') || (entry[i]>='a' && entry[i]<='f')))return 0;
    value=strtoul(entry+1,&endp,16);if(*endp || !value || value>0xffffffffUL)return 0;
    *id=(uint32_t)value;memset(name,0,32);
    snprintf(filename,sizeof(filename),"%s/%.9s/name.txt",directory,entry);f=fopen(filename,"rb");
    if(f){n=fread(name,1,31,f);name[n]=0;fclose(f);}
    for(i=0;name[i];i++)if((unsigned char)name[i]<32)name[i]=' ';
    if(!name[0])strcpy(name,"Unnamed character");
    return 1;
}
int AW_SaveProfiles(uint32_t *ids,char names[][32],int capacity)
{
    char directory[384];int count=0;
#ifdef AMIGA
    BPTR lock;struct FileInfoBlock info;
#else
    DIR *dir;struct dirent *entry;
#endif
    snprintf(directory,sizeof(directory),"%s/saves",com_gamedir);
#ifdef AMIGA
    lock=Lock(directory,ACCESS_READ);if(!lock)return 0;
    if(Examine(lock,&info))while(count<capacity && ExNext(lock,&info)){
        if(info.fib_DirEntryType>0 && profile_entry(directory,(const char *)info.fib_FileName,&ids[count],names[count]))count++;
    }
    UnLock(lock);
#else
    dir=opendir(directory);if(!dir)return 0;
    while(count<capacity && (entry=readdir(dir))!=NULL){
        if(profile_entry(directory,entry->d_name,&ids[count],names[count]))count++;
    }
    closedir(dir);
#endif
    return count;
}
/* The most recent save of a character (the highest generation of every slot), as the original's
 * "Load your last save" after death (OpenMW StateManager::askLoadRecent); label = its description.
 * Returns the slot or -1. */
int AW_SaveLatest(uint32_t profile,char *label,int capacity)
{
    aw_save_t info;int slot,best=-1;uint32_t sequence=0;
    if(capacity>0)label[0]=0;
    if(!profile || !AW_CharacterLoad())return -1;
    for(slot=0;slot<=20;slot++)if(newest_info(profile,slot,&info)>=0 && (best<0 || info.sequence>sequence)){best=slot;sequence=info.sequence;}
    if(best>=0 && capacity>0)AW_SaveDescription(profile,best,label,capacity);
    return best;
}
/* AW-RECOVER (aw_scene.c's recovery chain, bound by aw_loadfail.c; SCENE-LOAD-FAIL-FALLBACK-67): the newest autosave
 * of this character (slots 5-20, the highest generation), its load queued as a load from the menu is (AW_SaveRead),
 * its name in LABEL ("Autosave 2"); 0 when the character has none or it does not load (AW_SaveRead says why). */
int AW_SaveRecoverAutosave(char *label,int size)
{
    aw_save_t info;int slot,best=-1;uint32_t sequence=0,profile=world.profile;
    if(size>0)label[0]=0;
    if(!profile || !AW_CharacterLoad())return 0;
    for(slot=5;slot<=20;slot++)if(newest_info(profile,slot,&info)>=0 && (best<0 || info.sequence>sequence)){best=slot;sequence=info.sequence;}
    if(best<0)return 0;
    if(size>0)snprintf(label,size,"Autosave %d",best-4);
    return AW_SaveRead(profile,best)==1;
}
/* AW-RECOVER: a saved game whose map failed to load is dropped, so the next map's spawn does not apply it */
void AW_SaveLoadDrop(void){if(loading){loading=0;pending_drop();}}
/* DBG-SAVE-LOAD-CONSOLE-75: what the console's save and load commands read (aw_savecmd.c, aw_save.h) */
const char *AW_SaveNotAllowed(void){return save_not_allowed();}
const char *AW_SaveLastOutcome(void){return last_save;}
int AW_SaveLastWritten(int *generation)
{
    if(generation)*generation=last_written_generation;
    return last_written_slot;
}
int AW_SaveSlotNewest(uint32_t profile,int slot,aw_save_t *info)
{
    /* the stable character IDs first, as every other read of a save (AW_SaveDescription) */
    if(!profile || slot<0 || slot>20 || !AW_CharacterLoad())return -1;
    return newest_info(profile,slot,info);
}
/* DBG-SAVE-LOAD-CONSOLE-75: a save in a named file of the game folder (aw_saveslot.h AW_SaveFileName:
 * saves/files/NAME.aws), the bytes a slot's save holds, to fetch from the emulator's disk and inspect */
static int file_path(char *out,int capacity,const char *name)
{
    char file[64];int n;
    if(!AW_SaveFileName(file,sizeof(file),name))return 0;
    n=snprintf(out,capacity,"%s/%s",com_gamedir,file);
    return n>0 && n<capacity;
}
int AW_SaveFilePath(const char *name,char *out,int capacity){return file_path(out,capacity,name);}
/* the named file's save decoded into STATE (its item table and actor rows the caller's; CHANGES as
 * AW_SaveDecodeChanges); 0 when there is no such file, it does not read or decode, or it is of other game data */
static int read_named(const char *name,aw_save_t *state,aw_changes_t *changes)
{
    char filename[384];byte *raw;FILE *f;int n=0,ok;
    if(!file_path(filename,sizeof(filename),name))return 0;
    f=fopen(filename,"rb");if(!f)return 0;
    raw=read_whole(f,&n);
    fclose(f);if(!raw)return 0;
    ok=AW_SaveDecodeChanges(raw,n,state,changes) && other_content_ok(state);
    free(raw);return ok;
}
int AW_SaveFileInfo(const char *name,aw_save_t *info)
{
    if(!AW_CharacterLoad() || !content() || !read_named(name,info,NULL))return 0;
    AW_SaveRelease(info);
    return 1;
}
int AW_SaveWriteFile(const char *name)
{
    byte *raw;aw_save_t check;char filename[384],directory[384],label[32];FILE *f;int n,ok;const char *why;
    denied_text[0]=0;
    if((why=save_not_allowed())!=NULL){denied_say(why);return 0;}
    if(!file_path(filename,sizeof(filename),name)){
        Con_Printf("Save refused: a save file's name is 1 to %d letters, digits, - and _.\n",AW_SAVE_FILE_NAME_MAX);
        snprintf(last_save,sizeof(last_save),"unavailable: no such save file name");return 0;
    }
    if(!content()){
        Con_Printf("Save refused: this image holds no save content (save-content.bin), so no save can be written.\n");
        snprintf(last_save,sizeof(last_save),"unavailable: no save-content.bin in this image");return 0;
    }
    /* the character's folder number goes into the bytes, so the file loads back as this character */
    n=snprintf(directory,sizeof(directory),"%s/%s",com_gamedir,AW_SAVE_FILE_FOLDER);
    if(!make_profile() || n<1 || n>=(int)sizeof(directory) || (make_directory(directory)<0 && errno!=EEXIST)){
        Con_Printf("Save refused: the save folder could not be made; check that the saves folder can be written to.\n");
        snprintf(last_save,sizeof(last_save),"unavailable: the save folder could not be made");return 0;
    }
    /* never queued: a file is written now or not at all (a slot's save waits for the script step) */
    if(busy()){
        Con_Printf("Save refused: the game is inside a script step; a save file is written from a settled frame.\n");
        snprintf(last_save,sizeof(last_save),"unavailable: inside a script step");return 0;
    }
    snprintf(label,sizeof(label),"File %.24s",name);
    if(!(raw=encode_world(label,1,&n)))return 0;
    f=fopen(filename,"wb");if(!f){free(raw);Con_Printf("Save file write failed: %s could not be opened.\n",filename);return 0;}
    ok=fwrite(raw,1,n,f)==(size_t)n;free(raw);
    if(fflush(f))ok=0;
    if(fclose(f))ok=0;
    if(ok && read_named(name,&check,NULL)){ok=check.sequence==world.sequence && check.profile==world.profile;AW_SaveRelease(&check);}
    else ok=0;
    if(!ok){
        Con_Printf("Save file write/readback failed: %s.\n",filename);
        snprintf(last_save,sizeof(last_save),"%s: the write or its read-back failed",label);return 0;
    }
    Con_Printf("Saved %s (%ld bytes, generation %lu) to %s.\n",label,(long)n,(unsigned long)world.sequence,filename);
    snprintf(last_save,sizeof(last_save),"%s written (%ld bytes, generation %lu)",label,(long)n,(unsigned long)world.sequence);
    return 1;
}
int AW_SaveReadFile(const char *name)
{
    aw_save_t candidate,other;char filename[384],map[40];int n;FILE *f;
    if(pit_refuses(1))return 0;
    if(!file_path(filename,sizeof(filename),name)){
        Con_Printf("Load refused: a save file's name is 1 to %d letters, digits, - and _; current game retained.\n",
                   AW_SAVE_FILE_NAME_MAX);
        return 0;
    }
    if(!(f=fopen(filename,"rb"))){Con_Printf("Load refused: there is no save file %s; current game retained.\n",filename);return 0;}
    fclose(f);
    pending_targets();
    if(!AW_CharacterLoad() || !content()){pending_drop();Con_Printf("No valid compatible save generation; current game retained.\n");return 0;}
    if(!read_named(name,&candidate,&pending_changes)){pending_drop();decode_refused();return 0;}
    n=AW_SceneMapSize(candidate.scene,map,sizeof(map));
    if(n<124){AW_SaveRelease(&candidate);pending_drop();Con_Printf("Saved scene unavailable; current game retained.\n");return 0;}
    /* as a slot's load: the character's next save is newer than every save it already has (SAVE-SLOT-TITLES-SHOWN-77
     * round 5: the same look as a slot's load, a file not read whole counted by its bytes checked whole; before, such a
     * file was left out unsaid) */
    if(!profile_top(candidate.profile,&candidate.sequence,&other)){
        top_unsure=1;
        Con_Printf("Load: a save file of this character could not be read now (not enough free memory or a disk error); "
                   "the next save reads them again first.\n");
    }
    return load_decoded(&candidate);
}
/* SAVEGAME-ANY-DRIVE-77 (aw_savedisk.h): a save on a drive the player names. A copy on another drive is a stand-alone
 * AWS4 file: never reuse a local profile number imported from another machine; the next local save makes a folder.
 * Writing it is held: 0 here is the shipped default (the save list offers F in Load game only); the save-file test
 * sets 1. Lifted only after the bound write below is checked on the Amiga. */
int aw_save_disk_writes;
#define DISK_SCRATCH "aw-save.new"
static char disk_out[64];   /* set when the save's disk left its drive right after the rename: the save is on it */
static const char *portable_path(const char *input,char *out)
{
    const char *leaf,*dot,*p,*slash;
    int n;
    if(!input || !strchr(input,':') || !path_ok(input))return "Use DF0:name or VOLUME:folder/name";
    leaf=leaf_of(input);dot=strrchr(leaf,'.');
    if(!*leaf)return "Enter a save name";
    if(dot && !((dot[1]=='a'||dot[1]=='A') && (dot[2]=='w'||dot[2]=='W') &&
                (dot[3]=='s'||dot[3]=='S') && !dot[4]))return "Use .aws for a saved game";
    n=snprintf(out,MAX_OSPATH,"%s%s",input,dot?"":".aws");
    if(n<1 || n>=MAX_OSPATH)return "Path too long";
    for(p=strchr(out,':')+1;(slash=strchr(p,'/'))!=NULL;p=slash+1)
        if(slash-p>30)return "Folder name over 30 characters";
    if(strlen(leaf_of(out))>30)return "Name over 30 including .aws";
    if(!filesystem_path(out))return disk_error("Drive unavailable");
    return NULL;
}
/* The copy is bound to the volume it is written on (aw_editdisk.h edit_vol_t, the script editor's binding): a drive
 * name such as DF0: names whatever disk is in the drive now, so once aw-save.new is made every check, move and delete
 * goes through that binding, and each move or delete is preceded by its proof: the volume still the one in its drive,
 * the same file (pinned through the handle that wrote it, EDITOR-DISK-SWAP-WRONG-DISK-77) and its exact bytes. A disk
 * changed during the write, after the readback or before the cleanup is never published to and never cleaned on: both
 * disks are left as they are, and the player is told which disk to put back. */
static char disk_why[80];
/* aw-save.new on the bound volume is the file this save wrote (MADE, from its handle) and holds RAW's first N bytes,
 * no more and no fewer */
static int scratch_ours(edit_vol_t *v,const edit_pin_t *made,const byte *raw,int n)
{
    return made && n>=0 && edit_here(v) && edit_owns(v,DISK_SCRATCH,made) &&
           edit_same_in(v,DISK_SCRATCH,(const char *)raw,n);
}
/* after a failure once aw-save.new was made: removed while it is provably this save's file holding exactly the N bytes
 * it was left with (all of them; after a failed write what its handle said; -1 when not known), else kept; ERROR, or
 * why it was kept */
static const char *scratch_settle(edit_vol_t *v,const edit_pin_t *made,const byte *raw,int n,const char *error)
{
    if(scratch_ours(v,made,raw,n))return edit_drop_in(v,DISK_SCRATCH)?error:"Save failed. Check aw-save.new";
    if(!edit_here(v))snprintf(disk_why,sizeof(disk_why),"Disk changed. Put %s back; aw-save.new kept",v->vol);
    else snprintf(disk_why,sizeof(disk_why),"Save failed. Check aw-save.new on %s",v->vol);
    return disk_why;
}
static const char *portable_write(const char *file,int *size)
{
    edit_vol_t v;edit_pin_t pin;const edit_pin_t *made=NULL;edit_fh fh;
    const char *leaf,*error=save_not_allowed();
    byte *raw;aw_save_t *check;int n,wrote,left;long have=-1;
    uint32_t profile=world.profile,sequence=world.sequence;
    disk_out[0]=0;
    if(error)return error;
    if(busy() || loading)return "Wait for the current step to finish";
    if(!content())return "Save data unavailable";
    if((int)(leaf_of(file)-file)+(int)sizeof(DISK_SCRATCH)>MAX_OSPATH)return "Path too long";
    if(!edit_bind(&v,file,&leaf)){error=disk_error("Drive unavailable");edit_unbind(&v);return error;}
    if(!edit_missing_in(&v,leaf)){error=disk_error("Already exists. Choose another name");edit_unbind(&v);return error;}
    if(!edit_missing_in(&v,DISK_SCRATCH)){error=disk_error("Check aw-save.new on disk");edit_unbind(&v);return error;}
    if(!world.profile)world.profile=1;
    raw=encode_world("Portable save",1,&n);
    world.profile=profile;world.sequence=sequence;
    if(!raw){edit_unbind(&v);return "Save refused. See console";}
    *size=n;
    check=AW_TryCalloc(1,sizeof(*check));
    if(!check){free(raw);edit_unbind(&v);return "No memory to verify save";}
    if(!AW_SaveDecodeChanges(raw,n,check,NULL)){
        free(check);free(raw);edit_unbind(&v);return "Invalid save. File not written";}
    AW_SaveRelease(check);free(check);
    if(!edit_create_in(&v,DISK_SCRATCH,&fh)){
        error=disk_error("Cannot create aw-save.new");free(raw);edit_unbind(&v);return error;}
    wrote=edit_write(fh,raw,n);
    if(!wrote)error=disk_error("Short write. Check free space");
    /* its identity, from the handle that wrote it: another disk's aw-save.new never passes as it */
    if(edit_pin_fh(fh,&pin)){made=&pin;have=pin.k[2];}
    if(!edit_close(fh) && !error){error=disk_error("Save close failed");wrote=0;}
    /* what it holds: every byte, when the write and the close worked; else what its handle said, when that is within
     * what was sent; else not known (and it is never removed) */
    left=wrote?n:have>=0 && have<=n?(int)have:-1;
    /* the readback: aw-save.new on the bound volume is that file and holds exactly these bytes */
    if(!error && !scratch_ours(&v,made,raw,n))error=edit_here(&v)?"Save readback failed":"Disk changed during the save";
    /* the publication, proven again just before it: a disk put in after the readback is never published to */
    if(!error && (!scratch_ours(&v,made,raw,n) || !edit_move_in(&v,DISK_SCRATCH,leaf)))
        error=edit_here(&v)?disk_error("Cannot publish save"):"Disk changed during the save";
    /* the rename goes through the binding (the Amiga's lock, the fixture's held folder), so it only reaches the disk the
     * save was written on; when that disk is no longer the one in its drive by now, the player is told the save is on
     * that disk, never that the disk now in the drive holds it */
    if(!error && !edit_here(&v))snprintf(disk_out,sizeof(disk_out),"Saved on %s, now out of the drive",v.vol);
    if(error)error=scratch_settle(&v,made,raw,left,error);
    free(raw);edit_unbind(&v);
    return error;
}
/* the save on another drive into a new local character (profile 0): AW_SaveRead's load, nothing written there */
static int portable_load(const char *file,const char **error)
{
    int n=0,ok;byte *raw;FILE *f;
    if(loading || busy()){*error="Wait for the current step to finish";return 0;}
    if(!(f=fopen(file,"rb"))){*error=disk_error("No such save or drive");return 0;}
    raw=read_whole(f,&n);
    if(fclose(f) || !raw){free(raw);*error="Save unreadable or too large";return 0;}
    ok=AW_SaveLoadBytes(raw,n,0,0);
    free(raw);
    if(!ok)*error="Cannot load this save. See console";
    return ok;
}
int AW_SaveDisk(const char *input,int reading,char *notice,int capacity)
{
    char file[MAX_OSPATH];
    void *window;
    const char *error;
    int ok=0,n=0;
    if(!reading && !aw_save_disk_writes){
        snprintf(notice,capacity,"%s","Saving to another drive is on hold");
        Con_Printf("Disk save refused: saving a copy to another drive is on hold in this build.\n");
        return 0;
    }
    window=edit_quiet();
    error=portable_path(input,file);
    if(!error){
        if(reading)ok=portable_load(file,&error);
        else{
            char previous[sizeof(world.label)];
            /* Encoding sets the label before disk I/O. A failed export must
             * preserve the last save's title and its two debug-use bytes. */
            memcpy(previous,world.label,sizeof(previous));
            error=portable_write(file,&n);
            if(error)memcpy(world.label,previous,sizeof(previous));
            ok=!error;
        }
    }
    edit_restore(window);
    if(error){
        snprintf(notice,capacity,"%s",error);
        Con_Printf("Disk %s failed: %s (%ld bytes requested).\n",reading?"load":"save",error,(long)n);
    }else{
        if(reading)snprintf(notice,capacity,"%s",ok==1?"Loading as new character":"Load refused");
        else if(disk_out[0])snprintf(notice,capacity,"%s",disk_out);
        else snprintf(notice,capacity,"Saved and verified %ld bytes",(long)n);
        Con_Printf("%s: %s\n",notice,file);
    }
    return ok;
}
static void quicksave(void){   /* without a profile no save is written: say so, as quickload does (QUICKSAVE-NO-PROFILE-SILENT-57) */
    if(pit_refuses(0))return;
    if(!world.profile){Con_Printf("Choose a character in Load game first: no save without one.\n");return;}
    /* SAVE-REFUSED-MESSAGE-WRONG-REASON-70: a quick save the game may not take now is told on screen too, the game's
     * own line and the cause (OpenMW 0.53 statemanagerimp.cpp quickSave: the message box), not only in the console */
    if(!AW_SaveWrite(0) && denied_text[0])AW_UISubtitle("",denied_text,4);}
/* aw_quickload [PROFILE [SLOT]]: the quicksave of this character; with a profile (its folder's hex number, p0000abcd
 * or 0000abcd) that character's quicksave, or its SLOT (0 quicksave, 1-4 manual, 5-20 autosaves): test sessions load
 * a save another engine wrote (INVENTORY-ORIGINAL-LIMITS-61: the older save formats in game) */
static void quickload(void){
    uint32_t profile=world.profile;int slot=0;const char *p;
    if(pit_refuses(1))return;
    if(Cmd_Argc()>=2){
        p=Cmd_Argv(1);if(*p=='p' || *p=='P')p++;
        profile=(uint32_t)strtoul(p,NULL,16);
        if(Cmd_Argc()>=3)slot=Q_atoi(Cmd_Argv(2));
        if(!profile || slot<0 || slot>20){Con_Printf("aw_quickload [PROFILE [SLOT]]: a profile folder's number, slot 0-20.\n");return;}
    }
    if(profile)AW_SaveRead(profile,slot);else Con_Printf("Choose a character in Load game first.\n");
}
/* aw_save_status (dbg save status, SAVE-AUTOSAVE-REGRESSED-67): the autosave as it stands, so a missing autosave is
 * never a guess: on or off, the character's folder, how many autosaves it holds ("autosaves -> N", the line the
 * opening journey checks), when the next one is due, what holds it back now, a save waiting for a script step, and
 * the last save's outcome. Reads the slot files (a debug command; no state changes). */
static void save_status(void)
{
    aw_save_t info;int slot,kept=0,newest=-1,manual=0;uint32_t sequence=0;const char *hold;double due;keydest_t typed_in=key_dest;
    /* LOOT-WINDOW-GAME-NOT-PAUSED-72: the console now holds the world as every window does (aw_ui.c); the one it is
     * typed in is read as closed for this answer, a window under it still counts */
    status_asked=1;if(typed_in==key_console)key_dest=key_game;
    hold=autosave_hold();
    key_dest=typed_in;status_asked=0;
    Con_Printf("Autosave: %s, %d kept (aw_autosaves); character folder %s\n",AW_AutosaveCount()?"on":"off",
               AW_AutosaveCount(),world.profile?"made":"not made yet (the first save makes it)");
    if(world.profile && AW_CharacterLoad())for(slot=5;slot<=20;slot++)
        if(newest_info(world.profile,slot,&info)>=0){kept++;if(info.sequence>=sequence){sequence=info.sequence;newest=slot;}}
    Con_Printf("autosaves -> %d\n",kept);
    if(newest>=0)Con_Printf("Newest autosave: Autosave %d, generation %lu\n",newest-4,(unsigned long)sequence);
    due=scheduled?settle-realtime:300-(realtime-last_auto);
    Con_Printf("Next autosave: %s%.0f s%s\n",scheduled?"due, after ":"at the next map change or in ",due>0?due:0,
               scheduled?" settled":"");
    /* the tick also waits while a voice line plays (AW_SaveTick), without counting its seconds against the settle */
    if(!hold && AW_SpeechRemaining()>0)Con_Printf("Held by: a voice line still playing (%.0f s left)\n",AW_SpeechRemaining());
    else Con_Printf("Held by: %s\n",hold?hold:"nothing");
    if(queued_slot>=0)Con_Printf("Save queued: slot %d, written when the running script step ends%s\n",queued_slot,
                                 busy()?" (one runs now)":"");
    Con_Printf("Last save: %s\n",last_save[0]?last_save:"none this session");
    /* SAVE-STATE-FIXED-CAPS-66: what the save holds of the actors, for a check that a busy place's rows are all kept
     * (the session tests/sessions/save_rows_busy_town.txt reads these lines) */
    Con_Printf("Saved actor rows: %d (%d bytes in a save; places left and the last capture)\n",world.actor_count,
               AW_SaveActorRowsBytes(&world));
    Con_Printf("Change entries in the last save: %d (the actors alive then and an older save's own)\n",last_entries);
    /* SAVE-PACKAGES-LOAD-READS-64-75: the actors' AI packages the last save wrote and left out (named when it was
     * written; the window's first, the waiting ones after them) */
    {int pk_left=0,pk=AW_AmbientPackagesLast(&pk_left);
     Con_Printf("AI packages in the last save: %d written, %d left out (the window's are written first)\n",pk,pk_left);}
    /* DBG-SAVE-LOAD-CONSOLE-75: the console's save commands this engine has (a script asks for this line before it
     * uses them, so it runs on an older image too) and the manual slots this character holds */
    if(world.profile && AW_CharacterLoad())for(slot=AW_SAVE_MANUAL_FIRST;slot<=AW_SAVE_MANUAL_LAST;slot++)
        if(newest_info(world.profile,slot,&info)>=0)manual++;
    Con_Printf("Console saves: dbg quicksave, dbg quickload, dbg savegame, dbg loadgame; manual slots used %d of %d\n",
               manual,AW_SAVE_MANUAL_LAST-AW_SAVE_MANUAL_FIRST+1);
    /* SAVE-ANCESTRY-75: the debug-use mark the next save carries (aw_debuguse.h; tools/save_ancestry.py inspect reads a
     * save file's own) */
    {char marks[200];unsigned w=AW_DebugUseWord();
     AW_DebugUseText(w|AW_DEBUG_USE_KEPT,marks,sizeof(marks));
     Con_Printf("Debug-use mark: 0x%04x %s (the next save carries it)\n",w|AW_DEBUG_USE_KEPT,marks);}
}
void AW_SaveInit(void)
{
    Cvar_RegisterVariable(&autosaves);Cmd_AddCommand("aw_quicksave",quicksave);Cmd_AddCommand("aw_quickload",quickload);
    Cmd_AddCommand("aw_save_status",save_status);
    Cvar_RegisterVariable(&save_block);   /* the actor block's KB (MAP-EXPLORED-SAVE-BLOCK-66) */
    aw_save_ledger_rows=AW_LedgerRows;aw_save_ledger_encode=AW_LedgerEncode;aw_save_ledger_decode=AW_LedgerDecode;
    aw_save_journal_encode=AW_JHistEncode;aw_save_journal_decode=AW_JHistDecode;
    aw_view_restored=view_restored;
}
