/* SPDX-License-Identifier: GPL-2.0-or-later
 * Character folders, bounded slots and two validated generations per slot.
 * Writing the inactive generation never renames or truncates the active one. */
#include "quakedef.h"
#include "aw_save.h"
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
static int read_file_changes(uint32_t profile,int slot,int generation,aw_save_t *state,aw_changes_t *changes);
static int read_file(uint32_t profile,int slot,int generation,aw_save_t *state)
{
    return read_file_changes(profile,slot,generation,state,NULL);
}
/* A save file's bytes in a buffer of its own size (CELL-CHANGES-59: a save with the world change list may be larger
 * than AW_SAVE_BYTES, up to AW_SAVE_MAX_BYTES); NULL when it is larger, unreadable or memory says no. The caller
 * frees it. */
static byte *read_whole(FILE *f,int *size)
{
    /* the same reads as before the list for a save of up to AW_SAVE_BYTES (one fread, one fgetc; no seek: the
     * emulator's disk handler is where CHIM-SEYDA-BALMORA-LOAD-HANG-43 stalls); a larger save grows the buffer */
    unsigned long n=AW_SAVE_BYTES;byte *raw=(byte *)AW_TryMalloc(n),*grown;int extra;
    if(!raw)return NULL;
    *size=(int)fread(raw,1,n,f);
    while(*size==(int)n && !ferror(f) && (extra=fgetc(f))!=EOF){
        if(n*2>AW_SAVE_MAX_BYTES || !(grown=(byte *)AW_TryRealloc(raw,n*2))){free(raw);return NULL;}
        raw=grown;raw[n]=(byte)extra;
        *size=(int)n+1+(int)fread(raw+n+1,1,n-1,f);n*=2;
    }
    if(ferror(f) || *size<12){free(raw);return NULL;}
    return raw;
}
/* CELL-CHANGES-59 slice 7: a save of other game data or another build's tables (its content fingerprint is not this
 * build's) loads, migrated (AW_SaveSpawn), when this build has the reference identity table to check it against
 * (aw_inventory.c AW_PlacedRefs); without the table it is refused as before. */
static int other_content_ok(const aw_save_t *state)
{
    return content() && (!memcmp(state->content,content_id,32) || (aw_save_other_ok && aw_save_other_ok()));
}
static int read_file_changes(uint32_t profile,int slot,int generation,aw_save_t *state,aw_changes_t *changes)
{
    char filename[384];byte *raw;FILE *f;int n=0,ok;
    if(!path(filename,sizeof(filename),profile,slot,generation))return 0;
    f=fopen(filename,"rb");if(!f)return 0;
    raw=read_whole(f,&n);ok=raw!=NULL;
    fclose(f);if(!raw)return 0;
    ok=ok && AW_SaveDecodeChanges(raw,n,state,changes) && state->profile==profile && other_content_ok(state);
    free(raw);return ok;
}
static int newest(uint32_t profile,int slot,aw_save_t *state)
{
    /* both generations' item tables are their own (aw_state.h OWNERSHIP): the one not kept is given back */
    static aw_save_t other;int a=read_file(profile,slot,0,state),b=read_file(profile,slot,1,&other);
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
    /* SAVE-AUTOSAVE-REGRESSED-67: a save the last game queued is not written into this one; the status starts empty */
    queued_slot=-1;queued_title[0]=0;last_save[0]=0;last_entries=0;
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
    FILE *f;int n,side,ok,i;const char *why;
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
    if(!(raw=encode_world(label,1,&n)))return 0;
    side=newest_info(world.profile,slot,&check);side=side==0?1:0;
    if(!path(filename,sizeof(filename),world.profile,slot,side)){free(raw);return 0;}
    f=fopen(filename,"wb");
    if(!f){   /* RECORDER-PLAYBACK-SAVE-NO-FOLDER-61: said, never a silent refusal */
        free(raw);Con_Printf("Save refused: the save file %s could not be opened for writing; previous saves retained.\n",
                             filename);
        snprintf(last_save,sizeof(last_save),"%s: the save file could not be opened for writing",name);return 0;
    }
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
    if(AW_SaveDecodeShort())Con_Printf("Load refused: not enough free memory for the save's %d bytes of actors and map; "
                                      "current game retained.\n",AW_SaveDecodeShort());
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
/* 1 while a load waits for its map's spawn */
int AW_SaveLoadPending(void){return loading;}
/* the list a waiting load brings (aw_save.h; LOAD-JOINS-READ-OLD-LIST-REROLL-75) */
struct aw_ledger_s *AW_SaveLoadLedger(void){return loading && !pending_other && !pending_list_in?&pending_ledger:NULL;}
int AW_SaveRead(uint32_t profile,int slot)
{
    aw_save_t candidate,other;char map[40];int n,i,generation;
    pending_targets();
    /* every decoded generation owns its item table (aw_state.h OWNERSHIP): all but the one loaded are given back */
    if(!AW_CharacterLoad() || !content() || (generation=newest(profile,slot,&candidate))<0){
        Con_Printf("No valid compatible save generation; current game retained.\n");return 0;
    }
    AW_SaveRelease(&candidate);
    if(!read_file_changes(profile,slot,generation,&candidate,&pending_changes)){pending_drop();decode_refused();return 0;}
    /* The scene's own map, or its CHIM frame map in a pure-CHIM image. */
    n=AW_SceneMapSize(candidate.scene,map,sizeof(map));
    if(n<124){AW_SaveRelease(&candidate);pending_drop();Con_Printf("Saved scene unavailable; current game retained.\n");return 0;}
    /* Loading an older manual save must still produce newer generations than
     * every existing autosave of this character. */
    for(i=0;i<=20;i++)if(newest_info(profile,i,&other)>=0 && other.sequence>candidate.sequence)
        candidate.sequence=other.sequence;
    return load_decoded(&candidate);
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
 * cannot read), a save of other game data or another build's content, or a loadable save. */
int AW_SaveSlotState(uint32_t profile,int slot)
{
    char filename[384];byte *raw;FILE *f;int n=0,generation,best=AW_SLOT_EMPTY,state;aw_save_t *info;
    info=(aw_save_t *)AW_TryMalloc(sizeof(aw_save_t));
    if(!info)return AW_SLOT_EMPTY;
    for(generation=0;generation<2;generation++){
        if(!path(filename,sizeof(filename),profile,slot,generation) || !(f=fopen(filename,"rb")))continue;
        raw=read_whole(f,&n);fclose(f);
        if(!raw || !AW_SaveDecodeChanges(raw,n,info,NULL))state=AW_SLOT_UNREADABLE;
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
 * size) only: -1 no file, 0 not a save's head of this character's folder or of a place of this game (the decoder's
 * refusals of these fields, so AW_SaveSlotState's unreadable), 1 read */
static int read_head(uint32_t profile,int slot,int generation,unsigned char *buffer,aw_save_head_t *h)
{
    char filename[384];FILE *f;int n,ended,failed;
    if(!path(filename,sizeof(filename),profile,slot,generation) || !(f=fopen(filename,"rb")))return -1;
    n=(int)fread(buffer,1,AW_SAVE_HEAD_BYTES,f);
    ended=n<AW_SAVE_HEAD_BYTES || fgetc(f)==EOF;   /* one byte more says whether the file goes on (no seek) */
    failed=ferror(f);fclose(f);
    return !failed && AW_SaveHeadRead(buffer,n,ended,h) && h->profile==profile && AW_MapId(h->scene)>=0;
}
/* The slot's newest save as the save list shows it (aw_save.h): its head and its state, from each generation's first
 * bytes only; the newer generation of the best state. Before, the list decoded both generations of all 21 slots whole
 * (every item, the world change list, the actor block) each time it opened, to show "name / map / level". */
int AW_SaveSlotSummary(uint32_t profile,int slot,aw_save_head_t *out)
{
    unsigned char *buffer;aw_save_head_t h;int generation,r,state,best=AW_SLOT_EMPTY;
    memset(out,0,sizeof(*out));
    if(!profile || slot<0 || slot>=AW_SAVE_SLOTS)return AW_SLOT_EMPTY;
    if(!(buffer=(unsigned char *)AW_TryMalloc(AW_SAVE_HEAD_BYTES)))return AW_SLOT_UNREADABLE;
    for(generation=0;generation<2;generation++){
        if((r=read_head(profile,slot,generation,buffer,&h))<0)continue;
        if(!r)state=AW_SLOT_UNREADABLE;
        else{
            /* as other_content_ok: this build's content, or another's that loads migrated (slice 7) */
            h.other=!content() || memcmp(h.content,content_id,32);
            state=content() && (!h.other || (aw_save_other_ok && aw_save_other_ok()))?AW_SLOT_OK:AW_SLOT_OTHER_DATA;
        }
        if(state>best || (state==best && r>0 && h.sequence>out->sequence)){
            if(r>0)*out=h;else memset(out,0,sizeof(*out));
            best=state;
        }
    }
    free(buffer);return best;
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
    aw_save_t candidate,other;char filename[384],map[40];int n,i;FILE *f;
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
    /* as a slot's load: the character's next save is newer than every save it already has */
    for(i=0;i<=20;i++)if(newest_info(candidate.profile,i,&other)>=0 && other.sequence>candidate.sequence)
        candidate.sequence=other.sequence;
    return load_decoded(&candidate);
}
static void quicksave(void){   /* without a profile no save is written: say so, as quickload does (QUICKSAVE-NO-PROFILE-SILENT-57) */
    if(!world.profile){Con_Printf("Choose a character in Load game first: no save without one.\n");return;}
    /* SAVE-REFUSED-MESSAGE-WRONG-REASON-70: a quick save the game may not take now is told on screen too, the game's
     * own line and the cause (OpenMW 0.53 statemanagerimp.cpp quickSave: the message box), not only in the console */
    if(!AW_SaveWrite(0) && denied_text[0])AW_UISubtitle("",denied_text,4);}
/* aw_quickload [PROFILE [SLOT]]: the quicksave of this character; with a profile (its folder's hex number, p0000abcd
 * or 0000abcd) that character's quicksave, or its SLOT (0 quicksave, 1-4 manual, 5-20 autosaves): test sessions load
 * a save another engine wrote (INVENTORY-ORIGINAL-LIMITS-61: the older save formats in game) */
static void quickload(void){
    uint32_t profile=world.profile;int slot=0;const char *p;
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
}
